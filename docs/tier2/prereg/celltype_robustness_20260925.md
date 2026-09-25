# 预注册：细胞类型"超过"的稳健性（描述性）

写于 2026-09-25 05:06，**在计算任何成员分数、启动任何重复运行之前**。

## 动机

- 主表细胞类型行只有一个数据集（MERFISH 下丘脑，6.4 万细胞）、一次运行：STAMapper 的 5 成员逐细胞多数投票共识，准确率 0.8801，对论文 STAMapper 0.863，按主表规则"超过"（≥ 0.868）。
- STAMapper 的训练本身不设种子，逐次结果会变。项目此前已见过同一判准单次判 FAIL、重复 3 次判 PASS 的情况。
- 因此需要知道：这一判定在重复运行之间是否站得住。

## 做法（事先定死）

1. **已有运行的成员**：`outputs/full_20260923/cell_type_annotation/celltype_merfish_hypothalamic_full` 的 5 个成员分别打分。
   - 打分器与主表相同（`core8_figures.compute_celltype_metric`）。
   - 该运行的打分缓存已按惯例删除，所以由数据集登记的输入 h5ad 重建：按模板的写法生成 `obs['celltype_stamapper_labels']`（按细胞 ID 对齐，未覆盖记 `unassigned`），`uns['cell_type_annotation_adapter']['output_csv']` 指向被打分的 CSV。
   - **有效性前提**：用同一重建给该运行的共识 CSV 打分，准确率与 macro-F1 必须与其 `score.json` 一致到小数点后 4 位（0.8801 / 0.6098）。不一致则本项作废，只记录不一致本身。
2. **两次独立重复**：命令、配置与 F 阶段完全相同。
   - `verify_dataset_matrix.py --function cell_type_annotation --tool stamapper --fidelity benchmark --datasets celltype_merfish_hypothalamic_full --timeout 21600`。
   - 输出到新目录 `outputs/repeat_20260925_celltype_r2`、`..._r3`。
   - 经车道调度器串行运行。
   - 每次的共识由流水线钩子照常打分；成员按第 1 项的方法打分，同样先过有效性前提。
3. 不据这些数字调任何参数、不改成员数、不挑运行。

## 报告

- 3 次共识准确率（F 阶段 + 两次重复）的逐个值、均值与范围。
- 全部成员（最多 15 个）单次准确率的均值 ± 标准差与范围。
- 每个值对论文 0.863 的判定，按主表规则：超过 ≥ +0.005，达到 ≥ −0.01。

## 与主表的关系

主表细胞类型行仍是事先登记的 F 阶段运行，判定不改。无论结果如何，都在主表旁加一条稳健性注记，写明 3 次共识的值与均值：

- 若 3 次共识的均值 < 0.868，注记明确写"超过"在重复运行间不稳健；方法说明草稿同样写明。
- 若任一次重复运行失败（超时、崩溃），如实记录；不补跑第 4 次替代。
