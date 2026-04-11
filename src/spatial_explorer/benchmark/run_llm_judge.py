"""LLM judge for SpatialBench evaluation.

Adapted from CellVoyager/CellBench/run_llm_judge.py.
Adds matched_category field for per-category analysis.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from tqdm import tqdm


JUDGE_PROMPT_TEMPLATE = """\
You are given a proposed spatial transcriptomics analysis and a set of ground \
truth analyses. Determine whether the proposed analysis matches at least one \
ground truth analysis.

A match means the proposed analysis covers substantially the same analytical \
goal and approach, even if the specific tool names differ (e.g., "BayesSpace" \
and "SpaGCN" both count as spatial domain identification).

Proposed:
{proposed}

Ground truth:
{ground_truth}

Answer in the following JSON format:
{{
    "match": true or false,
    "matched_category": "S1-S12 category of the matched ground truth, or null",
    "reason": "explanation of the match or mismatch"
}}
"""


def parse_judge_response(raw: str) -> dict:
    """Parse the judge's JSON response."""
    cleaned = raw.strip().replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Try extracting JSON object
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass
        return {"match": False, "matched_category": None, "reason": f"Parse error: {cleaned[:100]}"}


def judge_single(proposed: dict, ground_truth: list[dict], model: str = "gpt-4o") -> dict:
    """Judge a single proposed analysis against ground truth."""
    import litellm

    litellm.drop_params = True

    prompt = JUDGE_PROMPT_TEMPLATE.format(
        proposed=json.dumps(proposed, indent=2),
        ground_truth=json.dumps(ground_truth, indent=2),
    )
    resp = litellm.completion(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = resp.choices[0].message.content or "{}"
    return parse_judge_response(raw)


def run_judge(
    responses_csv: str,
    judge_model: str = "gpt-4o",
    output_dir: str = "judged",
) -> tuple[float, float]:
    """Run LLM judge on a responses CSV.

    Returns (micro_avg, macro_avg) match rates.
    """
    import pandas as pd

    os.makedirs(output_dir, exist_ok=True)
    basename = os.path.splitext(os.path.basename(responses_csv))[0]
    save_path = os.path.join(output_dir, f"{basename}_judged.csv")

    if os.path.isfile(save_path):
        print(f"Judged file already exists: {save_path}")
        df = pd.read_csv(save_path)
        df["parsed_judge_response"] = df["parsed_judge_response"].apply(
            lambda x: eval(x) if isinstance(x, str) else []
        )
    else:
        df = pd.read_csv(responses_csv)
        df["parsed_response"] = df["parsed_response"].apply(
            lambda x: eval(x) if isinstance(x, str) else []
        )
        df["analyses_full"] = df["analyses_full"].apply(
            lambda x: eval(x) if isinstance(x, str) else []
        )

        all_judge_responses = []
        for idx, row in tqdm(df.iterrows(), total=len(df), desc="Judging"):
            gt = row["analyses_full"]
            proposals = row["parsed_response"]
            paper_responses = []
            for proposal in proposals:
                result = judge_single(proposal, gt, model=judge_model)
                paper_responses.append(result)
            all_judge_responses.append(paper_responses)

        df["parsed_judge_response"] = all_judge_responses
        df.to_csv(save_path, index=False)
        print(f"Saved {save_path}")

    # Compute metrics
    from spatial_explorer.benchmark.metrics import compute_metrics

    return compute_metrics(df)


def run_judge_json(
    proposals_json: str,
    bench_csv: str,
    judge_model: str = "gpt-4o",
    output_path: str | None = None,
) -> list[dict]:
    """Run LLM judge on JSON-formatted proposals against benchmark ground truth.

    Args:
        proposals_json: Path to JSON file with [{paper_id, proposals: [{title, description}]}]
        bench_csv: Path to SpatialBench CSV with ground truth
        judge_model: Model to use for judging
        output_path: Where to save judge results JSON

    Returns:
        List of [{paper_id, judgments: [{match, matched_category, reason}]}]
    """
    import csv

    with open(proposals_json, encoding="utf-8") as f:
        proposals_data = json.load(f)

    # Load ground truth from CSV
    gt_by_paper: dict[str, list[dict]] = {}
    with open(bench_csv, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            pid = row["id"]
            try:
                gt_by_paper[pid] = eval(row.get("analyses_full", "[]"))
            except Exception:
                gt_by_paper[pid] = []

    results = []
    for entry in proposals_data:
        pid = str(entry["paper_id"])
        proposals = entry.get("proposals", [])
        gt = gt_by_paper.get(pid, [])

        judgments = []
        for i, proposal in enumerate(proposals):
            print(f"  Judging paper {pid} proposal {i + 1}/{len(proposals)}...")
            try:
                result = judge_single(proposal, gt, model=judge_model)
            except Exception as e:
                print(f"    Error: {e}")
                result = {"match": False, "matched_category": None, "reason": str(e)}
            judgments.append(result)

        results.append({"paper_id": pid, "judgments": judgments})
        n_match = sum(1 for j in judgments if j.get("match"))
        print(f"  Paper {pid}: {n_match}/{len(judgments)} matched")

    if output_path:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"Saved {output_path}")

    return results


def main():
    load_dotenv(Path(__file__).resolve().parents[3] / ".env.local", override=True)

    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("responses_csv", nargs="?", help="CSV mode: responses CSV")
    parser.add_argument("judge_model_pos", nargs="?", default="gpt-4o", help="Judge model (positional)")
    parser.add_argument("--bench", help="JSON mode: benchmark CSV path")
    parser.add_argument("--results", help="JSON mode: proposals JSON path")
    parser.add_argument("--output", help="JSON mode: output JSON path")
    parser.add_argument("--judge-model", default=None, help="Judge model name")
    args = parser.parse_args()

    if args.results and args.bench:
        # JSON mode
        model = args.judge_model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
        run_judge_json(args.results, args.bench, model, args.output)
    elif args.responses_csv:
        # CSV mode (legacy)
        model = args.judge_model or args.judge_model_pos or "gpt-4o"
        micro, macro = run_judge(args.responses_csv, model)
        print(f"Micro avg: {micro:.4f}, Macro avg: {macro:.4f}")
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
