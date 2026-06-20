"""Build an h5ad for an her2st sample from the SVG_Benchmarking her2st zip.

her2st (Andersson et al. 2021, HER2+ breast tumor) ships per-sample gzipped count
TSVs (spots x genes, spot id = "<array_x>x<array_y>") + pathologist label TSVs
(array x,y + `label`). This builds AnnData(X=counts, obs.label, obsm.spatial) so the
sample can be registered in run_agent DATASETS as a plain h5ad_direct dataset and run
through --core8-pipeline -> SVG real-data downstream clustering ARI (benchmark #4).

Usage:  python scripts/build_her2st_h5ad.py [SAMPLE]   (default F1; largest are F1/H1/E1)
Output: data/datasets/SVG/her2st_prepared/her2st_<SAMPLE>.h5ad
"""
from __future__ import annotations

import gzip
import io
import os
import sys
import zipfile

import anndata as ad
import numpy as np
import pandas as pd

ZIP = "data/datasets/SVG/SVG_Benchmarking_data/her2st-master.zip"
OUT_DIR = "data/datasets/SVG/her2st_prepared"


def build(sample: str = "F1") -> str | None:
    zf = zipfile.ZipFile(ZIP)
    with zf.open(f"her2st-master/data/ST-cnts/{sample}.tsv.gz") as fh:
        cnt = pd.read_csv(io.BytesIO(gzip.decompress(fh.read())), sep="\t", index_col=0)
    with zf.open(f"her2st-master/data/ST-pat/lbl/{sample}_labeled_coordinates.tsv") as fh:
        lab = pd.read_csv(fh, sep="\t").dropna(subset=["x", "y", "label"])
    # match counts spot id "AxB" (integer array coords) to label rounded array x,y
    lab["key"] = lab["x"].round().astype(int).astype(str) + "x" + lab["y"].round().astype(int).astype(str)
    key2lab = dict(zip(lab["key"], lab["label"]))
    matched = [s for s in cnt.index if str(s) in key2lab]
    if len(matched) < 50:
        print(f"{sample}: LOW match {len(matched)}/{len(cnt)} -> skip")
        return None
    sub = cnt.loc[matched]
    labels = [key2lab[str(s)] for s in matched]
    coords = np.array([[int(str(s).split("x")[0]), int(str(s).split("x")[1])] for s in matched], dtype=float)
    a = ad.AnnData(
        X=sub.values.astype("float32"),
        obs=pd.DataFrame({"label": labels}, index=[str(s) for s in matched]),
        var=pd.DataFrame(index=cnt.columns.astype(str)),
    )
    a.obsm["spatial"] = coords
    os.makedirs(OUT_DIR, exist_ok=True)
    out = f"{OUT_DIR}/her2st_{sample}.h5ad"
    a.write_h5ad(out)
    print(f"built {out}: {a.shape}, matched {len(matched)}/{len(cnt)} "
          f"({100 * len(matched) / len(cnt):.0f}%), classes={sorted(set(labels))}")
    return out


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "F1")
