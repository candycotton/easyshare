"""Re-plan and re-render @alif.laam.mim.ra posts from START_DAY on, in the new design.
Writes images into OUT/img with the same names the posting tasks expect, and OUT/manifest.json."""
import copy
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import layouts as Lt
import verify
from content import EVENING, MORNING, SPECIALS

REPO = Path(__file__).resolve().parents[2] / "almeemra"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "out")
START_DAY = 8                      # 2026-12-23: first day not yet posted
BASE = "https://raw.githubusercontent.com/candycotton/easyshare/master/almeemra/img"
AR_DIG = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def display(item):
    if item.get("ref"):
        s, a0, a1 = item["ref"]
        txt, _, _ = verify.resolve_quran({"surah": s, "ayah_from": a0, "ayah_to": a1})
        return txt
    return item["text"]


for lst in (MORNING, EVENING):
    for it in lst:
        it["display"] = display(it)

SHORT_WORDS = 22


def plan_carousels(pool, n_days, offset, avoid=None):
    covers = [it for it in pool if len(it["display"].split()) <= SHORT_WORDS and not it.get("ref")]
    rest = sorted(pool, key=lambda it: -len(it["display"].split()))     # long ones first in the rotation
    order = []
    for i in range(len(rest)):                                           # interleave long/short
        order.append(rest[i // 2] if i % 2 == 0 else rest[-(i // 2) - 1])
    seen, rot = set(), []
    for it in order:
        if it["k"] not in seen:
            rot.append(it); seen.add(it["k"])
    days, p, cp = [], offset, offset
    recent = []
    for d in range(n_days):
        for _ in range(len(covers)):
            cover = covers[cp % len(covers)]; cp += 1
            if cover["k"] not in recent[-3:] and not (avoid and avoid(d, cover["k"])):
                break
        recent.append(cover["k"])
        picks = []
        while len(picks) < 3:
            it = rot[p % len(rot)]; p += 1
            if it["k"] != cover["k"] and it["k"] not in {x["k"] for x in picks}:
                picks.append(it)
        dense = None
        if d % 3 == 2:   # every third day the last slide is a one-page list of short athkar
            shorts = [x for x in covers if x["k"] not in {cover["k"], picks[0]["k"], picks[1]["k"]}]
            dense = [shorts[(d + j * 3) % len(shorts)] for j in range(4)]
            dense = list({x["k"]: x for x in dense}.values())
        days.append((cover, picks, dense))
    return days


def caption_head(kind, cover):
    if kind == "m":
        return f"أَذْكَارُ الصَّبَاحِ ☀️\n{cover['display']}\nاسحب لبقية الأذكار ⬅️"
    return f"أَذْكَارُ الْمَسَاءِ 🌙\n{cover['display']}\nاسحب لبقية الأذكار ⬅️"


def parse_midday(cap):
    parts = cap.split("\n\n")
    head, text = parts[0].split("\n", 1)
    return dict(header=head, label=head.replace("🤲", "").strip(), text=text.strip(),
                translation=parts[1].strip(), source=parts[2].strip(), tags=parts[-1].strip())


def special_caption(sp, tags):
    if sp["layout"] == "list":
        body = sp["title"] + "\n" + "\n".join(f"• {it['text']}" + (f" ({it['count']})" if it.get("count") else "") + f" — {it['source']}" for it in sp["items"])
        return f"{sp['header']} 🤲\n{body}\n\n{sp['translation']}\n\n{tags}"
    if sp["layout"] == "rabbana":
        body = "\n".join(f"{t} — {r}" for t, r in sp["_verses"])
        return f"{sp['header']}\n{body}\n\n{sp['translation']}\n\n{tags}"
    extra = f"\n{sp['_note']}" if sp.get("_note") else ""
    return f"{sp['header']}\n{sp['text']}{extra}\n\n{sp['translation']}\n\n{sp['source']}\n\n{tags}"


def main():
    man = json.loads((REPO / "manifest.json").read_text(encoding="utf-8"))
    days = man["days"]
    keep = [d for d in days if d["day"] < START_DAY]
    todo = [d for d in days if d["day"] >= START_DAY]
    (OUT / "img").mkdir(parents=True, exist_ok=True)

    # ---------------- carousels (days that had them) -----------------
    car_days = [d for d in todo if "morning" in d]
    mplan = plan_carousels(MORNING, len(car_days), 0)
    m_cov = [c[0]["k"] for c in mplan]

    def clashes(plan):
        ev = [c[0]["k"] for c in plan]
        n = 0
        for i, k in enumerate(ev):
            near = m_cov[max(0, i - 1): i + 3] + ev[max(0, i - 2): i]
            n += k in near
        return n

    eplan = plan_carousels(EVENING, len(car_days), 5, avoid=lambda d, k: k in m_cov[max(0, d - 1): d + 2])
    print("evening/morning cover clashes:", clashes(eplan))
    new_days = []
    for i, d in enumerate(car_days):
        nd = copy.deepcopy(d)
        dn = f"d{d['day']:02d}"
        for kind, plan, tag, bgs in (("m", mplan, "أَذْكَارُ الصَّبَاحِ", ["white", "white", "beige", "white"]),
                                     ("e", eplan, "أَذْكَارُ الْمَسَاءِ", ["beige", "paper", "beige", "white"])):
            cover, picks, dense = plan[i]
            bg = bgs[i % len(bgs)]
            Lt.cover(OUT / "img" / f"{dn}-{kind}1.jpg", tag, cover, bg, "١ / ٤")
            for j, it in enumerate(picks[:3 if not dense else 2]):
                Lt.slide(OUT / "img" / f"{dn}-{kind}{j + 2}.jpg", it, bg, f"{j + 2} / ٤".translate(AR_DIG))
            if dense:
                title = "أَذْكَارٌ قَصِيرَةٌ لِلصَّبَاحِ" if kind == "m" else "أَذْكَارٌ قَصِيرَةٌ لِلْمَسَاءِ"
                Lt.dense(OUT / "img" / f"{dn}-{kind}4.jpg", title, dense, bg, "٤ / ٤", emblem=False)
            slot = "morning" if kind == "m" else "evening"
            old = nd[slot]["caption"]
            tags = old.split("\n\n", 1)[1]
            nd[slot]["caption"] = caption_head(kind, cover) + "\n\n" + tags
            nd[slot]["athkar"] = [cover["k"]] + [x["k"] for x in picks[:3 if not dense else 2]] + (["dense:" + ",".join(x["k"] for x in dense)] if dense else [])
        new_days.append(nd)
    by_day = {d["day"]: d for d in new_days}

    # ---------------- midday: planned duas + specials, new layouts ----------
    regular = [parse_midday(d["midday"]["caption"]) for d in todo]
    tags = regular[0]["tags"]
    tue = ["sleep", "after_prayer", "karb", "rabbana", "two_words", "protection"]
    fri = ["salawat_short", "salawat_ibrahimiyya"]
    start = date.fromisoformat(todo[0]["date"])
    out_days, r, t_i, f_i, k = [], 0, 0, 0, 0
    bg_cycle = ["white", "beige", "white", "paper", "white", "grey"]
    while r < len(regular):
        day_no = START_DAY + k
        dt = start + timedelta(days=k)
        dn = f"d{day_no:02d}"
        path = OUT / "img" / f"{dn}-d1.jpg"
        bg = bg_cycle[k % len(bg_cycle)]
        wd = dt.weekday()   # Mon=0 … Fri=4
        if wd == 4:
            key = fri[f_i % 2]; f_i += 1
        elif wd == 1 and t_i < len(tue):
            key = tue[t_i]; t_i += 1
        else:
            key = None
        if key:
            sp = copy.deepcopy(SPECIALS[key])
            if sp["layout"] == "list":
                items = [dict(it, display=it["text"]) for it in sp["items"]]
                Lt.dense(path, sp["title"], items, bg)
            elif sp["layout"] == "rabbana":
                verses = []
                for s_, a0, a1, wr in sp["refs"]:
                    ref = {"surah": s_, "ayah_from": a0, "ayah_to": a1}
                    if wr:
                        ref["words"] = list(wr)
                    txt, lab, _ = verify.resolve_quran(ref)
                    verses.append((txt, lab))
                sp["_verses"] = verses
                Lt.rabbana(path, sp["title"], verses, bg)
            elif sp["layout"] == "oneline":
                note = None
                if sp.get("note_ref"):
                    s_, a0, a1 = sp["note_ref"]
                    note = verify.resolve_quran({"surah": s_, "ayah_from": a0, "ayah_to": a1})[0]
                    sp["_note"] = note
                Lt.oneline(path, sp["label"], sp["text"], sp["source"], sp["translation"], bg, note=note)
            else:
                Lt.standard(path, sp["label"], sp["text"], sp["source"], sp["translation"], bg)
            cap = special_caption(sp, tags)
            kind = f"special:{key}"
        else:
            it = regular[r]; r += 1
            if len(it["text"].split()) <= 9:
                Lt.oneline(path, it["label"], it["text"], it["source"], it["translation"], bg)
            else:
                Lt.standard(path, it["label"], it["text"], it["source"], it["translation"], bg)
            cap = f"{it['header']}\n{it['text']}\n\n{it['translation']}\n\n{it['source']}\n\n{it['tags']}"
            kind = "dua"
        entry = by_day.get(day_no) or {"day": day_no, "date": dt.isoformat()}
        entry["date"] = dt.isoformat()
        entry["midday"] = {"image_url": f"{BASE}/{dn}-d1.jpg", "caption": cap, "kind": kind}
        by_day[day_no] = entry
        k += 1

    man["days"] = keep + [by_day[n] for n in sorted(by_day)]
    man["design"] = {"version": 2, "from_day": START_DAY, "note": "dua-as-cover carousels, small emblem, red headings and counts, varied midday layouts"}
    (OUT / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("days:", len(man["days"]), "last:", man["days"][-1]["date"], "images:", len(list((OUT / "img").glob("*.jpg"))))


if __name__ == "__main__":
    main()
