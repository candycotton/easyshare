"""Arabic typography with correct shaping (Pillow + libraqm/HarfBuzz/FriBiDi).

Places the text in the calmest band of the background, sizes it to fit, picks ivory
or ink text and adds a feathered scrim until the WCAG contrast target is met.
"""
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features

from .config import font_path, hex_rgb

if not features.check("raqm"):
    raise RuntimeError("Pillow was built without libraqm: Arabic would not be shaped. Install libraqm (apt install libraqm0).")

RAQM = ImageFont.Layout.RAQM
_fonts = {}


def font(path, size, weight=None):
    key = (path, size, weight)
    if key not in _fonts:
        f = ImageFont.truetype(path, size, layout_engine=RAQM)
        if weight:
            try:
                f.set_variation_by_axes([weight])
            except Exception:
                pass
        _fonts[key] = f
    return _fonts[key]


def rel_lum(rgb):
    c = np.asarray(rgb, np.float32) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def contrast(l1, l2):
    a, b = max(l1, l2), min(l1, l2)
    return (a + 0.05) / (b + 0.05)


# ----------------------------------------------------------------------------- text layout
def measure(f, text, rtl=True):
    return f.getlength(text, direction="rtl" if rtl else "ltr", language="ar" if rtl else "en")


def wrap(f, text, max_w, rtl=True):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if cur and measure(f, t, rtl) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    # balance: shrink the width while the line count stays the same
    if len(lines) > 1:
        lo, hi, best = max_w * 0.5, max_w, lines
        for _ in range(12):
            mid = (lo + hi) / 2
            trial = wrap_plain(f, words, mid, rtl)
            if trial and len(trial) == len(lines) and all(measure(f, x, rtl) <= mid + 1 for x in trial):
                best, hi = trial, mid
            else:
                lo = mid
        lines = best
    return lines


def wrap_plain(f, words, max_w, rtl):
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if cur and measure(f, t, rtl) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + ([cur] if cur else [])


class Block:
    def __init__(self, text, fnt, size, line_h, rtl=True, colour_key="text", gap_after=0, max_lines=None):
        self.text, self.fnt, self.size, self.line_h, self.rtl = text, fnt, size, line_h, rtl
        self.colour_key, self.gap_after, self.max_lines = colour_key, gap_after, max_lines
        self.lines = []

    def layout(self, max_w):
        self.lines = wrap(self.fnt, self.text, max_w, self.rtl)
        return len(self.lines) * self.size * self.line_h

    @property
    def height(self):
        return len(self.lines) * self.size * self.line_h


def build_blocks(cfg, spec, size, max_w):
    t = cfg["typography"]
    ar = font_path(cfg, "arabic_font")
    lat = font_path(cfg, "latin_font")
    blocks = []
    small = max(26, int(size * 0.42))
    if spec.get("label"):
        blocks.append(Block(spec["label"], font(ar, small), small, 1.5, True, "accent", int(size * 0.45)))
    blocks.append(Block(spec["arabic"], font(ar, size), size, t["line_height"], True, "text", int(size * 0.5)))
    if spec.get("note"):
        ns = max(28, int(size * 0.55))
        blocks.append(Block(spec["note"], font(ar, ns), ns, 1.8, True, "accent", int(size * 0.4)))
    if spec.get("translation") and t["show_translation"]:
        ts = max(26, int(size * 0.42))
        blocks.append(Block(spec["translation"], font(lat, ts, 500), ts, 1.32, False, "muted", int(size * 0.38)))
    if spec.get("source"):
        ss = max(24, int(size * 0.34))
        blocks.append(Block(spec["source"], font(ar, ss), ss, 1.4, True, "muted", 0))
    for b in blocks:
        b.layout(max_w if b.rtl else max_w * 0.92)
    total = sum(b.height + b.gap_after for b in blocks)
    return blocks, total


def fit(cfg, spec, max_w, max_h, breathing=0.62):
    """Largest size that leaves negative space (block ≤ `breathing` of the area);
    falls back to the largest size that fits at all."""
    t = cfg["typography"]
    fallback = (None, None, None)
    for size in range(t["arabic_max_px"], t["arabic_min_px"] - 1, -2):
        blocks, total = build_blocks(cfg, spec, size, max_w)
        if total <= max_h * breathing:
            return blocks, total, size
        if total <= max_h and fallback[0] is None:
            fallback = (blocks, total, size)
    return fallback


# ----------------------------------------------------------------------------- placement & contrast
def busyness(bg, y0, y1, x0, x1):
    g = cv2.cvtColor(bg[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY)
    small = cv2.resize(g, (max(8, (x1 - x0) // 4), max(8, (y1 - y0) // 4)), interpolation=cv2.INTER_AREA)
    edges = cv2.Laplacian(small, cv2.CV_32F)
    return float(np.abs(edges).mean() + small.std() * 0.6)


def choose_y(bg, block_h, area):
    """Pick top / centre / bottom placement inside `area` where the background is calmest."""
    x0, y0, x1, y1 = area
    free = (y1 - y0) - block_h
    if free <= 0:
        return y0
    options = {"top": y0, "center": y0 + free // 2, "bottom": y1 - block_h}
    scores = {k: busyness(bg, v, v + block_h, x0, x1) * (0.9 if k == "center" else 1.0) for k, v in options.items()}
    return options[min(scores, key=scores.get)]


def palette_rgb(cfg):
    return {k: hex_rgb(v) for k, v in cfg["palette"].items()}


def _mix_rgb(a, b, t):
    return tuple(int(x * (1 - t) + y * t) for x, y in zip(a, b))


def scheme(cfg, light_text):
    P = palette_rgb(cfg)
    if light_text:
        return {"text": P["ivory"], "accent": P["sand"], "muted": _mix_rgb(P["ivory"], P["sand"], 0.25)}, P["ink"]
    return {"text": P["ink"], "accent": _mix_rgb(P["clay"], P["ink"], 0.45), "muted": _mix_rgb(P["ink"], P["clay"], 0.25)}, P["ivory"]


def solve_contrast(cfg, bg, line_rects):
    """line_rects: [(x0,y0,x1,y1,colour_key)]. For ivory-on-dark and ink-on-light, find the scrim
    strength that gives every line ≥ min_contrast against the worst pixels under it; keep the lighter."""
    target = cfg["typography"]["min_contrast"]
    h, w = bg.shape[:2]
    lums = []
    for x0, y0, x1, y1, key in line_rects:
        reg = bg[max(0, y0):min(h, y1), max(0, x0):min(w, x1)].reshape(-1, 3)
        lums.append((rel_lum(reg) if len(reg) else np.array([0.5], np.float32), key))
    best = None
    for light in (True, False):
        colours, scrim = scheme(cfg, light)
        sl = float(rel_lum(np.array(scrim)))
        alpha = 0.0
        while True:
            worst_c = min(contrast(float(rel_lum(np.array(colours[k]))),
                                   float(np.percentile(l, 95 if light else 5)) * (1 - alpha) + sl * alpha) for l, k in lums)
            if worst_c >= target or alpha >= 0.9:
                break
            alpha = round(alpha + 0.05, 2)
        cand = (alpha, -worst_c, light, colours, scrim, worst_c)
        best = cand if best is None or cand[:2] < best[:2] else best
    alpha, _, light, colours, scrim, c = best
    return colours, scrim, alpha, c, light


def pick_colours_and_scrim(cfg, bg, box):
    colours, scrim, alpha, c, _ = solve_contrast(cfg, bg, [(*box, "text")])
    return colours, scrim, alpha, c


def scrim_layer(size, box, rgb, alpha, feather):
    w, h = size
    m = np.zeros((h, w), np.float32)
    x0, y0, x1, y1 = box
    cv2.rectangle(m, (x0, y0), (x1, y1), 1.0, -1)
    m = cv2.GaussianBlur(m, (0, 0), feather)
    m = m / max(m.max(), 1e-6) * alpha
    layer = np.zeros((h, w, 4), np.uint8)
    layer[..., :3] = rgb
    layer[..., 3] = (m * 255).astype(np.uint8)
    return Image.fromarray(layer, "RGBA")


def compose(cfg, bg_rgb, spec, area, brand=True):
    """Render text over a background array. Returns (RGBA overlay, report)."""
    h, w = bg_rgb.shape[:2]
    x0, y0, x1, y1 = area
    max_w, max_h = x1 - x0, y1 - y0
    blocks, total, size = fit(cfg, spec, max_w, max_h)
    if blocks is None:
        raise ValueError("text too long for one frame at the minimum size: split it into a carousel")
    y = choose_y(bg_rgb, int(total), area)
    pad = int(size * 0.9)
    cx = (x0 + x1) / 2
    # exact line boxes (for per-line contrast) before drawing
    placed, yy = [], y
    for b in blocks:
        for line in b.lines:
            lw = measure(b.fnt, line, b.rtl)
            top = int(yy + b.size * b.line_h * 0.08)
            placed.append((b, line, yy, (int(cx - lw / 2) - 6, top, int(cx + lw / 2) + 6, int(yy + b.size * b.line_h * 0.92), b.colour_key)))
            yy += b.size * b.line_h
        yy += b.gap_after
    colours, scrim_rgb, alpha, achieved, light = solve_contrast(cfg, bg_rgb, [p[3] for p in placed])
    box = (max(0, x0 - pad // 2), max(0, y - pad), min(w, x1 + pad // 2), min(h, int(y + total) + pad))

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if alpha > 0:
        overlay = Image.alpha_composite(overlay, scrim_layer((w, h), box, scrim_rgb, alpha, feather=size * 1.6))
    d = ImageDraw.Draw(overlay)
    for b, line, ly, _ in placed:
        baseline = ly + b.size * b.line_h * 0.72
        d.text((cx, baseline), line, font=b.fnt, fill=colours[b.colour_key] + (255,), anchor="ms",
               direction="rtl" if b.rtl else "ltr", language="ar" if b.rtl else "en")
    if brand:
        bf = font(font_path(cfg, "latin_font"), 26, 500)
        handle = cfg["account"]["handle"]
        bc = colours["muted"]
        by = h - (cfg["typography"]["image_margin_px"] * 0.55 if h < 1600 else cfg["typography"]["reel_safe_area"]["bottom"] - 60)
        # small handle: ivory or ink, whichever reads better on the local background (no box)
        bb = (int(cx - 170), int(by - 40), int(cx + 170), int(by + 14))
        P = palette_rgb(cfg)
        local = float(np.median(rel_lum(bg_rgb[bb[1]:bb[3], bb[0]:bb[2]].reshape(-1, 3))))
        bcol = P["ivory"] if contrast(float(rel_lum(np.array(P["ivory"]))), local) >= contrast(float(rel_lum(np.array(P["ink"]))), local) else P["ink"]
        d.text((cx, by), handle, font=bf, fill=bcol + (230,), anchor="ms", direction="ltr")
    report = {"font_px": size, "lines": sum(len(b.lines) for b in blocks), "box": box,
              "text_colour": "ivory" if light else "ink", "line_boxes": [p[3][:4] for p in placed],
              "scrim_alpha": round(alpha, 2), "contrast": round(achieved, 2)}
    return overlay, report
