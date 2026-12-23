from .base import Provider  # noqa: F401


def get_provider(cfg, ledger, name=None):
    name = name or cfg["generation"]["provider"]
    if name == "placeholder" or not cfg["generation"]["paid_enabled"]:
        from .placeholder import PlaceholderProvider
        return PlaceholderProvider(cfg, ledger)
    if name == "fal":
        from .fal import FalProvider
        return FalProvider(cfg, ledger)
    if name == "runway":
        from .runway import RunwayProvider
        return RunwayProvider(cfg, ledger)
    if name == "higgsfield":
        from .higgsfield import HiggsfieldProvider
        return HiggsfieldProvider(cfg, ledger)
    raise ValueError(f"unknown provider '{name}'")
