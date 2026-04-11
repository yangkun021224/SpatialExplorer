"""Base LLM baseline for finding-level evaluation on SpatialBench.

Instead of predicting "what methods did this paper use", this predicts
"what biological findings did this paper likely report" — the correct
evaluation dimension for spatial transcriptomics agents.

Output format:
  [{paper_id, findings: [{id, finding}]}, ...]
"""
from __future__ import annotations

import csv
import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env.local", override=True)
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]


FINDINGS_PROMPT = """\
You are an expert spatial transcriptomics researcher.

Given the following background about a spatial transcriptomics study, \
predict the key spatial biology findings that the paper likely reported.

Background:
{context}

Predict {n_findings} specific spatial biology findings. Each finding should be \
a concrete biological observation or conclusion, NOT a method description.

Good examples:
- "MOBP and MBP are white matter-specific marker genes in DLPFC Visium data"
- "SPP1+ macrophages co-localize with POSTN+ myofibroblasts in the infarct border zone"
- "Spatially variable genes define distinct brain compartment boundaries at E9.5"

Bad examples (do NOT output these):
- "Spatial autocorrelation analysis was performed using Moran's I"
- "The authors used cell2location for spatial deconvolution"
- "Clustering was done with the Leiden algorithm"

Output ONLY a JSON array:
[{{"id": "F1", "finding": "..."}}, {{"id": "F2", "finding": "..."}}, ...]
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


def run_base_llm_findings(
    bench_csv: str,
    output_path: str,
    model: str | None = None,
    paper_ids: list[str] | None = None,
) -> str:
    """Run base LLM to predict findings for SpatialBench papers.

    Args:
        bench_csv: Path to spatialbench.csv
        output_path: Where to save results JSON
        model: LLM model name
        paper_ids: Optional list of paper IDs to process (default: all)

    Returns:
        Path to saved JSON.
    """
    import litellm

    litellm.drop_params = True

    model = model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")

    with open(bench_csv, encoding="utf-8") as f:
        papers = list(csv.DictReader(f))

    # Load GT findings counts for n_findings target
    findings_dir = os.path.join(os.path.dirname(bench_csv), "papers")

    results = []
    for paper in papers:
        pid = paper["id"]

        if paper_ids and pid not in paper_ids:
            continue

        context = paper.get("context", "")
        if not context:
            print(f"  Skipping paper {pid} (no context)")
            continue

        # Determine target number of findings from GT
        gt_path = os.path.join(findings_dir, f"{pid}_findings_gt.json")
        n_findings = 8  # default
        if os.path.exists(gt_path):
            with open(gt_path, encoding="utf-8") as f:
                gt = json.load(f)
            n_findings = len(gt.get("findings", []))

        prompt = FINDINGS_PROMPT.format(context=context, n_findings=n_findings)

        try:
            resp = litellm.completion(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=4000,
            )
            raw = resp.choices[0].message.content or ""
            findings = _parse_response(raw)
        except Exception as e:
            print(f"  Error paper {pid}: {e}")
            findings = []
            raw = ""

        results.append({
            "paper_id": pid,
            "n_gt": n_findings,
            "findings": findings,
            "raw": raw,
        })
        print(f"  Paper {pid}: {len(findings)} findings predicted (gt={n_findings})")

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {output_path}")
    return output_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("bench_csv", help="Path to spatialbench.csv")
    parser.add_argument("output", help="Output JSON path")
    parser.add_argument("--model", default=None)
    parser.add_argument("--paper-ids", nargs="*", default=None,
                        help="Only process these paper IDs")
    args = parser.parse_args()
    run_base_llm_findings(args.bench_csv, args.output, args.model, args.paper_ids)
