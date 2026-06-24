"""TDD — enrich the Cartographer predicted-visualization panels with REAL measured values.

The panels were honest but information-poor: 06_pathway showed 3 pathways as qualitative
"Highest/Moderate/Lowest" while the real figure had 11 pathways with Combined Scores
(846/178/78.8); domains/genes carried no measured magnitudes. Root cause: _gather_findings
extracted only NAMES, and _NO_FABRICATION_CLAUSE (R2-C) forbade ALL numbers (over-correction —
R2-C's real concern was image2 INVENTING numbers because findings had no values).

Fix: extract real values (pathway Combined Score, domain ARI) and PERMIT showing the exact
measured values listed in the findings, while still forbidding invented numbers + fabricated
biology/anatomy (R2-C intent preserved). Tests the logic only — no image-render API needed.
"""
import json

import pandas as pd

from spatial_explorer.agent_runtime.core8_visualization import (
    DEFAULT_VIEWS,
    _gather_findings,
    _NO_FABRICATION_CLAUSE,
    build_focused_prompt,
    build_overview_prompt,
)

_VIEWS = {v.key: v for v in DEFAULT_VIEWS}


def _make_out_dir(tmp_path):
    out = tmp_path / "dlpfc"
    (out / "csv").mkdir(parents=True)
    pd.DataFrame({"n_clusters": [7], "ARI": [0.6477], "NMI": [0.7404]}).to_csv(
        out / "csv" / "sdd_metric_scores.csv", index=False)
    ora_dir = out / "csv" / "pathway_adapter_bridge" / "gseapy_dual"
    ora_dir.mkdir(parents=True)
    pd.DataFrame({"Term": ["HALLMARK_OXIDATIVE_PHOSPHORYLATION", "HALLMARK_ADIPOGENESIS",
                           "HALLMARK_GLYCOLYSIS", "HALLMARK_KRAS_SIGNALING_UP"],
                  "Adjusted P-value": [1e-9, 1e-5, 1e-4, 2e-4],
                  "Combined Score": [846.0, 178.0, 78.8, 78.2]}).to_csv(
        ora_dir / "pathway_ora_result.v1.csv", index=False)
    return out


def test_gather_findings_extracts_pathway_scores(tmp_path):
    out = _make_out_dir(tmp_path)
    f = _gather_findings({}, out)
    assert f.get("pathways_scored")                      # (term, score) tuples present
    terms = [t for t, _ in f["pathways_scored"]]
    scores = [s for _, s in f["pathways_scored"]]
    assert any("OXIDATIVE" in t for t in terms)
    assert 846.0 in scores                               # the real top Combined Score
    assert len(f["pathways_scored"]) >= 4                # more than the old 3


def test_gather_findings_extracts_sdd_ari(tmp_path):
    out = _make_out_dir(tmp_path)
    f = _gather_findings({}, out)
    assert f.get("sdd_ari") == 0.6477                    # real measured ARI surfaced


def test_pathway_prompt_includes_real_scores(tmp_path):
    out = _make_out_dir(tmp_path)
    f = _gather_findings({}, out)
    report = {"dataset_name": "dlpfc", "platform_guess": "visium",
              "functions": [{"function": "pathway_enrichment"}]}
    p = build_focused_prompt(report, f, _VIEWS["pathway"])
    assert "846" in p                                    # real value rendered into the prompt
    assert "OXIDATIVE" in p


def test_no_fab_clause_permits_listed_values_but_forbids_invented(tmp_path):
    c = _NO_FABRICATION_CLAUSE.lower()
    # permits the real measured values that ARE listed
    assert "may" in c and ("listed" in c or "measured value" in c)
    # still forbids invented numbers + fabricated biology (R2-C intent preserved)
    assert "invent" in c and "numeric" in c
    assert ("p-value" in c or "fdr" in c) and "beyond" in c


def test_overview_includes_real_ari(tmp_path):
    out = _make_out_dir(tmp_path)
    f = _gather_findings({}, out)
    report = {"dataset_name": "dlpfc", "platform_guess": "visium",
              "functions": [{"function": "spatial_domain_detection"},
                            {"function": "pathway_enrichment"}]}
    ov = build_overview_prompt(report, f)
    assert "0.6477" in ov or "0.648" in ov               # real ARI stated on the overview
