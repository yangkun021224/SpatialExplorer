#!/usr/bin/env python3
"""Run feasible Core7 real-data rerun commands from the generated plan."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import shlex
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


FEASIBLE_ACTIONS = {
    "fresh_bounded_rerun_available",
    "fresh_bounded_rerun_available_with_caveat",
}
DEFAULT_PLAN = Path("docs/core7_real_data_rerun_plan_20260608.v1.json")
DEFAULT_OLD_ROOT = "outputs/core7_realdata_rerun_20260608"


@dataclass(frozen=True)
class BatchJob:
    function: str
    tool: str
    action: str
    command: str
    rewritten_command: list[str]
    out_dir: Path

    @property
    def key(self) -> str:
        return f"{self.function}:{self.tool}"


def _load_jobs(plan_path: Path, out_root: Path, only: set[str]) -> list[BatchJob]:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    jobs: list[BatchJob] = []
    for row in plan.get("rows") or []:
        action = str(row.get("action") or "")
        command = str(row.get("command") or "")
        if action not in FEASIBLE_ACTIONS or not command:
            continue
        function = str(row.get("function") or "")
        tool = str(row.get("tool") or "")
        key = f"{function}:{tool}"
        if only and key not in only:
            continue
        argv = shlex.split(command)
        argv = _rewrite_out_dir(argv, out_root, function, tool)
        out_dir = _extract_out_dir(argv)
        jobs.append(
            BatchJob(
                function=function,
                tool=tool,
                action=action,
                command=command,
                rewritten_command=argv,
                out_dir=out_dir,
            )
        )
    return jobs


def _rewrite_out_dir(argv: list[str], out_root: Path, function: str, tool: str) -> list[str]:
    rewritten = list(argv)
    target = out_root / function / tool
    for idx, token in enumerate(rewritten):
        if token == "--out-dir" and idx + 1 < len(rewritten):
            rewritten[idx + 1] = target.as_posix()
            return rewritten
        if token.startswith("--out-dir="):
            rewritten[idx] = f"--out-dir={target.as_posix()}"
            return rewritten
    return rewritten + ["--out-dir", target.as_posix()]


def _extract_out_dir(argv: list[str]) -> Path:
    for idx, token in enumerate(argv):
        if token == "--out-dir" and idx + 1 < len(argv):
            return Path(argv[idx + 1])
        if token.startswith("--out-dir="):
            return Path(token.split("=", 1)[1])
    raise ValueError("rewritten command is missing --out-dir")


def _run_job(job: BatchJob, timeout_seconds: int) -> dict[str, Any]:
    job.out_dir.mkdir(parents=True, exist_ok=True)
    record_path = job.out_dir / "run_record.json"
    stdout_path = job.out_dir / "stdout.log"
    stderr_path = job.out_dir / "stderr.log"
    started = _now()
    start_monotonic = time.monotonic()
    env = os.environ.copy()
    env.setdefault("PYTHONUNBUFFERED", "1")
    try:
        completed = subprocess.run(
            job.rewritten_command,
            text=True,
            capture_output=True,
            timeout=timeout_seconds,
            env=env,
        )
        stdout_path.write_text(completed.stdout or "", encoding="utf-8")
        stderr_path.write_text(completed.stderr or "", encoding="utf-8")
        return_code = completed.returncode
        status = "passed" if return_code == 0 else "failed"
        error = ""
    except subprocess.TimeoutExpired as exc:
        stdout_path.write_text(exc.stdout or "", encoding="utf-8")
        stderr_path.write_text(exc.stderr or "", encoding="utf-8")
        return_code = None
        status = "timeout"
        error = f"timed out after {timeout_seconds} seconds"
    duration = round(time.monotonic() - start_monotonic, 3)
    artifact_status = "not_checked"
    artifact_error = ""
    artifacts: list[dict[str, Any]] = []
    if status != "timeout":
        artifact_status, artifacts, artifact_error = _inspect_expected_artifacts(job, return_code=return_code)
        if status == "passed" and artifact_status != "passed":
            status = artifact_status
            error = artifact_error
    record = {
        "schema_version": "core7_real_data_rerun_record.v1",
        "function": job.function,
        "tool": job.tool,
        "action": job.action,
        "status": status,
        "return_code": return_code,
        "started_at": started,
        "finished_at": _now(),
        "duration_seconds": duration,
        "original_command": job.command,
        "command": " ".join(shlex.quote(part) for part in job.rewritten_command),
        "out_dir": job.out_dir.as_posix(),
        "stdout_log": stdout_path.as_posix(),
        "stderr_log": stderr_path.as_posix(),
        "error": error,
        "artifact_status": artifact_status,
        "artifact_error": artifact_error,
        "artifacts": artifacts,
        "expected_artifacts": _expected_artifacts(job),
    }
    record_path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return record


def _expected_artifacts(job: BatchJob) -> list[str]:
    if job.function == "pathway_enrichment":
        matches = sorted(job.out_dir.glob("pathway_*_result.v1.json"))
        if matches:
            return [path.as_posix() for path in matches]
        return [(job.out_dir / "pathway_*_result.v1.json").as_posix()]
    return [(job.out_dir / "agent_function_result_contract.v1.json").as_posix()]


def _inspect_expected_artifacts(job: BatchJob, *, return_code: int | None) -> tuple[str, list[dict[str, Any]], str]:
    artifacts = []
    paths: list[Path]
    if job.function == "pathway_enrichment":
        paths = sorted(job.out_dir.glob("pathway_*_result.v1.json"))
    else:
        paths = [job.out_dir / "agent_function_result_contract.v1.json"]
    if not paths or any("*" in path.name for path in paths):
        return "failed", [], "missing expected result artifact"
    for path in paths:
        if not path.exists():
            artifacts.append({"path": path.as_posix(), "status": "missing"})
            return "failed", artifacts, f"missing expected result artifact: {path}"
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            artifacts.append({"path": path.as_posix(), "status": "unreadable", "error": str(exc)})
            return "failed", artifacts, f"unreadable result artifact: {path}: {exc}"
        status = _artifact_status(job, payload)
        error = str(payload.get("error") or payload.get("failure_reason") or "")
        artifacts.append({"path": path.as_posix(), "status": status, "error": error})
        if status not in {"passed", "completed"}:
            return "failed", artifacts, error or f"artifact status is {status}: {path}"
    if return_code not in (0, None):
        return "failed", artifacts, f"subprocess exited with return_code={return_code}"
    return "passed", artifacts, ""


def _artifact_status(job: BatchJob, payload: dict[str, Any]) -> str:
    status = str(payload.get("status") or "")
    if status:
        return status
    if job.function == "pathway_enrichment":
        if _pathway_payload_completed(payload):
            return "completed"
    return "missing_status"


def _pathway_payload_completed(payload: dict[str, Any]) -> bool:
    completion_keys = {
        "n_prerank_pathways",
        "prerank_csv",
        "n_ora_pathways",
        "ora_csv",
        "n_activity_pathways",
        "activity_csv",
        "auc_csv",
        "gsva_csv",
    }
    if any(payload.get(key) is not None for key in completion_keys):
        return True
    modes = [payload.get("prerank") or {}, payload.get("ora") or {}]
    statuses = {str(mode.get("status") or "") for mode in modes}
    statuses.discard("")
    return bool(statuses) and statuses <= {"completed", "passed"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write_summary(out_root: Path, records: list[dict[str, Any]], selected: int) -> dict[str, Any]:
    by_status: dict[str, int] = {}
    by_function: dict[str, dict[str, int]] = {}
    for record in records:
        status = str(record["status"])
        by_status[status] = by_status.get(status, 0) + 1
        function = str(record["function"])
        by_function.setdefault(function, {})
        by_function[function][status] = by_function[function].get(status, 0) + 1
    summary = {
        "schema_version": "core7_real_data_rerun_batch_summary.v1",
        "out_root": out_root.as_posix(),
        "selected_count": selected,
        "completed_count": len(records),
        "status_counts": by_status,
        "function_status_counts": by_function,
        "records": sorted(records, key=lambda row: (row["function"], row["tool"])),
    }
    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "batch_summary.v1.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--out-root", type=Path, required=True)
    parser.add_argument("--max-workers", type=int, default=4)
    parser.add_argument("--timeout-seconds", type=int, default=1800)
    parser.add_argument("--only", action="append", default=[], help="Limit to function:tool")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    jobs = _load_jobs(args.plan, args.out_root, set(args.only))
    print(f"selected={len(jobs)}")
    for job in jobs:
        print(f"{job.key}\t{job.action}\t{job.out_dir}")
    if args.dry_run:
        return

    records: list[dict[str, Any]] = []
    worker_count = max(1, min(args.max_workers, len(jobs) or 1))
    with concurrent.futures.ThreadPoolExecutor(max_workers=worker_count) as executor:
        future_to_job = {
            executor.submit(_run_job, job, args.timeout_seconds): job
            for job in jobs
        }
        for future in concurrent.futures.as_completed(future_to_job):
            job = future_to_job[future]
            try:
                record = future.result()
            except Exception as exc:  # pragma: no cover - defensive batch safety
                record = {
                    "schema_version": "core7_real_data_rerun_record.v1",
                    "function": job.function,
                    "tool": job.tool,
                    "action": job.action,
                    "status": "batch_error",
                    "return_code": None,
                    "started_at": "",
                    "finished_at": _now(),
                    "duration_seconds": 0,
                    "original_command": job.command,
                    "command": " ".join(shlex.quote(part) for part in job.rewritten_command),
                    "out_dir": job.out_dir.as_posix(),
                    "stdout_log": "",
                    "stderr_log": "",
                    "error": str(exc),
                    "expected_artifacts": _expected_artifacts(job),
                }
            records.append(record)
            _write_summary(args.out_root, records, len(jobs))
            print(f"[{record['status']}] {job.key} {record.get('duration_seconds', 0)}s")

    summary = _write_summary(args.out_root, records, len(jobs))
    failed = summary["status_counts"].get("failed", 0)
    timed_out = summary["status_counts"].get("timeout", 0)
    batch_errors = summary["status_counts"].get("batch_error", 0)
    if failed or timed_out or batch_errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
