"""Synthetic data for the challenge. Nothing here describes a real child.

* Five pilot children (CH001-CH005) who go through the agents as events.
* A background registry loaded directly, sized so that the September 2027 forecast
  reproduces the illustrative figures in the concept note: 170 children, 120 Emirati
  and 50 resident.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

from .events import BIRTH_REGISTERED, DIAGNOSIS_RECORDED, Event
from .knowledge import (
    AUTISM, DEVELOPMENTAL_DELAY, EMIRATI, HEARING_IMPAIRMENT, RESIDENCIES, RESIDENT, SPEECH_DELAY,
    STRENGTHS,
)
from .models import ChildProfile, Diagnosis
from .agents.health import DEFAULT_PROVIDER

FORECAST_TARGET = date(2027, 9, 1)

# Child ID, date of birth, nationality, residency, (condition, diagnosis date) or None.
PILOT = [
    ("CH001", date(2023, 6, 12), EMIRATI, "sharjah_city", (AUTISM, date(2026, 3, 4))),
    ("CH002", date(2022, 4, 20), EMIRATI, "sharjah_city", (SPEECH_DELAY, date(2025, 9, 14))),
    ("CH003", date(2021, 2, 9), RESIDENT, "sharjah_city", (HEARING_IMPAIRMENT, date(2022, 11, 2))),
    ("CH004", date(2024, 8, 17), EMIRATI, "khorfakkan", (DEVELOPMENTAL_DELAY, date(2026, 6, 21))),
    ("CH005", date(2022, 9, 30), EMIRATI, "sharjah_city", None),
]
SCENARIO_CHILD = "CH001"

# What the families and nurseries have noticed about the pilot children: strengths, and a
# notable gift. CH003 has both a hearing impairment and a gift: a need is never the whole child.
PILOT_OBSERVATIONS = {
    "CH001": (["building", "music"], False),
    "CH002": (["social", "movement"], False),
    "CH003": (["art", "numbers"], True),
    "CH004": (["nature"], False),
    "CH005": (["language", "numbers"], True),
}
GIFTED_SHARE = 0.07

# Children with an approved diagnosis who are inside the service window on the target
# date, pilot children included: 170 in all, 120 Emirati and 50 resident.
IN_SCOPE = {
    (AUTISM, EMIRATI): 44, (AUTISM, RESIDENT): 18,
    (SPEECH_DELAY, EMIRATI): 38, (SPEECH_DELAY, RESIDENT): 16,
    (DEVELOPMENTAL_DELAY, EMIRATI): 24, (DEVELOPMENTAL_DELAY, RESIDENT): 10,
    (HEARING_IMPAIRMENT, EMIRATI): 14, (HEARING_IMPAIRMENT, RESIDENT): 6,
}
# Children the forecast must leave out.
NO_CONDITION = 412          # nothing identified
AGED_OUT = 22               # diagnosed, but 7 or older on the target date


def pilot_events(skip: tuple[str, ...] = (SCENARIO_CHILD,)) -> list[Event]:
    """Birth and diagnosis events for the pilot children that are not part of the live scenario."""
    events = []
    for child_id, dob, nationality, residency, diagnosis in PILOT:
        if child_id in skip:
            continue
        events.append(Event(BIRTH_REGISTERED, dob + timedelta(days=3), source="icp", payload={
            "child_id": child_id, "dob": dob, "nationality": nationality, "residency": residency}))
        if diagnosis:
            condition, recorded_on = diagnosis
            events.append(Event(DIAGNOSIS_RECORDED, recorded_on, source="health", payload={
                "child_id": child_id, "condition": condition, "status": "approved",
                "guardian_consent": ["schs"]}))
    return events


def background_registry(seed: int = 360) -> list[ChildProfile]:
    """The rest of the registry: enough children for the forecast to have something to count."""
    rng = random.Random(seed)
    residencies = list(RESIDENCIES)
    remaining = dict(IN_SCOPE)
    for _, _, nationality, _, diagnosis in PILOT:
        if diagnosis:
            remaining[(diagnosis[0], nationality)] -= 1

    profiles: list[ChildProfile] = []
    # A separate stream, so adding observations does not move any date of birth.
    observed = random.Random(seed + 1)
    strength_keys = list(STRENGTHS)

    def add(age_days_at_target: int, nationality: str, condition: str | None) -> None:
        dob = FORECAST_TARGET - timedelta(days=age_days_at_target)
        profile = ChildProfile(
            child_id=f"S{len(profiles) + 1:04d}", dob=dob, nationality=nationality,
            residency=rng.choices(residencies, weights=(70, 12, 10, 8))[0], created_on=dob,
        )
        if condition:
            diagnosed_on = dob + timedelta(days=rng.randint(400, 500))
            profile.diagnoses.append(Diagnosis(condition, diagnosed_on, DEFAULT_PROVIDER))
        profile.strengths = observed.sample(strength_keys, observed.choice((1, 1, 2, 2, 3)))
        profile.gifted = observed.random() < GIFTED_SHARE
        profiles.append(profile)

    for (condition, nationality), count in remaining.items():
        for _ in range(count):
            add(rng.randint(548, 2540), nationality, condition)       # 1.5 to under 7 years
    conditions = sorted({c for c, _ in IN_SCOPE})
    for _ in range(AGED_OUT):
        add(rng.randint(2600, 3600), rng.choice((EMIRATI, EMIRATI, RESIDENT)), rng.choice(conditions))
    for _ in range(NO_CONDITION):
        add(rng.randint(300, 2540), rng.choice((EMIRATI, EMIRATI, RESIDENT)), None)
    return profiles


def apply_observations(profiles: dict[str, ChildProfile]) -> None:
    """Record the pilot children's strengths once their profiles exist."""
    for child_id, (strengths, gifted) in PILOT_OBSERVATIONS.items():
        profile = profiles.get(child_id)
        if profile:
            profile.strengths = list(strengths)
            profile.gifted = gifted
