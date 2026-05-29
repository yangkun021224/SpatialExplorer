"""Unified runtime configuration for SpatialExplorer.

Load order (later wins):
  1. Dataclass defaults below
  2. config/runtime.yaml (project root)
  3. Environment variables (SE_* prefix + ANTHROPIC_* legacy)
  4. Explicit attribute sets on CONFIG

Access via the module-level ``CONFIG`` singleton::

    from spatial_explorer.config import CONFIG
    tries = CONFIG.retry.tool_call_max_attempts

Call :func:`reload_config` to re-read the YAML and env in a running process.
"""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

try:
    import yaml
    _HAS_YAML = True
except ImportError:
    _HAS_YAML = False

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


# ─────────────────────────── dataclasses ────────────────────────────
@dataclass
class APIConfig:
    """Claude API connection — secrets come from env, not this file."""
    base_url: str = "https://ai.flashapi.top"
    model: str = "claude-sonnet-4-6"
    timeout_sec: int = 30
    transient_retry_max: int = 2


@dataclass
class RetryConfig:
    """Retry thresholds. All knobs for fix / retry loops live here."""
    jupyter_execution_max_attempts: int = 3
    tool_call_max_attempts: int = 3
    max_fix_steps_per_run: int = 2
    max_vlm_triggered_replans_per_run: int = 1


@dataclass
class FidelityConfig:
    """Silent-tool-failure detection + retry policy."""
    detect_silent_tool_failure: bool = True
    accept_fallback_after_retry: bool = True
    detect_shadow_copies: bool = True


@dataclass
class ModeratorConfig:
    """Thresholds for the debate moderator."""
    early_stop_threshold: float = 9.0
    force_revise_threshold: float = 4.0
    vlm_conflict_min_confidence: float = 0.75


@dataclass
class ReproducibilityConfig:
    """Bless / Replay / Eval workflow knobs (see Nature Methods plan §4)."""
    # Number of independent runs blessed at deployment time. Best by score wins.
    k_bless: int = 4
    # Number of independent runs for benchmark statistics (mean ± std).
    k_eval: int = 30
    # Hard cap on concurrent runs regardless of resource availability. The
    # actual K used is min(K_target, K_by_gpu, K_by_ram, max_parallel).
    max_parallel: int = 4
    # GPU memory budget (GB) reserved per concurrent run when computing K_by_gpu.
    gpu_mem_per_run_gb: float = 6.0
    # RAM budget (GB) reserved per concurrent run when computing K_by_ram.
    ram_per_run_gb: float = 10.0
    # Golden expires after this many days (gate E). 0 = never expire.
    golden_max_age_days: int = 180
    # Strict mode default for replay. False = ``--allow-regenerate`` available.
    replay_strict_default: bool = True
    # Pre-registered scoring weights. CHANGING THESE AFTER PRE-REGISTRATION
    # (2026-06-30) MUST BE DOCUMENTED IN THE PAPER'S METHODS SECTION.
    score_weight_ari: float = 0.50
    score_weight_nmi: float = 0.20
    score_weight_real_tool: float = 0.15
    score_weight_fix_count: float = 0.10
    score_weight_step_completion: float = 0.05


@dataclass
class RuntimeConfig:
    api: APIConfig = field(default_factory=APIConfig)
    retry: RetryConfig = field(default_factory=RetryConfig)
    fidelity: FidelityConfig = field(default_factory=FidelityConfig)
    moderator: ModeratorConfig = field(default_factory=ModeratorConfig)
    reproducibility: ReproducibilityConfig = field(default_factory=ReproducibilityConfig)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ─────────────────────────── loader ────────────────────────────
def _apply_yaml(cfg: RuntimeConfig, data: dict[str, Any]) -> None:
    for section_name, section_data in (data or {}).items():
        if not isinstance(section_data, dict):
            continue
        section = getattr(cfg, section_name, None)
        if section is None:
            continue
        for k, v in section_data.items():
            if hasattr(section, k):
                setattr(section, k, v)


def _env_str(key: str, default: str) -> str:
    v = os.environ.get(key)
    return v if v is not None and v != "" else default


def _env_int(key: str, default: int) -> int:
    v = os.environ.get(key)
    if v is None or v == "":
        return default
    try:
        return int(v)
    except ValueError:
        return default


def _env_bool(key: str, default: bool) -> bool:
    v = os.environ.get(key)
    if v is None or v == "":
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


def _env_float(key: str, default: float) -> float:
    v = os.environ.get(key)
    if v is None or v == "":
        return default
    try:
        return float(v)
    except ValueError:
        return default


def load_config(yaml_path: Path | None = None) -> RuntimeConfig:
    cfg = RuntimeConfig()

    # 2. YAML
    yp = yaml_path if yaml_path else PROJECT_ROOT / "config" / "runtime.yaml"
    if _HAS_YAML and yp.exists():
        try:
            data = yaml.safe_load(yp.read_text(encoding="utf-8")) or {}
            _apply_yaml(cfg, data)
        except Exception as e:
            print(f"[config] failed to load {yp}: {type(e).__name__}: {e}")

    # 3. env overrides
    cfg.api.base_url = _env_str("ANTHROPIC_BASE_URL", cfg.api.base_url)
    cfg.api.model = _env_str("ANTHROPIC_MODEL", cfg.api.model)
    cfg.api.timeout_sec = _env_int("SE_API_TIMEOUT", cfg.api.timeout_sec)
    cfg.api.transient_retry_max = _env_int(
        "SE_API_TRANSIENT_RETRY", cfg.api.transient_retry_max,
    )

    cfg.retry.jupyter_execution_max_attempts = _env_int(
        "SE_JUPYTER_RETRY_MAX", cfg.retry.jupyter_execution_max_attempts,
    )
    cfg.retry.tool_call_max_attempts = _env_int(
        "SE_TOOL_RETRY_MAX", cfg.retry.tool_call_max_attempts,
    )
    cfg.retry.max_fix_steps_per_run = _env_int(
        "SE_MAX_FIX_STEPS", cfg.retry.max_fix_steps_per_run,
    )
    cfg.retry.max_vlm_triggered_replans_per_run = _env_int(
        "SE_MAX_VLM_REPLANS", cfg.retry.max_vlm_triggered_replans_per_run,
    )

    cfg.fidelity.detect_silent_tool_failure = _env_bool(
        "SE_DETECT_SILENT_FAILURE", cfg.fidelity.detect_silent_tool_failure,
    )
    cfg.fidelity.accept_fallback_after_retry = _env_bool(
        "SE_ACCEPT_FALLBACK", cfg.fidelity.accept_fallback_after_retry,
    )
    cfg.fidelity.detect_shadow_copies = _env_bool(
        "SE_DETECT_SHADOW_COPIES", cfg.fidelity.detect_shadow_copies,
    )

    cfg.moderator.early_stop_threshold = _env_float(
        "SE_MODERATOR_EARLY_STOP", cfg.moderator.early_stop_threshold,
    )
    cfg.moderator.force_revise_threshold = _env_float(
        "SE_MODERATOR_FORCE_REVISE", cfg.moderator.force_revise_threshold,
    )
    cfg.moderator.vlm_conflict_min_confidence = _env_float(
        "SE_VLM_CONFLICT_CONF", cfg.moderator.vlm_conflict_min_confidence,
    )

    cfg.reproducibility.k_bless = _env_int(
        "SE_K_BLESS", cfg.reproducibility.k_bless,
    )
    cfg.reproducibility.k_eval = _env_int(
        "SE_K_EVAL", cfg.reproducibility.k_eval,
    )
    cfg.reproducibility.max_parallel = _env_int(
        "SE_MAX_PARALLEL", cfg.reproducibility.max_parallel,
    )
    cfg.reproducibility.gpu_mem_per_run_gb = _env_float(
        "SE_GPU_MEM_PER_RUN", cfg.reproducibility.gpu_mem_per_run_gb,
    )
    cfg.reproducibility.ram_per_run_gb = _env_float(
        "SE_RAM_PER_RUN", cfg.reproducibility.ram_per_run_gb,
    )
    cfg.reproducibility.golden_max_age_days = _env_int(
        "SE_GOLDEN_MAX_AGE_DAYS", cfg.reproducibility.golden_max_age_days,
    )
    cfg.reproducibility.replay_strict_default = _env_bool(
        "SE_REPLAY_STRICT", cfg.reproducibility.replay_strict_default,
    )

    return cfg


# ─────────────────────────── singleton ────────────────────────────
CONFIG: RuntimeConfig = load_config()


def reload_config(yaml_path: Path | None = None) -> RuntimeConfig:
    """Re-read config/runtime.yaml + env, mutate CONFIG in place."""
    new = load_config(yaml_path)
    # Copy into existing object so long-held references stay valid
    CONFIG.api = new.api
    CONFIG.retry = new.retry
    CONFIG.fidelity = new.fidelity
    CONFIG.moderator = new.moderator
    CONFIG.reproducibility = new.reproducibility
    return CONFIG
