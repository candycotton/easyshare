"""Runway developer API (image-to-video only; 720p, upscaled by FFmpeg)."""
import requests

from .base import Provider
from .. import prompts
from ..budget import estimate

API = "https://api.dev.runwayml.com/v1"


class RunwayProvider(Provider):
    name = "runway"

    def _headers(self):
        return {"Authorization": f"Bearer {self.env('RUNWAY_API_KEY')}", "X-Runway-Version": "2024-11-06"}

    def generate_image(self, *a, **k):
        raise NotImplementedError("use fal (or another image provider) for stills; Runway is wired for video only")

    def generate_video(self, still_path, still_url, subcategory, seconds, out_path, width, height):
        model = "runway/gen4_turbo"
        seconds = 5 if seconds <= 5 else 10
        usd = estimate(self.cfg, model, seconds=seconds)
        what = f"video {subcategory}"
        self.ledger.authorize(usd, what)
        prompt = prompts.video_prompt(subcategory)
        r = requests.post(f"{API}/image_to_video", headers=self._headers(), timeout=60, json={
            "model": "gen4_turbo", "promptImage": still_url, "promptText": prompt,
            "ratio": "720:1280", "duration": seconds})
        r.raise_for_status()
        task = r.json()["id"]

        def check():
            s = requests.get(f"{API}/tasks/{task}", headers=self._headers(), timeout=60).json()
            if s.get("status") == "FAILED":
                raise RuntimeError(f"runway task failed: {s.get('failure')}")
            return s.get("status") == "SUCCEEDED", s

        done = self.poll(check, every=6)
        self.download(done["output"][0], out_path)
        self.ledger.record(usd, what, model)
        return {"prompt": prompt, "model": model, "cost_usd": usd}
