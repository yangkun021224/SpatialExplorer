#!/usr/bin/env python
"""Phase 8.5 — L3 tool-matrix verification (direct adapter calls, real data).

For one function, try each candidate tool's core5 adapter on a REAL dataset
and record PASS/FAIL + reason. This is the honest "which tools actually run
through the adapter on real data" map — no mock, no LLM, fast. Each tool is
wrapped in a per-tool timeout + try/except so a hanging/broken tool never
blocks the rest of the batch.

Usage:
  python scripts/verify_tool_matrix.py --function svg
  python scripts/verify_tool_matrix.py --function cell_type
  python scripts/verify_tool_matrix.py --function deconv
Writes outputs/phase8_matrix/<function>_matrix.json
"""
from __future__ import annotations

import argparse
import json
import signal
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ZF10_SP = REPO / "data/derived/zf10_embryo_prepared.h5ad"
ZF10_REF = REPO / "data/datasets/Deconvolution/补充数据集/斑马鱼胚胎/zf10_scRNA.h5ad"
LABEL = "celltype_new"
OUT = REPO / "outputs/phase8_matrix"

# Candidate tools per function (rank-1 sparkx/stamapper/spatialdwls + tangram
# already verified separately; this fills in the rest). cell2location excluded
# from the quick pass (very slow GPU training).
TOOLS = {
    "svg": ["moran_i", "nnsvg", "spark", "somde", "scgco"],
    "cell_type": ["rctd", "singler", "celltypist", "scanvi", "sctype"],
    "deconv": ["card", "rctd", "destvi", "spotlight", "stride"],
}

PER_TOOL_TIMEOUT = 420  # seconds; an R env install or GPU train can be slow


class _Timeout(Exception):
    pass


def _alarm(signum, frame):
    raise _Timeout()


def _run_one(function: str, tool: str) -> dict:
    out_dir = OUT / function / tool
    t0 = time.time()
    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(PER_TOOL_TIMEOUT)
    try:
        if function == "svg":
            from spatial_explorer.core5.svg_adapters import run_svg_adapter
            res = run_svg_adapter(tool_id=tool, h5ad_path=ZF10_SP, out_dir=out_dir,
                                  max_genes=300, n_perms=20, seed=13)
        elif function == "cell_type":
            from spatial_explorer.core5.cell_type_adapters import run_cell_type_adapter
            res = run_cell_type_adapter(tool_id=tool, reference_h5ad=ZF10_REF,
                                        spatial_h5ad=ZF10_SP, out_dir=out_dir,
                                        label_column=LABEL, max_genes=300,
                                        max_reference_cells=800)
        elif function == "deconv":
            import spatial_explorer.core5.deconvolution_adapters as D
            fn = getattr(D, f"run_{tool}_deconvolution_adapter")
            res = fn(spatial_h5ad=ZF10_SP, reference_h5ad=ZF10_REF, out_dir=out_dir,
                     max_spots=120, max_reference_cells=300, max_genes=300,
                     label_column=LABEL, seed=13)
        else:
            raise ValueError(f"unknown function {function}")
        signal.alarm(0)
        payload = json.loads(Path(res).read_text()) if not isinstance(res, dict) else res
        return {"tool": tool, "status": "PASS", "elapsed_s": round(time.time() - t0, 1),
                "tool_field": payload.get("tool"), "mode": payload.get("mode"),
                "n": payload.get("n_genes_ranked") or payload.get("n_cells_predicted")
                     or payload.get("n_spots")}
    except _Timeout:
        return {"tool": tool, "status": "TIMEOUT", "elapsed_s": PER_TOOL_TIMEOUT,
                "reason": f">{PER_TOOL_TIMEOUT}s"}
    except Exception as e:  # noqa: BLE001 — record every failure, never abort batch
        signal.alarm(0)
        tb = traceback.format_exc().strip().splitlines()
        return {"tool": tool, "status": "FAIL", "elapsed_s": round(time.time() - t0, 1),
                "reason": f"{type(e).__name__}: {e}"[:200],
                "last_tb": tb[-1][:200] if tb else ""}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--function", required=True, choices=list(TOOLS))
    ap.add_argument("--tools", default=None, help="comma list to override defaults")
    args = ap.parse_args()
    tools = args.tools.split(",") if args.tools else TOOLS[args.function]
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"[matrix] {args.function}: {tools}")
    results = []
    for tool in tools:
        r = _run_one(args.function, tool)
        results.append(r)
        print(f"  {r['status']:7s} {tool:14s} {r.get('reason') or r.get('tool_field') or ''}", flush=True)
    out_json = OUT / f"{args.function}_matrix.json"
    out_json.write_text(json.dumps({"function": args.function, "results": results}, indent=2,
                                   ensure_ascii=False) + "\n", encoding="utf-8")
    n_pass = sum(1 for r in results if r["status"] == "PASS")
    print(f"[matrix] {args.function}: {n_pass}/{len(results)} PASS -> {out_json}")


if __name__ == "__main__":
    main()
