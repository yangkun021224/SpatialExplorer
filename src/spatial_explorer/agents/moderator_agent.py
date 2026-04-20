"""ModeratorAgent: third-party scoring of Planner<->Analyst debate rounds.

Phase 4 Task 4.3 — addresses the "Planner and Analyst converge to a
mediocre plan because they're both LLMs of the same family" failure
mode by introducing an impartial scorer with explicit early-stop and
force-revise thresholds.

Returns a ModeratorVerdict that the Orchestrator uses to decide
whether to break the debate loop early or keep iterating.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from pathlib import Path

# Thresholds (tuned against debate quality, see PHASE4_DESIGN_DOC.md)
MODERATOR_EARLY_STOP_THRESHOLD = 9.0
MODERATOR_FORCE_REVISE_THRESHOLD = 4.0

_VALID_VERDICTS = {"early_stop", "continue_debate", "force_revise"}
_PROMPT_FILENAME = "moderator.txt"


@dataclass
class ModeratorVerdict:
    """Score + decision for one debate round."""
    round_number: int
    scores: dict = field(default_factory=dict)  # rubric-key -> int
    total: float = 0.0
    verdict: str = "continue_debate"
    reasoning: str = ""
    error: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class ModeratorAgent:
    """Scores a debate round on a 4-criterion rubric (max 10)."""

    def __init__(
        self,
        prompt_path: str | Path | None = None,
        early_stop_threshold: float = MODERATOR_EARLY_STOP_THRESHOLD,
        force_revise_threshold: float = MODERATOR_FORCE_REVISE_THRESHOLD,
    ):
        self.prompt_path = (
            Path(prompt_path)
            if prompt_path
            else Path(__file__).resolve().parent.parent / "prompts" / _PROMPT_FILENAME
        )
        self.early_stop_threshold = float(early_stop_threshold)
        self.force_revise_threshold = float(force_revise_threshold)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def score_round(
        self,
        plan: list[dict],
        analyst_review: dict,
        user_goal: str,
        data_summary: str,
        round_number: int,
        max_rounds: int = 3,
        scout_report=None,
    ) -> ModeratorVerdict:
        """Score the current debate round and emit a verdict.

        Never raises — on LLM/parse failure, returns a neutral verdict
        ("continue_debate" with total 5.0 and an `error` field) so the
        debate loop can proceed.
        """
        try:
            prompt = self._build_prompt(
                plan=plan,
                analyst_review=analyst_review,
                user_goal=user_goal,
                data_summary=data_summary,
                round_number=round_number,
                max_rounds=max_rounds,
                scout_report=scout_report,
            )
        except Exception as e:
            return self._neutral_verdict(
                round_number, error=f"prompt build failed: {type(e).__name__}: {e}",
            )

        try:
            from spatial_explorer.agents.llm_utils import llm_call_json

            raw = llm_call_json(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=600,
                temperature=0,
                agent="moderator",  # P1-2: routes to GPT-5 if MODERATOR_MODEL=gpt-5
            )
        except Exception as e:
            return self._neutral_verdict(
                round_number, error=f"LLM call failed: {type(e).__name__}: {e}",
            )

        verdict = self._coerce_verdict(raw, round_number)
        verdict = self._enforce_thresholds(verdict, max_rounds=max_rounds)
        return verdict

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _build_prompt(
        self,
        plan: list[dict],
        analyst_review: dict,
        user_goal: str,
        data_summary: str,
        round_number: int,
        max_rounds: int,
        scout_report,
    ) -> str:
        template = self.prompt_path.read_text(encoding="utf-8")

        plan_text = "\n".join(
            f"{i+1}. {s.get('name', s.get('scale_name', '?'))} — "
            f"{s.get('goal', s.get('scale_goal', ''))} "
            f"[tools: {', '.join(s.get('selected_tools', []) or [])}]"
            for i, s in enumerate(plan)
        ) or "<empty plan>"

        scout_summary = self._format_scout(scout_report)
        data_context = self._format_data_context(scout_report)

        suggestions = analyst_review.get("suggestions", []) or []
        sug_text = "; ".join(suggestions[:3]) if suggestions else "<none>"

        return template.format(
            user_goal=user_goal or "<unspecified>",
            data_summary=(data_summary or "<no summary>")[:1500],
            scout_summary=scout_summary,
            data_context=data_context,
            round_number=round_number,
            max_rounds=max_rounds,
            n_steps=len(plan),
            plan_text=plan_text,
            analyst_verdict=analyst_review.get("verdict", "<unknown>"),
            analyst_score=analyst_review.get("overall_score", "?"),
            analyst_reasoning=(analyst_review.get("reasoning", "") or "<none>")[:600],
            analyst_suggestions=sug_text,
        )

    @staticmethod
    def _format_scout(scout_report) -> str:
        if scout_report is None:
            return "<no scout report — moderator should give neutral tool_alignment score>"
        # Accept a dict, an object with .top_tools, or a stringified summary
        try:
            if hasattr(scout_report, "summary_for_planner"):
                return scout_report.summary_for_planner()[:800]
            if hasattr(scout_report, "to_dict"):
                d = scout_report.to_dict()
            elif isinstance(scout_report, dict):
                d = scout_report
            else:
                return str(scout_report)[:800]

            tools = d.get("top_tools") or d.get("recommendations") or []
            if not tools:
                return "<scout report present but no top_tools>"
            lines = []
            for i, t in enumerate(tools[:3], 1):
                if isinstance(t, dict):
                    name = t.get("name") or t.get("tool_id") or "?"
                    score = t.get("score", "?")
                    cat = t.get("category", "")
                    lines.append(f"#{i} {name} (cat={cat}, score={score})")
                else:
                    lines.append(f"#{i} {t}")
            return "\n".join(lines)
        except Exception:
            return "<scout report present but could not be summarized>"

    @staticmethod
    def _format_data_context(scout_report) -> str:
        """Build a short 'DATA CONTEXT' block from scout_report.

        Extracts n_obs / n_vars / n_classes / morphology_summary first
        ~200 chars. Never raises — if scout_report is missing or malformed,
        returns a neutral '[no scout context]' placeholder so the moderator
        prompt template can still render.
        """
        if scout_report is None:
            return "[no scout context]"
        try:
            profile = getattr(scout_report, "profile", None)
            if profile is None and isinstance(scout_report, dict):
                profile = scout_report.get("profile")

            def _get(obj, name, default=None):
                if obj is None:
                    return default
                if isinstance(obj, dict):
                    return obj.get(name, default)
                return getattr(obj, name, default)

            # DataProfile uses n_obs / n_vars (not n_spots / n_genes).
            # Keep legacy field names as fallback for dict-shaped reports.
            n_spots = _get(profile, "n_obs")
            if n_spots is None:
                n_spots = _get(profile, "n_spots")
            n_genes = _get(profile, "n_vars")
            if n_genes is None:
                n_genes = _get(profile, "n_genes")
            n_classes = _get(profile, "ground_truth_n_classes")
            morphology = _get(profile, "morphology_summary") or _get(
                scout_report, "morphology_summary"
            )
            if morphology:
                morphology = str(morphology).strip().replace("\n", " ")
                if len(morphology) > 200:
                    morphology = morphology[:200] + "..."
            else:
                morphology = "<none>"

            lines = [
                f"- n_spots: {n_spots if n_spots is not None else '?'}",
                f"- n_genes: {n_genes if n_genes is not None else '?'}",
                (
                    f"- ground_truth_n_classes: {int(n_classes)}"
                    if n_classes and int(n_classes) > 1
                    else "- ground_truth_n_classes: <unknown>"
                ),
                f"- morphology_summary: {morphology}",
            ]
            return "\n".join(lines)
        except Exception:
            return "[no scout context]"

    @staticmethod
    def _coerce_verdict(raw: dict, round_number: int) -> ModeratorVerdict:
        scores_in = raw.get("scores", {}) if isinstance(raw, dict) else {}
        if not isinstance(scores_in, dict):
            scores_in = {}

        rubric = {
            "tool_alignment_with_scout": (0, 3),
            "step_coverage": (0, 3),
            "risk_mitigation": (0, 2),
            "scientific_logic": (0, 2),
        }
        scores: dict[str, int] = {}
        for key, (lo, hi) in rubric.items():
            try:
                v = int(round(float(scores_in.get(key, 0))))
            except (TypeError, ValueError):
                v = 0
            scores[key] = max(lo, min(hi, v))

        # Prefer LLM-provided total only if it agrees roughly; otherwise sum
        try:
            total = float(raw.get("total", 0.0))
        except (TypeError, ValueError):
            total = 0.0
        computed = float(sum(scores.values()))
        if abs(total - computed) > 0.5:
            total = computed

        verdict = str(raw.get("verdict", "")).strip()
        if verdict not in _VALID_VERDICTS:
            verdict = "continue_debate"

        return ModeratorVerdict(
            round_number=round_number,
            scores=scores,
            total=total,
            verdict=verdict,
            reasoning=str(raw.get("reasoning", ""))[:500],
        )

    def _enforce_thresholds(
        self, verdict: ModeratorVerdict, max_rounds: int,
    ) -> ModeratorVerdict:
        """Override LLM verdict if it disagrees with hard thresholds."""
        if verdict.total <= self.force_revise_threshold:
            verdict.verdict = "force_revise"
        elif verdict.total >= self.early_stop_threshold:
            verdict.verdict = "early_stop"
        # Final round always terminates
        if verdict.round_number >= max_rounds:
            verdict.verdict = "early_stop"
        return verdict

    def _neutral_verdict(self, round_number: int, error: str) -> ModeratorVerdict:
        return ModeratorVerdict(
            round_number=round_number,
            scores={
                "tool_alignment_with_scout": 1,
                "step_coverage": 2,
                "risk_mitigation": 1,
                "scientific_logic": 1,
            },
            total=5.0,
            verdict="continue_debate",
            reasoning="Moderator unavailable; returning neutral verdict.",
            error=error,
        )
