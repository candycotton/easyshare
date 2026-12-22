import os
from pathlib import Path

import yaml

STUDIO_DIR = Path(__file__).resolve().parent.parent          # studio/
REPO_DIR = STUDIO_DIR.parent                                  # repo root
DATA_DIR = REPO_DIR / "almeemra"
LIBRARY_DIR = DATA_DIR / "library"
OUT_DIR = DATA_DIR / "studio-out"
QUEUE_FILE = DATA_DIR / "queue.json"
CACHE_DIR = Path(os.environ.get("STUDIO_CACHE", Path.home() / ".cache" / "almeemra-studio"))


def load_config(path=None):
    path = Path(path or os.environ.get("STUDIO_CONFIG", STUDIO_DIR / "config.yaml"))
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    # Paid generation needs TWO switches: generation.paid_enabled in this file AND
    # STUDIO_ALLOW_PAID=true for the run (the "allow_paid" box in the GitHub workflow).
    cfg["generation"]["paid_enabled"] = bool(cfg["generation"]["paid_enabled"]) and os.environ.get("STUDIO_ALLOW_PAID") == "true"
    if os.environ.get("STUDIO_PROVIDER"):
        cfg["generation"]["provider"] = os.environ["STUDIO_PROVIDER"]
    return cfg


def font_path(cfg, key):
    return str(STUDIO_DIR / cfg["typography"][key])


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
