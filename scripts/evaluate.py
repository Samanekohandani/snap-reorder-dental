"""Step 3: measure accuracy on the 35 test photos.

Run from the project folder (needs ANTHROPIC_API_KEY):
    python scripts/evaluate.py
Writes:
    data/cache/<image>.json   saved results, used later by demo mode
    data/eval_results.csv     one row per product in the test photos
    data/eval_summary.json    the headline numbers for the README
"""
import csv, json, os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import CACHE_DIR, DATA, MODEL
from src.pipeline import process_photo

# USD per million tokens. Check https://platform.claude.com/docs/en/about-claude/pricing before quoting.
PRICE_IN, PRICE_OUT = float(os.getenv("PRICE_IN", "0.10")), float(os.getenv("PRICE_OUT", "0.50"))

def tokens(result):
    t_in = t_out = 0
    for u in [result.get("usage")] + [l["match"].get("_usage") for l in result["lines"]]:
        if u: t_in += u["input_tokens"]; t_out += u["output_tokens"]
    return t_in, t_out

def best_match(lines, truth):
    """Find the line that describes this ground-truth product (same category, best attribute overlap)."""
    same = [l for l in lines if l["seen"].get("category") == truth["category"]]
    if not same: return None
    def overlap(l): return sum(l["seen"].get("attributes", {}).get(k) == v for k, v in truth["attributes"].items())
    return max(same, key=overlap)

def main():
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("Set ANTHROPIC_API_KEY first (see README).")
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    gt = list(csv.DictReader(open(DATA / "ground_truth.csv")))
    rows, total_in, total_out, secs = [], 0, 0, []
    for g in gt:
        img = DATA / "test_images" / g["image"]
        t = time.time()
        res = process_photo(img.read_bytes(), name=g["image"])
        secs.append(time.time() - t)
        (CACHE_DIR / f"{g['image']}.json").write_text(json.dumps(res, indent=1, default=str))
        ti, to = tokens(res); total_in += ti; total_out += to
        for truth in json.loads(g["items"]):
            line = best_match(res["lines"], truth)
            sku = line["match"]["sku"] if line else None
            rows.append(dict(image=g["image"], kind=g["kind"], source=g["source"],
                             brand_on_box=truth["brand_on_box"], category=truth["category"],
                             found=line is not None, matched_sku=sku or "",
                             correct=sku in truth["acceptable_skus"],
                             exact=bool(truth["exact_sku"]) and sku == truth["exact_sku"],
                             catalog_brand=bool(truth["exact_sku"]),
                             confidence=line["match"]["confidence"] if line else "",
                             method=line["match"]["method"] if line else ""))
        print(f"{g['image']}: {sum(r['correct'] for r in rows if r['image'] == g['image'])}"
              f"/{len(json.loads(g['items']))} correct")

    with open(DATA / "eval_results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    def pct(sub, key):
        return round(100 * sum(r[key] for r in sub) / len(sub), 1) if sub else None
    boxes = [r for r in rows if r["kind"] == "box"]; shelves = [r for r in rows if r["kind"] == "shelf"]
    found = [r for r in rows if r["found"]]
    unsure = [r for r in found if r["confidence"] == "low"]
    summary = {
        "model": MODEL, "photos": len(gt), "products_in_photos": len(rows),
        "item_detection_pct": pct(rows, "found"),
        "match_accuracy_pct": pct(found, "correct"),
        "match_accuracy_single_box_pct": pct([r for r in boxes if r["found"]], "correct"),
        "match_accuracy_shelf_pct": pct([r for r in shelves if r["found"]], "correct"),
        "exact_match_catalog_brands_pct": pct([r for r in found if r["catalog_brand"]], "exact"),
        "equivalent_match_other_brands_pct": pct([r for r in found if not r["catalog_brand"]], "correct"),
        "low_confidence_flags": len(unsure),
        "low_confidence_that_were_wrong": sum(not r["correct"] for r in unsure),
        "avg_seconds_per_photo": round(sum(secs) / len(secs), 1),
        "est_cost_usd_total": round(total_in / 1e6 * PRICE_IN + total_out / 1e6 * PRICE_OUT, 4),
    }
    (DATA / "eval_summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))

if __name__ == "__main__":
    main()
