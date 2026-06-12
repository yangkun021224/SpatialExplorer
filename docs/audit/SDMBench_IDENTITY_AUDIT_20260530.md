# SDMBench Identity Audit - 2026-05-30

本审计基于统一复制目录 `data/raw_external/sdmbench/`，并对缺失的 MOSTA 13-21、BaristaSeq、MERFISH、STARmap 等数据做了只读抽查。

详细机器可读表见：

- [sdmbench_identity_audit_20260530.csv](./sdmbench_identity_audit_20260530.csv)

## 结论

- 34 / 34 个 SDMBench Data ID 都已在本地找到对应文件。
- 34 / 34 个数据都能读到明确的 GT / annotation 字段。
- 34 / 34 个数据都能读到坐标信息，位置来源包括 `array_row/array_col`、`x/y`、`obsm/spatial`、`X/Y` 等。
- 数据文件下载层面已经够用，当前剩下的是标准化和 crosswalk，不是继续补下载。

## 按技术汇总

| 技术 | Data ID | 数量 | GT 字段 | 标签数范围 | 坐标形式 |
|---|---:|---:|---|---|---|
| 10x Visium | 1-12 | 12 | `Region` | 5-7 | `array_row/array_col` + `obsm/spatial` |
| Stereo-seq | 13-21 | 9 | `annotation` | 11-18 | `obsm/spatial` |
| BaristaSeq | 22-24 | 3 | `Region` | 6 | `x/y/x_um/y_um/depth_um/Slice` + `obsm/spatial` |
| MERFISH | 25-29 | 5 | `Region` | 8 | `obsm/spatial` |
| osmFISH | 30 | 1 | `Region` | 11 | `obsm/spatial` |
| STARmap | 31-33 | 3 | `Region` | 4 | `obsm/spatial` |
| STARmap* | 34 | 1 | `label` | 7 | `X/Y` + `obsm/spatial` |

## 关键观察

1. `SMI datasets.zip` 不是 SDMBench 主线的一部分，不能拿来补 Data ID 13-21。
2. DLPFC 12 个切片均有 `Region` 作为层级标签，少量 spot 为空标签，这是正常现象，后续在 benchmark 计算中要显式处理。
3. MOSTA 9 个切片都以 `annotation` 作为主 GT，且都有 `obsm/spatial`。
4. BaristaSeq、MERFISH、STARmap MPFC、STARmap BY3 都是可直接进入标准化流程的 processed 级文件。

## 推荐下一步

1. 把 `docs/audit/sdmbench_identity_audit_20260530.csv` 转成最终的 loader 需要的标准字段。
2. 为 `SDMBench Data ID 1-34` 建立 `DataName` crosswalk。
3. 再抽取 SDMBench 官方 source data / figure source data，开始构建外部 baseline target matrix。
