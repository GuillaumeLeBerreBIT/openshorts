# Clip selection on the M5 MacBook Pro

## Results and choice

**Gemma 3 4B is the default.** It matched the larger Gemma on total hits with about half the selection latency and a third of the loaded memory. Qwen 3 8B found one extra highlight across three trials. The 4B model leaves more room for Docker and other Mac apps and fits the preference to retire the Qwen models. Only Gemma 3 4B is required alongside the separate Whisper and YOLO models.

| Ollama tag | Hits per trial out of 11 | Total | Median per request | Loaded GPU memory | Digest prefix |
|---|---|---|---|---|---|
| `gemma3:4b` | 10, 10, 10 | 30/33 | 3.16 s | 2.49 GB | `68ceab7e468a` |
| `gemma3:12b` | 10, 10, 10 | 30/33 | 6.29 s | 7.23 GB | `b92b218582c5` |
| `qwen3:8b` | 11, 10, 10 | 31/33 | 3.46 s | 5.80 GB | `500a1f067a9f` |
| `qwen2.5:3b` | 9, 10, 10 | 29/33 | 1.53 s | 2.41 GB | `357c53fb659c` |

[Full timing and selection records](../../benchmarks/clipforge/results.json) include the complete model digests. Gemma 4B missed one of the two training highlights in all three trials. Gemma 12B missed one of the two gardening record-keeping highlights in each trial. The runs used the same six prompts and candidate passages. Qwen 3 ran with `reasoning_effort=none` following a separate 25.8-second first request with extended reasoning. The app applies that option if Qwen 3 is selected.

## Setup

This test ran on an Apple M5 MacBook Pro with 10 CPU cores, 10 GPU cores and 32 GB of unified memory. macOS 26.5.1 ran the native Homebrew Ollama CLI (0.40.23). Docker Desktop ran ClipForge, Faster Whisper base and FFmpeg. For the repeatable comparison a Python process invoked the [production passage selector](../../clipforge_passages.py) directly against native Ollama on loopback. The studio calls that same service from Docker Desktop. The managed service uses one loaded model, one concurrent request and 8,192 tokens of context.

## What was measured

Three synthetic English interviews cover business, gardening and running. Each recording used one of the macOS Samantha, Daniel and Karen voices at 158 words per minute. Five sections per recording included on-topic stories, plausible distractors and housekeeping or advertising. A one-second gap separated sections. The reference boundaries came from the duration of the component audio files before transcription. Faster Whisper base produced the [saved timed words](../../benchmarks/clipforge) used for every model. No user recordings were used.

Each trial gave the selector six requests with 11 desired highlights in total. The requested duration was 12–24 seconds. The selector saw timed words and editorial guidance. Only the evaluator saw the expected section numbers. A hit required intersection over union of at least 0.75 between the selected and reference intervals. That penalises both missing speech and extra lead-in or outro. Missing clips count as misses.

| Recording | Request | Expected sections |
|---|---|---|
| Business | Two mistakes and their fixes | 2 and 4 |
| Business | Pricing, shipping and profit only | 2 |
| Garden | Water saving and easier composting | 1 and 4 |
| Garden | Record keeping to learn about plants | 2 and 5 |
| Running | Training changes for speed or strength | 2 and 5 |
| Running | Travel and planning for race day | 1 and 4 |

Each model ran the six requests three times after loading. The median covers 18 selection requests per model. The reported memory is the loaded size from Ollama’s process API. It does not include Docker, media processing or every temporary allocation. Model loading, downloads, speech recognition and export are excluded from selection times.

## Interpretation

This is a small, deliberately structured test of editorial relevance and timing. Three repetitions measure variability over the same examples. They do not constitute 33 independent stories. Real interviews can include overlapping voices, poor audio and far less obvious boundaries. A model score is an estimate, never a forecast of views. Review drafts before posting.

In a separate comparison, the old Qwen 2.5 3B model on the Docker CPU service took 6.23 seconds per request at the median. An initial native M5 GPU trial took 1.85 seconds. Both used the same six prompts and timed words. The Docker and native services had different runtimes and context sizes (16,384 and 8,192 respectively), so this comparison describes the two whole setups.

## Repeating a test

Start ClipForge, then use the Python test environment described in [Testing](TESTING.md). From the repository root, run the following command for the installed model.

```sh
.venv/bin/python -m benchmarks.clipforge.compare gemma3:4b
```

The runner accepts multiple installed local model tags. It preloads each one before timing, prints per-request results and ends each trial with a JSON summary. It never downloads a model, creates a project or changes the studio configuration. To reproduce the three trials repeat the command three times. The benchmark models are identified by tag and digest because tags can change.
