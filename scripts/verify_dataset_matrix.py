#!/usr/bin/env python
"""阶段 C：每个基准数据集跑一遍该功能的默认工具，再用流水线自己的打分钩子打分。

数据集清单取自 outputs/benchmark_dataset_smoke.json（冒烟已确认 104 个都能经 _load_data
读入、真值与参考对得上）。每个数据集在独立进程里走真实模板路径（verify_tool_matrix.py
的逐数据集模式），产出在 outputs/dataset_matrix_20260923/<功能>/<数据集>/；打分调用的是
core8_figures 里流水线跑完后本来就会调用的钩子，不另写一套。

轻量配置（模板冒烟默认值）下的分数只用来确认"跑得通、钩子接得上、数量级合理"，
不是可引用的基准结果：SVG 只对工具排过序的基因打分、反卷积只取了部分 spot、
SDD 只跑一次重启——实际打分的基因数 / spot 数都写在每条记录里。

用法：
  python scripts/verify_dataset_matrix.py --function svg [--datasets a,b] [--timeout 900]
  python scripts/verify_dataset_matrix.py --summary
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO))

import verify_tool_matrix as vtm  # noqa: E402

OUT = REPO / "outputs/dataset_matrix_20260923"
SMOKE = REPO / "outputs/benchmark_dataset_smoke.json"

# 冒烟清单里的功能名 → 矩阵驱动的功能名，以及各功能的默认工具（智能体选择池排第一的工具）
FUNCTION_OF_SMOKE = {"svg": "spatial_variable_genes", "deconvolution": "deconvolution",
                     "sdd": "spatial_domain_detection", "cell_communication": "cell_communication",
                     "cell_type_annotation": "cell_type_annotation"}
DEFAULT_TOOL = {"spatial_variable_genes": "sparkx", "deconvolution": "spatialdwls",
                "spatial_domain_detection": "graphst", "cell_communication": "spacci",
                "cell_type_annotation": "stamapper"}
PAPER_SVG_METHOD = {"sparkx": "SPARK-X", "moran_i": "Moran's I", "nnsvg": "nnSVG", "spanve": "Spanve",
                    "spark": "SPARK", "spatialde": "SpatialDE", "spatialde2": "SpatialDE2", "somde": "SOMDE",
                    "scgco": "scGCO", "gpcounts": "GPcounts"}
PAPER_DECONV_METHOD = {"spatialdwls": "SpatialDWLS", "rctd": "RCTD", "cell2location": "Cell2location",
                       "tangram": "Tangram", "stereoscope": "Stereoscope", "spotlight": "SPOTlight",
                       "destvi": "DestVI", "stride": "STRIDE", "dstg": "DSTG"}


def datasets_for(function: str) -> list[str]:
    rows = json.loads(SMOKE.read_text(encoding="utf-8"))
    return [r["dataset"] for r in rows
            if FUNCTION_OF_SMOKE.get(r["function"]) == function and r.get("status") == "PASS"]


def _entry(dataset: str) -> dict:
    run_agent = vtm._load_run_agent()
    return run_agent.DATASETS[dataset]


# ───────────────────────── 论文参照值（只作数量级参照） ─────────────────────────
def _paper_svg(entry: dict, tool: str) -> dict:
    import pandas as pd

    t = pd.read_csv(REPO / "data/targets/svg/svg_target_to_beat.csv", low_memory=False)
    t = t[(t["dataset_id"] == entry.get("target_dataset_id"))
          & (t["best_method"] == PAPER_SVG_METHOD.get(tool, ""))]
    return {m: float(t[t["metric"] == m]["target_value"].iloc[0])
            for m in ("Kendall", "auPRC") if (t["metric"] == m).any()}


def _paper_deconv(dataset: str, tool: str) -> dict:
    import pandas as pd

    official_id = dataset.removeprefix("deconv_sb_dataset")
    column = PAPER_DECONV_METHOD.get(tool)
    base = REPO / "data/functions/deconv/baseline/SpatialBenchmarking_Figure4"
    out = {}
    for fname, metric in (("PCC", "PCC"), ("SSIM", "SSIM"), ("RMSE", "RMSE"), ("JS", "JSD")):
        path = base / f"{fname}.csv"
        if not column or not path.exists():
            continue
        t = pd.read_csv(path, index_col=0)
        t = t[t["dataset"].astype(str) == official_id]
        if column in t.columns and len(t):
            out[metric] = round(float(t[column].mean()), 4)
    return out


# ───────────────────────── 打分：调用流水线自己的钩子 ─────────────────────────
def score(function: str, dataset: str, tool: str, run_root: Path) -> dict:
    from spatial_explorer.agent_runtime import core8_figures as c8

    cache = run_root / "data" / "adata_cache.h5ad"
    entry = _entry(dataset)
    if function == "spatial_domain_detection":
        cell = json.loads((run_root / "cell.json").read_text(encoding="utf-8"))
        delivered = cell.get("delivered") or {}
        return {"metrics": [{"metric": "ARI", "agent_value": delivered.get("ari"), "NMI": delivered.get("nmi"),
                             "agent_method": tool, "restart_seeds": cell.get("restart_seeds")}]}
    if not cache.exists():
        return {"metrics": [], "note": "adata cache missing; nothing to score"}
    if function == "spatial_variable_genes":
        _, recs = c8.compute_svg_simulation_metric(cache, run_root)
        return {"metrics": recs, "paper_same_method": _paper_svg(entry, tool)}
    if function == "deconvolution":
        _, recs = c8.compute_spatialbenchmarking_deconv_metric(cache, run_root)
        return {"metrics": recs, "paper_same_method": _paper_deconv(dataset, tool)}
    if function == "cell_communication":
        _, recs = c8.compute_cci_pathway_f1_metric(run_root)
        return {"metrics": recs}
    if function == "cell_type_annotation":
        _, recs = c8.compute_celltype_metric(cache, run_root, entry.get("ground_truth_col"))
        return {"metrics": recs}
    raise ValueError(f"no scoring hook wired for {function}")


def run_one(function: str, dataset: str, tool: str, timeout: int, fidelity: str = "none") -> dict:
    t0 = time.time()
    run_root = vtm.OUT / function / dataset
    with contextlib.redirect_stdout(io.StringIO()):
        result = vtm.run_function(function, [tool], timeout, fidelity, dataset)[0]
    record = {"function": function, "dataset": dataset, "tool": tool, "fidelity": fidelity,
              "run_status": result.get("status"),
              "run_reason": (result.get("reason") or "")[:300], "run_elapsed_s": result.get("elapsed_s")}
    if result.get("status") == "PASS":
        try:
            record.update(score(function, dataset, tool, run_root))
            record["score_status"] = "SCORED" if record.get("metrics") else "NO_METRIC"
        except Exception as exc:  # noqa: BLE001 — 记录打分失败，不中断整批
            record.update(score_status="SCORE_FAIL", score_error=f"{type(exc).__name__}: {exc}",
                          score_traceback=traceback.format_exc()[-2000:])
    else:
        record["score_status"] = "NOT_RUN"
    for cache in (run_root / "data" / "adata_cache.h5ad", vtm.OUT / "_sdd_run" / dataset / "data" / "adata_cache.h5ad"):
        with contextlib.suppress(FileNotFoundError):
            cache.unlink()          # 缓存可由登记表重建；逐数据集保留会占几十 GB
    record["elapsed_s"] = round(time.time() - t0, 1)
    run_root.mkdir(parents=True, exist_ok=True)
    (run_root / "score.json").write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str),
                                         encoding="utf-8")
    return record


def _try_lock(function: str, dataset: str) -> Path | None:
    """Claim a dataset for this process so several lanes can share one dataset list (--lock).

    The lock lives beside, not inside, the dataset directory (run_function wipes that). A lock whose
    process is gone is stale and taken over. Returns None when a live lane holds the dataset."""
    lock = vtm.OUT / function / ".locks" / f"{dataset}.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return lock
        except FileExistsError:
            try:
                pid = int(lock.read_text().strip() or 0)
            except (OSError, ValueError):
                pid = 0
            if pid and Path(f"/proc/{pid}").exists():
                return None
            lock.unlink(missing_ok=True)
    return None


def _headline(rec: dict) -> str:
    ms = {m.get("metric"): m.get("agent_value") for m in rec.get("metrics") or []}
    return ", ".join(f"{k} {v:.3f}" if isinstance(v, (int, float)) else f"{k} {v}" for k, v in ms.items())


def summarize() -> None:
    rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(OUT.glob("*/*/score.json"))]
    (OUT / "summary.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    lines = ["# 逐数据集跑通矩阵（默认工具、轻量配置、真实模板路径、流水线打分钩子）", "",
             "轻量配置下的分数只说明跑得通、钩子接得上，不是可引用的基准结果。", "",
             "| 功能 | 数据集数 | 跑通 | 打出分 | 未跑通 |", "|---|---:|---:|---:|---:|"]
    by_fn: dict[str, list[dict]] = {}
    for r in rows:
        by_fn.setdefault(r["function"], []).append(r)
    for fn, rs in by_fn.items():
        lines.append(f"| {fn} | {len(rs)} | {sum(r['run_status'] == 'PASS' for r in rs)} | "
                     f"{sum(r.get('score_status') == 'SCORED' for r in rs)} | "
                     f"{sum(r['run_status'] != 'PASS' for r in rs)} |")
    for fn, rs in by_fn.items():
        lines += ["", f"## {fn}", "", "| 数据集 | 工具 | 运行 | 打分 | 指标（本次） | 论文同方法 | 打分范围 | 用时(s) |",
                  "|---|---|---|---|---|---|---|---:|"]
        for r in sorted(rs, key=lambda x: x["dataset"]):
            m0 = (r.get("metrics") or [{}])[0]
            scope = ""
            if "n_genes_scored" in m0:
                scope = f"{m0['n_genes_scored']}/{m0['n_genes_total']} 基因"
            elif "n_spots_scored" in m0:
                scope = f"{m0['n_spots_scored']}/{m0['n_spots_total']} spot"
            elif m0.get("restart_seeds") is not None:
                scope = f"重启 {m0['restart_seeds']}"
            paper = ", ".join(f"{k} {v:.3f}" for k, v in (r.get("paper_same_method") or {}).items())
            reason = r.get("run_reason") or r.get("score_error") or ""
            status = r["run_status"] + ("" if not reason or r["run_status"] == "PASS" else f"：{reason[:80]}")
            lines.append(f"| {r['dataset']} | {r['tool']} | {status} | {r.get('score_status', '')} | "
                         f"{_headline(r)} | {paper} | {scope} | {r.get('elapsed_s', '')} |")
    (OUT / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:12]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--function", default=None)
    ap.add_argument("--datasets", default=None, help="逗号分隔；缺省为冒烟清单里该功能的全部数据集")
    ap.add_argument("--tool", default=None, help="缺省为该功能的默认工具")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--skip-done", action="store_true", help="跳过已有 score.json 的数据集")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--lock", action="store_true", help="逐数据集加锁，多条车道可共用同一份数据集列表（跳过别的车道正在跑的）")
    ap.add_argument("--reverse", action="store_true", help="倒序处理数据集（配合 --lock 从列表另一头接手）")
    ap.add_argument("--fidelity", default="none", choices=["none", "deploy", "benchmark"],
                    help="none = 模板冒烟默认值（轻量）；benchmark = 与 run_agent --benchmark 相同的全量配置")
    ap.add_argument("--out-root", default=None, help="产出根目录，缺省 outputs/dataset_matrix_20260923（换配置重跑时用新目录，旧产物保留）")
    a = ap.parse_args()
    global OUT
    if a.out_root:
        OUT = (REPO / a.out_root) if not Path(a.out_root).is_absolute() else Path(a.out_root)
    vtm.OUT = OUT
    if a.summary:
        summarize()
        return 0
    function = vtm.canonical(a.function or "")
    if function not in DEFAULT_TOOL:
        ap.error(f"--function 取值：{sorted(DEFAULT_TOOL)}（或别名 svg/deconv/sdd/cci/celltype）")
    tool = a.tool or DEFAULT_TOOL[function]
    datasets = a.datasets.split(",") if a.datasets else datasets_for(function)
    if not datasets:
        # 一个都没有几乎总是清单出了问题（例如冒烟结果过期、全被判 FAIL），而不是真的无事可做。
        ap.error(f"{function}: 冒烟清单 {SMOKE.name} 里没有状态为 PASS 的数据集——先重跑冒烟测试")
    print(f"[datasets] {function}: {len(datasets)} 个数据集，工具 {tool}，保真 {a.fidelity}，单数据集超时 {a.timeout}s",
          flush=True)
    for dataset in (list(reversed(datasets)) if a.reverse else datasets):
        if a.skip_done and (OUT / function / dataset / "score.json").exists():
            continue
        lock = _try_lock(function, dataset) if a.lock else None
        if a.lock and lock is None:
            print(f"  (skip {dataset}: another lane is running it)", flush=True)
            continue
        try:
            if a.lock and a.skip_done and (OUT / function / dataset / "score.json").exists():
                continue            # finished by another lane between the check and the lock
            rec = run_one(function, dataset, tool, a.timeout, a.fidelity)
        finally:
            if lock is not None:
                lock.unlink(missing_ok=True)
        print(f"  {rec['run_status']:9s} {rec.get('score_status', ''):10s} {function:24s} {dataset:44s} "
              f"{rec['elapsed_s']}s  {_headline(rec)}  {(rec.get('run_reason') or rec.get('score_error') or '')[:100]}",
              flush=True)
    summarize()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
