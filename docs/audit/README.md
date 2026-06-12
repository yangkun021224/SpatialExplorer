# Audit Docs

更新时间：2026-06-02

本目录只保留审计历史和复现性证据，不作为当前 benchmark 路线的唯一执行依据。当前执行顺序以：

- `docs/README.md`
- `docs/CURRENT_PROJECT_STATUS.md`
- `docs/tool_strategy/AGENT_WORKFLOW_AND_ROADMAP_20260602.md`
- `docs/validation_audits/REPRESENTATIVE_EXECUTION_TABLE_20260602.md`
- `docs/tool_strategy/PLANNER_CONTRACT_SMOKE_AUDIT_20260602.md`

为准。

## 文件状态

| 文件 | 当前状态 | 使用方式 |
|---|---|---|
| `data_identity_audit.md` | 已被 SDMBench Data ID 1-34 主线取代 | 只用于追溯 DLPFC、早期 Xenium/MOSTA 数据身份判断 |
| `fidelity_audit_smoke.md` | DLPFC baseline runner 复现性历史证据 | 可用于说明 GraphST/STAGATE runner 曾经过 DLPFC fidelity check，但不能替代当前 SDMBench target matrix |
| `literature_baselines.csv` | 旧 baseline 摘录表 | 只做历史参考；当前主表必须使用 target matrix 中带 `value_type`、`source_file`、`source_row` 的数值 |

## 强制规则

- 不再从本目录直接抽取主结果表数值。
- 不把 rank-only、figure-only、aggregate-only 结果写成严格逐切片 paper baseline。
- 新的 benchmark / contract 证据应进入 `docs/validation_audits/` 或 `docs/tool_strategy/`，并记录数据集、工具、指标、输出路径和证据等级。
