"""Events: the five external triggers, and the internal ones agents use to hand work on."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .i18n import T

# External triggers (what the outside world tells the system).
BIRTH_REGISTERED = "birth.registered"
IDENTITY_UPDATED = "identity.updated"
DIAGNOSIS_RECORDED = "diagnosis.recorded"
NURSERY_REGISTERED = "nursery.registered"
SCHOOL_REGISTERED = "school.registered"
ANNUAL_PLANNING = "planning.annual_cycle"

# Internal events (what one agent tells the others).
PROFILE_CHANGED = "profile.changed"
SUMMARY_UPDATED = "summary.updated"

TRIGGERS = {
    BIRTH_REGISTERED: {
        "label": T("ولادة جديدة", "New birth"),
        "action": T("إنشاء ملف للطفل", "Create the child's profile"),
        "source": "icp",
    },
    DIAGNOSIS_RECORDED: {
        "label": T("تشخيص طبي جديد", "New medical diagnosis"),
        "action": T("تحديث ملخص حالة الطفل", "Update the child's summary"),
        "source": "health",
    },
    NURSERY_REGISTERED: {
        "label": T("تسجيل في الحضانة", "Nursery registration"),
        "action": T(
            "إخطار الحضانة باحتياجات الطفل ذات الصلة، وفق الصلاحيات",
            "Notify the nursery of the child's relevant needs, within permissions",
        ),
        "source": "nursery",
    },
    SCHOOL_REGISTERED: {
        "label": T("تسجيل في المدرسة", "School registration"),
        "action": T("مشاركة ملخص الاحتياجات التعليمية", "Share the educational needs summary"),
        "source": "school",
    },
    ANNUAL_PLANNING: {
        "label": T("دورة التخطيط السنوية", "Annual planning cycle"),
        "action": T(
            "إرسال توقعات أعداد الأطفال للجهات المعنية",
            "Send child-number forecasts to the concerned entities",
        ),
        "source": "planning",
    },
}


@dataclass
class Event:
    type: str
    occurred_on: date
    payload: dict = field(default_factory=dict)
    source: str = ""
    id: int = 0
    caused_by: int | None = None
