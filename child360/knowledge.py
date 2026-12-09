"""Reference vocabulary: nationalities, stages, conditions, recipients, data fields.

The support needs listed per condition are general, non-clinical accommodations
used to seed the prototype. A real deployment would replace this module with the
approved service catalogue of the participating entities.
"""

from __future__ import annotations

from .i18n import T

EMIRATI = "emirati"
RESIDENT = "resident"

NATIONALITIES = {
    EMIRATI: T("إماراتي", "Emirati"),
    RESIDENT: T("مقيم", "Resident"),
}

RESIDENCIES = {
    "sharjah_city": T("مدينة الشارقة", "Sharjah City"),
    "khorfakkan": T("خورفكان", "Khorfakkan"),
    "kalba": T("كلباء", "Kalba"),
    "dhaid": T("الذيد", "Al Dhaid"),
}

# Stages a child moves through, in order.
EARLY_INTERVENTION = "early_intervention"
NURSERY = "nursery"
SCHOOL = "school"
STAGES = (EARLY_INTERVENTION, NURSERY, SCHOOL)

STAGE_LABELS = {
    EARLY_INTERVENTION: T("التدخل المبكر", "Early intervention"),
    NURSERY: T("الحضانة", "Nursery"),
    SCHOOL: T("المدرسة", "School"),
}

AUTISM = "autism"
SPEECH_DELAY = "speech_delay"
DEVELOPMENTAL_DELAY = "developmental_delay"
HEARING_IMPAIRMENT = "hearing_impairment"

CONDITIONS = {
    AUTISM: {
        "label": T("التوحد", "Autism"),
        "clinical": T("توحد مشخّص سريرياً", "Clinically diagnosed autism"),
        "needs": [
            T("خطة دعم فردية", "Individualized support plan"),
            T("روتين يومي ثابت ووسائل بصرية", "Predictable routines and visual supports"),
            T("تهيئة تدريجية للبيئة الجديدة", "Gradual familiarization with the new setting"),
            T("تنسيق مع أخصائيي النطق والعلاج الوظيفي", "Coordination with speech and occupational therapy"),
        ],
    },
    SPEECH_DELAY: {
        "label": T("تأخر النطق", "Speech delay"),
        "clinical": T("تأخر نطق مشخّص سريرياً", "Clinically diagnosed speech delay"),
        "needs": [
            T("متابعة جلسات علاج النطق واللغة", "Ongoing speech and language therapy"),
            T("أنشطة صفية غنية باللغة", "Language-rich classroom activities"),
            T("مراجعة دورية للتقدّم", "Periodic progress review"),
        ],
    },
    DEVELOPMENTAL_DELAY: {
        "label": T("تأخر نمائي", "Developmental delay"),
        "clinical": T("تأخر نمائي مشخّص سريرياً", "Clinically diagnosed developmental delay"),
        "needs": [
            T("برنامج تدخل مبكر", "Early intervention programme"),
            T("خطة خدمات أسرية فردية", "Individualized family service plan"),
            T("إعادة تقييم نمائي دوري", "Periodic developmental reassessment"),
        ],
    },
    HEARING_IMPAIRMENT: {
        "label": T("ضعف السمع", "Hearing impairment"),
        "clinical": T("ضعف سمع مشخّص سريرياً", "Clinically diagnosed hearing impairment"),
        "needs": [
            T("مقعد قريب من المعلمة", "Seating close to the teacher"),
            T("وسائل سمعية مساعدة وإشارات بصرية", "Assistive listening devices and visual cues"),
            T("تنسيق مع أخصائي السمعيات", "Coordination with audiology"),
        ],
    },
}

# What a child is good at, as the family and the nursery observe it. Every child has at
# least one; strengths sit on the profile next to needs so that no child is a diagnosis only.
STRENGTHS = {
    "building": T("البناء والتركيب", "Building and construction"),
    "art": T("الرسم والفنون", "Drawing and art"),
    "music": T("الموسيقى والإيقاع", "Music and rhythm"),
    "language": T("اللغة والحكايات", "Language and stories"),
    "numbers": T("الأرقام والألغاز", "Numbers and puzzles"),
    "movement": T("الحركة والرياضة", "Movement and sport"),
    "nature": T("الطبيعة والاستكشاف", "Nature and exploring"),
    "social": T("التعاون والقيادة", "Kindness and leadership"),
}
GIFTED = T("موهبة لافتة", "Notable gift")

# Kinds of need. Not every need is a difficulty: a gifted child needs enrichment.
SUPPORT = "support"
ENRICHMENT = "enrichment"
ROUTINE = "routine"
NEED_KINDS = {
    SUPPORT: T("دعم متخصص", "Specialist support"),
    ENRICHMENT: T("إثراء ورعاية موهبة", "Enrichment for a gift"),
    ROUTINE: T("متابعة نمو دورية", "Routine development follow-up"),
}

NO_CONDITION = T("لا توجد حالة محددة", "No identified condition")
ROUTINE_NEEDS = [T("متابعة النمو الدورية", "Routine developmental follow-up")]

# One recommended action per upcoming transition for a child with an identified condition.
RECOMMENDED_ACTIONS = {
    EARLY_INTERVENTION: T(
        "إحالة الطفل إلى خدمات التدخل المبكر في مدينة الشارقة للخدمات الإنسانية.",
        "Refer the child to SCHS early intervention services.",
    ),
    NURSERY: T(
        "تنسيق الدعم الفردي مع الحضانة.",
        "Coordinate individualized support with the nursery.",
    ),
    SCHOOL: T(
        "مشاركة ملخص الاحتياجات التعليمية مع المدرسة.",
        "Share the educational needs summary with the school.",
    ),
}
ROUTINE_ACTION = T(
    "لا إجراء إضافي؛ تستمر متابعة النمو الدورية.",
    "No additional action; routine developmental follow-up continues.",
)

# Who data comes from and who it goes to.
PARTIES = {
    "icp": T("ICP – بيانات الهوية", "ICP – identity data"),
    "health": T("الجهات الصحية", "Healthcare providers"),
    "nursery": T("الحضانة", "Nursery"),
    "school": T("المدرسة", "School"),
    "schs": T("مدينة الشارقة للخدمات الإنسانية (SCHS)", "Sharjah City for Humanitarian Services (SCHS)"),
    "social_services": T("الخدمات الاجتماعية", "Social services"),
    "guardian": T("ولي الأمر", "Guardian"),
    "nurseries_sector": T("قطاع الحضانات", "Nurseries sector"),
    "schools_sector": T("قطاع المدارس", "Schools sector"),
    "planning": T("دورة التخطيط السنوية", "Annual planning cycle"),
}

# Every data field the profile can expose, for the shared / withheld lists.
FIELDS = {
    "child_id": T("رقم الطفل", "Child ID"),
    "dob": T("تاريخ الميلاد", "Date of birth"),
    "age": T("العمر", "Age"),
    "nationality": T("الجنسية", "Nationality"),
    "residency": T("مكان الإقامة", "Residency"),
    "condition": T("الحالة", "Condition"),
    "diagnosis_date": T("تاريخ التشخيص", "Diagnosis date"),
    "provider": T("الجهة المشخِّصة", "Diagnosing provider"),
    "clinical_note": T("الملاحظات السريرية", "Clinical notes"),
    "support_needs": T("احتياجات الدعم", "Support needs"),
    "recommended_action": T("الإجراء الموصى به", "Recommended action"),
    "upcoming_transition": T("الانتقال القادم", "Upcoming transition"),
    "start_date": T("تاريخ بدء الدوام", "Start date"),
    "aggregate_counts": T("أعداد مجمّعة", "Aggregate counts"),
}

# Why a piece of data did or did not leave the profile.
BASIS = {
    "internal": T("تحديث داخلي للملف", "Internal profile update"),
    "consent": T("موافقة ولي الأمر", "Guardian consent"),
    "no_consent": T("لم تُشارك: لا توجد موافقة", "Withheld: no consent on file"),
    "aggregate": T("بيانات مجمّعة دون بيانات تعريفية", "De-identified aggregate"),
    "not_approved": T("لم تُعتمد: تشخيص غير مؤكد", "Not accepted: diagnosis not approved"),
}


def label(table: dict, key: str | None) -> dict:
    if key is None:
        return T("—", "—")
    return table.get(key, T(key, key))
