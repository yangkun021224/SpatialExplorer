# SpatialExplorer Data Paths

Updated: 2026-06-14 clean handoff.

Real benchmark data should be read from the project data tree:

```text
data/datasets/
data/derived/
```

Windows paths:

```text
F:\Resource\SpatialExplorer_Standalone\data\datasets
F:\Resource\SpatialExplorer_Standalone\data\derived
```

Paper-information folders are under each function dataset directory, for
example:

```text
data/datasets/Cell_Type_Annotation/paper_information/
data/datasets/Cell_Communication/paper_information/
```

Rules:

- Publishable metrics must use real benchmark data, not simulated or smoke
  data.
- `outputs/` is scratch experiment storage and was cleared during closeout.
- Do not use deleted historical output paths as evidence.
- If a future task needs exact dataset identity, verify it directly from
  `data/datasets/`, `data/derived/`, and the current loader code.
