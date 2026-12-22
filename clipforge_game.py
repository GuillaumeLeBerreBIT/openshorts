"""Small local probes for game video. Only selected frames reach local Ollama."""
import base64
import os
import re
import subprocess

import numpy as np


def activity(path, audio, duration):
    """Measure changes per second without retaining video or long raw audio arrays."""
    seconds = max(1, int(np.ceil(duration)))
    motion = np.zeros(seconds)
    sound = np.zeros(seconds)
    if len(audio) >= 50:
        rms = audio[:len(audio)//50*50].reshape(-1, 50)
        # Peaks relative to the preceding ten seconds favour sudden reactions
        # over a uniformly loud sound track.
        db = 20 * np.log10(1 + np.percentile(rms, 85, axis=1))
        for i in range(min(seconds, len(db))):
            sound[i] = max(0, db[i] - np.median(db[max(0, i-10):i+1]))
    cmd = ['ffmpeg', '-v', 'error', '-threads', '3', '-i', path, '-an',
           '-vf', 'fps=2,scale=96:54,format=gray', '-f', 'rawvideo', '-']
    try:
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            previous = None
            for i, raw in enumerate(iter(lambda: proc.stdout.read(96*54), b'')):
                if len(raw) != 96*54 or i//2 >= seconds:
                    continue
                frame = np.frombuffer(raw, np.uint8).reshape(54, 96).astype(float)
                if previous is not None:
                    # Discount edges with chat overlays, webcam and animated HUD.
                    delta = np.abs(frame - previous)[6:-6, 12:-12]
                    motion[i//2] += np.minimum(delta, 60).mean() / 2
                previous = frame
    except OSError:
        print("Motion scan unavailable. Using sound and speech.")
    return motion, sound


def shortlist(passages, words, duration, low, high, target, motion, sound, passage_type):
    """Cover the timeline and include action without commentary."""
    if duration < low:
        return [], {}
    mix = np.clip(sound / 12, 0, 1) + np.clip(motion / 20, 0, 1)
    # Allow quiet play and reactions with no word timings. Never cut across
    # a spoken word when a timed commentary passage already covers the event.
    width = min(duration, high, max(low, 30))
    for k in range(0, len(mix), max(1, int(width))):
        peak = int(k + np.argmax(mix[k:k+int(width)]))
        if any(p.start <= peak <= p.end for p in passages):
            continue
        start = min(duration - width, max(0, peak - width * .55))
        end = start + width
        if any(w.start < start < w.end or w.start < end < w.end for w in words):
            continue
        text = " ".join(w.text for w in words if start <= w.start and w.end <= end)
        passages.append(passage_type(start, end, text))
    metrics = {}
    for p in passages:
        a, b = int(p.start), min(len(mix), int(np.ceil(p.end)))
        peak = a + int(np.argmax(mix[a:b]))
        clean = bool(re.search(r'[?!.]$', p.text))
        cue = bool(re.search(r'\b(steal|fight|outplay|because|instead|mistake|wins?|damage|draft|why|watch|turns?|ends?|punish)\b', p.text, re.I))
        score = mix[peak] + np.mean(mix[a:b]) + .25 * clean + .3 * cue
        metrics[p] = (score, dict(peak=round(max(p.start, peak), 2),
                                  motion=round(float(motion[a:b].max()), 2),
                                  reaction_db=round(float(sound[a:b].max()), 2)))
    budget = max(12, target * 5)
    ranked = sorted(metrics, key=lambda p: -metrics[p][0])
    # Choose the best moment per section first, then fill strong alternatives.
    sections = {}
    for p in ranked:
        sections.setdefault(int(p.start / duration * (budget//2)), p)
    keep = []
    for p in [*sections.values(), *ranked]:
        if all(abs(q.start - p.start) >= min(10, low / 2) for q in keep):
            keep.append(p)
        if len(keep) == budget:
            break
    return sorted(keep, key=lambda p: p.start), {p: metrics[p][1] for p in keep}


def _screen_text(frame):
    import cv2
    # Sparse text mode reads HUD labels, scores, draft lists and game banners.
    try:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if np.mean(gray) < 128:
            gray = 255 - gray
        raw = subprocess.check_output(
            ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "11"],
            input=cv2.imencode(".png", gray)[1].tobytes(), timeout=8,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"}, stderr=subprocess.DEVNULL)
        return " ".join(raw.decode(errors="ignore").split())[:360]
    except (OSError, subprocess.SubprocessError):
        return ""


def evidence(path, p, metrics):
    """A before/after pair around the strongest event, plus local OCR."""
    import cv2
    peak = metrics["peak"]
    frames = []
    for time in (max(p.start, peak - 2), min(p.end - .1, peak + 1)):
        try:
            raw = subprocess.check_output(
                ["ffmpeg", "-v", "error", "-ss", str(time), "-i", path, "-frames:v", "1",
                 "-vf", "scale='min(1600,iw)':-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
                timeout=20, stderr=subprocess.DEVNULL)
            if raw:
                frame = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
                if frame is not None:
                    if not frames:
                        metrics["ocr"] = _screen_text(frame)
                    frames.append(cv2.resize(frame, (768, 432), interpolation=cv2.INTER_AREA))
        except (OSError, subprocess.SubprocessError):
            continue
    if not frames:
        return None
    sheet = np.vstack(frames)
    return base64.b64encode(cv2.imencode(".jpg", sheet, [cv2.IMWRITE_JPEG_QUALITY, 83])[1]).decode()


def _cameras(cap, width, height, count):
    """Sample each edge at face scale, including mid-height webcams on draft boards."""
    import cv2
    from screencast_layout import detect_faces_full_res
    edge = min(height, width // 4)
    boxes = []
    for left in (0, width - edge):
        samples = []
        for i in range(7):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(count * (i + .5) / 7))
            ok, frame = cap.read()
            if not ok:
                continue
            hits = []
            for top in np.linspace(0, height - edge, 3, dtype=int):
                tile = frame[top:top+edge, left:left+edge]
                for detection in detect_faces_full_res(tile):
                    x, y, w, h = detection["box"]
                    if .047 < w / height < .20:
                        hits.append((left + x + w/2, top + y + h/2, w))
            if hits:
                samples.append(max(hits, key=lambda hit: hit[2]))
        if len(samples) < 4:
            continue
        cx, cy, size = np.median(samples, axis=0)
        if sum(abs(x-cx) < .05*width and abs(y-cy) < .06*height for x, y, _ in samples) < 4:
            continue
        h = int(min(height * .30, size * 2.45)) // 2 * 2
        w = min(edge, int(size * 3.8)) // 2 * 2
        boxes.append((int(np.clip(cx-w/2, 0, width-w)), int(np.clip(cy-.56*h, 0, height-h)), w, h))
    return boxes


def render(source, dest, mode):
    """Keep the entire landscape HUD, with reactions above and room below for captions."""
    import cv2
    import layout_ranges
    cap = cv2.VideoCapture(source)
    try:
        w, h, count, fps = (int(cap.get(3)), int(cap.get(4)), int(cap.get(7)), cap.get(5))
        if min(w, h, count, fps) <= 0:
            return False
        boxes = []
        if mode == "auto" and w > h:
            boxes = _cameras(cap, w, h, count)
        elif mode not in ("screen", "auto"):
            bw, bh = w//8*2, h//8*2
            boxes = [(w-bw if mode.endswith("right") else 0,
                      h-bh if mode.startswith("bottom") else 0, bw, bh)]
    finally:
        cap.release()

    top = 736 if boxes else 656
    graph = [f"[0:v]split={2+len(boxes)}[back][game]" + "".join(f"[c{i}]" for i in range(len(boxes))),
             "[back]scale=108:192:force_original_aspect_ratio=increase,crop=108:192,"
             "boxblur=9:2,eq=brightness=-0.16,scale=1080:1920,setsar=1[base]",
             "[game]scale=1080:608:force_original_aspect_ratio=decrease:force_divisible_by=2,"
             "pad=1080:608:(ow-iw)/2:(oh-ih)/2,setsar=1[screen]",
             f"[base][screen]overlay=0:{top}[layer0]"]
    for i, (x, y, cw, ch) in enumerate(boxes):
        panel = 1080 // len(boxes)
        graph.extend([f"[c{i}]crop={cw}:{ch}:{x}:{y},scale={panel}:510:force_original_aspect_ratio=increase,"
                      f"crop={panel}:510,setsar=1[face{i}]",
                      f"[layer{i}][face{i}]overlay={panel*i}:0[layer{i+1}]"])
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", source, "-filter_complex_threads", "2",
           "-filter_complex", ";".join(graph), "-map", f"[layer{len(boxes)}]", "-map", "0:a?",
           "-c:v", "libx264", "-threads", "3", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", dest]
    if subprocess.run(cmd).returncode:
        return False
    print(f"Game layout with {len(boxes)} camera panels. Full game screen retained.", flush=True)
    layout_ranges.write(dest, [(0, count/fps, "inset" if boxes else "wide", (top/1920, (top+608)/1920))])
    return True
