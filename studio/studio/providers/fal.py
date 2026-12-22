"""fal.ai queue API: one key for many image and video models, billed per output."""
import requests

from .base import Provider
from .. import prompts
from ..budget import estimate

QUEUE = "https://queue.fal.run"


class FalProvider(Provider):
    name = "fal"

    def _run(self, model, payload):
        headers = {"Authorization": f"Key {self.env('FAL_KEY')}", "Content-Type": "application/json"}
        r = requests.post(f"{QUEUE}/{model}", json=payload, headers=headers, timeout=60)
        r.raise_for_status()
        job = r.json()

        def check():
            s = requests.get(job["status_url"], headers=headers, timeout=60)
            s.raise_for_status()
            st = s.json().get("status")
            if st in ("FAILED", "ERROR"):
                raise RuntimeError(f"fal job failed: {s.text[:300]}")
            return st == "COMPLETED", None

        self.poll(check)
        res = requests.get(job["response_url"], headers=headers, timeout=60)
        res.raise_for_status()
        return res.json()

    def generate_image(self, category, subcategory, width, height, out_path, space="upper third"):
        model = self.cfg["generation"]["image_model"]
        gw, gh = (width + 15) // 16 * 16, (height + 15) // 16 * 16
        usd = estimate(self.cfg, model, gw, gh)
        what = f"image {category}/{subcategory}"
        self.ledger.authorize(usd, what)
        prompt = prompts.image_prompt(category, subcategory, space)
        out = self._run(model, {"prompt": prompt, "image_size": {"width": gw, "height": gh},
                                "num_images": 1, "output_format": "jpeg", "safety_tolerance": "2"})
        url = out["images"][0]["url"]
        self.download(url, out_path)
        self.ledger.record(usd, what, model)
        return {"prompt": prompt, "model": model, "cost_usd": usd, "remote_url": url}

    def generate_video(self, still_path, still_url, subcategory, seconds, out_path, width, height):
        model = self.cfg["generation"]["video_model"]
        usd = estimate(self.cfg, model, seconds=seconds)
        what = f"video {subcategory}"
        self.ledger.authorize(usd, what)
        prompt = prompts.video_prompt(subcategory)
        if not still_url:
            raise RuntimeError("image-to-video needs a public URL of the still (generate it with fal first)")
        out = self._run(model, {"prompt": prompt, "image_url": still_url, "duration": str(seconds),
                                "negative_prompt": "camera shake, fast motion, cuts, text, people, blur, distortion"})
        self.download(out["video"]["url"], out_path)
        self.ledger.record(usd, what, model)
        return {"prompt": prompt, "model": model, "cost_usd": usd}
