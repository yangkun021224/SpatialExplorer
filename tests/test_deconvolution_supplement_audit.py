from __future__ import annotations

import json
import subprocess
import zipfile
from pathlib import Path

from scripts.audit_deconvolution_supplement_resources import build_audit


def test_deconvolution_supplement_audit_classifies_seqfish_and_merfish_resources():
    payload = build_audit(Path("data/functions/deconv/raw/supplementary"))

    assert payload["schema_version"] == "deconvolution_supplement_resource_audit.v1"
    assert payload["root_exists"] is True
    # 91 on 2026-06-10; the 2026-09-22 data restructure removed 30 __MACOSX/._*,
    # .DS_Store and .ipynb_checkpoints copies under seqFISH+/ -- no data file went.
    assert payload["file_count"] == 61
    assert payload["top_level_resources"]["dryad_merfish_zip"]["exists"] is True
    assert payload["top_level_resources"]["spatialdwls_zip"]["exists"] is True
    assert payload["seqfish_plus"]["status"] == "spot_level_gt_available"
    assert payload["seqfish_plus"]["spatialdwls_gt"]["member_present"] is True
    assert payload["seqfish_plus"]["spatialdwls_gt"]["row_count"] == 71
    assert payload["seqfish_plus"]["location_csv"]["row_count"] == 71
    assert payload["merfish"]["status"] == "raw_single_cell_available_reconstruction_required"
    assert payload["merfish"]["dryad_csv"]["row_count"] == 1027848
    assert payload["merfish"]["dryad_csv"]["metadata_columns"] == [
        "Cell_ID",
        "Animal_ID",
        "Animal_sex",
        "Behavior",
        "Bregma",
        "Centroid_X",
        "Centroid_Y",
        "Cell_class",
        "Neuron_cluster_ID",
    ]
    assert payload["merfish"]["dryad_csv"]["bin_summary"]["100"]["spot_count"] == 17338
    assert payload["merfish"]["paper_exact_gate"]["simMERFISH_20_RDS_present"] is False
    assert payload["merfish"]["paper_exact_gate"]["gtSpotTopics_present"] is False
    assert payload["merfish"]["paper_exact_gate"]["ready_for_paper_exact_scoring"] is False
    cell2location = next(
        item
        for item in payload["archive_audits"]
        if item["path"] == "cell2location-master.zip"
    )
    assert cell2location["entry_count"] == 130
    assert len(cell2location["entries"]) == 130


def test_deconvolution_supplement_audit_script_writes_json_and_markdown(tmp_path):
    out_json = tmp_path / "audit.json"
    out_md = tmp_path / "audit.md"
    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/audit_deconvolution_supplement_resources.py",
            "--root",
            "data/functions/deconv/raw/supplementary",
            "--out-json",
            out_json.as_posix(),
            "--out-md",
            out_md.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    markdown = out_md.read_text(encoding="utf-8")
    assert "status=audited files=61" in completed.stdout
    assert payload["schema_version"] == "deconvolution_supplement_resource_audit.v1"
    assert "MERFISH 100um Interpretation" in markdown
    assert "raw_single_cell_available_reconstruction_required" in markdown


def test_deconvolution_supplement_audit_uses_streaming_merfish_scan(tmp_path):
    root = tmp_path / "supplement"
    root.mkdir()
    dryad = root / "doi_10_5061_dryad_8t8s248__v20181103.zip"
    member = "Moffitt_and_Bambah-Mukku_et_al_merfish_all_cells.csv"
    rows = "\n".join(
        [
            "Cell_ID,Animal_ID,Animal_sex,Behavior,Bregma,Centroid_X,Centroid_Y,Cell_class,Neuron_cluster_ID,GeneA",
            "c1,a1,Male,Naive,0.11,10,10,Astrocyte,,1",
            "c2,a1,Male,Naive,0.11,110,10,Inhibitory,,0",
            "c3,a1,Male,Naive,0.11,110,110,Inhibitory,,2",
            "",
        ]
    )
    with zipfile.ZipFile(dryad, "w") as handle:
        handle.writestr(member, rows)

    payload = build_audit(root)

    merfish = payload["merfish"]["dryad_csv"]
    assert merfish["row_count"] == 3
    assert merfish["class_count"] == 2
    assert merfish["bin_summary"]["100"]["spot_count"] == 3
    assert merfish["bin_summary"]["20"]["spot_count"] == 3
