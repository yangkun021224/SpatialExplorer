import json
from pathlib import Path

from spatial_explorer.agent_runtime.execution_inputs import (
    resolve_execution_inputs,
)


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")


def _manifest_item(leaderboard_id: str) -> dict:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return next(
        item
        for item in data["leaderboards"]
        if item["leaderboard_id"] == leaderboard_id
    )


def test_execution_inputs_resolve_svg_h5ad_and_exclude_output_metrics():
    item = _manifest_item("svg_01_10x_visium_mouse_brain")

    resolved = resolve_execution_inputs(item, root=Path("."))
    payload = resolved.to_dict()

    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["inputs"]["h5ad_path"]["status"] == "resolved"
    assert payload["inputs"]["h5ad_path"]["path"].endswith(
        "01_10x_Visium_mouse_brain.h5ad"
    )
    assert payload["inputs"]["truth_csv"]["status"] == "resolved"
    assert payload["inputs"]["truth_csv"]["required"] is False
    assert payload["inputs"]["truth_csv"]["path"].endswith(
        "benchmark_outputs/MoranI/01_10x_Visium_mouse_brain.csv"
    )
    assert any(
        excluded["reason"] == "historical_output_or_documentation"
        for excluded in payload["excluded_resources"]
    )


def test_execution_inputs_resolve_cell_type_trial_assets():
    item = _manifest_item("celltype_merfish_hypothalamic")

    payload = resolve_execution_inputs(item, root=Path(".")).to_dict()

    assert payload["inputs"]["spatial_h5ad"]["status"] == "resolved"
    assert "MERFISH_hypothalamic/spatial/" in payload["inputs"]["spatial_h5ad"]["path"]
    assert payload["inputs"]["reference_h5ad"]["status"] == "resolved"
    assert payload["inputs"]["reference_h5ad"]["path"].endswith("hypothalamic_sc.h5ad")
    assert payload["inputs"]["truth_csv"]["status"] == "resolved"
    assert payload["inputs"]["truth_csv"]["path"].endswith("_truth.csv")


def test_execution_inputs_resolve_cci_expression_csv_from_dataset_scope():
    item = _manifest_item("cci_dlpfc_s36b")

    payload = resolve_execution_inputs(item, root=Path(".")).to_dict()

    assert payload["inputs"]["expression_csv"]["status"] == "resolved"
    assert payload["inputs"]["expression_csv"]["path"].endswith("DLPFC_151507_exprsn_df.csv")
    assert payload["inputs"]["h5ad_path"]["status"] == "resolved"
    assert payload["inputs"]["h5ad_path"]["path"].endswith(
        "agent_runtime_prepared_inputs/cci/DLPFC_151507_exprsn_df.h5ad"
    )


def test_execution_inputs_keep_blocked_deconvolution_without_fake_paths():
    item = _manifest_item("deconv_merfish_figure3b")

    payload = resolve_execution_inputs(item, root=Path(".")).to_dict()

    assert payload["fresh_execution_status"] == "blocked"
    assert payload["inputs"]["spatial_h5ad"]["status"] == "unresolved_placeholder"
    assert payload["inputs"]["reference_h5ad"]["status"] == "unresolved_placeholder"
    assert any(
        resource["reason"] == "compressed_dataset_requires_loader_or_extraction"
        for resource in payload["excluded_resources"]
    )


def test_execution_inputs_resolve_seqfish_deconvolution_h5ad_pair():
    item = _manifest_item("deconv_seqfish_figure3a")

    payload = resolve_execution_inputs(item, root=Path(".")).to_dict()

    assert payload["fresh_execution_status"] == "planned"
    assert payload["inputs"]["spatial_h5ad"]["status"] == "resolved"
    assert payload["inputs"]["spatial_h5ad"]["path"].endswith("data4tangram/st.h5ad")
    assert payload["inputs"]["reference_h5ad"]["status"] == "resolved"
    assert payload["inputs"]["reference_h5ad"]["path"].endswith("data4tangram/sc.h5ad")
    assert payload["inputs"]["label_column"]["status"] == "resolved"
    assert payload["inputs"]["label_column"]["path"] == "celltype"
    assert payload["inputs"]["label_column"]["source"] == "seqfish_tangram_reference_obs_schema"
    assert payload["inputs"]["row_alignment_csv"]["status"] == "resolved"
    assert payload["inputs"]["row_alignment_csv"]["required"] is False
    assert payload["inputs"]["row_alignment_csv"]["path"].endswith(
        "seqfish10000_rectindex_to_spatialdwls_gt_spot.v1.csv"
    )
