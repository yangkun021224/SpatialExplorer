#!/bin/bash
# Docker镜像验证脚本
# 用途：验证 spatial-explorer:main 镜像是否正确构建

set -e

echo "=== Docker 镜像验证脚本 ==="
echo "时间: $(date)"
echo ""

# 检查镜像是否存在
echo "[1/5] 检查镜像是否存在..."
if docker images | grep -q "spatial-explorer.*main"; then
    echo "✅ 镜像存在"
    docker images | grep "spatial-explorer.*main"
else
    echo "❌ 镜像不存在"
    exit 1
fi

echo ""
echo "[2/5] 测试基础 Python 导入..."
docker run --rm spatial-explorer:main python -c "
import sys
print(f'Python版本: {sys.version}')
import scanpy
print(f'scanpy版本: {scanpy.__version__}')
import squidpy
print(f'squidpy版本: {squidpy.__version__}')
import torch
print(f'torch版本: {torch.__version__}')
print('✅ 基础导入成功')
"

echo ""
echo "[3/5] 测试 torch-geometric..."
docker run --rm spatial-explorer:main python -c "
import torch_geometric
print(f'torch_geometric版本: {torch_geometric.__version__}')
print('✅ torch-geometric 导入成功')
"

echo ""
echo "[4/5] 测试 Git 安装的包..."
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
echo "[5/5] 检查镜像大小..."
docker images spatial-explorer:main --format "大小: {{.Size}}"

echo ""
echo "=== 验证完成 ==="
