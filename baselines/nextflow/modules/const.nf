process RUN_TOOL_CONST {
    label 'legacy_pyg'
    tag "${dataset}/const"
    publishDir "${params.outdir}/${dataset}/const", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/baselines/runners/const_runner.py \
        --dataset ${dataset} --seed ${params.seed} --out .
    """
}
