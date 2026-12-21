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

ClipForge prefers complete thoughts between pauses of at least 750 ms when they fit the requested length. It considers sentence endings, Whisper segment boundaries and word timings for continuous speech. A short closing sentence stays with the preceding story when it fits and the next pause is longer. The selector avoids crossing gaps longer than three seconds. If complete passages can cover every word, the model gets that set without redundant overlapping alternatives. The picker sends at most 12 candidates per request and splits longer transcripts into batches. The model sees passage text, identifiers and editorial guidance. No model-supplied timestamp reaches FFmpeg.

The server drops unknown IDs, invalid scores and scores below 50. Weighted interval scheduling selects a set of passages that maximises the total score while avoiding shared footage and respecting the requested clip count. This prevents a single highly rated passage from displacing two strong, separate stories. Fewer clips can be returned if the material does not support the request. Hooks and titles use words from the selected passage. Slower speech or transcription errors can still require manual trims.
