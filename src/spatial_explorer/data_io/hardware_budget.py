"""Hardware-aware resource budgeting for spatial transcriptomics analysis.

Detects available RAM/GPU and computes safe subsample limits for each
platform based on actual hardware capacity. Replaces hardcoded subsample
values with dynamic computation.

Usage:
    from spatial_explorer.data_io.hardware_budget import HardwareBudget

    budget = HardwareBudget.detect()
    print(budget.summary())

    # Get safe subsample_n for a dataset
    safe_n = budget.safe_subsample_n(
        n_obs=574852, n_vars=280, platform="xenium"
    )
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class HardwareBudget:
    """Detected hardware capabilities and computed resource limits."""

    total_ram_gb: float
    available_ram_gb: float
    cpu_cores: int
    gpu_name: str | None
    gpu_vram_gb: float | None

    # Computed limits
    max_cells_for_domain_detection: int
    max_cells_for_loading: int
    recommended_subsample: dict[str, int | None]  # platform → subsample_n

    def summary(self) -> str:
        lines = [
            f"[HardwareBudget] RAM: {self.total_ram_gb:.1f} GB total, "
            f"{self.available_ram_gb:.1f} GB available",
            f"[HardwareBudget] CPU: {self.cpu_cores} cores",
        ]
        if self.gpu_name:
            lines.append(
                f"[HardwareBudget] GPU: {self.gpu_name} ({self.gpu_vram_gb:.1f} GB VRAM)"
            )
        else:
            lines.append("[HardwareBudget] GPU: none detected")
        lines.append(
            f"[HardwareBudget] Max cells for domain detection: "
            f"{self.max_cells_for_domain_detection:,}"
        )
        return "\n".join(lines)

    def get_subsample_n(self, platform: str) -> int | None:
        """Get recommended subsample_n for a platform. None = no limit."""
        return self.recommended_subsample.get(platform)

    def safe_subsample_n(
        self,
        n_obs: int,
        n_vars: int,
        platform: str,
    ) -> int | None:
        """Compute safe subsample_n based on dataset size and hardware.

        Returns None if the full dataset fits safely in memory.
        Returns an int if subsampling is needed.
        """
        # Estimate memory needed for domain detection (the bottleneck)
        mem_needed_gb = _estimate_domain_detection_memory(n_obs, n_vars, platform)

        # Available budget: total RAM minus OS/overhead (reserve 4GB)
        budget_gb = self.available_ram_gb - 4.0

        if mem_needed_gb <= budget_gb:
            return None  # Full dataset fits

        # Scale down: find n_obs that fits
        # Memory scales roughly linearly with n_obs for sparse data
        # (spatial graph is O(n_obs * k_neighbors), tools are O(n_obs * embedding_dim))
        ratio = budget_gb / mem_needed_gb
        safe_n = int(n_obs * ratio * 0.8)  # 0.8 safety margin
        safe_n = max(safe_n, 5000)  # minimum useful size

        return safe_n

    @classmethod
    def detect(cls) -> "HardwareBudget":
        """Auto-detect hardware and compute resource limits."""
        total_ram_gb = _get_total_ram_gb()
        available_ram_gb = _get_available_ram_gb()
        cpu_cores = os.cpu_count() or 1
        gpu_name, gpu_vram_gb = _detect_gpu()

        # Compute limits based on available RAM
        # Reserve 4GB for OS + Python overhead + Jupyter kernel
        usable_ram_gb = max(available_ram_gb - 4.0, 2.0)

        # Domain detection tools (Novae/BANKSY/GraphST) need:
        # ~100 bytes per cell for sparse adata + ~2KB per cell for embeddings
        # + ~4GB base for model weights
        # Rough formula: max_cells = (usable_ram - 4GB_model) / 2KB_per_cell
        model_overhead_gb = 4.0
        bytes_per_cell = 2048  # ~2KB per cell for embeddings + graph
        if usable_ram_gb > model_overhead_gb:
            max_cells_domain = int(
                (usable_ram_gb - model_overhead_gb) * 1e9 / bytes_per_cell
            )
        else:
            max_cells_domain = 10000

        # Loading is cheaper: ~50 bytes per cell for sparse matrix
        max_cells_loading = int(usable_ram_gb * 1e9 / 200)  # ~200 bytes/cell average

        # Per-platform recommendations
        recommended = _compute_platform_recommendations(
            max_cells_domain, total_ram_gb
        )

        return cls(
            total_ram_gb=total_ram_gb,
            available_ram_gb=available_ram_gb,
            cpu_cores=cpu_cores,
            gpu_name=gpu_name,
            gpu_vram_gb=gpu_vram_gb,
            max_cells_for_domain_detection=max_cells_domain,
            max_cells_for_loading=max_cells_loading,
            recommended_subsample=recommended,
        )


def _get_total_ram_gb() -> float:
    """Get total system RAM in GB."""
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    return kb / (1024 * 1024)
    except (OSError, ValueError):
        pass
    # Fallback: assume 16GB
    return 16.0


def _get_available_ram_gb() -> float:
    """Get available (free + reclaimable) RAM in GB."""
    try:
        with open("/proc/meminfo") as f:
            mem_available = None
            mem_free = None
            buffers = 0
            cached = 0
            for line in f:
                if line.startswith("MemAvailable:"):
                    mem_available = int(line.split()[1])
                elif line.startswith("MemFree:"):
                    mem_free = int(line.split()[1])
                elif line.startswith("Buffers:"):
                    buffers = int(line.split()[1])
                elif line.startswith("Cached:"):
                    cached = int(line.split()[1])
            if mem_available is not None:
                return mem_available / (1024 * 1024)
            if mem_free is not None:
                return (mem_free + buffers + cached) / (1024 * 1024)
    except (OSError, ValueError):
        pass
    return _get_total_ram_gb() * 0.8  # Assume 80% available


def _detect_gpu() -> tuple[str | None, float | None]:
    """Detect NVIDIA GPU name and VRAM."""
    try:
        import subprocess
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode == 0 and result.stdout.strip():
            parts = result.stdout.strip().split(",")
            name = parts[0].strip()
            vram_mb = float(parts[1].strip())
            return name, vram_mb / 1024
    except (FileNotFoundError, subprocess.TimeoutExpired, ValueError, IndexError):
        pass
    return None, None


def _estimate_domain_detection_memory(
    n_obs: int, n_vars: int, platform: str
) -> float:
    """Estimate peak memory (GB) for domain detection on this dataset.

    Based on empirical observations:
    - Slide-seq 53k × 23k OOM'd on 13GB (Novae + BANKSY parallel)
    - Xenium 574k × 280 succeeded on 13GB (single tool at a time)
    - DLPFC 3k × 19k uses ~2GB total

    The key insight: domain detection tools (Novae/BANKSY/GraphST/STAGATE)
    run IN PARALLEL in the same Jupyter kernel. Peak memory is the SUM of
    all tools running simultaneously, not just one.
    """
    # Base: sparse adata in memory
    density = 0.02 if n_vars > 1000 else 0.20
    nnz = int(n_obs * n_vars * density)
    sparse_gb = nnz * 12 / 1e9

    # PCA + neighbors: n_obs × 50 × 8 + spatial graph
    pca_graph_gb = n_obs * 50 * 8 / 1e9 + n_obs * 15 * 12 / 1e9

    # Tool overhead — EMPIRICALLY CALIBRATED:
    # Each deep learning tool (Novae/BANKSY/GraphST/STAGATE) needs:
    #   - Model weights + PyTorch/TF framework: ~2.5-3 GB
    #   - Per-cell embeddings: n_obs × 256 × 4 bytes
    #   - Intermediate tensors during training: ~3× the embeddings
    #   - Observed: Slide-seq 53k OOM'd at 13GB with 2 tools parallel
    # The plan typically runs 2-3 tools in parallel in one code cell.
    n_parallel_tools = 2  # typical: 2 tools in parallel
    per_tool_base_gb = 3.0  # model weights + PyTorch/TF framework overhead
    per_tool_per_cell_gb = n_obs * 256 * 4 * 3.0 / 1e9  # embeddings × 3 for intermediates
    tools_total_gb = n_parallel_tools * (per_tool_base_gb + per_tool_per_cell_gb)

    # Jupyter kernel + Python overhead
    kernel_gb = 1.5

    total = sparse_gb + pca_graph_gb + tools_total_gb + kernel_gb
    return total


def _compute_platform_recommendations(
    max_cells_domain: int, total_ram_gb: float
) -> dict[str, int | None]:
    """Compute per-platform subsample recommendations.

    Returns None for platforms that fit fully, int for those that need subsample.
    """
    recommendations: dict[str, int | None] = {}

    # Platform typical sizes
    platform_sizes = {
        "visium": 5000,        # Always fits
        "visium_hd": 60000,    # 16μm bin
        "xenium": 574000,      # IDC dataset
        "merfish": 1027000,    # Moffitt
        "slide_seq": 53000,    # Hippocampus
        "stereo_seq": 155000,  # MOSTA
        "starmap": 5000,       # MPFC / visual cortex benchmark slices
        "cosmx": 100000,       # Lung5
    }

    for platform, typical_n in platform_sizes.items():
        if typical_n <= max_cells_domain:
            recommendations[platform] = None  # No subsample needed
        else:
            # Cap at max_cells_domain with 80% safety margin
            safe = int(max_cells_domain * 0.8)
            recommendations[platform] = max(safe, 5000)

    # Special cases based on RAM tiers
    if total_ram_gb >= 64:
        # High-end server: no limits
        for p in recommendations:
            recommendations[p] = None
    elif total_ram_gb >= 32:
        # Mid-range: only limit very large datasets
        for p in ("visium", "visium_hd", "slide_seq", "stereo_seq", "cosmx"):
            recommendations[p] = None
    # else: use computed limits (13-16GB machines)

    return recommendations
