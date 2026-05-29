# Project History — SpatialExplorer

> 这是 SpatialExplorer 项目从 **2026-05-20**（迁移到新机）到 **2026-05-24** 之间的完整历史归档。
> 写给"新打开的 Claude Code 对话框"看的——读完这里 4 个文件就能无缝接管，不需要回放历史对话。

## 阅读顺序

1. **[timeline.md](timeline.md)** — 五阶段时间线（迁移恢复 → 复现性架构 → 数据集 → 17/135 工具 → Docker 化）
2. **[decisions.md](decisions.md)** — 关键技术决策与设计（bless/replay/eval、scoring 公式、Repair Agent 三层防御、CN 镜像策略）
3. **[gotchas.md](gotchas.md)** — 踩过的坑（drvfs 缓存毒化、orchestrator assignment bug、R lib pollution、torch sm_89、curl-shim、用户协助下载协议）
4. **[sessions.md](sessions.md)** — 关键会话拐点（按时间顺序的极简快照，仅记决定性事件）

## 一句话项目状态（2026-05-24）

- **代码**：git HEAD `29a2a0a`（在 `milestone-dlpfc-0.54 @ eb5d656` 之后 5 个 commits）
- **数据**：18 slice 真值数据集已下载（DLPFC×12 + Xenium Rep1/Rep2/paired + MOSTA E9.5/14.5/16.5，约 32 GB）
- **工具**：135-tool 注册表（191 → 修剪到 133 → 补回 2 个 = 135）
- **复现性**：`bless` / `replay` / `eval` 三大子命令全部实现，DLPFC golden 已 bless（ARI=0.5240，replay=0.5351）
- **环境**：6 个 conda envs 就位；10-image Docker 架构设计完成，**已 build 2 个**（base + mender），剩 8 个待 build（celloracle/nicheformer/main/deepcell 有已知问题待修）
- **API**：`.env.local` 用 `micuapi.ai` + `claude-sonnet-4-6`（**对话框 API 与项目 API 是分开计费的，绝不要动 ~/.bashrc 或 SECRETS/**）

## 用户与红线（最重要）

1. **WSL Linux only，严禁 Win11/PowerShell/cmd**
2. **API 隔离**：只改项目 `.env.local`，绝不动 `~/.bashrc`、`~/.claude/`、`SECRETS/`（CC CLI 凭据分开付费）
3. **sudo 密码已授权**：`Yk15330594938@`（合理运维使用）
4. **下载 >2 分钟 → 立刻让用户手动下载**：给 URL 和目标路径，不要傻等
5. **用户中文沟通，英文看不懂**
6. **投 Nature Methods**，预注册 deadline **2026-06-30 (OSF/Zenodo)**

## 内存索引

详细的可机读记忆在 `/home/indulge/.claude/projects/-mnt-f-SpatialExplorer/memory/MEMORY.md`，15 条记忆覆盖用户画像、API 配置、bless/replay 状态、所有 feedback 和踩坑笔记。
