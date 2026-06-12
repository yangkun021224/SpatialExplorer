import json
import subprocess
import sys
from pathlib import Path

from scripts.run_agent_function_sdd_multislice_contract import run_multislice_contract


def _input_contract(tmp_path: Path) -> Path:
    contract = {
        "schema_version": "agent_runtime_sdd_multislice_input_contract.v1",
        "tasks": [
            {
                "leaderboard_id": "sdd_demo_slices",
                "function": "spatial_domain_detection",
                "sample_groups": [
                    {
                        "sample_id": "DLPFC_sample1",
                        "slice_ids": ["151507", "151508"],
                        "original_slices": [
                            {
                                "slice_id": "151507",
                                "path": "data/demo/151507.h5ad",
                                "path_status": "present",
                            },
                            {
                                "slice_id": "151508",
                                "path": "data/demo/151508.h5ad",
                                "path_status": "present",
                            },
                        ],
                        "combined_h5ad": "data/demo/Slices_combind_data.h5ad",
                        "combined_h5ad_status": "present",
                    }
                ],
            },
            {
                "leaderboard_id": "sdd_demo_groups",
                "function": "spatial_domain_detection",
                "sample_groups": [
                    {
                        "sample_id": "DLPFC_sample1",
                        "slice_ids": ["151507", "151508"],
                        "original_slices": [],
                        "combined_h5ad": "data/demo/sample1/Slices_combind_data.h5ad",
                        "combined_h5ad_status": "present",
                    },
                    {
                        "sample_id": "DLPFC_sample2",
                        "slice_ids": ["151669", "151670"],
                        "original_slices": [],
                        "combined_h5ad": "data/demo/sample2/Slices_combind_data.h5ad",
                        "combined_h5ad_status": "present",
                    },
                ],
            },
        ],
    }
    path = tmp_path / "input_contract.json"
    path.write_text(json.dumps(contract), encoding="utf-8")
    return path


def test_sdd_multislice_runner_expands_original_slice_subjobs(monkeypatch, tmp_path):
    calls = []

    def fake_run_contract(**kwargs):
        calls.append(kwargs)
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "tool": kwargs["tool"],
            "h5ad_path": kwargs["h5ad_path"].as_posix(),
            "result_domains_csv": "csv/domains.csv",
            "metrics": {"n_domains": 3},
        }
        domains = out_dir / "csv" / "domains.csv"
        domains.parent.mkdir(parents=True, exist_ok=True)
        domains.write_text("spot_id,domain\ns1,A\ns2,B\n", encoding="utf-8")
        path = out_dir / "agent_function_result_contract.v1.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    monkeypatch.setattr(
        "scripts.run_agent_function_sdd_multislice_contract.run_single_sdd_contract",
        fake_run_contract,
    )

    contract_path = run_multislice_contract(
        tool="graphst",
        leaderboard_id="sdd_demo_slices",
        input_contract_path=_input_contract(tmp_path),
        subjob_strategy="slicewise_original_h5ad_jobs",
        out_dir=tmp_path / "out",
        seed=13,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["evidence_type"] == "agent_sdd_multislice_adapter"
    assert payload["subjob_strategy"] == "slicewise_original_h5ad_jobs"
    assert payload["subjob_count"] == 2
    assert [call["h5ad_path"].as_posix() for call in calls] == [
        "data/demo/151507.h5ad",
        "data/demo/151508.h5ad",
    ]
    assert all(call["tool"] == "graphst" for call in calls)
    aggregate = tmp_path / "out" / "csv" / "graphst_domains.csv"
    assert aggregate.exists()
    rows = aggregate.read_text(encoding="utf-8").splitlines()
    assert rows[0] == "subjob_id,sample_id,slice_id,spot_id,raw_spot_id,domain"
    assert "DLPFC_sample1::151507,DLPFC_sample1,151507,DLPFC_sample1::151507::s1,s1,A" in rows
    assert "DLPFC_sample1::151508,DLPFC_sample1,151508,DLPFC_sample1::151508::s1,s1,A" in rows


def test_sdd_multislice_runner_expands_sample_group_combined_subjobs(monkeypatch, tmp_path):
    calls = []

    def fake_run_contract(**kwargs):
        calls.append(kwargs)
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        domains = out_dir / "csv" / "domains.csv"
        domains.parent.mkdir(parents=True, exist_ok=True)
        if kwargs["h5ad_path"].name == "Slices_combind_data.h5ad":
            domains.write_text(
                "spot_id,slice_id,domain\ns1,151507,A\ns1,151508,B\n",
                encoding="utf-8",
            )
        path = out_dir / "agent_function_result_contract.v1.json"
        path.write_text(
            json.dumps(
                {
                    "schema_version": "agent_function_result_contract.v1",
                    "status": "passed",
                    "tool": kwargs["tool"],
                    "h5ad_path": kwargs["h5ad_path"].as_posix(),
                    "result_domains_csv": "csv/domains.csv",
                }
            ),
            encoding="utf-8",
        )
        return path

    monkeypatch.setattr(
        "scripts.run_agent_function_sdd_multislice_contract.run_single_sdd_contract",
        fake_run_contract,
    )

    contract_path = run_multislice_contract(
        tool="banksy",
        leaderboard_id="sdd_demo_groups",
        input_contract_path=_input_contract(tmp_path),
        subjob_strategy="sample_group_combined_h5ad_jobs",
        out_dir=tmp_path / "out",
        seed=17,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["status"] == "passed"
    assert payload["subjob_count"] == 2
    assert payload["subjobs"][0]["sample_id"] == "DLPFC_sample1"
    assert [call["h5ad_path"].as_posix() for call in calls] == [
        "data/demo/sample1/Slices_combind_data.h5ad",
        "data/demo/sample2/Slices_combind_data.h5ad",
    ]
    aggregate = tmp_path / "out" / "csv" / "banksy_domains.csv"
    rows = aggregate.read_text(encoding="utf-8").splitlines()
    assert rows[0] == "subjob_id,sample_id,slice_id,spot_id,raw_spot_id,domain"
    assert "DLPFC_sample1,DLPFC_sample1,151507,DLPFC_sample1::151507::s1,s1,A" in rows
    assert "DLPFC_sample1,DLPFC_sample1,151508,DLPFC_sample1::151508::s1,s1,B" in rows


def test_sdd_multislice_runner_fails_if_any_subjob_fails(monkeypatch, tmp_path):
    def fake_run_contract(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        status = "failed" if kwargs["h5ad_path"].name == "151508.h5ad" else "passed"
        path = out_dir / "agent_function_result_contract.v1.json"
        path.write_text(
            json.dumps(
                {
                    "schema_version": "agent_function_result_contract.v1",
                    "status": status,
                    "tool": kwargs["tool"],
                    "h5ad_path": kwargs["h5ad_path"].as_posix(),
                }
            ),
            encoding="utf-8",
        )
        return path

    monkeypatch.setattr(
        "scripts.run_agent_function_sdd_multislice_contract.run_single_sdd_contract",
        fake_run_contract,
    )

    contract_path = run_multislice_contract(
        tool="graphst",
        leaderboard_id="sdd_demo_slices",
        input_contract_path=_input_contract(tmp_path),
        subjob_strategy="slicewise_original_h5ad_jobs",
        out_dir=tmp_path / "out",
        seed=13,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["status"] == "failed"
    assert payload["subjob_status_counts"] == {"failed": 1, "passed": 1}


def test_sdd_multislice_runner_reuses_completed_subjobs(monkeypatch, tmp_path):
    out_dir = tmp_path / "out"
    completed_dir = out_dir / "subjobs" / "001_DLPFC_sample1__151507"
    completed_dir.mkdir(parents=True)
    domains = completed_dir / "csv" / "domains.csv"
    domains.parent.mkdir(parents=True)
    domains.write_text("spot_id,domain\ns1,A\n", encoding="utf-8")
    (completed_dir / "agent_function_result_contract.v1.json").write_text(
        json.dumps(
            {
                "schema_version": "agent_function_result_contract.v1",
                "status": "passed",
                "tool": "graphst",
                "h5ad_path": "data/demo/151507.h5ad",
                "result_domains_csv": "csv/domains.csv",
                "metrics": {"n_domains": 1},
            }
        ),
        encoding="utf-8",
    )
    calls = []

    def fake_run_contract(**kwargs):
        calls.append(kwargs["h5ad_path"].as_posix())
        out = kwargs["out_dir"]
        out.mkdir(parents=True, exist_ok=True)
        domains_csv = out / "csv" / "domains.csv"
        domains_csv.parent.mkdir(parents=True, exist_ok=True)
        domains_csv.write_text("spot_id,domain\ns2,B\n", encoding="utf-8")
        path = out / "agent_function_result_contract.v1.json"
        path.write_text(
            json.dumps(
                {
                    "schema_version": "agent_function_result_contract.v1",
                    "status": "passed",
                    "tool": kwargs["tool"],
                    "h5ad_path": kwargs["h5ad_path"].as_posix(),
                    "result_domains_csv": "csv/domains.csv",
                    "metrics": {"n_domains": 1},
                }
            ),
            encoding="utf-8",
        )
        return path

    monkeypatch.setattr(
        "scripts.run_agent_function_sdd_multislice_contract.run_single_sdd_contract",
        fake_run_contract,
    )

    contract_path = run_multislice_contract(
        tool="graphst",
        leaderboard_id="sdd_demo_slices",
        input_contract_path=_input_contract(tmp_path),
        subjob_strategy="slicewise_original_h5ad_jobs",
        out_dir=out_dir,
        seed=13,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["status"] == "passed"
    assert calls == ["data/demo/151508.h5ad"]
    assert payload["subjobs"][0]["reused_existing_result"] is True
    assert payload["subjobs"][1]["reused_existing_result"] is False


def test_sdd_multislice_runner_script_help_imports_when_executed_directly():
    result = subprocess.run(
        [
            sys.executable,
            "scripts/run_agent_function_sdd_multislice_contract.py",
            "--help",
        ],
        cwd=Path.cwd(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "--subjob-strategy" in result.stdout
