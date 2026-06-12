"""Nicheformer baseline runner.

Env: nicheformer_env (torch >=2.5.1, numpy==1.26.4, py3.10)

Nicheformer is a transformer-based foundation model. It needs pretrained
weights and a gene space aligned to the provided model means. This runner must
not silently replace Nicheformer with PCA or another proxy method: missing
runtime resources are reported as blockers so Agent evidence remains honest.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ensure_log_normalized, runner_main


NICHEFORMER_ROOT = Path(__file__).resolve().parents[1] / "tools_src" / "nicheformer-main"
DEFAULT_CHECKPOINT = NICHEFORMER_ROOT / "data" / "pretrained_models" / "nicheformer.ckpt"
DEFAULT_MEAN = NICHEFORMER_ROOT / "data" / "model_means" / "model.h5ad"
MENDELEY_WEIGHTS_URL = "https://data.mendeley.com/preview/87gm9hrgm8?a=d95a6dde-e054-4245-a7eb-0522d6ea7dff"
CHECKPOINT_GLOB = "*.ckpt"


def _dedupe_paths(paths: list[Path]) -> list[Path]:
    seen: set[str] = set()
    deduped: list[Path] = []
    for path in paths:
        key = path.expanduser().as_posix()
        if key not in seen:
            seen.add(key)
            deduped.append(path.expanduser())
    return deduped


def _checkpoint_candidates() -> list[Path]:
    """Return explicit Nicheformer checkpoint candidates without using proxies."""
    override = os.environ.get("SE_NICHEFORMER_CHECKPOINT")
    if override:
        override_path = Path(override).expanduser()
        if override_path.is_dir():
            return _dedupe_paths(
                [override_path / DEFAULT_CHECKPOINT.name]
                + sorted(override_path.glob(CHECKPOINT_GLOB))
            )
        return [override_path]

    candidates = [DEFAULT_CHECKPOINT]
    checkpoint_dir = DEFAULT_CHECKPOINT.parent
    if checkpoint_dir.exists():
        candidates.extend(sorted(checkpoint_dir.glob(CHECKPOINT_GLOB)))
    return _dedupe_paths(candidates)


def _checkpoint_path() -> Path:
    candidates = _checkpoint_candidates()
    existing = [candidate for candidate in candidates if candidate.is_file()]
    if len(existing) == 1:
        return existing[0]
    preferred = [candidate for candidate in existing if candidate.name == DEFAULT_CHECKPOINT.name]
    if len(preferred) == 1:
        return preferred[0]
    return Path(os.environ.get("SE_NICHEFORMER_CHECKPOINT") or DEFAULT_CHECKPOINT).expanduser()


def _require_checkpoint() -> Path:
    candidates = _checkpoint_candidates()
    existing = [candidate for candidate in candidates if candidate.is_file()]
    preferred = [candidate for candidate in existing if candidate.name == DEFAULT_CHECKPOINT.name]
    if len(preferred) == 1:
        return preferred[0]
    if len(existing) == 1:
        return existing[0]
    checked = ", ".join(candidate.as_posix() for candidate in candidates)
    if len(existing) > 1:
        raise FileNotFoundError(
            "multiple Nicheformer checkpoint candidates were found. Set "
            f"SE_NICHEFORMER_CHECKPOINT to the exact checkpoint file. Candidates checked: {checked}."
        )
    raise FileNotFoundError(
        "missing Nicheformer checkpoint. Set SE_NICHEFORMER_CHECKPOINT to the checkpoint "
        f"file or directory, or place nicheformer.ckpt at {DEFAULT_CHECKPOINT}. "
        f"Candidates checked: {checked}. Download the published weights from {MENDELEY_WEIGHTS_URL}."
    )


def _load_model_gene_space() -> tuple[list[str], object]:
    import anndata as ad
    import numpy as np

    if not DEFAULT_MEAN.exists():
        raise FileNotFoundError(f"missing Nicheformer model mean/vocabulary h5ad: {DEFAULT_MEAN}")
    model_mean = ad.read_h5ad(DEFAULT_MEAN)
    if model_mean.n_obs != 1:
        raise ValueError(f"Nicheformer model mean h5ad must contain one observation, got {model_mean.n_obs}")
    mean = np.asarray(model_mean.X).reshape(-1)
    return [str(gene) for gene in model_mean.var_names], mean


def _align_to_model_gene_space(adata, model_genes: list[str]):
    import numpy as np
    import pandas as pd
    from scipy import sparse

    var_names = pd.Index(adata.var_names.astype(str))
    model_index = pd.Index(model_genes)
    matched = model_index.intersection(var_names)
    if len(matched) < 100:
        raise ValueError(
            "Nicheformer input gene space is not aligned to the pretrained vocabulary: "
            f"{len(matched)} of {len(model_genes)} model genes matched. Use an h5ad with Ensembl "
            "gene IDs matching baselines/tools_src/nicheformer-main/data/model_means/model.h5ad."
        )

    source_positions = var_names.get_indexer(matched)
    target_positions = model_index.get_indexer(matched)
    source = adata.X[:, source_positions]
    if sparse.issparse(source):
        source = source.toarray()
    aligned = np.zeros((adata.n_obs, len(model_genes)), dtype=np.float32)
    aligned[:, target_positions] = np.asarray(source, dtype=np.float32)
    return aligned


def run(adata, n_clusters: int, seed: int):
    import pandas as pd
    import torch
    from sklearn.cluster import KMeans
    from torch.utils.data import DataLoader

    ensure_log_normalized(adata)
    checkpoint = _require_checkpoint()
    model_genes, technology_mean = _load_model_gene_space()
    aligned = _align_to_model_gene_space(adata, model_genes)

    sys.path.insert(0, str(NICHEFORMER_ROOT / "src"))
    from nicheformer.data.dataset import tokenize_data
    from nicheformer.models import Nicheformer

    tokens = tokenize_data(aligned, technology_mean.copy())
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = Nicheformer.load_from_checkpoint(checkpoint_path=checkpoint.as_posix()).to(device)
    model.eval()

    loader = DataLoader(torch.tensor(tokens, dtype=torch.int32), batch_size=32, shuffle=False)
    embeddings = []
    with torch.no_grad():
        for batch_x in loader:
            batch = {"X": batch_x.to(device)}
            embeddings.append(model.get_embeddings(batch).detach().cpu())
    emb = torch.cat(embeddings, dim=0).numpy()
    km = KMeans(n_clusters=n_clusters, n_init=20, random_state=seed).fit(emb)
    adata.obsm["X_nicheformer"] = emb
    adata.obs["nicheformer_domains"] = pd.Series(
        km.labels_.astype(str), index=adata.obs_names,
    ).astype("category")
    return "nicheformer_domains", f"Nicheformer(load_from_checkpoint)+KMeans(k={n_clusters})"


if __name__ == "__main__":
    runner_main("nicheformer", run)
