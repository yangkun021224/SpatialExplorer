#!/usr/bin/env bash
# R4 phase C — download 3 more real no-GT 10x Visium tissues for the agent to analyze blind.
# Each needs the filtered h5 matrix + the spatial/ bundle (positions, scalefactors, images).
# Placed at the registry paths so the agent's OWN loader reads raw data (we never preprocess).
set -uo pipefail
cd "$(dirname "$0")/.."
BASE="https://cf.10xgenomics.com/samples/spatial-exp/1.1.0"

# registry_key  10x_sample_name
MAP="human_heart:V1_Human_Heart
mouse_brain_anterior:V1_Mouse_Brain_Sagittal_Anterior
mouse_brain_posterior:V1_Mouse_Brain_Sagittal_Posterior"

dl() { # url dest
  local url="$1" dest="$2"
  [ -s "$dest" ] && { echo "  exists: $dest"; return 0; }
  echo "  GET $url"
  curl -fL --retry 3 --retry-delay 2 --max-time 600 -o "$dest" "$url" \
    && echo "    -> $(du -h "$dest" | cut -f1)  $dest" || { echo "    FAILED $url"; return 1; }
}

while IFS=: read -r key sample; do
  [ -z "$key" ] && continue
  dir="data/datasets/$key"
  mkdir -p "$dir"
  echo "== $key ($sample) =="
  dl "$BASE/$sample/${sample}_filtered_feature_bc_matrix.h5" "$dir/${sample}_filtered_feature_bc_matrix.h5" || continue
  if [ ! -f "$dir/spatial/scalefactors_json.json" ]; then
    dl "$BASE/$sample/${sample}_spatial.tar.gz" "$dir/_spatial.tar.gz" || continue
    tar -xzf "$dir/_spatial.tar.gz" -C "$dir" && rm -f "$dir/_spatial.tar.gz"
    # tarball extracts to spatial/ directly; verify
    [ -f "$dir/spatial/scalefactors_json.json" ] && echo "    spatial/ OK" || echo "    WARN: spatial/ layout unexpected: $(ls "$dir")"
  else
    echo "  spatial/ exists"
  fi
done <<< "$MAP"
echo "DOWNLOAD_COMPLETE"
