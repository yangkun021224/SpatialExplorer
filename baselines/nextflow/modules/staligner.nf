process RUN_TOOL_STALIGNER {
    label 'modern_pyg'
    tag "${dataset}/staligner"
    publishDir "${params.outdir}/${dataset}/staligner", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/baselines/runners/staligner_runner.py \
        --dataset ${dataset} --seed ${params.seed} --out .
    """
}
