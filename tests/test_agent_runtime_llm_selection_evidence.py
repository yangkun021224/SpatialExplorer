from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.llm_selection_evidence import (
    LLM_SELECTION_EVIDENCE_SCHEMA_VERSION,
    build_llm_selection_evidence,
    build_llm_selection_prompt,
    build_llm_selection_record,
    build_llm_selection_tasks,
)


SCRIPT = Path("scripts/build_agent_runtime_llm_selection_evidence.py")


def _execution_manifest() -> dict:
    return {
        "schema_version": "agent_runtime_execution_manifest.v1",
        "tasks": [
            {
                "leaderboard_id": "svg_visium_toy",
                "function": "spatial_variable_genes",
                "manifest_status": "planned",
                "planned_commands": [
                    {
                        "tool_id": "sparkx",
                        "rank": 1,
                        "required_inputs": [
                            {
                                "name": "h5ad_path",
                                "argument": "--h5ad-path",
                                "value": "data/derived/svg_toy/sparkx_moran/visium_mouse_brain.h5ad",
                                "status": "resolved",
                                "required": True,
                                "source": "manifest_local_data",
                            }
                        ],
                        "metric_targets": [
                            {
                                "name": "Kendall",
                                "direction": "higher",
                                "paper_best_method": "PaperA",
                                "paper_best_value": 0.9,
                            }
                        ],
                        "expected_artifacts": [
                            {
                                "validator": "svg_ranked_gene_table",
                                "artifact_type": "prediction",
                            }
                        ],
                    },
                    {
                        "tool_id": "moran_i",
                        "rank": 2,
                        "metric_targets": [],
                        "expected_artifacts": [],
                    },
                ],
            }
        ],
    }


def _execution_manifest_with_duplicate_paper_targets() -> dict:
    manifest = _execution_manifest()
    command = manifest["tasks"][0]["planned_commands"][0]
    command["metric_targets"] = [
        {
            "target_id": "svg_target_1",
            "name": "Kendall",
            "direction": "higher",
            "paper_best_method": "PaperWinnerA",
            "paper_best_value": 0.9,
        },
        {
            "target_id": "svg_target_2",
            "name": "Kendall",
            "direction": "higher",
            "paper_best_method": "PaperWinnerB",
            "paper_best_value": 0.95,
        },
        {
            "target_id": "svg_target_3",
            "name": "auPRC",
            "direction": "higher",
            "paper_best_method": "PaperWinnerC",
            "paper_best_value": 0.99,
        },
    ]
    return manifest


def test_llm_selection_tasks_are_built_from_execution_manifest():
    tasks = build_llm_selection_tasks(_execution_manifest())

    assert len(tasks) == 1
    task = tasks[0]
    assert task["leaderboard_id"] == "svg_visium_toy"
    assert task["function"] == "spatial_variable_genes"
    assert [candidate["tool_id"] for candidate in task["candidate_tools"]] == [
        "moran_i",
        "sparkx",
    ]
    assert "rank" not in task["candidate_tools"][0]
    assert task["candidate_tools"][0]["candidate_order"] == "neutral_tool_id_order"
    assert task["candidate_tools"][0]["capability_summary"]["category"] == "svg_detection"
    assert task["candidate_tools"][0]["capability_summary"]["requires_reference_scrna"] is False
    assert task["metric_targets"][0]["name"] == "Kendall"
    assert "target_id" not in task["metric_targets"][0]
    assert "paper_best_method" not in task["metric_targets"][0]
    assert "paper_best_value" not in task["metric_targets"][0]
    assert task["dataset_context"]["input_families"] == ["h5ad_path"]
    assert task["dataset_context"]["platform_hints"] == ["visium"]
    assert task["dataset_context"]["required_inputs"][0]["path_hint"] == ""
    assert task["dataset_context"]["required_inputs"][0]["source"] == "manifest_local_data_redacted"
    assert task["dataset_context"]["resolved_required_input_count"] == 1


def test_llm_selection_metric_targets_are_deduped_by_emitted_fields_only():
    tasks = build_llm_selection_tasks(_execution_manifest_with_duplicate_paper_targets())

    assert tasks[0]["metric_targets"] == [
        {"name": "Kendall", "direction": "higher"},
        {"name": "auPRC", "direction": "higher"},
    ]


def test_llm_selection_prompt_excludes_manifest_local_data_path_hints():
    manifest = _execution_manifest()
    required_input = manifest["tasks"][0]["planned_commands"][0]["required_inputs"][0]
    required_input["source"] = "manifest_local_data"
    required_input["value"] = (
        "outputs/prior_metric_best_nnsvg/sparkx_moran/"
        "metric_best_nnsvg_should_not_leak.h5ad"
    )

    task = build_llm_selection_tasks(manifest)[0]
    prompt = build_llm_selection_prompt(task)

    assert task["dataset_context"]["required_inputs"][0]["path_hint"] == ""
    assert task["dataset_context"]["required_inputs"][0]["source"] == "manifest_local_data_redacted"
    assert "metric_best_nnsvg_should_not_leak" not in prompt
    assert "sparkx_moran" not in prompt
    assert "outputs/prior_metric_best_nnsvg" not in prompt


def test_llm_selection_prompt_has_no_execution_or_secret_material():
    prompt = build_llm_selection_prompt(build_llm_selection_tasks(_execution_manifest())[0])

    assert "Do not use ground-truth outcome metrics" in prompt
    assert "Do not use paper leaderboard winners" in prompt
    assert "candidate list is deliberately neutral" in prompt
    assert "Return every candidate exactly once" in prompt
    assert "API" not in prompt.upper()
    assert "sk-" not in prompt
    assert "sparkx" in prompt
    assert "dataset_context" in prompt
    assert "visium" in prompt
    assert '"rank"' not in prompt
    assert "static_rank" not in prompt
    assert "selector_score" not in prompt
    assert "sparkx_moran" not in prompt
    assert "svg_paper_table" not in prompt
    assert "PaperA" not in prompt
    assert "0.9" not in prompt


def test_llm_selection_record_redacts_raw_response_and_preserves_selection():
    task = build_llm_selection_tasks(_execution_manifest())[0]
    record = build_llm_selection_record(
        task,
        model="claude-sonnet-4-6",
        provider_slot=1,
        response={
            "selected_tools": ["moran_i", "sparkx"],
            "rationale": "Moran I matches small Visium SVG ranking.",
            "risks": ["may miss nonlinear patterns"],
        },
        prompt="prompt text",
    )

    assert record["schema_version"] == LLM_SELECTION_EVIDENCE_SCHEMA_VERSION
    assert record["leaderboard_id"] == "svg_visium_toy"
    assert record["llm_selected_tools"] == ["moran_i", "sparkx"]
    assert record["dataset_context"]["platform_hints"] == ["visium"]
    assert record["secrets_redacted"] is True
    assert record["provider_slot"] == 1
    assert "raw_response" not in record
    assert len(record["prompt_sha256"]) == 64
    assert record["executes_tools"] is False
    assert record["would_execute"] is False


def test_build_llm_selection_evidence_applies_model_override_to_call(monkeypatch):
    captured = {}

    def fake_llm_call_json(messages, max_tokens, temperature, model=None, provider_start=None):
        import os

        captured["env_model"] = os.environ.get("ANTHROPIC_MODEL")
        captured["model"] = model
        captured["provider_start"] = provider_start
        return {
            "selected_tools": ["moran_i", "sparkx"],
            "rationale": ["model override test"],
        }

    monkeypatch.setenv("ANTHROPIC_MODEL", "stale-model")
    monkeypatch.setattr(
        "spatial_explorer.agent_runtime.llm_selection_evidence.llm_call_json",
        fake_llm_call_json,
    )

    payload = build_llm_selection_evidence(
        execution_manifest=_execution_manifest(),
        model="openai/claude-sonnet-4-6",
        dry_run=False,
        max_workers=1,
    )

    assert captured["env_model"] == "stale-model"
    assert captured["model"] == "openai/claude-sonnet-4-6"
    assert captured["provider_start"] == 0
    assert payload["model"] == "openai/claude-sonnet-4-6"
    assert payload["status_counts"] == {"called": 1}
    assert payload["tasks"][0]["llm_selected_tools"] == ["moran_i", "sparkx"]


def test_build_llm_selection_evidence_passes_provider_slot_without_env_mutation(monkeypatch):
    manifest = _execution_manifest()
    second = json.loads(json.dumps(manifest["tasks"][0]))
    second["leaderboard_id"] = "svg_visium_toy_2"
    manifest["tasks"].append(second)
    captured = []

    def fake_llm_call_json(messages, max_tokens, temperature, model=None, provider_start=None):
        import os

        captured.append(
            {
                "env_model": os.environ.get("ANTHROPIC_MODEL"),
                "env_start": os.environ.get("SE_API_PROVIDER_START"),
                "model": model,
                "provider_start": provider_start,
            }
        )
        return {"selected_tools": ["moran_i", "sparkx"]}

    monkeypatch.setenv("ANTHROPIC_MODEL", "outer-model")
    monkeypatch.setenv("SE_API_PROVIDER_START", "9")
    monkeypatch.setattr(
        "spatial_explorer.agent_runtime.llm_selection_evidence.llm_call_json",
        fake_llm_call_json,
    )

    payload = build_llm_selection_evidence(
        execution_manifest=manifest,
        model="claude-sonnet-4-6",
        dry_run=False,
        max_workers=1,
    )

    assert payload["status_counts"] == {"called": 2}
    assert [item["provider_start"] for item in captured] == [0, 1]
    assert {item["model"] for item in captured} == {"claude-sonnet-4-6"}
    assert {item["env_model"] for item in captured} == {"outer-model"}
    assert {item["env_start"] for item in captured} == {"9"}


def test_build_agent_runtime_llm_selection_evidence_script_dry_run(tmp_path):
    execution_path = tmp_path / "execution.json"
    execution_path.write_text(json.dumps(_execution_manifest()), encoding="utf-8")
    out = tmp_path / "llm_selection.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--execution-manifest",
            str(execution_path),
            "--out",
            str(out),
            "--dry-run",
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["schema_version"] == LLM_SELECTION_EVIDENCE_SCHEMA_VERSION
    assert payload["dry_run"] is True
    assert payload["task_count"] == 1
    assert payload["tasks"][0]["llm_status"] == "dry_run_not_called"
    assert "llm selection evidence" in result.stdout.lower()
