process RUN_TOOL_SEDR {
    label 'modern_pyg'
    tag "${dataset}/sedr"
    publishDir "${params.outdir}/${dataset}/sedr", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/baselines/runners/sedr_runner.py \
        --dataset ${dataset} --seed ${params.seed} --out .
    """
}
