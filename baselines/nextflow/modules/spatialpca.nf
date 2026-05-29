process RUN_TOOL_SPATIALPCA {
    label 'r_spatial'
    tag "${dataset}/spatialpca"
    publishDir "${params.outdir}/${dataset}/spatialpca", mode: 'copy'

    input:
        tuple val(dataset), val(tool)

    output:
        path "result.json", emit: result
        path "labels.h5ad", optional: true

    script:
    """
    python ${params.repo}/baselines/runners/r_tool_runner.py \
        --tool spatialpca \
        --dataset ${dataset} --seed ${params.seed} --out .
    """
}
