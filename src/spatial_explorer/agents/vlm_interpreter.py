"""VLMInterpreter: vision-based cross-modal validator for Phase 4 Task 4.2.

Reads PNG figures produced by a step, asks a VLM to describe what is
actually shown, and flags inconsistencies between the text finding and
the visual evidence. The returned VisualEvidence is embedded back into
the analysis notebook + result.json so downstream consumers can see
where vision and text disagree.

Design notes
------------
- Independent of InterpreterAgent (which interprets text output only).
- None-safe: if no LLM config is available or no figures are supplied,
  interpret_figures returns an empty VisualEvidence without raising.
- Uses the same litellm proxy routing as llm_utils._completion_with_retry.
- Reads prompt from prompts/vlm_interpreter.txt with placeholders:
  {step_name}, {step_goal}, {text_finding}, {figure_list}.
"""
from __future__ import annotations

import base64
import os
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Sequence


_PROMPT_FILENAME = "vlm_interpreter.txt"
_PRIORITY_KEYWORDS = ("domain", "umap", "spatial", "cluster", "embedding")
_MAX_IMAGES_DEFAULT = 3
_VALID_VERDICTS = {"MATCH", "PARTIAL", "CONFLICT", "UNCLEAR"}


@dataclass
class VisualEvidence:
    """Structured visual check of a step's figures against its text finding."""
    summary: str = ""
    observations: list[str] = field(default_factory=list)
    consistency_check: str = ""   # MATCH / PARTIAL / CONFLICT / UNCLEAR
    consistency_note: str = ""    # 1-2 sentence explanation
    confidence: float | None = None  # None = parse failed / missing; float = VLM self-reported
    figures_used: list[str] = field(default_factory=list)
    error: str = ""               # non-empty if VLM call failed

    def is_empty(self) -> bool:
        return not self.summary and not self.observations and not self.error

    def to_dict(self) -> dict:
        return asdict(self)


class VLMInterpreter:
    """Visual language model wrapper for figure-grounded consistency checks."""

    def __init__(
        self,
        model: str | None = None,
        max_images: int = _MAX_IMAGES_DEFAULT,
        prompt_path: str | Path | None = None,
        enabled: bool | None = None,
    ):
        self.model = model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
        self.max_images = max(1, int(max_images))
        self.prompt_path = Path(prompt_path) if prompt_path else self._default_prompt_path()
        if enabled is None:
            # VLM is a best-effort cross-modal check; allow opt-out via env var
            self.enabled = os.getenv("SPATIAL_EXPLORER_DISABLE_VLM", "").strip() not in {"1", "true", "yes"}
        else:
            self.enabled = bool(enabled)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def interpret_figures(
        self,
        png_paths: Sequence[str | Path],
        step_name: str = "",
        step_goal: str = "",
        text_finding: str = "",
    ) -> VisualEvidence:
        """Ask the VLM to describe up to `max_images` figures.

        Returns an empty VisualEvidence (with `.error` if appropriate) on
        any failure — never raises.
        """
        if not self.enabled:
            return VisualEvidence()

        selected = self._select_key_figures(png_paths, self.max_images)
        if not selected:
            return VisualEvidence()

        try:
            content = self._build_message_content(
                selected,
                step_name=step_name,
                step_goal=step_goal,
                text_finding=text_finding,
            )
        except Exception as e:
            return VisualEvidence(
                figures_used=[str(p) for p in selected],
                error=f"VLM prompt construction failed: {type(e).__name__}: {e}",
            )

        try:
            from spatial_explorer.agents.llm_utils import _completion_with_retry

            kwargs = dict(
                model=self.model,
                messages=[{"role": "user", "content": content}],
                max_tokens=2000,
                temperature=0,
            )
            base_url = os.getenv("ANTHROPIC_BASE_URL")
            api_key = os.getenv("ANTHROPIC_API_KEY")
            if base_url:
                kwargs["api_base"] = base_url
            if api_key:
                kwargs["api_key"] = api_key

            resp = _completion_with_retry(**kwargs)
            text = resp.choices[0].message.content or ""
        except Exception as e:
            return VisualEvidence(
                figures_used=[str(p) for p in selected],
                error=f"VLM call failed: {type(e).__name__}: {e}",
            )

        evidence = self._parse_response(text)
        evidence.figures_used = [str(p) for p in selected]
        return evidence

    # ------------------------------------------------------------------
    # Helpers — image selection / encoding / prompt
    # ------------------------------------------------------------------
    def _default_prompt_path(self) -> Path:
        return Path(__file__).resolve().parent.parent / "prompts" / _PROMPT_FILENAME

    def _load_prompt_template(self) -> str:
        try:
            return self.prompt_path.read_text(encoding="utf-8")
        except Exception:
            # Fall back to a minimal inline prompt so the pipeline still runs
            return (
                "You are a spatial transcriptomics expert reviewing figures.\n"
                "Step: {step_name}\nGoal: {step_goal}\nText finding: {text_finding}\n"
                "Figures: {figure_list}\n\n"
                "Respond with [VLM_SUMMARY], [VLM_OBSERVATIONS], "
                "[VLM_CONSISTENCY_CHECK], [VLM_CONFIDENCE] blocks."
            )

    def _select_key_figures(
        self, png_paths: Sequence[str | Path], max_n: int
    ) -> list[Path]:
        """Pick up to `max_n` PNG paths, prioritizing domain/umap/spatial names."""
        existing: list[Path] = []
        for p in png_paths or []:
            pth = Path(p)
            if pth.exists() and pth.suffix.lower() in {".png", ".jpg", ".jpeg"}:
                existing.append(pth)
        if not existing:
            return []

        def priority(p: Path) -> tuple[int, int, str]:
            name = p.name.lower()
            for rank, kw in enumerate(_PRIORITY_KEYWORDS):
                if kw in name:
                    return (0, rank, name)
            return (1, 0, name)

        ordered = sorted(existing, key=priority)
        # Deduplicate by resolved path while preserving order
        seen: set[str] = set()
        unique: list[Path] = []
        for p in ordered:
            key = str(p.resolve())
            if key in seen:
                continue
            seen.add(key)
            unique.append(p)
            if len(unique) >= max_n:
                break
        return unique

    @staticmethod
    def _encode_image_base64(path: Path) -> tuple[str, str]:
        ext = path.suffix.lower().lstrip(".")
        media_type = {"png": "image/png", "jpg": "image/jpeg",
                      "jpeg": "image/jpeg"}.get(ext, "image/png")
        with open(path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        return media_type, b64

    def _build_message_content(
        self,
        figures: list[Path],
        step_name: str,
        step_goal: str,
        text_finding: str,
    ) -> list[dict]:
        template = self._load_prompt_template()
        figure_list = "\n".join(f"- {i+1}. {p.name}" for i, p in enumerate(figures))
        prompt = template.format(
            step_name=step_name or "<unknown>",
            step_goal=step_goal or "<unknown>",
            text_finding=(text_finding or "<no text finding>")[:1500],
            figure_list=figure_list or "<none>",
        )
        content: list[dict] = [{"type": "text", "text": prompt}]
        for p in figures:
            media_type, b64 = self._encode_image_base64(p)
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:{media_type};base64,{b64}"},
            })
        return content

    # ------------------------------------------------------------------
    # Helpers — structured response parsing
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_response(text: str) -> VisualEvidence:
        if not text or not text.strip():
            return VisualEvidence(error="empty VLM response")

        blocks = {
            "summary": _extract_block(text, "VLM_SUMMARY"),
            "obs": _extract_block(text, "VLM_OBSERVATIONS"),
            "check": _extract_block(text, "VLM_CONSISTENCY_CHECK"),
            "conf": _extract_block(text, "VLM_CONFIDENCE"),
        }

        observations: list[str] = []
        if blocks["obs"]:
            for line in blocks["obs"].splitlines():
                line = line.strip()
                if not line:
                    continue
                if line.startswith(("-", "*", "•")):
                    line = line.lstrip("-*• ").strip()
                if line:
                    observations.append(line)

        verdict, note = "", ""
        if blocks["check"]:
            check_text = blocks["check"].strip()
            m = re.match(r"([A-Z_]+)", check_text)
            if m and m.group(1) in _VALID_VERDICTS:
                verdict = m.group(1)
                note = check_text[len(m.group(0)):].lstrip(" -\u2014:\n").strip()
            else:
                note = check_text

        confidence: float | None = None
        if blocks["conf"]:
            m = re.search(r"(-?\d+(?:\.\d+)?)", blocks["conf"])
            if m:
                try:
                    confidence = max(0.0, min(1.0, float(m.group(1))))
                except ValueError:
                    confidence = None

        return VisualEvidence(
            summary=(blocks["summary"] or "").strip(),
            observations=observations[:5],
            consistency_check=verdict,
            consistency_note=note.strip(),
            confidence=confidence,
        )


def _extract_block(text: str, tag: str) -> str:
    """Return the content between [tag] and the next [TAG] (or EOF)."""
    pattern = re.compile(
        rf"\[{re.escape(tag)}\]\s*\n?(.*?)(?=\n\[[A-Z_]+\]|\Z)",
        re.DOTALL,
    )
    m = pattern.search(text)
    return m.group(1).strip() if m else ""
