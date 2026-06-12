#!/usr/bin/env python3
"""Summarize overnight SpatialExplorer runs into a compact Markdown report."""
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT_ROOT = ROOT / "outputs" / "overnight_20260601"
REPORT = OUT_ROOT / "OVERNIGHT_SUMMARY.md"


def _load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except Exception as exc:  # noqa: BLE001
        return {"_error": f"{type(exc).__name__}: {exc}"}


def _best_accuracy(result: dict) -> str:
    acc = result.get("accuracy", {})
    rows = acc.get("results") or []
    if not rows:
        # baseline result.json shape
        if "ari" in result or "nmi" in result:
            return (
                f"ARI `{result.get('ari')}`, NMI `{result.get('nmi')}`, "
                f"PAS `{result.get('pas')}`"
            )
        return "no accuracy rows"
    best = max(rows, key=lambda r: (r.get("ari") is not None, r.get("ari") or -1))
    return (
        f"`{best.get('column')}`: ARI `{best.get('ari')}`, "
        f"NMI `{best.get('nmi')}`, PAS `{best.get('pas')}`, "
        f"domains `{best.get('n_domains')}`"
    )


def _status(result: dict) -> str:
    if "_error" in result:
        return f"bad json: {result['_error']}"
    if "report" in result:
        rep = result.get("report", {})
        return (
            f"{rep.get('completed_steps')}/{rep.get('total_steps')} steps, "
            f"failed `{rep.get('failed_steps')}`"
        )
    if result.get("error"):
        return f"error: {result.get('error')}"
    if result.get("gated_out"):
        return f"gated: {result.get('gating_reason')}"
    return "ok"


def main() -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    lines: list[str] = [
        "# Overnight Run Summary 2026-06-01",
        "",
        "Generated from local `result.json` files.",
        "",
    ]

    for section, subdir in [
        ("Agent SDD-only", OUT_ROOT / "agent_sdd"),
        ("Agent SDD-only Patched", OUT_ROOT / "agent_sdd_patched"),
        ("Agent Full Workflow", OUT_ROOT / "agent_full"),
        ("Baselines", OUT_ROOT / "baselines"),
    ]:
        lines += [f"## {section}", ""]
        result_paths = sorted(subdir.rglob("result.json"))
        if not result_paths:
            lines += ["No completed result files found.", ""]
            continue
        lines += ["| Run | Status | Best / Metrics |", "|---|---|---|"]
        for path in result_paths:
            result = _load_json(path)
            run_name = path.parent.relative_to(OUT_ROOT)
            lines.append(
                f"| `{run_name}` | {_status(result)} | {_best_accuracy(result)} |"
            )
        lines.append("")

    # List incomplete run directories, excluding ordinary artifact folders.
    lines += ["## Incomplete / No Result", ""]
    incomplete: list[str] = []
    for family in ["agent_sdd", "agent_sdd_patched", "agent_full"]:
        subdir = OUT_ROOT / family
        if not subdir.exists():
            continue
        for d in sorted(p for p in subdir.iterdir() if p.is_dir()):
            if (d / "result.json").exists():
                continue
            if any(d.iterdir()):
                incomplete.append(str(d.relative_to(OUT_ROOT)))

    baseline_root = OUT_ROOT / "baselines"
    if baseline_root.exists():
        for dataset_dir in sorted(p for p in baseline_root.iterdir() if p.is_dir()):
            for tool_dir in sorted(p for p in dataset_dir.iterdir() if p.is_dir()):
                if (tool_dir / "result.json").exists():
                    continue
                if any(tool_dir.iterdir()):
                    incomplete.append(str(tool_dir.relative_to(OUT_ROOT)))
    if incomplete:
        lines += [f"- `{name}`" for name in incomplete[:200]]
    else:
        lines.append("None detected.")
    lines.append("")

    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(REPORT)


if __name__ == "__main__":
    main()
