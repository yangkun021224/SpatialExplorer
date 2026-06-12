import pandas as pd

from scripts.build_core5_adapter_evidence import build_core5_adapter_evidence


def test_build_core5_adapter_evidence_summarizes_completed_svg_trials(tmp_path):
    metrics = tmp_path / "svg_trial_metrics.csv"
    pd.DataFrame(
        {
            "method": ["fast_svg", "fast_svg", "slow_svg"],
            "dataset": ["d1", "d2", "d1"],
            "status": ["completed", "failed", "completed"],
            "aupr": [0.9, None, 0.8],
            "kendall": [0.5, None, 0.7],
            "n_genes_ranked": [100, 0, 50],
        }
    ).to_csv(metrics, index=False)
    out_csv = tmp_path / "evidence.csv"
    out_md = tmp_path / "evidence.md"

    build_core5_adapter_evidence(svg_outputs=[metrics], out_csv=out_csv, out_md=out_md)

    evidence = pd.read_csv(out_csv)
    fast = evidence[evidence["adapter_id"] == "fast_svg"].iloc[0]
    slow = evidence[evidence["adapter_id"] == "slow_svg"].iloc[0]

    assert fast["function"] == "svg_detection"
    assert fast["n_datasets"] == 2
    assert fast["n_completed"] == 1
    assert fast["n_failed"] == 1
    assert fast["mean_aupr"] == 0.9
    assert slow["mean_kendall"] == 0.7
    assert "verified evidence layer" in out_md.read_text(encoding="utf-8")
