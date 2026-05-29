"""Reproducibility infrastructure for SpatialExplorer.

This package implements the bless / replay / eval workflow that anchors the
Nature Methods submission's reproducibility guarantees. See
``docs/SpatialExplorer_NatureMethods_Plan_2026-05-21.docx`` §4 for the
architectural rationale.

Public surface (intentionally narrow):

- :func:`environment.capture_environment_snapshot`
- :func:`environment.compute_data_fingerprint`
- :func:`scoring.score_run`
- :func:`bless.bless_dataset`           (Stage 4, in progress)
- :func:`replay.replay_dataset`         (Stage 5, in progress)
- :func:`eval_harness.run_eval`         (Stage 7, in progress)

The bless and eval candidate directories can be relocated via the
``SE_OUTPUTS_BLESS_DIR`` / ``SE_OUTPUTS_EVAL_DIR`` env vars. This exists
as an escape hatch for the WSL drvfs / NTFS cache-poisoning bug where
dotfile paths become uncreatable until WSL is restarted — set the env
var to a fresh non-dot path (e.g. ``outputs/bless``) to bypass.
"""
from __future__ import annotations

import os

__all__ = [
    "GOLDEN_VERSION",
    "OUTPUTS_GOLDEN_DIR",
    "OUTPUTS_BLESS_DIR",
    "OUTPUTS_EVAL_DIR",
]

# Bump when the golden_meta.json schema changes incompatibly.
GOLDEN_VERSION = "1.0.0"

OUTPUTS_GOLDEN_DIR = "outputs/golden"
OUTPUTS_BLESS_DIR = os.environ.get("SE_OUTPUTS_BLESS_DIR", "outputs/.bless")
OUTPUTS_EVAL_DIR = os.environ.get("SE_OUTPUTS_EVAL_DIR", "outputs/.eval")
