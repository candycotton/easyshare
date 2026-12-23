"""The workflow: select → verify → theme → background → typography → render → caption → validate → queue → record."""
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from . import captions, themes, validate, verify
from .budget import BudgetExceeded, Ledger, PaidGenerationDisabled
from .config import DATA_DIR, LIBRARY_DIR, OUT_DIR, QUEUE_FILE, REPO_DIR, STUDIO_DIR
from .library import Library, now
from .providers import get_provider
from .render import render_image, render_reel

BANK = STUDIO_DIR / "content" / "bank.json"


def load_bank():
    return json.loads(BANK.read_text(encoding="utf-8"))["items"]


class Workspace:
    """Real run: writes into almeemra/. Dry run: an isolated copy under studio-out/dry-run/<stamp>/."""

    def __init__(self, dry_run):
        self.dry_run = dry_run
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        if dry_run:
            self.root = OUT_DIR / "dry-run" / stamp
            self.lib_dir = self.root / "library"
            self.lib_dir.mkdir(parents=True, exist_ok=True)
            if (LIBRARY_DIR / "library.json").exists():
                shutil.copy(LIBRARY_DIR / "library.json", self.lib_dir / "library.json")
            self.queue_file = self.root / "queue.json"
            if QUEUE_FILE.exists():
                shutil.copy(QUEUE_FILE, self.queue_file)
            self.posts_dir = self.root / "posts"
        else:
            self.root = DATA_DIR
            self.lib_dir = LIBRARY_DIR
            self.queue_file = QUEUE_FILE
            self.posts_dir = DATA_DIR / "posts"
        self.posts_dir.mkdir(parents=True, exist_ok=True)
        (self.lib_dir / "images").mkdir(parents=True, exist_ok=True)
        (self.lib_dir / "videos").mkdir(parents=True, exist_ok=True)
        self.library = Library(self.lib_dir / "library.json")
        self.queue = json.loads(self.queue_file.read_text()) if self.queue_file.exists() else {"items": []}

    def save(self):
        self.library.save()
        self.queue_file.write_text(json.dumps(self.queue, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    def rel(self, p):
        return str(Path(p).resolve().relative_to(REPO_DIR))


# ---------------------------------------------------------------------------- 1. select
def next_content(cfg, bank, queue, vcache):
    weights = cfg["schedule"]["content_type_weights"]
    posted = [q["content_id"] for q in queue["items"] if q["status"] != "rejected"]
    by_type = {}
    for it in bank:
        by_type.setdefault(it["type"], []).append(it)
    total = len(posted) + 1
    wsum = sum(weights.values())
    count = {t: sum(1 for cid in posted if any(i["id"] == cid and i["type"] == t for i in bank)) for t in weights}
    order = sorted(weights, key=lambda t: count[t] - weights[t] / wsum * total)
    last_type = next((i["type"] for i in bank if posted and i["id"] == posted[-1]), None)
    for t in order:
        if t == last_type and len(order) > 1 and t != order[-1]:
            continue
        cands = [i for i in by_type.get(t, []) if vcache(i)["status"] in verify.PUBLISHABLE]
        if not cands:
            continue
        uses = {i["id"]: posted.count(i["id"]) for i in cands}
        last_use = {i["id"]: (max((k for k, c in enumerate(posted) if c == i["id"]), default=-1)) for i in cands}
        return min(cands, key=lambda i: (uses[i["id"]], last_use[i["id"]]))
    return None


def next_kind(cfg, queue):
    img, vid = (int(x) for x in cfg["schedule"]["image_to_video_ratio"].split(":"))
    n = len([q for q in queue["items"] if q["status"] != "rejected"])
    return "reel" if vid and n % (img + vid) >= img else "image"


# ---------------------------------------------------------------------------- 4. background
def get_background(cfg, ws, provider, kind, categories, log):
    lib = ws.library
    lk = "image" if kind == "image" else "video"
    gap = cfg["library"]["min_gap_between_reuse"]
    want_publishable = provider.publishable
    asset = lib.select(lk, categories, gap, require_publishable=want_publishable)
    target = cfg["library"]["target_images" if lk == "image" else "target_videos"]
    below_target = lib.count(lk, want_publishable) < target
    too_recent = asset is not None and asset["id"] in lib.recent_ids(gap)
    need_new = asset is None or (below_target and (too_recent or not lib.best_fit_is_good(asset, categories)))
    if need_new or not cfg["library"]["prefer_reuse"]:
        try:
            asset = generate_asset(cfg, ws, provider, lk, categories[0], log)
        except (PaidGenerationDisabled, BudgetExceeded) as e:
            log.append(f"generation skipped: {e}")
            if asset is None:
                raise
    return asset


def generate_asset(cfg, ws, provider, kind, cat_sub, log):
    cat, sub = cat_sub
    lib = ws.library
    n = sum(1 for a in lib.assets if a["kind"] == kind) + 1
    aid = f"{'img' if kind == 'image' else 'vid'}-{cat[:4]}-{sub}-{n:03d}"
    if kind == "image":
        path = ws.lib_dir / "images" / f"{aid}.jpg"
        meta = provider.generate_image(cat, sub, 1080, 1350, path)
        extra = dict(width=1080, height=1350)
    else:
        still = ws.lib_dir / "videos" / f"{aid}-still.jpg"
        smeta = provider.generate_image(cat, sub, 1088, 1920, still, space="centre")
        path = ws.lib_dir / "videos" / f"{aid}.mp4"
        secs = cfg["generation"]["video_clip_seconds"]
        meta = provider.generate_video(still, smeta.get("remote_url"), sub, secs, path, 1080, 1920)
        meta["cost_usd"] = round(meta.get("cost_usd", 0) + smeta.get("cost_usd", 0), 4)
        extra = dict(width=1080, height=1920, seconds=secs, loopable=True, source_image=ws.rel(still))
    log.append(f"generated {aid} with {provider.name} (${meta.get('cost_usd', 0):.2f})")
    tone = "dark" if sub in ("moonlight", "ocean", "rain", "floating_dust", "mosque_corridor") else "light"
    return lib.add(id=aid, kind=kind, category=cat, subcategory=sub, tone=tone, dominant_colour=None,
                   themes=[], prompt=meta.get("prompt"), provider=provider.name, model=meta.get("model"),
                   cost_usd=meta.get("cost_usd", 0), usage_rights=provider.usage_rights,
                   is_ai_generated=provider.name != "placeholder", publishable=provider.publishable,
                   file=ws.rel(path), **extra)


# ---------------------------------------------------------------------------- whole post
def make_post(cfg, ws, item, kind, provider, vrec, log, post_id=None):
    categories = themes.candidate_categories(item)
    bg = get_background(cfg, ws, provider, kind, categories, log)
    prev = ws.library.recent_ids(1)
    post_id = post_id or f"{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{item['id']}"
    out_dir = ws.posts_dir / post_id
    out_dir.mkdir(parents=True, exist_ok=True)
    bg_path = REPO_DIR / bg["file"]
    if kind == "image":
        out = out_dir / "post.jpg"
        rep = render_image(cfg, item, vrec, bg_path, out)
        cover = None
    else:
        out, cover = out_dir / "reel.mp4", out_dir / "cover.jpg"
        rep = render_reel(cfg, item, vrec, bg_path, out, cover)
    cap = captions.caption(cfg, item, rep["spec"])
    for_pub = not ws.dry_run
    val = validate.validate(cfg, item, vrec, rep, out, cap, bg, prev[0] if prev else None, for_publishing=for_pub)
    ws.library.mark_used(bg, post_id)
    base = cfg["account"]["public_base_url"]
    entry = {
        "id": post_id, "created_at": now(), "kind": kind, "content_id": item["id"], "content_type": item["type"],
        "themes": themes.themes_for(item), "background_id": bg["id"], "file": ws.rel(out),
        "url": f"{base}/{ws.rel(out)}", "cover_url": f"{base}/{ws.rel(cover)}" if cover else None,
        "caption": cap, "is_ai_generated": bool(bg.get("is_ai_generated")),
        "verification": {k: vrec.get(k) for k in ("status", "method", "reason", "match", "source_label")},
        "render": {k: v for k, v in rep.items() if k != "spec"}, "validation": val,
        "status": ("rejected" if not val["ok"] else
                   "pending_approval" if cfg["publishing"]["manual_approval"] else "approved"),
        "publish": None,
    }
    ws.queue["items"].append(entry)
    (out_dir / "caption.txt").write_text(cap, encoding="utf-8")
    (out_dir / "post.json").write_text(json.dumps(entry, ensure_ascii=False, indent=1), encoding="utf-8")
    return entry


def run(cfg, count=1, dry_run=True, kind=None, content_id=None, log=None):
    log = log if log is not None else []
    ws = Workspace(dry_run)
    ledger = Ledger(cfg)
    provider = get_provider(cfg, ledger)
    bank = load_bank()
    cache = {}

    def vcache(it):
        if it["id"] not in cache:
            cache[it["id"]] = verify.verify_item(it)
        return cache[it["id"]]

    made = []
    for _ in range(count):
        item = next((i for i in bank if i["id"] == content_id), None) if content_id else next_content(cfg, bank, ws.queue, vcache)
        if item is None:
            log.append("no verified content left to post")
            break
        vrec = vcache(item)
        if vrec["status"] not in verify.PUBLISHABLE and not dry_run:
            log.append(f"skip {item['id']}: {vrec['status']} {vrec.get('reason', '')}")
            continue
        k = kind or next_kind(cfg, ws.queue)
        entry = make_post(cfg, ws, item, k, provider, vrec, log)
        made.append(entry)
        log.append(f"{entry['status']}: {entry['id']} ({k}) bg={entry['background_id']} "
                   f"errors={entry['validation']['errors']} warnings={entry['validation']['warnings']}")
    ws.save()
    return ws, made, log


def record(post_id, status, media_id=None, error=None):
    """Write the publishing result back (called after the publisher posts)."""
    q = json.loads(QUEUE_FILE.read_text())
    e = next(i for i in q["items"] if i["id"] == post_id)
    e["status"] = status
    e["publish"] = {"at": now(), "media_id": media_id, "error": error}
    QUEUE_FILE.write_text(json.dumps(q, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return e


def set_status(post_id, status):
    q = json.loads(QUEUE_FILE.read_text())
    e = next(i for i in q["items"] if i["id"] == post_id)
    if status == "approved" and not e["validation"]["ok"]:
        raise ValueError("cannot approve a post that failed validation")
    e["status"] = status
    QUEUE_FILE.write_text(json.dumps(q, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return e


SAMPLE_IMAGES = ["q-sharh-5-6", "h-dhikr-alive", "d-huda", "e-sayyid-istighfar", "r-delay-not-lost"]
SAMPLE_REELS = ["q-raad-28", "h-hearts-deeds", "d-karb", "e-subhan-100", "r-rain-mercy"]


def samples(cfg, log=None):
    """Five images + five Reels covering all content types, in one dry-run folder."""
    log = log if log is not None else []
    ws = Workspace(dry_run=True)
    provider = get_provider(cfg, Ledger(cfg))
    bank = {i["id"]: i for i in load_bank()}
    made = []
    for kind, ids in (("image", SAMPLE_IMAGES), ("reel", SAMPLE_REELS)):
        for cid in ids:
            item = bank[cid]
            vrec = verify.verify_item(item)
            e = make_post(cfg, ws, item, kind, provider, vrec, log, post_id=f"sample-{kind}-{cid}")
            made.append(e)
            log.append(f"{kind:5} {cid:22} {vrec['status']:15} bg={e['background_id']:28} "
                       f"font={e['render']['font_px']} contrast={e['render']['contrast']} scrim={e['render']['scrim_alpha']} "
                       f"{'%ss' % e['render'].get('seconds') if kind == 'reel' else ''} ok={e['validation']['ok']} "
                       f"warn={len(e['validation']['warnings'])}")
    ws.save()
    return ws, made, log
