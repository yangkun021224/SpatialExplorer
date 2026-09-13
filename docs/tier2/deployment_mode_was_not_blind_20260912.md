# `--treat-unlabeled` was not blind, and the blind measurement had not been taken yet

写于 2026-09-12，在跑盲跑验证**之前**发现并修复。

---

## 一、要测什么

上一片的共识 ARI 0.6550 是在 **k=7 已知**的条件下拿到的：`--benchmark` 模式把标注类数递给
流程，梯级 `[6,7,8]` 正好罩住答案。真部署没有这个数字。

盲跑条件下 K̂ 给 4、梯级 `[3,4,5]`，分数必然不同。**这个数一次都没测过**，所以要用
`--treat-unlabeled` 跑一次。

## 二、发现：这个开关没有让流程变盲

`--treat-unlabeled` 原本只做一件事：

```python
DATASETS[args.dataset] = {**DATASETS[args.dataset], "ground_truth_col": None}
```

这**关掉了打分**，没有关掉标注。两条通道原样穿过去，而且**都是每个 LLM prompt 里的明文**：

**通道一 — obs 列还在。** `native_obs_cols` 白名单里显式列着 `original_domain`，所以
`clean_obs` 不会丢它。而 `_load_data` 给模型的数据摘要会把前五个分类列连类别一起打出来：

```
obs columns: [..., 'original_domain', ...]
  original_domain: 7 categories — ['Layer1', 'Layer2', ...]
```

**通道二 — 论文摘要直接写着答案。** `dlpfc151673_visium` 的 `paper_summary`：

> "Maynard et al. 2021. 10x Visium DLPFC slice 151673. **7 manually annotated regions:
> cortical layers L1-L6 + white matter (WM).**"

用正则在整个数据集注册表上扫了一遍，**124 个带标注的数据集里有 14 个**的 `paper_summary`
把类数写成了英文，其中就包括我即将用来做盲跑验证的这一片。

**通过这两条通道中的任何一条测出来的"盲跑成绩"，都不是盲跑成绩。**

## 三、修法

`_apply_deployment_mode(ds) -> dict`：

| 字段 | 处理 | 理由 |
|---|---|---|
| `ground_truth_col` | → `None` | 原有行为，关掉打分 |
| `native_obs_cols` | 移除该列 | `clean_obs` 随即把列丢掉，**真值只留在源文件里**，流程不打开它 |
| `paper_summary` | → `tissue_context` | 组织和平台是真部署也有的输入元数据；"7 个人工标注区域"不是 |
| `_withheld_ground_truth_col` | 记下扣掉的是什么 | 扣了什么必须留痕 |

日志逐项打印扣了什么。

## 四、随之而来的：打分改从源文件 join

盲跑的产物里**不再有真值列**——这正是目的。`scripts/score_blind_run.py` 因此加了
`--truth-from <源 h5ad>`，按 obs index join 回来，**在所有决定都做完之后**。
barcode 对不齐就直接拒绝打分，不做部分 join。

**join 路径已验证**：对同一片已知结果的运行强制走 join 分支，三列 ARI 与原地读取
**逐位相同**（0.6550 / 0.6477 / 0.5850）。

## 五、顺带补上的审计痕迹

`result.json` 此前**没有任何字段记录 K 从哪来**——只有 `run_log.txt` 里的一行 print。
"K 是从样本估出来的"这个说法必须从产物里可查，不能靠信日志。

新增 `report.domain_count_provenance`，**在所有分支上都写**（包括估计器没跑的 GT 分支），
记 `n_classes` / `source` / `ladder` / 完整自检字典。

## 六、测试

`tests/trace_st/test_deployment_mode_is_blind.py`，**对着真实注册表参数化，374 条**：

- 标注列确实从 obs 里消失（不只是不打分）
- 部署态摘要不再写出类数（正则对 124 个数据集逐一检查）
- 组织/平台/路径等合法输入元数据**保留**——把这些也删掉是在测一个没人面对的残疾条件
- 注册表原条目不被就地改动

`tests/trace_st/test_dependency_removal.py` 加两条，其中一条用 AST 断言 provenance
**不在** `if estimate is not None` 里面。这条做过变异测试：把赋值缩进进去，测试**失败**；
还原，通过。

## 七、这条改动会不会动已有数字

不会。`--benchmark` 模式和默认模式都不经过 `_apply_deployment_mode`，
run19 的 12 片全部走 `ground_truth` 分支，`domain_count_provenance` 只是多写一个字段。
