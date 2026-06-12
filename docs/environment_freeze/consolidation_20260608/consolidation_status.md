# Runtime Consolidation Status

Generated: 2026-06-08

This consolidation pass starts from read-only inventory. No environment, data, output, tool, or freeze archive is deleted during inventory.

Safety boundaries:

- Core8 minimal repro package is preserved.
- Core8 full runtime freeze is preserved.
- `data/` and `outputs/` are not environment payloads.
- Heavy references and model weights are external resources unless proven to be small deterministic build metadata.

Inventory note:

- A single aggregate `du` scan over `/mnt/f/Resource/SpatialExplorer_Standalone` was stopped after it exceeded the useful wait window; the recorded legacy sizes come from prior completed per-path scans in this session.
