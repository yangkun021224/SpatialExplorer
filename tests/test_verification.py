"""Phase F tests: SpatialFindingVerifier functionality."""
import pytest


def test_verifier_importable():
    """验证 SpatialFindingVerifier 可 import。"""
    from spatial_explorer.verification import SpatialFindingVerifier, VerificationReport

    v = SpatialFindingVerifier()
    assert v is not None
    assert v.max_retries == 2
    print("SpatialFindingVerifier import OK")


def test_verification_report_summary():
    """验证 VerificationReport.summary() 格式正确。"""
    from spatial_explorer.verification import VerificationReport

    report = VerificationReport(
        genes=["MOBP", "PCP4", "RORB"],
        enrichment=[{"name": "myelination"}, {"name": "ensheathment of neurons"}],
        pathways=[{"term": "KEGG_Neurodegeneration", "database": "KEGG_2021_Human"}],
        pubmed_summary="PMID: 12345\nTitle: Spatial analysis of cortex\nAbstract: ...",
    )
    summary = report.summary()
    assert "MOBP" in summary
    assert "myelination" in summary
    assert "KEGG_Neurodegeneration" in summary
    assert "PubMed" in summary
    print(f"Summary:\n{summary}")


def test_verification_report_empty():
    """验证空报告的 summary 不崩溃。"""
    from spatial_explorer.verification import VerificationReport

    report = VerificationReport(genes=["GENE1"], errors=["g:Profiler", "Enrichr", "PubMed"])
    summary = report.summary()
    assert "unavailable" in summary
    assert "Failed APIs" in summary
    print(f"Empty report summary:\n{summary}")


def test_parse_json_str():
    """验证 _parse_json_str 正确解析 GeneAgent 返回值。"""
    from spatial_explorer.verification import SpatialFindingVerifier

    # Normal JSON list
    result = SpatialFindingVerifier._parse_json_str('[{"name": "a"}, {"name": "b"}]')
    assert isinstance(result, list)
    assert len(result) == 2

    # Error string
    result = SpatialFindingVerifier._parse_json_str("Error: 404")
    assert result is None

    # Empty
    result = SpatialFindingVerifier._parse_json_str("")
    assert result is None

    print("_parse_json_str OK")


@pytest.mark.skipif(
    not pytest.importorskip("requests", reason="needs network"),
    reason="needs network",
)
def test_verifier_real_call():
    """实际调用 GeneAgent API（需要网络）。"""
    from spatial_explorer.verification import SpatialFindingVerifier

    v = SpatialFindingVerifier(max_retries=1, retry_delay=1.0)
    report = v.verify(["MOBP", "PCP4", "RORB"])

    has_any = (
        report.enrichment is not None
        or report.pathways is not None
        or report.pubmed_summary is not None
    )
    print(
        f"Results: enrichment={report.enrichment is not None}, "
        f"pathways={report.pathways is not None}, "
        f"pubmed={report.pubmed_summary is not None}"
    )
    print(f"Errors: {report.errors}")

    if not has_any:
        pytest.skip("All APIs failed (likely network issue)")

    print(report.summary())
