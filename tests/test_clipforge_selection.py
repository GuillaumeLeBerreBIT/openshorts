"""ClipForge's public model API contract, with an in-process Ollama endpoint."""
import json

import httpx
import pytest

import gemini_worker
import llm_backend


@pytest.fixture
def clipforge(monkeypatch):
    monkeypatch.setenv("CLIPFORGE", "1")
    monkeypatch.setenv("LLM_BASE_URL", "http://ollama:11434/v1")
    monkeypatch.setenv("LLM_MODEL", "qwen2.5:3b")
    monkeypatch.delenv("CLIPFORGE_INSTRUCTIONS", raising=False)


def serve(monkeypatch, handler):
    monkeypatch.setattr(httpx.Client, "send", lambda self, request, **kwargs: handler(request))


def completion(content):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


@pytest.mark.parametrize("schema,key", [
    (gemini_worker.ScoreResponse, "windows"),
    (gemini_worker.DetailResponse, "shorts"),
])
def test_guidance_reaches_both_selection_passes(clipforge, monkeypatch, schema, key):
    guidance = 'Find the guest’s "aha" moment.\nFocus on {robots}.'
    monkeypatch.setenv("CLIPFORGE_INSTRUCTIONS", guidance)

    def ollama(request):
        body = json.loads(request.content)
        assert body["model"] == "qwen2.5:3b"
        prompt = body["messages"][-1]["content"]
        assert json.dumps(guidance, ensure_ascii=False) in prompt
        assert "self-contained" in prompt
        assert "original selection prompt" in prompt
        return completion(json.dumps({key: []}))

    serve(monkeypatch, ollama)
    llm_backend.generate_json("original selection prompt", schema)


def test_blank_guidance_preserves_upstream_prompt(clipforge, monkeypatch):
    monkeypatch.setenv("CLIPFORGE_INSTRUCTIONS", "   ")

    def ollama(request):
        assert json.loads(request.content)["messages"][-1]["content"] == "original prompt"
        return completion('{"windows": []}')

    serve(monkeypatch, ollama)
    llm_backend.generate_json("original prompt", gemini_worker.ScoreResponse)


def test_overlong_guidance_rejected_before_submission(clipforge, monkeypatch):
    monkeypatch.setenv("CLIPFORGE_INSTRUCTIONS", "x" * 501)
    serve(monkeypatch, lambda request: pytest.fail("submitted excessive instructions"))
    with pytest.raises(ValueError, match="500"):
        llm_backend.generate_json("prompt", gemini_worker.ScoreResponse)


@pytest.mark.parametrize("setting,value", [
    ("LLM_BASE_URL", "https://example.net/v1"),
    ("LLM_BASE_URL", "http://ollama:11434@elsewhere.test/v1"),
    ("LLM_BASE_URL", ""),
    ("LLM_MODEL", "qwen3:cloud"),
    ("LLM_MODEL", "gpt-oss:120b-cloud"),
])
def test_local_selection_refuses_offsite_processing(clipforge, monkeypatch, setting, value):
    monkeypatch.setenv(setting, value)
    serve(monkeypatch, lambda request: pytest.fail("submitted private transcript"))
    assert not llm_backend.active()
    with pytest.raises(RuntimeError, match="local Ollama"):
        llm_backend.generate_json("unpublished interview", gemini_worker.ScoreResponse)


@pytest.mark.parametrize("response", [
    httpx.Response(404, text="unpublished transcript"),
    completion('{"windows":[{"id":"unpublished transcript"}]}'),
    completion("unpublished transcript"),
])
def test_local_error_does_not_repeat_model_output(clipforge, monkeypatch, response):
    serve(monkeypatch, lambda request: response)
    with pytest.raises(RuntimeError, match="Ollama") as error:
        llm_backend.generate_json("prompt", gemini_worker.ScoreResponse)
    assert "unpublished" not in str(error.value)


def test_inherited_provider_settings_cannot_override_local_mode(clipforge, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_API_KEY", "sensitive-key")
    monkeypatch.delenv("LLM_MODEL")

    def ollama(request):
        assert request.headers["authorization"] == "Bearer ollama"
        assert json.loads(request.content)["model"] == "qwen2.5:3b"
        return completion('{"windows": []}')

    serve(monkeypatch, ollama)
    assert llm_backend.active()
    llm_backend.generate_json("prompt", gemini_worker.ScoreResponse)


def test_silent_video_never_falls_back_to_gemini(clipforge, monkeypatch):
    main = pytest.importorskip("main")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="speech"):
        main.get_visual_clips("silent.mp4", 60)


def test_missing_local_model_never_falls_back_to_gemini(clipforge, monkeypatch):
    main = pytest.importorskip("main")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_BASE_URL")
    with pytest.raises(RuntimeError, match="Ollama"):
        main.get_viral_clips({"language": "en", "segments": []}, 60)


def test_local_picker_keeps_valid_clip_when_top_proposal_is_outside_video(
        clipforge, monkeypatch, capsys):
    main = pytest.importorskip("main")
    monkeypatch.setenv("CLIP_TARGET_MIN", "1")
    monkeypatch.setenv("CLIP_TARGET_MAX", "1")
    monkeypatch.setenv("CLIP_MIN_SECONDS", "15")
    monkeypatch.setenv("CLIP_MAX_SECONDS", "30")
    monkeypatch.setenv("CLIPFORGE_INSTRUCTIONS", "Highlight the invention")
    transcript = {"language": "en", "segments": [
        {"start": 0, "end": 45, "text": "Unpublished interview."},
    ]}

    def ollama(request):
        prompt = json.loads(request.content)["messages"][-1]["content"]
        assert "Highlight the invention" in prompt
        assert "Unpublished interview." in prompt
        if "CANDIDATE_WINDOWS_JSON" not in prompt:
            return completion('{"windows": [{"id":"window_001","start":0,"end":45,'
                              '"score":86,"reason":"Interesting."}]}')
        clip = {"start": 2, "end": 23, "source_window_id": "window_001",
                "predicted_score": 86, "video_description_for_tiktok": "",
                "video_description_for_instagram": "", "video_title_for_youtube_short": "",
                "viral_hook_text": "The missing piece"}
        impossible = dict(clip, start=51, end=74, predicted_score=96)
        return completion(json.dumps({"shorts": [impossible, clip]}))

    serve(monkeypatch, ollama)
    result = main.get_viral_clips(transcript, 45)
    assert [(s["start"], s["end"]) for s in result["shorts"]] == [(2, 23)]
    logs = capsys.readouterr().out
    assert "Unpublished" not in logs and "The missing piece" not in logs


def test_picker_reports_missing_local_model_without_leaking_transcript(
        clipforge, monkeypatch, capsys):
    main = pytest.importorskip("main")
    serve(monkeypatch, lambda request: httpx.Response(404, text="unpublished transcript"))
    transcript = {"language": "en", "segments": [{"start": 0, "end": 45, "text": "private"}]}
    with pytest.raises(RuntimeError, match="Ollama.*installed") as error:
        main.get_viral_clips(transcript, 45)
    assert "unpublished" not in str(error.value) + capsys.readouterr().out


def test_suggested_hook_quotes_only_selected_words():
    from hook_grounding import local_excerpt
    transcript = {"segments": [{"words": [
        {"word": "Composting.", "start": 0, "end": 1},
        {"word": "Water", "start": 1, "end": 2},
        {"word": "deeply", "start": 2, "end": 3},
        {"word": "once", "start": 3, "end": 4},
        {"word": "a", "start": 4, "end": 5},
        {"word": "week.", "start": 5, "end": 6},
        {"word": "Tomatoes.", "start": 6, "end": 7},
    ]}]}
    assert local_excerpt(transcript, 1, 6, "Try composting!") == "Water deeply once a week."
    assert local_excerpt(transcript, 1, 6, "once a week") == "once a week"


def test_local_cut_prefers_complete_sentences_within_duration_limits():
    from clip_selection import snap_clip_to_words
    words = [{"w": text, "s": start, "e": end} for text, start, end in [
        ("Intro.", 0, 2), ("A", 2, 3), ("story", 3, 5), ("begins.", 5, 6),
        ("It", 6, 8), ("ends.", 8, 12), ("More", 12, 14), ("later.", 14, 17)
    ]]
    assert snap_clip_to_words(3, 14, words, 17, min_duration=9, max_duration=12,
                              prefer_sentences=True) == (2, 12)
