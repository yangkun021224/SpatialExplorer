# Hard Filter Dry-run Audit

更新时间：2026-06-02

This audit applies capability-matrix hard filters to synthetic data profiles. It does not execute tools and does not alter runtime selection.

## Summary

| profile | input-eligible | auto-eligible | manual/supporting eligible | blocked | top auto-eligible categories | top blocked requirements |
|---|---:|---:|---:|---:|---|---|
| `visium_expression_no_image_no_reference` | 89 | 37 | 52 | 50 | spatial_domain_detection: 20; quality_control: 6; svg_detection: 5; deconvolution: 2; enrichment_analysis: 2 | requires_image: 15; requires_he_image: 11; requires_histology_tiles: 10; requires_cell_type_labels: 9; requires_reference_scrna: 7 |
| `xenium_with_image_and_cells` | 114 | 52 | 62 | 25 | spatial_domain_detection: 21; cell_communication: 7; cell_segmentation: 6; quality_control: 6; svg_detection: 5 | requires_reference_scrna: 7; requires_prior_network: 6; requires_batch_labels: 5; requires_cancer_context: 4; requires_genomic_positions: 2 |
| `multi_slice_with_batch` | 96 | 44 | 52 | 43 | spatial_domain_detection: 20; quality_control: 6; batch_correction: 5; svg_detection: 5; deconvolution: 2 | requires_image: 15; requires_he_image: 11; requires_histology_tiles: 10; requires_cell_type_labels: 9; requires_reference_scrna: 7 |
| `cancer_with_genomic_positions` | 101 | 45 | 56 | 38 | spatial_domain_detection: 20; cell_communication: 7; quality_control: 6; svg_detection: 5; deconvolution: 2 | requires_image: 15; requires_he_image: 11; requires_histology_tiles: 10; requires_reference_scrna: 7; requires_prior_network: 6 |
| `expression_without_spatial_coordinates` | 63 | 11 | 52 | 76 | quality_control: 6; deconvolution: 2; enrichment_analysis: 2; imputation: 1 | requires_spatial_coordinates: 37; requires_image: 15; requires_he_image: 11; requires_histology_tiles: 10; requires_cell_type_labels: 9 |

## Interpretation

- Spatial expression profiles should keep SDD/SVG candidates while blocking image, reference, velocity, CNV, WSI/FM, and prior-network tools when inputs are missing.
- Profiles without spatial coordinates should block spatial structure tools as primary candidates.
- `input-eligible` only means no hard input requirement failed. `auto-eligible` additionally excludes manual-review, supporting, and infrastructure tools.
- This dry-run validates hard-filter coverage only; scoring, LLM review, trial execution, and result arbitration are later stages.

## JSON Detail

```json
[
  {
    "profile": {
      "name": "visium_expression_no_image_no_reference",
      "has_spatial_coordinates": true,
      "has_expression_matrix": true,
      "has_image": false,
      "has_he_image": false,
      "has_reference_scrna": false,
      "has_cell_type_labels": false,
      "has_batch_labels": false,
      "has_multi_slice": false,
      "has_molecule_coordinates": false,
      "has_cancer_context": false,
      "has_velocity_layers": false,
      "has_prior_network": false,
      "has_genomic_positions": false,
      "has_histology_tiles": false
    },
    "summary": {
      "total_tools": 139,
      "eligible_tools": 89,
      "auto_eligible_tools": 37,
      "manual_review_or_supporting_eligible_tools": 52,
      "blocked_tools": 50,
      "eligible_by_category": {
        "core_framework": 4,
        "deconvolution": 2,
        "deep_learning": 4,
        "enrichment_analysis": 2,
        "imputation": 1,
        "knowledge_database": 2,
        "literature_search": 2,
        "multi_omics": 1,
        "quality_control": 6,
        "rest_api": 31,
        "spatial_domain_detection": 20,
        "spatial_statistics": 1,
        "svg_detection": 5,
        "trajectory_analysis": 4,
        "visualization": 4
      },
      "auto_eligible_by_category": {
        "deconvolution": 2,
        "enrichment_analysis": 2,
        "imputation": 1,
        "quality_control": 6,
        "spatial_domain_detection": 20,
        "spatial_statistics": 1,
        "svg_detection": 5
      }
    },
    "manual_review_eligible_by_category": {
      "core_framework": 4,
      "deep_learning": 4,
      "knowledge_database": 2,
      "literature_search": 2,
      "multi_omics": 1,
      "rest_api": 31,
      "trajectory_analysis": 4,
      "visualization": 4
    },
    "blocked_by_requirement": {
      "requires_batch_labels": 5,
      "requires_cancer_context": 4,
      "requires_cell_type_labels": 9,
      "requires_genomic_positions": 2,
      "requires_he_image": 11,
      "requires_histology_tiles": 10,
      "requires_image": 15,
      "requires_molecule_coordinates": 2,
      "requires_multi_slice": 2,
      "requires_prior_network": 6,
      "requires_reference_scrna": 7,
      "requires_velocity_layers": 1
    },
    "blocked_tools": [
      {
        "tool_id": "baysor",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_molecule_coordinates"
        ]
      },
      {
        "tool_id": "bbknn",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "bento",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "card",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "cell2location",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "cellchat",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "celloracle",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "cellphonedb",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "cellpose",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "celltypist",
        "registry_category": "cell_type_annotation",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "commot",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "copykat",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context"
        ]
      },
      {
        "tool_id": "cytospace",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "decoupler",
        "registry_category": "regulatory_analysis",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "deeplinc",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "dictys",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "fm_conch_v1_5",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_h_optimus_0",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_hibou_l",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_lazyslide",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_loki",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_plip",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_titan",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_uni2h",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_virchow2",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "harmonypy",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "infercnvpy",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cell_type_labels",
          "requires_cancer_context",
          "requires_genomic_positions"
        ]
      },
      {
        "tool_id": "instanseg",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "instant",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "liana",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "mesmer",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "mistyr",
        "registry_category": "spatial_interaction",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "nichenetr",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "numbat",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context",
          "requires_genomic_positions"
        ]
      },
      {
        "tool_id": "paste_bio",
        "registry_category": "spatial_alignment",
        "reasons": [
          "requires_multi_slice"
        ]
      },
      {
        "tool_id": "proseg",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_molecule_coordinates"
        ]
      },
      {
        "tool_id": "pyscenic",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "rctd",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "rliger",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "scanorama",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "scenicplus",
        "registry_category": "regulatory_analysis",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "scevan",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context"
        ]
      },
      {
        "tool_id": "scvelo",
        "registry_category": "trajectory_analysis",
        "reasons": [
          "requires_velocity_layers"
        ]
      },
      {
        "tool_id": "singler",
        "registry_category": "cell_type_annotation",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "spagcn",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_image",
          "requires_he_image"
        ]
      },
      {
        "tool_id": "spatialdm",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "stalign",
        "registry_category": "spatial_alignment",
        "reasons": [
          "requires_multi_slice"
        ]
      },
      {
        "tool_id": "staligner",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "stardist",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "tangram",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      }
    ],
    "eligible_tools": [
      {
        "tool_id": "anndata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_10x_datasets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_allen",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_biorxiv",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellmarker_v2",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellxgene_census",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ensembl",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_europepmc",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_gtex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hca",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hpa",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_kegg",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ols",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_omim",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_open_targets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_openalex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_panglaodb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pubchem",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_reactome",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scatlas",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scea",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_sctype",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_single_cell_portal",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_spatialdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_stellaris",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_string",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tabula",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcga",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcia",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_uniprot",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_wikipathways",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "banksy",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayesspace",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayestme",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "biopython",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "ccst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellbender",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellcharter",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellnest",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellrank",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "clusterprofiler",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "const",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "deepst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "dropletutils",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ficture",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "giotto",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "graphst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "gseapy",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "hotspotsc",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mender",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "monocle3",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "muon",
        "registry_category": "multi_omics",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "mygene",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "napari",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "nicheformer",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "nichepca",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "novae",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "omnipath",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "precast",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scanpy",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scdblfinder",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scfates",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scrublet",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scvi_tools",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sedr",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "semanticscholar",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "sepal",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "singlecelltk",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "slingshot",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "somde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sopa",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "soupx",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacedeconv",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spaceflow",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spage",
        "registry_category": "imputation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spark",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialdata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata_plot",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialpca",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "squidpy",
        "registry_category": "spatial_statistics",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stagate",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stdeconvolve",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stlearn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "adept",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bass",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialmgcn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacel",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      }
    ],
    "auto_eligible_tools": [
      {
        "tool_id": "banksy",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayesspace",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayestme",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ccst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellbender",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "clusterprofiler",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "const",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "deepst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "dropletutils",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "graphst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "gseapy",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "hotspotsc",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mender",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "nicheformer",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "novae",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "precast",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scdblfinder",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scrublet",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sedr",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sepal",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "singlecelltk",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "somde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "soupx",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacedeconv",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spaceflow",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spage",
        "registry_category": "imputation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spark",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialpca",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "squidpy",
        "registry_category": "spatial_statistics",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stagate",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stdeconvolve",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stlearn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "adept",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bass",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialmgcn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacel",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      }
    ],
    "manual_review_or_supporting_eligible_tools": [
      {
        "tool_id": "anndata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_10x_datasets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_allen",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_biorxiv",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellmarker_v2",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellxgene_census",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ensembl",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_europepmc",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_gtex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hca",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hpa",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_kegg",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ols",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_omim",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_open_targets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_openalex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_panglaodb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pubchem",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_reactome",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scatlas",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scea",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_sctype",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_single_cell_portal",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_spatialdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_stellaris",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_string",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tabula",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcga",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcia",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_uniprot",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_wikipathways",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "biopython",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "cellcharter",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellnest",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellrank",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ficture",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "giotto",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "monocle3",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "muon",
        "registry_category": "multi_omics",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "mygene",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "napari",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "nichepca",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "omnipath",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scanpy",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scfates",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scvi_tools",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "semanticscholar",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "slingshot",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sopa",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata_plot",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      }
    ]
  },
  {
    "profile": {
      "name": "xenium_with_image_and_cells",
      "has_spatial_coordinates": true,
      "has_expression_matrix": true,
      "has_image": true,
      "has_he_image": true,
      "has_reference_scrna": false,
      "has_cell_type_labels": true,
      "has_batch_labels": false,
      "has_multi_slice": false,
      "has_molecule_coordinates": true,
      "has_cancer_context": false,
      "has_velocity_layers": false,
      "has_prior_network": false,
      "has_genomic_positions": false,
      "has_histology_tiles": true
    },
    "summary": {
      "total_tools": 139,
      "eligible_tools": 114,
      "auto_eligible_tools": 52,
      "manual_review_or_supporting_eligible_tools": 62,
      "blocked_tools": 25,
      "eligible_by_category": {
        "cell_communication": 7,
        "cell_segmentation": 6,
        "core_framework": 4,
        "deconvolution": 2,
        "deep_learning": 4,
        "enrichment_analysis": 2,
        "imputation": 1,
        "knowledge_database": 2,
        "literature_search": 2,
        "multi_omics": 1,
        "quality_control": 6,
        "rest_api": 31,
        "spatial_domain_detection": 21,
        "spatial_interaction": 1,
        "spatial_statistics": 1,
        "svg_detection": 5,
        "trajectory_analysis": 4,
        "visualization": 4,
        "wsi_analysis": 10
      },
      "auto_eligible_by_category": {
        "cell_communication": 7,
        "cell_segmentation": 6,
        "deconvolution": 2,
        "enrichment_analysis": 2,
        "imputation": 1,
        "quality_control": 6,
        "spatial_domain_detection": 21,
        "spatial_interaction": 1,
        "spatial_statistics": 1,
        "svg_detection": 5
      }
    },
    "manual_review_eligible_by_category": {
      "core_framework": 4,
      "deep_learning": 4,
      "knowledge_database": 2,
      "literature_search": 2,
      "multi_omics": 1,
      "rest_api": 31,
      "trajectory_analysis": 4,
      "visualization": 4,
      "wsi_analysis": 10
    },
    "blocked_by_requirement": {
      "requires_batch_labels": 5,
      "requires_cancer_context": 4,
      "requires_genomic_positions": 2,
      "requires_multi_slice": 2,
      "requires_prior_network": 6,
      "requires_reference_scrna": 7,
      "requires_velocity_layers": 1
    },
    "blocked_tools": [
      {
        "tool_id": "bbknn",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "card",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "cell2location",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "celloracle",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "celltypist",
        "registry_category": "cell_type_annotation",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "copykat",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context"
        ]
      },
      {
        "tool_id": "cytospace",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "decoupler",
        "registry_category": "regulatory_analysis",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "deeplinc",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "dictys",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "harmonypy",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "infercnvpy",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context",
          "requires_genomic_positions"
        ]
      },
      {
        "tool_id": "numbat",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context",
          "requires_genomic_positions"
        ]
      },
      {
        "tool_id": "paste_bio",
        "registry_category": "spatial_alignment",
        "reasons": [
          "requires_multi_slice"
        ]
      },
      {
        "tool_id": "pyscenic",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "rctd",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "rliger",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "scanorama",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "scenicplus",
        "registry_category": "regulatory_analysis",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "scevan",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context"
        ]
      },
      {
        "tool_id": "scvelo",
        "registry_category": "trajectory_analysis",
        "reasons": [
          "requires_velocity_layers"
        ]
      },
      {
        "tool_id": "singler",
        "registry_category": "cell_type_annotation",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "stalign",
        "registry_category": "spatial_alignment",
        "reasons": [
          "requires_multi_slice"
        ]
      },
      {
        "tool_id": "staligner",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "tangram",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      }
    ],
    "eligible_tools": [
      {
        "tool_id": "anndata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_10x_datasets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_allen",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_biorxiv",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellmarker_v2",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellxgene_census",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ensembl",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_europepmc",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_gtex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hca",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hpa",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_kegg",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ols",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_omim",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_open_targets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_openalex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_panglaodb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pubchem",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_reactome",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scatlas",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scea",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_sctype",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_single_cell_portal",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_spatialdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_stellaris",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_string",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tabula",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcga",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcia",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_uniprot",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_wikipathways",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "banksy",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayesspace",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayestme",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "baysor",
        "registry_category": "cell_segmentation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bento",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "biopython",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "ccst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellbender",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellcharter",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellchat",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellnest",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellphonedb",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellpose",
        "registry_category": "cell_segmentation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellrank",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "clusterprofiler",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "commot",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "const",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "deepst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "dropletutils",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ficture",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_conch_v1_5",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_h_optimus_0",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_hibou_l",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_lazyslide",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_loki",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_plip",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_titan",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_uni2h",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_virchow2",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "giotto",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "graphst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "gseapy",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "hotspotsc",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "instanseg",
        "registry_category": "cell_segmentation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "instant",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "liana",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mender",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mesmer",
        "registry_category": "cell_segmentation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mistyr",
        "registry_category": "spatial_interaction",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "monocle3",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "muon",
        "registry_category": "multi_omics",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "mygene",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "napari",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "nicheformer",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "nichenetr",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "nichepca",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "novae",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "omnipath",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "precast",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "proseg",
        "registry_category": "cell_segmentation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scanpy",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scdblfinder",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scfates",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scrublet",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scvi_tools",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sedr",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "semanticscholar",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "sepal",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "singlecelltk",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "slingshot",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "somde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sopa",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "soupx",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacedeconv",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spaceflow",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spagcn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spage",
        "registry_category": "imputation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spark",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialdata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata_plot",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialdm",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialpca",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "squidpy",
        "registry_category": "spatial_statistics",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stagate",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stardist",
        "registry_category": "cell_segmentation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stdeconvolve",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stlearn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "adept",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bass",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialmgcn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacel",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      }
    ],
    "auto_eligible_tools": [
      {
        "tool_id": "banksy",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayesspace",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayestme",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "baysor",
        "registry_category": "cell_segmentation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ccst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellbender",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellchat",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellphonedb",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellpose",
        "registry_category": "cell_segmentation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "clusterprofiler",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "commot",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "const",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "deepst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "dropletutils",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "graphst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "gseapy",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "hotspotsc",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "instanseg",
        "registry_category": "cell_segmentation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "instant",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "liana",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mender",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mesmer",
        "registry_category": "cell_segmentation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mistyr",
        "registry_category": "spatial_interaction",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "nicheformer",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "nichenetr",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "novae",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "precast",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "proseg",
        "registry_category": "cell_segmentation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scdblfinder",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scrublet",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sedr",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sepal",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "singlecelltk",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "somde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "soupx",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacedeconv",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spaceflow",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spagcn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spage",
        "registry_category": "imputation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spark",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialdm",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialpca",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "squidpy",
        "registry_category": "spatial_statistics",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stagate",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stardist",
        "registry_category": "cell_segmentation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stdeconvolve",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stlearn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "adept",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bass",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialmgcn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacel",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      }
    ],
    "manual_review_or_supporting_eligible_tools": [
      {
        "tool_id": "anndata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_10x_datasets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_allen",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_biorxiv",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellmarker_v2",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellxgene_census",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ensembl",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_europepmc",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_gtex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hca",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hpa",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_kegg",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ols",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_omim",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_open_targets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_openalex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_panglaodb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pubchem",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_reactome",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scatlas",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scea",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_sctype",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_single_cell_portal",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_spatialdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_stellaris",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_string",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tabula",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcga",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcia",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_uniprot",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_wikipathways",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "bento",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "biopython",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "cellcharter",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellnest",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellrank",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ficture",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_conch_v1_5",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_h_optimus_0",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_hibou_l",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_lazyslide",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_loki",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_plip",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_titan",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_uni2h",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "fm_virchow2",
        "registry_category": "wsi_analysis",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "giotto",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "monocle3",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "muon",
        "registry_category": "multi_omics",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "mygene",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "napari",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "nichepca",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "omnipath",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scanpy",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scfates",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scvi_tools",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "semanticscholar",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "slingshot",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sopa",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata_plot",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      }
    ]
  },
  {
    "profile": {
      "name": "multi_slice_with_batch",
      "has_spatial_coordinates": true,
      "has_expression_matrix": true,
      "has_image": false,
      "has_he_image": false,
      "has_reference_scrna": false,
      "has_cell_type_labels": false,
      "has_batch_labels": true,
      "has_multi_slice": true,
      "has_molecule_coordinates": false,
      "has_cancer_context": false,
      "has_velocity_layers": false,
      "has_prior_network": false,
      "has_genomic_positions": false,
      "has_histology_tiles": false
    },
    "summary": {
      "total_tools": 139,
      "eligible_tools": 96,
      "auto_eligible_tools": 44,
      "manual_review_or_supporting_eligible_tools": 52,
      "blocked_tools": 43,
      "eligible_by_category": {
        "batch_correction": 5,
        "core_framework": 4,
        "deconvolution": 2,
        "deep_learning": 4,
        "enrichment_analysis": 2,
        "imputation": 1,
        "knowledge_database": 2,
        "literature_search": 2,
        "multi_omics": 1,
        "quality_control": 6,
        "rest_api": 31,
        "spatial_alignment": 2,
        "spatial_domain_detection": 20,
        "spatial_statistics": 1,
        "svg_detection": 5,
        "trajectory_analysis": 4,
        "visualization": 4
      },
      "auto_eligible_by_category": {
        "batch_correction": 5,
        "deconvolution": 2,
        "enrichment_analysis": 2,
        "imputation": 1,
        "quality_control": 6,
        "spatial_alignment": 2,
        "spatial_domain_detection": 20,
        "spatial_statistics": 1,
        "svg_detection": 5
      }
    },
    "manual_review_eligible_by_category": {
      "core_framework": 4,
      "deep_learning": 4,
      "knowledge_database": 2,
      "literature_search": 2,
      "multi_omics": 1,
      "rest_api": 31,
      "trajectory_analysis": 4,
      "visualization": 4
    },
    "blocked_by_requirement": {
      "requires_cancer_context": 4,
      "requires_cell_type_labels": 9,
      "requires_genomic_positions": 2,
      "requires_he_image": 11,
      "requires_histology_tiles": 10,
      "requires_image": 15,
      "requires_molecule_coordinates": 2,
      "requires_prior_network": 6,
      "requires_reference_scrna": 7,
      "requires_velocity_layers": 1
    },
    "blocked_tools": [
      {
        "tool_id": "baysor",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_molecule_coordinates"
        ]
      },
      {
        "tool_id": "bento",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "card",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "cell2location",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "cellchat",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "celloracle",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "cellphonedb",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "cellpose",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "celltypist",
        "registry_category": "cell_type_annotation",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "commot",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "copykat",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context"
        ]
      },
      {
        "tool_id": "cytospace",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "decoupler",
        "registry_category": "regulatory_analysis",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "deeplinc",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "dictys",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "fm_conch_v1_5",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_h_optimus_0",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_hibou_l",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_lazyslide",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_loki",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_plip",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_titan",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_uni2h",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_virchow2",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "infercnvpy",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cell_type_labels",
          "requires_cancer_context",
          "requires_genomic_positions"
        ]
      },
      {
        "tool_id": "instanseg",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "instant",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "liana",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "mesmer",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "mistyr",
        "registry_category": "spatial_interaction",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "nichenetr",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "numbat",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context",
          "requires_genomic_positions"
        ]
      },
      {
        "tool_id": "proseg",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_molecule_coordinates"
        ]
      },
      {
        "tool_id": "pyscenic",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "rctd",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "scenicplus",
        "registry_category": "regulatory_analysis",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "scevan",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context"
        ]
      },
      {
        "tool_id": "scvelo",
        "registry_category": "trajectory_analysis",
        "reasons": [
          "requires_velocity_layers"
        ]
      },
      {
        "tool_id": "singler",
        "registry_category": "cell_type_annotation",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "spagcn",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_image",
          "requires_he_image"
        ]
      },
      {
        "tool_id": "spatialdm",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "stardist",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "tangram",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      }
    ],
    "eligible_tools": [
      {
        "tool_id": "anndata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_10x_datasets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_allen",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_biorxiv",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellmarker_v2",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellxgene_census",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ensembl",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_europepmc",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_gtex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hca",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hpa",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_kegg",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ols",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_omim",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_open_targets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_openalex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_panglaodb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pubchem",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_reactome",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scatlas",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scea",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_sctype",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_single_cell_portal",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_spatialdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_stellaris",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_string",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tabula",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcga",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcia",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_uniprot",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_wikipathways",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "banksy",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayesspace",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayestme",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bbknn",
        "registry_category": "batch_correction",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "biopython",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "ccst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellbender",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellcharter",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellnest",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellrank",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "clusterprofiler",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "const",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "deepst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "dropletutils",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ficture",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "giotto",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "graphst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "gseapy",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "harmonypy",
        "registry_category": "batch_correction",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "hotspotsc",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mender",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "monocle3",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "muon",
        "registry_category": "multi_omics",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "mygene",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "napari",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "nicheformer",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "nichepca",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "novae",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "omnipath",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "paste_bio",
        "registry_category": "spatial_alignment",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "precast",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "rliger",
        "registry_category": "batch_correction",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scanorama",
        "registry_category": "batch_correction",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scanpy",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scdblfinder",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scfates",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scrublet",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scvi_tools",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sedr",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "semanticscholar",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "sepal",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "singlecelltk",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "slingshot",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "somde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sopa",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "soupx",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacedeconv",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spaceflow",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spage",
        "registry_category": "imputation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spark",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialdata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata_plot",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialpca",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "squidpy",
        "registry_category": "spatial_statistics",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stagate",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stalign",
        "registry_category": "spatial_alignment",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "staligner",
        "registry_category": "batch_correction",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stdeconvolve",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stlearn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "adept",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bass",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialmgcn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacel",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      }
    ],
    "auto_eligible_tools": [
      {
        "tool_id": "banksy",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayesspace",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayestme",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bbknn",
        "registry_category": "batch_correction",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ccst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellbender",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "clusterprofiler",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "const",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "deepst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "dropletutils",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "graphst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "gseapy",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "harmonypy",
        "registry_category": "batch_correction",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "hotspotsc",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mender",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "nicheformer",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "novae",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "paste_bio",
        "registry_category": "spatial_alignment",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "precast",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "rliger",
        "registry_category": "batch_correction",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scanorama",
        "registry_category": "batch_correction",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scdblfinder",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scrublet",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sedr",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sepal",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "singlecelltk",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "somde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "soupx",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacedeconv",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spaceflow",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spage",
        "registry_category": "imputation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spark",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialpca",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "squidpy",
        "registry_category": "spatial_statistics",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stagate",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stalign",
        "registry_category": "spatial_alignment",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "staligner",
        "registry_category": "batch_correction",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stdeconvolve",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stlearn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "adept",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bass",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialmgcn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacel",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      }
    ],
    "manual_review_or_supporting_eligible_tools": [
      {
        "tool_id": "anndata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_10x_datasets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_allen",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_biorxiv",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellmarker_v2",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellxgene_census",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ensembl",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_europepmc",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_gtex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hca",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hpa",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_kegg",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ols",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_omim",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_open_targets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_openalex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_panglaodb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pubchem",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_reactome",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scatlas",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scea",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_sctype",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_single_cell_portal",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_spatialdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_stellaris",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_string",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tabula",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcga",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcia",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_uniprot",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_wikipathways",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "biopython",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "cellcharter",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellnest",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellrank",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ficture",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "giotto",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "monocle3",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "muon",
        "registry_category": "multi_omics",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "mygene",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "napari",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "nichepca",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "omnipath",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scanpy",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scfates",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scvi_tools",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "semanticscholar",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "slingshot",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sopa",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata_plot",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      }
    ]
  },
  {
    "profile": {
      "name": "cancer_with_genomic_positions",
      "has_spatial_coordinates": true,
      "has_expression_matrix": true,
      "has_image": false,
      "has_he_image": false,
      "has_reference_scrna": false,
      "has_cell_type_labels": true,
      "has_batch_labels": false,
      "has_multi_slice": false,
      "has_molecule_coordinates": false,
      "has_cancer_context": true,
      "has_velocity_layers": false,
      "has_prior_network": false,
      "has_genomic_positions": true,
      "has_histology_tiles": false
    },
    "summary": {
      "total_tools": 139,
      "eligible_tools": 101,
      "auto_eligible_tools": 45,
      "manual_review_or_supporting_eligible_tools": 56,
      "blocked_tools": 38,
      "eligible_by_category": {
        "cell_communication": 7,
        "cnv_analysis": 4,
        "core_framework": 4,
        "deconvolution": 2,
        "deep_learning": 4,
        "enrichment_analysis": 2,
        "imputation": 1,
        "knowledge_database": 2,
        "literature_search": 2,
        "multi_omics": 1,
        "quality_control": 6,
        "rest_api": 31,
        "spatial_domain_detection": 20,
        "spatial_interaction": 1,
        "spatial_statistics": 1,
        "svg_detection": 5,
        "trajectory_analysis": 4,
        "visualization": 4
      },
      "auto_eligible_by_category": {
        "cell_communication": 7,
        "deconvolution": 2,
        "enrichment_analysis": 2,
        "imputation": 1,
        "quality_control": 6,
        "spatial_domain_detection": 20,
        "spatial_interaction": 1,
        "spatial_statistics": 1,
        "svg_detection": 5
      }
    },
    "manual_review_eligible_by_category": {
      "cnv_analysis": 4,
      "core_framework": 4,
      "deep_learning": 4,
      "knowledge_database": 2,
      "literature_search": 2,
      "multi_omics": 1,
      "rest_api": 31,
      "trajectory_analysis": 4,
      "visualization": 4
    },
    "blocked_by_requirement": {
      "requires_batch_labels": 5,
      "requires_he_image": 11,
      "requires_histology_tiles": 10,
      "requires_image": 15,
      "requires_molecule_coordinates": 2,
      "requires_multi_slice": 2,
      "requires_prior_network": 6,
      "requires_reference_scrna": 7,
      "requires_velocity_layers": 1
    },
    "blocked_tools": [
      {
        "tool_id": "baysor",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_molecule_coordinates"
        ]
      },
      {
        "tool_id": "bbknn",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "bento",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "card",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "cell2location",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "celloracle",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "cellpose",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "celltypist",
        "registry_category": "cell_type_annotation",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "cytospace",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "decoupler",
        "registry_category": "regulatory_analysis",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "deeplinc",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "dictys",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "fm_conch_v1_5",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_h_optimus_0",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_hibou_l",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_lazyslide",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_loki",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_plip",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_titan",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_uni2h",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_virchow2",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "harmonypy",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "instanseg",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "mesmer",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "paste_bio",
        "registry_category": "spatial_alignment",
        "reasons": [
          "requires_multi_slice"
        ]
      },
      {
        "tool_id": "proseg",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_molecule_coordinates"
        ]
      },
      {
        "tool_id": "pyscenic",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "rctd",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "rliger",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "scanorama",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "scenicplus",
        "registry_category": "regulatory_analysis",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "scvelo",
        "registry_category": "trajectory_analysis",
        "reasons": [
          "requires_velocity_layers"
        ]
      },
      {
        "tool_id": "singler",
        "registry_category": "cell_type_annotation",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "spagcn",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_image",
          "requires_he_image"
        ]
      },
      {
        "tool_id": "stalign",
        "registry_category": "spatial_alignment",
        "reasons": [
          "requires_multi_slice"
        ]
      },
      {
        "tool_id": "staligner",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "stardist",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "tangram",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      }
    ],
    "eligible_tools": [
      {
        "tool_id": "anndata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_10x_datasets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_allen",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_biorxiv",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellmarker_v2",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellxgene_census",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ensembl",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_europepmc",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_gtex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hca",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hpa",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_kegg",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ols",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_omim",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_open_targets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_openalex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_panglaodb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pubchem",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_reactome",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scatlas",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scea",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_sctype",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_single_cell_portal",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_spatialdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_stellaris",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_string",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tabula",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcga",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcia",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_uniprot",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_wikipathways",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "banksy",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayesspace",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayestme",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "biopython",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "ccst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellbender",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellcharter",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellchat",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellnest",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellphonedb",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellrank",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "clusterprofiler",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "commot",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "const",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "copykat",
        "registry_category": "cnv_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "deepst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "dropletutils",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ficture",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "giotto",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "graphst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "gseapy",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "hotspotsc",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "infercnvpy",
        "registry_category": "cnv_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "instant",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "liana",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mender",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mistyr",
        "registry_category": "spatial_interaction",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "monocle3",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "muon",
        "registry_category": "multi_omics",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "mygene",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "napari",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "nicheformer",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "nichenetr",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "nichepca",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "novae",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "numbat",
        "registry_category": "cnv_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "omnipath",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "precast",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scanpy",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scdblfinder",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scevan",
        "registry_category": "cnv_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scfates",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scrublet",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scvi_tools",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sedr",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "semanticscholar",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "sepal",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "singlecelltk",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "slingshot",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "somde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sopa",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "soupx",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacedeconv",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spaceflow",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spage",
        "registry_category": "imputation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spark",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialdata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata_plot",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialdm",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialpca",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "squidpy",
        "registry_category": "spatial_statistics",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stagate",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stdeconvolve",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stlearn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "adept",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bass",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialmgcn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacel",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      }
    ],
    "auto_eligible_tools": [
      {
        "tool_id": "banksy",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayesspace",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bayestme",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ccst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellbender",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellchat",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellphonedb",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "clusterprofiler",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "commot",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "const",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "deepst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "dropletutils",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "graphst",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "gseapy",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "hotspotsc",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "instant",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "liana",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mender",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "mistyr",
        "registry_category": "spatial_interaction",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "nicheformer",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "nichenetr",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "novae",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "precast",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scdblfinder",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scrublet",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sedr",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sepal",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "singlecelltk",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "somde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "soupx",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacedeconv",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spaceflow",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spage",
        "registry_category": "imputation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spark",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialde",
        "registry_category": "svg_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialdm",
        "registry_category": "cell_communication",
        "selection_role": "primary_or_proxy_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialpca",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "squidpy",
        "registry_category": "spatial_statistics",
        "selection_role": "primary_or_supporting",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stagate",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stdeconvolve",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stlearn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "adept",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "bass",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialmgcn",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacel",
        "registry_category": "spatial_domain_detection",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      }
    ],
    "manual_review_or_supporting_eligible_tools": [
      {
        "tool_id": "anndata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_10x_datasets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_allen",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_biorxiv",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellmarker_v2",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellxgene_census",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ensembl",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_europepmc",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_gtex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hca",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hpa",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_kegg",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ols",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_omim",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_open_targets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_openalex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_panglaodb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pubchem",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_reactome",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scatlas",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scea",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_sctype",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_single_cell_portal",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_spatialdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_stellaris",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_string",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tabula",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcga",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcia",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_uniprot",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_wikipathways",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "biopython",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "cellcharter",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellnest",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellrank",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "copykat",
        "registry_category": "cnv_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ficture",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "giotto",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "infercnvpy",
        "registry_category": "cnv_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "monocle3",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "muon",
        "registry_category": "multi_omics",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "mygene",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "napari",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "nichepca",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "numbat",
        "registry_category": "cnv_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "omnipath",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scanpy",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scevan",
        "registry_category": "cnv_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scfates",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scvi_tools",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "semanticscholar",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "slingshot",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sopa",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata_plot",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      }
    ]
  },
  {
    "profile": {
      "name": "expression_without_spatial_coordinates",
      "has_spatial_coordinates": false,
      "has_expression_matrix": true,
      "has_image": false,
      "has_he_image": false,
      "has_reference_scrna": false,
      "has_cell_type_labels": false,
      "has_batch_labels": false,
      "has_multi_slice": false,
      "has_molecule_coordinates": false,
      "has_cancer_context": false,
      "has_velocity_layers": false,
      "has_prior_network": false,
      "has_genomic_positions": false,
      "has_histology_tiles": false
    },
    "summary": {
      "total_tools": 139,
      "eligible_tools": 63,
      "auto_eligible_tools": 11,
      "manual_review_or_supporting_eligible_tools": 52,
      "blocked_tools": 76,
      "eligible_by_category": {
        "core_framework": 4,
        "deconvolution": 2,
        "deep_learning": 4,
        "enrichment_analysis": 2,
        "imputation": 1,
        "knowledge_database": 2,
        "literature_search": 2,
        "multi_omics": 1,
        "quality_control": 6,
        "rest_api": 31,
        "trajectory_analysis": 4,
        "visualization": 4
      },
      "auto_eligible_by_category": {
        "deconvolution": 2,
        "enrichment_analysis": 2,
        "imputation": 1,
        "quality_control": 6
      }
    },
    "manual_review_eligible_by_category": {
      "core_framework": 4,
      "deep_learning": 4,
      "knowledge_database": 2,
      "literature_search": 2,
      "multi_omics": 1,
      "rest_api": 31,
      "trajectory_analysis": 4,
      "visualization": 4
    },
    "blocked_by_requirement": {
      "requires_batch_labels": 5,
      "requires_cancer_context": 4,
      "requires_cell_type_labels": 9,
      "requires_genomic_positions": 2,
      "requires_he_image": 11,
      "requires_histology_tiles": 10,
      "requires_image": 15,
      "requires_molecule_coordinates": 2,
      "requires_multi_slice": 2,
      "requires_prior_network": 6,
      "requires_reference_scrna": 7,
      "requires_spatial_coordinates": 37,
      "requires_velocity_layers": 1
    },
    "blocked_tools": [
      {
        "tool_id": "banksy",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "bayesspace",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "bayestme",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "baysor",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_molecule_coordinates"
        ]
      },
      {
        "tool_id": "bbknn",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "bento",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "card",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "ccst",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "cell2location",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "cellchat",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_spatial_coordinates",
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "celloracle",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "cellphonedb",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_spatial_coordinates",
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "cellpose",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "celltypist",
        "registry_category": "cell_type_annotation",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "commot",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_spatial_coordinates",
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "const",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "copykat",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context"
        ]
      },
      {
        "tool_id": "cytospace",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "decoupler",
        "registry_category": "regulatory_analysis",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "deeplinc",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "deepst",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "dictys",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "fm_conch_v1_5",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_h_optimus_0",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_hibou_l",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_lazyslide",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_loki",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_plip",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_titan",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_uni2h",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "fm_virchow2",
        "registry_category": "wsi_analysis",
        "reasons": [
          "requires_image",
          "requires_he_image",
          "requires_histology_tiles"
        ]
      },
      {
        "tool_id": "graphst",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "harmonypy",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "hotspotsc",
        "registry_category": "svg_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "infercnvpy",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cell_type_labels",
          "requires_cancer_context",
          "requires_genomic_positions"
        ]
      },
      {
        "tool_id": "instanseg",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "instant",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_spatial_coordinates",
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "liana",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_spatial_coordinates",
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "mender",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "mesmer",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "mistyr",
        "registry_category": "spatial_interaction",
        "reasons": [
          "requires_spatial_coordinates",
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "nicheformer",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "nichenetr",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_spatial_coordinates",
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "novae",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "numbat",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context",
          "requires_genomic_positions"
        ]
      },
      {
        "tool_id": "paste_bio",
        "registry_category": "spatial_alignment",
        "reasons": [
          "requires_spatial_coordinates",
          "requires_multi_slice"
        ]
      },
      {
        "tool_id": "precast",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "proseg",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_molecule_coordinates"
        ]
      },
      {
        "tool_id": "pyscenic",
        "registry_category": "gene_network",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "rctd",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "rliger",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "scanorama",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "scenicplus",
        "registry_category": "regulatory_analysis",
        "reasons": [
          "requires_prior_network"
        ]
      },
      {
        "tool_id": "scevan",
        "registry_category": "cnv_analysis",
        "reasons": [
          "requires_cancer_context"
        ]
      },
      {
        "tool_id": "scvelo",
        "registry_category": "trajectory_analysis",
        "reasons": [
          "requires_velocity_layers"
        ]
      },
      {
        "tool_id": "sedr",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "sepal",
        "registry_category": "svg_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "singler",
        "registry_category": "cell_type_annotation",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "somde",
        "registry_category": "svg_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "spaceflow",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "spagcn",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates",
          "requires_image",
          "requires_he_image"
        ]
      },
      {
        "tool_id": "spark",
        "registry_category": "svg_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "spatialde",
        "registry_category": "svg_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "spatialdm",
        "registry_category": "cell_communication",
        "reasons": [
          "requires_spatial_coordinates",
          "requires_cell_type_labels"
        ]
      },
      {
        "tool_id": "spatialpca",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "squidpy",
        "registry_category": "spatial_statistics",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "stagate",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "stalign",
        "registry_category": "spatial_alignment",
        "reasons": [
          "requires_spatial_coordinates",
          "requires_multi_slice"
        ]
      },
      {
        "tool_id": "staligner",
        "registry_category": "batch_correction",
        "reasons": [
          "requires_batch_labels"
        ]
      },
      {
        "tool_id": "stardist",
        "registry_category": "cell_segmentation",
        "reasons": [
          "requires_image"
        ]
      },
      {
        "tool_id": "stlearn",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "tangram",
        "registry_category": "deconvolution",
        "reasons": [
          "requires_reference_scrna"
        ]
      },
      {
        "tool_id": "adept",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "bass",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "spatialmgcn",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      },
      {
        "tool_id": "spacel",
        "registry_category": "spatial_domain_detection",
        "reasons": [
          "requires_spatial_coordinates"
        ]
      }
    ],
    "eligible_tools": [
      {
        "tool_id": "anndata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_10x_datasets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_allen",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_biorxiv",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellmarker_v2",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellxgene_census",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ensembl",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_europepmc",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_gtex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hca",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hpa",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_kegg",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ols",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_omim",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_open_targets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_openalex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_panglaodb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pubchem",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_reactome",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scatlas",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scea",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_sctype",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_single_cell_portal",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_spatialdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_stellaris",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_string",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tabula",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcga",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcia",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_uniprot",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_wikipathways",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "biopython",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "cellbender",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellcharter",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellnest",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellrank",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "clusterprofiler",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "dropletutils",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ficture",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "giotto",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "gseapy",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "monocle3",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "muon",
        "registry_category": "multi_omics",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "mygene",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "napari",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "nichepca",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "omnipath",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scanpy",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scdblfinder",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scfates",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scrublet",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scvi_tools",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "semanticscholar",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "singlecelltk",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "slingshot",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sopa",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "soupx",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacedeconv",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spage",
        "registry_category": "imputation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spatialdata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata_plot",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "stdeconvolve",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      }
    ],
    "auto_eligible_tools": [
      {
        "tool_id": "cellbender",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "clusterprofiler",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "dropletutils",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "gseapy",
        "registry_category": "enrichment_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scdblfinder",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scrublet",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "singlecelltk",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "soupx",
        "registry_category": "quality_control",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spacedeconv",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "spage",
        "registry_category": "imputation",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      },
      {
        "tool_id": "stdeconvolve",
        "registry_category": "deconvolution",
        "selection_role": "primary_executable",
        "needs_manual_review": "false",
        "supporting_tool": "false"
      }
    ],
    "manual_review_or_supporting_eligible_tools": [
      {
        "tool_id": "anndata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_10x_datasets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_allen",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_biorxiv",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellmarker_v2",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_cellxgene_census",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ensembl",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_europepmc",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_gtex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hca",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_hpa",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_kegg",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_ols",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_omim",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_open_targets",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_openalex",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_panglaodb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_pubchem",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_reactome",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scatlas",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_scea",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_sctype",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_single_cell_portal",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_spatialdb",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_stellaris",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_string",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tabula",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcga",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_tcia",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_uniprot",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "api_wikipathways",
        "registry_category": "rest_api",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "biopython",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "cellcharter",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellnest",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "cellrank",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "ficture",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "giotto",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "monocle3",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "muon",
        "registry_category": "multi_omics",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "mygene",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "napari",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "nichepca",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "omnipath",
        "registry_category": "knowledge_database",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scanpy",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "scfates",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "scvi_tools",
        "registry_category": "deep_learning",
        "selection_role": "primary_or_specialized",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "semanticscholar",
        "registry_category": "literature_search",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "slingshot",
        "registry_category": "trajectory_analysis",
        "selection_role": "primary_executable",
        "needs_manual_review": "true",
        "supporting_tool": "false"
      },
      {
        "tool_id": "sopa",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata",
        "registry_category": "core_framework",
        "selection_role": "infrastructure",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      },
      {
        "tool_id": "spatialdata_plot",
        "registry_category": "visualization",
        "selection_role": "supporting",
        "needs_manual_review": "false",
        "supporting_tool": "true"
      }
    ]
  }
]
```
