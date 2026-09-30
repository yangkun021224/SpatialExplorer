from scripts.probe_heavy_grn_requirements import build_probe


def test_heavy_grn_probe_reports_three_runtime_tools():
    payload = build_probe()

    assert payload["schema_version"] == "heavy_grn_runtime_requirements.v1"
    assert set(payload["tools"]) == {"scripro", "dictys", "scenicplus"}
    for tool, item in payload["tools"].items():
        assert item["required_to_execute_tool"] is True
        assert item["benchmark_only_resources"] is False
        if tool == "dictys":
            assert item["default_agent_policy"] == "auto_select_for_bounded_network_reconstruct_only"
        elif tool == "scripro" and item["environment"]["import_status"]["importable"]:
            assert item["default_agent_policy"] == "auto_select_for_bounded_rna_lisa_reference_stage_only"
        elif tool == "scenicplus" and item["status"] == "ready":
            assert item["default_agent_policy"] == "auto_select_for_bounded_tf_to_gene_eregulon_stage_only"
        else:
            assert item["default_agent_policy"].startswith("do_not_auto_select")


def test_heavy_grn_probe_records_scripro_reference_targets():
    payload = build_probe()
    resources = {
        resource["name"]: resource
        for resource in payload["tools"]["scripro"]["required_resources"]
    }

    assert resources["hg38_scripro.h5"]["target_path"].endswith(
        "data/functions/grn/tools/runtime_resources/SCRIPro_references/hg38_scripro.h5"
    )
    assert resources["TF_target_RP.h5"]["target_path"].endswith(
        "data/functions/grn/tools/runtime_resources/SCRIPro_references/TF_target_RP.h5"
    )
    assert resources["mm10_scripro.h5"]["target_path"].endswith(
        "data/functions/grn/tools/runtime_resources/SCRIPro_references/mm10_scripro.h5"
    )
    assert isinstance(resources["hg38_scripro.h5"]["manual_download_required"], bool)
    assert "references_ready" in payload["tools"]["scripro"]
    if payload["tools"]["scripro"]["environment"]["import_status"]["importable"]:
        assert payload["tools"]["scripro"]["agent_stage_status"].startswith(
            "bounded_rna_lisa_reference_stage_executable"
        )
    else:
        assert payload["tools"]["scripro"]["agent_stage_status"] == "blocked_until_scripro_lisa_runtime_imports"


def test_heavy_grn_probe_records_multiome_input_requirements():
    payload = build_probe()

    dictys_inputs = payload["tools"]["dictys"]["required_inputs"][0]
    scenicplus_inputs = payload["tools"]["scenicplus"]["required_inputs"][0]
    scenicplus_resources = payload["tools"]["scenicplus"]["required_resources"][0]

    assert "dictys_inputs" in dictys_inputs["target_path"]
    assert "scenicplus_inputs" in scenicplus_inputs["target_path"]
    assert "scenicplus_resources" in scenicplus_resources["target_path"]
    assert "cistarget" in scenicplus_resources["url"].lower()


def test_heavy_grn_probe_distinguishes_partial_scenicplus_resources():
    payload = build_probe()
    scenicplus = payload["tools"]["scenicplus"]

    assert "has_hg38_rankings" in scenicplus
    assert "has_hg38_scores" in scenicplus
    if scenicplus["recommended_hg38_rankings"]["exists"] is False:
        # Each blocked status has its own stage text. This branch first ran on 2026-09-30, after the unused SCENIC+
        # resources were deleted (the whole resource directory gone -> missing_runtime_requirements); until then
        # the resources were present, and the expectation it held for that status had never been checked.
        expected_stage = {
            "missing_hg38_rankings_feather": "blocked_until_rankings_feather_present",
            "missing_runtime_requirements": "blocked_until_scenicplus_runtime_requirements_exist",
        }
        assert scenicplus["status"] in expected_stage
        assert scenicplus["agent_stage_status"] == expected_stage[scenicplus["status"]]
        assert scenicplus["default_agent_policy"].startswith("do_not_auto_select")
    else:
        assert scenicplus["status"] == "ready"
        assert scenicplus["agent_stage_status"].startswith("bounded_tf_to_gene_eregulon_stage_executable")
        assert scenicplus["default_agent_policy"] == "auto_select_for_bounded_tf_to_gene_eregulon_stage_only"


def test_heavy_grn_probe_records_dictys_bounded_agent_stage():
    payload = build_probe()
    dictys = payload["tools"]["dictys"]

    assert "official_inference_test_ready" in dictys
    if dictys["official_inference_test_ready"]:
        assert dictys["status"] == "ready_bounded_network_reconstruct"
    assert dictys["agent_stage_status"].startswith("bounded_network_reconstruct_stage_executable")
    assert dictys["default_agent_policy"] == "auto_select_for_bounded_network_reconstruct_only"
    assert dictys["retained_agent_contract_example"].endswith(
        "outputs/grn_agent_lightcheck_20260607_dictys_fresh_executable_osmfish2/"
        "agent_function_result_contract.v1.json"
    )
