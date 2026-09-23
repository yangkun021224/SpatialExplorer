import json
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count

from spatial_explorer.agent_runtime.execution_manifest import (
    CCI_MULTISLICE_RUNNER_SCRIPT,
    HOST_PYTHON,
    SDD_MULTISLICE_RUNNER_SCRIPT,
    build_execution_manifest,
)
from spatial_explorer.agent_runtime.leaderboard_dryrun import (
    build_leaderboard10_dry_run_plan,
)
from spatial_explorer.agent_runtime.resource_readiness import (
    AgentRuntimeReadinessReport,
    ResourceCheck,
    TaskReadiness,
    build_readiness_report,
)
from spatial_explorer.agent_runtime.task_contract import (
    AgentRuntimeDryRunPlan,
    CandidateToolPlan,
    FunctionTaskContract,
    MetricTarget,
    RequiredArtifact,
)


ROOT = Path(".")
MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")


def _payload(top_n: int = 4):
    plan = build_leaderboard10_dry_run_plan(MANIFEST, top_n=top_n)
    readiness = build_readiness_report(plan, manifest_path=MANIFEST, root=ROOT)
    return build_execution_manifest(plan, readiness, root=ROOT).to_dict()


def test_execution_manifest_plans_ten_tasks_without_execution():
    payload = _payload()

    assert payload["schema_version"] == "agent_runtime_execution_manifest.v1"
    assert payload["task_count"] == all_leaderboard_count()
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["status_counts"]["blocked"] == 1
    assert "needs_resource_review" not in payload["status_counts"]
    assert payload["status_counts"]["planned"] == 9
    assert payload["command_count"] == 36
    assert all(task["executes_tools"] is False for task in payload["tasks"])
    for task in payload["tasks"]:
        for command in task["planned_commands"]:
            assert command["executes_tools"] is False
            assert command["would_execute"] is False


def test_execution_manifest_creates_commands_only_for_ready_tasks():
    payload = _payload(top_n=4)
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    ready = by_id["svg_01_10x_visium_mouse_brain"]
    assert ready["manifest_status"] == "planned"
    assert len(ready["planned_commands"]) == 4
    assert all(command["would_execute"] is False for command in ready["planned_commands"])
    assert all(command["command_argv"][0] == HOST_PYTHON for command in ready["planned_commands"])

    blocked = by_id["deconv_merfish_figure3b"]
    assert blocked["manifest_status"] == "blocked"
    assert blocked["planned_commands"] == []
    assert any("ground truth" in item.lower() for item in blocked["blocked_reasons"])

    mosta = by_id["cci_mosta_s37b_detail"]
    assert mosta["manifest_status"] == "planned"
    assert len(mosta["planned_commands"]) == 4
    assert any("fresh" in item.lower() for item in mosta["blocked_reasons"])
    assert all(command["would_execute"] is False for command in mosta["planned_commands"])
    assert all(command["runner_script"] == "scripts/run_agent_function_cci_contract.py" for command in mosta["planned_commands"])


def test_execution_manifest_uses_leaderboard_appropriate_contract_runner_scripts():
    payload = _payload(top_n=1)
    script_by_leaderboard = {}
    for task in payload["tasks"]:
        if not task["planned_commands"]:
            continue
        command = task["planned_commands"][0]
        script_by_leaderboard[task["leaderboard_id"]] = command["runner_script"]
        assert command["runner_script"] in command["command_argv"]

    assert script_by_leaderboard["sdd_dlpfc_12_slices_crossbenchmark"] == (
        "scripts/run_agent_function_sdd_multislice_contract.py"
    )
    assert script_by_leaderboard["svg_01_10x_visium_mouse_brain"] == (
        "scripts/run_agent_function_svg_contract.py"
    )
    assert script_by_leaderboard["celltype_merfish_hypothalamic"] == (
        "scripts/run_agent_function_cell_type_contract.py"
    )
    assert script_by_leaderboard["deconv_seqfish_figure3a"] == (
        "scripts/run_agent_function_deconvolution_contract.py"
    )
    assert script_by_leaderboard["cci_dlpfc_s36b"] == (
        "scripts/run_agent_function_cci_multislice_contract.py"
    )
    assert script_by_leaderboard["cci_mosta_s37b_detail"] == (
        "scripts/run_agent_function_cci_contract.py"
    )


def test_execution_manifest_keeps_missing_inputs_as_placeholders():
    payload = _payload(top_n=1)
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    sdd_command = by_id["sdd_dlpfc_12_slices_crossbenchmark"]["planned_commands"][0]
    assert sdd_command["runner_script"] == "scripts/run_agent_function_sdd_multislice_contract.py"
    assert "--input-contract" in sdd_command["command_argv"]
    assert "--subjob-strategy" in sdd_command["command_argv"]
    assert "--h5ad-path" not in sdd_command["command_argv"]

    cell_type_command = by_id["celltype_merfish_hypothalamic"]["planned_commands"][0]
    assert "--spatial-h5ad" in cell_type_command["command_argv"]
    assert "--reference-h5ad" in cell_type_command["command_argv"]
    assert any(
        str(arg).endswith("MERFISH_hypothalamic_1.h5ad")
        for arg in cell_type_command["command_argv"]
    )
    assert any(
        str(arg).endswith("hypothalamic_sc.h5ad")
        for arg in cell_type_command["command_argv"]
    )
    assert all(
        item["status"] == "resolved"
        for item in cell_type_command["required_inputs"]
    )

    deconv_command = by_id["deconv_seqfish_figure3a"]["planned_commands"][0]
    assert any(
        str(arg).endswith("data4tangram/st.h5ad")
        for arg in deconv_command["command_argv"]
    )
    assert any(
        str(arg).endswith("data4tangram/sc.h5ad")
        for arg in deconv_command["command_argv"]
    )
    assert "--label-column" in deconv_command["command_argv"]
    label_arg = deconv_command["command_argv"].index("--label-column") + 1
    assert deconv_command["command_argv"][label_arg] == "celltype"
    assert all(
        item["status"] == "resolved"
        for item in deconv_command["required_inputs"]
    )

    cci_command = by_id["cci_dlpfc_s36b"]["planned_commands"][0]
    assert cci_command["runner_script"] == "scripts/run_agent_function_cci_multislice_contract.py"
    assert "--input-contract" in cci_command["command_argv"]
    assert "--subjob-strategy" in cci_command["command_argv"]
    assert "--h5ad-path" not in cci_command["command_argv"]
    assert "--expression-csv" not in cci_command["command_argv"]
    assert all(item["status"] == "resolved" for item in cci_command["required_inputs"])


def test_execution_manifest_adds_svg_truth_csv_to_scorer_inputs_not_runner_argv():
    payload = _payload(top_n=1)
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    command = by_id["svg_01_10x_visium_mouse_brain"]["planned_commands"][0]

    truth_csv = command["scorer_inputs"]["truth_csv"]
    assert truth_csv.endswith(
        "benchmark_outputs/MoranI/01_10x_Visium_mouse_brain.csv"
    )
    assert truth_csv not in command["command_argv"]
    assert all(
        item["name"] != "truth_csv"
        for item in command["required_inputs"]
    )


def test_execution_manifest_runs_svg_mouse_brain_at_full_truth_scope():
    payload = _payload(top_n=1)
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    command = by_id["svg_01_10x_visium_mouse_brain"]["planned_commands"][0]

    argv = command["command_argv"]
    assert "--max-genes" in argv
    assert argv[argv.index("--max-genes") + 1] == "1050"


def test_execution_manifest_declares_scorer_inputs_for_all_active_leaderboards():
    payload = _payload(top_n=4)
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    expected = {
        "sdd_dlpfc_12_slices_crossbenchmark": {
            "truth_csv": "docs/leaderboard10_20260609/truth/sdd/sdd_dlpfc_12_slices_crossbenchmark_truth.csv"
        },
        "sdd_istbench_dlpfc_block_f": {
            "truth_csv": "docs/leaderboard10_20260609/truth/sdd/sdd_istbench_dlpfc_block_f_truth.csv"
        },
        "svg_01_10x_visium_mouse_brain": {
            "truth_csv": "data/derived/svg_expansion_assets_20260604_full50_sparkx_moran/benchmark_outputs/MoranI/01_10x_Visium_mouse_brain.csv"
        },
        "svg_02_10x_visium_human_heart_mi": {
            "truth_csv": "data/derived/svg_expansion_assets_20260604_full50_sparkx_moran/benchmark_outputs/MoranI/02_10x_Visium_Human_Heart_MI.csv"
        },
        "celltype_merfish_hypothalamic": {
            "truth_csv": "data/derived/_audits/cell_type_annotation_trials/truth/MERFISH_hypothalamic_MERFISH_hypothalamic_1_truth.csv"
        },
        "celltype_merfish_retina": {
            "truth_csv": "data/derived/_audits/cell_type_annotation_trials/truth/MERFISH_retina_DV1_truth.csv"
        },
        "deconv_seqfish_figure3a": {
            "truth_csv": "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_truth_rectindex_order.v1.csv",
            "row_alignment_csv": "data/derived/_audits/deconvolution_trials/seqfish10000_rectindex_to_spatialdwls_gt_spot.v1.csv",
            "prediction_row_id_column": "rect_index",
            "truth_row_id_column": "spatialdwls_spot_id",
        },
        "cci_dlpfc_s36b": {
            "truth_json": "data/derived/_audits/cell_communication_trials/table_s2_pathway_truth.v1.json"
        },
        "cci_mosta_s37b_detail": {
            "truth_json": "data/derived/_audits/cell_communication_trials/table_s3_pathway_truth.v1.json"
        },
    }

    for leaderboard_id, expected_inputs in expected.items():
        task = by_id[leaderboard_id]
        assert len(task["planned_commands"]) == 4
        for command in task["planned_commands"]:
            assert command["scorer_inputs"] == expected_inputs
            for value in expected_inputs.values():
                runner_needs_truth = (
                    leaderboard_id == "cci_mosta_s37b_detail"
                    and command["tool_id"] in {"spacci", "commot", "cellphonedb", "spatialdm"}
                    and value.endswith("table_s3_pathway_truth.v1.json")
                )
                if not runner_needs_truth:
                    assert value not in command["command_argv"]

    assert by_id["deconv_merfish_figure3b"]["planned_commands"] == []


def test_execution_manifest_passes_paper_aligned_args_for_all_mosta_cci_top4():
    payload = _payload(top_n=4)
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    commands = by_id["cci_mosta_s37b_detail"]["planned_commands"]
    by_tool = {command["tool_id"]: command for command in commands}

    assert set(by_tool) == {"spacci", "commot", "cellphonedb", "spatialdm"}
    assert by_tool["commot"]["runtime_tool_id"] == "commot_native_spatial_communication"

    for tool_id, command in by_tool.items():
        argv = command["command_argv"]
        assert "--paper-aligned" in argv, tool_id
        assert "--truth-json" in argv, tool_id
        assert argv[argv.index("--truth-json") + 1].endswith("table_s3_pathway_truth.v1.json")
        assert "--paper-aligned-dataset-id" in argv, tool_id
        assert argv[argv.index("--paper-aligned-dataset-id") + 1] == "cci_mosta_s37b_detail"
        assert "--method-config-json" in argv, tool_id
        assert argv[argv.index("--method-config-json") + 1].endswith(
            "cci_mosta_s37b_paper_aligned_top4_method_config_20260611.v1.json"
        )
        assert argv[argv.index("--max-cells") + 1] == "0"
        assert argv[argv.index("--max-interactions") + 1] == "0"
        prediction_artifacts = [
            artifact
            for artifact in command["expected_artifacts"]
            if artifact["artifact_type"] == "prediction"
        ]
        assert prediction_artifacts == [
            {
                "artifact_type": "prediction",
                "relative_path": "csv/cell_communication.csv",
                "required": True,
                "validator": "cci_pathway_prediction_table",
                "description": "Paper-aligned pathway-level CCI predictions.",
                "planned": True,
            }
        ]


def test_mosta_cci_top4_method_config_uses_mouse_compatible_spacci_database():
    config_path = Path(
        "data/derived/_audits/cell_communication_trials/"
        "cci_mosta_s37b_paper_aligned_top4_method_config_20260611.v1.json"
    )
    payload = json.loads(config_path.read_text(encoding="utf-8"))
    spacci = payload["spacci"]

    assert spacci["species"] == "Mouse"
    assert spacci["database"] != "CellPhoneDB"
    assert spacci["database"] in {"CellChat", "Cellinker"}


def test_execution_manifest_links_sdd_multislice_contract_instead_of_single_h5ad():
    payload = _payload(top_n=4)
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    for leaderboard_id in [
        "sdd_dlpfc_12_slices_crossbenchmark",
        "sdd_istbench_dlpfc_block_f",
    ]:
        task = by_id[leaderboard_id]
        assert task["manifest_status"] == "planned"
        assert len(task["planned_commands"]) == 4
        assert task["candidate_count"] == 4
        command = task["planned_commands"][0]
        assert command["runner_script"] == "scripts/run_agent_function_sdd_multislice_contract.py"
        assert any(
            item["name"] == "input_contract"
            and item["value"].endswith("agent_runtime_sdd_multislice_input_contract.v1.json")
            for item in command["required_inputs"]
        )
        assert command["required_inputs"][0]["status"] == "resolved"


def test_execution_manifest_links_cci_multislice_contract_instead_of_single_slice():
    payload = _payload(top_n=4)
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    task = by_id["cci_dlpfc_s36b"]
    assert task["manifest_status"] == "planned"
    assert len(task["planned_commands"]) == 4
    assert task["candidate_count"] == 4
    command = task["planned_commands"][0]
    assert command["runner_script"] == CCI_MULTISLICE_RUNNER_SCRIPT
    assert any(
        item["name"] == "input_contract"
        and item["value"].endswith("agent_runtime_cci_multislice_input_contract.v1.json")
        for item in command["required_inputs"]
    )
    assert command["required_inputs"][0]["status"] == "resolved"
    assert "--h5ad-path" not in command["command_argv"]
    assert "--expression-csv" not in command["command_argv"]
    assert any("151508" in item for item in command["command_argv"])


def test_execution_manifest_declares_expected_artifacts_validators_and_metrics():
    payload = _payload(top_n=1)

    for task in payload["tasks"]:
        if task["manifest_status"] != "planned":
            continue
        command = task["planned_commands"][0]
        assert command["expected_artifacts"], task["leaderboard_id"]
        assert command["validators"], task["leaderboard_id"]
        assert command["metric_targets"], task["leaderboard_id"]
        assert command["output_contract"] == "agent_function_result_contract.v1.json"


def test_execution_manifest_uses_runtime_tool_id_for_command_tool_argument(tmp_path):
    task = FunctionTaskContract(
        leaderboard_id="synthetic_grn_alias",
        function="spatial_variable_genes",
        metrics=[MetricTarget(name="Kendall", direction="higher")],
        required_artifacts=[
            RequiredArtifact(
                artifact_type="prediction",
                relative_path="csv/spatial_variable_genes.csv",
                validator="svg_ranked_gene_table",
            )
        ],
        candidate_tools=[
            CandidateToolPlan(
                tool_id="sparkx_policy",
                runtime_tool_id="sparkx_runtime_adapter",
                rank=1,
                selection_reason="runtime adapter test",
            )
        ],
        fresh_execution_status="planned",
        claim_boundary="synthetic no-execution test",
    )
    readiness = TaskReadiness(
        leaderboard_id="synthetic_grn_alias",
        function="spatial_variable_genes",
        fresh_execution_status="planned",
        readiness_status="ready_for_execution_planning",
        resource_checks=[],
        validators=[],
    )

    payload = build_execution_manifest(
        AgentRuntimeDryRunPlan(tasks=[task]),
        AgentRuntimeReadinessReport(tasks=[readiness]),
        root=tmp_path,
    ).to_dict()

    command = payload["tasks"][0]["planned_commands"][0]
    tool_arg_index = command["command_argv"].index("--tool") + 1
    assert command["tool_id"] == "sparkx_policy"
    assert command["runtime_tool_id"] == "sparkx_runtime_adapter"
    assert command["command_argv"][tool_arg_index] == "sparkx_runtime_adapter"


def test_execution_manifest_preserves_sdd_runner_plan_runtime_tool_id(tmp_path):
    runner_plan = tmp_path / "sdd_runner_plan.json"
    runner_plan.write_text(
        """
{
  "schema_version": "agent_runtime_sdd_multislice_runner_plan.v1",
  "tasks": [
    {
      "leaderboard_id": "sdd_alias_runtime",
      "planned_commands": [
        {
          "command_id": "sdd_alias_runtime::01::graphst_policy",
          "leaderboard_id": "sdd_alias_runtime",
          "tool_id": "graphst_policy",
          "runtime_tool_id": "graphst_runtime_adapter",
          "rank": 1,
          "runner_script": "scripts/run_agent_function_sdd_multislice_contract.py",
          "command_argv": [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/run_agent_function_sdd_multislice_contract.py",
            "--tool",
            "graphst_runtime_adapter",
            "--input-contract",
            "docs/sdd_input.json",
            "--subjob-strategy",
            "slicewise_original_h5ad_jobs",
            "--out-dir",
            "outputs/sdd_alias_runtime/rank01_graphst_policy"
          ],
          "out_dir": "outputs/sdd_alias_runtime/rank01_graphst_policy"
        }
      ]
    }
  ]
}
""".strip(),
        encoding="utf-8",
    )
    task = FunctionTaskContract(
        leaderboard_id="sdd_alias_runtime",
        function="spatial_domain_detection",
        metrics=[MetricTarget(name="ARI", direction="higher")],
        required_artifacts=[
            RequiredArtifact(
                artifact_type="prediction",
                relative_path="csv/<tool>_domains.csv",
                validator="sdd_domain_labels",
            )
        ],
        candidate_tools=[
            CandidateToolPlan(
                tool_id="graphst_policy",
                rank=1,
                selection_reason="runtime adapter test",
            )
        ],
        fresh_execution_status="planned",
        claim_boundary="synthetic no-execution test",
    )
    readiness = TaskReadiness(
        leaderboard_id="sdd_alias_runtime",
        function="spatial_domain_detection",
        fresh_execution_status="planned",
        readiness_status="ready_for_execution_planning",
        resource_checks=[],
        validators=[],
    )

    payload = build_execution_manifest(
        AgentRuntimeDryRunPlan(tasks=[task]),
        AgentRuntimeReadinessReport(tasks=[readiness]),
        root=tmp_path,
        sdd_multislice_runner_plan_path=runner_plan,
    ).to_dict()

    command = payload["tasks"][0]["planned_commands"][0]
    tool_arg_index = command["command_argv"].index("--tool") + 1
    assert command["runner_script"] == SDD_MULTISLICE_RUNNER_SCRIPT
    assert command["tool_id"] == "graphst_policy"
    assert command["runtime_tool_id"] == "graphst_runtime_adapter"
    assert command["command_argv"][tool_arg_index] == "graphst_runtime_adapter"


def test_execution_manifest_does_not_treat_outputs_h5ad_as_fresh_input(tmp_path):
    outputs_dir = tmp_path / "outputs"
    outputs_dir.mkdir()
    historical_h5ad = outputs_dir / "historical_result.h5ad"
    historical_h5ad.write_text("not a real h5ad; only path resolution matters")

    task = FunctionTaskContract(
        leaderboard_id="synthetic_sdd",
        function="spatial_domain_detection",
        metrics=[MetricTarget(name="ARI", direction="higher")],
        required_artifacts=[
            RequiredArtifact(
                artifact_type="prediction",
                relative_path="csv/<tool>_domains.csv",
                validator="sdd_domain_labels",
            )
        ],
        candidate_tools=[
            CandidateToolPlan(tool_id="graphst", rank=1, selection_reason="test")
        ],
        fresh_execution_status="planned",
        claim_boundary="synthetic no-execution test",
    )
    readiness = TaskReadiness(
        leaderboard_id="synthetic_sdd",
        function="spatial_domain_detection",
        fresh_execution_status="planned",
        readiness_status="ready_for_execution_planning",
        resource_checks=[
            ResourceCheck(
                kind="local_evidence",
                path=historical_h5ad.as_posix(),
                status="present",
                required=False,
                detail="historical output should not become execution input",
            )
        ],
        validators=[],
    )

    payload = build_execution_manifest(
        AgentRuntimeDryRunPlan(tasks=[task]),
        AgentRuntimeReadinessReport(tasks=[readiness]),
        root=tmp_path,
    ).to_dict()

    command = payload["tasks"][0]["planned_commands"][0]
    assert historical_h5ad.as_posix() not in command["command_argv"]
    assert "<REQUIRED:synthetic_sdd:h5ad_path>" in command["command_argv"]
