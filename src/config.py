"""Settings shared by the whole app. Values can be overridden with environment variables."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CATALOG_CSV = DATA / "catalog.csv"
CACHE_DIR = DATA / "cache"          # saved AI results used by demo mode
ORDERS_DIR = DATA / "orders"        # confirmed order requests (not committed to git)

# Claude model. Haiku is cheap and fast; set CLAUDE_MODEL to compare a larger model.
MODEL = os.getenv("CLAUDE_MODEL", "claude-haiku-5-5")

# Demo mode uses saved results and never calls the API.
def demo_mode() -> bool:
    return os.getenv("DEMO_MODE", "").lower() in {"1", "true", "yes"} or not os.getenv("ANTHROPIC_API_KEY")

# Default number of packs to reorder when the photo gives no better signal.
DEFAULT_REORDER_PACKS = {
    "gloves": 5, "masks": 4, "bibs": 1, "prophy_paste": 1, "composite": 2,
    "impression": 3, "burs": 2, "pouches": 2, "wipes": 3, "saliva_ejectors": 2,
}
