#!/usr/bin/env python
"""细胞通讯基线表：从 baseline_registry.csv 生成 xlsx + csv。

数字不在本脚本里硬编码，一律读注册表，注册表又读
data/functions/cci/baseline/gb2026_cci_values.csv（逐格对图核过）。
"""
from __future__ import annotations
import csv, json, shutil
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CCI  = ROOT / "data/functions/cci"
OUTS = [CCI / "baseline", Path("/mnt/f/Resource/New_Download/细胞通讯")]

reg = pd.read_csv(ROOT / "outputs/baseline_registry.csv")
reg = reg[reg.benchmark == "GB2026_CCI"].copy()
assert len(reg) == 189, f"预期 189 条，实得 {len(reg)}"

SCENE = {
 "DLPFC_151507":"DLPFC 151507","DLPFC_151508":"DLPFC 151508",
 "DLPFC_151509":"DLPFC 151509","DLPFC_151510":"DLPFC 151510",
 "DLPFC_4slice_avg":"DLPFC 四切片均值",
 "IPMN_LG1":"IPMN 低级别 LG1","IPMN_HG1":"IPMN 高级别 HG1","IPMN_PDAC3":"IPMN 相关癌 PDAC3",
 "IPMN_lowgrade_avg3":"IPMN 低级别（同级3样本均值）",
 "IPMN_highgrade_avg3":"IPMN 高级别（同级3样本均值）",
 "IPMN_cancer_avg3":"IPMN 相关癌（同级3样本均值）",
 "MOSTA_E10.5":"小鼠 E10.5 胚胎 Stereo-seq","Xenium5K_lung":"人肺癌 Xenium Prime 5K",
 "simulated_singlecell":"模拟·单细胞分辨率","simulated_spotlevel":"模拟·Spot 分辨率"}
LOCAL = {k:"是" for k in ("DLPFC_151507","DLPFC_151508","DLPFC_151509","DLPFC_151510",
                          "DLPFC_4slice_avg","IPMN_LG1","IPMN_HG1","IPMN_PDAC3",
                          "MOSTA_E10.5","Xenium5K_lung")}
PIPE = {"IPMN_HG1":"ipmn_hg1_cci","MOSTA_E10.5":"mosta_e105_cci"}

reg["场景"] = reg.dataset_id.map(SCENE).fillna(reg.dataset_id)
reg["本地有数据"] = reg.dataset_id.map(LOCAL).fillna("否")
reg["流水线注册"] = reg.dataset_id.map(PIPE).fillna("未注册")
reg["本项目在用"] = (reg.method == "SpaCCI").map({True:"★ 是", False:""})
df_all = reg[["场景","dataset_id","method","metric","value","evidence_tier",
              "source","本地有数据","流水线注册","本项目在用"]].rename(
    columns={"dataset_id":"数据集ID","method":"方法","metric":"指标",
             "value":"数值","evidence_tier":"证据等级","source":"出处面板"})
df_all = df_all.sort_values(["数据集ID","指标","数值"], ascending=[True,True,False])

# 可直接对打的靶值：本地有数据的数据集 × 通路F1/F1
tgt = df_all[(df_all.本地有数据=="是") & (df_all.指标.isin(["pathway_F1","F1"]))]
piv = tgt.pivot_table(index="方法", columns="数据集ID", values="数值").round(3)
piv = piv.reindex(piv.mean(axis=1).sort_values(ascending=False).index).reset_index()

audit = pd.DataFrame([
 ("处理后数据集","9 / 9","齐","论文全部；8 个与项目原有逐字节相同"),
 ("工具源码","9 / 9","齐","data/functions/cci/tools/"),
 ("配受体数据库","5 个","齐","COMMOT 包内"),
 ("基线数字","189 条","齐","9 方法 × 15 数据集，图读逐格核过"),
 ("论文结果图","10 张","齐","Fig3B/S33B/S36B/S37B 已人工逐格复核一致"),
 ("工具注册进流水线","6 / 9","缺","SCOTIA、NicheDE、CellNEST 有源码未注册"),
 ("数据集注册进流水线","2 / 9","缺","仅 ipmn_hg1_cci、mosta_e105_cci"),
 ("已转 h5ad","1 / 9","缺","仅 IPMN_HG1.h5ad"),
], columns=["项","齐备度","状态","说明"])

caveat = pd.DataFrame([
 (1,"两套 IPMN 口径不可混用",
  "Fig3B = 每级一个代表样本（LG1/HG1/PDAC3，我们本地就这三张）；S33B = 同级全部样本均值。"
  "本地 HG1 的靶值是 0.82，不是正文的 79.9%（后者是 HG1+HG2+HG3 的均值）。"),
 (2,"jaccard_overlap 不是通路 F1",
  "正文『SpaTalk 60.8%、SpaCCI 49.8%』出自 S33A 的 Jaccard overlap（相关癌），"
  "与通路 F1 无关。SpaCCI 的相关癌 Jaccard 恰好也是 49.8%，与其低级别通路 F1 同值，极易对错。"),
 (3,"证据等级","189 条中 175 条 figure_verified、14 条 paper_text_quoted；"
  "均弱于 BenchmarkST 的 raw_reproducibility_table（20 次重复原始值），不得与之混报。"),
 (4,"模拟数据无原始输入","论文自行生成，未发布；4 个方法正文只给『≤26%』无点值，未入表。"),
 (5,"SpatialCCCbench 不纳入","其声明仓库与账号实测均 404（2026-09-22）；PDF 存于 reference/。"),
 (6,"SpaCCI 非全面最优","模拟单细胞第 1（92.7%）、MOSTA 第 1（F1 0.523）、DLPFC 第 2（49.2%）、"
  "IPMN 并列第 1（75.7%）；但 Xenium 仅并列第 6（0.611），低于 SpaTalk/SCOTIA 的 0.67。"),
], columns=["序号","事项","说明"])

readme = pd.DataFrame([
 ("标题","细胞通讯（CCI）基线表"),("生成日期","2026-09-22"),
 ("基准论文","Ku et al., Genome Biology 2026;27:163"),("DOI","10.1186/s13059-026-04063-5"),
 ("记录数","189（9 方法 × 15 数据集 × 多指标）"),
 ("数字来源","data/functions/cci/baseline/gb2026_cci_values.csv → outputs/baseline_registry.csv"),
 ("核验","Fig3B / S33B / S36B / S37B 四张图逐格人工复核，全部一致"),
 ("可直接对打","本地有数据的 10 个数据集，见『对打靶值』工作表"),
 ("完整文档","docs/tier2/cci_baseline_table.md"),
], columns=["项","内容"])

sheets = {"说明":readme,"完整性审计":audit,"对打靶值":piv,"全部基线":df_all,"口径与局限":caveat}
for out in OUTS:
    out.mkdir(parents=True, exist_ok=True)
    xlsx = out / "细胞通讯基线表_20260922.xlsx"
    with pd.ExcelWriter(xlsx, engine="openpyxl") as w:
        for name, d in sheets.items():
            d.to_excel(w, sheet_name=name, index=False)
            ws = w.sheets[name]; ws.freeze_panes = "A2"
            for col in ws.columns:
                width = max(len(str(c.value or "")) + sum(1 for ch in str(c.value or "") if ord(ch)>127)
                            for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(width+2,10),64)
    cdir = out / ("csv" if out.name == "baseline" else "基线表_csv")
    cdir.mkdir(exist_ok=True)
    for name, d in sheets.items():
        d.to_csv(cdir / f"{name}.csv", index=False, encoding="utf-8-sig")
    print(f"  {xlsx}")
for name, d in sheets.items():
    print(f"  [{name}] {d.shape[0]} × {d.shape[1]}")
