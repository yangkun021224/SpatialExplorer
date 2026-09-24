"""The reference signature export summarises only posterior means (memory), and gives the same signatures.

The default export also computes std / q05 / q95 over the whole (samples x cell types x genes) array;
np.quantile copies it, which pushed one benchmark run past 24 GB. Same samples -> same means.
"""

import anndata as ad
import numpy as np
import pandas as pd
import pytest

cell2location = pytest.importorskip("cell2location")


def _tiny_reference(seed=0, n_per_type=20, n_genes=40):
    rng = np.random.default_rng(seed)
    types = ["A", "B", "C"]
    profiles = rng.gamma(2.0, 2.0, size=(len(types), n_genes))
    labels = np.repeat(types, n_per_type)
    counts = np.vstack([rng.poisson(profiles[types.index(t)]) for t in labels]).astype(np.float32)
    a = ad.AnnData(counts, obs=pd.DataFrame({"cell_type": pd.Categorical(labels)},
                                            index=[f"c{i}" for i in range(len(labels))]),
                   var=pd.DataFrame(index=[f"g{j}" for j in range(n_genes)]))
    return a


def test_means_only_export_matches_the_full_export():
    import pyro
    import scvi
    from cell2location.models import RegressionModel

    from spatial_explorer.core5.deconvolution_adapters import (
        _export_reference_signature,
        _strip_cell2location_prefixes,
    )

    scvi.settings.seed = 0
    ref = _tiny_reference()
    RegressionModel.setup_anndata(ref, labels_key="cell_type")
    model = RegressionModel(ref)
    model.train(max_epochs=5, batch_size=60, train_size=1.0, accelerator="cpu",
                enable_progress_bar=False, logger=False)

    pyro.set_rng_seed(7)
    full = model.export_posterior(ref.copy(), sample_kwargs={"num_samples": 20, "batch_size": 60})
    want = full.varm["means_per_cluster_mu_fg"]
    want = want.loc[full.var_names.astype(str)].copy()
    want.columns = _strip_cell2location_prefixes(pd.Index(want.columns))

    pyro.set_rng_seed(7)
    _, got = _export_reference_signature(model, ref.copy(), num_samples=20, batch_size=60)

    assert list(got.columns) == list(want.columns) == ["A", "B", "C"]
    np.testing.assert_array_equal(got.to_numpy(), want.to_numpy())
