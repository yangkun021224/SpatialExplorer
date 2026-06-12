import json
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

from scripts.run_agent_function_pathway_contract import run_contract


def test_pathway_contract_runs_decoupler_ora_on_explicit_svg_ranking(tmp_path: Path):
    adata = ad.AnnData(
        X=np.array(
            [
                [4.0, 1.0, 0.0, 2.0],
                [3.0, 0.0, 1.0, 1.0],
                [0.0, 3.0, 4.0, 0.0],
            ]
        )
    )
    adata.obs_names = ["spot1", "spot2", "spot3"]
    adata.var_names = ["GeneA", "GeneB", "GeneC", "GeneD"]
    h5ad = tmp_path / "input.h5ad"
    adata.write_h5ad(h5ad)

    svg_csv = tmp_path / "spatial_variable_genes.csv"
    pd.DataFrame(
        {
            "gene": ["GeneA", "GeneB", "GeneC", "GeneD"],
            "rank": [1, 2, 3, 4],
            "score": [4.0, 3.0, 2.0, 1.0],
        }
    ).to_csv(svg_csv, index=False)

    gmt = tmp_path / "toy.gmt"
    gmt.write_text(
        "PathwayA\tna\tGeneA\tGeneB\tGeneC\nPathwayB\tna\tGeneB\tGeneC\tGeneD\n",
        encoding="utf-8",
    )
    out_dir = tmp_path / "pathway_contract"

    contract = run_contract(
        tool="decoupler_ora",
        h5ad_path=h5ad,
        out_dir=out_dir,
        svg_csv=svg_csv,
        gmt_path=gmt,
        max_obs=0,
        max_vars=0,
        top_n=3,
        permutations=5,
        activity_method="ulm",
        auc_max_rank=None,
        gsva_method="ssgsea",
    )

    payload = json.loads(contract.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["function"] == "pathway_enrichment"
    assert payload["tool"] == "decoupler_ora"
    assert payload["benchmark_claim_ready"] is False
    assert payload["leaderboard_claim_ready"] is False
    assert payload["result_json"].endswith("pathway_decoupler_ora_result.v1.json")
    assert payload["result_csv"].endswith("pathway_decoupler_ora_result.v1.csv")
    assert payload["metrics"]["n_ora_pathways"] >= 1
    assert (out_dir / "csv" / "spatial_variable_genes.csv").exists()
    assert (out_dir / payload["result_json"]).exists()
