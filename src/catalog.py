"""Load the distributor catalog and find candidate products for an extracted item."""
import json
from functools import lru_cache
import pandas as pd
from .config import CATALOG_CSV

@lru_cache(maxsize=1)
def load_catalog() -> pd.DataFrame:
    df = pd.read_csv(CATALOG_CSV, keep_default_na=False)
    df["attributes"] = df["attributes"].apply(json.loads)
    df["in_stock"] = df["in_stock"].astype(str).str.lower() == "true"
    return df

def attribute_schema() -> dict:
    """category -> {attribute: [allowed values]} built from the catalog itself."""
    schema = {}
    for _, r in load_catalog().iterrows():
        cat = schema.setdefault(r["category"], {})
        for k, v in r["attributes"].items():
            cat.setdefault(k, set()).add(v)
    return {c: {k: sorted(v) for k, v in a.items()} for c, a in schema.items()}

def get(sku: str) -> dict:
    row = load_catalog().loc[lambda d: d["sku"] == sku]
    return row.iloc[0].to_dict() if len(row) else {}

def by_code(code: str) -> list[dict]:
    if not code:
        return []
    norm = code.strip().upper().replace(" ", "")
    hits = load_catalog().loc[lambda d: d["mfr_code"].str.upper() == norm]
    return hits.to_dict("records")

def candidates(category: str, attributes: dict, pack_size=None, top_k: int = 6) -> list[dict]:
    """Rank catalog products in the same category by how many attributes agree."""
    df = load_catalog()
    pool = df[df["category"] == category]
    known = {k: v for k, v in (attributes or {}).items() if v and v != "unknown"}
    scored = []
    for r in pool.to_dict("records"):
        agree = sum(r["attributes"].get(k) == v for k, v in known.items())
        conflict = sum(k in r["attributes"] and r["attributes"][k] != v for k, v in known.items())
        same_pack = pack_size is not None and int(r["pack_size"]) == int(pack_size)
        r["_score"] = agree * 2 - conflict * 3 + (1 if same_pack else 0) + (0.5 if r["in_stock"] else 0)
        r["_exact"] = conflict == 0 and agree == len(r["attributes"])
        r["_compatible"] = conflict == 0 and agree == len(known)   # fits everything that was stated
        scored.append(r)
    scored.sort(key=lambda r: (r["_score"], -float(r["price_cad"])), reverse=True)
    return scored[:top_k]
