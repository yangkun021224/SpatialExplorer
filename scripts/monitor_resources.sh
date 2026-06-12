#!/usr/bin/env bash
set -euo pipefail

echo "== time =="
date -Is

echo
echo "== load =="
uptime

echo
echo "== cpu/memory =="
free -h

echo
echo "== top cpu processes =="
ps -eo pid,ppid,etime,pcpu,pmem,rss,comm,args --sort=-pcpu | head -15

echo
echo "== spatial explorer active jobs =="
ps -eo pid,ppid,etime,pcpu,pmem,rss,args | grep -E 'run_svg_contract_trial|run_agent.py|Rscript|run_.*adapter|docker run' | grep -v grep || true

echo
echo "== gpu =="
if command -v nvidia-smi >/dev/null 2>&1; then
  nvidia-smi --query-gpu=index,name,utilization.gpu,utilization.memory,memory.used,memory.total,power.draw --format=csv,noheader,nounits
else
  echo "nvidia-smi not found"
fi

echo
echo "== docker =="
if command -v docker >/dev/null 2>&1; then
  docker ps --format 'table {{.ID}}\t{{.Image}}\t{{.Status}}\t{{.Names}}' || true
else
  echo "docker not found"
fi
