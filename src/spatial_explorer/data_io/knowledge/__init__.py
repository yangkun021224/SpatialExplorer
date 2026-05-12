"""KnowledgeBase: manages platform format specs, templates, and archived variants.

Provides reference material for the DataAnalystAgent when it needs to
generate or fix data loading code. The knowledge base grows over time
as the Agent successfully resolves new format issues and archives solutions.

Usage:
    kb = KnowledgeBase()
    template_code = kb.get_template("xenium")
    spec_doc = kb.get_spec("xenium")
    variants = kb.get_variants("slide_seq")
    context = kb.build_agent_context("xenium", Path("data/datasets/xenium/idc"))
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any


_KNOWLEDGE_DIR = Path(__file__).resolve().parent


class KnowledgeBase:
    """Manages platform format knowledge for the DataAnalystAgent.

    The knowledge base contains:
    - specs/: Platform format documentation (markdown)
    - templates/: Standard loading code (Python, detect/load/validate)
    - variants/: Agent-archived solutions for format variants (grows over time)
    - registry.json: Index mapping platform → template/spec/variants
    """

    def __init__(self, knowledge_dir: Path | None = None):
        self._dir = Path(knowledge_dir) if knowledge_dir else _KNOWLEDGE_DIR
        self._registry = self._load_registry()

    def _load_registry(self) -> dict:
        registry_path = self._dir / "registry.json"
        if registry_path.exists():
            try:
                return json.loads(registry_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                pass
        return {"version": "1.0", "platforms": {}}

    def _save_registry(self) -> None:
        registry_path = self._dir / "registry.json"
        registry_path.write_text(
            json.dumps(self._registry, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    @property
    def platforms(self) -> list[str]:
        """List all registered platform names."""
        return list(self._registry.get("platforms", {}).keys())

    def get_template(self, platform: str) -> str | None:
        """Get the standard loading template code for a platform.

        Returns the Python source code as a string, or None if not found.
        """
        entry = self._registry.get("platforms", {}).get(platform)
        if not entry:
            return None
        template_rel = entry.get("template")
        if not template_rel:
            return None
        template_path = self._dir / template_rel
        if template_path.exists():
            return template_path.read_text(encoding="utf-8")
        return None

    def get_spec(self, platform: str) -> str | None:
        """Get the platform format specification document.

        Returns the markdown content as a string, or None if not found.
        """
        entry = self._registry.get("platforms", {}).get(platform)
        if not entry:
            return None
        spec_rel = entry.get("spec")
        if not spec_rel:
            return None
        spec_path = self._dir / spec_rel
        if spec_path.exists():
            return spec_path.read_text(encoding="utf-8")
        return None

    def get_variants(self, platform: str) -> list[str]:
        """Get all archived variant solutions for a platform.

        Returns a list of Python source code strings (one per variant).
        """
        entry = self._registry.get("platforms", {}).get(platform)
        if not entry:
            return []
        variant_rels = entry.get("variants", [])
        results = []
        for rel in variant_rels:
            variant_path = self._dir / rel
            if variant_path.exists():
                try:
                    results.append(variant_path.read_text(encoding="utf-8"))
                except OSError:
                    continue
        return results

    def archive_variant(
        self,
        platform: str,
        code: str,
        description: str,
        error_context: str = "",
    ) -> str | None:
        """Archive a successful fix as a new variant for future reference.

        Args:
            platform: Platform identifier (e.g., "slide_seq").
            code: The Python code that successfully fixed the issue.
            description: Short description of what this variant handles.
            error_context: The original error that triggered the fix.

        Returns:
            The relative path of the archived variant file, or None on failure.
        """
        try:
            variants_dir = self._dir / "variants"
            variants_dir.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            slug = description.lower().replace(" ", "_")[:40]
            filename = f"{platform}_{slug}_{timestamp}.py"
            variant_path = variants_dir / filename

            header = (
                f'"""{description}\n\n'
                f"Platform: {platform}\n"
                f"Archived: {datetime.now().isoformat()}\n"
                f"Original error: {error_context[:200]}\n"
                f'"""\n\n'
            )
            variant_path.write_text(header + code, encoding="utf-8")

            # Update registry
            rel_path = f"variants/{filename}"
            platforms = self._registry.setdefault("platforms", {})
            entry = platforms.setdefault(platform, {})
            variants_list = entry.setdefault("variants", [])
            variants_list.append(rel_path)
            self._save_registry()

            return rel_path
        except Exception as e:
            print(f"  [KnowledgeBase] archive failed: {type(e).__name__}: {e}")
            return None

    def build_agent_context(
        self,
        platform: str,
        data_path: Path | None = None,
        error: str | None = None,
    ) -> dict[str, Any]:
        """Build the complete context dict for the DataAnalystAgent.

        This is what gets injected into the Agent's LLM prompt — it contains
        all the reference material the Agent needs to generate correct code.

        Args:
            platform: Platform identifier.
            data_path: Path to the dataset directory (for file listing).
            error: Error message from a failed loading attempt (if any).

        Returns:
            Dict with keys: platform, spec, template, variants, file_list,
            file_previews, error.
        """
        context: dict[str, Any] = {
            "platform": platform,
            "spec": self.get_spec(platform) or "(no spec available)",
            "template": self.get_template(platform) or "(no template available)",
            "variants": self.get_variants(platform),
            "error": error,
            "file_list": [],
            "file_previews": {},
        }

        if data_path is not None:
            data_path = Path(data_path)
            if data_path.is_dir():
                context["file_list"] = self._list_files(data_path)
                context["file_previews"] = self._read_previews(data_path)

        return context

    @staticmethod
    def _list_files(data_path: Path, max_depth: int = 2) -> list[str]:
        """List files in data_path up to max_depth, with sizes."""
        files = []
        for root, dirs, filenames in os.walk(data_path):
            depth = len(Path(root).relative_to(data_path).parts)
            if depth > max_depth:
                dirs.clear()
                continue
            for fname in sorted(filenames)[:20]:
                fpath = Path(root) / fname
                try:
                    size = fpath.stat().st_size
                    rel = str(fpath.relative_to(data_path))
                    if size > 1024 * 1024:
                        size_str = f"{size / (1024*1024):.1f}MB"
                    elif size > 1024:
                        size_str = f"{size / 1024:.0f}KB"
                    else:
                        size_str = f"{size}B"
                    files.append(f"{rel} ({size_str})")
                except OSError:
                    continue
        return files[:30]

    @staticmethod
    def _read_previews(data_path: Path, n_lines: int = 5) -> dict[str, str]:
        """Read first N lines of key data files for format detection."""
        previews = {}
        extensions = (".csv", ".tsv", ".txt", ".json")

        for fpath in sorted(data_path.iterdir()):
            if fpath.is_file() and fpath.suffix.lower() in extensions:
                try:
                    with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                        lines = [f.readline() for _ in range(n_lines)]
                    previews[fpath.name] = "".join(lines)
                except OSError:
                    continue
            if len(previews) >= 5:
                break

        # Also check one level deep for nested flat files
        for sub in sorted(data_path.iterdir()):
            if sub.is_dir():
                for fpath in sorted(sub.iterdir())[:3]:
                    if fpath.is_file() and fpath.suffix.lower() in extensions:
                        try:
                            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                                lines = [f.readline() for _ in range(n_lines)]
                            rel_name = f"{sub.name}/{fpath.name}"
                            previews[rel_name] = "".join(lines)
                        except OSError:
                            continue
                if len(previews) >= 8:
                    break

        return previews
