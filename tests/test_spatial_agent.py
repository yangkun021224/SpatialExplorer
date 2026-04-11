"""Phase C 测试：验证 spatial prompt 文件和 SpatialAnalysisAgent 配置。"""
import os
from pathlib import Path

import pytest

PROMPT_DIR = Path(__file__).resolve().parent.parent / "src" / "spatial_explorer" / "prompts"


def test_prompt_files_exist():
    """验证 5 个覆盖版 prompt 文件都存在。"""
    expected = [
        "coding_guidelines.txt",
        "DeepResearch_Analyses.txt",
        "coding_system_prompt.txt",
        "deepresearch.txt",
        "first_draft.txt",
    ]
    for f in expected:
        path = PROMPT_DIR / f
        assert path.exists(), f"Missing prompt file: {f}"
    print(f"All {len(expected)} prompt files exist")


def test_coding_guidelines_has_spatial_toolkit():
    """验证 coding_guidelines.txt 包含 SpatialToolkit 使用指南。"""
    content = (PROMPT_DIR / "coding_guidelines.txt").read_text()
    assert "SpatialToolkit" in content, "Missing SpatialToolkit"
    assert "analyze_spatial_autocorr" in content, "Missing analyze_spatial_autocorr example"
    assert "compute_interaction_matrix" in content, "Missing compute_interaction_matrix"
    assert "compute_co_occurrence" in content, "Missing compute_co_occurrence"
    assert "receptor_ligand_analysis" in content, "Missing receptor_ligand_analysis"
    assert "compute_ripley" in content, "Missing compute_ripley"
    assert "squidpy" in content.lower(), "Missing squidpy mention"
    print("coding_guidelines.txt contains all 5 spatial toolkit function guides")


def test_deepresearch_has_spatial_section():
    """验证 DeepResearch_Analyses.txt 包含空间分析方法论。"""
    content = (PROMPT_DIR / "DeepResearch_Analyses.txt").read_text(encoding="utf-8")
    assert "Spatial Transcriptomics Analysis" in content
    assert "Moran" in content, "Missing Moran's I description"
    assert "Ligand-Receptor" in content, "Missing ligand-receptor section"
    assert "Ripley" in content, "Missing Ripley's statistics"
    assert "Co-occurrence" in content, "Missing co-occurrence section"
    print("DeepResearch_Analyses.txt contains spatial analysis methods")


def test_prompts_have_spatial_wording():
    """验证 3 个微调文件的措辞已扩展为包含 spatial。"""
    for fname in ["coding_system_prompt.txt", "first_draft.txt", "deepresearch.txt"]:
        content = (PROMPT_DIR / fname).read_text()
        assert "spatial" in content.lower(), f"{fname} missing 'spatial' wording"
    print("All 3 micro-adjusted files contain 'spatial' wording")


def test_coding_guidelines_placeholders_intact():
    """验证 coding_guidelines.txt 的占位符未被意外替换。"""
    content = (PROMPT_DIR / "coding_guidelines.txt").read_text()
    assert "{available_packages}" in content, "Placeholder {available_packages} missing"
    assert "{adata_path}" in content, "Placeholder {adata_path} missing"
    assert "{analyses_overview}" in content, "Placeholder {analyses_overview} missing"
    print("All 3 placeholders intact in coding_guidelines.txt")


def test_agent_module_importable():
    """验证 SpatialAnalysisAgent 类可以被 import。"""
    from spatial_explorer.agent import SpatialAnalysisAgent
    assert SpatialAnalysisAgent is not None
    assert issubclass(SpatialAnalysisAgent, object)
    print("SpatialAnalysisAgent importable")


def test_agent_spatial_packages_constant():
    """验证 SPATIAL_PACKAGES 常量包含 squidpy 和 spatial_explorer。"""
    from spatial_explorer.agent import SPATIAL_PACKAGES
    assert "squidpy" in SPATIAL_PACKAGES
    assert "spatial_explorer" in SPATIAL_PACKAGES
    assert "scanpy" in SPATIAL_PACKAGES
    print(f"SPATIAL_PACKAGES = {SPATIAL_PACKAGES}")


def test_tissue_priors_importable():
    """验证 tissue_priors 模块可用，包含 >=4 种组织类型。"""
    from spatial_explorer.tissue_priors import get_tissue_prior, TISSUE_PRIORS
    assert len(TISSUE_PRIORS) >= 4, f"Expected >=4 tissue types, got {len(TISSUE_PRIORS)}"

    dlpfc = get_tissue_prior("DLPFC")
    assert "L1" in dlpfc and "MOBP" in dlpfc, "DLPFC prior missing layer markers"

    lymph = get_tissue_prior("lymph_node")
    assert "follicle" in lymph.lower(), "lymph_node prior missing follicle"

    unknown = get_tissue_prior("unknown_tissue")
    assert "spatial transcriptomics" in unknown, "Fallback prior missing"

    print(f"tissue_priors OK: {len(TISSUE_PRIORS)} types + fallback")


def test_vlm_model_override_in_wrapper():
    """验证 LiteLLMOpenAIClient wrapper 存在 gpt-4o 拦截逻辑。"""
    from spatial_explorer.agent import LiteLLMOpenAIClient, _LiteLLMCompletions
    import inspect

    client = LiteLLMOpenAIClient()
    assert hasattr(client.chat.completions, "create")

    # Verify the create method source contains gpt-4o interception
    src = inspect.getsource(_LiteLLMCompletions.create)
    assert "gpt-4o" in src, "LiteLLMCompletions.create missing gpt-4o interception"
    print("LiteLLMOpenAIClient VLM model override verified")


def test_interp_results_has_spatial_guidance():
    """验证 interp_results.txt 覆盖版包含空间解读指引。"""
    content = (PROMPT_DIR / "interp_results.txt").read_text()
    assert "spatial" in content.lower(), "interp_results.txt missing spatial wording"
    assert "Moran" in content, "Missing Moran's I interpretation guide"
    assert "co-localization" in content.lower(), "Missing co-localization guidance"
    assert "{hypothesis}" in content, "Missing {hypothesis} placeholder"
    print("interp_results.txt spatial guidance OK")
