#!/usr/bin/env python3
"""Re-read tonight's verdicts against the benchmark's measured noise floor.

Every conclusion reached tonight compared two numbers without knowing how much
either moves on a rerun. The control that exposed this: `stagate` run twice with
the same code and the same seed agreed at ARI 0.6845, `banksy` at 0.6778 -- the
tools are not deterministic at a fixed seed.

`noise_floor_probe.py` measures, per (slice, tool), the spread of ARI-against-
truth over repeats at a FIXED seed. That is exactly the quantity that governs
"if I reran this benchmark, how far would the number move", because the benchmark
itself runs at fixed seeds.

This script turns that spread into a minimum detectable difference and re-reads
each verdict. A verdict whose effect is smaller than the noise is not overturned
-- it becomes UNRESOLVED, which is a different thing and is reported as such.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent

# run19 baseline, per slice, from docs/tier2/fig1_model_schematic_prep.md:158
RUN19_PER_SLICE = [0.492, 0.497, 0.510, 0.481, 0.683, 0.591,
                   0.643, 0.671, 0.633, 0.602, 0.600, 0.573]
DLPFC = [f"dlpfc1515{n:02d}_visium" for n in (7, 8, 9, 10)] + \
        [f"dlpfc1516{n:02d}_visium" for n in (69, 70, 71, 72, 73, 74, 75, 76)]

# Tonight's measured effects, each as (name, effect, n_slices, paired)
# `paired` means the two arms shared the same tool runs, so the run-to-run
# component cancels and only the contrast's own noise remains.
VERDICTS = [
    ("E-0  4工具池 vs run19基准", -0.0263, 12, False),
    ("E-2  一致度做选择 vs PAS", -0.0209, 13, True),
    ("E-3  梯级k±1 稀释共识", +0.0057, 12, True),
    ("E-4  留出基因CH vs PAS", -0.0699, 14, True),
    ("E-8  同工具重启共识 vs PAS-best", -0.0165, 12, True),
]


def main() -> int:
    src = ROOT / "outputs/noise_floor_probe.json"
    if not src.exists():
        print(f"noise floor not measured yet: {src}")
        return 1
    nf = json.loads(src.read_text())
    cells = nf["cells"]
    sds = [c["ari_sd"] for c in cells]
    sd_med = float(np.median(sds))
    sd_max = float(max(sds))

    print("=== 每个 (片 × 工具) 单元，固定种子重复的 ARI 标准差 ===")
    for c in cells:
        print(f"  {c['slice'][:22]:<22}{c['tool']:<9}"
              f"ARI={c['ari_mean']:.4f} SD={c['ari_sd']:.4f} "
              f"极差={c['ari_range']:.4f} 重复间ARI={c['pairwise_ari_between_repeats']:.4f}")
    print(f"\n单元 SD 中位数 = {sd_med:.4f}   最大 = {sd_max:.4f}")

    print("\n=== 重新裁决 ===")
    print(f"{'结论':<34}{'效应':>9}{'n':>4}{'配对':>6}{'2SE门槛':>10}{'判定':>16}")
    out = []
    for name, eff, n, paired in VERDICTS:
        # Unpaired: two independent means, SE = sd*sqrt(2/n).
        # Paired: the shared runs cancel; the residual is taken as sd/sqrt(n),
        # which is the conservative end for a paired contrast.
        se = sd_med * np.sqrt(2.0 / n) if not paired else sd_med / np.sqrt(n)
        thr = 2 * se
        verdict = "成立(超出噪声)" if abs(eff) > thr else "**未决(在噪声内)**"
        out.append(dict(name=name, effect=eff, n=n, paired=paired,
                        se=round(float(se), 4), threshold_2se=round(float(thr), 4),
                        stands=bool(abs(eff) > thr)))
        print(f"{name:<34}{eff:>+9.4f}{n:>4}{'是' if paired else '否':>6}"
              f"{thr:>10.4f}{verdict:>16}")

    dest = ROOT / "outputs/readjudication_with_noise.json"
    dest.write_text(json.dumps(
        {"sd_median": round(sd_med, 4), "sd_max": round(sd_max, 4),
         "verdicts": out}, indent=2, ensure_ascii=False))
    print(f"\nwritten: {dest}")
    print("\n注：'未决' 不等于 '被推翻'。它表示这次的证据不足以区分该效应与噪声，")
    print("    要判定需要更多重复或更多切片，不能凭现有数据下结论。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
