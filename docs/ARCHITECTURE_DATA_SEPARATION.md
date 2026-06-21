# Data ↔ Tool Separation (2026-06-21)

## Principle

- **Tools = the project.** The installable `spatial_explorer` package + its small bundled
  runtime resources. This is what you ship to someone who just wants to *use* the tool.
- **Data = replaceable.** `data/` holds datasets — our baseline benchmarks, or a user's new
  input. It is **deletable / swappable**, and the tool never *requires* it to run.

## What changed

The only runtime reference files the default pipeline actually loads were moved **into the
package** (they are tool assets, not data):

| Resource | New (bundled) location | Used by |
|---|---|---|
| GRN TF lists | `src/spatial_explorer/resources/grn/{hs_hgnc_tfs.txt, mm_mgi_tfs.txt}` | GRN (pySCENIC/arboreto) |
| Pathway gene sets | `src/spatial_explorer/resources/pathway/h.all.v7.0.symbols.gmt` | pathway (GSEApy) |

Resolved via `spatial_explorer.resources.bundled_resource(*parts, legacy=...)` — **in-package
first, legacy `data/` path only as an optional fallback**. `pyproject.toml` ships them via
`package-data = ["resources/**/*"]`. The SVG platform-policy JSON is *not* loaded at runtime
(provenance label only), so it needs no bundling.

**Proven:** with a non-existent `legacy` path, the constants still resolve to the in-package
files (`exists=True`). Deleting `data/` wholesale does not break GRN or pathway.

## Result — what a tool-only user needs

`pip install` the package + configure the env (squidpy / pyscenic / gseapy / commot / R…),
then run on their own input — **no `data/` required**:

```bash
python run_agent.py --dataset <your_h5ad_or_id> --core8-pipeline --output-dir <out>
```

Bring your own `.h5ad` (+ an optional reference `.h5ad` for cell_type / deconvolution).

## Remaining `data/` couplings — reproduction-only, NOT required to run

| Path | Size | Purpose | Needed to run on new data? |
|---|--:|---|---|
| `data/datasets/` | 158 G | baseline benchmark datasets + `targets/` leaderboards | ❌ reproduction / scoring only |
| `data/derived/*_trials*`, `*_evidence*`, `*_audit*` | ~7 G | benchmark trial artifacts | ❌ reproduction only |
| `data/derived/core5_tools/` | 4.3 G | vendored **source** for a few non-pip tools (SCING, CellOracle, scenicplus…) | ❌ optional — default tools are pip-installed; missing source → those alt-tools gracefully not selected (`.exists()`-gated) |
| `data/raw_external/` | 271 M | raw downloads | ❌ reproduction only |

`data/` is 100% gitignored — the code repository already ships none of it.

## Open follow-up (not done here)

`data/derived/core5_tools/` (4.3 G of vendored tool *source*) conceptually belongs on the
*tool* side, not under `data/`. Options: relocate to a top-level `vendor/` dir (gitignored,
with an env-var seam), or keep as an optional "extra tools" bundle. The default pipeline does
not depend on it, so this is a cleanliness decision, deferred for an explicit go.
