"""Private web surface and library operations for the single-user profile."""
import asyncio
import json
from pathlib import Path
import re

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from jsonfile import write_json_atomic
import clipforge_reports as reports


_ALLOWED = re.compile(
    r"/(?:|health/ready|assets/[^/]+|fonts/[^/]+|fonts\.css|clipforge\.svg|"
    r"videos/[0-9a-f-]{36}/[^/.][^/]*\.mp4|"
    r"api/(?:config|process|status/[0-9a-f-]{36}|source(?:-url)?/[0-9a-f-]{36}|"
    r"clipforge/projects(?:/[0-9a-f-]{36}(?:/retry|/export|/clips/\d+(?:/youtube)?)?)?|"
    r"clip/(?:rerender|reframe|[0-9a-f-]{36}/\d+/(?:transcript|edl|scenes))|"
    r"subtitle(?:/remove)?|hook))"
)


async def private_profile(request: Request, call_next):
    host = request.headers.get("host", "")
    if (not re.fullmatch(r"(?:localhost|127\.0\.0\.1)(?::\d+)?", host)
            or request.headers.get("origin", f"http://{host}") != f"http://{host}"
            or request.headers.get("sec-fetch-site") == "cross-site"):
        return JSONResponse({"detail": "Open ClipForge from this computer."}, 403)
    if not _ALLOWED.fullmatch(request.url.path):
        return JSONResponse({"detail": "Unavailable in ClipForge."}, 404)
    response = await call_next(request)
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    if request.url.path.startswith(("/api/", "/videos/")):
        response.headers["Cache-Control"] = "private, no-store"
    return response


def install(api, engine):
    api.middleware("http")(private_profile)
    dist = Path("dashboard/dist")
    if (dist / "clipforge.html").is_file():
        @api.get("/")
        def dashboard():
            return FileResponse(dist / "clipforge.html")

        @api.get("/clipforge.svg")
        def icon():
            return FileResponse(dist / "clipforge.svg")

        @api.get("/fonts.css")
        def fonts():
            return FileResponse(dist / "fonts.css")

        for name in ("assets", "fonts"):
            api.mount("/" + name, StaticFiles(directory=dist / name))

    base = "/api/clipforge/projects/{job_id}"
    resource = base + "/clips/{index}"

    def open_project(job_id):
        folder = Path(engine.OUTPUT_DIR) / job_id
        project = engine.projects.read(str(folder))
        metadata = next(folder.glob("*_metadata.json"), None)
        job = engine.jobs.get(job_id)
        if not project or not metadata or not job or job["status"] != "completed":
            raise HTTPException(404, "Completed project not found.")
        return project, metadata, engine._mem_clips(job)

    def locate(job_id, clips, index):
        if not 0 <= index < len(clips) or clips[index].get("deleted"):
            raise HTTPException(404, "Clip not found.")
        filename = engine._clip_input_file(job_id, index, clips[index].get("video_url"))
        path = Path(engine.OUTPUT_DIR) / job_id / filename
        if not path.is_file() or path.is_symlink():
            raise HTTPException(404, "Render not found.")
        return path

    def filename(project, clips, index):
        title = clips[index].get("video_title_for_youtube_short")
        return f"{slug(project['project_name'])}-{index+1:02}-{slug(title)}.mp4"

    @api.get(resource)
    def download(job_id: str, index: int):
        project, _, clips = open_project(job_id)
        return FileResponse(locate(job_id, clips, index), media_type="video/mp4",
                            filename=filename(project, clips, index))

    def report_inputs(job_id, index):
        project, metadata, clips = open_project(job_id)
        locate(job_id, clips, index)
        info, credit, revision = reports.context(project, json.loads(metadata.read_text()), index)
        return metadata.parent / f".youtube-{index}.json", info, credit, revision

    @api.post(resource + "/youtube")
    def youtube_draft(job_id: str, index: int, fresh: bool = False):
        path, info, credit, revision = report_inputs(job_id, index)
        if not fresh and path.is_file() and not path.is_symlink():
            saved = json.loads(path.read_text())
            if saved.get("revision") == revision:
                return saved
        return dict(reports.generate(info, credit), revision=revision)

    @api.put(resource + "/youtube")
    async def save_youtube(job_id: str, index: int, draft: reports.Report):
        async with engine._rerender_locks.setdefault(job_id, asyncio.Lock()):
            path, _, _, revision = report_inputs(job_id, index)
            if revision != draft.revision:
                raise HTTPException(409, "This clip has changed. Reopen its YouTube report.")
            saved = dict(draft.model_dump(), method="saved")
            write_json_atomic(path, saved)
            return saved

    @api.get(base + "/export")
    async def selected(job_id: str, indices: str):
        if not re.fullmatch(r"\d{1,3}(?:,\d{1,3}){0,99}", indices):
            raise HTTPException(400, "Select one or more clips.")
        project, _, clips = open_project(job_id)
        files = [(locate(job_id, clips, i), filename(project, clips, i))
                 for i in dict.fromkeys(map(int, indices.split(",")))]
        return await engine._zip_clips(files, f"{slug(project['project_name'])}.zip")

    async def update(job_id, index, change):
        async with engine._rerender_locks.setdefault(job_id, asyncio.Lock()):
            _, metadata, clips = open_project(job_id)
            locate(job_id, clips, index)
            data = json.loads(metadata.read_text())
            data["shorts"][index].update(change)
            write_json_atomic(metadata, data)
            clips[index].update(change)
            if change.get("deleted"):
                (metadata.parent / f".youtube-{index}.json").unlink(missing_ok=True)
                # Keep the slot to preserve EDL indices. Only remove that slot's renders.
                suffix = metadata.name.removesuffix("_metadata.json") + f"_clip_{index+1}.mp4"
                for recipe in metadata.parent.glob(".hookrecipe_hooked_*_" + suffix + ".*"):
                    recipe.unlink(missing_ok=True)
                for path in metadata.parent.iterdir():
                    if (path.name.endswith(suffix)
                            and engine._CLIP_CHAIN_PREFIXES.fullmatch(path.name[:-len(suffix)])):
                        path.unlink(missing_ok=True)
                        Path(str(path) + ".layout.json").unlink(missing_ok=True)
                (metadata.parent / f"temp_preview_{index}.mp4").unlink(missing_ok=True)
            return {"success": True}

    @api.patch(resource)
    async def rename(job_id: str, index: int, edit: Title):
        if not edit.title.strip():
            raise HTTPException(400, "Give the clip a title.")
        return await update(job_id, index, {"video_title_for_youtube_short": edit.title.strip()})

    @api.delete(resource)
    async def delete(job_id: str, index: int):
        return await update(job_id, index, {"deleted": True, "video_url": ""})


class Title(BaseModel):
    title: str = Field(max_length=100)


def slug(text):
    return re.sub(r"[^\w-]+", "-", text or "").strip("-_")[:32] or "clip"
