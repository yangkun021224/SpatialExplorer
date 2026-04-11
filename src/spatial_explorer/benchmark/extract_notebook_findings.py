"""
Extract biological findings from SpatialExplorer agent notebooks.

Usage:
    python -m spatial_explorer.benchmark.extract_notebook_findings <notebook_dir> <output_json>
    python src/spatial_explorer/benchmark/extract_notebook_findings.py <notebook_dir> <output_json>

For each GOOD notebook (per r3_notebook_catalog.json):
1. Read markdown cells (hypotheses, interpretations, conclusions)
2. Read code cell text outputs (statistical results)
3. Use LLM to extract 3-5 structured findings

Output: JSON array of {notebook, dataset, run, findings: [{id, finding}]}
"""

import json
import os
import re
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env.local", override=True)
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]

EXTRACTION_PROMPT = """\
You are extracting biological findings from a spatial transcriptomics analysis notebook.

Here is the content from the notebook (hypotheses, code results, interpretations):

{notebook_content}

Extract 3-5 specific biological findings that the analysis discovered.
Each finding must be a concrete observation with specific details (gene names,
statistics, spatial patterns), NOT a description of what method was used.

Good: "IGKC shows the strongest spatial autocorrelation (Moran's I=0.73) among all genes, indicating B-cell/plasma cell clusters are spatially coherent"
Bad: "Moran's I spatial autocorrelation analysis was performed"

Good: "Tumor-stroma boundary spots show 2.3x higher expression of SPP1 and COL1A1, suggesting active extracellular matrix remodeling at the invasion front"
Bad: "Differential expression analysis was performed between clusters"

Output ONLY a JSON array, no other text:
[{{"id": "F1", "finding": "..."}}, {{"id": "F2", "finding": "..."}}, ...]
"""


def extract_notebook_text(nb_path: str, max_chars: int = 12000) -> str:
    """Extract relevant text from a notebook for finding extraction."""
    with open(nb_path, "r", encoding="utf-8") as f:
        nb = json.load(f)

    parts = []
    for cell in nb.get("cells", []):
        if cell["cell_type"] == "markdown":
            src = "".join(cell.get("source", []))
            if src.strip():
                parts.append(src.strip())

        elif cell["cell_type"] == "code":
            # Extract text outputs (stdout, stderr) that contain results
            for out in cell.get("outputs", []):
                if out.get("output_type") == "stream":
                    text = "".join(out.get("text", []))
                    if text.strip():
                        parts.append(f"[Code output]\n{text.strip()}")
                elif out.get("output_type") == "execute_result":
                    data = out.get("data", {})
                    if "text/plain" in data:
                        text = "".join(data["text/plain"])
                        if text.strip():
                            parts.append(f"[Result]\n{text.strip()}")

    combined = "\n\n---\n\n".join(parts)
    if len(combined) > max_chars:
        combined = combined[:max_chars] + "\n\n[...truncated...]"
    return combined


def extract_findings_llm(notebook_content: str, model: str = None) -> list:
    """Use LLM to extract structured findings from notebook text."""
    import litellm
    litellm.drop_params = True

    model = model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
    prompt = EXTRACTION_PROMPT.format(notebook_content=notebook_content)

    try:
        resp = litellm.completion(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=2000,
        )
        raw = resp.choices[0].message.content or "[]"
    except Exception as e:
        print(f"  LLM call failed: {e}")
        return []

    # Parse JSON from response (handle markdown code blocks)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```\w*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)
        raw = raw.strip()

    try:
        findings = json.loads(raw)
        if isinstance(findings, list):
            return findings
    except json.JSONDecodeError:
        # Try to find JSON array in the response
        match = re.search(r"\[.*\]", raw, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
    print(f"  Could not parse LLM response as JSON")
    return []


def parse_notebook_name(nb_path: str):
    """Extract dataset and run from notebook path."""
    name = Path(nb_path).stem  # e.g. lymph_node_run1_analysis_1
    # Try to split on _run
    m = re.match(r"(.+?)_(run\d+)_analysis_(\d+)", name)
    if m:
        return m.group(1), m.group(2), int(m.group(3))
    return name, "run0", 0


def main():
    if len(sys.argv) < 3:
        print("Usage: python extract_notebook_findings.py <notebook_dir> <output_json>")
        sys.exit(1)

    nb_dir = sys.argv[1]
    output_path = sys.argv[2]

    # Load catalog to know which notebooks are GOOD
    catalog_path = os.path.join(os.path.dirname(nb_dir), "r3_notebook_catalog.json")
    if not os.path.exists(catalog_path):
        catalog_path = "results/r3_notebook_catalog.json"

    with open(catalog_path, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    good_notebooks = [
        nb for nb in catalog["notebooks"]
        if nb["rating"] == "GOOD"
    ]
    print(f"Found {len(good_notebooks)} GOOD notebooks (out of {catalog['total_notebooks']} total)")

    results = []
    for i, nb_info in enumerate(good_notebooks):
        nb_path = nb_info["notebook"]
        # Normalize path
        if not os.path.isabs(nb_path):
            nb_path = os.path.join(".", nb_path)
        nb_path = nb_path.replace("\\", "/")

        if not os.path.exists(nb_path):
            print(f"  [{i+1}/{len(good_notebooks)}] SKIP {nb_path} (not found)")
            continue

        dataset, run, analysis_idx = parse_notebook_name(nb_path)
        print(f"  [{i+1}/{len(good_notebooks)}] {Path(nb_path).name} ({dataset}/{run})...")

        text = extract_notebook_text(nb_path)
        if len(text) < 100:
            print(f"    Too little content ({len(text)} chars), skipping")
            continue

        findings = extract_findings_llm(text)
        print(f"    Extracted {len(findings)} findings")

        results.append({
            "notebook": Path(nb_path).name,
            "dataset": dataset,
            "run": run,
            "analysis_idx": analysis_idx,
            "findings": findings,
        })

        # Rate limit protection
        time.sleep(0.5)

    # Write output
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    total_findings = sum(len(r["findings"]) for r in results)
    print(f"\nDone: {len(results)} notebooks processed, {total_findings} findings extracted")
    print(f"Output: {output_path}")


if __name__ == "__main__":
    main()
