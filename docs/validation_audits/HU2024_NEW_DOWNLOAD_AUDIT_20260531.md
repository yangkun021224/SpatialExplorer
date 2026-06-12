# Hu2024 New Download Audit - 2026-05-31

本审计只核对本地下载包和解压状态，不跑实验，不声明任何 agent 结果。

## Raw Download Directory

```text
data/datasets/new Hu2024 BenchmarkST dataset/
```

已确认该目录不是占位目录，包含 Hu2024 / BenchmarkST 相关数据包：

| package | local size |
|---|---:|
| `DLPFC dataset for ST studies.zip` | 2,138,337,539 bytes |
| `Human Breast Cancer Block A.zip` | 349,783,750 bytes |
| `Mouse Brain Section 2 Sagittal Anterior and Posterior.zip` | 395,689,019 bytes |
| `Mouse Hippocampus dataset for ST studies.zip` | 85,715,175 bytes |
| `Mouse Hypothalamus dataset for ST studies.zip` | 59,627,933 bytes |
| `Mouse Prefrontal Cortex dataset for ST studies.zip` | 1,438,167 bytes |
| `Mouse Visual Cortex dataset for ST studies.zip` | 471,206 bytes |
| `MOSTA Embryo dataset for ST studies.zip` | 178,986,408 bytes |
| `HER2 Positive Breast Tumors.zip` | 623,621,615 bytes |
| `BenchmarkST-main.zip` | 240,542,098 bytes |

`zipfile.testzip()` 对上述 Hu2024 outer zip 和 `BenchmarkST-main.zip` 检查返回 `ok`。

## MOSTA Embryo Correction

之前文档把 `MOSTA Embryo` 误写成 corrupt / blocked，这是过时判断。重新核对后应修正为：

```text
present_hdf5_pending_schema
```

本地 canonical 解压目录：

```text
data/raw_external/hu2024_benchmarkst/mosta_embryo/extracted/Embryo/
```

已确认文件：

| file | size | file signature |
|---|---:|---|
| `E9.5_E1S1.h5ad` | 169,082,880 bytes | HDF5 |
| `E10.5_E1S1.h5ad` | 169,082,880 bytes | HDF5 |
| `E10.5_E2S1.h5ad` | 169,345,024 bytes | HDF5 |
| `E11.5_E1S1.h5ad` | 169,082,880 bytes | HDF5 |
| `E12.5_E1S1.h5ad` | 169,082,880 bytes | HDF5 |

当前 shell 缺少 `h5py`、`anndata`、`scanpy`、`pandas`，所以还没有读取 h5ad schema。不能把 MOSTA Embryo 标成 ready。

## Still Pending

Hu2024 / MOSTA Embryo 仍缺：

- `ann_data_schema`
- `gt_column_policy`
- `ARI_target`
- `NMI, AMI, HOM, ASW, CHAOS, PAS, SCS`

Hu2024 整体仍只能写成 `ARI-only independent validation`，直到非 ARI 指标补齐。MOSTA Embryo 不能进入正式实验，直到 h5ad schema、GT/annotation 列和 paper target 都完成核对。
