#!/usr/bin/env python3
"""Probe environment readiness for Cell Type Annotation and GRN tools."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_JSON = ROOT / "docs/new_function_environment_status.json"
DEFAULT_OUT_MD = ROOT / "docs/NEW_FUNCTION_ENVIRONMENT_STATUS.md"

PYTHON_MODULES = {
    "Cell_Type_Annotation": ["STAMapper", "celltypist", "scanpy", "scvi", "tangram"],
    "GRN": ["celloracle", "arboreto", "pyscenic", "scenicplus", "dictys", "ctxcore", "distributed", "dask"],
}
R_PACKAGES = {
    "Cell_Type_Annotation": ["SingleR", "spacexr", "celldex", "Seurat", "Azimuth", "scType", "CellTrek", "SpatialAnno"],
    "GRN": ["GENIE3"],
}
STAMAPPER_PYTHON = ROOT / ".venvs/stamapper/bin/python"
STAMAPPER_SOURCE = ROOT / "data/derived/core5_tools/Cell_Type_Annotation/STAMapper-main/STAMapper-main"
SCENICPLUS_PYTHON = Path(
    os.environ.get("SPATIAL_EXPLORER_SCENICPLUS_PYTHON", ROOT / ".venvs/scenicplus/bin/python")
)
SCTYPE_SOURCE = ROOT / "data/derived/core5_tools/Cell_Type_Annotation/sc-type-master/sc-type-master"


def _probe_stamapper() -> bool:
    if not STAMAPPER_PYTHON.exists() or not STAMAPPER_SOURCE.exists():
        return False
    code = (
        "import sys; "
        f"sys.path.insert(0, {STAMAPPER_SOURCE.as_posix()!r}); "
        "import STAMapper; from STAMapper import pipeline; "
        "raise SystemExit(0 if hasattr(pipeline, 'training') else 1)"
    )
    try:
        subprocess.run(
            [STAMAPPER_PYTHON.as_posix(), "-c", code],
            check=True,
            text=True,
            capture_output=True,
            timeout=60,
        )
    except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return False
    return True


def _probe_scenicplus() -> bool:
    if not SCENICPLUS_PYTHON.exists():
        return False
    code = "import scenicplus; raise SystemExit(0)"
    try:
        subprocess.run(
            [SCENICPLUS_PYTHON.as_posix(), "-c", code],
            check=True,
            text=True,
            capture_output=True,
            timeout=120,
        )
    except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return False
    return True


def _probe_sctype_source() -> bool:
    score = SCTYPE_SOURCE / "R/sctype_score_.R"
    genesets = SCTYPE_SOURCE / "R/gene_sets_prepare.R"
    database = SCTYPE_SOURCE / "ScTypeDB_full.xlsx"
    if not score.exists() or not genesets.exists() or not database.exists():
        return False
    expr = (
        f"source({genesets.as_posix()!r}); "
        f"source({score.as_posix()!r}); "
        f"stopifnot(file.exists({database.as_posix()!r})); "
        "stopifnot(exists('gene_sets_prepare'), exists('sctype_score'))"
    )
    try:
        subprocess.run(
            ["Rscript", "-e", expr],
            check=True,
            text=True,
            capture_output=True,
            timeout=60,
        )
    except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return False
    return True


def _probe_python() -> dict[str, dict[str, bool]]:
    payload: dict[str, dict[str, bool]] = {}
    for function, modules in PYTHON_MODULES.items():
        payload[function] = {}
        for module in modules:
            available = importlib.util.find_spec(module) is not None
            if module == "STAMapper" and not available:
                available = _probe_stamapper()
            if module == "scenicplus" and not available:
                available = _probe_scenicplus()
            payload[function][module] = available
    return payload


def _probe_r() -> dict[str, dict[str, bool]]:
    packages = sorted({package for packages in R_PACKAGES.values() for package in packages})
    expr = (
        "pkgs <- c("
        + ",".join(json.dumps(package) for package in packages)
        + "); for (p in pkgs) cat(p, requireNamespace(p, quietly=TRUE), '\\n')"
    )
    try:
        completed = subprocess.run(["Rscript", "-e", expr], check=True, text=True, capture_output=True)
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        return {function: {package: False for package in packages} for function, packages in R_PACKAGES.items()}
    availability = {}
    for line in completed.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            availability[parts[0]] = parts[1] == "TRUE"
    result = {
        function: {package: bool(availability.get(package, False)) for package in packages}
        for function, packages in R_PACKAGES.items()
    }
    if "Cell_Type_Annotation" in result and "scType" in result["Cell_Type_Annotation"]:
        result["Cell_Type_Annotation"]["scType"] = result["Cell_Type_Annotation"]["scType"] or _probe_sctype_source()
    return result


def build_probe() -> dict[str, object]:
    return {
        "schema_version": "new_function_environment_status.v1",
        "python_modules": _probe_python(),
        "r_packages": _probe_r(),
    }


def write_outputs(payload: dict[str, object], out_json: Path, out_md: Path) -> tuple[Path, Path]:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "# New Function Environment Status",
        "",
        f"Generated: {generated_at}",
        "",
        "This is an import/package availability probe for newly collected Cell Type Annotation and GRN resources. It is not a functional smoke test.",
        "",
    ]
    for section, title in [("python_modules", "Python Modules"), ("r_packages", "R Packages")]:
        lines.extend([f"## {title}", "", "| function | package/module | available |", "|---|---|---:|"])
        values = payload[section]
        assert isinstance(values, dict)
        for function, items in values.items():
            assert isinstance(items, dict)
            for name, available in items.items():
                lines.append(f"| {function} | `{name}` | {bool(available)} |")
        lines.append("")
    out_md.write_text("\n".join(lines), encoding="utf-8")
    return out_json, out_md


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()
    out_json, out_md = write_outputs(build_probe(), args.out_json, args.out_md)
    print(f"Wrote {out_json}")
    print(f"Wrote {out_md}")


if __name__ == "__main__":
    main()
