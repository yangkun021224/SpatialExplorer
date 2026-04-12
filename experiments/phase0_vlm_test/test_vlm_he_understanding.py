"""Phase 0: VLM H&E Understanding Test

Validates that Claude Sonnet 4.6 can correctly identify tissue structures
from H&E stained histology images — the foundation for tissue-aware
spatial transcriptomics analysis.

Usage:
    cd F:/Resource/SpatialExplorer_Standalone
    PYTHONUTF8=1 python experiments/phase0_vlm_test/test_vlm_he_understanding.py
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
import time
from pathlib import Path

# Project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = Path(__file__).resolve().parent / "results"

# Load env
from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env.local", override=True)
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]


# ── Test cases ────────────────────────────────────────────────────────

TEST_CASES = [
    {
        "name": "dlpfc",
        "image_path": "data/datasets/dlpfc_151673/spatial/tissue_hires_image.png",
        "tissue_type": "Human dorsolateral prefrontal cortex (DLPFC)",
        "expected_structures": [
            "cortical layers", "white matter", "gray matter",
            "layer boundaries", "neuronal density gradient",
        ],
    },
    {
        "name": "breast_cancer",
        "image_path": "data/datasets/breast_cancer/spatial/tissue_hires_image.png",
        "tissue_type": "Human breast cancer",
        "expected_structures": [
            "tumor region", "stroma", "invasive margin",
            "ductal structures", "immune infiltration",
        ],
    },
    {
        "name": "mouse_brain",
        "image_path": "data/datasets/mouse_brain_anterior/spatial/tissue_hires_image.png",
        "tissue_type": "Mouse brain (sagittal anterior)",
        "expected_structures": [
            "cortex", "hippocampus", "thalamus",
            "white matter tracts", "ventricles",
        ],
    },
]


# ── Prompt ────────────────────────────────────────────────────────────

VLM_PROMPT = """\
You are an experienced pathologist and spatial transcriptomics expert.

Analyze this H&E stained tissue section image:

1. Tissue type identification: What tissue is this?
2. Region delineation: Identify 3-6 major tissue regions. For each, describe \
morphological features (cell density, cell size, arrangement, staining intensity).
3. Spatial structure: Describe spatial relationships between regions \
(adjacency, enclosure, gradient transitions, etc.).
4. Notable features: Special structures (vessels, necrosis, inflammation, \
fibrosis, etc.).
5. Hypothesis seeds: Based on morphological observations, propose 3-5 \
biological hypotheses testable with spatial transcriptomics.

Return ONLY valid JSON (no markdown code block markers):
{
  "tissue_type": "...",
  "regions": [
    {"name": "...", "description": "...", "estimated_area_fraction": 0.0}
  ],
  "spatial_relationships": "...",
  "notable_features": ["...", "..."],
  "hypothesis_seeds": ["...", "...", "..."]
}
"""

VLM_PROMPT_WITH_CONTEXT = """\
You are an experienced pathologist and spatial transcriptomics expert.

This is an H&E stained tissue section of: {tissue_type}

Analyze this image with that tissue context in mind:

1. Region delineation: Identify 3-6 major tissue regions expected in this \
tissue type. For each, describe morphological features (cell density, cell \
size, arrangement, staining intensity).
2. Spatial structure: Describe spatial relationships between regions \
(adjacency, enclosure, gradient transitions, etc.).
3. Notable features: Special structures (vessels, necrosis, inflammation, \
fibrosis, boundaries between regions, etc.).
4. Hypothesis seeds: Based on morphological observations, propose 3-5 \
biological hypotheses testable with spatial transcriptomics.

Return ONLY valid JSON (no markdown code block markers):
{{
  "tissue_type": "{tissue_type}",
  "regions": [
    {{"name": "...", "description": "...", "estimated_area_fraction": 0.0}}
  ],
  "spatial_relationships": "...",
  "notable_features": ["...", "..."],
  "hypothesis_seeds": ["...", "...", "..."]
}}
"""


# ── Core functions ────────────────────────────────────────────────────

def load_image_base64(image_path: str, max_b64_bytes: int = 5_000_000) -> tuple[str, str]:
    """Read image, resize if needed to stay under API base64 limit.

    The Bedrock proxy rejects base64 payloads > 5 MB.
    Strategy: try PNG first; if too large, convert to JPEG at 1400px max dim.

    Returns:
        (base64_string, media_type)
    """
    from PIL import Image
    import io

    raw = Path(image_path).read_bytes()
    b64 = base64.standard_b64encode(raw).decode("utf-8")
    if len(b64) <= max_b64_bytes:
        return b64, "image/png"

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
        # Further reduce quality
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=60)
        b64 = base64.standard_b64encode(buf.getvalue()).decode("utf-8")

    print(f"  Resized to {img.size[0]}x{img.size[1]} JPEG ({len(b64):,} b64 chars)")
    return b64, "image/jpeg"


def call_vlm(client, image_b64: str, media_type: str = "image/png",
             tissue_context: str | None = None) -> str:
    """Call Claude Sonnet 4.6 Vision API with an image."""
    if tissue_context:
        prompt = VLM_PROMPT_WITH_CONTEXT.format(tissue_type=tissue_context)
    else:
        prompt = VLM_PROMPT

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": media_type,
                        "data": image_b64,
                    },
                },
                {
                    "type": "text",
                    "text": prompt,
                },
            ],
        }],
    )
    return response.content[0].text


def parse_vlm_response(raw: str) -> dict:
    """Parse JSON from VLM response, handling markdown code fences."""
    cleaned = raw.strip()
    # Strip markdown code fences
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", cleaned)
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    cleaned = cleaned.strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Try to find JSON object in the response
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start:end + 1])
            except json.JSONDecodeError:
                pass
        return {"raw_response": raw, "parse_error": True}


def evaluate_result(result: dict, expected_structures: list[str]) -> dict:
    """Check how many expected structures were mentioned in the VLM output."""
    result_text = json.dumps(result).lower()
    found = []
    missed = []
    for struct in expected_structures:
        if struct.lower() in result_text:
            found.append(struct)
        else:
            missed.append(struct)
    return {
        "found": found,
        "missed": missed,
        "hit_rate": len(found) / len(expected_structures) if expected_structures else 0,
    }


def main():
    print("=" * 60)
    print("Phase 0: VLM H&E Understanding Test")
    print(f"Project root: {PROJECT_ROOT}")
    print("=" * 60)

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    base_url = os.environ.get("ANTHROPIC_BASE_URL")
    if not api_key:
        print("[ERROR] ANTHROPIC_API_KEY not set. Check .env.local")
        sys.exit(1)
    print(f"API key: {api_key[:10]}...")
    print(f"Base URL: {base_url}")
    print()

    from anthropic import Anthropic
    client = Anthropic(api_key=api_key, base_url=base_url)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    summary = []

    for tc in TEST_CASES:
        name = tc["name"]
        image_path = PROJECT_ROOT / tc["image_path"]

        print(f"--- {name} ({tc['tissue_type']}) ---")

        if not image_path.exists():
            print(f"  [SKIP] Image not found: {image_path}")
            summary.append({"name": name, "status": "SKIP", "reason": "image not found"})
            continue

        size_mb = image_path.stat().st_size / (1024 * 1024)
        print(f"  Image: {image_path.name} ({size_mb:.1f} MB)")

        # Load and encode image (with auto-resize if > 5 MB base64)
        print("  Encoding image...")
        image_b64, media_type = load_image_base64(str(image_path))
        print(f"  Base64 length: {len(image_b64):,} chars ({media_type})")

        # Call VLM — two modes: blind (no tissue hint) and context-aware
        for mode, tissue_ctx in [("blind", None), ("context", tc["tissue_type"])]:
            mode_label = f"{name}_{mode}"
            print(f"  [{mode}] Calling Claude Sonnet 4.6 Vision API...")
            t0 = time.time()
            try:
                raw_response = call_vlm(client, image_b64, media_type=media_type,
                                        tissue_context=tissue_ctx)
                elapsed = time.time() - t0
                print(f"  [{mode}] Response received ({elapsed:.1f}s)")
            except Exception as e:
                elapsed = time.time() - t0
                print(f"  [{mode}] [ERROR] API call failed after {elapsed:.1f}s: {e}")
                summary.append({"name": mode_label, "status": "ERROR", "reason": str(e)})
                continue

            # Parse response
            result = parse_vlm_response(raw_response)
            if result.get("parse_error"):
                print(f"  [{mode}] [WARN] Could not parse JSON, saving raw response")

            # Save result
            out_path = RESULTS_DIR / f"{name}_{mode}_result.json"
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(result, f, indent=2, ensure_ascii=False)
            print(f"  [{mode}] Saved: {out_path.name}")

            # Evaluate
            eval_result = evaluate_result(result, tc["expected_structures"])
            n_regions = len(result.get("regions", []))
            n_hypotheses = len(result.get("hypothesis_seeds", []))
            tissue_id = result.get("tissue_type", "?")

            print(f"  [{mode}] Tissue: {tissue_id[:80]}...")
            print(f"  [{mode}] Regions: {n_regions}, Hypotheses: {n_hypotheses}")
            print(f"  [{mode}] Structure hit: {eval_result['hit_rate']:.0%} "
                  f"({len(eval_result['found'])}/{len(tc['expected_structures'])})")
            if eval_result["missed"]:
                print(f"  [{mode}] Missed: {', '.join(eval_result['missed'])}")

            summary.append({
                "name": mode_label,
                "status": "OK",
                "mode": mode,
                "tissue_identified": tissue_id,
                "n_regions": n_regions,
                "n_hypotheses": n_hypotheses,
                "structure_hit_rate": eval_result["hit_rate"],
                "found": eval_result["found"],
                "missed": eval_result["missed"],
                "api_time_s": round(elapsed, 1),
            })
        print()

    # Print summary
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    for s in summary:
        status = s["status"]
        if status == "OK":
            mode_tag = f"[{s.get('mode','?'):7s}]"
            print(f"  {s['name']:30s} {mode_tag}  regions={s['n_regions']}  "
                  f"hyp={s['n_hypotheses']}  "
                  f"struct={s['structure_hit_rate']:.0%}  "
                  f"time={s['api_time_s']}s")
        else:
            print(f"  {s['name']:30s}  {status}  {s.get('reason','')[:60]}")

    # Save summary
    summary_path = RESULTS_DIR / "phase0_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"\nSummary saved: {summary_path}")

    # Overall verdict — focus on context-aware mode (the actual use case)
    context_results = [s for s in summary if s.get("mode") == "context" and s["status"] == "OK"]
    blind_results = [s for s in summary if s.get("mode") == "blind" and s["status"] == "OK"]

    if context_results:
        avg_ctx = sum(s["structure_hit_rate"] for s in context_results) / len(context_results)
        avg_blind = (sum(s["structure_hit_rate"] for s in blind_results) / len(blind_results)
                     if blind_results else 0)
        print(f"\nBlind mode avg structure hit rate:   {avg_blind:.0%}")
        print(f"Context mode avg structure hit rate: {avg_ctx:.0%}")
        if avg_ctx >= 0.5:
            print("[PASS] VLM with tissue context demonstrates sufficient H&E understanding")
        elif avg_ctx >= 0.3:
            print("[PARTIAL] VLM shows moderate H&E understanding — usable with strong priors")
        else:
            print("[FAIL] VLM H&E understanding insufficient even with context")


if __name__ == "__main__":
    main()
