"""One authorised YouTube recording, staged for the same checks as a file upload."""
import asyncio
import os
from pathlib import Path
import signal
import tempfile

from fastapi import HTTPException


async def download(canonical_url, raw_path, limit):
    # The caller constructs the watch URL from a validated ID. Never accept a
    # generic URL, playlist, browser cookies, user config or external plugins.
    failed = "Could not import this video. Check the link and connection, or upload your authorised file."
    with tempfile.TemporaryDirectory(dir=os.path.dirname(raw_path)) as staging:
        target = Path(staging) / "recording.mp4"
        try:
            proc = await asyncio.create_subprocess_exec(
                "yt-dlp", "--ignore-config", "--no-plugin-dirs", "--no-remote-components",
                "--use-extractors", "youtube", "--no-playlist", "--no-cache-dir",
                "--socket-timeout", "20", "--retries", "2", "--no-progress",
                "--match-filters", "!is_live & duration > 0",
                "--max-filesize", str(limit), "--merge-output-format", "mp4",
                "--format", "bv[ext=mp4][height<=1080][protocol=https]+ba[ext=m4a][protocol=https]"
                            "/b[ext=mp4][height<=1080][protocol=https]",
                "--format-sort", "codec:h264", "--output", str(target), "--", canonical_url,
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            raise HTTPException(503, "YouTube import is unavailable. Rebuild ClipForge or upload a file.")
        try:
            await asyncio.wait_for(proc.wait(), timeout=1800)
        except asyncio.TimeoutError:
            raise HTTPException(504, "The download timed out. Try again or upload the original file.")
        finally:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                await proc.wait()
        if proc.returncode or not target.is_file() or not target.stat().st_size:
            raise HTTPException(422, failed)
        if target.stat().st_size > limit:
            raise HTTPException(413, "This video exceeds the upload limit. Try a smaller file.")
        os.replace(target, raw_path)
