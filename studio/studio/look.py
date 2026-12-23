"""Consistent analog-film grade applied to every background (AI or not)."""
import cv2
import numpy as np

from .config import hex_rgb


def grade(img_rgb, cfg, seed=7):
    """img_rgb: uint8 HxWx3. Desaturate toward the palette, lift blacks, vignette, grain."""
    fl = cfg["film_look"]
    h, w = img_rgb.shape[:2]
    img = img_rgb.astype(np.float32)
    gray = img.mean(axis=2, keepdims=True)
    img = img * (1 - fl["desaturate"]) + gray * fl["desaturate"]
    ink = np.array(hex_rgb(cfg["palette"]["ink"]), np.float32)
    ivory = np.array(hex_rgb(cfg["palette"]["ivory"]), np.float32)
    img = ink * 0.06 + img * 0.94                       # lifted, slightly warm blacks
    img = img * 0.97 + ivory * 0.03 * (img / 255.0)     # warm highlights
    if fl["vignette"] > 0:
        yy, xx = np.ogrid[0:h, 0:w]
        d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
        img *= (1 - fl["vignette"] * np.clip(d - 0.55, 0, 1))[..., None]
    out = np.clip(img, 0, 255).astype(np.uint8)
    if fl["grain"] > 0:
        rng = np.random.default_rng(seed)
        g = rng.normal(0, 255 * fl["grain"], (h // 2, w // 2)).astype(np.float32)
        g = cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR)
        out = np.clip(out.astype(np.float32) + g[..., None], 0, 255).astype(np.uint8)
    return out


def fit_cover(img_rgb, w, h):
    """Scale + centre-crop to exactly w×h."""
    ih, iw = img_rgb.shape[:2]
    s = max(w / iw, h / ih)
    img = cv2.resize(img_rgb, (round(iw * s), round(ih * s)), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    y, x = (img.shape[0] - h) // 2, (img.shape[1] - w) // 2
    return img[y:y + h, x:x + w]


def ffmpeg_grade_filter(cfg):
    fl = cfg["film_look"]
    sat = 1 - fl["desaturate"]
    return (f"eq=saturation={sat:.2f}:contrast=0.96:brightness=0.01,"
            f"vignette=angle=PI/5,noise=alls={int(fl['grain'] * 160)}:allf=t+u")
