#!/bin/bash
# SpatialExplorer setup script
# Usage: bash setup.sh
set -e

echo "=== SpatialExplorer Setup ==="

# 1. Check Python version
python_version=$(python3 --version 2>&1 || python --version 2>&1)
echo "Python: $python_version"

# 2. Install package in editable mode
echo ""
echo "Installing spatial-explorer in editable mode..."
pip install -e ".[dev,eval]"

# 3. Check .env.local
if [ ! -f .env.local ]; then
    echo ""
    echo "⚠️  No .env.local found. Copying from .env.local.example..."
    cp .env.local.example .env.local
    echo "   Please edit .env.local with your API credentials."
fi

# 4. Add vendored/ to PYTHONPATH (needed at runtime)
export PYTHONPATH="${PWD}/vendored:${PYTHONPATH}"
echo ""
echo "vendored/ added to PYTHONPATH"

# 5. Verify imports
echo ""
echo "Verifying imports..."
python -c "
import sys
sys.path.insert(0, 'vendored')
sys.path.insert(0, 'src')
from spatial_explorer import SpatialToolkit, SpatialAnalysisAgent
from cellvoyager.agent import AnalysisAgentV2
print('  ✅ spatial_explorer imports OK')
print('  ✅ cellvoyager imports OK')
"

# 6. Data check
echo ""
echo "Data files:"
for f in data/spatial/*.h5ad data/spatial/dlpfc/*.h5ad; do
    if [ -f "$f" ]; then
        echo "  ✅ $f ($(du -h "$f" | cut -f1))"
    else
        echo "  ⚠️  $f not found (download required)"
    fi
done

echo ""
echo "=== Setup complete ==="
echo ""
echo "Quick start:"
echo "  python scripts/run_spatial_analysis.py \\"
echo "    --h5ad data/spatial/visium_lymph_node.h5ad \\"
echo "    --paper data/spatial/visium_lymph_node_background.txt \\"
echo "    --name lymph_node_test \\"
echo "    --execution-mode legacy \\"
echo "    --num-analyses 1 --max-iterations 3"
