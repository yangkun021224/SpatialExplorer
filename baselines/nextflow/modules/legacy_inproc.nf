/* In-process legacy tools (GraphST/STAGATE/BANKSY/Novae) — these live in the
 * MAIN spatial-explorer venv, NOT in any of the 6 baseline envs. Invoked via
 * scripts/run_baseline.py.
 */
process RUN_TOOL_LEGACY {
    label 'main_env'
    tag "${dataset}/${tool}"
    publishDir "${params.outdir}/${dataset}/${tool}", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/scripts/run_baseline.py \
        --dataset ${dataset} --tool ${tool} --seed ${params.seed} \
        --output-root .
    # run_baseline.py writes to <dataset>/<tool>/ — move into place
    if [ -d "${dataset}/${tool}" ]; then
        cp ${dataset}/${tool}/result.json result.json
        if [ -f "${dataset}/${tool}/labels.h5ad" ]; then
            cp ${dataset}/${tool}/labels.h5ad labels.h5ad
        fi
    fi
    """
}
