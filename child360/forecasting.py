"""Annual demand forecast: how many children are expected to need services on a target date.

Method (deliberately simple and explainable): take every child in the registry with an
approved diagnosis, age them forward to the target date, and count those still inside the
service window. Counts are grouped by condition, nationality and the stage the child will
be in. Only counts leave this module - no child identifiers.

Cells smaller than MIN_CELL are suppressed so that a small group cannot be singled out.
This is primary suppression only; a production release would add complementary suppression.
"""

from __future__ import annotations

from datetime import date
from typing import Iterable

from .i18n import T
from .knowledge import CONDITIONS, EMIRATI, RESIDENT, STAGE_LABELS, STAGES
from .models import ChildProfile, stage_for_age

MAX_SERVICE_AGE = 7  # children younger than this on the target date are in scope
MIN_CELL = 5

METHOD = T(
    "الأطفال ذوو التشخيص المعتمد في السجل، بعد احتساب أعمارهم في التاريخ المستهدف، ممن هم دون 7 سنوات.",
    "Children in the registry with an approved diagnosis, aged forward to the target date, who are under 7.",
)


def _cell(count: int, min_cell: int) -> int | None:
    return None if 0 < count < min_cell else count


def build_forecast(profiles: Iterable[ChildProfile], target: date, as_of: date,
                   min_cell: int = MIN_CELL) -> dict:
    by_condition = {c: {EMIRATI: 0, RESIDENT: 0} for c in CONDITIONS}
    by_stage = {s: 0 for s in STAGES}
    registry_size = 0
    for profile in profiles:
        registry_size += 1
        condition = profile.primary_condition
        if condition is None:
            continue
        age = profile.age_on(target)
        if not 0 <= age < MAX_SERVICE_AGE:
            continue
        by_condition[condition][profile.nationality] += 1
        by_stage[stage_for_age(age, has_condition=True)] += 1

    totals = {c: sum(split.values()) for c, split in by_condition.items()}
    emirati = sum(split[EMIRATI] for split in by_condition.values())
    resident = sum(split[RESIDENT] for split in by_condition.values())
    conditions = sorted(CONDITIONS, key=lambda c: -totals[c])
    return {
        "target_date": target.isoformat(),
        "as_of": as_of.isoformat(),
        "total": emirati + resident,
        "by_nationality": {EMIRATI: _cell(emirati, min_cell), RESIDENT: _cell(resident, min_cell)},
        "by_condition": [
            {
                "condition": c,
                "label": CONDITIONS[c]["label"],
                "total": _cell(totals[c], min_cell),
                EMIRATI: _cell(by_condition[c][EMIRATI], min_cell),
                RESIDENT: _cell(by_condition[c][RESIDENT], min_cell),
            }
            for c in conditions
        ],
        "by_stage": [
            {"stage": s, "label": STAGE_LABELS[s], "total": _cell(by_stage[s], min_cell)} for s in STAGES
        ],
        "registry_size": registry_size,
        "min_cell": min_cell,
        "method": METHOD,
    }
