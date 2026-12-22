"""Public selection behavior with only the local Ollama HTTP call substituted."""
import json

import httpx
import pytest


@pytest.fixture
def settings(monkeypatch):
    for key, value in dict(CLIPFORGE="1", LLM_BASE_URL="http://host.docker.internal:11434/v1",
                           CLIP_MIN_SECONDS="20", CLIP_MAX_SECONDS="35", CLIP_TARGET_MAX="2",
                           CLIP_TARGET_MIN="2", CLIPFORGE_INSTRUCTIONS="Focus on discoveries").items():
        monkeypatch.setenv(key, value)


def test_selects_two_complete_stories_and_never_uses_model_times(settings, monkeypatch):
    from clipforge_passages import select
    transcript = {"segments": [
        {"start": i * 10, "end": i * 10 + 9.8, "text": text}
        for i, text in enumerate(["Welcome back.", "Our sponsor.", "Subscribe now.",
                                   "A big discovery.", "It was red.", "That mattered.",
                                   "The second discovery.", "It was blue.", "That mattered too."])]}

    def rank(self, request, **kwargs):
        prompt = json.loads(request.content)["messages"][-1]["content"]
        assert "Focus on discoveries" in prompt
        options = json.loads(prompt.split("PASSAGES_JSON\n")[-1])
        picks = [{"id": "invalid", "score": 100}]
        for opt in options:
            score = 95 if opt["text"].startswith(("A big", "The second")) else 5
            picks.append({"id": opt["id"], "score": score, "start": -90, "end": 999})
        picks.append(picks[1])
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"ratings": picks})}}]})

    monkeypatch.setattr(httpx.Client, "send", rank)
    clips = select(transcript, 90)["shorts"]
    assert sorted((c["start"], c["end"]) for c in clips) == [(30, 59.8), (60, 89.8)]
    assert len({c["source_window_id"] for c in clips}) == 2


def test_natural_pause_preserves_story_instead_of_crossing_into_ad(settings):
    from clipforge_passages import candidates
    segments = [{"start": i * 6, "end": i * 6 + (5.2 if i % 3 == 2 else 5.9),
                 "text": f"Part {i}."} for i in range(9)]
    items = candidates({"segments": segments}, 54, 12, 24, 2)
    assert [(item.start, item.end) for item in items] == [(0, 17.2), (18, 35.2), (36, 53.2)]


def test_long_show_keeps_context_bounded_and_ranks_across_all_batches(settings, monkeypatch):
    from clipforge_passages import select
    transcript = {"segments": [
        {"start": i * 25, "end": i * 25 + 23, "text": f"Example {i}."} for i in range(72)
    ]}
    seen = set()

    def rank(self, request, **kwargs):
        prompt = json.loads(request.content)["messages"][-1]["content"]
        options = json.loads(prompt.split("PASSAGES_JSON\n")[-1])
        assert len(options) <= 12
        picks = []
        for option in options:
            seen.add(option["text"])
            score = 99 if option["text"] in ("Example 1.", "Example 71.") else 65
            picks.append({"id": option["id"], "score": score})
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"ratings": picks})}}]})

    monkeypatch.setattr(httpx.Client, "send", rank)
    clips = select(transcript, 1800)["shorts"]
    assert len(seen) == 72
    assert {c["start"] for c in clips} == {25, 1775}


def test_incomplete_or_unusable_ratings_do_not_pad_the_result(settings, monkeypatch):
    from clipforge_passages import select
    from llm_backend import LocalModelError

    def rank(self, request, **kwargs):
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"ratings": [
            {"id": "p1", "score": 999}, {"id": "p2", "score": 3}, {"id": "p99", "score": 90}
        ]})}}]})

    monkeypatch.setattr(httpx.Client, "send", rank)
    with pytest.raises(LocalModelError, match="No suitable passages"):
        select({"segments": [{"start": 1, "end": 22, "text": "Welcome."},
                             {"start": 28, "end": 54, "text": "Sponsored."}]}, 60)


def test_cut_times_follow_whisper_words_even_when_segment_times_are_rounded(settings):
    from clipforge_passages import candidates
    words = [{"word": f"word{i}" + ("." if i % 20 == 19 else ""),
              "start": i + .25, "end": i + .90} for i in range(80)]
    options = candidates({"segments": [{"start": 0, "end": 81, "words": words}]}, 81, 15, 25, 3)
    assert [(p.start, p.end) for p in options] == [
        (.25, 19.9), (20.25, 39.9), (40.25, 59.9), (60.25, 79.9)]


def test_one_midpoint_pick_cannot_block_two_strong_disjoint_clips(settings, monkeypatch):
    from clipforge_passages import select
    transcript = {"segments": [{"start": i * 10, "end": i * 10 + 9.9, "text": f"Part {i}."}
                               for i in range(6)]}
    # A short tail after a gap prevents a full partition. The picker must
    # compare overlapping alternatives instead of using a clean partition.
    transcript["segments"].append({"start": 64, "end": 69, "text": "Goodbye."})

    def rank(self, request, **kwargs):
        options = json.loads(json.loads(request.content)["messages"][-1]["content"].split("PASSAGES_JSON\n")[-1])
        if json.loads(request.content)["response_format"]["json_schema"]["name"] == "headlines":
            return httpx.Response(200, json={"choices": [{"message": {"content": '{"questions":[]}'}}]})
        assert any(option["text"].startswith("Part 1.") for option in options)
        picks = [{"id": option["id"], "score": 99 if option["text"].startswith("Part 1.") else 90}
                 for option in options]
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"ratings": picks})}}]})

    monkeypatch.setattr(httpx.Client, "send", rank)
    clips = select(transcript, 69)["shorts"]
    assert sorted((c["start"], c["end"]) for c in clips) == [(0, 29.9), (30, 59.9)]


def test_short_closing_line_before_a_new_topic_does_not_hide_the_new_opening(settings):
    from clipforge_passages import candidates
    spans = [(0, 5, "Start with seeds."), (5, 10, "They grew in May."),
             (10, 15, "And the plants"), (15, 17, "finally flowered."),
             (17, 20, "Here is a compost trick."), (20, 23, "Use a bin."),
             (23, 31, "Keep it nearby.")]
    items = candidates({"segments": [dict(start=a, end=b, text=text) for a, b, text in spans]},
                       31, 10, 25, 2)
    assert any(p.start == 17 and p.end == 31 for p in items)


def test_complete_partition_avoids_repeating_the_same_story_to_the_model(settings):
    from clipforge_passages import candidates
    spans = [(0, 3), (3.4, 6), (6.6, 9.5), (10, 14), (14.5, 18),
             (18.5, 22.3), (22.9, 26.6), (26.6, 32.3), (32.3, 35),
             (35.2, 38), (38.4, 40), (40.5, 44), (44.5, 48), (48.5, 50)]
    transcript = {"segments": [dict(start=a, end=b, text=f"Part {i}.")
                               for i, (a, b) in enumerate(spans)]}
    items = candidates(transcript, 50, 10, 25, 2)
    assert [(p.start, p.end) for p in items] == [(0, 18), (18.5, 35), (35.2, 50)]


def test_short_payoff_after_a_breath_stays_with_its_story(settings):
    from clipforge_passages import candidates
    spans = [(0, 17.4, "Welcome back."), (18.5, 34.7, "We raised our prices."),
             (35.5, 39.7, "We finally made a profit."), (40.7, 57, "Moving on.")]
    transcript = {"segments": [dict(start=a, end=b, text=text) for a, b, text in spans]}
    options = candidates(transcript, 57, 10, 25, 2)
    assert [(p.start, p.end) for p in options] == [(0, 17.4), (18.5, 39.7), (40.7, 57)]


def test_distinct_stories_get_grounded_questions_and_keep_source_times(settings, monkeypatch):
    from clipforge_passages import select

    transcript = {"segments": [
        {"start": 0, "end": 23, "text": "Batteries store power until sunset."},
        {"start": 26, "end": 50, "text": "Solar cells work better in the cold."},
        {"start": 70, "end": 95, "text": "A greenhouse survived the frost."},
    ]}

    def respond(self, request, **kwargs):
        body = json.loads(request.content)
        schema = body["response_format"]["json_schema"]["name"]
        if schema != "interviewquestions":
            options = json.loads(body["messages"][-1]["content"].split("PASSAGES_JSON\n")[-1])
        if schema == "rankings":
            payload = {"ratings": [
                {"id": "p1", "score": 96, "topic": "Solar energy"},
                {"id": "p2", "score": 95, "topic": "Solar generation"},
                {"id": "p3", "score": 87, "topic": "Garden insulation"},
            ]}
        elif schema == "shortlist":
            payload = {"ids": ["p999", "p1"]}
        elif schema == "interviewquestions":
            payload = dict(question="What exploded?", shorter="Why?", specific="What happened?")
        else:
            assert len(options) == 1
            if options[0]["id"] == "p1":
                payload = dict(takeaway="Solar energy", question="Why did batteries explode?",
                               alternate="Why did 700 batteries explode?", simple="Can batteries store power?")
            else:
                payload = dict(takeaway="Garden", question="A greenhouse survived…",
                               alternate="Where is the ocean?", simple="Why did the greenhouse explode?")
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

    monkeypatch.setattr(httpx.Client, "send", respond)
    first, second = select(transcript, 95)["shorts"]
    assert (first["start"], first["end"]) == (0, 23)
    assert first["viral_hook_text"] == "Can batteries store power?"
    assert first["hook_source"] == "generated"
    assert (second["start"], second["end"]) == (70, 95)
    assert second["hook_source"] == "excerpt"
    assert second["viral_hook_text"] == "A greenhouse survived the frost."


def test_speech_cut_lands_inside_pause_even_when_whisper_joins_the_words(settings, monkeypatch, tmp_path):
    import shutil
    import wave

    import numpy as np
    from clipforge_passages import select

    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    # Speech continues 100ms past Whisper's estimated word end. The next
    # word timestamp includes this tail and the following 400ms of quiet.
    path = tmp_path / "source.wav"
    samples = np.full(44 * 8000, 8000, dtype="<i2")
    samples[int(21.1 * 8000):int(21.5 * 8000)] = 0
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, 8000, 0, "NONE", "NONE"))
        stream.writeframes(samples.tobytes())
    transcript = {"segments": [{"words": [
        {"word": "First", "start": 0, "end": 2},
        {"word": "story", "start": 2, "end": 21},
        {"word": "New", "start": 21, "end": 22},
        {"word": "story.", "start": 22, "end": 44},
    ]}]}

    def respond(self, request, **kwargs):
        payload = {"ratings": [{"id": "p1", "score": 90}, {"id": "p2", "score": 88}],
                   "questions": ["Why tell a story?"]}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

    monkeypatch.setattr(httpx.Client, "send", respond)
    first, second = select(transcript, 44, str(path))["shorts"]
    assert 21.1 < first["end"] <= second["start"] < 21.5
    assert first["start"] == 0 and second["end"] == 44
    assert all(20 <= row["end"] - row["start"] <= 35 for row in (first, second))


def test_retry_can_replace_an_unsupported_question_without_changing_the_cut(settings, monkeypatch):
    from clipforge_passages import select

    transcript = {"segments": [{"start": 2, "end": 28, "text": "Tea needs cool water."}]}

    def respond(self, request, **kwargs):
        body = json.loads(request.content)
        payload = {
            "rankings": {"ratings": [{"id": "p1", "score": 89, "topic": "Cool water"}]},
            "headlines": dict(takeaway="Water temperature", question="Can water melt steel?",
                              alternate="Why did the water explode?", simple="Water…"),
            "interviewquestions": dict(question="Why does tea need cool water?",
                                       shorter="What happened?", specific="Can water melt steel?"),
        }[body["response_format"]["json_schema"]["name"]]
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

    monkeypatch.setattr(httpx.Client, "send", respond)
    clip, = select(transcript, 30)["shorts"]
    assert clip["viral_hook_text"] == "Why does tea need cool water?"
    assert clip["hook_source"] == "generated"
    assert (clip["start"], clip["end"]) == (2, 28)


def test_complete_story_survives_when_both_halves_score_higher(settings, monkeypatch):
    """Only one slot remains for the overlapping variants of this story."""
    from clipforge_passages import select
    monkeypatch.setenv("CLIP_TARGET_MIN", "1")
    monkeypatch.setenv("CLIP_TARGET_MAX", "1")
    transcript = {"segments": [
        {"start": i * 10, "end": i * 10 + 9.9, "text": line}
        for i, line in enumerate(["Testing our first design.", "The camera stopped.",
                                  "Our lens cracked.", "We replaced the lens.",
                                  "The pictures came back.", "We went home."])]}
    transcript["segments"].append({"start": 64, "end": 69, "text": "Goodbye."})

    def respond(self, request, **kwargs):
        body = json.loads(request.content)
        schema = body["response_format"]["json_schema"]["name"]
        if schema == "rankings":
            options = json.loads(body["messages"][-1]["content"].split("PASSAGES_JSON\n")[-1])
            payload = {"ratings": [dict(id=o["id"], score=71 if "cracked" in o["text"]
                                        and "replaced" in o["text"] else 87) for o in options]}
        elif schema == "shortlist":
            options = json.loads(body["messages"][-1]["content"].split("PASSAGES_JSON\n")[-1])
            payload = {"ids": [o["id"] for o in options if "cracked" in o["text"]
                               and "replaced" in o["text"]]}
        else:
            payload = dict(takeaway="Lens", question="Why replace the lens?", alternate="", simple="")
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

    monkeypatch.setattr(httpx.Client, "send", respond)
    clip, = select(transcript, 69)["shorts"]
    assert clip["start"] <= 20 and clip["end"] >= 39.9


def test_hook_does_not_move_a_negative_claim_to_a_different_sentence():
    from clipforge_passages import _hook
    passage = "I repaired the motor. I couldn't replace the lights on the motor."
    assert not _hook("Why couldn't he repair the motor?", passage)
    assert _hook("Why couldn't he replace the lights?", passage)


def test_esports_picks_use_vision_audio_and_specific_vocabulary(settings, monkeypatch, tmp_path):
    import shutil
    import subprocess
    from clipforge_passages import select
    if not shutil.which("ffmpeg"):
        pytest.skip("Needs FFmpeg")
    monkeypatch.setenv("CLIPFORGE_PROFILE", "esports")
    monkeypatch.setenv("CLIPFORGE_GAME", "league")
    monkeypatch.setenv("CLIPFORGE_VOCABULARY", "Doran")
    video = tmp_path / "play.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=3:d=32",
                    "-f", "lavfi", "-i", "sine=frequency=200:duration=32", "-c:v", "mpeg4", str(video)], check=True)
    transcript = {"segments": [{"start": .5, "end": 31, "text": "Doran steals Baron for T1."}]}
    seen = []

    def respond(self, request, **kwargs):
        body = json.loads(request.content)
        assert request.url.host == "host.docker.internal"
        content = body["messages"][-1]["content"]
        if isinstance(content, list):
            assert any(x.get("image_url", {}).get("url", "").startswith("data:image/jpeg;base64,") for x in content)
            prompt = content[0]["text"]
            assert "Doran" in prompt and "League of Legends" in prompt and "esports" in prompt
            seen.append(True)
            schema = body["response_format"]["json_schema"]["schema"]
            assert schema["required"] == ["p1"]
            payload = {"p1": {"score": 94, "topic": "Baron steal"}}
        else:
            assert "podcast" not in content.lower()
            payload = dict(takeaway="Baron", question="Who steals Baron for T1?", alternate="", simple="")
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

    monkeypatch.setattr(httpx.Client, "send", respond)
    clip, = select(transcript, 32, str(video))["shorts"]
    assert seen and clip["signals"]["vision"]
    assert 20 <= clip["end"] - clip["start"] <= 32
    assert clip["viral_hook_text"] == "Who steals Baron for T1?"


def test_game_without_speech_can_recover_from_invalid_vision_ratings(settings, monkeypatch):
    import numpy as np
    import clipforge_game
    import clipforge_speech
    from clipforge_passages import select
    monkeypatch.setenv("CLIPFORGE_PROFILE", "gaming")
    monkeypatch.setattr(clipforge_speech, "levels", lambda path: np.zeros(1500))
    monkeypatch.setattr(clipforge_game, "activity", lambda *args: (np.ones(30), np.zeros(30)))

    def evidence(path, p, metrics):
        metrics["ocr"] = "DOUBLE KILL"
        return "ZmFrZQ=="

    monkeypatch.setattr(clipforge_game, "evidence", evidence)
    attempts = []

    def respond(self, request, **kwargs):
        content = json.loads(request.content)["messages"][-1]["content"]
        attempts.append(type(content))
        if isinstance(content, list):
            payload = {"ratings": "invalid"}
        else:
            option, = json.loads(content.split("PASSAGES_JSON\n")[-1])
            assert "image_number" not in option
            assert not option["observations"]["vision"]
            assert option["observations"]["ocr"] == "DOUBLE KILL"
            payload = {option["id"]: {"score": 85, "topic": "Double kill"}}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

    monkeypatch.setattr(httpx.Client, "send", respond)
    clip, = select({"segments": []}, 30, "game.mp4")["shorts"]
    assert attempts == [list, str]
    assert not clip["signals"]["vision"]
    assert clip["viral_hook_text"] == "Double kill"


def test_game_hook_does_not_assign_a_later_play_to_a_different_champion(settings, monkeypatch):
    from clipforge_passages import _hook
    monkeypatch.setenv("CLIPFORGE_PROFILE", "esports")
    monkeypatch.setenv("CLIPFORGE_GAME", "league")
    source = ("They can still land on Syndra, they can still land on a counter, "
              "make the enemy force to counter Anivia. What do you think about going "
              "Naafiri instead of Lee here? Just pick whatever he feels the most comfortable "
              "on, but his Lee was simply not good enough. Lee is one of those champs. "
              "It needs to be good enough. It's a skill check to the max.")
    assert not _hook("Syndra: A skill check?", source)
    assert _hook("Is Lee a skill check?", source)
    assert not _hook("Is G2 a skill check?", source)


def test_game_hook_cannot_claim_a_win_when_the_team_is_losing(settings, monkeypatch):
    from clipforge_passages import _hook
    monkeypatch.setenv("CLIPFORGE_PROFILE", "gaming")
    source = "Caps is saying the game is lost, I need kills now."
    assert not _hook("How did Caps win the game?", source)
    assert _hook("Why does Caps need kills?", source)
