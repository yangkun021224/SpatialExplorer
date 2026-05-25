# SpatialExplorer Baselines — Reproducibility Index

This directory is the single landing page for everything required to
**reproduce** the 135-tool SpatialExplorer baseline stack. It does not run an
end-to-end pipeline — it captures *the exact environment and tool status* so
that a follow-up run on a different machine can verify both:

1. Every tool is installed and importable (connectivity)
2. Every top-tier tool answers a tiny representative call (functional)
3. The locked environment files match this host

If you only have time to read three lines:

- `SMOKE_TOOL_STATUS.md` — every tool, every install method, PASS/FAIL/SKIP
- `FUNCTIONAL_SMOKE.md` — top-tier tools (26) called once on toy data
- `REPRODUCIBILITY_MANIFEST.json` — git SHA + env locks + docker file hashes

---

## Layout

```
baselines/docs/
├── README.md                       # this file
├── SMOKE_TOOL_STATUS.{json,md}     # connectivity smoke (135 tools)
├── FUNCTIONAL_SMOKE.{json,md}      # toy-call functional smoke (26 tools)
├── TOOL_ENV_MATRIX.{json,md}       # tool → env → docker image mapping
├── REPRODUCIBILITY_MANIFEST.json   # git SHA + per-env hashes + docker hashes
└── SMOKE_<image>.{json,md}         # per-Docker-image smoke (written by smoke_in_docker.sh)

baselines/envs/
├── *.yml                           # conda env definitions (8 envs)
├── r_spatial_postinstall.R         # R head packages (~24)
├── main_requirements.txt           # pip freeze of spatial-explorer venv (690 pkgs)
└── locks/                          # explicit conda-lock + pip-freeze per env

baselines/docker/                   # 10 Dockerfiles + docker-compose.yml
baselines/runners/                  # 16-tool per-env runner scripts

scripts/
├── smoke_test_all_tools.py         # connectivity smoke (retry x3, linear backoff)
├── functional_smoke.py             # call-once-with-toy-input smoke (top 26)
├── smoke_in_docker.sh              # run connectivity smoke inside each image
├── build_tool_env_matrix.py        # regenerate TOOL_ENV_MATRIX.{json,md}
├── build_reproducibility_manifest.py  # regenerate REPRODUCIBILITY_MANIFEST.json
└── run_baseline_unified.py         # 16-tool unified dispatcher
```

---

## How to re-verify (host snapshot)

```bash
# 1. Re-snapshot env locks + docker hashes + git SHA into the manifest
/home/indulge/envs/spatial-explorer/bin/python \
    scripts/build_reproducibility_manifest.py

# 2. Connectivity smoke (3-retry, linear backoff)
/home/indulge/envs/spatial-explorer/bin/python \
    scripts/smoke_test_all_tools.py --workers 6
# Expected: ≥ 124 / 135 PASS+SKIP

# 3. Functional smoke (toy AnnData, 26 top-tier tools)
/home/indulge/envs/spatial-explorer/bin/python \
    scripts/functional_smoke.py --workers 2 --timeout 90
# Expected: 26 / 26 PASS

# 4. Regenerate the tool→env→image matrix
/home/indulge/envs/spatial-explorer/bin/python \
    scripts/build_tool_env_matrix.py
```

## How to re-verify (Docker)

After building images (see `../../REPRODUCING.md` § 3), connectivity smoke
inside every image:

```bash
./scripts/smoke_in_docker.sh
# Writes per-image SMOKE_<image>.json/.md into this directory.
```

## How to run a single baseline tool end-to-end

```bash
python scripts/run_baseline_unified.py \
    --tool graphst --dataset dlpfc_151673 \
    --seed 42 --out outputs/baselines/dlpfc_151673/graphst
```

Supported `--tool`: graphst, stagate, banksy, novae, cellcharter, deepst,
sedr, staligner, ccst, const, spaceflow, mender, nicheformer, bayesspace,
precast, spatialpca (16 total — covers all spatial-domain baselines used in
the Nature Methods benchmark).

---

## Acceptance gates

| Layer | Doc | Target |
|---|---|---|
| Connectivity | `SMOKE_TOOL_STATUS.md` | ≥ 124 / 135 PASS+SKIP, 0 hard FAIL outside R-while-installing |
| Functional | `FUNCTIONAL_SMOKE.md` | 26 / 26 PASS |
| Env lock | `REPRODUCIBILITY_MANIFEST.json` | All env hashes computed, git SHA captured, docker_files hashed |
| Per-image | `SMOKE_<image>.md` | Each image satisfies its method slice |

A green build = all four layers pass simultaneously on a single commit SHA.

---

## Provenance

- Date of first complete pass: 2026-05-23
- Initial registry: 191 tools → pruned to 133 → restored 2 (nicheformer,
  spatialpca) for the 16-tool baseline → **135 final**
- Pre-prune backup: `src/spatial_explorer/tool_registry/tools.json.bak_pre_prune_191`
- Pre-restore backup: `src/spatial_explorer/tool_registry/tools.json.bak_pre_add_missing`
- Host: WSL2 Linux 6.6+, RTX 4090, miniforge3, CUDA 12.1
- Smoke harness retry policy: 3 retries with linear backoff (2s, 4s, 6s)
  to absorb transient network failures and R packages installing in background
