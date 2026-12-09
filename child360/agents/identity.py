"""Identity Agent - creates and updates the child's profile from ICP identity data."""

from __future__ import annotations

from ..events import BIRTH_REGISTERED, IDENTITY_UPDATED, PROFILE_CHANGED, Event
from ..i18n import T
from ..knowledge import NATIONALITIES, RESIDENCIES
from ..models import ChildProfile
from .base import Agent, as_date


class IdentityAgent(Agent):
    key = "identity"
    label = T("وكيل الهوية", "Identity Agent")
    function = T("إنشاء وتحديث ملف الطفل من بيانات ICP",
                 "Creates and updates the child's profile from ICP data")
    subscriptions = (BIRTH_REGISTERED, IDENTITY_UPDATED)

    def handle(self, event: Event) -> list[Event]:
        data = event.payload
        child_id = data.get("child_id")
        if not child_id:
            raise ValueError("identity data needs a child_id")
        for name, table in (("nationality", NATIONALITIES), ("residency", RESIDENCIES)):
            if name in data and data[name] not in table:
                raise ValueError(f"unknown {name}: {data[name]!r}")

        profile = self.system.get(child_id)
        if event.type == BIRTH_REGISTERED:
            if profile:
                self.record(event, T("تجاهل تسجيل ولادة مكرر لملف موجود",
                                     "Ignored a duplicate birth record for an existing profile"),
                            child_id=child_id)
                return []
            dob = as_date(data["dob"])
            if dob > event.occurred_on:
                raise ValueError("date of birth is after the registration date")
            self.system.profiles[child_id] = ChildProfile(
                child_id=child_id, dob=dob, nationality=data["nationality"],
                residency=data["residency"], created_on=event.occurred_on,
            )
            self.record(event, T("أنشأ ملف الطفل من بيانات الهوية",
                                 "Created the child's profile from identity data"),
                        child_id=child_id, fields=("child_id", "dob", "nationality", "residency"))
            return [self.follow_up(event, PROFILE_CHANGED, child_id=child_id, reason="created")]

        if not profile:
            raise ValueError(f"no profile for {child_id}")
        changed = [f for f in ("nationality", "residency") if f in data and getattr(profile, f) != data[f]]
        for name in changed:
            setattr(profile, name, data[name])
        if not changed:
            return []
        self.record(event, T("حدّث بيانات الهوية في ملف الطفل", "Updated identity data in the child's profile"),
                    child_id=child_id, fields=changed)
        return [self.follow_up(event, PROFILE_CHANGED, child_id=child_id, reason="identity")]
