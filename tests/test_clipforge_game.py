"""Inspect a delivered portrait rather than the FFmpeg command."""
import shutil
import subprocess

import pytest


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg needed")
def test_game_export_retains_both_edges_and_adds_a_separate_camera(tmp_path):
    import cv2
    from clipforge_game import render
    import layout_ranges
    src = str(tmp_path / "source.mp4")
    out = str(tmp_path / "short.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "color=black:s=640x360:r=2:d=1,drawbox=x=0:y=0:w=160:h=90:c=red:t=fill,"
                    "drawbox=x=570:y=0:w=70:h=360:c=blue:t=fill", "-c:v", "mpeg4", src], check=True)
    assert render(src, out, "top-left")
    video = cv2.VideoCapture(out)
    ok, frame = video.read()
    video.release()
    assert ok and frame.shape[:2] == (1920, 1080)
    assert frame[280, 540, 2] > 170
    assert frame[1030, 1050, 0] > 170
    assert frame[800, 30, 2] > 170
    assert layout_ranges.read(out)[0]["layout"] == "inset"
