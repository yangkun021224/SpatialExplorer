/* SpatialExplorer baselines — 17-tool sweep over N datasets.
 *
 * Usage:
 *   nextflow run main.nf \
 *       --datasets dlpfc_151673,xenium_janesick_breast_rep1 \
 *       --tools cellcharter,bayesspace,mender \
 *       -profile conda
 *
 * Profiles:
 *   conda   — run tools on host using existing conda envs (baselines/envs/*.yml)
 *   docker  — run tools inside pre-built docker images (baselines/docker/*)
 */
nextflow.enable.dsl = 2

include { RUN_TOOL_CELLCHARTER  } from './modules/cellcharter.nf'
include { RUN_TOOL_MENDER       } from './modules/mender.nf'
include { RUN_TOOL_SPACEFLOW    } from './modules/spaceflow.nf'
include { RUN_TOOL_CCST         } from './modules/ccst.nf'
include { RUN_TOOL_CONST        } from './modules/const.nf'
include { RUN_TOOL_DEEPST       } from './modules/deepst.nf'
include { RUN_TOOL_STALIGNER    } from './modules/staligner.nf'
include { RUN_TOOL_SEDR         } from './modules/sedr.nf'
include { RUN_TOOL_BAYESSPACE   } from './modules/bayesspace.nf'
include { RUN_TOOL_PRECAST      } from './modules/precast.nf'
include { RUN_TOOL_SPATIALPCA   } from './modules/spatialpca.nf'
include { RUN_TOOL_NICHEFORMER  } from './modules/nicheformer.nf'
include { RUN_TOOL_LEGACY       } from './modules/legacy_inproc.nf'
include { AGGREGATE             } from './modules/aggregate.nf'

workflow {
    datasets_ch = Channel.from(params.datasets.tokenize(','))
    tools_ch    = Channel.from(params.tools.tokenize(','))

    cross_ch = datasets_ch.combine(tools_ch)

    results = Channel.empty()

    // Branch by tool to dispatch to the right env
    cross_ch
        .branch {
            cellcharter:  it[1] == 'cellcharter'
            mender:       it[1] == 'mender'
            spaceflow:    it[1] == 'spaceflow'
            ccst:         it[1] == 'ccst'
            const:        it[1] == 'const'
            deepst:       it[1] == 'deepst'
            staligner:    it[1] == 'staligner'
            sedr:         it[1] == 'sedr'
            bayesspace:   it[1] == 'bayesspace'
            precast:      it[1] == 'precast'
            spatialpca:   it[1] == 'spatialpca'
            nicheformer:  it[1] == 'nicheformer'
            legacy:       it[1] in ['graphst', 'stagate', 'banksy', 'novae']
            other:        true
        }
        .set { branched }

    r1  = RUN_TOOL_CELLCHARTER (branched.cellcharter)
    r2  = RUN_TOOL_MENDER      (branched.mender)
    r3  = RUN_TOOL_SPACEFLOW   (branched.spaceflow)
    r4  = RUN_TOOL_CCST        (branched.ccst)
    r5  = RUN_TOOL_CONST       (branched.const)
    r6  = RUN_TOOL_DEEPST      (branched.deepst)
    r7  = RUN_TOOL_STALIGNER   (branched.staligner)
    r8  = RUN_TOOL_SEDR        (branched.sedr)
    r9  = RUN_TOOL_BAYESSPACE  (branched.bayesspace)
    r10 = RUN_TOOL_PRECAST     (branched.precast)
    r11 = RUN_TOOL_SPATIALPCA  (branched.spatialpca)
    r12 = RUN_TOOL_NICHEFORMER (branched.nicheformer)
    r13 = RUN_TOOL_LEGACY      (branched.legacy)

    all_results = r1.mix(r2, r3, r4, r5, r6, r7, r8, r9, r10, r11, r12, r13)

    AGGREGATE(all_results.collect())
}
