"""Small local probes for game video. Only selected frames reach local Ollama."""
import base64
import os
import re
import subprocess

import numpy as np

import clipforge_profiles as profiles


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


# Combat words anchor the video evidence. Reactions can arrive several
# seconds later, with missing word timings while the casters talk over it.
_ACTION = re.compile(
    r"\b(?:dash(?:es|ed)?|flash(?:es|ed)?|leaps?|dives?|steals?|stole|"
    r"outplays?|engages?|catches|caught|jumps?|snipes?|clutches|flanks?|"
    r"stuns?|knocks?|ult(?:s|ed)?|kills?|dies|died|collapses?|takes down)\b", re.I)
_REACTION = re.compile(
    r"\b(?:oh my|no (?:\w+ )?way|no no|what a|how (?:did|is|can)|unbelievable|"
    r"(?:can['’]?t|cannot) be|insane|crazy|it['’]?s over|let['’]?s go|"
    r"are you|what the|wow|holy)\b", re.I)


def _end(words, i, duration):
    following = words[i+1].start if i+1 < len(words) else duration
    return min(duration, words[i].end + .28, (words[i].end + following) / 2)


def _plays(words, duration, low, high, motion, passage_type):
    """Offer the picker whole plays. Never move a clip after it was scored."""
    from bisect import bisect_left, bisect_right
    starts = [w.start for w in words]
    cues = [re.sub(r"[^\w’']", "", w.text.lower()) for w in words]
    reactions = [w.start for i, w in enumerate(words)
                 if _REACTION.match(" ".join(cues[i:i+3]))]
    seen = set()
    for i in reversed(range(len(words))):
        word = words[i]
        if not _ACTION.search(word.text):
            continue
        t = word.start
        # A burst of activity near the call supports a play. Avoid jumping
        # backwards solely on the strength of a loud menu or crowd cut.
        a, b = max(0, int(t)-2), min(len(motion), int(t)+5)
        if b <= a or max(motion[a:b]) < 4:
            continue
        first = bisect_left(reactions, t+1)
        if first == len(reactions) or reactions[first] - t > min(14, high*.55):
            continue
        reaction = reactions[first]
        if reaction in seen:
            continue
        # Include a chain of responses, but don't chase an unrelated later
        # outburst or sacrifice the action to fit the duration limit.
        last = reaction
        for r in reactions[first+1:]:
            if r-last > 12 or r-t > min(32, high*.74):
                break
            last = r
        lo = bisect_left(starts, max(0, t - min(13, high*.5)))
        hi = bisect_right(starts, t + high)
        openings, endings = [], []
        for j in range(lo, hi):
            w = words[j]
            prev = words[j-1] if j else None
            if w.start <= t - min(2, high*.15) and (not prev or w.start >= prev.end):
                gap = w.start-prev.end if prev else w.start
                boundary = not prev or gap > .6 or re.search(r"[.!?]$", prev.text)
                start = max(0, w.start-min(.14, gap/2))
                cost = abs(t-start-min(8, high*.3)) + (0 if boundary else 6)
                openings.append((cost, j, start))
            if w.end < reaction + min(3, high*.15):
                continue
            gap = words[j+1].start-w.end if j+1 < len(words) else duration-w.end
            if gap < 0 or (gap < .32 and not re.search(r"[.!?]$", w.text)):
                continue
            end = _end(words, j, duration)
            cost = abs(end - max(t+17, last+8)) + (0 if re.search(r"[.!?]$", w.text) else 6)
            endings.append((cost, j, end))
        options = ((x+y, l, r, start, end) for x,l,start in openings for y,r,end in endings
                   if low <= end-start <= high)
        best = min(options, default=None)
        if not best:
            continue
        _, l, r, start, end = best
        p = passage_type(round(start, 3), round(end, 3), " ".join(w.text for w in words[l:r+1]))
        peak = a + int(np.argmax(motion[a:b]))
        seen.add(reaction)
        yield p, dict(peak=round(float(np.clip(peak, start, end-.1)), 2),
                      action=round(t, 2), reaction=round(reaction, 2))


def _with_result(p, words, duration, high):
    """Keep a brief numerical conclusion with the explanation leading to it."""
    if not re.search(r"\d[.!?]$", p.text):
        return p
    tail = []
    for i, w in enumerate(words):
        if w.start < p.end:
            continue
        if w.end > min(p.end+8, p.start+high):
            break
        if not tail and (w.start-p.end > 1 or not re.match(r"(so|that|therefore|meaning|which)\b", w.text, re.I)):
            break
        tail.append(w.text)
        if re.search(r"[.!?]$", w.text):
            end = _end(words, i, duration)
            if end-p.start <= high and re.search(r"\d", " ".join(tail)):
                return type(p)(p.start, round(end, 3), p.text+" "+" ".join(tail))
            break
    return p


def shortlist(passages, words, duration, low, high, target, motion, sound, passage_type):
    """Cover the timeline and include action without commentary."""
    if duration < low:
        return [], {}
    passages = list(passages)
    plays = {}
    if profiles.profile() == "gaming":
        plays = dict(_plays(words, duration, low, high, motion, passage_type))
        passages.extend(plays)
    elif profiles.profile() == "esports":
        passages = [_with_result(p, words, duration, high) for p in passages]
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
        if p in plays:
            metrics[p][1].update(plays[p])
            metrics[p] = (score + 2, metrics[p][1])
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
    before = metrics.get("action", peak - 2)
    after = metrics.get("reaction", peak) + 1
    for time in (max(p.start, before), min(p.end - .1, after)):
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
