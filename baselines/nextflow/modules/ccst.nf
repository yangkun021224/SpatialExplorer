process RUN_TOOL_CCST {
    label 'legacy_pyg'
    tag "${dataset}/ccst"
    publishDir "${params.outdir}/${dataset}/ccst", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/baselines/runners/ccst_runner.py \
        --dataset ${dataset} --seed ${params.seed} --out .
    """
}
