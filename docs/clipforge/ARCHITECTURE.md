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

## Game profiles and per-project vocabulary

[Profile settings](../../clipforge_profiles.py) persist with the local project. The queue passes settings to the individual worker. Older projects and requests with omitted profiles use Podcast. English and multilingual speech recognition accept spelling hints. Only explicit word pairs change recognised text deterministically. Reusing settings copies no media or permissions.

[Game analysis](../../clipforge_game.py) samples the centre of the video at two frames per second. It combines changes in brightness with the rise in audio level relative to recent seconds, speech cues and coverage across the recording. It can add windows without commentary. The shortlist holds up to five times the requested count, with a minimum budget of twelve. In batches of up to three, Tesseract reads the first available frame near each peak and local Ollama sees a before-and-after image alongside commentary and activity. No remote vision service is used. A rejected vision request falls back to observations and text. The chosen moment records its peak, motion, audio rise, OCR excerpt and whether vision was used. Frames are sampled evidence. There is no game telemetry or guaranteed event detection.

For vertical gameplay, seven samples support edge face detection. The renderer keeps a full-width version of the screen and reserves space for the detected cameras, opening question and subtitles. Camera crops stay fixed for a cut. Re-rendering resolves the saved project in the output directory. Explicit editor framing overrides take priority. Standard profiles retain the speech and speaker pipeline below.

### Plays and reactions

Gaming looks for timed English play calls, motion near the call and a reaction within the following 14 seconds. A candidate may bridge a gap in speech recognition. The start favours a sentence or pause about eight seconds before the play. The end follows the reaction, subject to the project’s duration bounds. A call and a reaction each get an evidence frame. Whole plays have a priority bonus during candidate screening and final selection. Saved model scores remain unchanged. Other candidates still come from the usual speech and activity scans. Esports analysis can extend a numeric statement through a short follow-up that gives the result.

The English game caption pass checks selected audio in overlapping 19-second windows with local Whisper small.en. A pause can shift the next window slightly. A gap over two seconds in word timings triggers floating-point stereo downmixing before this pass. Matching words close in time anchor window joins and corrections. A confident phrase between two anchors can recover missing speech. A proposed correction with a different sequence of digits is rejected. This can leave misheard scores unchanged. Both voices share a caption track. There is no speaker separation.

## Passage selection

[Audio analysis](../../clipforge_speech.py) measures mono audio energy every 20 ms. Near Whisper word boundaries the picker looks for a sustained dip relative to the surrounding speech. This can reveal a pause even if Whisper includes the silence in the next word. Candidate cuts prefer punctuation and quiet transitions, leave room for trailing syllables, and stay inside the requested length. If the audio scan or word timings are unavailable the selector uses transcript boundaries alone.

Gemma labels and scores up to six passages at a time. The server drops unknown IDs, invalid scores and scores below 50. Weighted interval scheduling finds strong disjoint passages. The picker adds non-overlapping alternatives for a final comparison across batches when the shortlist fits the context budget. It discounts nearby excerpts and repeated topics and wording. Fewer clips can be returned if the material does not support the request. The model never supplies cut times.

Before final comparison, the picker checks for an anecdote split between two neighbouring passages scored at least 80. If they share vocabulary, it can replace the fragments with an existing passage rated at least 60 that covers both sides of the break. Each side must supply at least a quarter of the duration. The replacement must preserve the requested number of available choices and avoid all other finalists. The original model score is preserved even if the final comparison prefers a complete story with a lower score.

A separate local request suggests opening questions for each selected passage. The picker checks length, punctuation, shared vocabulary and numbers. Questions with English negation must ground their content words in the same negative sentence. If the suggestions fail, the picker asks for a simpler interview question and then one about the ending. A failed request or exhausted retries fall back to a transcript excerpt. The metadata records the topic and whether the hook was generated or extracted. Word overlap does not guarantee factual accuracy. Check the hook before export. Turning off Auto hook leaves the suggested title available without burning it into the picture.

## Caption review

With `CLIPFORGE_ENGLISH_REVIEW` set, base Whisper saves word confidence. After ranking English material, [the caption reviewer](../../clipforge_captions.py) decodes only the selected spans again with local Whisper small.en on CPU. It aligns each original segment independently so a skipped filler in one sentence cannot block a correction in the previous one. It accepts short replacements of up to three words when at least one original confidence is at most 75%, all new confidences are at least 85% and both edges agree within 400 ms. It keeps original phrase boundaries, refuses digit changes, insertions and deletions, and leaves other languages and unavailable checks alone. The edits affect the saved transcript and captions. Ranking and opening questions use the original passage text.

## Speaker framing

The local Compose profile uses PySceneDetect for CPU scene boundaries and enables face-pair detection, speech activity and speaker cuts. On eligible wide shots the CPU renderer samples face geometry, then measures mouth motion in 400 ms windows gated by audio energy. In a balanced exchange a speaker must win four of five windows to trigger a cut, backdated to the start of the turn. When one face wins at least 65% of decisive windows, switching away takes five of six windows, or eight of nine during the final four seconds. Switching back takes three of five. This reduces cuts to a listener’s reaction but can hide brief interjections. Ambiguous pairs can stay stacked. A shot without a reliable pair keeps the original scene layout. Background faces, movement and profile views can cause mistakes. Manual framing takes priority.
