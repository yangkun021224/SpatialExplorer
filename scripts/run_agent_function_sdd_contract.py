#!/usr/bin/env python3
"""Run a single-function Agent-style SDD contract."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

import anndata as ad
import pandas as pd


SCHEMA_VERSION = "agent_function_result_contract.v1"
ROOT = Path(__file__).resolve().parents[1]
HOST_PYTHON = "/home/indulge/envs/spatial-explorer/bin/python"
SUPPORTED_TOOLS = [
    "adept",
    "banksy",
    "bass",
    "bayesspace",
    "ccst",
    "const",
    "deepst",
    "graphst",
    "mender",
    "nicheformer",
    "novae",
    "precast",
    "sedr",
    "spaceflow",
    "spacel",
    "spagcn",
    "spatialmgcn",
    "spatialpca",
    "stagate",
    "stlearn",
]
NICHEFORMER_ROOT = ROOT / "baselines/tools_src/nicheformer-main"
NICHEFORMER_DEFAULT_CHECKPOINT = (
    NICHEFORMER_ROOT / "data/pretrained_models/nicheformer.ckpt"
)
NICHEFORMER_MODEL_MEAN = NICHEFORMER_ROOT / "data/model_means/model.h5ad"
NICHEFORMER_WEIGHTS_URL = "https://data.mendeley.com/preview/87gm9hrgm8?a=d95a6dde-e054-4245-a7eb-0522d6ea7dff"


def _write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _relative_to_output(path: Path, out_dir: Path) -> str:
    try:
        return path.resolve().relative_to(out_dir.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _runtime_env(
    *,
    bass_burnin: int,
    bass_nsample: int,
    bass_n_pcs: int,
    bass_min_cells: int,
    bass_c_celltypes: int,
    bass_timeout_sec: int,
) -> dict[str, str]:
    return {
        "SE_BASS_BURNIN": str(bass_burnin),
        "SE_BASS_NSAMPLE": str(bass_nsample),
        "SE_BASS_N_PCS": str(bass_n_pcs),
        "SE_BASS_MIN_CELLS": str(bass_min_cells),
        "SE_BASS_C_CELLTYPES": str(bass_c_celltypes),
        "SE_BASS_TIMEOUT_SEC": str(bass_timeout_sec),
    }


def _prepare_subset_for_runner(adata: ad.AnnData) -> ad.AnnData:
    """Remove metadata known to break older anndata readers in legacy envs."""
    adata = adata.copy()
    adata.uns.pop("log1p", None)
    return adata


def _dispatch_sdd_baseline(
    *,
    tool: str,
    dataset: str,
    source_h5ad: Path,
    seed: int,
    out_dir: Path,
    no_h5ad: bool,
) -> int:
    env = {**os.environ, "SE_RUNNER_H5AD_PATH": source_h5ad.as_posix()}
    cmd = [
        HOST_PYTHON,
        (ROOT / "scripts/run_baseline_unified.py").as_posix(),
        "--tool",
        tool,
        "--dataset",
        dataset,
        "--seed",
        str(seed),
        "--out",
        out_dir.as_posix(),
    ]
    if no_h5ad:
        cmd.append("--no-h5ad")
    completed = subprocess.run(cmd, cwd=ROOT, env=env)
    return int(completed.returncode)


def _resolve_baseline_result_path(*, tool: str, dataset: str, runner_out: Path) -> Path:
    candidates = [
        runner_out / "result.json",
        runner_out.parent.parent / dataset / tool / "result.json",
        runner_out.parent / dataset / tool / "result.json",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _contract_from_sdd_result(
    *,
    tool: str,
    result_path: Path,
    out_dir: Path,
) -> tuple[dict, str | None]:
    if not result_path.exists():
        return {}, f"missing {tool} result.json: {result_path}"
    result = json.loads(result_path.read_text(encoding="utf-8"))
    if result.get("error"):
        return result, str(result.get("error"))
    method = str(result.get("method") or "")
    compact_method = method.lower().replace("_", "-").replace(" ", "")
    compact_tool = tool.lower().replace("_", "-").replace(" ", "")
    if (
        compact_method
        and (
            f"{compact_tool}-fallback" in compact_method
            or f"{compact_tool}fallback" in compact_method
        )
    ):
        return (
            result,
            f"{tool} runner used fallback/proxy method {method!r}; not counted as native tool execution",
        )

    labels_raw = str(result.get("labels_h5ad") or "labels.h5ad")
    labels_h5ad = Path(labels_raw)
    if not labels_h5ad.is_absolute():
        if labels_h5ad.exists():
            labels_h5ad = labels_h5ad.resolve()
        elif (ROOT / labels_h5ad).exists():
            labels_h5ad = ROOT / labels_h5ad
        else:
            labels_h5ad = result_path.parent / labels_h5ad
    if not labels_h5ad.exists():
        return result, f"missing {tool} labels.h5ad: {labels_h5ad}"

    labels = ad.read_h5ad(labels_h5ad)
    candidates = [str(result.get("domain_column") or ""), f"{tool}_domains"]
    candidates.extend(col for col in labels.obs.columns if str(col).endswith("_domains"))
    domain_column = next((col for col in candidates if col and col in labels.obs.columns), "")
    if not domain_column:
        return result, f"{tool} runner completed but labels.h5ad does not contain {tool}_domains"
    domains = labels.obs[domain_column].astype(str)
    n_domains = int(domains.nunique(dropna=True))
    domains_csv = out_dir / "csv" / f"{tool}_domains.csv"
    domains_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        {
            "spot_id": labels.obs_names.astype(str),
            "domain": domains.to_numpy(dtype=str),
        }
    ).to_csv(domains_csv, index=False)
    result["labels_h5ad"] = _relative_to_output(labels_h5ad, out_dir)
    result["domain_column"] = domain_column
    result["n_domains"] = n_domains
    result["domains_csv"] = _relative_to_output(domains_csv, out_dir)
    return result, None


def _contract_from_bass_result(*, result_path: Path, out_dir: Path) -> tuple[dict, str | None]:
    return _contract_from_sdd_result(tool="bass", result_path=result_path, out_dir=out_dir)


def _resource_blocker_payload(tool: str, error: str | None) -> dict:
    if tool != "nicheformer" or not error:
        return {}
    lower = error.lower()
    if "se_nicheformer_checkpoint" not in lower and "nicheformer checkpoint" not in lower:
        return {}
    checkpoint_override = os.environ.get("SE_NICHEFORMER_CHECKPOINT")
    checked_paths = [NICHEFORMER_DEFAULT_CHECKPOINT]
    if checkpoint_override:
        override_path = Path(checkpoint_override).expanduser()
        if override_path.is_dir():
            checked_paths = [override_path / NICHEFORMER_DEFAULT_CHECKPOINT.name]
            checked_paths.extend(sorted(override_path.glob("*.ckpt")))
        else:
            checked_paths.insert(0, override_path)
    existing_paths = [path.as_posix() for path in checked_paths if path.is_file()]
    return {
        "blocked_by_resources": True,
        "blocked_by_runtime_dependencies": False,
        "blocked_by_benchmark_test_resource": False,
        "required_to_execute_tool": True,
        "required_resources_are_benchmark_only": False,
        "blocker_category": "tool_runtime_checkpoint_missing",
        "blocker_reason": error,
        "resource_probe": {
            "SE_NICHEFORMER_CHECKPOINT": checkpoint_override,
            "default_checkpoint_path": NICHEFORMER_DEFAULT_CHECKPOINT.as_posix(),
            "checked_checkpoint_paths": [path.as_posix() for path in checked_paths],
            "existing_checkpoint_paths": existing_paths,
            "model_mean_h5ad_path": NICHEFORMER_MODEL_MEAN.as_posix(),
            "model_mean_h5ad_exists": NICHEFORMER_MODEL_MEAN.is_file(),
        },
        "required_resources": [
            {
                "name": "nicheformer.ckpt",
                "env_var": "SE_NICHEFORMER_CHECKPOINT",
                "target_path": NICHEFORMER_DEFAULT_CHECKPOINT.as_posix(),
                "source": NICHEFORMER_WEIGHTS_URL,
            }
        ],
    }


def run_contract(
    *,
    tool: str,
    h5ad_path: Path,
    out_dir: Path,
    dataset_name: str,
    seed: int,
    max_obs: int,
    max_vars: int,
    bass_burnin: int,
    bass_nsample: int,
    bass_n_pcs: int,
    bass_min_cells: int,
    bass_c_celltypes: int,
    bass_timeout_sec: int,
) -> Path:
    tool = tool.strip().lower().replace("-", "_")
    if tool not in SUPPORTED_TOOLS:
        raise ValueError(f"unsupported SDD tool {tool!r}; supported tools: {', '.join(SUPPORTED_TOOLS)}")
    out_dir.mkdir(parents=True, exist_ok=True)
    data_dir = out_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    adata_path = data_dir / "adata_cache.h5ad"
    runner_out = out_dir / f"baseline_{tool}"

    adata = ad.read_h5ad(h5ad_path)
    if max_obs > 0:
        adata = adata[:max_obs, :].copy()
    if max_vars > 0:
        adata = adata[:, :max_vars].copy()
    adata = _prepare_subset_for_runner(adata)
    adata.write_h5ad(adata_path)

    runtime = {}
    if tool == "bass":
        runtime = _runtime_env(
            bass_burnin=bass_burnin,
            bass_nsample=bass_nsample,
            bass_n_pcs=bass_n_pcs,
            bass_min_cells=bass_min_cells,
            bass_c_celltypes=bass_c_celltypes,
            bass_timeout_sec=bass_timeout_sec,
        )
    old_env = {name: os.environ.get(name) for name in runtime}
    if runtime:
        os.environ.update(runtime)
    try:
        rc = _dispatch_sdd_baseline(
            tool=tool,
            dataset=dataset_name,
            source_h5ad=adata_path,
            seed=seed,
            out_dir=runner_out,
            no_h5ad=False,
        )
    finally:
        for name, old_value in old_env.items():
            if old_value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = old_value

    result_path = _resolve_baseline_result_path(tool=tool, dataset=dataset_name, runner_out=runner_out)
    result, error = _contract_from_sdd_result(tool=tool, result_path=result_path, out_dir=out_dir)
    if rc != 0 and error is None:
        error = f"{tool} baseline dispatcher returned non-zero exit code {rc}"

    blocker_payload = _resource_blocker_payload(tool, error)
    payload: dict = {
        "schema_version": SCHEMA_VERSION,
        "status": "blocked" if blocker_payload else ("failed" if error else "passed"),
        "function": "spatial_domain_detection",
        "tool": tool,
        "evidence_type": "agent_direct_template",
        "h5ad_path": h5ad_path.as_posix(),
        "subset_h5ad": _relative_to_output(adata_path, out_dir),
        "subset_shape": [int(adata.n_obs), int(adata.n_vars)],
        "warnings": [
            "single-function Agent-style SDD contract evidence; not a full Core8 chained contract",
            f"bounded {tool} execution is route/output-contract evidence unless separately promoted into a paper-aligned benchmark table",
        ],
    }
    if runtime:
        payload["bass_runtime"] = runtime
    if blocker_payload:
        payload.update(blocker_payload)
    if error:
        payload["error"] = error
        if result:
            payload["raw_result"] = result
    else:
        result_json_name = f"{tool}_result.json"
        shutil.copy2(result_path, out_dir / result_json_name)
        payload.update(
            {
                "result_json": result_json_name,
                "result_h5ad": str(result.get("labels_h5ad")),
                "result_domains_csv": str(result.get("domains_csv")),
                "metrics": {
                    "domain_column": result.get("domain_column"),
                    "n_domains": result.get("n_domains"),
                    "ari": result.get("ari"),
                    "nmi": result.get("nmi"),
                    "pas": result.get("pas"),
                    "pas_k": result.get("pas_k"),
                    "n_clusters_actual": result.get("n_clusters_actual"),
                    "n_obs": result.get("n_obs"),
                    "n_vars": result.get("n_vars"),
                    "elapsed_sec": result.get("elapsed_sec"),
                    "metrics_claim": f"bounded_real_{tool}_route_metric_evidence",
                },
            }
        )
    contract_path = out_dir / "agent_function_result_contract.v1.json"
    _write_json(contract_path, payload)
    return contract_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=SUPPORTED_TOOLS, required=True)
    parser.add_argument("--h5ad-path", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--dataset-name", default="agent_function_sdd_bass_bounded")
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--max-obs", type=int, default=120)
    parser.add_argument("--max-vars", type=int, default=240)
    parser.add_argument("--bass-burnin", type=int, default=20)
    parser.add_argument("--bass-nsample", type=int, default=40)
    parser.add_argument("--bass-n-pcs", type=int, default=8)
    parser.add_argument("--bass-min-cells", type=int, default=2)
    parser.add_argument("--bass-c-celltypes", type=int, default=8)
    parser.add_argument("--bass-timeout-sec", type=int, default=900)
    args = parser.parse_args()

    contract_path = run_contract(
        tool=args.tool,
        h5ad_path=args.h5ad_path,
        out_dir=args.out_dir,
        dataset_name=args.dataset_name,
        seed=args.seed,
        max_obs=args.max_obs,
        max_vars=args.max_vars,
        bass_burnin=args.bass_burnin,
        bass_nsample=args.bass_nsample,
        bass_n_pcs=args.bass_n_pcs,
        bass_min_cells=args.bass_min_cells,
        bass_c_celltypes=args.bass_c_celltypes,
        bass_timeout_sec=args.bass_timeout_sec,
    )
    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    print(contract_path)
    print(f"status={payload.get('status')} tool={payload.get('tool')}")


if __name__ == "__main__":
    main()
