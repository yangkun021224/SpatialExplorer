import json
import math
import subprocess
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

from spatial_explorer.core5 import svg_adapters
from spatial_explorer.core5.svg_adapters import run_svg_adapter
from spatial_explorer.core5.svg_tool_selection import build_svg_tool_selection_report
from spatial_explorer.core5.svg_trial import score_svg_adapter_against_truth, score_svg_replay_files


def test_score_svg_replay_files_writes_trial_result(tmp_path):
    input_dir = tmp_path / "input"
    out_dir = tmp_path / "out"
    method_dir = input_dir / "MoranI"
    method_dir.mkdir(parents=True)
    pd.DataFrame(
        {
            "gene": ["g1", "g2", "g3", "g4"],
            "spatial_var": [1, 0, 1, 0],
            "I": [0.9, 0.1, 0.8, 0.2],
        }
    ).to_csv(method_dir / "toy.csv", index=False)

    result_path = score_svg_replay_files(
        input_root=input_dir,
        out_dir=out_dir,
        datasets=["toy"],
        methods=["MoranI"],
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "svg_trial_result.v1"
    assert payload["mode"] == "replay_benchmark_outputs"
    assert payload["summary"]["best_by_mean_aupr"] == "MoranI"
    assert Path(payload["output_csv"]).exists()


def test_score_svg_replay_files_records_missing_csv_warnings(tmp_path):
    result_path = score_svg_replay_files(
        input_root=tmp_path / "input",
        out_dir=tmp_path / "out",
        datasets=["missing_dataset"],
        methods=["MoranI"],
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["summary"]["n_scored_results"] == 0
    assert payload["warnings"] == [
        "missing replay CSV for method=MoranI dataset=missing_dataset"
    ]


def test_run_svg_contract_trial_cli_replay_mode(tmp_path):
    input_dir = tmp_path / "input"
    out_dir = tmp_path / "out"
    method_dir = input_dir / "MoranI"
    method_dir.mkdir(parents=True)
    pd.DataFrame(
        {
            "gene": ["g1", "g2", "g3", "g4"],
            "spatial_var": [1, 0, 1, 0],
            "I": [0.9, 0.1, 0.8, 0.2],
        }
    ).to_csv(method_dir / "toy.csv", index=False)

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/run_svg_contract_trial.py",
            "--mode",
            "replay",
            "--input-root",
            input_dir.as_posix(),
            "--out-dir",
            out_dir.as_posix(),
            "--datasets",
            "toy",
            "--methods",
            "MoranI",
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "svg_trial_result.v1.json" in completed.stdout
    payload = json.loads((out_dir / "svg_trial_result.v1.json").read_text(encoding="utf-8"))
    assert payload["summary"]["n_scored_results"] == 1


def test_run_svg_adapter_dispatches_and_writes_normalized_result(tmp_path, monkeypatch):
    h5ad_path = tmp_path / "toy.h5ad"
    h5ad_path.write_bytes(b"not-used-by-fake-adapter")
    out_dir = tmp_path / "out"

    def fake_adapter(h5ad_path: Path, out_dir: Path, max_genes: int = 2000, n_perms: int = 100, seed: int = 13):
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "fake.csv"
        pd.DataFrame({"gene": ["g1"], "score": [0.7]}).to_csv(csv_path, index=False)
        return {
            "schema_version": "svg_result.v1",
            "tool": "fake_svg",
            "dataset": h5ad_path.as_posix(),
            "n_genes_ranked": 1,
            "top_genes": [{"gene": "g1", "score": 0.7}],
            "output_csv": csv_path.as_posix(),
            "warnings": [],
        }

    monkeypatch.setitem(svg_adapters.SVG_ADAPTERS, "fake_svg", fake_adapter)

    result_path = run_svg_adapter(
        tool_id="fake_svg",
        h5ad_path=h5ad_path,
        out_dir=out_dir,
        max_genes=10,
        n_perms=5,
        seed=13,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "svg_result.v1"
    assert payload["tool"] == "fake_svg"
    assert payload["n_genes_ranked"] == 1
    assert Path(payload["output_csv"]).exists()


def test_run_spatialde_svg_adapter_writes_normalized_result(tmp_path):
    h5ad_path = tmp_path / "spatialde_toy.h5ad"
    rng = np.random.default_rng(13)
    n_obs = 24
    coords = np.column_stack([np.linspace(0, 1, n_obs), np.zeros(n_obs)])
    x = rng.poisson(2, size=(n_obs, 8)).astype(float)
    x[:, 0] += np.linspace(0, 8, n_obs)
    adata = ad.AnnData(
        X=x,
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(n_obs)]),
        var=pd.DataFrame(index=[f"gene{i}" for i in range(8)]),
    )
    adata.obsm["spatial"] = coords
    adata.write_h5ad(h5ad_path)

    result_path = run_svg_adapter(
        tool_id="spatialde",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "spatialde",
        max_genes=8,
        n_perms=0,
        seed=13,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    table = pd.read_csv(payload["output_csv"])
    assert payload["schema_version"] == "svg_result.v1"
    assert payload["tool"] == "spatialde"
    assert payload["n_genes_ranked"] == 8
    assert {"feature_name", "gene", "score", "pval", "qval"}.issubset(table.columns)
    assert table["qval"].between(0, 1).all()


def test_run_scgco_svg_adapter_writes_normalized_result(tmp_path):
    h5ad_path = tmp_path / "scgco_toy.h5ad"
    n_obs = 18
    coords = np.array([(i % 6, i // 6) for i in range(n_obs)], dtype=float)
    x = np.ones((n_obs, 4), dtype=float)
    x[:, 0] = 1.0 + coords[:, 0] * 2.0
    x[:, 1] = 1.0 + coords[:, 1] * 2.0
    x[:, 2] = np.linspace(1.0, 3.0, n_obs)
    x[:, 3] = 2.0
    adata = ad.AnnData(
        X=x,
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(n_obs)]),
        var=pd.DataFrame(index=[f"gene{i}" for i in range(4)]),
    )
    adata.layers["counts"] = x.copy()
    adata.obsm["spatial"] = coords
    adata.write_h5ad(h5ad_path)

    result_path = run_svg_adapter(
        tool_id="scgco",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "scgco",
        max_genes=4,
        n_perms=0,
        seed=13,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    table = pd.read_csv(payload["output_csv"])
    assert payload["schema_version"] == "svg_result.v1"
    assert payload["tool"] == "scgco"
    assert payload["n_genes_ranked"] >= 1
    assert {"feature_name", "gene", "score", "p_value", "fdr"}.issubset(table.columns)
    assert table["fdr"].between(0, 1).all()


def test_run_scgco_svg_adapter_installs_numpy_in1d_compat(tmp_path, monkeypatch):
    monkeypatch.delattr(np, "in1d", raising=False)

    h5ad_path = tmp_path / "scgco_numpy_compat_toy.h5ad"
    n_obs = 18
    coords = np.array([(i % 6, i // 6) for i in range(n_obs)], dtype=float)
    x = np.ones((n_obs, 4), dtype=float)
    x[:, 0] = 1.0 + coords[:, 0] * 2.0
    x[:, 1] = 1.0 + coords[:, 1] * 2.0
    x[:, 2] = np.linspace(1.0, 3.0, n_obs)
    x[:, 3] = 2.0
    adata = ad.AnnData(
        X=x,
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(n_obs)]),
        var=pd.DataFrame(index=[f"gene{i}" for i in range(4)]),
    )
    adata.layers["counts"] = x.copy()
    adata.obsm["spatial"] = coords
    adata.write_h5ad(h5ad_path)

    run_svg_adapter(
        tool_id="scgco",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "scgco_numpy_compat",
        max_genes=4,
        n_perms=0,
        seed=13,
    )

    assert hasattr(np, "in1d")
    assert np.in1d([1, 2, 3], [2, 4]).tolist() == [False, True, False]


def test_run_svg_contract_trial_cli_execute_mode(tmp_path):
    adapter_module = tmp_path / "fake_svg_cli_adapter.py"
    adapter_module.write_text(
        """
from pathlib import Path
import pandas as pd
from spatial_explorer.core5 import svg_adapters

def fake_cli_adapter(h5ad_path: Path, out_dir: Path, max_genes: int = 2000, n_perms: int = 100, seed: int = 13):
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "fake_cli.csv"
    pd.DataFrame({"gene": ["g1"], "score": [0.5]}).to_csv(csv_path, index=False)
    return {
        "schema_version": "svg_result.v1",
        "tool": "fake_cli",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": 1,
        "top_genes": [{"gene": "g1", "score": 0.5}],
        "output_csv": csv_path.as_posix(),
        "warnings": [],
    }

svg_adapters.SVG_ADAPTERS["fake_cli"] = fake_cli_adapter
""",
        encoding="utf-8",
    )
    h5ad_path = tmp_path / "toy.h5ad"
    h5ad_path.write_bytes(b"not-used-by-fake-adapter")
    out_dir = tmp_path / "out"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "-c",
            (
                "import runpy, sys; "
                f"sys.path.insert(0, {str(tmp_path)!r}); "
                "import fake_svg_cli_adapter; "
                "sys.argv = ['scripts/run_svg_contract_trial.py', '--mode', 'execute', "
                f"'--h5ad-path', {h5ad_path.as_posix()!r}, '--out-dir', {out_dir.as_posix()!r}, "
                "'--tool', 'fake_cli']; "
                "runpy.run_path('scripts/run_svg_contract_trial.py', run_name='__main__')"
            ),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "fake_cli_svg_result.v1.json" in completed.stdout
    payload = json.loads((out_dir / "fake_cli_svg_result.v1.json").read_text(encoding="utf-8"))
    assert payload["tool"] == "fake_cli"


def test_run_svg_contract_trial_cli_execute_scores_truth_when_provided(tmp_path):
    adapter_module = tmp_path / "fake_svg_cli_adapter.py"
    adapter_module.write_text(
        """
from pathlib import Path
import pandas as pd
from spatial_explorer.core5 import svg_adapters

def fake_cli_adapter(h5ad_path: Path, out_dir: Path, max_genes: int = 2000, n_perms: int = 100, seed: int = 13):
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "fake_cli.csv"
    pd.DataFrame({"feature_name": ["g1", "g2"], "gene": ["A", "B"], "score": [0.9, 0.1]}).to_csv(csv_path, index=False)
    return {
        "schema_version": "svg_result.v1",
        "tool": "fake_cli",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": 2,
        "top_genes": [{"gene": "A", "score": 0.9}],
        "output_csv": csv_path.as_posix(),
        "warnings": [],
    }

svg_adapters.SVG_ADAPTERS["fake_cli"] = fake_cli_adapter
""",
        encoding="utf-8",
    )
    h5ad_path = tmp_path / "toy.h5ad"
    h5ad_path.write_bytes(b"not-used-by-fake-adapter")
    truth_csv = tmp_path / "truth.csv"
    pd.DataFrame(
        {"feature_name": ["g1", "g2"], "gene": ["A", "B"], "spatial_var": [1, 0]}
    ).to_csv(truth_csv, index=False)
    out_dir = tmp_path / "out"

    subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "-c",
            (
                "import runpy, sys; "
                f"sys.path.insert(0, {str(tmp_path)!r}); "
                "import fake_svg_cli_adapter; "
                "sys.argv = ['scripts/run_svg_contract_trial.py', '--mode', 'execute', "
                f"'--h5ad-path', {h5ad_path.as_posix()!r}, '--out-dir', {out_dir.as_posix()!r}, "
                f"'--tool', 'fake_cli', '--truth-csv', {truth_csv.as_posix()!r}]; "
                "runpy.run_path('scripts/run_svg_contract_trial.py', run_name='__main__')"
            ),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    metrics = json.loads((out_dir / "fake_cli_adapter_metrics.v1.json").read_text(encoding="utf-8"))
    assert metrics["schema_version"] == "svg_adapter_metrics.v1"
    assert metrics["tool"] == "fake_cli"
    assert metrics["join_key"] == "feature_name"
    assert metrics["n_joined_rows"] == 2
    assert metrics["aupr"] == 1.0


def test_run_svg_contract_trial_cli_execute_batch_mode(tmp_path):
    adapter_module = tmp_path / "fake_svg_cli_adapter.py"
    adapter_module.write_text(
        """
from pathlib import Path
import pandas as pd
from spatial_explorer.core5 import svg_adapters

def fake_cli_adapter(h5ad_path: Path, out_dir: Path, max_genes: int = 2000, n_perms: int = 100, seed: int = 13):
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "fake_cli.csv"
    pd.DataFrame({"feature_name": ["g1", "g2"], "gene": ["A", "B"], "score": [0.9, 0.1]}).to_csv(csv_path, index=False)
    return {
        "schema_version": "svg_result.v1",
        "tool": "fake_cli",
        "dataset": h5ad_path.as_posix(),
        "n_genes_ranked": 2,
        "top_genes": [{"gene": "A", "score": 0.9}],
        "output_csv": csv_path.as_posix(),
        "warnings": [],
    }

svg_adapters.SVG_ADAPTERS["fake_cli"] = fake_cli_adapter
""",
        encoding="utf-8",
    )
    asset_root = tmp_path / "assets"
    (asset_root / "simulation_data").mkdir(parents=True)
    (asset_root / "benchmark_outputs" / "FakeTruth").mkdir(parents=True)
    for dataset in ["d1", "d2"]:
        (asset_root / "simulation_data" / f"{dataset}.h5ad").write_bytes(b"not-used")
        pd.DataFrame(
            {"feature_name": ["g1", "g2"], "gene": ["A", "B"], "spatial_var": [1, 0]}
        ).to_csv(asset_root / "benchmark_outputs" / "FakeTruth" / f"{dataset}.csv", index=False)
    out_dir = tmp_path / "out"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "-c",
            (
                "import runpy, sys; "
                f"sys.path.insert(0, {str(tmp_path)!r}); "
                "import fake_svg_cli_adapter; "
                "sys.argv = ['scripts/run_svg_contract_trial.py', '--mode', 'execute-batch', "
                f"'--asset-root', {asset_root.as_posix()!r}, '--out-dir', {out_dir.as_posix()!r}, "
                "'--datasets', 'd1', 'd2', '--tools', 'fake_cli', '--truth-methods', 'FakeTruth']; "
                "runpy.run_path('scripts/run_svg_contract_trial.py', run_name='__main__')"
            ),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "svg_trial_result.v1.json" in completed.stdout
    payload = json.loads((out_dir / "svg_trial_result.v1.json").read_text(encoding="utf-8"))
    assert payload["schema_version"] == "svg_trial_result.v1"
    assert payload["mode"] == "execute_adapters"
    assert payload["summary"]["n_scored_results"] == 2
    assert (out_dir / "svg_trial_metrics.csv").exists()


def test_run_svg_contract_trial_cli_execute_batch_passes_timeout(tmp_path):
    out_dir = tmp_path / "out"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "-c",
            (
                "import runpy, sys\n"
                "from pathlib import Path\n"
                "from spatial_explorer.core5 import svg_trial\n"
                "def fake_batch(**kwargs):\n"
                "    out_dir = Path(kwargs['out_dir'])\n"
                "    out_dir.mkdir(parents=True, exist_ok=True)\n"
                "    path = out_dir / 'captured_timeout.txt'\n"
                "    path.write_text(str(kwargs.get('per_run_timeout_seconds')), encoding='utf-8')\n"
                "    return path\n"
                "svg_trial.run_svg_adapter_batch = fake_batch\n"
                "import scripts.run_svg_contract_trial as runner\n"
                "runner.run_svg_adapter_batch = fake_batch\n"
                "sys.argv = ['scripts/run_svg_contract_trial.py', '--mode', 'execute-batch', "
                "'--asset-root', 'assets', "
                f"'--out-dir', {out_dir.as_posix()!r}, "
                "'--datasets', 'd1', '--tools', 'fake_cli', '--per-run-timeout-seconds', '123']; "
                "runpy.run_path('scripts/run_svg_contract_trial.py', run_name='__main__')"
            ),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "captured_timeout.txt" in completed.stdout
    assert (out_dir / "captured_timeout.txt").read_text(encoding="utf-8") == "123"


def test_run_svg_adapter_batch_records_timeout_partial_result(tmp_path, monkeypatch):
    from spatial_explorer.core5 import svg_trial

    asset_root = tmp_path / "assets"
    out_dir = tmp_path / "out"
    (asset_root / "simulation_data").mkdir(parents=True)
    (asset_root / "simulation_data" / "d1.h5ad").write_bytes(b"not-used")

    def fake_timeout(*args, **kwargs):
        raise TimeoutError("adapter timed out after 1 seconds")

    monkeypatch.setattr(svg_trial, "run_svg_adapter", fake_timeout)

    result_path = svg_trial.run_svg_adapter_batch(
        asset_root=asset_root,
        out_dir=out_dir,
        datasets=["d1"],
        tools=["slow_tool"],
        per_run_timeout_seconds=1,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    metrics = pd.read_csv(out_dir / "svg_trial_metrics.csv")

    assert payload["summary"]["n_scored_results"] == 0
    assert payload["summary"]["n_failed_results"] == 1
    assert "adapter failed for tool=slow_tool dataset=d1" in payload["warnings"][0]
    assert metrics.iloc[0]["status"] == "failed"
    assert "timed out" in metrics.iloc[0]["error"]


def test_moran_i_adapter_table_uses_gene_metadata_when_available(monkeypatch, tmp_path):
    import anndata as ad
    import numpy as np

    from spatial_explorer.core5.svg_adapters import _format_moran_table

    adata = ad.AnnData(
        X=np.array(
            [
                [1.0, 2.0],
                [2.0, 1.0],
                [3.0, 0.0],
            ]
        ),
        var=pd.DataFrame(
            {"gene": ["GeneA", "GeneB"], "spatial_var": [1, 0]},
            index=["GeneA_1", "GeneB_0"],
        ),
    )
    adata.obsm["spatial"] = np.array([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]])
    adata.uns["moranI"] = pd.DataFrame(
        {"I": [0.2, 0.7]},
        index=["GeneA_1", "GeneB_0"],
    )

    table = _format_moran_table(adata)

    assert set(table["gene"]) == {"GeneA", "GeneB"}
    assert set(table["feature_name"]) == {"GeneA_1", "GeneB_0"}
    assert table.iloc[0]["gene"] == "GeneB"


def test_spanve_adapter_table_uses_ent_score_and_gene_metadata():
    from spatial_explorer.core5.svg_adapters import _format_spanve_table

    var = pd.DataFrame(
        {"gene": ["GeneA", "GeneB"], "spatial_var": [1, 0]},
        index=["GeneA_1", "GeneB_0"],
    )
    result_df = pd.DataFrame(
        {
            "ent": [0.2, 0.7],
            "pvals": [0.8, 0.01],
            "fdrs": [0.9, 0.02],
            "rejects": [False, True],
        },
        index=["GeneA_1", "GeneB_0"],
    )

    table = _format_spanve_table(result_df, var)

    assert list(table["gene"]) == ["GeneB", "GeneA"]
    assert list(table["feature_name"]) == ["GeneB_0", "GeneA_1"]
    assert list(table["score"]) == [0.7, 0.2]
    assert "fdrs" in table.columns


def test_nnsvg_adapter_table_uses_lr_stat_score_and_gene_metadata():
    from spatial_explorer.core5.svg_adapters import _format_nnsvg_table

    var = pd.DataFrame(
        {"gene": ["GeneA", "GeneB"], "spatial_var": [1, 0]},
        index=["GeneA_1", "GeneB_0"],
    )
    result_df = pd.DataFrame(
        {
            "LR_stat": [1.2, 3.4],
            "pval": [0.5, 0.01],
            "padj": [0.6, 0.02],
            "rank": [2, 1],
        },
        index=["GeneA_1", "GeneB_0"],
    )

    table = _format_nnsvg_table(result_df, var)

    assert list(table["gene"]) == ["GeneB", "GeneA"]
    assert list(table["feature_name"]) == ["GeneB_0", "GeneA_1"]
    assert list(table["score"]) == [3.4, 1.2]
    assert "LR_stat" in table.columns


def test_sparkx_adapter_table_uses_negative_log_p_score_and_gene_metadata():
    from spatial_explorer.core5.svg_adapters import _format_sparkx_table

    var = pd.DataFrame(
        {"gene": ["GeneA", "GeneB"], "spatial_var": [1, 0]},
        index=["GeneA_1", "GeneB_0"],
    )
    result_df = pd.DataFrame(
        {
            "combinedPval": [0.01, 0.5],
            "adjustedPval": [0.02, 0.6],
        },
        index=["GeneA_1", "GeneB_0"],
    )

    table = _format_sparkx_table(result_df, var)

    assert list(table["gene"]) == ["GeneA", "GeneB"]
    assert list(table["feature_name"]) == ["GeneA_1", "GeneB_0"]
    assert list(table["score"]) == [2.0, -math.log10(0.5)]
    assert "combinedPval" in table.columns


def test_spark_adapter_table_uses_negative_log_p_score_and_gene_metadata():
    from spatial_explorer.core5.svg_adapters import _format_spark_table

    var = pd.DataFrame(
        {"gene": ["GeneA", "GeneB"], "spatial_var": [1, 0]},
        index=["GeneA_1", "GeneB_0"],
    )
    result_df = pd.DataFrame(
        {
            "combined_pvalue": [0.001, 0.5],
            "adjusted_pvalue": [0.002, 0.6],
        },
        index=["GeneA_1", "GeneB_0"],
    )

    table = _format_spark_table(result_df, var)

    assert list(table["gene"]) == ["GeneA", "GeneB"]
    assert list(table["feature_name"]) == ["GeneA_1", "GeneB_0"]
    assert list(table["score"]) == [3.0, -math.log10(0.5)]
    assert "combined_pvalue" in table.columns


def test_workspace_relative_path_accepts_relative_project_paths(tmp_path):
    from spatial_explorer.core5.svg_adapters import _workspace_relative_path

    path = Path("outputs/toy/file.txt")

    assert _workspace_relative_path(path).as_posix() == "outputs/toy/file.txt"


def test_select_spanve_input_genes_uses_counts_without_scanpy_hvg():
    import anndata as ad
    import numpy as np

    from spatial_explorer.core5.svg_adapters import _select_spanve_input_genes

    adata = ad.AnnData(
        X=np.array(
            [
                [1.0, 2.0, 1000.0],
                [1.0, 5.0, 0.0],
                [1.0, 8.0, 0.0],
            ]
        ),
        var=pd.DataFrame(index=["constant", "variable", "sparse_high"]),
    )
    adata.layers["counts"] = adata.X.copy()

    selected = _select_spanve_input_genes(adata, max_genes=2)

    assert selected.n_vars == 2
    assert "constant" not in selected.var_names
    assert selected.X.max() == 1000.0


def test_svg_adapter_registry_includes_spanve():
    assert "spanve" in svg_adapters.SVG_ADAPTERS


def test_svg_adapter_registry_includes_nnsvg():
    assert "nnsvg" in svg_adapters.SVG_ADAPTERS


def test_svg_adapter_registry_includes_sparkx():
    assert "sparkx" in svg_adapters.SVG_ADAPTERS


def test_svg_adapter_registry_includes_spark():
    assert "spark" in svg_adapters.SVG_ADAPTERS


def test_svg_adapter_registry_includes_somde():
    assert "somde" in svg_adapters.SVG_ADAPTERS


def test_score_svg_adapter_against_truth_prefers_feature_name_key(tmp_path):
    adapter_csv = tmp_path / "adapter.csv"
    truth_csv = tmp_path / "truth.csv"
    pd.DataFrame(
        {
            "feature_name": ["GeneA_0", "GeneA_1", "GeneB_0"],
            "gene": ["GeneA", "GeneA", "GeneB"],
            "score": [0.9, 0.1, 0.8],
        }
    ).to_csv(adapter_csv, index=False)
    pd.DataFrame(
        {
            "feature_name": ["GeneA_0", "GeneA_1", "GeneB_0"],
            "gene": ["GeneA", "GeneA", "GeneB"],
            "spatial_var": [1, 0, 1],
        }
    ).to_csv(truth_csv, index=False)

    result = score_svg_adapter_against_truth(
        adapter_csv=adapter_csv,
        truth_csv=truth_csv,
        score_column="score",
    )

    assert result["join_key"] == "feature_name"
    assert result["n_joined_rows"] == 3
    assert result["aupr"] == 1.0


def test_score_svg_adapter_against_truth_uses_truth_gene_id_for_nnsvg_style_csv(tmp_path):
    adapter_csv = tmp_path / "adapter.csv"
    truth_csv = tmp_path / "truth.csv"
    pd.DataFrame(
        {
            "feature_name": ["GeneA_0", "GeneA_1", "GeneB_0"],
            "gene": ["GeneA", "GeneA", "GeneB"],
            "score": [0.9, 0.1, 0.8],
        }
    ).to_csv(adapter_csv, index=False)
    pd.DataFrame(
        {
            "gene_id": ["GeneA_0", "GeneA_1", "GeneB_0"],
            "gene": ["GeneA", "GeneA", "GeneB"],
            "spatial_var": [1, 0, 1],
        }
    ).to_csv(truth_csv, index=False)

    result = score_svg_adapter_against_truth(
        adapter_csv=adapter_csv,
        truth_csv=truth_csv,
        score_column="score",
    )

    assert result["join_key"] == "feature_name:gene_id"
    assert result["n_joined_rows"] == 3
    assert result["aupr"] == 1.0


def test_score_svg_adapter_against_truth_uses_truth_row_names_for_sparkx_style_csv(tmp_path):
    adapter_csv = tmp_path / "adapter.csv"
    truth_csv = tmp_path / "truth.csv"
    pd.DataFrame(
        {
            "feature_name": ["GeneA_0", "GeneA_1", "GeneB_0"],
            "gene": ["GeneA", "GeneA", "GeneB"],
            "score": [0.9, 0.1, 0.8],
        }
    ).to_csv(adapter_csv, index=False)
    pd.DataFrame(
        {
            "Row.names": ["GeneA_0", "GeneA_1", "GeneB_0"],
            "gene": ["GeneA", "GeneA", "GeneB"],
            "spatial_var": [1, 0, 1],
        }
    ).to_csv(truth_csv, index=False)

    result = score_svg_adapter_against_truth(
        adapter_csv=adapter_csv,
        truth_csv=truth_csv,
        score_column="score",
    )

    assert result["join_key"] == "feature_name:Row.names"
    assert result["n_joined_rows"] == 3
    assert result["aupr"] == 1.0


def test_svg_tool_selection_report_prefers_available_moran_i_for_small_truth_trial():
    report = build_svg_tool_selection_report(
        dataset="01_10x_Visium_mouse_brain",
        profile={
            "platform": "visium",
            "n_obs": 2688,
            "n_vars": 1050,
            "has_spatial": True,
            "benchmark_truth_available": True,
        },
        execution_budget="small",
    )

    assert report["schema_version"] == "svg_tool_selection_report.v1"
    assert report["function"] == "svg_detection"
    assert report["dataset"] == "01_10x_Visium_mouse_brain"
    assert report["candidates"][0]["tool_id"] == "moran_i"
    assert report["candidates"][0]["rank"] == 1
    assert "benchmark score column compatible" in report["candidates"][0]["reason"]
    assert report["candidates"][1]["tool_id"] == "sparkx"
    assert report["candidates"][1]["rank"] == 2
    assert report["candidates"][2]["tool_id"] == "spanve"
    assert report["candidates"][2]["rank"] == 3
    assert report["candidates"][3]["tool_id"] == "nnsvg"
    assert report["candidates"][3]["rank"] == 4
    assert report["candidates"][4]["tool_id"] == "spark"
    assert report["candidates"][4]["rank"] == 5
    assert any("high timeout rate" in item for item in report["candidates"][4]["reason"])
    assert not any(item["tool_id"] == "SPARK-X" for item in report["blocked"])
    assert not any(item["tool_id"] == "SPARK" for item in report["blocked"])
    assert not any(item["tool_id"] == "Spanve" for item in report["blocked"])
    assert not any(item["tool_id"] == "nnSVG" for item in report["blocked"])


def test_svg_tool_selection_report_uses_sparkx_for_standard_broad_discovery():
    report = build_svg_tool_selection_report(
        dataset="new_visium",
        profile={
            "platform": "visium",
            "n_obs": 4000,
            "n_vars": 18000,
            "has_spatial": True,
            "benchmark_truth_available": False,
        },
        execution_budget="standard",
        objective="broad auPRC discovery",
    )

    assert report["candidates"][0]["tool_id"] == "sparkx"
    assert report["candidates"][1]["tool_id"] == "moran_i"
    assert report["selection_policy"]["policy_json"] == (
        "data/derived/_audits/svg_platform_policy_20260605/svg_platform_policy.v1.json"
    )
    assert "platform-aware policy default for broad discovery" in " ".join(report["candidates"][0]["reason"])


def test_svg_tool_selection_report_uses_moran_i_for_stereo_seq_kendall():
    report = build_svg_tool_selection_report(
        dataset="new_stereo_seq",
        profile={
            "platform": "stereo-seq",
            "n_obs": 6000,
            "n_vars": 12000,
            "has_spatial": True,
            "benchmark_truth_available": False,
        },
        execution_budget="standard",
        objective="Kendall rank stability",
    )

    assert report["candidates"][0]["tool_id"] == "moran_i"
    assert report["candidates"][1]["tool_id"] == "sparkx"
    assert "stereo_seq_kendall_tool" in report["selection_policy"]


def test_svg_tool_selection_report_blocks_when_spatial_coordinates_missing():
    report = build_svg_tool_selection_report(
        dataset="no_spatial",
        profile={
            "platform": "unknown",
            "n_obs": 100,
            "n_vars": 200,
            "has_spatial": False,
            "benchmark_truth_available": False,
        },
        execution_budget="small",
    )

    assert report["candidates"] == []
    assert report["blocked"][0]["tool_id"] == "all_svg_tools"
