"""Private project intake through the FastAPI endpoints."""
import asyncio
import shutil
import subprocess
import time
import uuid

import pytest
from fastapi.testclient import TestClient

import app

PROJECTS = "/api/clipforge/projects"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIPFORGE", "1")
    monkeypatch.chdir(tmp_path)
    for folder in ("uploads", "output"):
        (tmp_path / folder).mkdir()
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "job_queue", asyncio.PriorityQueue())
    # No lifespan here. Inspect queued jobs without launching a model.
    return TestClient(app.app)


def declaration(**changes):
    return {"project_name": "Studio", "rights_basis": "own", "acknowledged": "true",
            "submission_id": str(uuid.uuid4()), **changes}


def submit(client, data, name="studio.mp4", content=b"invalid"):
    return client.post("/api/process", data=data, files={"file": (name, content)})


@pytest.mark.parametrize("changes, name, reason", [
    ({"acknowledged": None}, "studio.mp4", "confirm"),
    ({"acknowledged": "false"}, "studio.mp4", "confirm"),
    ({"project_name": " "}, "studio.mp4", "name"),
    ({"rights_basis": None}, "studio.mp4", "basis"),
    ({"rights_basis": "maybe"}, "studio.mp4", "basis"),
    ({"submission_id": "../a"}, "studio.mp4", "submission"),
    ({"instructions": "x" * 501}, "studio.mp4", "instructions"),
    ({"url": "https://example.com"}, "studio.mp4", "upload"),
    ({"thumbnail_session_id": "other"}, "studio.mp4", "upload"),
    ({"upload_id": "other"}, "studio.mp4", "upload"),
    ({"webhook_url": "https://example.com"}, "studio.mp4", "upload"),
    ({"reference_url": "https://youtube.com.example.org/watch?v=abcdefghijk"}, "studio.mp4", "youtube"),
    ({"reference_url": "https://www.youtube.com/"}, "studio.mp4", "youtube"),
    ({}, "../private.mp4", "filename"),
    ({}, "test.exe", "filename"),
])
def test_refuse_before_processing(client, changes, name, reason):
    response = submit(client, declaration(**changes), name)
    assert response.status_code == 400
    assert reason in response.json()["detail"].lower()


@pytest.fixture
def video(tmp_path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("Needs FFmpeg and ffprobe")
    path = tmp_path / "studio.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=128x72:r=2:d=60",
                    "-c:v", "mpeg4", str(path)], check=True)
    return path.read_bytes()


def test_authorised_video_is_one_durable_project(client, video):
    data = declaration(description="Episode", creator="Alice", notes="Email",
                       reference_url="https://youtu.be/abcd1234XYZ", instructions="Focus on music.")
    start = time.time()
    response = submit(client, data, content=video)
    assert response.status_code == 200, response.text
    jid = response.json()["job_id"]
    assert submit(client, data, content=video).json()["job_id"] == jid
    project, = client.get(PROJECTS).json()
    assert project["job_id"] == jid and project["status"] == "queued"
    assert start <= project["created_at"] <= time.time()
    for key in ("project_name", "rights_basis", "creator", "description", "notes", "reference_url", "instructions"):
        assert project[key] == data[key]
    assert project["acknowledged"] is True
    assert client.get(f"/api/status/{jid}").json()["status"] == "queued"
    assert client.delete(f"{PROJECTS}/{jid}").status_code == 409
    assert client.post(f"{PROJECTS}/{jid}/retry").status_code == 409


def test_bad_media_never_becomes_a_project(client, video):
    assert submit(client, declaration()).status_code == 400
    assert client.get(PROJECTS).json() == []


def test_failed_project_survives_restart_retries_and_deletes_in_isolation(client, video, monkeypatch):

    def wait_failed(api, jid):
        for _ in range(100):
            project = next(p for p in api.get(PROJECTS).json() if p["job_id"] == jid)
            if project["status"] == "failed":
                assert project["error"]
                assert project["created_at"] <= project["started_at"] <= project["completed_at"]
                return
            time.sleep(.05)
        pytest.fail("No failure reported")

    # Run the real queue from an empty directory: it has no main.py, so the
    # child fails deterministically without making network or model calls.
    with client:
        jid = submit(client, declaration(), content=video).json()["job_id"]
        wait_failed(client, jid)
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "job_queue", asyncio.PriorityQueue())
    with TestClient(app.app) as restarted:
        assert restarted.get(f"/api/status/{jid}").json()["status"] == "failed"
        assert restarted.post(f"{PROJECTS}/{jid}/retry").json()["job_id"] == jid
        wait_failed(restarted, jid)
        other = submit(restarted, declaration(project_name="Other"), content=video).json()["job_id"]
        wait_failed(restarted, other)
        assert restarted.get(f"/api/source/{jid}").status_code == 200
        assert restarted.delete(f"{PROJECTS}/{jid}").status_code == 200
        assert restarted.get(f"/api/status/{jid}").status_code == 404
        assert restarted.get(f"/api/source/{jid}").status_code == 404
        assert restarted.get(f"/api/source/{other}").status_code == 200
        assert [p["job_id"] for p in restarted.get(PROJECTS).json()] == [other]


def test_project_endpoints_are_private_and_reject_url_payloads(client, monkeypatch):
    response = client.post("/api/process", json=declaration(url="https://youtu.be/abcd1234XYZ"))
    assert response.status_code == 400
    assert "upload" in response.json()["detail"].lower()
    monkeypatch.delenv("CLIPFORGE")
    assert client.get(PROJECTS).status_code == 404


def test_oversized_upload_is_rejected_without_leaving_a_project(client, monkeypatch):
    monkeypatch.setattr(app, "MAX_FILE_SIZE_MB", 1)
    response = submit(client, declaration(), content=b"a" * (1024 * 1024 + 1))
    assert response.status_code == 413
    assert client.get(PROJECTS).json() == []
