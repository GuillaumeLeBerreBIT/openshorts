"""Check uncertain English words against a second local acoustic model."""
from __future__ import annotations

import os
import re
import subprocess
from difflib import SequenceMatcher

import numpy as np


def _token(word):
    return re.sub(r"[^\w]+", "", word["word"].casefold())


def reconcile(transcript, start, end, checked):
    """Apply short, strongly supported substitutions. Preserve sentence edges,
    timestamps and all unmatched audio. Neither model supplies extra dialogue.
    """
    changes = 0
    for segment in transcript["segments"]:
        refs = [(i, w) for i, w in enumerate(segment.get("words", []))
                if start <= w["start"] and w["end"] <= end]
        if not refs:
            continue
        # A dropped filler in the next sentence can otherwise be grouped
        # with a valid correction, or match the same word seconds later.
        lo, hi = refs[0][1]["start"], refs[-1][1]["end"]
        nearby = [w for w in checked if lo <= (w["start"] + w["end"]) / 2 < hi]
        changes += _correct_segment(segment, refs, nearby)
    if changes:
        transcript["text"] = " ".join(s["text"].strip() for s in transcript["segments"])
    return changes


def _correct_segment(segment, refs, checked):
    original = [w for _, w in refs]
    matcher = SequenceMatcher(None, list(map(_token, original)),
                              list(map(_token, checked)), autojunk=False)
    changes = 0
    for op, i, j, a, b in reversed(matcher.get_opcodes()):
        if op != "replace" or max(j - i, b - a) > 3:
            continue
        pos, _ = refs[i]
        old, new = original[i:j], checked[a:b]
        if (min(w.get("probability", 1) for w in old) > .75
                or min(w.get("probability", 0) for w in new) < .85
                or any(re.search(r"\d", w["word"]) or not _token(w) for w in old + new)):
            continue
        lo, hi = old[0]["start"], old[-1]["end"]
        if abs(new[0]["start"] - lo) > .4 or abs(new[-1]["end"] - hi) > .4:
            continue
        replacement = [dict(w) for w in new]
        replacement[0]["start"], replacement[-1]["end"] = lo, hi
        if any(w["start"] >= w["end"] for w in replacement):
            continue
        suffix = re.search(r"[.,?!;:]*$", old[-1]["word"]).group()
        replacement[-1]["word"] = replacement[-1]["word"].rstrip(".,?!;:") + suffix
        segment["words"][pos:pos + len(old)] = replacement
        segment["text"] = " ".join(w["word"].strip() for w in segment["words"])
        changes += 1
    return changes


def _windows(audio, model, start, hints, correct, pauses=()):
    """Restart recognition before a long mix can drown out a second voice.

    Use overlapping windows with a nominal three-second margin. Prefer a seam between matching
    words, falling back to the midpoint when the two readings disagree.
    """
    from subtitles import merge_continuation_words
    result = []
    rate = 16000
    offset = 0
    covered = 0
    while covered < len(audio):
        chunk = audio[offset:offset + 19*rate]
        covered = offset + len(chunk)
        t = start + offset/rate
        # Prefer resetting during a pause, leaving enough common audio
        # on each side to align the repeated words.
        stride = next((p-t for p in pauses if 15.5 <= p-t <= 17.5), 16)
        offset += round(stride*rate)
        segments, _ = model.transcribe(chunk, language="en", word_timestamps=True,
                                       beam_size=3, temperature=0, vad_filter=False,
                                       condition_on_previous_text=False, hotwords=hints or None)
        words = merge_continuation_words([
            dict(word=w.word, probability=float(w.probability), start=t+w.start, end=t+w.end)
            for s in segments for w in s.words or []])
        words = [dict(w, word=correct(w["word"])) for w in words
                 if w["end"] > w["start"] and _token(w)]
        if not words:
            continue
        if result and result[-1]["end"] > t:
            matches = [(abs(x["start"]-t-1.5), i, j)
                       for i, x in enumerate(result) if x["start"] >= t-.3
                       for j, y in enumerate(words) if abs(x["start"]-y["start"]) < .45
                       and _token(x) == _token(y)]
            if matches:
                _, i, j = min(matches)
                result, words = result[:i+1], words[j+1:]
            else:
                seam = min(t+1.5, result[-1]["end"])
                # Don't discard an intelligible tail if one window missed
                # the start of the next speaker.
                seam = max(seam, words[0]["start"])
                result = [w for w in result if w["start"] < seam]
                words = [w for w in words if w["end"] > seam]
        for word in words:
            if result:
                word["start"] = max(result[-1]["end"], word["start"])
            if word["start"] < word["end"]:
                result.append(word)
    return result


def reconcile_game(transcript, start, end, checked):
    """Use aligned words as anchors. Only change the uncertain spans between them."""
    from clipforge_profiles import vocabulary
    names = {v.strip().casefold() for v in vocabulary().split(",")}
    changes = 0
    for segment in transcript["segments"]:
        words = segment.get("words", [])
        refs = [(i, w) for i, w in enumerate(words) if start <= w["start"] and w["end"] <= end]
        if not refs:
            continue
        offset = refs[0][0]
        original = [w for _, w in refs]
        lo, hi = original[0]["start"], original[-1]["end"]
        nearby = [w for w in checked if lo-.15 <= (w["start"]+w["end"])/2 < hi+.15]
        matcher = SequenceMatcher(None, list(map(_token, original)), list(map(_token, nearby)), autojunk=False)
        # Repeated shouts can match the wrong occurrence several seconds away.
        anchors = [(-1, -1)]
        for a, b, count in matcher.get_matching_blocks():
            for n in range(count):
                if abs(original[a+n]["start"] - nearby[b+n]["start"]) < .65:
                    anchors.append((a+n, b+n))
        if len(anchors) == 1:
            continue
        anchors.append((len(original), len(nearby)))
        edits = []
        for (i, a), (j, b) in zip(anchors, anchors[1:]):
            old = original[i+1:j]
            new = nearby[a+1:b]
            if not new or max(len(old), len(new)) > 16:
                continue
            left = original[i]["end"] if i >= 0 else lo
            right = original[j]["start"] if j < len(original) else hi
            if new[0]["start"] < left-.45 or new[-1]["end"] > right+.45:
                continue
            # A second pass can recover a call in a gap. Never attach a
            # stray leading or trailing word without both timing anchors.
            if not old:
                if i < 0 or j == len(original) or right-left < .55:
                    continue
                new = [w for w in new if w["start"] >= left-.12 and w["end"] <= right+.25]
                # Ignore truncated voices at a hand-off. Recover only clearly
                # audible phrases, leaving uncertain fragments uncaptioned.
                if new and new[0]["probability"] < .5:
                    boundary = next((k+1 for k, w in enumerate(new)
                                     if re.search(r"[,!?\.]$", w["word"])), 1)
                    new = new[boundary:]
                # Drop a cut-off clause at a speaker change as a unit.
                # Never remove just a negation or low-scoring content word.
                clean, clause = [], []
                for w in new:
                    clause.append(w)
                    if w["word"].endswith("-"):
                        clause = []
                    elif re.search(r"[,!?\.]$", w["word"]):
                        clean.extend(clause)
                        clause = []
                new = clean + clause
                if not new:
                    continue
            before = " ".join(w["word"] for w in old)
            after = " ".join(w["word"] for w in new)
            known = len(new) == 1 and _token(new[0]) in names
            if re.findall(r"\d+", before) != re.findall(r"\d+", after):
                continue
            confidence = np.mean([w["probability"] for w in new])
            prior = np.mean([w.get("probability", 1) for w in old]) if old else 0
            if known and old and min(w.get("probability", 1) for w in old) < .6:
                if confidence < .35:
                    continue
            elif confidence < (.78 if not old else .62) or confidence < prior+.08:
                continue
            if old and (abs(new[0]["start"]-old[0]["start"]) > .65
                        or abs(new[-1]["end"]-old[-1]["end"]) > .65):
                continue
            replacement = [dict(w) for w in new]
            replacement[0]["start"] = max(left, new[0]["start"])
            replacement[-1]["end"] = min(right, new[-1]["end"])
            if any(w["start"] >= w["end"] for w in replacement):
                continue
            edits.append((offset+i+1, offset+j, replacement))
        for a, b, replacement in reversed(edits):
            words[a:b] = replacement
        if edits:
            changes += len(edits)
            segment["text"] = " ".join(w["word"].strip() for w in words)
    if changes:
        transcript["text"] = " ".join(s["text"].strip() for s in transcript["segments"])
    return changes


def review(transcript, media_path, clips):
    path = os.getenv("CLIPFORGE_ENGLISH_REVIEW")
    if not path or transcript.get("language") != "en" or not clips:
        return
    try:
        from faster_whisper import WhisperModel
        from clipforge_profiles import spelling, vocabulary, profile, review_hints, GAMING
        correct = spelling()
        from transcribe_backends import whisper_cpu_threads
        from subtitles import merge_continuation_words
        model = WhisperModel(path, device="cpu", compute_type="int8",
                             cpu_threads=whisper_cpu_threads(), local_files_only=True)
    except (ImportError, OSError, RuntimeError, ValueError):
        print("English caption review unavailable. Keeping the original transcript.")
        return
    for index, (_, _, passage) in enumerate(clips, 1):
        try:
            print(f"Checking English captions against audio ({index}/{len(clips)}).", flush=True)
            gaming = profile() in GAMING
            pauses, dropout = [], False
            if gaming:
                timed = [w for s in transcript["segments"] for w in s.get("words", [])
                         if passage.start <= w["start"] < passage.end]
                for x, y in zip(timed, timed[1:]):
                    gap = y["start"] - x["end"]
                    if gap >= .8:
                        pauses.append(y["start"] - .22)
                    if gap > 2:
                        dropout = True
            raw = subprocess.check_output([
                "ffmpeg", "-v", "error", "-ss", str(passage.start), "-i", media_path,
                "-t", str(passage.end - passage.start), "-vn", "-ar", "16000",
                "-ac", "2" if dropout else "1", "-f", "f32le" if dropout else "s16le", "-"],
                timeout=120, stderr=subprocess.DEVNULL)
            if dropout:
                # For long recognition gaps avoid rounding the stereo mix to
                # 16-bit PCM before checking for quieter overlapping voices.
                left, right = np.frombuffer(raw, dtype="<f4").reshape(-1, 2).T
                audio = (left + right) * .5
            else:
                audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
            if gaming:
                checked = _windows(audio, model, passage.start, review_hints(), correct, pauses)
                count = reconcile_game(transcript, passage.start, passage.end, checked)
                print(f"Verified {count} game caption correction(s) for clip {index}.")
                continue
            segments, _ = model.transcribe(audio, language="en", word_timestamps=True,
                                            beam_size=5, temperature=0, vad_filter=False,
                                            condition_on_previous_text=False, hotwords=vocabulary() or None)
            checked = merge_continuation_words([
                dict(word=w.word, probability=float(w.probability),
                     start=float(passage.start + w.start), end=float(passage.start + w.end))
                for s in segments for w in s.words or []])
            for word in checked:
                word["word"] = correct(word["word"])
            count = reconcile(transcript, passage.start, passage.end, checked)
            print(f"Verified {count} caption correction(s) for clip {index}.")
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            print(f"Caption check unavailable for clip {index}. Keeping the original words.")
