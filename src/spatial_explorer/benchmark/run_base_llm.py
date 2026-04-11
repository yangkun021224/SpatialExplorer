"""Run base LLM baselines on SpatialBench.

Adapted from CellVoyager/CellBench/run_base_llm.py.
Uses litellm for model routing (supports Anthropic + OpenAI).
"""
from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from tqdm import tqdm

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
SPATIAL_ANALYSES_OVERVIEW = """\
Potential spatial transcriptomics analyses include (non-exhaustive):
- Spatial Domain Identification (BayesSpace, SpaGCN, BANKSY, stLearn)
- Spatially Variable Gene (SVG) Detection (Moran's I, SpatialDE, SPARK, nnSVG)
- Spatial Deconvolution (cell2location, Tangram, RCTD, SPOTlight, CARD)
- Cell-Cell Interaction / Communication with spatial context (CellPhoneDB, squidpy, CellChat)
- Neighborhood Enrichment / Co-occurrence analysis
- Spatial Autocorrelation (Moran's I, Geary's C, Ripley's L)
- Spatial Trajectory / Pseudotime (spatialDE2, PAGA + spatial)
- Boundary / Interface Zone Analysis (tumor-stroma boundary, domain border DEG)
- Niche / Microenvironment Identification (cellular neighborhoods, MISTy)
- Spatial Gene Set / Pathway Enrichment (GO/KEGG per spatial domain)
- Spatial Registration / Alignment (cross-section, 3D reconstruction)
- Spatial Copy Number / Clone Mapping (inferCNV spatial, CopyKAT)
"""


def build_prompt(context: str, n_analyses: int) -> str:
    """Build the base-LLM prompt for SpatialBench."""
    return f"""\
Given the following scientific background and research questions from a spatial \
transcriptomics paper, propose {n_analyses} spatial transcriptomics analyses \
that are consistent with the goals. Make sure your proposed analyses are \
specific and ONLY pertain to spatial transcriptomics.

{context}

For reference, here are examples of potential spatial analyses:
{SPATIAL_ANALYSES_OVERVIEW}

Give your answer as a JSON array of exactly {n_analyses} objects, where each \
analysis is a JSON object with the following keys:
- title: a string describing the analysis
- description: a string describing the analysis in a detailed paragraph \
outlining how you will conduct the analysis.
"""


def parse_response(raw: str) -> list[dict]:
    """Parse LLM response (strip code fences, parse JSON)."""
    cleaned = raw.strip()
    cleaned = cleaned.replace("```json", "").replace("```", "").strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, list):
            return parsed
        return [parsed]
    except json.JSONDecodeError:
        # Try extracting JSON array from text
        start = cleaned.find("[")
        end = cleaned.rfind("]")
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass
        print(f"[WARN] Failed to parse response: {cleaned[:200]}")
        return []


def run_spatialbench(
    csv_path: str,
    model_name: str,
    run_idx: int,
    output_dir: str = "responses",
) -> str:
    """Run a base LLM on SpatialBench and save responses.

    Returns path to saved CSV.
    """
    import litellm

    litellm.drop_params = True

    os.makedirs(output_dir, exist_ok=True)
    safe_model = model_name.replace("/", "_").replace(":", "_")
    save_path = os.path.join(
        output_dir, f"spatialbench_{safe_model}_responses_{run_idx}.csv"
    )
    if os.path.isfile(save_path):
        print(f"File {save_path} already exists. Skipping...")
        return save_path

    # Load benchmark
    import pandas as pd

    df = pd.read_csv(csv_path)
    df["analyses_full"] = df["analyses_full"].apply(eval)

    df["raw_response"] = None
    for idx, row in tqdm(df.iterrows(), total=len(df), desc=model_name):
        context = row["context"]
        n_analyses = len(row["analyses_full"])
        if n_analyses == 0:
            df.loc[idx, "raw_response"] = "[]"
            continue

        prompt = build_prompt(context, n_analyses)
        resp = litellm.completion(
            model=model_name,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = resp.choices[0].message.content or ""
        df.loc[idx, "raw_response"] = raw

    df["parsed_response"] = df["raw_response"].apply(
        lambda x: json.dumps(parse_response(x)) if isinstance(x, str) else "[]"
    )
    df.to_csv(save_path, index=False)
    print(f"Saved {save_path}")
    return save_path


def main():
    load_dotenv(Path(__file__).resolve().parents[3] / ".env.local", override=True)

    csv_path = os.path.join(
        os.path.dirname(__file__), "..", "..", "..", "data", "spatialbench", "spatialbench.csv"
    )
    csv_path = os.path.abspath(csv_path)

    models = sys.argv[1:] if len(sys.argv) > 1 else ["claude-sonnet-4-6"]
    for model_name in models:
        for run_idx in range(3):
            run_spatialbench(csv_path, model_name, run_idx)


if __name__ == "__main__":
    main()
