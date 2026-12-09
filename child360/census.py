"""The children at a glance: how many children the registry follows, what they are good
at, and what kind of need each has.

A planner's view, so only counts leave this module, with the same small-cell rule as the
forecast. A child can have several strengths, and can need both support and enrichment.
"""

from __future__ import annotations

from datetime import date
from typing import Iterable

from .forecasting import MAX_SERVICE_AGE, MIN_CELL, _cell
from .knowledge import (
    CONDITIONS, EMIRATI, ENRICHMENT, NEED_KINDS, RESIDENT, ROUTINE, STRENGTHS, SUPPORT,
)
from .models import ChildProfile


def build_census(profiles: Iterable[ChildProfile], on: date, min_cell: int = MIN_CELL) -> dict:
    total = 0
    nationality = {EMIRATI: 0, RESIDENT: 0}
    strengths = {key: 0 for key in STRENGTHS}
    needs = {key: 0 for key in NEED_KINDS}
    conditions = {key: 0 for key in CONDITIONS}
    with_strength = gifted = both = 0
    for profile in profiles:
        if profile.dob > on or not 0 <= profile.age_on(on) < MAX_SERVICE_AGE:
            continue
        total += 1
        nationality[profile.nationality] += 1
        for key in profile.strengths:
            strengths[key] += 1
        with_strength += bool(profile.strengths)
        known = [d.condition for d in profile.diagnoses if d.recorded_on <= on]
        condition = known[-1] if known else None
        if condition:
            needs[SUPPORT] += 1
            conditions[condition] += 1
        if profile.gifted:
            gifted += 1
            needs[ENRICHMENT] += 1
            both += bool(condition)
        if not condition and not profile.gifted:
            needs[ROUTINE] += 1

    def rows(counts: dict, labels: dict) -> list[dict]:
        order = sorted(counts, key=lambda k: -counts[k])
        return [{"key": k, "label": labels[k], "total": _cell(counts[k], min_cell)} for k in order]

    return {
        "as_of": on.isoformat(),
        "total": total,
        "by_nationality": {k: _cell(v, min_cell) for k, v in nationality.items()},
        "with_strength": with_strength,
        "gifted": _cell(gifted, min_cell),
        "gifted_with_support": _cell(both, min_cell),
        "strengths": rows(strengths, STRENGTHS),
        "needs": [{"key": k, "label": NEED_KINDS[k], "total": _cell(needs[k], min_cell)} for k in NEED_KINDS],
        "support_by_condition": rows(conditions, {k: v["label"] for k, v in CONDITIONS.items()}),
        "min_cell": min_cell,
    }
