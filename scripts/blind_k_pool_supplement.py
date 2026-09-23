#!/usr/bin/env python
"""补齐盲态 K 跑批里缺的工具格，使其覆盖裁定后的工具池。

背景：`docs/tier2/prereg/tool_pool_adjudication.md` 裁定合法工具池为生产推导的
`[graphst, stagate, banksy, novae]`，但 `outputs/blind_k_dlpfc12/` 只有
graphst 与 stagate 两个工具，无法按裁定池重算盲态口径。

本脚本补跑缺的格，口径与既有格完全一致：
  · K 用该片已存档的 K̂（`KHAT_DLPFC12.json`），`--n-clusters` 覆盖，
    记 `n_clusters_source = "override"`，与既有格一致
  · rep0 单次（`blind_vs_truth_k.py` 的盲态侧用 `range(1)`）
  · 不改任何其他参数

**不手工填任何结果**：跑不出来就是跑不出来，如实留 error。
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/blind_k_dlpfc12"
KHAT = ROOT / "outputs/tool_dataset_matrix/KHAT_DLPFC12.json"
POOL = ("graphst", "stagate", "banksy", "novae")   # 裁定池，见预注册
REP = 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    khat = {r["dataset"]: int(r["k_hat"]) for r in json.loads(KHAT.read_text())}
    todo = []
    for ds, k in sorted(khat.items()):
        for tool in POOL:
            cell = OUT / ds / tool / f"rep{REP}" / "cell.json"
            if not cell.is_file():
                todo.append((ds, tool, k))

    print(f"裁定池 {list(POOL)}；rep{REP} 单次")
    print(f"待补 {len(todo)} 格（已有的不重跑）\n")
    for ds, tool, k in todo:
        print(f"  {ds:<24}{tool:<10}K̂={k}")
    if args.dry_run or not todo:
        return 0

    print()
    ok = fail = 0
    for i, (ds, tool, k) in enumerate(todo, 1):
        dst = OUT / ds / tool / f"rep{REP}"
        dst.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, str(ROOT / "scripts/matrix_cell.py"),
               "--dataset", ds, "--tool", tool, "--rep", str(REP),
               "--n-clusters", str(k), "--out", str(dst)]
        print(f"[{i}/{len(todo)}] {ds} / {tool} / K̂={k} ...", flush=True)
        r = subprocess.run(cmd, capture_output=True, text=True)
        cell = dst / "cell.json"
        if cell.is_file():
            c = json.loads(cell.read_text())
            st = c.get("status")
            print(f"      status={st}"
                  + (f"  ARI={c['delivered']['ari']:.4f}  PAS={c['delivered_pas']:.6f}"
                     if st == "ok" else f"  {str(c.get('error'))[:70]}"), flush=True)
            ok += st == "ok"
            fail += st != "ok"
        else:
            print(f"      无 cell.json；rc={r.returncode} {r.stderr[-160:]}", flush=True)
            fail += 1
    print(f"\n补跑完成：成功 {ok}，失败 {fail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
