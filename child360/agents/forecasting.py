"""Forecasting Agent - tells the concerned entities how many children to plan for."""

from __future__ import annotations

from ..events import ANNUAL_PLANNING, Event
from ..forecasting import build_forecast
from ..i18n import T, fmt, month_text
from ..knowledge import NURSERY, PARTIES, SCHOOL
from .base import Agent, as_date


def children_ar(n: int) -> str:
    """Arabic counted noun for a number of children."""
    if n == 1:
        return "طفل واحد"
    if n == 2:
        return "طفلان"
    tail = n % 100
    if 3 <= tail <= 10:
        return f"{n} أطفال"
    if 11 <= tail <= 99:
        return f"{n} طفلاً"
    return f"{n} طفل"


def children(n: int) -> dict:
    return T(children_ar(n), f"{n} child" if n == 1 else f"{n} children")


class ForecastingAgent(Agent):
    key = "forecasting"
    label = T("وكيل التنبؤ", "Forecasting Agent")
    function = T("التنبؤ بأعداد الأطفال المتوقع احتياجهم للخدمات مستقبلاً",
                 "Forecasts how many children are expected to need services")
    subscriptions = (ANNUAL_PLANNING,)

    def handle(self, event: Event) -> list[Event]:
        target = as_date(event.payload["target_date"])
        if target <= event.occurred_on:
            raise ValueError("target date must be in the future")
        forecast = build_forecast(self.system.profiles.values(), target, event.occurred_on)
        self.system.forecasts.append(forecast)
        month = month_text(target)
        self.record(event, fmt(T("احتسب توقعات {month} من سجل فيه {n} من الملفات، دون بيانات تعريفية",
                                 "Computed the {month} forecast from {n} profiles, without identifiers"),
                               month=month, n=forecast["registry_size"]),
                    fields=("aggregate_counts",), basis="aggregate")

        subject = fmt(T("توقعات الطلب على الخدمات – {month}", "Service demand forecast – {month}"), month=month)
        self._send(event, "schs", subject, fmt(
            T("{n} يُتوقع احتياجهم للخدمات في {month}، موزعين حسب الحالة والجنسية والمرحلة.",
              "{n} expected to need services in {month}, broken down by condition, nationality and stage."),
            n=children(forecast["total"]), month=month), children(forecast["total"]))
        stage_totals = {row["stage"]: row["total"] for row in forecast["by_stage"]}
        for stage, sector in ((NURSERY, "nurseries_sector"), (SCHOOL, "schools_sector")):
            count = stage_totals[stage]
            if not count:  # zero, or suppressed as a small cell
                continue
            self._send(event, sector, subject, fmt(
                T("{n} من ذوي الحالات المحددة يُتوقع وجودهم في مرحلة {stage} في {month}.",
                  "{n} with an identified condition expected at the {stage} stage in {month}."),
                n=children(count), month=month,
                stage=T("الحضانة" if stage == NURSERY else "المدرسة", "nursery" if stage == NURSERY else "school")),
                children(count))
        return []

    def _send(self, event: Event, recipient: str, subject: dict, body: dict, count: dict) -> None:
        self.system.send(self.key, event.occurred_on, recipient=recipient, kind="forecast",
                         subject=subject, body=body, shared={"aggregate_counts": count}, basis="aggregate")
        self.record(event, fmt(T("أرسل التوقعات المجمّعة إلى {to}", "Sent the aggregate forecast to {to}"),
                               to=PARTIES[recipient]),
                    recipient=recipient, fields=("aggregate_counts",), basis="aggregate")
