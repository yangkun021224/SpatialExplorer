from __future__ import annotations

import json
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

from scripts.run_agent_function_cci_contract import run_contract


def test_run_agent_function_cci_contract_writes_cellnest_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(4)]),
        var=pd.DataFrame(index=["TGFB1", "TGFBR1", "EGF"]),
        obsm={"spatial": np.column_stack([np.arange(4, dtype=float), np.zeros(4)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("x,y,cell,TGFB1,TGFBR1\n0,0,c1,1,2\n1,0,c2,3,4\n", encoding="utf-8")
    captured = {}

    def fake_run_cellnest_cci_adapter(**kwargs):
        captured["max_cells"] = kwargs["max_cells"]
        captured["num_epoch"] = kwargs["num_epoch"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "cellnest_result.v1.csv"
        result_path = out_dir / "cci_result.v1.json"
        pd.DataFrame(
            {
                "ligand": ["TGFB1"],
                "receptor": ["TGFBR1"],
                "score": [0.9],
                "from_cell": ["c1"],
                "to_cell": ["c2"],
                "method_output_level": ["cellnest_bounded_attention"],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "cell_communication_result.v1",
                    "tool": "cellnest",
                    "mode": "cellnest_bounded_attention",
                    "n_cells": 2,
                    "n_genes": 2,
                    "n_candidate_interactions": 1,
                    "output_csv": str(csv_path),
                    "warnings": ["bounded CellNEST test warning"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(cci_adapters, "run_cellnest_cci_adapter", fake_run_cellnest_cci_adapter)

    contract_path = run_contract(
        tool="cellnest",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        expression_csv=expr_csv,
        max_obs=4,
        max_vars=3,
        max_cells=2,
        max_genes=2,
        max_interactions=5,
        num_epoch=1,
        hidden=8,
        k=2,
        seed=13,
        timeout_seconds=123,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["function"] == "cell_communication"
    assert payload["tool"] == "cellnest"
    assert payload["metrics"]["mode"] == "cellnest_bounded_attention"
    assert payload["metrics"]["n_candidate_interactions"] == 1
    assert payload["metrics"]["metrics_claim"] == "route_schema_evidence_only"
    assert "bounded CellNEST test warning" in payload["warnings"]
    assert captured["max_cells"] == 2
    assert captured["num_epoch"] == 1
    assert (tmp_path / "out" / "csv" / "cell_communication.csv").exists()


def test_run_agent_function_cci_contract_keeps_adapter_failure_fallback_as_route_evidence(
    monkeypatch,
    tmp_path,
):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.asarray(
            [
                [5.0, 1.0, 0.0],
                [4.0, 1.0, 0.0],
                [0.0, 4.0, 1.0],
                [0.0, 5.0, 1.0],
                [1.0, 0.0, 4.0],
                [1.0, 0.0, 5.0],
            ]
        ),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(6)]),
        var=pd.DataFrame(index=["TGFB1", "TGFBR1", "EGF"]),
        obsm={"spatial": np.column_stack([np.arange(6, dtype=float), np.zeros(6)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("x,y,cell,TGFB1,TGFBR1\n0,0,c1,1,2\n1,0,c2,3,4\n", encoding="utf-8")

    def fake_run_cellphonedb_statistical_cci_adapter(**kwargs):
        raise KeyError("significant_means")

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(
        cci_adapters,
        "run_cellphonedb_statistical_cci_adapter",
        fake_run_cellphonedb_statistical_cci_adapter,
    )

    contract_path = run_contract(
        tool="cellphonedb",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        expression_csv=expr_csv,
        max_obs=6,
        max_vars=3,
        max_cells=2,
        max_genes=2,
        max_interactions=5,
        num_epoch=1,
        hidden=8,
        k=2,
        seed=13,
        timeout_seconds=123,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["status"] == "passed"
    assert payload["tool"] == "cellphonedb"
    assert payload["result_csv"] == "csv/inter_domain_spatial_contacts.csv"
    assert payload["canonical_result_csv"] == "csv/cell_communication.csv"
    assert payload["metrics"]["mode"] == "spatial_contact_proxy_fallback"
    assert payload["metrics"]["metrics_claim"] == "route_schema_evidence_only"
    assert any("not a CCI leaderboard" in warning for warning in payload["warnings"])
    assert (tmp_path / "out" / "csv" / "cell_communication.csv").exists()


def test_run_agent_function_cci_contract_blocks_paper_aligned_proxy_fallback(
    monkeypatch,
    tmp_path,
):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.asarray(
            [
                [5.0, 1.0, 0.0],
                [4.0, 1.0, 0.0],
                [0.0, 4.0, 1.0],
                [0.0, 5.0, 1.0],
                [1.0, 0.0, 4.0],
                [1.0, 0.0, 5.0],
            ]
        ),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(6)]),
        var=pd.DataFrame(index=["TGFB1", "TGFBR1", "EGF"]),
        obsm={"spatial": np.column_stack([np.arange(6, dtype=float), np.zeros(6)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("x,y,cell,TGFB1,TGFBR1\n0,0,c1,1,2\n1,0,c2,3,4\n", encoding="utf-8")
    truth_json = tmp_path / "truth.json"
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {
                        "pathway_id": "mmu04350",
                        "description": "TGF-beta signaling",
                        "is_positive": True,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    def fake_run_cellphonedb_statistical_cci_adapter(**kwargs):
        raise KeyError("significant_means")

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(
        cci_adapters,
        "run_cellphonedb_statistical_cci_adapter",
        fake_run_cellphonedb_statistical_cci_adapter,
    )

    contract_path = run_contract(
        tool="cellphonedb",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        expression_csv=expr_csv,
        max_obs=6,
        max_vars=3,
        max_cells=2,
        max_genes=2,
        max_interactions=5,
        num_epoch=1,
        hidden=8,
        k=2,
        seed=13,
        timeout_seconds=123,
        truth_json=truth_json,
        paper_aligned=True,
        paper_aligned_dataset_id="cci_mosta_s37b_detail",
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["status"] == "failed"
    assert payload["tool"] == "cellphonedb"
    assert payload["metrics"]["mode"] == "spatial_contact_proxy_fallback"
    assert payload["metrics"]["metrics_claim"] == "paper_aligned_pathway_f1_unavailable"
    assert payload["metrics"]["benchmark_claim_ready"] is False
    assert payload["metrics"]["metric_claim_gate"]["passed"] is False
    assert "paper_aligned_proxy_fallback_not_claimable" in payload["metrics"]["metric_claim_gate"]["blockers"]
    assert payload["canonical_result_csv"] is None
    assert not (tmp_path / "out" / "csv" / "cell_communication.csv").exists()
    assert (tmp_path / "out" / "csv" / "inter_domain_spatial_contacts.csv").exists()


def test_run_agent_function_cci_contract_sets_headless_runtime_env(
    monkeypatch,
    tmp_path,
):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((3, 2)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(3)]),
        var=pd.DataFrame(index=["TGFB1", "TGFBR1"]),
        obsm={"spatial": np.column_stack([np.arange(3, dtype=float), np.zeros(3)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("x,y,cell,TGFB1,TGFBR1\n0,0,c1,1,2\n1,0,c2,3,4\n", encoding="utf-8")

    for name in ("QT_QPA_PLATFORM", "MPLBACKEND", "OPENCV_IO_ENABLE_OPENEXR"):
        monkeypatch.delenv(name, raising=False)

    captured_env = {}

    def fake_run_cellphonedb_statistical_cci_adapter(**kwargs):
        import os

        captured_env["QT_QPA_PLATFORM"] = os.environ.get("QT_QPA_PLATFORM")
        captured_env["MPLBACKEND"] = os.environ.get("MPLBACKEND")
        captured_env["OPENCV_IO_ENABLE_OPENEXR"] = os.environ.get(
            "OPENCV_IO_ENABLE_OPENEXR"
        )
        raise KeyError("force fallback after env capture")

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(
        cci_adapters,
        "run_cellphonedb_statistical_cci_adapter",
        fake_run_cellphonedb_statistical_cci_adapter,
    )

    run_contract(
        tool="cellphonedb",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        expression_csv=expr_csv,
        max_obs=3,
        max_vars=2,
        max_cells=2,
        max_genes=2,
        max_interactions=5,
        num_epoch=1,
        hidden=8,
        k=2,
        seed=13,
        timeout_seconds=123,
    )

    assert captured_env == {
        "QT_QPA_PLATFORM": "offscreen",
        "MPLBACKEND": "Agg",
        "OPENCV_IO_ENABLE_OPENEXR": "0",
    }


def test_run_agent_function_cci_contract_can_write_paper_aligned_pathway_output(
    monkeypatch,
    tmp_path,
):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(4)]),
        var=pd.DataFrame(index=["TGFB1", "TGFBR1", "EGF"]),
        obsm={"spatial": np.column_stack([np.arange(4, dtype=float), np.zeros(4)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("x,y,cell,TGFB1,TGFBR1\n0,0,c1,1,2\n1,0,c2,3,4\n", encoding="utf-8")
    truth_json = tmp_path / "truth.json"
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "mmu04350", "description": "TGF-beta signaling", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )
    method_config_json = tmp_path / "method_config.json"
    method_config_json.write_text(
        json.dumps({"spacci": {"species": "Mouse", "database": "CellPhoneDB", "pvalue": 0.05}}),
        encoding="utf-8",
    )

    def fake_run_spacci_cci_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "spacci_global_result.v1.csv"
        result_path = out_dir / "cci_result.v1.json"
        pd.DataFrame(
            {
                "ligand": ["TGFB1"],
                "receptor": ["TGFBR1"],
                "pathway": ["TGF-beta signaling"],
                "pvalue": [0.01],
                "score": [2.0],
                "method_output_level": ["spacci_global_pvalue"],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "cell_communication_result.v1",
                    "tool": "spacci_global_pvalue",
                    "mode": "spacci_global_pvalue",
                    "n_cells": 4,
                    "n_genes": 3,
                    "n_candidate_interactions": 1,
                    "generic_pvalue_exposed": kwargs["expose_generic_pvalue"],
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(cci_adapters, "run_spacci_cci_adapter", fake_run_spacci_cci_adapter)
    monkeypatch.setattr(
        "scripts.run_agent_function_cci_contract.AnalystAgent._direct_cell_communication_template",
        lambda selected_tools: """
from pathlib import Path
import json
import pandas as pd
import spatial_explorer.core5.cci_adapters as _cci_adapters
CSV_DIR = Path(output_h5ad_path).parent.parent / 'csv'
_cci_dir = CSV_DIR / 'cell_communication_adapter_bridge' / 'spacci'
_cci_result = _cci_adapters.run_spacci_cci_adapter(
    expression_csv=Path(__import__('os').environ['SPATIAL_EXPLORER_CCI_EXPRESSION_CSV']),
    out_dir=_cci_dir,
    max_cells=int(__import__('os').environ['SPATIAL_EXPLORER_CCI_NATIVE_MAX_CELLS']),
    max_interactions=int(__import__('os').environ['SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS']),
    expose_generic_pvalue=True,
)
_cci_payload = json.loads(Path(_cci_result).read_text(encoding='utf-8'))
adata.uns['cell_communication_adapter'] = {
    'tool': _cci_payload.get('tool'),
    'result_json': str(_cci_result),
    'output_csv': str(_cci_payload['output_csv']),
}
""",
    )

    contract_path = run_contract(
        tool="spacci",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        expression_csv=expr_csv,
        max_obs=4,
        max_vars=3,
        max_cells=0,
        max_genes=2,
        max_interactions=0,
        num_epoch=1,
        hidden=8,
        k=2,
        seed=13,
        timeout_seconds=123,
        truth_json=truth_json,
        paper_aligned=True,
        paper_aligned_dataset_id="cci_mosta_s37b_detail",
        method_config_json=method_config_json,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    canonical = tmp_path / "out" / "csv" / "cell_communication.csv"
    metrics = tmp_path / "out" / "metrics" / "cci_metrics.v1.json"
    assert payload["status"] == "passed"
    assert payload["metrics"]["metrics_claim"] == "paper_aligned_pathway_f1"
    assert payload["metrics"]["benchmark_claim_ready"] is True
    assert canonical.exists()
    assert metrics.exists()
    rows = pd.read_csv(canonical)
    assert rows["paper_aligned"].all()
    assert set(rows["paper_aligned_dataset_id"]) == {"cci_mosta_s37b_detail"}


def test_run_agent_function_cci_contract_applies_cellphonedb_paper_config(
    monkeypatch,
    tmp_path,
):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(4)]),
        var=pd.DataFrame(index=["TGFB1", "TGFBR1", "EGF"]),
        obsm={"spatial": np.column_stack([np.arange(4, dtype=float), np.zeros(4)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text(
        "x,y,cell,cell_type,TGFB1,TGFBR1\n0,0,c1,A,1,2\n1,0,c2,B,3,4\n",
        encoding="utf-8",
    )
    truth_json = tmp_path / "truth.json"
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "mmu04350", "description": "TGF-beta signaling", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )
    method_config_json = tmp_path / "method_config.json"
    method_config_json.write_text(
        json.dumps(
            {
                "cellphonedb": {
                    "iterations": 1000,
                    "threads": 16,
                    "threshold": 0.1,
                    "pvalue": 0.05,
                    "separator": "|",
                    "expose_generic_pvalue": True,
                }
            }
        ),
        encoding="utf-8",
    )
    captured = {}

    def fake_run_cellphonedb_statistical_cci_adapter(**kwargs):
        captured.update(kwargs)
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "cellphonedb_statistical_result.v1.csv"
        result_path = out_dir / "cci_result.v1.json"
        pd.DataFrame(
            {
                "ligand": ["TGFB1"],
                "receptor": ["TGFBR1"],
                "pathway": ["TGF-beta signaling"],
                "pvalue": [0.01],
                "score": [1.0],
                "method_output_level": ["cellphonedb_statistical_analysis"],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "cell_communication_result.v1",
                    "tool": "cellphonedb_statistical",
                    "mode": "cellphonedb_statistical",
                    "n_cells": 4,
                    "n_genes": 3,
                    "n_candidate_interactions": 1,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(
        cci_adapters,
        "run_cellphonedb_statistical_cci_adapter",
        fake_run_cellphonedb_statistical_cci_adapter,
    )

    contract_path = run_contract(
        tool="cellphonedb",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        expression_csv=expr_csv,
        max_obs=4,
        max_vars=3,
        max_cells=0,
        max_genes=2,
        max_interactions=0,
        num_epoch=1,
        hidden=8,
        k=2,
        seed=13,
        timeout_seconds=123,
        truth_json=truth_json,
        paper_aligned=True,
        paper_aligned_dataset_id="cci_mosta_s37b_detail",
        method_config_json=method_config_json,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["metrics"]["benchmark_claim_ready"] is True
    assert captured["iterations"] == 1000
    assert captured["threads"] == 16
    assert captured["threshold"] == 0.1
    assert captured["separator"] == "|"
    assert captured["expose_generic_pvalue"] is True


def test_run_agent_function_cci_contract_applies_spatialdm_paper_config(
    monkeypatch,
    tmp_path,
):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(4)]),
        var=pd.DataFrame(index=["TGFB1", "TGFBR1", "EGF"]),
        obsm={"spatial": np.column_stack([np.arange(4, dtype=float), np.zeros(4)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("x,y,cell,TGFB1,TGFBR1\n0,0,c1,1,2\n1,0,c2,3,4\n", encoding="utf-8")
    truth_json = tmp_path / "truth.json"
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "mmu04350", "description": "TGF-beta signaling", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )
    method_config_json = tmp_path / "method_config.json"
    method_config_json.write_text(
        json.dumps(
            {
                "spatialdm": {
                    "species": "mouse",
                    "min_cell": 1,
                    "n_perm": 1000,
                    "nproc": 16,
                    "expose_generic_pvalue": True,
                }
            }
        ),
        encoding="utf-8",
    )
    captured = {}

    def fake_run_spatialdm_cci_adapter(**kwargs):
        captured.update(kwargs)
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "spatialdm_global_result.v1.csv"
        result_path = out_dir / "cci_result.v1.json"
        pd.DataFrame(
            {
                "ligand": ["TGFB1"],
                "receptor": ["TGFBR1"],
                "pathway": ["TGF-beta signaling"],
                "pvalue": [0.01],
                "score": [1.0],
                "method_output_level": ["spatialdm_global_zscore"],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "cell_communication_result.v1",
                    "tool": "spatialdm_global_zscore",
                    "mode": "spatialdm_global_zscore",
                    "n_cells": 4,
                    "n_genes": 3,
                    "n_candidate_interactions": 1,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(
        cci_adapters,
        "run_spatialdm_cci_adapter",
        fake_run_spatialdm_cci_adapter,
    )

    contract_path = run_contract(
        tool="spatialdm",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        expression_csv=expr_csv,
        max_obs=4,
        max_vars=3,
        max_cells=0,
        max_genes=2,
        max_interactions=0,
        num_epoch=1,
        hidden=8,
        k=2,
        seed=13,
        timeout_seconds=123,
        truth_json=truth_json,
        paper_aligned=True,
        paper_aligned_dataset_id="cci_mosta_s37b_detail",
        method_config_json=method_config_json,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["metrics"]["benchmark_claim_ready"] is True
    assert captured["species"] == "mouse"
    assert captured["min_cell"] == 1
    assert captured["n_perm"] == 1000
    assert captured["nproc"] == 16
    assert captured["expose_generic_pvalue"] is True
