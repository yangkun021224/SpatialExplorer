# 大文件下载清单 - R 包

## 失败的大文件（需要手动下载）

### 1. org.Hs.eg.db (93.4 MB) - 人类基因注释数据库
**下载链接:**
- 主链接: https://bioconductor.org/packages/3.18/data/annotation/src/contrib/org.Hs.eg.db_3.18.0.tar.gz
- 备用链接: https://mghp.osn.xsede.org/bir190004-bucket01/archive.bioconductor.org/packages/3.18/data/annotation/src/contrib/org.Hs.eg.db_3.18.0.tar.gz

**放置路径:** `/tmp/r_packages/org.Hs.eg.db_3.18.0.tar.gz`

**用途:** singleCellTK 依赖

---

### 2. rtracklayer (3.8 MB) - 基因组数据导入导出
**下载链接:**
- 主链接: https://bioconductor.org/packages/3.18/bioc/src/contrib/rtracklayer_1.62.0.tar.gz
- 备用链接: https://mghp.osn.xsede.org/bir190004-bucket01/archive.bioconductor.org/packages/3.18/bioc/src/contrib/rtracklayer_1.62.0.tar.gz

**放置路径:** `/tmp/r_packages/rtracklayer_1.62.0.tar.gz`

**用途:** singleCellTK 依赖

---

### 3. GO.db (大型数据库) - Gene Ontology 数据库
**下载链接:**
- 主链接: https://bioconductor.org/packages/3.18/data/annotation/src/contrib/GO.db_3.18.0.tar.gz

**放置路径:** `/tmp/r_packages/GO.db_3.18.0.tar.gz`

**用途:** clusterProfiler 依赖

---

### 4. HDF5Array (大型包) - HDF5 数组支持
**下载链接:**
- 主链接: https://bioconductor.org/packages/3.18/bioc/src/contrib/HDF5Array_1.30.1.tar.gz

**放置路径:** `/tmp/r_packages/HDF5Array_1.30.1.tar.gz`

**用途:** DropletUtils 依赖

---

### 5. scDblFinder (中型包) - 双细胞检测
**下载链接:**
- 主链接: https://bioconductor.org/packages/3.18/bioc/src/contrib/scDblFinder_1.16.0.tar.gz

**放置路径:** `/tmp/r_packages/scDblFinder_1.16.0.tar.gz`

**用途:** singleCellTK 依赖

---

## 下载后安装命令

下载完成后，运行以下命令安装：

```bash
# 创建目录
mkdir -p /tmp/r_packages

# 安装下载的包
R_ENVIRON_USER=/dev/null R_LIBS_USER=/home/indulge/miniforge3/envs/r_spatial/lib/R/library \
  /home/indulge/miniforge3/envs/r_spatial/bin/R CMD INSTALL \
  /tmp/r_packages/org.Hs.eg.db_3.18.0.tar.gz \
  /tmp/r_packages/rtracklayer_1.62.0.tar.gz \
  /tmp/r_packages/GO.db_3.18.0.tar.gz \
  /tmp/r_packages/HDF5Array_1.30.1.tar.gz \
  /tmp/r_packages/scDblFinder_1.16.0.tar.gz
```

---

## 下载清单总结

| 包名 | 大小 | 优先级 | 用途 |
|------|------|--------|------|
| org.Hs.eg.db | 93.4 MB | 高 | 人类基因注释 |
| rtracklayer | 3.8 MB | 高 | 基因组数据 |
| GO.db | ~50 MB | 中 | GO 注释 |
| HDF5Array | ~10 MB | 中 | HDF5 支持 |
| scDblFinder | ~5 MB | 低 | 双细胞检测 |

**总大小:** ~162 MB

---

## 备注

1. 这些包下载失败是因为网络超时（300 秒）
2. 建议使用下载工具（如 wget, aria2c）加速下载
3. 下载完成后，其他 R 包可以自动安装
4. 如果某些包仍然失败，可以跳过（非核心功能）

---

**创建时间:** 2026-05-25 14:28  
**用途:** 加速 R 工具安装
