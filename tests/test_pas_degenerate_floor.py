"""TDD — OPT-17: blind PAS selector must not reward a degenerate single-domain collapse.

Bug (Run-1 seqFISH+): GraphST collapsed all spots into 1 domain; PAS=0 is the
mathematical minimum for a 1-domain partition (no spatially-discordant neighbours), so
pas_biology_select's min() PICKED the collapse and it was headlined 'high confidence'.
Fix: exclude trivial partitions (n_domains <= 1) from selection when a non-degenerate
candidate exists. Lowest legitimate K in the suite is 4, so a floor of 2 has no
false-positive risk on real low-K datasets.
"""
from spatial_explorer.agent_runtime.biology_markers import pas_biology_select


def test_excludes_degenerate_single_domain_collapse():
    cols = ["graphst_domains", "stagate_domains"]
    col_pas = {"graphst_domains": 0.0, "stagate_domains": 0.06}  # collapse has the (fake) best PAS
    col_n_domains = {"graphst_domains": 1, "stagate_domains": 7}
    chosen, basis = pas_biology_select(cols, col_pas, None, col_n_domains=col_n_domains)
    assert chosen == "stagate_domains", "must not pick the degenerate 1-domain collapse despite PAS=0"
    assert basis == "blind_pas"


def test_keeps_legitimate_low_k_candidate():
    cols = ["a", "b"]
    col_pas = {"a": 0.05, "b": 0.09}
    col_n_domains = {"a": 4, "b": 7}  # K=4 is legitimate, must not be excluded
    chosen, _ = pas_biology_select(cols, col_pas, None, col_n_domains=col_n_domains)
    assert chosen == "a"


def test_all_degenerate_falls_back_without_crashing():
    cols = ["a", "b"]
    chosen, basis = pas_biology_select(
        cols, {"a": 0.0, "b": 0.0}, None, col_n_domains={"a": 1, "b": 1}
    )
    assert chosen in cols and basis == "blind_pas"


def test_backward_compatible_without_n_domains():
    chosen, basis = pas_biology_select(["a", "b"], {"a": 0.02, "b": 0.05}, None)
    assert chosen == "a" and basis == "blind_pas"
