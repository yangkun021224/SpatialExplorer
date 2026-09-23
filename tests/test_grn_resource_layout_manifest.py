from _artifacts import requires_artifacts
from scripts.build_grn_resource_layout_manifest import build_manifest, validate_manifest


def test_grn_resource_layout_manifest_records_docker_mount_groups():
    manifest = build_manifest()
    mount_groups = {mount["group"]: mount for mount in manifest["docker_mounts"]}

    for group in {
        "scripro_references",
        "dictys_inputs",
        "scenicplus_inputs",
        "scenicplus_resources",
        "grn_contract_outputs",
    }:
        assert group in mount_groups

    assert mount_groups["scenicplus_resources"]["mode"] == "ro"
    assert "do not bake" in mount_groups["scenicplus_resources"]["reason"]


@requires_artifacts('outputs/grn_agent_lightcheck_20260607_arboreto_fresh2')
def test_grn_resource_layout_manifest_validates_current_retained_contracts():
    manifest = build_manifest()
    validation = validate_manifest(manifest)

    assert validation["passed"], validation
    assert manifest["summary"]["retained_contract_count"] == 8
    assert manifest["summary"]["retained_contract_valid_count"] == 8

    for contract in manifest["retained_agent_contracts"]:
        assert contract["status"] == "passed"
        assert contract["valid"] is True
        assert contract["result_json"]["exists"] is True
        assert contract["result_csv"]["exists"] is True
        assert contract["csv_rows"] == contract["metrics"]["n_edges"]


@requires_artifacts('outputs/grn_agent_lightcheck_20260607_arboreto_fresh2')
def test_grn_resource_layout_manifest_records_scenicplus_rankings_and_contract():
    manifest = build_manifest()
    rankings = [
        resource
        for resource in manifest["runtime_resources"]
        if resource["name"] == "hg38_screen_v10_clust.regions_vs_motifs.rankings.feather"
    ][0]

    assert rankings["tool"] == "scenicplus"
    assert rankings["mount_group"] == "scenicplus_resources"
    assert rankings["path_status"]["path"].endswith(
        "data/functions/grn/tools/runtime_resources/scenicplus_resources/"
        "hg38_screen_v10_clust.regions_vs_motifs.rankings.feather"
    )

    if rankings["path_status"]["exists"]:
        assert manifest["policy"]["scenicplus_rankings_download_in_progress"] is False
        assert rankings["may_be_absent_until_manual_download"] is False
        scenicplus_contract = [
            contract
            for contract in manifest["retained_agent_contracts"]
            if contract["tool"] == "scenicplus"
        ][0]
        assert scenicplus_contract["status"] == "passed"
        assert scenicplus_contract["valid"] is True
        assert scenicplus_contract["metrics"]["n_edges"] > 0
    else:
        assert manifest["policy"]["scenicplus_rankings_download_in_progress"] is True
        assert rankings["may_be_absent_until_manual_download"] is True
        assert rankings["manual_download_note"] is not None
