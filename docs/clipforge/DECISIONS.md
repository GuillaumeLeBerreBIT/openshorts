# Decisions

* Use the approved local tracker, one file per issue. Keep future publishing and commercial assessment deferred. The product goal includes implementation after audit.
* Reuse the UUID and store a small durable project record alongside the upstream job. Preserve clip indices across deletion so recipes, edits and transcripts continue to refer to the correct footage.
* Opt into personal mode explicitly in the launcher. Keep upstream behaviour available outside that profile. Use a local language model by default so no account or provider key is needed.
* Serve the built dashboard and API together on loopback. A same-origin route allowlist keeps unrelated upstream features outside this profile. Local access assumes a trusted computer.
* Use the CPU renderer and FFmpeg with local speech and text models. This keeps the manual installation to two containers. The personal image uses PyAV 18.1.1 because the upstream CPU lock included a withdrawn build with an audio decoder issue.
* Keep captions and automatic opening text optional. Check suggested text against the excerpt and fall back to transcript wording when necessary. Estimates are editorial aids. A human still reviews the transcription and selects exports.
* Keep the library on disk without automatic age or size pruning. Normalised media is needed to edit again. Users own disk cleanup, backups and the original recording. Model caches are independent of project backups.
* The original engine imports helpers from the separately licensed cloud directory. Preserve that license and upstream notices in the personal image. The app has no hosted billing, publishing workflow or general URL input. See [third-party notices](THIRD_PARTY_NOTICES.md).
* The subsequent request for YouTube import extends the original file-only plan. Require explicit selection and download permission. Keep the upstream generic URL branch disabled. Download the source once so local processing, retries and edits do not depend on continued YouTube access.
