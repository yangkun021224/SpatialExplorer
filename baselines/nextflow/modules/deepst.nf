process RUN_TOOL_DEEPST {
    label 'modern_pyg'
    tag "${dataset}/deepst"
    publishDir "${params.outdir}/${dataset}/deepst", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/baselines/runners/deepst_runner.py \
        --dataset ${dataset} --seed ${params.seed} --out .
    """
}
