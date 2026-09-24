"""Tangram on the --benchmark path follows SpatialBenchmarking's Tangram_pipeline.py (the protocol reproduced the
paper's dataset14 PCC/JSD to the 4th decimal: 0.8982/0.2528 vs 0.8983/0.2529)."""

import anndata as ad
import numpy as np
import pandas as pd

import spatial_explorer.core5.deconvolution_adapters as da


def _inputs(tmp_path):
    rng = np.random.default_rng(0)
    genes = [f"G{i}" for i in range(40)]
    ref = ad.AnnData(rng.poisson(3, size=(30, 40)).astype(float),
                     obs=pd.DataFrame({"celltype_final": ["A"] * 14 + ["B"] * 15 + ["C"]}, index=[f"c{i}" for i in range(30)]),
                     var=pd.DataFrame(index=genes))
    sp_counts = rng.poisson(5, size=(6, 41)).astype(float)
    sp = ad.AnnData(sp_counts, obs=pd.DataFrame(index=[f"s{i}" for i in range(6)]), var=pd.DataFrame(index=genes + ["SP_ONLY"]))
    ref.write_h5ad(tmp_path / "ref.h5ad")
    sp.write_h5ad(tmp_path / "sp.h5ad")
    return tmp_path / "ref.h5ad", tmp_path / "sp.h5ad", sp_counts


def test_benchmark_protocol_keeps_spatial_raw_and_trains_on_markers(monkeypatch, tmp_path):
    import tangram as tg

    seen = {}

    def fake_pp(adata_sc, adata_sp, genes=None, **kw):
        seen["sp_X"], seen["sp_vars"], seen["genes"] = np.asarray(adata_sp.X).copy(), list(adata_sp.var_names), list(genes)
        seen["types"] = sorted(adata_sc.obs["celltype_final"].unique())
        seen["sc_row_sums"] = np.asarray(adata_sc.X.sum(1)).ravel()
        adata_sc.uns["training_genes"] = adata_sp.uns["training_genes"] = list(genes)

    def fake_map(adata_sc, adata_sp, **kw):
        m = ad.AnnData(np.full((len(adata_sc.obs["celltype_final"].cat.categories), adata_sp.n_obs), 0.5),
                       obs=pd.DataFrame({"celltype_final": list(adata_sc.obs["celltype_final"].cat.categories)},
                                        index=list(adata_sc.obs["celltype_final"].cat.categories)),
                       var=pd.DataFrame(index=adata_sp.obs_names))
        return m

    monkeypatch.setattr(tg, "pp_adatas", fake_pp)
    monkeypatch.setattr(tg, "map_cells_to_space", fake_map)
    monkeypatch.setattr(da, "_format_tangram_composition_matrix",
                        lambda mapped, label: pd.DataFrame(0.5, index=mapped.var_names, columns=list(mapped.obs_names)))
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_TANGRAM_PROTOCOL", "spatialbenchmarking")
    ref, sp, sp_counts = _inputs(tmp_path)
    da.run_tangram_deconvolution_adapter(spatial_h5ad=sp, reference_h5ad=ref, out_dir=tmp_path / "out", max_spots=0,
                                        max_reference_cells=0, max_genes=0, label_column="celltype_final", epochs=1)
    np.testing.assert_array_equal(seen["sp_X"], sp_counts)          # raw counts, every gene -> density prior from totals
    assert "SP_ONLY" in seen["sp_vars"]
    assert seen["types"] == ["A", "B"]                              # type with < 2 cells dropped
    assert set(seen["genes"]) <= {f"G{i}" for i in range(40)}      # markers the spatial data also has
    assert np.allclose(seen["sc_row_sums"], seen["sc_row_sums"][0])  # normalize_total without log
