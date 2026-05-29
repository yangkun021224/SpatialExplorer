# 空间转录组学 12 工具 WSL/Linux 本地配置说明文档

> 适用环境：Windows 11 + WSL2 (Ubuntu 20.04/22.04 推荐)
> 编写日期：2026-05
> 实施顺序：Week 1–3（CCST + DeepST + conST）→ Week 4–7（CellCharter + SEDR + STAligner + SpaceFlow + MENDER + Nicheformer）→ Week 8–10（BayesSpace + PRECAST + SpatialPCA）

---

## 0. 阅读须知与总体策略

### ⓿ 链接验证状态（2026-05 实测）

下表为 12 个工具 GitHub 链接的最新核实结果。**全部 12 个链接均有效、可访问、归属正确**。带 ⚠️ 的表示我在核实时发现官方信息与初版文档有出入，已在正文对应小节修正。

| 工具 | 链接 | 状态 | 核实备注 |
|------|------|:----:|----------|
| CCST | github.com/xiaoyeye/CCST | ✅ ⚠️ | 有效。64 stars，最后 release v1.0.1 (2022-05)。官方依赖是 **torch 1.7.1 + PyG 1.6.3**（比初稿写的 2.0.1 老），已修正 |
| DeepST | github.com/JiangBioLab/DeepST | ✅ ⚠️ | 有效。90 stars。**2025-05-28 改用 `pip install deepstkit`**，旧的 wget zip 流程已废弃，已修正 |
| conST | github.com/ys-zong/conST | ✅ ⚠️ | 有效。29 stars。官方依赖 **torch 1.8.0 + PyG 2.0.1 + py3.7.11**（比初稿写的 1.10 老），入口 `conST_cluster.ipynb`，已修正 |
| CellCharter | github.com/CSOgroup/cellcharter | ✅ | 有效。pip 包正常 |
| SEDR | github.com/JinmiaoChenLab/SEDR | ✅ | 有效。注意默认分支是 `master` 不是 main |
| STAligner | github.com/zhanglabtools/STAligner | ✅ | 有效。pip 包 `STAligner` 正常；另有镜像 zhoux85/STAligner |
| SpaceFlow | github.com/hongleir/SpaceFlow | ✅ | 有效 |
| MENDER | github.com/yuanzhiyuan/MENDER | ✅ | 有效。注意 PyPI 包名是 **SOMENDER** 不是 mender |
| Nicheformer | github.com/theislab/nicheformer | ✅ | 有效。权重在 HuggingFace theislab/Nicheformer。已正式发表 Nature Methods 2025 |
| BayesSpace | github.com/edward130603/BayesSpace | ✅ | 有效。优先走 Bioconductor |
| PRECAST | github.com/feiyoung/PRECAST | ✅ | 有效。CRAN 也有（初稿写的 cran/PRECAST 是只读镜像，feiyoung 才是作者主仓库，更推荐）|
| SpatialPCA | github.com/shangll123/SpatialPCA | ✅ | 有效。仅 GitHub 安装，无 CRAN/Bioc 包 |

> 关于 PRECAST：BenchmarkST 原文引用的是 `github.com/cran/PRECAST`（GitHub 上的 CRAN 自动只读镜像）。**作者本人的主仓库是 `github.com/feiyoung/PRECAST`**，更新更及时（截至 2025-08 为 v1.7），本文档统一推荐用 feiyoung 版或直接 CRAN。

---

这 12 个工具大致来自 **BenchmarkST**（Genome Biology 2024）这一类空间转录组聚类/对齐/整合的基准评测体系，外加 CellCharter、MENDER、Nicheformer 三个偏 niche/微环境与基础模型方向的工具。它们在技术栈上分成两大阵营：

| 阵营 | 工具 | 关键依赖 |
|------|------|----------|
| **Python / PyTorch / PyG** | CCST、DeepST、conST、SEDR、STAligner、SpaceFlow、MENDER、CellCharter、Nicheformer | torch + torch-geometric (PyG)、scanpy、squidpy |
| **R / Bioconductor** | BayesSpace、PRECAST、SpatialPCA | R ≥ 4.1、Bioconductor、Rcpp/RcppArmadillo |

**核心建议（务必先读）：**

1. **每个 Python 工具用独立 conda 环境**。这些工具对 `torch`、`torch-geometric`、`numpy`、`scanpy` 的版本要求互相冲突，绝不要试图塞进同一个环境。后面给每个工具都标注了推荐独立环境名。
2. **PyG (torch-geometric) 是最大的坑**。`torch_scatter / torch_sparse / torch_cluster / torch_spline_conv` 必须与 torch 版本、CUDA 版本严格对应，通过 `-f https://data.pyg.org/whl/torch-<ver>+<cuda>.html` 指定 wheel 安装，绝不能直接 `pip install torch_scatter`（会编译几十分钟甚至失败）。
3. **多个工具需要 R 的 mclust 算法**（通过 rpy2 调用）。CCST、conST、SEDR、STAligner 的聚类步骤常用 `mclust`，所以即使是 Python 工具，也建议在系统里装一个 R + mclust。
4. **GPU 与 CPU**：CCST / DeepST / conST / SEDR / STAligner / SpaceFlow / Nicheformer 强烈建议用 GPU；MENDER、CellCharter(聚类部分)、三个 R 工具可纯 CPU 跑。WSL2 需要正确配置 NVIDIA 驱动才能用 GPU（见第 1 节）。

---

## 1. WSL2 基础环境准备（所有工具之前先做一次）

### 1.1 确认 WSL2 与 Ubuntu

在 Windows PowerShell 中：

```powershell
wsl --status
wsl --update
wsl -l -v          # 确认发行版是 WSL 2
```

如未安装：`wsl --install -d Ubuntu-22.04`

### 1.2 GPU 支持（如果你有 NVIDIA 显卡）

在 **Windows 端**安装最新的 NVIDIA 驱动（带 WSL 支持，515+ 版本）。**不要在 WSL 内部再装显卡驱动**，只装 CUDA Toolkit。在 WSL 中验证：

```bash
nvidia-smi          # 能看到显卡信息即说明 GPU 直通成功
```

### 1.3 安装 Miniconda / Mambaforge

推荐 Mambaforge（mamba 解依赖比 conda 快很多，几个工具官方文档也直接用 mamba）：

```bash
wget https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh
bash Miniforge3-Linux-x86_64.sh
source ~/.bashrc
conda config --set channel_priority flexible
```

### 1.4 安装系统级编译工具（R 工具和部分 C++ 扩展需要）

```bash
sudo apt update
sudo apt install -y build-essential gfortran git wget curl \
    libcurl4-openssl-dev libssl-dev libxml2-dev \
    libfontconfig1-dev libharfbuzz-dev libfribidi-dev \
    libfreetype6-dev libpng-dev libtiff5-dev libjpeg-dev \
    cmake libhdf5-dev
```

### 1.5 安装 R（供 BayesSpace/PRECAST/SpatialPCA + mclust 使用）

```bash
sudo apt install -y --no-install-recommends software-properties-common dirmngr
wget -qO- https://cloud.r-project.org/bin/linux/ubuntu/marutter_pubkey.asc | sudo tee -a /etc/apt/trusted.gpg.d/cran_ubuntu_key.asc
sudo add-apt-repository "deb https://cloud.r-project.org/bin/linux/ubuntu $(lsb_release -cs)-cran40/"
sudo apt update
sudo apt install -y r-base r-base-dev
```

> 提示：也可以用 conda 装 R（`conda install -c conda-forge r-base=4.3`），这样能和 Python 环境用 rpy2 打通。哪种方式都可以，但**全程保持一致**，不要混用系统 R 和 conda R，否则 rpy2 经常找不到库。

---

## 2. 工具逐一配置（按实施周次排序）

---

## 🟢 WEEK 1–3：入门三件套（CCST + DeepST + conST）

这三个是图神经网络聚类的"经典款"，代码结构相近（conST 本身借鉴了 SEDR/SpaGCN），先把 PyG 工具链跑通，后面的工具就轻车熟路了。

---

### 2.1 CCST

| 项目 | 内容 |
|------|------|
| 全称 | Cell Clustering for Spatial Transcriptomics (graph neural network) |
| 仓库 | https://github.com/xiaoyeye/CCST |
| 论文 | Li et al., Nature Computational Science 2022 |
| 方法 | 基于图卷积网络 (GCN) + Deep Graph Infomax (DGI) 的无监督细胞聚类 |
| 使用场景 | 单细胞分辨率数据（如 MERFISH）和非单细胞分辨率数据（如 10x Visium ST）的从头聚类、新亚型发现 |
| 推荐环境名 | `ccst_env` |

CCST 仓库特点是没有 `setup.py`，是"脚本式"运行，直接 `python run_CCST.py`，所以**安装 = 配好依赖 + clone 仓库**。主模型在 `CCST.py`，入口在 `run_CCST.py`。

⚠️ **版本提示**：CCST 官方 README 钉的是**老版本** torch 1.7.1 + torch_geometric 1.6.3（2022 年的代码，最后 release v1.0.1 在 2022-05）。下面给两套方案——优先尝试官方老版本（最稳，跟仓库代码完全对齐）；若你想统一用新版 torch，用新版方案但要做好小改源码的准备。

```bash
# 1. 克隆
cd ~/tools && git clone https://github.com/xiaoyeye/CCST.git
cd CCST

# 2. 建环境（官方代码偏老，py3.8 兼容性最好）
conda create -n ccst_env python=3.8 -y
conda activate ccst_env

# === 方案 A：贴合官方 README（推荐，最省事） ===
# torch 1.7.1 + PyG 1.6.x 时代
pip install torch==1.7.1 torchvision==0.8.2 torchaudio==0.7.2 \
    --index-url https://download.pytorch.org/whl/cu110
pip install torch_geometric==1.6.3
pip install torch_scatter==2.0.5 torch_sparse==0.6.8 torch_cluster torch_spline_conv \
    -f https://data.pyg.org/whl/torch-1.7.1+cu110.html

# === 方案 B：新版 torch（需要时再用，可能要改弃用 API） ===
# pip install torch==2.0.1 torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
# pip install torch_geometric
# pip install torch_scatter torch_sparse torch_cluster torch_spline_conv \
#     -f https://data.pyg.org/whl/torch-2.0.1+cu118.html

# 5. 其他依赖（官方 README 的版本）
pip install numpy==1.19.2 pandas==1.2.3 scikit-learn==0.24.1 \
    matplotlib==3.3.4 scipy==1.7.0 seaborn==0.11.1 \
    scanorama==1.7.1 openpyxl==3.0.7 umap-learn==0.5.1 stlearn==0.3.2
pip install scanpy anndata
```

**运行要点**：原始数据放在 `dataset/` 目录下；预处理用 `data_generation_merfish.py`（单细胞）或 `data_generation_ST.py`（10x ST），仓库 `generated_data/` 已附带 MERFISH 和乳腺癌的预处理结果可直接用。`run_CCST.py` 的关键参数：`--data_type` (`sc`单细胞 / `nsc`非单细胞)、`--data_name`、`--lambda_I`（基因信息与空间信息平衡，范围 [0,1]；MERFISH 用 0.8、ST 用 0.3）、`--DGI`（是否跑 DGI 模型）、`--load`（是否加载预训练 DGI 模型）、`--num_epoch`、`--n_clusters`。

> BenchmarkST 提供了适配版的 `run_CCST.ipynb`：https://github.com/maiziezhoulab/BenchmarkST/blob/main/CCST/run_CCST.ipynb ——建议直接参照它跑 DLPFC 数据。

---

### 2.2 DeepST

| 项目 | 内容 |
|------|------|
| 全称 | DeepST: identifying spatial domains by deep learning |
| 仓库 | https://github.com/JiangBioLab/DeepST |
| 论文 | Xu et al., Nucleic Acids Research 2022 |
| 方法 | H&E 形态学特征 + GCN 自编码器 + 去噪自编码器，联合生成隐表示；用 DAN (域对抗网络) 做多批次/多技术整合 |
| 使用场景 | 空间域识别、多切片/跨技术批次整合（也能做整合任务） |
| 推荐环境名 | `deepst-env` |

⚠️ **注意有两个 DeepST**：你要的是 `JiangBioLab/DeepST`（深度学习识别空间域），不要克隆错成 `spatial-Transcriptomics/DeepST`。

⚠️ **安装方式已更新（2025-05-28）**：官方现在改用 **`pip install deepstkit`**，不再需要 wget zip 包那套老流程。运行示例 notebook 是仓库里的 `run_deepst.ipynb`。

```bash
# 1. 建环境（官方推荐 python 3.9）
conda create -n deepst-env python=3.9 -y
conda activate deepst-env

# 2. PyTorch（官方推荐 2.1.0 + cu118）
pip install torch==2.1.0 torchvision==0.16.0 torchaudio==2.1.0 \
    --index-url https://download.pytorch.org/whl/cu118

# 3. PyG 配套（官方明确给出 pyg_lib 版本号）
pip install pyg_lib==0.3.1+pt21cu118 torch_scatter torch_sparse \
    torch_cluster torch_spline_conv \
    -f https://data.pyg.org/whl/torch-2.1.0+cu118.html
pip install torch_geometric==2.3.1

# 4. 安装 DeepST 本体（新方式：直接 pip）
pip install deepstkit

# 5. （可选）克隆仓库以获取 run_deepst.ipynb 和示例数据结构
cd ~/tools && git clone https://github.com/JiangBioLab/DeepST.git

# CUDA 12.1 用户：把上面 cu118 全部换成 cu121（pyg_lib 换成 0.3.1+pt21cu121）
# CPU 用户：torch 用 --index-url .../whl/cpu，pyg_lib 用 0.3.1+pt21cpu，wheel 链接用 torch-2.1.0+cpu.html
```

**运行要点**（新版 deepstkit 接口，来自官方 README）：

```python
import deepstkit as dt
dt.utils_func.seed_torch(seed=0)
deepst = dt.main.run(
    save_path="../Results",
    task="Identify_Domain",   # 空间域识别；多批次整合用 task="Integration"
    pre_epochs=500, epochs=500,
    use_gpu=True
)
adata = deepst._get_adata(platform="Visium", data_path="../data/DLPFC", data_name="151673")
adata = deepst._get_augment(adata, spatial_type="BallTree", use_morphological=False)  # 有 H&E 图像则设 True
graph_dict = deepst._get_graph(adata.obsm["spatial"], distType="KDTree")
data = deepst._data_process(adata, pca_n_comps=200)
adata.obsm["DeepST_embed"] = deepst._fit(data=data, graph_dict=graph_dict)
adata = deepst._get_cluster_data(adata, n_domains=7, priori=True)
```

> DeepST 含形态学特征提取（预训练 CNN），CPU 会非常慢，建议 GPU。整合任务用 `task="Integration"`，通过 DAN 做批次校正。

---

### 2.3 conST

| 项目 | 内容 |
|------|------|
| 全称 | conST: interpretable multi-modal contrastive learning framework |
| 仓库 | https://github.com/ys-zong/conST |
| 论文 | Zong et al., bioRxiv 2022 |
| 方法 | 对比学习（local-local / local-global / local-context 三层级互信息）整合基因表达+空间+形态学；用 GNNExplainer 提供可解释性 |
| 使用场景 | 多模态 SRT 数据聚类、轨迹/拟时序推断、细胞间互作分析；尤其适合带组织学图像的 10x/ST 数据 |
| 推荐环境名 | `const_env` |

> 你的计划里把 conST 标了 "vendored"（内联/随源码携带），意味着你打算把它的代码直接放进你自己的项目里跑，而不是当成 pip 包。这是合理的，因为 conST 是脚本式仓库（仅 6 个 commit、无 setup.py），代码部分改编自 SEDR/GIC/SpaGCN，运行入口是 `conST_cluster.ipynb`。

⚠️ **官方依赖版本（务必照抄，conST 代码较老对版本敏感）**：Python 3.7.11、torch 1.8.0、torchvision 0.9.2、torch-geometric 2.0.1、torch-scatter 2.0.8、torch-sparse 0.6.12、scanpy 1.8.1、anndata 0.7.6、timm 0.4.12、leidenalg 0.8.7。

```bash
# 1. 克隆（vendored: 直接放进你的项目目录）
cd ~/tools && git clone https://github.com/ys-zong/conST.git
cd conST

# 2. 建环境（官方 py3.7.11）
conda create -n const_env python=3.7 -y
conda activate const_env

# 3. PyTorch 1.8.0 + PyG（贴合官方版本）
pip install torch==1.8.0 torchvision==0.9.2 torchaudio==0.8.0 \
    --index-url https://download.pytorch.org/whl/cu111
pip install torch_geometric==2.0.1
pip install torch_scatter==2.0.8 torch_sparse==0.6.12 torch_cluster torch_spline_conv \
    -f https://data.pyg.org/whl/torch-1.8.0+cu111.html

# 4. 其余依赖（官方版本）
pip install scikit-learn==0.24.2 umap-learn==0.5.1 scanpy==1.8.1 \
    seaborn==0.11.2 scipy==1.7.1 networkx==2.6.3 pandas==1.3.3 \
    anndata==0.7.6 timm==0.4.12 leidenalg==0.8.7

# 5. mclust（聚类常用）：需要 R + rpy2
conda install -c conda-forge r-base r-mclust rpy2 -y
```

**运行要点**：
- 主入口 `conST_cluster.ipynb`（DLPFC 切片 151673 的聚类 demo），官方还提供了训练好的权重 `conST_151673.pth`。
- 示例数据 spatialLIBD 已被作者整理好放在 Google Drive（README 内有链接），下载后放进 `data/` 目录。
- 如要用组织学形态学特征，需先用 `MAE-pytorch/` 子模块提取（见其 README）；没有图像时可关闭形态学模态只用表达+空间。

> 提示：conST torch 版本很老（1.8 时代）。如果你想统一用新版 torch，需要小改源码替换弃用 API——这正是把它 vendored 进自己项目的好处：可以直接打补丁。

---

## 🟡 WEEK 4–7：进阶六件套

---

### 2.4 CellCharter

| 项目 | 内容 |
|------|------|
| 全称 | CellCharter（空间 niche/域识别、表征与比较） |
| 仓库 | https://github.com/CSOgroup/cellcharter |
| 论文 | Varrone et al., Nature Genetics 2024 |
| 方法 | 用 scVI/scArches 做降维去批次 + GMM (TorchGMM) 做空间聚类，分层 niche 检测 |
| 使用场景 | **多样本/多条件**的空间簇识别、表征与比较；支持转录组、蛋白组、表观组、多组学；自动给出"最佳域数量"候选 |
| 推荐环境名 | `cellcharter-env` |

CellCharter 是这批里**安装最干净的**——有正式的 pip 包。

```bash
# 1. 建环境（官方推荐 python 3.10–3.12）
conda create -n cellcharter-env -c conda-forge python=3.12 -y
conda activate cellcharter-env

# 2. 先按需装 PyTorch（GPU 用户去 pytorch.org 选对应 CUDA 命令；CPU 可跳过让它默认装）
#    例：pip install torch --index-url https://download.pytorch.org/whl/cu118

# 3. 安装降维/去批次后端（空间转录组用 scVI）
pip install scvi-tools

# 4. 安装 CellCharter
pip install cellcharter
```

**数据类型对应的降维后端**（官方说明）：
- 空间转录组 / 表观组 → `scVI`（转录组用 ZINB 分布，表观组用 Poisson）
- 空间蛋白组 → 改造版 `scArches`（用 MSE loss）
- 空间多组学 → `MultiVI` 或拼接多个模型结果

> 自 0.3.0 起 GMM 实现从已停维护的 PyCave 迁移到 CSOgroup 自己维护的 **TorchGMM**，兼容新版 PyTorch，稳定性更好。
> ⚠️ 不要用 squidpy 里的 `calculate_niche(flavor="cellcharter_simple")` 来代替 CellCharter 做基准对比——那是简化版，结果会偏差。要用真正的 CellCharter 包。

---

### 2.5 SEDR

| 项目 | 内容 |
|------|------|
| 全称 | Spatial Embedded Deep Representation |
| 仓库 | https://github.com/JinmiaoChenLab/SEDR |
| 文档 | https://sedr.readthedocs.io/en/latest/ |
| 论文 | Fu et al., Genome Medicine 2024 |
| 方法 | 带掩码自监督的深度自编码器（学基因表征）+ 变分图自编码器（嵌入空间信息） |
| 使用场景 | 聚类、可视化、轨迹推断、批次校正、基因表达插补/去噪；在 Visium、Stereo-seq、Slide-seq 上都验证过 |
| 推荐环境名 | `sedr_env` |

```bash
# 1. 克隆
cd ~/tools && git clone https://github.com/JinmiaoChenLab/SEDR.git
cd SEDR

# 2. 建环境（官方测试 python 3.11.3）
conda create -n sedr_env python=3.11 -y
conda activate sedr_env

# 3. PyTorch（官方用 torch 2.0；建议用 CUDA，官方明确 "Please run SEDR on CUDA"）
pip install torch==2.0.1 torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118

# 4. 依赖
pip install scanpy anndata scikit-learn scipy pandas matplotlib tqdm

# 5. mclust 聚类
conda install -c conda-forge r-base r-mclust rpy2 -y
```

**运行要点**：参照仓库 `run_SEDR.ipynb` 或 readthedocs 教程。SEDR 在内存占用上比较省（用稀疏矩阵构图），适合高分辨率大数据。注意它**没有 PyG 依赖**（自己实现的 VGAE），所以比 CCST/DeepST 容易装。

---

### 2.6 STAligner

| 项目 | 内容 |
|------|------|
| 全称 | STAligner（跨条件/技术/发育阶段的对齐与整合） |
| 仓库 | https://github.com/zhanglabtools/STAligner |
| 文档 | https://staligner.readthedocs.io/en/latest/ |
| 论文 | Zhou, Dong & Zhang, Nature Computational Science 2023 |
| 方法 | 图注意力自编码器 (GAT) 提取空间感知嵌入 + 三元组损失 (triplet loss) 做批次校正与对齐 |
| 使用场景 | **整合任务**：多个不同样本/不同技术平台/不同发育阶段的 ST 数据对齐、联合空间域识别、3D 组织重建 |
| 推荐环境名 | `staligner_env` |

```bash
# 1. 建环境
conda create -n staligner_env python=3.8 -y
conda activate staligner_env

# 2. PyTorch + PyG（STAligner 依赖 torch-geometric）
pip install torch==1.11.0 torchvision torchaudio --index-url https://download.pytorch.org/whl/cu113
pip install torch_geometric
pip install torch_scatter torch_sparse torch_cluster torch_spline_conv \
    -f https://data.pyg.org/whl/torch-1.11.0+cu113.html

# 3. 安装 STAligner（有 pip 包）
pip install STAligner

# 4. mclust（聚类需要 rpy2 + R mclust）
conda install -c conda-forge r-base r-mclust rpy2 -y
pip install scanpy anndata
```

**5 个官方教程**（readthedocs）：①整合 4 张相邻 DLPFC 切片 ②整合 3 个成人样本的 12 张 DLPFC 切片 ③跨平台整合 (Slide-seqV2 + Stereo-seq) ④整合 4 个小鼠胚胎发育阶段切片 (Stereo-seq) ⑤空间域引导的 3D 切片对齐 (Slide-seq)。

> STAligner 在 BenchmarkST 里同时出现在"对齐"和"整合"两个任务中，是你 Week 4–7 里整合方向的主力。

---

### 2.7 SpaceFlow

| 项目 | 内容 |
|------|------|
| 全称 | SpaceFlow（识别时空模式与空间域） |
| 仓库 | https://github.com/hongleir/SpaceFlow |
| 论文 | Ren et al., Nature Communications 2022 |
| 方法 | 空间正则化的深度图网络 (DGI) + 伪时空图 (pseudo-Spatiotemporal Map, pSM) |
| 使用场景 | 空间域分割、把拟时序概念与空间位置结合揭示时空模式（如心脏发育谱系、肿瘤-免疫界面） |
| 推荐环境名 | `spaceflow_env` |

```bash
# 1. 克隆
cd ~/tools && git clone https://github.com/hongleir/SpaceFlow.git
cd SpaceFlow

# 2. 建环境（开发于 python 3.7 + pytorch 1.9）
conda create -n spaceflow_env python=3.8 -y
conda activate spaceflow_env

# 3. PyTorch + PyG
pip install torch==1.9.0 torchvision torchaudio --index-url https://download.pytorch.org/whl/cu111
pip install torch_geometric
pip install torch_scatter torch_sparse torch_cluster torch_spline_conv \
    -f https://data.pyg.org/whl/torch-1.9.0+cu111.html

# 4. 安装本体 + 依赖
pip install .            # 仓库根目录有 setup
pip install scanpy==1.8.1 anndata scikit-learn
```

**最小运行示例**（来自仓库 test.py）：

```python
from SpaceFlow import SpaceFlow
sf = SpaceFlow.SpaceFlow(expr_data=adata.X, spatial_locs=adata.obsm['spatial'])
sf.preprocessing_data()
sf.train(spatial_regularization_strength=0.1, z_dim=50, lr=1e-3,
         epochs=1000, max_patience=50, min_stop=100, random_seed=42, gpu=0)
sf.segmentation()
sf.plot_segmentation()
sf.pseudo_Spatiotemporal_Map()
sf.plot_pSM()
```

---

### 2.8 MENDER

| 项目 | 内容 |
|------|------|
| 全称 | Multi-range cEll coNtext DEciphereR |
| 仓库 | https://github.com/yuanzhiyuan/MENDER |
| 论文 | Yuan, Nature Communications 2024 |
| 方法 | **不依赖 GNN/贝叶斯**，用生物学驱动的多尺度细胞邻域上下文表征（记录每个细胞多个半径范围内的细胞状态频率）；优化-free |
| 使用场景 | **大规模、多切片**组织结构识别；百万级细胞图谱；CPU 即可、速度极快（比第二快的方法快 9–139 倍）；自动跨切片对齐标签 |
| 推荐环境名 | `mender_env` |

MENDER 是这批里**最轻量**的，有 pip 包，**不需要 GPU、不需要 PyG**。

```bash
# 1. 建环境
conda create -n mender_env python=3.9 -y
conda activate mender_env

# 2. 先装 squidpy/scanpy（MENDER 基于它们）
mamba install -c conda-forge squidpy scanpy -y
#   复现论文 CCI 部分需 squidpy==1.3.0

# 3. 安装 MENDER（注意 PyPI 包名是 SOMENDER）
pip install SOMENDER==1.1

# 4. 辅助
pip install pygsp ipykernel
```

**使用**：

```python
import MENDER
# 详见官方文档；核心是先有 cell type / cell state 标签，再做多范围上下文聚类
```

> MENDER 的设计前提是你已经有了细胞类型/状态标签（比如先用 Leiden 聚类得到 cell state），它在此基础上做"邻域上下文"的二次聚类来识别组织域。所以它常和别的工具配合使用。

---

### 2.9 Nicheformer

| 项目 | 内容 |
|------|------|
| 全称 | Nicheformer: 单细胞与空间组学的基础模型 (foundation model) |
| 仓库 | https://github.com/theislab/nicheformer |
| 模型权重 | https://huggingface.co/theislab/Nicheformer （约 49M 参数）|
| 论文 | Schaar, Tejada-Lapuerta et al., Nature Methods 2025 |
| 方法 | Transformer 基础模型，在 SpatialCorpus-110M（5700万解离 + 5300万空间细胞，73种组织）上预训练 |
| 使用场景 | 细胞表征学习、空间组成预测、空间标签预测；支持 linear-probing 和 fine-tuning；人/鼠，MERFISH/CosMx/Xenium/10x/CITE-seq/Smart-seq |
| 推荐环境名 | `nicheformer_env` |

⚠️ **这是最重的工具**：需要 torch ≥ 2.5.1、pytorch-lightning、merlin-dataloader、dask-cuda 等，强 GPU 需求，且依赖钉得很死（`numpy==1.26.4`、`pandas==1.5.3`）。建议单独环境、且预留磁盘和显存。

```bash
# 1. 建环境（官方推荐 mamba + python ≥ 3.9）
mamba create -n nicheformer_env python=3.10 -y
mamba activate nicheformer_env

# 2. 先装 PyTorch（torch ≥ 2.5.1，按 CUDA 选）
pip install torch>=2.5.1 --index-url https://download.pytorch.org/whl/cu121

# 3. 克隆并安装（开发版安装）
cd ~/tools && git clone https://github.com/theislab/nicheformer.git
cd nicheformer
pip install -e .

# 4. 下载预训练权重（从 Hugging Face 或 Mendeley Data）
#    见 README "pretraining weights" 链接
```

依赖清单关键项（来自 pyproject.toml）：`anndata, squidpy, pyensembl==2.3.13, torch>=2.5.1, pytorch-lightning>=2.0, numpy==1.26.4, pandas==1.5.3, merlin-core>=23.8, merlin-dataloader>=23.8, dask>=2024.1.1, dask-cuda>=24.2, torchmetrics>=1.4`。

> 注意 `dask-cuda` 在纯 CPU 的 WSL 上可能装不上/用不了。如果你只想做 inference/linear-probing 而不预训练，可以尝试去掉 dask-cuda 相关代码路径。Nicheformer 的定位和前面 11 个"算法工具"不同，它是基础模型——如果你的目标只是聚类基准，可以把它放到最后、甚至作为可选项。

---

## 🔵 WEEK 8–10：R / Bioconductor 三件套

这三个是 R 生态，安装逻辑和 Python 完全不同。**先把第 1.5 节的 R 和系统编译库装好。** 推荐统一在一个 R 环境（或一个 conda R 环境）里把三个都装上，因为它们的依赖（SingleCellExperiment、Seurat、Rcpp 等）大量重叠。

进入 R：`R`（或 `conda activate r_env && R`）

### 2.10 BayesSpace

| 项目 | 内容 |
|------|------|
| 全称 | BayesSpace（贝叶斯空间聚类与分辨率增强） |
| 仓库 | https://github.com/edward130603/BayesSpace |
| Bioconductor | https://bioconductor.org/packages/BayesSpace |
| 方法 | 对基因表达低维表示做聚类，引入空间先验鼓励相邻 spot 聚在一起；可把分辨率"增强"到 sub-spot 级别 |
| 使用场景 | Visium (六边形格点) 和 ST/VisiumHD (方形格点) 的空间聚类 + 分辨率增强（亚 spot 表达插补） |
| 要求 | R ≥ 4.0、Bioconductor ≥ 3.12 |

```r
if (!requireNamespace("BiocManager", quietly = TRUE))
    install.packages("BiocManager")
BiocManager::install("BayesSpace")
```

或开发版：`devtools::install_github("edward130603/BayesSpace")`（macOS 从源码编译需要 Fortran；WSL/Linux 已在 1.4 节装好 gfortran）。

也可用 conda/bioconda：`mamba install -c bioconda bioconductor-bayesspace`

> 平台参数：`platform="Visium"` 用六边形格点；`"ST"` / `"VisiumHD"` 用方形格点。数据要先经 `readVisium` / `spatialPreprocess` 处理。

### 2.11 PRECAST

| 项目 | 内容 |
|------|------|
| 全称 | PRobabilistic Embedding, Clustering, and Alignment for Spatial Transcriptomics |
| 仓库 | https://github.com/feiyoung/PRECAST （作者主仓库；CRAN 也有；`github.com/cran/PRECAST` 是只读镜像）|
| 论文 | Liu et al. |
| 方法 | 把空间因子分析、空间聚类、嵌入对齐三者统一；只需部分共享的 cluster 即可整合多数据 |
| 使用场景 | **多个 ST 数据的整合**（带复杂批次效应等非聚类相关效应）；聚类 + 整合双任务 |
| 要求 | 依赖 Rcpp、RcppArmadillo（需编译环境，1.4 节已备） |

```r
# 方法一：从 CRAN（稳定）
install.packages("PRECAST")

# 方法二：从 GitHub（最新版，截至 2025-08 为 v1.7）
if (!require("remotes", quietly = TRUE)) install.packages("remotes")
remotes::install_github("feiyoung/PRECAST")

# 若 Bioconductor 依赖（如 scater）装不上：
if (!require("BiocManager", quietly = TRUE)) install.packages("BiocManager")
BiocManager::install(c("scater"))
# 若 CRAN 依赖（如 DR.SC）装不上：
install.packages("DR.SC")
```

> PRECAST 在 BenchmarkST 里同样横跨"聚类"和"整合"两个任务。新版本改进了 C++ 计算效率，支持 kmeans 和 mclust 两种初始化。

### 2.12 SpatialPCA

| 项目 | 内容 |
|------|------|
| 全称 | SpatialPCA（空间感知降维） |
| 仓库 | https://github.com/shangll123/SpatialPCA |
| 官网 | http://www.xzlab.org/software.html |
| 论文 | Shang & Zhou, Nature Communications 2022 |
| 方法 | 概率版 PCA + 把位置信息作为额外输入 + 核矩阵显式建模组织位置间空间相关性 |
| 使用场景 | 为 ST 数据生成保留空间相关结构的低维表示，下游可接 walktrap/louvain 聚类、轨迹推断、高分辨率重建；DLPFC、Slide-seq、MERFISH 等都验证过 |
| 安装方式 | GitHub（无 CRAN/Bioc 包） |

```r
library(devtools)         # 没有就先 install.packages("devtools")
install_github("shangll123/SpatialPCA")
```

**典型流程**：`CreateSpatialPCAObject` → `SpatialPCA_buildKernel` → `SpatialPCA_EstimateLoading` → `SpatialPCA_SpatialPCs` → `walktrap_clustering` / `louvain_clustering` → 可选 `SpatialPCA_highresolution`（高分辨率重建）和 `SpatialPCA_Multiple_Sample`（多样本）。

> 示例数据：作者提供了 Google Drive 链接（DLPFC / Slide-seq cerebellum / Slide-seqV2 hippocampus / 人乳腺肿瘤 / Vizgen MERFISH），见仓库 README。

---

## 3. 通用避坑指南（强烈建议读完）

### 3.1 PyG 安装失败（最常见）

症状：`pip install torch_scatter` 卡在编译或报 `error: command 'gcc' failed`。
解决：**永远用预编译 wheel**，先确认 torch 版本和 CUDA 版本，再用对应的 `-f` 链接：

```bash
python -c "import torch; print(torch.__version__, torch.version.cuda)"
# 假设输出 2.0.1 11.8，那么：
pip install torch_scatter torch_sparse torch_cluster torch_spline_conv \
    -f https://data.pyg.org/whl/torch-2.0.1+cu118.html
```

可用的版本组合见：https://data.pyg.org/whl/

### 3.2 rpy2 / mclust 找不到 R

CCST、conST、SEDR、STAligner 的聚类用到 R 的 mclust。
症状：`R_HOME not found` 或 `library mclust not found`。
解决：在**同一个 conda 环境**里装 R 和 mclust，让 rpy2 自动找到：

```bash
conda install -c conda-forge r-base r-mclust rpy2
# 然后验证
python -c "import rpy2.robjects as ro; ro.r('library(mclust)')"
```

### 3.3 CUDA 版本不匹配

WSL 里 `nvidia-smi` 显示的是驱动支持的最高 CUDA 版本，不代表你装的 toolkit 版本。PyTorch 的 cu118/cu121 指的是它自带的 CUDA runtime，只要驱动够新就能跑，**不需要系统再装对应 CUDA toolkit**。所以选 PyTorch 时按"驱动支持的最高版本以内"挑即可。

### 3.4 numpy / pandas 版本冲突

scanpy 新版、Nicheformer (numpy==1.26.4)、老工具 (numpy<1.24) 经常打架。**这正是要每个工具独立环境的原因。** 如果在一个环境里被迫降级 numpy，注意 numba、scikit-learn 也要跟着匹配。

### 3.5 内存与磁盘

WSL2 默认会吃掉大量 Windows 内存。建议在 Windows 用户目录建 `.wslconfig` 限制：

```ini
[wsl2]
memory=24GB
swap=8GB
processors=8
```

12 个 conda 环境 + 模型权重（Nicheformer、DeepST 的预训练 CNN）会占几十 GB，确保 WSL 虚拟磁盘所在盘有 ≥ 100GB 空闲。

### 3.6 环境管理建议

```bash
# 导出环境备份（出问题能快速重建）
conda env export -n ccst_env > ccst_env.yml
# 重建
conda env create -f ccst_env.yml
```

---

## 4. 速查总表

| 周次 | 工具 | 语言 | 安装方式 | PyG? | GPU 建议 | 推荐环境名 | 主仓库 |
|------|------|------|----------|:----:|:--------:|-----------|--------|
| 1–3 | CCST | Python | clone + 依赖 | ✅ | 强烈 | ccst_env | xiaoyeye/CCST |
| 1–3 | DeepST | Python | `pip install deepstkit` | ✅ | 强烈 | deepst-env | JiangBioLab/DeepST |
| 1–3 | conST | Python | vendored | ✅ | 强烈 | const_env | ys-zong/conST |
| 4–7 | CellCharter | Python | `pip install cellcharter` | ❌ | 可选 | cellcharter-env | CSOgroup/cellcharter |
| 4–7 | SEDR | Python | clone + 依赖 | ❌ | 强烈 | sedr_env | JinmiaoChenLab/SEDR |
| 4–7 | STAligner | Python | `pip install STAligner` | ✅ | 强烈 | staligner_env | zhanglabtools/STAligner |
| 4–7 | SpaceFlow | Python | `pip install .` | ✅ | 建议 | spaceflow_env | hongleir/SpaceFlow |
| 4–7 | MENDER | Python | `pip install SOMENDER` | ❌ | 不需要 | mender_env | yuanzhiyuan/MENDER |
| 4–7 | Nicheformer | Python | `pip install -e .` | ❌ | 必须 | nicheformer_env | theislab/nicheformer |
| 8–10 | BayesSpace | R | BiocManager | — | 不需要 | (R/r_env) | edward130603/BayesSpace |
| 8–10 | PRECAST | R | CRAN/GitHub | — | 不需要 | (R/r_env) | feiyoung/PRECAST |
| 8–10 | SpatialPCA | R | devtools GitHub | — | 不需要 | (R/r_env) | shangll123/SpatialPCA |

---

## 5. 任务归类（按你做什么选工具）

- **空间域/聚类（单数据集）**：CCST、DeepST、conST、SEDR、SpaceFlow、SpatialPCA、BayesSpace
- **多样本/多切片整合 + 对齐**：STAligner、PRECAST、DeepST（带 DAN）、CellCharter
- **niche / 组织结构（大规模、多切片、快）**：MENDER、CellCharter
- **降维表征（喂给下游 scRNA 工具）**：SpatialPCA、SEDR
- **基础模型 / 迁移学习 / 表征预测**：Nicheformer
- **分辨率增强（sub-spot 插补）**：BayesSpace
- **轨迹/拟时序 + 空间**：SpaceFlow（pSM）、conST

---

## 6. 参考来源

- BenchmarkST（12 工具中多数的基准来源）：https://github.com/maiziezhoulab/BenchmarkST ，论文 Hu et al., Genome Biol 2024 (PMC11312151)
- 各工具官方 GitHub 仓库（见上表）与对应论文
- PyG wheel 索引：https://data.pyg.org/whl/

> 免责声明：以上版本号（torch / python / CUDA）为撰写时各仓库 README 的推荐值，实际安装请以你 clone 时仓库内的 `requirements.txt` / `environment.yml` / `pyproject.toml` / `DESCRIPTION` 为准——这些工具更新较快，钉死的版本可能随时变化。建议每装一个工具，先打开它仓库里的依赖文件核对一遍。
