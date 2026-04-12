"""Image loading, compression, and base64 encoding utilities.

Extracted from Phase 0 (experiments/phase0_vlm_test/test_vlm_he_understanding.py)
where these functions were validated against the Bedrock proxy's 5 MB limit.
"""
from __future__ import annotations

import base64
import io
import json
import re
from pathlib import Path


def load_image_base64(image_path: str, max_b64_bytes: int = 5_000_000) -> tuple[str, str]:
    """Load image and encode as base64, auto-resizing if too large.

    The Bedrock proxy rejects base64 payloads > 5 MB.
    Strategy: try raw PNG first; if over limit, resize to 1400px and JPEG compress.

    Args:
        image_path: Path to image file.
        max_b64_bytes: Maximum base64 string length (default 5 MB).

    Returns:
        (base64_string, media_type) where media_type is "image/png" or "image/jpeg".
    """
    from PIL import Image

    raw = Path(image_path).read_bytes()
    b64 = base64.standard_b64encode(raw).decode("utf-8")
    if len(b64) <= max_b64_bytes:
        suffix = Path(image_path).suffix.lower()
        media = "image/jpeg" if suffix in (".jpg", ".jpeg") else "image/png"
        return b64, media

    # Resize + JPEG compress
    img = Image.open(image_path).convert("RGB")
    max_dim = 1400
    if max(img.size) > max_dim:
        ratio = max_dim / max(img.size)
        new_size = (int(img.size[0] * ratio), int(img.size[1] * ratio))
        img = img.resize(new_size, Image.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    b64 = base64.standard_b64encode(buf.getvalue()).decode("utf-8")

    if len(b64) > max_b64_bytes:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=60)
        b64 = base64.standard_b64encode(buf.getvalue()).decode("utf-8")

    return b64, "image/jpeg"


def parse_vlm_json(raw_response: str) -> dict:
    """Parse JSON from VLM response, handling markdown code fences.

    Claude often wraps JSON in ```json ... ``` blocks. This function
    strips those and falls back to brace-matching extraction.

    Returns:
        Parsed dict, or {"raw_response": ..., "parse_error": True} on failure.
    """
    cleaned = raw_response.strip()
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", cleaned)
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    cleaned = cleaned.strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start:end + 1])
            except json.JSONDecodeError:
                pass
        return {"raw_response": raw_response, "parse_error": True}
