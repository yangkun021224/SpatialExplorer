/* Aggregate result.json files into a single CSV with ARI, NMI, elapsed_sec,
 * gated_out per (dataset, tool). Output:
 *   ${params.outdir}/aggregate.csv
 */
process AGGREGATE {
    tag "aggregate"
    publishDir params.outdir, mode: 'copy'

    input:
        path '*'  // a flat collection of result.json paths

    output:
        path 'aggregate.csv'

    script:
    """
    python - <<'PY'
import json, glob, csv, pathlib

rows = []
fields = ['dataset', 'tool', 'ari', 'nmi',
          'n_clusters_target', 'n_clusters_actual',
          'elapsed_sec', 'gated_out', 'gating_reason',
          'method', 'tool_version', 'error']

for f in sorted(glob.glob('result*.json')):
    d = json.load(open(f))
    rows.append({k: d.get(k) for k in fields})

with open('aggregate.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=fields)
    w.writeheader()
    for r in rows:
        w.writerow(r)
print(f'wrote aggregate.csv with {len(rows)} rows')
PY
    """
}
