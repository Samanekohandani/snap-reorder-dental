"""Agent 1: read a photo (or a typed request) and return the products it describes."""
import json
from .catalog import attribute_schema
from .llm import call_tool, image_block

CATEGORIES = list(attribute_schema().keys()) + ["other"]

SCHEMA = {
    "type": "object",
    "properties": {
        "items": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "brand": {"type": "string", "description": "Brand printed on the box, or '' if not visible / not stated"},
                "category": {"type": "string", "enum": CATEGORIES},
                "attributes": {"type": "object", "description": "Only the attribute keys listed for this category"},
                "pack_size": {"type": ["integer", "null"], "description": "Units per box, e.g. 100"},
                "product_code": {"type": "string", "description": "Code printed under the barcode, or ''"},
                "boxes_visible": {"type": ["integer", "null"], "description": "How many of these boxes are visible (photos only)"},
                "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                "evidence": {"type": "string", "description": "Short quote of the text you read"},
            },
            "required": ["brand", "category", "attributes", "pack_size", "product_code", "confidence", "evidence"],
        }},
        "image_quality": {"type": "string", "enum": ["good", "blurry", "not_a_product_photo", "text_request"]},
    },
    "required": ["items", "image_quality"],
}

def _system() -> str:
    return (
        "You help dental clinic staff reorder supplies from a dental supply distributor. "
        "Identify each distinct product described. Use ONLY these categories and attribute values "
        "(use 'unknown' for an attribute you cannot read):\n"
        + json.dumps(attribute_schema(), indent=1)
        + "\nRules: report only what is visible or stated; never invent a code, brand or size. "
        "If text is unreadable, lower your confidence. If a product does not fit any category, use 'other'. "
        "Ignore anything that is not a supply product, and never transcribe patient information."
    )

def extract_from_image(image_bytes: bytes, media_type: str = "image/png") -> dict:
    content = [image_block(image_bytes, media_type),
               {"type": "text", "text": "List every dental supply product visible in this photo."}]
    return call_tool(_system(), content, "report_products", SCHEMA)

def extract_from_text(request: str) -> dict:
    content = [{"type": "text", "text": f"A clinic wrote this request:\n\"\"\"{request}\"\"\"\n"
                                        "List each product they are asking for. pack_size and product_code may be null/''. "
                                        "If they give a quantity of boxes, put it in boxes_visible."}]
    out = call_tool(_system(), content, "report_products", SCHEMA)
    out["image_quality"] = "text_request"
    return out
