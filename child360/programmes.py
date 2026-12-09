"""Community programmes: match what Sharjah already runs for children to the families who need it.

Sharjah's government bodies run festivals, camps, museums and specialist services for young
children, but many parents never hear of the ones that fit their child. This module reads a
curated list of real programmes (data/sharjah_programmes.csv, each row with its public source)
and, for every child whose guardian opted in, picks the few that fit the child's age, observed
strengths, gift and needs. It stands apart from the five agents: it only reads profiles.

Rules it keeps:
- Only programmes running now (ongoing, or confirmed dates soon) become notifications. Programmes
  whose next dates are only expected go on a watch list; no date is ever invented.
- At most MAX_PER_MONTH suggestions per child, best first.
- The notification line never names a condition, so a lock screen reveals nothing. The reason a
  service was suggested is shown only inside the app.
- Organisers see demand counts only, with groups smaller than MIN_CELL suppressed.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable

from .forecasting import MIN_CELL, _cell
from .i18n import T, fmt, join, month_text
from .knowledge import CONDITIONS, STRENGTHS
from .models import ChildProfile

DATA = Path(__file__).parent / "data" / "sharjah_programmes.csv"

MAX_PER_MONTH = 3
NOW_DAYS = 60       # confirmed dates this close become a notification
WATCH_DAYS = 365    # expected dates within a year go on the watch list
THRESHOLD = 3.0     # a programme must score at least this to be suggested

AREA_OF_RESIDENCY = {"sharjah_city": "sharjah_city", "khorfakkan": "east_coast",
                     "kalba": "east_coast", "dhaid": "central"}

RULES = [
    T("الأسرة تختار الاشتراك، ويمكنها الإيقاف في أي وقت.",
      "The family opts in and can stop at any time."),
    T("ثلاثة اقتراحات في الشهر بحد أقصى، الأنسب أولاً.",
      "At most three suggestions a month, best first."),
    T("نص الإشعار لا يذكر أي تشخيص؛ سبب الاقتراح يظهر داخل التطبيق فقط.",
      "The notification never names a diagnosis; the reason shows only inside the app."),
    T("لا نخترع مواعيد: الفعالية المتوقعة تبقى في قائمة المتابعة حتى تعلن الجهة موعدها.",
      "No invented dates: an expected programme stays on the watch list until its organiser announces it."),
    T("الجهات المنظمة ترى أعداداً مجمّعة فقط، وتُحجب المجموعات الصغيرة.",
      "Organisers see aggregate counts only; small groups are suppressed."),
]


@dataclass(frozen=True)
class Programme:
    id: str
    name: dict
    organizer: dict
    kind: str
    schedule: str
    window_start: date | None
    window_end: date | None
    dates_status: str          # ongoing | confirmed | expected
    area: str                  # sharjah_city | east_coast | central | emirate
    venue: str
    age_min_months: int
    age_max_months: int
    cost: str                  # free | paid | unknown
    strengths: tuple[str, ...]
    needs: tuple[str, ...]
    gifted_fit: bool
    family_wide: bool
    official_url: str
    source_url: str
    checked_on: date
    note: str

    @property
    def is_service(self) -> bool:
        return bool(self.needs) and not self.strengths


def _day(text: str) -> date | None:
    return date.fromisoformat(text) if text else None


def _tags(text: str) -> tuple[str, ...]:
    return tuple(t for t in text.split(";") if t)


def load_programmes(path: Path = DATA) -> list[Programme]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        p = Programme(
            id=r["id"], name=T(r["name_ar"], r["name_en"]), organizer=T(r["organizer_ar"], r["organizer_en"]),
            kind=r["kind"], schedule=r["schedule"], window_start=_day(r["window_start"]),
            window_end=_day(r["window_end"]), dates_status=r["dates_status"], area=r["area"],
            venue=r["venue_ar"], age_min_months=int(r["age_min_months"]), age_max_months=int(r["age_max_months"]),
            cost=r["cost"], strengths=_tags(r["strengths"]), needs=_tags(r["needs"]),
            gifted_fit=r["gifted_fit"] == "yes", family_wide=r["family_wide"] == "yes",
            official_url=r["official_url"], source_url=r["source_url"], checked_on=date.fromisoformat(r["checked_on"]), note=r["note_ar"],
        )
        unknown = (set(p.strengths) - set(STRENGTHS)) | (set(p.needs) - set(CONDITIONS))
        if unknown:
            raise ValueError(f"{p.id}: unknown tags {sorted(unknown)}")
        if p.dates_status != "ongoing" and not (p.window_start and p.window_end):
            raise ValueError(f"{p.id}: a dated programme needs a window")
        out.append(p)
    return out


def months_old(dob: date, on: date) -> int:
    return (on.year - dob.year) * 12 + (on.month - dob.month) - (on.day < dob.day)


def _timing(p: Programme, on: date) -> tuple[str | None, date]:
    """('now' | 'watch' | None, the day the child's age is checked on)."""
    if p.dates_status == "ongoing":
        return "now", on
    if p.window_end < on:
        return None, on
    starts = max(p.window_start, on)
    if p.dates_status == "confirmed" and p.window_start <= on + timedelta(days=NOW_DAYS):
        return "now", starts
    if p.dates_status == "expected" and p.window_start <= on + timedelta(days=WATCH_DAYS):
        return "watch", starts
    return None, on


def score(p: Programme, child: ChildProfile, on: date, name: dict | None = None) -> tuple[float, list[dict]]:
    """How well a programme fits a child, and the reasons, in the order a parent should read them."""
    name = name or T("طفلكم", "your child")
    reasons: list[dict] = []
    s = 0.0
    shared = [k for k in p.strengths if k in child.strengths][:2]
    if shared:
        s += 2 * len(shared)
        reasons.append(fmt(T("تناسب اهتمامات {n}: {x}", "Fits what {n} loves: {x}"),
                           n=name, x=join([STRENGTHS[k] for k in shared])))
    if child.gifted and p.gifted_fit:
        s += 2
        reasons.append(T("فيها إثراء للأطفال الموهوبين", "Offers enrichment for gifted children"))
    fitting = [c for c in child.conditions if c in p.needs]
    if fitting:
        s += 3
        reasons.append(T("خدمة متخصصة قد تفيد أسرتكم، مقترحة من ملف طفلكم",
                         "A specialist service that may help your family, suggested from your child's file"))
    if p.family_wide:
        s += 1
    home = AREA_OF_RESIDENCY.get(child.residency)
    if p.area == "emirate" or p.area == home:
        s += 1
        if p.area == home and home != "sharjah_city":
            reasons.append(T("قريبة من سكنكم", "Close to where you live"))
    if p.cost == "free":
        s += 0.5
        reasons.append(T("مجانية", "Free"))
    return s, reasons


def _when(p: Programme) -> dict:
    if p.dates_status == "ongoing":
        return T("متاحة طوال العام", "Open all year")
    m = month_text(p.window_start)
    if p.dates_status == "expected":
        return fmt(T("متوقعة في {m} — ننبهكم عند إعلان الموعد", "Expected in {m}. We will tell you when dates are announced"), m=m)
    return fmt(T("تبدأ في {m}", "Starts in {m}"), m=m)


def _headline(p: Programme, name: dict) -> dict:
    """The lock-screen line: never a diagnosis."""
    if p.is_service:
        # A service's own name can reveal a condition, so the line names neither.
        return T("اقتراح جديد من إشراقة: خدمة حكومية في الشارقة قد تفيد أسرتكم. التفاصيل داخل التطبيق.",
                 "New from Ishraqa: a Sharjah government service that may help your family. Details in the app.")
    return fmt(T("فعالية في الشارقة تناسب {n}: {p}", "A Sharjah programme for {n}: {p}"), n=name, p=p.name)


def suggest(child: ChildProfile, programmes: Iterable[Programme], on: date,
            name: dict | None = None) -> dict:
    """Notifications (now) and a watch list (expected dates) for one child."""
    name = name or T("طفلكم", "your child")
    picks = {"now": [], "watch": []}
    for p in programmes:
        when, age_day = _timing(p, on)
        if when is None:
            continue
        age = months_old(child.dob, age_day)
        if not p.age_min_months <= age <= p.age_max_months:
            continue
        s, reasons = score(p, child, on, name)
        if s < THRESHOLD:
            continue
        picks[when].append({
            "id": p.id, "score": s, "programme": p.name, "organizer": p.organizer,
            "headline": _headline(p, name), "reasons": reasons, "when": _when(p),
            "venue": p.venue, "cost": p.cost, "source": p.source_url, "official": p.official_url,
            "service": p.is_service, "status": p.dates_status, "organizer_id": p.organizer["en"],
            "ages": (p.age_min_months, p.age_max_months), "note": p.note,
        })
    for key in picks:
        picks[key].sort(key=lambda x: (-x["score"], x["id"]))
    # One place once: an upcoming season at a venue already suggested now is left out.
    venues = {x["venue"] for x in picks["now"][:MAX_PER_MONTH]}
    picks["watch"] = [x for x in picks["watch"] if x["venue"] not in venues]
    for key in picks:
        picks[key] = picks[key][:MAX_PER_MONTH]
    return {"child_id": child.child_id, "age_months": months_old(child.dob, on), **picks}


def family_digest(profiles: Iterable[ChildProfile], on: date, opted_in: set[str],
                  programmes: list[Programme] | None = None, names: dict | None = None) -> list[dict]:
    """This month's suggestions for every child whose guardian opted in."""
    programmes = programmes if programmes is not None else load_programmes()
    names = names or {}
    return [suggest(c, programmes, on, names.get(c.child_id))
            for c in profiles if c.child_id in opted_in]


def organiser_demand(profiles: Iterable[ChildProfile], on: date,
                     programmes: list[Programme] | None = None, min_cell: int = MIN_CELL) -> list[dict]:
    """For each programme, how many children in the registry it fits: what an organiser plans with."""
    programmes = programmes if programmes is not None else load_programmes()
    profiles = list(profiles)
    rows = []
    for p in programmes:
        when, age_day = _timing(p, on)
        if when is None:
            continue
        fit = 0
        for child in profiles:
            if child.dob > on:
                continue
            if not p.age_min_months <= months_old(child.dob, age_day) <= p.age_max_months:
                continue
            if score(p, child, on)[0] >= THRESHOLD:
                fit += 1
        rows.append({"id": p.id, "programme": p.name, "organizer": p.organizer, "status": p.dates_status,
                     "when": _when(p), "children": _cell(fit, min_cell)})
    rows.sort(key=lambda r: -(r["children"] or 0))
    return rows


def pilot_registry() -> dict[str, ChildProfile]:
    """The synthetic registry with all five pilot children, for the demo and the tests."""
    from .synthetic import apply_observations, background_registry, pilot_events
    from .system import Child360

    system = Child360()
    for profile in background_registry():
        system.profiles[profile.child_id] = profile
    for event in pilot_events(skip=()):
        system.dispatch(event)
    apply_observations(system.profiles)
    return system.profiles


PILOT_IDS = ("CH001", "CH002", "CH003", "CH004", "CH005")
PILOT_NAMES = {"CH001": T("محمد", "Mohammed")}
