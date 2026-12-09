"""Child Profile Agent - keeps a current summary of the child's situation and needs."""

from __future__ import annotations

from ..events import PROFILE_CHANGED, SUMMARY_UPDATED, Event
from ..i18n import T
from .base import Agent

ACTIONS = {
    "created": T("أعدّ الملخص الأول لحالة الطفل", "Prepared the child's first summary"),
    "identity": T("حدّث الملخص بعد تغيّر بيانات الهوية", "Refreshed the summary after the identity change"),
    "diagnosis": T("حدّث ملخص حالة الطفل واحتياجاته", "Updated the summary of the child's situation and needs"),
    "review": T("حدّث الملخص في المراجعة الدورية", "Refreshed the summary in the periodic review"),
    "enrollment": T("حدّث الملخص بعد تسجيل المرحلة القادمة",
                    "Refreshed the summary after the next stage was registered"),
}


class ChildProfileAgent(Agent):
    key = "profile"
    label = T("وكيل ملف الطفل", "Child Profile Agent")
    function = T("إعداد ملخص متجدد عن حالة الطفل واحتياجاته",
                 "Keeps a rolling summary of the child's situation and needs")
    subscriptions = (PROFILE_CHANGED,)

    def handle(self, event: Event) -> list[Event]:
        child_id, reason = event.payload["child_id"], event.payload["reason"]
        profile = self.system.get(child_id)
        profile.summary = self.system.summarizer.summarize(profile, event.occurred_on)
        self.record(event, ACTIONS[reason], child_id=child_id,
                    fields=("support_needs", "recommended_action", "upcoming_transition"))
        return [self.follow_up(event, SUMMARY_UPDATED, child_id=child_id, reason=reason)]
