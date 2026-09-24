#!/usr/bin/env python3
"""Job queue v2 for the O1/O2/O3b lanes (WSL restarted twice under 8-11 unthrottled lanes on 2026-09-23).

The queue lives in sched_queue.json and is re-read every loop, so jobs can be added without a restart:
  caps {gpu, cpu}; budget_used_gb (start a job only if used + its mem_gb stays within this);
  ceiling_used_gb (above this, stop the newest job and requeue it);
  adopt [{name, kind, pid, mem_gb, cmd?, log?, retire_when?}]  -- already-running processes (not our children);
  jobs  [{name, kind, cmd, log, mem_gb, after?, group?, priority?, vmem_gb?, env?, max_ceiling_stops?, giveup_min_rss_gb?}]
        -- `after`: start only once that job has ended; `group`: at most group_caps[group] such jobs at once.
State (started / ended job names) is kept in sched_state.json so a restarted scheduler does not rerun ended jobs.
Stop everything: kill -TERM $(cat sched.pid)  (it stops its jobs children-first, then exits).
"""
import json
import os
import signal
import subprocess
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SP = os.environ.get("LANE_SCHEDULER_DIR", os.path.join(ROOT, "outputs", "lane_scheduler"))   # queue, state, logs
QUEUE, STATE, LOG = f"{SP}/sched_queue.json", f"{SP}/sched_state.json", f"{SP}/sched.log"
THREADS = "6"
COOLDOWN_S, MIN_GAP_S = 600, 90


def log(msg):
    with open(LOG, "a") as fh:
        fh.write(f"{time.strftime('%m-%d %H:%M:%S')} {msg}\n")


def mem_used_gb():
    info = {}
    with open("/proc/meminfo") as fh:
        for line in fh:
            k, v = line.split(":", 1)
            info[k] = int(v.split()[0]) / 1048576
    return info["MemTotal"] - info["MemAvailable"]


_gpu = {"proc": None, "t0": 0.0, "value": (None, None), "at": 0.0}


def gpu_state():
    """(VRAM used GB, GPU util %) without ever blocking the loop: nvidia-smi runs in the background and its
    last answer is reused; if it hangs (the WSL GPU can stall) the value turns unknown after 60 s, which only
    stops new GPU jobs -- the RAM guard keeps running."""
    now = time.time()
    p = _gpu["proc"]
    if p is not None and p.poll() is not None:
        try:
            line = p.stdout.read().strip().splitlines()[0]
            used_mib, util = (float(x) for x in line.split(","))
            _gpu["value"], _gpu["at"] = (used_mib / 1024, util), now
        except Exception:
            _gpu["value"] = (None, None)
        _gpu["proc"] = p = None
    if p is None and now - _gpu["t0"] >= 10:
        try:
            _gpu["proc"] = subprocess.Popen(["nvidia-smi", "--query-gpu=memory.used,utilization.gpu",
                                             "--format=csv,noheader,nounits"], stdout=subprocess.PIPE,
                                            stderr=subprocess.DEVNULL, text=True)
            _gpu["t0"] = now
        except Exception:
            _gpu["value"] = (None, None)
    if now - _gpu["at"] > 60:
        return None, None
    return _gpu["value"]


def res_log(line):
    """Resource trail that survives a VM crash (fsync), so the next WSL restart leaves evidence."""
    fd = os.open(f"{SP}/sched_res.log", os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, (line + "\n").encode()); os.fsync(fd)
    finally:
        os.close(fd)


def swap_used_gb():
    info = {}
    with open("/proc/meminfo") as fh:
        for line in fh:
            k, v = line.split(":", 1)
            info[k] = int(v.split()[0]) / 1048576
    return info["SwapTotal"] - info["SwapFree"]


def alive(pid):
    try:
        with open(f"/proc/{pid}/stat") as fh:
            return fh.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def descendants(pid):
    kids = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/stat") as fh:
                    kids.setdefault(int(fh.read().rsplit(")", 1)[1].split()[1]), []).append(int(d))
            except (OSError, ValueError, IndexError):
                pass
    out, stack = [], [pid]
    while stack:
        for c in kids.get(stack.pop(), []):
            out.append(c)
            stack.append(c)
    return out


def tree_rss_gb(pid):
    total = 0
    for p in [pid] + descendants(pid):
        try:
            with open(f"/proc/{p}/statm") as fh:
                total += int(fh.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
        except (OSError, ValueError, IndexError):
            pass
    return total / 2**30


rss_prev = {}   # job name -> tree RSS at the last 10 s snapshot


def victim(running):
    """Lowest priority first; among equals the job whose memory grew most since the last snapshot, then the largest."""
    def key(r):
        now_rss = tree_rss_gb(r.pid)
        return (r.spec.get("priority", 1), -(now_rss - rss_prev.get(r.spec["name"], now_rss)), -now_rss)
    return min(running, key=key)


def stop_tree(pid, proc=None):
    """Children first (some tools start their own sessions, so a process-group kill would miss them)."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for p in list(reversed(descendants(pid))) + [pid]:
            try:
                os.kill(p, sig)
            except ProcessLookupError:
                pass
        for _ in range(20):
            if proc is not None and proc.poll() is not None:
                return
            if proc is None and not alive(pid):
                return
            time.sleep(1)


class Running:
    def __init__(self, spec, pid, proc=None, adopted=False):
        self.spec, self.pid, self.proc, self.adopted, self.t0 = spec, pid, proc, adopted, time.time()

    def ended(self):
        return self.proc.poll() is not None if self.proc is not None else not alive(self.pid)

    def rc(self):
        return self.proc.returncode if self.proc is not None else "?"


state = json.load(open(STATE)) if os.path.exists(STATE) else {"started": [], "ended": []}


def save_state():
    json.dump(state, open(STATE, "w"), indent=1)


def ceiling_stop(r, used_now, fast, rss=None):
    """Stop the victim; requeue it unless the memory ceiling has now stopped it max_ceiling_stops times (v3.2)."""
    global cooldown_until
    stop_tree(r.pid, r.proc)
    running.remove(r)
    name = r.spec["name"]
    stops = state.setdefault("ceiling_stops", {})
    # counted only for jobs that opt in (max_ceiling_stops in their spec) and only when they themselves were big:
    # a small job stopped as the lowest-priority bystander of someone else's spike does not count
    limit = r.spec.get("max_ceiling_stops")
    if limit is not None and (rss if rss is not None else 0.0) >= r.spec.get("giveup_min_rss_gb", 12):
        stops[name] = stops.get(name, 0) + 1
    if limit is not None and stops.get(name, 0) >= limit:   # the machine cannot hold it: a compute-budget failure
        if name not in state["started"]:
            state["started"].append(name)
        state["ended"].append(name)
        state.setdefault("gave_up", []).append(name)
        what = f"GIVE-UP after {stops[name]} ceiling stops (not requeued)"
    else:
        if name in state["started"]:   # so it starts again (also after a scheduler restart)
            state["started"].remove(name)
        if r.adopted and "cmd" in r.spec:
            requeued.insert(0, r.spec)
        what = f"requeued ({stops.get(name, 0)}/{limit})" if limit is not None else "requeued"
    save_state()
    cooldown_until = time.time() + COOLDOWN_S
    tag = "CEILING(fast)" if fast else "CEILING"
    log(f"{tag} used {used_now:.1f} GB > {q['ceiling_used_gb']}: stopped {name}"
        + (f" ({rss:.1f} GB)" if rss is not None else "") + f", {what}, cooldown {COOLDOWN_S}s")
    if fast:
        res_log(f"{time.strftime('%m-%d %H:%M:%S')} CEILING(fast) used={used_now:.1f} stopped={name} rss={rss if rss is not None else float('nan'):.1f}")


env = dict(os.environ)
env.update({k: THREADS for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                                 "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")})
running, requeued = [], []
cooldown_until = last_start = last_res = 0.0
shutting_down = False


def on_term(*_):
    global shutting_down
    shutting_down = True


signal.signal(signal.SIGTERM, on_term)
open(f"{SP}/sched.pid", "w").write(str(os.getpid()))
log(f"START scheduler v2 pid {os.getpid()}")

while not shutting_down:
    q = json.load(open(QUEUE))
    # adopt already-running processes once
    for a in q.get("adopt", []):
        if a["name"] not in state["started"] and alive(a["pid"]):
            running.append(Running(a, a["pid"], adopted=True))
            state["started"].append(a["name"]); save_state()
            log(f"ADOPT {a['name']} pid {a['pid']}")
    # reap / retire
    for r in list(running):
        rw = r.spec.get("retire_when")
        if rw and os.path.exists(rw) and not r.ended():
            stop_tree(r.pid, r.proc)
            log(f"RETIRE {r.spec['name']} ({rw} exists)")
        if r.ended():
            running.remove(r)
            state["ended"].append(r.spec["name"]); save_state()
            log(f"DONE {r.spec['name']} rc={r.rc()} after {round((time.time() - r.t0) / 60)} min")
    used = mem_used_gb()
    now = time.time()
    vram, util = gpu_state()
    load1 = os.getloadavg()[0]
    if now - last_res >= 10:
        last_res = now
        snap = {r.spec["name"]: tree_rss_gb(r.pid) for r in running}
        rss_prev.clear(); rss_prev.update(snap)
        jobs_rss = ",".join("%s:%.1f" % kv for kv in snap.items())
        res_log(f"{time.strftime('%m-%d %H:%M:%S')} used={used:.1f} swap={swap_used_gb():.1f} load={load1:.1f} "
                f"vram={'NA' if vram is None else f'{vram:.1f}'} gpu={util} jobs={jobs_rss}")
    gpu_running = [r for r in running if r.spec["kind"] == "gpu"]
    if vram is not None and vram > q.get("gpu_ceiling_vram_gb", 1e9) and gpu_running:
        r = max(gpu_running, key=lambda x: x.t0)
        stop_tree(r.pid, r.proc)
        running.remove(r)
        if r.spec["name"] in state["started"]:
            state["started"].remove(r.spec["name"]); save_state()
        cooldown_until = now + COOLDOWN_S
        log(f"VRAM-CEILING {vram:.1f} GB > {q['gpu_ceiling_vram_gb']}: stopped {r.spec['name']} (requeued), cooldown {COOLDOWN_S}s")
    elif used > q["ceiling_used_gb"] and running:
        r = victim(running)
        ceiling_stop(r, used, fast=False, rss=tree_rss_gb(r.pid))
    elif now >= cooldown_until and now - last_start >= MIN_GAP_S:
        live = {r.spec["name"] for r in running}
        candidates = requeued + [j for j in q.get("jobs", []) if j["name"] not in state["started"]]
        candidates.sort(key=lambda j: -j.get("priority", 1))   # stable: list order within a priority
        reserved = 0.0   # memory held back for a higher-priority job that is waiting for it
        # running jobs below their estimate (between datasets) will grow back: count the gap as taken
        est_now = {j["name"]: j.get("mem_gb", 4) for j in q.get("jobs", []) + q.get("adopt", [])}   # live estimates
        pending = sum(max(0.0, est_now.get(r.spec["name"], r.spec.get("mem_gb", 4)) - rss_prev.get(r.spec["name"], 0.0))
                      for r in running)
        for spec in candidates:
            kind = spec["kind"]
            if spec["name"] in live or sum(r.spec["kind"] == kind for r in running) >= q["caps"][kind]:
                continue
            if spec.get("after") and spec["after"] not in state["ended"]:
                continue
            grp = spec.get("group")   # e.g. memory-heavy jobs that must not overlap (group_caps)
            if grp and sum(r.spec.get("group") == grp for r in running) >= q.get("group_caps", {}).get(grp, 1):
                continue
            if used + pending + spec.get("mem_gb", 4) + reserved > q["budget_used_gb"]:
                reserved = max(reserved, spec.get("mem_gb", 4)) if spec.get("priority", 1) >= 3 else reserved
                continue
            if load1 > q.get("max_load", 1e9):
                continue
            if kind == "gpu" and (vram is None or vram > q.get("gpu_admit_vram_gb", 1e9)):
                continue
            fh = open(spec["log"], "a")
            vmem = spec.get("vmem_gb")   # CPU-only jobs: a runaway allocation fails in-process instead of taking the VM down

            def _cap(v=vmem):
                if v:
                    import resource
                    resource.setrlimit(resource.RLIMIT_AS, (int(v * 2**30), int(v * 2**30)))

            proc = subprocess.Popen(spec["cmd"], cwd=ROOT, env=dict(env, **spec.get("env", {})), stdout=fh,
                                    stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True,
                                    preexec_fn=_cap)
            running.append(Running(spec, proc.pid, proc))
            if spec in requeued:
                requeued.remove(spec)
            if spec["name"] not in state["started"]:
                state["started"].append(spec["name"]); save_state()
            last_start = now
            log(f"START {spec['name']} pid {proc.pid} (used {used:.1f} GB + ~{spec.get('mem_gb', 4)} GB)")
            break
    for _ in range(10):   # memory has jumped 15 GB in < 30 s before a WSL exit: react within a second
        time.sleep(1)
        u = mem_used_gb()
        if u > q["ceiling_used_gb"] and running:
            r = victim(running)
            ceiling_stop(r, u, fast=True, rss=tree_rss_gb(r.pid))

for r in running:
    stop_tree(r.pid, r.proc)
    log(f"STOPPED {r.spec['name']} (scheduler shutdown)")
log("EXIT")
