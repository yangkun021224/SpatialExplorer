import json

import pandas as pd

from spatial_explorer.core5.pathway_metrics import score_known_pathway_recovery, write_known_pathway_recovery


def test_score_known_pathway_recovery_detects_expected_themes(tmp_path):
    csv_path = tmp_path / "pathway.csv"
    pd.DataFrame(
        {
            "Term": [
                "HALLMARK_OXIDATIVE_PHOSPHORYLATION",
                "SYNAPTIC_SIGNALING_BY_NEUROTRANSMITTER",
                "MYELIN_SHEATH_ORGANIZATION",
                "UNRELATED",
            ],
            "NES": [2.0, 1.5, 1.2, 0.1],
        }
    ).to_csv(csv_path, index=False)

    payload = score_known_pathway_recovery(pathway_csv=csv_path, top_k=3)

    assert payload["schema_version"] == "pathway_recovery_metrics.v1"
    assert payload["evidence_level"] == "biological_recovery_validation"
    assert payload["benchmark_scope"] == "known_pathway_theme_recovery_not_direct_leaderboard"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["canonical_target_table"] == "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv"
    assert payload["recovered_count"] == 3
    assert payload["recovery_fraction"] == 1.0
    assert payload["hits"]["myelination"]["recovered"] is True


def test_write_known_pathway_recovery_writes_json(tmp_path):
    csv_path = tmp_path / "pathway.csv"
    out_json = tmp_path / "metrics.json"
    pd.DataFrame({"pathway": ["HALLMARK_OXIDATIVE_PHOSPHORYLATION"]}).to_csv(csv_path, index=False)

    write_known_pathway_recovery(pathway_csv=csv_path, out_json=out_json, top_k=1)

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["recovered_count"] == 1
    assert payload["expected_count"] == 3
