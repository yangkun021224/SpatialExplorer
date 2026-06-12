from __future__ import annotations

import json

import anndata as ad
import numpy as np
import pandas as pd

from scripts.run_agent_function_sdd_contract import (
    _contract_from_bass_result,
    _contract_from_sdd_result,
    _prepare_subset_for_runner,
    _resource_blocker_payload,
    run_contract,
)


def test_run_agent_function_sdd_contract_writes_bass_contract(monkeypatch, tmp_path):
    source_h5ad = tmp_path / "source.h5ad"
    adata = ad.AnnData(
        X=np.ones((6, 4)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(4)]),
        obsm={"spatial": np.column_stack([np.arange(6, dtype=float), np.zeros(6)])},
    )
    adata.write_h5ad(source_h5ad)

    captured = {}

    def fake_dispatch(*, tool, dataset, source_h5ad, seed, out_dir, no_h5ad):
        captured.update(
            {
                "tool": tool,
                "dataset": dataset,
                "source_h5ad": source_h5ad,
                "seed": seed,
                "no_h5ad": no_h5ad,
            }
        )
        out_dir.mkdir(parents=True, exist_ok=True)
        labels = ad.read_h5ad(source_h5ad)
        labels.obs["bass_domains"] = pd.Categorical(["1", "1", "2", "2", "3", "3"])
        labels_path = out_dir / "labels.h5ad"
        labels.write_h5ad(labels_path)
        (out_dir / "result.json").write_text(
            json.dumps(
                {
                    "dataset": dataset,
                    "tool": "bass",
                    "ari": 0.12,
                    "nmi": 0.34,
                    "pas": 0.05,
                    "pas_k": 10,
                    "n_clusters_actual": 3,
                    "n_obs": 6,
                    "n_vars": 4,
                    "ground_truth_col": "label",
                    "labels_h5ad": str(labels_path),
                    "elapsed_sec": 1.5,
                    "error": None,
                }
            ),
            encoding="utf-8",
        )
        return 0

    monkeypatch.setattr(
        "scripts.run_agent_function_sdd_contract._dispatch_sdd_baseline",
        fake_dispatch,
    )

    contract_path = run_contract(
        tool="bass",
        h5ad_path=source_h5ad,
        out_dir=tmp_path / "out",
        dataset_name="bass_unit_test",
        seed=17,
        max_obs=6,
        max_vars=4,
        bass_burnin=3,
        bass_nsample=5,
        bass_n_pcs=2,
        bass_min_cells=1,
        bass_c_celltypes=4,
        bass_timeout_sec=30,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["function"] == "spatial_domain_detection"
    assert payload["tool"] == "bass"
    assert payload["metrics"]["domain_column"] == "bass_domains"
    assert payload["metrics"]["n_domains"] == 3
    assert payload["metrics"]["ari"] == 0.12
    assert payload["metrics"]["nmi"] == 0.34
    assert payload["metrics"]["pas"] == 0.05
    assert payload["bass_runtime"] == {
        "SE_BASS_BURNIN": "3",
        "SE_BASS_NSAMPLE": "5",
        "SE_BASS_N_PCS": "2",
        "SE_BASS_MIN_CELLS": "1",
        "SE_BASS_C_CELLTYPES": "4",
        "SE_BASS_TIMEOUT_SEC": "30",
    }
    assert captured["tool"] == "bass"
    assert captured["dataset"] == "bass_unit_test"
    assert captured["no_h5ad"] is False


def test_run_agent_function_sdd_contract_fails_without_bass_domains(monkeypatch, tmp_path):
    source_h5ad = tmp_path / "source.h5ad"
    adata = ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(4)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(3)]),
        obsm={"spatial": np.column_stack([np.arange(4, dtype=float), np.zeros(4)])},
    )
    adata.write_h5ad(source_h5ad)

    def fake_dispatch(*, tool, dataset, source_h5ad, seed, out_dir, no_h5ad):
        out_dir.mkdir(parents=True, exist_ok=True)
        labels_path = out_dir / "labels.h5ad"
        ad.read_h5ad(source_h5ad).write_h5ad(labels_path)
        (out_dir / "result.json").write_text(
            json.dumps(
                {
                    "dataset": dataset,
                    "tool": "bass",
                    "labels_h5ad": str(labels_path),
                    "error": None,
                }
            ),
            encoding="utf-8",
        )
        return 0

    monkeypatch.setattr(
        "scripts.run_agent_function_sdd_contract._dispatch_sdd_baseline",
        fake_dispatch,
    )

    contract_path = run_contract(
        tool="bass",
        h5ad_path=source_h5ad,
        out_dir=tmp_path / "out",
        dataset_name="bass_missing_column",
        seed=17,
        max_obs=4,
        max_vars=3,
        bass_burnin=3,
        bass_nsample=5,
        bass_n_pcs=2,
        bass_min_cells=1,
        bass_c_celltypes=4,
        bass_timeout_sec=30,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["status"] == "failed"
    assert "bass_domains" in payload["error"]


def test_bass_result_parser_accepts_cwd_relative_labels_path(monkeypatch, tmp_path):
    labels_path = tmp_path / "outputs" / "bass" / "labels.h5ad"
    labels_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame({"bass_domains": pd.Categorical(["1", "1", "2", "2"])}, index=[f"s{i}" for i in range(4)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(3)]),
    )
    adata.write_h5ad(labels_path)
    result_path = labels_path.parent / "result.json"
    result_path.write_text(
        json.dumps(
            {
                "tool": "bass",
                "labels_h5ad": "outputs/bass/labels.h5ad",
                "error": None,
                "ari": 0.1,
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.chdir(tmp_path)
    result, error = _contract_from_bass_result(
        result_path=result_path,
        out_dir=tmp_path / "outputs" / "contract",
    )

    assert error is None
    assert result["domain_column"] == "bass_domains"
    assert result["n_domains"] == 2


def test_sdd_result_parser_accepts_generic_domain_column(tmp_path):
    labels_path = tmp_path / "runner" / "labels.h5ad"
    labels_path.parent.mkdir(parents=True, exist_ok=True)
    labels = ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame({"novae_domains": pd.Categorical(["1", "1", "2", "2"])}, index=[f"s{i}" for i in range(4)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(3)]),
    )
    labels.write_h5ad(labels_path)
    result_path = labels_path.parent / "result.json"
    result_path.write_text(
        json.dumps({"tool": "novae", "labels_h5ad": str(labels_path), "error": None}),
        encoding="utf-8",
    )

    result, error = _contract_from_sdd_result(
        tool="novae",
        result_path=result_path,
        out_dir=tmp_path / "contract",
    )

    assert error is None
    assert result["domain_column"] == "novae_domains"
    assert result["n_domains"] == 2


def test_sdd_result_parser_rejects_nicheformer_fallback_method(tmp_path):
    labels_path = tmp_path / "runner" / "labels.h5ad"
    labels_path.parent.mkdir(parents=True, exist_ok=True)
    labels = ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame(
            {"nicheformer_domains": pd.Categorical(["1", "1", "2", "2"])},
            index=[f"s{i}" for i in range(4)],
        ),
        var=pd.DataFrame(index=[f"G{i}" for i in range(3)]),
    )
    labels.write_h5ad(labels_path)
    result_path = labels_path.parent / "result.json"
    result_path.write_text(
        json.dumps(
            {
                "tool": "nicheformer",
                "method": "Nicheformer-fallback(PCA+KMeans,k=7)",
                "labels_h5ad": str(labels_path),
                "error": None,
            }
        ),
        encoding="utf-8",
    )

    result, error = _contract_from_sdd_result(
        tool="nicheformer",
        result_path=result_path,
        out_dir=tmp_path / "contract",
    )

    assert result["method"] == "Nicheformer-fallback(PCA+KMeans,k=7)"
    assert error is not None
    assert "fallback/proxy" in error
    assert "not counted" in error


def test_nicheformer_resource_blocker_records_checkpoint_probe(monkeypatch, tmp_path):
    override = tmp_path / "missing_nicheformer.ckpt"
    monkeypatch.setenv("SE_NICHEFORMER_CHECKPOINT", override.as_posix())

    payload = _resource_blocker_payload(
        "nicheformer",
        "FileNotFoundError: missing Nicheformer checkpoint. Set SE_NICHEFORMER_CHECKPOINT.",
    )

    assert payload["blocked_by_resources"] is True
    assert payload["blocker_category"] == "tool_runtime_checkpoint_missing"
    assert payload["resource_probe"]["SE_NICHEFORMER_CHECKPOINT"] == override.as_posix()
    assert payload["resource_probe"]["checked_checkpoint_paths"][0] == override.as_posix()
    assert payload["resource_probe"]["existing_checkpoint_paths"] == []
    assert payload["resource_probe"]["model_mean_h5ad_path"].endswith("model_means/model.h5ad")
    assert payload["required_resources"][0]["target_path"].endswith(
        "nicheformer-main/data/pretrained_models/nicheformer.ckpt"
    )


def test_prepare_subset_for_runner_removes_legacy_incompatible_log1p_metadata():
    adata = ad.AnnData(
        X=np.ones((3, 2)),
        obs=pd.DataFrame(index=["s1", "s2", "s3"]),
        var=pd.DataFrame(index=["G1", "G2"]),
    )
    adata.uns["log1p"] = {"base": None}

    prepared = _prepare_subset_for_runner(adata)

    assert "log1p" not in prepared.uns
    assert "log1p" in adata.uns


def test_run_agent_function_sdd_contract_writes_generic_contract(monkeypatch, tmp_path):
    source_h5ad = tmp_path / "source.h5ad"
    adata = ad.AnnData(
        X=np.ones((5, 4)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(5)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(4)]),
        obsm={"spatial": np.column_stack([np.arange(5, dtype=float), np.zeros(5)])},
    )
    adata.write_h5ad(source_h5ad)

    captured = {}

    def fake_dispatch(*, tool, dataset, source_h5ad, seed, out_dir, no_h5ad):
        captured.update({"tool": tool, "dataset": dataset, "source_h5ad": source_h5ad, "seed": seed, "no_h5ad": no_h5ad})
        out_dir.mkdir(parents=True, exist_ok=True)
        labels = ad.read_h5ad(source_h5ad)
        labels.obs["novae_domains"] = pd.Categorical(["1", "1", "2", "2", "3"])
        labels_path = out_dir / "labels.h5ad"
        labels.write_h5ad(labels_path)
        (out_dir / "result.json").write_text(
            json.dumps(
                {
                    "dataset": dataset,
                    "tool": "novae",
                    "ari": 0.22,
                    "nmi": 0.44,
                    "pas": 0.11,
                    "n_clusters_actual": 3,
                    "n_obs": 5,
                    "n_vars": 4,
                    "labels_h5ad": str(labels_path),
                    "elapsed_sec": 2.5,
                    "error": None,
                }
            ),
            encoding="utf-8",
        )
        return 0

    monkeypatch.setattr(
        "scripts.run_agent_function_sdd_contract._dispatch_sdd_baseline",
        fake_dispatch,
    )

    contract_path = run_contract(
        tool="novae",
        h5ad_path=source_h5ad,
        out_dir=tmp_path / "out",
        dataset_name="novae_unit_test",
        seed=19,
        max_obs=5,
        max_vars=4,
        bass_burnin=3,
        bass_nsample=5,
        bass_n_pcs=2,
        bass_min_cells=1,
        bass_c_celltypes=4,
        bass_timeout_sec=30,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["function"] == "spatial_domain_detection"
    assert payload["tool"] == "novae"
    assert payload["metrics"]["domain_column"] == "novae_domains"
    assert payload["metrics"]["n_domains"] == 3
    assert payload["metrics"]["ari"] == 0.22
    assert "bass_runtime" not in payload
    assert captured["tool"] == "novae"
    assert captured["dataset"] == "novae_unit_test"
    assert captured["no_h5ad"] is False
