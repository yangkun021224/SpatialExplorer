"""Run SpatialExplorer agent in text-only mode on SpatialBench.

Uses agent-enhanced prompt (with spatial toolkit knowledge and DeepResearch
analyses) to propose analyses based on paper context, without executing code.
This evaluates the agent's planning capability vs raw base LLM.

Output format matches base_llm JSON:
  [{paper_id, n_gt, proposals: [{title, description}]}, ...]
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env.local", override=True)
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]

_ROOT = Path(__file__).resolve().parents[3]


def _load_agent_knowledge() -> str:
    """Load the spatial analysis knowledge from agent prompts."""
    parts: list[str] = []

    # DeepResearch spatial section
    dr_path = _ROOT / "src" / "spatial_explorer" / "prompts" / "DeepResearch_Analyses.txt"
    if dr_path.exists():
        parts.append(dr_path.read_text(encoding="utf-8"))

    # Coding guidelines (spatial tools)
    cg_path = _ROOT / "src" / "spatial_explorer" / "prompts" / "coding_guidelines.txt"
    if cg_path.exists():
        text = cg_path.read_text(encoding="utf-8")
        # Extract just the spatial-relevant parts (not full file)
        if "SpatialToolkit" in text:
            idx = text.find("SpatialToolkit")
            parts.append(text[max(0, idx - 200) : idx + 2000])

    return "\n\n".join(parts) if parts else ""


AGENT_PROMPT_TEMPLATE = """\
You are SpatialExplorer, an autonomous spatial transcriptomics research agent. \
You have deep knowledge of spatial analysis methods and tools.

Your task: Given the background of a spatial transcriptomics paper, propose \
exactly {n_analyses} spatial analyses that address the research questions. \
You should propose analyses that are SPECIFIC to spatial transcriptomics \
(using tissue coordinates, spatial neighborhoods, etc.).

Think step by step for each analysis:
1. What biological question does this address?
2. What spatial method/tool would you use? (Be specific about algorithms)
3. Why is spatial context important for this analysis?

Your knowledge of available spatial methods:
{agent_knowledge}

Also consider these standard spatial analysis types:
- Spatial Domain Identification (BayesSpace, SpaGCN, BANKSY, stLearn)
- Spatially Variable Gene (SVG) Detection (Moran's I, SpatialDE, SPARK, nnSVG)
- Spatial Deconvolution (cell2location, Tangram, RCTD, SPOTlight, CARD)
- Cell-Cell Interaction / Communication (CellPhoneDB, squidpy, CellChat)
- Neighborhood Enrichment / Co-occurrence analysis
- Spatial Autocorrelation (Moran's I, Geary's C, Ripley's L)
- Spatial Trajectory / Pseudotime (spatialDE2, PAGA + spatial)
- Boundary / Interface Zone Analysis (domain border DEG, tumor-stroma interface)
- Niche / Microenvironment Identification (cellular neighborhoods, MISTy)
- Spatial Gene Set / Pathway Enrichment (GO/KEGG per spatial domain)
- Spatial Registration / Alignment (cross-section, 3D reconstruction)
- Spatial Copy Number / Clone Mapping (inferCNV spatial, CopyKAT)

Paper Background:
{context}

Output ONLY a JSON array of exactly {n_analyses} objects:
[{{"title": "...", "description": "..."}}]
"""


def _parse_response(raw: str) -> list[dict]:
    """Parse JSON array from LLM response."""
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", cleaned)
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    cleaned = cleaned.strip()

    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, list) else [parsed]
    except json.JSONDecodeError:
        start = cleaned.find("[")
        end = cleaned.rfind("]")
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass
        print(f"[WARN] Failed to parse: {cleaned[:200]}")
        return []


def run_agent_text_mode(
    bench_csv: str,
    output_path: str,
    model: str | None = None,
) -> str:
    """Run agent text-mode evaluation on SpatialBench.

    Returns path to saved JSON.
    """
    import litellm

    litellm.drop_params = True

    model = model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
    agent_knowledge = _load_agent_knowledge()

    with open(bench_csv, encoding="utf-8") as f:
        papers = list(csv.DictReader(f))

    results = []
    for paper in papers:
        pid = paper["id"]
        context = paper.get("context", "")
        if not context:
            print(f"  Skipping paper {pid} (no context)")
            continue

        gt_titles = paper.get("analyses_titles", "[]")
        try:
            n_gt = len(eval(gt_titles)) if gt_titles else 5
        except Exception:
            n_gt = 5

        prompt = AGENT_PROMPT_TEMPLATE.format(
            n_analyses=n_gt,
            agent_knowledge=agent_knowledge,
            context=context,
        )

        try:
            resp = litellm.completion(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=4000,
            )
            raw = resp.choices[0].message.content or ""
            proposals = _parse_response(raw)
        except Exception as e:
            print(f"  Error paper {pid}: {e}")
            proposals = []
            raw = ""

        results.append({
            "paper_id": pid,
            "n_gt": n_gt,
            "proposals": proposals,
            "raw": raw,
        })
        print(f"  Paper {pid}: {len(proposals)} proposals (gt={n_gt})")

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {output_path}")
    return output_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--bench", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--model", default=None)
    args = parser.parse_args()
    run_agent_text_mode(args.bench, args.output, args.model)
