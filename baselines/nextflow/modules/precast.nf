process RUN_TOOL_PRECAST {
    label 'r_spatial'
    tag "${dataset}/precast"
    publishDir "${params.outdir}/${dataset}/precast", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/baselines/runners/r_tool_runner.py \
        --tool precast \
        --dataset ${dataset} --seed ${params.seed} --out .
    """
}
