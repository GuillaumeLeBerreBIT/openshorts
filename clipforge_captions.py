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


def review(transcript, media_path, clips):
    path = os.getenv("CLIPFORGE_ENGLISH_REVIEW")
    if not path or transcript.get("language") != "en" or not clips:
        return
    try:
        from faster_whisper import WhisperModel
        from clipforge_profiles import spelling, vocabulary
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
            raw = subprocess.check_output([
                "ffmpeg", "-v", "error", "-ss", str(passage.start), "-i", media_path,
                "-t", str(passage.end - passage.start), "-vn", "-ar", "16000", "-ac", "1",
                "-f", "s16le", "-"], timeout=120, stderr=subprocess.DEVNULL)
            audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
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
