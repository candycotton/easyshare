"""Free, offline placeholder backgrounds for dry runs and layout tests.

They are drawn procedurally in the brand palette so the pipeline, typography and
reels can be tested end to end without paying for generation. They are marked
publishable=False: the validator refuses to publish them.
"""
import subprocess
import zlib

import cv2
import numpy as np

from .base import Provider
from ..config import hex_rgb

RNG = np.random.default_rng


def _noise(h, w, scale, rng, octaves=4):
    """Smooth value noise in [0,1], built by upsampling small random grids (fast)."""
    out = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        gh, gw = max(2, int(h / scale * 2 ** o)), max(2, int(w / scale * 2 ** o))
        g = rng.random((gh, gw), dtype=np.float32)
        out += amp * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        tot += amp
        amp *= 0.5
    out /= tot
    return np.clip((out - out.min()) / (np.ptp(out) + 1e-6), 0, 1)


def _vgrad(h, w, top, bottom, gamma=1.0):
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None] ** gamma
    top, bottom = np.array(top, np.float32), np.array(bottom, np.float32)
    return np.broadcast_to(top * (1 - t) + bottom * t, (h, w, 3)).copy()


def _mix(a, b, m):
    m = m[..., None] if m.ndim == 2 else m
    return a * (1 - m) + b * m


class PlaceholderProvider(Provider):
    name = "placeholder"
    publishable = False
    usage_rights = "internal placeholder: drafts and layout tests only, never published"

    def __init__(self, cfg, ledger):
        super().__init__(cfg, ledger)
        p = cfg["palette"]
        self.c = {k: np.array(hex_rgb(v), np.float32) for k, v in p.items()}

    # ------------------------------------------------------------------ images
    def generate_image(self, category, subcategory, width, height, out_path, space="upper third", seed=None):
        rng = RNG(seed if seed is not None else zlib.crc32(f"{category}/{subcategory}/{width}x{height}".encode()))
        h, w = height, width
        c = self.c
        sub = subcategory
        if sub in ("clouds", "moonlight", "ocean", "water", "reflections"):
            night = sub == "moonlight"
            sky = _vgrad(h, w, c["indigo"] * (0.55 if night else 1.0), (c["indigo"] * 0.8 + c["sand"] * 0.2) if night else c["sand"] * 0.85 + c["ivory"] * 0.15, 0.9)
            n = _noise(h, w, 260, rng, 5)
            clouds = np.clip((n - 0.5) * 2.2, 0, 1) ** 1.3
            img = _mix(sky, (c["ivory"] * (0.55 if night else 1.0)), clouds * (0.35 if night else 0.75))
            if sub in ("ocean", "water", "reflections"):
                hz = int(h * (0.62 if sub == "ocean" else 0.35))
                ripple = _noise(h - hz, w, 1, rng, 1)
                band = cv2.resize(rng.random((int((h - hz) / 6) + 2, 6), dtype=np.float32), (w, h - hz), interpolation=cv2.INTER_CUBIC)
                band = (band - band.min()) / (np.ptp(band) + 1e-6)
                water = _vgrad(h - hz, w, c["indigo"] * 0.9 + c["sand"] * 0.1, c["indigo"] * 0.55, 0.7)
                img[hz:] = _mix(water, c["sand"] * 0.9, (band ** 3) * 0.45 + ripple * 0.02)
            if night:
                cy, cx, r = int(h * 0.26), int(w * 0.68), int(w * 0.055)
                yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
                d = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
                glow = np.exp(-(d / (r * 4)) ** 2) * 0.35
                disk = np.clip((r - d) / 2.0, 0, 1)
                img = _mix(img, c["ivory"], np.clip(glow + disk, 0, 1))
        elif sub in ("desert", "mountains", "olive_trees"):
            img = _vgrad(h, w, c["ivory"] * 0.92 + c["sand"] * 0.08, c["sand"], 1.2)
            layers = 4 if sub != "desert" else 3
            for i in range(layers):
                base = h * (0.55 + i * 0.11)
                x = np.arange(w, dtype=np.float32)
                amp = h * (0.06 if sub == "desert" else 0.09) / (i + 1)
                ridge = base + amp * np.sin(x / w * (2.2 + i) * np.pi + rng.random() * 6) + amp * 0.4 * np.sin(x / w * 9 * np.pi + rng.random() * 6)
                yy = np.arange(h, dtype=np.float32)[:, None]
                m = np.clip((yy - ridge[None, :]) / 3.0, 0, 1)
                tone = (c["clay"] * (0.55 + 0.12 * i) + c["sand"] * (0.45 - 0.12 * i)) if sub == "desert" else (c["olive"] * (0.5 + 0.15 * i) + c["sand"] * (0.5 - 0.15 * i))
                shade = _vgrad(h, w, tone * 1.08, tone * 0.82, 1.0)
                img = _mix(img, shade, m)
            if sub == "olive_trees":
                n = _noise(h, w, 120, rng, 5)
                leaves = np.clip((n - 0.58) * 5, 0, 1)
                mask = np.zeros((h, w), np.float32)
                mask[: int(h * 0.42), int(w * 0.45):] = 1
                mask = cv2.GaussianBlur(mask, (0, 0), 60)
                img = _mix(img, c["olive"] * 0.8, leaves * mask * 0.85)
        elif sub in ("linen", "texture", "ink_in_water"):
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            warp = _noise(h, w, 400, rng, 3) * 80
            folds = 0.5 + 0.5 * np.sin((xx + warp) / w * 7 * np.pi + yy / h * 1.2)
            folds = cv2.GaussianBlur(folds, (0, 0), 6)
            base = c["ivory"] if sub != "ink_in_water" else c["ivory"] * 0.95
            img = _mix(np.broadcast_to(base, (h, w, 3)).copy(), c["sand"] * 0.85, (1 - folds) * (0.5 if sub == "linen" else 0.15))
            if sub == "ink_in_water":
                n = _noise(h, w, 300, rng, 5)
                ink = np.clip((n - 0.55) * 3, 0, 1)
                img = _mix(img, c["clay"] * 0.9, ink * 0.7)
                img = _mix(img, c["indigo"], np.clip((n - 0.78) * 5, 0, 1) * 0.6)
        else:  # architecture / light / archival: plaster wall with a cast arch-window shadow
            n = _noise(h, w, 90, rng, 5)
            wall = _mix(np.broadcast_to(c["ivory"], (h, w, 3)).copy(), c["sand"], n * 0.35)
            light = np.zeros((h, w), np.float32)
            cx, top, aw, ah = int(w * 0.58), int(h * 0.18), int(w * 0.30), int(h * 0.62)
            cv2.rectangle(light, (cx - aw // 2, top + aw // 2), (cx + aw // 2, top + ah), 1.0, -1, cv2.LINE_AA)
            cv2.ellipse(light, (cx, top + aw // 2), (aw // 2, aw // 2), 0, 180, 360, 1.0, -1, cv2.LINE_AA)
            if sub in ("window_shadows", "mosque_corridor"):
                for k in range(-6, 7):
                    cv2.line(light, (cx + k * aw // 7 - aw, top), (cx + k * aw // 7 + aw, top + ah), 0.0, max(4, w // 160), cv2.LINE_AA)
            shear = np.float32([[1, -0.35, h * 0.12], [0, 1, 0]])
            light = cv2.warpAffine(light, shear, (w, h))
            light = cv2.GaussianBlur(light, (0, 0), w / 140)
            shadow = wall * 0.62 + c["clay"] * 0.12
            sunlit = np.clip(wall * 1.06 + 6, 0, 255)
            img = _mix(shadow, sunlit, light)
            if sub in ("light_rays", "floating_dust"):
                yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
                beam = np.exp(-(((xx - w * 0.25) - (yy * 0.55)) / (w * 0.12)) ** 2)
                img = _mix(img * 0.55, c["ivory"], beam * 0.45)
                if sub == "floating_dust":
                    dust = (rng.random((h, w), dtype=np.float32) > 0.9993).astype(np.float32)
                    dust = cv2.GaussianBlur(dust, (0, 0), 1.6) * 6
                    img = _mix(img, c["ivory"], np.clip(dust * beam, 0, 1))
            if category == "archival":
                gray = img.mean(axis=2, keepdims=True)
                img = gray * np.array([1.04, 0.96, 0.84], np.float32) * 0.95 + 8
        img = np.clip(img, 0, 255).astype(np.uint8)
        cv2.imwrite(str(out_path), cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
        return {"prompt": f"placeholder:{category}/{subcategory}", "model": "placeholder", "cost_usd": 0.0}

    # ------------------------------------------------------------------ video
    def generate_video(self, still_path, still_url, subcategory, seconds, out_path, width, height):
        """Slow drift over an oversized still, the shape of what an AI clip will be."""
        big = out_path.with_suffix(".src.jpg")
        bw, bh = int(width * 1.12) // 2 * 2, int(height * 1.12) // 2 * 2
        self.generate_image("nature" if subcategory in ("clouds", "moonlight", "ocean", "water", "desert") else "abstract",
                            subcategory, bw, bh, big)
        dx, dy = bw - width, bh - height
        fps = self.cfg["reels"]["fps"]
        vf = (f"crop={width}:{height}:x='{dx}*0.5*(1-cos(PI*t/{seconds}))':y='{dy}*0.3*(1-cos(PI*t/{seconds}))',"
              f"format=yuv420p")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(fps), "-i", str(big),
                        "-t", str(seconds), "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                        str(out_path)], check=True)
        big.unlink(missing_ok=True)
        return {"prompt": f"placeholder drift:{subcategory}", "model": "placeholder", "cost_usd": 0.0}
