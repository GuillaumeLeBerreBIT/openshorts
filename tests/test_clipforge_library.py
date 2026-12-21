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
    ident = str(uuid.uuid4())
    folder = tmp_path / ident
    folder.mkdir()
    (folder / ".clipforge.json").write_text(json.dumps({"project_name": "Studio"}))
    clips = [{"video_title_for_youtube_short": name} for name in ("First", "Second")]
    (folder / "video_metadata.json").write_text(json.dumps({"shorts": clips}))
    for i in (1, 2):
        (folder / f"video_clip_{i}.mp4").write_bytes(bytes([i]))
    (folder / "subtitled_123_video_clip_1.mp4").write_bytes(b"edited")
    monkeypatch.setattr(app, "OUTPUT_DIR", str(tmp_path))
    monkeypatch.setattr(app, "jobs", {})
    app._recover_jobs_from_disk()
    api = FastAPI()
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
