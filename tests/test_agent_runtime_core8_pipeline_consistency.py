from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
    CORE8_PIPELINE_BLUEPRINT_SCHEMA_VERSION,
    Core8PipelineResources,
    build_core8_pipeline_blueprint,
)
from spatial_explorer.agent_runtime.core8_pipeline_consistency import (
    build_core8_pipeline_consistency_audit,
)
from spatial_explorer.agent_runtime.selection_policy import SELECTION_POLICY_VERSION
from spatial_explorer.agent_runtime.taxonomy import CORE8_FUNCTIONS
from spatial_explorer.data_scout.data_profile import DataProfile


SCRIPT = Path("scripts/build_agent_runtime_core8_pipeline_consistency.py")


def _profile(*, spatial: bool = True, reference: bool = False) -> DataProfile:
    return DataProfile(
        n_obs=1500,
        n_vars=6000,
        zero_ratio=0.9,
        median_umi=2800.0,
        spatial_bbox_width=1200.0 if spatial else 0.0,
        spatial_bbox_height=900.0 if spatial else 0.0,
        spot_density=0.001 if spatial else 0.0,
        platform_guess="visium" if spatial else "unknown",
        platform_confidence="high" if spatial else "low",
        morans_I_top20_mean=0.25 if spatial else 0.0,
        morans_I_top20_max=0.55 if spatial else 0.0,
        morans_I_top20_min=0.07 if spatial else 0.0,
        morans_I_top5_genes={"G1": 0.55} if spatial else {},
        morans_computation_status="ok" if spatial else "failed_unknown",
        has_reference_scrna=reference,
        species_guess="human",
        species_confidence="medium",
        scale_bin="medium",
        sparsity_bin="medium",
        dataset_name="core8_unit_dataset",
    )


def _ready_blueprint_payload(tmp_path):
    reference = tmp_path / "reference.h5ad"
    lr_db = tmp_path / "lr.tsv"
    gmt = tmp_path / "genesets.gmt"
    tf_list = tmp_path / "tfs.txt"
    for path in (reference, lr_db, gmt, tf_list):
        path.write_text("placeholder\n", encoding="utf-8")
    return build_core8_pipeline_blueprint(
        _profile(spatial=True, reference=True),
        Core8PipelineResources(
            reference_h5ad=reference,
            ligand_receptor_resource=lr_db,
            pathway_gmt=gmt,
            tf_list=tf_list,
        ),
        top_n=4,
    ).to_dict()


def test_core8_pipeline_consistency_audit_passes_ready_blueprint(tmp_path):
    payload = build_core8_pipeline_consistency_audit(
        _ready_blueprint_payload(tmp_path),
        source_path="docs/agent_runtime_core8_pipeline_blueprint.v1.json",
    ).to_dict()

    assert payload["schema_version"] == "agent_runtime_core8_pipeline_consistency.v1"
    assert payload["audit_status"] == "passed"
    assert payload["source_path"] == "docs/agent_runtime_core8_pipeline_blueprint.v1.json"
    assert payload["blueprint_schema_version"] == CORE8_PIPELINE_BLUEPRINT_SCHEMA_VERSION
    assert payload["function_count"] == 8
    assert payload["canonical_function_count"] == 8
    assert payload["function_order"] == list(CORE8_FUNCTIONS)
    assert payload["expected_functions"] == list(CORE8_FUNCTIONS)
    assert payload["dag_order"] == list(CORE8_FUNCTIONS)
    assert payload["recommended_order"] == list(CORE8_FUNCTIONS)
    assert payload["status_counts"] == {"ready": 8}
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["issue_counts"] == {}
    assert all(
        function["selection_policy_source"] == SELECTION_POLICY_VERSION
        for function in payload["functions"]
    )


def test_core8_pipeline_consistency_detects_missing_function(tmp_path):
    blueprint = _ready_blueprint_payload(tmp_path)
    del blueprint["functions"]["gene_regulatory_network"]
    blueprint["function_count"] = 7

    payload = build_core8_pipeline_consistency_audit(blueprint).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["function_set_mismatch"] >= 1


def test_core8_pipeline_consistency_detects_execution_flag_violation(tmp_path):
    blueprint = _ready_blueprint_payload(tmp_path)
    blueprint["functions"]["quality_control"]["selected_tools"][0]["would_execute"] = True

    payload = build_core8_pipeline_consistency_audit(blueprint).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["execution_flag_violation"] >= 1


def test_core8_pipeline_consistency_detects_wrong_selection_source(tmp_path):
    blueprint = _ready_blueprint_payload(tmp_path)
    blueprint["functions"]["quality_control"]["selected_tools"][0][
        "selection_source"
    ] = "manual_list"

    payload = build_core8_pipeline_consistency_audit(blueprint).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["selection_source_mismatch"] >= 1


def test_core8_pipeline_consistency_accepts_selection_policy_source_alias(tmp_path):
    blueprint = _ready_blueprint_payload(tmp_path)
    for row in blueprint["functions"].values():
        for tool in row["selected_tools"]:
            tool["selection_policy_source"] = tool.pop("selection_source")

    payload = build_core8_pipeline_consistency_audit(blueprint).to_dict()

    assert payload["audit_status"] == "passed"
    assert all(
        function["selection_policy_source"] == SELECTION_POLICY_VERSION
        for function in payload["functions"]
    )


def test_core8_pipeline_consistency_detects_status_count_mismatch(tmp_path):
    blueprint = _ready_blueprint_payload(tmp_path)
    blueprint["status_counts"] = {"blocked": 1, "ready": 7}

    payload = build_core8_pipeline_consistency_audit(blueprint).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["status_counts_mismatch"] >= 1


def test_core8_pipeline_consistency_detects_resource_only_tool(tmp_path):
    blueprint = _ready_blueprint_payload(tmp_path)
    blueprint["functions"]["pathway_enrichment"]["selected_tools"].append(
        {
            "tool_id": "msigdbr",
            "rank": 99,
            "selector_score": 0,
            "selection_reason": "resource only",
            "expected_output_contract": "pathway_enrichment_table+pathway_scores",
            "selection_source": SELECTION_POLICY_VERSION,
            "risks": [],
            "executes_tools": False,
            "would_execute": False,
        }
    )

    payload = build_core8_pipeline_consistency_audit(blueprint).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["resource_only_tool_selected"] >= 1


def test_core8_pipeline_consistency_detects_missing_runtime_tool_id(tmp_path):
    blueprint = _ready_blueprint_payload(tmp_path)
    del blueprint["functions"]["pathway_enrichment"]["selected_tools"][0][
        "runtime_tool_id"
    ]

    payload = build_core8_pipeline_consistency_audit(blueprint).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["missing_runtime_tool_id"] >= 1


def test_build_agent_runtime_core8_pipeline_consistency_script(tmp_path):
    blueprint = tmp_path / "blueprint.v1.json"
    out = tmp_path / "consistency.v1.json"
    blueprint.write_text(
        json.dumps(_ready_blueprint_payload(tmp_path), indent=2) + "\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--blueprint",
            str(blueprint),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "status=passed" in result.stdout
    assert "functions=8" in result.stdout
    assert payload["audit_status"] == "passed"
    assert payload["issue_counts"] == {}


def test_core8_pipeline_consistency_audit_json_roundtrip(tmp_path):
    blueprint = _ready_blueprint_payload(tmp_path)
    payload = build_core8_pipeline_consistency_audit(blueprint).to_dict()

    reloaded = json.loads(json.dumps(payload))

    assert reloaded["schema_version"] == "agent_runtime_core8_pipeline_consistency.v1"
    assert reloaded["functions"][0]["function"] == "quality_control"


def test_core8_pipeline_consistency_is_exported_from_agent_runtime_package():
    from spatial_explorer import agent_runtime

    assert (
        agent_runtime.CORE8_PIPELINE_CONSISTENCY_SCHEMA_VERSION
        == "agent_runtime_core8_pipeline_consistency.v1"
    )
    assert callable(agent_runtime.build_core8_pipeline_consistency_audit)
