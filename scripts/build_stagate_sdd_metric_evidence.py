#!/usr/bin/env python3
"""Build bounded STAGATE SDD metric evidence from retained Agent outputs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import anndata as ad

from spatial_explorer.ground_truth import compute_ari_nmi, compute_pas


SCHEMA_VERSION = "stagate_sdd_metric_evidence.v1"
DEFAULT_H5AD = Path("outputs/core8_real_chained_wt4_20260605_173404_rerun/data/adata_cache.h5ad")
DEFAULT_AGENT_EVIDENCE = Path("outputs/core8_real_chained_wt4_20260605_173404_rerun")
DEFAULT_OUT_JSON = Path("data/derived/_audits/sdd_trials/stagate_sdd_metric_evidence.v1.json")
DEFAULT_OUT_MD = Path("docs/STAGATE_SDD_METRIC_EVIDENCE_20260606.md")


def build_stagate_sdd_metric_evidence(
    *,
    h5ad_path: Path,
    domain_column: str = "stagate_domains",
    truth_column: str = "region",
    agent_evidence: Path | None = DEFAULT_AGENT_EVIDENCE,
) -> dict[str, Any]:
    """Compute ARI/NMI/PAS for a retained STAGATE domain column."""
    adata = ad.read_h5ad(h5ad_path)
    if domain_column not in adata.obs.columns:
        raise ValueError(f"missing STAGATE domain column: {domain_column}")
    if truth_column not in adata.obs.columns:
        raise ValueError(f"missing truth column: {truth_column}")
    if "spatial" not in adata.obsm:
        raise ValueError("missing adata.obsm['spatial'] for PAS")

    ari_nmi = compute_ari_nmi(adata.obs[truth_column], adata.obs[domain_column])
    pas = compute_pas(adata.obs[domain_column], adata.obsm["spatial"], k=10)
    domains = adata.obs[domain_column].astype(str)
    truth = adata.obs[truth_column].astype(str)
    metrics = {
        "domain_column": domain_column,
        "truth_column": truth_column,
        "n_domains": int(domains.nunique(dropna=True)),
        "n_truth_classes": int(truth.nunique(dropna=True)),
        "n_obs": int(adata.n_obs),
        "n_vars": int(adata.n_vars),
        "ari": ari_nmi["ari"],
        "nmi": ari_nmi["nmi"],
        "n_gt_evaluated": ari_nmi["n_gt_evaluated"],
        "pas": pas["pas"],
        "pas_k": pas["pas_k"],
        "pas_n_abnormal": pas["pas_n_abnormal"],
        "pas_n_evaluated": pas["pas_n_evaluated"],
        "metrics_claim": "bounded_retained_stagate_route_metric_evidence",
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "function": "spatial_domain_detection",
        "tool": "stagate",
        "source_tool": "stagate_domains",
        "evidence_level": "bounded_retained_agent_output_metric_table",
        "benchmark_claim_ready": False,
        "paper_aligned": False,
        "not_full_sdd_leaderboard": True,
        "agent_evidence": agent_evidence.as_posix() if agent_evidence is not None else None,
        "h5ad_path": h5ad_path.as_posix(),
        "metrics": metrics,
        "claim_boundary": (
            "This is bounded metric evidence computed from a retained Agent/Core8 STAGATE domain output. "
            "It is not a paper-aligned STAGATE leaderboard run."
        ),
        "warnings": [
            "Counts as STAGATE metric evidence only because a retained stagate_domains artifact and explicit ARI/NMI/PAS table are present.",
            "Do not infer BASS or selected_tools evidence from this artifact.",
        ],
    }


def _fmt(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.6f}"
    return str(value)


def write_stagate_sdd_metric_evidence(
    payload: dict[str, Any],
    *,
    out_json: Path,
    out_md: Path | None = DEFAULT_OUT_MD,
) -> tuple[Path, Path | None]:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    if out_md is None:
        return out_json, None

    metrics = payload["metrics"]
    lines = [
        "# STAGATE SDD Metric Evidence",
        "",
        "Updated: 2026-06-06",
        "",
        "## Scope",
        "",
        payload["claim_boundary"],
        "",
        "## Summary",
        "",
        f"- function: `{payload['function']}`",
        f"- tool: `{payload['tool']}`",
        f"- source tool: `{payload['source_tool']}`",
        f"- evidence level: `{payload['evidence_level']}`",
        f"- benchmark claim-ready: `{str(payload['benchmark_claim_ready']).lower()}`",
        f"- paper aligned: `{str(payload['paper_aligned']).lower()}`",
        f"- domain column: `{metrics['domain_column']}`",
        f"- truth column: `{metrics['truth_column']}`",
        f"- n_obs/n_vars: `{metrics['n_obs']}/{metrics['n_vars']}`",
        f"- n_domains/n_truth_classes: `{metrics['n_domains']}/{metrics['n_truth_classes']}`",
        f"- ARI: `{_fmt(metrics['ari'])}`",
        f"- NMI: `{_fmt(metrics['nmi'])}`",
        f"- PAS: `{_fmt(metrics['pas'])}`",
        f"- PAS k/evaluated: `{metrics['pas_k']}/{metrics['pas_n_evaluated']}`",
        "",
        "## Files",
        "",
        f"- Agent evidence: `{payload.get('agent_evidence', '')}`",
        f"- retained H5AD: `{payload['h5ad_path']}`",
        "",
        "## Warnings",
        "",
        *[f"- {warning}" for warning in payload["warnings"]],
    ]
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_json, out_md


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--h5ad-path", type=Path, default=DEFAULT_H5AD)
    parser.add_argument("--domain-column", default="stagate_domains")
    parser.add_argument("--truth-column", default="region")
    parser.add_argument("--agent-evidence", type=Path, default=DEFAULT_AGENT_EVIDENCE)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    if not args.h5ad_path.exists():
        parser.error(f"H5AD does not exist: {args.h5ad_path}")

    payload = build_stagate_sdd_metric_evidence(
        h5ad_path=args.h5ad_path,
        domain_column=args.domain_column,
        truth_column=args.truth_column,
        agent_evidence=args.agent_evidence,
    )
    json_path, md_path = write_stagate_sdd_metric_evidence(
        payload,
        out_json=args.out_json,
        out_md=args.out_md,
    )
    metrics = payload["metrics"]
    print(
        "wrote {json_path} ari={ari:.4f} nmi={nmi:.4f} pas={pas:.6f} benchmark_claim_ready={claim_ready}".format(
            json_path=json_path,
            ari=metrics["ari"],
            nmi=metrics["nmi"],
            pas=metrics["pas"],
            claim_ready=payload["benchmark_claim_ready"],
        )
    )
    if md_path is not None:
        print(f"wrote {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
