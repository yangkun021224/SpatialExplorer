from scripts.generate_tool_selection_report_dry_run import (
    CompactDataProfile,
    generate_tool_selection_report,
)


def _function_report(report, function):
    return next(r for r in report["function_reports"] if r["function"] == function)


def test_synthetic_visium_report_keeps_sdd_and_blocks_image_tools():
    profile = CompactDataProfile(
        dataset_id="synthetic_visium",
        has_spatial_coordinates=True,
        has_expression_matrix=True,
    )

    report = generate_tool_selection_report(
        profile,
        task_requests=["spatial_domain_detection", "svg_detection"],
    )

    assert report["schema_version"] == "tool_selection_report.dry_run.v1"
    assert report["dataset_id"] == "synthetic_visium"
    # capability-matrix row count = registry-growth sanity check; bump on intentional tool additions
    assert report["capability_matrix_rows"] == 140

    sdd = _function_report(report, "spatial_domain_detection")
    assert sdd["status"] == "ready"
    assert sdd["auto_eligible_count"] > 0
    assert sdd["candidate_tools"]
    assert any(t["tool_id"] == "spagcn" for t in sdd["blocked_tools"])


def test_no_spatial_coordinates_blocks_spatial_structure_functions():
    profile = CompactDataProfile(
        dataset_id="no_spatial",
        has_spatial_coordinates=False,
        has_expression_matrix=True,
    )

    report = generate_tool_selection_report(
        profile,
        task_requests=["spatial_domain_detection", "svg_detection"],
    )

    for function in ["spatial_domain_detection", "svg_detection"]:
        function_report = _function_report(report, function)
        assert function_report["status"] == "blocked"
        assert function_report["auto_eligible_count"] == 0
        assert function_report["blocked_count"] > 0


def test_manual_review_categories_are_not_auto_candidates():
    profile = CompactDataProfile(
        dataset_id="plain_expression",
        has_spatial_coordinates=True,
        has_expression_matrix=True,
        has_prior_network=True,
    )

    report = generate_tool_selection_report(
        profile,
        task_requests=["trajectory_analysis", "gene_network"],
    )

    for function in ["trajectory_analysis", "gene_network"]:
        function_report = _function_report(report, function)
        assert function_report["auto_eligible_count"] == 0
        assert function_report["manual_review_count"] > 0
        assert function_report["status"] == "needs_review"


def test_spatial_domain_candidates_are_ranked_by_deterministic_score():
    profile = CompactDataProfile(
        dataset_id="synthetic_visium",
        has_spatial_coordinates=True,
        has_expression_matrix=True,
    )

    report = generate_tool_selection_report(
        profile,
        task_requests=["spatial_domain_detection"],
        max_candidates_per_function=5,
    )

    sdd = _function_report(report, "spatial_domain_detection")
    candidates = sdd["candidate_tools"]
    ids = [tool["tool_id"] for tool in candidates]
    scores = [tool["selector_score"] for tool in candidates]

    assert all(isinstance(score, float) for score in scores)
    assert scores == sorted(scores, reverse=True)
    assert "graphst" in ids
    assert "stagate" in ids
    assert candidates[0]["rank"] == 1
    assert candidates[0]["rationale"]


def test_platform_compatibility_influences_candidate_score():
    profile = CompactDataProfile(
        dataset_id="synthetic_starmap",
        platform_guess="starmap",
        has_spatial_coordinates=True,
        has_expression_matrix=True,
    )

    report = generate_tool_selection_report(
        profile,
        task_requests=["spatial_domain_detection"],
        max_candidates_per_function=8,
    )

    candidates = _function_report(report, "spatial_domain_detection")["candidate_tools"]
    ids = [tool["tool_id"] for tool in candidates]
    scores = {tool["tool_id"]: tool["selector_score"] for tool in candidates}

    assert "platform starmap supported" in " ".join(candidates[0]["rationale"])
    assert ids.index("banksy") < ids.index("graphst")
    assert scores["banksy"] > scores["graphst"]


def test_compact_profile_can_be_built_from_data_profile_dict():
    data_profile = {
        "dataset_name": "derived_mvc",
        "platform_guess": "starmap",
        "spatial_bbox_width": 1000.0,
        "spatial_bbox_height": 1000.0,
        "n_obs": 1200,
        "n_vars": 166,
        "has_he_image": False,
        "has_reference_scrna": True,
    }

    compact = CompactDataProfile.from_data_profile_dict(data_profile)

    assert compact.dataset_id == "derived_mvc"
    assert compact.platform_guess == "starmap"
    assert compact.has_spatial_coordinates is True
    assert compact.has_expression_matrix is True
    assert compact.has_he_image is False
    assert compact.has_reference_scrna is True
    assert compact.has_velocity_layers is False
    assert compact.has_prior_network is False
