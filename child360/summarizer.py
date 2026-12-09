"""Turns a profile into a short, current summary of the child's situation and needs.

Two interchangeable implementations:

* RuleBasedSummarizer - deterministic, offline; the default.
* ClaudeSummarizer    - asks Claude to draft the narrative and support needs from
  de-identified facts, and falls back to the rules if the call fails or is declined.

In both, the recommended action comes from the rules so that it stays auditable.
"""

from __future__ import annotations

import json
import logging
from datetime import date

from .i18n import T, age_text, date_text, fmt, join
from .knowledge import (
    CONDITIONS, NATIONALITIES, NO_CONDITION, RECOMMENDED_ACTIONS, ROUTINE_ACTION,
    ROUTINE_NEEDS, STAGE_LABELS, label,
)
from .models import ChildProfile, Summary

log = logging.getLogger("child360.summarizer")

NO_TRANSITION = T("لا انتقال قادم مسجّل", "none on record")


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def support_needs(profile: ChildProfile) -> list[dict]:
    needs: list[dict] = []
    for condition in profile.conditions:
        for need in CONDITIONS[condition]["needs"]:
            if need not in needs:
                needs.append(need)
    return needs or list(ROUTINE_NEEDS)


def recommended_action(profile: ChildProfile, on: date) -> dict:
    upcoming = profile.upcoming_transition(on)
    if not profile.conditions or upcoming is None:
        return ROUTINE_ACTION
    return RECOMMENDED_ACTIONS[upcoming]


class RuleBasedSummarizer:
    name = "rules"

    def summarize(self, profile: ChildProfile, as_of: date) -> Summary:
        upcoming = profile.upcoming_transition(as_of)
        needs = support_needs(profile)
        stage = label(STAGE_LABELS, upcoming) if upcoming else NO_TRANSITION
        pending = profile.pending_enrollment(as_of)
        if pending and pending.stage == upcoming:
            stage = fmt(T("{stage} (يبدأ الدوام في {start})", "{stage} (starting {start})"),
                        stage=stage, start=date_text(pending.start_date))
        common = dict(
            nationality=label(NATIONALITIES, profile.nationality),
            age=age_text(profile.age_on(as_of)),
            stage=stage,
        )
        if profile.conditions:
            clinical = [CONDITIONS[c]["clinical"] for c in profile.conditions]
            narrative = fmt(
                T("طفل {nationality} عمره {age}، لديه {clinical}. الانتقال القادم: {stage}. أولويات الدعم: {needs}.",
                  "{nationality} child aged {age} with {clinical}. Upcoming transition: {stage}. Support priorities: {needs}."),
                clinical={"ar": " و".join(c["ar"] for c in clinical),
                          "en": " and ".join(_lower_first(c["en"]) for c in clinical)},
                needs={"ar": join(needs)["ar"], "en": ", ".join(_lower_first(n["en"]) for n in needs)},
                **common,
            )
        else:
            narrative = fmt(
                T("طفل {nationality} عمره {age}، دون حالة محددة. الانتقال القادم: {stage}. تستمر متابعة النمو الدورية.",
                  "{nationality} child aged {age} with no identified condition. Upcoming transition: {stage}. "
                  "Routine developmental follow-up continues."),
                **common,
            )
        return Summary(
            as_of=as_of,
            narrative=narrative,
            support_needs=needs,
            recommended_action=recommended_action(profile, as_of),
            upcoming_transition=upcoming,
            generated_by=self.name,
        )


SYSTEM_PROMPT = """\
You draft the summary section of a child's unified profile in Ishraqa (Sharjah Child 360), a \
proposed system that helps nurseries, schools and Sharjah City for Humanitarian Services \
prepare for a child before the child arrives. The reader is a coordinator or teacher who \
will act on what you write, so it has to be accurate, plain and short.

You receive de-identified facts as JSON: the child's age, approved conditions, the \
upcoming transition, baseline support needs from the service catalogue, and sometimes a \
clinician's note. Write from these facts only. Do not add diagnoses, prognoses, severity \
judgements or clinical advice the facts do not contain. Where the clinician's note points \
to a practical accommodation, you may turn it into a support need.

Return a narrative of two or three sentences in Modern Standard Arabic (warm and direct, \
Western digits) and the same narrative in English, plus up to five support needs, each in \
both languages, ordered by what the receiving setting should prepare first. Describe the \
child respectfully, by needs and strengths."""

SUMMARY_SCHEMA = {
    "type": "object",
    "properties": {
        "narrative_ar": {"type": "string"},
        "narrative_en": {"type": "string"},
        "support_needs": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"ar": {"type": "string"}, "en": {"type": "string"}},
                "required": ["ar", "en"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["narrative_ar", "narrative_en", "support_needs"],
    "additionalProperties": False,
}


def deidentified_facts(profile: ChildProfile, as_of: date) -> dict:
    """What the model is allowed to see: no ID, no date of birth, no nationality, no residency."""
    upcoming = profile.upcoming_transition(as_of)
    pending = profile.pending_enrollment(as_of)
    notes = [d.clinical_note["en"] for d in profile.diagnoses if d.clinical_note]
    return {
        "age_years": profile.age_on(as_of),
        "approved_conditions": [CONDITIONS[c]["label"]["en"] for c in profile.conditions]
        or [NO_CONDITION["en"]],
        "upcoming_transition": STAGE_LABELS[upcoming]["en"] if upcoming else None,
        "transition_start": date_text(pending.start_date)["en"] if pending else None,
        "baseline_support_needs": [n["en"] for n in support_needs(profile)],
        "clinician_notes": notes,
    }


class ClaudeSummarizer:
    """Drafts the narrative and support needs with Claude."""

    def __init__(self, client=None, model: str = "claude-opus-5-5"):
        self._api_errors: tuple = ()
        if client is None:
            import anthropic  # optional dependency: pip install "child360[llm]"

            client = anthropic.Anthropic()
            self._api_errors = (anthropic.APIError,)
        self.client = client
        self.model = model
        self.name = model
        self.rules = RuleBasedSummarizer()
        self.last_error: str | None = None

    def summarize(self, profile: ChildProfile, as_of: date) -> Summary:
        summary = self.rules.summarize(profile, as_of)
        try:
            draft, served_by = self._draft(deidentified_facts(profile, as_of))
        except (*self._api_errors, ValueError, KeyError, StopIteration) as exc:
            # The event must still produce a summary, so the rules answer stands.
            self.last_error = f"{type(exc).__name__}: {exc}"
            log.warning("Claude summary unavailable (%s); using the rules summary", self.last_error)
            return summary
        summary.narrative = T(draft["narrative_ar"], draft["narrative_en"])
        summary.support_needs = [T(n["ar"], n["en"]) for n in draft["support_needs"][:5]] or summary.support_needs
        summary.generated_by = served_by
        return summary

    def _draft(self, facts: dict) -> tuple[dict, str]:
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            # If a safety classifier declines the request, the API re-runs it on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=SYSTEM_PROMPT,
            output_config={
                "effort": "medium",
                "format": {"type": "json_schema", "schema": SUMMARY_SCHEMA},
            },
            messages=[{"role": "user", "content": json.dumps(facts, ensure_ascii=False, indent=2)}],
        )
        if response.stop_reason != "end_turn":
            raise ValueError(f"model stopped with {response.stop_reason!r}")
        text = next(block.text for block in response.content if block.type == "text")
        return json.loads(text), getattr(response, "model", None) or self.model
