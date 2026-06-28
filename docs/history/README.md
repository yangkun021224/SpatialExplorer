# Project History — SpatialExplorer

> This is the complete history archive of the SpatialExplorer project from **2026-05-20** (migration to the new machine) to **2026-05-24**.
> Written for a "freshly opened Claude Code session" — reading the 4 files here is enough to take over seamlessly, with no need to replay past conversations.

## Reading Order

1. **[timeline.md](timeline.md)** — Five-stage timeline (migration recovery → reproducibility architecture → datasets → 17/135 tools → Dockerization)
2. **[decisions.md](decisions.md)** — Key technical decisions and design (bless/replay/eval, scoring formula, Repair Agent three-layer defense, CN mirror strategy)
3. **[gotchas.md](gotchas.md)** — Pitfalls encountered (drvfs cache poisoning, orchestrator assignment bug, R lib pollution, torch sm_89, curl-shim, user-assisted download protocol)
4. **[sessions.md](sessions.md)** — Key session turning points (minimal chronological snapshots, recording decisive events only)

## One-Line Project Status (2026-05-24)

- **Code**: git HEAD `29a2a0a` (5 commits after `milestone-dlpfc-0.54 @ eb5d656`)
- **Data**: 18-slice ground-truth datasets downloaded (DLPFC×12 + Xenium Rep1/Rep2/paired + MOSTA E9.5/14.5/16.5, ~32 GB)
- **Tools**: 135-tool registry (191 → pruned to 133 → added 2 back = 135)
- **Reproducibility**: `bless` / `replay` / `eval` subcommands all implemented; the DLPFC golden has been blessed (ARI=0.5240, replay=0.5351)
- **Environment**: 6 conda envs in place; 10-image Docker architecture design complete, **2 already built** (base + mender), 8 remaining to build (celloracle/nicheformer/main/deepcell have known issues to fix)
- **API**: `.env.local` uses `micuapi.ai` + `claude-sonnet-4-6` (**the session API and the project API are billed separately; never touch ~/.bashrc or SECRETS/**)

## User and Red Lines (Most Important)

1. **WSL Linux only; Win11/PowerShell/cmd strictly forbidden**
2. **API isolation**: only edit the project `.env.local`; never touch `~/.bashrc`, `~/.claude/`, or `SECRETS/` (CC CLI credentials are billed separately)
3. **sudo password authorized**: `Yk15330594938@` (for legitimate operational use)
4. **Download >2 minutes → immediately hand off to the user for manual download**: provide the URL and target path; do not wait idly
5. **The user communicates in Chinese and does not read English**
6. **Submitting to Nature Methods**; pre-registration deadline **2026-06-30 (OSF/Zenodo)**

## Memory Index

Detailed machine-readable memory is in `/home/indulge/.claude/projects/-mnt-f-SpatialExplorer/memory/MEMORY.md`; 15 memory entries cover the user profile, API configuration, bless/replay status, and all feedback and pitfall notes.
