"""Checks every output must pass before it can enter the publishing queue."""
import os

from . import arabic, verify
from .render import ffprobe


def validate(cfg, item, vrec, rep, out_path, caption, background, previous_background_id, for_publishing):
    errors, warnings = [], []
    if vrec["status"] not in verify.PUBLISHABLE:
        (errors if for_publishing else warnings).append(f"content not verified: {vrec['status']} ({vrec.get('reason', '')})")
    spec = rep["spec"]
    if item["type"] in ("quran", "hadith", "dua", "educational") and not spec.get("source"):
        errors.append("missing source reference")
    if not item.get("quran_ref") and item.get("text") and spec["arabic"] != item["text"] and item["type"] != "reflection":
        errors.append("rendered text differs from the verified text")
    if not arabic.has_diacritics(spec["arabic"]):
        warnings.append("Arabic text has no diacritics")
    if rep["contrast"] < cfg["typography"]["min_contrast"]:
        errors.append(f"text contrast {rep['contrast']} below {cfg['typography']['min_contrast']}")
    if background is not None:
        if not background.get("publishable"):
            (errors if for_publishing else warnings).append("placeholder background: not for publishing")
        if previous_background_id and background["id"] == previous_background_id:
            errors.append("same background as the previous post")
    if len(caption) > 2200:
        errors.append("caption longer than 2200 characters")
    if caption.count("#") > 30:
        errors.append("more than 30 hashtags")
    size = os.path.getsize(out_path)
    if rep["kind"] == "image":
        if (rep["width"], rep["height"]) != (1080, 1350):
            errors.append("image is not 1080×1350")
        if size > 8 * 1024 * 1024:
            errors.append("image larger than 8 MB")
    else:
        p = ffprobe(out_path)
        v = next(s for s in p["streams"] if s["codec_type"] == "video")
        dur = float(p["format"]["duration"])
        if (v["width"], v["height"]) != (1080, 1920):
            errors.append(f"reel is {v['width']}×{v['height']}, not 1080×1920")
        if v["codec_name"] != "h264" or v["pix_fmt"] != "yuv420p":
            errors.append("reel must be H.264 yuv420p")
        if not (3 <= dur <= 90):
            errors.append(f"reel duration {dur:.1f}s outside 3–90 s")
        if size > 100 * 1024 * 1024:
            errors.append("reel larger than 100 MB")
    return {"ok": not errors, "errors": errors, "warnings": warnings}
