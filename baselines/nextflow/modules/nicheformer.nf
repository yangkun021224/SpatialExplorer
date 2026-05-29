process RUN_TOOL_NICHEFORMER {
    label 'nicheformer'
    tag "${dataset}/nicheformer"
    publishDir "${params.outdir}/${dataset}/nicheformer", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/baselines/runners/nicheformer_runner.py \
        --dataset ${dataset} --seed ${params.seed} --out .
    """
}
