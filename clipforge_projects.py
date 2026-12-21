"""Private, local project records alongside the pipeline's job metadata."""
import json
import os
import re
import uuid
from urllib.parse import parse_qs, urlsplit

from fastapi import HTTPException

from jsonfile import write_json_atomic


def enabled():
    return os.environ.get("CLIPFORGE") == "1"


def _youtube_video(url):
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or any(c.isspace() for c in url):
        return False
    host = parts.netloc.lower()
    if host == "youtu.be":
        path = parts.path
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
        if parts.path == "/watch":
            values = parse_qs(parts.query).get("v", [])
            return len(values) == 1 and re.fullmatch(r"[a-zA-Z0-9_-]{11}", values[0])
        path = re.sub(r"^/(?:shorts|live|embed)/", "/", parts.path)
        if path == parts.path:
            return False
    else:
        return False
    return re.fullmatch(r"/[a-zA-Z0-9_-]{11}/?", path)


async def declaration(request, file):
    """Only the multipart file can supply the recording. Keep references inert."""
    if not file or not request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        raise HTTPException(400, "Upload an authorised video file. A URL is only a reference.")
    form = await request.form()
    if (len(form) != len(form.multi_items()) or
            any(k in form for k in ("url", "thumbnail_session_id", "upload_id", "webhook_url",
                                    "webhook_secret", "max_minutes", "source_start", "source_end"))):
        raise HTTPException(400, "Upload one local video without alternate inputs or callbacks.")
    name = file.filename or ""
    if (name.startswith(".") or re.search(r"[/\\\x00-\x1f]", name)
            or not re.search(r"\.(mp4|m4v|mov|mkv|webm|avi|mxf|mpeg|mpg|mts|m2ts|ts|wmv|flv|3gp|3g2|asf)$", name, re.I)):
        raise HTTPException(400, "Use a plain video filename, for example studio.mp4.")
    if form.get("acknowledged") != "true":
        raise HTTPException(400, "Confirm that you have the rights to process this video.")
    record = {"acknowledged": True}
    for key, limit in (("project_name", 120), ("description", 2000), ("creator", 200),
                       ("notes", 2000), ("reference_url", 2048), ("instructions", 500)):
        value = form.get(key, "")
        if not isinstance(value, str) or "\x00" in value or len(value) > limit:
            raise HTTPException(400, f"Use up to {limit} characters for {key.replace('_', ' ')}.")
        record[key] = value.strip()
    if not record["project_name"]:
        raise HTTPException(400, "Enter a project name.")
    basis = form.get("rights_basis")
    if basis not in ("own", "permission", "public_domain", "other"):
        raise HTTPException(400, "Choose a rights basis.")
    record["rights_basis"] = basis
    if record["reference_url"] and not _youtube_video(record["reference_url"]):
        raise HTTPException(400, "Provide a YouTube video URL or leave the reference blank.")
    try:
        record["submission_id"] = str(uuid.UUID(str(form.get("submission_id"))))
    except ValueError:
        raise HTTPException(400, "A submission UUID is required.")
    return record


RECORD = ".clipforge.json"


def read(directory):
    if os.path.islink(directory):
        return None
    try:
        with open(os.path.join(directory, RECORD)) as f:
            data = json.load(f)
        if (isinstance(data, dict) and data.get("job_id") == os.path.basename(directory)
                and data.get("acknowledged") is True and data.get("rights_basis")):
            return data
    except (OSError, ValueError):
        pass
    return None


def save(directory, record):
    write_json_atomic(os.path.join(directory, RECORD), record)


def source(record, uploads):
    # Derive the entire path from the job UUID and normalised container.
    suffix = record.get("container")
    if suffix not in (".mp4", ".mkv"):
        raise HTTPException(409, "Project source information is incomplete.")
    return os.path.join(uploads, record["job_id"] + "_source" + suffix)


OPTIONS = ("CLIP_TARGET_MIN", "CLIP_TARGET_MAX", "CLIP_MIN_SECONDS", "CLIP_MAX_SECONDS",
           "AUTO_HOOK", "AUTO_HOOK_STYLE", "AUTO_CAPTIONS")
INTERRUPTED = "Processing was interrupted. Retry this project to continue."


def export_sizes(result, directory):
    """Describe only current renders, leaving the live job and its recipes alone."""
    if not result or not result.get("clips"):
        return result
    clips = []
    for clip in result["clips"]:
        item = clip.copy()
        if clip.get("video_url") and not clip.get("deleted"):
            try:
                item["bytes"] = os.path.getsize(os.path.join(directory, os.path.basename(clip["video_url"])))
            except OSError:
                pass
        clips.append(item)
    return {**result, "clips": clips}
