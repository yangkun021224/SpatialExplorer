#!/usr/bin/env python
"""工具接入矩阵：8 个功能 × 全部已登记工具，轻量配置，走智能体的真实执行路径。

每个（功能, 工具）：
  1. 数据经 ``run_agent._load_data``（真实加载）写成 ``<运行目录>/data/adata_cache.h5ad``
     —— 与 run_agent 缓存 adata 的位置、写法一致；
  2. 环境 = 模板自带的冒烟默认值（``--fidelity none``，轻量，默认；``deploy`` 则套部署路径的保真解析）
     + 该功能的资源变量 + ``SPATIAL_EXPLORER_<FN>_TOOL=<工具>``（模板自带的工具指定入口）；
  3. 执行 ``AnalystAgent._direct_<fn>_template()`` 生成的代码 —— 智能体在内核里跑的就是它；
  4. 判定：``csv/<fn>_adapter_bridge/<工具>/`` 有产物且没有 ``<FN>_ADAPTER_FALLBACK`` → PASS；
     模板打印了兜底标记 → FALLBACK（工具本身没跑成）；异常 → FAIL；超时 → TIMEOUT。
空间域识别走 ``scripts/matrix_cell.py``（SDD 的真实评测路径，DLPFC-12 的 0.4502 由它算出）。
每个工具在独立进程组里执行，超时整组结束，不留残留进程。

    python scripts/verify_tool_matrix.py --function svg            # 一个功能的全部工具
    python scripts/verify_tool_matrix.py --function svg --tools sparkx,moran_i
    python scripts/verify_tool_matrix.py --summary                 # 汇总所有已跑结果

结果：outputs/tool_matrix_20260923/<功能>/<工具>/result.json；汇总 SUMMARY.md / summary.json。
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "outputs/tool_matrix_20260923"
PY = sys.executable

# 功能 → 数据集（run_agent.DATASETS 的键）与模板信息。数据集都是小规模的冻结基准数据。
FUNCTIONS: dict[str, dict] = {
    "spatial_domain_detection": {"dataset": "dlpfc151673_visium", "timeout": 1800},
    "spatial_variable_genes": {"dataset": "svg_06_10x_visium_mouse_olfactory_bulb", "template": "svg",
                               "tool_env": "SPATIAL_EXPLORER_SVG_TOOL", "bridge": "svg_adapter_bridge",
                               "fallback": "SVG_ADAPTER_FALLBACK"},
    "deconvolution": {"dataset": "deconv_sb_dataset14", "template": "deconvolution",
                      "tool_env": "SPATIAL_EXPLORER_DECONV_TOOL", "bridge": "deconvolution_adapter_bridge",
                      "fallback": "DECONVOLUTION_ADAPTER_FALLBACK"},
    "cell_type_annotation": {"dataset": "celltype_merfish_hypothalamic", "template": "cell_type",
                             "tool_env": "SPATIAL_EXPLORER_CELLTYPE_TOOL", "bridge": "cell_type_adapter_bridge",
                             "fallback": "CELLTYPE_ADAPTER_FALLBACK"},
    "cell_communication": {"dataset": "ipmn_lg1_cci", "template": "cell_communication",
                           "tool_env": "SPATIAL_EXPLORER_CCI_TOOL", "bridge": "cell_communication_adapter_bridge",
                           "fallback": "CCI_ADAPTER_FALLBACK"},
    "pathway_enrichment": {"dataset": "dlpfc151673_visium", "template": "pathway",
                           "tool_env": "SPATIAL_EXPLORER_PATHWAY_TOOL", "bridge": "pathway_adapter_bridge",
                           "fallback": "PATHWAY_ADAPTER_FALLBACK", "needs_svg_first": True},
    "gene_regulatory_network": {"dataset": "dlpfc151673_visium", "template": "grn",
                                "tool_env": "SPATIAL_EXPLORER_GRN_TOOL", "bridge": "grn_adapter_bridge",
                                "fallback": "GRN_ADAPTER_FALLBACK"},
    "quality_control": {"dataset": "dlpfc151673_visium", "template": "qc",
                        "tool_env": "SPATIAL_EXPLORER_QC_TOOL", "bridge": "qc_adapter_bridge",
                        "fallback": "QC_ADAPTER_FALLBACK"},
}
ALIASES = {"sdd": "spatial_domain_detection", "svg": "spatial_variable_genes", "deconv": "deconvolution",
           "cell_type": "cell_type_annotation", "celltype": "cell_type_annotation", "cci": "cell_communication",
           "pathway": "pathway_enrichment", "grn": "gene_regulatory_network", "qc": "quality_control"}

# 各功能需要的资源（与 run_agent 给内核设置的环境变量同名）
DLPFC_RAW_H5 = ("data/benchmarks/benchmarkst/data/BenchmarkST_dataset/DLPFC dataset for ST studies/"
                "DLPFC12/DLPFC12/151673/151673_raw_feature_bc_matrix.h5")
RESOURCE_ENV = {
    "deconvolution": {"SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD": "@reference_h5ad",
                      "SPATIAL_EXPLORER_DECONV_LABEL_COLUMN": "@reference_label_column"},
    "cell_type_annotation": {"SPATIAL_EXPLORER_CELLTYPE_REFERENCE_H5AD": "@reference_h5ad",
                             "SPATIAL_EXPLORER_CELLTYPE_LABEL_COLUMN": "@reference_label_column"},
    # run_agent 从不设置 CCI_EXPRESSION_CSV：模板从当前 adata 导出表达矩阵（带基准的 cell_type 列）。
    # 这里同样不设，只有登记条目自带 cci_expression_csv 时才用它。
    "cell_communication": {"SPATIAL_EXPLORER_CCI_EXPRESSION_CSV": "@cci_expression_csv"},
    "quality_control": {"SPATIAL_EXPLORER_CELLBENDER_RAW_H5": DLPFC_RAW_H5},
}
TIMEOUT_DEFAULT = 900


def canonical(fn: str) -> str:
    return ALIASES.get(fn, fn)


def registered_tools(function: str) -> list[str]:
    sys.path.insert(0, str(REPO / "src"))
    from spatial_explorer.agent_runtime.selection_policy import RUNNER_SUPPORTED_TOOLS
    return list(RUNNER_SUPPORTED_TOOLS[function])


# ───────────────────────── worker（在独立进程里跑一个工具） ─────────────────────────
def _load_run_agent():
    sys.path.insert(0, str(REPO / "src"))
    sys.path.insert(0, str(REPO))
    with contextlib.redirect_stdout(io.StringIO()):
        import run_agent  # noqa: E402
    return run_agent


def _write_cache(run_agent, dataset: str, cache: Path):
    """与 run_agent 相同：_load_data → _sanitize_obs_for_h5ad → 写 data/adata_cache.h5ad。"""
    with contextlib.redirect_stdout(io.StringIO()):
        _, _, adata, _ = run_agent._load_data(dataset)
    run_agent._sanitize_obs_for_h5ad(adata)
    cache.parent.mkdir(parents=True, exist_ok=True)
    adata.write_h5ad(cache)
    return adata


def _set_env(function: str, spec: dict, adata, tool_env: str | None, tool: str | None,
             fidelity: str = "none") -> list[dict]:
    """fidelity: none = 模板自带的冒烟默认值（轻量，默认）；deploy = run_agent 部署路径的保真解析。"""
    sys.path.insert(0, str(REPO / "src"))
    decisions: list[dict] = []
    if fidelity == "benchmark":
        # 与 run_agent --benchmark 同一份代码：先放开上限，再以 force_full 做保真解析
        _load_run_agent().apply_benchmark_env()
    if fidelity in ("deploy", "benchmark"):
        from spatial_explorer.agent_runtime.fidelity_resolver import apply_fidelity_env
        decisions = apply_fidelity_env(n_spots=adata.n_obs, n_genes=adata.n_vars,
                                       force_full=(fidelity == "benchmark"),
                                       tissue=(spec.get("tissue_context") or None))
    for key, val in RESOURCE_ENV.get(function, {}).items():
        if val.startswith("@"):
            val = spec.get(val[1:]) or ""
        # 只有路径类变量才拼成绝对路径；标签列名等保持原样
        if val and key.endswith(("_H5AD", "_CSV", "_H5")) and not os.path.isabs(val):
            val = str(REPO / val)
        if val:
            os.environ[key] = val
    if tool_env and tool and tool != "agent-default":   # agent-default: pin nothing, the agent's own default decides
        os.environ[tool_env] = tool
    return decisions


def _run_template(template: str, cache: Path, adata) -> tuple[str, dict]:
    sys.path.insert(0, str(REPO / "src"))
    from spatial_explorer.agents.analyst_agent import AnalystAgent

    gen = {"svg": AnalystAgent._direct_svg_template, "deconvolution": AnalystAgent._direct_deconvolution_template,
           "cell_type": AnalystAgent._direct_cell_type_template,
           "cell_communication": AnalystAgent._direct_cell_communication_template,
           "pathway": AnalystAgent._direct_pathway_template, "grn": AnalystAgent._direct_grn_template,
           "qc": AnalystAgent._direct_qc_template}[template]
    code = gen()
    ns: dict = {"ADATA_PATH": str(cache), "adata": adata, "__name__": "__template__"}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile(code, f"<{template} direct template>", "exec"), ns)  # noqa: S102 — 执行智能体自己的模板
    return buf.getvalue(), ns


def worker(function: str, tool: str, run_root: Path, fidelity: str = "none", dataset: str | None = None) -> int:
    t0 = time.time()
    spec_f = dict(FUNCTIONS[function])
    if dataset:
        spec_f["dataset"] = dataset
    result: dict = {"function": function, "tool": tool, "dataset": spec_f["dataset"]}
    log_path = run_root / "template_stdout.log"
    try:
        run_agent = _load_run_agent()
        ds = run_agent.DATASETS[spec_f["dataset"]]
        cache = run_root / "data" / "adata_cache.h5ad"
        adata = _write_cache(run_agent, spec_f["dataset"], cache)
        result["n_obs"], result["n_vars"] = int(adata.n_obs), int(adata.n_vars)
        decisions = _set_env(function, ds, adata, spec_f.get("tool_env"), tool, fidelity)
        result["fidelity_mode"] = fidelity
        result["fidelity_applied"] = [d["key"] for d in decisions if d.get("applied")]
        stdout = ""
        if spec_f.get("needs_svg_first"):   # 通路的输入来自同一次运行里 SVG 的结果
            os.environ["SPATIAL_EXPLORER_SVG_TOOL"] = "sparkx"
            out_svg, ns_svg = _run_template("svg", cache, adata)
            adata = ns_svg.get("adata", adata)
            stdout += "=== SVG (prerequisite) ===\n" + out_svg
        out, ns = _run_template(spec_f["template"], cache, adata)
        stdout += out
        # 与 AnalystAgent 每步之后追加的持久化单元相同：把内核里的 adata 写回 ADATA_PATH。
        # 流水线的打分钩子（如细胞类型准确率）从这个缓存里读预测列，不写回就读不到。
        try:
            ns.get("adata", adata).write_h5ad(cache)
        except Exception as exc:  # noqa: BLE001 — 写回失败要记下，但不改变工具本身的判定
            stdout += f"\nPERSIST_FAILED: {type(exc).__name__}: {exc}\n"
        log_path.write_text(stdout, encoding="utf-8")
        bridge = run_root / "csv" / spec_f["bridge"]
        produced = sorted(p.name for p in bridge.iterdir() if p.is_dir()) if bridge.is_dir() else []
        files = sorted(str(p.relative_to(run_root)) for p in bridge.rglob("*") if p.is_file()) if bridge.is_dir() else []
        fallback_lines = [l for l in stdout.splitlines() if spec_f["fallback"] in l]
        result.update({"bridge_dirs": produced, "n_output_files": len(files), "output_files": files[:20]})
        if fallback_lines:
            result.update(status="FALLBACK", reason=" | ".join(fallback_lines)[:600])
        elif not files:
            result.update(status="FAIL", reason="no adapter output under " + spec_f["bridge"])
        else:
            result["status"] = "PASS"
    except Exception as exc:  # noqa: BLE001 — 记录每个工具的失败，不中断整批
        result.update(status="FAIL", reason=f"{type(exc).__name__}: {exc}"[:600],
                      traceback=traceback.format_exc()[-3000:])
    result["elapsed_s"] = round(time.time() - t0, 1)
    if not dataset:   # 逐数据集模式保留缓存：打分钩子要从里面读真值和预测，打完分由编排脚本删除
        with contextlib.suppress(Exception):
            (run_root / "data" / "adata_cache.h5ad").unlink()      # 省磁盘：缓存可由登记表重建
    (run_root / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str),
                                          encoding="utf-8")
    return 0


# ───────────────────────── 空间域识别：matrix_cell.py ─────────────────────────
def prepare_sdd_cache(dataset: str) -> Path:
    run_dir = OUT / "_sdd_run"
    cache = run_dir / dataset / "data" / "adata_cache.h5ad"
    if not cache.exists():
        _write_cache(_load_run_agent(), dataset, cache)
    return run_dir


# SDD tools that live in their own conda env (scripts/build_tool_env_matrix.py,
# ISOLATED_ENV_TOOLS): the matrix runs matrix_cell.py under that env's python, as
# the production pipeline does, instead of the analysis env where they may be
# missing or on the wrong torch build.
SDD_TOOL_ENV = {
    "deepst": "modern_pyg", "sedr": "modern_pyg", "staligner": "modern_pyg",
    "ccst": "legacy_pyg", "const": "legacy_pyg", "spaceflow": "legacy_pyg",
    "adept": "legacy_pyg", "spacel": "legacy_pyg",
    "mender": "mender_env", "nicheformer": "nicheformer_env", "cellcharter": "cellcharter_env",
}
CONDA_ENVS = Path(os.environ.get("SPATIAL_EXPLORER_CONDA_ENVS", str(Path.home() / "miniforge3" / "envs")))


def _sdd_python(tool: str) -> str:
    env = SDD_TOOL_ENV.get(tool)
    if env:
        py = CONDA_ENVS / env / "bin" / "python"
        if py.is_file():
            return str(py)
    return PY


def run_sdd_tool(tool: str, timeout: int, fidelity: str = "none", dataset: str | None = None,
                 out: Path | None = None) -> dict:
    dataset = dataset or FUNCTIONS["spatial_domain_detection"]["dataset"]
    run_dir = prepare_sdd_cache(dataset)
    out = out or OUT / "spatial_domain_detection" / tool
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    result = {"function": "spatial_domain_detection", "tool": tool, "dataset": dataset}
    if not (REPO / "baselines" / "runners" / f"{tool}_runner.py").is_file():
        result.update(status="NO_RUNNER", reason=f"baselines/runners/{tool}_runner.py 不存在", elapsed_s=0.0)
    else:
        python = _sdd_python(tool)
        cmd = [python, "scripts/matrix_cell.py", "--dataset", dataset, "--tool", tool, "--rep", "0",
               "--out", str(out), "--run-dir", str(run_dir.relative_to(REPO))]
        if fidelity == "none":
            cmd += ["--restart-seeds", "0"]   # 接入检查只需一次重启；正式测量仍是 0–4
        result["python"] = python
        rc, log = _spawn(cmd, out / "stdout.log", timeout)
        cell = out / "cell.json"
        info = json.loads(cell.read_text(encoding="utf-8")) if cell.exists() else {}
        result["cell"] = {k: info.get(k) for k in ("ari", "ARI", "pas", "n_clusters_target", "error", "status") if k in info}
        if rc == "TIMEOUT":
            result.update(status="TIMEOUT", reason=f">{timeout}s")
        elif info.get("error") or not info:
            result.update(status="FAIL", reason=(info.get("error") or log[-600:])[:600])
        else:
            result["status"] = "PASS"
        result["elapsed_s"] = round(time.time() - t0, 1)
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return result


# ───────────────────────── 父进程：隔离、超时、汇总 ─────────────────────────
def _spawn(cmd: list[str], log: Path, timeout: int) -> tuple[object, str]:
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w", encoding="utf-8") as fh:
        proc = subprocess.Popen(cmd, cwd=REPO, stdout=fh, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            rc = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)       # 整个进程组，含 R / 子 Python
            proc.wait()
            rc = "TIMEOUT"
    return rc, log.read_text(encoding="utf-8", errors="replace")


def run_function(function: str, tools: list[str], timeout: int, fidelity: str = "none",
                 dataset: str | None = None) -> list[dict]:
    """dataset=None：矩阵模式，产出在 OUT/<功能>/<工具>/；给定 dataset：逐数据集模式，
    产出在 OUT/<功能>/<数据集>/（每个数据集只跑一个工具）。"""
    results = []
    for tool in tools:
        leaf = dataset or tool
        if function == "spatial_domain_detection":
            r = run_sdd_tool(tool, timeout, fidelity, dataset, OUT / function / leaf)
        else:
            run_root = OUT / function / leaf
            if run_root.exists():
                shutil.rmtree(run_root)
            run_root.mkdir(parents=True)
            cmd = [PY, "-W", "ignore", __file__, "--worker", "--function", function, "--tool", tool,
                   "--run-root", str(run_root), "--fidelity", fidelity]
            if dataset:
                cmd += ["--dataset", dataset]
            rc, log = _spawn(cmd, run_root / "worker.log", timeout)
            res_path = run_root / "result.json"
            if rc == "TIMEOUT":
                r = {"function": function, "tool": tool, "dataset": dataset or FUNCTIONS[function]["dataset"],
                     "status": "TIMEOUT", "reason": f">{timeout}s", "elapsed_s": timeout}
                res_path.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
            elif res_path.exists():
                r = json.loads(res_path.read_text(encoding="utf-8"))
            else:
                r = {"function": function, "tool": tool, "dataset": dataset or FUNCTIONS[function]["dataset"],
                     "status": "FAIL", "reason": log[-600:]}
                res_path.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        results.append(r)
        print(f"  {r['status']:9s} {function:26s} {leaf:38s} {r.get('elapsed_s', '')}s  "
              f"{(r.get('reason') or '')[:110]}", flush=True)
    return results


def summarize() -> None:
    rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(OUT.glob("*/*/result.json"))]
    (OUT / "summary.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    by_fn: dict[str, list[dict]] = {}
    for r in rows:
        by_fn.setdefault(r["function"], []).append(r)
    lines = ["# 工具接入矩阵（轻量配置，真实执行路径）", "",
             "| 功能 | 数据集 | 通过 | 兜底 | 失败 | 超时 | 无运行器 |", "|---|---|---:|---:|---:|---:|---:|"]
    for fn in FUNCTIONS:
        rs = by_fn.get(fn, [])
        c = {s: sum(r["status"] == s for r in rs) for s in ("PASS", "FALLBACK", "FAIL", "TIMEOUT", "NO_RUNNER")}
        lines.append(f"| {fn} | {FUNCTIONS[fn]['dataset']} | {c['PASS']} | {c['FALLBACK']} | {c['FAIL']} | "
                     f"{c['TIMEOUT']} | {c['NO_RUNNER']} |")
    lines += ["", "## 逐工具", "", "| 功能 | 工具 | 状态 | 用时(s) | 原因 |", "|---|---|---|---:|---|"]
    for fn in FUNCTIONS:
        for r in sorted(by_fn.get(fn, []), key=lambda x: x["tool"]):
            reason = (r.get("reason") or "").replace("|", "/").replace("\n", " ")[:160]
            lines.append(f"| {fn} | {r['tool']} | {r['status']} | {r.get('elapsed_s', '')} | {reason} |")
    (OUT / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:14]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--function", default=None)
    ap.add_argument("--tools", default=None, help="逗号分隔；缺省为该功能全部已登记工具")
    ap.add_argument("--timeout", type=int, default=None)
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--tool", default=None)
    ap.add_argument("--run-root", default=None)
    ap.add_argument("--dataset", default=None, help="覆盖该功能的默认数据集（run_agent.DATASETS 的键）")
    ap.add_argument("--out-root", default=None, help="产出根目录，缺省 outputs/tool_matrix_20260923")
    ap.add_argument("--fidelity", default="none", choices=["none", "deploy", "benchmark"],
                    help="none=模板冒烟默认值（轻量，默认）；deploy=部署路径保真解析（小数据会套论文配置）")
    a = ap.parse_args()
    if a.out_root:
        global OUT
        OUT = Path(a.out_root) if Path(a.out_root).is_absolute() else REPO / a.out_root
    if a.summary:
        summarize()
        return 0
    function = canonical(a.function or "")
    if function not in FUNCTIONS:
        ap.error(f"--function 取值：{sorted(set(FUNCTIONS) | set(ALIASES))}")
    if a.worker:
        return worker(function, a.tool, Path(a.run_root), a.fidelity, a.dataset)
    tools = a.tools.split(",") if a.tools else registered_tools(function)
    timeout = a.timeout or FUNCTIONS[function].get("timeout", TIMEOUT_DEFAULT)
    print(f"[matrix] {function}: {len(tools)} 个工具，数据集 {a.dataset or FUNCTIONS[function]['dataset']}，单工具超时 {timeout}s")
    results = run_function(function, tools, timeout, a.fidelity, a.dataset)
    n_pass = sum(r["status"] == "PASS" for r in results)
    print(f"[matrix] {function}: {n_pass}/{len(results)} PASS")
    summarize()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
