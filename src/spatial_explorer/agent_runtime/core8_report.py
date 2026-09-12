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

# Frozen offline calibration for accuracy-aware SDD confidence (E3->E5 fix). The CHOSEN domain column's
# blind PAS (MENDER spatial-coherence, GT-free, lower=better) predicts a low-ARI spatial-domain result at
# AUROC~0.68 (E3, n=207 records). This operating point was picked offline on n=18 spatial-domain-GT runs
# (balanced-acc 0.97; it sits just above the reliable DLPFC band, PAS<=0.019). When the chosen PAS exceeds
# it, confidence is capped high->medium so the label tracks reliability, not just clean execution. GT was
# used ONLY offline to pick this number and NEVER enters the live decision (PAS is 100% GT-free). Cap only,
# never raises; absent PAS -> unchanged. See scripts/evolution/calibrate_sdd_pas_confidence.py and
# docs/tier2/sdd_confidence_calibration_design.md.
_SDD_PAS_CAP_MEDIUM_ABOVE = 0.0226


def _as_dict(obj: Any) -> dict:
    """Accept either an AnalysisReport(-like object) or its dict form."""
    if isinstance(obj, dict):
        return obj
    to_dict = getattr(obj, "to_dict", None)
    if callable(to_dict):
        d = to_dict()
        if isinstance(d, dict):
            return d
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


def _pathway_significant_count(step: dict):
    """Pathways passing significance, parsed from the adapter evidence line
    (``prerank_sig=<n>`` / ``ora_sig=<n>`` / ``n_significant=<n>``).

    Returns ``None`` when the run did not report significance (so callers can
    distinguish 'no significant terms' from 'not measured').
    """
    import re as _re
    findings = step.get("findings") or ""
    sig = None
    for m in _re.finditer(r"\b(?:prerank_sig|ora_sig|n_significant)=(\d+)", findings):
        sig = (sig or 0) + int(m.group(1))
    return sig


def _sdd_blind_pas(step: dict):
    """The CHOSEN domain column's blind PAS (GT-free spatial coherence), parsed from the
    ``SDD_BLIND_PAS=<value>`` token the orchestrator writes into the SDD step findings.

    Returns ``None`` when absent (older runs, or a non-SDD step) so confidence stays unchanged —
    the accuracy-aware cap is strictly additive and backward-compatible.
    """
    import re as _re
    m = _re.search(r"\bSDD_BLIND_PAS=([0-9]*\.?[0-9]+)", step.get("findings") or "")
    return float(m.group(1)) if m else None


def _sdd_rank_veto(step: dict):
    """The CHOSEN domain column's rank-veto verdict, parsed from the
    ``SDD_RANK_VETO=<state>;n_domains=..;supported=..;n_null=..;reasons=..`` token
    that ``agent_runtime.rank_veto`` writes into the SDD step findings.

    Returns ``None`` when absent, which happens for older runs, non-SDD steps, and --
    deliberately -- whenever the battery could not judge the partition at all. An
    absent verdict is not a passing one, so confidence stays wherever the other
    signals put it rather than being credited for a test that never ran.

    Where the PAS cap leans on a threshold fitted offline on labelled (PAS, ARI)
    pairs, this verdict carries its own error rate: a partition with no signal
    clears every one of ``n_null`` self-generated controls with probability
    1/(n_null+1) by exchangeability, known before any data is seen.
    """
    import re as _re
    text = step.get("findings") or ""
    m = _re.search(r"\bSDD_RANK_VETO=(pass|fail|indeterminate);n_domains=(\d+);"
                   r"supported=(\d+);n_null=(\d+);repeats=(\d+)/(\d+);"
                   r"reasons=([^\s]*)", text)
    if not m:
        return None
    return {
        "state": m.group(1),
        "passed": m.group(1) == "pass",
        "indeterminate": m.group(1) == "indeterminate",
        "n_domains": int(m.group(2)),
        "n_supported_domains": int(m.group(3)),
        "n_null": int(m.group(4)),
        "repeat_passes": int(m.group(5)),
        "repeats": int(m.group(6)),
        "reasons": [r for r in m.group(7).split(",") if r and r != "-"],
    }


def _sdd_pas_calibration(step: dict):
    """Whether the frozen PAS threshold was fitted on anything like this section,
    parsed from the ``SDD_PAS_CALIBRATION=`` token the orchestrator writes.

    Returns ``None`` when absent, and absent means "not established", so the cap
    keeps its long-standing behaviour on runs that predate the token rather than
    silently changing what older reports meant.
    """
    import re as _re
    m = _re.search(r"\bSDD_PAS_CALIBRATION=(in_domain|excluded_at_fitting|unseen);"
                   r"in_domain=(yes|no);matched=([^\s]*)", step.get("findings") or "")
    if not m:
        return None
    return {"state": m.group(1), "in_domain": m.group(2) == "yes",
            "matched": None if m.group(3) == "-" else m.group(3)}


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
    # F3: do NOT imply a figure/VLM check happened when none did. The visual
    # (VLM) validation only counts if it actually produced evidence; otherwise
    # the result is grounded in captured text/CSV evidence only — say so honestly.
    if step.get("visual_evidence"):
        reasons.append("step completed; grounded in captured evidence + visual (VLM) check")
    else:
        reasons.append("step completed; grounded in captured text/CSV evidence "
                       "(no visual/VLM validation performed)")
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
    # 16.7: a BOUNDED / smoke-scale / subsample run is not a full-confidence result — it covered
    # only part of the data (e.g. QC scored 2500/3611 spots; evidence_level=bounded_bridge_smoke).
    # 'Completed' is not the same as 'full-scale'; cap such a step at medium, honestly.
    if level == "high":
        _fl = (step.get("findings") or "").lower()
        if any(k in _fl for k in ("bounded_bridge_smoke", "evidence_level=bounded",
                                  "subsample_not_analysis", "bounded_spacci")):
            level = "medium"
            reasons.append("bounded / smoke-scale run (partial coverage or subsample), not full-scale")

    # C2 (last, so nothing raises it back up): a pathway-enrichment step that
    # produced ZERO statistically significant terms is a null result and must not
    # be reported as high confidence. Only fires when significance was measured.
    if step.get("skill_category") == "pathway_enrichment":
        _sig = _pathway_significant_count(step)
        if _sig is not None and _sig == 0:
            level = "low"
            reasons.append("no pathway passed significance (FDR<0.05) — null enrichment")

    # Accuracy-aware cap (SDD, E3->E5): a cleanly-EXECUTED spatial-domain result can still be
    # unreliable. The chosen column's blind PAS (GT-free) predicts a low-ARI result (E3, AUROC~0.68);
    # when it is in the offline-calibrated low-reliability range, cap high->medium so confidence
    # tracks accuracy, not just execution. Cap only (never raises); absent PAS -> unchanged.
    if level == "high" and step.get("skill_category") == "spatial_domain_detection":
        _pas = _sdd_blind_pas(step)
        _cal = _sdd_pas_calibration(step)
        # tau was fitted on sections whose ground truth is a domain partition, and
        # the fit deliberately discarded the rest. Firing it outside that set is an
        # extrapolation, not a calibrated decision, so out there the cap is withheld
        # and said so. What still judges the partition is the rank veto below, whose
        # error rate needs no calibration set.
        if _cal is not None and not _cal["in_domain"]:
            # Out here the threshold has no authority, and neither does anything
            # else: no signal in this report has been shown to track reliability
            # on a section like this one. So the level is capped rather than
            # granted. Withholding tau must not read as a clean bill of health --
            # "we cannot calibrate here" is a reason for less confidence, not
            # more, which is the answer TRACE-ST's calibration layer gives when
            # it returns not_calibrated instead of a number.
            level = "medium"
            _seen = f"(PAS={_pas:.3f}) " if _pas is not None else ""
            reasons.append(
                f"the frozen reliability threshold ({_SDD_PAS_CAP_MEDIUM_ABOVE}) was fitted "
                f"on sections whose ground truth is a domain partition, and this one is "
                f"{_cal['state'].replace('_', ' ')}; the blind spatial-coherence signal "
                f"{_seen}is recorded but not applied, and confidence is capped at medium "
                "because nothing here has been calibrated to vouch for it")
        elif _pas is not None and _pas > _SDD_PAS_CAP_MEDIUM_ABOVE:
            level = "medium"
            reasons.append(
                f"blind spatial-coherence signal (PAS={_pas:.3f}) is in the low-reliability "
                "range (offline-calibrated, AUROC≈0.68) — capped at medium")

    # Rank veto on the chosen partition. Where the PAS cap says "this score sits in a
    # range that was associated with poor results on the sections we calibrated on",
    # this says "this partition failed a test it could have passed, and something with
    # no signal fails that test only 1/(n_null+1) of the time". That is harder
    # evidence and needs no calibration set, so it drops to the report's own
    # not-validated state rather than merely capping. Drop-only: it never raises a
    # level, and an absent verdict leaves everything untouched.
    if step.get("skill_category") == "spatial_domain_detection":
        _veto = _sdd_rank_veto(step)
        if _veto is not None and _veto["state"] == "fail":
            from spatial_explorer.agent_runtime.rank_veto import veto_may_gate
            _rate = 1.0 / (_veto["n_null"] + 1)
            _why = ", ".join(_veto["reasons"]) or "unspecified"
            # The verdict is always reported. Whether it may lower a level is a
            # separate question, and the answer is no until the test has been
            # shown to track quality on data of this kind -- see
            # rank_veto.VETO_GATING_DOMAIN, which is empty because on the twelve
            # DLPFC sections its second axis runs the wrong way against ARI
            # (rho = -0.427). Holding the imported test to a lower bar than tau
            # would be incoherent.
            _cal = _sdd_pas_calibration(step)
            _context = (_cal or {}).get("matched") or ""
            if veto_may_gate(_context) and level in ("high", "medium"):
                level = "low"
                reasons.append(
                    f"the chosen partition did not survive its own controls ({_why}); "
                    f"a partition with no signal clears them with probability {_rate:.4f}, "
                    "a rate that needs no calibration set — not validated")
            else:
                reasons.append(
                    f"the chosen partition did not survive its own controls ({_why}), "
                    f"false-alarm rate {_rate:.4f}; recorded but NOT used to lower "
                    "confidence, because this test has not been shown to track result "
                    "quality on data of this kind")
        elif _veto is not None and _veto["indeterminate"]:
            # Reported, never acted on. The battery could not decide, and a gate
            # that cannot decide must say so rather than pick a side.
            reasons.append(
                f"the controls on the chosen partition did not agree across "
                f"{_veto['repeats']} repeats ({_veto['repeat_passes']} passed) — "
                "too close to call, confidence left unchanged")
        elif _veto is not None and _veto["passed"]:
            reasons.append(
                f"chosen partition survived its own controls; "
                f"{_veto['n_supported_domains']} of {_veto['n_domains']} domains also hold "
                "up individually (credence and resolution reported apart)")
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

    findings = step.get("findings") or ""
    # Adapter evidence form: '..._ADAPTER_EVIDENCE: tool=<id> ...'
    m = re.search(r"\btool=([A-Za-z0-9_]+)", findings)
    if m:
        return m.group(1)
    # DIRECT-mode markers (esp. SDD which runs several methods): the tool that
    # ACTUALLY started/imported, not the rank-1 candidate.
    m = re.search(r"(?:REAL_TOOL_IMPORTED|DIRECT_TOOL_START)\s*[:=]\s*([A-Za-z0-9_]+)", findings)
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


def build_core8_report(report: Any, references: dict | None = None,
                       benchmark_metrics: list | None = None) -> dict:
    """Build the structured explainable confidence report (dict).

    ``report`` may be an AnalysisReport or its ``to_dict()`` form. Reads
    ``step_results`` + ``core8_evidence_summary``. ``references`` (optional,
    ``{function: [paper, ...]}`` from the internet literature agent) is attached
    per function as related-literature context. ``benchmark_metrics`` (optional,
    list of ``{function, metric, agent_value, target_value, best_method, delta}``)
    is a post-hoc single-dataset accuracy comparison vs the paper target.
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
        # C10/C7: if the selected tool FELL BACK to a proxy route, the reported
        # tool_used must say so (not headline the tool that never produced the
        # result), and the realized route is surfaced even when the *planned*
        # gate was 'ready'.
        _findings_primary = (primary.get("findings") or "")
        _fell_back = ("_ADAPTER_FALLBACK" in _findings_primary
                      or "_FALLBACK:" in _findings_primary)
        _tool = _primary_tool(primary)
        functions_report.append(
            {
                "function": func,
                "gating_status": gating,
                "route": function_routes.get(func, ""),
                "realized_route": "fallback_proxy" if _fell_back else "primary",
                "tool_used": (f"{_tool} (fell back to proxy route)"
                              if _fell_back else _tool),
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
        "benchmark_metrics": list(benchmark_metrics or []),
        "limitations": [
            "Confidence reflects execution/validation signals; any benchmark metric "
            "shown below is a post-hoc, single-dataset comparison (ground truth read "
            "only for scoring, never for tool selection).",
            "Tool-selection priors may bias method choice; a blind-selection, "
            "multi-seed evaluation across datasets is the Tier-2 scope.",
            "Proxy-gated functions use transparent fallbacks, not benchmark-grade routes.",
        ],
    }


def render_core8_report_markdown(struct: dict) -> str:
    """Render the structured report as human-readable Markdown."""
    badge = {"high": "🟢 High", "medium": "🟡 Medium", "low": "🔴 Low", "failed": "⛔ Failed"}
    lines: list[str] = []
    lines.append(f"# Analysis Report: {struct.get('dataset_name') or '(dataset)'}")
    lines.append("")
    lines.append(f"- Platform (inferred): `{struct.get('platform_guess')}`")
    g = struct.get("gating", {})
    lines.append(f"- Function gating: {g.get('status_counts', {})}")
    _oc = struct.get("overall_confidence") or "unknown"
    lines.append(f"- **Overall confidence: {badge.get(_oc, _oc)}** "
                 "_(execution/validation confidence — not benchmark accuracy)_")
    lines.append("")
    lines.append("## Per-function results and confidence")
    lines.append("")
    lines.append("| Function | Tool | Gating | Confidence | Basis |")
    lines.append("|---|---|---|---|---|")
    for f in struct.get("functions", []):
        reasons = "; ".join(f.get("confidence_reasons", []))[:160]
        repair = " (incl. repair step)" if f.get("needed_repair") else ""
        lines.append(
            f"| {f['function']} | `{f['tool_used']}`{repair} | {f['gating_status']} | "
            f"{badge.get(f['confidence'], f['confidence'])} | {reasons} |"
        )
    lines.append("")
    if struct.get("benchmark_metrics"):
        lines.append("## Benchmark metric (single dataset, vs paper target)")
        lines.append("")
        lines.append(
            "| Function | Metric | Agent (blind) | Paper target | Best method | Δ vs paper |"
        )
        lines.append("|---|---|---|---|---|---|")
        oracle_notes: list[str] = []
        for m in struct["benchmark_metrics"]:
            delta = m.get("delta")
            delta_s = f"{delta:+.4f}" if isinstance(delta, (int, float)) else "(n/a)"
            lines.append(
                f"| {m.get('function')} | {m.get('metric')} | {m.get('agent_value')} | "
                f"{m.get('target_value')} | {m.get('best_method')} | {delta_s} |"
            )
            # Transparency: if the GT-best tool differs from the blindly chosen one,
            # surface the oracle ceiling separately so it is never conflated with
            # the blind result that the leaderboard comparison uses.
            ov, om = m.get("oracle_best_value"), m.get("oracle_best_method")
            am = m.get("agent_method")
            if om and am and om != am and ov is not None:
                oracle_notes.append(
                    f"{m.get('metric')}: oracle best-of-tools = {ov} ({om}), "
                    f"vs blind {m.get('agent_value')} ({am})"
                )
        _bases = {str(m.get("selection_basis", "")) for m in struct["benchmark_metrics"]
                  if m.get("function") == "spatial_domain_detection"}
        if "blind_biology" in _bases:
            _how = ("GT-free signals — spatial coherence (PAS), with biology marker-agreement "
                    "breaking PAS ties among equally-coherent candidates")
        elif "blind_pas" in _bases:
            _how = "GT-free spatial coherence (PAS)"
        else:
            _how = "a GT-free signal (PAS unavailable; best-ARI fallback shown)"
        lines.append("")
        lines.append(
            "> Note: the **Agent (blind)** value is the domain column selected WITHOUT "
            f"ground truth — by {_how}, mirroring the live pipeline. Ground truth is read "
            "ONLY to score that blindly chosen column, never to decide which column to report."
        )
        if oracle_notes:
            lines.append(">")
            lines.append(
                "> Oracle ceiling (best-of-tools selected WITH ground truth — shown for "
                "reference only, NOT the blind result): " + "; ".join(oracle_notes) + "."
            )
        lines.append("")
    if struct.get("blocked"):
        lines.append("## Not executed (skipped by gating)")
        lines.append("")
        for b in struct["blocked"]:
            lines.append(f"- **{b['function']}**: {'; '.join(b['reasons'])}")
        lines.append("")
    lines.append("## Per function: why this result")
    lines.append("")
    for f in struct.get("functions", []):
        lines.append(f"### {f['function']}  ·  {badge.get(f['confidence'], f['confidence'])}")
        lines.append(f"- Tool used: `{f['tool_used']}` (candidates: {', '.join(map(str, f.get('tool_candidates', [])))})")
        lines.append(f"- Gating / route: {f['gating_status']} / {f.get('route') or '(n/a)'}")
        lines.append(f"- Confidence basis: {'; '.join(f.get('confidence_reasons', []))}")
        metrics = f.get("metrics") or {}
        if metrics:
            lines.append("- Key metrics (evidence values): " + ", ".join(f"`{k}={v}`" for k, v in metrics.items()))
        artifacts = f.get("artifacts") or []
        if artifacts:
            lines.append("- Proof files (verifiable): " + "; ".join(f"`{a}`" for a in artifacts))
        why = f.get("why") or "(no interpretation text)"
        lines.append(f"- Process / reasoning:\n\n{why}\n")
        refs = f.get("references") or []
        if refs:
            lines.append("- Related literature (web-retrieved, for human reference/validation — NOT proof of this result):")
            for r in refs:
                lines.append(
                    f"    - [{r.get('title', '')}]({r.get('url', '')}) "
                    f"({r.get('year', '')}, {r.get('source', '')})"
                )
            lines.append("")
    lines.append("## Limitations")
    for lim in struct.get("limitations", []):
        lines.append(f"- {lim}")
    lines.append("")
    return "\n".join(lines)


def write_core8_report(report: Any, out_dir, *, filename_stem: str = "analysis_report",
                       references: dict | None = None,
                       benchmark_metrics: list | None = None) -> dict:
    """Build + write the report as ``<stem>.json`` and ``<stem>.md`` under out_dir.

    Returns ``{"json_path", "md_path", "report": <struct>}``. Never raises on
    write issues beyond what the filesystem surfaces; callers may ignore the
    return value.
    """
    import json
    from pathlib import Path

    struct = build_core8_report(report, references=references,
                                benchmark_metrics=benchmark_metrics)
    md = render_core8_report_markdown(struct)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / f"{filename_stem}.json"
    md_path = out / f"{filename_stem}.md"
    json_path.write_text(json.dumps(struct, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(md, encoding="utf-8")
    return {"json_path": str(json_path), "md_path": str(md_path), "report": struct}
