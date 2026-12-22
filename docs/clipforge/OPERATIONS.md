# Running ClipForge on your computer

## Start and stop

On macOS, double-click **ClipForge.command**. Choose **1** to launch Docker Desktop if needed, start local Ollama and open [the studio](http://127.0.0.1:5175/). Reopen the menu and choose **2** to stop the studio and its managed Ollama service. Docker Desktop stays open for other projects. **3** shows status and **q** closes just the menu. The separate Start and Stop shortcuts still work. You can also use Terminal in this folder.

```sh
./clipforge up       # start or reopen the services
./clipforge status   # check studio, installed models and active processor
./clipforge logs     # follow studio output, Ctrl-C to leave
./clipforge down     # stop both services, keep the library and models
```

With the terminal launcher, open <http://127.0.0.1:5175/> yourself. Closing the terminal or tab leaves processing running. Wait for active renders before stopping. After restarting Docker or your computer, start ClipForge manually. Use this launcher alone. The upstream Compose setup in the original README also uses port 5175.

## Native Ollama

On a new Apple Silicon Mac install the Ollama CLI once with `brew install ollama`. This is a command line program, so there is no Ollama icon in Applications. No separate login service is needed. The default model is `gemma3:4b`. [The benchmark](BENCHMARK.md) describes the choice.

The launcher starts a native user-session service named `local.clipforge.ollama`. It binds to 127.0.0.1:11434 and disables Ollama cloud features. Docker Desktop connects through `host.docker.internal`. The app waits for both services and checks that the studio can reach its configured model. If Ollama was already running separately, the launcher reuses it and leaves it running on shutdown. In that case the existing service controls its own network and memory settings.

* Run `ollama list` to see models installed on the Mac. Run `ollama ps` during selection to see processor and memory. An empty table is normal between jobs. The dashboard identifies the model under clip settings.
* The managed service loads one model at a time, with an 8,192-token context and one request in flight. GPU acceleration applies to language inference. Media processing and Whisper still use the CPU inside Docker.
* The launcher downloads and verifies Whisper small.en once (about 486 MB). Docker uses it to check uncertain English words in the selected clips. This adds CPU time after ranking. Other languages use the original transcript. Check the names, wording and opening question before sharing.
* To try a different local model, use `CLIPFORGE_MODEL=gemma3:12b ./clipforge`. This can download additional weights. The ordinary launcher selects the default on the next start. Models are never removed by the launcher.
* For service diagnostics use `tail -n 40 "$HOME/Library/Logs/ClipForge/ollama.log"`. Leave the Ollama port bound to loopback. Keep the log private.

## Requirements and storage

* Use a local Docker engine with Compose v2 supporting `up --wait`, a POSIX shell, curl and shasum. The launcher checks for a Unix socket. No host Python, Node, FFmpeg, provider keys, database or .env file is required.
* First setup needs internet for images, packages and model weights. Allow several minutes. Normal starts reuse cached files. An intentional rebuild or replacing missing files can require downloads again.
* Tested on an M5 MacBook Pro with 32 GB of unified memory and roughly 12 GiB available to Docker. Allow at least 30 GB free for installation, plus build cache and room for your footage and exports. These are planning estimates. Check host space with `df -h .` and Docker usage with `docker system df`.
* The browser and API share a loopback port. The model service runs on a separate local port. This is a single-user app with no login. Other accounts or programs on the same machine could access it. Use a trusted computer and keep the port private. Avoid synced folders for sensitive media.

## From recording to download

Choose **Upload file** for a recording on disk. To start from a link, choose **YouTube** and paste a watch, youtu.be or Shorts link. You must be allowed to download the video under the applicable terms and have the right to reuse it. Public visibility alone does not grant those rights.

YouTube import contacts YouTube over the internet after you press **Generate clips**. Keep the tab open while the recording downloads. ClipForge imports the full video, ignoring playlist and timestamp parameters. Active live streams, playlists and content requiring sign-in are unsupported. The download times out after 30 minutes. Allow space for temporary audio and video tracks. The same local editor, limits and AI processing apply to both source types.

1. Choose an authorised video with clear speech, at least 45 seconds long and up to 2 GiB. Keep your original separately. Give the project a name, choose the rights basis and confirm permission. Optional source details include creator, notes and a YouTube reference. In Upload file mode the reference stays local and never supplies media.
2. Start with two clips of 10–25 seconds on a short test recording. Adjust the prompt, captions and automatic hook as desired. The target count and length guide selection. Leave at least five seconds between the minimum and maximum.
3. Choose **Generate clips**. The first job loads the models. You can reload or return from saved projects. Longer recordings can take considerable CPU time. One recording processes at a time.
4. Read the transcript and play the clips. Check the speaker, wording, timing and framing yourself. Scores are estimates. Click a title to rename it. Use **Trim** to edit the boundaries and re-render, **Hook** for opening text and **Captions** for styling. Wait for edits to finish before downloading.
5. Download one MP4 or select clips and download the ZIP. Removing a clip keeps the source and other clips. Deleting a project removes its local source, permission record and outputs. Neither action removes browser downloads or backups.

## Content profiles

Choose **Gaming** for plays and reactions or **Esports analysis** for the reasoning behind a pick, a fight or an objective. Start with three 20–45 second clips. The default game is **League of Legends**. Use **Other games** and add the names you want recognised for a different title.

* In **Names and terms**, enter comma-separated spelling hints such as `Fnatic, G2, Razork, Sylas` (400 characters total). League already includes common names, champions, roles and objectives. Hints can help both Whisper passes and Gemma but can also bias recognition, especially with several voices. Keep the list relevant to the match.
* For a recurring single-word mistake use `Silas=Sylas`. This replaces the whole word regardless of case, preserving timing and punctuation. It applies to every occurrence on a new transcription. Avoid ambiguous corrections such as `queue=Q` when the recording also talks about matchmaking.
* Under **Gaming layout**, **Auto** looks for up to two stable facecams near the edges. **Full game only** works well for clean gameplay. Choose a corner if Auto misses a fixed camera. Inspect the result on a phone. Full-screen details may be tiny and moving webcams can leave a crop.
* Edit the brief to specify what to keep, for example “Start before the Baron fight. Include the steal and the reaction. Skip the replay.” Use **Reuse a profile** to copy a saved project's brief, niche, layout and terms. Choose a source and confirm its permissions separately.
* **Podcast** prioritises self-contained stories, **Educational** looks for an explanation and example, and **Entertainment** looks for setups and punchlines. **Custom** requires a brief. These four profiles use the speech picker and standard framing. To customise a gaming brief, edit it while keeping a game profile selected.

For co-streams, keep the maximum long enough for the setup and reaction. Try 45 seconds. The English caption check listens to short overlapping windows and can fill gaps between matched words. It can still confuse simultaneous speakers, especially when they shout a name or score. Replay those seconds, use **Captions** to review wording and check the rendered video before sharing. The single caption track cannot preserve every simultaneous line.

Before export, verify the opening question, names, scoreboard, start and ending. A score reflects the model's preference. A loud reaction can refer to an earlier play, and a quiet play can be missed. Source permissions, including permission to republish third-party match footage, remain your responsibility.

## Manual YouTube uploads

1. Finish your trim and caption corrections, then open **YouTube report** on the clip. Local Gemma drafts copy from the selected words, clip title and project context. A **Basic draft** uses existing text if generation fails. Neither mode watches the play. Check who did what, player names, numbers and the patch against the footage.
2. Edit the title, description and comma-separated tags. Check any creator and source link included from the project. Verify permission for the original footage, commentary and music, and include all required credits. Private permission notes stay out of the report.
3. Use **Save report** to keep your version. **New draft** replaces the working text. Your saved version stays on disk until you save again. A changed cut, transcript or title can invalidate the saved version. Download a TXT first if you need to keep an earlier draft.
4. Download the MP4 and use **Copy** beside each field when uploading manually in YouTube Studio. **Download TXT** exports the current fields separately. Saving leaves the on-screen hook, MP4 and ZIP unchanged. ClipForge has no connection to your YouTube account.

The studio allows up to 100 characters for titles, 5,000 for descriptions and 30 tags within a combined 500-character limit including separators and quotes around multiword tags. Keep tags relevant. See [YouTube's tag guidance](https://support.google.com/youtube/answer/146402?hl=en) and [channel monetization policies](https://support.google.com/youtube/answer/1311392?hl=en).

## Files and backup

Saved upload reports live in `.clipforge/output/<job-id>/.youtube-<index>.json` with a zero-based clip index. The library backup below includes them. Deleting a clip removes its saved report.

The hidden `.clipforge/` folder holds private data. Use Command-Shift-period to see it in Finder. `uploads/` contains normalised recordings. Each `output/<job-id>/` contains a hidden project record, metadata, transcript data, editing files and renders. Keep both directories together. The library persists until you delete projects. Monitor usage with `du -sh .clipforge/*`.

The speech and detection weights live under `.cache/clipforge/`. Ollama stores its weights in `~/.ollama/models/` by default. These replaceable caches are separate from the library. Browser downloads live wherever you saved them.

Run from the repository root. This creates a new backup in your home folder and compares its contents before starting again. Keep a second copy on a private disk for protection against disk failure.

```sh
(
  set -eu
  ./clipforge stop
  saved=$(mktemp -d "$HOME/ClipForge-backup.XXXXXX")
  echo "Backup folder is $saved"
  cp -Rp .clipforge "$saved/library"
  diff -qr .clipforge "$saved/library"
  ./clipforge
)
```

To restore, replace the example folder name with your backup path. Use only a trusted backup. The commands keep the current library in a separate folder in your home directory. If a copy or comparison fails, leave the app stopped and keep both copies.

```sh
(
  set -eu
  saved="$HOME/ClipForge-backup.REPLACE"
  test -d "$saved/library/uploads" && test -d "$saved/library/output" || exit 1
  ./clipforge stop
  if test -d .clipforge; then
    previous=$(mktemp -d "$HOME/ClipForge-previous.XXXXXX")
    echo "Previous library is $previous/library"
    mv .clipforge "$previous/library"
  fi
  cp -Rp "$saved/library" .clipforge
  diff -qr .clipforge "$saved/library"
  ./clipforge
)
```

Open a saved project and play an export before retiring the previous copy. Never add media or backups to Git.

## Troubleshooting

| Symptom | Action |
|---|---|
| Docker unavailable or remote context rejected | Start Docker Desktop. Inspect `docker context ls` and choose the local Docker Desktop context. Clear any remote DOCKER_HOST and DOCKER_CONTEXT overrides in your shell. |
| Cannot reach the local model | Check `./clipforge status`, `ollama list` and the native log. Check for an existing service on port 11434. Restart Docker Desktop if the studio cannot resolve the host. |
| Port 5175 occupied | Check `docker ps` and `lsof -nP -iTCP:5175`. Stop the conflicting app if it is yours, then relaunch. |
| Setup download or digest error | Check disk space and internet access, then rerun the launcher. Keep the checksum checks enabled. |
| YouTube import failed | Check the video link, connection, duration and size. YouTube may restrict downloads or have no compatible streams. For your own videos, you can also download from YouTube Studio and use Upload file. |
| Project failed or interrupted | Read the project message and `./clipforge logs`. Check free space and Docker memory. Use Retry after fixing the cause. For unusable footage, start a new project with clear speech and a working audio track. |
| Old UI after source changes | Run `./clipforge rebuild` and refresh the browser. Check both services with `./clipforge status`. |

Logs may include file names and transcript details. Keep them private.

## Updating the local fork

Work on `codex/clipforge-local`. Review `git status -sb`, stage the intended files and commit locally. The configured `origin` points to the GitHub fork. Only push there if you want to share the branch. A local commit leaves the fork on GitHub and the original OpenShorts project untouched. Keep private media, reports and models out of commits.

Back up the library, record `git rev-parse HEAD` and check for uncommitted changes. Stop the app. Review updates in a separate local branch created from `codex/clipforge-local`. For upstream changes, use a reviewed copy of mutonby/openshorts and compare it with the [baseline](REPOSITORY_AUDIT.md). Check upload restrictions, persistence, the Docker build and licenses before merging. The launcher never pulls Git changes.

Run `./clipforge rebuild` from the updated branch and repeat the [smoke test](TESTING.md). If an update fails, stop it, return to the known working branch, rebuild and restore the pre-update library if the files changed.
