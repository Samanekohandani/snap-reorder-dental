"""Agent 2: match each extracted item to a real catalog product.

Order of work: exact product-code lookup -> attribute filtering -> Claude chooses
among the candidates only when the filtering does not give one clear answer.
Claude can only pick a SKU from the candidate list, so it cannot invent a product.
"""
import json
from .catalog import by_code, candidates
from .llm import call_tool

RERANK_SCHEMA = {
    "type": "object",
    "properties": {
        "chosen_sku": {"type": "string", "description": "One SKU from the candidate list, or 'NONE'"},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        "reason": {"type": "string", "description": "One sentence a clinic employee can understand"},
    },
    "required": ["chosen_sku", "confidence", "reason"],
}

def _public(r: dict) -> dict:
    return {k: r[k] for k in ("sku", "brand", "name", "pack_size", "price_cad", "in_stock") if k in r} | \
           {"attributes": r.get("attributes")}

def match_item(item: dict, use_llm: bool = True) -> dict:
    # 1) the box shows a code we sell
    hits = by_code(item.get("product_code", ""))
    if hits:
        r = hits[0]
        return {"sku": r["sku"], "method": "product_code", "confidence": "high",
                "reason": f"Product code {r['mfr_code']} matches {r['name']}.", "options": []}

    if item.get("category") in (None, "", "other"):
        return {"sku": None, "method": "none", "confidence": "low",
                "reason": "This product is not in a category the catalog carries.", "options": []}

    # 2) rank by attributes
    cands = candidates(item["category"], item.get("attributes", {}), item.get("pack_size"))
    exact = [c for c in cands if c["_exact"]]
    if exact and (len({json.dumps(c["attributes"], sort_keys=True) for c in exact}) == 1):
        best = exact[0]
        same_brand = item.get("brand") and item["brand"].lower() == best["brand"].lower()
        why = ("Same product." if same_brand else
               f"Not the same brand, but the same {', '.join(f'{k}: {v}' for k, v in best['attributes'].items())}.")
        conf = "high" if item.get("confidence") == "high" else "medium"
        return {"sku": best["sku"], "method": "attributes", "confidence": conf, "reason": why,
                "options": [_public(c) for c in exact[1:3]]}

    # 2b) typed requests often leave details out (size, colour...). If some products fit
    # everything the clinic DID say, suggest the best in-stock one and ask them to confirm.
    compatible = [c for c in cands if c["_compatible"]]
    if item.get("_from_text") and compatible:
        compatible.sort(key=lambda c: (not c["in_stock"], float(c["price_cad"])))
        best = compatible[0]
        stated = {k for k, v in (item.get("attributes") or {}).items() if v and v != "unknown"}
        missing = [k.replace("_", " ") for k in best["attributes"] if k not in stated]
        why = "Fits everything in your request."
        if missing:
            why += " You did not say the " + ", ".join(missing) + f"; suggested {best['name']}. Please confirm."
        return {"sku": best["sku"], "method": "text_best_fit", "confidence": "medium" if missing else "high",
                "reason": why, "options": [_public(c) for c in compatible[1:4]]}

    if not use_llm or not cands:
        top = cands[0] if cands else None
        return {"sku": top["sku"] if top else None, "method": "attributes_partial", "confidence": "low",
                "reason": "Closest product by attributes; please check.", "options": [_public(c) for c in cands[1:3]]}

    # 3) Claude decides among the candidates
    prompt = ("A clinic photo or request described this product:\n" + json.dumps(item, indent=1)
              + "\n\nChoose the catalog product that is a true equivalent. Candidates:\n"
              + json.dumps([_public(c) for c in cands], indent=1)
              + "\nPick 'NONE' if no candidate is a true equivalent (different size, material, shade etc.).")
    out = call_tool("You match dental supply products to a distributor catalog. Be strict about size, "
                    "material, shade and grit.", [{"type": "text", "text": prompt}], "choose_product", RERANK_SCHEMA, 400)
    valid = {c["sku"] for c in cands}
    sku = out["chosen_sku"] if out["chosen_sku"] in valid else None
    return {"sku": sku, "method": "llm_rerank", "confidence": out["confidence"] if sku else "low",
            "reason": out["reason"], "options": [_public(c) for c in cands[:3] if c["sku"] != sku],
            "_usage": out.get("_usage")}
