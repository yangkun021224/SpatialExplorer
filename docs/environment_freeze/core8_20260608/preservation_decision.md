# Core8 Preservation Decision

Default preservation mode: manifest freeze first.

Reason:
- The verified Core8 runtime is already present and small enough to keep in place.
- `/home/indulge/envs/spatial-explorer` is about 17GB.
- Project-local auxiliary envs are independent and should not be modified.
- Creating a new Docker image is useful for portability but may duplicate tens of GB before the legacy stack is compressed.

Docker image creation is optional and should happen only after confirming enough free disk space.

`data/` is not an environment payload. It should be mounted/restored from external dataset manifests during reproduction.
