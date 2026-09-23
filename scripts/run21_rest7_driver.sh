#!/bin/bash
# 只跑 DLPFC-12 之外的 7 个数据集，完整 8 功能管线。
# 调用参数与 run20 完全一致（取自 run20 的 run_log argv），只换 output-dir。
# DLPFC-12 不跑：其结论已定稿（docs/tier2/SDD_DLPFC12_FINAL.md）。
set -u
cd /mnt/f/Resource/SpatialExplorer_Standalone
OUT=outputs/run21_rest7_20260916
PY=~/envs/spatial-explorer/bin/python
GOAL="Analyze spatial domain structure, cell type composition, and key spatially variable genes in this spatial transcriptomics dataset"
# 短的排前面：先拿到结果，长的（mosta 79min / hypothalamic 111min）放最后
DS="starmap_benchmarkst her2st_f1 ipmn_hg1_cci seqfish_plus_deconv celltype_merfish_retina mosta_e105_cci celltype_merfish_hypothalamic"
echo "[$(date +%H:%M:%S)] RUN-21 START — 7 datasets (DLPFC-12 excluded), serial"
for d in $DS; do
  if [ -f "$OUT/$d.DONE" ]; then echo "[$(date +%H:%M:%S)] SKIP $d (已完成)"; continue; fi
  mkdir -p "$OUT/$d"
  echo "[$(date +%H:%M:%S)] LAUNCH $d"
  $PY run_agent.py --dataset "$d" --core8-pipeline --benchmark \
      --user-goal "$GOAL" --output-dir "$OUT/$d" > "$OUT/$d.log" 2>&1
  rc=$?
  echo "[$(date +%H:%M:%S)] FINISH $d rc=$rc"
  [ $rc -eq 0 ] && touch "$OUT/$d.DONE"
done
echo "[$(date +%H:%M:%S)] RUN-21 COMPLETE"
