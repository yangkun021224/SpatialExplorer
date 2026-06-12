import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.representative_topn_package import (
    REPRESENTATIVE_TOPN_PACKAGE_SCHEMA_VERSION,
    build_representative_topn_package,
)


ROOT = Path("docs/leaderboard10_20260609")
EXECUTION = ROOT / "agent_runtime_execution_manifest.v1.json"
SCORING = ROOT / "agent_runtime_scoring_arbitration_gate.v1.json"
CONSISTENCY = ROOT / "agent_runtime_consistency_audit.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_representative_topn_package.py")

REPRESENTATIVE_IDS = [
    "sdd_dlpfc_12_slices_crossbenchmark",
    "svg_01_10x_visium_mouse_brain",
    "celltype_merfish_hypothalamic",
    "deconv_seqfish_figure3a",
    "cci_mosta_s37b_detail",
]


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_representative_top4_package_rewrites_commands_and_scoring_paths():
    output_root = "outputs/agent_runtime_representative_top4_20260611/candidate_outputs"

    payload = build_representative_topn_package(
        execution_manifest=_load(EXECUTION),
        scoring_gate=_load(SCORING),
        consistency_audit=_load(CONSISTENCY),
        representative_ids=REPRESENTATIVE_IDS,
        output_root=output_root,
        source_execution_path=EXECUTION,
        source_scoring_path=SCORING,
        source_consistency_path=CONSISTENCY,
    ).to_dict()

    assert payload["schema_version"] == REPRESENTATIVE_TOPN_PACKAGE_SCHEMA_VERSION
    assert payload["package_id"] == "representative_top4"
    assert payload["task_count"] == 5
    assert payload["command_count"] == 20
    assert payload["candidate_count"] == 20
    assert payload["formal_active9_execution"] is False
    assert payload["source_scope"] == "active9_subset"
    assert payload["selection_source"] == "static_prior"
    assert payload["representative_ids"] == REPRESENTATIVE_IDS

    execution = payload["execution_manifest"]
    scoring = payload["scoring_gate"]
    preflight = payload["confirmed_preflight_gate"]
    readiness = payload["partial_run_readiness"]
    audit = payload["partial_run_command_audit"]

    assert execution["task_count"] == 5
    assert scoring["task_count"] == 5
    assert scoring["scoring_candidate_count"] == 20
    assert preflight["user_confirmed"] is True
    assert preflight["real_run_allowed"] is True
    assert preflight["formal_full_set_allowed"] is True
    assert preflight["any_task_runnable"] is True
    assert preflight["global_blockers"] == []
    assert preflight["task_count"] == 5
    assert readiness["preview_status"] == "full_run_ready"
    assert readiness["runnable_task_count"] == 5
    assert readiness["runnable_command_count"] == 20
    assert audit["audit_status"] in {"passed", "warning"}
    assert audit["runnable_task_count"] == 5
    assert audit["audited_command_count"] == 20
    assert audit["error_counts"] == {}

    scoring_by_id = {task["leaderboard_id"]: task for task in scoring["tasks"]}
    for task in execution["tasks"]:
        assert task["leaderboard_id"] in REPRESENTATIVE_IDS
        assert task["manifest_status"] == "planned"
        assert task["candidate_count"] == 4
        assert len(task["planned_commands"]) == 4
        expected_dirs = []
        for command in task["planned_commands"]:
            expected = (
                Path(output_root)
                / task["leaderboard_id"]
                / f"rank{int(command['rank']):02d}_{command['tool_id']}"
            ).as_posix()
            expected_dirs.append(expected)
            assert command["out_dir"] == expected
            assert "agent_runtime_leaderboard10" not in command["out_dir"]
            assert command["command_argv"][command["command_argv"].index("--out-dir") + 1] == expected
            assert command["would_execute"] is False
            assert command["executes_tools"] is False
            assert command["scorer_inputs"]

        scoring_task = scoring_by_id[task["leaderboard_id"]]
        assert scoring_task["candidate_count"] == 4
        assert [
            candidate["source_out_dir"]
            for candidate in scoring_task["scoring_candidates"]
        ] == expected_dirs


def test_representative_top4_package_cli_writes_split_artifacts(tmp_path):
    out_dir = tmp_path / "representative_top4"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--out-dir",
            str(out_dir),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    summary = json.loads((out_dir / "representative_topn_package.v1.json").read_text(encoding="utf-8"))
    execution = json.loads((out_dir / "inputs/representative_top4_execution_manifest.v1.json").read_text(encoding="utf-8"))
    scoring = json.loads((out_dir / "inputs/representative_top4_scoring_arbitration_gate.v1.json").read_text(encoding="utf-8"))
    preflight = json.loads((out_dir / "inputs/representative_top4_confirmed_preflight_gate.v1.json").read_text(encoding="utf-8"))
    readiness = json.loads((out_dir / "inputs/representative_top4_partial_run_readiness.v1.json").read_text(encoding="utf-8"))
    audit = json.loads((out_dir / "inputs/representative_top4_partial_run_command_audit.v1.json").read_text(encoding="utf-8"))

    assert "package_id=representative_top4 tasks=5 commands=20" in result.stdout
    assert summary["schema_version"] == REPRESENTATIVE_TOPN_PACKAGE_SCHEMA_VERSION
    assert execution["schema_version"] == "agent_runtime_execution_manifest.v1"
    assert scoring["schema_version"] == "agent_runtime_scoring_arbitration_gate.v1"
    assert preflight["schema_version"] == "agent_runtime_real_run_preflight_gate.v1"
    assert readiness["schema_version"] == "agent_runtime_partial_run_readiness.v1"
    assert audit["schema_version"] == "agent_runtime_partial_run_command_audit.v1"


def test_representative_top4_package_collapses_duplicate_out_dir_arguments():
    execution = _load(EXECUTION)
    first_task = next(
        task
        for task in execution["tasks"]
        if task["leaderboard_id"] == "svg_01_10x_visium_mouse_brain"
    )
    first_command = first_task["planned_commands"][0]
    first_command["command_argv"].extend(["--out-dir", "outputs/stale_duplicate"])

    payload = build_representative_topn_package(
        execution_manifest=execution,
        scoring_gate=_load(SCORING),
        consistency_audit=_load(CONSISTENCY),
        representative_ids=REPRESENTATIVE_IDS,
        output_root="outputs/agent_runtime_representative_top4_20260611/candidate_outputs",
    ).to_dict()

    svg_task = next(
        task
        for task in payload["execution_manifest"]["tasks"]
        if task["leaderboard_id"] == "svg_01_10x_visium_mouse_brain"
    )
    command = svg_task["planned_commands"][0]

    assert command["command_argv"].count("--out-dir") == 1
    assert "outputs/stale_duplicate" not in command["command_argv"]
    assert command["command_argv"][command["command_argv"].index("--out-dir") + 1] == command["out_dir"]


def test_representative_top4_package_records_llm_overlay_selection_source():
    execution = _load(EXECUTION)
    execution["llm_ranking_overlay_source"] = "agent_runtime_llm_selection_evidence.v1"
    for task in execution["tasks"]:
        task["llm_ranking_overlay"] = {
            "status": "overlay_applied",
            "llm_selected_tools": [
                command["tool_id"] for command in task.get("planned_commands") or []
            ],
            "dropped_candidates": [],
        }

    payload = build_representative_topn_package(
        execution_manifest=execution,
        scoring_gate=_load(SCORING),
        consistency_audit=_load(CONSISTENCY),
        representative_ids=REPRESENTATIVE_IDS,
        output_root="outputs/agent_runtime_representative_top4_20260611/llm_overlay_candidate_outputs",
        source_execution_path="outputs/agent_runtime_representative_top4_20260611/inputs_llm_overlay/representative_top4_llm_overlay_execution_manifest.v1.json",
    ).to_dict()

    assert payload["selection_source"] == "llm_overlay"
    assert payload["execution_manifest"]["selection_source"] == "llm_overlay"
    assert payload["source_paths"]["selection_source"] == "llm_overlay"
    assert payload["source_paths"]["llm_ranking_overlay_source"] == "agent_runtime_llm_selection_evidence.v1"
