process RUN_TOOL_CELLCHARTER {
    label 'cellcharter'
    tag "${dataset}/cellcharter"
    publishDir "${params.outdir}/${dataset}/cellcharter", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/baselines/runners/cellcharter_runner.py \
        --dataset ${dataset} --seed ${params.seed} --out .
    """
}
