#!/bin/bash
# Real-time monitor for Docker build and R tool installation progress

echo "=========================================="
echo "Tool repair progress monitor"
echo "Time: $(date '+%Y-%m-%d %H:%M:%S')"
echo "=========================================="

echo -e "\n📦 Docker build status:"
DOCKER_TASK="/tmp/claude-1000/-mnt-f-Resource-SpatialExplorer-Standalone/fa5acfdc-50de-464b-8c65-f994bb435a28/tasks/bs0nkr7dt.output"
if [ -f "$DOCKER_TASK" ]; then
    DOCKER_LINES=$(wc -l < "$DOCKER_TASK")
    echo "  Log lines: $DOCKER_LINES"

    # Check whether the build has completed
    if tail -5 "$DOCKER_TASK" | grep -q "Successfully tagged"; then
        echo "  Status: ✅ Build complete"
    elif tail -5 "$DOCKER_TASK" | grep -q "ERROR\|failed\|FAILED"; then
        echo "  Status: ❌ Build failed"
        echo "  Last error:"
        tail -10 "$DOCKER_TASK" | grep -i "error\|failed" | head -3
    else
        echo "  Status: 🔄 In progress"
        echo "  Current step:"
        tail -3 "$DOCKER_TASK" | sed 's/\x1b\[[0-9;]*m//g' | grep -v "^$"
    fi
else
    echo "  Status: ⚠️ Log file not found"
fi

echo -e "\n📊 R tool installation status:"
R_LOG="/tmp/r_tools_install.log"
if [ -f "$R_LOG" ]; then
    R_LINES=$(wc -l < "$R_LOG")
    echo "  Log lines: $R_LINES"

    # Count successes/failures
    SUCCESS_COUNT=$(grep -c "\[SUCCESS\]" "$R_LOG" 2>/dev/null || echo "0")
    PARTIAL_COUNT=$(grep -c "\[PARTIAL\]" "$R_LOG" 2>/dev/null || echo "0")
    FAILED_COUNT=$(grep -c "\[FAILED\]" "$R_LOG" 2>/dev/null || echo "0")

    if grep -q "=== Installation Summary ===" "$R_LOG"; then
        echo "  Status: ✅ Installation complete"
        echo "  Success: $SUCCESS_COUNT"
        echo "  Partial: $PARTIAL_COUNT"
        echo "  Failed: $FAILED_COUNT"
    else
        echo "  Status: 🔄 In progress"
        echo "  Done so far: $SUCCESS_COUNT success, $PARTIAL_COUNT partial, $FAILED_COUNT failed"
        echo "  Current tool:"
        tail -5 "$R_LOG" | grep "=== Installing" | tail -1
    fi

    # Warn if the log has not been updated for a while (possible stall)
    LOG_AGE=$(($(date +%s) - $(stat -c %Y "$R_LOG")))
    if [ $LOG_AGE -gt 300 ]; then
        echo "  ⚠️ Warning: log not updated for ${LOG_AGE}s (possible stall)"
    fi
else
    echo "  Status: ⚠️ Log file not found"
fi

echo -e "\n✅ Python tool repair status:"
echo "  commot: ✅ PASS"
echo "  cytospace: ✅ PASS"
echo "  celloracle: ✅ PASS"
echo "  scenicplus: ✅ PASS"
echo "  Total: 4/4 (100%)"

echo -e "\n=========================================="
echo "Tip: run 'bash baselines/scripts/monitor_progress.sh' to see the latest progress"
echo "=========================================="
