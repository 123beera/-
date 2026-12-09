"""What every agent shares: a name, the events it listens to, and access to the core."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from ..events import Event

if TYPE_CHECKING:
    from ..system import Child360


def as_date(value) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value))


class Agent:
    key = ""
    label: dict = {}
    function: dict = {}
    subscriptions: tuple[str, ...] = ()

    def __init__(self, system: "Child360"):
        self.system = system

    def handle(self, event: Event) -> list[Event]:
        raise NotImplementedError

    def record(self, event: Event, action: dict, **details) -> None:
        self.system.record(self.key, event, action, **details)

    def follow_up(self, event: Event, event_type: str, **payload) -> Event:
        return Event(event_type, event.occurred_on, payload, source=self.key)

    def describe(self) -> dict:
        return {"key": self.key, "label": self.label, "function": self.function,
                "subscriptions": list(self.subscriptions)}
