#!/bin/bash
# Phase R3 batch runner — sequential execution to avoid rate limit conflicts
# Usage: PYTHONUTF8=1 PYTHONUNBUFFERED=1 bash scripts/r3_batch_runner.sh
set -e

SCRIPT="scripts/run_spatial_analysis.py"
OUTBASE="results/full_execution"

run_one() {
    local h5ad="$1" paper="$2" name="$3" outdir="$4"
    echo ""
    echo "=========================================="
    echo "Starting: $name"
    echo "=========================================="
    python "$SCRIPT" \
        --h5ad "$h5ad" --paper "$paper" \
        --execution-mode legacy \
        --max-iterations 4 --num-analyses 3 \
        --name "$name" --output-dir "$outdir"
    echo "Completed: $name"
    echo "Files:"
    ls -lh "$outdir"/ 2>/dev/null || echo "  (no output)"
}

# Skip lymph_node_run1 if already done
if [ ! -d "$OUTBASE/lymph_node_run1" ] || [ -z "$(ls $OUTBASE/lymph_node_run1/*.ipynb 2>/dev/null)" ]; then
    run_one data/spatial/visium_lymph_node.h5ad data/spatial/visium_lymph_node_background.txt \
        lymph_node_run1 $OUTBASE/lymph_node_run1
fi

run_one data/spatial/visium_lymph_node.h5ad data/spatial/visium_lymph_node_background.txt \
    lymph_node_run2 $OUTBASE/lymph_node_run2

run_one data/spatial/visium_breast_cancer.h5ad data/spatial/visium_breast_cancer_background.txt \
    breast_cancer_run1 $OUTBASE/breast_cancer_run1

run_one data/spatial/visium_breast_cancer.h5ad data/spatial/visium_breast_cancer_background.txt \
    breast_cancer_run2 $OUTBASE/breast_cancer_run2

run_one data/spatial/visium_mouse_brain.h5ad data/spatial/visium_mouse_brain_background.txt \
    mouse_brain_run1 $OUTBASE/mouse_brain_run1

run_one data/spatial/visium_mouse_brain.h5ad data/spatial/visium_mouse_brain_background.txt \
    mouse_brain_run2 $OUTBASE/mouse_brain_run2

run_one data/spatial/squidpy_visium_brain.h5ad data/spatial/squidpy_visium_brain_background.txt \
    squidpy_brain_run1 $OUTBASE/squidpy_brain_run1

run_one data/spatial/squidpy_visium_brain.h5ad data/spatial/squidpy_visium_brain_background.txt \
    squidpy_brain_run2 $OUTBASE/squidpy_brain_run2

echo ""
echo "=========================================="
echo "ALL BATCH RUNS COMPLETE"
echo "=========================================="
echo "Notebooks:"
find $OUTBASE -name "*.ipynb" -exec ls -lh {} \;
echo "Total: $(find $OUTBASE -name '*.ipynb' | wc -l) notebooks"
