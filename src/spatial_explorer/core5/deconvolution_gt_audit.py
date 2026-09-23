"""Audit local deconvolution benchmark ground-truth resources."""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "deconvolution_gt_audit.v1"
SEQFISH_TRUTH = "Out_cell_ratio_1x.csv"
SEQFISH_LOCATION_1X = "Out_rect_locations_1x.csv"
MERFISH_20_TRUTH = "simMERFISH_20.RDS"
GOOGLE_DRIVE_EXAMPLE_URL = "https://drive.google.com/file/d/1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly/view"
SEQFISH_SPATIALDWLS_GT_ZIP = Path("raw/supplementary/spatialDWLS_dataset-main.zip")
SEQFISH_SPATIALDWLS_GT_MEMBER = (
    "spatialDWLS_dataset-main/datasets/simulate_data_seqFISH_plus/"
    "groudtruth_cell_percentage.txt"
)
SEQFISH_LOCATION_CSV = Path("raw/supplementary/seqFISH+/datasets/seqFISH+/Out_rect_locations.csv")
SEQFISH_SPATIALDWLS_METRICS_JSON = Path(
    "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json"
)
DECONVOLUTION_SUPPLEMENT_AUDIT_JSON = Path(
    "data/derived/_audits/deconvolution_supplement_audit_20260610/"
    "deconvolution_supplement_resource_audit.v1.json"
)


def audit_deconvolution_gt_resources(root: Path, extra_roots: list[Path] | None = None) -> dict[str, Any]:
    root = Path(root)
    deconv_root = root / "data/functions/deconv"
    methods_dir = (
        deconv_root
        / "tools/STdeconv_benchmark-main/STdeconv_benchmark-main/methods/seqFISH_10000_result"
    )
    eval_script = (
        deconv_root
        / "tools/STdeconv_benchmark-main/STdeconv_benchmark-main/evaluation & visualization/JSD_RMSE_calculation.R"
    )
    readme = deconv_root / "tools/STdeconv_benchmark-main/STdeconv_benchmark-main/STdeconv_benchmark_README.md"
    source_xlsx = deconv_root / "baseline/41467_2023_37168_MOESM6_ESM.xlsx"
    if not source_xlsx.exists():
        source_xlsx = deconv_root / "paper/41467_2023_37168_MOESM6_ESM.xlsx"
    paper_metrics_json = root / "data/derived/_audits/deconvolution_trials/deconvolution_paper_metrics.v1.json"
    seqfish_spatialdwls_metrics_json = root / SEQFISH_SPATIALDWLS_METRICS_JSON
    supplement_audit_json = root / DECONVOLUTION_SUPPLEMENT_AUDIT_JSON

    prediction_files = sorted(methods_dir.glob("*.csv")) if methods_dir.exists() else []
    required_truth_names = {SEQFISH_TRUTH, SEQFISH_LOCATION_1X, MERFISH_20_TRUTH}
    local_truth_matches = _find_named_files(deconv_root, required_truth_names)
    zip_truth_matches = _find_named_files_in_zips(deconv_root / "raw" / "archives", required_truth_names)
    external_scans = _scan_external_roots(extra_roots or [], required_truth_names)
    supplemental_seqfish = _supplemental_seqfish_gt_summary(
        root=root,
        deconv_root=deconv_root,
        prediction_count=len(prediction_files),
        metrics_json=seqfish_spatialdwls_metrics_json,
    )
    supplemental_merfish = _supplemental_merfish_raw_summary(supplement_audit_json)

    required_from_script = _required_files_from_eval_script(eval_script)
    download_url = _extract_google_drive_url(readme) or GOOGLE_DRIVE_EXAMPLE_URL

    truth_present = bool(local_truth_matches.get(SEQFISH_TRUTH)) or bool(zip_truth_matches.get(SEQFISH_TRUTH))
    seqfish_metric_ready = truth_present or bool(supplemental_seqfish["usable_for_real_jsd_rmse"])
    merfish_truth_present = bool(local_truth_matches.get(MERFISH_20_TRUTH)) or bool(
        zip_truth_matches.get(MERFISH_20_TRUTH)
    )
    if seqfish_metric_ready and merfish_truth_present and prediction_files:
        status = "ready_for_metric_scoring"
    elif seqfish_metric_ready and prediction_files:
        status = "seqfish_metric_ready_merfish_blocked"
    else:
        status = "blocked_missing_ground_truth"

    warnings: list[str] = []
    if not truth_present and not supplemental_seqfish["usable_for_real_jsd_rmse"]:
        warnings.append(
            "seqFISH JSD/RMSE remains blocked because the seqFISH+ ground-truth composition CSV `Out_cell_ratio_1x.csv` is not local."
        )
    if prediction_files and not seqfish_metric_ready:
        warnings.append(
            "Retained prediction CSVs are available, but benchmark metrics cannot be claimed without GT."
        )
    if not truth_present and supplemental_seqfish["usable_for_real_jsd_rmse"]:
        warnings.append(
            "The exact paper path/file `Out_cell_ratio_1x.csv` is still absent, but supplemental spatialDWLS seqFISH+ spot-level GT plus `Out_rect_locations.csv` now supports a real seqFISH+ JSD/RMSE table."
        )
    if supplemental_seqfish.get("ordinal_fallback_tool_count", 0):
        warnings.append(
            "Some seqFISH+ prediction CSVs use consecutive row IDs rather than Rect_index values; those scores are retained as ordinal-location-order fallback evidence, weaker than coordinate-aligned scores."
        )
    warnings.append(
        "`Out_rect_locations_1x.csv` is tracked as optional/auxiliary location context; the current Python scorer does not require it."
    )
    if not merfish_truth_present:
        warnings.append(
            "MERFISH JSD/RMSE remains blocked because `simMERFISH_20.RDS` is not local and still needs R-side `gtSpotTopics` validation if recovered."
        )
    if supplemental_merfish.get("status") == "raw_single_cell_available_reconstruction_required":
        warnings.append(
            "Dryad raw single-cell MERFISH source data is local, but Figure 3B still needs a validated reconstruction to paper-exact gtSpotTopics-style spot-level composition before scoring can be claimed."
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "source_root": deconv_root.as_posix(),
        "evaluation_script": eval_script.as_posix(),
        "seqfish_10000": {
            "prediction_dir": methods_dir.as_posix(),
            "prediction_tool_count": len(prediction_files),
            "prediction_tools": [path.stem for path in prediction_files],
            "required_truth_file": SEQFISH_TRUTH,
            "required_location_1x_file": SEQFISH_LOCATION_1X,
            "required_files_from_script": required_from_script,
            "truth_present": truth_present,
            "metric_ready": seqfish_metric_ready,
            "local_truth_matches": local_truth_matches,
            "zip_truth_matches": zip_truth_matches,
            "supplemental_spatialdwls_gt": supplemental_seqfish,
        },
        "paper_baseline_metrics": {
            "source_xlsx": source_xlsx.as_posix(),
            "source_xlsx_present": source_xlsx.exists(),
            "derived_metrics_json": paper_metrics_json.as_posix(),
            "derived_metrics_json_present": paper_metrics_json.exists(),
            "usable_for_paper_baseline_comparison": source_xlsx.exists() or paper_metrics_json.exists(),
            "usable_for_rescoring_new_agent_outputs": seqfish_metric_ready or merfish_truth_present,
            "notes": [
                "The supplementary workbook contains paper-reported JSD/RMSE/Pearson baseline metrics.",
                "Those source-data metrics are not a replacement for spot-level GT composition when rescoring new Agent predictions.",
                "Current local rescoring is available for seqFISH+ retained predictions through the supplemental spatialDWLS GT route; MERFISH rescoring remains blocked without simMERFISH_20.RDS/gtSpotTopics and matching MERFISH prediction tables.",
            ],
        },
        "merfish_20": {
            "required_truth_file": MERFISH_20_TRUTH,
            "required_files_from_script": required_from_script,
            "truth_present": merfish_truth_present,
            "local_truth_matches": local_truth_matches.get(MERFISH_20_TRUTH, []),
            "zip_truth_matches": zip_truth_matches.get(MERFISH_20_TRUTH, []),
            "supplemental_dryad_raw_resource": supplemental_merfish,
            "available_count_location_files": _find_named_files_in_zips(
                deconv_root / "raw" / "archives",
                {"simMERFISH_20_st_count.csv", "simMERFISH_20_st_location.csv"},
            ),
        },
        "download_hints": [
            {
                "description": "Official example dataset linked by the STdeconv benchmark README; expected to contain the missing 1x seqFISH+ GT composition resources if the full example package is provided.",
                "url": download_url,
                "place_under": "data/functions/deconv/tools/STdeconv_benchmark-main/STdeconv_benchmark-main/methods/",
            }
        ],
        "external_resource_scans": external_scans,
        "warnings": warnings,
    }


def render_deconvolution_gt_audit_markdown(audit: dict[str, Any]) -> str:
    seqfish = audit["seqfish_10000"]
    lines = [
        "# Deconvolution GT Audit",
        "",
        f"- schema: `{audit['schema_version']}`",
        f"- status: `{audit['status']}`",
        f"- prediction CSV tools: `{seqfish['prediction_tool_count']}`",
        f"- required truth file: `{seqfish['required_truth_file']}`",
        f"- truth present: `{seqfish['truth_present']}`",
        f"- metric ready: `{seqfish.get('metric_ready')}`",
    "",
        "## Required Files From Evaluation Script",
        "",
    ]
    for item in seqfish.get("required_files_from_script", []):
        lines.append(f"- `{item}`")
    supplemental = seqfish.get("supplemental_spatialdwls_gt") or {}
    if supplemental:
        lines.extend(
            [
                "",
                "## seqFISH+ Supplemental spatialDWLS GT",
                "",
                f"- usable for real JSD/RMSE: `{supplemental.get('usable_for_real_jsd_rmse')}`",
                f"- GT source: `{supplemental.get('gt_source')}`",
                f"- location CSV: `{supplemental.get('location_csv')}`",
                f"- derived metrics JSON: `{supplemental.get('metrics_json')}`",
                f"- derived metrics present: `{supplemental.get('metrics_json_present')}`",
                f"- scored tools: `{supplemental.get('scored_tool_count')}`",
                f"- coordinate-aligned tools: `{supplemental.get('coordinate_aligned_tool_count')}`",
                f"- ordinal fallback tools: `{supplemental.get('ordinal_fallback_tool_count')}`",
            ]
        )
        best_jsd = supplemental.get("best_by_jsd_coordinate_aligned")
        best_rmse = supplemental.get("best_by_rmse_coordinate_aligned")
        if best_jsd:
            lines.append(
                "- best coordinate-aligned JSD: `{method}` JSD `{jsd}` RMSE `{rmse}`".format(
                    method=best_jsd.get("method"),
                    jsd=best_jsd.get("JSD_median"),
                    rmse=best_jsd.get("total_RMSE"),
                )
            )
        if best_rmse:
            lines.append(
                "- best coordinate-aligned RMSE: `{method}` JSD `{jsd}` RMSE `{rmse}`".format(
                    method=best_rmse.get("method"),
                    jsd=best_rmse.get("JSD_median"),
                    rmse=best_rmse.get("total_RMSE"),
                )
            )
        for note in supplemental.get("notes", []):
            lines.append(f"- note: {note}")
    merfish = audit.get("merfish_20") or {}
    paper_metrics = audit.get("paper_baseline_metrics") or {}
    if paper_metrics:
        lines.extend(
            [
                "",
                "## Paper Baseline Metrics",
                "",
                f"- source xlsx: `{paper_metrics.get('source_xlsx')}`",
                f"- source xlsx present: `{paper_metrics.get('source_xlsx_present')}`",
                f"- derived metrics json: `{paper_metrics.get('derived_metrics_json')}`",
                f"- derived metrics json present: `{paper_metrics.get('derived_metrics_json_present')}`",
                f"- usable for paper baseline comparison: `{paper_metrics.get('usable_for_paper_baseline_comparison')}`",
                f"- usable for rescoring new Agent outputs: `{paper_metrics.get('usable_for_rescoring_new_agent_outputs')}`",
            ]
        )
        for note in paper_metrics.get("notes", []):
            lines.append(f"- note: {note}")
    if merfish:
        lines.extend(
            [
                "",
                "## MERFISH 20 GT",
                "",
                f"- required truth file: `{merfish.get('required_truth_file')}`",
                f"- truth present: `{merfish.get('truth_present')}`",
            ]
        )
        supplemental_merfish = merfish.get("supplemental_dryad_raw_resource") or {}
        if supplemental_merfish:
            lines.extend(
                [
                    f"- supplemental Dryad raw status: `{supplemental_merfish.get('status')}`",
                    f"- Dryad raw rows: `{supplemental_merfish.get('dryad_row_count')}`",
                    f"- Dryad raw 100um Bregma-bin spots: `{supplemental_merfish.get('bin_100_spot_count')}`",
                    f"- supplement audit JSON: `{supplemental_merfish.get('audit_json')}`",
                ]
            )
        available_count_location = merfish.get("available_count_location_files") or {}
        if any(available_count_location.values()):
            lines.append("- available count/location files in local zips:")
            for name, matches in available_count_location.items():
                for match in matches:
                    lines.append(f"  - `{name}`: `{match}`")
    lines.extend(["", "## Download Hints", ""])
    for hint in audit.get("download_hints", []):
        lines.append(f"- URL: {hint['url']}")
        lines.append(f"  place under: `{hint['place_under']}`")
    external_scans = audit.get("external_resource_scans") or []
    if external_scans:
        lines.extend(["", "## External Resource Scans", ""])
        for scan in external_scans:
            lines.append(f"- root: `{scan['root']}`")
            for name, matches in scan.get("local_truth_matches", {}).items():
                if matches:
                    lines.append(f"  - local `{name}`:")
                    for match in matches:
                        lines.append(f"    - `{match}`")
            for name, matches in scan.get("zip_truth_matches", {}).items():
                if matches:
                    lines.append(f"  - zip `{name}`:")
                    for match in matches:
                        lines.append(f"    - `{match}`")
            if not scan.get("has_required_truth_match"):
                lines.append("  - no required GT truth match found")
    if audit.get("warnings"):
        lines.extend(["", "## Warnings", ""])
        for warning in audit["warnings"]:
            lines.append(f"- {warning}")
    return "\n".join(lines) + "\n"


def write_deconvolution_gt_audit(
    root: Path,
    *,
    extra_roots: list[Path] | None = None,
    out_json: Path | None = None,
    out_md: Path | None = None,
) -> dict[str, Any]:
    audit = audit_deconvolution_gt_resources(root, extra_roots=extra_roots)
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    if out_md is not None:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_deconvolution_gt_audit_markdown(audit), encoding="utf-8")
    return audit


def _find_named_files(root: Path, names: set[str]) -> dict[str, list[str]]:
    matches = {name: [] for name in names}
    if not root.exists():
        return matches
    for path in root.rglob("*"):
        if path.is_file() and path.name in names:
            matches[path.name].append(path.as_posix())
    return matches


def _find_named_files_in_zips(root: Path, names: set[str]) -> dict[str, list[str]]:
    matches = {name: [] for name in names}
    if not root.exists():
        return matches
    for archive in root.rglob("*.zip"):
        try:
            with zipfile.ZipFile(archive) as handle:
                for member in handle.namelist():
                    name = Path(member).name
                    if name in names:
                        matches[name].append(f"{archive.as_posix()}::{member}")
        except zipfile.BadZipFile:
            continue
    return matches


def _supplemental_seqfish_gt_summary(
    *,
    root: Path,
    deconv_root: Path,
    prediction_count: int,
    metrics_json: Path,
) -> dict[str, Any]:
    gt_zip = deconv_root / SEQFISH_SPATIALDWLS_GT_ZIP
    location_csv = deconv_root / SEQFISH_LOCATION_CSV
    gt_member_present = _zip_member_exists(gt_zip, SEQFISH_SPATIALDWLS_GT_MEMBER)
    metrics_payload = _read_json(metrics_json)
    alignment_counts = metrics_payload.get("alignment_counts") if isinstance(metrics_payload, dict) else {}
    scored_tool_count = int(metrics_payload.get("n_scored") or 0) if isinstance(metrics_payload, dict) else 0
    coordinate_aligned = int(alignment_counts.get("rect_index_coordinate") or 0) if isinstance(alignment_counts, dict) else 0
    ordinal_fallback = (
        int(alignment_counts.get("ordinal_loc_order_fallback") or 0)
        if isinstance(alignment_counts, dict)
        else 0
    )
    usable = bool(gt_member_present and location_csv.exists() and prediction_count)
    return {
        "gt_source": f"{gt_zip.as_posix()}::{SEQFISH_SPATIALDWLS_GT_MEMBER}",
        "gt_zip_present": gt_zip.exists(),
        "gt_member_present": gt_member_present,
        "location_csv": location_csv.as_posix(),
        "location_csv_present": location_csv.exists(),
        "metrics_json": metrics_json.as_posix(),
        "metrics_json_present": metrics_json.exists(),
        "usable_for_real_jsd_rmse": usable,
        "scored_tool_count": scored_tool_count,
        "coordinate_aligned_tool_count": coordinate_aligned,
        "ordinal_fallback_tool_count": ordinal_fallback,
        "best_by_jsd_coordinate_aligned": metrics_payload.get("best_by_jsd_coordinate_aligned")
        if isinstance(metrics_payload, dict)
        else None,
        "best_by_rmse_coordinate_aligned": metrics_payload.get("best_by_rmse_coordinate_aligned")
        if isinstance(metrics_payload, dict)
        else None,
        "notes": [
            "This supplemental GT is not named Out_cell_ratio_1x.csv, but it is a spot-level seqFISH+ cell-proportion table from the downloaded spatialDWLS dataset.",
            "OPC is merged into Olig and astrocyte is renamed to astrocytes to match the six-cell-type retained prediction schema.",
            "Coordinate-aligned rows map prediction Rect_index values through Out_rect_locations.csv with spatialDWLS_spot_id = X || '_' || (Y - 2000).",
        ],
    }


def _supplemental_merfish_raw_summary(audit_json: Path) -> dict[str, Any]:
    payload = _read_json(audit_json)
    if not payload:
        return {
            "audit_json": audit_json.as_posix(),
            "audit_present": False,
            "status": "supplement_audit_missing",
            "dryad_row_count": 0,
            "bin_100_spot_count": 0,
        }
    merfish = payload.get("merfish") if isinstance(payload, dict) else {}
    dryad = merfish.get("dryad_csv") if isinstance(merfish, dict) else {}
    paper_gate = merfish.get("paper_exact_gate") if isinstance(merfish, dict) else {}
    bin_100 = (dryad.get("bin_summary") or {}).get("100") if isinstance(dryad, dict) else {}
    return {
        "audit_json": audit_json.as_posix(),
        "audit_present": True,
        "status": str(merfish.get("status") or "unknown"),
        "dryad_row_count": int(dryad.get("row_count") or 0),
        "dryad_class_count": int(dryad.get("class_count") or 0),
        "dryad_bregma_count": int(dryad.get("bregma_count") or 0),
        "bin_100_spot_count": int((bin_100 or {}).get("spot_count") or 0),
        "simMERFISH_20_RDS_present": bool(paper_gate.get("simMERFISH_20_RDS_present")),
        "gtSpotTopics_present": bool(paper_gate.get("gtSpotTopics_present")),
        "ready_for_paper_exact_scoring": bool(
            paper_gate.get("ready_for_paper_exact_scoring")
        ),
        "note": (
            "Raw Dryad cells are evidence for possible reconstruction, not a current "
            "paper-exact scorer truth resource."
        ),
    }


def _zip_member_exists(path: Path, member: str) -> bool:
    if not path.exists():
        return False
    try:
        with zipfile.ZipFile(path) as handle:
            return member in handle.namelist()
    except zipfile.BadZipFile:
        return False


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _scan_external_roots(roots: list[Path], names: set[str]) -> list[dict[str, Any]]:
    scans = []
    for root in roots:
        root = Path(root)
        local_matches = _find_named_files(root, names)
        zip_matches = _find_named_files_in_zips(root, names)
        scans.append(
            {
                "root": root.as_posix(),
                "exists": root.exists(),
                "local_truth_matches": local_matches,
                "zip_truth_matches": zip_matches,
                "has_required_truth_match": any(local_matches.values()) or any(zip_matches.values()),
            }
        )
    return scans


def _required_files_from_eval_script(path: Path) -> list[str]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8", errors="ignore")
    required = sorted(set(re.findall(r"Out_[A-Za-z0-9_+.-]+\.csv", text)))
    rds = sorted(set(re.findall(r"simMERFISH_[A-Za-z0-9_+.-]+\.RDS", text)))
    return required + rds


def _extract_google_drive_url(path: Path) -> str | None:
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8", errors="ignore")
    match = re.search(r"https://drive\.google\.com/file/d/[^)\s]+", text)
    return match.group(0) if match else None
