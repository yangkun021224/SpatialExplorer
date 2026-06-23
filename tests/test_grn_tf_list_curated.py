"""TDD — OPT-10: the human GRN TF list must not contain non-TF housekeeping genes.

Run-1 (human GRN, code-verified): src/.../grn/hs_hgnc_tfs.txt is pySCENIC's RAW list (1839),
which includes obvious non-TFs (ENO1/PKM glycolytic enzymes, RPL6 ribosomal, SOD1, UBB ubiquitin,
YWHAZ 14-3-3) — so GRN can report a glycolytic enzyme as a "TF regulator". pySCENIC ships a CURATED
variant (hs_hgnc_curated_tfs.txt, 1390, same provenance) that excludes these. Fix = surgical junk
removal by switching to the curated subset (NOT the foreign Lambert2018 the round-1 review warned
against). Mouse (mm_mgi) was already clean, so this is human-only.
"""
from pathlib import Path

_TF = Path("src/spatial_explorer/resources/grn/hs_hgnc_tfs.txt")


def _tfs() -> set[str]:
    return {l.strip() for l in _TF.read_text(encoding="utf-8").splitlines() if l.strip()}


def test_human_tf_list_excludes_non_tf_junk():
    tfs = _tfs()
    for junk in ("ENO1", "PKM", "RPL6", "SOD1", "UBB", "YWHAZ"):
        assert junk not in tfs, f"{junk} is not a transcription factor but is in the human TF list"


def test_human_tf_list_keeps_real_tfs():
    tfs = _tfs()
    for tf in ("GATA3", "SOX2", "FOXP3", "TP53", "MYC", "STAT3", "PAX6", "NEUROD1"):
        assert tf in tfs, f"{tf} is a real TF and must remain in the list"
    assert len(tfs) > 1000  # still a comprehensive TF set, not gutted
