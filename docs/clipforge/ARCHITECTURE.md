# Personal workflow

One project is one uploaded or imported recording and its OpenShorts job. The React dashboard sends a multipart request to FastAPI. Validation and the permission record precede enqueueing. Only the normalised local path reaches the engine. The optional YouTube reference stays in local project metadata.

The existing queue runs transcription, selection and rendering. Ollama receives candidate passages locally via Docker Desktop’s host address. The dashboard reads job state and clip metadata on refresh. Timed words and the normalised recording support the existing editor. The local filesystem holds the library. There is no separate database, scheduler, public gallery or automatic publication.

## Local boundaries

[The launcher](../../clipforge) selects [the personal Compose file](../../compose.clipforge.yaml). The Docker build compiles the dedicated Vite entry with `VITE_CLIPFORGE=1`. The studio process runs as an unprivileged user with `CLIPFORGE=1`. FastAPI serves the dashboard and API on the same origin. The studio publishes 127.0.0.1:5175. [The Ollama helper](../../bin/clipforge-ollama) manages a native macOS process on 127.0.0.1:11434. [clipforge_library.py](../../clipforge_library.py) checks host, origin and permitted routes, including local playback and editing. There is no user authentication or network isolation from other local processes.

## Data flow

1. [ClipForgeApp.jsx](../../dashboard/src/ClipForgeApp.jsx) submits either a file or a YouTube import request, project details, rights basis, acknowledgement and selection settings to `POST /api/process`. [clipforge_projects.py](../../clipforge_projects.py) validates the declaration and optional reference. The server checks and rewrites the media and records the permission timestamp under the job UUID.
2. [app.py](../../app.py) queues the project. [main.py](../../main.py) uses Faster Whisper base on the normalised media. [clipforge_passages.py](../../clipforge_passages.py) groups the timed transcript into passages. Ollama assigns scores to their IDs. The server alone sets cut times. The model can still misinterpret a speaker.
3. Reframing and FFmpeg produce vertical drafts with optional captions and opening text. [ClipReview.jsx](../../dashboard/src/components/ClipReview.jsx) reads project state and clip metadata. The existing editor submits cut lists for re-rendering. Per-job locks protect competing edits. A deleted clip keeps its index reserved so other clips retain their edits.
4. The dashboard lists projects through `GET /api/clipforge/projects`. Each completed project serves individual MP4 downloads and ZIP exports of selected indices. Local state includes the normalised source, hidden project record, metadata, edits and media files. Reloading the page uses the project UUID. On restart, the server restores saved jobs and exposes recovery for interrupted work. See [Operations](OPERATIONS.md) for storage and recovery.

## YouTube imports

For explicit imports, the server validates the download acknowledgement, extracts a single video ID and constructs a fresh HTTPS watch URL. [The importer](../../clipforge_youtube.py) runs yt-dlp with the YouTube extractor only, no playlists, no user configuration and a time limit. It selects compatible HTTPS MP4 video up to 1080 pixels tall and audio. A temporary directory holds the tracks for merging. The resulting file enters the upload size and media checks before the job is queued. Generic URL processing stays disabled. Optional references on file uploads never trigger downloads.

## Passage selection

[Audio analysis](../../clipforge_speech.py) measures mono audio energy every 20 ms. Near Whisper word boundaries the picker looks for a sustained dip relative to the surrounding speech. This can reveal a pause even if Whisper includes the silence in the next word. Candidate cuts prefer punctuation and quiet transitions, leave room for trailing syllables, and stay inside the requested length. If the audio scan or word timings are unavailable the selector uses transcript boundaries alone.

Gemma labels and scores up to six passages at a time. The server drops unknown IDs, invalid scores and scores below 50. Weighted interval scheduling finds strong disjoint passages. The picker adds non-overlapping alternatives for a final comparison across batches when the shortlist fits the context budget. It discounts nearby excerpts and repeated topics and wording. Fewer clips can be returned if the material does not support the request. The model never supplies cut times.

A separate local request suggests opening questions for each selected passage. The picker checks length, punctuation, shared vocabulary and numbers. If the first suggestions fail those checks, it asks once for a simpler interview question. A failed request or rejected second attempt falls back to a transcript excerpt. The metadata records the topic and whether the hook was generated or extracted. Word overlap does not guarantee factual accuracy. Check the hook before export. Turning off Auto hook leaves the suggested title available without burning it into the picture.

## Speaker framing

The local Compose profile uses PySceneDetect for CPU scene boundaries and enables face-pair detection, speech activity and speaker cuts. On eligible wide shots the CPU renderer samples face geometry, then measures mouth motion in 400 ms windows gated by audio energy. A new speaker must win four of five windows for a cut, which starts at the beginning of that turn. A clear monologue can stay on one face. Ambiguous pairs can stay stacked. A shot without a reliable pair keeps the original scene layout. Background faces, movement and profile views can cause mistakes. Manual framing takes priority.
