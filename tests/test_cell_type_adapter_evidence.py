import csv
import json

from scripts.build_cell_type_adapter_evidence import build_cell_type_adapter_evidence


def test_build_cell_type_adapter_evidence(tmp_path):
    batch = tmp_path / "batch.json"
    batch.write_text(
        json.dumps(
            {
                "runs": [
                    {
                        "trial_id": "t1",
                        "dataset": "d1",
                        "tool": "scanvi",
                        "status": "completed",
                        "metrics": {
                            "accuracy": 0.8,
                            "macro_f1": 0.7,
                            "weighted_f1": 0.75,
                            "n_joined_cells": 100,
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    out_json, out_csv = build_cell_type_adapter_evidence(
        batch_jsons=[batch],
        out_json=tmp_path / "evidence.json",
        out_csv=tmp_path / "evidence.csv",
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["evidence_level"] == "bounded_benchmark_adapter_execution"
    assert payload["benchmark_scope"] == "selected_merfish_hypothalamic_and_retina_contract_trials"
    assert payload["selected_dataset_count"] == 1
    assert payload["selected_datasets"] == ["d1"]
    assert payload["not_full_paper_leaderboard"] is True
    assert (
        payload["canonical_target_table"]
        == "data/datasets/targets/cell_type_annotation/cell_type_annotation_target_to_beat.csv"
    )
    assert payload["tool_summary"]["scanvi"]["mean_accuracy"] == 0.8
    rows = list(csv.DictReader(out_csv.open(encoding="utf-8")))
    assert rows[0]["tool"] == "scanvi"


def test_harmonize_predicted_labels_fixes_spelling_not_distinct():
    """Label harmonization maps spelling/format/plural variants to the GT vocab but NEVER merges
    two genuinely distinct cell types (mirrors the CCI crosswalk fix; audit-confirmed bug)."""
    from spatial_explorer.core5.cell_type_metrics import harmonize_predicted_labels
    truth = ["Excitatory", "Inhibitory", "Astrocyte", "T cell"]
    out = harmonize_predicted_labels(
        ["Excitatory neurons", "Inhibitory", "Astrocytes", "T-cell", "Excitatory"], truth)
    assert out[0] == "Excitatory"   # 'Excitatory neurons' -> 'Excitatory'
    assert out[1] == "Inhibitory"
    assert out[2] == "Astrocyte"    # plural -> singular GT label
    assert out[3] == "T cell"       # hyphen -> space GT label
    assert out[4] == "Excitatory"   # exact match preserved
    # a predicted label with NO normalized GT match is kept as-is (never forced onto a wrong type)
    assert harmonize_predicted_labels(["Microglia"], truth)[0] == "Microglia"
