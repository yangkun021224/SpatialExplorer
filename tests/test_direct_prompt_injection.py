"""Unit tests for code_template_notes injection into Direct prompt tool cards (Task 4.1-b).

Verifies _format_tool_card_full renders the paper-adaptation guidance block
from tools.json::code_template_notes after the code skeleton (Option A layout),
so the LLM sees both the template and its ADAPTABLE / DO NOT CHANGE / PITFALLS
sections.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from spatial_explorer.agents.analyst_agent import AnalystAgent


def _make_agent() -> AnalystAgent:
    """Construct AnalystAgent without running __init__ (avoids LLM / kernel deps)."""
    return AnalystAgent.__new__(AnalystAgent)


def test_notes_present():
    """Tool with code_template + code_template_notes → card contains both, code precedes notes."""
    tool = {
        "id": "fake_tool",
        "name": "FakeTool",
        "tier": "A",
        "publication": "Fake et al. 2025",
        "input_format": "AnnData",
        "output_format": "adata.obs",
        "gpu_required": False,
        "trigger_conditions": ["test condition"],
        "anti_conditions": ["bad condition"],
        "code_template": "import fake_tool\nfake_tool.run(adata, param='x')\n# more code to exceed 50 chars threshold",
        "code_template_notes": "ADAPTABLE PARAMETERS:\n  - param: tune per dataset\nDO NOT CHANGE:\n  - random_seed\nKNOWN PITFALLS:\n  - watch out for memory",
    }
    card = _make_agent()._format_tool_card_full(tool)

    assert "- Code template:" in card
    assert "import fake_tool" in card
    assert "**Template adaptation guidance:**" in card
    assert "ADAPTABLE PARAMETERS" in card
    assert "DO NOT CHANGE" in card
    assert "KNOWN PITFALLS" in card

    idx_code = card.find("- Code template:")
    idx_notes = card.find("**Template adaptation guidance:**")
    assert idx_code >= 0 and idx_notes >= 0
    assert idx_code < idx_notes, "code skeleton must precede notes (Option A layout)"


def test_notes_absent():
    """Tool with code_template but no code_template_notes key → no guidance section."""
    tool = {
        "id": "fake_no_notes",
        "name": "FakeNoNotes",
        "tier": "B",
        "publication": "N/A",
        "trigger_conditions": [],
        "anti_conditions": [],
        "code_template": "import foo\nfoo.bar(adata)\n# padding to exceed 50 chars threshold for injection",
    }
    card = _make_agent()._format_tool_card_full(tool)

    assert "- Code template:" in card
    assert "import foo" in card
    assert "**Template adaptation guidance:**" not in card


def test_notes_empty_string():
    """Tool with empty-string code_template_notes → no guidance section rendered."""
    tool = {
        "id": "fake_empty_notes",
        "name": "FakeEmpty",
        "tier": "C",
        "publication": "N/A",
        "trigger_conditions": [],
        "anti_conditions": [],
        "code_template": "import bar\nbar.run(adata)\n# enough chars to pass the 50 threshold gate",
        "code_template_notes": "",
    }
    card = _make_agent()._format_tool_card_full(tool)

    assert "- Code template:" in card
    assert "**Template adaptation guidance:**" not in card


# ----------------------------------------------------------------------
# P0-3: n_classes hint + spatial coherence refinement tests
# ----------------------------------------------------------------------
class _StubHypGen:
    adata_summary = "mouse brain Visium, 2695 spots, 32285 genes"


class _StubExecutor:
    output_dir = "/tmp/out"
    h5ad_path = "/tmp/out/data/adata_cache.h5ad"


def _make_agent_for_prompt():
    """Build an AnalystAgent with the minimum attrs for _build_direct_prompt."""
    agent = AnalystAgent.__new__(AnalystAgent)
    agent.hypothesis_generator = _StubHypGen()
    agent.executor = _StubExecutor()
    agent.tool_selector = None
    return agent


def _make_step(category="spatial_domain_detection", tools=None):
    from spatial_explorer.agents.planner_agent import AnalysisStep
    return AnalysisStep(
        scale_name="Detect domains",
        scale_goal="Detect spatial domains and save adata.obs column.",
        skill_name="Spatial Domain Detection",
        skill_category=category,
        selected_tools=list(tools or ["banksy"]),
    )


def test_n_clusters_hint_injected():
    agent = _make_agent_for_prompt()
    step = _make_step()
    prompt = agent._build_direct_prompt(
        step, past_analyses="",
        domain_context={"n_classes": 7, "produced_columns": []},
    )
    assert "EXPECTED N_CLUSTERS (from scout): 7" in prompt
    # Hint should note where to apply it (k for clustering)
    assert "primary k" in prompt


def test_n_clusters_hint_absent_without_context():
    agent = _make_agent_for_prompt()
    step = _make_step()
    prompt = agent._build_direct_prompt(
        step, past_analyses="",
        domain_context={"produced_columns": []},
    )
    assert "EXPECTED N_CLUSTERS" not in prompt


def test_n_clusters_hint_skipped_when_none():
    agent = _make_agent_for_prompt()
    step = _make_step()
    prompt = agent._build_direct_prompt(
        step, past_analyses="",
        domain_context={"n_classes": None, "produced_columns": []},
    )
    # n_classes=None should be ignored (orchestrator already guards against
    # this, but the prompt builder stays defensive).
    assert "EXPECTED N_CLUSTERS" not in prompt


def test_spatial_coherence_block_present_for_domain_detection():
    agent = _make_agent_for_prompt()
    step = _make_step(category="spatial_domain_detection")
    prompt = agent._build_direct_prompt(step, past_analyses="")
    assert "SPATIAL COHERENCE REFINEMENT" in prompt
    assert "KNN majority voting" in prompt
    assert "REFINEMENT_APPLIED" in prompt


def test_spatial_coherence_block_present_for_cell_type_annotation():
    agent = _make_agent_for_prompt()
    step = _make_step(category="cell_type_annotation")
    prompt = agent._build_direct_prompt(step, past_analyses="")
    assert "SPATIAL COHERENCE REFINEMENT" in prompt


def test_spatial_coherence_block_absent_for_qc_category():
    agent = _make_agent_for_prompt()
    step = _make_step(category="quality_control")
    prompt = agent._build_direct_prompt(step, past_analyses="")
    assert "SPATIAL COHERENCE REFINEMENT" not in prompt


def test_spatial_coherence_block_absent_for_svg_category():
    agent = _make_agent_for_prompt()
    step = _make_step(category="spatial_variable_genes")
    prompt = agent._build_direct_prompt(step, past_analyses="")
    # SVG analysis produces gene-level stats, not per-spot labels → skip
    assert "SPATIAL COHERENCE REFINEMENT" not in prompt


def test_deterministic_seed_block_always_present():
    """Reproducibility: every direct prompt must include the seed requirement.

    Bit-exact strict replay depends on the analyst threading explicit seeds
    into every stochastic call. The setup cell seeds the global RNG, but
    GraphST / STAGATE / BANKSY re-seed internally — so the prompt names
    each library's seed kwarg.
    """
    agent = _make_agent_for_prompt()
    step = _make_step()
    prompt = agent._build_direct_prompt(step, past_analyses="")
    assert "DETERMINISTIC SEED REQUIREMENT" in prompt
    # Per-API seed kwargs are spelled out so the LLM can't guess wrong.
    for needle in (
        "sc.tl.leiden(adata, random_state=42",
        "sklearn.cluster.KMeans(..., random_state=42)",
        "GraphST.GraphST(adata, random_seed=42",
        "STAGATE_pyG.train_STAGATE(adata, random_seed=42",
        "run_banksy(..., seed=42)",
    ):
        assert needle in prompt, f"missing seed guidance: {needle!r}"


def test_seed_value_42_is_mandatory():
    """Replay drift root cause: LLM picked random_state=1234 for BANKSY leiden.

    The prompt now forbids any seed value other than 42 because strict
    replay verifies the seed kwarg matches across runs.
    """
    agent = _make_agent_for_prompt()
    step = _make_step()
    prompt = agent._build_direct_prompt(step, past_analyses="")
    assert "FORBIDDEN: using ANY seed value other than `42`" in prompt
    assert "random_state=1234" in prompt  # named as a forbidden example
    assert "literal `42` MUST appear in every seed kwarg" in prompt


def test_seed_block_present_for_non_spatial_categories():
    """Seed requirement applies to every step, not only spatial_domain_detection.

    QC / SVG / cell-type annotation also have stochastic substeps
    (sc.pp.pca, sc.tl.umap) whose output drift breaks replay just as
    badly as a GraphST seed drift.
    """
    agent = _make_agent_for_prompt()
    for category in ("quality_control", "spatial_variable_genes",
                     "cell_type_annotation"):
        step = _make_step(category=category, tools=["scanpy"])
        prompt = agent._build_direct_prompt(step, past_analyses="")
        assert "DETERMINISTIC SEED REQUIREMENT" in prompt, (
            f"seed block missing for category={category}"
        )


def test_direct_prompt_adds_non_sdd_evidence_contracts():
    agent = _make_agent_for_prompt()
    expected = {
        "quality_control": "QC_EVIDENCE",
        "preprocessing": "QC_EVIDENCE",
        "cell_type_annotation": "CELLTYPE_EVIDENCE",
        "differential_expression": "DE_EVIDENCE",
        "cell_communication": "COMMUNICATION_EVIDENCE",
        "spatial_variable_genes": "SVG_EVIDENCE",
        "pathway_enrichment": "PATHWAY_EVIDENCE",
        "batch_integration": "BATCH_EVIDENCE",
    }

    for category, token in expected.items():
        step = _make_step(category=category, tools=["scanpy"])
        prompt = agent._build_direct_prompt(step, past_analyses="")
        assert token in prompt, f"missing {token} for {category}"


def test_non_sdd_direct_overrides_are_local_templates():
    from spatial_explorer.agents.analyst_agent import AnalystAgent

    qc_step = _make_step(category="quality_control")
    preprocessing_step = _make_step(category="preprocessing")
    celltype_step = _make_step(category="cell_type_annotation")
    communication_step = _make_step(category="cell_communication")
    svg_step = _make_step(category="spatial_variable_genes")
    de_step = _make_step(category="differential_expression")
    pathway_step = _make_step(category="pathway_enrichment")
    batch_step = _make_step(category="batch_integration")

    qc_code = AnalystAgent._verified_direct_code_override(qc_step)
    preprocessing_code = AnalystAgent._verified_direct_code_override(preprocessing_step)
    celltype_code = AnalystAgent._verified_direct_code_override(
        celltype_step,
        domain_context={"latest_domain_col": "stagate_domains"},
    )
    communication_code = AnalystAgent._verified_direct_code_override(
        communication_step,
        domain_context={"latest_domain_col": "stagate_domains"},
    )
    svg_code = AnalystAgent._verified_direct_code_override(
        svg_step,
        domain_context={"latest_domain_col": "stagate_domains"},
    )
    de_code = AnalystAgent._verified_direct_code_override(
        de_step,
        domain_context={"latest_domain_col": "stagate_domains"},
    )
    pathway_code = AnalystAgent._verified_direct_code_override(
        pathway_step,
        domain_context={"latest_domain_col": "stagate_domains"},
    )
    batch_code = AnalystAgent._verified_direct_code_override(batch_step)

    assert qc_code is not None
    assert "QC_EVIDENCE" in qc_code
    assert "qc_preprocessing_summary.csv" in qc_code
    assert "normalized_log1p" in qc_code

    assert preprocessing_code is not None
    assert "QC_EVIDENCE" in preprocessing_code
    assert "layers['counts']" in preprocessing_code

    assert celltype_code is not None
    assert "CELLTYPE_EVIDENCE" in celltype_code
    assert "celltype_proxy_labels" in celltype_code
    assert "stagate_domains" in celltype_code
    assert "_FORBIDDEN_GROUPBY" in celltype_code

    assert communication_code is not None
    assert "COMMUNICATION_EVIDENCE" in communication_code
    assert "inter_domain_spatial_contacts.csv" in communication_code
    assert "cKDTree" in communication_code
    assert "stagate_domains" in communication_code
    assert "_FORBIDDEN_GROUPBY" in communication_code

    assert svg_code is not None
    assert "SVG_EVIDENCE" in svg_code
    assert "spatial_variable_genes.csv" in svg_code
    assert "cKDTree" in svg_code
    assert "moran_i" in svg_code

    assert de_code is not None
    assert "DE_EVIDENCE" in de_code
    assert "rank_genes_groups" in de_code
    assert "stagate_domains" in de_code
    assert "_FORBIDDEN_GROUPBY" in de_code

    assert pathway_code is not None
    assert "PATHWAY_EVIDENCE" in pathway_code
    assert "marker_enrichment_fallback" in pathway_code
    assert "stagate_domains" in pathway_code
    assert "_FORBIDDEN_GROUPBY" in pathway_code

    assert batch_code is not None
    assert "BATCH_EVIDENCE" in batch_code
    assert "X_pca_harmony" in batch_code
    assert "batch_integration_summary.csv" in batch_code


def test_real_graphst_from_registry():
    """Real tools.json → graphst card exhibits full paper-accurate guidance."""
    registry_path = (
        Path(__file__).resolve().parent.parent
        / "src" / "spatial_explorer" / "tool_registry" / "tools.json"
    )
    with registry_path.open(encoding="utf-8") as f:
        data = json.load(f)
    graphst = next(t for t in data["tools"] if t["id"] == "graphst")

    card = _make_agent()._format_tool_card_full(graphst)

    assert "GraphST paper-accurate template" in card or "GraphST" in card
    assert "normalize_total" in card
    assert "ADAPTABLE PARAMETERS" in card
    assert "DO NOT CHANGE" in card
    assert "KNOWN PITFALLS" in card
    assert "**Template adaptation guidance:**" in card
    assert len(card) > 3500


def test_real_graphst_card_uses_subprocess_mclust_bridge():
    """GraphST direct prompt must avoid the broken rpy2 mclust path.

    The DLPFC overnight run fell back to GraphST+leiden because
    GraphST.utils.mclust_R raises a rpy2 DeprecationWarning in this venv.
    The baseline path uses mclust_via_subprocess through r_spatial and
    reproduces the paper-faithful ARI.
    """
    registry_path = (
        Path(__file__).resolve().parent.parent
        / "src" / "spatial_explorer" / "tool_registry" / "tools.json"
    )
    with registry_path.open(encoding="utf-8") as f:
        data = json.load(f)
    graphst = next(t for t in data["tools"] if t["id"] == "graphst")

    card = _make_agent()._format_tool_card_full(graphst)

    assert "mclust_via_subprocess" in card
    assert "r_spatial" in card
    assert "PCA(n_components=20" in card
    assert "refine_label" in card
    assert "GraphST+leiden" not in card


def test_real_graphst_card_does_not_discourage_single_slice_dlpfc():
    """Single-slice DLPFC must not be treated as a GraphST anti-condition.

    The verified DLPFC baseline matrix has GraphST as the strongest
    single-slice method, so the registry must not push the plan reviewer
    to remove it before empirical comparison.
    """
    registry_path = (
        Path(__file__).resolve().parent.parent
        / "src" / "spatial_explorer" / "tool_registry" / "tools.json"
    )
    with registry_path.open(encoding="utf-8") as f:
        data = json.load(f)
    graphst = next(t for t in data["tools"] if t["id"] == "graphst")

    anti_text = " ".join(graphst.get("anti_conditions", [])).lower()
    card = _make_agent()._format_tool_card_full(graphst).lower()

    assert "single-sample analysis only" not in anti_text
    assert "single-sample analysis only" not in card
    assert "compare empirically" in card


def test_graphst_runtime_template_does_not_expm1_raw_count_x():
    """DLPFC cache stores raw counts in .X without adata.raw/counts layer.

    The runtime GraphST template must mirror the standalone baseline runner:
    use integer/non-negative .X as raw counts, and only use expm1 for data that
    actually looks log-normalized.
    """
    code = AnalystAgent._runtime_code_template_override("graphst", "")

    assert "def _looks_like_raw_counts" in code
    assert "if _looks_like_raw_counts(adata.X):" in code
    assert "adata_gst = adata.copy()" in code
    assert "np.expm1" in code
    assert code.index("if _looks_like_raw_counts(adata.X):") < code.index("np.expm1")
    assert "raw counts found in adata.X" in code


def test_graphst_direct_override_supplies_verified_code():
    """GraphST SDD should use verified local code instead of long LLM codegen."""
    step = _make_step(tools=["graphst", "adept", "novae"])
    code = AnalystAgent._verified_direct_code_override(
        step,
        domain_context={"n_classes": 7},
    )

    assert code
    assert "GraphST paper-faithful local template" in code
    assert "mclust_via_subprocess" in code
    assert "graphst_domains" in code
    assert "n_clusters = 7" in code


def test_novae_direct_override_supplies_single_tool_code():
    """Explicit Novae SDD should avoid unrelated extra templates."""
    step = _make_step(tools=["novae", "banksy"])
    step.scale_name = "Spatial Domain Detection with Novae"
    step.scale_goal = "Detect spatial domains with Novae."
    code = AnalystAgent._verified_direct_code_override(
        step,
        domain_context={"n_classes": 17},
    )

    assert code
    assert "Novae zero-shot local template" in code
    assert "novae.spatial_neighbors(adata)" in code
    assert "compute_representations(adata, zero_shot=True" in code
    assert "novae_domains" in code
    assert "n_domains = 17" in code
    assert "import banksy" not in code.lower()
    assert "banksy_domains" not in code.lower()


def test_generic_direct_override_uses_selected_tool_order():
    # BASS has a verified template since the 09-25 pool decision, so the planner's first two
    # runnable picks are bass and novae; banksy is past the generic cap of two.
    step = _make_step(tools=["bass", "novae", "banksy", "spaceflow"])
    code = AnalystAgent._verified_direct_code_override(
        step,
        domain_context={"n_classes": 17},
    )

    assert code
    assert "BASS paper-faithful local template" in code
    assert "Novae zero-shot local template" in code
    assert "DIRECT_TOOL_START: bass" in code
    assert "DIRECT_TOOL_START: novae" in code
    assert "DIRECT_TOOL_START: banksy" not in code


def test_generic_direct_override_keeps_selected_order_for_sdmbench_like_steps():
    step = _make_step(tools=["stagate", "sedr", "ccst", "graphst", "adept"])
    code = AnalystAgent._verified_direct_code_override(
        step,
        domain_context={"n_classes": 7},
    )

    assert code
    assert "STAGATE paper-faithful local template" in code
    assert "GraphST paper-faithful local template" in code
    assert "DIRECT_TOOL_START: stagate" in code
    assert "DIRECT_TOOL_START: graphst" in code


def test_novae_direct_override_uses_mouse_checkpoint_from_scout_species():
    from types import SimpleNamespace

    step = _make_step(tools=["novae"])
    step.scale_name = "Spatial Domain Detection with Novae"
    step.scale_goal = "Detect spatial domains with Novae."
    code = AnalystAgent._verified_direct_code_override(
        step,
        domain_context={"n_classes": 6, "species_guess": "mouse"},
        platform_context=SimpleNamespace(platform="starmap"),
    )

    assert code
    assert "_primary_ckpt = 'MICS-Lab/novae-mouse-0'" in code
    assert "_fallback_ckpt = 'MICS-Lab/novae-human-0'" in code


def test_explicit_graphst_mention_takes_precedence_over_novae():
    step = _make_step(tools=["novae", "graphst"])
    step.scale_name = "Spatial Domain Detection with GraphST"
    step.scale_goal = "Detect spatial domains with GraphST."
    code = AnalystAgent._verified_direct_code_override(
        step,
        domain_context={"n_classes": 7},
    )

    assert code
    assert "GraphST paper-faithful local template" in code
    assert "Novae zero-shot local template" not in code


def test_explicit_stagate_banksy_step_runs_both_verified_templates():
    step = _make_step(
        tools=["STAGATE_pyG", "BANKSY"],
    )
    step.scale_name = "Spatial Domain Detection with STAGATE + BANKSY"
    step.scale_goal = "Detect spatial domains with STAGATE and BANKSY."

    code = AnalystAgent._verified_direct_code_override(
        step,
        domain_context={"n_classes": 4},
    )

    assert code
    assert "STAGATE paper-faithful local template" in code
    assert "BANKSY paper-faithful local template" in code
    assert "REAL_TOOL_IMPORTED: stagate" in code
    assert "REAL_TOOL_IMPORTED: banksy" in code
    assert "n_clusters = 4" in code


def test_baseline_runner_direct_template_seeds_each_restart_with_the_seed_it_runs(monkeypatch, tmp_path):
    """Every restart seeds the shared runner RNGs with the seed it then passes to the tool.

    This pinned the literal ``_runner_set_seed(42)`` until the template moved to one run
    per restart seed; running the template is what shows the pairing still holds.
    """
    import sys
    import types

    import anndata as ad
    import numpy as np
    import pandas as pd

    calls = []
    common = types.ModuleType("baselines.runners._common")
    common.set_seed = lambda seed: calls.append(("set_seed", seed))
    runner = types.ModuleType("baselines.runners.banksy_runner")

    def fake_run(adata, n_clusters, seed):
        calls.append(("run", seed))
        adata.obs["banksy_domains"] = pd.Categorical([str(i % n_clusters) for i in range(adata.n_obs)])
        return "banksy_domains", "fake-banksy"

    runner.run = fake_run
    monkeypatch.setitem(sys.modules, "baselines.runners._common", common)
    monkeypatch.setitem(sys.modules, "baselines.runners.banksy_runner", runner)
    monkeypatch.setenv("SPATIAL_EXPLORER_GRAPHST_SEEDS", "3,5")

    code = AnalystAgent._verified_direct_code_override(
        _make_step(tools=["banksy"]),
        domain_context={"n_classes": 7},
    )
    n = 40
    adata = ad.AnnData(X=np.ones((n, 4)), obsm={"spatial": np.random.default_rng(0).random((n, 2))})
    exec(compile(code, "<banksy_direct_template>", "exec"),
         {"adata": adata, "output_h5ad_path": str(tmp_path / "out.h5ad")})

    assert calls == [("set_seed", 3), ("run", 3), ("set_seed", 5), ("run", 5)]


def test_baseline_runner_template_empties_each_restart_copy_even_when_something_holds_it(monkeypatch, tmp_path):
    """A restart's copy must give its memory back even if a library keeps the object reachable.

    On mosta_e105_cci each GraphST restart's AnnData stayed reachable after the template dropped
    its name, leaving ~1.7 GB of n x n matrices per restart; the runner template empties its copy
    the same way. The input AnnData is never the one emptied.
    """
    import sys
    import types

    import anndata as ad
    import numpy as np
    import pandas as pd

    held = []
    common = types.ModuleType("baselines.runners._common")
    common.set_seed = lambda seed: None
    runner = types.ModuleType("baselines.runners.banksy_runner")

    def fake_run(adata, n_clusters, seed):
        held.append(adata)                                  # the "something" that keeps it alive
        adata.obsm["big"] = np.ones((adata.n_obs, adata.n_obs))
        adata.layers["scratch"] = np.ones(adata.shape)
        adata.obs["banksy_domains"] = pd.Categorical([str(i % n_clusters) for i in range(adata.n_obs)])
        return "banksy_domains", "fake-banksy"

    runner.run = fake_run
    monkeypatch.setitem(sys.modules, "baselines.runners._common", common)
    monkeypatch.setitem(sys.modules, "baselines.runners.banksy_runner", runner)
    monkeypatch.setenv("SPATIAL_EXPLORER_GRAPHST_SEEDS", "3,5")

    code = AnalystAgent._verified_direct_code_override(
        _make_step(tools=["banksy"]),
        domain_context={"n_classes": 7},
    )
    n = 40
    adata = ad.AnnData(X=np.ones((n, 4)), obsm={"spatial": np.random.default_rng(0).random((n, 2))})
    ns = {"adata": adata, "output_h5ad_path": str(tmp_path / "out.h5ad")}
    exec(compile(code, "<banksy_direct_template>", "exec"), ns)

    assert len(held) == 2
    for copy in held:
        assert copy is not adata
        assert len(copy.obsm) == 0 and len(copy.layers) == 0 and copy.X is None
    assert np.asarray(adata.X).sum() == n * 4
    assert "banksy_domains" in ns["adata"].obs.columns


def test_adept_direct_override_uses_isolated_legacy_pyg_worker():
    step = _make_step(tools=["adept"])
    step.scale_name = "Spatial Domain Detection with ADEPT"
    step.scale_goal = "Detect spatial domains with ADEPT."

    code = AnalystAgent._verified_direct_code_override(
        step,
        domain_context={"n_classes": 7},
    )

    assert code
    assert "ADEPT paper-faithful isolated runner template" in code
    assert "conda" in code
    assert "legacy_pyg" in code
    assert "from baselines.runners.adept_runner import run as _run_adept" in code
    assert "_run_adept(adata_worker, n_clusters=__N_CLUSTERS__, seed=42)" in code
    assert "_worker.replace('__N_CLUSTERS__', str(int(n_clusters)))" in code
    assert "n_clusters = 7" in code
    assert "adept_domains" in code
    assert "spatial_leiden_adept_fallback" not in code


def test_explicit_three_tool_sdd_step_is_capped_to_two_verified_templates():
    step = _make_step(
        tools=["novae", "stagate", "banksy"],
    )
    step.scale_name = "Spatial Domain Detection with Novae + STAGATE + BANKSY"
    step.scale_goal = "Detect spatial domains with Novae, STAGATE, and BANKSY."

    code = AnalystAgent._verified_direct_code_override(
        step,
        domain_context={"n_classes": 7},
    )

    assert code
    assert "Novae zero-shot local template" in code
    assert "STAGATE paper-faithful local template" in code
    assert "BANKSY paper-faithful local template" not in code
    assert "DIRECT_TOOL_START: novae" in code
    assert "DIRECT_TOOL_START: stagate" in code
    assert "DIRECT_TOOL_START: banksy" not in code


def test_direct_sdd_unsupported_plan_tools_fall_back_to_verified_platform_tools():
    class _Ctx:
        platform = "starmap"
        n_vars = 166

    # CCST and SpaceFlow still have no verified template here (BASS gained one on 09-25).
    step = _make_step(tools=["ccst", "spaceflow"])
    step.scale_name = "Spatial Domain Detection with CCST and SpaceFlow"
    step.scale_goal = "Run CCST and SpaceFlow as top DataScout tools."

    code = AnalystAgent._verified_direct_code_override(
        step,
        platform_context=_Ctx(),
    )

    assert code
    assert "DIRECT_TOOL_START: banksy" in code
    assert "DIRECT_TOOL_START: graphst" in code
    assert "ccst" not in code.lower()
    assert "spaceflow" not in code.lower()


def test_starmap_direct_override_prioritizes_verified_platform_pair_when_not_explicit():
    class _Ctx:
        platform = "starmap"
        n_vars = 1020

    step = _make_step(tools=["ccst", "bass", "spaceflow", "stagate", "graphst"])
    step.scale_name = "Spatial Domain Detection with DataScout-Compatible Methods"
    step.scale_goal = "Detect layered STARmap spatial domains."

    code = AnalystAgent._verified_direct_code_override(
        step,
        domain_context={"n_classes": 7},
        platform_context=_Ctx(),
    )

    assert code
    assert "DIRECT_TOOL_START: banksy" in code
    assert "DIRECT_TOOL_START: graphst" in code
    assert "DIRECT_TOOL_START: stagate" not in code


def test_visium_direct_override_prioritizes_graphst_stagate_when_not_explicit():
    class _Ctx:
        platform = "visium"
        n_vars = 33538

    step = _make_step(tools=["banksy", "stagate", "graphst"])
    step.scale_name = "Spatial Domain Detection"
    step.scale_goal = "Discover spatial domains and validate against morphology."

    tools = AnalystAgent._direct_tools_for_step(step, platform_context=_Ctx())

    assert tools == ["graphst", "stagate"]


def test_merfish_direct_override_prioritizes_banksy_cellcharter_when_not_explicit():
    class _Ctx:
        platform = "merfish"
        n_vars = 155

    step = _make_step(tools=["banksy", "stagate", "graphst", "novae"])
    step.scale_name = "Spatial Domain Detection"
    step.scale_goal = "Discover spatial domains and validate against morphology."

    tools = AnalystAgent._direct_tools_for_step(step, platform_context=_Ctx())

    # the hardcoded merfish fallback (no n_obs, so nothing is derived): novae until the 09-25 pool decision
    assert tools == ["banksy", "cellcharter"]


def test_direct_override_prioritizes_graphst_stagate_from_selected_tools():
    step = _make_step(tools=["banksy", "stagate", "graphst"])
    step.scale_name = "Spatial Domain Detection"
    step.scale_goal = "Discover spatial domains and validate against morphology."

    tools = AnalystAgent._direct_tools_for_step(step, platform_context=None)

    assert tools == ["graphst", "stagate"]


def test_multi_direct_tool_sequence_isolates_tool_adata_mutations():
    code = AnalystAgent._compose_verified_direct_tool_sequence([
        ("novae", "adata.X[:] = 0\nadata.obs['novae_domains'] = ['0'] * adata.n_obs"),
        ("banksy", "adata.obs['banksy_domains'] = ['1'] * adata.n_obs"),
    ])

    assert "_direct_base_adata = adata" in code
    # The ladder wrapper names the per-tool scratch before binding it, so the
    # copy is now spelled across two lines. The contract -- each tool runs on a
    # fresh copy of the base -- is unchanged, and is verified by execution in
    # tests/trace_st/test_tool_scratch_is_isolated.py rather than by substring.
    assert "_ladder_scratch = _direct_base_adata.copy()" in code
    assert "adata = _ladder_scratch" in code
    assert "_direct_base_adata.obs['novae_domains']" in code
    assert "_direct_base_adata.obs['banksy_domains']" in code
    # Same story as the copy above: the ladder wrapper sits inside the per-tool
    # try, so the restore is one level deeper than it used to be.
    assert "finally:\n        adata = _direct_base_adata" in code


def test_graphst_sdd_template_not_used_for_non_sdd_steps():
    step = _make_step(category="cell_type_annotation", tools=["graphst"])

    code = AnalystAgent._verified_direct_code_override(step)

    assert code is not None
    assert "celltype_proxy_labels" in code
    assert "GraphST paper-faithful local template" not in code


def test_real_stagate_card_uses_subprocess_mclust_bridge():
    """STAGATE direct prompt must use the same mclust bridge."""
    registry_path = (
        Path(__file__).resolve().parent.parent
        / "src" / "spatial_explorer" / "tool_registry" / "tools.json"
    )
    with registry_path.open(encoding="utf-8") as f:
        data = json.load(f)
    stagate = next(t for t in data["tools"] if t["id"] == "stagate")

    card = _make_agent()._format_tool_card_full(stagate)

    assert "mclust_via_subprocess" in card
    assert "r_spatial" in card
    assert "STAGATE_pyG.mclust_R(" not in card


def test_spatial_refinement_block_forbids_extra_graphst_smoothing():
    """GraphST already refines labels; generic KNN smoothing degrades parity."""
    agent = _make_agent_for_prompt()
    step = _make_step(category="spatial_domain_detection", tools=["graphst"])
    prompt = agent._build_direct_prompt(step, past_analyses="")

    assert "Do NOT apply generic KNN majority voting to `graphst_domains`" in prompt
