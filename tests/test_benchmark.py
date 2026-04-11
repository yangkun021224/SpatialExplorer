"""Phase G tests: SpatialBench benchmark framework."""
import json
import os

import pytest


def test_benchmark_csv_exists():
    """Verify spatialbench.csv exists with correct structure."""
    import csv

    csv_path = os.path.join(
        os.path.dirname(__file__), "..", "data", "spatialbench", "spatialbench.csv"
    )
    csv_path = os.path.abspath(csv_path)
    assert os.path.isfile(csv_path), f"spatialbench.csv not found at {csv_path}"

    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert len(rows) >= 9, f"Expected >= 9 papers, got {len(rows)}"

    required_cols = {"id", "context", "analyses_titles", "analyses_full", "tissue", "platform"}
    actual_cols = set(rows[0].keys())
    missing = required_cols - actual_cols
    assert not missing, f"Missing columns: {missing}"
    print(f"spatialbench.csv: {len(rows)} papers, columns: {sorted(actual_cols)}")


def test_benchmark_pdfs_present():
    """Verify renamed PDFs exist in data/spatialbench/papers/."""
    papers_dir = os.path.join(
        os.path.dirname(__file__), "..", "data", "spatialbench", "papers"
    )
    papers_dir = os.path.abspath(papers_dir)
    pdfs = [f for f in os.listdir(papers_dir) if f.endswith(".pdf") and f[0].isdigit()]
    assert len(pdfs) >= 9, f"Expected >= 9 PDFs, got {len(pdfs)}: {pdfs}"
    print(f"PDFs: {sorted(pdfs)}")


def test_metrics_importable():
    """Verify benchmark metrics module is importable."""
    from spatial_explorer.benchmark.metrics import (
        SPATIAL_CATEGORIES,
        compute_category_coverage,
        compute_full_metrics,
        compute_metrics,
    )

    assert len(SPATIAL_CATEGORIES) == 12
    assert SPATIAL_CATEGORIES[0] == "S1"
    print(f"Categories: {SPATIAL_CATEGORIES}")


def test_metrics_computation():
    """Verify metrics computation on synthetic data."""
    import pandas as pd

    from spatial_explorer.benchmark.metrics import compute_full_metrics

    # Synthetic judged data: 2 papers
    data = {
        "parsed_judge_response": [
            # Paper 1: 3 proposals, 2 match
            [
                {"match": True, "matched_category": "S1", "reason": "domain id"},
                {"match": True, "matched_category": "S2", "reason": "SVG"},
                {"match": False, "matched_category": None, "reason": "no match"},
            ],
            # Paper 2: 2 proposals, 1 match
            [
                {"match": True, "matched_category": "S3", "reason": "deconv"},
                {"match": False, "matched_category": None, "reason": "no match"},
            ],
        ]
    }
    df = pd.DataFrame(data)

    results = compute_full_metrics(df)

    # micro_avg = mean(2/3, 1/2) = mean(0.667, 0.5) = 0.583
    assert abs(results["micro_avg"] - 0.5833) < 0.01, f"micro_avg={results['micro_avg']}"
    # macro_avg = 3/5 = 0.6
    assert abs(results["macro_avg"] - 0.6) < 0.01, f"macro_avg={results['macro_avg']}"
    # 3 categories hit: S1, S2, S3 → coverage = 3/12 = 0.25
    assert abs(results["coverage"] - 0.25) < 0.01, f"coverage={results['coverage']}"
    assert results["n_papers"] == 2
    assert results["n_proposals"] == 5
    assert results["n_matches"] == 3
    print(f"Metrics: {results}")


def test_base_llm_prompt_format():
    """Verify base LLM prompt contains spatial analysis references."""
    from spatial_explorer.benchmark.run_base_llm import build_prompt

    prompt = build_prompt("This is a test background about brain tissue.", 5)
    assert "spatial transcriptomics" in prompt.lower()
    assert "5" in prompt  # n_analyses
    assert "Moran" in prompt  # spatial autocorrelation reference
    assert "BayesSpace" in prompt or "SpaGCN" in prompt  # domain identification
    assert "JSON" in prompt
    print(f"Prompt length: {len(prompt)} chars")


def test_parse_response():
    """Verify response parsing handles various formats."""
    from spatial_explorer.benchmark.run_base_llm import parse_response

    # Clean JSON array
    raw1 = '[{"title": "SVG Detection", "description": "Use Moran I."}]'
    assert len(parse_response(raw1)) == 1

    # With code fences
    raw2 = '```json\n[{"title": "a", "description": "b"}]\n```'
    assert len(parse_response(raw2)) == 1

    # Wrapped in explanation
    raw3 = 'Here are the analyses:\n[{"title": "x", "description": "y"}]\nDone.'
    assert len(parse_response(raw3)) == 1

    # Invalid
    raw4 = "I cannot process this request."
    assert parse_response(raw4) == []

    print("parse_response: all formats OK")


def test_judge_prompt_format():
    """Verify judge prompt template is valid."""
    from spatial_explorer.benchmark.run_llm_judge import JUDGE_PROMPT_TEMPLATE

    assert "{proposed}" in JUDGE_PROMPT_TEMPLATE
    assert "{ground_truth}" in JUDGE_PROMPT_TEMPLATE
    assert "matched_category" in JUDGE_PROMPT_TEMPLATE
    assert "S1-S12" in JUDGE_PROMPT_TEMPLATE
    print("Judge prompt template OK")
