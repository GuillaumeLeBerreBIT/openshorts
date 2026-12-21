# Verification

## YouTube source extension

The updated Python regression suite passed 3,103 tests with 203 skips. All 57 ClipForge tests passed in the studio image with networking disabled. Dashboard lint and the ClipForge build passed with a bundle size warning. All six browser tests passed.

The API tests cover a single authorised import, invalid hosts, ambiguous sources, rejected permission, oversized files, partial download cleanup and duplicate submissions. The download fixture substitutes local media at the downloader boundary. A separate offline run used the installed yt-dlp with simulated YouTube metadata and a loopback media server. The downloaded MP4 matched the synthetic source byte for byte. The running studio also rejected a playlist link and returned to Upload file mode in Chrome.

A live YouTube download was not tested. To check one, select **YouTube** and use a speech recording you are permitted to download and reuse. Confirm the source and permissions, generate clips, and check the saved source and transcript. Restart the studio and check that editing still works from the local copy. YouTube access and available formats can change independently of the app.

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
import sys
sys.path.append("/host-tests")
import pytest
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider",
    "/checks/test_clipforge_selection.py", "/checks/test_clipforge_library.py",
    "/checks/test_clipforge_intake.py"]))'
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
