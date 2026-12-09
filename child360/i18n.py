"""Bilingual text helpers. Every user-facing string is an {"ar", "en"} pair."""

from __future__ import annotations

from datetime import date

AR_MONTHS = (
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
)
EN_MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


def T(ar: str, en: str) -> dict:
    return {"ar": ar, "en": en}


def fmt(template: dict, **values) -> dict:
    """Fill a bilingual template. A bilingual value contributes its own language."""
    out = {}
    for lang in ("ar", "en"):
        picked = {k: (v[lang] if isinstance(v, dict) else v) for k, v in values.items()}
        out[lang] = template[lang].format(**picked)
    return out


def join(items: list[dict]) -> dict:
    return {"ar": "، ".join(i["ar"] for i in items), "en": ", ".join(i["en"] for i in items)}


def age_text(years: int) -> dict:
    if years <= 0:
        return T("أقل من سنة", "under 1 year")
    if years == 1:
        return T("سنة واحدة", "1 year")
    if years == 2:
        return T("سنتان", "2 years")
    if years <= 10:
        return T(f"{years} سنوات", f"{years} years")
    return T(f"{years} سنة", f"{years} years")


def date_text(d: date) -> dict:
    return T(f"{d.day} {AR_MONTHS[d.month - 1]} {d.year}", f"{d.day} {EN_MONTHS[d.month - 1]} {d.year}")


def month_text(d: date) -> dict:
    return T(f"{AR_MONTHS[d.month - 1]} {d.year}", f"{EN_MONTHS[d.month - 1]} {d.year}")
