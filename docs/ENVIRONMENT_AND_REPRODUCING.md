# SpatialExplorer Environment And Reproducing

Updated: 2026-06-14 clean handoff.

## Environment

Run the project from WSL/Linux:

```bash
cd /mnt/f/resource/spatialexplorer_standalone
source /mnt/f/Resource/SpatialExplorer_Standalone/.wsl_activate.sh
export PYTHONUTF8=1
export PYTHONUNBUFFERED=1
export PYTHONPATH=src:vendored
export QT_QPA_PLATFORM=offscreen
export MPLBACKEND=Agg
PY=/home/indulge/envs/spatial-explorer/bin/python
```

Do not run the project with Windows Python, PowerShell Python, or cmd Python.

## Secrets

API keys, tokens, sudo passwords, and private proxy credentials must stay in
local ignored files such as `.env.local`. Do not write secrets into docs,
source, tests, commits, or output summaries.

## Outputs

`outputs/` is scratch experiment storage. It was cleared during the 2026-06-14
handoff cleanup. New tasks may create new subdirectories there, but old deleted
paths are not evidence.

## Verification

Use targeted checks for the new task. Do not run broad benchmark sweeps by
default.

Basic syntax examples:

```bash
$PY -m py_compile run_agent.py
$PY -m pytest -q tests/test_config.py
```

Before any future publishable benchmark run, verify the real dataset path under
`data/datasets/` or `data/derived/`, then record the exact command, input path,
tool id, output path, and metric scorer used.
