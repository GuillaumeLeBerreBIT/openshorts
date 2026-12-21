"""Find quiet edits around Whisper word boundaries, including unpunctuated speech."""
from __future__ import annotations

import subprocess

import numpy as np

HZ = 50  # One measurement per 20 ms.


def levels(path):
    """Stream mono PCM so a long recording only costs 50 floats per second."""
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1",
           "-ar", "8000", "-f", "s16le", "-"]
    chunks = []
    step = 8000 // HZ
    try:
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            while raw := proc.stdout.read(8000 * 2 * 30):
                samples = np.frombuffer(raw, dtype="<i2").astype(np.float32)
                windows = samples[:len(samples) // step * step].reshape(-1, step)
                chunks.append(np.sqrt(np.mean(windows ** 2, axis=1)))
        if not proc.returncode and chunks:
            return np.concatenate(chunks)
    except OSError:
        pass
    return np.array([])


def quiet_span(audio, end, following):
    """Find a sustained dip near a word end. Whisper sometimes assigns a
    whole breath to the next word. Don't reach past its last syllable.
    """
    left = round(end * HZ)
    right = round(min(end + .68, following.end - .10) * HZ)
    if right - left < 6 or right > len(audio):
        return None
    local = audio[max(0, left - 100):right + 100]
    floor, voice = np.percentile(local, [10, 85])
    if voice <= 0:
        return None
    # In a very even recording a brief silence may be shorter than the
    # lowest decile. Still allow an unmistakable drop to near zero.
    threshold = .15 * voice if floor > .62 * voice else floor + .25 * (voice - floor)
    quiet = audio[left:right] < threshold
    edges = np.flatnonzero(np.diff(np.r_[False, quiet, False]))
    for a, b in edges.reshape(-1, 2):
        if a > 9:
            break
        if b - a >= 6:
            return (left + a) / HZ, (left + b) / HZ
    return None


def story_windows(words, audio, duration, low, high, stop):
    """Yield competing stories starting on a new thought and ending in a
    breath. The same split point bounds both neighbours, so padding cannot
    put the same frame in adjacent clips.
    """
    if not words or not len(audio):
        return
    starts = {0: max(0, words[0].start - .12)}
    ends = {}
    for i, (word, nxt) in enumerate(zip(words, words[1:]), 1):
        gap = nxt.start - word.end
        sentence = bool(stop.search(word.text))
        pause = quiet_span(audio, word.end, nxt)
        if pause:
            a, b = pause
            split = (a + b) / 2
            # Short hesitations inside a sentence are weak story boundaries.
            strength = 4 if sentence else (2 if b - a >= .24 else 1)
            ends[i] = (min(split, word.end + .32), strength)
            starts[i] = max(split, nxt.start - .15)
        elif gap >= .3:
            ends[i] = (word.end + min(.26, gap / 2), 4 if sentence else 1)
            starts[i] = nxt.start - min(.12, gap / 2)
        elif sentence and gap >= 0:
            ends[i] = (word.end + gap / 2, 1)
            starts[i] = nxt.start - gap / 2
    ends[len(words)] = (min(duration, words[-1].end + .28), 4)
    ideal = low + .22 * (high - low)
    last = -high
    # In a punctuated transcript, wait for a nearby sentence opening
    # instead of starting on a hesitation or the tail of a prior answer.
    next_sentence = {}
    upcoming = duration + 10
    for i in reversed(starts):
        next_sentence[i] = upcoming
        if i and stop.search(words[i - 1].text):
            upcoming = starts[i]
    for i, start in starts.items():
        if i and not stop.search(words[i - 1].text) and next_sentence[i] - start < 6:
            continue
        if i and ends[i][1] < 4 and start - last < min(9, low / 2):
            continue
        if start - last < min(2, low / 4):
            continue
        options = []
        for j in range(i + 1, len(words) + 1):
            if words[j - 1].end - start > high:
                break
            if j > i + 1 and words[j - 1].start - words[j - 2].end > 2:
                break
            if j not in ends:
                continue
            end, strength = ends[j]
            if low <= end - start <= high:
                quality = strength - abs(end - start - ideal) / ideal
                if words[j - 1].text.endswith((",", "，", ":")):
                    quality -= 2
                options.append((quality, j, end))
        if not options:
            continue
        last = start
        _, j, end = max(options)
        yield round(float(start), 3), round(float(end), 3), " ".join(w.text for w in words[i:j])
