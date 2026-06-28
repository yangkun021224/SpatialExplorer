#!/usr/bin/env python3
"""Extract SDMBench Data ID 1-34 target metrics from official source data.

This script intentionally uses only Python's standard library so it can run in
the current WSL environment without openpyxl/readxl.
"""

from __future__ import annotations

import csv
import math
import sys
import xml.etree.ElementTree as ET
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
PAPER_DIR = ROOT / "docs/papers/benchmark/Yuan2024_NatureMethods_SDMBench"
SUPP_TABLE = PAPER_DIR / "41592_2024_2215_MOESM4_ESM.xlsx"
SOURCE_DATA = PAPER_DIR / "source_data/41592_2024_2215_MOESM6_ESM.xlsx"
OUT_DIR = ROOT / "docs/benchmark_target_matrices"
CROSSWALK_OUT = OUT_DIR / "sdmbench_data1_34_crosswalk.csv"
TARGET_OUT = OUT_DIR / "sdmbench_data1_34_targets.csv"
SUMMARY_OUT = OUT_DIR / "SDMBENCH_TARGET_MATRIX_20260530.md"


NS = {
    "a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
RELNS = {"rel": "http://schemas.openxmlformats.org/package/2006/relationships"}

METRICS = [
    "NMI",
    "HOM",
    "COM",
    "CHAOS",
    "PAS",
    "ASW",
    "MoranI",
    "GearyC",
    "time",
    "memory",
]

METRIC_GROUP = {
    "NMI": "accuracy",
    "HOM": "accuracy",
    "COM": "accuracy",
    "CHAOS": "continuity",
    "PAS": "continuity",
    "ASW": "continuity",
    "MoranI": "marker",
    "GearyC": "marker",
    "time": "scalability",
    "memory": "scalability",
}

METRIC_DIRECTION = {
    "NMI": "higher_better",
    "HOM": "higher_better",
    "COM": "higher_better",
    "CHAOS": "lower_better",
    "PAS": "lower_better",
    "ASW": "higher_better",
    "MoranI": "higher_better",
    "GearyC": "lower_better",
    "time": "lower_better",
    "memory": "lower_better",
}

METHOD_CANONICAL = {
    "louvain": "Louvain",
    "leiden": "Leiden",
    "SpaGCN_without": "SpaGCN",
    "SpaGCN_with": "SpaGCN(HE)",
    "conST_nopre": "conST",
}


class XlsxReader:
    def __init__(self, path: Path):
        self.path = path

    def sheets(self) -> OrderedDict[str, list[list[str | None]]]:
        with ZipFile(self.path) as zf:
            shared = self._shared_strings(zf)
            workbook = ET.fromstring(zf.read("xl/workbook.xml"))
            rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            rid_to_target = {
                rel.attrib["Id"]: rel.attrib["Target"]
                for rel in rels.findall("rel:Relationship", RELNS)
            }
            sheets: OrderedDict[str, list[list[str | None]]] = OrderedDict()
            for sheet in workbook.findall(".//a:sheet", NS):
                name = sheet.attrib["name"]
                rid = sheet.attrib[f"{{{NS['r']}}}id"]
                target = self._normalize_target(rid_to_target[rid])
                root = ET.fromstring(zf.read(target))
                rows = []
                for row in root.findall(".//a:sheetData/a:row", NS):
                    rows.append(self._read_row(row, shared))
                sheets[name] = rows
            return sheets

    @staticmethod
    def _normalize_target(target: str) -> str:
        target = target.lstrip("/")
        if target.startswith("xl/"):
            return target
        return "xl/" + target.lstrip("./")

    @staticmethod
    def _shared_strings(zf: ZipFile) -> list[str]:
        shared = []
        if "xl/sharedStrings.xml" not in zf.namelist():
            return shared
        root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
        for si in root.findall("a:si", NS):
            shared.append("".join((t.text or "") for t in si.findall(".//a:t", NS)))
        return shared

    @staticmethod
    def _col_idx(cell_ref: str) -> int:
        letters = "".join(ch for ch in cell_ref if ch.isalpha())
        idx = 0
        for ch in letters:
            idx = idx * 26 + ord(ch.upper()) - 64
        return idx - 1

    def _read_row(self, row: ET.Element, shared: list[str]) -> list[str | None]:
        values: list[str | None] = []
        last = -1
        for cell in row.findall("a:c", NS):
            idx = self._col_idx(cell.attrib.get("r", "A1"))
            while last + 1 < idx:
                values.append(None)
                last += 1
            values.append(self._cell_value(cell, shared))
            last = idx
        return values

    @staticmethod
    def _cell_value(cell: ET.Element, shared: list[str]) -> str | None:
        typ = cell.attrib.get("t")
        if typ == "inlineStr":
            return "".join((t.text or "") for t in cell.findall(".//a:t", NS))
        value = cell.find("a:v", NS)
        if value is None:
            return None
        text = value.text
        if typ == "s":
            return shared[int(text)] if text is not None else None
        return text


def normalize_header(row: list[str | None]) -> dict[str, int]:
    return {str(value): idx for idx, value in enumerate(row) if value is not None}


def value_at(row: list[str | None], idx: dict[str, int], key: str) -> str:
    pos = idx[key]
    if pos >= len(row) or row[pos] is None:
        return ""
    return str(row[pos]).strip()


def parse_float(text: str) -> float | None:
    if text == "":
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    if math.isnan(value):
        return None
    return value


def load_manifest_1_34() -> list[dict[str, str]]:
    sheets = XlsxReader(SUPP_TABLE).sheets()
    rows = sheets["SupplementaryTable1"]
    header = normalize_header(rows[0])
    out = []
    for row in rows[1:]:
        data_id = int(float(value_at(row, header, "Data ID")))
        if data_id > 34:
            break
        out.append(
            {
                "manifest_data_id": str(data_id),
                "manifest_data_name": value_at(row, header, " Data Name in original publications"),
                "manifest_technology": value_at(row, header, "Technology"),
                "manifest_species": value_at(row, header, "Species"),
                "manifest_tissue": value_at(row, header, "Tissue"),
            }
        )
    return out


def load_source_rows() -> tuple[list[dict[str, str]], dict[str, int]]:
    rows = XlsxReader(SOURCE_DATA).sheets()["Sheet1"]
    header = normalize_header(rows[0])
    out = []
    for excel_row, row in enumerate(rows[1:], start=2):
        record = {key: value_at(row, header, key) for key in header}
        record["_excel_row"] = str(excel_row)
        out.append(record)
    return out, header


def build_crosswalk(manifest: list[dict[str, str]], source_rows: list[dict[str, str]]):
    by_name: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in source_rows:
        by_name[row["DataName"]].append(row)

    crosswalk = []
    for item in manifest:
        name = item["manifest_data_name"]
        matches = by_name.get(name, [])
        source_ids = sorted({m["DataID"] for m in matches})
        source_names = sorted({m["DataName"] for m in matches})
        source_biotechs = sorted({m["Biotech"] for m in matches})
        crosswalk.append(
            {
                **item,
                "source_data_dataset_id": "|".join(source_ids),
                "source_data_name": "|".join(source_names),
                "source_biotech": "|".join(source_biotechs),
                "source_row_count": str(len(matches)),
                "match_status": "matched_exact_name" if len(source_ids) == 1 else "missing_or_ambiguous",
            }
        )
    return crosswalk


def extract_targets(crosswalk: list[dict[str, str]], source_rows: list[dict[str, str]]):
    source_by_id = defaultdict(list)
    for row in source_rows:
        source_by_id[row["DataID"]].append(row)

    targets = []
    cross_by_source_id = {
        row["source_data_dataset_id"]: row
        for row in crosswalk
        if row["match_status"] == "matched_exact_name"
    }

    for source_id, manifest_row in sorted(
        cross_by_source_id.items(), key=lambda kv: int(kv[1]["manifest_data_id"])
    ):
        for source in source_by_id[source_id]:
            raw_method = source["Method"]
            method = METHOD_CANONICAL.get(raw_method, raw_method)
            for metric in METRICS:
                value = parse_float(source.get(metric, ""))
                if value is None:
                    continue
                targets.append(
                    {
                        "manifest_data_id": manifest_row["manifest_data_id"],
                        "manifest_data_name": manifest_row["manifest_data_name"],
                        "source_data_dataset_id": source["DataID"],
                        "source_data_name": source["DataName"],
                        "technology": manifest_row["manifest_technology"],
                        "source_biotech": source["Biotech"],
                        "source_biotech_type": source["BiotechType"],
                        "benchmark_paper": "Yuan2024_NatureMethods_SDMBench",
                        "figure": "Figure 2 source data",
                        "metric": metric,
                        "metric_group": METRIC_GROUP[metric],
                        "metric_direction": METRIC_DIRECTION[metric],
                        "method": method,
                        "raw_method": raw_method,
                        "value": f"{value:.15g}",
                        "replicate": source["Replicate"],
                        "value_type": "raw_source_data",
                        "source_file": str(SOURCE_DATA.relative_to(ROOT)),
                        "source_sheet": "Sheet1",
                        "source_row": source["_excel_row"],
                        "notes": "",
                    }
                )
    return targets


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_summary(crosswalk: list[dict[str, str]], targets: list[dict[str, str]]) -> None:
    by_data = Counter(row["manifest_data_id"] for row in targets)
    by_metric = Counter(row["metric"] for row in targets)
    by_method = Counter(row["method"] for row in targets)
    unmatched = [row for row in crosswalk if row["match_status"] != "matched_exact_name"]
    excluded_names = ["global_z0", "global_z1", "global_z2", "global_z3", "global_z4", "mouse_VISp"]

    lines = [
        "# SDMBench Target Matrix - 2026-05-30",
        "",
        "This file records the external baseline target matrix for Data ID 1-34 extracted from the official SDMBench source data.",
        "",
        "## Outputs",
        "",
        f"- `{TARGET_OUT.relative_to(ROOT)}`",
        f"- `{CROSSWALK_OUT.relative_to(ROOT)}`",
        "",
        "## Extraction sources",
        "",
        f"- Supplementary Table: `{SUPP_TABLE.relative_to(ROOT)}`",
        f"- Raw source data: `{SOURCE_DATA.relative_to(ROOT)}`",
        "- Source sheet: `Sheet1`",
        "- Value type: `raw_source_data`",
        "",
        "## Results",
        "",
        f"- Crosswalk matched Data ID: {len(crosswalk) - len(unmatched)} / {len(crosswalk)}",
        f"- Target rows: {len(targets)}",
        f"- Covered Data ID: {len(by_data)} / 34",
        f"- Covered metrics: {', '.join(METRICS)}",
        f"- Covered methods: {len(by_method)}",
        "",
        "## Notes",
        "",
        "- `MOESM6` also contains data outside the current Data ID 1-34 mainline; excluded by DataName.",
        f"- Excluded data names: {', '.join(excluded_names)}.",
        "- `MOESM8` is the Figure 4 rank/summary source data; it does not replace this raw target matrix.",
        "- `MOESM10` is the Figure 6 pre/post-processing and robustness source data; `ARI` is used only as an auxiliary scenario and does not enter the main ten-metric SDMBench target matrix.",
        "",
        "## Metric row counts",
        "",
        "| Metric | Rows |",
        "|---|---:|",
    ]
    for metric in METRICS:
        lines.append(f"| {metric} | {by_metric[metric]} |")
    lines += [
        "",
        "## Method row counts",
        "",
        "| Method | Rows |",
        "|---|---:|",
    ]
    for method, count in sorted(by_method.items()):
        lines.append(f"| {method} | {count} |")
    if unmatched:
        lines += ["", "## Unmatched", ""]
        for row in unmatched:
            lines.append(f"- Data ID {row['manifest_data_id']}: {row['manifest_data_name']}")
    SUMMARY_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    manifest = load_manifest_1_34()
    if len(manifest) != 34:
        print(f"Expected 34 manifest rows, got {len(manifest)}", file=sys.stderr)
        return 1

    source_rows, _ = load_source_rows()
    crosswalk = build_crosswalk(manifest, source_rows)
    unmatched = [row for row in crosswalk if row["match_status"] != "matched_exact_name"]
    if unmatched:
        for row in unmatched:
            print(
                f"Unmatched Data ID {row['manifest_data_id']}: {row['manifest_data_name']}",
                file=sys.stderr,
            )
        return 2

    targets = extract_targets(crosswalk, source_rows)
    covered = {row["manifest_data_id"] for row in targets}
    if len(covered) != 34:
        print(f"Expected targets for 34 Data IDs, got {len(covered)}", file=sys.stderr)
        return 3

    crosswalk_fields = [
        "manifest_data_id",
        "manifest_data_name",
        "manifest_technology",
        "manifest_species",
        "manifest_tissue",
        "source_data_dataset_id",
        "source_data_name",
        "source_biotech",
        "source_row_count",
        "match_status",
    ]
    target_fields = [
        "manifest_data_id",
        "manifest_data_name",
        "source_data_dataset_id",
        "source_data_name",
        "technology",
        "source_biotech",
        "source_biotech_type",
        "benchmark_paper",
        "figure",
        "metric",
        "metric_group",
        "metric_direction",
        "method",
        "raw_method",
        "value",
        "replicate",
        "value_type",
        "source_file",
        "source_sheet",
        "source_row",
        "notes",
    ]
    write_csv(CROSSWALK_OUT, crosswalk, crosswalk_fields)
    write_csv(TARGET_OUT, targets, target_fields)
    write_summary(crosswalk, targets)

    print(f"Wrote {CROSSWALK_OUT.relative_to(ROOT)}")
    print(f"Wrote {TARGET_OUT.relative_to(ROOT)}")
    print(f"Wrote {SUMMARY_OUT.relative_to(ROOT)}")
    print(f"Target rows: {len(targets)}")
    print(f"Covered Data IDs: {len(covered)}/34")
    print("Metric rows:", dict(Counter(row["metric"] for row in targets)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
