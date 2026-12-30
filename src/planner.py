"""Agent 3: turn matches into a reorder list (stock check, alternative, quantity)."""
from .catalog import get
from .config import DEFAULT_REORDER_PACKS

def plan_line(item: dict, match: dict) -> dict:
    line = {"seen": item, "match": match, "status": "unmatched", "product": None,
            "alternative": None, "quantity": 0, "quantity_note": ""}
    if not match.get("sku"):
        line["status"] = "not_in_catalog" if match.get("method") == "none" else "needs_review"
        return line
    p = get(match["sku"]); line["product"] = p
    if not p["in_stock"]:
        alt = get(p["in_stock_alternative"]) if p.get("in_stock_alternative") else {}
        line["alternative"] = alt or None
        line["status"] = "out_of_stock_alternative" if alt else "out_of_stock"
    else:
        line["status"] = "ok" if match["confidence"] == "high" else "needs_review"
    requested = item.get("boxes_visible") if item.get("_from_text") else None
    line["quantity"] = int(requested) if requested else DEFAULT_REORDER_PACKS.get(p["category"], 1)
    line["quantity_note"] = "as requested" if requested else "suggested default, please adjust"
    return line
