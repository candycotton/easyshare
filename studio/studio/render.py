"""Turn a verified content item + a background into a finished image or Reel."""
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from . import arabic, look, typography, verify


def content_spec(item, vrec):
    """What goes on screen. Quran text always comes from the verified corpus."""
    if item.get("quran_ref"):
        text, label, _ = verify.resolve_quran(item["quran_ref"])
        source = label
    else:
        text, source = item["text"], (item.get("source") or {}).get("display")
    if item["type"] == "reflection" and item.get("quote_ref"):
        qt, ql, _ = verify.resolve_quran(item["quote_ref"])
        return {"label": "تَأَمُّلٌ", "arabic": text, "note": qt, "source": ql, "translation": item.get("translation")}
    label = item.get("label") or {"quran": None, "hadith": "قَالَ رَسُولُ اللَّهِ ﷺ", "dua": None,
                                  "educational": None, "reflection": "تَأَمُّلٌ"}.get(item["type"])
    return {"label": label, "arabic": text, "note": item.get("note"), "source": source,
            "translation": item.get("translation")}


def read_rgb(path):
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(path)
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def render_image(cfg, item, vrec, bg_path, out_path):
    w, h = 1080, 1350
    bg = look.grade(look.fit_cover(read_rgb(bg_path), w, h), cfg)
    m = cfg["typography"]["image_margin_px"]
    spec = content_spec(item, vrec)
    overlay, rep = typography.compose(cfg, bg, spec, (m, 130, w - m, h - 150))
    out = Image.alpha_composite(Image.fromarray(bg).convert("RGBA"), overlay).convert("RGB")
    out.save(out_path, "JPEG", quality=92, optimize=False)
    rep.update(kind="image", width=w, height=h, spec=spec)
    return rep


def reel_seconds(cfg, spec):
    r = cfg["reels"]
    words = arabic.word_count(spec["arabic"]) + arabic.word_count(spec.get("note") or "")
    need = 3.0 + words / r["words_per_second"]
    return int(min(max(need, r["min_seconds"]), max(r["max_seconds"], min(need, r["hard_max_seconds"]))) + 0.999)


def ffprobe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_name,codec_type,width,height,pix_fmt,r_frame_rate:format=duration,size",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def make_loop(src, dst, fade):
    """Seamless loop: the clip's tail cross-fades into its own head (length L - fade)."""
    L = float(ffprobe(src)["format"]["duration"])
    if L < fade * 3:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-an", "-c:v", "copy", str(dst)], check=True)
        return L
    f = (f"[0:v]split[a][b];[a]trim={fade}:{L},setpts=PTS-STARTPTS[main];"
         f"[b]trim=0:{fade},setpts=PTS-STARTPTS[head];"
         f"[main][head]xfade=transition=fade:duration={fade}:offset={L - 2 * fade:.3f},format=yuv420p[v]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-filter_complex", f, "-map", "[v]", "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", str(dst)], check=True)
    return L - fade


def render_reel(cfg, item, vrec, clip_path, out_path, cover_path, ambient=None):
    r = cfg["reels"]
    w, h, fps = r["width"], r["height"], r["fps"]
    tmp = Path(out_path).with_suffix("")
    loop = tmp.with_name(tmp.name + "-loop.mp4")
    overlay_png = tmp.with_name(tmp.name + "-text.png")
    still = tmp.with_name(tmp.name + "-frame.jpg")

    # 1. analyse a frame of the background to place and colour the text
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1", "-i", str(clip_path), "-frames:v", "1",
                    "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}", str(still)], check=True)
    frame = read_rgb(still)
    sa = cfg["typography"]["reel_safe_area"]
    spec = content_spec(item, vrec)
    overlay, rep = typography.compose(cfg, frame, spec, (sa["side"], sa["top"], w - sa["side"], h - sa["bottom"]))
    overlay.save(overlay_png)

    # 2. seamless loop of the background clip, 3. static text over it, graded, with silence/ambient audio
    loop_len = make_loop(clip_path, loop, r["crossfade_loop_seconds"])
    seconds = reel_seconds(cfg, spec)
    if ambient:
        audio_in = ["-stream_loop", "-1", "-i", str(ambient)]
        afilter = ["-af", f"afade=t=in:d=1,afade=t=out:st={seconds - 1.5}:d=1.5"]
    else:
        audio_in = ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
        afilter = []
    vf = (f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},"
          f"{look.ffmpeg_grade_filter(cfg)}[bg];[bg][1:v]overlay=0:0:format=auto,format=yuv420p[v]")
    cmd = ["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-i", str(loop), "-loop", "1", "-i", str(overlay_png),
           *audio_in, "-filter_complex", vf, "-map", "[v]", "-map", "2:a", *afilter, "-t", str(seconds),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-profile:v", "high", "-pix_fmt", "yuv420p",
           "-r", str(fps), "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out_path)]
    subprocess.run(cmd, check=True)

    # cover = the composed first second
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "0.5", "-i", str(out_path), "-frames:v", "1", "-q:v", "3",
                    str(cover_path)], check=True)
    for p in (loop, overlay_png, still):
        p.unlink(missing_ok=True)
    rep.update(kind="reel", width=w, height=h, seconds=seconds, loop_seconds=round(loop_len, 2), spec=spec)
    return rep
