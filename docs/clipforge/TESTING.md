# Verification

## Manual upload reports

The host suite passed 3,140 tests with 207 skipped. The rebuilt image passed 169 targeted tests without network access. Dashboard lint, production build and nine browser tests passed. Cases cover stale cuts, edited words, private notes, unsupported numbers, tag filtering, offline fallback, deletion, copying and text downloads.

The six League clips from the replay below produced five Gemma drafts and one basic draft. A model draft attributed Noah’s dash to Caps. The fallback copied garbled commentary about a gold lead. Review the text even when the fields pass validation.

After editing and saving all six reports, the Mac launcher stopped the idle studio and its managed Ollama service, then started both and opened the studio. Chrome loaded the three Gaming reports at 1,240 pixels and the three Esports reports at 390 pixels. Each TXT matched all three saved fields. The private combined report and editing notes are in `.clipforge/reviews/league-gaming-v2/YouTube-reports.txt` on the test Mac. No upload was attempted.

## Play and reaction replay

The host suite passed 3,136 tests with 207 skipped. All 165 targeted tests passed in the rebuilt Docker image with networking disabled. Cases cover a reaction after missing commentary, an unrelated later shout, numeric conclusions, duplicated words across an audio window, short final windows, number preservation and interrupted clauses.

The local replays used byte-identical copies of the two recordings below, their original first-pass Whisper transcripts, the same profiles, briefs and three 20–45 second targets. The old projects stayed intact. Each run repeated motion and audio analysis, frame sampling, OCR, Gemma ranking, caption verification and rendering. After the first co-stream export missed the caster’s line, the final caption check used the original transcript and the selected cuts again with a revised downmix for recognition gaps. The two changed exports were re-rendered from their clean portrait layers. The selection times and opening text stayed fixed.

| Highlight | Previous source time | New source time | Listening check |
|---|---|---|---|
| Fnatic vs G2, Noah’s dash | 08:32.76–08:54.57 | 08:04.13–08:48.86 | The first pick now contains the dash around 08:11, the caster’s call and Caedrel’s response. The initial shortlist lacked the dash entirely. |
| Fnatic vs G2, gold lead | 02:06.79–02:31.68 | 02:06.79–02:31.68 | The new captions recover one mention of the gold lead. Two others remain inaccurate. |
| HLE vs G2, Sylas damage | 14:50.29–15:14.86 | 14:54.79–15:20.00 | The speaker gives the 80 damage total before the cut ends. Sylas and Q still need spelling checks. |

The other three new picks cover the later Baron fight, Warwick and Cassiopeia. These replaced earlier selections. The online sources are linked below. The private comparison in `.clipforge/reviews/league-gaming-v2/Compare.html` pairs actual MP4 exports and shows the old and new transcripts over the same source intervals. The separate reviewed MP4 and SRT for Noah use manually timed captions and a revised title. The automatic output recovers “Noah has died” and G2 but still mishears “yet again” and the series score.

Each new download matched its corresponding render byte for byte and decoded as 1080 × 1920 H.264 with AAC audio. Chrome played all six pairs and their jump controls at widths of 1,250 and 390 pixels. Synchronised playback uses the shared source interval when there is one. The local ZIP passed an integrity check.

## League of Legends

The host suite passed 3,129 tests with 207 skipped. All 158 targeted tests passed inside the rebuilt image with networking disabled. Eight dashboard tests passed in Chrome. The live studio also restored the projects after a rebuild. A new form defaulted to Gaming and League. Loading an Esports profile copied the vocabulary without selecting a source or confirming permission.

For this check, paste each YouTube URL in a separate project. The watch pages listed Creative Commons Attribution at the time of testing. Both videos are from YamatoCannon Clips. Keep the creator and source link in the project notes and check the rights to underlying footage independently before any publication. Choose League of Legends, Auto, three clips, 20–45 seconds, captions and opening titles. These observations describe the saved test runs. A new model response or revised picker may give different cuts.

| Source and profile | Automatic starts | Observations |
|---|---|---|
| [HLE vs G2 review](https://www.youtube.com/watch?v=RrsPM2uDYos) · Esports analysis | 04:16, 14:50, 16:10 | The single camera stayed above the draft screen. The second clip ended after 25 and 55, just before the speaker gave the 80 damage total. The third hook confused Syndra and Lee Sin. |
| [Fnatic vs G2 with Caedrel](https://www.youtube.com/watch?v=FzYcoy48OlQ) · Gaming | 00:02, 08:32, 02:06 | Both reaction panels and the full HUD were visible. The second selection captured the reaction after Noah’s dash. The first hook implied a win and some overlapping commentary produced incorrect captions. |

One batch in the draft review used the text fallback. In the first co-stream attempt, the local model repeatedly exhausted its generation budget and the fallback failed validation. After constraining ratings to one entry per candidate, Retry reused the 37 transcript segments. Gemma processed all five batches with images. All six selected clips across the two videos reported visual evidence. The browser downloads matched the rendered files byte for byte and decoded as 1080 × 1920 H.264 with AAC.

The six original exports predate some of the title and spelling safeguards. Regression cases cover missing vision, silent gameplay, explicit word corrections, a claim of victory and a champion mentioned well before the action. In a separate local comparison, manual edits retained the Sylas total and the play leading into Caedrel’s reaction. These examples demonstrate editing choices and do not count as automatic picks. Inspect timestamps, titles and names on every export. Footage, the comparison player and test projects stay outside Git.

## Complete stories, camera cuts and English captions

The earlier podcast host suite passed 3,124 tests with 204 skipped. All 150 ClipForge, active speaker, split layout and reframe v2 tests passed in the rebuilt studio image with networking disabled. Cases include a complete story ranked below both of its halves, a misleading negative question, a listener reaction and an uncertain two-word phrase followed by a filler that the second model omitted.

Using the podcast and brief below, the normalised media, instructions and clip settings matched the previous run. In a replay of the previous ratings, the two halves each scored 85 and the complete story scored 70. Overlap filtering had removed the full passage before the final comparison. With the new picker both fresh runs included the frostbite example at 47.53–73.47 seconds. It replaced the mystery clip. The other cuts kept the same times. The final question asked why the writer amputated the character’s fingers. An intermediate version had reversed that claim.

For a camera check independent of ranking, render the previous monologues at 211.99–239.03 and 304.83–332.52 seconds. Compare the crop with the source at odd seconds beginning one second into each clip, stopping before the final partial second. The listener occupied 8 of 26 samples before and 0 of 26 after. The parenting clip kept the interviewer’s question and returned to Rucka for the punchline.

In the final work ethic export, pause 2.76 seconds in. The highlighted word changed from “AT” to “ETHIC”. A later “and a mortgage” still appears as “in a mortgage”. Inspect proper names and fast speech manually. These observations cover one recording. All three downloads matched the rendered files byte for byte and decoded as 1080 × 1920 H.264 with AAC audio.

## Earlier podcast editing check

The host regression run passed 3,117 tests with 204 skips. A network-disabled copy of the studio image passed all 143 cases in the ClipForge, active speaker, split layout and reframe v2 suites. These include a WAV with speech extending beyond a word timestamp, unsupported subjects in proposed hooks, repeated topics, quiet frames and a sustained change of speaker.

For a real recording, compare the [Backroom Comics Podcast interview with Greg Rucka](https://commons.wikimedia.org/wiki/File:Backroom_Comics_Podcast_-_Greg_Rucka_Interview_at_ECCC_2010_Part_1.webm) by Spencer Fornaciari, licensed under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Use the same file for each run. Request three vertical clips of 20–45 seconds with hooks and captions. Ask for self-contained stories about writing comics, with an engaging opening, sufficient context and a complete payoff. Skip introductions and housekeeping.

Both runs used Gemma 3 4B and identical normalised input bytes and Whisper word timings. The baseline offered 47 passages and used transcript quotes. The revised picker considered 57 passages and generated three questions. The Nightwing story started at 398.51 s instead of 394.00 s, removing an unrelated reply. The other selections covered work ethic and writing mysteries. The picker still missed the frostbite example around 00:47. The work ethic caption needs correction. These are observations from one interview, and the original model benchmark predates this change.

## Native Ollama and passage selection

The updated Python regression suite passed 3,113 tests with 203 skips. The isolated studio image passed all 67 ClipForge tests. Browser checks passed all six cases including display of the configured model. The dashboard build and lint checks passed. The large bundle warning remains.

The selector tests exercise invented IDs and timings, confusing sentence breaks, continuous speech, ads, invalid scores, a thirty-minute transcript and non-overlapping cuts. [The benchmark](BENCHMARK.md) measures selection with real local language models. A separate 50-second synthetic continuous recording went through Chrome, transcription, ranking, rendering and download. After correcting the passage boundaries the two selected sections began at the start of the watering and compost stories. FFmpeg decoded the downloaded portrait MP4 with sound.

For the final Mac check, the Docker studio used native Gemma 3 4B on a synthetic 103-second business interview. It selected both business stories (18.52–39.66 and 61.50–83.20 seconds). The first cut included the sentence about finally making a profit. Chrome saved the MP4, and FFmpeg decoded H.264 video at 1080 × 1920 with AAC audio. After the Finder stop and start shortcuts, the same download was byte-identical. Another ranking request from inside Docker succeeded and Ollama reported GPU execution. Both disposable projects were removed.

## YouTube source extension

The updated Python regression suite passed 3,103 tests with 203 skips. All 57 ClipForge tests passed in the studio image with networking disabled. Dashboard lint and the ClipForge build passed with a bundle size warning. All six browser tests passed.

The API tests cover a single authorised import, invalid hosts, ambiguous sources, rejected permission, oversized files, partial download cleanup and duplicate submissions. The download fixture substitutes local media at the downloader boundary. A separate offline run used the installed yt-dlp with simulated YouTube metadata and a loopback media server. The downloaded MP4 matched the synthetic source byte for byte. The running studio also rejected a playlist link and returned to Upload file mode in Chrome.

The original extension used fixtures. See the [League check](#league-of-legends) for live imports. To check another, select **YouTube** and use a speech recording you are permitted to download and reuse. Confirm the source and permissions, generate clips, and check the saved source and transcript. Restart the studio and check that editing still works from the local copy. YouTube access and available formats can change independently of the app.

## Initial local release on this Mac

| Check | Result |
|---|---|
| 01 · OpenShorts baseline at `96cc5ed` | Original Compose build and readiness passed. Python 3.11 ran 3,054 tests successfully with 195 skips. Dashboard lint, production build and Chrome smoke passed. The original engine produced two clips from synthetic speech in about 107 seconds with local models. |
| 01 · Local launch | Tested the stop shortcut, cold service start with cached models, repeated start using the Mac shortcut and HTTP readiness. Only 127.0.0.1:5175 was published. A remote Docker endpoint was rejected. |
| 02–06 · Python regression | 3,089 passed, 202 skipped, no failures. Optional service, native media and model dependencies affect skips. All 42 ClipForge cases passed separately inside the studio image with networking disabled. |
| 02–05 · Dashboard | Lint, upstream and personal builds, three upstream smoke routes and five ClipForge browser tests passed. The build reported bundle size and browser data warnings. |
| 03–04 · Processing and recovery | An authorised 50.26-second synthetic spoken video produced two portrait drafts. Refresh preserved the job. A fresh run after shutdown took about 126 seconds. The 380-pixel review page fit the viewport. |
| 05 · Editing and downloads | Reviewed the transcript, renamed a clip, changed the hook, trimmed to 2.54–11.86 seconds, re-rendered and applied Clean captions. Verified overlay frames, H.264 1080 × 1920 video (9.33 s) and AAC audio (9.30 s). A separate run with overlays disabled also produced playable media. |
| 06 · Backup and restore | Stopped services, copied and restored both projects, compared the library recursively and rebuilt. The restored MP4 matched byte for byte. Removing one clip preserved the sibling clip and the source. Removing one project left the other intact. |
| 06 · Final browser check | After restarting, Chrome downloaded a named 13.88-second H.264 MP4 with AAC audio and a ZIP with both clips. FFmpeg decoded the export and both archive entries passed integrity checks. Removed the test projects. |

These runs used short synthetic narration and a test pattern. Long interviews, multiple real speakers, noisy audio and other machines remain unmeasured. Model selection varies between runs. Check accuracy, timing and framing on your material.

## Automated checks

From the repository root, use a Python 3.11 virtual environment with the test dependencies in [CI](../../.github/workflows/ci.yml). FFmpeg and FFprobe on PATH enable real media cases. Use `-rs` for skip reasons.

```sh
.venv/bin/python -m pytest -q -rs tests/test_clipforge*.py
.venv/bin/python -m pytest tests -q -n 2 --dist loadfile
```

To repeat the isolated check after building the studio, use the same Python 3.11 environment with pytest installed. The host test packages are appended after the image dependencies. No library or model volume is writable in this test.

```sh
docker run --rm --network none \
  -v "$PWD/tests:/checks:ro" -v "$PWD/.cache/clipforge:/models:ro" \
  -v "$PWD/.venv/lib/python3.11/site-packages:/host-tests:ro" \
  -e YOLO_MODEL_PATH=/models/yolov8n.pt -e YOLO_OFFLINE=true \
  -e PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 clipforge-studio python -c '
import sys, glob
sys.path.append("/host-tests")
import pytest
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider",
    *sorted(glob.glob("/checks/test_clipforge*.py")),
    "/checks/test_active_speaker.py", "/checks/test_split_layout.py",
    "/checks/test_reframe_v2.py"]))'
```

The [browser tests](../../dashboard/scripts/clipforge.test.cjs) use fixture API responses. With Node 22, Chrome and a local Playwright installation with Chromium, run the following in a subshell. Set PLAYWRIGHT_MODULES to the directory containing the playwright package if it is outside dashboard/node_modules.

```sh
(
  set -e
  cd dashboard
  npm ci
  npm run lint
  npm run build
  CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" npm run smoke
  VITE_CLIPFORGE=1 npm run build
  NODE_PATH="${PLAYWRIGHT_MODULES:-$PWD/node_modules}" node scripts/clipforge.test.cjs
)
```

## Manual check with real services

1. Run `./clipforge`. Check `./clipforge status` and open [the studio](http://127.0.0.1:5175/).
2. Pick a disposable authorised recording with a minute of clear speech. Verify that submission requires a rights basis and confirmation. Enter an optional YouTube reference and select two 10–25 second clips.
3. Generate, reload and reopen the saved project. Check progress, speech, model suggestions and portrait playback. Reopen after editing a title, hook, boundary and captions. Check both the downloaded MP4 and a selected ZIP.
4. With FFmpeg tools installed, substitute the actual download names below. Check video dimensions, duration, audio and archive contents. Play through the cut to check sync.
5. Follow [backup and restore](OPERATIONS.md). Download the same clip and compare it with `cmp before.mp4 after.mp4`. Delete a disposable clip, restart and verify the other clip still plays. Remove only the test project.

```sh
ffprobe -v error -show_entries stream=codec_name,width,height,duration clip.mp4
ffmpeg -v error -i clip.mp4 -f null -
unzip -t clips.zip
```
