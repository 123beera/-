"""Health Agent - follows health updates and admits only approved diagnoses."""

from __future__ import annotations

from ..events import DIAGNOSIS_RECORDED, PROFILE_CHANGED, Event
from ..i18n import T
from ..knowledge import CONDITIONS
from ..models import Diagnosis
from .base import Agent

DEFAULT_PROVIDER = T("جهة صحية (افتراضية)", "Healthcare provider (synthetic)")


class HealthAgent(Agent):
    key = "health"
    label = T("وكيل الصحة", "Health Agent")
    function = T("متابعة التحديثات الصحية والتشخيصات المعتمدة",
                 "Follows health updates and approved diagnoses")
    subscriptions = (DIAGNOSIS_RECORDED,)

    def handle(self, event: Event) -> list[Event]:
        data = event.payload
        child_id, condition = data.get("child_id"), data.get("condition")
        profile = self.system.get(child_id)
        if not profile:
            raise ValueError(f"no profile for {child_id}")
        if condition not in CONDITIONS:
            raise ValueError(f"unknown condition: {condition!r}")

        if data.get("status", "approved") != "approved":
            self.record(event, T("أبقى التشخيص غير المعتمد خارج ملف الطفل",
                                 "Kept the unapproved diagnosis out of the child's profile"),
                        child_id=child_id, basis="not_approved")
            return []
        if condition in profile.conditions:
            self.record(event, T("تجاهل تشخيصاً مسجّلاً من قبل", "Ignored a diagnosis already on record"),
                        child_id=child_id)
            return []

        profile.diagnoses.append(Diagnosis(
            condition=condition,
            recorded_on=event.occurred_on,
            provider=data.get("provider") or DEFAULT_PROVIDER,
            clinical_note=data.get("clinical_note"),
        ))
        # Consent the guardian gave at the clinic, e.g. to refer the child onward.
        for role in data.get("guardian_consent") or ():
            profile.consents[role] = event.occurred_on
        self.record(event, T("تحقق من اعتماد التشخيص وأضافه إلى السجل الصحي",
                             "Verified the diagnosis is approved and added it to the health record"),
                    child_id=child_id, fields=("condition", "diagnosis_date", "provider", "clinical_note"))
        return [self.follow_up(event, PROFILE_CHANGED, child_id=child_id, reason="diagnosis")]
