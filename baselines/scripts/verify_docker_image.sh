#!/bin/bash
# Verify that the spatial-explorer:main image was built correctly

set -e

echo "=== Docker image verification script ==="
echo "Time: $(date)"
echo ""

echo "[1/5] Checking whether the image exists..."
if docker images | grep -q "spatial-explorer.*main"; then
    echo "✅ Image exists"
    docker images | grep "spatial-explorer.*main"
else
    echo "❌ Image not found"
    exit 1
fi

echo ""
echo "[2/5] Testing basic Python imports..."
docker run --rm spatial-explorer:main python -c "
import sys
print(f'Python version: {sys.version}')
import scanpy
print(f'scanpy version: {scanpy.__version__}')
import squidpy
print(f'squidpy version: {squidpy.__version__}')
import torch
print(f'torch version: {torch.__version__}')
print('✅ Basic imports succeeded')
"

echo ""
echo "[3/5] Testing torch-geometric..."
docker run --rm spatial-explorer:main python -c "
import torch_geometric
print(f'torch_geometric version: {torch_geometric.__version__}')
print('✅ torch-geometric import succeeded')
"

echo ""
echo "[4/5] Testing Git-installed packages..."
docker run --rm spatial-explorer:main python -c "
try:
    import pybanksy
    print('✅ pybanksy')
except ImportError as e:
    print(f'❌ pybanksy: {e}')

try:
    import SEDR
    print('✅ SEDR')
except ImportError as e:
    print(f'❌ SEDR: {e}')

try:
    import STAGATE_pyG
    print('✅ STAGATE_pyG')
except ImportError as e:
    print(f'❌ STAGATE_pyG: {e}')

try:
    import STAligner
    print('✅ STAligner')
except ImportError as e:
    print(f'❌ STAligner: {e}')
"

echo ""
echo "[5/5] Checking image size..."
docker images spatial-explorer:main --format "Size: {{.Size}}"

echo ""
echo "=== Verification complete ==="
