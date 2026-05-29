process RUN_TOOL_MENDER {
    label 'mender'
    tag "${dataset}/mender"
    publishDir "${params.outdir}/${dataset}/mender", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/baselines/runners/mender_runner.py \
        --dataset ${dataset} --seed ${params.seed} --out .
    """
}
