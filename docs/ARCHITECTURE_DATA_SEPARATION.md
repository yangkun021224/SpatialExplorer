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

## Verified (2026-06-21): an actual run with `data/` physically hidden

Not just static analysis — `data/` was renamed away and the full pipeline was run on a **real
MERFISH brain slice copied to an external path** (outside `data/`):

- **Tool-resource layer (`data/` gone):** `tools_root()` → `vendor/core5_tools`; every GRN /
  pathway / deconvolution / cell_type / CCI / QC source dir + the bundled TF/GMT resources
  resolve (`exists=True`); orchestrator + core8 import cleanly.
- **End-to-end run (`data/` gone, exit 0):** loaded the external 9 665 × 374 h5ad and ran the
  pipeline → report + notebook + 12 figures, **6 / 8 functions executed** (QC=scrublet,
  SDD=banksy, SVG=SPARK-X, pathway=GSEApy, CCI=SpaCCI, GRN=arboreto), **zero `data/` errors**.
  `data/` auto-restored afterward.

### Notes / caveats (important)

- **cell_type & deconvolution need a user-provided reference** (`--reference-h5ad`). Without
  one, core8 gating correctly *blocks* them (`blocked_functions=['cell_type_annotation',
  'deconvolution']`) — this is independent of `data/` (they block identically *with* `data/`
  present). Their tool source lives in `vendor/`, so given a reference they run without `data/`.
- **GRN / pathway may fall to a proxy route on a small or cross-species gene panel.** In the
  test the GRN fallback message cited the **bundled** `src/spatial_explorer/resources/grn/
  hs_hgnc_tfs.txt` and failed only because a *human* TF list does not overlap a *mouse* 374-gene
  panel — a biology/gene-overlap reason, **not** a `data/` dependency (and proof the bundled
  resource was the one used).
- **`data/` is safe to delete for tool use.** It is needed only to *reproduce our benchmarks*
  (datasets + `targets/` leaderboards + trial artifacts).

## Remaining `data/` couplings — reproduction-only, NOT required to run

| Path | Size | Purpose | Needed to run on new data? |
|---|--:|---|---|
| `data/datasets/` | 158 G | baseline benchmark datasets + `targets/` leaderboards | ❌ reproduction / scoring only |
| `data/derived/*_trials*`, `*_evidence*`, `*_audit*` | ~7 G | benchmark trial artifacts | ❌ reproduction only |
| `data/raw_external/` | 271 M | raw downloads | ❌ reproduction only |

`data/` is 100% gitignored — the code repository already ships none of it.

## Vendored tool source — moved out of `data/` (2026-06-21)

The 4.3 G of vendored tool *source* (`core5_tools/`) was relocated from
`data/derived/core5_tools/` to a top-level **`vendor/core5_tools/`** (gitignored). All
adapters (GRN / deconvolution / cell_type / CCI / QC) resolve it via
`spatial_explorer.resources.tools_root()` — configurable with `SPATIAL_EXPLORER_TOOLS_ROOT`,
defaulting to `<repo>/vendor/core5_tools`, with the old `data/derived/core5_tools` kept as a
back-compat fallback. The extractor (`scripts/extract_core5_tool_archives.py`) now targets
`vendor/core5_tools`. The 16 MB source *archives* stay referenced via the dataset manifest
(setup-time only, never read at runtime).

**Result: `data/` holds no tool *code* — only datasets and reproduction artifacts.** Deleting
`data/` leaves the full pipeline runnable: package resources (bundled) + vendored source
(`vendor/`) + the pip-installed tools.
