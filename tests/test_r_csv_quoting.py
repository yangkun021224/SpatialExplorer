"""R bodies the adapters run must write their CSVs with quoting on.

SpatialBenchmarking dataset4 names a cell type "NK,NKT and T cells". SpatialDWLS wrote its
composition with ``write.csv(..., quote = FALSE)``: the header split that label in two, every
column after it shifted by one, and the scored PCC came out -0.16 against a paper value of 0.87.
pandas reads quoted CSVs back unchanged, so quoting costs nothing and a label with a comma in
it cannot move the columns.
"""
from __future__ import annotations

import re
from pathlib import Path

ADAPTERS = sorted((Path(__file__).resolve().parents[1] / "src/spatial_explorer/core5").glob("*_adapters.py"))


def test_the_adapter_modules_were_found():
    assert len(ADAPTERS) >= 5


def test_no_r_csv_writer_disables_quoting():
    offenders = [
        f"{path.name}:{lineno}"
        for path in ADAPTERS
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if "write.csv(" in line and re.search(r"quote\s*=\s*FALSE", line)
    ]
    assert not offenders, f"write.csv with quote = FALSE: {offenders}"
