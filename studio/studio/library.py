"""Reusable background library with metadata, usage tracking and no-repeat selection."""
import json
from datetime import datetime, timezone
from pathlib import Path

from .config import LIBRARY_DIR, REPO_DIR

LIB_FILE = LIBRARY_DIR / "library.json"
FIELDS = ("id", "kind", "category", "subcategory", "tone", "dominant_colour", "themes", "prompt",
          "provider", "model", "cost_usd", "usage_rights", "is_ai_generated", "publishable",
          "created_at", "usage_count", "last_used", "file", "width", "height", "seconds", "loopable", "source_image")


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Library:
    def __init__(self, path=LIB_FILE):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {"assets": [], "history": []}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    @property
    def assets(self):
        return self.data["assets"]

    def add(self, **meta):
        meta.setdefault("created_at", now())
        meta.setdefault("usage_count", 0)
        meta.setdefault("last_used", None)
        self.assets.append({k: meta.get(k) for k in FIELDS})
        return self.assets[-1]

    def get(self, asset_id):
        return next((a for a in self.assets if a["id"] == asset_id), None)

    def abspath(self, asset):
        return REPO_DIR / asset["file"]

    def count(self, kind, publishable_only=True):
        return sum(1 for a in self.assets if a["kind"] == kind and (a["publishable"] or not publishable_only))

    def recent_ids(self, n):
        return [h["asset_id"] for h in self.data["history"][-n:]]

    def select(self, kind, categories, min_gap=6, require_publishable=False):
        """Best fitting asset that was not used in the last `min_gap` posts.
        Order: category fit (earlier = better) → fewest uses → oldest last use."""
        recent = set(self.recent_ids(min_gap))
        last = self.recent_ids(1)
        pool = [a for a in self.assets if a["kind"] == kind and (a["publishable"] or not require_publishable)]
        rank = {c: i for i, c in enumerate(categories)}

        def key(a):
            fit = rank.get((a["category"], a["subcategory"]), len(rank) + (0 if any(c[0] == a["category"] for c in categories) else 50))
            return (fit, a["usage_count"], a["last_used"] or "")

        fresh = sorted((a for a in pool if a["id"] not in recent), key=key)
        if fresh:
            return fresh[0]
        # everything was used recently: still never repeat the immediately previous one
        others = sorted((a for a in pool if a["id"] not in last), key=key)
        return others[0] if others else None

    def best_fit_is_good(self, asset, categories, top=3):
        return asset is not None and (asset["category"], asset["subcategory"]) in categories[:top]

    def mark_used(self, asset, post_id):
        asset["usage_count"] += 1
        asset["last_used"] = now()
        self.data["history"].append({"asset_id": asset["id"], "post_id": post_id, "at": asset["last_used"]})
