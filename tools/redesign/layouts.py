"""Flat editorial layouts for @alif.laam.mim.ra: white/beige, black text, red accents, small emblem."""
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

from arabic import normalize

assert features.check("raqm"), "libraqm needed for Arabic shaping"
HERE = Path(__file__).parent
W, H = 1080, 1350
INK = (22, 22, 22)
RED = (168, 50, 45)
MUTED = (104, 100, 94)
BG = {"white": (255, 255, 255), "beige": (239, 228, 210), "paper": (250, 246, 236), "grey": (234, 233, 230)}
AR = str(HERE / "Amiri-Regular.ttf")
ARB = str(HERE / "Amiri-Bold.ttf")
LAT = str(HERE / "CormorantGaramond-Italic.ttf")
LATR = str(HERE / "CormorantGaramond.ttf")
EMBLEM = Image.open(HERE / "emblem.png").convert("RGBA")
HANDLE = "@alif.laam.mim.ra  ·  almeemra.com"
_f = {}


def F(path, size, wght=None):
    k = (path, size, wght)
    if k not in _f:
        f = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
        if wght:
            try:
                f.set_variation_by_axes([wght])
            except Exception:
                pass
        _f[k] = f
    return _f[k]


def L(f, t, rtl=True):
    return f.getlength(t, direction="rtl" if rtl else "ltr", language="ar" if rtl else "en")


def wrap(f, text, max_w, rtl=True, balance=True):
    words = text.split()

    def greedy(mw):
        lines, cur = [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if cur and L(f, t, rtl) > mw:
                lines.append(cur); cur = w
            else:
                cur = t
        return lines + ([cur] if cur else [])

    lines = greedy(max_w)
    if balance and len(lines) > 1:
        lo, hi = max_w * 0.45, max_w
        for _ in range(14):
            mid = (lo + hi) / 2
            t = greedy(mid)
            if len(t) == len(lines) and all(L(f, x, rtl) <= mid + 1 for x in t):
                lines, hi = t, mid
            else:
                lo = mid
    return lines


class Canvas:
    def __init__(self, bg="white"):
        self.bg = BG[bg]
        self.im = Image.new("RGB", (W, H), self.bg)
        self.d = ImageDraw.Draw(self.im)

    def text_lines(self, lines, f, size, y, lh, colour=INK, rtl=True, cx=W / 2, spans=None):
        """Draw centred lines from top y. `spans`: words to colour red (e.g. رَبَّنَا)."""
        for line in lines:
            base = y + size * lh * 0.72
            if spans and any(normalize(s) in normalize(line).split() for s in spans):
                self._mixed(line, f, cx, base, spans, colour)
            else:
                self.d.text((cx, base), line, font=f, fill=colour, anchor="ms",
                            direction="rtl" if rtl else "ltr", language="ar" if rtl else "en")
            y += size * lh
        return y

    def _mixed(self, line, f, cx, base, spans, colour):
        # Arabic letters never join across a space, so each word can be drawn on its own
        words = line.split(" ")
        total = L(f, line)
        right = cx + total / 2
        for i, w in enumerate(words):
            prefix = " ".join(words[:i]) + " "
            xr = right - L(f, prefix) if i else right
            red = any(normalize(sp) == normalize(w.lstrip("﴿")) for sp in spans)
            if red and w.startswith("﴿"):
                self.d.text((xr, base), "﴿", font=f, fill=colour, anchor="rs", direction="rtl", language="ar")
                xr -= L(f, "﴿")
                w = w[1:]
            self.d.text((xr, base), w, font=f, fill=RED if red else colour, anchor="rs", direction="rtl", language="ar")

    def pill(self, text, cy, size=28, colour=RED):
        f = F(AR, size)
        tw = L(f, text)
        pad_x, h = 26, size * 1.55
        x0, x1 = W / 2 - tw / 2 - pad_x, W / 2 + tw / 2 + pad_x
        self.d.rounded_rectangle((x0, cy, x1, cy + h), radius=h / 2, outline=colour, width=2)
        self.d.text((W / 2, cy + h * 0.68), text, font=f, fill=colour, anchor="ms", direction="rtl", language="ar")
        return cy + h

    def emblem(self, size, cy):
        e = EMBLEM.resize((size, int(size * EMBLEM.height / EMBLEM.width)), Image.LANCZOS)
        self.im.paste(e, (int(W / 2 - e.width / 2), int(cy - e.height / 2)), e)

    def footer(self, counter=None, emblem=False):
        f = F(LATR, 25, 500)
        y = H - 52
        if counter:
            self.d.text((90, y), HANDLE, font=f, fill=MUTED, anchor="ls")
            self.d.text((W - 90, y), counter, font=F(AR, 28), fill=MUTED, anchor="rs", direction="rtl", language="ar")
        else:
            self.d.text((W / 2, y), HANDLE, font=f, fill=MUTED, anchor="ms")
        if emblem:
            self.emblem(64, H - 118)

    def save(self, path):
        self.im.save(path, "JPEG", quality=93)


def fit_block(text, max_w, max_h, smax, smin, lh, font=AR, step=2):
    for s in range(smax, smin - 1, -step):
        f = F(font, s)
        lines = wrap(f, text, max_w)
        if len(lines) * s * lh <= max_h:
            return f, s, lines
    f = F(font, smin)
    return f, smin, wrap(f, text, max_w)


def en_block(text, max_w=820, size=30):
    f = F(LAT, size, 500)
    return f, size, wrap(f, text, max_w, rtl=False)


# ------------------------------------------------------------------------- layouts
def cover(path, tag, item, bg, counter):
    """Carousel cover: the day's strongest short dua, large. Small tag + small emblem."""
    c = Canvas(bg)
    c.text_lines([tag], F(AR, 38), 38, 92, 1.4, RED)
    f, s, lines = fit_block(item["display"], 880, 640, 104, 56, 1.72)
    th = len(lines) * s * 1.72
    extra = 34 + 28 * 1.55 + 20 + 34
    y = (H - th - extra) / 2 - 10
    y = c.text_lines(lines, f, s, y, 1.72)
    if item.get("count"):
        y = c.pill(item["count"], y + 34, 28)
    c.text_lines([item["source"]], F(AR, 25), 25, y + 16, 1.4, MUTED)
    # swipe hint + emblem
    hint = "اسْحَبْ لِبَقِيَّةِ الْأَذْكَارِ"
    hf = F(AR, 26)
    c.text_lines([hint], hf, 26, H - 220, 1.4, MUTED)
    ax = W / 2 - L(hf, hint) / 2 - 22
    ay = H - 220 + 26 * 1.4 * 0.55
    c.d.line((ax - 34, ay, ax, ay), fill=MUTED, width=2)
    c.d.line((ax - 34, ay, ax - 24, ay - 8), fill=MUTED, width=2)
    c.d.line((ax - 34, ay, ax - 24, ay + 8), fill=MUTED, width=2)
    c.footer(counter, emblem=True)
    c.save(path)


def slide(path, item, bg, counter):
    c = Canvas(bg)
    f, s, lines = fit_block(item["display"], 880, 820, 66, 34, 1.85)
    head = F(AR, 36)
    th = 36 * 1.5 + 18 + len(lines) * s * 1.85 + 28 + (28 * 1.55 if item.get("count") else 0) + 18 + 34
    y = (H - th) / 2 - 20
    y = c.text_lines([f"• {item['label']}"], head, 36, y, 1.5, RED) + 18
    y = c.text_lines(lines, f, s, y, 1.85) + 28
    if item.get("count"):
        y = c.pill(item["count"], y, 28)
    c.text_lines([item["source"]], F(AR, 25), 25, y + 16, 1.4, MUTED)
    c.footer(counter)
    c.save(path)


def dense(path, title, items, bg, counter=None, emblem=True):
    """Several athkar on one page: red bullet headings, repeat counts, sources. The saveable kind."""
    c = Canvas(bg)
    top, bottom = 92, H - (190 if emblem else 120)
    for s in range(54, 25, -1):
        f = F(AR, s)
        blocks = []
        total = s * 1.4 + 30
        for it in items:
            lines = wrap(f, it["display"], 900)
            hl = 1 if it.get("label") or it.get("count") else 0
            h = hl * 28 * 1.45 + len(lines) * s * 1.75 + 21 * 1.35 + 22
            blocks.append((it, lines, h))
            total += h
        if total <= bottom - top:
            break
    y = top + max(0, (bottom - top - total) / 2)
    y = c.text_lines([title], F(ARB, s + 8), s + 8, y, 1.4, RED) + 30
    for it, lines, h in blocks:
        if it.get("label") or it.get("count"):
            hd = " · ".join(x for x in (it.get("label"), f"({it['count']})" if it.get("count") else None) if x)
            y = c.text_lines([f"• {hd}"], F(AR, 28), 28, y, 1.45, RED)
        y = c.text_lines(lines, f, s, y, 1.75)
        y = c.text_lines([it["source"]], F(AR, 21), 21, y, 1.35, MUTED) + 22
    c.footer(counter, emblem=emblem)
    c.save(path)


def oneline(path, label, text, source, translation, bg, note=None):
    c = Canvas(bg)
    f, s, lines = fit_block(text, 880, 560, 112, 64, 1.6)
    blocks = []
    th = len(lines) * s * 1.6
    if label:
        th += 36 * 1.5 + 30
    nf = None
    if note:
        nf, ns, nl = fit_block(note, 860, 260, 40, 30, 1.8)
        th += len(nl) * ns * 1.8 + 30
    ef, es, el = en_block(translation) if translation else (None, 0, [])
    th += len(el) * es * 1.35 + 30 + 34
    y = (H - th) / 2 - 40
    if label:
        y = c.text_lines([label], F(AR, 36), 36, y, 1.5, RED) + 30
    y = c.text_lines(lines, f, s, y, 1.6) + 30
    if note:
        y = c.text_lines(nl, nf, ns, y, 1.8, MUTED) + 30
    if el:
        y = c.text_lines(el, ef, es, y, 1.35, MUTED, rtl=False) + 22
    c.text_lines([source], F(AR, 25), 25, y, 1.4, MUTED)
    c.footer(emblem=True)
    c.save(path)


def standard(path, label, text, source, translation, bg):
    c = Canvas(bg)
    ef, es, el = en_block(translation) if translation else (None, 0, [])
    avail = 900 - len(el) * es * 1.35
    f, s, lines = fit_block(text, 880, avail, 76, 36, 1.85)
    th = (36 * 1.5 + 26 if label else 0) + len(lines) * s * 1.85 + 30 + len(el) * es * 1.35 + 22 + 34
    y = (H - th) / 2 - 40
    if label:
        y = c.text_lines([label], F(AR, 34), 34, y, 1.5, RED) + 26
    y = c.text_lines(lines, f, s, y, 1.85) + 30
    if el:
        y = c.text_lines(el, ef, es, y, 1.35, MUTED, rtl=False) + 22
    c.text_lines([source], F(AR, 25), 25, y, 1.4, MUTED)
    c.footer(emblem=True)
    c.save(path)


def rabbana(path, title, verses, bg):
    """Quranic duas starting with رَبَّنَا, the word in red."""
    c = Canvas(bg)
    top, bottom = 92, H - 190
    for s in range(54, 27, -1):
        f = F(AR, s)
        blocks, total = [], s * 1.4 + 30
        for text, ref in verses:
            lines = wrap(f, text, 900)
            h = len(lines) * s * 1.75 + 21 * 1.35 + 24
            blocks.append((lines, ref, h)); total += h
        if total <= bottom - top:
            break
    y = top + max(0, (bottom - top - total) / 2)
    y = c.text_lines([title], F(ARB, s + 10), s + 10, y, 1.4, RED) + 30
    for lines, ref, h in blocks:
        y = c.text_lines(lines, f, s, y, 1.75, spans=["رَبَّنَا", "رَبِّ"])
        y = c.text_lines([ref], F(AR, 21), 21, y, 1.35, MUTED) + 24
    c.footer(emblem=True)
    c.save(path)
