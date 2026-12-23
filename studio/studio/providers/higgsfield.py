"""Higgsfield developer API placeholder.

Higgsfield has a REST API (console.higgsfield.ai, docs.higgsfield.ai) with its own
prepaid dollar wallet, separate from website/MCP credits. It is not wired up yet:
fill in the endpoints from docs.higgsfield.ai, add HIGGSFIELD_API_KEY as a GitHub
secret, and add the model prices to config.yaml → budget.prices.
"""
from .base import Provider


class HiggsfieldProvider(Provider):
    name = "higgsfield"

    def generate_image(self, *a, **k):
        raise NotImplementedError("Higgsfield API adapter not implemented yet; use provider 'fal'")

    def generate_video(self, *a, **k):
        raise NotImplementedError("Higgsfield API adapter not implemented yet; use provider 'fal'")
