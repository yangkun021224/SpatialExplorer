#!/usr/bin/env python3
"""Probe installed tools needed for Core5 SpatialExplorer smoke tests."""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


PYTHON_PACKAGES = {
    "scanpy": "QC",
    "anndata": "common",
    "squidpy": "QC/SVG",
    "scrublet": "QC",
    "gseapy": "Pathway",
    "decoupler": "Pathway",
    "tangram": "Deconvolution",
    "scvi": "Deconvolution",
    "cellphonedb": "Cell_Communication",
    "commot": "Cell_Communication",
    "spatialdm": "Cell_Communication",
    "scGCO": "SVG",
    "SpatialDE": "SVG",
    "somde": "SVG",
    "Spanve": "SVG",
}

PYTHON_IMPORT_ALIASES = {
    "scGCO": "scGCO_source",
}

SOURCE_TOOLS = {
    "CellNEST": ("Cell_Communication", Path("data/derived/core5_tools/cell_communication/CellNEST-main/CellNEST-main/cellnest")),
    "CellNEST_repository": ("Cell_Communication", Path("data/derived/core5_tools/cell_communication/CellNEST-main/CellNEST-main/README.md")),
}

R_PACKAGES = {
    "SPARK": "SVG",
    "nnSVG": "SVG",
    "SpatialExperiment": "QC/SVG",
    "Seurat": "QC",
    "Giotto": "QC/Deconvolution",
    "CARD": "Deconvolution",
    "spacexr": "Deconvolution",
    "SPOTlight": "Deconvolution",
    "CellChat": "Cell_Communication",
    "SpaCCI": "Cell_Communication",
    "fgsea": "Pathway",
    "GSVA": "Pathway",
    "clusterProfiler": "Pathway",
    "AUCell": "Pathway",
    "msigdbr": "Pathway",
}


@dataclass(frozen=True)
class ProbeResult:
    kind: str
    name: str
    function: str
    status: str
    detail: str


def run_command(command: list[str], timeout: int = 20) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except FileNotFoundError as exc:
        return 127, "", str(exc)
    except subprocess.TimeoutExpired as exc:
        return 124, exc.stdout or "", exc.stderr or "timeout"


def probe_python_package(name: str, function: str) -> ProbeResult:
    import_name = PYTHON_IMPORT_ALIASES.get(name, name)
    spec = importlib.util.find_spec(import_name)
    if spec is None:
        detail = f"module not found: {import_name}"
        if import_name != name:
            detail = f"module not found: {name} or alias {import_name}"
        return ProbeResult("python", name, function, "install-needed", detail)
    version = "unknown"
    code = (
        "import importlib, json\n"
        f"m=importlib.import_module({import_name!r})\n"
        "print(getattr(m, '__version__', 'unknown'))\n"
    )
    rc, out, err = run_command([sys.executable, "-c", code], timeout=20)
    if rc == 0:
        version = out.splitlines()[-1] if out else "unknown"
        alias_note = f"; import={import_name}" if import_name != name else ""
        return ProbeResult("python", name, function, "ready", f"version={version}{alias_note}")
    return ProbeResult("python", name, function, "import-error", err or out)


def probe_r_package(name: str, function: str) -> ProbeResult:
    rscript = shutil.which("Rscript") or shutil.which("R")
    if rscript is None:
        return ProbeResult("r", name, function, "blocked-by-system-dependency", "R/Rscript not found")
    if Path(rscript).name == "R":
        command = [rscript, "--vanilla", "-s", "-e", f"if (!requireNamespace('{name}', quietly=TRUE)) quit(status=2); cat(as.character(utils::packageVersion('{name}')))"]
    else:
        command = [rscript, "-e", f"if (!requireNamespace('{name}', quietly=TRUE)) quit(status=2); cat(as.character(utils::packageVersion('{name}')))"]
    rc, out, err = run_command(command, timeout=30)
    if rc == 0:
        return ProbeResult("r", name, function, "ready", f"version={out or 'unknown'}")
    if rc == 2:
        return ProbeResult("r", name, function, "install-needed", "package not found")
    return ProbeResult("r", name, function, "probe-error", err or out)


def probe_system() -> list[ProbeResult]:
    results: list[ProbeResult] = []
    commands = {
        "python": [sys.executable, "--version"],
        "Rscript": ["Rscript", "--version"],
        "docker": ["docker", "--version"],
        "nvidia-smi": ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
    }
    for name, command in commands.items():
        rc, out, err = run_command(command, timeout=20)
        if rc == 0:
            results.append(ProbeResult("system", name, "environment", "ready", out or err))
        else:
            status = "install-needed" if name in {"Rscript", "docker"} else "not-detected"
            results.append(ProbeResult("system", name, "environment", status, err or out or f"exit={rc}"))
    return results


def probe_source_tools() -> list[ProbeResult]:
    results: list[ProbeResult] = []
    for name, (function, path) in SOURCE_TOOLS.items():
        if path.exists():
            status = "ready" if path.name == "cellnest" else "source-ready"
            results.append(ProbeResult("source", name, function, status, path.as_posix()))
        else:
            results.append(ProbeResult("source", name, function, "install-needed", f"missing {path.as_posix()}"))
    return results


def write_doc(path: Path, results: list[ProbeResult]) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "# Core5 Environment Status",
        "",
        f"Generated: {now}",
        "",
        "This document records probe status only. It does not mean every tool has passed a real smoke test.",
        "",
        "## Summary",
        "",
        "| kind | status | count |",
        "|---|---|---:|",
    ]
    counts: dict[tuple[str, str], int] = {}
    for result in results:
        counts[(result.kind, result.status)] = counts.get((result.kind, result.status), 0) + 1
    for (kind, status), count in sorted(counts.items()):
        lines.append(f"| {kind} | {status} | {count} |")

    lines.extend(["", "## Details", "", "| kind | function | name | status | detail |", "|---|---|---|---|---|"])
    for result in sorted(results, key=lambda item: (item.kind, item.function, item.name)):
        detail = result.detail.replace("\n", " ")[:240]
        lines.append(f"| {result.kind} | {result.function} | `{result.name}` | {result.status} | {detail} |")

    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "- `ready`: import/load or command probe succeeded.",
            "- `install-needed`: not present in the current environment.",
            "- `blocked-by-system-dependency`: a system executable such as R is missing.",
            "- `docker-preferred`: reserved for tools that are better isolated after install attempts.",
            "- A tool still needs a real smoke artifact before it is considered configured for SpatialExplorer.",
            "",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-doc", type=Path, default=Path("docs/CORE5_ENVIRONMENT_STATUS.md"))
    parser.add_argument("--write-json", type=Path, default=Path("docs/core5_environment_status.json"))
    args = parser.parse_args()

    results: list[ProbeResult] = []
    results.extend(probe_system())
    results.extend(probe_source_tools())
    results.extend(probe_python_package(name, function) for name, function in PYTHON_PACKAGES.items())
    results.extend(probe_r_package(name, function) for name, function in R_PACKAGES.items())

    write_doc(args.write_doc, results)
    args.write_json.write_text(json.dumps([result.__dict__ for result in results], indent=2), encoding="utf-8")
    print(f"Wrote {args.write_doc}")
    print(f"Wrote {args.write_json}")


if __name__ == "__main__":
    main()
