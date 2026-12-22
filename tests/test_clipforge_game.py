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


def test_reaction_includes_earlier_play_through_commentary_dropout(monkeypatch):
    import numpy as np
    from clipforge_passages import Passage, _finalists
    import clipforge_game
    monkeypatch.setenv("CLIPFORGE", "1")
    monkeypatch.setenv("CLIPFORGE_PROFILE", "gaming")
    words = [Passage(t, t + .5, text) for t, text in [
        (2, "Earlier."), (12, "Watch"), (14, "the"), (15, "river."),
        (18, "She"), (19, "flashes"), (20, "over"), (21, "the"), (22, "wall."),
        (27, "Oh"), (28, "my"), (29, "god!"), (30, "What"), (31, "a"), (32, "play!"),
        (36, "They"), (37, "survived!"), (45, "Break."), (70, "Another.")]]
    alone = Passage(27, 49, "Oh my god! What a play! They survived! Break.")
    later = Passage(51, 74, "Next fight.")
    m, s = np.zeros(80), np.zeros(80)
    m[18:23], s[27:30] = 15, 11
    options, signals = clipforge_game.shortlist([alone, later], words, 80, 20, 35, 2, m, s, Passage)
    pair = next(x for x in options if "flashes" in x.text and "play!" in x.text)
    assert 20 <= pair.end - pair.start <= 35 and pair.start <= 15
    assert 18 <= signals[pair]["peak"] <= 22 and signals[pair]["reaction"] >= 27
    ranked = [(92, "a", alone), (80, "b", pair), (75, "c", later)]
    result = _finalists(ranked, 2, dict(a="Reaction", b="Play", c="Later"), "", signals)
    assert {p for _, _, p in result} == {pair, later}
    assert sorted(s for s, _, _ in result) == [75, 80]


def test_analysis_keeps_the_short_explanation_after_a_statistic(monkeypatch):
    import numpy as np
    from clipforge_passages import Passage
    import clipforge_game
    monkeypatch.setenv("CLIPFORGE", "1")
    monkeypatch.setenv("CLIPFORGE_PROFILE", "esports")
    words = [Passage(t, t + .5, text) for t, text in [
        (0, "Damage"), (18, "is"), (19, "20"), (20, "plus"), (21, "30."),
        (22, "So"), (23, "that's"), (24, "50"), (25, "damage."), (26, "Next.")]]
    start = Passage(0, 21.7, "Damage is 20 plus 30.")
    opts, _ = clipforge_game.shortlist([start], words, 28, 20, 27, 1, np.zeros(28), np.zeros(28), Passage)
    assert opts[0].text.endswith("50 damage.")
    assert 25.5 <= opts[0].end < 26


def test_unrelated_reaction_cannot_pull_an_old_play_into_a_new_clip(monkeypatch):
    import numpy as np
    from clipforge_passages import Passage
    import clipforge_game
    monkeypatch.setenv("CLIPFORGE", "1")
    monkeypatch.setenv("CLIPFORGE_PROFILE", "gaming")
    words = [Passage(t, t + .5, text) for t, text in
             [(0, "Watch."), (6, "Dashes"), (8, "forward."), (40, "What"), (41, "a"), (42, "play!")]]
    _, signals = clipforge_game.shortlist([], words, 60, 10, 45, 1, np.ones(60)*12, np.ones(60), Passage)
    assert not any("action" in s for s in signals.values())
