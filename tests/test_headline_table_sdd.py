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


def test_v3_row_is_its_own_row_from_its_own_file(tmp_path):
    slices = [f"s{i}" for i in range(12)]
    v2, v3 = tmp_path / "v2.json", tmp_path / "v3.json"
    v2.write_text(json.dumps({"s4plus_donor": {s: 0.50 for s in slices}}))
    v3.write_text(json.dumps({"s4plus_donor": {s: 0.58 for s in slices}, "s2plus": {s: 0.40 for s in slices}}))
    rows = {r["metric"]: r for r in headline_table.sdd_rows(v2, v3)}
    assert abs(rows["ARI (v2)"]["agent"] - 0.50) < 1e-12
    assert abs(rows["ARI (v3)"]["agent"] - 0.58) < 1e-12 and rows["ARI (v3)"]["verdict"] == "exceeds"
    assert "ARI (v3)" not in {r["metric"] for r in headline_table.sdd_rows(v2)}


def test_v4_row_is_labelled_post_hoc(tmp_path):
    slices = [f"s{i}" for i in range(12)]
    v4 = tmp_path / "v4.json"
    v4.write_text(json.dumps({"s4plus_donor": {s: 0.5547 for s in slices}}))
    rows = {r["metric"]: r for r in headline_table.sdd_rows(None, None, v4)}
    assert rows["ARI (v4，事后)"]["verdict"] == "reaches"


def test_v4b_row_follows_v4_and_marks_v4_as_before_alignment(tmp_path):
    slices = [f"s{i}" for i in range(12)]
    v4, v4b = tmp_path / "v4.json", tmp_path / "v4b.json"
    v4.write_text(json.dumps({"s4plus_donor": {s: 0.5547 for s in slices}}))
    v4b.write_text(json.dumps({"s4plus_donor": {s: 0.5400 for s in slices}}))   # lower: still reported, still its own row
    rows = [r["metric"] for r in headline_table.sdd_rows(None, None, v4, v4b)]
    assert rows[-2:] == ["ARI (v4，事后，GraphST 对齐前)", "ARI (v4b，事后规则 + GraphST 按基准脚本对齐)"]
    by = {r["metric"]: r for r in headline_table.sdd_rows(None, None, v4, v4b)}
    assert abs(by[rows[-1]]["agent"] - 0.54) < 1e-12 and by[rows[-1]]["verdict"] == "below"


def test_deployed_path_row_reads_the_delivered_consensus(tmp_path):
    slices = [f"s{i}" for i in range(12)]
    dep = tmp_path / "results.json"
    dep.write_text(json.dumps({s: {"consensus_domains": {"ari": 0.57}, "graphst_domains": {"ari": 0.10}} for s in slices}))
    rows = headline_table.sdd_rows(None, None, None, None, dep)
    row = rows[-1]
    assert row["metric"] == "ARI（部署路径，事后）"
    assert abs(row["agent"] - 0.57) < 1e-12 and row["n"] == 12 and row["verdict"] == "exceeds"
