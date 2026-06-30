> **DECISION (user, 2026-06-30):** DEFAULT = **`2048x2048`** (2K square, 0.7元). **4K `3840x2160` is opt-in** (1.5元,
> specified per-need). **`2048x1152` dropped** (folder deleted). Group = AZ (`quality=high`); Adobe abandoned.
> Now set in `.env.local`. The comparison below is kept for reference.

# VLM resolution comparison — same dataset, quality=high (2K options + 4K)

Dataset **mouse_brain_coronal**. Same VLM panels rendered at different sizes, all **`quality: "high"`**, all
true API-native (NO upscaling). The card heading rule (the horizontal line) was **removed** per request — all
cards here are regenerated without it.

## 📂 Folders to open (Windows)
```
2K square   F:\Resource\SpatialExplorer_Standalone\outputs\r4_deployment\_compare_2k4k\mouse_brain_coronal_2K_2048x2048\predicted_visualizations\
2K 16:9     F:\Resource\SpatialExplorer_Standalone\outputs\r4_deployment\_compare_2k4k\mouse_brain_coronal_2K_2048x1152\predicted_visualizations\
4K 16:9     F:\Resource\SpatialExplorer_Standalone\outputs\r4_deployment\_compare_2k4k\mouse_brain_coronal_4K_3840x2160\predicted_visualizations\
```

## The three options
| option | size | aspect | megapixels | folder | price (high) |
|---|---|---|---|---|---|
| **2K square** | `2048x2048` | 1:1 | **4.2 MP** | 26 MB | **0.7 元/张** |
| **2K 16:9** | `2048x1152` | 16:9 | 2.36 MP | 13 MB | **0.7 元/张** |
| **4K 16:9** | `3840x2160` | 16:9 | 8.3 MP | 45 MB | 1.5 元/张 |

## Pick between the two 2K options (same 0.7 元 price)
- **`2048x2048` (square)** — **~1.8× more pixels** than 2048×1152 for the *same* price → the most detail per
  2K dollar. Square suits multi-panel grids. Best if you want maximum 2K sharpness.
- **`2048x1152` (16:9)** — fewer pixels, but a **widescreen layout** that matches slides/monitors and is the
  *clean aspect-match to 4K* (2048×1152 → 3840×2160 is the same 16:9 frame, so you can upgrade a panel to 4K
  without recomposition). Best if layout consistency / 16:9 matters more than raw pixels.

## And the 4K
- **`3840x2160`** — 8.3 MP, ~2× the price; clearly sharper on dense panels (domains/GRN), best for hero/paper
  figures and anything zoomed or printed. Same 16:9 frame as 2048×1152.

## Suggested policy
- Routine/bulk + max 2K detail → **`2048x2048`**.
- If you want one consistent 16:9 look across 2K↔4K → **`2048x1152`** for drafts, **`3840x2160`** for finals.
- Billing note: anything with longest edge >2048 (incl. 2560×1440) is the 4K 1.5 元 tier; true-2K = long-edge ≤2048.

Tell me which one to set as the project default (`SE_IMAGE_SIZE`). Reproduce any size:
`PYTHONPATH=src python scripts/r4_render_sizes.py mouse_brain_coronal 2048x2048 2048x1152 3840x2160`.
