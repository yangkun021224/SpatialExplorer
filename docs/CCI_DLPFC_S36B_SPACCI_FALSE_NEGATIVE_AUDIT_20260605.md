# CCI DLPFC S36B SpaCCI False-Negative Audit

Date: 2026-06-05

Status: `read_only_candidate_mapping_audit_no_scoring_changes`

The current SpaCCI full4 result recovers 7/28 positive truth pathways. This audit lists the remaining 21 truth-positive false negatives and keyword-probed native SpaCCI labels. It does not change scoring.

| pathway_id | description | all-slice candidate labels? | common candidate labels |
|---|---|---|---|
| `hsa04020` | Calcium signaling pathway | true | Signaling by Calcitonin |
| `hsa04024` | cAMP signaling pathway | true | Signaling by Adenosine; Signaling by Pituitary adenylate; Signaling by Vasoactive Intestinal Peptide |
| `hsa04060` | Cytokine-cytokine receptor interaction | true | Signaling by Chemokines; Signaling by Interferon; Signaling by Interleukin; Signaling by Tumor necrosis factor |
| `hsa04728` | Dopaminergic synapse | true | Signaling by Serotonin/Dopamine |
| `hsa04012` | ErbB signaling pathway | true | Signaling by Epidermal growth factor; Signaling by Neuregulin; Signaling by Pro-neuregulin |
| `hsa04540` | Gap junction | false |  |
| `hsa04081` | Hormone signaling | false |  |
| `hsa04730` | Long-term depression | false |  |
| `hsa04720` | Long-term potentiation | false |  |
| `hsa04211` | Longevity regulating pathway | false |  |
| `hsa04010` | MAPK signaling pathway | true | Signaling by Beta-nerve growth factor; Signaling by Epidermal growth factor; Signaling by Fibroblast growth factor; Signaling by Insulin-like growth factor; Signaling by Placenta growth factor; Signaling by Platelet-derived growth factor; Signaling by Transforming growth factor; Signaling by Vascular endothelial growth factor |
| `hsa04150` | mTOR signaling pathway | true | Signaling by Insulin-like growth factor |
| `hsa04082` | Neuroactive ligand signaling | false |  |
| `hsa04080` | Neuroactive ligand-receptor interaction | true | Signaling by GABA; Signaling by Glutamate; Signaling by Serotonin; Signaling by Somatostatin |
| `hsa04072` | Phospholipase D signaling pathway | false |  |
| `hsa04151` | PI3K-Akt signaling pathway | true | Signaling by Beta-nerve growth factor; Signaling by Epidermal growth factor; Signaling by Fibroblast growth factor; Signaling by Insulin-like growth factor; Signaling by Placenta growth factor; Signaling by Platelet-derived growth factor; Signaling by Transforming growth factor; Signaling by Vascular endothelial growth factor |
| `hsa04810` | Regulation of actin cytoskeleton | true | Adhesion by Collagen/Integrin; Signaling by Integrin; Signaling by SLIT and NTRK-like protein; Signaling by Semaphorin |
| `hsa04723` | Retrograde endocannabinoid signaling | false |  |
| `hsa04721` | Synaptic vesicle cycle | false |  |
| `hsa04350` | TGF-beta signaling pathway | true | Signaling by BMP; Signaling by Growth differentiation factor; Signaling by Inhibin/Activin; Signaling by Transforming growth factor |
| `hsa04668` | TNF signaling pathway | true | Signaling by Tumor necrosis factor |

## Interpretation

- Several false negatives have plausible SpaCCI native labels in all slices, especially broad signaling families such as TGF-beta, cytokine/Jak-STAT/TNF, ErbB/MAPK/Ras/PI3K, and neuroactive ligand-receptor interaction.
- These are candidates for a curated alias review, not automatic benchmark positives. The current reported SpaCCI full4 F1 remains `0.400000`.
- Next safe step: inspect candidate labels pathway by pathway, add only high-confidence alias tests, then rerun scoring as a separate alias-rule version.
