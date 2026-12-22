"""Spend ledger and hard budget cap for paid generation."""
import json
from datetime import datetime, timezone

from .config import LIBRARY_DIR

LEDGER = LIBRARY_DIR / "spend.json"


class BudgetExceeded(RuntimeError):
    pass


class PaidGenerationDisabled(RuntimeError):
    pass


def estimate(cfg, model, width=None, height=None, seconds=None, count=1):
    p = cfg["budget"]["prices"].get(model)
    if p is None:
        raise BudgetExceeded(f"no price known for model '{model}': add it to budget.prices before using it")
    if "per_second" in p and seconds:
        return round(p["per_second"] * seconds * count, 4)
    if "per_megapixel" in p and width:
        import math
        return round(p["per_megapixel"] * math.ceil(width * height / 1e6) * count, 4)
    return round(p.get("per_image", 0.0) * count, 4)


class Ledger:
    def __init__(self, cfg):
        self.cfg = cfg
        self.entries = json.loads(LEDGER.read_text()) if LEDGER.exists() else []
        self.run_spend = 0.0

    def month_total(self):
        m = datetime.now(timezone.utc).strftime("%Y-%m")
        return round(sum(e["usd"] for e in self.entries if e["at"].startswith(m)), 4)

    def authorize(self, usd, what):
        b = self.cfg["budget"]
        if usd <= 0:
            return
        if not self.cfg["generation"]["paid_enabled"]:
            raise PaidGenerationDisabled(f"paid generation is off (generation.paid_enabled=false): {what} ≈ ${usd:.2f} not spent")
        if self.month_total() + usd > b["monthly_usd"]:
            raise BudgetExceeded(f"{what} ≈ ${usd:.2f} would pass the monthly cap ${b['monthly_usd']:.2f} (spent ${self.month_total():.2f})")
        if self.run_spend + usd > b["max_per_run_usd"]:
            raise BudgetExceeded(f"{what} ≈ ${usd:.2f} would pass the per-run cap ${b['max_per_run_usd']:.2f}")

    def record(self, usd, what, model):
        if usd <= 0:
            return
        self.run_spend += usd
        self.entries.append({"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "usd": usd, "what": what, "model": model})
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        LEDGER.write_text(json.dumps(self.entries, indent=1) + "\n")
