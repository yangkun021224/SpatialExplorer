"""Every metric the Core8 report scores gets the paper targets the run passed in.

enrich_outputs_with_figures handed its targets to the SDD, CCI, deconvolution and SVG-simulation metrics but not
to the cell-type or SVG-downstream ones, so the hypothalamus cell-type rows showed no target although
run_agent supplied STAMapper's 0.863 (found in the 2026-09-29 rerun). Runs the real dispatcher with the figure
generators stubbed and every metric function recording what it was given."""
from __future__ import annotations

import numpy as np


def test_the_dispatcher_hands_its_targets_to_every_metric(tmp_path, monkeypatch):
    import anndata as ad
    import spatial_explorer.agent_runtime.core8_figures as figs

    (tmp_path / "data").mkdir()
    ad.AnnData(np.zeros((4, 2), dtype=np.float32)).write_h5ad(tmp_path / "data" / "adata_cache.h5ad")
    for name in ("generate_spatial_overview", "generate_qc_figures", "generate_svg_spatial_grid",
                 "generate_extra_figures", "generate_advanced_figures"):
        monkeypatch.setattr(figs, name, lambda *a, **k: [])
    seen = {}

    def recorder(name):
        def metric(*args, **kwargs):
            given = kwargs.get("targets", next((a for a in args if isinstance(a, dict)), None))
            seen[name] = given
            return [], []
        return metric

    for name in ("compute_sdd_metric_and_figures", "compute_svg_downstream_metric", "compute_celltype_metric",
                 "compute_cci_pathway_f1_metric", "compute_deconv_metric", "compute_svg_simulation_metric",
                 "compute_spatialbenchmarking_deconv_metric"):
        monkeypatch.setattr(figs, name, recorder(name))
    targets = {"Accuracy": (0.863, "STAMapper (paper, full 64k query)")}
    figs.enrich_outputs_with_figures(tmp_path, gt_col="celltype", targets=targets, run_vlm=False)
    assert seen, "no metric was dispatched"
    assert {name: given for name, given in seen.items() if given is not targets} == {}
    assert {"compute_celltype_metric", "compute_svg_downstream_metric"} <= set(seen)
