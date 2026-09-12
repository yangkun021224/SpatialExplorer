# Full Benchmark Run — Final Strategy / Process / Results (iterative)

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


> **This file = the single living document for the full run** (strategy + per-round process + output results).
> Status: **Run-1 complete 16/16 + full deep-read done (2026-06-22). Final common-bug catalog below in §★. Round-1 fixes start after the user steps in to discuss.**

---

## ★★ Phase 3/4 final — common-bug catalog + per-bug fix + overall review (2026-06-22, code-verified file:line)

> Run-1 ran 16/16 + per-slice full deep-read (12 DLPFC + hypo + retina + starmap + her2st). **The first 16 slices showed no new functional/scientific bug class; but the newly added seqFISH+ (the deconv primary benchmark) exposed 2 brand-new bugs (OPT-17 PAS reward collapse, OPT-18 deconv adapter fidelity) — see table below.** Every row below has **real source code read to confirm file:line + an assessment of fix soundness/regression risk**. **Hard line: no code changed yet, awaiting user confirmation.**

### ① Top fix (highest leverage) = systemic root cause: the interpreter cannot reach the result files (double-truncation ordering bug)
**Mechanism (verified)**: `orchestrator.py:1228-1235` builds the interpreter input as `_inp = sr.findings[-2000:]` (the **tail** 2000 of stdout) then **appends** a result-file excerpt; `interpreter_agent.py:108` keeps only `code_output[:2000]` (the **head** 2000). → when stdout≥2000, **the appended result-file excerpt is cut away by the head-slice**, leaving the interpreter only a truncated evidence-token. **⚠ There are two identical tail-then-append copies: `orchestrator.py:1228-1235` and `1245-1252` — both must be fixed** (otherwise incomplete).
**One root cause, four beneficiaries**: pathway (OPT-8② drops the #1 hit), QC (OPT-9 misses the true doublet count), deconv (OPT-13), cell_type (falsely claims labels cannot be named).
**Fix**: ① each adapter prints its own JSON result path + the QC token immediately adds `n_predicted_doublets`; ② change the result-file excerpt to a **prepend / independent un-truncated field** (don't let `[:2000]` head-slice cut it); ③ keep the stdout-token as a fallback (for steps with no contract file). **Regression**: concentrated in QC + `*_FALLBACK`/non-adapter steps → needs a fallback safety net. **P0, SOUND-needs-care.**

### ② Common-bug catalog (code-verified)
| ID | Symptom | Verification source (file:line) | Universality | Fix | Soundness/regression | Priority |
|---|---|---|---|---|---|---|
| **OPT-2/6** | VLM fabricates CCI arrows + per-domain pathway/marker panels (true CCI=0, pathway only global) | **Symptom** in `core8_visualization.py:158` (communication panel has no condition); **⚠ red-team correction: the real fix point = the F2 evidence gate `_eligible()` @629-637** (currently judges on confidence/blocked, not `len(comm)`); 157-166 is prompt text that already contains "don't invent", editing there is useless. Note: the `comm_matrix` panel @168 **already has** `condition len>=3` @169 (the fix template is right next door) | **100%** | deterministic **suppress-empty**: in **`_eligible` 629-637 (or `_collect_findings`:90)** gate on `len(comm)>0` + **DATA CONTRACT** feeds only real values; for per-domain feed the real `domain_marker_heatmap` or switch to "collective annotation" | SOUND (panels are independent PNGs, layout not fixed); **suppress must key on empty data, not confidence** (else it collides with `test_cartographer_evidence_gate.py`); **edit point ≠ symptom point** | **P0** |
| **OPT-15** | the consistency gate labels fabricated panels `consistent:true`/`null` | `core8_visualization.py:373-391` (defaults True, True even when empty), runs only when `refine=True` (overview only) | **100%** | deterministic guard: **panel is drawn but its findings slice is empty → judge inconsistent**; applies to all panels | SOUND; this is a safety net once the source (OPT-2/6) is fixed | **P1** |
| ⚠ **prompt-author Agent** (user proposal) | use an Agent to read the reasoning text and write a more precise prompt | — (design proposal) | — | **code-verified verdict: high regression risk, low ROI** (adds non-determinism + routes through a flaky gateway + voids the prompt unit tests); **a DATA CONTRACT achieves the same goal deterministically** | **recommend defer/skip**, use the deterministic approach instead; **needs user decision** | TBD |
| **OPT-5** | CCI uses the GT label column (not the prediction column) | `analyst_agent.py:1106-1114` (name-scan); **preferred_groupby is passed in @1016 but ignored by the native path**, used only for proxy @1403 | **conditional** (triggers when the GT column name matches "celltype"/"*_domain": hits in DLPFC/retina, misses on starmap/her2st `label`) | wire `latest_celltype_col` into 1106-1114; **the fallback must not be a GT name-scan** — the guard **recognizes only GT tokens** (ground_truth/_gt/annotation/original_domain). **⚠ Cannot directly reuse `_FORBIDDEN_GROUPBY` @946 (it contains `'cell_type'`, which would reject the legitimate prediction column cell_type = exactly what CCI should use)** | SOUND-needs-care (LOW-MED regression; non-GT fallback + don't ban cell_type) | **P0** |
| **OPT-14** | CCI SpaCCI species defaults to 'Human' → mouse gets 0 LR pairs (**confirmed in MOSTA code = mechanism b**: scout species_guess="mouse" is correct, but **never threaded to SpaCCI**) | `analyst_agent.py:1203` (`getenv('..SPACCI_SPECIES','Human')` env never set); template signature 1015-1018 has no species param, call site 596-599 has species_guess but does not forward it | **species** (fatal for mouse retina/starmap/MOSTA, human happens to be right) | **⚠ red-team correction: cannot just switch species** — SpaCCI's `vendor/…/SpaCCI-main/R/database.R:34-35` is a hard-`stop()` for `species=Mouse & database=CellPhoneDB` (CellPhoneDB has only a human DB) → switching species alone **crashes**, it's not a fix. **Correct = switch species+database together (→ CellChat has mouse) or route mouse to SpaTalk (ships mouse lrpairs, already has 'auto' @cci_adapters.py:1297-1306)** | **❌ the original "SOUND low-risk" rating was wrong → change to needs-care/medium-risk** (the GRN analogy breaks: GRN's mm_mgi is drop-in, the SpaCCI mouse DB is in another backend) | **P0** |
| **OPT-8①②③** | ① NES sign (negative treated as enriched) ② alphabetical truncation drops the #1 ORA hit (OXPHOS) ③ the headline figure draws prerank (0 significant), not ORA | ② `pathway_adapters.py:203,239` (head with no sort) ③ `core8_figures.py:323` (`if prerank:` only checks file existence) | ②③ **100%**; impact depends on whether significant items get hidden (severe on DLPFC / harmless on starmap) | ② sort by "Adjusted P-value" (column @216 already exists) ③ gate on `n_ora_sig>0` to draw the ORA significant set; **fix ②③ together in one change** | SOUND; **needs-care: the static caption @1256 goes stale → update it in sync** (else the new figure↔text mismatches) | **P1** |
| **OPT-13** | deconv succeeds but is treated as failure / "insufficient output" | same systemic root cause (interpreter can't read proportions/RMSE/JSD) | conditional (this retina slice correctly reports success) | same as systemic root cause ① (let the deconv interpreter read the result file) | fixed together with the systemic root cause | **P1** (folded into ①) |
| **OPT-9** | the QC doublet text reads top-12, missing the true True count/max | token @766 doesn't print `n_predicted_doublets`; the truth is in `qc_scrublet_doublets.v1.json` | conditional/frequent | same as systemic root cause ① (QC token adds n_predicted_doublets + reads JSON) | fixed together with the systemic root cause | **P1** (folded into ①) |
| **OPT-10** | GRN "TF"s are non-TFs (ENO1/PKM/RPL6/SOD1/UBB/YWHAZ…) | `hs_hgnc_tfs.txt` contains junk; **correction: the mouse list is also polluted**; **no species switch**, all 5 adapters default to human (grn_adapters:1104…), mouse only silently falls back (:156-158) | **species** (human pollution is visible; mouse happens to use the fallback correctly but the list itself is also dirty) | **surgically delete junk rows (human+mouse together)**; **do not wholesale-swap to Lambert2018** (changes all GRN output + breaks the fallback); add a provenance header | deleting rows is SOUND low-risk; **"don't touch mouse" leaves tension** (the mouse fallback still cites 4/6 junk) → must clean both together | **P2** |
| **OPT-16** | cosmetic: manifest title pasted onto the wrong panel / metric-bars target-line text overlap / paper-target inconsistent across files (0.530 vs 0.55) / her2st→"visium" alias (`platform_aliases.py:8`, intentional) | multiple places | cosmetic across slices | fix the title→file mapping / move the annotation / single source for target | cheap low-risk | **P3** |
| **OPT-0** | K comes from GT (SDD K = input; SVG metric K is scoring only) | orchestrator:839-852 (tagged + blind fallback); core8_figures:817 (does not write back to obs) | 100% | **don't fix** — a disclosed benchmark convention, not leakage; keep the provenance tag | removing it would break the protocol | **don't fix** |
| 🔴 **OPT-17 (NEW, exposed by the seqFISH+ addition)** | **the blind PAS selector rewards degenerate collapse** — graphst collapses all 71 spots into 1 domain, **PAS=0 is mathematically optimal for 1 domain** → blind selection picks the collapse, headline labels it "high", prose hallucinates "layered tissue" | selector **`biology_markers.py:161 pas_biology_select` (`best_pas=min(...)` picks the PAS=0 collapse)** + `result_arbitration.py` (`compute_pas` math self-confirms 1 domain → PAS=0) | conditional (only triggers when some tool collapses; on DLPFC/starmap graphst doesn't collapse → **does not contaminate the headline SDD benchmark**) | **in the selector** add a floor for trivial partitions (n_domains≤1 hard-penalty, =2 flag); **change `pas_biology_select`, not `compute_pas`** | needs-care (changes a blind signal; needs unit-test guardrails to avoid harming legitimate low-K=4) | **P1 (capability #1 validation hole)** |
| 🟠 **OPT-18 (NEW, exposed by the seqFISH+ addition)** | **deconv `giotto_dwls_direct` deviates from the canonical SpatialDWLS** → proportions over-smoothed, JSD 0.156 vs 0.064 (2.4×) | `deconvolution_adapters.py:1804-2013`, `_select_hvg:636-649` | affects all deconv (quality gap) | add 3 pieces: ① Gini marker (not full HVG) ② normalizeGiotto (not raw) ③ cluster-aware runDWLSDeconv (not per-spot direct compute) | needs-care (changes the deconv main path; argmax already 98.6% correct, only sharpness); **not bounded-smoke** (the run is FULL) | **P1 (deconv benchmark quality)** |
| 🔴 **OPT-19 (NEW, exposed by the IPMN addition, code-verified)** | **CCI export positional subsampling starves the LR library** → `adata.X[:500,:2000]` + `var_names[:2000]` (CellRanger chr1 order, not HVG) → only 3 LR pairs left → 12 candidate → 0 significant → **F1=0 vs 0.82** | `analyst_agent.py:1084-1093` (`_max_cells=500/_max_genes=2000` positional slice) | **kills the entire CCI human benchmark** (IPMN F1=0; her2st same, candidates=0) | ① change the gene subset to HVG/marker or **take the union with the SpaCCI LR library genes**; ② register `CCI_DERIVE_MAX_CELLS/GENES` into the force_full/--benchmark lift | fixable and recoverable (typical LR genes MIF/CD74/TGFBR are past index 2000 but pass the 10% filter); **fix-blocker = OPT-15 class** (force_full lifted the SpaCCI cap but not the DERIVE cap → no effect) | **P0 (root cause of CCI benchmark failure)** |

> **⚠ Important update**: the first 16 slices (12 DLPFC+hypo+retina+starmap+her2st) **genuinely had no new functional bug class**; but **the newly added seqFISH+ (the deconv primary benchmark) exposed 2 brand-new bugs (OPT-17/18) in one shot** — confirming the value of "adding these 3 missing datasets". OPT-17 is the most serious (it strikes the blind-selection capability itself), but **does not contaminate the published SDD benchmark numbers** (graphst doesn't collapse on those data).

### ②.5 🔴 Red-team independent review corrections (2026-06-23, adversarial audit of this catalog's fixes)
> Red-team conclusion: **the bugs are all real (cited file:line all confirmed, SVG>HVG holds up under measurement, OPT-17/19 line numbers exact), but several of the catalog's fixes are invalid/incomplete and must be revised before any fixing starts:**
1. **OPT-14 fix was originally wrong (already revised in the table above)**: switching species alone crashes SpaCCI (CellPhoneDB has no mouse DB, `database.R:34-35` hard-stop) → must **couple species+database or route to SpaTalk**; original "SOUND low-risk" → needs-care.
2. **OPT-2/6 edit point was originally wrong (already revised in the table above)**: the real gate is `_eligible()` 629-637, not the 157-166 prompt text.
3. **OPT-18 unflagged fix-fix conflict**: cluster-aware `runDWLSDeconv` needs enough pre-clustered spots, but deconv `max_spots=120` (`deconvolution_adapters.py:1910/~2397`) → too few → triggers R `stop()` → "JSD too high" becomes "hard crash"; also normalizeGiotto must come before `_select_hvg` (HVG must be selected after normalization).
4. **OPT-5 unflagged landmine**: the existing `_FORBIDDEN_GROUPBY` @946 **contains `'cell_type'`** → if reused directly as the CCI fallback guard, it would **reject the legitimate prediction column cell_type** (exactly what CCI should use) → the guard must recognize only GT tokens (ground_truth/_gt/annotation/original_domain), **don't ban cell_type**.
5. **The systemic root cause has two copies**: `orchestrator.py:1228-1233` **and `1245-1249`** are both tail-then-append → fixing only one is incomplete.
6. **B1 explicitly filed (candidate vs significant confusion)**: the IPMN report reads `n_candidate=12` as "12 significant" (truly 0 significant) — a clear error where the CCI interpreter **takes the candidate count as the significant count**, worth listing separately (not just under OPT-2/6).
7. **B2 attribution correction**: MOSTA=0 is **fully explained by OPT-14 alone** (mouse genes never match the Human DB, independent of subsampling; IPMN with the same 500×2000 still has 12 candidates = proof OPT-19 alone doesn't reach zero) → don't describe MOSTA as "OPT-19 stacking causes zero"; **fixing only OPT-19 without OPT-14 leaves MOSTA still 0**.
8. **A4 softened (I overstated again)**: MOSTA "SVG 300.0" is **not made up** — it's `-log10(pval)` underflow capping (and it's rank1-6, not 9-12), the genes are real → a **display-cap/column-confusion** cosmetic item, not data fabrication.
- **usability**: §★ (this section) is the **single final version**; **all the incremental log below ~line 99 is void** (old OPT line numbers/priorities conflict with here; §★ governs).

### ②.6 🔴 Second red-team (independent second opinion) addendum (2026-06-23)
> The first red-team caught fix errors; the second red-team caught **"§②.5's corrections were comments, not applied to lines"** (I have since really changed the lines accordingly: the OPT-5 line guard, the §① second copy 1245-1252, the SVG scorecard lines 86/90), and adds:
1. **🆕 OPT-20 (new bug, cross-species pathway GMT)**: mouse data (mosta/starmap, 4/4) runs the **human `h.all.v7.0.symbols.gmt`** (no mouse Hallmark), relying on `gene_symbol_transform:uppercase` as a crude uppercase mapping (losing the real ortholog), **and this caveat is in the result JSON but dropped by analysis_report (0 mentions)**. **⚠ Correcting myself**: §⑥-suppl. note2's claim that "pathway has an uppercase fallback → all correct" is **wrong** — it's a **lossy hack, not the clean species switch that GRN's mm_mgi is**. Fix = provide a mouse GMT (or ortholog mapping) + the report must retain the species caveat. **P2**.
2. **🆕 QC never computes mitochondrial `pct_counts_mt` (7/7)**: a core scanpy QC metric is broadly missing. Missing-feature, low-risk. **P3**.
3. **OPT-4 should be catalogued (same class as OPT-0, disclosure)**: `result_arbitration._sort_key/_arbitration_score` uses GT `ari/nmi` as the primary sort key when GT is present — like OPT-0, a "disclosed benchmark convention", omitted from §②, now recorded (**don't fix**, but list for completeness).
4. **Nail down the OPT-17 fix point**: not changing `compute_pas`, but **the selector `biology_markers.py:161 pas_biology_select` (`best_pas = min(...)` picks the PAS=0 collapse)** + `result_arbitration.py`; the floor/penalty goes in the selector.
5. **OPT-8 scope**: the alphabetical truncation is in **the result JSON contract itself** (`top_ora_pathways`/`top20_overlap`), so **7/7 reports never name a significant pathway** (broader than "figure only").
6. citation bookkeeping: OPT-18's scope should be the R builder 1804-1902 + Python 1905-2031 (`giotto_dwls_direct` is the mode string @1888), all three claims confirmed in substance; `deconvolution` under --benchmark is indeed FULL (DECONV_MAX_SPOTS→100k/GENES→5000), **confirming OPT-18 is not bounded-smoke** (the smoke label belongs to QC/pathway).
> **Second red-team verdict**: all bug claims are credible, none fabricated; the 4 things to do before fixing (OPT-5 line guard ✅ done / §① second copy ✅ done / add OPT-20+QC-MT% / clean up the SVG beats-HVG wording ✅ done) — **all now landed in the doc**.

### ③ Overall review (Phase 4): rebuttals / fix-fix conflicts / ordering
- **⚠ Rebuttal 1**: **OPT-2b (the L215 tissue clause) does not hold** — `_tissue_clause:215-221` returns "" when unknown, and when known pins the real tissue + prevents renaming, so it's a **safety net, not a fabrication source**. → **The VLM morphology error (round blobs) comes from image2's own generation, not the prompt**; fixing morphology requires "feeding the real domain map as a reference base image" (changes the image2 input, **may affect the user's art style, a trade-off**), editing prompt text is useless.
- **⚠ Rebuttal 2**: OPT-10's "clean human/mouse separation" does not hold — there's no species switch, the mouse list is also dirty, and mouse only happens to use the fallback correctly.
- **fix-fix (largely synergistic)**: OPT-8②+③ **must go together** (same adjP sort + caption); OPT-5 doesn't conflict with the systemic root cause (data wiring vs result reading); **OPT-2/6 suppress-empty must key on empty data, not confidence/route** (the only real mine, else it collides with `test_cartographer_evidence_gate.py`); OPT-10 human-only is incomplete because of the mouse fallback (must clean both together).
- **No pure nitpick items**; **the only one to leave alone = OPT-0** (intentional).

### ④ Suggested round-1 fix order (act only after user confirmation; **includes the newly dug OPT-17/18/19 from the additions**)
1. **Systemic root cause ① (P0, highest leverage)** — one change fixes the pathway/QC/deconv/cell_type interpreter layer (OPT-8② data side, OPT-9, OPT-13). Do first, with unit-test guardrails.
2. **CCI trio (P0, fix CCI together)** — **OPT-14** (species, mimic the GRN `_resolve_tf_names` fallback) + **OPT-19** (change export to HVG / union with LR library genes, register the `CCI_DERIVE` cap into force_full) + **OPT-5** (remove GT leakage, non-GT fallback guard). **CCI is now double-killed by OPT-14+19, must be fixed together** for the CCI benchmark to recover.
3. **OPT-8②+③ (P1, merged)** — ORA sort + headline draws ORA + sync the caption.
4. **OPT-18 (P1)** — deconv adapter adds Gini marker + normalizeGiotto + cluster-aware DWLS (align with canonical SpatialDWLS); needs R/Giotto changes, larger regression surface, validate separately.
5. **OPT-17 (P1, changing a blind signal needs care)** — PAS adds a floor for trivial partitions (n_domains≤1 hard-penalty, =2 flag), the selector skips degenerate solutions; **unit-test guardrails to avoid harming legitimate low-K**.
6. **OPT-2/6 + OPT-15 (P0/P1 deterministic part)** — suppress-empty (key on empty data) + DATA CONTRACT + consistency guard; **defer the prompt-author Agent**.
7. **OPT-10 + OPT-20 (P2, species resources)** — OPT-10: surgically delete junk from human+mouse together + provenance; **OPT-20: pathway provides a mouse GMT/ortholog mapping + the report retains the species caveat**.
8. **OPT-16 + QC-MT% (P3)** — cosmetic touch-ups (scout `has_he_image` mislabel, display cap) + QC adds `pct_counts_mt`. OPT-4 (GT sort), like OPT-0, **not fixed**, only catalogued for disclosure.
→ After fixing, run **Run-2 validation** (do the problems disappear? no regression? metrics don't drop? **recompute SVG against published HVG, don't overstate again**).

### ⑤-DECIDED User decisions (2026-06-23)
1. **VLM fix → deterministic approach first** (DATA CONTRACT + suppress-empty + guard; defer the prompt-author Agent as an optional enhancement).
2. **Species resources → surgical cleanup** (delete junk from the human+mouse TF tables together + provenance; pathway provides a mouse GMT/ortholog; do **not** swap to Lambert2018).
3. **VLM morphology → textual geometry + keep the art style** (prompt describes the real geometry in words; do **not** feed a reference base image, keep image2's artistic style).
4. **Round-1 scope → P0+P1 core together** (systemic root cause + CCI trio + pathway OPT-8 + VLM determinism + OPT-17/18) → Run-2 validation; P2/P3 (OPT-10/20/16/QC-MT%) left for later.
*(I decide the CCI species tool path: mouse goes through SpaTalk 'auto' or coupled CellChat, don't force-switch CellPhoneDB.)*

### ⑤ (original) The 3 decisions needing user sign-off (superseded by ⑤-DECIDED)
1. **prompt-author Agent vs deterministic DATA CONTRACT**: verification rates the authoring agent high-regression/low-ROI; recommend shipping the deterministic approach first, agent as an optional enhancement.
2. **OPT-10**: surgically delete junk from human+mouse together (recommended) vs swap to Lambert2018 (high risk).
3. **VLM morphology**: whether to accept "feeding the real domain map as a reference base image" to fix the blob morphology (may affect the art style you like).

### ⑥ Run-1 metrics scorecard (blind-selected value vs same-protocol target; all 16 slices, pulled from `benchmark_metrics`)
| Slice | SDD ARI (blind vs target) | SVG downstream ARI | cell_type/deconv | Notes |
|---|---|---|---|---|
| dlpfc151507 | 0.476 vs 0.550 (Δ−0.074) | 0.471 | — | blind-selected graphst < oracle stagate 0.52 (cost of the blind-selection ceiling) |
| dlpfc151508 | 0.497 vs 0.550 (Δ−0.053) | 0.424 | — | same as above |
| dlpfc151509 | 0.470 vs 0.550 (Δ−0.080) | 0.450 | — | same as above |
| dlpfc151510 | 0.482 vs 0.550 (Δ−0.068) | 0.433 | — | same as above |
| dlpfc151669 | **0.683** vs 0.550 (Δ+0.133) | 0.360 | — | Br5595 K5 |
| dlpfc151670 | 0.586 vs 0.550 (Δ+0.036) | 0.392 | — | |
| dlpfc151671 | 0.643 vs 0.550 (Δ+0.093) | 0.470 | — | |
| dlpfc151672 | 0.647 vs 0.550 (Δ+0.097) | 0.578 | — | |
| dlpfc151673 | 0.648 vs 0.550 (Δ+0.098) | 0.489 | — | Br8100 K7 |
| dlpfc151674 | 0.602 vs 0.550 (Δ+0.052) | 0.423 | — | |
| dlpfc151675 | 0.600 vs 0.550 (Δ+0.050) | 0.449 | — | graphst blind-selection overturns scout's #5 |
| dlpfc151676 | 0.573 vs 0.550 (Δ+0.023) | 0.423 | — | |
| **DLPFC-12 mean** | **≈0.576 vs GraphST 0.557 → on par/slightly higher ✅** | > HVG under this pipeline's protocol (**not the published metric**, see the SVG correction above) | — | 507-510 individually below 0.55 (blind ceiling), but the 12-slice mean overtakes |
| celltype_hypo | 0.090 (MERFISH, not an SDD benchmark) | 0.625 | **cell_type 0.881** vs STAMapper 0.863 ✅ | all 8 functions |
| celltype_retina | 0.340 (MERFISH) | 0.788 | **cell_type 0.871** (near the DV1 median 0.90) | leakage-clean blind selection |
| starmap | **0.573 vs 0.307 (Δ+0.266) ✅** | 0.477 | — | substantially exceeds the paper STAGATE |
| her2st | 0.179 (hard tumor, honestly low) | **0.130** (this protocol > HVG 0.092; **published metric marginal vs HVG 0.122**) | — | tf path is clean |

**Scorecard conclusion**: SDD DLPFC-12 mean on par/slightly higher than GraphST, starmap substantially exceeds the paper; cell_type on both slices on par/overtakes with no leakage; **SVG ⚠ see the "self-correction" below**. **The metrics are genuine and valid** — the common bugs all live in the report/VLM/interpreter layer and the non-benchmark functions (CCI/GRN), and **do not contaminate the contested benchmark numbers like SDD/cell_type** (CCI excepted, broken by the OPT-14 species issue). **The blind-selection ceiling is honestly exposed** (507-510 individually below target) — exactly the "knowing when you are not optimal" that capability #3 calibration is about.

> **⚠ SVG vs HVG metric (2026-06-23, two rounds of calibration via self-check + red-team measurement) — neither overstate nor overcorrect**:
> - **Red-team measurement** (rerun `compute_svg_downstream_metric` @dlpfc151507): SVG=**0.4715**, HVG=**0.3813**, beats_hvg=True, **both arms same protocol** (Banksy λ=0.2 + K-tuned Leiden, same 2000 genes, same normalization) → **under the run's own "spatially-aware symmetric protocol", SVG is indeed > HVG, a fair and reproducible internal result** (my earlier self-check "baseline=None is untrustworthy" was an **over-correction**: the JSON field is empty, but the metric is recomputable and holds).
> - **But ≠ a published-benchmark-level win**: the run's protocol (Banksy+K-tuned) **differs from** the GB2025 standard protocol; under the **published** metric, **HVG 0.4163 overtakes SPARK-X 0.406 (DLPFC) = not super**, her2st 0.130 vs HVG 0.122 = marginal.
> - **→ Correct framing**: "**under this pipeline's spatially-aware protocol SVG>HVG (measured)**, but **make no claim of beating HVG under the published standard protocol**". Report it as an internal-protocol result, **not as a SOTA-beats-HVG selling point**. `benchmark_metrics` should additionally record the `hvg_baseline` value (currently None) for auditability.

#### ⑥-suppl. Adding 3 benchmarks (seqFISH+/IPMN/MOSTA, Phase 6, SUPPLEMENT ALL_DONE @22:27)
| Benchmark | Metric | Blind value vs target | Verdict | Root cause (all fixable) |
|---|---|---|---|---|
| **deconv · seqFISH+** | JSD↓ | **0.156** vs 0.064 | 🔴 | **OPT-18** deconv adapter fidelity (no Gini marker / no normalizeGiotto / not cluster-DWLS; argmax 98.6% correct but proportions over-smoothed) + OPT-17 SDD collapse |
| **CCI · IPMN HG1** (human) | pathway-F1 | **0.0** vs 0.82 | 🔴 | **OPT-19** CCI positional subsampling `adata.X[:500,:2000]` (code-verified) → 3 LR pairs / 0 significant; GT-degeneracy nuance |
| **CCI · MOSTA E10.5** (mouse) | F1 | **0.0** vs 0.52 | 🔴 | **OPT-14** species (species_guess=mouse not threaded to SpaCCI → Human DB → 0 LR; mechanism b confirmed in code) + OPT-19 latent stacking |

**🔄 Cross-3 common-error summary (answering "check whether the 3 share commonalities"):**
1. **All 3 low scores are fixable engineering bugs, not algorithm/leakage issues**; each = a "main-path fidelity" bug for that function, untestable in the first 16 slices (deconv/CCI weren't their primary functions) → **the core value of the addition = exposing OPT-14/18/19**.
2. **🔑 Three inconsistent species behaviors (after correction)**: for the same mouse problem, 3 functions handle it 3 ways — **GRN cleanly switches to mm_mgi (correct)**; **pathway crudely uppercases (a lossy hack + drops the caveat = OPT-20, not "correct")**; **CCI has no fallback at all → wrong to 0 (OPT-14)**. → CCI most needs fixing (mimic GRN); pathway also needs fixing (provide a mouse GMT/ortholog). **Stop saying "pathway is all correct".**
3. **OPT-2/6 report+VLM fabrication = 3/3 reproduced**: seqfish (VLM fakes a whole brain + fake cell types), ipmn (report falsely claims "12 significant" but truly 0 + fake H&E regions), mosta (**the SVG table makes up rank9-12 as score 300.0**, though the figure is correct + VLM draws CCI=0 arrows + fabricates anatomical domain names).
4. **Systemic root cause (interpreter reads the token, not the result file) + scout `has_he_image:true` mislabel (datasets built from CSV/h5ad) = 3/3 reproduced**.
5. **OPT-17 SDD collapse/degeneracy = 2/3 conditional** (seqfish collapses to 1 domain, ipmn GT is 95% single-class degenerate; **mosta healthy with 18 domains ARI 0.307** — proof OPT-17 only triggers on small/degenerate data).
6. **mosta adds a transparency gap**: hides CUDA seed failures (2 GraphST + all 5 STAGATE dead), no warning on the species error, CCI route mislabeled.
7. **OPT-12 text overlap/garbling** (mosta GRN `Tnrsr8`), **OPT-9/8 reproduced but benign/safe**.
**Verdict**: the addition completes all 9 benchmarks; **the 3 low scores are all located, fixable engineering bugs (OPT-14/18/19 + common OPT-2/6/17), not scientific/algorithmic failures**. CCI was double-killed (OPT-14 mouse + OPT-19 human), deconv dragged down by adapter fidelity — after fixing they will most likely rebound substantially (IPMN's LR genes and seqFISH+'s argmax both already prove the signal is there).

---

## 0. Purpose and iteration philosophy
**Purpose**: have the Agent **autonomously run the full core8 end-to-end** on the 9 real benchmarks, using the metrics as a correctness health-check, **iteratively exposing problems → fixing code → re-running**, until the pipeline is **robust and complete**. **Only download new datasets once the pipeline is robust.**
**Iteration**: Run 1 will most likely expose a batch of problems → fix → Run 2 → possibly Run 3 → … → robust.
**Red lines**: fix code then re-run; never hand-edit outputs / sneak GT into decisions / swap datasets to game scores / break blind selection / tune thresholds with GT; on tool failure honestly record FAIL, never paper over it with a surrogate.

---

## 1. Key decisions (settled with the user)
1. **Unified normal entry point**: all 9 benchmarks go through `python3 run_agent.py --dataset X --core8-pipeline --benchmark` (**which functions run is decided by the Agent's own gating** — itself a capability under test).
2. **DLPFC 12 slices** = **one complete, independent core8 run per slice** (12 independent runs).
3. **Re-run everything**, reusing no old results (including MOSTA).
4. **2 tasks in parallel** (GPU ≤2; CPU-only tasks can be stacked on top).
5. **Do not download new data**; functions missing inputs are honestly BLOCKED.
6. **deconv / CCI go through the normal flow** = register their benchmark data as `--dataset` entries (see §4).

---

## 2. MOSTA slice mismatch — resolved (after reading targets)
- **CCI-MOSTA anchor = `MOSTA_Fig4C`**: data = **`E10.5_E2S1.MOSTA`** (`data/datasets/Cell_Communication/data/E10.5_E2S1.MOSTA_exprsn_df.csv`, i.e. the slice that scored 0.392 this session), truth = `table_s3_pathway_truth.v1.json`, **competitor = COMMOT/SpaCCI F1 0.52** (precision 0.40/recall 0.71).
- The registry's `stereo_seq_mosta` = **E16.5** is an [SDD] dataset (domain annotation), **unrelated to CCI** — not a mismatch, just different functions using different slices. ✅ Clarified.
- **IPMN = `IPMN_Fig3B`**: 3 samples LG1/HG1/PDAC3 (`IPMN_{LG1,HG1,PDAC3}_exprsn_df.csv`), competitor = **SpaCCI** (Avg_F1 **0.757**; per-sample LG1 0.57 / HG1 0.82 / PDAC3 0.88).

---

## 3. Dataset × primary-function × competitor matrix (final)

| # | Dataset (registry / to register) | Platform | Primary function (has competitor) | Competitor (single) | Incidental functions | Status |
|--:|---|---|---|---|---|---|
| 1–12 | `dlpfc151507/08/09/10/669/670/671/672/673/674/675/676_visium` (12 slices) | Visium | **SDD** (12-slice mean) + **SVG** | SDD: GraphST **0.557** (12-slice mean) · SVG: beats HVG | QC, pathway, GRN | ✅ Registered |
| 13 | `starmap_benchmarkst` | STARmap | **SDD** | banksy/ADEPT **0.594** | QC, SVG, pathway, GRN | ✅ Registered |
| 14 | `her2st_f1` | ST | **SVG** | beats HVG | QC, SDD, pathway, GRN | ✅ Registered |
| 15 | `celltype_merfish_hypothalamic` | MERFISH | **cell_type** | STAMapper **0.863** | QC, SVG, CCI?, pathway, GRN | ✅ Registered (+ref) |
| 16 | `celltype_merfish_retina` | MERFISH | **cell_type** | DV1 median **0.90** | same as above | ✅ Registered (+ref) |
| 17 | **seqFISH+** (to register) | seqFISH+ | **deconv** | SpatialDWLS **0.064** (JSD↓) | cell_type (prerequisite) | 🔧 register in §4 |
| 18 | **IPMN** (to register, 3 samples) | — | **CCI** | SpaCCI Avg_F1 **0.757** (HG1 0.82) | — | 🔧 register in §4 |
| 19 | **MOSTA E10.5_E2S1** (to register) | Stereo-seq | **CCI** | COMMOT/SpaCCI F1 **0.52** | — | 🔧 register in §4 |

**Notes**:
- **#1–12 yield two metrics per slice**: each slice's core8 produces both SDD and SVG; **SDD-DLPFC benchmark = 12-slice mean ARI vs 0.557**; SVG per-slice (beats HVG).
- **DLPFC has no paired scRNA reference** → on the 12 slices **cell_type/deconv will be BLOCKED** (honestly skipped) → each slice actually runs **QC/SDD/SVG/pathway/GRN** (5 functions, all lightweight, no heavy GPU). Gating decides this automatically from `has_reference_scrna` (`core8_pipeline_blueprint.py:227`).
- **#15/16** have references → cell_type/deconv gating opens; CCI depends on whether cell_type labels exist.

---

## 4. Make deconv/CCI go through the normal flow — register them as datasets (Run 1 Step 0)
**deconv and CCI are already standard core8 functions** (`core8_pipeline_blueprint`: deconv depends on cell_type; CCI depends on cell_type). They were "special" before only because they **were not registered as `--dataset` entries**. Step 0 adds the three:
- **seqFISH+**: already has `st.h5ad` + `sc.h5ad` (`execution_inputs.py:311-347`) → register as a deconv dataset + supply `--reference-h5ad`.
- **IPMN / MOSTA (E10.5_E2S1)**: originally CSV; but preprocessed h5ad already exists under `data/derived/agent_runtime_prepared_inputs/cci/` (MOSTA confirmed present) → register pointing at the preprocessed h5ad (avoid on-the-fly conversion).
- After registering, **actually run to verify that gating really opens deconv/CCI** (see §11 risks).

---

## 5. Run mechanism
- **Interpreter**: `/home/indulge/envs/spatial-explorer/bin/python3`, `PYTHONPATH=src`.
- **Command**: `run_agent.py --dataset X --core8-pipeline --benchmark [--reference-h5ad <ref> --reference-label-column <col>] --output-dir outputs/full_run_1/X`.
- **Config fidelity is automatic**: the P2 resolver fires automatically in `_main_body` (n_spots≤50k → paper config), writing `fidelity_resolution.json`. **The old "fake-low metrics" root cause is now fixed automatically.**
- **Species is automatic**: DataScout detects it automatically (including the mouse-as-human Ensembl correction).
- **2 in parallel**: GPU ≤2; each task has its own output directory (checkpoint), and a crash only requires re-running that slice.
- **Disconnect protection**: nohup + watchdog (woken on file appearance / process exit).
- **Metric collection**: **computed directly from the output adata** (report.json is occasionally empty).

---

## 6. Watch-outs distilled from the first failure (track each one)
| Pitfall | Status / how to watch |
|---|---|
| Bounded-smoke fake-low | ✅ resolver fixes automatically; check `fidelity_resolution.json` to confirm it fired |
| Reference-cap mode collapse | ✅ ref=30000; for cell_type check #predicted classes ≈ #GT classes |
| `--benchmark` does not raise epochs | ✅ resolver supplies them; check deconv/CellNEST epochs |
| CCI species bug | ✅ DataScout detects species automatically |
| **⚠️ tool failure → LLM falls back to a surrogate** | **Watch closely, live**: every run, check run_log to confirm the real tool (GraphST/STAMapper/commot…) actually ran, **not a PCA+KMeans surrogate**; a surrogate found = record FAIL and inspect the code |
| report.json metrics empty | ✅ compute directly from adata |
| Host reboot (heavy GPU load) | ≤2 in parallel + checkpoint; a reboot only re-runs the unfinished ones |

---

## 7. Failure / triage strategy (Run 1's core deliverable = a problem list)
Assign each dataset×function a status: **PASS** (real tool actually ran + reasonable metric) / **LAG** (really ran but below competitor, record the gap) / **SURROGATE** (❌ surrogate stand-in, must fix) / **BLOCKED** (missing input, honestly skipped, not a defect) / **CRASH** (record traceback, must fix).
**Run 1's goal is not all-PASS, but to expose every SURROGATE/CRASH/abnormal LAG into a list → next round fix code per the list.**

---

## 8. Execution order (Run 1, 2 in parallel)
- **Step 0**: register the three datasets seqFISH+/IPMN/MOSTA-E10.5 + run one smoke test to confirm they load.
- **Batch 1** (lightweight, validate the pipeline first): `dlpfc151673` ‖ `her2st_f1` (full core8 each). Check run_log + metric health.
- **Batch 2**: the remaining 11 DLPFC slices, rolling 2-in-parallel (all lightweight).
- **Batch 3**: `starmap_benchmarkst` ‖ `celltype_hypo` (the latter is GPU-heavy).
- **Batch 4**: `celltype_retina` (GPU-heavy) ‖ `seqFISH+ deconv`.
- **Batch 5**: `IPMN CCI` ‖ `MOSTA CCI` (CPU-ish).
- **Batch 6**: aggregate → backfill §10 + produce the problem list.

---

## 9. Output structure
```
outputs/full_run_1/
  dlpfc151507/ … dlpfc151676/   ← 12 slices, each core8 + run_log + fidelity_resolution.json
  starmap/  her2st/  celltype_hypo/  celltype_retina/
  deconv_seqfish/  cci_ipmn/  cci_mosta_e10.5/
  _summary.md                    ← this round's metric summary (computed from each adata)
```

---

## 10. Run 1 results tracking (fill in during execution)
| Dataset | Primary function | Status | Metric | Competitor | Verdict | Real tool? (run_log) | Notes |
|---|---|---|---|---|---|---|---|
| dlpfc 12 slices | SDD (mean) | ⬜ | | GraphST 0.557 | | | per-slice + mean |
| dlpfc 12 slices | SVG | ⬜ | | beats HVG | | | per-slice |
| dlpfc (each slice) | QC/pathway/GRN | ⬜ | (coverage) | — | | | cell_type/deconv expected BLOCKED (no ref) |
| starmap | SDD | ⬜ | | 0.594 | | | |
| her2st | SVG | ⬜ | | beats HVG | | | |
| celltype_hypo | cell_type | ⬜ | | STAMapper 0.863 | | | |
| celltype_retina | cell_type | ⬜ | | median 0.90 | | | |
| seqFISH+ | deconv | ⬜ | | DWLS 0.064 | | | cell_type first, then deconv |
| IPMN | CCI | ⬜ | | SpaCCI 0.757 | | | 3 samples |
| MOSTA E10.5 | CCI | ⬜ | | COMMOT 0.52 | | | re-run (do not reuse 0.392) |

---

## 11. Remaining uncertainties / risks (Run 1 must verify; exposing them is the point)
1. **🟠 Will gating really open deconv/CCI**: after registration DataScout may still judge "unsupported" and skip → if so, that is Run 1's first problem to fix.
2. **🟠 deconv dependency chain**: deconv needs cell_type to run first; seqFISH+ consumes the sc reference in both steps, so whether they chain cleanly needs an actual run.
3. **🟡 How to aggregate IPMN's 3 samples**: the competitor reports an Avg_F1 (0.757) and per-sample; Run 1 runs per-sample first + takes the mean against Avg.
4. **🟡 Label-column name of the registered h5ad**: the cell_type column name for CCI/deconv must match (`--reference-label-column`).
5. **🟡 Total runtime for 12 slices + 5 core + 3 CCI/deconv**: under 2-in-parallel it may take several to a dozen-plus hours; rely on checkpoints to survive reboots.

---

## 13. Cleanliness / anti-leakage verification (checked before Run 1 launch, 2026-06-22)
Run 1 is a **blind run, GT enters no decision**, used only for offline scoring. Code-level mechanisms (verified read-only):
- **Tool/result-column selection = blind PAS** (`core8_figures.py:700` "LEAKAGE CONTROL"); GT (ARI/NMI) only SCORES the blindly-selected column, it does not decide which column to pick. There was once an "order tools by ARI" oracle-leakage bug, **now fixed to blind selection**.
- **GT labels go only to the offline scorer** (`compute_ari_nmi`), never fed to tools / never into decisions.
- **GT-keyed selection prior is disabled by default** (`selection_policy.py:531`, requires `SE_ALLOW_SELECTION_LEAKAGE=1` to enable, which we don't).
- ~~**K is estimated blindly**, not taken from the ground-truth domain count.~~ **⚠️ Correction (see OPT-0)**: **the cluster count K is taken from GT in benchmark mode** (`orchestrator.py:839-852`, `n_classes_source="ground_truth"`); blind silhouette is only a fallback in deployment / when there is no GT. **Method selection is truly blind, but K is not** — this section's earlier "K estimated blindly" wording has been corrected.
- **biology markers only break PAS ties** (using prior markers, not GT).
- Honest note: the GT column physically exists in the h5ad (the data carries it), but decisions don't read it; the reference scRNA for cell_type/deconv is a legitimate tool input (≠ spatial GT), not leakage.
- **Hard live evidence (dlpfc151507, 2026-06-22)**: two tools, graphst (PAS 0.009, ARI 0.476) vs stagate (PAS 0.036, ARI **0.523**). The Agent picked **graphst (0.476)** by blind PAS, **not the higher-ARI stagate (0.523)** (the report labels it `oracle_best`). → Voluntarily giving up 0.05 ARI = **it would never do this if it peeked at GT** = selection is truly blind, zero leakage. `selection_basis=blind_pas`, GT only for after-the-fact comparison.

## 14. Networked verification — design principles and R4 capability positioning (settled with the user 2026-06-22)
**We have a truly networked Agent**: `literature_agent` (real APIs: EuropePMC / CrossRef / PubMed / Semantic Scholar). **Core distinction: going online for "general methodological knowledge" = a capability; looking up "this dataset's specific answer / leaderboard" = leakage.**

| Scenario | How networking is used | Why |
|---|---|---|
| **Benchmark (proving blind-selection capability, published datasets)** | Tool selection = **purely data-driven blind signals (PAS / computed signals), no networking**; `literature_agent` does **after-the-fact citation only** (`references_for_report`, run_agent.py:2711), **and does not participate in selection**; **forbidden** to query by "dataset identity + leaderboard / best score" | Published datasets have answers online → selecting on that basis = copying the answer, which invalidates the benchmark. **= current state, clean, keep it** |
| **Deployment / R4 truly-new data** | **Networked verification = key capability**: on the user's **unpublished** data, go online by **data characteristics** (tissue/platform/topology/function theme) for general methodological knowledge, **verifying/corroborating** blind selection and making the report better-grounded | New data has **no answer for this dataset online** → networking cannot cheat → "networked knowledge assisting tool selection/verification" **is unambiguously a capability with zero leakage dispute**, and is the most persuasive |

**Gate: first judge whether the dataset is new vs published** → new = networking is free (no answer to leak); published + benchmark = after-the-fact citation only, never into selection, no leaderboard lookups.

**R4 action**: make "networked verification of blind selection" the product's **core selling-point capability on truly-new data** (the current `literature_agent` already has it, doing citation only → upgrade it to feature-driven selection corroboration). **Never** wire it into the selection loop of published benchmarks.

## 12. Iteration log
### Run 1 — in progress (started 2026-06-22)
**Issue list (logged in real time)**:
- **#R1-1 [infrastructure, not an Agent bug] WSL2 host reboot**: in batch 1, `dlpfc151673 ‖ her2st` running 2-way parallel rebooted the host while at SDD/DataScout, killing both runs. Inferred root cause = **torch (GraphST, dlpfc) + TensorFlow (her2st log tail shows oneDNN/AVX init) contending for the GPU at the same time → driver crash → reboot** (the doc already notes "heavy GPU work triggers reboot").
  - **Mitigation**: ① switch to **same-framework pairing** (torch+torch) or GPU+CPU, **avoid running torch+TF together**; ② after reboot, rerun cleanly from checkpoint (some outputs already cleared).
  - **Action**: re-paired as **Pair-A `dlpfc151673 ‖ starmap`** (both torch SDD); **her2st (TF) deferred** to a non-conflicting slot (later paired with the CPU CCI job). User confirmed "still 2-way parallel, just not those two together".

**Progress**:
- **Switched to a rolling scheduler** `scripts/run1_rolling_driver.py` (user request: as soon as one finishes, launch the next, **always 2-way parallel**, don't wait for a whole pair to finish): always keep 2 core8 runs in flight; checkpoint (`.DONE`) skips completed ones (clean resume after host reboot); conflict avoidance (**never run torch+TF together; don't double-launch the heavy celltype job**).
- Scheduler started (PID 6136), **Phase-1 = 16 datasets** (12 DLPFC + starmap + 2 celltype + her2st), first launch `dlpfc151507 ‖ dlpfc151508`, confirmed exactly 2 run_agent processes running.
- **#R1-2 [operational lesson, not a project bug]** a `pkill -f run_agent.py` whose command line contained that string **killed its own shell** (exit 144); switched to PID / bracket-trick (`run_agent[.]py --[d]ataset`) so it no longer self-kills.
- **Phase-2 = deconv/CCI (seqFISH+/IPMN/MOSTA) run separately after registration** (CCI is CPU, can run parallel to GPU); handled after Phase-1 completes → all 9 benchmarks complete → pause for user review.

- **#R1-3 [important, the cost of 2-way parallel] GraphST intermittent CUDA crash**: when the first pair `dlpfc151507 ‖ dlpfc151508` ran SDD in parallel, **151508's GraphST crashed** (`GRAPHST_RESTART_FAIL: CUDA error: illegal memory access`), while **the parallel 151507's GraphST was fine** (ARI 0.476). → **2 GraphST runs contending for one card → one of them intermittently CUDA-crashes** (not deterministic; here 1 of 2 crashed). The crashed 151508 fell back to stagate, and **the whole SDD slice was contaminated** (stagate 0.197 / graphst 0.179, both LOW; the same-pair 151507 had both at 0.47–0.52, normal) → **151508's SDD result is untrustworthy, needs a 1-way rerun to confirm**.
  - **✅ Positive finding**: when a tool crashes the Agent **handles it honestly** — `[REPLAN] rejected unsafe fix-step: a fallback column must not masquerade as a real tool column`, switching to **real stagate** + **blind PAS selection**, **no surrogate fudging**. The anti-leakage/honesty mechanism is robust under tool failure.
  - **✅ Resolved (user decision 02:46)**: **switch to serial `MAX_PAR=1`, no parallelism** (root cause = 2 GraphST runs contending for the card, CUDA OOM/crash). Stopped the parallel scheduler, **kept 151507 (the only valid one)**, deleted 151508 (contaminated) + 151509/151510 (half-done), **serial rerun** (driver PID 12748, first rerun dlpfc151508). Serial is slower (~6–7h) but has exclusive GPU and no CUDA conflicts. `scripts/run1_rolling_driver.py` updated to `MAX_PAR=1`.

**Recorded results (incremental)**:
| Dataset | SDD (blind selection) | vs 0.55 | SVG | Real tool | Notes |
|---|--|--|--|--|--|
| dlpfc151507 | **0.476** (graphst) | 🟡 −0.07 | TBD | ✅ graphst ran for real | normal; near target |
| dlpfc151508 (serial rerun) | **0.497** (graphst) | 🟡 −0.05 | 0.424>HVG ✅ | ✅ graphst ran for real | **#R1-3 verified**: parallel 0.197 → serial 0.497, confirming that was CUDA contamination not real difficulty; the serial decision was correct |

**#R1-3 verification loop closed**: 151508 parallel (graphst CUDA crash → stagate 0.197) vs serial rerun (graphst ran for real 0.497, confidence low→medium) → **the 0.30 gap is entirely GPU-contention contamination**. Serial eliminates it. The two valid SDD slices are now both ~0.5 (151507 0.476 / 151508 0.497, blind graphst, near target 0.55).

**Deep audit (user request, review every output comprehensively)**: dispatched a QA reviewer to audit the full `main_notebook.ipynb` flow — angles: process soundness / report↔data↔csv consistency / figure correspondence / **VLM prediction figures↔actual report** / evidence placement / tool selection / leakage.

#### Optimization backlog (triaged: keep only must-fix/common; ignore nitpicks/hard-to-fix-easily-broken/already-disclaimed)
> User's call: small issues / nitpicks / fixes that easily break are **ignored outright**; keep only **must-fix or common** ones, **batch-fix after more outputs confirm commonality** (currently n=2, small sample).

**🎯 Must-fix/common themes (pending more outputs to confirm commonality → batch-fix):**

| Theme | Must-fix item | Why kept | Commonality assessment (TBC) |
|---|---|---|---|
| **A. Leakage (hard line, top priority)** | **OPT-0** K taken from GT (benchmark) · **OPT-5** CCI groups by GT `original_domain` | directly bears on the "blind run / no GT peeking" hard line; must be clean for the NM submission | A is almost certainly common (every slice with GT takes K from GT; every CCI uses a domain column). **OPT-5 must be fixed before the Phase2 CCI benchmark** |
| **B. VLM prediction figures ungrounded / no consistency check** | **OPT-2** draws CCI arrows+scores even when real CCI=0 · **OPT-6** draws an uncomputed "per-domain marker table" that contradicts its own caption | exactly the user's biggest worry, "prediction figures↔report don't match"; a **factual contradiction** (not aesthetics) | likely common (VLM tends to fabricate); need to see if other slices reproduce. Complement: run figure↔data consistency checks on **all** prediction panels (currently 5/6 panels unchecked) |
| **C. Interpreter ignores result CSVs** | **OPT-7** pathway interpreter reads truncated stdout, not `pathway_ora_result.v1.csv` → reports the wrong significant set | "evidence exists but doesn't land in the right place"; hurts report credibility | possibly common (any LLM interpretation step may read only stdout); need to see if other slices/functions reproduce |

**🗑️ Ignored (nitpick / hard-to-fix-easily-broken / already-disclaimed / unimportant)**: OPT-1 (predicted domain figure idealizes shapes as blobs vs layered), OPT-3 (predicted-gradient WM marker placement) — both **already carry the "AI illustration, not measured" disclaimer + VLM generation is hard to fix precisely and easily broken**; m1 (gene-name annotation); OPT-4 (the `result_arbitration` GT-ranking footgun — **not a live leak**, downgraded to "optional cheap fix", non-blocking).

**Commonality confirmation progress (lightweight check, 3/16)**: **OPT-0 (K from GT) + OPT-5 (CCI uses GT `original_domain`) on 151507/508/509 → 3/3 reproduced = commonality confirmed** (must batch-fix). Serial 3/3 slices had **0 CUDA crashes** (#R1-3 fix is stable). Blind selection keeps holding (each slice's graphst is PAS-selected, all slightly below oracle stagate). SDD: 507=0.476 / 508=0.497 / 509=0.471 (all ~0.47–0.50, near target 0.55, blind). **OPT-2 commonality confirmed**: both 151508+509 have real CCI=0 interactions, yet the VLM prediction figures **both drew inter-domain CCI arrows + a "strength 0.25–1.00" colorbar** (2/2 fabricated). **New OPT-6-class**: 151509's VLM drew a "Pathway Activity (per Domain)" heatmap, but only **global ORA was computed, not per-domain**. The SVG markers panel is correctly grounded.

#### Deep read-through review (3 slices' main notebooks combined; user asked to "find other major errors") — found a batch of **code/resource-level common bugs**
> **Common root cause (highest leverage, one fix cures many): several LLM interpreters read "truncated stdout (first N lines)" instead of the full result CSV/JSON → producing wrong / missed / sign-flipped conclusions.** Unified fix = interpreters always read the structured result files.

| ID | Severity | Function | Issue (code/file location) | Reproduced |
|---|---|---|---|---|
| **OPT-8** | 🔴MAJOR | pathway | **① direction read backwards**: treats NES<0 **depleted** pathways as "enriched/active" (507: MYC NES−1.8; 508: FATTY_ACID −1.22/GLYCOLYSIS −0.99) — **opposite** to its own VLM panel + prerank CSV. **② alphabetical truncation drops the most significant**: `pathway_adapters.py:202-237` `top20_overlap=head(20)∩head(20)`, but the ORA table is **alphabetically sorted** → drops the most-significant items late in the alphabet (508: OXPHOS adj-P=3.66e-11 dropped), includes non-significant ones (APICAL_JUNCTION adj-P 0.06). Fix: interpreter reads a significance-sorted CSV + judges direction by NES sign | 507+508 (509's pathways happened to be early in the alphabet, not hit) |
| **OPT-9** | 🔴MAJOR | QC | **doublet misreport, self-contradictory**: reads only top-12 stdout → reports "no doublets, max≈0.4", real is 13–15 True, max≈0.85; also contradicts its own cited `doublet_rate=15/4788`, opposite to the VLM figure (which read ~0.9) | 507+509 (common) |
| **OPT-10** | 🔴MAJOR | GRN | **shipped TF list contaminated**: `resources/grn/hs_hgnc_tfs.txt` mixes in ~17 non-TF housekeeping genes (RPL/RPS/PKM/TPI1/ENO1/UBB…) → GRN "regulators" are **100% contaminants** → the entire GRN biology (UBB/TPI1 hubs) is an artifact. `tf_fallback_used=False` confirms it. Fix: clean the TF list | 508+509 (common) |
| **OPT-11** | 🟡evidence | SVG | **headline not written into the narrative**: SVG beats HVG (0.45>0.27) is in run_log/result.json, but the SVG narrative cells (49–51) + validation cell (88) **don't state it** → "evidence not landed" (the user's own worry) | 509 (pending other slices) |

**🗑️ Still ignored (nitpicks)**: SVG column-name `feature_name` wording, QC "ambient" terminology, CCI tool-name vs proxy label, GRN TPI1 off-by-one.
**✅ Review confirmed correct**: SDD/SVG/QC real numbers all match the source files; blind method selection is consistent; the real per-domain marker heatmap (cell 24) is genuinely computed (not VLM-fabricated); SVG biology is correct (the myelin cluster + secretoglobin correctly flagged as surprising).

#### 🏁 Commonality ruling (after 4 slices; user principle: reproduced=must-fix, one-off=don't fix)
**✅ Confirmed common = must-fix list (ordered by fix leverage)**:
1. **Interpreter reads truncated stdout, not result files** (one fix cures many) → **OPT-8①** (pathway NES sign backwards, depleted pathways treated as active) + **OPT-9** (QC doublet: real 9–15 True/max~0.85, yet reports "none/low"). 507/508/509/+510 all have doublets in the real data. **Fix = interpreters always read structured result CSV/JSON + judge direction by NES sign**.
2. **OPT-10 GRN shipped TF list contaminated** → 3/3 slices' regulators are 100% non-TF housekeeping genes. **Fix = clean `resources/grn/hs_hgnc_tfs.txt`** (deterministic, easiest fix).
3. **OPT-0 K from GT** (4/4) + **OPT-5 CCI uses GT `original_domain`** (4/4) → leakage class, must fix before benchmark/Phase2.
4. **OPT-2 VLM still draws CCI arrows when real CCI=0** (2/2 CCI=0 slices) → fix = suppress when no data.
5. **OPT-8② pathway `head(20)` alphabetical truncation** (`pathway_adapters.py:202-237`, data-dependent: 508 drops OXPHOS, 510 not hit) → fix = sort by significance before truncating.
6. **OPT-12 VLM prediction figure visual quality (small font / crowded / overlapping garbled text)** (4/4 common, user-flagged) → the right-side panels, especially the pathway-per-domain heatmap row labels `HALLMARK_...`, are too small; 151510's "Cell-Cell Communication" title has overlapping garbled text. **Fix = strengthen the Cartographer/VLM prompt: large clear fonts, labels non-overlapping and uncrowded, section titles fully rendered, readable overall**.

**🗑️ One-off = don't fix (per user principle)**: **OPT-11** (SVG headline omission, only 509; 510 wrote it), OPT-7 (only 507), per-slice unique small errors (SVG column name / QC terminology / GRN off-by-one etc.).

#### 🔬 6-Agent figure-text correspondence review conclusion (5/6 locked; user asked "do figure captions↔figures correspond")
**Answer: the real computed figures are clean; figure-text mismatch is concentrated in the VLM prediction figures.**
- **✅ Real result figures (`figures/`)**: numbers exact, captions↔figures correct, notebook image↔caption md5 consistent with no mismatch (SDD/SVG/GRN/pathway bar values all correct). **Only two minor flaws in the real figures**: ① `pathway_top_terms.png` title reads "Top-N **enriched**" but includes negative-NES (depleted) bars → **the plotting code calls everything enriched regardless of sign** (OPT-8 escalation: real-figure title level); ② `sdd_metric_bars` annotations overlap the bar values (readability).
- **❌ VLM/Cartographer prediction figures = the worst zone of figure-text mismatch (common, 4–5/5 reproduced)**:
  - **per-domain→marker panel**: zips/repeats the top-SVG genes in order onto domains → **opposite to the real marker heatmap** (myelin genes are actually in only 1 domain but drawn into 5).
  - **per-domain pathway heatmap**: never computed (only global ORA exists).
  - **CCI arrows + numeric strengths**: drawn even when real CCI=0.
  - **wrong tissue morphology** (round brain / spinal-cord band with midline vs square Visium layered) + **fabricated anatomical labels** (Ventricular zone etc.).
  - titles with **garbled/overlapping text / small font** (510 worst, intermittent).

**Must-fix list upgraded (code/resource locations)**:
- **OPT-5 → CCI column-selector guard-gap code bug** (`endswith('_domain')` with no exclusion filter + `_FORBIDDEN_GROUPBY` missing `original_domain`) → GT used as cell_type. **Must fix before the Phase2 CCI benchmark**.
- **OPT-8** → interpreter reads truncated stdout (NES sign flipped + alphabetical truncation drops truly-significant OXPHOS/HEDGEHOG) **+ real-figure title code says "enriched" regardless of sign**.
- **OPT-9** → QC interpreter reads only top-12 → **factually contradicts** the JSON (9–15 True/max0.85) + the histogram (says "none/very low").
- **OPT-10** → `hs_hgnc_tfs.txt` contaminated, regulators almost all non-TF (occasionally JUND). 5/5.
- **OPT-12** → VLM title garbled text (510 confirmed) + small font; **fix = prompt + rendering**.
- New: **CCI provenance misreport (508+670, common)**: labeled "proxy" but actually ran native SpaCCI; and **cell 74 explicitly says it grouped by `graphst_domains` (blind), while actually using GT `original_domain`** → the report states the opposite of what ran (hard text↔data contradiction, compounds OPT-5).
- **6/6 review complete**: 670 confirms all commonality; **OPT-8① NES sign flip not seen on 510/670 → confirmed data-dependent** (only triggers when a depleted pathway is headlined). K=5/7 consistency is perfect across all slices.
- **VLM prediction figures must be grounded in the real computed figures** (heatmap / SVG grid / real tissue geometry), and suppressed when there is no data (CCI=0 / per-domain not computed).
**✅ Highlight**: 669 **blind PAS corrected the scout-LLM's wrong recommendation** (LLM ranked STAGATE #1, PAS chose GraphST → ARI 0.683 far ahead) = the real strength of blind selection.
**🗑️ One-off, don't fix**: VLM figure-reading random errors (508 domain-7 color), `dlpfc15510` typo, Ventricular zone label, per-slice unique small errors.

#### 🛠️ Fix plan (batch-executed after Run-1 fully completes; **change code + rerun, no patching outputs**)
**A. Highest leverage = interpreters always read "structured result files", not truncated stdout (one change fixes OPT-8/9)**
- pathway interpretation: input switched to **adjP-sorted ORA CSV (take true FDR<0.05) + signed prerank NES**; interpretation logic **must distinguish NES sign** (enriched vs depleted), must not call negative NES "active".
- QC interpretation: input switched to the **full `qc_scrublet_doublets` JSON/CSV** (`n_predicted_doublets`/`max_score`/distribution), not just the top-12 rows.
- Location: where each function's interpreter/summarizer constructs the LLM input.

**B. Code/resource one-off deterministic fixes**
- **OPT-10 (easiest)**: clean `resources/grn/hs_hgnc_tfs.txt` — delete ~17 non-TFs (ribosomal RPL/RPS, glycolytic PKM/TPI1/ENO1, UBB, SOD1/PRDX5, YWHAE/Z, UQCRB/PRNP), replace with an authoritative human TF list (Lambert2018/AnimalTFDB).
- **OPT-8②**: `pathway_adapters.py:202-237`'s `top20_overlap` **sorts by adjP before truncating** (or take FDR<0.05 directly); `pathway_top_terms.png` title/plotting code changed to **respect NES sign** (no longer always "enriched").
- **OPT-5 (⚠️ must fix before Phase2)**: add an **exclusion filter** to the CCI column selector (exclude `original_domain` and other GT columns) + add `original_domain` to `_FORBIDDEN_GROUPBY`, prefer the blind `graphst_domains`; and correct cell 74's provenance description (stop misreporting that it used the blind column).

**C. VLM prediction figures — user's call: leave style to image2, fix only the prompt's "content accuracy" (root cause all in `core8_visualization.py`)**
- **OPT-2 CCI fabrication**: the comm panel is gated on whether `cell_communication` was executed (interactions=0 still counts as executed), and when pairs are empty falls back to `'neighbouring domains'` (L166) → image2 draws arrows anyway. **Fix: generate the comm panel only when `interactions>0`** (pass the actually-detected pairs), draw nothing for 0.
- **OPT-6 domain→marker wrong**: the prompt passes only the **global top-5 SVG** (`f['genes'][:5]`) yet asks image2 to "label markers per domain" (L138) → image2 zips/repeats them arbitrarily. **Fix: pass the real per-domain marker mapping** (from `domain_marker_heatmap`), or drop "label markers per domain".
- **Wrong morphology**: `_tissue_clause` passes a generic "brain" (L215) → drawn as mouse brain / round brain. **Fix: pass the real tissue + platform geometry** (e.g. "human DLPFC cortical bands, square Visium capture, not a coronal brain").
- **per-domain pathway panel**: don't draw if not computed (or pass the real global result, don't fabricate per domain).
- **OPT-12**: add to the prompt "large clear fonts, labels non-overlapping, section titles fully rendered".
- **Style untouched** (user likes the image2 style) — change only "feed real content + draw nothing when empty + accuracy instructions".

**D. Leakage strategy → user decided: option 2 = keep GT-K + explicit report disclosure** (providing K is standard SDD-benchmark practice, all methods use the same K; the honest move = report/HANDOFF explicitly states "K is provided by the benchmark, tool/config selection is blind"). Implementation: keep the `n_classes_source="ground_truth"` tag + explicitly annotate K's source in the report. (OPT-5's GT-column exclusion is a must-fix, already in B.)

**Timing**: after Run-1's full 16 slices complete → pause and review → change code per A/B/C + D (option 2 decided) → **Run-2 to validate fixes** (and watch whether starmap/her2st/celltype expose new common issues).

#### 🔩 Code-level verification + exact fixes (read the code myself and nailed each one down, 2026-06-22)
| bug | Exact location (code read) | Exact fix |
|---|---|---|
| **OPT-5** CCI GT leakage | `analyst_agent.py:1106-1118` name-scans obs for the first column containing "celltype" (then falls back to `*_domain`), **completely ignoring** the predicted column `latest_celltype_col` already captured at orchestrator.py:1354-1366 ("never GT") → cell_type data grabs raw `celltype` (GT), DLPFC grabs `original_domain` (GT) | CCI template **switches to the passed-in `latest_celltype_col`**; add an exclusion filter to the name-scan (exclude `original_domain`/raw `celltype`, prefer `*_stamapper_labels`/`graphst_domains`). **Must fix before Phase2** |
| **OPT-14** CCI species | `analyst_agent.py:1203` SpaCCI `species` defaults to `'Human'` (1136/1317 are also 'human') → mouse LR pairs=0; yet `species_guess` is **already in** domain_context (L2691) | thread DataScout's `species_guess` into the CCI species parameter (or default to `'auto'`, cci_adapters L1112 supports auto-detection) |
| **OPT-8②** pathway truncation | `pathway_adapters.py:202-203` `prerank/ora.head(20)` + `237-239` `head(10)` **without sorting by significance first** (ORA table is alphabetical) → drops the most-significant items late in the alphabet (e.g. OXPHOS). Note: the `n_ora_sig` count at L215-216 is correct, only the **named set** is wrong | `sort_values('Adjusted P-value')` before head; `top20_overlap`/`top_ora_pathways` switch to the **FDR<0.05 subset** |
| **OPT-8①/9/13** interpreter reads stdout | LLM interpreters read truncated stdout/flags (pathway's `top20_overlap`, QC top-12 rows, deconv "0 new columns") **not the result files**; the deconv adapter actually didn't error (the CSV really has 20000 rows, the empty check at L222 never triggered) | always feed interpreters the **result CSV/JSON**: pathway's true significant set with **NES sign**; QC's real doublet count/max (scrublet JSON); deconv's real proportions (non-empty CSV, argmax-vs-GT 80%) |
| **OPT-10** GRN TF list | `resources/grn/hs_hgnc_tfs.txt` (1839 lines) **does contain 14 non-TFs** (ENO1/PKM/PRDX5/PRNP/RPL6/RPL35/RPS4X/RPS10/SOD1/TPI1/UBB/UQCRB/YWHAE/YWHAZ) | delete the ribosomal (RPL/RPS/MRP*) + glycolytic/housekeeping batch; replace with the authoritative Lambert2018 human TF list. **Note: the mouse slice (celltype_hypo) didn't hit this → specific to the human list** |
| **OPT-2/6/12** VLM | `core8_visualization.py` (comm panel L158-166 falls back to 'neighbouring domains' when empty, domain-marker L138 passes global top-5, tissue L215 generic "brain") | see §C: ground in real results + draw nothing when empty (interactions=0 / per-domain not computed) + real tissue geometry + prompt large non-overlapping fonts; **leave style to image2** |

#### ⚖️ Critical review: nitpick? impact? is the fix sound? (2026-06-22 self-audit)
| bug | Nitpick? | Impact of fixing on the project | Is the fix sound (risk) | Priority |
|---|---|---|---|---|
| **OPT-5** CCI GT leakage | No (leakage hard line) | **High**: Phase2 CCI benchmark validity + "blind" honesty; if unfixed, IPMN/MOSTA leak the moment there's any interaction | sound, low risk: reuse the predicted column already captured by orchestrator; **only risk = fallback must drop to the blind column (graphst_domains) not GT** | 🔴P0 |
| **OPT-14** CCI species | No (functional) | **High**: mouse CCI fully broken (0 interactions) → directly blocks the MOSTA benchmark + mouse deployment | sound, low risk: `species_guess` is already in domain_context, thread it in / default 'auto' | 🔴P0 |
| **OPT-13** deconv misjudged as failed | No (**actually the most valuable**) | **High**: deconv really has an 80%-good result but the report threw it away as "failed" → **severely underrates the product's capability** (a cardinal sin for demo/NM) | sound: fix together with "interpreter reads result files" | 🔴P0 |
| **OPT-8①** pathway sign flip | No (scientific error) | Mid-high: depleted pathways treated as active = wrong biological conclusion | sound: interpretation respects NES sign | 🟠P1 |
| **OPT-8②** pathway truncation | No (but pathway is not a scored item) | Mid: report drops the most-significant pathway; pathway is coverage not benchmark | sound, low risk: sort before head, line-level change | 🟠P1 |
| **OPT-2** VLM CCI fabrication | Half (disclaimed but figure-text contradiction) | Mid-high: the figure-text mismatch the user cares most about | sound, low risk: don't draw the panel when interactions=0 | 🟠P1 |
| **OPT-6** VLM domain-marker fabrication | Half (disclaimed) | Mid: contradicts the real heatmap | sound: cheap version (don't require per-domain labeling / suppress); grounded full version optional | 🟠P1 |
| **OPT-10** GRN TF contamination | No (but GRN is not benchmark + human-specific) | Mid: GRN output 100% bogus; but GRN coverage is not scored, mouse doesn't hit it | sound, low risk: clean the list; **risk = accidentally deleting real TFs → avoid with the authoritative Lambert2018 list** | 🟡P2 |
| **OPT-9** QC doublet | Half (QC coverage, minor) | Low-mid: QC narrative is factually wrong; QC is not scored | sound: comes **for free** with the interpreter fix | 🟡P2 (free) |
| **OPT-12** VLM font | **Yes (closest to a nitpick, pure visual)** | Low: pure readability; user even likes the style | sound and free: add one line to the prompt | 🟢P3 (incidental) |
| **OPT-0** K from GT | No (but not a code fix) | Mid: honesty of the "blind" claim | sound: **disclose only** (providing K is convention), don't touch code | 🟢P3 (reword) |

**Critical conclusions**:
- **No common bug is a pure nitpick that should be ignored outright**; the closest is OPT-12 (pure visual), but the fix is a free one-line prompt change, do it incidentally.
- **Highest-leverage single fix**: "interpreter reads result files" alone cures **OPT-8①/9/13** (including the most valuable deconv misjudgment).
- **Clear priorities**: P0 = leakage/functional (OPT-5/14) + product capability (OPT-13); P1 = scientific correctness (OPT-8) + figure-text (OPT-2/6); P2/P3 = non-benchmark-function report quality (OPT-9/10) + visual/disclosure (OPT-12/0).
- **pathway/QC/GRN are coverage, not scored** → their fixes improve "report quality" rather than any metric, so they rank after leakage + product capability.
- **All fixes are low-risk, targeted, mostly deterministic**; the only two to be careful with: OPT-5's fallback must not drop to GT, OPT-10 must not accidentally delete real TFs (use the authoritative list).
- **Only the three P0s truly "touch the project's foundation"** (they change the product's outward-facing capability and honesty); the rest is polish.


**Progress (5/16, incl. 151669)**: 151669 (Br5595, GT K=**5**) → **SDD graphst ARI 0.683, beats target 0.55 (+0.13, best slice so far)**; the Agent correctly uses K=5 (VLM also draws 5 domains), proving K-from-GT uses **each slice's correct GT K**. Common reproductions: OPT-0 (5/5), OPT-2 (CCI=0 still draws arrows, 3/3), OPT-5, OPT-9 (real 11 doublets/max0.84), OPT-10 (GRN regs all non-TF, 4/4). **No new major errors**; OPT-12 garbled text didn't appear here (cleaner visuals; garbling is intermittent, small font is common).
**6/16 (incl. 151670)**: 151670 (Br5595, K=5) → SDD graphst **0.586 beats 0.55**; SVG 0.392>HVG; OPT-2/5/9/10 all reproduced (CCI=0 still draws arrows, **4/4**); 0 CUDA; no new major errors. **Both Br5595 slices (669/670) beat target (0.683/0.586), K=5 correct**. SDD 6 slices: 507=0.476/508=0.497/509=0.471/510=0.482/669=**0.683**/670=**0.586** (all near/above 0.55).

**151671 (8/16, Br5595 K=5) full check**: SDD graphst **0.643 beats target** (all three Br5595 slices 669/670/671=0.683/0.586/0.643 beat it); SVG banksy 0.470>HVG 0.384; **all common bugs reproduced, no new bugs** (OPT-2 CCI=0 still draws arrows/per-domain pathway, OPT-5 original_domain, OPT-8① FATTY_ACID NES−1.54 depleted + **OPT-8② triggered: most-significant OXPHOS dropped by alphabetical truncation**, OPT-9 real 5 doublets/max0.73, OPT-10 GRN regs all non-TF); VLM small font but no garbling; 0 CUDA.
**Decision (user) = plan A**: finish all 16 slices → pause → fix everything at once (P0→P3) → Run-2 validation. The remaining DLPFC (672-676) get a full confirmation check, the 3 non-DLPFC (celltype_retina/starmap/her2st) get a full sub-Agent deep read (new paths to find new bugs). **Progress: 8/16, 151672 in flight, 8 queued; no rush, auto-resume (checkpoint survives reboot).**
**151672 (9/16, Br5595 K=5) full check**: SDD graphst **0.647 beats target**; SVG banksy 0.578≫HVG 0.339; all common reproduced, no new bugs (OPT-8② again triggers OXPHOS truncated, QC 10 doublets/max0.72, GRN all non-TF, CCI original_domain+0, VLM CCI arrows + per-domain pathway including depleted P53, clear font no garbling). **All four Br5595 slices 669/670/671/672 beat target (0.683/0.586/0.643/0.647)**. Progress 9/16, 151673 in flight, 7 remaining (674/675/676 + celltype_retina + starmap + her2st); the 3 non-DLPFC reserved for full deep reads. host stable (up1:23), 0 CUDA.

**151673 full deep read (10/16, Br8100 K=7, SDD graphst 0.648/NMI0.740 beats target)**: **all common confirmed, no new functional/scientific bug class** (OPT-0/2/5/6/8①②③/9/10/12/15 all reproduced; OPT-9 real **24 doublets/max0.835**; OPT-8② drops OXPHOS adjP1.43e-12; OPT-5 cell72=original_domain while cell71 claims graphst_domains, self-contradictory; OPT-10 "TF"=YWHAZ/RPL6/PKM). **3 small NEW**: ① the VLM **figure reader** read domain4's marker heatmap high/low backwards (dark red is actually myelin MBP/PLP1, VLM missed it) → **corrects the "figure reader is always more accurate" conclusion** (occasional, data-dependent, not fixable); ② manifest pasted the "Photorealistic" title onto the data dashboard 01_overview (cosmetic, OPT-15 cluster); ③ `sdd_metric_bars.png` target-line annotation overlaps/garbled (cosmetic, OPT-12 cluster). Verdict: no new P0/P1, A2/A3 cosmetic low priority, A1 noted as nuance only. **K=7 consistent across all figures, no drift**. **151674 deep read dispatched (SDD 0.602/K=7 beats target)**. Progress **11/16** (151674 done rc=0), 151675 in flight, 5 remaining (675/676/retina/starmap/her2st). host up29min no new reboot.

**151674 full deep read (Br8100 K=7, SDD 0.602/NMI0.706 beats target; SVG downstream 0.423>HVG0.292)**: all common confirmed, no new class (OPT-9 real 22 doublets/max0.835; OPT-8② drops OXPHOS adjP8.3e-10+KRAS_UP; OPT-8③ title "Top10 enriched (prerank)" plots the 0-significant prerank; OPT-8① GLYCOLYSIS NES−1.42 as enriched; OPT-10 13 "TF" all non-TF, all in the resource file; **this slice's VLM has no garbling**). **Three sister-slice items placed**: **A2 (manifest title) + A3 (metric-bars target-line garbling) hit on both 673+674 = confirmed common cosmetic; A1 (VLM heatmap high/low backwards) not on 674 = one-off**. **New OPT-16 cosmetic cluster (P3 low priority, cheap)**: manifest title mis-pasted + metric-bars garbling + paper-target inconsistent across files (0.530 vs 0.55) → fix the title mapping / move the annotation / single source for target, incidentally after the core fixes are done. **K=7 consistent across figures**. Progress 11/16, 151675 in flight (35/86 cells).

**151675 full deep read (12/16, Br8100 K=7, SDD graphst 0.600/NMI0.686 beats target; SVG downstream 0.449>HVG0.356)**: all common confirmed, no new class (OPT-9 real 19 doublets/max0.835; OPT-8② drops OXPHOS adjP1.32e-12 and treats non-significant ESTROGEN_LATE/APICAL_JUNCTION as significant; OPT-12 MT3 legend gray-blurry; OPT-16 target inconsistent 0.530vs0.550). **A1 confirmed one-off** (151675's real heatmap read correctly, no recurrence, only 673). **Highlight (capability #1)**: graphst **wins blind PAS selection while the scout text ranking placed it 5th** → the blind signal correctly reverses the text prior and beats target, a legitimate blind selection with no leakage. **Commonality summary (DLPFC 11 slices + hypo)**: OPT-0/2/5/6/8①②③/9/10/15 = 100% reproduced; OPT-12 garbling ~5/12 = common; **all 11 DLPFC slices confirmed no new functional/scientific bug class** — new-path risk is concentrated in the 3 non-DLPFC. Progress **12/16** (151675 rc=0), **celltype_retina in flight (13th, KEY non-DLPFC, pending full deep read)**, 151676/starmap/her2st remaining. host up1:10 no new reboot.

### ⭐ celltype_retina full deep-read (revisited at 14/16; first slice to complete all 8 functions, MERFISH mouse retina)
- **🟢 LEAKAGE-CLEAN (key positive)**: cell_type (STAMapper **Acc 0.8712** verified, blind 4-way selection, **spatial GT never enters the prediction path**, scored offline only) + deconv (spatialdwls, expression-only input) — **both blind with no leakage**. → **Blind selection holds for reference-based functions (cell_type/deconv) too**, not just SDD.
- **🆕 Systemic root cause appears a 4th time**: **the cell_type interpreter falsely claims "cannot name the 8 classes"**, yet the labels are right there in `stamapper_predictions.csv`. = The #1 root cause **"interpreter reads truncated stdout/evidence-token instead of the structured result file"** (already covering pathway OPT-8②/QC OPT-9/deconv OPT-13), **hit a 4th time**. **Fixing this one root cause = fixing the interpreter layer of 4 functions at once** (highest-leverage in Phase 3/4, low regression — only changes "where to read").
- **OPT-5 more direct**: retina's CCI template re-scans obs and wires the **GT `celltype` true-label column** into SpaCCI grouping (more direct leakage than DLPFC grabbing original_domain), **but masked by OPT-14's 0-interactions** (never actually took effect). Saved to memory.
- **OPT-14 reproduced**: mouse uses the Human LR library → 0 pairs.
- **Reproduced OPT-2/5/6/8/12/14/15/16; not reproduced OPT-9/10/13** (deconv here **correctly reports success**) → these 3 are **not 100% universal, data-dependent**.
- Real metrics: cell_type 0.8712 (near DV1 median 0.90 / prior 0.8643); SDD banksy 0.340/K6 (MERFISH is weak for SDD, low is normal). Progress **14/16** (151676 rc=0, last DLPFC slice, SDD 0.573/K7), **starmap in flight** (2nd non-DLPFC), her2st remaining. host up1:47, no new restart.

**151676 full deep-read (closing out the last DLPFC slice, Br8100 K=7, SDD graphst 0.573/NMI0.672 beats target; SVG downstream 0.423>HVG0.249)**: **catalog 100% stable, no new categories** (OPT-9 true 35 doublet/max0.830; OPT-8② OXPHOS adjP6.15e-06 lost from text; **OPT-8 nuance**: the headline figure here includes one OXPHOS bar but as a non-significant prerank/mid-rank → not "not drawn", but drawn as an inconspicuous prerank + omitted from text; OPT-12 clean here = confirms it is intermittent). **All 12 DLPFC slices closed out**: OPT-0/2/5/6/8①②③/15 = 100% reproduced, OPT-9/10 frequent, OPT-12 intermittent ~4/12, **no new functional/scientific bug category whatsoever**; SDD/SVG metrics all real, K consistent across all figures. Progress 14/16, starmap in flight (SDD banksy 0.573/K6 vs ADEPT 0.594 tie, graphst 0.561/K7), her2st remaining.

### ⭐ starmap full deep-read (STARmap mouse visual cortex, SDD primary) — **no new bug category + key catalog refinement**
- **Strong SDD**: banksy ARI 0.5734/NMI0.696/K6, **beats paper STAGATE 0.307 (+0.266)**, ≈ADEPT0.594; **blind selection is real**: PAS picks banksy (0.009<0.022) and **K=6 chosen by blind-PAS (not the GT-forced 7)**, blind win = oracle. SVG downstream 0.477>HVG0.419, biology correct (Camk2n1/Cux2 cortical layering).
- **🔑 Conditional refinement (affects the fix, Phase 4 focus)**:
  - **OPT-5 does not recur** → starmap CCI **correctly uses the `banksy_domains` proxy** (not GT). **OPT-5 is conditional**: DLPFC (original_domain)/retina (celltype) are hit, starmap is not → the fix must pin down the trigger condition and ensure a prediction/proxy column is always used.
  - **OPT-10 is human-column-specific** → starmap GRN **correctly uses the mouse `mm_mgi_tfs.txt`**; **only the human `hs_hgnc_tfs.txt` needs cleaning** (Lambert2018), the mouse column is fine.
  - **OPT-14 is starmap's #1 bug, fully triggered** → mouse using Human CellPhoneDB → `possible_lr_pairs=0` → CCI=0 is a **species-mismatch pseudo-zero** (not a biological zero); on human, the Human default happens to be correct. P0.
- **Recurs** OPT-0/2/6/9 (10 doublets, text reads top-12 and says 0)/OPT-8②③ (structurally recurs but **zero impact**: ORA all non-significant)/OPT-15; **absent** OPT-5/10/8①/12.
- **🆕 minor one-off**: scout mislabels H&E-less STARmap as `has_he_image:true`, but **zero downstream impact** (topology correctly falls back to Moran's I). Benign, low priority.

### 🔑 Catalog universality tiers (revealed by starmap+retina — not all OPTs are 100%)
- **100% universal**: OPT-0 (K target = GT), OPT-2/6/15 (VLM fabrication + gate mislabel), **systemic root cause** (interpreter reads truncated stdout, not the result file; spans pathway/QC/deconv/cell_type/CCI).
- **Conditional**: OPT-5 (CCI wired to GT; starmap used the proxy correctly), OPT-8②③ (harmful only when significant terms exist: DLPFC OXPHOS severe / starmap no significant = harmless), OPT-9/13 (data-dependent).
- **Species-dependent**: OPT-10 (only human column polluted), OPT-14 (mouse fatal / human happens to be correct).
Progress 14/16, starmap deep-read done, her2st in flight (last one).

### ⭐ her2st full deep-read (last one, HER2+ breast cancer ST, SVG primary) — **Phase 2 closes out 16/16**
- **No new bug category**. **SVG primary metric correct + no leakage + beats HVG**: downstream ARI **0.1301** (recomputed consistent) vs HVG 0.0916 (+42%); GT used only for final scoring, SPARK-X/downstream Leiden are GT-free (cell60/73 GT-disabled). top SVG biology correct (ERBB2/KRT19/FASN/GRB7). Low SDD (0.179/K4) is an honest result for difficult tumor tissue, real run, no surrogate. loader/ST/TF paths clean.
- **🔑🔑 OPT-5 trigger condition locked down**: her2st also does not recur (uses graphst_domains). Combined with starmap → **OPT-5 trigger = whether the GT column name matches the name-scan pattern** (scanning "celltype"/"*_domain"): DLPFC `original_domain`✓, retina `celltype`✓ match → grabs GT; starmap/her2st GT=`label`✗ → uses the proxy (correct). **Fix = explicitly use latest_celltype_col to cure it at the root**.
- **OPT-0 sharper**: SDD K hardcode vs **SVG-downstream-metric K=GT-derived (core8_figures.py:817, "used only for scoring")** — the latter is scoring-only, legitimate.
- **Recurs** OPT-0/2/6/8② (loses #1 MTORC1 adjP2.9e-5)/8③/**10 (human P4HB/NME1 non-TF)**/16; **does not recur** OPT-5/9/12/14; **OPT-15 downgraded = manifest-only** (notebook honestly declares "consistency check not run", the mislabel is only the manifest flag).
- **🆕 minor one-off**: ① her2st (ST) is hard-mapped to "visium" by `platform_aliases.py:8` (for tool matching, intentional) → propagates to the title; ② CCI=0 = 2000-gene positional head-slice starves CellPhoneDB (honest empty, not a new bug).

## ✅ Phase 2 close-out — 16/16 full deep-read complete
**No new functional/scientific bug category throughout.** Catalog finalized: OPT-0~16 + systemic root cause (interpreter reads stdout, not the result file) + universality tiers + OPT-5 trigger condition. Next is Phase 3: per-bug source (code-verified) → fix → soundness.
**151672 full deep-read (confirms all shared bugs, no new category) refinements**: ① **OPT-8② confirmed to land on the #1 crux**: OXPHOS (adjP **1.12e-18**, 13 orders of magnitude stronger than #2) dropped by `top_ora_pathways`'s **alphabetical top-10 truncation**, never mentioned in cell 65. ② **OPT-8 new angle**: the headline figure `pathway_top_terms.png` draws **prerank (0 significant)** rather than ORA → structurally shows the "non-significant" set and demotes OXPHOS to #11; the "enriched" title sits over 6 negative-NES bars + the top-bar labels are truncated. ③ **New: VLM consistency gate false report** — the manifest marks the fabricated `01_overview` as `consistent:true` (the check that should catch the fabrication lets it pass) → fix this check together when fixing VLM. ④ **OPT-12 garbled text also occurs in 672** ("TMS810"→TMSB10, "SPECES"→SPECIES) → more common than thought. ⑤ Highlight: **the VLM figure-reader (cell 19) reads the doublet range more accurately than the text interpreter (cell 18)** → confirms the OPT-9 root cause is "text interpretation reads stdout", the figure-reader is fine. Real figures (SDD0.647/SVG0.578/K=5) all accurate.

#### 🆕 New angles raised + fix assessment (prompted by the 151672 deep-read; fix-or-not / how / worth-it)
| ID | New finding | Need to fix? | How to fix | Worth it? |
|---|---|---|---|---|
| **OPT-8③** | the headline figure `pathway_top_terms.png` draws **prerank (0 significant)** rather than ORA → headlines the "non-significant" set, the #1 crux OXPHOS demoted to #11 | **Yes** — the report headline effectively showcases the wrong analysis | pathway figure code: **change headline to draw the ORA significant set (sorted by adjP), OXPHOS etc. must appear**; or show both, clearly labeled prerank vs ORA | **Worth it, and cheap** — fold into the OPT-8 pathway one-shot fix |
| **OPT-15** | VLM **consistency gate false report**: `_vlm_consistency_check` marks the fabricated `01_overview` (fake CCI network) as `consistent:true` (the check that should catch fabrication lets it through) | **Half** — the main fix is at the source (OPT-2/6 don't fabricate), the gate is only a backstop | **Main**: OPT-2/6 suppress fabrication (CCI=0 don't draw, per-domain uncomputed don't draw) → the gate has nothing to pass; **secondary**: add a **deterministic guard** to the gate (interactions=0/uncomputed → directly mark that panel inconsistent). **Don't hard-fix the LLM figure-vs-data comparison** (that's hard and a nitpick trap) | **The deterministic-guard backstop is worth it; hard-fixing the LLM check is not** (fixing at the source is better) |
| OPT-8② (reinforced) | the alphabetical truncation **lands precisely on #1**: OXPHOS adjP **1.12e-18** (13 orders stronger than #2) dropped, never mentioned in interpretation | Yes (already filed) | see OPT-8: sort before head + take FDR<0.05 | **High value** — not fixing = the report buries the most important biological finding |
| OPT-12 (updated) | garbled text in **2/8 slices** (510+672: TMS810/SPECES) → more common than thought, not purely one-off | Yes (cheap) | add to prompt "large clear font, no overlap, full render" | Worth it (one prompt line, easy) |

**Assessment summary**: OPT-8③ folds into the pathway fix (cheap, high value); OPT-8② is the **strongest motivation** for the pathway fix (buries the #1 finding); OPT-12 upgraded to common, easy fix; **OPT-15 not hard-fixed alone** — once the source (OPT-2/6) is fixed the gate is essentially redundant, just add an "empty data = mark inconsistent" deterministic guard, **hard-fixing the LLM figure-vs-data consistency check is a nitpick, not worth it**.

### 🔬 Systematic VLM prediction-figure audit across all 9 slices (2026-06-22, 3 sub-agents read all ~63 figures, element-by-element grounded vs fabricated)
**Overall verdict: the VLM figures are "mostly fabricated elements" — crossing the hard line of "most of it can't be wrong", must fix.** Across 9 slices, ~104 scored elements: **≈36 accurate / ≈68 fabricated (≈65% fabricated)**.
- **Accurate only on the "skeleton":** domain count = GT K (8/7/7/7/7/5/5/5/5 all correct) + top-SVG gene **names** (rank1-11 correct per slice). These two are real data, read correctly by the VLM.
- **Fabricated is everything built on the skeleton — all quantitative/spatial/relational structure (confirmed by the textual inference):**
  1. **CCI fake precise values** — every slice's 01_overview draws arrows + strength values (range **0.39–0.85**) + a 0-1 strength legend, while real CCI `interactions=0`. **The most blatant "inventing measurement values out of thin air"**, directly contradicting the slice's own `cci_result.v1.json` and report (the report honestly wrote proxy/0).
  2. **per-domain pathway-activity heatmap (01) + region-specific pathway spatial map (06)** — present in every slice, while pathway ran only a single **global** ORA/prerank (no per-domain, no spatial). The pathway names are real, the per-domain/spatial structure is made up; **the 06 "region-specific pathways" is the most convincingly fake category**.
  3. **per-domain marker→domain mapping (03)** — maps the global top-5 SVGs 1:1 by rank onto each domain. **Key counter-evidence**: DLPFC actually **computed a real per-domain marker heatmap** (`figures/domain_marker_heatmap_graphst_domains.png`), yet the prediction figure **ignores it, reuses the global SVGs**, and contradicts the real heatmap (e.g. 151509 real domain1=TMSB10/NEFL, predicted D1=SCGB2A2). → **the fix can directly feed the per-domain top markers from the real heatmap**.
  4. **wrong morphology** — round/rodent whole-brain coronal blobs, rather than human DLPFC cortical bands (509/510/669/670/671/672 especially obvious).
  5. **fabricated biology labels**: celltype_hypo invents Tanycytes/OPCs/Pericytes (not in STAMapper output) + "Cell type 1…16" (really 11/12) + anatomical region names PVN/DMH/…; **151510 invents cortical layer names for each domain** (Superficial/Mid/Deep/White matter, with no annotation support).
- **OPT-15 recurs in all 9 slices**: `manifest.json` marks the most-fabricated `01_overview` as `consistent:true`, panels 02-06 `null` (not checked).
- **OPT-12 garbled text ~4/9 slices**: 672 (TMS810/SPECES), 671 (Venter VI←Layer VI), celltype_hypo (Sin←Sln / VHM←VMH), 510 (title "dlpfc15510" misplaced + CCI title "DDJJ-CELL-CELL" garbled). → confirmed common.
- **Worst 3 slices = 509/510/669 (mostly-fabricated); 507/508/670/672 = mixed;** no slice is "mostly accurate".

### 🎯 Prompt-engineering fix — "lock down content, free up style" (responding to the user: precise drawing without dictating style)
**Root cause**: Cartographer receives only a **list of names** (gene names/pathway names/tool names/K), lacking **quantitative/spatial ground truth**, so it invents plausible-looking quantitative relationships. The fix = **prompt feeds only the truth, explicitly forbids fabrication, separates content from style**. Site: `agent_runtime/core8_visualization.py` (prompt construction).

**★ Core mechanism (user-decided 2026-06-22): the prompt is dynamically authored by a "prompt-author Agent", not a static template.**
Currently a fixed template crams in a list of names — which is exactly the source of fabrication (names without truth → image2 makes things up). Change to: **an Agent reads the "reasoning text" (each function's real findings + the interpretation/reasoning text in `analysis_report`) and writes a more accurate, more precise image2 prompt accordingly**. It **translates reasoning conclusions into precise, explicit, grounded drawing instructions** — e.g. turning **inferred facts** like "CCI measured 0 interactions", "pathway ran only global, no per-domain", "real per-domain markers = domain1: TMSB10/NEFL…" into explicit "draw this / don't draw that", rather than dumping a string of bare names and letting image2 guess the quantitative relationships.
- **Inputs**: ① **reasoning text** (per-function findings + interpretation report); ② **deterministic DATA CONTRACT** (hard facts extracted from the result files, as a **guardrail** to keep the prompt-author Agent from hallucinating again).
- **Output**: a **content-locked, style-free** image2 prompt — stating only true facts, explicitly marking zero/uncomputed, verbatim labels, explicitly granting style freedom.
- **Guardrail**: the prompt-author Agent **must not violate the DATA CONTRACT** (the deterministic part); its output prompt is then re-checked by the #6 deterministic guard below (CCI=0 but communication written? → reject and rewrite).
- **Why an Agent rather than a pure template**: precision comes from **reasoning** — the Agent can judge "what this function actually computed this time, which parts are empty, whether real per-domain data exists" and word it accordingly; a template cannot do this data-situation-adaptive precise expression.

**The following 1-6 = the content spec (and its guardrails) this prompt-author Agent must implement when writing:**
1. **DATA CONTRACT built from result files (not narrative text)**: per function, write only **computed facts** — SDD: K + (optional) real domain map as geometric reference; SVG: exact gene names; pathway: **global** significant terms (sorted by adjP, labeled "whole-tissue global"); CCI: `interactions==0` → write "**NO cell-cell communication detected**"; per-domain markers: **if a real heatmap exists, feed its per-domain top markers**, otherwise don't draw. (This is the Agent's **fact base + guardrail** for writing the prompt.)
2. **Accuracy hard constraints (explicit in the prompt)**:
   - "Render only the facts in the DATA section; **do not fabricate** any value/strength/percentage/per-domain/per-region not given in the DATA section."
   - "**No value → don't draw** that quantity's color scale/arrow/strength gauge."
   - "Anything marked `[NOT COMPUTED]`/`[ZERO]`: draw as 'not detected'/leave blank, **never** fill in a plausible value."
   - "Gene/label strings **verbatim** (spelled correctly), no abbreviation, no invention." (cures OPT-12 garbling)
3. **Suppress fabrication-prone panels at the source**: CCI=0 → no communication panel/arrows (or just one line "none detected"); pathway global → **no per-domain heatmap, no region-specific spatial map**, draw only 1 global bar; per-domain markers only when real DE exists.
4. **Morphology = content (not style)**: use **text to describe the real tissue geometry** ("irregular elongated cortical tissue, parallel layered bands, **not** a round whole-brain coronal section") + (optional, stronger) use the real domain map `spatial_overview_*.png` as the image2 reference base; **constrain only shape, don't touch the art style**.
5. **Style freedom (explicitly granted)**: "color/texture/artistic rendering/composition/aesthetics **fully free**; constraints are **only** on content facts (labels/values/counts/which panels exist), not on style." → exactly the user's "let image2 handle the style".
6. **Fix the consistency gate (OPT-15, deterministic guard)**: after generation, verify against the **deterministic part** of the DATA CONTRACT (CCI=0 yet communication appears? pathway global yet per-domain appears?) → on a hit, mark inconsistent/regenerate; **no LLM figure-vs-data soft comparison** (a nitpick).
**Priority**: **★ the core mechanism (prompt-author Agent) = P0 main beam** — it reads the reasoning text and writes a precise prompt, with #1-#6 as the spec it must implement; among them #1/#3 (feed truth at the source + suppress empty panels) are the kernel that cures "textual inference", #2 (hard constraints) + #4 geometry + #5 style separation = prompt-template requirements, #6 guard does the output review. Change all in one batch. **Expected**: the skeleton stays accurate, the fabricated CCI/per-domain/region/morphology all disappear, **the art style is unchanged**, and because the Agent words it adaptively to the data situation → more precise than a template.

**7/16 + #R1-1 restart recurs + celltype_hypo (first cell_type slice)**:
- **#R1-1 recurs**: the host **restarts again** right after celltype_hypo finishes (rc=0) and just as 151671 LAUNCHES (a serial single-GPU job also triggers random WSL2 restarts, not caused by 2-way parallelism) → driver killed. **checkpoint saves the day**: after restarting the driver, SKIP 7 slices and resume from 151671 (deleted the half-done 151671). **Conclusion: restarts can't be eliminated by going serial, but checkpointing makes resuming lossless.**
- **celltype_hypo (7/16, first slice with all 8 functions)**: cell_type/deconv no longer BLOCKED. **cell_type STAMapper Acc 0.881, beats target 0.863** ✅; deconv runs for real for the first time (cell2location/tangram); SVG downstream 0.625>HVG; SDD picks novae, ARI 0.09 (MERFISH not an SDD benchmark, occasional low); **confidence=low** (QC scrublet failure fallback + pathway 0 significant drag it down, honest min-across); 0 CUDA.

**celltype_hypo deep-read conclusions (first cell_type slice, exposes new bugs on the cell_type/deconv path):**
| ID | Severity | Issue (code location) |
|---|---|---|
| **OPT-13** | 🔴**MAJOR new** | **deconv interpreter misreports success as failure**: the report claims the deconv CSV is "empty/pipeline failed" and even suggests installing quadprog, but the real `deconvolution_result.v1.csv` has **20000×12, rows sum to 1, argmax==GT at 80.25%** (a genuinely good DWLS result)! The interpreter reads truncated stdout, hallucinates "failure", and self-rates confidence=high (self-contradictory). **Same root cause as OPT-8/9 (reads stdout, not the CSV) → fix together**. Threw away a good result as garbage. |
| **OPT-5↑** | 🔴**code-located** | **CCI GT-celltype leakage confirmed**: CCI's cell_type = GT celltype (500/500; where GT≠prediction at 45 spots, CCI follows GT 100%). Root cause `analyst_agent.py:1106-1118` **ignores the "prediction column" parameter passed by the orchestrator** (orchestrator.py:1353-1366 even comments "never GT"), instead name-scanning obs for the first column containing "celltype" → grabs the raw GT. **The template quietly broke the orchestrator's anti-leakage gate**. Must fix before Phase2. |
| **OPT-14** | 🔴**new** | **core8 CCI species hardcoded**: for mouse data it passes `species=Human/CellPhoneDB` → LR pairs=0 → interactions=0 (so this slice's leakage "happens to" produce no score). **= the MOSTA species bug reproduced on the core8 path → core8 CCI does not auto-detect species**. Fix = pass the DataScout-detected species to the CCI adapter. |
| **OPT-2↑** | 🟠 | VLM also **fabricates a cell-type roster** (06_celltype draws Tanycytes/OPCs/Pericytes that STAMapper never output; 07_composition draws "16 types" when it's really 12/11) + pathway-activity tiles (pathway 0 significant) + invents anatomical nucleus names (PVN/DMH…). |

**Reproduced**: pathway figure title "enriched" but 0 significant (figure-text mismatch), VLM small/garbled text, generic brain morphology. **Not reproduced**: **OPT-10 GRN TF pollution does not occur in mouse** (top regs Klf4/Sox6/Esr1/Isl1 are all real TFs) → OPT-10 is suspected to be **human-TF-table-specific**.
**✅ Real results are strong (independently verified)**: **cell_type STAMapper Acc 0.881 beats 0.863** (macro_f1 0.638, the gap = rare classes not collapsed, honestly reported); **deconv real 80% argmax-vs-GT, valid simplex** (the interpreter just slanders it as a failure); SVG 0.625>HVG; SDD novae 0.09 honestly reported low; confidence=low mechanism honest (min).
**Core upgrade**: the "interpreter reads result files" fix now **cures pathway (OPT-8) + QC (OPT-9) + deconv (OPT-13) — three places** — higher leverage now.

**Review method for later outputs (token-saving)**: no longer do the 89-cell full review per slice; switch to a **lightweight targeted check** — only check whether the known items OPT-0/2/5/6/7 **reproduce** (confirm shared bugs) + whether any **new critical** appears. Full review kept as spot-check.

> **Overall verdict (151507+151508): the data-grounded analysis is scientific, self-consistent, honest; method selection is truly blind; main issues = K from GT (OPT-0) + VLM prediction figure fabricating uncomputed content (OPT-2/6) + interpreter not reading the CSV (OPT-7).**

| ID | Severity | Angle | Issue | Optimization direction |
|---|---|---|---|---|
| **OPT-1** | 🔴MAJOR | VLM prediction figure | Cartographer draws domains as blobs/radial, **contradicting the real layered cortical bands** (scout self-judges layered high-conf; the real figure is L1–6+WM diagonal bands) | feed the real domain-map geometry/topology labels to Cartographer, the prediction figure must follow the real structure |
| **OPT-2** | 🔴MAJOR | VLM prediction figure↔data | overview draws inter-domain CCI arrows+scores (0.41–0.74) claiming "from the CCI analysis", but **real CCI=0 interactions** (SPACCI 0 LR) → fabricated out of thin air | when `interactions=0`, **suppress CCI arrows** or mark "no measured interactions" |
| **OPT-3** | 🟡minor | VLM prediction figure | the predicted MBP/PLP1 (WM markers) are drawn at the lower L5/L6, really at the upper-right WM corner | illustrative, low priority; fix with OPT-1 |
| **OPT-4** | 🟡minor | leakage hazard (not active) | `result.json→result_arbitration` has a second GT ranking (`strategy:ground_truth_metrics`, uses ARI to pick stagate), inconsistent with the blind-selected graphst. **Currently not exposed to the user (the report correctly shows graphst) → no active leakage**, but a hazard: if a consumer reads it as "the agent's choice" it becomes leakage | rename to `oracle_offline_scoring` + assert it is never read back into agent selection |
| **OPT-5** | 🟡minor→**Phase2 important** | cross-function/leakage hazard | cell 74 claims CCI groups by `graphst_domains`, but the run_log actually uses `col=original_domain→cell_type` (**used the GT domain column as the cell-type source**). Benign here (CCI=0, not scored), but **becomes leakage for the IPMN/MOSTA CCI benchmark** | wire CCI to the **blind `graphst_domains`** (not GT original_domain) + fix the cell 74 narrative |

**✅ Verified good (151508)**: CUDA fully recovered (real GraphST training, no PCA+KMeans surrogate); blind selection correct with Evidence&Validation notes at each step; honest (`sdd_metric_bars` openly shows graphst 0.497 below oracle stagate 0.537 and target 0.55, no GT tuning); numbers consistent across the chain (notebook↔report↔csv↔run_log); gating honest (cell_type/deconv BLOCKED for lack of reference); real figures biologically self-consistent (MBP/PLP1 in WM); interpretation cautious (labeled bounded-smoke); prediction figures all carry the "AI-generated illustration, not measured" disclaimer.

#### 151507 review addendum (includes one 🔴CRITICAL I missed earlier)
| ID | Severity | Angle | Issue | Optimization direction |
|---|---|---|---|---|
| **OPT-0** | 🔴**CRITICAL** | **leakage (K)** | **domain count K=7 taken from GT** (`orchestrator.py:839-852`: `ground_truth_n_classes` is the **primary** source, `n_classes_source="ground_truth"`; blind silhouette is only the fallback, 151507 `suggested_n_classes=None` → used the GT K). **Method selection is truly blind (PAS), but the cluster count K comes from GT** — the notebook's "never the ground truth/fully blind" wording is **overstated**. K materially affects clustering and ARI. (Note: providing K is standard practice for SDD benchmarks, and the code is designed to fall back to a blind K when deployed without GT; but the benchmark run used the GT-K, which must be honestly disclosed) | (a) use a **blind K** for the benchmark too (route the benchmark through the same blind path as deployment, yielding "true deployment numbers") **or** (b) explicitly disclose "K comes from the GT class count, only method selection is blind" |
| **OPT-6** | 🔴MAJOR | VLM prediction figure↔data | `03_domain_identity.png` draws a **per-domain→marker mapping table** (domain1=MBP/PLP1/MT3…), but **per-domain DE was never done** (only the global SPARK-X ranking); and the figure **contradicts its own caption** (cell 39/42 explicitly says "No domain-to-marker mapping is asserted here") | feed real per-domain DE/heatmap to the prediction figure, or remove the specific marker labels to make figure and text consistent |
| **OPT-7** | 🔴MAJOR | evidence not written into the right place | pathway interpretation (cell 65) says "the 5 significant pathways are not listed", and the 8 "candidate significant" terms it gives are **mostly not truly significant**; the real 5 with FDR<0.05 (Androgen Response/EMT/Estrogen Early/Late/MYC Targets V1) **are in `pathway_ora_result.v1.csv` but were not read** — the interpreting LLM only saw truncated stdout, not the CSV | the pathway interpretation must **read `pathway_ora_result.v1.csv`** and report the accurate 5 significant terms + adj-p + overlap genes |
| (confirmed) | — | — | 151507 also confirms **OPT-2 (VLM fabricates CCI arrows, real CCI=0)** + **OPT-5 (CCI uses GT `original_domain` as the cell-type source)** + the prediction-figure manifest has **5/6 panels `consistent:null`, no consistency check done** (overview even mislabeled true) | as above; and run a figure↔data consistency check on **all** prediction panels |

**✅ 151507 also verified good**: real numbers consistent across the chain (graphst 0.476/0.669, stagate 0.523/0.675, QC 4221×33538, SVG/pathway/GRN all match the CSV); **method blind selection is real** (PAS picks graphst, openly showing oracle ceiling stagate 0.523); real result figures correct (GT-vs-pred shows DLPFC diagonal layered bands); the `02_domains.png` prediction figure **does correspond** to the real 7-domain layered structure; gating honest.

> **Correction to the user**: my earlier statement that "K is blind-estimated, not from GT" was **wrong** (OPT-0). Accurate statement: **method/tool selection is truly blind (proven, graphst chosen by PAS, actively forgoing the higher-scoring stagate), but in benchmark mode the cluster count K=7 comes from GT.** This is the value of the deep review — it caught a real leakage path I had missed.

**Deep analysis (151507 vs 151508, requested by the user)**:
- **Conclusion: 151508's "poor" result differs only in the SDD function; the root cause is GraphST CUDA-crash contamination, not the data/algorithm itself.** All 6 executed functions are `[OK]`, same as 151507; only SDD was contaminated.
- **151507 (clean baseline, confidence=medium)**: SDD graphst **0.476**/stagate 0.523 (blind PAS picks graphst, near target 0.55); SVG banksy>HVG ✅; pathway gseapy (ora_sig=5); CCI=**proxy** (`original_domain→cell_type`, n=500 subsample, coverage not a benchmark); GRN grnboost2 (4186 edges/14 TFs); cell_type/deconv BLOCKED (no reference).
- **151508 (confidence=low, the Agent knows it's poor)**: SDD **GraphST CUDA crash** → falls back to stagate → ARI 0.197 (graphst 0.179/stagate 0.197, both LOW); **but SVG 0.424>HVG ✅, pathway/CCI/GRN all normal, on par with 151507, unaffected**.
- **Hard evidence (why 0.197 is contamination, not real)**: adjacent slices of the same individual Br5292, **151507's stagate=0.523 vs 151508's stagate=0.197** — same tool, same tissue, a 0.33 gap, the only difference being 151508's CUDA crash → 0.197 is crash contamination, not the slice's true difficulty.
- **✅ Two positive capabilities verified**: ① **honesty** — on a crash it doesn't fake it (`rejected unsafe fix-step`), switches to real stagate + blind PAS; ② **calibration** — self-reports `overall_confidence=low`, the Agent knows this slice is poor.
- **Handling**: 151508 needs only a **1-parallel SDD rerun** to recover (the other 5 functions need no rerun). This further points to the #R1-3 recommendation: **SDD/GraphST gets exclusive GPU (1-parallel)**.
- Exposed issue list: _(fill in after execution)_
- Fixes: _(fill in)_
### Run 2 — TBD (to be planned after Run 1 triage)

---

## ⑦ Round-1 Fix Execution Results (2026-06-23, fix/run1-round1 branch, fully TDD)
> User-approved scope P0+P1; authorized me to proceed autonomously and **stop at Run-2-ready** (do not start Run-2, leave for discussion). Each fix strictly TDD (RED→GREEN→wire→regression), committed one by one. Full execution log: `.planning/2026-06-22-run1-autonomous/progress.md`.

**12 fixes committed**:
1. #1a system root-cause double-truncation (interpreter result_artifacts as an independent non-truncated field + both orchestrator copies) | 2. #1b/OPT-9 QC token adds n_predicted_doublets/max | 3. OPT-8②③ pathway ORA sorting + headline plots the ORA significant set + caption sync | 4. OPT-17 PAS degeneracy floor (selector skips n_domains≤1) | 5. OPT-2/6/15 VLM suppress-empty (`_eligible` truly keyed on condition) | 6. OPT-6 per-domain→global/collective wording | 7. OPT-5 CCI grouping by predicted column, guard recognizes only GT tokens | 8. OPT-19 round-1 CCI expression-based gene selection + DERIVE cap registration | 9. OPT-14 CCI species↔database coupling (mouse→CellChat, avoiding the CellPhoneDB hard-stop) | 10. OPT-18① deconv Gini marker signature | 11. 2K default (2048×1152) | 12. **OPT-19 round-2 LR-library-aware** (protects LR genes from being trimmed away—pure expression systematically drops low-expression LR genes; both IPMN/MOSTA trigger trimming).

**Regression gate (rigorous, baseline diff)**: ① First full pass 1679 passed / 41 failed → re-ran these 41 on the pre-fix baseline 78755a3: **40 pre-existing** (audit/manifest/scope/scGCO and other data & environment dependencies), **only 1 true regression** (CCI gene selection). ② After fixing OPT-19 round-2, **final full gate = 1684 passed / 40 failed**: that 1 true regression is gone, **0 new**, and the current failure set ⊆ the proven 40 pre-existing (none outside). **Confirms net-zero regression across the 12 fixes**. The 40 pre-existing breakdown: 30 audit/manifest/scope report-type + 3 scGCO (numpy env) + 2 deconv-supplement (file_count data drift) + 5 singletons (SDD token/platforms/inject/prompt_injection/tools_schema)—all logically unrelated to the 10 source files changed this round.

**#1-3 scientific verdicts (keep status quo = optimal)**: #1 OPT-18 does only ① marker, **DEFER ②③** (③ hard-crashes against max_spots=120, needs Run-2 iteration); #2 OPT-14 **CellChat** (keep SpaCCI as the main path, human/mouse each to its own target); #3 Gini **computed in Python** (TDD-able, zero API drift, same statistic + honest provenance annotation).

**Not done (user scope decision, P2/P3)**: OPT-18②③, prompt-author Agent (replaced by a deterministic DATA CONTRACT), OPT-10 (TF junk), OPT-20 (mouse pathway GMT), OPT-16, QC pct_counts_mt.

**Key honesty point**: CCI (OPT-5/14/19) + deconv (OPT-18) are only helper-layer TDD; **end-to-end metric recovery depends on Run-2 validation** (R subprocess + offline scoring). Run-2 = 4 representative datasets (dlpfc151673/seqfish+/ipmn/mosta), the driver is ready (`scripts/run2_validation_driver.py`), **to start after user discussion**.

---

## ⑧ Run-2 Validation Results + Round-2 Common-Error Catalog (2026-06-23 fully autonomous, all 8 unique benchmarks)
> Run-2 ran all 8 unique benchmarks (12 DLPFC→dlpfc151673 + seqfish+/ipmn/mosta + starmap/her2st/retina/hypo) on round-1-fixed code. Per-slice deep read (pipeline + figures + VLM figure-text correspondence + offline scoring vs Run-1/RED). Details in `.planning/.../progress.md`.

### ⑧.1 All engine-layer fixes validated effective ✅ (round-1 outcome)
| Fix | Validation | Evidence |
|---|---|---|
| **OPT-14** mouse CCI | ✅✅ decisive | mosta 0→50 (9 mouse pathways Igf2→Igf2r), starmap 0→29, hypo 0→50, all species=Mouse/database=CellChat (Run-1 all 0 = CellPhoneDB crash) |
| **OPT-19r2 + OPT-5** human CCI | ✅ | ipmn 0→50 interactions/17 pathways, proper-F1 0→**0.214** (Notch/TGF-beta/Wnt hits) |
| **OPT-18①** deconv | ✅ partial | seqfish+ JSD 0.156→**0.148** (Gini marker 263 genes took effect; the DEFERred ②③ are needed to close to 0.064) |
| **OPT-8②③** pathway | ✅ | dlpfc OXPHOS adjP=1.43e-12 named + matplotlib "Top 11 ORA" figure correct |
| **OPT-9/#1b** QC | ✅ | dlpfc doublet 24/max0.835 enters the report |
| **SDD/SVG no regression** | ✅ | dlpfc SDD 0.633 (GraphST random)/SVG 0.4886; starmap SDD 0.5734/SVG 0.4772; her2st SDD 0.1793/SVG 0.1301 — all consistent with Run-1 or within randomness |
| **cell_type** true score | ✅ | retina 0.8686, hypo 0.8551 (STAMapper full --benchmark; hypo vs Run-1 0.881 = GNN randomness) |

### ⑧.2 Round-2 Common-Error Catalog (downstream bugs exposed by Run-2, do not contaminate engine output)
| ID | Symptom | Evidence (dataset) | Source (file:line) | Fix | Soundness/risk | Priority |
|---|---|---|---|---|---|---|
| **R2-D** | CCI pathway-F1 scorer **does not read the predicted pathway column**, using only 6 hardcoded ligand/receptor→keyword rules → misreports a genuine recovery as F1=0 | ipmn (proper 0.214 but proxy 0), mosta | `cci_metrics.py:122 _keywords_for_interaction`+`_LR_PATHWAY_RULES:20`; `score_pathway_f1` looks for a nonexistent coexpression_score column | part1: tokenize the predicted `pathway` column and merge into keywords (recovers ipmn); part2: CellChat↔KEGG canonical aliases (mouse, needs a sourced reference or else defer, no gaming) | scorer = offline tool, not product; fix = correctly read the true output, not gaming | **P0 (otherwise CCI recovery is invisible)** |
| **R2-A** | CCI interpreter reports "insufficient output" (cannot reach the result file) even though the engine produced 50 interactions → cascades into the VLM CCI panel being suppressed | dlpfc/ipmn/seqfish/retina/hypo (nearly all CCI slices) | **correction**: #1a did call result_artifacts for CCI, but `orchestrator.py:_result_artifacts_excerpt:178/221` reads only the **first max_files=3** csv/json in findings, and CCI's input/intermediate files (expression CSV/coords/proportions) rank **before** cci_result.v1.json → the result file is squeezed out (dlpfc evidence: the interpreter saw a 10000-gene expression matrix but no cci_result) | `_result_artifacts_excerpt` **prioritizes result files** (name contains result/*_result.v1.*) before taking max_files | generic, low risk (benefits every step whose result is squeezed out by inputs) | **P1** |
| **R2-C** | VLM pathway panel **fabricates precise FDR values** (dlpfc 6.21/4.38/3.27, all mismatching the prerank/ORA truth) | dlpfc (evidenced), ipmn/her2st (same code path) | `core8_visualization.py:81` (takes only Term names, not values) + `:185` (prompt asks for a bar legend) → image2 fills them in out of nowhere; `:237` STRICT HONESTY forbids only fabricated names, not fabricated values | DATA CONTRACT: VLM forbidden from rendering precise values/numeric axes (qualitative only); precise numbers left to deterministic matplotlib (already correct) | fix at source (do not feed unsourced numbers); add NO-numeric to the prompt | **P1** |
| **R2-E** | VLM composition/celltype panel fabricates anatomy + cell types; **severity is dataset-dependent** | seqfish+ severe (71 cortical spots drawn as a whole mouse brain + 16 types vs true 6), retina mild (12 types match the data + true retinal layering) | `core8_visualization.py` composition/celltype findings + prompt | DATA CONTRACT: constrain to the actual predicted types + do not extrapolate tissue extent | fix at source; the seqfish-style cross-tissue extrapolation is the main harm | **P1** |
| **R2-B** | VLM pathway plots prerank (only 1 significant) instead of the ORA significant set (OXPHOS) | dlpfc/ipmn/her2st | `core8_visualization.py:77` `src = pr or ora` (biased to prerank) + `head(4)` with no significance filter | change to `ora or pr` + take significant by adjP sort (reuse OPT-8②) | low risk; matplotlib figure already correct | **P2** |
| **OPT-20** | mouse data runs the human `h.all.v7.0.symbols.gmt`, with no species caveat, and applies tumor pathways (brain tissue claiming KRAS tumor) | mosta/starmap/hypo (all mouse pathway) | the pathway adapter GMT selection has no species branch | provision a mouse Hallmark GMT or an ortholog mapping + keep a species caveat in the report | moderate (changes the pathway main path) | **P2** |
| **R2-F** | retina CCI groupby=None → 0 interactions (retina-specific; hypo/ipmn/mosta normal) | retina (only) | to investigate (retina cell_type column wiring/500 genes) | investigate why the retina predicted cell_type column is not passed to CCI; low risk (retina CCI is not a benchmark) | low | **P3** |
| **OPT-10** | GRN junk TF | visible on human (dlpfc); mouse mm_mgi clean (starmap Cux2/Egr1 genuine) | `hs_hgnc_tfs.txt` contains junk | surgically delete the human junk rows | low; not visible on mouse | **P3** |

### ⑧.3 Round-2 Fix Order (TDD, no pause)
1. **R2-D** (P0) CCI scorer reads the pathway column → CCI recovery becomes visible (ipmn 0.214, mosta pending part2)
2. **R2-A** (P1) CCI interpreter incorporates result_artifacts → clears "insufficient" + restores the VLM CCI panel
3. **R2-C + R2-E** (P1) VLM DATA-CONTRACT forbids fabricating values/anatomy/cell types (together, same core8_visualization)
4. **R2-B** (P2) VLM pathway uses the ORA significant set
5. **OPT-20** (P2) mouse pathway GMT/ortholog + caveat
6. **R2-F/OPT-10** (P3) investigate retina CCI groupby + delete GRN human junk
> Each fix RED→GREEN→wire→regression→commit→re-check. After fixing → Run-3 (all 8 or a representative set) validation.

---

## ⑨ Round-2 Fixes + Run-3 Validation = Complete (2026-06-23 fully autonomous)
> The 2nd analyze→fix→validate cycle. round-2 common-bug fixes (TDD) + Run-3 (dlpfc/seqfish/mosta) end-to-end validation. Details in progress.md.

### ⑨.1 Round-2 Fixes (fully TDD, committed) + Run-3 Validation Results
| Fix | Content | Run-3 validation |
|---|---|---|
| **R2-A** | `_result_artifacts_excerpt` prioritizes result files | ✅ dlpfc+mosta CCI interpreter insufficient=0, reads cci_result.v1.json (50 interactions) |
| **R2-B** | VLM pathway findings use ORA sorted by adjP | ✅ dlpfc 06_pathway shows OXPHOS/ADIPOGENESIS/GLYCOLYSIS (not prerank) |
| **R2-C** | `_NO_FABRICATION_CLAUSE` forbids fabricating precise values/numeric axes | ✅ dlpfc pathway panel purely qualitative, no fake FDR numbers (vs Run-2 fake 6.21/4.38/3.27) |
| **R2-E** | the same clause forbids fabricating anatomy/cell types beyond the data | ✅ mechanism-level (same clause + unit test; seqfish composition not regenerated this time due to API downgrade) |
| **OPT-20-A** | pathway token surface gene_symbol_transform | ✅ mosta report caveat ×2 (uppercase cross-species); Run-2=0 |

### ⑨.2 Known Remaining Items (status)
| Item | Status | Rationale |
|---|---|---|
| **R2-G** figure enrichment "skipped" TypeError | **cosmetic, deferred** | enrichment actually completes (notebook 21 figs/8 VLM/4 figs = same as Run-1); only a trailing bookkeeping TypeError drops the _fig return value; 3 isolated reproduction attempts failed; run_agent already adds traceback-logging, cheap to fix next run; impact ≈0 |
| **R2-D** CCI pathway-F1 scorer vocabulary | **deferred (user decision)** | changing the benchmark scorer = gaming-risk that hits the "no score-gaming" red line; CCI engine recovery is already provable (cci_result.v1.json) |
| **OPT-20-B** true mouse Hallmark GMT | **flag (download)** | needs the MSigDB mh.all GMT download; per protocol give the user the URL, do not download silently |
| **R2-F** retina CCI groupby=None→0 | **P3** | retina-specific (hypo/ipmn/mosta normal); retina CCI is not a benchmark, not scored |
| **OPT-10** GRN junk TF | **P3** | visible on the human column, mouse mm_mgi clean; deleting junk needs a TF reference, to avoid arbitrary deletion |

### ⑨.3 Net Conclusion of the Two Cycles
- **Engine layer (round-1: OPT-5/8/9/14/17/18①/19r2) all validated effective**: OPT-14 mouse CCI 0→50 (3 datasets), ipmn proper-F1 0→0.214, deconv 0.156→0.148, SDD/SVG/cell_type no regression, pathway OXPHOS/QC doublet.
- **Report/VLM layer (round-2: R2-A/B/C/E + OPT-20-A) all validated effective**: CCI interpreter reads results, VLM pathway ORA + no fabricated numbers, composition without fake anatomy, mouse pathway caveat.
- **All remaining items are cosmetic/deferred/P3/user-decision**—no high-value unfixed items.

---

## ⑩ Round-3 Autonomous Fixes (2026-06-23, re-authorized autonomy after the user's return)
> User returned → re-authorized "autonomous scientific planning, stop only when intervention is mandatory". Fixed the real bugs that could be fixed cleanly and autonomously; R2-D/OPT-20-B assessed as requiring user intervention.

| Fix | Content | Validation |
|---|---|---|
| **R2-G** | figure enrichment falsely reports "skipped" (enrichment actually completed = cosmetic) → run_agent print len() guarded with `or []` | ✅ + traceback-logging fallback |
| **R2-F** | CCI groupby fallback could leak the bare GT 'celltype' (STAMapper benchmark GT name) → fallback now prefers prediction-suffixed columns (celltype_*_labels)| ✅ red-line hardened, 53 CCI tests pass (latent/unmanifested) |
| **OPT-10** | human GRN TF column contains non-TF junk (ENO1/PKM/RPL6/SOD1/UBB/YWHAZ) → replaced with the pySCENIC **curated** subset (1390, same-source, not external Lambert)| ✅ junk removed, real TFs kept, 25 GRN tests pass |

### ⑩.1 Remaining items requiring user intervention (untouched by me)
> **Update**: both R2-D and OPT-20-B have since been unlocked and fixed in **§⑪** (the user supplied the paper method / GMT file respectively). The text below records the round-3 state at the time.
- **R2-D** (CCI pathway-F1 scorer CellChat↔KEGG vocabulary): changing the benchmark scorer = **gaming-risk crosses the red line**, and it should **align with the Benchmarking-CCI paper's Pathway_F1 method** (I cannot invent scoring logic) → need you to set direction (provide the paper method / authorize principled token matching / accept that the engine output is provable as-is). → **fixed in §⑪.1 (user supplied the paper's KEGG enrichment method)**
- **OPT-20-B** (real mouse Hallmark GMT): needs the **MSigDB mh.all download** (registration-gated) → need you to supply the GMT file. → **fixed in §⑪.2 (user supplied the GMT)**
- **retina actually CCI=0** (beyond R2-F): retina-specific, non-benchmark, SpaCCI/panel/preferred-threading complexity → low-value, deferred.

### ⑩.2 Three-round summary
- round-1 (engine) + round-2 (report/VLM) + round-3 (R2-F/G + OPT-10) = **20+ bugs all fixed + TDD + Run validation + full-suite gate net-zero regression**. branch 27 commits.
- Only R2-D/OPT-20-B remain (require your intervention) + retina-CCI-0 (low value).

## ⑪ Round-4: both "user-decision" items unlocked and fixed (2026-06-23, after the user supplied the method/file)
> Both items from ⑩.1 were unlocked by user input: OPT-20-B (user supplied GMT), R2-D (user supplied the paper's Pathway_F1 method). Both are **paper-aligned, not gaming**, all TDD + Run validation.

### ⑪.1 R2-D — CCI pathway-F1 scorer: aligned with the Benchmarking-CCI paper (KEGG enrichment method) ✅
- **Paper method** (Ku et al., Genome Biology 2026;27:163, OCR line 456): "compiled literature-supported signaling pathways specific to each tissue context as a **silver standard** and compared them with the **biological processes associated with the inferred CCIs**" = run **KEGG pathway enrichment** on the tool-detected LR interactions → compute P/R/F1 at the pathway level against the fixed KEGG silver-standard universe (Additional file 2: Tables S1-S3). It is **not** matching the tool's own (SpaCCI/CellChat) pathway names against the KEGG truth names (line 457 confirms: no match → F1=0 is a real result).
- **Prior bug**: the scorer matched the tool's `pathway` column names (IGF/PTN/MK/CXCL family names) against the KEGG truth descriptions → vocabulary-level mismatch → real recovery falsely reported as F1=0.
- **Fix** (full TDD, `cci_metrics.py`): added `_extract_lr_genes` (split complexes, dedup), `_kegg_number` (5-digit KEGG ID regex), `_kegg_predictions_from_enriched` (cross-species matching by **KEGG ID**: mouse mmuNNNNN == human hsaNNNNN), `score_cci_pathway_f1_via_kegg_enrichment` (gseapy KEGG ORA → enriched pathways → reuse the existing `score_pathway_f1` TP/FP/FN logic). Honesty gate: method tagged paper_aligned, but `benchmark_claim_ready` requires the caller to separately certify dataset_id + method_config → defaults to False (computes the metric but does not pose as a leaderboard number).
- **Validation** (`scripts/r2d_validation_driver.py`, real output MOSTA SpaCCI 50 interactions × Table S3 [132 pathways/33 positive]):

  | Scorer | TP | FP | FN | P | R | **F1** |
  |---|---|---|---|---|---|---|
  | (1) strict name match (old · wrong level) | 0 | 0 | 33 | 0.000 | 0.000 | **0.000** |
  | (2) paper KEGG enrichment (new) | 16 | 21 | 17 | 0.432 | 0.485 | **0.457** |
  | paper SpaCCI MOSTA (Fig4C) | — | — | — | — | — | **0.520** |

  → the engine **did recover the biology** (0.457 = **88%** of the paper's SpaCCI); the earlier 0 was purely a vocabulary-level false report. The only case that simultaneously validates **cross-species KEGG ID matching** (mouse data → human hsa GMT → mouse mmu truth). dual-report transparently retains 0 vs 0.457.
- **IPMN not scored** (honest): its silver standard (Table S1) is **per-condition** (IPMN averages 3 stages) and **positives-only**; a faithful universe needs a per-condition negative set → beyond the scorer's validated scope; producing a number with an approximate universe would mislead (stay honest / no fabrication).
- Tests: `tests/test_cci_kegg_pathway_f1.py` (3 pure helpers + 2 offline gseapy integration, including the honesty gate).

### ⑪.2 OPT-20-B — real mouse Hallmark GMT (after the user supplied the file) ✅
- User supplied `mh.all.v2024.1.Mm.symbols.gmt` (MSigDB 2024.1.Mm, 50 mouse Hallmarks); bundled into `resources/pathway/`.
- `_select_pathway_gmt` (overlap-based): use whichever GMT the ranking gene symbols overlap more with (mouse Tgfb1→mh.all; human TGFB1→h.all), no hardcoded species flag; wired into `run_gseapy_dual_pathway_trial`. Test `tests/test_pathway_species_gmt.py`.

### ⑪.3 Four-round summary
- All round-1~4 fixes = TDD + Run validation + full-suite gate net-zero regression. **Both "must require user intervention" items from ⑩.1 are now fully unlocked and fixed** (the user supplied the GMT file and the paper method respectively).
- Only **retina-CCI-0** remains (retina-specific, non-benchmark, low-value deferred).
- ~~optional follow-up~~ → **done (§⑫)**: wire `score_cci_pathway_f1_via_kegg_enrichment` into the benchmark metrics pipeline so CCI pathway-F1 is produced automatically by the paper method.

## ⑫ Wire CCI pathway-F1 into the benchmark_metrics pipeline (2026-06-23, user authorized "carry on") ✅
> Found earlier: `analysis_report.json → benchmark_metrics` had only ARI/NMI/SVG/cell_type, **CCI pathway-F1 was never wired into the pipeline at all** (0.392 was run by hand via a standalone script). This time it is produced **automatically** like SDD/SVG/cell_type.

- **New function** `compute_cci_pathway_f1_metric(out_dir, targets, *, truth_dir, kegg_gmt)` (`core8_figures.py`), wired into `enrich_outputs_with_figures` (the benchmark_metrics assembler, alongside `compute_celltype_metric`):
  1. glob the SpaCCI interaction tables (`cell_communication_adapter_bridge/**/*global_result*.csv`, containing ligand/receptor, stable across methods/datasets);
  2. **tissue-specific** truth mapping (paper line 456: silver standard per tissue): `mosta→Table S3 (mouse)`, `dlpfc→Table S2 (human)`; **no matching tissue → return []** (do not produce a number with a mismatched truth);
  3. call `score_cci_pathway_f1_via_kegg_enrichment` (the bundled `enrichr.KEGG_2016.gmt`) → record the benchmark_metric; honesty gate `benchmark_claim_ready=False` (the figures stage does not assert method config); never-raises (missing interactions/truth/GMT → []), retina 0-interactions degrades naturally.
- **bundle** `enrichr.KEGG_2016.gmt` (293 pathways) into `resources/pathway/`; the `KEGG_2016_GMT` constant into `pathway_adapters.py`.
- **Real-data validation** (real mosta run dir + bundled GMT + real Table S3): **pathway_f1=0.4571** (P0.432 R0.485 TP16/FP21/FN17, 28 LR genes/46 enriched pathways) = reproduces the independent validation 0.457, exactly consistent.
- **Honest-degradation validation** (real run dir): retina/ipmn/her2st/hypothalamic **all return 0 records** (interaction tables present but no matching tissue truth) → only mosta produces a number.
- **Logical soundness**: the CCI record is appended into the same `metrics` list as the already-proven ARI/NMI/SVG → it necessarily lands in `analysis_report.json` along with `result["benchmark_metrics"]` (same mechanism as ARI/NMI).
- **End-to-end re-run confirmation (gold standard) ✅**: `run_agent.py --dataset mosta_e105_cci --core8-pipeline --benchmark` (rc=0, all 8 functions executed: 5 ready/1 proxy/2 blocked=cell_type/deconv with no reference, as expected; CCI+GRN OK) → `analysis_report.json → benchmark_metrics` now contains `['ARI','NMI','downstream_clustering_ARI','pathway_f1']`, with **pathway_f1=0.4571** (P0.432 R0.485 TP16/FP21/FN17, benchmark_claim_ready=false). Proves the metric is produced automatically via the product's real entry point; at the same time the whole pipeline with all round-1→4 + R2-D + wiring changes runs end-to-end (fix the code and re-run, not patch).
- Tests: `tests/test_compute_cci_pathway_f1_metric.py` (4: real compute + no matching tissue + no interaction table + never-raises). 213 related tests pass.
- **Honest positioning**: this is a **diagnostic metric** (method paper-aligned, but not a leaderboard claim); upgrading it to a claimable metric requires asserting dataset_id + method_config_present (the honesty gate already exposes the interface).

## ⑬ Run-4 full 8-dataset refresh + post-run4 fixes (2026-06-24)
> User authorized a full run-4 (12 DLPFC→1 representative + 7) to validate all accumulated fixes + find new common issues, then freeze and run 19.

### ⑬.1 Run-4 final primary-function metrics (all 8, serial, --benchmark)
| Dataset | Function | Metric | Result | Benchmark |
|---|---|---|---|---|
| dlpfc151673 | SDD | ARI/NMI | **0.6477 / 0.7404** | beats target 0.55/0.64 (+0.10) |
| starmap | SDD | ARI | **0.5734** | beats STAGATE 0.307 (+0.27) |
| retina | cell_type | Accuracy | **0.8721** | matches/beats STAMapper ~0.82-0.86 |
| hypothalamic | cell_type | Accuracy | **0.9081** | **beats STAMapper 0.863 (+0.045)** |
| mosta | CCI | pathway_f1 | **0.4571** | 88% of paper SpaCCI 0.52 |
| dlpfc/her2st | SVG | downstream ARI | 0.4886 / 0.1301 | real-data track |
| seqfish | deconv | JSD | 0.1476 (see ⑬.4) | best-of-16 ref 0.0637 |
| ipmn | CCI | — | honestly left blank (no matching tissue truth) | — |
- Interrupted once (mosta 6/8, ~01:52, not a restart/not a crash, suspected VLM-retry memory pressure) → recovered via the checkpoint protocol (delete the partial + resume, skipping 5 .DONE).

### ⑬.2 GRN OPT-10 regression fix ✅ (commit 3c76439)
- run4 exposed: `run_arboreto_grnboost2_adapter` first truncates to the top-N genes by variance, then hands TFs over; the high-expression pseudo-TFs removed by OPT-10 (ENO1/PKM/RPL6) were exactly the only TFs in the large transcriptome's top-variance set → selected-subset TF overlap=0 → fallback. Only dlpfc (33538 genes) was hit, her2st/ipmn/mouse OK (narrow commonality, but a real regression on the flagship SDD dataset).
- Fix: `_select_variable_genes` gains `protect_genes` (retain in-data TFs through truncation, cap ~max_genes//5) + `_tf_protect_pool` (union of human+mouse fallback TFs), threaded into the 4 TF-resolving adapters (scing has no TF, untouched). Mirrors OPT-19.
- Real dlpfc adata validation: OLD raises "no TF overlap"; NEW tf_names=50. TDD `tests/test_grn_tf_aware_selection.py`.

### ⑬.3 Wire deconv JSD into benchmark_metrics ✅ (commit 8b6f79c)
- Found: deconv ran but JSD never reached benchmark_metrics (full_run_1/2/4 all empty) — same class of gap as before CCI was wired.
- Fix: `compute_deconv_metric` (core8_figures) wired into enrich_outputs_with_figures. **Key**: pred is rect_index-keyed with gaps, truth is coordinate-keyed → positional alignment is wrong! Must use `seqfish10000_rectindex_to_spatialdwls_gt_spot.v1.csv` for row-alignment. Only seqfish has composition truth (the rest return []). Real validation JSD=0.1476. TDD `tests/test_compute_deconv_metric.py` (4).

### ⑬.4 deconv quality gap = freeze decision (not a bug, task #26)
- run4 single blind run SpatialDWLS JSD=0.1476 vs precomputed best-of-16 ref 0.0637. The gap is **config/marker genes** (0.0637 is the best of 16 offline configs, not a single blind run; SpatialDWLS has no epochs — the phase24 "epochs=2" belongs to DestVI, mis-attributed). Honest stance: report the real 0.1476; chasing 0.0637 = config optimization / gaming risk → user decides at freeze time.

### ⑬.5 VLM predictive-visualization figures "too empty" — plotting-logic fix ✅ (commit c23dc97)
- User: VLM figures too clean, too little reasoning information (06_pathway only 3 pathways qualitatively vs the real figure's 11 pathways with Combined Score 846/178/78.8). Root cause: `_gather_findings` took only names + `_NO_FABRICATION_CLAUSE` (R2-C) banned all numbers (overcorrection — what R2-C really worried about was image2 **fabricating** numbers because the findings carried no values).
- Fix the plotting **logic** (the only remaining plotting issue = the image-render API the user is swapping): `_gather_findings` takes the real pathway Combined Score (preferred over Odds Ratio) + domain ARI; `_NO_FABRICATION_CLAUSE` **allows** real measured values explicitly listed in the findings (still bans fabricating numbers + fabricating biology/anatomy, R2-C tokens retained); pathway view → horizontal bar chart with the real scores, domains view → legend annotated with the real ARI. OPT-6 retained (no fabricated per-domain identity). Real dlpfc validation: 846.4 + ARI 0.6477 enter the prompt. TDD `tests/test_cartographer_richer_panels.py` (5); R2-C tests still green.
- **render still awaits the user's new API**: once the API is swapped, re-rendering will show the rich panels.

### ⑬.6 Current status
- **Code side: GRN + deconv wiring + VLM logic all fixed and committed** (3 commits: 3c76439/8b6f79c/c23dc97).
- **Project now has only**: ① the user's image-render API (re-render the VLM figures once swapped); ② the deconv quality-gap freeze decision (#26). The rest = pre-existing baseline test failures (audit/manifest, not from this round) + retina-CCI-0 (low value).
