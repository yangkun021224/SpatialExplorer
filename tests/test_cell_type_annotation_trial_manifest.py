from scripts.build_cell_type_annotation_trial_manifest import build_manifest


def test_cell_type_annotation_trial_manifest_has_two_first_trials():
    manifest = build_manifest()

    assert manifest["schema_version"] == "cell_type_annotation_trial_manifest.v1"
    assert manifest["trial_count"] == 2
    by_id = {trial["trial_id"]: trial for trial in manifest["trials"]}
    assert "celltype_hypothalamic_slice1_accuracy" in by_id
    assert "celltype_retina_dv1_accuracy" in by_id
    assert by_id["celltype_hypothalamic_slice1_accuracy"]["truth_column"] == "celltype"
    assert by_id["celltype_retina_dv1_accuracy"]["primary_metric"] == "Accuracy"
    assert "celltypist" in by_id["celltype_retina_dv1_accuracy"]["available_now_tools"]
    assert "scanpy" in by_id["celltype_retina_dv1_accuracy"]["available_now_tools"]
    assert "seurat" in by_id["celltype_retina_dv1_accuracy"]["available_now_tools"]
    assert "sctype" in by_id["celltype_retina_dv1_accuracy"]["available_now_tools"]
    assert "sctype" not in by_id["celltype_retina_dv1_accuracy"]["pending_tools"]
    assert "spatialanno" in by_id["celltype_retina_dv1_accuracy"]["available_now_tools"]
    assert "spatialanno" not in by_id["celltype_retina_dv1_accuracy"]["pending_tools"]
    assert all(trial["validation"]["paths_ok"] for trial in manifest["trials"])
