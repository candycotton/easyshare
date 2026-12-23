import os
import time

import requests


class Provider:
    name = "base"
    publishable = True          # placeholder overrides this to False
    usage_rights = "AI-generated via provider API; commercial use per provider terms; label as AI-generated on Instagram"

    def __init__(self, cfg, ledger):
        self.cfg, self.ledger = cfg, ledger

    def generate_image(self, category, subcategory, width, height, out_path, space="upper third"):
        raise NotImplementedError

    def generate_video(self, still_path, still_url, subcategory, seconds, out_path, width, height):
        raise NotImplementedError

    # helpers -------------------------------------------------------------
    @staticmethod
    def env(name):
        v = os.environ.get(name)
        if not v:
            raise RuntimeError(f"missing secret {name}: add it in GitHub → Settings → Secrets and variables → Actions")
        return v

    @staticmethod
    def download(url, out_path):
        r = requests.get(url, timeout=300)
        r.raise_for_status()
        with open(out_path, "wb") as f:
            f.write(r.content)

    @staticmethod
    def poll(fn, every=4, timeout=900):
        t0 = time.time()
        while time.time() - t0 < timeout:
            done, value = fn()
            if done:
                return value
            time.sleep(every)
        raise TimeoutError("generation did not finish in time")
