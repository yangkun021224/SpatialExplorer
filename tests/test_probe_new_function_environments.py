from scripts.probe_new_function_environments import build_probe


def test_build_probe_reports_expected_function_sections():
    payload = build_probe()

    assert payload["schema_version"] == "new_function_environment_status.v1"
    assert "Cell_Type_Annotation" in payload["python_modules"]
    assert "GRN" in payload["python_modules"]
    assert "Cell_Type_Annotation" in payload["r_packages"]
    assert "GRN" in payload["r_packages"]
    assert "celltypist" in payload["python_modules"]["Cell_Type_Annotation"]
    assert "pyscenic" in payload["python_modules"]["GRN"]
    assert "SingleR" in payload["r_packages"]["Cell_Type_Annotation"]
