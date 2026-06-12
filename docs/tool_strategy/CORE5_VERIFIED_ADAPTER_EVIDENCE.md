# Core5 Verified Adapter Evidence

更新时间：2026-06-03

This file is generated from completed Core5 contract-trial outputs. It is a verified evidence layer, not a replacement for the current registry-level capability matrix.

```json
{
  "schema_version": "core5_verified_adapter_evidence.v1",
  "source": "completed Core5 contract trial output CSVs",
  "csv": "/mnt/f/resource/spatialexplorer_standalone/docs/tool_strategy/core5_verified_adapter_evidence.csv",
  "n_rows": 5
}
```

| function | adapter | completed/total | mean auPRC | mean Kendall | note |
|---|---|---:|---:|---:|---|
| svg_detection | `sparkx` | 5/5 | 0.997347 | 0.709031 | current best execution mean auPRC and Kendall in bounded SVG batch; host R route |
| svg_detection | `moran_i` | 5/5 | 0.988432 | 0.647213 | fast baseline; strong bounded SVG batch performance |
| svg_detection | `nnsvg` | 5/5 | 0.987698 | 0.661717 | strong Kendall performance; higher runtime cost; Docker route |
| svg_detection | `spanve` | 5/5 | 0.972446 | 0.400891 | completed batch but weaker STARmap behavior in bounded run |
| svg_detection | `spark` | 2/5 | 0.942797 | 0.256340 | original SPARK adapter connected but high timeout rate in bounded batch; not a default candidate |
