# Path Identity Audit

Generated: 2026-06-08

`/mnt/f/resource/spatialexplorer_standalone` and `/mnt/f/Resource/SpatialExplorer_Standalone` resolve to the same filesystem object on this WSL/Windows mount. They have the same device and inode and `[ path1 -ef path2 ]` returns true.

Consequence:

- The apparent current project and legacy Standalone 271G directories are not two independent copies.
- Do not plan a cleanup that deletes one path as a duplicate of the other.
- Size reports listing both paths should be interpreted as aliases, not additive disk usage.
