#!/usr/bin/env python3
"""Print a resource snapshot and conservative parallelism suggestions."""

from __future__ import annotations

import argparse
import json
import subprocess
from dataclasses import asdict, dataclass
from typing import Any

import psutil


PROJECT_PATTERNS = (
    "run_svg_contract_trial",
    "run_agent.py",
    "run_spark_adapter",
    "run_sparkx_adapter",
    "run_nnsvg_adapter",
    "Rscript",
    "/usr/lib/R/bin/exec/R",
    "docker run",
)


@dataclass
class ActiveJob:
    pid: int
    ppid: int
    name: str
    cpu_percent: float
    rss_gb: float
    elapsed_seconds: float
    cmdline: str


def _cmdline(proc: psutil.Process) -> str:
    try:
        return " ".join(proc.cmdline())
    except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess):
        return ""


def _active_jobs() -> list[ActiveJob]:
    jobs: list[ActiveJob] = []
    now = psutil.time.time()
    for proc in psutil.process_iter(["pid", "ppid", "name", "cpu_percent", "memory_info", "create_time"]):
        cmdline = _cmdline(proc)
        if not any(pattern in cmdline for pattern in PROJECT_PATTERNS):
            continue
        try:
            info = proc.info
            rss = info["memory_info"].rss if info.get("memory_info") else 0
            jobs.append(
                ActiveJob(
                    pid=int(info["pid"]),
                    ppid=int(info["ppid"]),
                    name=str(info.get("name") or ""),
                    cpu_percent=float(info.get("cpu_percent") or 0.0),
                    rss_gb=round(rss / 1024**3, 3),
                    elapsed_seconds=round(now - float(info.get("create_time") or now), 1),
                    cmdline=cmdline,
                )
            )
        except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess):
            continue
    return sorted(jobs, key=lambda job: job.rss_gb, reverse=True)


def _gpu_snapshot() -> list[dict[str, Any]]:
    try:
        completed = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=index,name,utilization.gpu,utilization.memory,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            check=True,
            text=True,
            capture_output=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return []
    rows = []
    for line in completed.stdout.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 6:
            continue
        rows.append(
            {
                "index": int(parts[0]),
                "name": parts[1],
                "gpu_util_percent": float(parts[2]),
                "mem_util_percent": float(parts[3]),
                "mem_used_mib": float(parts[4]),
                "mem_total_mib": float(parts[5]),
            }
        )
    return rows


def _suggest_parallelism(available_gb: float, logical_cpus: int, active_jobs: list[ActiveJob]) -> dict[str, Any]:
    active_r_gb = sum(job.rss_gb for job in active_jobs if job.name in {"R", "Rscript"} or "R/bin/exec/R" in job.cmdline)
    active_heavy_r = sum(1 for job in active_jobs if job.rss_gb >= 8)
    safe_free_gb = max(0.0, available_gb - 6.0)
    spark_like_slots = int(safe_free_gb // 20)
    light_slots = max(1, min(logical_cpus // 4, int(safe_free_gb // 4)))
    return {
        "spark_like_parallel_slots": max(0, spark_like_slots - active_heavy_r),
        "light_adapter_parallel_slots": light_slots,
        "active_r_memory_gb": round(active_r_gb, 3),
        "policy": "SPARK-like jobs are memory-heavy; keep one per ~20GB free memory. Light Python adapters can run more broadly after output directories are isolated.",
    }


def build_snapshot() -> dict[str, Any]:
    vm = psutil.virtual_memory()
    cpus = psutil.cpu_count(logical=True) or 1
    active_jobs = _active_jobs()
    return {
        "cpu": {
            "logical_cpus": cpus,
            "loadavg": psutil.getloadavg(),
            "system_cpu_percent": psutil.cpu_percent(interval=0.2),
        },
        "memory": {
            "total_gb": round(vm.total / 1024**3, 3),
            "available_gb": round(vm.available / 1024**3, 3),
            "used_percent": vm.percent,
        },
        "gpu": _gpu_snapshot(),
        "active_jobs": [asdict(job) for job in active_jobs],
        "suggested_parallelism": _suggest_parallelism(vm.available / 1024**3, cpus, active_jobs),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a readable summary")
    args = parser.parse_args()
    snapshot = build_snapshot()
    if args.json:
        print(json.dumps(snapshot, indent=2, ensure_ascii=False))
        return
    print(json.dumps(snapshot, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
