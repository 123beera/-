"""Transition Agent - prepares the next setting before the child arrives.

It shares a need-to-know view of the profile with the receiving entity, and only
when the guardian has consented to that entity seeing it.
"""

from __future__ import annotations

from ..access import INDIVIDUAL_FIELDS, build_view, has_consent, withheld
from ..events import NURSERY_REGISTERED, PROFILE_CHANGED, SCHOOL_REGISTERED, SUMMARY_UPDATED, Event
from ..i18n import T, date_text, fmt
from ..knowledge import EARLY_INTERVENTION, NURSERY, PARTIES, SCHOOL
from ..models import ChildProfile, Enrollment
from .base import Agent, as_date

STAGE_OF = {NURSERY_REGISTERED: NURSERY, SCHOOL_REGISTERED: SCHOOL}
DEFAULT_FACILITY = {
    NURSERY: T("حضانة (افتراضية)", "Nursery (synthetic)"),
    SCHOOL: T("مدرسة (افتراضية)", "School (synthetic)"),
}
RECORDED = {
    NURSERY: T("سجّل انتقال الطفل القادم إلى الحضانة", "Recorded the child's upcoming move to nursery"),
    SCHOOL: T("سجّل انتقال الطفل القادم إلى المدرسة", "Recorded the child's upcoming move to school"),
}
SUBJECTS = {
    "schs": T("إحالة إلى خدمات التدخل المبكر", "Referral to early intervention services"),
    NURSERY: T("إشعار استباقي: طفل قادم يحتاج دعماً فردياً",
               "Advance notice: an incoming child needs individualized support"),
    SCHOOL: T("ملخص الاحتياجات التعليمية لطفل قادم", "Educational needs summary for an incoming child"),
}


class TransitionAgent(Agent):
    key = "transition"
    label = T("وكيل الانتقال", "Transition Agent")
    function = T("تنسيق انتقال الطفل إلى الحضانة والمدرسة والجهات المعنية",
                 "Coordinates the child's move to nursery, school and the concerned entities")
    subscriptions = (NURSERY_REGISTERED, SCHOOL_REGISTERED, SUMMARY_UPDATED)

    def handle(self, event: Event) -> list[Event]:
        if event.type in STAGE_OF:
            return self._register(event)
        profile = self.system.get(event.payload["child_id"])
        reason = event.payload["reason"]
        if reason == "enrollment":
            self._prepare_setting(event, profile)
        elif reason == "diagnosis":
            self._act_on_diagnosis(event, profile)
        return []

    def _register(self, event: Event) -> list[Event]:
        data, stage = event.payload, STAGE_OF[event.type]
        profile = self.system.get(data.get("child_id"))
        if not profile:
            raise ValueError(f"no profile for {data.get('child_id')}")
        start = as_date(data["start_date"])
        if start <= event.occurred_on:
            raise ValueError("start date must be after the registration date")
        profile.enrollments.append(Enrollment(
            stage=stage, facility=data.get("facility") or DEFAULT_FACILITY[stage],
            registered_on=event.occurred_on, start_date=start,
        ))
        if data.get("guardian_consent"):
            profile.consents[stage] = event.occurred_on
        self.record(event, RECORDED[stage], child_id=profile.child_id,
                    fields=("upcoming_transition", "start_date"))
        return [self.follow_up(event, PROFILE_CHANGED, child_id=profile.child_id, reason="enrollment")]

    def _prepare_setting(self, event: Event, profile: ChildProfile) -> None:
        pending = profile.pending_enrollment(event.occurred_on)
        if not profile.conditions:
            self.record(event, T("لا احتياجات دعم مسجّلة؛ لم يُرسل أي إشعار",
                                 "No support needs on record; nothing was sent"),
                        child_id=profile.child_id)
            return
        self._share(event, profile, role=pending.stage, facility=pending.facility)

    def _act_on_diagnosis(self, event: Event, profile: ChildProfile) -> None:
        acted = False
        if profile.upcoming_transition(event.occurred_on) == EARLY_INTERVENTION:
            self._share(event, profile, role="schs")
            acted = True
        pending = profile.pending_enrollment(event.occurred_on)
        if pending:
            self._share(event, profile, role=pending.stage, facility=pending.facility)
            acted = True
        if not acted:
            self.record(event, T("لا انتقال قريب؛ ستُشارك الاحتياجات عند تسجيل المرحلة القادمة",
                                 "No transition is due yet; needs will be shared when the next stage is registered"),
                        child_id=profile.child_id)

    def _share(self, event: Event, profile: ChildProfile, *, role: str, facility: dict | None = None) -> None:
        recipient = PARTIES[role]
        if not has_consent(profile, role):
            self.system.send(
                self.key, event.occurred_on, recipient="guardian", kind="consent_request",
                child_id=profile.child_id,
                subject=fmt(T("طلب موافقة على مشاركة احتياجات الطفل مع {to}",
                              "Consent request: share the child's needs with {to}"), to=recipient),
                body=T("لن تُشارك أي بيانات فردية قبل تسجيل الموافقة.",
                       "No individual data is shared until consent is on file."),
                withheld=list(INDIVIDUAL_FIELDS), basis="no_consent",
            )
            self.record(event, fmt(T("حجب بيانات الطفل عن {to} وطلب موافقة ولي الأمر",
                                     "Withheld the child's data from {to} and asked the guardian for consent"),
                                   to=recipient),
                        child_id=profile.child_id, recipient=role, basis="no_consent")
            return

        view = build_view(profile, role, event.occurred_on)
        pending = profile.pending_enrollment(event.occurred_on)
        if role == "schs":
            body = fmt(T("الطفل {id} شُخّص حديثاً وعمره {age}. {action}",
                         "Child {id} has a new diagnosis at age {age}. {action}"),
                       id=profile.child_id, age=view["age"], action=profile.summary.recommended_action)
        else:
            body = fmt(T("ينضم الطفل {id} في {start}. {action}", "Child {id} joins on {start}. {action}"),
                       id=profile.child_id, start=date_text(pending.start_date),
                       action=profile.summary.recommended_action)
        self.system.send(
            self.key, event.occurred_on, recipient=role, facility=facility,
            kind="referral" if role == "schs" else "transition_notice",
            child_id=profile.child_id, subject=SUBJECTS[role], body=body,
            shared=view, withheld=withheld(role), basis="consent",
        )
        if role == "schs":
            action = fmt(T("أحال الطفل إلى {to} مع احتياجاته ذات الصلة",
                           "Referred the child to {to} with the relevant needs"), to=recipient)
        else:
            action = fmt(T("أخطر {to} باحتياجات الطفل ذات الصلة",
                           "Notified {to} of the child's relevant needs"), to=facility or recipient)
        self.record(event, action, child_id=profile.child_id, recipient=role,
                    fields=tuple(view), basis="consent")

