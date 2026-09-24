"""Stop the heaviest child process before the machine runs out of memory.

A pipeline step runs its tools in a Jupyter kernel (plus any R / conda subprocesses the kernel
starts), all children of the run_agent process. On mosta_e105_cci an SDD kernel reached 57.6 GB
of 62 before anything noticed, and the only thing between that and a frozen WSL was a person
watching. This guard polls the machine's available memory and, when it falls below a floor,
kills the child subtree using the most memory -- normally the kernel of the running step. The
step then fails with an explicit reason and the pipeline moves on, instead of the OS picking a
victim (possibly the whole WSL VM).

Settings (environment):
  SPATIAL_EXPLORER_MEMORY_GUARD=0                     disable
  SPATIAL_EXPLORER_MEMORY_GUARD_MIN_AVAILABLE_GB=4    floor of available memory
"""
from __future__ import annotations

import datetime
import os
import threading
from pathlib import Path
from typing import Callable


def available_gb() -> float:
    """MemAvailable from /proc/meminfo (Linux); psutil elsewhere."""
    try:
        with open("/proc/meminfo", encoding="ascii") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / 1048576
    except OSError:
        pass
    import psutil

    return psutil.virtual_memory().available / 1024**3


class MemoryGuard:
    """Background thread that kills the largest child subtree when memory runs out."""

    def __init__(
        self,
        *,
        min_available_gb: float | None = None,
        interval_s: float = 2.0,
        cooldown_s: float = 15.0,
        log_path: str | os.PathLike | None = None,
        root_pid: int | None = None,
        read_available: Callable[[], float] = available_gb,
    ) -> None:
        self.min_available_gb = float(
            min_available_gb
            if min_available_gb is not None
            else os.environ.get("SPATIAL_EXPLORER_MEMORY_GUARD_MIN_AVAILABLE_GB", "4")
        )
        self.interval_s = interval_s
        self.cooldown_s = cooldown_s
        self.log_path = Path(log_path) if log_path else None
        self.root_pid = root_pid or os.getpid()
        self.read_available = read_available
        self.trips: list[dict] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @staticmethod
    def enabled() -> bool:
        return os.environ.get("SPATIAL_EXPLORER_MEMORY_GUARD", "1").strip() not in {"0", "false", "no", "off"}

    def start(self) -> "MemoryGuard":
        self._thread = threading.Thread(target=self._loop, name="memory-guard", daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                available = self.read_available()
                if available < self.min_available_gb:
                    self.trip(available)
                    self._stop.wait(self.cooldown_s)   # let the memory come back before judging again
                    continue
            except Exception as exc:  # noqa: BLE001 -- the guard must never take the run down
                self._log(f"[MemoryGuard] check failed: {type(exc).__name__}: {exc}")
            self._stop.wait(self.interval_s)

    def trip(self, available: float) -> dict | None:
        """Kill the child subtree with the largest resident memory; return what was done."""
        import psutil

        try:
            children = psutil.Process(self.root_pid).children(recursive=False)
        except psutil.Error:
            children = []

        def subtree(proc):
            try:
                return [proc] + proc.children(recursive=True)
            except psutil.Error:
                return [proc]

        def subtree_rss(proc) -> int:
            total = 0
            for p in subtree(proc):
                try:
                    total += p.memory_info().rss
                except psutil.Error:
                    pass
            return total

        if not children:
            record = {"time": _now(), "available_gb": round(available, 2), "action": "nothing to stop"}
            self.trips.append(record)
            self._log(f"[MemoryGuard] available {available:.1f} GB < {self.min_available_gb:g} GB, "
                      "but this process has no children to stop")
            return record
        victim = max(children, key=subtree_rss)
        rss_gb = subtree_rss(victim) / 1024**3
        try:
            cmd = " ".join(victim.cmdline())[:160]
        except psutil.Error:
            cmd = "?"
        procs = list(reversed(subtree(victim)))   # children first
        for p in procs:
            try:
                p.kill()
            except psutil.Error:
                pass
        psutil.wait_procs(procs, timeout=10)
        record = {"time": _now(), "available_gb": round(available, 2), "action": "killed",
                  "pid": victim.pid, "subtree_rss_gb": round(rss_gb, 2), "cmdline": cmd}
        self.trips.append(record)
        self._log(f"[MemoryGuard] available memory {available:.1f} GB < {self.min_available_gb:g} GB: "
                  f"stopped pid {victim.pid} and its children ({rss_gb:.1f} GB resident) -- {cmd}")
        return record

    def _log(self, message: str) -> None:
        print(message, flush=True)
        if self.log_path is not None:
            try:
                with open(self.log_path, "a", encoding="utf-8") as fh:
                    fh.write(f"{_now()} {message}\n")
            except OSError:
                pass


def _now() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")
