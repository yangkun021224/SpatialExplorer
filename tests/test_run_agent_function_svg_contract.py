from __future__ import annotations

import hashlib
import json

import anndata as ad
import numpy as np
import pandas as pd

from scripts.run_agent_function_svg_contract import run_contract


def test_run_agent_function_svg_contract_writes_canonical_ranked_gene_csv(
    monkeypatch,
    tmp_path,
):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(4)]),
        var=pd.DataFrame(index=["g1", "g2", "g3"]),
    )
    adata.obsm["spatial"] = np.column_stack([np.arange(4), np.zeros(4)])
    adata.write_h5ad(h5ad_path)

    code = """
from pathlib import Path
import json
import pandas as pd
CSV_DIR = Path(output_h5ad_path).parent.parent / 'csv'
CSV_DIR.mkdir(parents=True, exist_ok=True)
tool_dir = CSV_DIR / 'svg_adapter_bridge' / 'moran_i'
tool_dir.mkdir(parents=True, exist_ok=True)
csv_path = tool_dir / 'moran_i.csv'
pd.DataFrame({'gene': ['g2', 'g1'], 'score': [0.8, 0.2]}).to_csv(csv_path, index=False)
(tool_dir / 'moran_i_svg_result.v1.json').write_text(json.dumps({
    'schema_version': 'svg_result.v1',
    'tool': 'moran_i',
    'n_genes_ranked': 2,
    'top_genes': [{'gene': 'g2', 'score': 0.8}, {'gene': 'g1', 'score': 0.2}],
    'output_csv': str(csv_path),
}), encoding='utf-8')
""".strip()
    monkeypatch.setattr(
        "scripts.run_agent_function_svg_contract.AnalystAgent._direct_svg_template",
        staticmethod(lambda selected_tools: code),
    )

    contract_path = run_contract(
        tool="moran_i",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_obs=4,
        max_vars=3,
        max_genes=2,
        n_perms=1,
        seed=13,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    ranked_gene_csv = contract_path.parent / payload["ranked_gene_csv"]
    table = pd.read_csv(ranked_gene_csv)

    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["result_csv"] == "csv/svg_adapter_bridge/moran_i/moran_i.csv"
    assert payload["ranked_gene_csv"] == "csv/spatial_variable_genes.csv"
    assert payload["executed_code_path"] == "executed_code.py"
    executed_code = contract_path.parent / payload["executed_code_path"]
    assert executed_code.read_text(encoding="utf-8") == code
    assert payload["executed_code_sha256"] == hashlib.sha256(
        code.encode("utf-8")
    ).hexdigest()
    assert table.columns[:3].tolist() == ["rank", "gene", "score"]
    assert table["rank"].tolist() == [1, 2]
