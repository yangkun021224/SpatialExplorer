"""Shared policy-to-runtime tool ID mapping for executable adapters."""

from __future__ import annotations


RUNTIME_TOOL_ID_ALIASES: dict[str, str] = {
    "gseapy": "gseapy_dual",
    "clusterprofiler": "clusterprofiler_gsea",
    "decoupler": "decoupler_ora",
    "pyscenic": "pyscenic_grnboost2",
    "arboreto": "arboreto_grnboost2",
}


def runtime_tool_id(tool_id: str, explicit_runtime_tool_id: str | None = None) -> str:
    """Return the executable adapter ID for a policy/tool-selection ID."""

    explicit = str(explicit_runtime_tool_id or "").strip()
    if explicit:
        return explicit
    normalized = str(tool_id or "").strip().lower()
    return RUNTIME_TOOL_ID_ALIASES.get(normalized, str(tool_id or "").strip())
