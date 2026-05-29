#!/usr/bin/env python
"""Build the tool → env → docker-image → runner mapping doc.

Reads `src/spatial_explorer/tool_registry/tools.json` and emits:
  - baselines/docs/TOOL_ENV_MATRIX.md  (human-readable per-tool table)
  - baselines/docs/TOOL_ENV_MATRIX.json (machine-readable, one row per tool)

This is the single source of truth for "which env/image to use when running
this tool" — replaces the scattered knowledge that lived in smoke_in_docker.sh
and the runners.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOLS = json.loads((REPO / "src/spatial_explorer/tool_registry/tools.json").read_text())["tools"]

OUT_DIR = REPO / "baselines/docs"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Tools we know live in a separate conda env (the install command does not
# install them into the main spatial-explorer venv).
ISOLATED_ENV_TOOLS = {
    "cellcharter": "cellcharter_env",
    "deepst":      "modern_pyg",
    "sedr":        "modern_pyg",
    "staligner":   "modern_pyg",
    "ccst":        "legacy_pyg",
    "const":       "legacy_pyg",
    "spaceflow":   "legacy_pyg",
    "mender":      "mender_env",
    "nicheformer": "nicheformer_env",
    "celloracle":  "celloracle_env",
    "scenicplus":  "scenicplus_env",
    "mesmer":      "deepcell_env",
}

# Tools with first-class runner scripts (real end-to-end entry points).
RUNNERS = {
    "graphst":     "baselines/runners/graphst_runner.py",
    "stagate":     "baselines/runners/stagate_runner.py",
    "banksy":      "baselines/runners/banksy_runner.py",
    "novae":       "baselines/runners/novae_runner.py",
    "cellcharter": "baselines/runners/cellcharter_runner.py",
    "deepst":      "baselines/runners/deepst_runner.py",
    "sedr":        "baselines/runners/sedr_runner.py",
    "staligner":   "baselines/runners/staligner_runner.py",
    "ccst":        "baselines/runners/ccst_runner.py",
    "const":       "baselines/runners/const_runner.py",
    "spaceflow":   "baselines/runners/spaceflow_runner.py",
    "mender":      "baselines/runners/mender_runner.py",
    "nicheformer": "baselines/runners/nicheformer_runner.py",
    "bayesspace":  "baselines/runners/bayesspace.R",
    "precast":     "baselines/runners/precast.R",
    "spatialpca":  "baselines/runners/spatialpca.R",
}


def env_for(tool: dict) -> tuple[str, str]:
    """Return (env_name, docker_image) for a tool."""
    tid = tool["id"]
    method = tool["install"]["method"]

    if tid in ISOLATED_ENV_TOOLS:
        env = ISOLATED_ENV_TOOLS[tid]
        # Map env_name → image short name
        env_to_image = {
            "cellcharter_env": "cellcharter",
            "modern_pyg":      "modern_pyg",
            "legacy_pyg":      "legacy_pyg",
            "mender_env":      "mender",
            "nicheformer_env": "nicheformer",
            "celloracle_env":  "celloracle",
            "scenicplus_env":  "scenicplus",
            "deepcell_env":    "deepcell",
        }
        return env, env_to_image.get(env, "main")

    if method in ("R_github", "R_bioconductor", "R_cran"):
        return "r_spatial", "r_spatial"

    if method == "api":
        return "n/a (HTTP)", "n/a"

    # default: main venv
    return "spatial-explorer", "main"


def main() -> None:
    rows = []
    by_env: dict[str, list[str]] = defaultdict(list)
    by_image: dict[str, list[str]] = defaultdict(list)

    for tool in TOOLS:
        tid = tool["id"]
        method = tool["install"]["method"]
        env, image = env_for(tool)
        runner = RUNNERS.get(tid, "")
        rows.append({
            "tool_id": tid,
            "name": tool.get("name", tid),
            "method": method,
            "env": env,
            "image": image,
            "runner": runner,
            "category": tool.get("category", ""),
            "tier": tool.get("tier", ""),
            "gpu_required": tool.get("gpu_required", False),
        })
        by_env[env].append(tid)
        by_image[image].append(tid)

    # Sort rows by (image, env, tool_id) for readability
    rows.sort(key=lambda r: (r["image"], r["env"], r["tool_id"]))

    # Write JSON
    json_path = OUT_DIR / "TOOL_ENV_MATRIX.json"
    json_path.write_text(json.dumps(rows, indent=2))
    print(f"[matrix] wrote {json_path}")

    # Write Markdown
    md_lines = [
        "# Tool → Env → Docker Image Matrix",
        "",
        f"Generated from `tools.json` ({len(rows)} tools).",
        "Single source of truth for which env/image runs each tool.",
        "",
        "## Summary by Docker image",
        "",
        "| Image | Tools | Has Runner |",
        "|---|---:|---:|",
    ]
    for img in sorted(by_image):
        n = len(by_image[img])
        with_runner = sum(1 for tid in by_image[img] if tid in RUNNERS)
        md_lines.append(f"| `{img}` | {n} | {with_runner} |")

    md_lines += [
        "",
        "## Summary by env",
        "",
        "| Env | Tools |",
        "|---|---:|",
    ]
    for env in sorted(by_env):
        md_lines.append(f"| `{env}` | {len(by_env[env])} |")

    md_lines += [
        "",
        "## Per-tool detail",
        "",
        "| Tool ID | Name | Method | Env | Image | Runner | Category | Tier | GPU |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        runner_cell = f"`{r['runner']}`" if r["runner"] else "—"
        gpu = "✓" if r["gpu_required"] else ""
        md_lines.append(
            f"| `{r['tool_id']}` | {r['name']} | {r['method']} | "
            f"`{r['env']}` | `{r['image']}` | {runner_cell} | "
            f"{r['category']} | {r['tier']} | {gpu} |"
        )

    md_path = OUT_DIR / "TOOL_ENV_MATRIX.md"
    md_path.write_text("\n".join(md_lines) + "\n")
    print(f"[matrix] wrote {md_path}")
    print(f"[matrix] {len(rows)} tools across "
          f"{len(by_image)} images and {len(by_env)} envs")


if __name__ == "__main__":
    main()
