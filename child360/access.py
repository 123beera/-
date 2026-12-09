"""Who may see what. Rules decide what leaves a profile; no model output is consulted."""

from __future__ import annotations

from datetime import date

from .i18n import age_text, date_text, join
from .knowledge import CONDITIONS, NATIONALITIES, RESIDENCIES, label
from .models import ChildProfile

# Every field that describes one child.
INDIVIDUAL_FIELDS = (
    "child_id", "dob", "age", "nationality", "residency", "condition", "diagnosis_date",
    "provider", "clinical_note", "support_needs", "recommended_action", "start_date",
)

# The need-to-know view per recipient role. Anything not listed is withheld.
VIEWS = {
    "nursery": ("child_id", "age", "condition", "support_needs", "recommended_action", "start_date"),
    "school": ("child_id", "age", "condition", "support_needs", "recommended_action", "start_date"),
    "schs": (
        "child_id", "age", "nationality", "residency", "condition", "diagnosis_date",
        "support_needs", "recommended_action",
    ),
}


def has_consent(profile: ChildProfile, role: str) -> bool:
    return role in profile.consents


def withheld(role: str) -> list[str]:
    return [f for f in INDIVIDUAL_FIELDS if f not in VIEWS[role]]


def build_view(profile: ChildProfile, role: str, on: date) -> dict:
    """The fields this role receives, as display values. Raises if consent is missing."""
    if not has_consent(profile, role):
        raise PermissionError(f"no guardian consent to share {profile.child_id} with {role}")
    summary = profile.summary
    pending = profile.pending_enrollment(on)
    values = {
        "child_id": {"ar": profile.child_id, "en": profile.child_id},
        "age": age_text(profile.age_on(on)),
        "nationality": label(NATIONALITIES, profile.nationality),
        "residency": label(RESIDENCIES, profile.residency),
        "condition": join([CONDITIONS[c]["label"] for c in profile.conditions]),
        "diagnosis_date": date_text(profile.diagnoses[-1].recorded_on) if profile.diagnoses else None,
        "support_needs": join(summary.support_needs) if summary else None,
        "recommended_action": summary.recommended_action if summary else None,
        "start_date": date_text(pending.start_date) if pending else None,
    }
    return {f: values[f] for f in VIEWS[role] if values.get(f)}
