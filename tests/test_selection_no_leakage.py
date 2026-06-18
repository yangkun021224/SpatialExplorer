"""Tier-2 blind selection (2026-06-18): tool scoring must NOT depend on the
dataset's identity (name/leaderboard_id) — that would be benchmark leakage and
would invalidate the "Agent autonomously selected the tool" claim.

Dataset-name priors (DATASET_PRIORS) and objective-keyed priors (OBJECTIVE_PRIORS)
are disabled by default; only dataset-independent BASE_PRIORS remain.
"""

from spatial_explorer.agent_runtime.selection_policy import _score_tool, BASE_PRIORS


def _item(leaderboard_id):
    return {
        "leaderboard_id": leaderboard_id,
        "function": "spatial_domain_detection",
        "target_summary": {"metrics": {"ari": {}}},
    }


def _score(item):
    return _score_tool(function_name="spatial_domain_detection", tool_id="graphst", item=item)


def test_blind_score_is_dataset_name_invariant(monkeypatch):
    monkeypatch.delenv("SE_ALLOW_SELECTION_LEAKAGE", raising=False)
    s_dlpfc, rat, _ = _score(_item("sdd_dlpfc_block_f"))
    s_other, _, _ = _score(_item("sdd_unseen_dataset_xyz"))
    assert s_dlpfc == s_other                       # no dataset-name leakage
    assert s_dlpfc == BASE_PRIORS["spatial_domain_detection"]["graphst"]  # only base prior
    assert any("blind_selection" in r for r in rat)


def test_leakage_flag_restores_old_behaviour(monkeypatch):
    monkeypatch.setenv("SE_ALLOW_SELECTION_LEAKAGE", "1")
    s_dlpfc, _, _ = _score(_item("sdd_dlpfc_block_f"))
    s_other, _, _ = _score(_item("sdd_unseen_dataset_xyz"))
    assert s_dlpfc > s_other  # dlpfc->graphst leakage returns when explicitly allowed
