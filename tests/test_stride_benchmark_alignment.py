"""STRIDE on the --benchmark path runs like SpatialBenchmarking's STRIDE_pipeline.sh (no --gene-use, full matrices).

STRIDE then picks its own top-200 markers per cell type among all scRNA genes and keeps those the spatial data
also measured (STRIDE Deconvolution.py / ModelTrain.scLDA). The deploy default stays 'All' shared genes.
"""

import anndata as ad
import pytest
import numpy as np
import pandas as pd

import spatial_explorer.core5.deconvolution_adapters as da


def _inputs(tmp_path):
    rng = np.random.default_rng(0)
    shared = [f"G{i}" for i in range(6)]
    ref = ad.AnnData(rng.poisson(3, size=(12, 7)).astype(float),
                     obs=pd.DataFrame({"celltype_final": ["A"] * 6 + ["B"] * 6}, index=[f"c{i}" for i in range(12)]),
                     var=pd.DataFrame(index=shared + ["REF_ONLY"]))
    st = ad.AnnData(rng.poisson(3, size=(5, 7)).astype(float), obs=pd.DataFrame(index=[f"s{i}" for i in range(5)]),
                    var=pd.DataFrame(index=shared + ["ST_ONLY"]))
    ref.write_h5ad(tmp_path / "ref.h5ad")
    st.write_h5ad(tmp_path / "st.h5ad")
    return tmp_path / "ref.h5ad", tmp_path / "st.h5ad"


def _run(monkeypatch, tmp_path):
    seen = {}

    def fake_deconvolve(**kwargs):
        seen.update(kwargs)
        sc = pd.read_csv(kwargs["sc_count_file"], sep="\t", index_col=0)
        st = pd.read_csv(kwargs["st_count_file"], sep="\t", index_col=0)
        seen["sc_genes"], seen["st_genes"] = set(sc.index), set(st.index)
        frac = pd.DataFrame([[0.6, 0.4]] * st.shape[1], index=st.columns, columns=["A", "B"])
        frac.to_csv(f"{kwargs['out_dir']}/{kwargs['out_prefix']}_spot_celltype_frac.txt", sep="\t")

    monkeypatch.setattr(da, "_run_stride_deconvolve", fake_deconvolve)
    ref, st = _inputs(tmp_path)
    da.run_stride_deconvolution_adapter(spatial_h5ad=st, reference_h5ad=ref, out_dir=tmp_path / "out",
                                        max_spots=0, max_reference_cells=0, max_genes=0, label_column="celltype_final")
    return seen


def test_benchmark_path_hands_stride_the_full_matrices_and_lets_it_pick_markers(monkeypatch, tmp_path):
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_STRIDE_GENE_USE", "default")
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_STRIDE_FULL_GENES", "1")
    seen = _run(monkeypatch, tmp_path)
    assert seen["gene_use"] is None
    assert "REF_ONLY" in seen["sc_genes"] and "ST_ONLY" in seen["st_genes"]


def test_deploy_default_is_unchanged(monkeypatch, tmp_path):
    monkeypatch.delenv("SPATIAL_EXPLORER_DECONV_STRIDE_GENE_USE", raising=False)
    monkeypatch.delenv("SPATIAL_EXPLORER_DECONV_STRIDE_FULL_GENES", raising=False)
    seen = _run(monkeypatch, tmp_path)
    assert seen["gene_use"] == "All"
    assert "REF_ONLY" not in seen["sc_genes"] and "ST_ONLY" not in seen["st_genes"]


def test_benchmark_env_sets_both(monkeypatch):
    import run_agent

    for key in ("SPATIAL_EXPLORER_DECONV_STRIDE_GENE_USE", "SPATIAL_EXPLORER_DECONV_STRIDE_FULL_GENES"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(run_agent.os, "environ", dict(run_agent.os.environ))
    run_agent.apply_benchmark_env()
    assert run_agent.os.environ["SPATIAL_EXPLORER_DECONV_STRIDE_GENE_USE"] == "default"
    assert run_agent.os.environ["SPATIAL_EXPLORER_DECONV_STRIDE_FULL_GENES"] == "1"


def test_stride_coherence_workers_are_capped_and_the_score_is_unchanged(monkeypatch):
    from gensim.corpora.dictionary import Dictionary
    from gensim.models import LdaModel
    from gensim.models.coherencemodel import CoherenceModel

    monkeypatch.setattr(CoherenceModel, "__init__", CoherenceModel.__init__)   # restored after the test
    texts = [["a", "b", "c"], ["a", "b"], ["c", "d", "e"], ["d", "e"], ["a", "e"], ["b", "c", "d"]] * 5
    dictionary = Dictionary(texts)
    corpus = [dictionary.doc2bow(t) for t in texts]
    lda = LdaModel(corpus=corpus, num_topics=2, id2word=dictionary, random_state=0)
    single = CoherenceModel(model=lda, corpus=corpus, texts=texts, coherence="c_v", processes=1).get_coherence()

    monkeypatch.setenv("SPATIAL_EXPLORER_STRIDE_COHERENCE_PROCESSES", "3")
    da._limit_gensim_coherence_processes()
    capped = CoherenceModel(model=lda, corpus=corpus, texts=texts, coherence="c_v")   # STRIDE passes no processes
    assert capped.processes == 3
    assert CoherenceModel(model=lda, corpus=corpus, texts=texts, coherence="c_v", processes=2).processes == 2
    assert capped.get_coherence() == pytest.approx(single, abs=1e-12)


def test_numeric_reference_cell_ids_reach_stride_as_strings_that_pandas_keeps(monkeypatch, tmp_path):
    """STRIDE's MarkerFind re-reads sc_celltype.txt with index_col=0; numeric IDs would come back as integers."""
    rng = np.random.default_rng(1)
    ref = ad.AnnData(rng.poisson(3, size=(6, 4)).astype(float),
                     obs=pd.DataFrame({"celltype_final": ["A"] * 3 + ["B"] * 3}, index=[str(i) for i in range(1, 7)]),
                     var=pd.DataFrame(index=[f"G{i}" for i in range(4)]))
    st = ad.AnnData(rng.poisson(3, size=(3, 4)).astype(float), obs=pd.DataFrame(index=["1", "2", "3"]),
                    var=pd.DataFrame(index=[f"G{i}" for i in range(4)]))
    ref.write_h5ad(tmp_path / "ref.h5ad")
    st.write_h5ad(tmp_path / "st.h5ad")
    seen = {}

    def fake_deconvolve(**kwargs):
        sc = pd.read_csv(kwargs["sc_count_file"], sep="\t", index_col=0)
        anno = pd.read_csv(kwargs["sc_anno_file"], sep="\t", header=None, index_col=0)   # as MarkerFind reads it
        seen["lookup"] = anno.loc[sc.columns, 1].tolist()                                  # MarkerFind's .loc
        frac = pd.DataFrame([[0.5, 0.5]] * 3, index=["1", "2", "3"], columns=["A", "B"])
        frac.to_csv(f"{kwargs['out_dir']}/{kwargs['out_prefix']}_spot_celltype_frac.txt", sep="\t")

    monkeypatch.setattr(da, "_run_stride_deconvolve", fake_deconvolve)
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_STRIDE_GENE_USE", "default")
    res = da.run_stride_deconvolution_adapter(spatial_h5ad=tmp_path / "st.h5ad", reference_h5ad=tmp_path / "ref.h5ad",
                                              out_dir=tmp_path / "out", max_spots=0, max_reference_cells=0, max_genes=0,
                                              label_column="celltype_final")
    assert seen["lookup"] == ["A"] * 3 + ["B"] * 3
    out = pd.read_csv(tmp_path / "out" / "deconvolution_result.v1.csv", index_col=0)
    assert [str(i) for i in out.index] == ["1", "2", "3"]          # spot names are untouched


def test_stride_cv_coherence_is_skipped_and_u_mass_is_kept(monkeypatch):
    """STRIDE selects by its accuracy columns only; c_v is written to Model_selection.txt and never used."""
    import math

    from gensim.corpora.dictionary import Dictionary
    from gensim.models import LdaModel
    from gensim.models.coherencemodel import CoherenceModel

    monkeypatch.setattr(CoherenceModel, "get_coherence", CoherenceModel.get_coherence)   # restored after the test
    texts = [["a", "b", "c"], ["a", "b"], ["c", "d", "e"], ["d", "e"]] * 5
    dictionary = Dictionary(texts)
    corpus = [dictionary.doc2bow(t) for t in texts]
    lda = LdaModel(corpus=corpus, num_topics=2, id2word=dictionary, random_state=0)
    umass_before = CoherenceModel(model=lda, corpus=corpus, coherence="u_mass").get_coherence()

    monkeypatch.delenv("SPATIAL_EXPLORER_STRIDE_CV_COHERENCE", raising=False)
    da._skip_stride_cv_coherence()
    assert math.isnan(CoherenceModel(model=lda, corpus=corpus, texts=texts, coherence="c_v").get_coherence())
    assert CoherenceModel(model=lda, corpus=corpus, coherence="u_mass").get_coherence() == pytest.approx(umass_before)


def test_stride_model_selection_ignores_the_coherence_columns():
    """Guard for the skip above: ModelSelect's choice comes from columns 4..8 (the accuracies) of metrics_df."""
    import inspect
    import sys

    sys.path.insert(0, str(da.DEFAULT_STRIDE_SOURCE_ROOT))
    try:
        from STRIDE import ModelTrain
    finally:
        sys.path.remove(str(da.DEFAULT_STRIDE_SOURCE_ROOT))
    import re

    select = inspect.getsource(ModelTrain.ModelSelect)
    assert "metrics_df.iloc[:, range(4,9)].mean(0).idxmax()" in select
    build = inspect.getsource(ModelTrain.ModelEvaluate)          # the metrics_df column order STRIDE builds
    cols = re.findall(r'"(\w+)":', build[build.index("pd.DataFrame({"):])[:9]
    assert cols[:4] == ["Topic", "umass_coherence", "cv_coherence", "nmi"]
    assert all(c.endswith("_accuracy") for c in cols[4:9])
