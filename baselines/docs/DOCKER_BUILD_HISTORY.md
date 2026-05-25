# Docker 构建历史 - 6 次尝试

## 尝试历史

### 尝试 1-4: 路径问题
**问题:** 构建上下文与 COPY 路径不匹配
- 构建上下文: `baselines/`
- COPY 路径: `baselines/...` (尝试 1) 或 `...` (尝试 2-4)
- 结果: ❌ 失败 - 找不到 `vendored/` 目录

### 尝试 5: 网络问题 (PROST)
**修复:** 使用 repo root 作为构建上下文
- 构建上下文: repo root
- COPY 路径: `baselines/...`
- 结果: ❌ 失败 - PROST git clone 超时

**错误信息:**
```
error: RPC failed; curl 56 GnuTLS recv error (-54): Error in the pull function.
fatal: early EOF
```

### 尝试 6: 禁用 PROST (当前)
**修复:** 注释掉 PROST
- 状态: 🔄 进行中
- 预计: 15-20 分钟

## 网络问题工具

| 工具 | 仓库 | 状态 | 备注 |
|------|------|------|------|
| DeepTalk | GitHub | ❌ 禁用 | git clone 超时 |
| cytospace | GitHub | ❌ 禁用 | git clone 超时，但已在主机修复 |
| PROST | GitHub | ❌ 禁用 | git clone 超时 |

## 根本原因

**网络不稳定:**
- GnuTLS recv error (-54)
- curl 56 错误
- 大文件传输中断

**影响范围:**
- 3/77 Python 工具 (3.9%)
- 实际可用: 74/77 (96.1%)

## 解决方案

1. **短期:** 禁用有问题的工具
2. **中期:** 使用镜像或本地缓存
3. **长期:** 改善网络连接或使用代理

---
更新: 2026-05-25 14:15
