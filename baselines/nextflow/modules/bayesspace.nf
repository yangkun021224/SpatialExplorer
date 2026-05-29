process RUN_TOOL_BAYESSPACE {
    label 'r_spatial'
    tag "${dataset}/bayesspace"
    publishDir "${params.outdir}/${dataset}/bayesspace", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/baselines/runners/r_tool_runner.py \
        --tool bayesspace \
        --dataset ${dataset} --seed ${params.seed} --out .
    """
}
