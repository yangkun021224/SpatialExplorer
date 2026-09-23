"""冻结基准数据集的登记：细胞通讯 / 反卷积 / SVG / 细胞类型注释（2026-09-23）。

与 benchmarkst / istbench / sdmbench 注册表同一形态：返回 ``{key: spec}``，
由 ``run_agent.py`` 用 ``DATASETS.update()`` 合并。路径一律相对仓库根。

每条 spec 额外带三个字段，供评测脚本对上冻结的靶值：

- ``function``           —— 所属功能
- ``benchmark``          —— 基线出处
- ``target_dataset_id``  —— 在 ``data/targets/<功能>/`` 靶值表里的数据集编号

空间域识别的 DLPFC-12 已由 ``run_agent.py`` 的 ``dlpfc1515xx_visium`` 条目登记，
细胞通讯的 ``ipmn_hg1_cci`` / ``mosta_e105_cci`` 也已在 ``run_agent.py`` 里，这里都不重复。
数据与基线的对应依据见 ``data/functions/<功能>/README.md``。
"""

from __future__ import annotations

F = "data/functions"
CCI_TRUTH = "data/derived/_audits/cell_communication_trials"

# ── 反卷积：QuKunLab/SpatialBenchmarking，Figure 4 的 32 个模拟数据集 ─────────
# 官方编号 1–16 与 1_r–16_r；磁盘目录 dataset1–32。对应关系取自官方
# BLAST_CelltypeDeconvolution.ipynb 的 DataNamed：'N' -> datasetN，'N_r' -> dataset(16+N)。
_SB_ROOT = f"{F}/deconv/raw/SpatialBenchmarking/SimualtedSpatalData"


def _sb_ids() -> list[tuple[str, int]]:
    return [(str(n), n) for n in range(1, 17)] + [(f"{n}_r", 16 + n) for n in range(1, 17)]


def _deconvolution_entries() -> dict[str, dict[str, object]]:
    out: dict[str, dict[str, object]] = {}
    for sid, folder in _sb_ids():
        d = f"{_SB_ROOT}/dataset{folder}"
        out[f"deconv_sb_dataset{sid}"] = {
            "function": "deconvolution",
            "benchmark": "SpatialBenchmarking",
            "target_dataset_id": f"SB_dataset{sid}",
            "h5ad_path": f"{d}/Spatial.h5ad",
            "loader_kind": "h5ad_direct",
            "platform": "simulated_spot",
            "reference_h5ad": f"{d}/scRNA.h5ad",
            # 官方各方法脚本取参考标签的列；与 uns['density'] 的列名一致（含 dataset16）
            "reference_label_column": "celltype_final",
            "ground_truth_col": None,
            "ground_truth": {
                "kind": "uns",
                "key": "density",
                "note": "整数细胞计数：按行归一化为比例，列名按官方 str_remove_spe 清洗后与预测对齐",
            },
            "tissue_type": "simulated",
            "tissue_context": f"SpatialBenchmarking simulated spots, dataset {sid} (folder dataset{folder})",
            "paper_summary": (
                "QuKunLab SpatialBenchmarking (Nature Methods), Figure 4, 32 simulated datasets. "
                "1000 simulated spots aggregated from a matched scRNA reference; truth = "
                "uns['density'] (integer cells per spot, row-normalize to proportions). "
                "Metrics PCC / SSIM / RMSE / JSD per cell type; baselines for 10 methods. "
                "No spatial coordinates (simulated spots)."
            ),
            "native_obs_cols": ["cell_counts"],
        }
    return out


# ── SVG：Li & Pinello, Genome Biology 2025，50 个模拟数据集 ──────────────────
_SVG_FILES = [
    "01_10x_Visium_mouse_brain", "02_10x_Visium_Human_Heart_MI", "03_10x_Visium_Human_Colorectal_Cancer",
    "04_10x_Visium_Human_Heart", "05_10x_Visium_Mouse_Embryo", "06_10x_Visium_Mouse_Olfactory_Bulb",
    "07_10x_Visium_Human_Breast_Cancer", "08_10x_Visium_Human_Lymph_Node", "09_10x_Visium_Human_Prostate",
    "10_10x_Visium_Human_Prostate_Cancer", "11_10x_Visium_Human_Cerebellum", "12_10x_Visium_Mouse_Kidney",
    "13_10x_Visium_Human_Lung_Cancer", "14_10x_Visium_Human_Brain_Cancer", "15_10x_Visium_Human_Kidney",
    "16_10x_Visium_Human_Intestine_Cancer", "17_10x_Visium_Human_Skin_Melanoma", "18_10x_Visium_Human_Cervical_Cancer",
    "19_10x_Visium_Human_Breast_Cancer", "20_10x_Visium_Human_Heart_MI", "21_slide_seqv2_Mouse_Olfactory_Bulb",
    "22_slide_seqv2_Mouse_Cortex", "23_slide_seqv2_Mouse_Cerebellum", "24_slide_seqv2_Mouse_Hippocampus",
    "25_slide_seqv2_Mouse_SomatosensoryCortex", "26_DBiT_seq_E10_brain", "27_DBiT_seq_E10_eye",
    "28_DBiT_seq_E10_whole", "29_DBiT_seq_E11_lower_body", "30_DBiT_seq_E11_FL_1L", "31_DBiT_seq_E11_FL_2L",
    "32_10x_Xenium_Human_Colon_Cancer", "33_10x_Xenium_Mouse_Brain", "34_MERFISH_Human_cortex",
    "35_MERFISH_Human_cortex", "36_MERFISH_Human_cortex", "37_MERFISH_Human_cortex", "38_MERFISH_Mouse_cortex",
    "39_seqFISH_Mouse_Organogenesis", "40_slide_tag_mouse_embryo", "41_slide_tag_human_cortex",
    "42_slide_tag_human_skin_melanoma", "43_slide_tag_human_tonsil", "44_stereo_seq_Drosophila_embryo_E7",
    "45_stereo_seq_Drosophila_embryo_E9.1", "46_stereo_seq_Drosophila_embryo_E6.3",
    "47_stereo_seq_Drosophila_embryo_E10.5", "48_stereo_seq_Drosophila_embryo_E5.6",
    "49_STARmap_Wang2018_2D_zstep10_0", "50_STARmap_Wang2018_2D_zstep15_0",
]

# 文件名里的技术标记 -> 登记用平台名（canonical_platform 对未知名原样返回，不会报错）
_SVG_PLATFORM = [
    ("10x_Visium", "visium"), ("slide_seqv2", "slide_seq"), ("DBiT_seq", "dbit_seq"),
    ("10x_Xenium", "xenium"), ("MERFISH", "merfish"), ("seqFISH", "seqfish"),
    ("slide_tag", "slide_tag"), ("stereo_seq", "stereo_seq"), ("STARmap", "starmap"),
]


def _svg_platform(stem: str) -> str:
    return next((p for token, p in _SVG_PLATFORM if token in stem), "unknown")


def _svg_entries() -> dict[str, dict[str, object]]:
    out: dict[str, dict[str, object]] = {}
    for stem in _SVG_FILES:
        key = "svg_" + stem.lower().replace(".", "_")
        out[key] = {
            "function": "svg",
            "benchmark": "SVG_Li2025",
            "target_dataset_id": stem,
            "h5ad_path": f"{F}/svg/raw/{stem}.h5ad",
            "loader_kind": "h5ad_direct",
            "platform": _svg_platform(stem),
            "ground_truth_col": None,
            "ground_truth": {"kind": "var", "key": "spatial_var",
                             "note": "基因级 21 级空间方差（0, 0.05 … 1.0，分类型存储）；按论文 spatial_var>0 记阳性，"
                                     "500 或 1000 个，对应 n_vars 525 / 1050；Kendall 直接用级别"},
            "tissue_type": "simulated",
            "tissue_context": f"SVG benchmark simulated dataset {stem} (Li & Pinello 2025)",
            "paper_summary": (
                "Li & Pinello, Genome Biology 2025 SVG benchmark. Simulated from a real "
                f"{_svg_platform(stem)} dataset; gene-level truth var['spatial_var'] (21 levels, 0-1; >0 is an SVG). "
                "Metrics Kendall (Table S1) and auPRC (Table S2) over 14 methods."
            ),
            "native_obs_cols": [],
        }
    return out


# ── 细胞类型注释：STAMapper, Genome Biology 2025，MERFISH 下丘脑（全量） ───────
def _cell_type_entries() -> dict[str, dict[str, object]]:
    root = f"{F}/celltype/raw/MERFISH_hypothalamic"
    return {
        "celltype_merfish_hypothalamic_full": {
            "function": "cell_type_annotation",
            "benchmark": "STAMapper",
            "target_dataset_id": "MERFISH_hypothalamic_1.h5ad",
            "h5ad_path": f"{root}/spatial/MERFISH_hypothalamic_1.h5ad",
            "loader_kind": "h5ad_direct",
            "platform": "merfish",
            "reference_h5ad": f"{root}/scRNA/hypothalamic_sc.h5ad",
            "reference_label_column": "celltype",
            "ground_truth_col": "celltype",
            "tissue_type": "brain",
            "tissue_context": "Mouse hypothalamic preoptic region (MERFISH, 160-gene panel), full 64,373 cells",
            "paper_summary": (
                "STAMapper cell-type annotation benchmark, the dataset with its own leaderboard "
                "(Fig 4a): STAMapper 86.3% / scANVI 72.6% / RCTD 67.3% accuracy. Query 64,373 cells "
                "x 160 genes, truth obs['celltype'] (9 classes); reference hypothalamic_sc.h5ad "
                "(30,370 cells, obs['celltype'], 12 classes). The 20k subsample stays registered as "
                "celltype_merfish_hypothalamic for the multi-function pipeline."
            ),
            "native_obs_cols": ["Animal_ID", "celltype"],
        }
    }


# ── 细胞通讯：Ku et al., Genome Biology 2026（Benchmarking-CCI） ──────────────
# IPMN_HG1 与 MOSTA E10.5 已在 run_agent.py 登记（ipmn_hg1_cci / mosta_e105_cci）。
# 键名需含 dlpfc / ipmn / xenium5k，core8_figures._CCI_TISSUE_TRUTH 据此选真值表。
def _cci_entries() -> dict[str, dict[str, object]]:
    prepared = "data/derived/agent_runtime_prepared_inputs/cci"
    out: dict[str, dict[str, object]] = {}
    for sid in ("151507", "151508", "151509", "151510"):
        out[f"dlpfc{sid}_cci"] = {
            "function": "cell_communication",
            "benchmark": "GB2026_CCI",
            "target_dataset_id": f"DLPFC_{sid}",
            "h5ad_path": f"{prepared}/DLPFC_{sid}_exprsn_df.h5ad",
            "loader_kind": "h5ad_direct",
            "platform": "visium",
            "ground_truth_col": "cell_type",
            "cci_truth": f"{CCI_TRUTH}/table_s2_pathway_truth.v1.json",
            "tissue_type": "brain",
            "tissue_context": f"Human DLPFC slice {sid} (10x Visium, Benchmarking-CCI S36B)",
            "paper_summary": (
                "Benchmarking-CCI (Genome Biology 2026) DLPFC single slice. obs['cell_type'] is the "
                "cell-type input for CCI tools; metric = pathway-level F1 vs Table S2 (human cortex)."
            ),
            "native_obs_cols": ["x", "y", "cell", "cell_type"],
        }
    for sample in ("LG1", "PDAC3"):
        out[f"ipmn_{sample.lower()}_cci"] = {
            "function": "cell_communication",
            "benchmark": "GB2026_CCI",
            "target_dataset_id": f"IPMN_{sample}",
            "h5ad_path": f"{F}/cci/raw/prepared/IPMN_{sample}.h5ad",
            "loader_kind": "h5ad_direct",
            "platform": "visium",
            "ground_truth_col": "cell_type",
            # Table S1 section for this sample's grade (LG1 low grade, PDAC3 associated cancer).
            "cci_truth": f"{CCI_TRUTH}/table_s1_"
                         + {"LG1": "ipmn_low_grade", "PDAC3": "ipmn_associated_cancer"}[sample]
                         + "_pathway_truth.v1.json",
            "tissue_type": "pancreas",
            "tissue_context": f"Human pancreas IPMN sample {sample} (10x Visium, Benchmarking-CCI Fig 3B)",
            "paper_summary": (
                f"Benchmarking-CCI IPMN single sample {sample} (Fig 3B, single-sample scope — not the "
                "S33B grade average). obs['cell_type'] + 10 RCTD fraction columns; metric = pathway "
                "F1 vs the Table S1 section for this sample's lesion grade."
            ),
            "native_obs_cols": ["x", "y", "cell", "cell_type"],
        }
    out["xenium5k_lung_cci"] = {
        "function": "cell_communication",
        "benchmark": "GB2026_CCI",
        "target_dataset_id": "Xenium5K_lung",
        "h5ad_path": f"{prepared}/Xenium5K_cropped_exprsn_df.h5ad",
        "loader_kind": "h5ad_direct",
        "platform": "xenium",
        "ground_truth_col": "cell_type",
        "cci_truth": f"{CCI_TRUTH}/table_s4_pathway_truth.v1.json",
        "tissue_type": "lung cancer",
        "tissue_context": "Human lung cancer, Xenium Prime 5K cropped region (Benchmarking-CCI S38B)",
        "paper_summary": (
            "Benchmarking-CCI Xenium 5K human lung cancer (44,704 cells x 5,001 genes, obs['cell_type'] "
            "16 classes). Metric = pathway F1 / precision / recall vs Table S4 (lung cancer)."
        ),
        "native_obs_cols": ["x", "y", "cell", "cell_type"],
    }
    return out


def build_function_benchmark_datasets() -> dict[str, dict[str, object]]:
    """细胞通讯 7 + 反卷积 32 + SVG 50 + 细胞类型 1 = 90 条。"""
    datasets: dict[str, dict[str, object]] = {}
    for part in (_cci_entries(), _deconvolution_entries(), _svg_entries(), _cell_type_entries()):
        clash = set(part) & set(datasets)
        if clash:
            raise ValueError(f"duplicate dataset keys: {sorted(clash)}")
        datasets.update(part)
    return datasets
