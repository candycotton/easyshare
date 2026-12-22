"""Command line: python -m studio.cli <command>  (run from the studio/ folder)."""
import argparse
import json
import sys

from . import pipeline, verify
from .budget import Ledger, estimate
from .config import load_config
from .library import Library


def cmd_verify(cfg, a):
    bad = 0
    for it in pipeline.load_bank():
        r = verify.verify_item(it)
        m = r.get("match") or {}
        extra = f"match {m.get('ratio')} (dataset #{m.get('dataset_number')})" if m else r.get("source_label", "")
        print(f"{r['status']:15} {it['id']:22} {extra} {r.get('reason', '')}")
        bad += r["status"] == "blocked"
    return 1 if bad else 0


def cmd_plan(cfg, a):
    lib = Library()
    gi, gv = cfg["library"]["target_images"], cfg["library"]["target_videos"]
    have_i, have_v = lib.count("image"), lib.count("video")
    im, vm, secs = cfg["generation"]["image_model"], cfg["generation"]["video_model"], cfg["generation"]["video_clip_seconds"]
    ci = estimate(cfg, im, 1088, 1360) * max(0, gi - have_i)
    cv = (estimate(cfg, im, 1088, 1920) + estimate(cfg, vm, seconds=secs)) * max(0, gv - have_v)
    print(json.dumps({"library": {"images": f"{have_i}/{gi}", "videos": f"{have_v}/{gv}"},
                      "to_generate": {"images": max(0, gi - have_i), "videos": max(0, gv - have_v)},
                      "estimated_usd": {"images": round(ci, 2), "videos": round(cv, 2), "total": round(ci + cv, 2)},
                      "spent_this_month_usd": Ledger(cfg).month_total(), "monthly_cap_usd": cfg["budget"]["monthly_usd"],
                      "paid_generation_enabled": cfg["generation"]["paid_enabled"]}, ensure_ascii=False, indent=1))
    return 0


def cmd_build_library(cfg, a):
    from .pipeline import Workspace, generate_asset
    from .providers import get_provider
    ws = Workspace(a.dry_run)
    ledger = Ledger(cfg)
    prov = get_provider(cfg, ledger)
    cats = [(c, s) for c, subs in cfg["background_categories"].items() for s in subs]
    if not cfg["library"]["allow_people"]:
        cats = [c for c in cats if c != ("archival", "daily_life")] + [("archival", "daily_life")]
    log = []
    for kind, n in (("image", a.images), ("video", a.videos)):
        have = {(x["category"], x["subcategory"]) for x in ws.library.assets if x["kind"] == kind}
        order = [c for c in cats if c not in have] + cats
        for i in range(n):
            try:
                generate_asset(cfg, ws, prov, kind, order[i % len(order)], log)
            except Exception as e:  # budget, disabled, provider error: stop cleanly
                log.append(f"stopped: {e}")
                break
    ws.save()
    print("\n".join(log))
    print(f"library: {ws.lib_dir}")
    return 0


def cmd_run(cfg, a):
    ws, made, log = pipeline.run(cfg, count=a.count, dry_run=a.dry_run, kind=a.kind, content_id=a.content)
    print("\n".join(log))
    print(f"output: {ws.root}")
    return 0 if all(m["validation"]["ok"] for m in made) else 2


def cmd_samples(cfg, a):
    ws, made, log = pipeline.samples(cfg)
    print("\n".join(log))
    print(f"output: {ws.root}")
    return 0


def cmd_status(cfg, a):
    e = pipeline.set_status(a.post, a.status)
    print(e["id"], e["status"])
    return 0


def cmd_record(cfg, a):
    e = pipeline.record(a.post, a.status, a.media_id, a.error)
    print(e["id"], e["status"], e["publish"])
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="studio")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify", help="check every content item against the Quran/hadith corpora")
    sub.add_parser("plan", help="library status and cost estimate for filling it")
    b = sub.add_parser("build-library", help="generate backgrounds into the library")
    b.add_argument("--images", type=int, default=0)
    b.add_argument("--videos", type=int, default=0)
    b.add_argument("--dry-run", action="store_true")
    r = sub.add_parser("run", help="make the next post(s) and queue them")
    r.add_argument("--count", type=int, default=1)
    r.add_argument("--kind", choices=["image", "reel"])
    r.add_argument("--content", help="content id from bank.json")
    r.add_argument("--dry-run", action="store_true")
    sub.add_parser("samples", help="dry run: 5 images + 5 reels for visual approval")
    s = sub.add_parser("status", help="approve or reject a queued post")
    s.add_argument("post")
    s.add_argument("status", choices=["approved", "rejected", "pending_approval"])
    rc = sub.add_parser("record", help="record a publishing result")
    rc.add_argument("post")
    rc.add_argument("status", choices=["published", "failed"])
    rc.add_argument("--media-id")
    rc.add_argument("--error")
    a = p.parse_args(argv)
    cfg = load_config()
    return {"verify": cmd_verify, "plan": cmd_plan, "build-library": cmd_build_library, "run": cmd_run, "samples": cmd_samples,
            "status": cmd_status, "record": cmd_record}[a.cmd](cfg, a)


if __name__ == "__main__":
    sys.exit(main())
