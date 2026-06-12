from scripts.audit_function_resource_collection import build_manifest


def test_build_manifest_classifies_function_resource_roles(tmp_path):
    root = tmp_path / "Cell_Type_Annotation"
    (root / "tools").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "paper_information").mkdir()
    (root / "tools" / "tool-main.zip").write_bytes(b"tool")
    (root / "data" / "dataset.zip").write_bytes(b"data")
    (root / "paper_information" / "paper.pdf").write_bytes(b"pdf")
    (root / "README.md").write_text("notes", encoding="utf-8")
    out_csv = tmp_path / "manifest.csv"
    out_md = tmp_path / "audit.md"

    build_manifest(function_dirs=[root], out_csv=out_csv, out_md=out_md)

    csv_text = out_csv.read_text(encoding="utf-8")
    assert "tool_source" in csv_text
    assert "dataset_archive" in csv_text
    assert "paper_or_metric_evidence" in csv_text
    assert "documentation" in csv_text
    assert "Cell_Type_Annotation" in out_md.read_text(encoding="utf-8")
