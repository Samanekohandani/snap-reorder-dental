"""Thin wrapper around the Claude API that always returns structured JSON via tool use."""
import base64, os
from .config import MODEL

_client = None
def client():
    global _client
    if _client is None:
        import anthropic  # imported lazily so demo mode works without the package configured
        _client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    return _client

def call_tool(system: str, content: list, tool_name: str, schema: dict, max_tokens: int = 1500) -> dict:
    """Ask Claude to answer only by calling one tool, and return that tool's input."""
    resp = client().messages.create(
        model=MODEL, max_tokens=max_tokens, system=system,
        tools=[{"name": tool_name, "description": "Return the result in this exact structure.", "input_schema": schema}],
        tool_choice={"type": "tool", "name": tool_name},
        messages=[{"role": "user", "content": content}],
    )
    for block in resp.content:
        if block.type == "tool_use":
            out = dict(block.input)
            out["_usage"] = {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
            return out
    raise RuntimeError("Model did not return structured output")

def image_block(image_bytes: bytes, media_type: str = "image/png") -> dict:
    return {"type": "image", "source": {"type": "base64", "media_type": media_type,
                                        "data": base64.b64encode(image_bytes).decode()}}
