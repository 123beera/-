"""The challenge scenario, end to end:

Birth -> Autism diagnosis -> Nursery transition -> SCHS annual forecast.

run_scenario() plays it through the agents and returns a snapshot the dashboard,
the command line and the tests all read.
"""

from __future__ import annotations

from datetime import date

from . import __version__
from .access import INDIVIDUAL_FIELDS
from .events import (
    ANNUAL_PLANNING, BIRTH_REGISTERED, DIAGNOSIS_RECORDED, NURSERY_REGISTERED, TRIGGERS, Event,
)
from .i18n import T, age_text, date_text
from .knowledge import (
    AUTISM, BASIS, CONDITIONS, EMIRATI, FIELDS, GIFTED, NATIONALITIES, NEED_KINDS, NO_CONDITION, PARTIES,
    RESIDENCIES, STAGE_LABELS, STRENGTHS, label,
)
from .census import build_census
from .models import ChildProfile
from .synthetic import (
    FORECAST_TARGET, PILOT, SCENARIO_CHILD, apply_observations, background_registry, pilot_events,
)
from .system import Child360

DISCLAIMER = T(
    "جميع الأرقام افتراضية، والتكامل مع الجهات مقترح. مشاركة بيانات الطفل الفردية تكون وفق الصلاحيات "
    "والموافقات اللازمة، بينما تكون توقعات التخطيط السنوي مجمّعة دون بيانات تعريفية.",
    "All figures are synthetic and the integration with entities is proposed. Individual child data is "
    "shared only within permissions and the required consents; annual planning forecasts are aggregated "
    "and carry no identifying data.",
)

STEPS = [
    {
        "key": "birth",
        "title": T("الولادة", "Birth"),
        "event": Event(BIRTH_REGISTERED, date(2023, 6, 15), source="icp", payload={
            "child_id": SCENARIO_CHILD, "dob": date(2023, 6, 12),
            "nationality": EMIRATI, "residency": "sharjah_city"}),
    },
    {
        "key": "diagnosis",
        "title": T("تشخيص التوحد", "Autism diagnosis"),
        "event": Event(DIAGNOSIS_RECORDED, date(2026, 3, 4), source="health", payload={
            "child_id": SCENARIO_CHILD, "condition": AUTISM, "status": "approved",
            "provider": T("عيادة نمو الطفل (افتراضية)", "Child development clinic (synthetic)"),
            "clinical_note": T(
                "يتجاوب مع الجداول البصرية، ويتأثر بالأصوات المرتفعة.",
                "Responds well to visual schedules; sensitive to loud environments."),
            "guardian_consent": ["schs"]}),
    },
    {
        "key": "nursery",
        "title": T("الانتقال إلى الحضانة", "Nursery transition"),
        "event": Event(NURSERY_REGISTERED, date(2026, 11, 10), source="nursery", payload={
            "child_id": SCENARIO_CHILD, "start_date": date(2027, 8, 30),
            "facility": T("حضانة افتراضية N-07", "Synthetic nursery N-07"),
            "guardian_consent": True}),
    },
    {
        "key": "forecast",
        "title": T("التوقعات السنوية", "Annual forecast"),
        "event": Event(ANNUAL_PLANNING, date(2026, 12, 1), source="planning",
                       payload={"target_date": FORECAST_TARGET}),
    },
]


def new_system(summarizer=None) -> Child360:
    """A system holding the background registry and the four pilot children outside the scenario."""
    system = Child360(summarizer)
    for profile in background_registry():
        system.profiles[profile.child_id] = profile
    for event in pilot_events():
        system.dispatch(event)
    apply_observations(system.profiles)
    return system


def profile_card(profile: ChildProfile, on: date) -> dict:
    """Everything an authorized coordinator sees about one child on a given day."""
    summary = profile.summary
    upcoming = profile.upcoming_transition(on)
    pending = profile.pending_enrollment(on)
    latest = profile.diagnoses[-1] if profile.diagnoses else None
    if profile.conditions:
        condition = {"ar": " و".join(CONDITIONS[c]["clinical"]["ar"] for c in profile.conditions),
                     "en": ", ".join(CONDITIONS[c]["clinical"]["en"] for c in profile.conditions)}
    else:
        condition = NO_CONDITION
    return {
        "child_id": profile.child_id,
        "as_of": on.isoformat(),
        "dob": profile.dob.isoformat(),
        "age": age_text(profile.age_on(on)),
        "nationality": label(NATIONALITIES, profile.nationality),
        "residency": label(RESIDENCIES, profile.residency),
        "has_condition": bool(profile.conditions),
        "condition": condition,
        "condition_short": ({"ar": "، ".join(CONDITIONS[c]["label"]["ar"] for c in profile.conditions),
                             "en": ", ".join(CONDITIONS[c]["label"]["en"] for c in profile.conditions)}
                            if profile.conditions else NO_CONDITION),
        "diagnosis_date": latest.recorded_on.isoformat() if latest else None,
        "provider": latest.provider if latest else None,
        "clinical_note": latest.clinical_note if latest else None,
        "upcoming_transition": label(STAGE_LABELS, upcoming),
        "start_date": pending.start_date.isoformat() if pending else None,
        "facility": pending.facility if pending else None,
        "consents": [{"recipient": role, "date": day.isoformat()} for role, day in profile.consents.items()],
        "narrative": summary.narrative if summary else None,
        "support_needs": summary.support_needs if summary else [],
        "recommended_action": summary.recommended_action if summary else None,
        "generated_by": summary.generated_by if summary else None,
        "strengths": [STRENGTHS[k] for k in profile.strengths],
        "gifted": profile.gifted,
    }


def text_summary(card: dict, lang: str = "en") -> str:
    """Output 1 of the concept note, as plain text."""
    rows = [
        (FIELDS["child_id"], {"ar": card["child_id"], "en": card["child_id"]}),
        (FIELDS["age"], card["age"]),
        (FIELDS["condition"], card["condition"]),
        (FIELDS["upcoming_transition"], card["upcoming_transition"]),
        (FIELDS["recommended_action"], card["recommended_action"]),
    ]
    return "\n".join(f"{name[lang]}: {value[lang]}" for name, value in rows)


def run_scenario(summarizer=None) -> dict:
    return play_scenario(summarizer)[1]


def play_scenario(summarizer=None) -> tuple[Child360, dict]:
    """Play the four steps; return the system in its final state and the snapshot."""
    system = new_system(summarizer)
    steps = []
    for index, step in enumerate(STEPS, start=1):
        event = step["event"]
        system.review(event.occurred_on)  # the scheduler's periodic review, up to this day
        # Dispatch a copy so the scenario can be replayed.
        result = system.dispatch(Event(event.type, event.occurred_on, dict(event.payload), event.source))
        apply_observations(system.profiles)
        child = system.get(SCENARIO_CHILD)
        steps.append({
            "index": index,
            "key": step["key"],
            "title": step["title"],
            "date": event.occurred_on.isoformat(),
            "trigger": {"type": event.type, **TRIGGERS[event.type]},
            "actions": result["actions"],
            "notifications": result["notifications"],
            "profile": profile_card(child, event.occurred_on),
            "forecast": system.forecasts[-1] if system.forecasts else None,
        })

    as_of = STEPS[-1]["event"].occurred_on
    journey = [action for step in steps for action in step["actions"]]
    return system, {
        "meta": {
            "engine": f"child360 {__version__}",
            "summarizer": system.summarizer.name,
            "as_of": as_of.isoformat(),
            "target_date": FORECAST_TARGET.isoformat(),
            "registry_size": len(system.profiles),
            "scenario_child": SCENARIO_CHILD,
            "disclaimer": DISCLAIMER,
        },
        "agents": [
            {**agent.describe(), "actions": sum(1 for a in journey if a["agent"] == agent.key)}
            for agent in system.agents
        ],
        "triggers": [{"type": key, **value} for key, value in TRIGGERS.items()],
        "steps": steps,
        "children": [profile_card(system.get(child_id), as_of) for child_id, *_ in PILOT],
        "census": build_census(system.profiles.values(), as_of),
        "audit": journey,
        "labels": {
            "parties": PARTIES, "fields": FIELDS, "basis": BASIS, "stages": STAGE_LABELS,
            "nationalities": NATIONALITIES, "residencies": RESIDENCIES,
            "conditions": {key: value["label"] for key, value in CONDITIONS.items()},
            "strengths": STRENGTHS, "need_kinds": NEED_KINDS, "gifted": GIFTED,
            "individual_fields": list(INDIVIDUAL_FIELDS),
        },
    }
