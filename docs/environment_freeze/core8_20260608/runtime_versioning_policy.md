# Core8 Runtime Versioning Policy

Baseline:
- `core8-runtime-freeze-20260608` means the runtime stack that supports the current 94 matrix rows and 82 feasible Agent-tested tools.
- This baseline should remain reproducible and should not be silently edited.

Future 8-function chaining:
- If chained execution needs new packages, system libraries, model weights, or adapter changes, create a delta record.
- Do not merge the delta into the baseline until the chained run passes and the delta is documented.
- Prefer a new Docker tag or env clone name, for example:
  - `spatialexplorer/core8-agent:freeze-20260608`
  - `spatialexplorer/core8-agent:chain-delta-20260608a`
  - `/home/indulge/envs/spatial-explorer-chain-20260608a`

Data rule:
- `data/` is never bundled into the runtime image.
- Data is restored or mounted from external dataset manifests.

Promotion rule:
- A delta can become the new recommended runtime only after:
  1. package/env diff is recorded,
  2. 8-function chained Agent evidence is retained,
  3. lightweight Core8 tests pass,
  4. the older baseline remains recoverable.
