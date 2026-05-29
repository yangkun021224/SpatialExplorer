process RUN_TOOL_SPACEFLOW {
    label 'legacy_pyg'
    tag "${dataset}/spaceflow"
    publishDir "${params.outdir}/${dataset}/spaceflow", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/baselines/runners/spaceflow_runner.py \
        --dataset ${dataset} --seed ${params.seed} --out .
    """
}
