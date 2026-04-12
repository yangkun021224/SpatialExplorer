"""
evaluation/closed_loop_eval.py

Closed-loop evaluation: compare agent discoveries vs Maynard 2021 ground truth.
Text-matching only — no data loading or API calls.
"""
import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_ground_truth() -> list:
    gt_path = PROJECT_ROOT / "evaluation" / "dlpfc_ground_truth.json"
    with open(gt_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["findings"]


def extract_notebook_text(exp_dir: str) -> str:
    """Concatenate all notebook text (code + markdown) from an experiment."""
    texts = []
    for nb_path in sorted(Path(exp_dir).glob("*.ipynb")):
        with open(nb_path, "r", encoding="utf-8") as f:
            nb = json.load(f)
        for cell in nb.get("cells", []):
            texts.append("".join(cell.get("source", [])))
    return "\n".join(texts)


def check_finding(text: str, finding: dict) -> dict:
    """Check whether a ground-truth finding is recovered in the text."""
    text_lower = text.lower()

    # Gene hits
    gene_hits = [g for g in finding["genes"] if g in text]

    # Keyword hits (case-insensitive)
    keyword_hits = [kw for kw in finding["keywords"] if kw.lower() in text_lower]

    # Recovery criterion: >= 1 gene hit OR >= 2 keyword hits
    recovered = len(gene_hits) >= 1 or len(keyword_hits) >= 2

    return {
        "finding_id": finding["id"],
        "category": finding["category"],
        "description": finding["description"],
        "gene_hits": gene_hits,
        "keyword_hits": keyword_hits,
        "recovered": recovered,
    }


def evaluate_experiment(exp_dir: str, findings: list) -> dict:
    """Evaluate one experiment against ground truth."""
    text = extract_notebook_text(exp_dir)
    results = [check_finding(text, f) for f in findings]
    n_recovered = sum(1 for r in results if r["recovered"])
    return {
        "n_findings": len(findings),
        "n_recovered": n_recovered,
        "recovery_rate": n_recovered / len(findings) * 100,
        "details": results,
    }


def main():
    findings = load_ground_truth()
    print(f"Ground truth: {len(findings)} findings from Maynard et al. 2021\n")

    experiments = {
        "A_full": str(PROJECT_ROOT / "outputs" / "experiment_A_full"),
        "A2_fixed": str(PROJECT_ROOT / "outputs" / "experiment_A2_dlpfc_fixed"),
        "B_no_he": str(PROJECT_ROOT / "outputs" / "experiment_B_no_he"),
        "C_baseline": str(PROJECT_ROOT / "outputs" / "experiment_C_baseline"),
    }

    all_results = {}
    for name, path in experiments.items():
        if not Path(path).exists():
            print(f"[SKIP] {name}: {path} not found")
            continue

        print(f"{'=' * 60}")
        print(f"Experiment: {name}")
        print(f"{'=' * 60}")

        result = evaluate_experiment(path, findings)
        all_results[name] = result

        for r in result["details"]:
            status = "HIT" if r["recovered"] else "MISS"
            print(f"  [{status}] {r['finding_id']}: {r['description'][:60]}")
            if r["gene_hits"]:
                print(f"         genes: {', '.join(r['gene_hits'])}")
            if r["keyword_hits"]:
                print(f"         keywords: {', '.join(r['keyword_hits'][:5])}")

        print(f"\n  Recovery: {result['n_recovered']}/{result['n_findings']} "
              f"({result['recovery_rate']:.0f}%)\n")

    # Comparison table
    print(f"\n{'=' * 60}")
    print("CLOSED-LOOP RECOVERY COMPARISON")
    print(f"{'=' * 60}")
    print(f"{'Finding':<45}", end="")
    for name in all_results:
        print(f"{name:>12}", end="")
    print()
    print("-" * (45 + 12 * len(all_results)))

    for finding in findings:
        fid = finding["id"]
        desc = finding["description"][:40]
        print(f"{fid} {desc:<42}", end="")
        for name in all_results:
            detail = next((d for d in all_results[name]["details"]
                           if d["finding_id"] == fid), None)
            if detail:
                print(f"{'HIT':>12}" if detail["recovered"] else f"{'MISS':>12}", end="")
            else:
                print(f"{'N/A':>12}", end="")
        print()

    print("-" * (45 + 12 * len(all_results)))
    print(f"{'TOTAL RECOVERED':<45}", end="")
    for name in all_results:
        r = all_results[name]
        print(f"{r['n_recovered']}/{r['n_findings']:>9}", end="")
    print()
    print(f"{'RECOVERY RATE':<45}", end="")
    for name in all_results:
        r = all_results[name]
        print(f"{r['recovery_rate']:>11.0f}%", end="")
    print()

    # Save
    save_path = PROJECT_ROOT / "experiments" / "phase9_closed_loop.json"
    save_path.parent.mkdir(parents=True, exist_ok=True)
    with open(save_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    print(f"\nSaved: {save_path}")


if __name__ == "__main__":
    main()
