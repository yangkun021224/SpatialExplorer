import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

from scripts.run_agent_function_cci_multislice_contract import run_multislice_contract


def _input_contract(tmp_path: Path) -> Path:
    payload = {
        "schema_version": "agent_runtime_cci_multislice_input_contract.v1",
        "tasks": [
            {
                "leaderboard_id": "cci_demo_s36b",
                "function": "cell_communication",
                "recommended_runner_mode": "slicewise_prepared_h5ad_jobs",
                "slices": [
                    {
                        "slice_id": "151507",
                        "csv_path": "data/demo/DLPFC_151507_exprsn_df.csv",
                        "h5ad_path": "data/demo/DLPFC_151507_exprsn_df.h5ad",
                    },
                    {
                        "slice_id": "151508",
                        "csv_path": "data/demo/DLPFC_151508_exprsn_df.csv",
                        "h5ad_path": "data/demo/DLPFC_151508_exprsn_df.h5ad",
                    },
                ],
            }
        ],
    }
    path = tmp_path / "cci_input_contract.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_cci_multislice_runner_expands_slice_subjobs_and_aggregates_outputs(monkeypatch, tmp_path):
    calls = []

    def fake_run_contract(**kwargs):
        calls.append(kwargs)
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        result_csv = out_dir / "csv" / "cell_communication.csv"
        result_csv.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(
            {
                "source": ["A"],
                "target": ["B"],
                "interaction": ["TGFB signaling"],
                "score": [0.8],
            }
        ).to_csv(result_csv, index=False)
        payload = {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_communication",
            "tool": kwargs["tool"],
            "canonical_result_csv": "csv/cell_communication.csv",
            "metrics": {"n_candidate_interactions": 1},
        }
        contract_path = out_dir / "agent_function_result_contract.v1.json"
        contract_path.write_text(json.dumps(payload), encoding="utf-8")
        return contract_path

    monkeypatch.setattr(
        "scripts.run_agent_function_cci_multislice_contract.run_single_cci_contract",
        fake_run_contract,
    )

    contract_path = run_multislice_contract(
        tool="spacci",
        leaderboard_id="cci_demo_s36b",
        input_contract_path=_input_contract(tmp_path),
        subjob_strategy="slicewise_prepared_h5ad_jobs",
        slice_ids=["151507", "151508"],
        out_dir=tmp_path / "out",
        seed=13,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["evidence_type"] == "agent_cci_multislice_adapter"
    assert payload["subjob_count"] == 2
    assert [call["h5ad_path"].as_posix() for call in calls] == [
        "data/demo/DLPFC_151507_exprsn_df.h5ad",
        "data/demo/DLPFC_151508_exprsn_df.h5ad",
    ]
    assert [call["expression_csv"].as_posix() for call in calls] == [
        "data/demo/DLPFC_151507_exprsn_df.csv",
        "data/demo/DLPFC_151508_exprsn_df.csv",
    ]
    aggregate = tmp_path / "out" / "csv" / "cell_communication.csv"
    rows = aggregate.read_text(encoding="utf-8").splitlines()
    assert rows[0] == "subjob_id,slice_id,source,target,interaction,score"
    assert "cci_demo_s36b::151507,151507,A,B,TGFB signaling,0.8" in rows
    assert "cci_demo_s36b::151508,151508,A,B,TGFB signaling,0.8" in rows


def test_cci_multislice_runner_fails_if_any_subjob_fails(monkeypatch, tmp_path):
    def fake_run_contract(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        status = "failed" if kwargs["h5ad_path"].name.startswith("DLPFC_151508") else "passed"
        contract_path = out_dir / "agent_function_result_contract.v1.json"
        contract_path.write_text(
            json.dumps(
                {
                    "schema_version": "agent_function_result_contract.v1",
                    "status": status,
                    "function": "cell_communication",
                    "tool": kwargs["tool"],
                }
            ),
            encoding="utf-8",
        )
        return contract_path

    monkeypatch.setattr(
        "scripts.run_agent_function_cci_multislice_contract.run_single_cci_contract",
        fake_run_contract,
    )

    contract_path = run_multislice_contract(
        tool="spacci",
        leaderboard_id="cci_demo_s36b",
        input_contract_path=_input_contract(tmp_path),
        subjob_strategy="slicewise_prepared_h5ad_jobs",
        slice_ids=["151507", "151508"],
        out_dir=tmp_path / "out",
        seed=13,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["status"] == "failed"
    assert payload["subjob_status_counts"] == {"failed": 1, "passed": 1}


def test_cci_multislice_runner_script_help_imports_when_executed_directly():
    result = subprocess.run(
        [
            sys.executable,
            "scripts/run_agent_function_cci_multislice_contract.py",
            "--help",
        ],
        cwd=Path.cwd(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "--subjob-strategy" in result.stdout
