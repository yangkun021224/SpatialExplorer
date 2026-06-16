"""Three-layer Repair Agent for ``replay --allow-regenerate``.

Architecture
------------
A repair attempt passes through three independent gates before the
patch is applied to the blessed golden notebook:

L1. **Prompted patch generator.** Calls
    :func:`spatial_explorer.agents.llm_utils.llm_call_json` with the
    strict ``repair_agent.txt`` prompt. Asks for a one-cell JSON patch.

L2. **AST whitelist.**
    :func:`spatial_explorer.reproducibility.ast_diff.validate_diff`
    structurally rejects any patch that removes a real-tool import,
    swaps in a fallback clustering algorithm, mutates a protected
    hyperparameter, or deletes the cell.

L3. **Reviewer LLM.** A second LLM call against the ``repair_reviewer.txt``
    prompt, with the AST signals from L2 attached, casts an independent
    accept/reject vote on the patch's *intent*.

The patch is applied iff all three gates accept.
:func:`repair_notebook` writes the patched cell back into the notebook
file in place (the caller usually re-executes immediately).

Outcomes
--------
:func:`repair_notebook` returns a dict::

    {
      "applied": bool,
      "reason": str,
      "layer_results": {
        "l1_patch": {...} | None,
        "l2_ast_verdict": {"approved": bool, "violations": [...]},
        "l3_reviewer": {"verdict": "approve|reject", "reason": "..."},
      },
      "category": str | None,
      "rationale": str | None,
    }
"""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from spatial_explorer.reproducibility.ast_diff import (
    DiffVerdict,
    validate_diff,
)

_PROMPTS_DIR = (
    Path(__file__).resolve().parent.parent / "prompts"
)
_REPAIR_PROMPT_PATH = _PROMPTS_DIR / "repair_agent.txt"
_REVIEWER_PROMPT_PATH = _PROMPTS_DIR / "repair_reviewer.txt"


def _load_prompt(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as e:
        raise RuntimeError(
            f"Repair Agent prompt missing at {path}: {e}"
        ) from e


def _read_notebook(notebook_path: Path) -> dict[str, Any]:
    import nbformat
    return nbformat.read(str(notebook_path), as_version=4)


def _write_notebook(notebook_path: Path, nb: Any) -> None:
    import nbformat
    with open(notebook_path, "w", encoding="utf-8") as f:
        nbformat.write(nb, f)


def _cell_source(cell: Any) -> str:
    src = getattr(cell, "source", None)
    if src is None and isinstance(cell, dict):
        src = cell.get("source", "")
    if isinstance(src, list):
        return "".join(src)
    return str(src or "")


def _surrounding_cell_sources(
    nb: Any, failing_idx: int, *, window: int = 2,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    cells = getattr(nb, "cells", []) or []
    for i in range(max(0, failing_idx - window),
                   min(len(cells), failing_idx + window + 1)):
        if i == failing_idx:
            continue
        out.append({
            "index": i,
            "cell_type": getattr(cells[i], "cell_type", "code"),
            "source": _cell_source(cells[i])[:1500],
        })
    return out


def _excerpt_meta(golden_dir: Path | None) -> dict[str, Any]:
    if golden_dir is None:
        return {}
    meta_path = golden_dir / "golden_meta.json"
    if not meta_path.exists():
        return {}
    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}
    return {
        "dataset": meta.get("dataset"),
        "created_at": meta.get("created_at"),
        "golden_version": meta.get("golden_version"),
        "key_packages": (
            (meta.get("environment_snapshot") or {}).get("key_packages") or {}
        ),
        "cli_args": meta.get("cli_args"),
    }


# ---------------------------------------------------------------------------
# Layer 1 — patch generation
# ---------------------------------------------------------------------------

def _layer1_generate_patch(
    *,
    failing_source: str,
    error: str,
    traceback: str | None,
    surrounding_cells: list[dict[str, Any]],
    golden_meta_excerpt: dict[str, Any],
    llm_call_json,
) -> dict[str, Any]:
    """Call the patch-generation LLM. Never raises; returns ``{}`` on failure."""
    system = _load_prompt(_REPAIR_PROMPT_PATH)
    user_payload = {
        "failing_cell_source": failing_source,
        "error": error,
        "traceback": (traceback or "")[:4000],
        "surrounding_cells": surrounding_cells,
        "golden_meta_excerpt": golden_meta_excerpt,
    }
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": json.dumps(user_payload, default=str)},
    ]
    try:
        out = llm_call_json(messages, max_tokens=3000, temperature=0)
    except Exception as e:
        return {"_error": f"L1 LLM call failed: {e}"}
    if not isinstance(out, dict):
        return {"_error": "L1 LLM returned non-dict"}
    return out


# ---------------------------------------------------------------------------
# Layer 3 — reviewer LLM
# ---------------------------------------------------------------------------

def _layer3_review_patch(
    *,
    old_source: str,
    new_source: str,
    error: str,
    rationale: str,
    category: str,
    ast_verdict: DiffVerdict,
    llm_call_json,
) -> dict[str, Any]:
    """Independent reviewer LLM. Returns ``{verdict, reason}``."""
    system = _load_prompt(_REVIEWER_PROMPT_PATH)
    payload = {
        "error": error,
        "old_source": old_source,
        "new_source": new_source,
        "rationale": rationale,
        "category": category,
        "signals": ast_verdict.signals,
    }
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": json.dumps(payload, default=str)},
    ]
    try:
        out = llm_call_json(messages, max_tokens=2000, temperature=0)
    except Exception as e:
        return {"verdict": "reject", "reason": f"L3 LLM call failed: {e}"}
    if not isinstance(out, dict):
        return {"verdict": "reject", "reason": "L3 LLM returned non-dict"}
    verdict = str(out.get("verdict") or "").lower().strip()
    if verdict not in ("approve", "reject"):
        return {"verdict": "reject",
                "reason": f"L3 LLM returned unrecognized verdict: {verdict!r}"}
    return {
        "verdict": verdict,
        "reason": str(out.get("reason") or ""),
    }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def repair_notebook(
    *,
    notebook_path: Path,
    failing_cell_index: int,
    error: str,
    traceback: str | None = None,
    golden_dir: Path | None = None,
    llm_call_json=None,
) -> dict[str, Any]:
    """Attempt a three-layer-validated repair of one notebook cell.

    Parameters
    ----------
    notebook_path
        Path to the notebook to patch in place.
    failing_cell_index
        Zero-based index of the cell that errored during replay.
    error, traceback
        Surfaced from nbclient.
    golden_dir
        Directory containing ``golden_meta.json`` (used for context).
    llm_call_json
        Optional injection point — defaults to
        :func:`spatial_explorer.agents.llm_utils.llm_call_json`. Tests
        supply a mock that returns canned JSON without hitting the API.

    Returns
    -------
    dict
        Structured outcome (see module docstring). ``applied`` is True
        iff the patch passed all three layers and was written back.
    """
    if llm_call_json is None:
        try:
            from spatial_explorer.agents.llm_utils import (
                llm_call_json as _real_call,
            )
        except Exception as e:
            return {
                "applied": False,
                "reason": f"llm_utils unavailable: {e}",
                "layer_results": {},
            }
        llm_call_json = _real_call

    try:
        nb = _read_notebook(notebook_path)
    except Exception as e:
        return {
            "applied": False,
            "reason": f"failed to read notebook: {e}",
            "layer_results": {},
        }
    cells = getattr(nb, "cells", []) or []
    if not (0 <= failing_cell_index < len(cells)):
        return {
            "applied": False,
            "reason": (
                f"failing_cell_index {failing_cell_index} out of range "
                f"(notebook has {len(cells)} cells)"
            ),
            "layer_results": {},
        }
    failing_cell = cells[failing_cell_index]
    if getattr(failing_cell, "cell_type", "code") != "code":
        return {
            "applied": False,
            "reason": "failing cell is not a code cell",
            "layer_results": {},
        }
    old_source = _cell_source(failing_cell)

    # Layer 1 — generate patch
    surrounding = _surrounding_cell_sources(nb, failing_cell_index)
    meta_excerpt = _excerpt_meta(golden_dir)
    l1 = _layer1_generate_patch(
        failing_source=old_source,
        error=error,
        traceback=traceback,
        surrounding_cells=surrounding,
        golden_meta_excerpt=meta_excerpt,
        llm_call_json=llm_call_json,
    )
    if l1.get("_error"):
        return {
            "applied": False,
            "reason": l1["_error"],
            "layer_results": {"l1_patch": l1},
        }
    new_source = l1.get("patched_source")
    category = l1.get("category")
    rationale = l1.get("rationale") or ""
    if (new_source is None
            or str(category).lower() == "unrepairable"):
        return {
            "applied": False,
            "reason": f"L1 declined to patch: {rationale!r}",
            "layer_results": {"l1_patch": l1},
            "category": category,
            "rationale": rationale,
        }
    if not isinstance(new_source, str):
        return {
            "applied": False,
            "reason": (
                f"L1 returned non-string patched_source "
                f"({type(new_source).__name__})"
            ),
            "layer_results": {"l1_patch": l1},
        }

    # Layer 2 — AST whitelist
    ast_verdict = validate_diff(old_source, new_source)
    if not ast_verdict.approved:
        return {
            "applied": False,
            "reason": "L2 AST whitelist rejected the patch",
            "layer_results": {
                "l1_patch": l1,
                "l2_ast_verdict": asdict(ast_verdict),
            },
            "category": category,
            "rationale": rationale,
        }

    # Layer 3 — reviewer LLM
    l3 = _layer3_review_patch(
        old_source=old_source,
        new_source=new_source,
        error=error,
        rationale=rationale,
        category=str(category or ""),
        ast_verdict=ast_verdict,
        llm_call_json=llm_call_json,
    )
    if l3.get("verdict") != "approve":
        return {
            "applied": False,
            "reason": f"L3 reviewer rejected: {l3.get('reason')!r}",
            "layer_results": {
                "l1_patch": l1,
                "l2_ast_verdict": asdict(ast_verdict),
                "l3_reviewer": l3,
            },
            "category": category,
            "rationale": rationale,
        }

    # Apply patch.
    try:
        if hasattr(failing_cell, "source"):
            failing_cell.source = new_source
        else:
            failing_cell["source"] = new_source
        # Clear stale outputs so re-execution starts clean.
        if hasattr(failing_cell, "outputs"):
            failing_cell.outputs = []
        elif isinstance(failing_cell, dict):
            failing_cell["outputs"] = []
        _write_notebook(notebook_path, nb)
    except Exception as e:
        return {
            "applied": False,
            "reason": f"writeback failed: {e}",
            "layer_results": {
                "l1_patch": l1,
                "l2_ast_verdict": asdict(ast_verdict),
                "l3_reviewer": l3,
            },
            "category": category,
            "rationale": rationale,
        }

    return {
        "applied": True,
        "reason": "all three layers approved; patch written",
        "layer_results": {
            "l1_patch": l1,
            "l2_ast_verdict": asdict(ast_verdict),
            "l3_reviewer": l3,
        },
        "category": category,
        "rationale": rationale,
    }
