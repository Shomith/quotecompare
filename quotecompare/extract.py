"""Turn a vendor quote PDF into structured line items using an LLM.

Two providers are supported:
- Google Gemini (default, has a free tier: get a key at https://aistudio.google.com/apikey)
- Anthropic Claude

The whole PDF is sent to the model, so tables, multi-column layouts and scanned pages
all work. The model has to answer in a fixed JSON schema, which gives us validated
data instead of free text.

Only extraction is done by the LLM. Matching, maths checks and outlier detection are
done in plain Python (see compare.py), so the numbers a designer sees are
deterministic and auditable.
"""

from __future__ import annotations

import base64
import copy
import json
import os

from .taxonomy import CANONICAL_ITEMS

DEFAULT_GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
DEFAULT_CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")

QUOTE_SCHEMA = {
    "type": "object",
    "properties": {
        "vendor_name": {"type": "string"},
        "quote_date": {"type": ["string", "null"], "description": "As written on the quote"},
        "line_items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "description": {"type": "string", "description": "Item text exactly as the vendor wrote it"},
                    "item_key": {
                        "type": "string",
                        "description": ("One canonical key from the allowed list that best matches this item, "
                                        "or 'other:<short_snake_case_name>' if none fit."),
                    },
                    "material_spec": {"type": ["string", "null"],
                                      "description": "Material / brand / finish, e.g. 'BWP ply, Hettich soft-close, acrylic'"},
                    "quantity": {"type": ["number", "null"]},
                    "unit": {"type": ["string", "null"], "description": "sqft, rft, nos, lumpsum, ..."},
                    "unit_price": {"type": ["number", "null"], "description": "Rate per unit in INR, before tax"},
                    "amount": {"type": ["number", "null"], "description": "Line amount in INR, before tax, as printed"},
                },
                "required": ["description", "item_key", "amount"],
            },
        },
        "subtotal": {"type": ["number", "null"], "description": "Pre-tax subtotal as printed"},
        "discount": {"type": ["number", "null"], "description": "Discount amount in INR as printed (positive number)"},
        "gst_percent": {"type": ["number", "null"]},
        "gst_amount": {"type": ["number", "null"]},
        "grand_total": {"type": ["number", "null"], "description": "Final payable amount as printed"},
        "warranty": {"type": ["string", "null"]},
        "timeline": {"type": ["string", "null"], "description": "Delivery / completion timeline"},
        "payment_terms": {"type": ["string", "null"]},
        "validity": {"type": ["string", "null"], "description": "How long the quote is valid"},
        "exclusions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["vendor_name", "line_items"],
}

INSTRUCTIONS = f"""You read quotations that vendors send to interior designers in India.
Extract every priced line item and every commercial term. Rules:
- Copy numbers exactly as printed. Do not fix arithmetic mistakes; they are checked separately.
- Amounts are in INR. Remove commas and currency symbols.
- If the quote prints only a lump sum for an item, set quantity=1 and unit='lumpsum'.
- Do not invent items, prices or terms that are not on the page. Leave a field out (or null) when it is absent.
- Map each item to one of these canonical keys, or 'other:<name>' if none fit:
{json.dumps(CANONICAL_ITEMS, indent=0)}"""


def _gemini_schema(schema: dict) -> dict:
    """Gemini's schema support is stricter: drop the 'null' half of type unions
    (an optional field can simply be left out instead)."""
    s = copy.deepcopy(schema)

    def walk(node):
        if isinstance(node, dict):
            t = node.get("type")
            if isinstance(t, list):
                node["type"] = next(x for x in t if x != "null")
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(s)
    return s


def _extract_gemini(pdf_bytes: bytes, filename: str, api_key: str | None, model: str) -> dict:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    response = client.models.generate_content(
        model=model,
        contents=[
            types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"),
            f"File name: {filename}. Extract this quotation.",
        ],
        config=types.GenerateContentConfig(
            system_instruction=INSTRUCTIONS,
            response_mime_type="application/json",
            response_json_schema=_gemini_schema(QUOTE_SCHEMA),
            temperature=0,
        ),
    )
    if not response.text:
        raise RuntimeError("Gemini returned an empty response")
    return json.loads(response.text)


def _extract_claude(pdf_bytes: bytes, filename: str, api_key: str | None, model: str) -> dict:
    import anthropic

    client = anthropic.Anthropic(api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"))
    response = client.messages.create(
        model=model,
        max_tokens=8000,
        system=INSTRUCTIONS + "\nAlways answer by calling the record_quote tool.",
        tools=[{"name": "record_quote",
                "description": "Record every line item and commercial term found in a home-interior vendor quotation.",
                "input_schema": QUOTE_SCHEMA}],
        tool_choice={"type": "tool", "name": "record_quote"},
        messages=[{"role": "user", "content": [
            {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                            "data": base64.standard_b64encode(pdf_bytes).decode()}},
            {"type": "text", "text": f"File name: {filename}. Extract this quotation."},
        ]}],
    )
    for block in response.content:
        if block.type == "tool_use" and block.name == "record_quote":
            return dict(block.input)
    raise RuntimeError("Claude did not return a structured quote")


def extract_quote(pdf_bytes: bytes, filename: str = "quote.pdf", *, provider: str = "gemini",
                  api_key: str | None = None, model: str | None = None) -> dict:
    """Send one PDF to the chosen model and return the structured quote as a dict."""
    if provider == "gemini":
        quote = _extract_gemini(pdf_bytes, filename, api_key, model or DEFAULT_GEMINI_MODEL)
    elif provider == "claude":
        quote = _extract_claude(pdf_bytes, filename, api_key, model or DEFAULT_CLAUDE_MODEL)
    else:
        raise ValueError(f"Unknown provider: {provider}")
    quote.setdefault("vendor_name", filename.rsplit(".", 1)[0])
    quote.setdefault("line_items", [])
    for li in quote["line_items"]:
        li.setdefault("item_key", "other:" + str(li.get("description", "item")).lower().replace(" ", "_")[:40])
    quote["source_file"] = filename
    return quote
