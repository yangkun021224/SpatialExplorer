# 下载清单：让 SpatialDE2 用 GPU 运行（TensorFlow 2.15.1 的 CUDA 依赖）

整理于 2026-09-24 21:22。数据来源：PyPI 的包元数据（`https://pypi.org/pypi/<包>/<版本>/json`），版本由 TensorFlow 2.15.1 的 `and-cuda` 附加依赖固定。

## 为什么需要

- 用途：SVG 工具 SpatialDE2 在 svg_23（2.5 万点）、svg_24（2.9 万点）上用 CPU 跑时 TensorFlow 内存不足（要分配 n×n 张量）。
  论文的 SpatialDE2 是在 GPU 上跑的（表 S3：4 万点、显存 16.6 GB），本机显卡为 RTX 4090（24 GB 显存）。
- 目标环境：`/mnt/f/Resource/SpatialExplorer_Standalone/.venvs/paperbest_tf_py310`（Python 3.10.20，已装 `tensorflow==2.15.1`，但没有任何 NVIDIA 运行库，
  所以 `tf.config.list_physical_devices('GPU')` 目前为空）。
- 不需要装系统级 CUDA：这些 pip 包自带 CUDA 12.2 运行库与 cuDNN 8.9，WSL 里的 NVIDIA 驱动已可用（`nvidia-smi` 正常）。

## 一、需要你下载的大文件（大于 50 MB，共 7 个，约 1,802 MB）

| # | 包 | 版本 | 大小 | 文件名 | 下载链接 | sha256 |
|---:|---|---|---:|---|---|---|
| 1 | nvidia-cudnn-cu12 | 8.9.4.25 | 720.1 MB | `nvidia_cudnn_cu12-8.9.4.25-py3-none-manylinux1_x86_64.whl` | https://files.pythonhosted.org/packages/fa/d7/f46bd08337201ec875bda25e29fcb65d26bdc6d0be306dc33fc0b092faa6/nvidia_cudnn_cu12-8.9.4.25-py3-none-manylinux1_x86_64.whl | `9f882d5b11753c566fd32427839089eb4f8ba7a58c28446ad359e32c40229723` |
| 2 | nvidia-cublas-cu12 | 12.2.5.6 | 417.8 MB | `nvidia_cublas_cu12-12.2.5.6-py3-none-manylinux1_x86_64.whl` | https://files.pythonhosted.org/packages/b6/6a/e8cca34f85b18a0280e3a19faca1923f6a04e7d587e9d8e33bc295a52b6d/nvidia_cublas_cu12-12.2.5.6-py3-none-manylinux1_x86_64.whl | `f448d8db463f9a2c7dd9a1e607c0961d3e95f825b86839c5882f7d073d406df0` |
| 3 | nvidia-cusparse-cu12 | 12.1.2.141 | 195.3 MB | `nvidia_cusparse_cu12-12.1.2.141-py3-none-manylinux1_x86_64.whl` | https://files.pythonhosted.org/packages/a9/b4/21af603eba3a803276bbcbbc41d6cf3a20919a2807217084cacef13ec779/nvidia_cusparse_cu12-12.1.2.141-py3-none-manylinux1_x86_64.whl | `4e13d6a51d2303dcb2a023ba09546811161f0334fc64e13689397bbd3b1eb126` |
| 4 | nvidia-nccl-cu12 | 2.16.5 | 188.7 MB | `nvidia_nccl_cu12-2.16.5-py3-none-manylinux1_x86_64.whl` | https://files.pythonhosted.org/packages/da/ca/2894fe71d9773405746268a4e9fddfb57643c4cf2ac3f38d528bfb3e8af0/nvidia_nccl_cu12-2.16.5-py3-none-manylinux1_x86_64.whl | `84695a4248138fb2ca12f5fd3defe986e790e71ccdaad51b2ca34ca4e83ef421` |
| 5 | nvidia-cusolver-cu12 | 11.5.2.141 | 124.9 MB | `nvidia_cusolver_cu12-11.5.2.141-py3-none-manylinux1_x86_64.whl` | https://files.pythonhosted.org/packages/1f/af/29126e0bae18bad59fe4018c2e32fd5d7ec0aa354a4b1e08c051515a25d1/nvidia_cusolver_cu12-11.5.2.141-py3-none-manylinux1_x86_64.whl | `5a85c4653ce34339a5688137f494a0f903e0f0532418550998167f00844161da` |
| 6 | nvidia-cufft-cu12 | 11.0.8.103 | 98.6 MB | `nvidia_cufft_cu12-11.0.8.103-py3-none-manylinux1_x86_64.whl` | https://files.pythonhosted.org/packages/8f/86/311c32926aa321ebc169d6c910a1ecd30339ae198014e0d4a7cf448f6ce9/nvidia_cufft_cu12-11.0.8.103-py3-none-manylinux1_x86_64.whl | `72e961e578f9be9e316ccb4db8652c421dd0b57442624faa71061d452f449a67` |
| 7 | nvidia-curand-cu12 | 10.3.3.141 | 56.5 MB | `nvidia_curand_cu12-10.3.3.141-py3-none-manylinux1_x86_64.whl` | https://files.pythonhosted.org/packages/c1/2c/9677fd666335801f565505bf831891b6ac6f645fe9e7689acc7d09f9a7fb/nvidia_curand_cu12-10.3.3.141-py3-none-manylinux1_x86_64.whl | `7b6bad6817b5df2a6f5ec221206fb895d9195fdd7d2443f3e86554108c141a0a` |

**放到这个目录**（新建）：

- WSL 路径：`/mnt/f/Resource/SpatialExplorer_Standalone/downloads/tf215_cuda_wheels/`
- Windows 路径：`F:\Resource\SpatialExplorer_Standalone\downloads\tf215_cuda_wheels\`

文件名保持原样（pip 按文件名识别版本与平台）。`downloads/` 不入 git。

## 二、小文件（不大于 50 MB，共 5 个，约 80 MB）

安装时 pip 会自动从 PyPI 取这些；想一并离线准备的话，也放进同一目录。

| 包 | 版本 | 大小 | 文件名 | 下载链接 |
|---|---|---:|---|---|
| nvidia-cuda-nvrtc-cu12 | 12.2.140 | 23.4 MB | `nvidia_cuda_nvrtc_cu12-12.2.140-py3-none-manylinux1_x86_64.whl` | https://files.pythonhosted.org/packages/cb/84/bb975ca63e3d4017824ad3d62e141db8492bc53cec6dc84705fb0650c22d/nvidia_cuda_nvrtc_cu12-12.2.140-py3-none-manylinux1_x86_64.whl |
| nvidia-cuda-nvcc-cu12 | 12.2.140 | 21.3 MB | `nvidia_cuda_nvcc_cu12-12.2.140-py3-none-manylinux1_x86_64.whl` | https://files.pythonhosted.org/packages/a7/a5/1b48eeda9bdc3ac5bf00d84eca6f31b568ab3da9008f754bf1fdd98ee97b/nvidia_cuda_nvcc_cu12-12.2.140-py3-none-manylinux1_x86_64.whl |
| nvidia-nvjitlink-cu12 | 12.2.140 | 20.2 MB | `nvidia_nvjitlink_cu12-12.2.140-py3-none-manylinux1_x86_64.whl` | https://files.pythonhosted.org/packages/0a/f8/5193b57555cbeecfdb6ade643df0d4218cc6385485492b6e2f64ceae53bb/nvidia_nvjitlink_cu12-12.2.140-py3-none-manylinux1_x86_64.whl |
| nvidia-cuda-cupti-cu12 | 12.2.142 | 13.9 MB | `nvidia_cuda_cupti_cu12-12.2.142-py3-none-manylinux1_x86_64.whl` | https://files.pythonhosted.org/packages/cf/27/7c2f33b4fbab658117fce3b029f44cce7886fc5a50f526a81b4b0436af02/nvidia_cuda_cupti_cu12-12.2.142-py3-none-manylinux1_x86_64.whl |
| nvidia-cuda-runtime-cu12 | 12.2.140 | 0.8 MB | `nvidia_cuda_runtime_cu12-12.2.140-py3-none-manylinux1_x86_64.whl` | https://files.pythonhosted.org/packages/95/46/6361d45c7a6fe3b3bb8d5fa35eb43c1dcd12d14799a0dc6faef3d76eaf41/nvidia_cuda_runtime_cu12-12.2.140-py3-none-manylinux1_x86_64.whl |

## 三、下载后我来做的事（供核对）

```bash
cd /mnt/f/Resource/SpatialExplorer_Standalone
sha256sum downloads/tf215_cuda_wheels/*.whl          # 与上表 sha256 逐个核对
.venvs/paperbest_tf_py310/bin/python -m pip install --find-links downloads/tf215_cuda_wheels "tensorflow[and-cuda]==2.15.1"
.venvs/paperbest_tf_py310/bin/python -c "import tensorflow as tf; print(tf.config.list_physical_devices('GPU'))"
```

- 大文件从本地目录安装，小文件由 pip 从 PyPI 取（走现有网络环境，不加任何绕过参数）。
- 安装后磁盘约增加 3–4 GB（解压后）；F 盘当前剩余约 59 GB（已用 97%）。

## 四、对评估的影响（事先说明）

O2（SVG）已经定稿：主表 R3 用 4 个工具（SPARK-X、Moran's I、Spanve、scGCO），SpatialDE2 因 svg_23、24 失败出池。
若装好 GPU 后 SpatialDE2 在这两个数据集上跑通，把它加回来属于看到最终结果之后的池子变动，因此只作为**另行预注册的次要分析**
（5 工具池的 R3'）报告，**主表不因此改动**；这一条会在运行前写进 `prereg/svg_ensemble_20260923.md`。
