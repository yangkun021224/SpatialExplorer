"""Derive the tool pool from the data instead of reading a fixed list.

The Visium pool was five tool names written into the adapter. They were chosen
partly by which tools happened to be runnable at the time and partly by ARI
measured on this project's own eight slices -- the second is the selection leak
the whole protocol exists to prevent, and the first is an accident of packaging.
A hardcoded list also has nothing to say about a platform nobody has run.

Two kinds of selection, and only one is allowed here.

Selection by applicability is a checkable fact about the data and the tool:
does the tool support this platform, does the slice meet the spot count the
tool's own publication states, is there an H&E image if the tool needs one, is
there a GPU. Nothing about the answer is involved.

Selection by expected accuracy is not available. No truth-free criterion ranks
tool quality -- measured at |rho| < 0.12 within a slice -- so a rule that picks
"the tools that will do well on data like this" is reading a signal that does
not exist. `ToolProfile` therefore has no field a score could hide in.

When applicability leaves more tools than the budget, the tiebreak is stated in
advance and consults no dataset: one tool per method family first, because the
measured gain comes from spanning families rather than from any one tool
(pooling five tools across three granularities scored 0.622 against 0.550 for
the strongest single tool, and 0.591 for picking the best tool per slice with
the answer in hand), then cost inside a family, which is a fact about the tool.

The budget was the one number here traceable to this corpus -- leaving any one
tool out of a five-tool pool cost at most 0.023 ARI -- and that saturation was
measured against the reference. It has since been re-measured both ways, and
the number turns out not to be load-bearing.

Without labels: adding tools in the order below and asking, at each pool size,
whether the emitted partition moves further than the pool's own resampling
wobble, the eight design slices saturate at 2, 2, 3, 3, 4, 4, 4 and 5, and
following that stopping rule scores 0.5726 where the fixed budget of five
scores 0.5697.

With labels, reported and not used: mean ARI by pool size runs 0.512, 0.525,
0.5725, 0.5713, 0.5697. It reaches its plateau at three and the three largest
sizes differ by 0.003 -- less than a tenth of the slice-to-slice spread. A
number the answer is that insensitive to is not a parameter anyone tuned.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence


@dataclass(frozen=True)
class ToolProfile:
    """What a tool needs, as its own documentation states it.

    Deliberately carries no accuracy, score or rank: a field of that kind would
    let a quality judgement -- which cannot be made without labels -- back into
    a decision that has to be made without them.
    """

    tool_id: str
    family: str
    cost_seconds: float
    platforms: tuple[str, ...] = ()
    min_spots: int = 0
    max_spots: int = 10 ** 9
    # How many genes the tool's own preprocessing asks for. A panel smaller than
    # this does not stop the tool: scanpy's highly_variable_genes keeps every
    # gene when n_top_genes exceeds n_vars, in both the seurat and seurat_v3
    # flavours, verified on 374- and 150-gene panels. The feature-selection step
    # becomes a no-op, which is a change in what the tool does, not an
    # inability to do it -- so this is recorded and never vetoed on.
    declared_n_top_genes: int = 0
    requires_he_image: bool = False
    requires_gpu: bool = False
    requires_reference_scrna: bool = False


def _supports_platform(profile: ToolProfile, platform: str) -> bool:
    """An empty platform list means the tool declares no restriction."""
    if not profile.platforms:
        return True
    platform = (platform or "").lower()
    return any(p.lower() in platform or platform in p.lower() for p in profile.platforms)


def applicable(
    profile: ToolProfile,
    *,
    platform: str,
    n_obs: int,
    n_vars: int = 0,
    has_he_image: bool = False,
    has_gpu: bool = False,
    has_reference_scrna: bool = False,
) -> tuple[bool, str]:
    """Whether the tool can run here, with the reason when it cannot."""

    if not _supports_platform(profile, platform):
        return False, f"platform {platform} not in {list(profile.platforms)}"
    if n_obs < profile.min_spots:
        return False, f"{n_obs} spots below the declared minimum {profile.min_spots}"
    if n_obs > profile.max_spots:
        return False, f"{n_obs} spots above the declared maximum {profile.max_spots}"
    if profile.requires_he_image and not has_he_image:
        return False, "needs an H&E image and none is present"
    # A declared GPU requirement is not evidence the tool cannot run without
    # one. Treating it as a hard exclusion dropped GraphST, STAGATE, SEDR and
    # CellCharter from a CPU machine that had just run all four across twelve
    # slices -- the registry flag means "faster on a GPU", and an observation of
    # the tool completing here outranks it. The flag survives as a cost factor
    # in the ordering rather than as a veto.
    if profile.requires_reference_scrna and not has_reference_scrna:
        return False, "needs a reference scRNA dataset and none is present"
    return True, ""


def select_tool_pool(
    candidates: Sequence[ToolProfile],
    *,
    platform: str,
    n_obs: int,
    n_vars: int = 0,
    has_he_image: bool = False,
    has_gpu: bool = False,
    has_reference_scrna: bool = False,
    budget: int = 5,
    cost_ceiling_seconds: float | None = None,
    verified_on_this_machine: Iterable[str] | None = None,
    explain: list[dict[str, Any]] | None = None,
) -> list[str]:
    """Applicable tools, one family at a time, cheapest first inside a family.

    Returns tool ids in the order they were taken. Passing ``explain`` collects
    a per-candidate record of why it was kept or dropped, which is what makes
    the routing decision auditable rather than asserted.

    ``budget`` counts tools, not seconds, so cost only breaks ties: a tool that
    cannot finish still gets picked once the budget is wide enough to reach it.
    Measured, not supposed -- SPARK ran 67 minutes on one 1937-gene section
    without returning, and with six SVG candidates and a budget of six it is
    selected anyway. ``cost_ceiling_seconds`` refuses such a tool on its own
    measured cost and records the refusal, so the pool cannot contain something
    the run will never get an answer from.
    """

    verified = set(verified_on_this_machine or ())
    kept: list[ToolProfile] = []
    for profile in candidates:
        ok, reason = applicable(
            profile, platform=platform, n_obs=n_obs, n_vars=n_vars,
            has_he_image=has_he_image, has_gpu=has_gpu,
            has_reference_scrna=has_reference_scrna,
        )
        if ok and cost_ceiling_seconds is not None and (
                profile.cost_seconds > cost_ceiling_seconds):
            ok = False
            reason = (f"measured cost {profile.cost_seconds:g}s exceeds the "
                      f"{cost_ceiling_seconds:g}s ceiling for this run")
        if explain is not None:
            note = ""
            if (n_vars and profile.declared_n_top_genes
                    and n_vars < profile.declared_n_top_genes):
                note = (f"panel of {n_vars} genes is smaller than the "
                        f"{profile.declared_n_top_genes} this tool selects, so its "
                        "feature-selection step keeps every gene and does nothing")
            explain.append({"tool_id": profile.tool_id, "applicable": ok,
                            "reason": reason or "meets every declared requirement",
                            "family": profile.family, "cost_seconds": profile.cost_seconds,
                            "note": note})
        if ok:
            kept.append(profile)

    def rank(profile: ToolProfile) -> tuple[int, float, str]:
        """Observed-to-run first, then cost. A GPU flag without a local
        observation is a real risk of a slow or failed run, so it costs the
        tool its priority -- but never its place."""
        untested_gpu = int(profile.requires_gpu and not has_gpu
                           and profile.tool_id not in verified)
        return (untested_gpu, profile.cost_seconds, profile.tool_id)

    by_family: dict[str, list[ToolProfile]] = {}
    for profile in sorted(kept, key=rank):
        by_family.setdefault(profile.family, []).append(profile)

    # Round-robin over families, so the first pass takes one of each and the
    # budget buys breadth before it buys depth.
    order = sorted(by_family, key=lambda f: (rank(by_family[f][0]), f))
    selected: list[str] = []
    depth = 0
    while len(selected) < budget and any(len(by_family[f]) > depth for f in order):
        for family in order:
            if len(selected) >= budget:
                break
            members = by_family[family]
            if depth < len(members):
                selected.append(members[depth].tool_id)
        depth += 1
    return selected


# Method families. Assigned from how a method works, which is a property of the
# published method rather than of anything measured here.
_FAMILY = {
    "graphst": "graph_contrastive", "ccst": "graph_contrastive", "const": "graph_contrastive",
    "stagate": "graph_attention", "spatialmgcn": "graph_attention",
    "banksy": "neighborhood_augmentation",
    "spagcn": "histology_gcn",
    "bayesspace": "bayesian_mrf", "bass": "bayesian_mrf", "precast": "bayesian_mrf",
    "spatialpca": "spatial_dimension_reduction",
    "sedr": "autoencoder", "deepst": "autoencoder", "spaceflow": "autoencoder",
    "cellcharter": "variational_neighborhood", "mender": "multirange_neighborhood",
    "novae": "foundation_model", "nicheformer": "foundation_model",
    "stlearn": "normalisation_clustering", "adept": "differential_augmented",
    "spacel": "graph_attention",
}


# How many genes each tool's own preprocessing selects, read out of the runner
# it ships with. No tool declares this in the registry -- all 150 entries state
# spot bounds and hardware flags and nothing about panel size -- so the number
# comes from the code that runs the tool rather than from a threshold of ours.
# It is descriptive only. An earlier version vetoed on it and so dropped MENDER
# and CellCharter, the first- and fourth-placed methods on a MERFISH panel,
# from a corpus they were built for.
#
# Only unclamped selections are listed. graphst_with_paste, spatialmgcn and
# staligner already write min(n_top_genes, adata.n_vars), so a small panel
# leaves them doing nothing rather than failing, and they carry no requirement.
# graphst, banksy, sedr and novae run no highly-variable-gene step at all.
DECLARED_N_TOP_GENES: Mapping[str, int] = {
    "adept": 3000,        # adept_runner.py:48   n_top_genes=3000
    "cellcharter": 2000,  # cellcharter_runner.py:47   n_top_genes=2000
    "ccst": 2000,         # ccst_runner.py:41    n_top_genes=2000
    "mender": 2000,       # mender_runner.py:33  n_top_genes=2000
    "spaceflow": 2000,    # spaceflow_runner.py:42   n_top_genes=2000
    "spacel": 3000,       # spacel_runner.py:45  n_top_genes=3000
    "stagate": 3000,      # stagate_runner.py:36 n_top_genes=3000
}


def profiles_from_registry(
    registry: Mapping[str, Any],
    *,
    measured_costs: Mapping[str, float] | None = None,
    default_cost: float = 120.0,
) -> list[ToolProfile]:
    """Build profiles from the tool registry's own declared requirements.

    The spot bounds and the image/GPU/reference flags come from each tool's
    published `data_feature_match.hard_requirements`, so the applicability rule
    is the tool authors' claim rather than ours. A tool that declares nothing
    gets the permissive defaults and is filtered only by what it does declare.
    """

    costs = dict(measured_costs or {})
    declared_genes = dict(DECLARED_N_TOP_GENES)
    profiles: list[ToolProfile] = []
    for entry in registry.get("tools", []) if isinstance(registry, Mapping) else registry:
        if not isinstance(entry, Mapping):
            continue
        tool_id = str(entry.get("tool_id") or entry.get("id") or "")
        if not tool_id:
            continue
        hard = ((entry.get("data_feature_match") or {}).get("hard_requirements") or {})
        profiles.append(ToolProfile(
            tool_id=tool_id,
            family=_FAMILY.get(tool_id, f"unassigned:{tool_id}"),
            cost_seconds=float(costs.get(tool_id, default_cost)),
            # The platform declaration lives under data_feature_match, not at the
            # top level. Reading `entry["platforms"]` made this filter dead code:
            # 0 of the 150 registry entries carry that key, 17 carry
            # `data_feature_match.platform_compatibility`, and an empty tuple means
            # "declares no restriction" -- so no tool was ever excluded on platform
            # grounds and "the pool is derived per platform" was not true of the
            # running code. Top level is still read first in case the registry
            # ever starts carrying it.
            platforms=tuple(entry.get("platforms")
                            or (entry.get("data_feature_match") or {}).get(
                                "platform_compatibility") or ()),
            min_spots=int(hard.get("min_spots") or 0),
            max_spots=int(hard.get("max_spots") or 10 ** 9),
            # The registry wins if a tool ever starts declaring this; until
            # then it comes from the runner the tool ships with.
            declared_n_top_genes=int(hard.get("n_top_genes")
                                     or declared_genes.get(tool_id, 0)),
            requires_he_image=bool(hard.get("requires_he_image")),
            requires_gpu=bool(hard.get("requires_gpu") or entry.get("gpu_required")),
            requires_reference_scrna=bool(hard.get("requires_reference_scrna")),
        ))
    return profiles
