"""Unit tests for the cell_type N-seed majority-vote consensus aggregator (ct_consensus experiment).

These test the pure-Python `consensus_vote` aggregator in isolation — no STAMapper env needed.
Key property under test: it is a CONSENSUS (per-cell majority), NOT best-of-N (never picks a member
because it happens to be more accurate). Deterministic tie-break. GT is never involved.
"""

import json
import sys
import types
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

from spatial_explorer.core5 import cell_type_adapters


def _member(cell_ids, labels):
    return pd.DataFrame({"cell_id": list(cell_ids), "predicted_celltype": list(labels)})


# ---- integration: the N-member loop inside run_stamapper_adapter (subprocess monkeypatched) ----

# member predictions keyed by per-member subsample seed (13 + i); engineered so the consensus of the
# three members is c1=A (3/3), c2=B (2/3), c3=A (2/3).
_MEMBER_LABELS = {
    13: ["A", "A", "A"],
    14: ["A", "B", "A"],
    15: ["A", "B", "B"],
}


def _write_tiny_pair(tmp_path):
    genes = [f"G{i}" for i in range(5)]
    ad.AnnData(
        X=np.random.default_rng(1).poisson(2, size=(6, 5)).astype(float),
        obs=pd.DataFrame({"celltype": ["A", "A", "B", "B", "A", "B"]}, index=[f"ref{i}" for i in range(6)]),
        var=pd.DataFrame(index=genes),
    ).write_h5ad(tmp_path / "ref.h5ad")
    ad.AnnData(
        X=np.random.default_rng(2).poisson(2, size=(3, 5)).astype(float),
        obs=pd.DataFrame(index=["c1", "c2", "c3"]),
        var=pd.DataFrame(index=genes),
    ).write_h5ad(tmp_path / "sp.h5ad")
    return tmp_path / "ref.h5ad", tmp_path / "sp.h5ad"


def _make_fake_subprocess_run(call_log):
    """Fake the STAMapper subprocess: write member predictions + result_json driven by subsample_seed."""

    def fake_run(cmd, **kwargs):
        payload = json.loads(Path(cmd[-1]).read_text(encoding="utf-8"))
        seed = int(payload.get("subsample_seed", 13))
        call_log.append(seed)
        out_csv = Path(payload["output_csv"])
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame({"cell_id": ["c1", "c2", "c3"], "predicted_celltype": _MEMBER_LABELS[seed]}).to_csv(
            out_csv, index=False
        )
        Path(payload["result_json"]).write_text(
            json.dumps(
                {
                    "schema_version": "cell_type_annotation_result.v1",
                    "tool": "stamapper",
                    "reference_h5ad": payload["reference_h5ad"],
                    "spatial_h5ad": payload["spatial_h5ad"],
                    "label_column": payload["label_column"],
                    "n_cells_predicted": 3,
                    "n_genes_used": 5,
                    "output_csv": out_csv.as_posix(),
                    "warnings": payload["warnings"],
                }
            ),
            encoding="utf-8",
        )
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    return fake_run


def _patch_stamapper_env(monkeypatch, tmp_path):
    monkeypatch.setattr(cell_type_adapters, "_stamapper_python", lambda: Path(sys.executable))
    monkeypatch.setattr(cell_type_adapters, "_stamapper_source_root", lambda: tmp_path)


def test_run_stamapper_adapter_consensus_over_n_members(monkeypatch, tmp_path):
    ref_h5, sp_h5 = _write_tiny_pair(tmp_path)
    _patch_stamapper_env(monkeypatch, tmp_path)
    monkeypatch.setenv("SPATIAL_EXPLORER_STAMAPPER_N_SEEDS", "3")
    call_log: list[int] = []
    monkeypatch.setattr(cell_type_adapters.subprocess, "run", _make_fake_subprocess_run(call_log))

    result = cell_type_adapters.run_stamapper_adapter(ref_h5, sp_h5, tmp_path / "out", label_column="celltype")

    assert sorted(call_log) == [13, 14, 15]  # three members, per-member seeds 13/14/15
    assert result["n_members"] == 3
    assert result.get("consensus") is True
    preds = pd.read_csv(result["output_csv"]).set_index("cell_id")
    assert set(preds.columns) == {"predicted_celltype"}  # canonical 2-col schema preserved
    assert list(preds.loc[["c1", "c2", "c3"], "predicted_celltype"]) == ["A", "B", "A"]
    assert 0.0 < float(result["mean_agreement"]) <= 1.0


def test_run_stamapper_adapter_survives_one_member_failure(monkeypatch, tmp_path):
    # A single member subprocess failure must NOT kill a multi-member consensus (quorum survival).
    ref_h5, sp_h5 = _write_tiny_pair(tmp_path)
    _patch_stamapper_env(monkeypatch, tmp_path)
    monkeypatch.setenv("SPATIAL_EXPLORER_STAMAPPER_N_SEEDS", "3")

    def fake_run(cmd, **kwargs):
        payload = json.loads(Path(cmd[-1]).read_text(encoding="utf-8"))
        seed = int(payload.get("subsample_seed", 13))
        out_csv = Path(payload["output_csv"])
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        if seed == 14:  # member_1 fails
            return types.SimpleNamespace(returncode=1, stdout="", stderr="boom")
        pd.DataFrame({"cell_id": ["c1", "c2", "c3"], "predicted_celltype": _MEMBER_LABELS[seed]}).to_csv(
            out_csv, index=False
        )
        Path(payload["result_json"]).write_text(
            json.dumps(
                {
                    "schema_version": "cell_type_annotation_result.v1",
                    "tool": "stamapper",
                    "reference_h5ad": payload["reference_h5ad"],
                    "spatial_h5ad": payload["spatial_h5ad"],
                    "label_column": payload["label_column"],
                    "n_cells_predicted": 3,
                    "n_genes_used": 5,
                    "output_csv": out_csv.as_posix(),
                    "warnings": payload["warnings"],
                }
            ),
            encoding="utf-8",
        )
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(cell_type_adapters.subprocess, "run", fake_run)
    result = cell_type_adapters.run_stamapper_adapter(ref_h5, sp_h5, tmp_path / "out", label_column="celltype")

    assert result["n_members"] == 2  # survivors (seeds 13, 15)
    assert result["n_members_requested"] == 3
    assert len(result.get("member_failures", [])) == 1
    preds = pd.read_csv(result["output_csv"]).set_index("cell_id")
    # consensus of [A,A,A] (seed13) + [A,B,B] (seed15): c1=A; c2/c3 tie A/B -> global_freq A(4)>B(2) -> A
    assert list(preds.loc[["c1", "c2", "c3"], "predicted_celltype"]) == ["A", "A", "A"]


def test_run_stamapper_adapter_single_member_passthrough(monkeypatch, tmp_path):
    ref_h5, sp_h5 = _write_tiny_pair(tmp_path)
    _patch_stamapper_env(monkeypatch, tmp_path)
    monkeypatch.setenv("SPATIAL_EXPLORER_STAMAPPER_N_SEEDS", "1")
    call_log: list[int] = []
    monkeypatch.setattr(cell_type_adapters.subprocess, "run", _make_fake_subprocess_run(call_log))

    result = cell_type_adapters.run_stamapper_adapter(ref_h5, sp_h5, tmp_path / "out", label_column="celltype")

    assert call_log == [13]  # exactly one subprocess at the default seed
    assert result["n_members"] == 1
    assert Path(result["output_csv"]) == (tmp_path / "out" / "stamapper_predictions.csv")  # layout unchanged
    preds = pd.read_csv(result["output_csv"])
    assert set(preds.columns) == {"cell_id", "predicted_celltype"}
    assert list(preds["predicted_celltype"]) == ["A", "A", "A"]  # passthrough of the single member


def test_consensus_vote_majority_picks_modal_label():
    members = [
        _member(["c1"], ["A"]),
        _member(["c1"], ["A"]),
        _member(["c1"], ["B"]),
    ]
    out = cell_type_adapters.consensus_vote(members)
    row = out.set_index("cell_id").loc["c1"]
    assert row["predicted_celltype"] == "A"
    assert abs(float(row["agreement"]) - 2.0 / 3.0) < 1e-9


def test_consensus_vote_is_not_best_of_n():
    # The decisive test. For c1 the members vote [A, A, B]. If this were best-of-N it could surface B
    # (e.g. because the B-member is globally more accurate); consensus MUST pick the majority A.
    members = [
        _member(["c1", "c2"], ["A", "X"]),
        _member(["c1", "c2"], ["A", "X"]),
        _member(["c1", "c2"], ["B", "Y"]),  # this "member" disagrees on both cells but is the minority
    ]
    out = cell_type_adapters.consensus_vote(members).set_index("cell_id")
    assert out.loc["c1", "predicted_celltype"] == "A"  # majority, not the dissenting member
    assert out.loc["c2", "predicted_celltype"] == "X"


def test_consensus_vote_tie_break_prefers_globally_frequent_label():
    # c1 is a 2-2 tie between A and B; A is globally more frequent (it also wins c2) -> A wins the tie.
    members = [
        _member(["c1", "c2"], ["A", "A"]),
        _member(["c1", "c2"], ["A", "A"]),
        _member(["c1", "c2"], ["B", "A"]),
        _member(["c1", "c2"], ["B", "A"]),
    ]
    out = cell_type_adapters.consensus_vote(members).set_index("cell_id")
    assert out.loc["c1", "predicted_celltype"] == "A"
    # deterministic: re-running yields the identical answer
    again = cell_type_adapters.consensus_vote(members).set_index("cell_id")
    assert again.loc["c1", "predicted_celltype"] == "A"


def test_consensus_vote_tie_break_lexical_when_global_freq_equal():
    # Pure tie, equal global frequency -> lexicographically smallest label, deterministically.
    members = [
        _member(["c1"], ["Zeta"]),
        _member(["c1"], ["Alpha"]),
    ]
    out = cell_type_adapters.consensus_vote(members).set_index("cell_id")
    assert out.loc["c1", "predicted_celltype"] == "Alpha"


def test_consensus_vote_single_member_passthrough():
    member = _member(["c1", "c2", "c3"], ["A", "B", "A"])
    out = cell_type_adapters.consensus_vote([member]).set_index("cell_id")
    assert list(out.loc[["c1", "c2", "c3"], "predicted_celltype"]) == ["A", "B", "A"]
    assert (out["agreement"].astype(float) == 1.0).all()


def test_consensus_vote_aligns_cell_ids_over_present_voters():
    # Members predict different cell subsets (small-data subsampling regime). The consensus covers the
    # union and votes only over members that actually predicted each cell.
    members = [
        _member(["c1", "c2"], ["A", "A"]),
        _member(["c1", "c3"], ["A", "B"]),
    ]
    out = cell_type_adapters.consensus_vote(members).set_index("cell_id")
    assert set(out.index) == {"c1", "c2", "c3"}
    assert out.loc["c1", "predicted_celltype"] == "A"  # both voters agree
    assert out.loc["c3", "predicted_celltype"] == "B"  # only one voter present
    assert float(out.loc["c3", "n_votes"]) == 1.0


def test_consensus_vote_mean_agreement_is_computable():
    members = [
        _member(["c1", "c2"], ["A", "A"]),
        _member(["c1", "c2"], ["A", "B"]),
        _member(["c1", "c2"], ["A", "B"]),
    ]
    out = cell_type_adapters.consensus_vote(members)
    # c1: 3/3 agree -> 1.0 ; c2: 2/3 agree -> 0.667 ; mean = (1.0 + 0.667)/2
    mean_agreement = float(out["agreement"].astype(float).mean())
    assert abs(mean_agreement - (1.0 + 2.0 / 3.0) / 2.0) < 1e-9
