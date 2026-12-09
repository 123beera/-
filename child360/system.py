"""The Child 360 core: the profile registry, the event bus, the audit trail and the outbox."""

from __future__ import annotations

from collections import defaultdict, deque
from datetime import date

from .events import PROFILE_CHANGED, Event
from .models import ChildProfile
from .summarizer import RuleBasedSummarizer

MAX_EVENTS_PER_TRIGGER = 50


class Child360:
    def __init__(self, summarizer=None):
        from .agents import build_agents  # agents import this module for typing

        self.profiles: dict[str, ChildProfile] = {}
        self.audit: list[dict] = []
        self.notifications: list[dict] = []
        self.forecasts: list[dict] = []
        self.summarizer = summarizer or RuleBasedSummarizer()
        self.agents = build_agents(self)
        self._subscribers = defaultdict(list)
        for agent in self.agents:
            for event_type in agent.subscriptions:
                self._subscribers[event_type].append(agent)
        self._event_seq = 0

    # -- event bus ---------------------------------------------------------

    def dispatch(self, event: Event) -> dict:
        """Deliver an external trigger and every event it causes, in order.

        Returns the agent actions and notifications this trigger produced.
        """
        if event.type not in self._subscribers:
            raise ValueError(f"no agent listens to {event.type!r}")
        audit_from, outbox_from = len(self.audit), len(self.notifications)
        queue, handled = deque([event]), 0
        while queue:
            current = queue.popleft()
            handled += 1
            if handled > MAX_EVENTS_PER_TRIGGER:
                raise RuntimeError("event loop did not settle")
            self._event_seq += 1
            current.id = self._event_seq
            for agent in self._subscribers.get(current.type, ()):
                for follow_up in agent.handle(current) or ():
                    follow_up.caused_by = current.id
                    queue.append(follow_up)
        return {
            "event": {"type": event.type, "source": event.source, "date": event.occurred_on.isoformat()},
            "actions": self.audit[audit_from:],
            "notifications": self.notifications[outbox_from:],
        }

    def review(self, on: date) -> list[str]:
        """Refresh summaries that the passing of time has made stale.

        A summary written when a child was 1 must not still say "early intervention" when the
        child is 5. A scheduler calls this; it hands each stale profile to the Child Profile Agent.
        """
        refreshed = []
        for profile in list(self.profiles.values()):
            summary = profile.summary
            if not summary or summary.as_of >= on:
                continue
            if (summary.upcoming_transition != profile.upcoming_transition(on)
                    or profile.age_on(summary.as_of) != profile.age_on(on)):
                self.dispatch(Event(PROFILE_CHANGED, on, {"child_id": profile.child_id, "reason": "review"},
                                    source="clock"))
                refreshed.append(profile.child_id)
        return refreshed

    # -- shared services the agents use --------------------------------------

    def get(self, child_id: str) -> ChildProfile | None:
        return self.profiles.get(child_id)

    def record(self, agent: str, event: Event, action: dict, *, child_id: str | None = None,
               recipient: str | None = None, fields: tuple | list = (), basis: str = "internal") -> None:
        """Append one line to the audit trail: who did what, with which data, on what basis."""
        self.audit.append({
            "seq": len(self.audit) + 1,
            "date": event.occurred_on.isoformat(),
            "agent": agent,
            "trigger": event.type,
            "action": action,
            "child_id": child_id,
            "recipient": recipient,
            "fields": list(fields),
            "basis": basis,
        })

    def send(self, agent: str, on: date, *, recipient: str, kind: str, subject: dict, body: dict,
             child_id: str | None = None, facility: dict | None = None,
             shared: dict | None = None, withheld: list | None = None, basis: str) -> dict:
        """Put a notification in the outbox. Delivery to real systems is out of scope here."""
        notification = {
            "id": len(self.notifications) + 1,
            "date": on.isoformat(),
            "agent": agent,
            "recipient": recipient,
            "facility": facility,
            "kind": kind,
            "child_id": child_id,
            "subject": subject,
            "body": body,
            "shared": [{"field": f, "value": v} for f, v in (shared or {}).items()],
            "withheld": list(withheld or []),
            "basis": basis,
        }
        self.notifications.append(notification)
        return notification
