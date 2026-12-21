"""Measure the production passage picker on identical synthetic Whisper transcripts.

From the repo root: .venv/bin/python -m benchmarks.clipforge.compare gemma3:12b
The script only uses models already installed on this Mac.
"""
import json
import os
from pathlib import Path
import statistics
import sys
import time

import httpx

from clipforge_passages import select

BASE = "http://127.0.0.1:11434"
ROOT = Path(__file__).parent
# One-based section numbers refer to the five recorded sections per episode.
# The selector sees only the instructions and the ASR words, never the labels.
TASKS = [
    ("business", "Find two business mistakes and how each was fixed.", [2, 4]),
    ("business", "Only the story about pricing, shipping and making a profit.", [2]),
    ("garden", "Find practical tips for saving water and for making composting easier.", [1, 4]),
    ("garden", "Select the two stories about keeping records to learn about plants.", [2, 5]),
    ("running", "Pick training changes that made the athlete stronger or faster.", [2, 5]),
    ("running", "Focus on race-day travel, locations and planning your route.", [1, 4]),
]


def load(name):
    data = json.loads((ROOT / f"{name}.json").read_text())
    segments = []
    for row in data["segments"]:
        words = [dict(start=a, end=b, word=t) for a, b, t in row]
        segments.append(dict(start=words[0]["start"], end=words[-1]["end"],
                             words=words, text=" ".join(w["word"].strip() for w in words)))
    return {"segments": segments, "language": "en"}, data["regions"]


def overlap(a, b):
    """Intersection over union penalizes both truncated stories and extra filler."""
    return max(0, min(a[1], b[1]) - max(a[0], b[0])) / (max(a[1], b[1]) - min(a[0], b[0]))


def benchmark(model):
    os.environ.update(CLIPFORGE="1", LLM_BASE_URL=BASE + "/v1", LLM_MODEL=model,
                      CLIP_MIN_SECONDS="12", CLIP_MAX_SECONDS="24")
    with httpx.Client(base_url=BASE, trust_env=False, timeout=180) as client:
        if model not in {m["name"] for m in client.get("/api/tags").json()["models"]}:
            raise SystemExit(f"Install {model} first")
        client.post("/api/generate", json={"model": model, "stream": False}).raise_for_status()
        info = next(m for m in client.get("/api/ps").json()["models"] if m["name"] == model)
    results = []
    for name, guidance, labels in TASKS:
        transcript, regions = load(name)
        os.environ.update(CLIPFORGE_INSTRUCTIONS=guidance, CLIP_TARGET_MIN=str(len(labels)),
                          CLIP_TARGET_MAX=str(len(labels)))
        start = time.monotonic()
        try:
            clips = select(transcript, regions[-1][1])["shorts"]
        except RuntimeError as err:
            print(err, file=sys.stderr)
            clips = []
        seconds = time.monotonic() - start
        ranges = [[c["start"], c["end"]] for c in clips]
        hits = sum(any(overlap(regions[i - 1], span) >= .75 for span in ranges) for i in labels)
        result = dict(episode=name, expected=labels, selected=ranges, hits=hits,
                      seconds=round(seconds, 3))
        print(result, flush=True)
        results.append(result)
    return dict(model=model, digest=info["digest"], size=info["size"], gpu=info["size_vram"],
                context=info.get("context_length"), hits=sum(row["hits"] for row in results),
                total=sum(len(labels) for _, _, labels in TASKS),
                median_seconds=statistics.median(row["seconds"] for row in results),
                results=results)


if __name__ == "__main__":
    for model in sys.argv[1:]:
        print(json.dumps(benchmark(model)), flush=True)
