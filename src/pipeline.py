"""Run the three agents end to end, or load saved results in demo mode."""
import json, time
from .config import CACHE_DIR, demo_mode
from . import extractor, matcher, planner

def _run(extraction: dict, from_text: bool) -> dict:
    lines = []
    for item in extraction.get("items", []):
        item["_from_text"] = from_text
        lines.append(planner.plan_line(item, matcher.match_item(item)))
    return {"image_quality": extraction.get("image_quality"), "lines": lines,
            "usage": extraction.get("_usage")}

def process_photo(image_bytes: bytes, name: str = "", media_type: str = "image/png") -> dict:
    cached = CACHE_DIR / f"{name}.json"
    if demo_mode():
        if cached.exists():
            return json.loads(cached.read_text()) | {"demo": True}
        return {"error": "Demo mode only works with the sample photos (no API key set)."}
    t = time.time()
    result = _run(extractor.extract_from_image(image_bytes, media_type), from_text=False)
    result["seconds"] = round(time.time() - t, 1)
    return result

def process_text(request: str) -> dict:
    if demo_mode():
        return {"error": "Typed requests need an API key (demo mode only replays sample photos)."}
    t = time.time()
    result = _run(extractor.extract_from_text(request), from_text=True)
    result["seconds"] = round(time.time() - t, 1)
    return result
