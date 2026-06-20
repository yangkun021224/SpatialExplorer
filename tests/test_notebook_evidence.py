"""main_notebook.ipynb is THE final report — its per-step evidence cell must carry the full
proof: all artifact files, key metrics, AND the literature references (which the report record
holds per-function but the notebook used to drop)."""
from spatial_explorer.agent_runtime.core8_figures import _validation_md


def _report():
    return {
        "functions": [{
            "function": "spatial_variable_genes",
            "gating_status": "ready", "route": "svg_topn_agent_contract",
            "confidence": "high", "confidence_reasons": ["step completed"],
            "metrics": {"n_genes": 500},
            "artifacts": ["csv/svg/sparkx.csv", "csv/svg/sparkx_result.v1.json"],
            "references": [
                {"title": "A spatially variable gene benchmark", "year": "2026",
                 "source": "PubMed", "url": "https://pubmed.ncbi.nlm.nih.gov/12345/"},
                {"title": "Second relevant paper", "year": "2025", "source": "PubMed"},
            ],
        }],
        "benchmark_metrics": [],
    }


def test_validation_cell_lists_all_proof_files():
    md = _validation_md("spatial_variable_genes", _report())
    assert "csv/svg/sparkx.csv" in md
    assert "csv/svg/sparkx_result.v1.json" in md   # NOT just the first artifact


def test_validation_cell_includes_key_metrics():
    md = _validation_md("spatial_variable_genes", _report())
    assert "n_genes=500" in md


def test_validation_cell_includes_literature_references():
    md = _validation_md("spatial_variable_genes", _report())
    assert "A spatially variable gene benchmark" in md   # literature written into the notebook
    assert "https://pubmed.ncbi.nlm.nih.gov/12345/" in md
    assert "Second relevant paper" in md
    assert "Literature" in md
