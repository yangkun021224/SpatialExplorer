#!/bin/bash
# Parallel install of R tools - fully utilize the AMD 9950X (16 cores / 32 threads)
# Background jobs provide parallelism, up to 8 concurrent tasks

set -e

R_ENV="/home/indulge/miniforge3/envs/r_spatial"
R_LIBS="$R_ENV/lib/R/library"
LOG_DIR="/tmp/r_parallel_install"

mkdir -p "$LOG_DIR"

echo "=== Parallel install of R tools ==="
echo "CPU: AMD 9950X (16 cores / 32 threads)"
echo "Parallelism: 8 tasks"
echo "Log directory: $LOG_DIR"
echo ""

# Tools to install, grouped by dependency order
# Batch 1: tools with no or few dependencies (safe to run in parallel)
GROUP1="STdeconvolve rliger CARD CellChat Giotto monocle3 nichenetr numbat"

# Batch 2: tools that depend on batch 1
GROUP2="spacexr SCEVAN SPOTlight"

# Batch 3: tools needing manually downloaded packages (installed later)
GROUP3="singleCellTK"  # requires org.Hs.eg.db

install_tool() {
    local tool=$1
    local log_file="$LOG_DIR/${tool}.log"

    echo "[$(date '+%H:%M:%S')] Start install: $tool" | tee -a "$log_file"

    R_ENVIRON_USER=/dev/null R_LIBS_USER="$R_LIBS" GITHUB_PAT="" \
        "$R_ENV/bin/Rscript" -e "
        tryCatch({
            if ('$tool' == 'rliger') {
                install.packages('rliger', repos='https://cloud.r-project.org')
            } else if ('$tool' %in% c('STdeconvolve')) {
                BiocManager::install('$tool', update=FALSE, ask=FALSE)
            } else {
                # GitHub packages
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
        echo "[$(date '+%H:%M:%S')] ✅ Done: $tool"
    else
        echo "[$(date '+%H:%M:%S')] ❌ Failed: $tool"
    fi
}

run_parallel() {
    local tools=$1
    local max_jobs=$2
    local pids=()

    for tool in $tools; do
        # Throttle: block until an active-job slot frees up
        while [ ${#pids[@]} -ge $max_jobs ]; do
            for i in "${!pids[@]}"; do
                if ! kill -0 "${pids[$i]}" 2>/dev/null; then
                    unset 'pids[$i]'
                fi
            done
            pids=("${pids[@]}")  # re-index the array (compact after unset)
            sleep 0.5
        done

        install_tool "$tool" &
        pids+=($!)
    done

    # Wait for all remaining jobs to finish
    for pid in "${pids[@]}"; do
        wait "$pid" 2>/dev/null || true
    done
}

echo "=== Batch 1: parallel install of 8 tools ==="
run_parallel "$GROUP1" 8

echo ""
echo "=== Batch 2: parallel install of 3 tools ==="
run_parallel "$GROUP2" 3

echo ""
echo "=== Installation complete ==="
echo ""
echo "=== Summary ==="
grep -h "\[SUCCESS\]\|\[FAILED\]" "$LOG_DIR"/*.log 2>/dev/null | sort | uniq -c || echo "No results yet"

echo ""
echo "Detailed logs: $LOG_DIR/"
