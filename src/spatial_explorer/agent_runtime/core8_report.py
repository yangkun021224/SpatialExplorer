"""Explainable confidence report for the executable Core8 pipeline (Phase 4 / G4).

``run_core8_pipeline`` produces an ``AnalysisReport`` whose ``step_results`` and
``core8_evidence_summary`` already hold everything a reader needs — which tool
ran each function, the captured evidence, the validator verdict, consistency
issues, and the gating decision. What is missing is a *synthesized*,
human-readable answer to "why did each function give this result, and how much
should I trust it?".

This module is that synthesis. It is deterministic (no LLM, no I/O beyond the
optional file write) so it can be unit tested and re-run on any saved
``result.json``. Confidence is derived from observable signals, not guessed:

  - step ``status`` ("completed"/"failed"/"skipped")
  - ``validation.validated`` and ``validation.evidence_grounded``
  - ``consistency_issues`` (e.g. an upstream-evidence gap)
  - ``fix_trigger_source`` (did the step need a repair/replan to succeed?)
  - the function's gating ``status`` (``proxy`` = transparent fallback, not a
    benchmark-grade route)

The report intentionally does NOT compare against ground truth or paper targets
(that is Tier-2 / the metrics phase). It explains *what the agent did and how
confident it is*, which is the Tier-1 product deliverable.
"""

from __future__ import annotations

from typing import Any

CORE8_REPORT_SCHEMA_VERSION = "agent_runtime_core8_confidence_report.v1"

_CONFIDENCE_ORDER = {"high": 3, "medium": 2, "low": 1, "failed": 0}


def _as_dict(obj: Any) -> dict:
    """Accept either an AnalysisReport(-like object) or its dict form."""
    if isinstance(obj, dict):
        return obj
    to_dict = getattr(obj, "to_dict", None)
    if callable(to_dict):
        return to_dict()
    # Last resort: pull known attributes.
    return {
        "step_results": getattr(obj, "step_results", []),
        "core8_evidence_summary": getattr(obj, "core8_evidence_summary", None),
        "plan_type": getattr(obj, "plan_type", ""),
    }


def _evidence_token_missing(step: dict) -> bool:
    """True when the function's expected evidence token was not captured."""
    interp = (step.get("interpretation") or "").lower()
    return "evidence token" in interp and "not found" in interp


def score_function_confidence(step: dict, gating_status: str = "ready") -> dict:
    """Deterministic per-step confidence from observable signals.

    Returns ``{"level": high|medium|low|failed, "reasons": [...]}``.
    """
    reasons: list[str] = []
    status = (step.get("status") or "").lower()
    validation = step.get("validation") or {}
    validated = bool(validation.get("validated", False)) if isinstance(validation, dict) else False
    evidence_grounded = bool(validation.get("evidence_grounded", False)) if isinstance(validation, dict) else False
    consistency = step.get("consistency_issues") or []
    fix_source = (step.get("fix_trigger_source") or "").strip()

    if status == "failed":
        return {"level": "failed", "reasons": ["step failed: " + (step.get("error") or "unknown error")]}
    if status != "completed":
        return {"level": "low", "reasons": [f"step status={status or 'unknown'}"]}
    if not validated:
        return {"level": "low", "reasons": ["validator did not confirm the result"]}

    # A step can "complete" by gracefully FALLING BACK when the selected tool
    # fails (e.g. STAMapper subprocess error -> domain-proxy labels; deconv
    # 'no reference' -> marker proxy). The fallback path still emits the base
    # evidence token and validates, so it must be caught explicitly here —
    # otherwise a degraded/failed result is dishonestly reported as high.
    # Note: a function gated as 'proxy' is DESIGNED to use a fallback route
    # (e.g. CCI spatial-contact without an LR resource) — that is the plan, not
    # a failure, and is handled as 'medium' below. Here we only catch a tool
    # FAILURE inside a 'ready' function, where the intended tool was supposed to
    # run but fell back / crashed (e.g. STAMapper subprocess error -> proxy).
    findings_l = (step.get("findings") or "").lower()
    fallback_markers = (
        "_fallback", "no_reference", "failed to complete",
        "subprocess failed", "adapter_fallback",
    )
    if gating_status != "proxy" and any(m in findings_l for m in fallback_markers):
        return {
            "level": "low",
            "reasons": [
                "selected tool fell back or failed — result is a degraded "
                "proxy, not the intended tool's output"
            ],
        }

    level = "high"
    reasons.append("step completed and validator confirmed")
    if gating_status == "proxy":
        level = "medium"
        reasons.append("gated as proxy/fallback route (no benchmark-grade resource)")
    if consistency:
        level = "medium"
        reasons.append(f"consistency issue: {consistency[0]}")
    if fix_source:
        level = "medium"
        reasons.append(f"required a repair step (trigger={fix_source})")
    if _evidence_token_missing(step):
        level = "medium"
        reasons.append("expected evidence token not found in captured output")
    if not evidence_grounded:
        level = "medium"
        reasons.append("validator could not ground the result in captured evidence")
    return {"level": level, "reasons": reasons}


def _primary_tool(step: dict) -> str:
    """The tool that ACTUALLY ran, parsed from the adapter evidence line.

    Adapters print '..._ADAPTER_EVIDENCE: tool=<id> ...'. The blueprint's
    selected_tools[0] is only the rank-1 *candidate* — if a different tool was
    forced or the template fell through candidates, selected_tools[0] would
    mislabel the result. Prefer the executed tool from findings; fall back to
    the rank-1 candidate only when no evidence tool is present.
    """
    import re

    m = re.search(r"\btool=([A-Za-z0-9_]+)", step.get("findings") or "")
    if m:
        return m.group(1)
    tools = step.get("selected_tools") or []
    return str(tools[0]) if tools else "(unknown)"


def _extract_evidence(step: dict) -> dict:
    """Parse the step's *_EVIDENCE line into concrete metrics + artifact files.

    Adapters print '..._EVIDENCE: key=value key=value ...'. We split path-like
    values (the CSV/JSON/figure files that PROVE the result) from numeric/string
    metrics (the key numbers), so the report can say exactly which file and
    which number backs each function.
    """
    import re as _re

    findings = step.get("findings") or ""
    line = ""
    for ln in findings.splitlines():
        if "_EVIDENCE:" in ln or "COMMUNICATION_EVIDENCE" in ln:
            line = ln
            break
    metrics: dict[str, str] = {}
    artifacts: list[str] = []
    for k, v in _re.findall(r"([A-Za-z_]+)=([^\s]+)", line):
        if k == "tool":
            continue
        if "/" in v or v.endswith((".csv", ".json", ".png", ".pdf", ".h5ad")):
            # path-like -> artifact (relative to repo for readability)
            artifacts.append(v.split("SpatialExplorer_Standalone/")[-1])
        elif v not in ("None", ""):
            metrics[k] = v
    return {"metrics": metrics, "artifacts": artifacts}


def build_core8_report(report: Any, references: dict | None = None) -> dict:
    """Build the structured explainable confidence report (dict).

    ``report`` may be an AnalysisReport or its ``to_dict()`` form. Reads
    ``step_results`` + ``core8_evidence_summary``. ``references`` (optional,
    ``{function: [paper, ...]}`` from the internet literature agent) is attached
    per function as related-literature context.
    """
    rd = _as_dict(report)
    evidence = rd.get("core8_evidence_summary") or {}
    steps = rd.get("step_results") or []
    function_status = evidence.get("function_status") or {}
    function_routes = evidence.get("function_routes") or {}
    blocked_reasons = evidence.get("blocked_reasons") or {}

    # Group steps by their core8 function (skill_category). A function can have
    # more than one step (e.g. an original attempt + a repair step).
    by_function: dict[str, list[dict]] = {}
    for step in steps:
        cat = step.get("skill_category") or "(uncategorized)"
        by_function.setdefault(cat, []).append(step)

    executed = evidence.get("executed_functions") or list(by_function.keys())
    functions_report: list[dict] = []
    for func in executed:
        func_steps = by_function.get(func, [])
        if not func_steps:
            continue
        gating = function_status.get(func, "ready")
        # Aggregate confidence across this function's steps = the WORST level
        # (a function is only as trustworthy as its weakest contributing step).
        scored = [
            {**score_function_confidence(s, gating), "step": s}
            for s in func_steps
        ]
        worst = min(scored, key=lambda x: _CONFIDENCE_ORDER[x["level"]])
        primary = func_steps[-1]  # last step = final state for this function
        functions_report.append(
            {
                "function": func,
                "gating_status": gating,
                "route": function_routes.get(func, ""),
                "tool_used": _primary_tool(primary),
                "tool_candidates": primary.get("selected_tools") or [],
                "confidence": worst["level"],
                "confidence_reasons": worst["reasons"],
                "needed_repair": any((s.get("fix_trigger_source") or "") for s in func_steps),
                "n_steps": len(func_steps),
                "elapsed_seconds": round(sum(float(s.get("elapsed_seconds") or 0) for s in func_steps), 1),
                "why": (primary.get("interpretation") or "").strip(),
                **_extract_evidence(primary),
            }
        )

    references = references or {}
    for fr in functions_report:
        refs = references.get(fr["function"])
        if refs:
            fr["references"] = refs

    blocked = [
        {"function": f, "reasons": blocked_reasons.get(f, ["resource/precondition missing"])}
        for f in (evidence.get("blocked_functions") or [])
    ]

    # Overall confidence = worst executed-function confidence (excluding failed).
    levels = [f["confidence"] for f in functions_report] or ["low"]
    overall = min(levels, key=lambda lv: _CONFIDENCE_ORDER.get(lv, 0))

    return {
        "schema_version": CORE8_REPORT_SCHEMA_VERSION,
        "dataset_name": evidence.get("dataset_name", ""),
        "platform_guess": evidence.get("platform_guess", ""),
        "gating": {
            "status_counts": evidence.get("status_counts", {}),
            "executed_functions": executed,
            "blocked_functions": evidence.get("blocked_functions", []),
        },
        "functions": functions_report,
        "blocked": blocked,
        "overall_confidence": overall,
        "limitations": [
            "Confidence reflects execution/validation signals only; it is NOT a "
            "benchmark accuracy claim. Ground-truth/paper-target comparison is "
            "out of scope for this product report (Tier-2 metrics phase).",
            "Proxy-gated functions use transparent fallbacks, not benchmark-grade routes.",
        ],
    }


def render_core8_report_markdown(struct: dict) -> str:
    """Render the structured report as human-readable Markdown."""
    badge = {"high": "🟢 高", "medium": "🟡 中", "low": "🔴 低", "failed": "⛔ 失败"}
    lines: list[str] = []
    lines.append(f"# 分析报告:{struct.get('dataset_name') or '(dataset)'}")
    lines.append("")
    lines.append(f"- 平台推断:`{struct.get('platform_guess')}`")
    g = struct.get("gating", {})
    lines.append(f"- 功能门控:{g.get('status_counts', {})}")
    lines.append(f"- **整体置信度:{badge.get(struct.get('overall_confidence'), struct.get('overall_confidence'))}**")
    lines.append("")
    lines.append("## 各功能结果与置信度")
    lines.append("")
    lines.append("| 功能 | 工具 | 门控 | 置信度 | 依据 |")
    lines.append("|---|---|---|---|---|")
    for f in struct.get("functions", []):
        reasons = "; ".join(f.get("confidence_reasons", []))[:160]
        repair = " (含修复步)" if f.get("needed_repair") else ""
        lines.append(
            f"| {f['function']} | `{f['tool_used']}`{repair} | {f['gating_status']} | "
            f"{badge.get(f['confidence'], f['confidence'])} | {reasons} |"
        )
    lines.append("")
    if struct.get("blocked"):
        lines.append("## 未执行(门控跳过)的功能")
        lines.append("")
        for b in struct["blocked"]:
            lines.append(f"- **{b['function']}**:{'; '.join(b['reasons'])}")
        lines.append("")
    lines.append("## 每个功能:为什么得到这个结果")
    lines.append("")
    for f in struct.get("functions", []):
        lines.append(f"### {f['function']}  ·  {badge.get(f['confidence'], f['confidence'])}")
        lines.append(f"- 选用工具:`{f['tool_used']}`(候选:{', '.join(map(str, f.get('tool_candidates', [])))})")
        lines.append(f"- 门控/路由:{f['gating_status']} / {f.get('route') or '(n/a)'}")
        lines.append(f"- 置信依据:{'; '.join(f.get('confidence_reasons', []))}")
        metrics = f.get("metrics") or {}
        if metrics:
            lines.append("- 关键指标(证据数值):" + ", ".join(f"`{k}={v}`" for k, v in metrics.items()))
        artifacts = f.get("artifacts") or []
        if artifacts:
            lines.append("- 证明文件(可查):" + "; ".join(f"`{a}`" for a in artifacts))
        why = f.get("why") or "(无解释文本)"
        lines.append(f"- 过程/原因分析:\n\n{why}\n")
        refs = f.get("references") or []
        if refs:
            lines.append("- 相关文献(联网检索,供人工参考/验证 — 非本结果的证明):")
            for r in refs:
                lines.append(
                    f"    - [{r.get('title', '')}]({r.get('url', '')}) "
                    f"({r.get('year', '')}, {r.get('source', '')})"
                )
            lines.append("")
    lines.append("## 局限说明")
    for lim in struct.get("limitations", []):
        lines.append(f"- {lim}")
    lines.append("")
    return "\n".join(lines)


def write_core8_report(report: Any, out_dir, *, filename_stem: str = "analysis_report",
                       references: dict | None = None) -> dict:
    """Build + write the report as ``<stem>.json`` and ``<stem>.md`` under out_dir.

    Returns ``{"json_path", "md_path", "report": <struct>}``. Never raises on
    write issues beyond what the filesystem surfaces; callers may ignore the
    return value.
    """
    import json
    from pathlib import Path

    struct = build_core8_report(report, references=references)
    md = render_core8_report_markdown(struct)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / f"{filename_stem}.json"
    md_path = out / f"{filename_stem}.md"
    json_path.write_text(json.dumps(struct, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(md, encoding="utf-8")
    return {"json_path": str(json_path), "md_path": str(md_path), "report": struct}
