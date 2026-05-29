# Gotchas — 踩过的坑

每条记 **症状 / 根因 / 修复**。新会话遇到类似症状直接对照。

---

## G1 — WSL drvfs / NTFS 缓存毒化

**症状**：在 `/mnt/f/...` 下 `rm -rf outputs/.bless/dlpfc` 后，重新 `mkdir outputs/.bless/dlpfc` 报 `FileExistsError`，即使 `ls`/`stat`/`os.path.isdir` 都说目录不存在。

**根因**：WSL2 drvfs/9p 对 dotfile 路径有 metadata 缓存 bug。`rm -rf` 之后 inode cache 不刷。

**修复**：
- `reproducibility/bless.py::_safe_mkdir()` 用 try/except + `os.path.isdir` 二次验证
- 终极方案：用 `SE_OUTPUTS_BLESS_DIR=outputs/bless_v2` 环境变量绕开 dotfile 路径

---

## G2 — Orchestrator `consistency_issues = ...` 静默吞掉 hard-validator

**症状**：Stage-2 加了 `validate_spatial_domain_step` hard validator，但 inject_fix_step 从不触发。

**根因**：`orchestrator.py:849`（旧代码）`sr.consistency_issues = self._check_plan_execution_consistency(...)` 是赋值，把之前 hard validator 写进去的 issues 整个覆盖了。

**修复**：改 `.extend()`：
```python
new_issues = self._check_plan_execution_consistency(step, sr.findings) or []
if new_issues:
    sr.consistency_issues.extend(new_issues)
```
**Memory note**: `feedback_consistency_issues_assignment.md`。

---

## G3 — micuapi.ai vs timicc.com vs mzlone.top 三轮 API 轮转

**症状**：
- timicc.com：`No available accounts: this group only allows Claude Code clients`（认 OAuth signature，不只 UA）
- mzlone.top：`/v1/models` 返回空列表，key 没绑模型
- micuapi.ai：充值前 `用户额度不足`，充值后正常

**最终**：用户选 `micuapi.ai`，**对话 API 和项目 API 是分开的两套 token**：
- 对话（CC CLI）：`~/.bashrc` / `~/.claude/`，绝不能动
- 项目（litellm）：`.env.local`，可以改

**Memory note**: `project_api_config.md`、`feedback_operational.md`。

---

## G4 — `instructor + litellm` JSON parse 偶发失败

**症状**：vendored CellVoyager 里 `legacy.py` 用 `instructor` + `litellm` 偶尔 JSON 解析炸。

**修复**：`vendored/cellvoyager/execution/legacy.py` Patch 2 catch 这个 error，回退到 raw `litellm.completion` + `_extract_json()`。**不要再动**。

---

## G5 — `response_format={"type":"json_object"}` 不被 Anthropic 代理支持

**症状**：直接传给 litellm 会 400。

**修复**：`agents/llm_utils.py::_extract_json()` 自己处理，从 raw text 抽 JSON。

---

## G6 — R 4.6 user lib vs conda R 4.3 ABI 不兼容

**症状**：在 `r_spatial` conda env 里 `library(BayesSpace)` 报 `undefined symbol: R_getVarEx` 或 `undefined symbol: NO_REFERENCES`。

**根因**：`~/.Renviron` 设了 `R_LIBS_USER=/home/indulge/R/library`，那里面装的是 R 4.6 build 的 Rcpp/Biobase；conda env 的 R 4.3 会先从 `R_LIBS_USER` 加载，ABI 不匹配。

**修复**：所有 R 调用前 set：
```bash
R_ENVIRON_USER=/dev/null
R_LIBS_USER=/home/indulge/miniforge3/envs/r_spatial/lib/R/library
R_LIBS_SITE=/home/indulge/miniforge3/envs/r_spatial/lib/R/library
```
`baselines/runners/r_tool_runner.py::_R_ENV_OVERRIDE` 已固化。

---

## G7 — torch 1.11 cu102 wheel 不支持 sm_86+（RTX 4090 = sm_89）

**症状**：`legacy_pyg` env 里跑 CCST/conST/SpaceFlow，CUDA kernel launch fail。

**修复**：runner 顶部 set `os.environ["CUDA_VISIBLE_DEVICES"] = ""` 强制 CPU（在 import torch 之前）。性能损失但保证能跑。

---

## G8 — WSL2 + torch 2.1 STAGATE 训练末尾 CUDA driver assert

**症状**：STAligner 训练到 epoch 996/1000 报 `RuntimeError: handle_0 INTERNAL ASSERT FAILED at "../c10/cuda/driver_api.cpp":15`。

**根因**：WSL2 CUDA driver 偶发 bug。

**修复**：`os.environ["CUDA_VISIBLE_DEVICES"] = ""` 强制 CPU。

---

## G9 — `nicheformer-src` pip install 触发 numpy 源码编译

**症状**：`pip install -e nicheformer-src` 会拉 `datasets` → `pyarrow` 源码编译失败。

**根因**：conda 装的 pyarrow 不被 pip 在新 subprocess 里识别。

**修复**：先 `pip install --no-deps nicheformer`，缺什么手动补；或在 yml 用 `pip:` 显式列依赖不要 editable。

---

## G10 — DeepST 没有 setup.py（vendored 时漏了）

**症状**：`pip install -e .` 失败。

**修复**：自己写一个 `baselines/tools_src/DeepST-main/setup.py`，包名叫 `deepstkit`。

---

## G11 — STAligner 上游 bug：`Transfer_pytorch_Data` 被引用未导入 + `save_loss` 同样

**症状**：`NameError: name 'Transfer_pytorch_Data' is not defined` / `name 'save_loss' is not defined`。

**修复**：runner 里 monkey-patch 注入：
```python
import STAligner.train_STAligner as _stl_train
_stl_train.Transfer_pytorch_Data = _Transfer_pytorch_Data
train_STAGATE.__globals__["Transfer_pytorch_Data"] = _Transfer_pytorch_Data
train_STAGATE.__globals__.setdefault("save_loss", False)
```

---

## G12 — conST `from src import` 与项目 `src/` 冲突

**症状**：`from src import model, graph_func, utils_func` 报 ModuleNotFoundError 或加载错 module。

**修复**：smoke 测试用 `os.chdir(<conST_dir>) + sys.path.insert(0, '.')`，避开项目 `src/`。

---

## G13 — SpaGE 双层包结构

**症状**：`from SpaGE.SpaGE import main` 触发 `principal_vectors.py` 里 `from dimensionality_reduction import ...`（裸 import）。

**修复**：PYTHONPATH 设 `vendored/SpaGE:vendored/SpaGE/SpaGE`（冒号拼接两层），import 用 `from SpaGE import main`。

---

## G14 — MENDER `AnnData.concatenate` 给 obs_names 加 "-0" 后缀

**症状**：reindex 全部失败（变 unassigned）。

**修复**：runner 里检测后缀剥掉再 reindex。

---

## G15 — DockerHub 中国大陆封锁

**症状**：`FROM ubuntu:22.04` 报 `failed to resolve reference "docker.io/library/ubuntu:22.04"... read: connection reset by peer`。

**修复**：`/etc/docker/daemon.json` 加 mirror：
```json
{
  "registry-mirrors": [
    "https://docker.m.daocloud.io",
    "https://docker.1panel.live",
    "https://hub-mirror.c.163.com",
    "https://mirror.ccs.tencentyun.com"
  ]
}
```
`sudo systemctl restart docker`。**163 和 Tencent 实际生效，BFSU 偶发 connection failed**。

---

## G16 — Bioconductor 数据包 `installBiocDataPackage.sh` 卡死

**症状**：conda mamba env create 在 step 11 卡 30 分钟没动，`docker exec` 进去看 curl 卡在 `mghp.osn.xsede.org` 重定向。

**根因**：post-link hook 从 OSN object storage 拉数据包，OSN 在 CN 是 8-10 KB/s。

**修复**：`Dockerfile.r_spatial` 把 `/usr/bin/curl` 替换成 bash shim，命中本地 `/opt/bioc_data_cache/<file>` 就 `cp` 出来：
```bash
RUN mv /usr/bin/curl /usr/bin/curl.real && \
    printf '%s\n' \
      '#!/bin/bash' \
      'out=""; url=""' \
      'for ((i=1; i<=$#; i++)); do' \
      '  a="${!i}"' \
      '  if [ "$a" = "-o" ]; then j=$((i+1)); out="${!j}"; fi' \
      '  case "$a" in https://*|http://*) url="$a";; esac' \
      'done' \
      'if [ -n "$url" ] && [ -n "$out" ]; then' \
      '  fn=$(basename "$url")' \
      '  cached="/opt/bioc_data_cache/$fn"' \
      '  if [ -f "$cached" ]; then cp "$cached" "$out"; exit 0; fi' \
      'fi' \
      'exec /usr/bin/curl.real "$@"' \
      > /usr/bin/curl && chmod +x /usr/bin/curl
```

---

## G17 — R 4.3 `remotes::install_github()` 默认 60s timeout 不够

**症状**：codeload.github.com 在 CN 是 20-200 KB/s，5 MB tarball 跑 60s 还没下完，install_github 直接 `download from 'X' failed`。

**修复**：`r_spatial_postinstall.R` 顶部加：
```r
options(timeout = 900,
        download.file.method = "wget",
        download.file.extra = "--tries=5 --timeout=30 --waitretry=10 -c")
```
libcurl/internal 方法会在 60s 中断，wget 不会。

---

## G18 — Giotto 要 R≥4.5，conda r_spatial 是 R 4.3

**症状**：`remotes::install_github("drieslab/Giotto")` 报 `GiottoUtils requires R >= 4.5.0`。

**修复**：`r_spatial_postinstall.R` 注释掉 Giotto。Bioconductor 3.18 配 R 4.3 是定型组合，不能改。

---

## G19 — `deepcell-tf==0.12.10` PyPI 没有

**症状**：`pip install deepcell-tf==0.12.10` fail，PyPI 最高 `deepcell-tf` 已下架，`deepcell` 最高 0.9.2。

**修复**：用 git+ 装 GitHub release：
```yaml
- pip:
  - git+https://github.com/vanvalenlab/deepcell-toolbox.git@0.12.1
  - git+https://github.com/vanvalenlab/deepcell-tf.git@0.12.10
```

---

## G20 — velocyto wheel build 缺 numpy/cython（celloracle 装时）

**症状**：`celloracle.yml` 里 velocyto 是依赖，pip wheel build 时 `ImportError: No module named numpy`。

**修复（迁移阶段已用过）**：分两步，先装 `numpy setuptools cython`，再 `pip install velocyto --no-build-isolation`。或者干脆 `--no-deps` 装 celloracle，velocyto 单独处理。

---

## G21 — `load_dotenv(..., override=True)` 不能覆盖 parent shell 的 env

**症状**：切换 `.env.local` 的 `ANTHROPIC_MODEL` 之后，agent 还在用旧 model。

**根因**：`load_dotenv(override=True)` 只覆盖 dotenv 文件里的项，但 parent shell 已经 set 过的会优先。

**修复**：切换前先 `unset ANTHROPIC_MODEL ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN`，再 source 或重启 agent。

---

## G22 — DLPFC `.h5` 实际是 `.h5ad` 格式

**症状**：`sc.read_visium()` 失败。

**修复**：`run_agent.py::_load_data` 检测后 fallback 到 `sc.read_h5ad()`。

---

## G23 — Breast cancer `.h5` 是真 10x 格式（与 DLPFC 相反）

**症状**：`sc.read_h5ad()` raise。

**修复**：fallback 到 `sc.read_visium()`。

---

## G24 — Skill template `.format()` 与 `{}` 字面量冲突

**症状**：`open(template).read().format(**ctx)` 报 KeyError 因为 markdown 里有花括号。

**修复**：模板里所有字面量花括号写成 `{{` 和 `}}` 转义。
