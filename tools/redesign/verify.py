"""Authenticity checks.

Quran: the displayed text is never typed by hand. It is taken verbatim from the
Tanzil "simple" text (via fawazahmed0/quran-api) by surah/ayah reference.

Hadith & dua: the exact wording in the content bank is searched for in the Arabic
text of the cited collection (fawazahmed0/hadith-api). A match above the
threshold marks it auto_verified; a near match is sent to a human; no match blocks
the item. Numbering schemes differ between editions, so the dataset number where
the text was found is recorded next to the cited reference.
"""
import difflib
import re
import json
import time
from datetime import datetime, timezone

import requests

import arabic
from pathlib import Path
CACHE_DIR = Path.home() / ".cache" / "almeemra-studio"

RAW = "https://raw.githubusercontent.com/fawazahmed0"
QURAN_URL = f"{RAW}/quran-api/1/editions/ara-quransimple.json"
HADITH_URL = f"{RAW}/hadith-api/1/editions/ara-{{c}}.json"
COLLECTIONS = {
    "bukhari": "صحيح البخاري", "muslim": "صحيح مسلم", "abudawud": "سنن أبي داود",
    "tirmidhi": "جامع الترمذي", "nasai": "سنن النسائي", "ibnmajah": "سنن ابن ماجه",
    "malik": "موطأ مالك", "nawawi": "الأربعون النووية", "qudsi": "الأحاديث القدسية",
}
SAHIHAYN = {"bukhari", "muslim"}
AUTO_THRESHOLD = 0.92
REVIEW_THRESHOLD = 0.75

SURAHS = ("الفاتحة البقرة آل_عمران النساء المائدة الأنعام الأعراف الأنفال التوبة يونس هود يوسف الرعد إبراهيم الحجر النحل "
          "الإسراء الكهف مريم طه الأنبياء الحج المؤمنون النور الفرقان الشعراء النمل القصص العنكبوت الروم لقمان السجدة "
          "الأحزاب سبأ فاطر يس الصافات ص الزمر غافر فصلت الشورى الزخرف الدخان الجاثية الأحقاف محمد الفتح الحجرات ق "
          "الذاريات الطور النجم القمر الرحمن الواقعة الحديد المجادلة الحشر الممتحنة الصف الجمعة المنافقون التغابن الطلاق "
          "التحريم الملك القلم الحاقة المعارج نوح الجن المزمل المدثر القيامة الإنسان المرسلات النبأ النازعات عبس التكوير "
          "الانفطار المطففين الانشقاق البروج الطارق الأعلى الغاشية الفجر البلد الشمس الليل الضحى الشرح التين العلق القدر "
          "البينة الزلزلة العاديات القارعة التكاثر العصر الهمزة الفيل قريش الماعون الكوثر الكافرون النصر المسد الإخلاص "
          "الفلق الناس").split()
SURAHS = [s.replace("_", " ") for s in SURAHS]
assert len(SURAHS) == 114


def _cached(name, url):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    p = CACHE_DIR / name
    if not p.exists() or p.stat().st_size < 1000:
        for attempt in range(3):
            try:
                r = requests.get(url, timeout=120)
                r.raise_for_status()
                p.write_bytes(r.content)
                break
            except requests.RequestException:
                if attempt == 2:
                    raise
                time.sleep(3)
    return json.loads(p.read_text(encoding="utf-8"))


_quran = None
_hadith = {}


def quran():
    global _quran
    if _quran is None:
        _quran = {(v["chapter"], v["verse"]): v["text"] for v in _cached("quran-simple.json", QURAN_URL)["quran"]}
    return _quran


def hadith_collection(c):
    if c not in _hadith:
        data = _cached(f"hadith-{c}.json", HADITH_URL.format(c=c))["hadiths"]
        _hadith[c] = [(h["hadithnumber"], h["text"], arabic.words(h["text"])) for h in data]
    return _hadith[c]


def surah_name(n):
    return SURAHS[n - 1]


def resolve_quran(ref):
    """Return (display_text, source_label, verses) for {"surah", "ayah_from", "ayah_to", "words"}."""
    s, a0 = ref["surah"], ref["ayah_from"]
    a1 = ref.get("ayah_to", a0)
    q = quran()
    parts, verses = [], []
    for a in range(a0, a1 + 1):
        if (s, a) not in q:
            raise ValueError(f"Quran {s}:{a} does not exist")
        t = q[(s, a)]
        verses.append(t)
        if ref.get("words") and a0 == a1:
            w = t.split()
            i, j = ref["words"]
            t = " ".join(w[i:j])
        t = " ".join(x for x in t.split() if x != "\u06DE")          # drop the rub-el-hizb sign
        if ref.get("words"):
            t = re.sub(r"\s*[\u06D6-\u06DC]$", "", t)                 # no pause mark at a cut
        marker = "" if ref.get("words") else f" \u06DD{arabic.to_arabic_digits(a)}"
        parts.append(t + marker)
    span = arabic.to_arabic_digits(a0) if a0 == a1 else f"{arabic.to_arabic_digits(a0)}–{arabic.to_arabic_digits(a1)}"
    return "﴿" + " ".join(parts) + "﴾", f"سورة {surah_name(s)} {span}", verses


def _match_ratio(needle, hay):
    sm = difflib.SequenceMatcher(None, needle, hay, autojunk=False)
    return sum(b.size for b in sm.get_matching_blocks()) / max(1, len(needle))


def find_hadith_text(collection, text, cited_number=None):
    needle = arabic.words(text)
    if not needle:
        return {"ratio": 0.0}
    coll = hadith_collection(collection)
    nset = set(needle)
    scored = []
    for num, raw, ws in coll:
        ov = len(nset.intersection(ws))
        if ov >= max(2, int(len(nset) * 0.5)):
            scored.append((ov, num, raw, ws))
    scored.sort(key=lambda x: -x[0])
    best = {"ratio": 0.0}
    for ov, num, raw, ws in scored[:40]:
        r = _match_ratio(needle, ws)
        if r > best["ratio"] or (r == best["ratio"] and num == cited_number):
            best = {"ratio": round(r, 3), "dataset_number": num}
    best["cited_number_matches"] = best.get("dataset_number") == cited_number
    return best


def verify_item(item):
    """Return a verification record. Never mutates the displayed wording."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    t = item["type"]
    rec = {"checked_at": now}
    override = item.get("verification_override")

    if item.get("quran_ref"):
        try:
            text, label, _ = resolve_quran(item["quran_ref"])
            rec.update(status="auto_verified", method="quran_corpus", text=text, source_label=label)
        except ValueError as e:
            rec.update(status="blocked", reason=str(e))
        return rec

    if t in ("hadith", "dua", "educational") and item.get("source", {}).get("collection"):
        src = item["source"]
        c = src["collection"]
        if c not in COLLECTIONS:
            rec.update(status="needs_review", reason=f"collection '{c}' is not in the verification dataset")
        else:
            m = find_hadith_text(c, item["text"], src.get("number"))
            rec.update(method="hadith_corpus", match=m)
            if m["ratio"] >= AUTO_THRESHOLD:
                rec["status"] = "auto_verified"
            elif m["ratio"] >= REVIEW_THRESHOLD:
                rec.update(status="needs_review", reason=f"wording differs from {COLLECTIONS[c]} (match {m['ratio']:.0%})")
            else:
                rec.update(status="blocked", reason=f"text not found in {COLLECTIONS[c]}")
            if item.get("note"):
                mn = find_hadith_text(c, item["note"], src.get("number"))
                rec["note_match"] = mn
                if mn["ratio"] < AUTO_THRESHOLD:
                    rec.update(status="needs_review", reason="the note line is not verbatim from the source")
            if rec["status"] == "auto_verified" and c not in SAHIHAYN and not item.get("grade"):
                rec.update(status="needs_review", reason="outside Bukhari/Muslim: add a grade and who graded it")
        rec["source_label"] = src.get("display")
    elif t == "reflection":
        rec.update(status="needs_review", reason="own words: needs owner approval of the wording")
    else:
        rec.update(status="blocked", reason="no verifiable source given")

    if override and override.get("status") in ("human_verified", "approved") and rec["status"] != "blocked":
        rec.update(status="human_verified", by=override.get("by"), on=override.get("date"))
    return rec


PUBLISHABLE = {"auto_verified", "human_verified"}
