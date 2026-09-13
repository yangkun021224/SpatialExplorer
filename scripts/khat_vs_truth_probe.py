#!/usr/bin/env python3
"""How far is the gap-statistic k_hat from the annotated class count, on our data?

TRACE-ST refuted this estimator on SVGbench -- 8 of 9 under-estimates, median
absolute deviation 5.0 -- and says so in its own STATUS. On DLPFC it looked fine,
but there K_ref is a human's granularity choice, so agreement may be coincidence.
Before the architecture depends on it, measure it here.

The estimator reads no labels. The annotation is opened only to score this
question, after every k_hat exists, and never feeds back into anything.
"""
from __future__ import annotations
import glob, json, sys, time, warnings
from pathlib import Path
warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import anndata as ad  # noqa: E402
from trace_st.granularity import estimate_domain_count_from_h5ad  # noqa: E402

# Ordered most-specific first. The last four were added after the first pass
# left three sections unscored: ipmn carries 'cell_type' (a cell-type
# annotation, not a domain one -- scored with that caveat) and starmap carries
# 'label'. seqfish_plus_deconv carries no reference column at all and stays
# unscoreable, which the table reports rather than hides.
TRUTH_COLS = ("original_domain", "layer_guess_reordered", "layer_guess",
              "ground_truth", "Region", "region", "annotation", "spatialLIBD",
              "cell_type", "label", "celltype", "Cell_class")

rows = []
# Every cache present, deduplicated by section name. The earlier path was
# outputs/final_19_benchmark/*/ -- those caches had already been cleared, so the
# probe found nothing, printed a header, and exited in under a second while I
# reported it as running for hours. Launching a job is not evidence it produced
# anything; the caller now asserts a nonzero count.
_seen: dict[str, str] = {}
for _c in sorted(glob.glob(str(ROOT / "outputs/**/data/adata_cache.h5ad"), recursive=True)):
    _seen.setdefault(Path(_c).parent.parent.name, _c)
caches = list(_seen.values())
if not caches:
    raise SystemExit("no cached sections found -- nothing to measure")
print(f"{len(caches)} cached sections found\n")
print(f"{'section':<32}{'k_hat':>6}{'K_ref':>7}{'dev':>6}{'ladder':>12}{'admis':>7}{'fired':>7}{'sec':>7}")
for c in caches:
    name = Path(c).parent.parent.name
    t = time.time()
    est = estimate_domain_count_from_h5ad(c, platform="")
    secs = time.time() - t
    if est is None:
        print(f"{name:<32}{'None':>6}   (estimator returned nothing)")
        continue
    a = ad.read_h5ad(c)
    col = next((x for x in TRUTH_COLS if x in a.obs.columns), None)
    kref = int(a.obs[col].astype(str).nunique()) if col else None
    del a
    d = est.to_dict()
    adm = (d.get("admissibility") or {}).get("admissible")
    fired = (d.get("bound_sensitivity") or {}).get("rule_fired")
    dev = (est.k_hat - kref) if kref else None
    rows.append(dict(section=name, k_hat=est.k_hat, k_ref=kref, dev=dev,
                     ladder=list(est.ladder), admissible=adm, rule_fired=fired,
                     seconds=round(secs, 1)))
    print(f"{name:<32}{est.k_hat:>6}{kref if kref else '-':>7}"
          f"{dev if dev is not None else '-':>6}{str(list(est.ladder)):>12}"
          f"{str(adm):>7}{str(fired):>7}{secs:>7.0f}", flush=True)

out = ROOT / "outputs/khat_probe"
out.mkdir(parents=True, exist_ok=True)
(out / "khat_vs_truth.json").write_text(json.dumps(rows, indent=2))

scored = [r for r in rows if r["dev"] is not None]
if scored:
    import statistics as st
    devs = [r["dev"] for r in scored]
    absd = [abs(x) for x in devs]
    print(f"\nscored {len(scored)}")
    print(f"  signed deviation  mean {st.mean(devs):+.2f}  median {st.median(devs):+.1f}")
    print(f"  absolute          mean {st.mean(absd):.2f}  median {st.median(absd):.1f}"
          f"   (TRACE-ST claims 1.25 on DLPFC, 5.0 on SVGbench)")
    print(f"  under-estimates   {sum(1 for x in devs if x < 0)}/{len(devs)}")
    print(f"  ladder reaches K_ref on {sum(1 for r in scored if r['k_ref'] in r['ladder'])}/{len(scored)}")
    print(f"  admissible        {sum(1 for r in scored if r['admissible'])}/{len(scored)}")
    print(f"  rule fired        {sum(1 for r in scored if r['rule_fired'])}/{len(scored)}")
    print(f"  total seconds     {sum(r['seconds'] for r in rows):.0f}")
