"""The SDD v2 row of the headline table is S4+ leave-one-donor-out (prereg sdd_v2_consensus_20260923, 22:4x item 3)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import headline_table  # noqa: E402


def test_v2_row_takes_s4plus_donor_not_s3plus(tmp_path):
    slices = [f"s{i}" for i in range(12)]
    f = tmp_path / "o3.json"
    f.write_text(json.dumps({"s4plus_donor": {s: 0.60 for s in slices}, "s3plus_donor": {s: 0.50 for s in slices}}))
    rows = headline_table.sdd_rows(f)
    v2 = [r for r in rows if r["metric"] == "ARI (v2)"][0]
    assert abs(v2["agent"] - 0.60) < 1e-12 and v2["n"] == 12
