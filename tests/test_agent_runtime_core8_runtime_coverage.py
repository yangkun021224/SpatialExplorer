import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.core8_runtime_coverage import (
    CORE8_RUNTIME_COVERAGE_SCHEMA_VERSION,
    build_core8_runtime_coverage_audit,
)
from spatial_explorer.agent_runtime.taxonomy import CORE8_FUNCTIONS


ROOT = Path("docs/leaderboard10_20260609")
BLUEPRINT = Path("docs/agent_runtime_core8_pipeline_blueprint.v1.json")
EXECUTION = ROOT / "agent_runtime_execution_manifest.v1.json"
SCORING = ROOT / "agent_runtime_scoring_arbitration_gate.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_core8_runtime_coverage.py")


def _payload():
    return build_core8_runtime_coverage_audit(
        core8_blueprint=json.loads(BLUEPRINT.read_text(encoding="utf-8")),
        execution_manifest=json.loads(EXECUTION.read_text(encoding="utf-8")),
        scoring_gate=json.loads(SCORING.read_text(encoding="utf-8")),
        source_paths={
            "core8_blueprint": BLUEPRINT.as_posix(),
            "execution_manifest": EXECUTION.as_posix(),
            "scoring_gate": SCORING.as_posix(),
        },
    ).to_dict()


def test_core8_runtime_coverage_separates_core8_and_leaderboard_layers():
    payload = _payload()

    assert payload["schema_version"] == CORE8_RUNTIME_COVERAGE_SCHEMA_VERSION
    assert payload["audit_status"] == "passed"
    assert payload["function_count"] == 8
    assert payload["expected_functions"] == list(CORE8_FUNCTIONS)
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["status_counts"] == {
        "core8_only": 3,
        "leaderboard10_scoring_gate": 5,
    }


def test_core8_runtime_coverage_marks_five_paper_ranking_functions():
    payload = _payload()
    by_function = {item["function"]: item for item in payload["functions"]}

    for function in (
        "spatial_domain_detection",
        "spatial_variable_genes",
        "cell_type_annotation",
        "deconvolution",
        "cell_communication",
    ):
        row = by_function[function]
        assert row["coverage_status"] == "leaderboard10_scoring_gate"
        assert row["primary_ranking_function"] is True
        assert row["leaderboard10_task_count"] == 2
        assert row["leaderboard10_scoring_candidate_count"] >= 4
        assert row["scorer_registered"] is True
        assert row["artifact_validators_registered"] is True


def test_core8_runtime_coverage_keeps_non_ranking_functions_out_of_paper_gate():
    payload = _payload()
    by_function = {item["function"]: item for item in payload["functions"]}

    assert by_function["quality_control"]["coverage_status"] == "core8_only"
    assert by_function["quality_control"]["contract_runner_status"] == "present"
    assert by_function["quality_control"]["leaderboard10_task_count"] == 0
    assert by_function["quality_control"]["scorer_registered"] is False

    assert by_function["pathway_enrichment"]["coverage_status"] == "core8_only"
    assert by_function["pathway_enrichment"]["contract_runner_status"] == "present"
    assert by_function["pathway_enrichment"]["leaderboard10_task_count"] == 0
    assert by_function["pathway_enrichment"]["scorer_registered"] is False

    assert by_function["gene_regulatory_network"]["coverage_status"] == "core8_only"
    assert by_function["gene_regulatory_network"]["contract_runner_status"] == "present"
    assert by_function["gene_regulatory_network"]["leaderboard10_task_count"] == 0
    assert by_function["gene_regulatory_network"]["scorer_registered"] is False


def test_core8_runtime_coverage_script_writes_json(tmp_path):
    out = tmp_path / "coverage.v1.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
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
    assert payload["schema_version"] == CORE8_RUNTIME_COVERAGE_SCHEMA_VERSION
    assert payload["status_counts"] == {
        "core8_only": 3,
        "leaderboard10_scoring_gate": 5,
    }


def test_core8_runtime_coverage_fails_when_primary_ranking_runner_is_missing(tmp_path):
    missing_project_root = tmp_path / "empty_project"
    missing_project_root.mkdir()

    payload = build_core8_runtime_coverage_audit(
        core8_blueprint=json.loads(BLUEPRINT.read_text(encoding="utf-8")),
        execution_manifest=json.loads(EXECUTION.read_text(encoding="utf-8")),
        scoring_gate=json.loads(SCORING.read_text(encoding="utf-8")),
        project_root=missing_project_root,
    ).to_dict()

    assert payload["audit_status"] == "failed"
    by_function = {item["function"]: item for item in payload["functions"]}
    assert by_function["spatial_domain_detection"]["primary_ranking_function"] is True
    assert by_function["spatial_domain_detection"]["contract_runner_status"] == "missing"


def test_core8_runtime_coverage_does_not_fail_for_core8_only_missing_runner(tmp_path):
    project_root = tmp_path / "project"
    project_root.mkdir()
    for runner in (
        "scripts/run_agent_function_sdd_contract.py",
        "scripts/run_agent_function_svg_contract.py",
        "scripts/run_agent_function_cell_type_contract.py",
        "scripts/run_agent_function_deconvolution_contract.py",
        "scripts/run_agent_function_cci_contract.py",
    ):
        path = project_root / runner
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# placeholder\n", encoding="utf-8")

    payload = build_core8_runtime_coverage_audit(
        core8_blueprint=json.loads(BLUEPRINT.read_text(encoding="utf-8")),
        execution_manifest=json.loads(EXECUTION.read_text(encoding="utf-8")),
        scoring_gate=json.loads(SCORING.read_text(encoding="utf-8")),
        project_root=project_root,
    ).to_dict()

    assert payload["audit_status"] == "passed"
    by_function = {item["function"]: item for item in payload["functions"]}
    assert by_function["quality_control"]["contract_runner_status"] == "missing"
    assert by_function["quality_control"]["primary_ranking_function"] is False
