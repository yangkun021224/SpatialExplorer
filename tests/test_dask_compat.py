from __future__ import annotations


def test_spatial_explorer_disables_dask_expr_query_planning():
    import dask
    import spatial_explorer  # noqa: F401

    assert dask.config.get("dataframe.query-planning") is False
