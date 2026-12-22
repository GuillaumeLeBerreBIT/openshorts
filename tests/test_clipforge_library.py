"""Public contract for the personal profile, using an existing on-disk project."""
import io
import json
import uuid
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app
from clipforge_library import install


@pytest.fixture
def library(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIPFORGE", "1")
    ident = str(uuid.uuid4())
    folder = tmp_path / ident
    folder.mkdir()
    record = {"project_name": "Studio", "acknowledged": True, "rights_basis": "own",
              "job_id": ident, "status": "completed"}
    (folder / ".clipforge.json").write_text(json.dumps(record))
    clips = [{"video_title_for_youtube_short": name} for name in ("First", "Second")]
    (folder / "video_metadata.json").write_text(json.dumps({"shorts": clips}))
    for i in (1, 2):
        (folder / f"video_clip_{i}.mp4").write_bytes(bytes([i]))
    (folder / "subtitled_123_video_clip_1.mp4").write_bytes(b"edited")
    monkeypatch.setattr(app, "OUTPUT_DIR", str(tmp_path))
    monkeypatch.setattr(app, "jobs", {})
    app._recover_jobs_from_disk()
    api = FastAPI()
    api.add_api_route("/api/status/{job_id}", app.get_status)
    install(api, app)
    return TestClient(api, base_url="http://localhost:5175"), f"/api/clipforge/projects/{ident}", folder


def test_private_profile_rejects_foreign_pages_and_unrelated_apis(library):
    client, url, _ = library
    assert client.get(url + "/clips/0", headers={"Origin": "https://other.invalid"}).status_code == 403
    assert client.get(url + "/clips/0", headers={"Host": "other.invalid"}).status_code == 403
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/videos/" + url.split("/")[-1] + "/.clipforge.json").status_code == 404


def test_current_render_named_download_selection_and_delete(library):
    client, url, folder = library
    first = url + "/clips/0"
    assert client.patch(first, json={"title": "A / good title"}).is_success
    video = client.get(first)
    assert video.content == b"edited"
    assert "Studio-01-A-good-title.mp4" in video.headers["content-disposition"]
    archive = client.get(url + "/export?indices=1")
    with zipfile.ZipFile(io.BytesIO(archive.content)) as bundle:
        assert bundle.namelist() == ["Studio-02-Second.mp4"]
        assert bundle.read(bundle.namelist()[0]) == bytes([2])
    assert client.delete(first).is_success
    assert client.get(first).status_code == 404
    assert not list(folder.glob("*clip_1.mp4"))
    assert client.get(url + "/clips/1").content == bytes([2])


def test_recovery_keeps_edits_and_never_resurrects_missing_clips(library, monkeypatch):
    client, url, folder = library
    assert client.patch(url + "/clips/1", json={"title": "Keep me"}).is_success
    assert client.delete(url + "/clips/0").is_success

    # Restart with just the persisted files, including a stale render.
    (folder / "video_clip_1.mp4").write_bytes(b"stale")
    monkeypatch.setattr(app, "jobs", {})
    app._recover_jobs_from_disk()
    clips = client.get("/api/status/" + folder.name).json()["result"]["clips"]
    assert clips[0]["deleted"] and not clips[0]["video_url"]
    assert clips[1]["video_title_for_youtube_short"] == "Keep me"
    assert clips[1]["bytes"] == 1
    assert client.get(url + "/clips/0").status_code == 404
    assert client.get(url + "/clips/1").content == bytes([2])


def test_youtube_report_uses_current_cut_stays_private_and_preserves_edits(library, monkeypatch):
    import llm_backend
    client, base, folder = library
    url = base + "/clips/0/youtube"
    project = folder / ".clipforge.json"
    project.write_text(json.dumps({**json.loads(project.read_text()), "creator": "Match review",
                                   "reference_url": "https://youtu.be/abcd1234XYZ?si=private",
                                   "notes": "private evidence", "game": "league"}))
    metadata = folder / "video_metadata.json"
    data = json.loads(metadata.read_text())
    data["shorts"][0].update(start=0, end=3, recipe={"segments": [{"start": 2, "end": 3}]})
    data["transcript"] = {"segments": [{"words": [dict(start=0, end=1, word="Unrelated"),
                                                     dict(start=2, end=3, word="Baron")]}]}
    metadata.write_text(json.dumps(data))
    prompts = []

    def generate(prompt, schema):
        prompts.append(prompt)
        return dict(title="How did they steal Baron?", description="Watch the steal.",
                    tags=["Baron", "baron", "League of Legends", "#Baron"]), None

    monkeypatch.setattr(llm_backend, "generate_json", generate)
    result = client.post(url)
    assert result.is_success
    report = result.json()
    assert "Baron" in prompts[0] and "Unrelated" not in prompts[0]
    assert report["tags"] == ["League of Legends", "Baron"]
    assert "Match review" in report["description"] and "abcd1234XYZ" in report["description"]
    assert "private" not in result.text and "private" not in prompts[0]
    edited = dict(report, title="Watch the Baron steal")
    assert client.put(url, json=edited).is_success
    assert client.post(url).json()["title"] == edited["title"]
    assert len(prompts) == 1
    assert client.put(url, json=dict(edited, tags=["bad tag " * 70])).status_code in (400, 422)
    assert client.put(url, json=dict(edited, title="x"*101)).status_code in (400, 422)
    data["shorts"][0]["caption_words"] = [dict(word="Edited line", start=0, end=1)]
    metadata.write_text(json.dumps(data))
    assert client.put(url, json=edited).status_code == 409
    assert client.post(url).is_success
    assert "Edited line" in prompts[-1] and "Baron" not in prompts[-1]
    assert client.delete(base + "/clips/0").is_success
    assert client.post(url).status_code == 404
    assert not list(folder.glob(".youtube-*.json"))


def test_youtube_report_still_works_when_local_model_is_offline(library, monkeypatch):
    import llm_backend
    client, base, folder = library

    def offline(*args):
        raise llm_backend.LocalModelError("Unavailable")

    monkeypatch.setattr(llm_backend, "generate_json", offline)
    response = client.post(base + "/clips/0/youtube")
    assert response.is_success and response.json()["title"] == "First"
    assert response.json()["method"] == "basic"
    assert client.post(base + "/clips/0/youtube", headers={"Origin": "https://outside.invalid"}).status_code == 403


def test_upload_draft_protects_league_names_and_rejects_an_invented_score(monkeypatch):
    import clipforge_reports as reports
    import llm_backend
    monkeypatch.setenv("CLIPFORGE", "1")
    project = dict(game="league", profile="gaming", project_name="Game review")
    data = {"shorts": [dict(start=1, end=4, video_title_for_youtube_short="Silas damage")],
            "transcript": {"segments": [{"words": [dict(start=1, end=2, word="Broken Blade on TP"),
                                                      dict(start=2, end=3, word="Silas uses Q")]}]}}
    info, credit, _ = reports.context(project, data, 0)
    def generate(prompt, schema):
        assert "BrokenBlade on TP" in prompt and "Sylas uses Q" in prompt
        return dict(title="Wins 3-0", description="Wow", tags=["Win"]), None
    monkeypatch.setattr(llm_backend, "generate_json", generate)
    result = reports.generate(info, credit)
    assert result["method"] == "basic" and "3-0" not in result["title"]
    assert result["title"] == "Sylas damage"


def test_youtube_tags_are_grounded_in_this_clip(monkeypatch):
    import clipforge_reports as reports
    import llm_backend
    monkeypatch.setenv("CLIPFORGE", "1")
    info = dict(game="League of Legends", category="gaming", project="Fnatic vs G2",
                transcript="Noah dashes over the wall.", clip_title="The dash")
    def generate(prompt, schema):
        assert "Sylas" not in prompt
        return dict(title="Noah dashes over the wall", description="Watch Noah's dash.",
                    tags=["LeagueOfLegends", "Sylas", "G2", "Noah", "Warwick", "Fnatic"]), None
    monkeypatch.setattr(llm_backend, "generate_json", generate)
    result = reports.generate(info, "")
    assert result["tags"] == ["League of Legends", "G2", "Noah", "Fnatic"]
