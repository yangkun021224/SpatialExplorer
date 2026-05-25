#!/bin/bash
# 并行安装 R 工具 - 充分利用 AMD 9950X (16核32线程)
# 使用后台任务实现并行，最多并行 8 个任务

set -e

R_ENV="/home/indulge/miniforge3/envs/r_spatial"
R_LIBS="$R_ENV/lib/R/library"
LOG_DIR="/tmp/r_parallel_install"

mkdir -p "$LOG_DIR"

echo "=== 并行安装 R 工具 ==="
echo "CPU: AMD 9950X (16核32线程)"
echo "并行度: 8 个任务"
echo "日志目录: $LOG_DIR"
echo ""

# 定义要安装的工具（按依赖关系分组）
# 第一批：无依赖或依赖少的工具（可以并行）
GROUP1="STdeconvolve rliger CARD CellChat Giotto monocle3 nichenetr numbat"

# 第二批：依赖第一批的工具
GROUP2="spacexr SCEVAN SPOTlight"

# 第三批：需要手动下载包的工具（稍后安装）
GROUP3="singleCellTK"  # 需要 org.Hs.eg.db

# 安装函数
install_tool() {
    local tool=$1
    local log_file="$LOG_DIR/${tool}.log"

    echo "[$(date '+%H:%M:%S')] 开始安装: $tool" | tee -a "$log_file"

    R_ENVIRON_USER=/dev/null R_LIBS_USER="$R_LIBS" GITHUB_PAT="" \
        "$R_ENV/bin/Rscript" -e "
        tryCatch({
            if ('$tool' == 'rliger') {
                install.packages('rliger', repos='https://cloud.r-project.org')
            } else if ('$tool' %in% c('STdeconvolve')) {
                BiocManager::install('$tool', update=FALSE, ask=FALSE)
            } else {
                # GitHub 包
                repos <- list(
                    'CARD' = 'YingMa0107/CARD',
                    'CellChat' = 'sqjin/CellChat',
                    'Giotto' = 'drieslab/Giotto',
                    'monocle3' = 'cole-trapnell-lab/monocle3',
                    'nichenetr' = 'saeyslab/nichenetr',
                    'numbat' = 'kharchenkolab/numbat',
                    'spacexr' = 'dmcable/spacexr',
                    'SCEVAN' = 'AntonioDeFalco/SCEVAN',
                    'SPOTlight' = 'MarcElosua/SPOTlight'
                )
                if ('$tool' %in% names(repos)) {
                    devtools::install_github(repos[['$tool']], upgrade='never')
                }
            }
            cat('[SUCCESS] $tool installed successfully\n')
        }, error = function(e) {
            cat('[FAILED] $tool installation failed:', conditionMessage(e), '\n')
        })
        " >> "$log_file" 2>&1

    if grep -q "\[SUCCESS\]" "$log_file"; then
        echo "[$(date '+%H:%M:%S')] ✅ 完成: $tool"
    else
        echo "[$(date '+%H:%M:%S')] ❌ 失败: $tool"
    fi
}

# 并行执行函数
run_parallel() {
    local tools=$1
    local max_jobs=$2
    local pids=()

    for tool in $tools; do
        # 等待直到活跃任务数 < max_jobs
        while [ ${#pids[@]} -ge $max_jobs ]; do
            for i in "${!pids[@]}"; do
                if ! kill -0 "${pids[$i]}" 2>/dev/null; then
                    unset 'pids[$i]'
                fi
            done
            pids=("${pids[@]}")  # 重新索引数组
            sleep 0.5
        done

        # 启动新任务
        install_tool "$tool" &
        pids+=($!)
    done

    # 等待所有任务完成
    for pid in "${pids[@]}"; do
        wait "$pid" 2>/dev/null || true
    done
}

# 第一批：并行安装 8 个工具
echo "=== 第一批：并行安装 8 个工具 ==="
run_parallel "$GROUP1" 8

echo ""
echo "=== 第二批：并行安装 3 个工具 ==="
run_parallel "$GROUP2" 3

echo ""
echo "=== 安装完成 ==="
echo ""
echo "=== 统计结果 ==="
grep -h "\[SUCCESS\]\|\[FAILED\]" "$LOG_DIR"/*.log 2>/dev/null | sort | uniq -c || echo "No results yet"

echo ""
echo "详细日志: $LOG_DIR/"
