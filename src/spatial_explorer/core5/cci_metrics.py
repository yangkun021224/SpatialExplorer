"""Cell communication benchmark metric helpers."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd


CCI_BASELINE_SCHEMA_VERSION = "cell_communication_baselines.v1"
CCI_LR_PATHWAY_RECOVERY_SCHEMA_VERSION = "cell_communication_lr_pathway_recovery.v1"
CCI_PATHWAY_F1_SCHEMA_VERSION = "cell_communication_pathway_f1.v1"
CCI_PROXY_PATHWAY_PREDICTION_SCHEMA_VERSION = "cell_communication_proxy_pathway_prediction.v1"
CCI_NATIVE_PATHWAY_PREDICTION_SCHEMA_VERSION = "cell_communication_native_pathway_prediction.v1"
CCI_NATIVE_TOPK_STABILITY_SCHEMA_VERSION = "cell_communication_native_topk_stability.v1"


_LR_PATHWAY_RULES: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (("EGFR", "EGF"), ("egfr", "mapk", "pi3k", "ras", "erbb")),
    (("TGFB", "TGFBR"), ("tgf",)),
    (("CXCL", "CXCR", "CCL", "CCR", "MIF", "CD74"), ("cytokine", "chemokine", "immune", "inflammation")),
    (("VEGF", "KDR", "FLT"), ("vegf", "hif", "angiogenesis")),
    (("COL", "ITGA", "ITGB", "LAM", "FN1"), ("adhesion", "ecm", "matrix", "focal adhesion")),
    (("APP", "CD74"), ("immune", "cytokine", "alzheimer")),
)


def extract_cci_benchmark_baselines(*, metrics_xlsx: Path, out_json: Path) -> Path:
    """Extract curated CCI paper baseline tables into a stable JSON manifest."""
    workbook = pd.ExcelFile(metrics_xlsx)
    datasets: dict[str, Any] = {}
    for sheet in workbook.sheet_names:
        frame = pd.read_excel(metrics_xlsx, sheet_name=sheet)
        if "Method" not in frame.columns:
            continue
        records = []
        for _, row in frame.iterrows():
            method = row.get("Method")
            if pd.isna(method):
                continue
            record = {"method": str(method)}
            for column, value in row.items():
                if column in {"Method", "Status"} or pd.isna(value):
                    continue
                key = str(column).strip().replace(" ", "_").replace("(", "").replace(")", "")
                if isinstance(value, (int, float)):
                    record[key] = float(value)
                else:
                    record[key] = str(value)
            if "Status" in row and not pd.isna(row["Status"]):
                record["status"] = str(row["Status"])
            records.append(record)
        if records:
            datasets[sheet] = records
    payload = {
        "schema_version": CCI_BASELINE_SCHEMA_VERSION,
        "metrics_xlsx": metrics_xlsx.as_posix(),
        "dataset_count": len(datasets),
        "datasets": datasets,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_json


def extract_pathway_truth(*, moesm_xlsx: Path, sheet_name: str, out_json: Path) -> Path:
    """Extract pathway truth/inclusion rows from Benchmarking-CCI supplementary tables."""
    frame = pd.read_excel(moesm_xlsx, sheet_name=sheet_name)
    id_col = "ID" if "ID" in frame.columns else None
    desc_col = "Description" if "Description" in frame.columns else None
    indicator_col = None
    for candidate in ("Indicator", "Inclusion"):
        if candidate in frame.columns:
            indicator_col = candidate
            break
    default_positive = False
    if id_col is None and desc_col is None and indicator_col is None and len(frame.columns) >= 2:
        id_col = frame.columns[0]
        desc_col = frame.columns[1]
        default_positive = True
    if id_col is None or desc_col is None or (indicator_col is None and not default_positive):
        raise ValueError(f"{sheet_name} missing ID/Description/Indicator-or-Inclusion columns")
    rows = []
    for _, row in frame.iterrows():
        pathway_id = row.get(id_col)
        description = row.get(desc_col)
        indicator = "YES" if default_positive else row.get(indicator_col)
        if pd.isna(pathway_id) or pd.isna(description) or pd.isna(indicator):
            continue
        indicator_text = str(indicator).strip().lower()
        rows.append(
            {
                "pathway_id": str(pathway_id),
                "description": str(description),
                "indicator": str(indicator),
                "is_positive": indicator_text in {"yes", "y", "true"},
            }
        )
    payload = {
        "schema_version": "cell_communication_pathway_truth.v1",
        "source_xlsx": moesm_xlsx.as_posix(),
        "sheet_name": sheet_name,
        "pathway_count": len(rows),
        "positive_count": sum(1 for row in rows if row["is_positive"]),
        "pathways": rows,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_json


# Table S1 is sectioned by lesion grade; each section lists that grade's literature-supported
# pathways (the grades of the LG1 / HG1 / PDAC3 samples in Fig 3B).
IPMN_SECTION_SLUGS = {
    "IPMN Low Grade": "ipmn_low_grade",
    "IPMN High Grade": "ipmn_high_grade",
    "IPMN Associated Cancer": "ipmn_associated_cancer",
}


def ipmn_section_truth_filename(section_slug: str) -> str:
    return f"table_s1_{section_slug}_pathway_truth.v1.json"


def extract_ipmn_section_truth(*, moesm_xlsx: Path, out_dir: Path, sheet_name: str = "Table S1") -> list[Path]:
    """Split Table S1 into one supported-pathway truth file per IPMN lesion grade.

    The sheet is a stack of sections -- a title row ("IPMN Low Grade", ...) followed by
    ``hsaNNNNN | pathway name`` rows. Merging them into one table scored every IPMN sample
    against the other grades' pathways too. Every listed row is supported for its grade.
    """
    frame = pd.read_excel(moesm_xlsx, sheet_name=sheet_name, header=None)
    sections: dict[str, list[dict[str, Any]]] = {}
    current: str | None = None
    for _, row in frame.iterrows():
        first = row.iloc[0]
        second = row.iloc[1] if len(row) > 1 else None
        if isinstance(first, str) and first.strip() in IPMN_SECTION_SLUGS:
            current = first.strip()
            sections[current] = []
            continue
        if current and isinstance(first, str) and first.strip().lower().startswith("hsa") and not pd.isna(second):
            sections[current].append(
                {"pathway_id": first.strip(), "description": str(second).strip(),
                 "indicator": "YES", "is_positive": True}
            )
    missing = sorted(set(IPMN_SECTION_SLUGS) - set(sections))
    if missing:
        raise ValueError(f"{sheet_name} is missing IPMN sections: {missing}")
    written = []
    for section, rows in sections.items():
        out_json = out_dir / ipmn_section_truth_filename(IPMN_SECTION_SLUGS[section])
        payload = {
            "schema_version": "cell_communication_pathway_truth.v1",
            "source_xlsx": moesm_xlsx.as_posix(),
            "sheet_name": sheet_name,
            "section": section,
            "pathway_count": len(rows),
            "positive_count": len(rows),
            "pathways": rows,
        }
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        written.append(out_json)
    return written


def _interaction_terms(row: pd.Series) -> set[str]:
    values = []
    for column in ("ligand", "receptor", "interaction", "pair"):
        if column in row and not pd.isna(row[column]):
            values.append(str(row[column]).upper())
    return set(" ".join(values).replace("_", " ").replace("-", " ").split())


def _keywords_for_interaction(row: pd.Series) -> set[str]:
    terms = _interaction_terms(row)
    joined = " ".join(terms)
    keywords: set[str] = set()
    for markers, rule_keywords in _LR_PATHWAY_RULES:
        if any(marker in joined for marker in markers):
            keywords.update(rule_keywords)
    return keywords


def score_lr_pathway_recovery(
    *,
    cci_csv: Path,
    pathway_truth_json: Path,
    out_json: Path | None = None,
    top_k: int = 20,
) -> dict[str, Any]:
    """Score weak LR-derived pathway recovery against extracted pathway truth.

    This is intentionally conservative: it maps only transparent ligand/receptor
    marker families to pathway-description keywords. It should be treated as
    contract evidence, not as a reproduction of Benchmarking-CCI Pathway_F1.
    """
    cci = pd.read_csv(cci_csv)
    truth = json.loads(pathway_truth_json.read_text(encoding="utf-8"))
    pathways = truth.get("pathways", [])
    if not isinstance(pathways, list):
        raise ValueError("pathway truth JSON must contain a pathways list")

    score_col = "coexpression_score" if "coexpression_score" in cci.columns else None
    if score_col:
        cci = cci.sort_values(score_col, ascending=False)
    selected = cci.head(top_k)
    predicted_keywords: set[str] = set()
    interaction_evidence = []
    for _, row in selected.iterrows():
        keywords = _keywords_for_interaction(row)
        if keywords:
            interaction_evidence.append(
                {
                    "ligand": str(row.get("ligand", "")),
                    "receptor": str(row.get("receptor", "")),
                    "keywords": sorted(keywords),
                }
            )
            predicted_keywords.update(keywords)

    evaluated = []
    tp = fp = fn = 0
    for row in pathways:
        description = str(row.get("description", "")).lower()
        matched_keywords = sorted(keyword for keyword in predicted_keywords if keyword in description)
        predicted_positive = bool(matched_keywords)
        truth_positive = bool(row.get("is_positive"))
        if predicted_positive and truth_positive:
            tp += 1
        elif predicted_positive and not truth_positive:
            fp += 1
        elif not predicted_positive and truth_positive:
            fn += 1
        evaluated.append(
            {
                "pathway_id": row.get("pathway_id"),
                "description": row.get("description"),
                "truth_positive": truth_positive,
                "predicted_positive": predicted_positive,
                "matched_keywords": matched_keywords,
            }
        )

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    payload = {
        "schema_version": CCI_LR_PATHWAY_RECOVERY_SCHEMA_VERSION,
        "evidence_level": "proxy",
        "not_benchmark_pathway_f1": True,
        "cci_csv": cci_csv.as_posix(),
        "pathway_truth_json": pathway_truth_json.as_posix(),
        "top_k": int(top_k),
        "n_interactions_used": int(len(selected)),
        "predicted_keywords": sorted(predicted_keywords),
        "tp": int(tp),
        "fp": int(fp),
        "fn": int(fn),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "interaction_evidence": interaction_evidence,
        "pathway_evidence": evaluated,
        "warnings": [
            "LR keyword mapping is weak contract evidence, not a full Benchmarking-CCI Pathway_F1 reproduction."
        ],
    }
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def build_proxy_pathway_predictions_from_lr(
    *,
    cci_csv: Path,
    pathway_truth_json: Path,
    out_csv: Path,
    out_json: Path | None = None,
    top_k: int = 20,
) -> dict[str, Any]:
    """Convert LR coexpression rows into pathway-level proxy predictions.

    This creates scorer-ready pathway rows while preserving provenance. The
    output is useful for end-to-end metric plumbing, but it is not a replacement
    for a CCI method that natively predicts pathway positives.
    """
    cci = pd.read_csv(cci_csv)
    truth = json.loads(pathway_truth_json.read_text(encoding="utf-8"))
    pathways = truth.get("pathways", [])
    if not isinstance(pathways, list):
        raise ValueError("pathway truth JSON must contain a pathways list")

    score_col = "coexpression_score" if "coexpression_score" in cci.columns else None
    if score_col:
        cci = cci.sort_values(score_col, ascending=False)
    selected = cci.head(top_k)

    keyword_scores: dict[str, float] = {}
    keyword_evidence: dict[str, list[str]] = {}
    for _, row in selected.iterrows():
        keywords = _keywords_for_interaction(row)
        score = float(row.get(score_col, 1.0)) if score_col and not pd.isna(row.get(score_col)) else 1.0
        pair = f"{row.get('ligand', '')}|{row.get('receptor', '')}"
        for keyword in keywords:
            keyword_scores[keyword] = max(score, keyword_scores.get(keyword, 0.0))
            keyword_evidence.setdefault(keyword, []).append(pair)

    rows: list[dict[str, Any]] = []
    for pathway in pathways:
        description = str(pathway.get("description", "")).lower()
        matched_keywords = sorted(keyword for keyword in keyword_scores if keyword in description)
        prediction_score = max((keyword_scores[keyword] for keyword in matched_keywords), default=0.0)
        evidence_pairs = sorted(
            {
                pair
                for keyword in matched_keywords
                for pair in keyword_evidence.get(keyword, [])
            }
        )
        rows.append(
            {
                "pathway_id": pathway.get("pathway_id"),
                "description": pathway.get("description"),
                "predicted_positive": bool(matched_keywords),
                "score": float(prediction_score),
                "matched_keywords": ";".join(matched_keywords),
                "evidence_pairs": ";".join(evidence_pairs),
                "prediction_evidence_level": "proxy_derived_pathway_prediction",
                "not_benchmark_method_output": True,
                "source_cci_csv": cci_csv.as_posix(),
            }
        )

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out_csv, index=False)
    payload = {
        "schema_version": CCI_PROXY_PATHWAY_PREDICTION_SCHEMA_VERSION,
        "evidence_level": "proxy_derived_pathway_prediction",
        "not_benchmark_method_output": True,
        "cci_csv": cci_csv.as_posix(),
        "pathway_truth_json": pathway_truth_json.as_posix(),
        "output_csv": out_csv.as_posix(),
        "top_k": int(top_k),
        "n_interactions_used": int(len(selected)),
        "n_pathway_predictions": int(len(rows)),
        "n_predicted_positive": int(sum(1 for row in rows if row["predicted_positive"])),
        "predicted_keywords": sorted(keyword_scores),
        "warnings": [
            "Pathway predictions are derived from transparent LR keyword rules and are proxy evidence, not native Benchmarking-CCI method output."
        ],
    }
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def build_native_pathway_predictions_from_lr(
    *,
    lr_csv: Path,
    pathway_truth_json: Path,
    out_csv: Path,
    out_json: Path | None = None,
    pvalue_threshold: float = 0.05,
    score_threshold: float | None = None,
    top_k: int | None = None,
    paper_aligned: bool = False,
    dataset_id: str | None = None,
    method_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Convert native CCI LR/pathway rows into scorer-ready pathway predictions.

    This helper is stricter than the proxy builder: it only predicts a pathway
    when the LR table itself provides a pathway id/name/description that can be
    matched to the curated truth universe. If no p-value/q-value column is
    present, the output is kept as bounded native plumbing evidence rather than
    claim-ready benchmark evidence.
    """
    lr = pd.read_csv(lr_csv)
    truth = json.loads(pathway_truth_json.read_text(encoding="utf-8"))
    pathways = truth.get("pathways", [])
    if not isinstance(pathways, list) or not pathways:
        raise ValueError("pathway truth JSON must contain a non-empty pathways list")

    id_col = _first_existing_column(lr, ("pathway_id", "kegg_id", "KEGG_ID", "id", "ID"))
    pathway_col = _first_existing_column(
        lr,
        ("pathway", "Pathway", "pathway_name", "pathway_description", "description", "Description", "name", "Name"),
    )
    pvalue_col = _first_existing_column(
        lr,
        (
            "pathway_qvalue",
            "pathway_q_value",
            "pathway_adj_pvalue",
            "pathway_adj_p_value",
            "pathway_pvalue",
            "pathway_p_value",
            "spatalk_pathway_pvalue",
            "qvalue",
            "q_value",
            "adj_pvalue",
            "adj_p_value",
            "adjusted_pvalue",
            "adjusted_p_value",
            "pvalue",
            "p_value",
            "pval",
        ),
    )
    score_col = _first_existing_column(lr, ("score", "communication_score", "coexpression_score", "rank_score"))
    if id_col is None and pathway_col is None:
        raise ValueError("native LR CSV needs a pathway_id or pathway/name/description column")

    selected = lr.copy()
    selection_rule = "all_native_pathway_rows"
    has_statistical_filter = False
    if pvalue_col is not None:
        pvals = pd.to_numeric(selected[pvalue_col], errors="coerce")
        selected = selected[pvals <= pvalue_threshold].copy()
        selection_rule = f"{pvalue_col}<={pvalue_threshold:g}"
        has_statistical_filter = True
    elif score_col is not None and score_threshold is not None:
        scores = pd.to_numeric(selected[score_col], errors="coerce")
        selected = selected[scores >= score_threshold].copy()
        selection_rule = f"{score_col}>={score_threshold:g}"
    elif score_col is not None and top_k is not None and top_k > 0:
        selected = selected.assign(_native_score=pd.to_numeric(selected[score_col], errors="coerce").fillna(0.0))
        selected = selected.sort_values("_native_score", ascending=False).head(top_k).drop(columns=["_native_score"])
        selection_rule = f"top_k_by_{score_col}:{top_k}"

    dataset_id_present = bool(str(dataset_id or "").strip())
    method_config_present = bool(method_config)
    bounded_method_config = _method_config_is_bounded(method_config or {})
    claim_blockers = []
    if bounded_method_config:
        claim_blockers.append("bounded_method_config")
    benchmark_claim_ready = bool(
        paper_aligned
        and has_statistical_filter
        and dataset_id_present
        and method_config_present
        and not claim_blockers
    )
    prediction_evidence_level = (
        "paper_aligned_native_method_pathway_enrichment"
        if benchmark_claim_ready
        else "native_method_pathway_enrichment"
    )
    not_benchmark_method_output = not benchmark_claim_ready

    rows: list[dict[str, Any]] = []
    for truth_row in pathways:
        matched_evidence = _native_evidence_for_truth_row(
            selected,
            truth_row,
            id_col=id_col,
            pathway_col=pathway_col,
            score_col=score_col,
            pvalue_col=pvalue_col,
        )
        scores = [item["score"] for item in matched_evidence if item.get("score") is not None]
        pvalues = [item["pvalue"] for item in matched_evidence if item.get("pvalue") is not None]
        rows.append(
            {
                "pathway_id": truth_row.get("pathway_id"),
                "description": truth_row.get("description"),
                "predicted_positive": bool(matched_evidence),
                "score": float(max(scores)) if scores else (1.0 if matched_evidence else 0.0),
                "min_pvalue": float(min(pvalues)) if pvalues else None,
                "n_supporting_lr": int(len(matched_evidence)),
                "evidence_interactions": ";".join(
                    sorted(
                        {
                            item.get("interaction_name") or f"{item.get('ligand')}|{item.get('receptor')}"
                            for item in matched_evidence
                        }
                    )
                ),
                "matched_native_pathways": ";".join(
                    sorted({str(item.get("native_pathway", "")) for item in matched_evidence if item.get("native_pathway")})
                ),
                "pathway_match_rules": ";".join(
                    sorted({str(item.get("match_rule", "")) for item in matched_evidence if item.get("match_rule")})
                ),
                "prediction_evidence_level": prediction_evidence_level,
                "paper_aligned": bool(paper_aligned),
                "paper_aligned_dataset_id": dataset_id or "",
                "paper_aligned_method_config_present": bool(method_config_present),
                "not_benchmark_method_output": not_benchmark_method_output,
                "source_lr_csv": lr_csv.as_posix(),
            }
        )

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out_csv, index=False)
    payload = {
        "schema_version": CCI_NATIVE_PATHWAY_PREDICTION_SCHEMA_VERSION,
        "evidence_level": prediction_evidence_level,
        "not_benchmark_method_output": not_benchmark_method_output,
        "benchmark_claim_ready": benchmark_claim_ready,
        "paper_aligned": bool(paper_aligned),
        "dataset_id": dataset_id,
        "method_config": dict(method_config or {}),
        "claim_gate": {
            "paper_aligned": bool(paper_aligned),
            "dataset_id_present": dataset_id_present,
            "method_config_present": method_config_present,
            "has_statistical_filter": bool(has_statistical_filter),
            "bounded_method_config": bool(bounded_method_config),
            "blocked_reasons": claim_blockers,
            "passed": benchmark_claim_ready,
            "required_for_benchmark_claim": [
                "paper_aligned=true",
                "dataset_id is provided",
                "method_config is provided",
                "generic pvalue/qvalue column available and filtered",
                "method config does not contain bounded sampling or diagnostic limits",
            ],
        },
        "lr_csv": lr_csv.as_posix(),
        "pathway_truth_json": pathway_truth_json.as_posix(),
        "output_csv": out_csv.as_posix(),
        "selection_rule": selection_rule,
        "pathway_id_column": id_col,
        "pathway_column": pathway_col,
        "pvalue_column": pvalue_col,
        "score_column": score_col,
        "n_lr_rows": int(len(lr)),
        "n_selected_lr_rows": int(len(selected)),
        "n_pathway_predictions": int(len(rows)),
        "n_predicted_positive": int(sum(1 for row in rows if row["predicted_positive"])),
        "warnings": [
            "Native pathway predictions are matched only from pathway fields present in the LR/method output."
        ]
        + (
            [
                "Method config contains bounded sampling or diagnostic limits; metric is computed but benchmark_claim_ready remains false."
            ]
            if bounded_method_config
            else []
        )
        + (
            [
                "A p-value/q-value column was present, but paper_aligned=false; score this as bounded metric evidence, not claim-ready Benchmarking-CCI performance."
            ]
            if has_statistical_filter and not paper_aligned
            else []
        )
        + (
            [
                "paper_aligned=true was requested, but dataset_id is missing; score this as bounded metric evidence, not claim-ready Benchmarking-CCI performance."
            ]
            if paper_aligned and not dataset_id_present
            else []
        )
        + (
            [
                "paper_aligned=true was requested, but method_config is empty; score this as bounded metric evidence, not claim-ready Benchmarking-CCI performance."
            ]
            if paper_aligned and not method_config_present
            else []
        )
        + (
            [
                "No p-value/q-value filter was available; score this as bounded native plumbing evidence, not claim-ready Benchmarking-CCI performance."
            ]
            if not has_statistical_filter
            else []
        ),
    }
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def _method_config_is_bounded(method_config: dict[str, Any]) -> bool:
    bounded_limit_keys = {
        "max_cells",
        "max_obs",
        "max_genes",
        "max_vars",
        "max_cell_types",
        "max_interactions",
        "max_lr_pairs",
    }
    explicit_bounded_keys = {
        "bounded",
        "is_bounded",
        "bounded_run",
        "diagnostic_bounded",
    }

    def visit(value: Any, *, key: str = "") -> bool:
        key_lower = key.lower()
        if isinstance(value, dict):
            return any(visit(child, key=str(child_key)) for child_key, child in value.items())
        if isinstance(value, list):
            return any(visit(child, key=key) for child in value)
        if key_lower in explicit_bounded_keys and bool(value):
            return True
        is_limit_key = any(
            key_lower == limit_key
            or key_lower.startswith(f"{limit_key}_for_")
            or key_lower.startswith(f"{limit_key}_arg")
            or key_lower.startswith(f"{limit_key}_limit")
            for limit_key in bounded_limit_keys
        )
        if is_limit_key:
            try:
                return float(value) > 0
            except (TypeError, ValueError):
                return False
        return False

    return visit(method_config)


def score_native_lr_topk_stability(
    *,
    lr_csv: Path,
    pathway_truth_json: Path,
    out_csv: Path | None = None,
    out_json: Path | None = None,
    top_k_values: tuple[int, ...] = (5, 10, 20, 40),
    min_presence_fraction: float = 0.75,
) -> dict[str, Any]:
    """Audit score-ranked native LR rows across top-k cutoffs.

    This is a rank-sensitivity/stability layer for score-only native COMMOT
    output. It deliberately does not produce p-values and never makes the
    result benchmark-claim-ready.
    """
    lr = pd.read_csv(lr_csv)
    truth = json.loads(pathway_truth_json.read_text(encoding="utf-8"))
    pathways = truth.get("pathways", [])
    if not isinstance(pathways, list) or not pathways:
        raise ValueError("pathway truth JSON must contain a non-empty pathways list")

    id_col = _first_existing_column(lr, ("pathway_id", "kegg_id", "KEGG_ID", "id", "ID"))
    pathway_col = _first_existing_column(
        lr,
        ("pathway", "Pathway", "pathway_name", "pathway_description", "description", "Description", "name", "Name"),
    )
    score_col = _first_existing_column(lr, ("score", "communication_score", "coexpression_score", "rank_score"))
    if id_col is None and pathway_col is None:
        raise ValueError("native LR CSV needs a pathway_id or pathway/name/description column")
    if score_col is None:
        raise ValueError("native LR CSV needs a score column for top-k stability")

    cleaned_top_k = tuple(sorted({int(value) for value in top_k_values if int(value) > 0}))
    if not cleaned_top_k:
        raise ValueError("top_k_values must contain at least one positive integer")
    if not 0.0 <= min_presence_fraction <= 1.0:
        raise ValueError("min_presence_fraction must be between 0 and 1")

    ranked = lr.copy()
    ranked["_native_score"] = pd.to_numeric(ranked[score_col], errors="coerce").fillna(0.0)
    ranked = ranked.sort_values("_native_score", ascending=False).reset_index(drop=True)
    ranked["_native_rank"] = [idx + 1 for idx in range(len(ranked))]
    max_requested_k = max(cleaned_top_k)

    rows: list[dict[str, Any]] = []
    stable_positive_count = 0
    stable_true_positive_count = 0
    for truth_row in pathways:
        selected_values = []
        evidence_by_k: dict[int, list[dict[str, Any]]] = {}
        for top_k in cleaned_top_k:
            selected = ranked.head(top_k)
            evidence = _native_evidence_for_truth_row(
                selected,
                truth_row,
                id_col=id_col,
                pathway_col=pathway_col,
                score_col=score_col,
            )
            if evidence:
                selected_values.append(top_k)
                evidence_by_k[top_k] = evidence

        presence_fraction = len(selected_values) / len(cleaned_top_k)
        stable_positive = presence_fraction >= min_presence_fraction
        truth_positive = bool(truth_row.get("is_positive"))
        if stable_positive:
            stable_positive_count += 1
            if truth_positive:
                stable_true_positive_count += 1
        final_evidence = evidence_by_k.get(max(selected_values), []) if selected_values else []
        evidence_pairs = sorted(
            {
                item.get("interaction_name") or f"{item.get('ligand')}|{item.get('receptor')}"
                for item in final_evidence
            }
        )
        matched_native_pathways = sorted(
            {str(item.get("native_pathway", "")) for item in final_evidence if item.get("native_pathway")}
        )
        max_score = max((item["score"] for item in final_evidence if item.get("score") is not None), default=0.0)
        first_seen = min(selected_values) if selected_values else None
        rows.append(
            {
                "pathway_id": truth_row.get("pathway_id"),
                "description": truth_row.get("description"),
                "truth_positive": truth_positive,
                "stable_positive": bool(stable_positive),
                "topk_presence_fraction": float(presence_fraction),
                "first_seen_top_k": first_seen,
                "selected_top_k_values": ";".join(str(value) for value in selected_values),
                "max_score_at_largest_selected_top_k": float(max_score),
                "n_supporting_lr_at_largest_selected_top_k": int(len(final_evidence)),
                "evidence_interactions": ";".join(evidence_pairs),
                "matched_native_pathways": ";".join(matched_native_pathways),
                "prediction_evidence_level": "native_score_topk_stability",
                "not_benchmark_method_output": True,
                "source_lr_csv": lr_csv.as_posix(),
            }
        )

    stable_truth_denominator = sum(1 for row in pathways if row.get("is_positive"))
    stable_positive_truth_recall = (
        stable_true_positive_count / stable_truth_denominator if stable_truth_denominator else 0.0
    )
    def _stable_key(row: dict[str, Any]) -> tuple[str, str]:
        return (
            str(row.get("pathway_id") or "").strip().lower(),
            _normalize_pathway_text(str(row.get("description") or "")),
        )

    stable_unique = {
        _stable_key(row)
        for row in rows
        if row["stable_positive"]
    }
    stable_true_unique = {
        _stable_key(row)
        for row in rows
        if row["stable_positive"] and row["truth_positive"]
    }
    positive_truth_unique = {
        (
            str(row.get("pathway_id") or "").strip().lower(),
            _normalize_pathway_text(str(row.get("description") or "")),
        )
        for row in pathways
        if row.get("is_positive")
    }
    stable_unique_lookup: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        if row["stable_positive"]:
            stable_unique_lookup.setdefault(
                _stable_key(row),
                {"pathway_id": row["pathway_id"], "description": row["description"]},
            )
    stable_positive_unique_truth_recall = (
        len(stable_true_unique) / len(positive_truth_unique) if positive_truth_unique else 0.0
    )
    if out_csv is not None:
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_csv(out_csv, index=False)
    payload = {
        "schema_version": CCI_NATIVE_TOPK_STABILITY_SCHEMA_VERSION,
        "evidence_level": "native_score_topk_stability",
        "not_significance_test": True,
        "not_benchmark_method_output": True,
        "benchmark_claim_ready": False,
        "lr_csv": lr_csv.as_posix(),
        "pathway_truth_json": pathway_truth_json.as_posix(),
        "output_csv": out_csv.as_posix() if out_csv is not None else None,
        "truth_sheet_name": truth.get("sheet_name"),
        "top_k_values": [int(value) for value in cleaned_top_k],
        "min_presence_fraction": float(min_presence_fraction),
        "selection_rule": f"score_topk_grid:{','.join(str(value) for value in cleaned_top_k)}",
        "pathway_id_column": id_col,
        "pathway_column": pathway_col,
        "score_column": score_col,
        "n_lr_rows": int(len(lr)),
        "n_pathway_rows": int(len(rows)),
        "n_stable_positive": int(stable_positive_count),
        "n_stable_true_positive": int(stable_true_positive_count),
        "stable_positive_truth_recall": float(stable_positive_truth_recall),
        "n_stable_positive_unique_pathways": int(len(stable_unique)),
        "n_stable_true_positive_unique_pathways": int(len(stable_true_unique)),
        "stable_positive_unique_truth_recall": float(stable_positive_unique_truth_recall),
        "stable_positive_pathways": [
            {"pathway_id": row["pathway_id"], "description": row["description"]}
            for row in rows
            if row["stable_positive"]
        ],
        "stable_positive_unique_pathways": sorted(
            stable_unique_lookup.values(),
            key=lambda item: (str(item.get("pathway_id") or ""), str(item.get("description") or "")),
        ),
        "warnings": [
            "Top-k stability is a bounded score-rank sensitivity audit, not a COMMOT permutation/significance test.",
            "Because the LR output has no p-value/q-value layer, benchmark_claim_ready remains false.",
        ],
    }
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def score_pathway_f1(
    *,
    prediction_csv: Path,
    pathway_truth_json: Path,
    out_json: Path | None = None,
    score_threshold: float | None = None,
) -> dict[str, Any]:
    """Score pathway-level binary predictions against Benchmarking-CCI truth.

    This is the metric contract needed for direct comparison with the paper
    pathway F1 tables. It intentionally requires pathway-level predictions and
    does not infer pathways from ligand/receptor coexpression rows.
    """
    predictions = pd.read_csv(prediction_csv)
    truth = json.loads(pathway_truth_json.read_text(encoding="utf-8"))
    truth_rows = truth.get("pathways", [])
    if not isinstance(truth_rows, list):
        raise ValueError("pathway truth JSON must contain a pathways list")
    if not truth_rows:
        raise ValueError("pathway truth JSON has no pathway rows")

    id_col = _first_existing_column(predictions, ("pathway_id", "id", "ID", "kegg_id", "KEGG_ID"))
    desc_col = _first_existing_column(
        predictions,
        ("description", "Description", "pathway", "Pathway", "pathway_name", "name", "Name"),
    )
    pred_col = _first_existing_column(
        predictions,
        ("predicted_positive", "is_positive", "positive", "prediction", "predicted", "call"),
    )
    score_col = _first_existing_column(predictions, ("score", "probability", "p", "weight", "rank_score"))
    if id_col is None and desc_col is None:
        raise ValueError("prediction CSV needs a pathway_id or pathway description/name column")
    if pred_col is None and score_col is None:
        raise ValueError("prediction CSV needs a binary prediction column or score column")
    prediction_evidence_level = _prediction_evidence_level(predictions)
    not_benchmark_method_output = _column_any_true(predictions, "not_benchmark_method_output")
    paper_aligned_input = _column_all_true(predictions, "paper_aligned")
    dataset_id_present = _column_all_nonempty(predictions, "paper_aligned_dataset_id")
    method_config_present = _column_all_true(predictions, "paper_aligned_method_config_present")
    benchmark_claim_ready = bool(
        paper_aligned_input
        and dataset_id_present
        and method_config_present
        and not not_benchmark_method_output
    )

    pred_lookup: dict[tuple[str, str], dict[str, Any]] = {}
    for _, row in predictions.iterrows():
        keys = _prediction_keys(row, id_col=id_col, desc_col=desc_col)
        if not keys:
            continue
        predicted_positive = _row_predicted_positive(
            row,
            pred_col=pred_col,
            score_col=score_col,
            score_threshold=score_threshold,
        )
        score_value = None
        if score_col is not None and not pd.isna(row.get(score_col)):
            score_value = float(row.get(score_col))
        record = {
            "predicted_positive": predicted_positive,
            "score": score_value,
            "source_row": int(row.name) if isinstance(row.name, int) else str(row.name),
        }
        for key in keys:
            pred_lookup[key] = record

    # Benchmarking-CCI (Genome Biol 2026, Evaluation metrics eq. 1): a false positive is a
    # predicted pathway that lacks literature support. Rows the table marks uncertain
    # (Unknown / Not Directly) count neither way; a predicted pathway the table does not
    # list at all lacks support too, so it is a false positive. Counting only the table's
    # own negative rows left IPMN (Table S1 lists supported pathways only) at precision 1.0.
    # See docs/tier2/prereg/cci_scorer_alignment_20260923.md.
    evaluated = []
    tp = fp = fn = tn = 0
    matched_records: set[int] = set()
    for truth_row in truth_rows:
        keys = _truth_keys(truth_row)
        prediction = next((pred_lookup[key] for key in keys if key in pred_lookup), None)
        if prediction is not None:
            matched_records.add(id(prediction))
        predicted_positive = bool(prediction["predicted_positive"]) if prediction else False
        truth_positive = bool(truth_row.get("is_positive"))
        uncertain = (not truth_positive) and _truth_row_uncertain(truth_row)
        if predicted_positive and truth_positive:
            tp += 1
        elif predicted_positive and not uncertain:
            fp += 1
        elif not predicted_positive and truth_positive:
            fn += 1
        elif not predicted_positive:
            tn += 1
        evaluated.append(
            {
                "pathway_id": truth_row.get("pathway_id"),
                "description": truth_row.get("description"),
                "truth_positive": truth_positive,
                "truth_uncertain": uncertain,
                "predicted_positive": predicted_positive,
                "matched": prediction is not None,
                "score": prediction.get("score") if prediction else None,
            }
        )
    unique_records = {id(record): record for record in pred_lookup.values()}
    fp_unlisted = sum(
        1
        for key, record in unique_records.items()
        if record["predicted_positive"] and key not in matched_records
    )
    fp += fp_unlisted

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    payload = {
        "schema_version": CCI_PATHWAY_F1_SCHEMA_VERSION,
        "evidence_level": "benchmark_pathway_f1",
        "not_lr_proxy": True,
        "prediction_evidence_level": prediction_evidence_level,
        "paper_aligned": bool(paper_aligned_input),
        "not_benchmark_method_output": not_benchmark_method_output,
        "benchmark_claim_ready": benchmark_claim_ready,
        "claim_gate": {
            "paper_aligned_input": bool(paper_aligned_input),
            "dataset_id_present": bool(dataset_id_present),
            "method_config_present": bool(method_config_present),
            "not_benchmark_method_output": bool(not_benchmark_method_output),
            "passed": benchmark_claim_ready,
            "required_for_benchmark_claim": [
                "prediction CSV includes paper_aligned=true for every scored row",
                "prediction CSV includes paper_aligned_dataset_id for every scored row",
                "prediction CSV includes paper_aligned_method_config_present=true for every scored row",
                "prediction CSV is not marked as proxy or not_benchmark_method_output",
            ],
        },
        "prediction_csv": prediction_csv.as_posix(),
        "pathway_truth_json": pathway_truth_json.as_posix(),
        "truth_sheet_name": truth.get("sheet_name"),
        "n_truth_pathways": int(len(truth_rows)),
        "n_predictions": int(len(predictions)),
        "n_matched_truth_pathways": int(sum(1 for row in evaluated if row["matched"])),
        "tp": int(tp),
        "fp": int(fp),
        "fp_unlisted": int(fp_unlisted),
        "fn": int(fn),
        "tn": int(tn),
        "fp_rule": "predicted pathways without literature support, unlisted ones included; "
                   "rows marked Unknown / Not Directly excluded (prereg cci_scorer_alignment_20260923)",
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "score_threshold": score_threshold,
        "matched_by": {
            "pathway_id_column": id_col,
            "description_column": desc_col,
            "prediction_column": pred_col,
            "score_column": score_col,
        },
        "pathway_evidence": evaluated,
        "warnings": [
            "This is pathway-level binary F1 scoring against extracted Benchmarking-CCI truth; it is not the LR coexpression proxy scorer."
        ]
        + (
            [
                "Prediction CSV is marked as proxy-derived or not native benchmark method output; use this as plumbing evidence, not a leaderboard claim."
            ]
            if not_benchmark_method_output
            else []
        )
        + (
            [
                "Prediction CSV is not explicitly marked paper_aligned=true for every scored row; metric is computed but benchmark_claim_ready remains false."
            ]
            if not paper_aligned_input
            else []
        )
        + (
            [
                "Prediction CSV does not include paper_aligned_dataset_id for every scored row; metric is computed but benchmark_claim_ready remains false."
            ]
            if paper_aligned_input and not dataset_id_present
            else []
        )
        + (
            [
                "Prediction CSV does not include paper_aligned_method_config_present=true for every scored row; metric is computed but benchmark_claim_ready remains false."
            ]
            if paper_aligned_input and not method_config_present
            else []
        ),
    }
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def _first_existing_column(frame: pd.DataFrame, candidates: tuple[str, ...]) -> str | None:
    for column in candidates:
        if column in frame.columns:
            return column
    return None


def _normalize_pathway_id(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip().lower()
    return text or None


def _normalize_pathway_text(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip().lower()
    text = " ".join(text.replace("-", " ").replace("_", " ").split())
    return text or None


def _prediction_keys(row: pd.Series, *, id_col: str | None, desc_col: str | None) -> list[tuple[str, str]]:
    keys: list[tuple[str, str]] = []
    if id_col is not None:
        value = _normalize_pathway_id(row.get(id_col))
        if value:
            keys.append(("id", value))
    if desc_col is not None:
        value = _normalize_pathway_text(row.get(desc_col))
        if value:
            keys.append(("description", value))
    return keys


_UNCERTAIN_INDICATORS = {"unknown", "unkown", "not directly", "not_directly", "uncertain"}


def _truth_row_uncertain(row: dict[str, Any]) -> bool:
    return str(row.get("indicator") or "").strip().lower() in _UNCERTAIN_INDICATORS


def _truth_keys(row: dict[str, Any]) -> list[tuple[str, str]]:
    keys: list[tuple[str, str]] = []
    pathway_id = _normalize_pathway_id(row.get("pathway_id"))
    description = _normalize_pathway_text(row.get("description"))
    if pathway_id:
        keys.append(("id", pathway_id))
    if description:
        keys.append(("description", description))
    return keys


def _row_predicted_positive(
    row: pd.Series,
    *,
    pred_col: str | None,
    score_col: str | None,
    score_threshold: float | None,
) -> bool:
    if pred_col is not None:
        value = row.get(pred_col)
        if isinstance(value, str):
            return value.strip().lower() in {"1", "yes", "y", "true", "t", "positive", "pos"}
        if pd.isna(value):
            return False
        return bool(value)
    if score_col is None:
        return False
    value = pd.to_numeric(pd.Series([row.get(score_col)]), errors="coerce").iloc[0]
    if pd.isna(value):
        return False
    threshold = 0.0 if score_threshold is None else score_threshold
    return bool(float(value) >= threshold)


def _truthy(value: Any) -> bool:
    if value is None or pd.isna(value):
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"1", "yes", "y", "true", "t", "positive", "pos"}


def _column_any_true(frame: pd.DataFrame, column: str) -> bool:
    return bool(column in frame.columns and any(_truthy(value) for value in frame[column].tolist()))


def _column_all_true(frame: pd.DataFrame, column: str) -> bool:
    return bool(column in frame.columns and not frame.empty and all(_truthy(value) for value in frame[column].tolist()))


def _column_all_nonempty(frame: pd.DataFrame, column: str) -> bool:
    if column not in frame.columns or frame.empty:
        return False
    return all(value is not None and not pd.isna(value) and bool(str(value).strip()) for value in frame[column].tolist())


def _prediction_evidence_level(frame: pd.DataFrame) -> str | None:
    if "prediction_evidence_level" not in frame.columns or frame.empty:
        return None
    values = [
        str(value)
        for value in frame["prediction_evidence_level"].dropna().unique().tolist()
        if str(value).strip()
    ]
    if not values:
        return None
    return values[0] if len(values) == 1 else "mixed:" + ",".join(sorted(values))


def _native_evidence_for_truth_row(
    selected: pd.DataFrame,
    truth_row: dict[str, Any],
    *,
    id_col: str | None,
    pathway_col: str | None,
    score_col: str | None,
    pvalue_col: str | None = None,
) -> list[dict[str, Any]]:
    matched_evidence = []
    truth_keys = set(_truth_keys(truth_row))
    truth_text = _normalize_pathway_text(truth_row.get("description")) or ""
    for _, row in selected.iterrows():
        row_keys = set(_prediction_keys(row, id_col=id_col, desc_col=pathway_col))
        native_text = _normalize_pathway_text(row.get(pathway_col)) if pathway_col else ""
        exact_match = bool(row_keys & truth_keys)
        alias_match = False
        keyword_match = False
        match_rule = "exact_pathway_key" if exact_match else ""
        if not exact_match and pathway_col is not None and native_text:
            match_rule = _native_pathway_text_match_rule(native_text, truth_text) or ""
            alias_match = bool(match_rule)
        if not exact_match and not alias_match and truth_text:
            # Paper-aligned LR-family -> pathway crosswalk. Benchmarking-CCI's pathway truth
            # includes downstream/intracellular KEGG pathways (Cytokine-receptor, MAPK, PI3K-Akt,
            # HIF-1) that an LR method can only credit via its upstream receptor families. We reuse
            # the curated _LR_PATHWAY_RULES (CXCL/CCL -> cytokine, EGF/EGFR -> mapk/pi3k, VEGF -> hif,
            # ...) so the native COMMOT/SpaCCI path scores pathways the way the benchmark does --
            # the same crosswalk the proxy path already used. Without this the native path only
            # matched literal CellChatDB pathway names and missed ~half the truth (recall floor).
            rule_kw = sorted(k for k in _keywords_for_interaction(row) if k and k in truth_text)
            if rule_kw:
                keyword_match = True
                match_rule = "lr_family_rule:" + ",".join(rule_kw)
        if not exact_match and not alias_match and not keyword_match:
            continue
        score_value = None
        if score_col is not None and not pd.isna(row.get(score_col)):
            score_value = float(pd.to_numeric(pd.Series([row.get(score_col)]), errors="coerce").fillna(0.0).iloc[0])
        pvalue_value = None
        if pvalue_col is not None and not pd.isna(row.get(pvalue_col)):
            pvalue_value = float(pd.to_numeric(pd.Series([row.get(pvalue_col)]), errors="coerce").iloc[0])
        matched_evidence.append(
            {
                "ligand": str(row.get("ligand", row.get("Ligand", ""))),
                "receptor": str(row.get("receptor", row.get("Receptor", ""))),
                "interaction_name": str(row.get("interaction_name", row.get("interaction", row.get("pair", "")))),
                "native_pathway": str(row.get(pathway_col, "")) if pathway_col else "",
                "score": score_value,
                "pvalue": pvalue_value,
                "rank": int(row.get("_native_rank", 0)) if not pd.isna(row.get("_native_rank", None)) else None,
                "match_rule": match_rule,
            }
        )
    return matched_evidence


def _native_pathway_text_matches(native_text: str, truth_text: str) -> bool:
    return bool(_native_pathway_text_match_rule(native_text, truth_text))


def _native_pathway_text_match_rule(native_text: str, truth_text: str) -> str | None:
    if not native_text or not truth_text:
        return None
    aliases = {
        "tgfb": ("tgf beta", "tgf"),
        "tgf beta": ("tgfb", "tgf"),
        "egf": ("egfr", "erbb"),
        "egfr": ("egf", "erbb"),
        "vegf": ("hif", "angiogenesis"),
        "ecm": ("matrix", "focal adhesion"),
        "signaling by gaba": ("gabaergic synapse",),
        "signaling by glutamate": ("glutamatergic synapse",),
        "signaling by wnt": ("wnt signaling",),
        "signaling by fibronectin": ("ecm receptor interaction", "focal adhesion"),
        "adhesion by l1cam": ("cell adhesion molecules",),
        "signaling by ephrin": ("axon guidance",),
        "signaling by semaphorin": ("axon guidance",),
    }
    compact_native = native_text.replace(" ", "")
    compact_truth = truth_text.replace(" ", "")
    if compact_native and (compact_native in compact_truth or compact_truth in compact_native):
        if _native_pathway_text_containment_blocked(native_text, truth_text):
            return None
        return "text_containment" if len(compact_native) >= 3 and len(compact_truth) >= 3 else None
    for left, right_values in aliases.items():
        left_norm = left.replace(" ", "")
        if left_norm in compact_native and any(value.replace(" ", "") in compact_truth for value in right_values):
            return f"alias:{left}"
    return None


def _native_pathway_text_containment_blocked(native_text: str, truth_text: str) -> bool:
    """Block containment matches for distinct KEGG/Reactome pathway labels."""
    generic_terms = {"signaling pathways"}
    if native_text in generic_terms or truth_text in generic_terms:
        return True
    small_cell = "small cell lung cancer"
    non_small_cell = "non small cell lung cancer"
    labels = {native_text, truth_text}
    return small_cell in labels and non_small_cell in labels


# ── R2-D: paper-aligned pathway-F1 via KEGG enrichment (Benchmarking-CCI, Genome Biology 2026) ──
# The paper scores real-data pathway-F1 by KEGG pathway-ENRICHMENT of each tool's detected
# interactions vs a fixed KEGG silver-standard universe (Table S1-S3), NOT by matching the tool's
# own (CellChat) pathway names to the truth names. Matching the tool's CellChat names to KEGG truth
# gave F1=0 even when the engine had genuinely recovered; KEGG-enriching the LR genes recovers it
# (mosta 0 -> ~0.46, paper SpaCCI 0.52). Reconciles vocab by KEGG number (human hsaNNNNN == mouse
# mmuNNNNN). Reuses score_pathway_f1 for the proven TP/FP/FN/precision/recall/F1 over the universe.

def _extract_lr_genes(cci_df: pd.DataFrame, *, uppercase: bool = True) -> list[str]:
    """Unique ligand+receptor gene symbols from a CCI interaction table (complexes split).

    Symbol columns win when present: CellChat databases put complex names (TGFbR1_R2) in the
    ligand/receptor columns, which would split into non-genes.
    """
    genes: set[str] = set()
    columns: list[str] = []
    for side in ("ligand", "receptor"):
        symbol_cols = [c for c in (f"{side}_symbol", f"{side}.symbol") if c in cci_df.columns]
        name_cols = [c for c in (side, side.capitalize(), f"{side}_complex") if c in cci_df.columns]
        columns.extend(symbol_cols or name_cols)
    for col in columns:
        if col in cci_df.columns:
            for value in cci_df[col].dropna():
                for gene in re.split(r"[+_|&,/ ]+", str(value)):
                    gene = gene.strip()
                    if gene and gene.lower() != "nan":
                        genes.add(gene.upper() if uppercase else gene)
    return sorted(genes)


def _kegg_number(text: Any) -> str | None:
    """Extract the 5-digit KEGG pathway number (hsa04330 / mmu04330 / '...hsa04330' -> '04330')."""
    match = re.search(r"(\d{5})", str(text))
    return match.group(1) if match else None


def _kegg_predictions_from_enriched(enriched_terms, truth_pathways) -> list[dict[str, Any]]:
    """Scorer-ready prediction rows for every enriched KEGG pathway.

    Truth pathways are marked predicted_positive iff their KEGG number was enriched (matching
    by number reconciles species: enriched human hsaNNNNN marks the mouse truth mmuNNNNN).
    Enriched pathways the truth table does not list are appended as positive predictions:
    they were predicted and lack literature support, which is a false positive by the
    paper's definition. Returning only the truth universe dropped them before scoring and
    kept IPMN (Table S1 lists supported pathways only) at precision 1.0.
    """
    enriched_nums = {_kegg_number(term) for term in enriched_terms}
    enriched_nums.discard(None)
    rows: list[dict[str, Any]] = []
    truth_nums: set[str] = set()
    for pathway in truth_pathways:
        num = _kegg_number(pathway.get("pathway_id") or pathway.get("description") or "")
        if num:
            truth_nums.add(num)
        rows.append({
            "pathway_id": pathway.get("pathway_id"),
            "description": pathway.get("description"),
            "predicted_positive": bool(num and num in enriched_nums),
        })
    for term in sorted(str(t) for t in enriched_terms):
        num = _kegg_number(term)
        if num and num not in truth_nums:
            truth_nums.add(num)          # one row per KEGG number
            rows.append({"pathway_id": f"kegg{num}", "description": term, "predicted_positive": True})
    return rows


def score_cci_pathway_f1_via_kegg_enrichment(
    *,
    cci_csv: Path | None = None,
    pathway_truth_json: Path,
    kegg_gmt: Path,
    cci_rows: pd.DataFrame | None = None,
    background_genes: Any = None,
    out_json: Path | None = None,
    out_pred_csv: Path | None = None,
    adj_pvalue: float = 0.05,
    background_size: int = 20000,
    dataset_id: str | None = None,
    method_config_present: bool = False,
) -> dict[str, Any]:
    """Paper-aligned real-data CCI pathway-F1 (Benchmarking-CCI): KEGG-enrich the tool's detected
    LR genes, then score the enriched KEGG pathways against the silver-standard truth via the
    existing pathway-F1 scorer. Returns the score_pathway_f1 payload + enrichment provenance.

    The scoring *method* is paper-aligned, so prediction rows are marked paper_aligned=True. The
    benchmark_claim_ready gate stays False until the caller also asserts the upstream CCI method
    ran with paper config (``method_config_present=True``) and supplies a ``dataset_id`` — so a
    bare diagnostic run computes the metric without over-claiming a leaderboard result.
    """
    import os
    import tempfile

    import gseapy as gp

    # Paper (Methods, Pathway enrichment): input = LR genes of the pairs meeting the method's
    # significance threshold; background = every LR gene the method evaluated on the dataset.
    # See docs/tier2/prereg/cci_enrichment_alignment_20260923.md.
    cci = cci_rows if cci_rows is not None else pd.read_csv(cci_csv)
    if "significant" in cci.columns:
        cci = cci[cci["significant"].astype(str).str.strip().str.lower().isin({"true", "1", "1.0"})]
    genes = _extract_lr_genes(cci, uppercase=True)
    background: Any = background_size
    if background_genes is not None:
        background = {str(g).upper() for g in background_genes}
    truth = json.loads(Path(pathway_truth_json).read_text(encoding="utf-8"))
    truth_pathways = truth.get("pathways", [])
    if not isinstance(truth_pathways, list) or not truth_pathways:
        raise ValueError("pathway truth JSON must contain a non-empty pathways list")

    enriched_terms: list[str] = []
    if genes:
        results = gp.enrichr(
            gene_list=genes, gene_sets=str(kegg_gmt), outdir=None, background=background
        ).results
        if results is not None and not results.empty:
            sig = results[pd.to_numeric(results["Adjusted P-value"], errors="coerce") < adj_pvalue]
            enriched_terms = [str(t) for t in sig["Term"].tolist()]

    preds = _kegg_predictions_from_enriched(enriched_terms, truth_pathways)
    pred_frame = pd.DataFrame(preds)
    # honesty-gate provenance: method is paper-aligned; leaderboard claim needs dataset+config too
    pred_frame["paper_aligned"] = True
    pred_frame["paper_aligned_dataset_id"] = dataset_id or ""
    pred_frame["paper_aligned_method_config_present"] = bool(method_config_present)
    if out_pred_csv:
        pred_csv = Path(out_pred_csv)
    else:
        fd, tmp_name = tempfile.mkstemp(suffix="_kegg_pred.csv")
        os.close(fd)  # mkstemp opens the file; close the descriptor before pandas reopens by path
        pred_csv = Path(tmp_name)
    pred_frame.to_csv(pred_csv, index=False)

    payload = score_pathway_f1(
        prediction_csv=pred_csv, pathway_truth_json=Path(pathway_truth_json), out_json=out_json
    )
    payload["scoring_method"] = "kegg_enrichment_pathway_f1"
    payload["evidence_level"] = "paper_aligned_kegg_enrichment_pathway_f1"
    payload["n_lr_genes"] = len(genes)
    payload["n_significant_pairs"] = int(len(cci))
    payload["enrichment_background"] = (
        "evaluated_lr_genes" if isinstance(background, set) else f"genome_{background_size}"
    )
    payload["n_background_genes"] = len(background) if isinstance(background, set) else int(background_size)
    payload["n_enriched_kegg_pathways"] = len(enriched_terms)
    payload["kegg_gmt"] = str(kegg_gmt)
    payload["dataset_id"] = dataset_id
    if out_json is not None:
        out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload
