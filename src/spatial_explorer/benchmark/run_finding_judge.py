"""Finding-level judge for SpatialBench evaluation.

Evaluates semantic match between agent-proposed findings and ground truth
biological findings extracted from published papers.

Unlike the method-level judge (run_llm_judge.py) which checks "did the agent
propose the same analysis method", this judge checks "did the agent predict
the same biological conclusion/finding".
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env.local", override=True)
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]


JUDGE_PROMPT = """\
You are evaluating whether an AI agent's proposed spatial biology finding \
semantically matches a ground truth finding from a published paper.

Agent's finding:
{agent_finding}

Ground truth finding:
{gt_finding}

Paper context (for reference):
{paper_context_snippet}

Does the agent's finding semantically match the ground truth finding?
A match means they describe the same biological observation or conclusion, \
even if phrased differently or with different levels of detail. For example:
- "MOBP marks white matter" matches "MOBP is a WM-specific oligodendrocyte marker"
- "T cells co-localize with tumor boundary" matches "CD8+ T cells are enriched at the invasive front"

But these do NOT match:
- "Moran's I was used for spatial autocorrelation" vs "MOBP is a WM marker" (method vs finding)
- "Liver has zonated gene expression" vs "Kupffer cells are periportal" (too different)

Answer in JSON:
{{"match": true or false, "confidence": "HIGH" or "MEDIUM" or "LOW", "reason": "brief explanation"}}
"""


def judge_finding_pair(
    agent_finding: str,
    gt_finding: str,
    paper_context: str,
    model: str,
) -> dict:
    """Judge whether one agent finding matches one GT finding."""
    import litellm

    litellm.drop_params = True

    context_snippet = paper_context[:500] if paper_context else ""

    prompt = JUDGE_PROMPT.format(
        agent_finding=agent_finding,
        gt_finding=gt_finding,
        paper_context_snippet=context_snippet,
    )

    resp = litellm.completion(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        max_tokens=300,
    )
    raw = resp.choices[0].message.content or "{}"
    return _parse_judge_response(raw)


def _parse_judge_response(raw: str) -> dict:
    """Parse the judge JSON response."""
    import re

    cleaned = raw.strip()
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
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass
        return {"match": False, "confidence": "LOW", "reason": f"Parse error: {cleaned[:100]}"}


def run_finding_judge(
    results_json: str,
    findings_dir: str,
    bench_csv: str,
    output_path: str,
    model: str | None = None,
) -> dict:
    """Run finding-level judge on agent results vs ground truth.

    Args:
        results_json: Path to agent findings JSON [{paper_id, findings: [{id, finding}]}]
        findings_dir: Directory with {id}_findings_gt.json files
        bench_csv: Path to spatialbench.csv for paper context
        output_path: Where to save judge results
        model: LLM model for judging

    Returns:
        Dict with per-paper results and aggregate metrics.
    """
    import csv

    model = model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")

    # Load agent results
    with open(results_json, encoding="utf-8") as f:
        agent_data = json.load(f)

    # Load paper contexts from CSV
    contexts: dict[str, str] = {}
    with open(bench_csv, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            contexts[str(row["id"])] = row.get("context", "")[:500]

    results = []
    total_agent_findings = 0
    total_matched_agent = 0
    total_gt_findings = 0
    total_matched_gt = 0

    for entry in agent_data:
        pid = str(entry["paper_id"])
        agent_findings = entry.get("findings", [])

        # Load ground truth findings
        gt_path = os.path.join(findings_dir, f"{pid}_findings_gt.json")
        if not os.path.exists(gt_path):
            print(f"  [WARN] No findings GT for paper {pid}, skipping")
            continue

        with open(gt_path, encoding="utf-8") as f:
            gt_data = json.load(f)
        gt_findings = gt_data.get("findings", [])

        context = contexts.get(pid, "")

        # For each agent finding, check against all GT findings
        agent_judgments = []
        matched_gt_ids: set[str] = set()

        for i, af in enumerate(agent_findings):
            af_text = af.get("finding", af.get("description", str(af)))
            best_match = None

            for gf in gt_findings:
                gf_text = gf.get("finding", "")
                gf_id = gf.get("id", "")

                print(f"  Paper {pid}: agent F{i+1} vs GT {gf_id}...")
                try:
                    result = judge_finding_pair(af_text, gf_text, context, model)
                except Exception as e:
                    print(f"    Error: {e}")
                    result = {"match": False, "confidence": "LOW", "reason": str(e)}

                if result.get("match"):
                    best_match = {"gt_id": gf_id, "gt_finding": gf_text, **result}
                    matched_gt_ids.add(gf_id)
                    break  # One match is enough

                time.sleep(0.5)  # Rate limit protection

            agent_judgments.append({
                "agent_finding": af_text,
                "matched": best_match is not None,
                "best_match": best_match,
            })

        n_agent = len(agent_findings)
        n_matched_agent = sum(1 for j in agent_judgments if j["matched"])
        n_gt = len(gt_findings)
        n_matched_gt = len(matched_gt_ids)

        precision = n_matched_agent / n_agent if n_agent > 0 else 0.0
        recall = n_matched_gt / n_gt if n_gt > 0 else 0.0

        paper_result = {
            "paper_id": pid,
            "n_agent_findings": n_agent,
            "n_gt_findings": n_gt,
            "n_matched_agent": n_matched_agent,
            "n_matched_gt": n_matched_gt,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "judgments": agent_judgments,
        }
        results.append(paper_result)

        total_agent_findings += n_agent
        total_matched_agent += n_matched_agent
        total_gt_findings += n_gt
        total_matched_gt += n_matched_gt

        print(f"  Paper {pid}: precision={precision:.3f} ({n_matched_agent}/{n_agent}), "
              f"recall={recall:.3f} ({n_matched_gt}/{n_gt})")

    # Aggregate metrics
    overall_precision = total_matched_agent / total_agent_findings if total_agent_findings > 0 else 0.0
    overall_recall = total_matched_gt / total_gt_findings if total_gt_findings > 0 else 0.0

    micro_precision = (
        sum(r["precision"] for r in results) / len(results) if results else 0.0
    )
    micro_recall = (
        sum(r["recall"] for r in results) / len(results) if results else 0.0
    )

    output = {
        "overall": {
            "macro_precision": round(overall_precision, 4),
            "macro_recall": round(overall_recall, 4),
            "micro_precision": round(micro_precision, 4),
            "micro_recall": round(micro_recall, 4),
            "total_agent_findings": total_agent_findings,
            "total_matched_agent": total_matched_agent,
            "total_gt_findings": total_gt_findings,
            "total_matched_gt": total_matched_gt,
        },
        "per_paper": results,
    }

    if output_path:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
        print(f"\nSaved {output_path}")

    print(f"\n=== Finding Judge Results ===")
    print(f"Micro precision: {micro_precision:.4f}")
    print(f"Micro recall:    {micro_recall:.4f}")
    print(f"Macro precision: {overall_precision:.4f}")
    print(f"Macro recall:    {overall_recall:.4f}")
    print(f"Matched/Total agent: {total_matched_agent}/{total_agent_findings}")
    print(f"Matched/Total GT:    {total_matched_gt}/{total_gt_findings}")

    return output


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Finding-level judge for SpatialBench")
    parser.add_argument("--bench", required=True, help="Path to spatialbench.csv")
    parser.add_argument("--results", required=True, help="Path to agent findings JSON")
    parser.add_argument("--findings-dir", required=True, help="Directory with findings GT files")
    parser.add_argument("--output", required=True, help="Output path for judge results")
    parser.add_argument("--model", default=None, help="Judge model name")
    args = parser.parse_args()

    model = args.model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
    run_finding_judge(args.results, args.findings_dir, args.bench, args.output, model)
