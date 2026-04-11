"""Tissue anatomical priors for VLM spatial image interpretation.

Each tissue type provides domain knowledge that helps the VLM
interpret spatial transcriptomics plots in biological context.
"""
from __future__ import annotations

TISSUE_PRIORS: dict[str, str] = {
    "DLPFC": (
        "This is a human dorsolateral prefrontal cortex (DLPFC) tissue section. "
        "Known anatomical layers from pia to white matter: "
        "Layer 1 (L1, molecular layer), Layer 2 (L2), Layer 3 (L3), "
        "Layer 4 (L4, internal granular), Layer 5 (L5, internal pyramidal), "
        "Layer 6 (L6, multiform), and White Matter (WM). "
        "Key marker genes: MOBP (WM/oligodendrocytes), PCP4 (L5), "
        "RORB (L4), RELN (L1), CUX2 (L2/3), TLE4 (L6). "
        "Spatial patterns should reflect laminar organization."
    ),
    "lymph_node": (
        "This is a human lymph node tissue section. "
        "Known structures: cortex (B cell follicles, germinal centers), "
        "paracortex (T cell zone), medulla (medullary cords and sinuses). "
        "Key markers: MS4A1/CD20 (B cells), CD3D/CD3E (T cells), "
        "BCL6 (germinal center), CXCL13 (follicular dendritic cells). "
        "Spatial patterns should reflect follicular vs interfollicular organization."
    ),
    "breast_cancer": (
        "This is a human breast cancer tissue section (Visium). "
        "Expected regions: tumor core, tumor boundary/invasive front, "
        "stroma, immune infiltration zones, normal adjacent tissue. "
        "Key markers: EPCAM (epithelial/tumor), COL1A1 (stroma), "
        "CD3D (T cells), MS4A1 (B cells), MKI67 (proliferation). "
        "Spatial patterns should reveal tumor microenvironment organization."
    ),
    "mouse_brain": (
        "This is a mouse brain tissue section. "
        "Expected regions vary by section plane but may include: "
        "cortex (layers I-VI), hippocampus (CA1, CA3, DG), "
        "thalamus, hypothalamus, striatum, corpus callosum. "
        "Key markers: Slc17a7 (excitatory neurons), Gad1/Gad2 (inhibitory), "
        "Mbp (oligodendrocytes), Aqp4 (astrocytes). "
        "Spatial patterns should reflect cytoarchitectural boundaries."
    ),
}


def get_tissue_prior(tissue_type: str) -> str:
    """Return tissue prior knowledge text for VLM prompt injection.

    Args:
        tissue_type: Tissue type name (e.g. "DLPFC", "lymph_node").

    Returns:
        Prior knowledge text. Returns generic description for unknown types.
    """
    if tissue_type in TISSUE_PRIORS:
        return TISSUE_PRIORS[tissue_type]

    return (
        "This is a spatial transcriptomics tissue section. "
        "When interpreting spatial patterns, consider: "
        "1) tissue architecture and anatomical landmarks, "
        "2) cell type spatial organization, "
        "3) boundary zones between distinct regions, "
        "4) gradient patterns of gene expression."
    )
