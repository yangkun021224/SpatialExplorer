from __future__ import annotations

import json
import subprocess
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

from scripts.build_stagate_sdd_metric_evidence import (
    build_stagate_sdd_metric_evidence,
    write_stagate_sdd_metric_evidence,
)


def _write_h5ad(path: Path) -> Path:
    labels = ["1"] + ["2"] * 10 + ["1"]
    adata = ad.AnnData(
        X=np.ones((12, 4)),
        obs=pd.DataFrame(
            {
                "region": pd.Categorical(labels),
                "stagate_domains": pd.Categorical(labels),
            },
            index=[f"spot{i}" for i in range(12)],
        ),
        var=pd.DataFrame(index=[f"G{i}" for i in range(4)]),
        obsm={"spatial": np.column_stack([np.arange(12, dtype=float), np.zeros(12)])},
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    adata.write_h5ad(path)
    return path


def test_build_stagate_sdd_metric_evidence_from_retained_h5ad(tmp_path):
    h5ad_path = _write_h5ad(tmp_path / "adata_cache.h5ad")

    payload = build_stagate_sdd_metric_evidence(
        h5ad_path=h5ad_path,
        domain_column="stagate_domains",
        truth_column="region",
        agent_evidence=tmp_path / "agent_run",
    )

    assert payload["schema_version"] == "stagate_sdd_metric_evidence.v1"
    assert payload["function"] == "spatial_domain_detection"
    assert payload["tool"] == "stagate"
    assert payload["source_tool"] == "stagate_domains"
    assert payload["benchmark_claim_ready"] is False
    assert payload["not_full_sdd_leaderboard"] is True
    assert payload["metrics"]["domain_column"] == "stagate_domains"
    assert payload["metrics"]["truth_column"] == "region"
    assert payload["metrics"]["ari"] == 1.0
    assert payload["metrics"]["nmi"] == 1.0
    assert payload["metrics"]["pas"] == round(2 / 12, 6)
    assert payload["metrics"]["metrics_claim"] == "bounded_retained_stagate_route_metric_evidence"


def test_write_stagate_sdd_metric_evidence_outputs_json_and_md(tmp_path):
    payload = {
        "schema_version": "stagate_sdd_metric_evidence.v1",
        "function": "spatial_domain_detection",
        "tool": "stagate",
        "source_tool": "stagate_domains",
        "evidence_level": "bounded_retained_agent_output_metric_table",
        "benchmark_claim_ready": False,
        "paper_aligned": False,
        "h5ad_path": "outputs/run/data/adata_cache.h5ad",
        "agent_evidence": "outputs/run",
        "claim_boundary": "bounded retained output only",
        "metrics": {
            "domain_column": "stagate_domains",
            "truth_column": "region",
            "n_obs": 12,
            "n_vars": 4,
            "n_domains": 2,
            "n_truth_classes": 2,
            "ari": 1.0,
            "nmi": 1.0,
            "pas": 0.166667,
            "pas_k": 10,
            "pas_n_evaluated": 12,
        },
        "warnings": ["do not infer BASS evidence"],
    }

    json_path, md_path = write_stagate_sdd_metric_evidence(
        payload,
        out_json=tmp_path / "stagate_evidence.json",
        out_md=tmp_path / "stagate_evidence.md",
    )

    assert json.loads(json_path.read_text(encoding="utf-8"))["tool"] == "stagate"
    markdown = md_path.read_text(encoding="utf-8")
    assert "STAGATE SDD Metric Evidence" in markdown
    assert "benchmark claim-ready: `false`" in markdown
    assert "do not infer BASS evidence" in markdown


def test_build_stagate_sdd_metric_evidence_cli(tmp_path):
    h5ad_path = _write_h5ad(tmp_path / "adata_cache.h5ad")
    out_json = tmp_path / "stagate_sdd_metric_evidence.v1.json"
    out_md = tmp_path / "stagate_sdd_metric_evidence.md"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_stagate_sdd_metric_evidence.py",
            "--h5ad-path",
            h5ad_path.as_posix(),
            "--out-json",
            out_json.as_posix(),
            "--out-md",
            out_md.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "benchmark_claim_ready=False" in completed.stdout
    assert json.loads(out_json.read_text(encoding="utf-8"))["metrics"]["ari"] == 1.0
    assert out_md.exists()
