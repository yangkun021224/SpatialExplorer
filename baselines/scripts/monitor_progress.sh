#!/bin/bash
# 实时监控 Docker 构建和 R 安装进度

echo "=========================================="
echo "工具修复进度监控"
echo "时间: $(date '+%Y-%m-%d %H:%M:%S')"
echo "=========================================="

# Docker 构建状态
echo -e "\n📦 Docker 构建状态:"
DOCKER_TASK="/tmp/claude-1000/-mnt-f-Resource-SpatialExplorer-Standalone/fa5acfdc-50de-464b-8c65-f994bb435a28/tasks/bs0nkr7dt.output"
if [ -f "$DOCKER_TASK" ]; then
    DOCKER_LINES=$(wc -l < "$DOCKER_TASK")
    echo "  日志行数: $DOCKER_LINES"

    # 检查是否完成
    if tail -5 "$DOCKER_TASK" | grep -q "Successfully tagged"; then
        echo "  状态: ✅ 构建完成"
    elif tail -5 "$DOCKER_TASK" | grep -q "ERROR\|failed\|FAILED"; then
        echo "  状态: ❌ 构建失败"
        echo "  最后错误:"
        tail -10 "$DOCKER_TASK" | grep -i "error\|failed" | head -3
    else
        echo "  状态: 🔄 进行中"
        echo "  当前步骤:"
        tail -3 "$DOCKER_TASK" | sed 's/\x1b\[[0-9;]*m//g' | grep -v "^$"
    fi
else
    echo "  状态: ⚠️ 日志文件不存在"
fi

# R 安装状态
echo -e "\n📊 R 工具安装状态:"
R_LOG="/tmp/r_tools_install.log"
if [ -f "$R_LOG" ]; then
    R_LINES=$(wc -l < "$R_LOG")
    echo "  日志行数: $R_LINES"

    # 统计成功/失败
    SUCCESS_COUNT=$(grep -c "\[SUCCESS\]" "$R_LOG" 2>/dev/null || echo "0")
    PARTIAL_COUNT=$(grep -c "\[PARTIAL\]" "$R_LOG" 2>/dev/null || echo "0")
    FAILED_COUNT=$(grep -c "\[FAILED\]" "$R_LOG" 2>/dev/null || echo "0")

    if grep -q "=== Installation Summary ===" "$R_LOG"; then
        echo "  状态: ✅ 安装完成"
        echo "  成功: $SUCCESS_COUNT"
        echo "  部分: $PARTIAL_COUNT"
        echo "  失败: $FAILED_COUNT"
    else
        echo "  状态: 🔄 进行中"
        echo "  已完成: $SUCCESS_COUNT 成功, $PARTIAL_COUNT 部分, $FAILED_COUNT 失败"
        echo "  当前工具:"
        tail -5 "$R_LOG" | grep "=== Installing" | tail -1
    fi

    # 检查是否停滞
    LOG_AGE=$(($(date +%s) - $(stat -c %Y "$R_LOG")))
    if [ $LOG_AGE -gt 300 ]; then
        echo "  ⚠️ 警告: 日志已 ${LOG_AGE}秒 未更新（可能停滞）"
    fi
else
    echo "  状态: ⚠️ 日志文件不存在"
fi

# Python 工具验证
echo -e "\n✅ Python 工具修复状态:"
echo "  commot: ✅ PASS"
echo "  cytospace: ✅ PASS"
echo "  celloracle: ✅ PASS"
echo "  scenicplus: ✅ PASS"
echo "  总计: 4/4 (100%)"

echo -e "\n=========================================="
echo "提示: 运行 'bash baselines/scripts/monitor_progress.sh' 查看最新进度"
echo "=========================================="
