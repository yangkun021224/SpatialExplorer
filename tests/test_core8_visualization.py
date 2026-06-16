"""Phase 5: predictive-visualization prompt builder (deterministic)."""
from __future__ import annotations

from spatial_explorer.agent_runtime.core8_visualization import build_visualization_prompt


def test_prompt_grounded_and_has_disclaimer_caption():
    report = {
        "dataset_name": "zf10_embryo", "platform_guess": "stereo_seq",
        "functions": [
            {"function": "spatial_domain_detection", "tool_used": "graphst", "confidence": "high"},
            {"function": "cell_type_annotation", "tool_used": "stamapper", "confidence": "high"},
            {"function": "quality_control", "tool_used": "scrublet", "confidence": "high"},
        ],
    }
    p = build_visualization_prompt(report)
    assert "zf10_embryo" in p and "stereo_seq" in p
    assert "graphst" in p and "stamapper" in p   # grounded in actual tools
    assert "CONCEPTUAL ILLUSTRATION" in p          # honesty caption
    assert "SCHEMATIC" in p                         # not photorealistic
    assert "quality_control" not in p              # QC not drawn


def test_prompt_handles_empty_functions():
    p = build_visualization_prompt({"dataset_name": "x", "platform_guess": "y", "functions": []})
    assert "overall spatial tissue organization" in p
