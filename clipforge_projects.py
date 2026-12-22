"""Private, local project records alongside the pipeline's job metadata."""
import json
import os
import re
import uuid
from urllib.parse import parse_qs, urlsplit

from fastapi import HTTPException

import clipforge_profiles as profiles

from jsonfile import write_json_atomic


def enabled():
    return os.environ.get("CLIPFORGE") == "1"


def _youtube_id(url):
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
            values = parse_qs(parts.query, keep_blank_values=True).get("v", [])
            return values[0] if len(values) == 1 and re.fullmatch(r"[a-zA-Z0-9_-]{11}", values[0]) else None
        path = re.sub(r"^/(?:shorts|live|embed)/", "/", parts.path)
        if path == parts.path:
            return False
    else:
        return False
    match = re.fullmatch(r"/([a-zA-Z0-9_-]{11})/?", path)
    return match.group(1) if match else None


async def declaration(request, file):
    """Accept exactly one explicit source. Optional file references stay inert."""
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        raise HTTPException(400, "Upload a video or use the YouTube import form.")
    form = await request.form()
    if (len(form) != len(form.multi_items()) or
            any(k in form for k in ("url", "thumbnail_session_id", "upload_id", "webhook_url",
                                    "webhook_secret", "max_minutes", "source_start", "source_end"))):
        raise HTTPException(400, "Upload one local video without alternate inputs or callbacks.")
    importing = "youtube_url" in form
    if (importing and ("file" in form or "reference_url" in form)) or (not importing and not file):
        raise HTTPException(400, "Choose one upload or a single YouTube video.")
    if file:
        name = file.filename or ""
        if (name.startswith(".") or re.search(r"[/\\\x00-\x1f]", name)
                or not re.search(r"\.(mp4|m4v|mov|mkv|webm|avi|mxf|mpeg|mpg|mts|m2ts|ts|wmv|flv|3gp|3g2|asf)$", name, re.I)):
            raise HTTPException(400, "Use a plain video filename, for example studio.mp4.")
    if form.get("acknowledged") != "true":
        raise HTTPException(400, "Confirm that you have the rights to process this video.")
    record = {"acknowledged": True}
    for key, limit in (("project_name", 120), ("description", 2000), ("creator", 200),
                       ("notes", 2000), ("reference_url", 2048), ("instructions", 500),
                       ("vocabulary", 400)):
        value = form.get(key, "")
        if not isinstance(value, str) or "\x00" in value or len(value) > limit:
            raise HTTPException(400, f"Use up to {limit} characters for {key.replace('_', ' ')}.")
        record[key] = value.strip()
    profile = form.get("profile", "podcast")
    game = form.get("game", "general")
    layout = form.get("game_layout", "auto")
    if not isinstance(profile, str) or profile not in profiles.BRIEFS:
        raise HTTPException(400, "Choose a supported content profile.")
    if profile == "custom" and not record["instructions"]:
        raise HTTPException(400, "Tell ClipForge what to look for in your custom profile.")
    if (game not in ("general", "league") or layout not in profiles.LAYOUTS
            or (profile not in profiles.GAMING and (game != "general" or layout != "auto"))):
        raise HTTPException(400, "Check the game and layout for this profile.")
    record.update(profile=profile, game=game, game_layout=layout)
    if not record["project_name"]:
        raise HTTPException(400, "Enter a project name.")
    basis = form.get("rights_basis")
    if basis not in ("own", "permission", "public_domain", "other"):
        raise HTTPException(400, "Choose a rights basis.")
    record["rights_basis"] = basis
    if importing:
        if form.get("download_allowed") != "true":
            raise HTTPException(400, "Confirm permission to download this video.")
        link = form["youtube_url"]
        video_id = _youtube_id(link.strip()) if isinstance(link, str) and len(link) <= 2048 else None
        if not video_id:
            raise HTTPException(400, "Paste a single YouTube video link, such as https://youtu.be/VIDEO_ID.")
        record["download_allowed"] = True
        record["reference_url"] = "https://www.youtube.com/watch?v=" + video_id
    elif record["reference_url"] and not _youtube_id(record["reference_url"]):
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
