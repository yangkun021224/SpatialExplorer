"""TDD — OPT-5: CCI must group by the PREDICTED cell-type/domain column, never the GT label.

Bug (Run-1): the CCI template name-scanned obs for the first 'celltype'/'*_domain' column
and (taking no predicted-col argument) grabbed the GT (`original_domain` on DLPFC,
`celltype` on retina). Fix: prefer the agent-produced `preferred_groupby` (latest_celltype_col,
never GT); the fallback scan EXCLUDES GT-token columns (ground_truth/original_domain/_gt/
annotation/manual) but still allows a benchmark-GIVEN `cell_type` (IPMN/MOSTA CCI input).
"""
from spatial_explorer.core5.cci_adapters import select_cci_groupby_col


def test_prefers_predicted_groupby_over_gt_celltype():
    # retina: GT bare 'celltype' + prediction 'celltype_stamapper_labels'
    cols = ["celltype", "celltype_stamapper_labels", "graphst_domains"]
    assert select_cci_groupby_col(cols, preferred_groupby="celltype_stamapper_labels") == "celltype_stamapper_labels"


def test_excludes_gt_original_domain_uses_predicted_domain():
    # DLPFC: GT 'original_domain' + predicted 'graphst_domains'; no cell-type column
    cols = ["original_domain", "graphst_domains", "stagate_domains"]
    assert select_cci_groupby_col(cols, preferred_groupby="graphst_domains") == "graphst_domains"
    # even with no preferred col, must NOT grab GT original_domain
    assert select_cci_groupby_col(cols, preferred_groupby=None) in ("graphst_domains", "stagate_domains")


def test_benchmark_given_cell_type_is_used():
    # IPMN/MOSTA: cell_type IS the benchmark-given grouping (legit input, no prediction step)
    cols = ["cell_type", "graphst_domains"]
    assert select_cci_groupby_col(cols, preferred_groupby=None) == "cell_type"


def test_never_returns_a_gt_token_column():
    cols = ["ground_truth_domain", "annotation", "original_domain"]
    assert select_cci_groupby_col(cols, preferred_groupby=None) is None


def test_ignores_score_and_prob_columns():
    cols = ["celltype_score", "celltype_prob", "graphst_domains"]
    # score/prob are not label columns -> falls through to the predicted domain
    assert select_cci_groupby_col(cols, preferred_groupby=None) == "graphst_domains"


def test_fallback_prefers_prediction_suffix_over_bare_gt_celltype():
    # R2-F red-line: retina/hypo STAMapper benchmark GT is literally named 'celltype'; the
    # prediction is 'celltype_stamapper_labels'. With NO preferred threaded, the fallback must
    # prefer the prediction-suffixed col, NOT leak the bare GT 'celltype'.
    cols = ["celltype", "celltype_stamapper_labels", "banksy_domains"]
    assert select_cci_groupby_col(cols, preferred_groupby=None) == "celltype_stamapper_labels"
    # but a lone benchmark-given bare cell_type is still used (no prediction col present)
    assert select_cci_groupby_col(["cell_type", "graphst_domains"], preferred_groupby=None) == "cell_type"
