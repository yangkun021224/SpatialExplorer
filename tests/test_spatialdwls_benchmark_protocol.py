"""SpatialDWLS on the --benchmark path follows SpatialBenchmarking's SpatialDWLS_pipeline.r (Giotto runDWLSDeconv)."""

import json

import anndata as ad
import numpy as np
import pandas as pd
import scipy.io

import spatial_explorer.bridges.r_bridge as r_bridge
import spatial_explorer.core5.deconvolution_adapters as da


def _inputs(tmp_path):
    rng = np.random.default_rng(0)
    ref = ad.AnnData(rng.poisson(2, size=(10, 6)).astype(float),
                     obs=pd.DataFrame({"celltype_final": ["A"] * 5 + ["B"] * 5}, index=[f"c{i}" for i in range(10)]),
                     var=pd.DataFrame(index=[f"G{i}" for i in range(5)] + ["REF_ONLY"]))
    st = ad.AnnData(rng.poisson(2, size=(4, 6)).astype(float), obs=pd.DataFrame(index=[f"s{i}" for i in range(4)]),
                    var=pd.DataFrame(index=[f"G{i}" for i in range(5)] + ["ST_ONLY"]))
    ref.write_h5ad(tmp_path / "ref.h5ad")
    st.write_h5ad(tmp_path / "st.h5ad")
    return tmp_path / "ref.h5ad", tmp_path / "st.h5ad"


def test_benchmark_protocol_hands_giotto_the_full_count_matrices(monkeypatch, tmp_path):
    seen = {}

    def fake_run_rscript(body, inputs, timeout_sec, cwd):
        seen["body"], seen["inputs"] = body, inputs
        sc = scipy.io.mmread(inputs["reference_prefix"] + ".mtx")
        seen["sc_shape"] = sc.shape
        seen["sc_genes"] = open(inputs["reference_prefix"] + "_genes.txt").read().split()
        seen["st_genes"] = open(inputs["spatial_prefix"] + "_genes.txt").read().split()
        seen["labels"] = pd.read_csv(inputs["labels_csv"])["label"].tolist()
        pd.DataFrame([[0.7, 0.3]] * 4, index=[f"s{i}" for i in range(4)], columns=["A", "B"]).to_csv(inputs["output_csv"])
        return {"status": "ok", "result": {"schema_version": "deconvolution_result.v1", "tool": "spatialdwls",
                                           "output_csv": inputs["output_csv"], "mode": "giotto_runDWLSDeconv_spatialbenchmarking"}}

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_SPATIALDWLS_PROTOCOL", "spatialbenchmarking")
    ref, st = _inputs(tmp_path)
    res = da.run_spatialdwls_deconvolution_adapter(spatial_h5ad=st, reference_h5ad=ref, out_dir=tmp_path / "out",
                                                   label_column="celltype_final")
    assert "runDWLSDeconv" in seen["body"] and "n_cell = 20" in seen["body"] and "ranking <= 100" in seen["body"]
    assert seen["sc_shape"] == (6, 10)                       # genes x cells, every gene
    assert "REF_ONLY" in seen["sc_genes"] and "ST_ONLY" in seen["st_genes"]
    assert seen["labels"] == ["A"] * 5 + ["B"] * 5
    assert json.loads(res.read_text())["mode"] == "giotto_runDWLSDeconv_spatialbenchmarking"


def test_without_the_protocol_the_existing_route_runs(monkeypatch, tmp_path):
    called = {}

    def fake_run_rscript(body, inputs, timeout_sec, cwd):
        called["body"] = body
        return {"status": "error", "error": "stop here"}

    monkeypatch.setattr(r_bridge, "run_rscript", fake_run_rscript)
    monkeypatch.delenv("SPATIAL_EXPLORER_DECONV_SPATIALDWLS_PROTOCOL", raising=False)
    ref, st = _inputs(tmp_path)
    try:
        da.run_spatialdwls_deconvolution_adapter(spatial_h5ad=st, reference_h5ad=ref, out_dir=tmp_path / "out",
                                                 label_column="celltype_final")
    except Exception:
        pass
    assert "runDWLSDeconv" not in called.get("body", "") and "optimize_deconvolute_dwls" in called.get("body", "")
