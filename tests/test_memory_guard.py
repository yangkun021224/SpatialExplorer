"""The memory guard stops the heaviest child subtree, and only when memory is actually short."""
from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest

psutil = pytest.importorskip("psutil")

from spatial_explorer.agent_runtime.memory_guard import MemoryGuard

_HOLD = "import sys, time; b = bytearray(int(sys.argv[1]) * 1024 * 1024); b[::4096] = b'x' * len(b[::4096]); print('ready', flush=True); time.sleep(120)"


def _child(mb: int) -> subprocess.Popen:
    p = subprocess.Popen([sys.executable, "-c", _HOLD, str(mb)], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "ready"
    return p


def test_trip_stops_the_largest_child_and_leaves_the_rest():
    big, small = _child(300), _child(5)
    try:
        guard = MemoryGuard(min_available_gb=1.0, root_pid=os.getpid())
        record = guard.trip(available=0.5)
        assert record["action"] == "killed" and record["pid"] == big.pid
        assert big.wait(timeout=10) is not None
        assert small.poll() is None
    finally:
        for p in (big, small):
            if p.poll() is None:
                p.kill()


def test_guard_loop_trips_on_low_memory_and_not_otherwise(tmp_path):
    child = _child(5)
    try:
        calm = MemoryGuard(min_available_gb=1.0, interval_s=0.05, root_pid=os.getpid(),
                           read_available=lambda: 100.0).start()
        time.sleep(0.3)
        calm.stop()
        assert calm.trips == [] and child.poll() is None

        log = tmp_path / "memory_guard.log"
        short = MemoryGuard(min_available_gb=1.0, interval_s=0.05, cooldown_s=0.05, root_pid=os.getpid(),
                            read_available=lambda: 0.2, log_path=log).start()
        deadline = time.time() + 10
        while not short.trips and time.time() < deadline:
            time.sleep(0.05)
        short.stop()
        assert short.trips and short.trips[0]["pid"] == child.pid
        assert child.wait(timeout=10) is not None
        assert "stopped pid" in log.read_text()
    finally:
        if child.poll() is None:
            child.kill()


def test_guard_can_be_switched_off(monkeypatch):
    monkeypatch.setenv("SPATIAL_EXPLORER_MEMORY_GUARD", "0")
    assert MemoryGuard.enabled() is False
    monkeypatch.setenv("SPATIAL_EXPLORER_MEMORY_GUARD", "1")
    assert MemoryGuard.enabled() is True
