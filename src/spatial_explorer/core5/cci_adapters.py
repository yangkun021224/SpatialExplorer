"""Cell-communication adapters for bounded Core5 contract trials."""

from __future__ import annotations

import functools
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from spatial_explorer.resources import tool_source


CCI_RESULT_SCHEMA_VERSION = "cell_communication_result.v1"
DEFAULT_CCI_CSV = Path("data/functions/cci/raw/IPMN_LG1_exprsn_df.csv")


_CCI_GT_TOKENS = (
    "ground_truth", "ground.truth", "groundtruth", "original_domain",
    "_gt", "gt_", "annotation", "manual",
)


def select_cci_groupby_col(obs_columns, preferred_groupby=None):
    """Choose the cell-type/domain grouping column for CCI, never the GT label (OPT-5).

    Order: (1) the agent-produced ``preferred_groupby`` (latest_celltype_col — never GT);
    (2) a predicted/given cell-type column (contains 'celltype'/'cell_type', excluding
    score/prob and GT-token names); (3) a predicted spatial-domain column (``*_domain(s)``,
    excluding GT). GT-token columns (ground_truth/original_domain/_gt/annotation/manual) are
    never returned, but a benchmark-given bare ``cell_type`` IS allowed (IPMN/MOSTA input).
    Returns the column name or None.
    """
    cols = [str(c) for c in obs_columns]

    def _is_gt(c: str) -> bool:
        cl = c.lower()
        return any(tok in cl for tok in _CCI_GT_TOKENS)

    # 1) prefer the agent-produced prediction column (never GT)
    if preferred_groupby and preferred_groupby in cols and not _is_gt(preferred_groupby):
        return preferred_groupby
    # 2) a cell-type label column (predicted or benchmark-given), excluding GT-token names.
    #    R2-F red-line: the STAMapper-benchmark GT is literally named 'celltype' and is NOT a
    #    GT-token, so a naive first-match would leak it. Prefer a PREDICTION-marked col
    #    (contains 'label'/'pred', e.g. celltype_stamapper_labels) over a bare celltype/cell_type
    #    (which may be the GT); fall back to bare cell_type only when no prediction col exists.
    _celltype_cols = [c for c in cols
                      if ("celltype" in c.lower() or "cell_type" in c.lower())
                      and "score" not in c.lower() and "prob" not in c.lower() and not _is_gt(c)]
    for c in _celltype_cols:
        cl = c.lower()
        if "label" in cl or "pred" in cl:
            return c
    for c in _celltype_cols:
        return c
    # 3) a predicted spatial-domain column, excluding GT
    for c in cols:
        cl = c.lower()
        if (cl.endswith("_domains") or cl.endswith("_domain")) and not _is_gt(c):
            return c
    return None


def select_cci_gene_indices(X, max_genes, var_names=None, lr_genes=None):
    """Pick up to ``max_genes`` gene column indices for the CCI export.

    The CCI export previously took a positional head-slice ``X[:, :max_genes]`` (file order),
    which dropped ligand/receptor genes past that index even though they pass the downstream
    %-expression filter -> too few LR pairs -> 0 significant (OPT-19). Selecting by fraction
    expressing fixes the file-order bug, but pure top-N by expression *still* drops true LR
    genes when the budget cuts the matrix (IPMN 19730->10000, MOSTA 22385->10000), because
    ligands/receptors are low-expression, not housekeeping (OPT-19 round-2).

    So when ``var_names`` + ``lr_genes`` are supplied, known ligand/receptor genes are PROTECTED
    from the cut (matched case-insensitively, so mouse Title-case symbols hit), and the rest of
    the budget is filled by fraction-expressing. Omitting them keeps the pure-expression
    behaviour (backward compatible). Returns a SORTED index list; a no-op (all indices) when
    max_genes >= n_genes.
    """
    n_genes = int(X.shape[1])
    k = min(max(int(max_genes), 1), n_genes)
    if k >= n_genes:
        return list(range(n_genes))
    frac = np.asarray((X > 0).mean(axis=0)).ravel()  # dense ndarray + scipy sparse both OK
    if var_names is not None and lr_genes:
        lr = {str(s).upper() for s in lr_genes}
        names = [str(v).upper() for v in var_names]
        protected = [i for i in range(n_genes) if i < len(names) and names[i] in lr and frac[i] > 0]
        if protected:
            if len(protected) >= k:  # more LR genes than budget -> keep the most-expressed LR genes
                return sorted(sorted(protected, key=lambda i: (-frac[i], i))[:k])
            prot = set(protected)
            rest = [i for i in range(n_genes) if i not in prot]
            fill = sorted(rest, key=lambda i: (-frac[i], i))[: k - len(protected)]
            return sorted(prot | set(fill))
    top = np.argsort(-frac, kind="mergesort")[:k]     # stable descending by expression
    return sorted(int(i) for i in top)


# SpaCCI LR databases that ship mouse data (vendor .../SpaCCI-main/R/database.R): CellChat
# carries CellChatDB.human + CellChatDB.mouse, Cellinker carries both. CellPhoneDB / ICELLNET /
# ConnectomeDB are human-only and the R code hard-stop()s on (species=Mouse, those DBs).
_CCI_MOUSE_CAPABLE_DBS = ("cellchat", "cellinker")
_CCI_MOUSE_TOKENS = ("mouse", "mus_musculus", "mus musculus", "mm", "mmu", "mm10")
_CCI_HUMAN_TOKENS = ("human", "homo_sapiens", "homo sapiens", "hs", "hsa", "grch38", "hg38", "hg19")


def resolve_cci_species_db(species_guess, requested_species="Human", requested_database="CellChat"):
    """Couple the SpaCCI ``(species, database)`` so mouse data uses a mouse-capable LR database.

    Run-1 MOSTA bug (OPT-14): the template defaulted ``species='Human'`` regardless of scout's
    ``species_guess``, and SpaCCI's ``database.R`` HARD-STOPS on (Mouse, CellPhoneDB) — so mouse
    data with the human default produced 0 LR pairs -> 0 interactions -> F1=0. Simply switching
    ``species`` to ``Mouse`` without changing the DB still crashes; the DB must move with it.

    - species_guess == mouse -> (``"Mouse"``, mouse-capable DB). The requested DB is preserved
      when it already supports mouse (CellChat/Cellinker); otherwise it is switched to CellChat.
    - species_guess == human -> (``"Human"``, requested_database) — unchanged. The default is
      CellChat: Benchmarking-CCI scored SpaCCI under its native DB, which its Methods and the
      official tutorial (``LR_database("Human", "CellChat", ...)``) give as CellChat.
    - unknown / empty -> (requested_species, requested_database) — no behaviour change.
    """
    token = (species_guess or "").strip().lower()
    if token in _CCI_MOUSE_TOKENS:
        db = requested_database if (requested_database or "").strip().lower() in _CCI_MOUSE_CAPABLE_DBS else "CellChat"
        return "Mouse", db
    if token in _CCI_HUMAN_TOKENS:
        return "Human", requested_database
    return requested_species, requested_database


DEFAULT_CELLPHONEDB_ZIP = tool_source(
    "cell_communication/CellphoneDB-master/CellphoneDB-master/"
    "NatureProtocols2024_case_studies/v5.0.0/cellphonedb.zip"
)
DEFAULT_CELLNEST_ROOT = tool_source(
    "cell_communication/CellNEST-main/CellNEST-main"
)
DEFAULT_CELLNEST_DATABASE = DEFAULT_CELLNEST_ROOT / "database/CellNEST_database.csv"


@functools.lru_cache(maxsize=1)
def load_cci_lr_gene_symbols() -> frozenset:
    """Union of ligand/receptor gene symbols from the Python-loadable LR databases.

    CellNEST curated pairs (~1590 symbols) ∪ CellPhoneDB gene table (~1354 symbols), UPPER-cased
    so a single set matches both human (TGFB1) and mouse (Tgfb1) gene symbols. Passed to
    select_cci_gene_indices to PROTECT ligand/receptor genes from the CCI gene-count cut — they
    are low-expression and pure top-N-by-expression would drop them (OPT-19 round-2). Returns an
    empty set on any read failure, in which case selection falls back to pure expression.
    """
    import re as _re
    import zipfile as _zipfile

    symbols: set[str] = set()

    def _split(value) -> list[str]:
        return [p for p in _re.split(r"[+_|&,/ ]+", str(value).strip()) if p and p.lower() != "nan"]

    try:  # CellNEST curated ligand/receptor pairs
        cellnest = pd.read_csv(DEFAULT_CELLNEST_DATABASE, usecols=["Ligand", "Receptor"])
        for column in ("Ligand", "Receptor"):
            for value in cellnest[column]:
                symbols.update(_split(value))
    except Exception:
        pass

    try:  # CellPhoneDB gene table (the DB SpaCCI actually uses for human)
        with _zipfile.ZipFile(DEFAULT_CELLPHONEDB_ZIP) as archive:
            member = next(name for name in archive.namelist() if name.endswith("gene_table.csv"))
            with archive.open(member) as handle:
                genes = pd.read_csv(handle)
        for column in ("hgnc_symbol", "gene_name"):
            if column in genes.columns:
                symbols.update(str(s).strip() for s in genes[column].dropna())
    except Exception:
        pass

    return frozenset(s.upper() for s in symbols if s and str(s).lower() != "nan")


DLPFC_COMPOSITION_METADATA_COLUMNS = {
    "Excitatory_neurons",
    "Inhibitory_neuron",
    "Astrocyte",
    "Oligodendrocyte",
    "Oligodendrocyte_precursor_cell",
    "Microglia",
    "Pericytes",
    "Endothelial_cells",
}
CCI_METADATA_COLUMNS = {
    "Unnamed: 0",
    "x",
    "y",
    "cell",
    "cell_type",
    "B.cell",
    "NK.cell",
    "DCs.cell",
    "T.cell",
    "Endothelial.cell",
    "Epithelial.cell",
    "Fibroblast.cell",
    "Myeloid.cell",
    "mast.cell",
    "plasma.cell",
    *DLPFC_COMPOSITION_METADATA_COLUMNS,
}


def _as_metadata_columns(columns: Any) -> set[str]:
    if columns is None:
        return set()
    if isinstance(columns, str):
        values = [columns]
    else:
        values = list(columns)
    return {str(column).strip() for column in values if str(column).strip()}


def _cci_metadata_columns(extra_metadata_columns: Any = None) -> set[str]:
    return {str(column) for column in CCI_METADATA_COLUMNS} | _as_metadata_columns(extra_metadata_columns)


def _gene_feature_columns(frame: pd.DataFrame, extra_metadata_columns: Any = None) -> list[str]:
    metadata_columns = _cci_metadata_columns(extra_metadata_columns)
    return [column for column in frame.columns if str(column) not in metadata_columns]


def _present_metadata_columns(frame: pd.DataFrame, extra_metadata_columns: Any = None) -> list[str]:
    metadata_columns = _cci_metadata_columns(extra_metadata_columns)
    return sorted(str(column) for column in frame.columns if str(column) in metadata_columns)


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _first_matching_file(directory: Path, pattern: str) -> Path:
    matches = sorted(directory.glob(pattern))
    if not matches:
        raise FileNotFoundError(f"no files matching {pattern!r} in {directory}")
    if len(matches) > 1:
        return max(matches, key=lambda item: item.stat().st_mtime)
    return matches[0]


def _sanitize_cellnest_name(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in {"_", "-"} else "_" for ch in value.strip())
    return cleaned.strip("_") or "spatialexplorer_cellnest"


def _cellnest_attention_vector(attention_bundle: list[Any], preferred_index: int = 4) -> np.ndarray:
    if len(attention_bundle) <= preferred_index:
        raise ValueError("CellNEST attention bundle is missing layer-2 normalized attention scores")
    values = np.asarray(attention_bundle[preferred_index], dtype=float)
    if values.ndim == 1:
        return values
    return np.nanmean(values.reshape(values.shape[0], -1), axis=1)


def _cellnest_empty_result_columns() -> list[str]:
    return [
        "ligand",
        "receptor",
        "interaction_name",
        "pathway",
        "score",
        "attention_score",
        "cellnest_attention_l1",
        "cellnest_attention_l2_unnormalized",
        "cellnest_attention_l1_unnormalized",
        "cellnest_spatial_weight",
        "cellnest_lr_expression_score",
        "cellnest_lr_id",
        "from_cell",
        "to_cell",
        "from_id",
        "to_id",
        "component",
        "method_output_level",
    ]


def _cellnest_result_rows_from_attention(
    *,
    row_col: list[Any],
    edge_weight: list[Any],
    lig_rec: list[Any],
    barcode_info: list[Any],
    attention_bundle: list[Any],
    max_interactions: int = 50,
) -> pd.DataFrame:
    """Convert CellNEST adjacency and attention bundle into common CCI rows.

    CellNEST's GAT layer appends self-loops during training, so the attention
    edge index may contain edges that do not correspond to LR rows from
    preprocess. We map attention rows back to LR records by directed endpoint
    and per-pair occurrence order, then skip unmatched self-loop rows.
    """
    columns = _cellnest_empty_result_columns()
    if not row_col or not lig_rec:
        return pd.DataFrame(columns=columns)

    attention_index = np.asarray(attention_bundle[0])
    if attention_index.ndim != 2 or attention_index.shape[0] != 2:
        raise ValueError("CellNEST attention bundle edge index must have shape [2, n_edges]")
    attention_l2 = _cellnest_attention_vector(attention_bundle, 4)
    attention_l1 = _cellnest_attention_vector(attention_bundle, 1) if len(attention_bundle) > 1 else attention_l2
    attention_l2_unnorm = _cellnest_attention_vector(attention_bundle, 2) if len(attention_bundle) > 2 else attention_l2
    attention_l1_unnorm = _cellnest_attention_vector(attention_bundle, 3) if len(attention_bundle) > 3 else attention_l1

    edges_by_pair: dict[tuple[int, int], list[int]] = {}
    for idx, pair in enumerate(row_col):
        if len(pair) < 2:
            continue
        key = (int(pair[0]), int(pair[1]))
        edges_by_pair.setdefault(key, []).append(idx)

    barcode_by_id: dict[int, str] = {}
    component_by_id: dict[int, Any] = {}
    for idx, item in enumerate(barcode_info):
        barcode_by_id[idx] = str(item[0]) if len(item) > 0 else str(idx)
        component_by_id[idx] = item[3] if len(item) > 3 else -1

    offsets: dict[tuple[int, int], int] = {}
    rows: list[dict[str, Any]] = []
    for att_idx in range(attention_index.shape[1]):
        if att_idx >= len(attention_l2):
            break
        src = int(attention_index[0, att_idx])
        dst = int(attention_index[1, att_idx])
        key = (src, dst)
        source_indices = edges_by_pair.get(key)
        if not source_indices:
            continue
        occurrence = offsets.get(key, 0)
        if occurrence >= len(source_indices):
            continue
        edge_idx = source_indices[occurrence]
        offsets[key] = occurrence + 1
        lr = lig_rec[edge_idx]
        ligand = str(lr[0]) if len(lr) > 0 else ""
        receptor = str(lr[1]) if len(lr) > 1 else ""
        weight = edge_weight[edge_idx] if edge_idx < len(edge_weight) else []
        spatial_weight = float(weight[0]) if len(weight) > 0 else np.nan
        lr_expression_score = float(weight[1]) if len(weight) > 1 else np.nan
        lr_id = int(weight[2]) if len(weight) > 2 and not pd.isna(weight[2]) else -1
        score = float(attention_l2[att_idx])
        rows.append(
            {
                "ligand": ligand,
                "receptor": receptor,
                "interaction_name": f"{ligand}_{receptor}",
                "pathway": "CellNEST",
                "score": score,
                "attention_score": score,
                "cellnest_attention_l1": float(attention_l1[att_idx]) if att_idx < len(attention_l1) else np.nan,
                "cellnest_attention_l2_unnormalized": float(attention_l2_unnorm[att_idx])
                if att_idx < len(attention_l2_unnorm)
                else np.nan,
                "cellnest_attention_l1_unnormalized": float(attention_l1_unnorm[att_idx])
                if att_idx < len(attention_l1_unnorm)
                else np.nan,
                "cellnest_spatial_weight": spatial_weight,
                "cellnest_lr_expression_score": lr_expression_score,
                "cellnest_lr_id": lr_id,
                "from_cell": barcode_by_id.get(src, str(src)),
                "to_cell": barcode_by_id.get(dst, str(dst)),
                "from_id": src,
                "to_id": dst,
                "component": component_by_id.get(src, -1),
                "method_output_level": "cellnest_bounded_attention",
            }
        )

    result = pd.DataFrame(rows, columns=columns)
    if result.empty:
        return result
    result = result.sort_values("score", ascending=False).reset_index(drop=True)
    if int(max_interactions) > 0:
        result = result.head(int(max_interactions)).reset_index(drop=True)
    return result


def _complex_parts(name: Any) -> list[str]:
    if pd.isna(name):
        return []
    return [part for part in str(name).split("_") if part]


def _complex_mean_expression(parts: list[str], gene_means: pd.Series) -> float:
    if not parts or any(part not in gene_means.index for part in parts):
        return 0.0
    return float(min(gene_means.loc[part] for part in parts))


def _standardize_lr_db(lr_db: pd.DataFrame) -> pd.DataFrame:
    return lr_db.rename(columns={"0": "ligand", "1": "receptor", "2": "pathway", "3": "signaling_type"})


def _filter_lr_db_to_gene_set(lr_db: pd.DataFrame, gene_set: set[str]) -> pd.DataFrame:
    if not all(column in lr_db.columns for column in ("ligand", "receptor")):
        raise ValueError("ligand-receptor database is missing ligand/receptor columns")
    return lr_db[
        lr_db["ligand"].map(lambda value: all(part in gene_set for part in _complex_parts(value)))
        & lr_db["receptor"].map(lambda value: all(part in gene_set for part in _complex_parts(value)))
    ].copy()


def _select_lr_database_for_gene_set(
    *,
    database: str,
    species: str,
    gene_set: set[str],
    loader,
) -> tuple[pd.DataFrame, str, dict[str, int]]:
    requested = species.strip().lower() if species else "human"
    candidates = ("human", "mouse") if requested in {"auto", "infer", "auto_detect"} else (requested,)
    filtered_by_species: dict[str, pd.DataFrame] = {}
    counts: dict[str, int] = {}
    for candidate_species in candidates:
        lr_db = _standardize_lr_db(loader(database=database, species=candidate_species))
        filtered = _filter_lr_db_to_gene_set(lr_db, gene_set)
        filtered_by_species[candidate_species] = filtered
        counts[candidate_species] = int(len(filtered))
    selected_species = max(candidates, key=lambda item: counts[item])
    return filtered_by_species[selected_species], selected_species, counts


def _native_score_quality_warnings(result: pd.DataFrame) -> list[str]:
    if result.empty or "score" not in result.columns:
        return []
    scores = pd.to_numeric(result["score"], errors="coerce").fillna(0.0)
    if len(scores) > 0 and float(scores.max()) <= 0.0:
        return [
            "native COMMOT returned candidate LR rows but all bounded scores are zero; "
            "treat this as route/schema evidence only, not biological communication signal"
        ]
    return []


def _non_null_parts(row: pd.Series, prefix: str) -> list[str]:
    parts: list[str] = []
    for column, value in row.items():
        if not str(column).startswith(prefix):
            continue
        if pd.isna(value):
            continue
        text = str(value).strip()
        if text and text.lower() != "none":
            parts.append(text)
    return parts


def _spatialdm_pair_expression_score(
    *,
    ligand_row: pd.Series,
    receptor_row: pd.Series,
    gene_means: pd.Series,
) -> float:
    ligands = _non_null_parts(ligand_row, "Ligand")
    receptors = _non_null_parts(receptor_row, "Receptor")
    ligand_score = _complex_mean_expression(ligands, gene_means)
    receptor_score = _complex_mean_expression(receptors, gene_means)
    return float(math.sqrt(max(ligand_score, 0.0) * max(receptor_score, 0.0)))


def _median_nearest_neighbor_distance(coords: np.ndarray) -> float:
    from scipy.spatial import cKDTree

    if coords.shape[0] < 2:
        raise ValueError("SpatialDM CCI adapter requires at least two observations")
    distances, _ = cKDTree(coords).query(coords, k=2)
    nearest = np.asarray(distances[:, 1], dtype=float)
    nearest = nearest[np.isfinite(nearest) & (nearest > 0)]
    if nearest.size == 0:
        return 1.0
    return float(np.median(nearest))


def _spatialdm_result_rows(
    global_res: pd.DataFrame,
    gene_inter: pd.DataFrame,
    *,
    expose_generic_pvalue: bool = False,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for interaction_id, row in global_res.iterrows():
        ligands = _non_null_parts(row, "Ligand")
        receptors = _non_null_parts(row, "Receptor")
        meta = gene_inter.loc[interaction_id] if interaction_id in gene_inter.index else pd.Series(dtype=object)
        z = float(pd.to_numeric(pd.Series([row.get("z")]), errors="coerce").fillna(0.0).iloc[0])
        z_pval = float(pd.to_numeric(pd.Series([row.get("z_pval")]), errors="coerce").fillna(1.0).iloc[0])
        bounded_p = min(max(z_pval, 1e-300), 1.0)
        rank_score = max(z, 0.0) * (-math.log10(bounded_p))
        interaction_name = str(meta.get("interaction_name_2") or meta.get("interaction_name") or interaction_id)
        record = {
            "ligand": "|".join(ligands),
            "receptor": "|".join(receptors),
            "interaction_name": interaction_name,
            "spatialdm_interaction_id": str(interaction_id),
            "pathway": str(meta.get("pathway_name", "")),
            "signaling_type": str(meta.get("annotation", "")),
            "score": float(rank_score),
            "z": float(z),
            "z_pval": float(z_pval),
            "method_output_level": "spatialdm_global_zscore",
        }
        if expose_generic_pvalue:
            record["pvalue"] = float(z_pval)
        rows.append(record)
    result = pd.DataFrame(rows)
    if result.empty:
        return result
    return result.sort_values(["score", "z"], ascending=[False, False]).reset_index(drop=True)


def _cellphonedb_partner_gene(row: pd.Series, *, gene_col: str, pair_index: int) -> str:
    value = row.get(gene_col)
    if not pd.isna(value) and str(value).strip():
        return str(value).strip()
    pair = str(row.get("interacting_pair", "")).strip()
    parts = [part for part in pair.split("_") if part]
    if len(parts) > pair_index:
        return parts[pair_index]
    partner_col = "partner_a" if pair_index == 0 else "partner_b"
    partner = str(row.get(partner_col, "")).strip()
    if ":" in partner:
        return partner.split(":", 1)[1]
    return partner


def _cellphonedb_long_result(
    *,
    means_path: Path,
    pvalues_path: Path,
    scores_path: Path | None,
    separator: str,
    pvalue_threshold: float,
    max_interactions: int,
    expose_generic_pvalue: bool = False,
) -> pd.DataFrame:
    id_columns = [
        "id_cp_interaction",
        "interacting_pair",
        "partner_a",
        "partner_b",
        "gene_a",
        "gene_b",
        "secreted",
        "receptor_a",
        "receptor_b",
        "annotation_strategy",
        "is_integrin",
        "directionality",
        "classification",
    ]
    means = pd.read_csv(means_path, sep="\t")
    pvalues = pd.read_csv(pvalues_path, sep="\t")
    scores = pd.read_csv(scores_path, sep="\t") if scores_path is not None and scores_path.exists() else None
    means = means[means["directionality"].astype(str).eq("Ligand-Receptor")].copy()
    pvalues = pvalues[pvalues["directionality"].astype(str).eq("Ligand-Receptor")].copy()
    if scores is not None:
        scores = scores[scores["directionality"].astype(str).eq("Ligand-Receptor")].copy()

    value_columns = [column for column in means.columns if column not in id_columns]
    if not value_columns:
        raise ValueError("CellPhoneDB means output has no cell-type pair columns")

    means_long = means[id_columns + value_columns].melt(
        id_vars=id_columns,
        value_vars=value_columns,
        var_name="cell_type_pair",
        value_name="mean",
    )
    pvalues_long = pvalues[["interacting_pair", *value_columns]].melt(
        id_vars=["interacting_pair"],
        value_vars=value_columns,
        var_name="cell_type_pair",
        value_name="cpdb_pvalue",
    )
    merged = means_long.merge(pvalues_long, on=["interacting_pair", "cell_type_pair"], how="left")
    if scores is not None:
        scores_long = scores[["interacting_pair", *value_columns]].melt(
            id_vars=["interacting_pair"],
            value_vars=value_columns,
            var_name="cell_type_pair",
            value_name="interaction_score",
        )
        merged = merged.merge(scores_long, on=["interacting_pair", "cell_type_pair"], how="left")
    else:
        merged["interaction_score"] = np.nan

    merged["mean"] = pd.to_numeric(merged["mean"], errors="coerce").fillna(0.0)
    merged["cpdb_pvalue"] = pd.to_numeric(merged["cpdb_pvalue"], errors="coerce").fillna(1.0)
    merged["interaction_score"] = pd.to_numeric(merged["interaction_score"], errors="coerce").fillna(0.0)
    merged = merged[merged["mean"] > 0.0].copy()
    if merged.empty:
        return pd.DataFrame(
            columns=[
                "ligand",
                "receptor",
                "sender_cell_type",
                "receiver_cell_type",
                "mean",
                "cpdb_pvalue",
                *(["pvalue"] if expose_generic_pvalue else []),
                "interaction_score",
                "score",
                "interaction_name",
                "pathway",
                "signaling_type",
                "method_output_level",
            ]
        )

    pairs = merged["cell_type_pair"].astype(str).str.split(separator, n=1, expand=True)
    merged["sender_cell_type"] = pairs[0]
    merged["receiver_cell_type"] = pairs[1] if pairs.shape[1] > 1 else ""
    merged["ligand"] = merged.apply(lambda row: _cellphonedb_partner_gene(row, gene_col="gene_a", pair_index=0), axis=1)
    merged["receptor"] = merged.apply(lambda row: _cellphonedb_partner_gene(row, gene_col="gene_b", pair_index=1), axis=1)
    merged["significant"] = merged["cpdb_pvalue"] <= float(pvalue_threshold)
    merged["score"] = (
        merged["interaction_score"].clip(lower=0.0)
        + merged["mean"].clip(lower=0.0) * (1.0 - merged["cpdb_pvalue"].clip(lower=0.0, upper=1.0))
    )
    result_columns = {
        "ligand": merged["ligand"].astype(str),
        "receptor": merged["receptor"].astype(str),
        "sender_cell_type": merged["sender_cell_type"].astype(str),
        "receiver_cell_type": merged["receiver_cell_type"].astype(str),
        "mean": merged["mean"].astype(float),
        "cpdb_pvalue": merged["cpdb_pvalue"].astype(float),
        "interaction_score": merged["interaction_score"].astype(float),
        "score": merged["score"].astype(float),
        "significant": merged["significant"].astype(bool),
        "interaction_name": merged["interacting_pair"].astype(str),
        "pathway": merged["classification"].astype(str),
        "signaling_type": merged["directionality"].astype(str),
        "method_output_level": "cellphonedb_statistical_analysis",
    }
    if expose_generic_pvalue:
        result_columns["pvalue"] = merged["cpdb_pvalue"].astype(float)
    result = pd.DataFrame(result_columns)
    result = result.sort_values(["significant", "score", "mean"], ascending=[False, False, False])
    if int(max_interactions) > 0:
        result = result.head(max_interactions)
    return result.reset_index(drop=True)


def _empty_cellphonedb_result(*, expose_generic_pvalue: bool = False) -> pd.DataFrame:
    columns = [
        "ligand",
        "receptor",
        "sender_cell_type",
        "receiver_cell_type",
        "mean",
        "cpdb_pvalue",
        *(["pvalue"] if expose_generic_pvalue else []),
        "interaction_score",
        "score",
        "significant",
        "interaction_name",
        "pathway",
        "signaling_type",
        "method_output_level",
    ]
    return pd.DataFrame(columns=columns)


def _cellchat_result_rows(
    *,
    raw_csv: Path,
    max_interactions: int,
    pvalue_threshold: float,
) -> pd.DataFrame:
    raw = pd.read_csv(raw_csv)
    columns = [
        "ligand",
        "receptor",
        "sender_cell_type",
        "receiver_cell_type",
        "score",
        "cellchat_pvalue",
        "significant",
        "interaction_name",
        "pathway",
        "signaling_type",
        "method_output_level",
    ]
    if raw.empty:
        return pd.DataFrame(columns=columns)

    result = pd.DataFrame()
    result["ligand"] = raw.get("ligand", pd.Series(dtype=str)).astype(str)
    result["receptor"] = raw.get("receptor", pd.Series(dtype=str)).astype(str)
    result["sender_cell_type"] = raw.get("source", pd.Series(dtype=str)).astype(str)
    result["receiver_cell_type"] = raw.get("target", pd.Series(dtype=str)).astype(str)
    result["score"] = pd.to_numeric(raw.get("prob", 0.0), errors="coerce").fillna(0.0)
    result["cellchat_pvalue"] = pd.to_numeric(raw.get("pval", np.nan), errors="coerce")
    result["significant"] = result["cellchat_pvalue"].le(float(pvalue_threshold)).fillna(False)
    result["interaction_name"] = raw.get("interaction_name", pd.Series(dtype=str)).astype(str)
    result["pathway"] = raw.get("pathway_name", pd.Series(dtype=str)).astype(str)
    result["signaling_type"] = raw.get("annotation", pd.Series(dtype=str)).astype(str)
    result["method_output_level"] = "cellchat_spatial_probability"
    result = result[
        (result["ligand"].str.len() > 0)
        & (result["receptor"].str.len() > 0)
        & (result["pathway"].str.len() > 0)
    ].copy()
    if result.empty:
        return pd.DataFrame(columns=columns)
    return (
        result.sort_values(["significant", "cellchat_pvalue", "score"], ascending=[False, True, False])
        .head(max_interactions)
        .reset_index(drop=True)
    )


def _spacci_result_rows(
    raw: pd.DataFrame,
    *,
    max_interactions: int,
    pvalue_threshold: float,
    pathway_evidence: pd.DataFrame | None = None,
    expose_generic_pvalue: bool = True,
) -> pd.DataFrame:
    """Normalize SpaCCI global pvalue_df rows to the common native LR schema."""
    required = {
        "Cell_type_Ligand",
        "Cell_type_Receptor",
        "interaction_name",
        "pathway_name",
        "strength",
        "PValue",
        "adjusted.PValue",
    }
    missing = sorted(required - set(raw.columns))
    if missing:
        raise ValueError(f"SpaCCI pvalue_df missing required columns: {missing}")
    interaction_names = raw["interaction_name"].astype(str)
    if "ligand" in raw.columns:
        ligands = raw["ligand"].astype(str)
    elif "Ligand_symbol" in raw.columns:
        ligands = raw["Ligand_symbol"].astype(str)
    else:
        ligands = interaction_names.map(lambda value: _split_spacci_interaction_name(value)[0])
    if "receptor" in raw.columns:
        receptors = raw["receptor"].astype(str)
    elif "Receptor_symbol" in raw.columns:
        receptors = raw["Receptor_symbol"].astype(str)
    else:
        receptors = interaction_names.map(lambda value: _split_spacci_interaction_name(value)[1])
    result = pd.DataFrame(
        {
            "ligand": ligands,
            "receptor": receptors,
            "sender_cell_type": raw["Cell_type_Ligand"].astype(str),
            "receiver_cell_type": raw["Cell_type_Receptor"].astype(str),
            "interaction_name": interaction_names,
            "pathway": raw["pathway_name"].astype(str),
            "score": pd.to_numeric(raw["strength"], errors="coerce").fillna(0.0),
            "spacci_pvalue": pd.to_numeric(raw["PValue"], errors="coerce").fillna(1.0),
            "spacci_adjusted_pvalue": pd.to_numeric(raw["adjusted.PValue"], errors="coerce").fillna(1.0),
            "spacci_partner_a": raw.get("partner_a", pd.Series([""] * len(raw))).astype(str),
            "spacci_partner_b": raw.get("partner_b", pd.Series([""] * len(raw))).astype(str),
            "method_output_level": "spacci_global_pvalue",
        }
    )
    # CellChat databases name receptor complexes (TGFbR1_R2); the gene symbols sit in *.symbol.
    for side in ("ligand", "receptor"):
        if f"{side}.symbol" in raw.columns:
            result[f"{side}_symbol"] = raw[f"{side}.symbol"].astype(str).to_numpy()
    # Honesty floor: SpaCCI's aggregated GLOBAL p underflows to a literal 0.0 for the strongest
    # interactions — an impossible exact probability. Floor exact zeros to a documented resolution
    # so we report "p <= floor" (still significant) rather than a fabricated 0.0. Only exact zeros
    # are touched; legitimate small p-values are preserved; significance/F1 are unaffected.
    import os as _os
    _p_floor = float(_os.environ.get("SPATIAL_EXPLORER_CCI_PVALUE_FLOOR", "1e-4"))
    for _pcol in ("spacci_pvalue", "spacci_adjusted_pvalue"):
        result.loc[result[_pcol] <= 0.0, _pcol] = _p_floor
    # Benchmarking-CCI's SpaCCI tutorial keeps adjusted.PValue as the p-value it thresholds.
    result["significant"] = result["spacci_adjusted_pvalue"].le(float(pvalue_threshold)).fillna(False)
    if expose_generic_pvalue:
        result["pvalue"] = result["spacci_pvalue"]
    result = result[
        (result["ligand"].str.len() > 0)
        & (result["receptor"].str.len() > 0)
        & (result["pathway"].str.len() > 0)
    ].copy()
    result = result.sort_values(["significant", "spacci_pvalue", "score"], ascending=[False, True, False])
    if int(max_interactions) > 0:
        result = result.head(int(max_interactions))
    return result.reset_index(drop=True)


def _spatalk_result_rows(
    raw: pd.DataFrame,
    *,
    max_interactions: int,
    pvalue_threshold: float,
    pathway_evidence: pd.DataFrame | None = None,
    expose_generic_pvalue: bool = True,
) -> pd.DataFrame:
    """Normalize SpaTalk object@lrpair rows to the common native LR schema."""
    columns = [
        "ligand",
        "receptor",
        "sender_cell_type",
        "receiver_cell_type",
        "interaction_name",
        "pathway",
        "spatalk_pathway_pvalue",
        "pathway_gene_count",
        "pathway_genes",
        "score",
        "spatalk_lr_co_exp_num",
        "spatalk_lr_co_ratio",
        "spatalk_lr_co_ratio_pvalue",
        *(["pvalue"] if expose_generic_pvalue else []),
        "significant",
        "native_pathway_source",
        "method_output_level",
    ]
    if raw.empty:
        return pd.DataFrame(columns=columns)
    required = {
        "ligand",
        "receptor",
        "celltype_sender",
        "celltype_receiver",
        "lr_co_exp_num",
        "lr_co_ratio",
        "lr_co_ratio_pvalue",
        "score",
    }
    missing = sorted(required - set(raw.columns))
    if missing:
        raise ValueError(f"SpaTalk lrpair output missing required columns: {missing}")
    pvalues = pd.to_numeric(raw["lr_co_ratio_pvalue"], errors="coerce").fillna(1.0)
    result_columns = {
        "ligand": raw["ligand"].astype(str),
        "receptor": raw["receptor"].astype(str),
        "sender_cell_type": raw["celltype_sender"].astype(str),
        "receiver_cell_type": raw["celltype_receiver"].astype(str),
        "interaction_name": raw["ligand"].astype(str) + "_" + raw["receptor"].astype(str),
        "pathway": raw.get("pathway", pd.Series(["SpaTalk"] * len(raw))).astype(str),
        "spatalk_pathway_pvalue": np.nan,
        "pathway_gene_count": np.nan,
        "pathway_genes": "",
        "score": pd.to_numeric(raw["score"], errors="coerce").fillna(0.0),
        "spatalk_lr_co_exp_num": pd.to_numeric(raw["lr_co_exp_num"], errors="coerce").fillna(0.0),
        "spatalk_lr_co_ratio": pd.to_numeric(raw["lr_co_ratio"], errors="coerce").fillna(0.0),
        "spatalk_lr_co_ratio_pvalue": pvalues,
        "significant": pvalues.le(float(pvalue_threshold)).fillna(False),
        "native_pathway_source": "",
        "method_output_level": "spatalk_lrpair",
    }
    if expose_generic_pvalue:
        result_columns["pvalue"] = pvalues
    base = pd.DataFrame(result_columns)
    result = base
    if pathway_evidence is not None and not pathway_evidence.empty:
        evidence = pathway_evidence.copy()
        evidence = evidence.rename(
            columns={
                "celltype_sender": "sender_cell_type",
                "celltype_receiver": "receiver_cell_type",
                "receptor_pathways": "pathway",
                "pvalue": "spatalk_pathway_pvalue",
                "gene_count": "pathway_gene_count",
                "gene": "pathway_genes",
            }
        )
        required_evidence = {"ligand", "receptor", "sender_cell_type", "receiver_cell_type", "pathway"}
        missing_evidence = sorted(required_evidence - set(evidence.columns))
        if missing_evidence:
            raise ValueError(f"SpaTalk pathway evidence output missing required columns: {missing_evidence}")
        if "spatalk_pathway_pvalue" not in evidence.columns:
            evidence["spatalk_pathway_pvalue"] = np.nan
        if "pathway_gene_count" not in evidence.columns:
            evidence["pathway_gene_count"] = np.nan
        if "pathway_genes" not in evidence.columns:
            evidence["pathway_genes"] = ""
        keys = ["ligand", "receptor", "sender_cell_type", "receiver_cell_type"]
        for column in [*keys, "pathway", "pathway_genes"]:
            evidence[column] = evidence[column].astype(str)
        evidence["spatalk_pathway_pvalue"] = pd.to_numeric(
            evidence["spatalk_pathway_pvalue"], errors="coerce"
        )
        evidence["pathway_gene_count"] = pd.to_numeric(evidence["pathway_gene_count"], errors="coerce")
        evidence = evidence[
            evidence["pathway"].str.len().gt(0)
            & ~evidence["pathway"].str.lower().isin({"nan", "none", "na"})
        ].copy()
        if not evidence.empty:
            evidence = evidence[
                [
                    *keys,
                    "pathway",
                    "spatalk_pathway_pvalue",
                    "pathway_gene_count",
                    "pathway_genes",
                ]
            ].drop_duplicates()
            evidence["native_pathway_source"] = "spatalk_get_lr_path"
            base_core = base.drop(
                columns=[
                    "pathway",
                    "spatalk_pathway_pvalue",
                    "pathway_gene_count",
                    "pathway_genes",
                    "native_pathway_source",
                ]
            )
            result = base_core.merge(evidence, on=keys, how="left")
            result["pathway"] = result["pathway"].fillna("SpaTalk")
            result["pathway_genes"] = result["pathway_genes"].fillna("")
            result["native_pathway_source"] = result["native_pathway_source"].fillna("")
    result = result[
        (result["ligand"].str.len() > 0)
        & (result["receptor"].str.len() > 0)
        & (result["sender_cell_type"].str.len() > 0)
        & (result["receiver_cell_type"].str.len() > 0)
    ].copy()
    if result.empty:
        return pd.DataFrame(columns=columns)
    result["_has_native_pathway"] = result["native_pathway_source"].eq("spatalk_get_lr_path")
    result["_pathway_pvalue_sort"] = pd.to_numeric(
        result["spatalk_pathway_pvalue"], errors="coerce"
    ).fillna(float("inf"))
    result = result.sort_values(
        ["significant", "_has_native_pathway", "_pathway_pvalue_sort", "spatalk_lr_co_ratio_pvalue", "score"],
        ascending=[False, False, True, True, False],
    ).drop(columns=["_has_native_pathway", "_pathway_pvalue_sort"])
    if int(max_interactions) > 0:
        result = result.head(int(max_interactions))
    return result.reset_index(drop=True)[columns]


def load_spacci_evaluated_rows(spacci_dir: Path) -> pd.DataFrame:
    """Every LR row SpaCCI tested on the dataset, normalized, with the adapter's significance call.

    ``spacci_global_result.v1.csv`` keeps only the top ``max_interactions`` rows and pads them with
    non-significant rows when fewer are significant; pathway scoring needs the whole tested set.
    """
    spacci_dir = Path(spacci_dir)
    meta = json.loads((spacci_dir / "cci_result.v1.json").read_text(encoding="utf-8"))
    raw = pd.read_csv(spacci_dir / "spacci_raw_pvalue_df.csv")
    if raw.empty:
        return pd.DataFrame(columns=["ligand", "receptor", "significant"])
    return _spacci_result_rows(
        raw,
        max_interactions=0,
        pvalue_threshold=float(meta["pvalue_threshold"]),
        expose_generic_pvalue=bool(meta.get("generic_pvalue_exposed", True)),
    )


def load_spacci_candidate_rows(spacci_dir: Path) -> pd.DataFrame | None:
    """The pairs SpaCCI evaluated on the dataset -- its database restricted to the table's genes.

    Written by the adapter as ``spacci_lr_candidates.csv`` (``LR_database(..., percentage = 0)``).
    Returns ligand / receptor (and *_symbol where the database has them) rows, or None when the
    run predates the file. See docs/tier2/prereg/cci_evaluated_set_20260923.md.
    """
    path = Path(spacci_dir) / "spacci_lr_candidates.csv"
    if not path.exists():
        return None
    info = pd.read_csv(path)
    if info.empty:
        return pd.DataFrame(columns=["ligand", "receptor"])
    names = info["interaction_name"].astype(str) if "interaction_name" in info.columns else None
    rows = pd.DataFrame(index=info.index)
    for position, side in enumerate(("ligand", "receptor")):
        if side in info.columns:
            rows[side] = info[side].astype(str)
        elif names is not None:
            rows[side] = names.map(lambda value, i=position: _split_spacci_interaction_name(value)[i])
        if f"{side}.symbol" in info.columns:
            rows[f"{side}_symbol"] = info[f"{side}.symbol"].astype(str)
    return rows.reset_index(drop=True)


def _split_spacci_interaction_name(value: str) -> tuple[str, str]:
    text = str(value).strip()
    for separator in ("-", "_"):
        if separator in text:
            left, right = text.split(separator, 1)
            return left.strip(), right.strip()
    return text, ""


def run_lr_coexpression_cci_adapter(
    *,
    expression_csv: Path = DEFAULT_CCI_CSV,
    out_dir: Path,
    max_interactions: int = 50,
) -> Path:
    """Run a transparent LR coexpression CCI contract and write result v1."""
    import commot  # noqa: F401

    out_dir.mkdir(parents=True, exist_ok=True)
    expr = pd.read_csv(expression_csv)
    metadata_cols = {
        "Unnamed: 0",
        "x",
        "y",
        "cell",
        "cell_type",
        "B.cell",
        "NK.cell",
        "DCs.cell",
        "T.cell",
        "Endothelial.cell",
        "Epithelial.cell",
        "Fibroblast.cell",
        "Myeloid.cell",
        "mast.cell",
        "plasma.cell",
    }
    feature_cols = [col for col in expr.columns if col not in metadata_cols]
    matrix = expr[feature_cols].apply(pd.to_numeric, errors="coerce").fillna(0).T
    genes = pd.Index(matrix.index.astype(str))

    candidate_pairs = [
        ("COL1A1", "COL1A2"),
        ("TGFB1", "TGFBR1"),
        ("TGFB1", "TGFBR2"),
        ("VEGFA", "KDR"),
        ("EGFR", "EGF"),
        ("CXCL12", "CXCR4"),
        ("MIF", "CD74"),
        ("APP", "CD74"),
    ]
    gene_set = set(genes)
    rows: list[dict[str, Any]] = []
    for ligand, receptor in candidate_pairs:
        if ligand not in gene_set or receptor not in gene_set:
            continue
        lig = matrix.loc[ligand]
        rec = matrix.loc[receptor]
        rows.append(
            {
                "ligand": ligand,
                "receptor": receptor,
                "mean_ligand": float(lig.mean()),
                "mean_receptor": float(rec.mean()),
                "coexpression_score": float(math.sqrt(max(lig.mean(), 0) * max(rec.mean(), 0))),
                "n_observations": int(len(lig)),
            }
        )
    if not rows:
        means = matrix.mean(axis=1).sort_values(ascending=False).head(max(2, max_interactions * 2))
        names = list(means.index)
        for ligand, receptor in zip(names[::2], names[1::2]):
            rows.append(
                {
                    "ligand": str(ligand),
                    "receptor": str(receptor),
                    "mean_ligand": float(means.loc[ligand]),
                    "mean_receptor": float(means.loc[receptor]),
                    "coexpression_score": float(math.sqrt(max(means.loc[ligand], 0) * max(means.loc[receptor], 0))),
                    "n_observations": int(matrix.shape[1]),
                }
            )
    result = (
        pd.DataFrame(rows)
        .sort_values("coexpression_score", ascending=False)
        .head(max_interactions)
        .reset_index(drop=True)
    )
    csv_path = out_dir / "cci_result.v1.csv"
    json_path = out_dir / "cci_result.v1.json"
    result.to_csv(csv_path, index=False)
    payload = {
        "schema_version": CCI_RESULT_SCHEMA_VERSION,
        "tool": "commot_import_plus_lr_coexpression_smoke",
        "dataset": expression_csv.as_posix(),
        "n_genes": int(len(genes)),
        "n_candidate_interactions": int(len(result)),
        "top_interactions": result.head(20).to_dict(orient="records"),
        "output_csv": csv_path.as_posix(),
        "warnings": [
            "COMMOT import verified; this adapter uses LR coexpression scoring, not full COMMOT optimal transport"
        ],
    }
    return _write_json(json_path, payload)


def run_spacci_cci_adapter(
    *,
    expression_csv: Path = DEFAULT_CCI_CSV,
    out_dir: Path,
    max_cells: int = 160,
    max_interactions: int = 50,
    species: str = "Human",
    database: str = "CellChat",
    percentage: float = 10.0,
    pvalue: float = 0.05,
    expose_generic_pvalue: bool = True,
    timeout_seconds: int = 900,
) -> Path:
    """Run a bounded SpaCCI global analysis and write common LR rows."""
    out_dir.mkdir(parents=True, exist_ok=True)
    expr = pd.read_csv(expression_csv, nrows=max_cells if max_cells > 0 else None)
    if expr.empty:
        raise ValueError(f"SpaCCI adapter found no rows in {expression_csv}")
    feature_cols = _gene_feature_columns(expr)
    if not feature_cols:
        raise ValueError(f"no gene feature columns found in {expression_csv}")
    original_spot_ids = expr["cell"].astype(str) if "cell" in expr.columns else pd.Series(expr.index.astype(str))
    spot_ids = pd.Series([f"S{i + 1}" for i in range(len(expr))])
    gene_spot_df = expr[feature_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0).T
    gene_spot_df.columns = spot_ids.to_list()
    gene_spot_df.insert(0, "gene", gene_spot_df.index.astype(str))
    gene_spot_csv = out_dir / "spacci_gene_spot_expression.csv"
    gene_spot_df.to_csv(gene_spot_csv, index=False)

    composition_cols = [
        column
        for column in DLPFC_COMPOSITION_METADATA_COLUMNS
        if column in expr.columns and pd.to_numeric(expr[column], errors="coerce").fillna(0.0).sum() > 0
    ]
    if composition_cols:
        cell_prop = expr[composition_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)
        cell_prop_source = "composition_columns"
    elif "cell_type" in expr.columns:
        cell_prop = pd.get_dummies(expr["cell_type"].astype(str), dtype=float)
        cell_prop_source = "cell_type_one_hot"
    else:
        raise ValueError("SpaCCI adapter requires DLPFC composition columns or a cell_type column")
    cell_prop.insert(0, "Spot_ID", spot_ids.to_list())
    cell_prop_csv = out_dir / "spacci_cell_type_proportions.csv"
    cell_prop.to_csv(cell_prop_csv, index=False)

    spatial = pd.DataFrame(
        {
            "Spot_ID": spot_ids.to_list(),
            "imagerow": pd.to_numeric(expr["y"], errors="coerce").fillna(0.0).to_numpy()
            if "y" in expr.columns
            else np.zeros(len(expr), dtype=float),
            "imagecol": pd.to_numeric(expr["x"], errors="coerce").fillna(0.0).to_numpy()
            if "x" in expr.columns
            else np.arange(len(expr), dtype=float),
        }
    )
    spatial_csv = out_dir / "spacci_spatial_coordinates.csv"
    spatial.to_csv(spatial_csv, index=False)

    raw_csv = out_dir / "spacci_raw_pvalue_df.csv"
    script_path = out_dir / "run_spacci_adapter.R"
    stdout_path = out_dir / "spacci_stdout.log"
    stderr_path = out_dir / "spacci_stderr.log"
    script_path.write_text(
        r'''
suppressPackageStartupMessages({
  library(SpaCCI)
  library(nnls)
  library(FNN)
  library(Matrix)
})
args <- commandArgs(trailingOnly = TRUE)
gene_csv <- args[[1]]
cell_prop_csv <- args[[2]]
spatial_csv <- args[[3]]
raw_csv <- args[[4]]
species <- args[[5]]
database <- args[[6]]
percentage <- as.numeric(args[[7]])

gene_spot_df <- read.csv(gene_csv, check.names = FALSE)
rownames(gene_spot_df) <- gene_spot_df$gene
gene_spot_df <- gene_spot_df[, setdiff(colnames(gene_spot_df), "gene"), drop = FALSE]
for (j in seq_len(ncol(gene_spot_df))) {
  gene_spot_df[, j] <- as.numeric(gene_spot_df[, j])
}
# Benchmarking-CCI's SpaCCI tutorial scales each spot to 10,000 before running SpaCCI:
#   gene_spot_df <- t(t(gene_spot_df)/library.size) * 10000
library.size <- colSums(gene_spot_df)
gene_spot_df <- as.data.frame(t(t(gene_spot_df) / library.size) * 10000)
gene_spot_df[is.na(gene_spot_df)] <- 0
cell_prop_df <- read.csv(cell_prop_csv, check.names = FALSE)
rownames(cell_prop_df) <- cell_prop_df$Spot_ID
cell_prop_df <- cell_prop_df[, setdiff(colnames(cell_prop_df), "Spot_ID"), drop = FALSE]
for (j in seq_len(ncol(cell_prop_df))) {
  cell_prop_df[, j] <- as.numeric(cell_prop_df[, j])
}
spatial_coords_df <- read.csv(spatial_csv, check.names = FALSE)
rownames(spatial_coords_df) <- spatial_coords_df$Spot_ID
common_spots <- Reduce(intersect, list(colnames(gene_spot_df), rownames(cell_prop_df), rownames(spatial_coords_df)))
if (length(common_spots) < 2) {
  stop("SpaCCI adapter requires at least two matched spots")
}
gene_spot_df <- gene_spot_df[, common_spots, drop = FALSE]
cell_prop_df <- cell_prop_df[common_spots, , drop = FALSE]
spatial_coords_df <- spatial_coords_df[common_spots, c("Spot_ID", "imagerow", "imagecol"), drop = FALSE]
LRDB <- LR_database(
  species = species,
  database_name = database,
  gene_spot_expression_dataframe = gene_spot_df,
  percentage = percentage
)
# Every database pair whose genes are in this table, before the expression filter: the set the
# method evaluates here, which Benchmarking-CCI's enrichment uses as the background.
LRDB_all <- tryCatch(
  LR_database(species = species, database_name = database,
              gene_spot_expression_dataframe = gene_spot_df, percentage = 0),
  error = function(e) NULL
)
if (!is.null(LRDB_all)) {
  write.csv(LRDB_all$possible_LR_pairs_info,
            file.path(dirname(raw_csv), "spacci_lr_candidates.csv"), row.names = FALSE)
}
if (nrow(LRDB$possible_LR_pairs_info) == 0) {
  write.csv(data.frame(), raw_csv, row.names = FALSE)
  cat("spacci_rows=0 possible_lr_pairs=0\n")
  quit(save = "no", status = 0)
}
result <- run_SpaCCI(
  gene_spot_expression_dataframe = gene_spot_df,
  spot_cell_proportion_dataframe = cell_prop_df,
  spatial_coordinates_dataframe = spatial_coords_df,
  LR_database_list = LRDB,
  analysis_scale = "global"
)
write.csv(result$pvalue_df, raw_csv, row.names = FALSE)
cat("spacci_rows=", nrow(result$pvalue_df), " possible_lr_pairs=", nrow(LRDB$possible_LR_pairs_info), "\n", sep = "")
'''.lstrip(),
        encoding="utf-8",
    )
    try:
        proc = subprocess.run(
            [
                "Rscript",
                script_path.as_posix(),
                gene_spot_csv.as_posix(),
                cell_prop_csv.as_posix(),
                spatial_csv.as_posix(),
                raw_csv.as_posix(),
                species,
                database,
                str(float(percentage)),
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        stdout_path.write_text(str(exc.output or exc.stdout or ""), encoding="utf-8")
        stderr_path.write_text(str(exc.stderr or ""), encoding="utf-8")
        raise
    stdout_path.write_text(proc.stdout or "", encoding="utf-8")
    stderr_path.write_text(proc.stderr or "", encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(
            f"SpaCCI adapter failed with exit code {proc.returncode}; see {stdout_path} and {stderr_path}"
        )
    if not raw_csv.exists():
        raise FileNotFoundError(f"SpaCCI raw output was not written: {raw_csv}")

    raw = pd.read_csv(raw_csv)
    if raw.empty:
        result = pd.DataFrame(
            columns=[
                "ligand",
                "receptor",
                "sender_cell_type",
                "receiver_cell_type",
                "interaction_name",
                "pathway",
                "score",
                "spacci_pvalue",
                "spacci_adjusted_pvalue",
                "method_output_level",
                "significant",
            ]
            + (["pvalue"] if expose_generic_pvalue else [])
        )
    else:
        result = _spacci_result_rows(
            raw,
            max_interactions=max_interactions,
            pvalue_threshold=pvalue,
            expose_generic_pvalue=expose_generic_pvalue,
        )
    csv_path = out_dir / "spacci_global_result.v1.csv"
    json_path = out_dir / "cci_result.v1.json"
    result.to_csv(csv_path, index=False)
    payload = {
        "schema_version": CCI_RESULT_SCHEMA_VERSION,
        "tool": "spacci_global_pvalue",
        "dataset": expression_csv.as_posix(),
        "species": species,
        "database": database,
        "percentage": float(percentage),
        "timeout_seconds": int(timeout_seconds),
        "n_cells": int(len(expr)),
        "n_genes": int(len(feature_cols)),
        "n_cell_types": int(len(cell_prop.columns) - 1),
        "cell_type_proportion_source": cell_prop_source,
        "generic_pvalue_exposed": bool(expose_generic_pvalue),
        "pvalue_threshold": float(pvalue),
        "n_candidate_interactions": int(len(result)),
        "n_significant_rows": int(result["significant"].sum()) if "significant" in result.columns else 0,
        "pathways": sorted(result["pathway"].astype(str).unique().tolist()) if "pathway" in result.columns else [],
        "top_interactions": result.head(20).to_dict(orient="records"),
        "output_csv": csv_path.as_posix(),
        "raw_outputs": {
            "r_script": script_path.as_posix(),
            "gene_spot_expression_csv": gene_spot_csv.as_posix(),
            "cell_type_proportion_csv": cell_prop_csv.as_posix(),
            "spatial_coordinates_csv": spatial_csv.as_posix(),
            "raw_pvalue_csv": raw_csv.as_posix(),
            "stdout": stdout_path.as_posix(),
            "stderr": stderr_path.as_posix(),
        },
        "warnings": [
            "bounded SpaCCI global pvalue bridge trial",
            "SpaCCI p-values are exposed as generic pvalue only for scorer plumbing; paper-aligned claim gate still requires full unbounded scale and method config provenance",
        ],
    }
    return _write_json(json_path, payload)


def run_spatalk_cci_adapter(
    *,
    expression_csv: Path = DEFAULT_CCI_CSV,
    out_dir: Path,
    max_cells: int = 160,
    max_cell_types: int = 0,
    max_genes: int = 0,
    max_interactions: int = 50,
    species: str = "auto",
    n_neighbor: int = 10,
    min_pairs: int = 5,
    min_pairs_ratio: float = 0.0,
    per_num: int = 1000,
    pvalue: float = 0.05,
    co_exp_ratio: float = 0.1,
    if_do_parallel: bool = False,
    use_n_cores: int = 1,
    max_hop: int | None = None,
    pairwise: bool = False,
    expose_generic_pvalue: bool = True,
    timeout_seconds: int = 1800,
) -> Path:
    """Run SpaTalk CCI and write common LR rows.

    The adapter uses SpaTalk's documented direct single-cell ST route by passing
    observed ``cell_type`` labels to ``createSpaTalk(..., if_st_is_sc=TRUE)``.
    It does not perform SpaTalk's deconvolution step.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    expr = pd.read_csv(expression_csv, nrows=max_cells if max_cells > 0 else None)
    if expr.empty:
        raise ValueError(f"SpaTalk adapter found no rows in {expression_csv}")
    feature_cols = _gene_feature_columns(expr)
    if not feature_cols:
        raise ValueError(f"no gene feature columns found in {expression_csv}")
    original_spot_ids = expr["cell"].astype(str) if "cell" in expr.columns else pd.Series(expr.index.astype(str))
    if "cell_type" in expr.columns:
        cell_type = expr["cell_type"].astype(str)
        cell_type_source = "cell_type_column"
    else:
        composition_cols = [
            column
            for column in DLPFC_COMPOSITION_METADATA_COLUMNS
            if column in expr.columns and pd.to_numeric(expr[column], errors="coerce").fillna(0.0).sum() > 0
        ]
        if not composition_cols:
            raise ValueError("SpaTalk adapter requires a cell_type column or DLPFC composition columns")
        cell_prop = expr[composition_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)
        cell_type = cell_prop.idxmax(axis=1).astype(str)
        cell_type_source = "composition_argmax"
    keep_cells = cell_type.astype(str).str.len() > 0
    keep_cells &= ~cell_type.astype(str).str.lower().isin({"nan", "none", "unknown", "unsure"})
    expr = expr.loc[keep_cells].reset_index(drop=True)
    cell_type = cell_type.loc[keep_cells].reset_index(drop=True)
    original_spot_ids = original_spot_ids.loc[keep_cells].reset_index(drop=True)
    spot_ids = pd.Series([f"C{i + 1}" for i in range(len(expr))])
    if expr.empty:
        raise ValueError(f"SpaTalk adapter found no rows with usable cell_type in {expression_csv}")
    cell_type_counts_before_filter = {
        str(row["cell_type"]): int(row["count"])
        for _, row in (
            cell_type.astype(str)
            .value_counts()
            .rename_axis("cell_type")
            .reset_index(name="count")
            .sort_values(["count", "cell_type"], ascending=[False, True])
        ).iterrows()
    }
    dropped_cell_types: list[str] = []
    if int(max_cell_types) > 0 and len(cell_type_counts_before_filter) > int(max_cell_types):
        selected_cell_type_order = list(cell_type_counts_before_filter.keys())[: int(max_cell_types)]
        selected_cell_type_set = set(selected_cell_type_order)
        dropped_cell_types = sorted(set(cell_type_counts_before_filter) - selected_cell_type_set)
        keep_selected_cell_types = cell_type.astype(str).isin(selected_cell_type_set)
        expr = expr.loc[keep_selected_cell_types].reset_index(drop=True)
        cell_type = cell_type.loc[keep_selected_cell_types].reset_index(drop=True)
        original_spot_ids = original_spot_ids.loc[keep_selected_cell_types].reset_index(drop=True)
        spot_ids = pd.Series([f"C{i + 1}" for i in range(len(expr))])
        if expr.empty:
            raise ValueError(
                f"SpaTalk max_cell_types={max_cell_types} removed all rows in {expression_csv}"
            )
    selected_cell_type_counts = {
        str(row["cell_type"]): int(row["count"])
        for _, row in (
            cell_type.astype(str)
            .value_counts()
            .rename_axis("cell_type")
            .reset_index(name="count")
            .sort_values(["count", "cell_type"], ascending=[False, True])
        ).iterrows()
    }

    matrix = expr[feature_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    nonzero_sum = matrix.sum(axis=0)
    selected_genes = [str(column) for column in feature_cols if float(nonzero_sum.loc[column]) > 0.0]
    if not selected_genes:
        raise ValueError(f"SpaTalk adapter found no expressed gene columns in {expression_csv}")
    if int(max_genes) > 0 and len(selected_genes) > int(max_genes):
        stats = pd.DataFrame(
            {
                "nonzero_count": matrix[selected_genes].gt(0.0).sum(axis=0),
                "mean": matrix[selected_genes].mean(axis=0),
                "variance": matrix[selected_genes].var(axis=0),
            }
        )
        selected_genes = (
            stats.sort_values(["nonzero_count", "mean", "variance"], ascending=[False, False, False])
            .head(int(max_genes))
            .index.astype(str)
            .tolist()
        )
    if not selected_genes:
        raise ValueError(f"SpaTalk gene selection found no expressed features in {expression_csv}")

    gene_cell_df = matrix[selected_genes].T
    gene_cell_df.columns = spot_ids.to_list()
    gene_cell_df.insert(0, "gene", gene_cell_df.index.astype(str))
    gene_cell_csv = out_dir / "spatalk_gene_cell_expression.csv"
    gene_cell_df.to_csv(gene_cell_csv, index=False)

    meta = pd.DataFrame(
        {
            "cell": spot_ids.to_list(),
            "original_cell": original_spot_ids.to_list(),
            "x": pd.to_numeric(expr["x"], errors="coerce").fillna(0.0).to_numpy()
            if "x" in expr.columns
            else np.arange(len(expr), dtype=float),
            "y": pd.to_numeric(expr["y"], errors="coerce").fillna(0.0).to_numpy()
            if "y" in expr.columns
            else np.zeros(len(expr), dtype=float),
            "cell_type": cell_type.astype(str).to_numpy(),
        }
    )
    meta_csv = out_dir / "spatalk_cell_metadata.csv"
    meta.to_csv(meta_csv, index=False)

    raw_csv = out_dir / "spatalk_raw_lrpair.csv"
    pathway_evidence_csv = out_dir / "spatalk_raw_pathway_evidence.csv"
    summary_csv = out_dir / "spatalk_summary.csv"
    script_path = out_dir / "run_spatalk_adapter.R"
    stdout_path = out_dir / "spatalk_stdout.log"
    stderr_path = out_dir / "spatalk_stderr.log"
    script_path.write_text(
        r'''
suppressPackageStartupMessages({
  library(SpaTalk)
  library(Matrix)
})
options(stringsAsFactors = FALSE)
args <- commandArgs(trailingOnly = TRUE)
gene_cell_csv <- args[[1]]
meta_csv <- args[[2]]
raw_csv <- args[[3]]
summary_csv <- args[[4]]
pathway_evidence_csv <- args[[5]]
requested_species <- args[[6]]
n_neighbor <- as.integer(args[[7]])
min_pairs <- as.integer(args[[8]])
min_pairs_ratio <- as.numeric(args[[9]])
per_num <- as.integer(args[[10]])
pvalue <- as.numeric(args[[11]])
co_exp_ratio <- as.numeric(args[[12]])
if_do_parallel <- tolower(args[[13]]) %in% c("1", "true", "yes", "on")
use_n_cores_value <- suppressWarnings(as.integer(args[[14]]))
use_n_cores <- if (is.na(use_n_cores_value) || use_n_cores_value <= 0) NULL else use_n_cores_value
max_hop_value <- suppressWarnings(as.integer(args[[15]]))
max_hop <- if (is.na(max_hop_value) || max_hop_value <= 0) NULL else max_hop_value
pairwise <- tolower(args[[16]]) %in% c("1", "true", "yes", "on")

gene_cell <- read.csv(gene_cell_csv, check.names = FALSE)
rownames(gene_cell) <- gene_cell$gene
st_data <- as.matrix(gene_cell[, setdiff(colnames(gene_cell), "gene"), drop = FALSE])
storage.mode(st_data) <- "numeric"
st_meta_full <- read.csv(meta_csv, check.names = FALSE)
st_meta <- st_meta_full[, c("cell", "x", "y"), drop = FALSE]
celltype <- as.character(st_meta_full$cell_type)
data(lrpairs)
data(pathways)

gene_names <- rownames(st_data)
count_candidates <- function(sp) {
  lr <- lrpairs[lrpairs$species == sp, , drop = FALSE]
  pw <- pathways[pathways$species == sp, , drop = FALSE]
  lr <- lr[lr$ligand %in% gene_names & lr$receptor %in% gene_names, , drop = FALSE]
  pw <- pw[pw$src %in% gene_names & pw$dest %in% gene_names, , drop = FALSE]
  if (nrow(pw) > 0) {
    lr <- lr[lr$receptor %in% unique(pw$src), , drop = FALSE]
  } else {
    lr <- lr[FALSE, , drop = FALSE]
  }
  nrow(lr)
}
human_candidates <- count_candidates("Human")
mouse_candidates <- count_candidates("Mouse")
species_arg <- tolower(requested_species)
if (species_arg %in% c("auto", "infer", "auto_detect")) {
  species <- if (mouse_candidates > human_candidates) "Mouse" else "Human"
} else if (species_arg %in% c("mouse", "mm", "murine")) {
  species <- "Mouse"
} else {
  species <- "Human"
}

obj <- createSpaTalk(
  st_data = st_data,
  st_meta = st_meta,
  species = species,
  if_st_is_sc = TRUE,
  spot_max_cell = 1,
  celltype = celltype
)
find_args <- list(object = obj, lrpairs = lrpairs, pathways = pathways, if_doParallel = FALSE)
if (!is.null(max_hop)) {
  find_args$max_hop <- max_hop
}
obj <- do.call(find_lr_path, find_args)

pair_errors <- character()
if (pairwise) {
  cellnames <- unique(obj@meta$rawmeta$celltype)
  for (sender in cellnames) {
    for (receiver in cellnames) {
      if (sender == receiver) {
        next
      }
      obj <- tryCatch(
        dec_cci(
          obj,
          celltype_sender = sender,
          celltype_receiver = receiver,
          n_neighbor = n_neighbor,
          min_pairs = min_pairs,
          min_pairs_ratio = min_pairs_ratio,
          per_num = per_num,
          pvalue = pvalue,
          co_exp_ratio = co_exp_ratio,
          if_doParallel = TRUE,
          use_n_cores = if (is.null(use_n_cores)) 1L else use_n_cores
        ),
        error = function(e) {
          pair_errors <<- c(pair_errors, paste(sender, receiver, conditionMessage(e), sep = " | "))
          obj
        }
      )
    }
  }
} else {
  obj <- dec_cci_all(
    obj,
    n_neighbor = n_neighbor,
    min_pairs = min_pairs,
    min_pairs_ratio = min_pairs_ratio,
    per_num = per_num,
    pvalue = pvalue,
    co_exp_ratio = co_exp_ratio,
    if_doParallel = if_do_parallel,
    use_n_cores = use_n_cores
  )
}
raw <- obj@lrpair
if (!is.data.frame(raw) || ncol(raw) == 0) {
  raw <- data.frame(
    ligand = character(),
    receptor = character(),
    species = character(),
    celltype_sender = character(),
    celltype_receiver = character(),
    lr_co_exp_num = numeric(),
    lr_co_ratio = numeric(),
    lr_co_ratio_pvalue = numeric(),
    score = numeric(),
    stringsAsFactors = FALSE
  )
}
pathway_errors <- character()
pathway_evidence <- data.frame(
  ligand = character(),
  receptor = character(),
  celltype_sender = character(),
  celltype_receiver = character(),
  pathway = character(),
  spatalk_pathway_pvalue = numeric(),
  pathway_gene_count = numeric(),
  pathway_genes = character(),
  stringsAsFactors = FALSE
)
if (nrow(raw) > 0) {
  pathway_rows <- list()
  for (i in seq_len(nrow(raw))) {
    lr_row <- raw[i, , drop = FALSE]
    lr_path <- tryCatch(
      get_lr_path(
        obj,
        celltype_sender = as.character(lr_row$celltype_sender),
        celltype_receiver = as.character(lr_row$celltype_receiver),
        ligand = as.character(lr_row$ligand),
        receptor = as.character(lr_row$receptor),
        min_gene_num = 5
      ),
      error = function(e) {
        pathway_errors <<- c(
          pathway_errors,
          paste(
            "get_lr_path",
            as.character(lr_row$celltype_sender),
            as.character(lr_row$celltype_receiver),
            as.character(lr_row$ligand),
            as.character(lr_row$receptor),
            conditionMessage(e),
            sep = " | "
          )
        )
        NULL
      }
    )
    if (is.null(lr_path)) {
      next
    }
    path_df <- NULL
    if (!is.null(lr_path$path_pvalue) && is.data.frame(lr_path$path_pvalue)) {
      path_df <- lr_path$path_pvalue
    } else if (length(lr_path) >= 2 && is.data.frame(lr_path[[2]])) {
      path_df <- lr_path[[2]]
    }
    if (is.null(path_df) || nrow(path_df) == 0 || !"receptor_pathways" %in% colnames(path_df)) {
      next
    }
    n_path <- nrow(path_df)
    pathway_rows[[length(pathway_rows) + 1]] <- data.frame(
      ligand = rep(as.character(lr_row$ligand), n_path),
      receptor = rep(as.character(lr_row$receptor), n_path),
      celltype_sender = rep(as.character(lr_row$celltype_sender), n_path),
      celltype_receiver = rep(as.character(lr_row$celltype_receiver), n_path),
      pathway = as.character(path_df$receptor_pathways),
      spatalk_pathway_pvalue = if ("pvalue" %in% colnames(path_df)) suppressWarnings(as.numeric(path_df$pvalue)) else rep(NA_real_, n_path),
      pathway_gene_count = if ("gene_count" %in% colnames(path_df)) suppressWarnings(as.numeric(path_df$gene_count)) else rep(NA_real_, n_path),
      pathway_genes = if ("gene" %in% colnames(path_df)) as.character(path_df$gene) else rep("", n_path),
      stringsAsFactors = FALSE
    )
  }
  if (length(pathway_rows) > 0) {
    pathway_evidence <- unique(do.call(rbind, pathway_rows))
  }
}
write.csv(raw, raw_csv, row.names = FALSE)
write.csv(pathway_evidence, pathway_evidence_csv, row.names = FALSE)
summary <- data.frame(
  selected_species = species,
  requested_species = requested_species,
  human_lr_candidates = human_candidates,
  mouse_lr_candidates = mouse_candidates,
  lr_path_pairs = nrow(obj@lr_path$lrpairs),
  lrpair_rows = nrow(raw),
  pathway_evidence_rows = nrow(pathway_evidence),
  cell_type_count = length(unique(celltype)),
  pairwise = pairwise,
  pair_error_count = length(pair_errors),
  pair_errors = paste(pair_errors, collapse = " || "),
  pathway_error_count = length(pathway_errors),
  pathway_errors = paste(pathway_errors, collapse = " || "),
  stringsAsFactors = FALSE
)
write.csv(summary, summary_csv, row.names = FALSE)
cat("spatalk_species=", species, " lr_path_pairs=", nrow(obj@lr_path$lrpairs), " lrpair_rows=", nrow(raw), " pathway_rows=", nrow(pathway_evidence), "\n", sep = "")
'''.lstrip(),
        encoding="utf-8",
    )
    try:
        proc = subprocess.run(
            [
                "Rscript",
                script_path.as_posix(),
                gene_cell_csv.as_posix(),
                meta_csv.as_posix(),
                raw_csv.as_posix(),
                summary_csv.as_posix(),
                pathway_evidence_csv.as_posix(),
                species,
                str(int(n_neighbor)),
                str(int(min_pairs)),
                str(float(min_pairs_ratio)),
                str(int(per_num)),
                str(float(pvalue)),
                str(float(co_exp_ratio)),
                "true" if if_do_parallel else "false",
                str(int(use_n_cores)),
                str(int(max_hop)) if max_hop is not None else "NA",
                "true" if pairwise else "false",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        stdout_path.write_text(str(exc.output or exc.stdout or ""), encoding="utf-8")
        stderr_path.write_text(str(exc.stderr or ""), encoding="utf-8")
        raise
    stdout_path.write_text(proc.stdout or "", encoding="utf-8")
    stderr_path.write_text(proc.stderr or "", encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(
            f"SpaTalk adapter failed with exit code {proc.returncode}; see {stdout_path} and {stderr_path}"
        )
    if not raw_csv.exists():
        raise FileNotFoundError(f"SpaTalk raw output was not written: {raw_csv}")

    raw = pd.read_csv(raw_csv)
    pathway_evidence = (
        pd.read_csv(pathway_evidence_csv)
        if pathway_evidence_csv.exists()
        else pd.DataFrame()
    )
    result = _spatalk_result_rows(
        raw,
        max_interactions=max_interactions,
        pvalue_threshold=pvalue,
        pathway_evidence=pathway_evidence,
        expose_generic_pvalue=expose_generic_pvalue,
    )
    summary = pd.read_csv(summary_csv).iloc[0].to_dict() if summary_csv.exists() else {}
    csv_path = out_dir / "spatalk_lrpair_result.v1.csv"
    json_path = out_dir / "cci_result.v1.json"
    result.to_csv(csv_path, index=False)
    selected_species = str(summary.get("selected_species", species))
    pair_error_count = int(summary.get("pair_error_count", 0) or 0)
    raw_pair_errors = summary.get("pair_errors", "")
    pair_errors = "" if pd.isna(raw_pair_errors) else str(raw_pair_errors or "")
    raw_pathway_errors = summary.get("pathway_errors", "")
    pathway_errors = "" if pd.isna(raw_pathway_errors) else str(raw_pathway_errors or "")
    pathway_error_count = int(summary.get("pathway_error_count", 0) or 0)
    pathway_evidence_rows = int(summary.get("pathway_evidence_rows", len(pathway_evidence)) or 0)
    payload = {
        "schema_version": CCI_RESULT_SCHEMA_VERSION,
        "tool": "spatalk_lrpair",
        "mode": "spatalk_dec_cci_pairwise" if pairwise else "spatalk_dec_cci_all",
        "dataset": expression_csv.as_posix(),
        "requested_species": species,
        "species": selected_species,
        "species_match_counts": {
            "Human": int(summary.get("human_lr_candidates", 0) or 0),
            "Mouse": int(summary.get("mouse_lr_candidates", 0) or 0),
        },
        "n_cells": int(len(expr)),
        "n_genes": int(len(selected_genes)),
        "n_cell_types": int(meta["cell_type"].nunique()),
        "max_cell_types": int(max_cell_types),
        "selected_cell_type_counts": selected_cell_type_counts,
        "dropped_cell_types": dropped_cell_types,
        "pre_filter_cell_type_counts": cell_type_counts_before_filter,
        "cell_type_source": cell_type_source,
        "lr_path_pairs": int(summary.get("lr_path_pairs", 0) or 0),
        "pathway_evidence_rows": pathway_evidence_rows,
        "generic_pvalue_exposed": bool(expose_generic_pvalue),
        "pvalue_threshold": float(pvalue),
        "n_neighbor": int(n_neighbor),
        "min_pairs": int(min_pairs),
        "min_pairs_ratio": float(min_pairs_ratio),
        "per_num": int(per_num),
        "co_exp_ratio": float(co_exp_ratio),
        "if_do_parallel": bool(if_do_parallel),
        "use_n_cores": int(use_n_cores),
        "max_hop": int(max_hop) if max_hop is not None else None,
        "pairwise": bool(pairwise),
        "pair_error_count": pair_error_count,
        "pair_errors": pair_errors,
        "pathway_error_count": pathway_error_count,
        "pathway_errors": pathway_errors,
        "timeout_seconds": int(timeout_seconds),
        "n_candidate_interactions": int(len(result)),
        "n_significant_rows": int(result["significant"].sum()) if "significant" in result.columns else 0,
        "pathways": sorted(result["pathway"].astype(str).unique().tolist()) if "pathway" in result.columns else [],
        "top_interactions": result.head(20).to_dict(orient="records"),
        "output_csv": csv_path.as_posix(),
        "raw_outputs": {
            "r_script": script_path.as_posix(),
            "gene_cell_expression_csv": gene_cell_csv.as_posix(),
            "cell_metadata_csv": meta_csv.as_posix(),
            "raw_lrpair_csv": raw_csv.as_posix(),
            "raw_pathway_evidence_csv": pathway_evidence_csv.as_posix(),
            "summary_csv": summary_csv.as_posix(),
            "stdout": stdout_path.as_posix(),
            "stderr": stderr_path.as_posix(),
        },
        "warnings": [
            "SpaTalk direct single-cell ST bridge using provided cell_type labels; SpaTalk deconvolution step is skipped",
            "SpaTalk lr_co_ratio_pvalue is exposed as generic pvalue for scorer plumbing; paper-aligned claim gate still requires full dataset scope and method config provenance",
            *(
                [
                    f"SpaTalk bounded run retained top {max_cell_types} cell types by row count and dropped {len(dropped_cell_types)} cell types"
                ]
                if dropped_cell_types
                else []
            ),
            *(
                [
                    f"per_num={per_num} is below paper-scale permutation settings; use as route/scorer evidence only"
                ]
                if int(per_num) < 1000
                else []
            ),
            *(
                [
                    "pairwise dec_cci wrapper was used; this is a robustness route for SpaTalk package edge cases and should be documented separately from native dec_cci_all"
                ]
                if pairwise
                else []
            ),
            *(
                [
                    f"SpaTalk pairwise route skipped {pair_error_count} sender/receiver pairs; see pair_errors and R logs"
                ]
                if pair_error_count > 0
                else []
            ),
            *(
                [
                    "SpaTalk get_lr_path did not return native pathway evidence for retained LR rows; pathway F1 may remain zero without proxy inference"
                ]
                if pathway_evidence_rows == 0
                else []
            ),
            *(
                [
                    f"SpaTalk get_lr_path skipped {pathway_error_count} LR rows; see pathway_errors and R logs"
                ]
                if pathway_error_count > 0
                else []
            ),
        ],
    }
    return _write_json(json_path, payload)


def run_commot_native_cci_adapter(
    *,
    expression_csv: Path = DEFAULT_CCI_CSV,
    out_dir: Path,
    max_cells: int = 160,
    max_lr_pairs: int = 24,
    dis_thr: float = 500.0,
    database: str = "CellChat",
    species: str = "human",
    seed: int = 13,
) -> Path:
    """Run a bounded native COMMOT spatial_communication trial and write LR rows.

    The output is a native COMMOT score table, not the earlier coexpression
    proxy. It intentionally does not invent p-values; downstream pathway F1 must
    treat score-only rows as bounded evidence unless a statistical layer is run.
    """
    import anndata as ad
    import commot as ct
    import os
    import scanpy as sc

    # Env-overridable so benchmark/full-scale mode lifts the bounded-smoke defaults. The default
    # 24 LR pairs only covers a handful of CellChatDB pathways -> low pathway recall; the full
    # CellChatDB (max_lr_pairs>=~700 or 0=unbounded) is required to reproduce the paper-level F1.
    max_cells = int(os.environ.get("SPATIAL_EXPLORER_CCI_MAX_CELLS", str(max_cells)))
    _lr_env = os.environ.get("SPATIAL_EXPLORER_CCI_MAX_LR_PAIRS")
    if _lr_env is not None:
        max_lr_pairs = int(_lr_env)

    out_dir.mkdir(parents=True, exist_ok=True)
    expr = pd.read_csv(expression_csv, nrows=max_cells if max_cells > 0 else None)
    feature_cols = _gene_feature_columns(expr)
    if not feature_cols:
        raise ValueError(f"no gene feature columns found in {expression_csv}")
    matrix = expr[feature_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    obs_index = expr["cell"].astype(str) if "cell" in expr.columns else expr.index.astype(str)
    adata = ad.AnnData(
        X=matrix.to_numpy(dtype=float),
        obs=pd.DataFrame(index=obs_index),
        var=pd.DataFrame(index=pd.Index(feature_cols).astype(str)),
    )
    if {"x", "y"}.issubset(expr.columns):
        adata.obsm["spatial"] = expr[["x", "y"]].to_numpy(dtype=float)
    else:
        adata.obsm["spatial"] = np.column_stack([np.arange(adata.n_obs), np.zeros(adata.n_obs)])
    sc.pp.normalize_total(adata, target_sum=1e4)
    sc.pp.log1p(adata)

    gene_set = set(adata.var_names.astype(str))
    requested_species = species
    lr_db, selected_species, species_match_counts = _select_lr_database_for_gene_set(
        database=database,
        species=species,
        gene_set=gene_set,
        loader=ct.pp.ligand_receptor_database,
    )
    if lr_db.empty:
        raise ValueError(
            f"no {database} LR pairs have ligand/receptor genes in {expression_csv}; "
            f"species_match_counts={species_match_counts}"
        )

    gene_means = pd.Series(np.asarray(adata.X).mean(axis=0), index=adata.var_names.astype(str))
    lr_db["ligand_mean"] = lr_db["ligand"].map(lambda value: _complex_mean_expression(_complex_parts(value), gene_means))
    lr_db["receptor_mean"] = lr_db["receptor"].map(lambda value: _complex_mean_expression(_complex_parts(value), gene_means))
    lr_db["expression_priority_score"] = np.sqrt(
        lr_db["ligand_mean"].clip(lower=0.0) * lr_db["receptor_mean"].clip(lower=0.0)
    )
    priority_tokens = ["TGF", "EGF", "ERBB", "VEGF", "WNT", "NOTCH", "CXCL", "MIF", "COLLAGEN", "LAMININ", "FGF"]
    lr_db["pathway_priority"] = lr_db["pathway"].astype(str).str.upper().apply(
        lambda text: min([idx for idx, token in enumerate(priority_tokens) if token in text], default=99)
    )
    selected = lr_db.sort_values(
        ["pathway_priority", "expression_priority_score"],
        ascending=[True, False],
    )
    if int(max_lr_pairs) > 0:
        selected = selected.head(int(max_lr_pairs))
    selected = selected.reset_index(drop=True)

    ct.tl.spatial_communication(
        adata,
        database_name="cellchat" if database == "CellChat" else database.lower(),
        df_ligrec=selected[["ligand", "receptor", "pathway", "signaling_type"]],
        dis_thr=dis_thr,
        heteromeric=True,
        pathway_sum=True,
        # Phase-24 P2 fidelity: paper default is 10000 OT iterations; was hardcoded 50.
        # Env-driven so the central fidelity resolver can lift it (size-gated) on the
        # deployment path. See docs/tier2/phase24_p1_fidelity_audit.md.
        cot_nitermax=int(os.environ.get("SPATIAL_EXPLORER_CCI_COMMOT_NITERMAX", "50")),
    )
    database_name = "cellchat" if database == "CellChat" else database.lower()
    sender = adata.obsm.get(f"commot-{database_name}-sum-sender")
    receiver = adata.obsm.get(f"commot-{database_name}-sum-receiver")
    if sender is None or receiver is None:
        raise ValueError("COMMOT did not produce sender/receiver summary matrices")

    rows: list[dict[str, Any]] = []
    for _, row in selected.iterrows():
        ligand = str(row["ligand"])
        receptor = str(row["receptor"])
        key = f"{ligand}-{receptor}"
        sender_col = f"s-{key}"
        receiver_col = f"r-{key}"
        sender_total = float(sender[sender_col].sum()) if sender_col in sender.columns else 0.0
        receiver_total = float(receiver[receiver_col].sum()) if receiver_col in receiver.columns else 0.0
        rows.append(
            {
                "ligand": ligand,
                "receptor": receptor,
                "interaction_name": key,
                "pathway": str(row["pathway"]),
                "signaling_type": str(row["signaling_type"]),
                "score": sender_total + receiver_total,
                "sender_total": sender_total,
                "receiver_total": receiver_total,
                "ligand_mean": float(row["ligand_mean"]),
                "receptor_mean": float(row["receptor_mean"]),
                "n_observations": int(adata.n_obs),
                "method_output_level": "native_commot_spatial_communication",
            }
        )

    result = pd.DataFrame(rows).sort_values("score", ascending=False).reset_index(drop=True)
    score_quality_warnings = _native_score_quality_warnings(result)
    csv_path = out_dir / "commot_native_lr_result.v1.csv"
    json_path = out_dir / "cci_result.v1.json"
    result.to_csv(csv_path, index=False)
    payload = {
        "schema_version": CCI_RESULT_SCHEMA_VERSION,
        "tool": "commot_native_spatial_communication",
        "dataset": expression_csv.as_posix(),
        "database": database,
        "species": selected_species,
        "requested_species": requested_species,
        "species_match_counts": species_match_counts,
        "n_cells": int(adata.n_obs),
        "n_genes": int(adata.n_vars),
        "n_candidate_interactions": int(len(result)),
        "pathways": sorted(result["pathway"].astype(str).unique().tolist()),
        "top_interactions": result.head(20).to_dict(orient="records"),
        "output_csv": csv_path.as_posix(),
        "warnings": [
            "bounded COMMOT spatial_communication native trial",
            "score-only output; no permutation p-values were generated in this bounded run",
            *score_quality_warnings,
            *(
                [
                    f"species auto-selection chose {selected_species} from match counts {species_match_counts}"
                ]
                if str(requested_species).strip().lower() in {"auto", "infer", "auto_detect"}
                else []
            ),
        ],
    }
    return _write_json(json_path, payload)


def run_spatialdm_cci_adapter(
    *,
    expression_csv: Path = DEFAULT_CCI_CSV,
    out_dir: Path,
    max_cells: int = 120,
    max_lr_pairs: int = 30,
    species: str = "human",
    min_cell: int = 1,
    datahost: str = "package",
    weight_cutoff: float = 0.1,
    n_neighbors: int = 32,
    n_nearest_neighbors: int = 6,
    eff_dist_multiplier: float = 4.0,
    n_perm: int = 20,
    nproc: int = 1,
    seed: int = 13,
    expose_generic_pvalue: bool = False,
) -> Path:
    """Run a bounded SpatialDM global z-score CCI trial.

    This adapter uses SpatialDM's package-bundled CellChatDB resources and keeps
    the output as score-ranked bridge evidence. It deliberately exposes
    SpatialDM's z-score p-value as ``z_pval`` rather than a generic ``pvalue`` so
    downstream Benchmarking-CCI scorers do not treat this bounded smoke as a
    full paper-level significance/permutation run.
    """
    import anndata as ad
    import spatialdm as sdm

    out_dir.mkdir(parents=True, exist_ok=True)
    np.random.seed(seed)
    expr = pd.read_csv(expression_csv, nrows=max_cells if max_cells > 0 else None)
    feature_cols = _gene_feature_columns(expr)
    if not feature_cols:
        raise ValueError(f"no gene feature columns found in {expression_csv}")
    matrix = expr[feature_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    obs_index = expr["cell"].astype(str) if "cell" in expr.columns else expr.index.astype(str)
    adata = ad.AnnData(
        X=matrix.to_numpy(dtype=float),
        obs=pd.DataFrame(index=obs_index),
        var=pd.DataFrame(index=pd.Index(feature_cols).astype(str)),
    )
    if {"x", "y"}.issubset(expr.columns):
        coords = expr[["x", "y"]].to_numpy(dtype=float)
    else:
        coords = np.column_stack([np.arange(adata.n_obs, dtype=float), np.zeros(adata.n_obs, dtype=float)])
    coords = np.nan_to_num(coords[:, :2], nan=0.0, posinf=0.0, neginf=0.0)
    adata.obsm["spatial"] = coords

    nearest = _median_nearest_neighbor_distance(coords)
    eff_dist = max(float(nearest) * float(eff_dist_multiplier), 1.0)
    sdm.weight_matrix(
        adata,
        cutoff=weight_cutoff,
        n_neighbors=max(1, min(int(n_neighbors), adata.n_obs)),
        n_nearest_neighbors=max(1, min(int(n_nearest_neighbors), adata.n_obs)),
        single_cell=True,
        eff_dist=eff_dist,
    )
    sdm.extract_lr(adata, species=species, min_cell=min_cell, datahost=datahost)

    gene_means = pd.Series(np.asarray(adata.X).mean(axis=0), index=adata.var_names.astype(str))
    expression_scores = []
    for interaction_id in adata.uns["geneInter"].index:
        expression_scores.append(
            {
                "interaction_id": interaction_id,
                "expression_priority_score": _spatialdm_pair_expression_score(
                    ligand_row=adata.uns["ligand"].loc[interaction_id],
                    receptor_row=adata.uns["receptor"].loc[interaction_id],
                    gene_means=gene_means,
                ),
            }
        )
    ranked_pairs = pd.DataFrame(expression_scores).sort_values(
        "expression_priority_score",
        ascending=False,
    )
    if int(max_lr_pairs) > 0:
        ranked_pairs = ranked_pairs.head(int(max_lr_pairs))
    if ranked_pairs.empty:
        raise ValueError(f"SpatialDM found no LR pairs with expression priority in {expression_csv}")
    specified = ranked_pairs["interaction_id"].to_numpy()
    sdm.spatialdm_global(
        adata,
        n_perm=n_perm,
        specified_ind=specified,
        method="z-score",
        nproc=nproc,
    )
    result = _spatialdm_result_rows(
        adata.uns["global_res"],
        adata.uns["geneInter"],
        expose_generic_pvalue=expose_generic_pvalue,
    )
    if not result.empty:
        result = result.merge(
            ranked_pairs.rename(columns={"interaction_id": "spatialdm_interaction_id"}),
            on="spatialdm_interaction_id",
            how="left",
        )

    csv_path = out_dir / "spatialdm_global_result.v1.csv"
    json_path = out_dir / "cci_result.v1.json"
    result.to_csv(csv_path, index=False)
    payload = {
        "schema_version": CCI_RESULT_SCHEMA_VERSION,
        "tool": "spatialdm_global_zscore",
        "dataset": expression_csv.as_posix(),
        "species": species,
        "datahost": datahost,
        "n_cells": int(adata.n_obs),
        "n_genes": int(adata.n_vars),
        "n_extracted_lr_pairs": int(adata.uns.get("num_pairs", 0)),
        "n_candidate_interactions": int(len(result)),
        "generic_pvalue_exposed": bool(expose_generic_pvalue),
        "weight_parameters": {
            "nearest_neighbor_median_distance": float(nearest),
            "eff_dist": float(eff_dist),
            "eff_dist_multiplier": float(eff_dist_multiplier),
            "cutoff": float(weight_cutoff),
            "n_neighbors": int(max(1, min(int(n_neighbors), adata.n_obs))),
            "n_nearest_neighbors": int(max(1, min(int(n_nearest_neighbors), adata.n_obs))),
            "single_cell": True,
        },
        "top_interactions": result.head(20).to_dict(orient="records"),
        "output_csv": csv_path.as_posix(),
        "warnings": [
            *(
                [
                    "paper-aligned SpatialDM global z-score candidate with generic pvalue exposed for claim-gate scoring"
                ]
                if expose_generic_pvalue
                else [
                    "bounded SpatialDM global z-score bridge trial using package CellChatDB resources",
                    "z_pval is retained as SpatialDM diagnostic output but not exposed as generic pvalue; do not treat this bounded run as full Benchmarking-CCI significance/permutation performance",
                ]
            ),
            *(
                [
                    f"n_perm={n_perm} is below paper-scale permutation settings; use as route/scorer evidence only"
                ]
                if int(n_perm) < 1000
                else []
            ),
        ],
    }
    return _write_json(json_path, payload)


def run_cellnest_cci_adapter(
    *,
    expression_csv: Path = DEFAULT_CCI_CSV,
    out_dir: Path,
    cellnest_root: Path = DEFAULT_CELLNEST_ROOT,
    database_path: Path = DEFAULT_CELLNEST_DATABASE,
    max_cells: int = 48,
    max_genes: int = 256,
    max_interactions: int = 50,
    num_epoch: int = 1,
    hidden: int = 32,
    heads: int = 1,
    k: int = 4,
    threshold_gene_exp: float = 80.0,
    filter_min_cell: int = 1,
    skip_normalize: bool = True,
    seed: int = 13,
    timeout_seconds: int = 900,
) -> Path:
    """Run a bounded CellNEST preprocess/train route and write common LR rows.

    This is intentionally a route/schema adapter: short single-run attention
    evidence is retained without treating it as a full CellNEST ensemble or CCI
    leaderboard reproduction.
    """
    import anndata as ad
    import gzip
    import pickle
    from scipy import sparse

    expression_csv = Path(expression_csv)
    out_dir = Path(out_dir)
    execution_expression_csv = expression_csv.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    execution_out_dir = out_dir.resolve()
    cellnest_root = Path(cellnest_root).resolve()
    database_path = Path(database_path).resolve()
    if not cellnest_root.exists():
        raise FileNotFoundError(f"CellNEST source root does not exist: {cellnest_root}")
    if not database_path.exists():
        raise FileNotFoundError(f"CellNEST database does not exist: {database_path}")

    expr = pd.read_csv(expression_csv, nrows=max_cells if max_cells > 0 else None)
    if expr.empty:
        raise ValueError(f"CellNEST adapter found no rows in {expression_csv}")
    feature_cols = _gene_feature_columns(expr)
    if not feature_cols:
        raise ValueError(f"no gene feature columns found in {expression_csv}")

    db = pd.read_csv(database_path)
    db["LigandU"] = db["Ligand"].astype(str).str.upper()
    db["ReceptorU"] = db["Receptor"].astype(str).str.upper()
    feature_by_upper = {str(column).upper(): str(column) for column in feature_cols}
    matched = db[db["LigandU"].isin(feature_by_upper) & db["ReceptorU"].isin(feature_by_upper)].copy()
    if matched.empty:
        raise ValueError(f"no CellNEST LR database pairs match gene columns in {expression_csv}")

    selected_genes: list[str] = []
    for _, row in matched.iterrows():
        for key in (row["LigandU"], row["ReceptorU"]):
            column = feature_by_upper[str(key)]
            if column not in selected_genes:
                selected_genes.append(column)
            if int(max_genes) > 0 and len(selected_genes) >= int(max_genes):
                break
        if int(max_genes) > 0 and len(selected_genes) >= int(max_genes):
            break
    if not selected_genes:
        raise ValueError(f"CellNEST gene selection found no LR features in {expression_csv}")

    matrix = expr[selected_genes].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    obs_index = expr["cell"].astype(str) if "cell" in expr.columns else pd.Series(expr.index.astype(str))
    adata = ad.AnnData(
        X=sparse.csr_matrix(matrix.to_numpy(dtype=float)),
        obs=pd.DataFrame(index=obs_index.to_numpy()),
        var=pd.DataFrame(index=pd.Index(selected_genes).astype(str)),
    )
    if {"x", "y"}.issubset(expr.columns):
        coords = expr[["x", "y"]].to_numpy(dtype=float)
    else:
        coords = np.column_stack([np.arange(adata.n_obs, dtype=float), np.zeros(adata.n_obs, dtype=float)])
    adata.obsm["spatial"] = np.nan_to_num(coords[:, :2], nan=0.0, posinf=0.0, neginf=0.0)

    data_name = _sanitize_cellnest_name(f"{Path(expression_csv).stem}_bounded")
    model_name = f"CellNEST_{data_name}"
    h5ad_path = execution_out_dir / f"{data_name}.h5ad"
    adata.write_h5ad(h5ad_path)
    input_root = execution_out_dir / "input_graph"
    metadata_root = execution_out_dir / "metadata"
    embedding_root = execution_out_dir / "embedding_data"
    model_root = execution_out_dir / "model"
    output_root = execution_out_dir / "output"
    stdout_pre = out_dir / "cellnest_preprocess_stdout.log"
    stderr_pre = out_dir / "cellnest_preprocess_stderr.log"
    stdout_run = out_dir / "cellnest_run_stdout.log"
    stderr_run = out_dir / "cellnest_run_stderr.log"

    preprocess_cmd = [
        sys.executable,
        (cellnest_root / "data_preprocess_CellNEST.py").as_posix(),
        "--data_name",
        data_name,
        "--data_from",
        h5ad_path.as_posix(),
        "--data_type",
        "anndata",
        "--data_to",
        (input_root / data_name).as_posix() + "/",
        "--metadata_to",
        (metadata_root / data_name).as_posix() + "/",
        "--filter_min_cell",
        str(int(filter_min_cell)),
        "--threshold_gene_exp",
        str(float(threshold_gene_exp)),
        "--distance_measure",
        "knn",
        "--k",
        str(max(1, min(int(k), max(1, adata.n_obs)))),
        "--skip_normalize",
        "1" if skip_normalize else "0",
        "--database_path",
        database_path.as_posix(),
    ]
    proc = subprocess.run(
        [str(item) for item in preprocess_cmd],
        cwd=cellnest_root,
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
    )
    stdout_pre.write_text(proc.stdout or "", encoding="utf-8")
    stderr_pre.write_text(proc.stderr or "", encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(
            f"CellNEST preprocess failed with exit code {proc.returncode}; see {stdout_pre} and {stderr_pre}"
        )

    run_cmd = [
        sys.executable,
        (cellnest_root / "run_CellNEST.py").as_posix(),
        "--data_name",
        data_name,
        "--model_name",
        model_name,
        "--run_id",
        "1",
        "--num_epoch",
        str(int(num_epoch)),
        "--model_path",
        model_root.as_posix() + "/",
        "--embedding_path",
        embedding_root.as_posix() + "/",
        "--training_data",
        input_root.as_posix() + "/",
        "--metadata_to",
        metadata_root.as_posix() + "/",
        "--hidden",
        str(int(hidden)),
        "--heads",
        str(int(heads)),
        "--manual_seed",
        "yes",
        "--seed",
        str(int(seed)),
    ]
    proc = subprocess.run(
        [str(item) for item in run_cmd],
        cwd=cellnest_root,
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
    )
    stdout_run.write_text(proc.stdout or "", encoding="utf-8")
    stderr_run.write_text(proc.stderr or "", encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(
            f"CellNEST run failed with exit code {proc.returncode}; see {stdout_run} and {stderr_run}"
        )

    adjacency_path = input_root / data_name / f"{data_name}_adjacency_records"
    barcode_path = metadata_root / data_name / f"{data_name}_barcode_info"
    attention_path = embedding_root / data_name / f"{model_name}_r1_attention"
    if not adjacency_path.exists():
        raise FileNotFoundError(f"CellNEST adjacency output was not written: {adjacency_path}")
    if not barcode_path.exists():
        raise FileNotFoundError(f"CellNEST barcode metadata was not written: {barcode_path}")
    if not attention_path.exists():
        raise FileNotFoundError(f"CellNEST attention output was not written: {attention_path}")

    with gzip.open(adjacency_path, "rb") as fp:
        row_col, edge_weight, lig_rec, total_num_cell = pickle.load(fp)
    with gzip.open(barcode_path, "rb") as fp:
        barcode_info = pickle.load(fp)
    with gzip.open(attention_path, "rb") as fp:
        attention_bundle = pickle.load(fp)

    result = _cellnest_result_rows_from_attention(
        row_col=row_col,
        edge_weight=edge_weight,
        lig_rec=lig_rec,
        barcode_info=barcode_info,
        attention_bundle=attention_bundle,
        max_interactions=max_interactions,
    )
    csv_path = out_dir / "cellnest_result.v1.csv"
    json_path = out_dir / "cci_result.v1.json"
    result.to_csv(csv_path, index=False)
    payload = {
        "schema_version": CCI_RESULT_SCHEMA_VERSION,
        "tool": "cellnest",
        "mode": "cellnest_bounded_attention",
        "dataset": expression_csv.as_posix(),
        "execution_dataset": execution_expression_csv.as_posix(),
        "cellnest_root": cellnest_root.as_posix(),
        "database_path": database_path.as_posix(),
        "data_name": data_name,
        "model_name": model_name,
        "n_cells": int(adata.n_obs),
        "n_genes": int(adata.n_vars),
        "n_matching_lr_pairs_in_input": int(len(matched)),
        "n_raw_edges": int(len(row_col)),
        "n_candidate_interactions": int(len(result)),
        "num_epoch": int(num_epoch),
        "hidden": int(hidden),
        "heads": int(heads),
        "k": int(max(1, min(int(k), max(1, adata.n_obs)))),
        "threshold_gene_exp": float(threshold_gene_exp),
        "skip_normalize": bool(skip_normalize),
        "top_interactions": result.head(20).to_dict(orient="records"),
        "output_csv": csv_path.as_posix(),
        "raw_outputs": {
            "input_h5ad": h5ad_path.as_posix(),
            "adjacency_records": adjacency_path.as_posix(),
            "barcode_info": barcode_path.as_posix(),
            "attention": attention_path.as_posix(),
            "input_graph_dir": (input_root / data_name).as_posix(),
            "metadata_dir": (metadata_root / data_name).as_posix(),
            "embedding_dir": (embedding_root / data_name).as_posix(),
            "model_dir": (model_root / data_name).as_posix(),
            "output_dir": (output_root / data_name).as_posix(),
            "preprocess_stdout": stdout_pre.as_posix(),
            "preprocess_stderr": stderr_pre.as_posix(),
            "run_stdout": stdout_run.as_posix(),
            "run_stderr": stderr_run.as_posix(),
        },
        "warnings": [
            "bounded CellNEST preprocess plus one-run attention bridge; route/schema evidence only",
            "CellNEST attention scores are exposed as score but no generic pvalue/qvalue is generated",
            "this does not run the full recommended multi-run CellNEST ensemble or CCI leaderboard workflow",
        ],
    }
    return _write_json(json_path, payload)


def run_cellchat_cci_adapter(
    *,
    expression_csv: Path = DEFAULT_CCI_CSV,
    out_dir: Path,
    max_cells: int = 120,
    max_interactions: int = 50,
    species: str = "human",
    database_subset: str = "Secreted Signaling",
    pvalue: float = 0.05,
    nboot: int = 50,
    spot_diameter: float = 65.0,
    spot_scale: float = 24.56651,
    interaction_length: float = 250.0,
    scale_distance: float = 0.1,
    k_min: int = 1,
    timeout_seconds: int = 600,
) -> Path:
    """Run a bounded CellChat spatial CCI trial.

    CellChat's p-value is written as ``cellchat_pvalue`` in the adapter CSV.
    This keeps low-boot bounded bridge runs from being promoted to full
    Benchmarking-CCI significance claims by generic p-value scorers.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    expr_probe = pd.read_csv(expression_csv, nrows=max_cells if max_cells > 0 else None)
    if "cell_type" not in expr_probe.columns:
        raise ValueError(f"CellChat adapter requires a cell_type column in {expression_csv}")
    expr_probe = expr_probe.dropna(subset=["cell_type"]).copy()
    feature_cols = _gene_feature_columns(expr_probe)
    if not feature_cols:
        raise ValueError(f"no gene feature columns found in {expression_csv}")

    raw_csv = out_dir / "cellchat_raw_subsetCommunication.csv"
    script_path = out_dir / "run_cellchat_adapter.R"
    stdout_path = out_dir / "cellchat_stdout.log"
    stderr_path = out_dir / "cellchat_stderr.log"
    script_path.write_text(
        r'''
suppressPackageStartupMessages({
  library(CellChat)
  library(Matrix)
  library(future)
})
options(stringsAsFactors = FALSE)
args <- commandArgs(trailingOnly = TRUE)
expression_csv <- args[[1]]
raw_csv <- args[[2]]
max_cells <- as.integer(args[[3]])
nboot <- as.integer(args[[4]])
species <- tolower(args[[5]])
database_subset <- args[[6]]
spot_diameter <- as.numeric(args[[7]])
spot_scale <- as.numeric(args[[8]])
interaction_length <- as.numeric(args[[9]])
scale_distance <- as.numeric(args[[10]])
k_min <- as.integer(args[[11]])

file <- read.csv(expression_csv, nrows = max_cells, check.names = FALSE)
file <- file[!is.na(file$cell_type), ]
index <- which(colnames(file) == "cell_type")
if (length(index) != 1) {
  stop("CellChat adapter requires exactly one cell_type column")
}
data.input <- file[, (index + 1):ncol(file), drop = FALSE]
rownames(data.input) <- file$cell
data.input <- as.data.frame(t(data.input))
for (j in seq_len(ncol(data.input))) {
  data.input[, j] <- as.numeric(data.input[, j])
}
library.size <- Matrix::colSums(as.matrix(data.input))
library.size[library.size == 0] <- 1
data.input <- log1p(Matrix::t(Matrix::t(as.matrix(data.input)) / library.size) * 10000)
data.input[is.na(data.input)] <- 0
meta <- file[, c("x", "y", "cell", "cell_type")]
rownames(meta) <- meta$cell
spatial.locs <- as.matrix(meta[, c("x", "y")])
scale.factors <- list(spot.diameter = spot_diameter, spot = spot_scale)

cellchat <- createCellChat(
  object = data.input,
  meta = meta,
  group.by = "cell_type",
  datatype = "spatial",
  coordinates = spatial.locs,
  scale.factors = scale.factors
)
if (species %in% c("mouse", "mm", "murine")) {
  CellChatDB <- CellChatDB.mouse
  selected_species <- "mouse"
} else {
  CellChatDB <- CellChatDB.human
  selected_species <- "human"
}
if (!tolower(database_subset) %in% c("all", "none", "")) {
  CellChatDB <- subsetDB(CellChatDB, search = database_subset, key = "annotation")
}
gene_set <- rownames(data.input)
complex_input <- CellChatDB$complex
empty_raw_output <- function(reason) {
  empty_columns <- c(
    "source", "target", "ligand", "receptor", "prob", "pval",
    "interaction_name", "pathway_name", "annotation"
  )
  empty_df <- as.data.frame(matrix(nrow = 0, ncol = length(empty_columns)))
  colnames(empty_df) <- empty_columns
  write.csv(empty_df, file = raw_csv, row.names = FALSE)
  cat("selected_species=", selected_species, " rows=0 reason=", reason, "\n", sep = "")
}
clean_entity_parts <- function(values) {
  values <- as.character(values)
  values <- values[!is.na(values)]
  values <- values[values != "" & tolower(values) != "none"]
  unique(values)
}
cellchat_entity_resolvable <- function(value, gene_set, complex_input) {
  value <- as.character(value)
  if (is.na(value) || value == "") {
    return(FALSE)
  }
  if (value %in% gene_set) {
    return(TRUE)
  }
  if (value %in% rownames(complex_input)) {
    subunits <- unlist(complex_input[value, grepl("subunit", colnames(complex_input))], use.names = FALSE)
    subunits <- clean_entity_parts(subunits)
    return(length(subunits) > 0 && all(subunits %in% gene_set))
  }
  return(FALSE)
}
keep_interaction <- sapply(seq_len(nrow(CellChatDB$interaction)), function(i) {
  cellchat_entity_resolvable(CellChatDB$interaction$ligand[i], gene_set, complex_input) &&
    cellchat_entity_resolvable(CellChatDB$interaction$receptor[i], gene_set, complex_input)
})
pre_interactions <- nrow(CellChatDB$interaction)
CellChatDB$interaction <- CellChatDB$interaction[keep_interaction, , drop = FALSE]
if (nrow(CellChatDB$interaction) == 0) {
  empty_raw_output("no_resolvable_db_interactions_after_expression_gene_filter")
  quit(save = "no", status = 0)
}
cellchat@DB <- CellChatDB
cellchat <- subsetData(cellchat)
future::plan("sequential")
cellchat <- identifyOverExpressedGenes(cellchat)
cellchat <- identifyOverExpressedInteractions(cellchat)
pre_lrsig <- nrow(cellchat@LR$LRsig)
if (pre_lrsig > 0) {
  signaling_gene_set <- rownames(cellchat@data.signaling)
  keep_lrsig <- sapply(seq_len(nrow(cellchat@LR$LRsig)), function(i) {
    cellchat_entity_resolvable(cellchat@LR$LRsig$ligand[i], signaling_gene_set, complex_input) &&
      cellchat_entity_resolvable(cellchat@LR$LRsig$receptor[i], signaling_gene_set, complex_input)
  })
  cellchat@LR$LRsig <- cellchat@LR$LRsig[keep_lrsig, , drop = FALSE]
}
post_lrsig <- nrow(cellchat@LR$LRsig)
if (post_lrsig == 0) {
  empty_raw_output(paste0(
    "no_resolvable_lrsig_after_cellchat_overexpression_filter;",
    "pre_db_interactions=", pre_interactions,
    ";post_db_interactions=", nrow(CellChatDB$interaction),
    ";pre_lrsig=", pre_lrsig
  ))
  quit(save = "no", status = 0)
}
cellchat <- computeCommunProb(
  cellchat,
  type = "truncatedMean",
  trim = 0.1,
  distance.use = TRUE,
  interaction.length = interaction_length,
  scale.distance = scale_distance,
  k.min = k_min,
  nboot = nboot,
  seed.use = 13
)
cellchat <- filterCommunication(cellchat, min.cells = 1)
cellchat <- computeCommunProbPathway(cellchat)
cellchat <- aggregateNet(cellchat)
df.net <- subsetCommunication(cellchat)
write.csv(df.net, file = raw_csv, row.names = FALSE)
cat(
  "selected_species=", selected_species,
  " rows=", nrow(df.net),
  " pre_db_interactions=", pre_interactions,
  " post_db_interactions=", nrow(CellChatDB$interaction),
  " pre_lrsig=", pre_lrsig,
  " post_lrsig=", post_lrsig,
  "\n",
  sep = ""
)
'''.lstrip(),
        encoding="utf-8",
    )
    proc = subprocess.run(
        [
            "Rscript",
            script_path.as_posix(),
            expression_csv.as_posix(),
            raw_csv.as_posix(),
            str(int(max_cells)),
            str(int(nboot)),
            str(species),
            str(database_subset),
            str(float(spot_diameter)),
            str(float(spot_scale)),
            str(float(interaction_length)),
            str(float(scale_distance)),
            str(int(k_min)),
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
    )
    stdout_path.write_text(proc.stdout or "", encoding="utf-8")
    stderr_path.write_text(proc.stderr or "", encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(
            "CellChat adapter failed with exit code "
            f"{proc.returncode}; see {stdout_path} and {stderr_path}"
        )
    if not raw_csv.exists():
        raise FileNotFoundError(f"CellChat raw output was not written: {raw_csv}")

    result = _cellchat_result_rows(
        raw_csv=raw_csv,
        max_interactions=max_interactions,
        pvalue_threshold=pvalue,
    )
    csv_path = out_dir / "cellchat_result.v1.csv"
    json_path = out_dir / "cci_result.v1.json"
    result.to_csv(csv_path, index=False)
    payload = {
        "schema_version": CCI_RESULT_SCHEMA_VERSION,
        "tool": "cellchat_spatial_probability",
        "dataset": expression_csv.as_posix(),
        "species": "mouse" if str(species).lower() in {"mouse", "mm", "murine"} else "human",
        "database_subset": database_subset,
        "n_cells": int(len(expr_probe)),
        "n_genes": int(len(feature_cols)),
        "n_cell_types": int(expr_probe["cell_type"].nunique()),
        "nboot": int(nboot),
        "pvalue_threshold": float(pvalue),
        "n_candidate_interactions": int(len(result)),
        "n_significant_rows": int(result["significant"].sum()) if "significant" in result.columns else 0,
        "pathways": sorted(result["pathway"].astype(str).unique().tolist()) if "pathway" in result.columns else [],
        "top_interactions": result.head(20).to_dict(orient="records"),
        "output_csv": csv_path.as_posix(),
        "raw_outputs": {
            "r_script": script_path.as_posix(),
            "raw_subset_communication_csv": raw_csv.as_posix(),
            "stdout": stdout_path.as_posix(),
            "stderr": stderr_path.as_posix(),
        },
        "warnings": [
            "bounded CellChat spatial probability bridge trial",
            "CellChat p-values are stored as cellchat_pvalue, not generic pvalue, so bounded runs are not treated as paper-level claim-ready pathway F1",
            *(
                [
                    f"nboot={nboot} is below paper-scale resampling; use as route/scorer evidence only"
                ]
                if int(nboot) < 1000
                else []
            ),
        ],
    }
    return _write_json(json_path, payload)


def run_cellphonedb_statistical_cci_adapter(
    *,
    expression_csv: Path = DEFAULT_CCI_CSV,
    out_dir: Path,
    cpdb_file_path: Path = DEFAULT_CELLPHONEDB_ZIP,
    max_cells: int = 160,
    max_interactions: int = 50,
    iterations: int = 50,
    threshold: float = 0.1,
    threads: int = 4,
    pvalue: float = 0.05,
    seed: int = 13,
    separator: str = "|",
    score_interactions: bool = True,
    metadata_columns: Any = None,
    expose_generic_pvalue: bool = False,
) -> Path:
    """Run a bounded CellPhoneDB statistical CCI trial.

    By default, the CellPhoneDB p-value is written as ``cpdb_pvalue`` in the
    adapter CSV. This is deliberate: low-iteration bounded trials should not be
    promoted to paper-level pathway-F1 claims by downstream scorers that look
    for generic ``pvalue`` columns. Paper-aligned callers must explicitly set
    ``expose_generic_pvalue=True`` after recording method provenance.
    """
    import anndata as ad
    import scanpy as sc
    from cellphonedb.src.core.methods import cpdb_statistical_analysis_method

    if not cpdb_file_path.exists():
        raise FileNotFoundError(f"CellPhoneDB database zip does not exist: {cpdb_file_path}")
    out_dir.mkdir(parents=True, exist_ok=True)
    expr = pd.read_csv(expression_csv, nrows=max_cells if max_cells > 0 else None)
    if "cell_type" not in expr.columns:
        raise ValueError(f"CellPhoneDB adapter requires a cell_type column in {expression_csv}")
    expr = expr.dropna(subset=["cell_type"]).copy()
    if expr.empty:
        raise ValueError(f"CellPhoneDB adapter found no rows with cell_type in {expression_csv}")
    feature_cols = _gene_feature_columns(expr, extra_metadata_columns=metadata_columns)
    if not feature_cols:
        raise ValueError(f"no gene feature columns found in {expression_csv}")
    excluded_metadata_columns = _present_metadata_columns(expr, extra_metadata_columns=metadata_columns)
    matrix = expr[feature_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    obs_index = expr["cell"].astype(str) if "cell" in expr.columns else expr.index.astype(str)
    adata = ad.AnnData(
        X=matrix.to_numpy(dtype=float),
        obs=pd.DataFrame(index=obs_index),
        var=pd.DataFrame(index=pd.Index(feature_cols).astype(str)),
    )
    sc.pp.normalize_total(adata, target_sum=10000)
    sc.pp.log1p(adata)
    counts_path = out_dir / "cellphonedb_normalized_counts.h5ad"
    adata.write_h5ad(counts_path)
    meta = pd.DataFrame(
        {
            "Cell": pd.Index(adata.obs_names).astype(str).to_numpy(),
            "cell_type": expr["cell_type"].astype(str).to_numpy(),
        }
    )
    meta_path = out_dir / "cellphonedb_meta.tsv"
    meta.to_csv(meta_path, sep="\t", index=False)

    no_interactions_warning = ""
    try:
        cpdb_statistical_analysis_method.call(
            cpdb_file_path=cpdb_file_path.as_posix(),
            meta_file_path=meta_path.as_posix(),
            counts_file_path=counts_path.as_posix(),
            counts_data="hgnc_symbol",
            output_path=out_dir.as_posix(),
            iterations=iterations,
            threshold=threshold,
            threads=threads,
            debug_seed=seed,
            result_precision=3,
            pvalue=pvalue,
            separator=separator,
            score_interactions=score_interactions,
        )
    except KeyError as exc:
        key = str(exc).strip("'\"")
        if key != "significant_means":
            raise
        no_interactions_warning = (
            "CellPhoneDB statistical analysis returned no significant_means table; "
            "this usually means the input gene identifiers/database produced no "
            "CellPhoneDB interactions. An empty native result table was retained "
            "instead of falling back to a spatial-contact proxy."
        )

    means_path = pvalues_path = scores_path = None
    if no_interactions_warning:
        result = _empty_cellphonedb_result(expose_generic_pvalue=False)
    else:
        means_path = _first_matching_file(out_dir, "statistical_analysis_means*.txt")
        pvalues_path = _first_matching_file(out_dir, "statistical_analysis_pvalues*.txt")
        try:
            scores_path = _first_matching_file(out_dir, "statistical_analysis_interaction_scores*.txt")
        except FileNotFoundError:
            scores_path = None
        result = _cellphonedb_long_result(
            means_path=means_path,
            pvalues_path=pvalues_path,
            scores_path=scores_path,
            separator=separator,
            pvalue_threshold=pvalue,
            max_interactions=max_interactions,
            expose_generic_pvalue=expose_generic_pvalue,
        )
    csv_path = out_dir / "cellphonedb_statistical_result.v1.csv"
    json_path = out_dir / "cci_result.v1.json"
    result.to_csv(csv_path, index=False)
    payload = {
        "schema_version": CCI_RESULT_SCHEMA_VERSION,
        "tool": "cellphonedb_statistical",
        "dataset": expression_csv.as_posix(),
        "cpdb_file_path": cpdb_file_path.as_posix(),
        "n_cells": int(adata.n_obs),
        "n_genes": int(adata.n_vars),
        "n_cell_types": int(meta["cell_type"].nunique()),
        "metadata_columns_excluded": excluded_metadata_columns,
        "extra_metadata_columns": sorted(_as_metadata_columns(metadata_columns)),
        "generic_pvalue_exposed": bool(expose_generic_pvalue and not no_interactions_warning),
        "requested_generic_pvalue_exposed": bool(expose_generic_pvalue),
        "no_cellphonedb_interactions": bool(no_interactions_warning),
        "iterations": int(iterations),
        "threshold": float(threshold),
        "pvalue_threshold": float(pvalue),
        "n_candidate_interactions": int(len(result)),
        "n_significant_rows": int(result["significant"].sum()) if "significant" in result.columns else 0,
        "top_interactions": result.head(20).to_dict(orient="records"),
        "output_csv": csv_path.as_posix(),
        "raw_outputs": {
            "counts_h5ad": counts_path.as_posix(),
            "meta_tsv": meta_path.as_posix(),
            "means": means_path.as_posix() if means_path is not None else None,
            "pvalues": pvalues_path.as_posix() if pvalues_path is not None else None,
            "interaction_scores": scores_path.as_posix() if scores_path is not None else None,
        },
        "warnings": [
            *([no_interactions_warning] if no_interactions_warning else []),
            *(
                [
                    "paper-aligned CellPhoneDB statistical-analysis candidate with generic pvalue exposed for claim-gate scoring"
                ]
                if expose_generic_pvalue and not no_interactions_warning
                else [
                    "bounded CellPhoneDB statistical-analysis bridge trial",
                    "CellPhoneDB p-values are stored as cpdb_pvalue, not generic pvalue, so low-iteration bounded runs are not treated as paper-level claim-ready pathway F1",
                ]
            ),
            *(
                [
                    f"iterations={iterations} is below the typical paper-scale 1000 permutations; use as route/scorer evidence only"
                ]
                if iterations < 1000
                else []
            ),
        ],
    }
    return _write_json(json_path, payload)
