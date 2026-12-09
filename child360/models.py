"""The unified child profile and the records attached to it."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .knowledge import EARLY_INTERVENTION, NURSERY, SCHOOL, STAGES


def age_on(dob: date, on: date) -> int:
    """Completed years of age on a given day."""
    return on.year - dob.year - ((on.month, on.day) < (dob.month, dob.day))


def stage_for_age(age: int, has_condition: bool) -> str:
    """The stage a child of this age is heading into."""
    if age < 3:
        return EARLY_INTERVENTION if has_condition else NURSERY
    if age < 5:
        return NURSERY
    return SCHOOL


@dataclass
class Diagnosis:
    condition: str
    recorded_on: date
    provider: dict
    clinical_note: dict | None = None


@dataclass
class Enrollment:
    stage: str
    facility: dict
    registered_on: date
    start_date: date


@dataclass
class Summary:
    as_of: date
    narrative: dict
    support_needs: list[dict]
    recommended_action: dict
    upcoming_transition: str | None
    generated_by: str


@dataclass
class ChildProfile:
    child_id: str
    dob: date
    nationality: str
    residency: str
    created_on: date
    diagnoses: list[Diagnosis] = field(default_factory=list)
    enrollments: list[Enrollment] = field(default_factory=list)
    # Recipient role -> day the guardian consented to sharing with that role.
    consents: dict[str, date] = field(default_factory=dict)
    summary: Summary | None = None
    # Observed strengths (keys of knowledge.STRENGTHS) and whether a notable gift was noted.
    strengths: list[str] = field(default_factory=list)
    gifted: bool = False

    def age_on(self, on: date) -> int:
        return age_on(self.dob, on)

    @property
    def conditions(self) -> list[str]:
        """Approved conditions, oldest first, without repeats."""
        seen: list[str] = []
        for d in self.diagnoses:
            if d.condition not in seen:
                seen.append(d.condition)
        return seen

    @property
    def primary_condition(self) -> str | None:
        """The most recently approved condition; used so aggregates count each child once."""
        return self.diagnoses[-1].condition if self.diagnoses else None

    def upcoming_transition(self, on: date) -> str | None:
        """The next stage the child has not started yet."""
        first = stage_for_age(self.age_on(on), bool(self.diagnoses))
        started = {e.stage for e in self.enrollments if e.start_date <= on}
        for stage in STAGES[STAGES.index(first):]:
            if stage not in started:
                return stage
        return None

    def pending_enrollment(self, on: date) -> Enrollment | None:
        """A registration whose start date is still ahead."""
        for e in reversed(self.enrollments):
            if e.start_date > on:
                return e
        return None


__all__ = [
    "ChildProfile", "Diagnosis", "Enrollment", "Summary",
    "age_on", "stage_for_age", "EARLY_INTERVENTION", "NURSERY", "SCHOOL",
]
