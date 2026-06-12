from __future__ import annotations

import ast

from spatial_explorer.agents.analyst_agent import AnalystAgent
from spatial_explorer.agents.planner_agent import AnalysisStep


def test_cell_type_direct_override_uses_adapter_bridge_with_selected_order():
    step = AnalysisStep(
        scale_name="Cell Type Annotation",
        scale_goal="Annotate cell types using a reference atlas.",
        skill_name="Cell Type Annotation",
        skill_category="cell_type_annotation",
        selected_tools=["rctd", "singler", "celltypist"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_cell_type_adapter" in code
    assert "SPATIAL_EXPLORER_CELLTYPE_REFERENCE_H5AD" in code
    assert "_CELLTYPE_SELECTED_TOOLS = ['rctd', 'singler', 'celltypist']" in code
    assert "celltype_proxy_labels" in code


def test_cell_type_direct_override_can_route_scanpy_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Type Annotation",
        scale_goal="Annotate cell types using a reference atlas.",
        skill_name="Cell Type Annotation",
        skill_category="cell_type_annotation",
        selected_tools=["scanpy"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "_CELLTYPE_SELECTED_TOOLS = ['scanpy']" in code
    assert "_CELLTYPE_KNOWN_TOOLS" in code
    assert "'scanpy'" in code.split("_CELLTYPE_KNOWN_TOOLS", 1)[1].split("\\n", 1)[0]
    assert "run_cell_type_adapter" in code


def test_cell_type_direct_override_can_route_seurat_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Type Annotation",
        scale_goal="Annotate cell types using a Seurat reference transfer.",
        skill_name="Cell Type Annotation",
        skill_category="cell_type_annotation",
        selected_tools=["seurat"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "_CELLTYPE_SELECTED_TOOLS = ['seurat']" in code
    assert "_CELLTYPE_KNOWN_TOOLS" in code
    assert "'seurat'" in code.split("_CELLTYPE_KNOWN_TOOLS", 1)[1].split("\\n", 1)[0]
    assert "run_cell_type_adapter" in code


def test_cell_type_direct_override_can_route_sctype_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Type Annotation",
        scale_goal="Annotate cell types using scType marker scoring.",
        skill_name="Cell Type Annotation",
        skill_category="cell_type_annotation",
        selected_tools=["sctype"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "_CELLTYPE_SELECTED_TOOLS = ['sctype']" in code
    assert "_CELLTYPE_KNOWN_TOOLS" in code
    assert "'sctype'" in code.split("_CELLTYPE_KNOWN_TOOLS", 1)[1].split("\\n", 1)[0]
    assert "run_cell_type_adapter" in code


def test_cell_type_direct_override_can_route_spatialanno_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Type Annotation",
        scale_goal="Annotate cell types using SpatialAnno marker-derived scoring.",
        skill_name="Cell Type Annotation",
        skill_category="cell_type_annotation",
        selected_tools=["spatialanno"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "_CELLTYPE_SELECTED_TOOLS = ['spatialanno']" in code
    assert "_CELLTYPE_KNOWN_TOOLS" in code
    assert "'spatialanno'" in code.split("_CELLTYPE_KNOWN_TOOLS", 1)[1].split("\\n", 1)[0]
    assert "run_cell_type_adapter" in code


def test_cell_type_direct_override_can_route_celldex_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Type Annotation",
        scale_goal="Annotate cell types using a Celldex reference resource.",
        skill_name="Cell Type Annotation",
        skill_category="cell_type_annotation",
        selected_tools=["celldex"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "_CELLTYPE_SELECTED_TOOLS = ['celldex']" in code
    assert "_CELLTYPE_KNOWN_TOOLS" in code
    assert "'celldex'" in code.split("_CELLTYPE_KNOWN_TOOLS", 1)[1].split("\\n", 1)[0]
    assert "run_cell_type_adapter" in code


def test_cell_type_direct_override_can_route_celltrek_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Type Annotation",
        scale_goal="Map scRNA cells back to spatial coordinates using CellTrek.",
        skill_name="Cell Type Annotation",
        skill_category="cell_type_annotation",
        selected_tools=["celltrek"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "_CELLTYPE_SELECTED_TOOLS = ['celltrek']" in code
    assert "_CELLTYPE_KNOWN_TOOLS" in code
    assert "'celltrek'" in code.split("_CELLTYPE_KNOWN_TOOLS", 1)[1].split("\\n", 1)[0]
    assert "run_cell_type_adapter" in code
    assert "celltrek_coordinate_mapping" in code
    assert "not ST spot labels" in code


def test_cell_type_proxy_template_remains_valid_python():
    code = AnalystAgent._direct_cell_type_proxy_template("graphst_domains")

    ast.parse(code)
    assert "celltype_proxy_labels" in code
    assert "graphst_domains" in code
