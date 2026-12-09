"""The family's monthly letter: real Sharjah programmes chosen for one child, as one printable page.

Built only from the matcher's output (programmes.suggest) and the sourced CSV. Nothing in the
letter is invented: no dates the organiser has not announced, no claims about a venue that the
source does not make. A service is described without naming the child's condition.
"""

from __future__ import annotations

from datetime import date
from html import escape

from .i18n import AR_MONTHS
from .knowledge import STRENGTHS
from .models import ChildProfile
from .programmes import load_programmes, months_old, suggest

COST = {"free": "مجاني", "paid": "برسوم دخول", "unknown": "تحددها الجهة"}

MARK = ('<svg width="56" height="56" viewBox="0 0 64 64" aria-hidden="true">'
        '<path d="M32.00 16.50Q30.60 12.05 34.56 7.63" stroke="#F4C27A" stroke-width="3.6" stroke-linecap="round" fill="none"/><path d="M43.15 21.23Q44.85 17.73 50.05 17.90" stroke="#F4C27A" stroke-width="3.2" stroke-linecap="round" fill="none"/><path d="M47.49 32.54Q51.69 31.31 55.67 35.33" stroke="#F4C27A" stroke-width="3.5" stroke-linecap="round" fill="none"/><path d="M42.77 43.15Q45.97 44.58 45.61 49.42" stroke="#F4C27A" stroke-width="3.0" stroke-linecap="round" fill="none"/><path d="M31.46 47.49Q32.68 51.39 28.76 55.07" stroke="#F4C27A" stroke-width="3.4" stroke-linecap="round" fill="none"/><path d="M20.85 42.77Q19.32 46.08 14.35 45.79" stroke="#F4C27A" stroke-width="3.1" stroke-linecap="round" fill="none"/><path d="M16.51 32.54Q12.21 34.08 7.76 30.30" stroke="#F4C27A" stroke-width="3.6" stroke-linecap="round" fill="none"/><path d="M21.23 20.85Q17.81 19.22 18.02 14.11" stroke="#F4C27A" stroke-width="3.2" stroke-linecap="round" fill="none"/><path d="M43.79 32.00Q43.79 32.00 43.73 33.03Q43.67 34.06 43.25 35.00Q42.82 35.94 42.30 36.79Q41.78 37.64 41.24 38.48Q40.71 39.31 40.06 40.07Q39.40 40.82 38.55 41.35Q37.71 41.88 36.75 42.15Q35.79 42.41 34.83 42.53Q33.88 42.64 32.94 42.69Q32.00 42.74 31.07 42.67Q30.13 42.60 29.23 42.34Q28.33 42.09 27.46 41.73Q26.59 41.37 25.68 41.00Q24.76 40.62 23.82 40.14Q22.87 39.66 22.11 38.91Q21.34 38.15 21.02 37.13Q20.71 36.11 20.82 35.03Q20.93 33.95 21.16 32.98Q21.39 32.00 21.50 31.08Q21.61 30.17 21.69 29.22Q21.77 28.28 22.08 27.36Q22.38 26.44 22.96 25.68Q23.55 24.91 24.28 24.29Q25.01 23.66 25.76 23.07Q26.51 22.48 27.32 21.92Q28.13 21.36 29.06 20.97Q29.99 20.58 30.99 20.46Q32.00 20.34 33.01 20.44Q34.02 20.54 35.01 20.79Q35.99 21.04 36.89 21.51Q37.79 21.98 38.48 22.72Q39.16 23.46 39.60 24.36Q40.03 25.26 40.39 26.11Q40.74 26.95 41.25 27.70Q41.76 28.45 42.37 29.26Q42.99 30.06 43.39 31.03Z" fill="#E0A040"/><circle cx="28.2" cy="30" r="1.5" fill="#9C2542"/><circle cx="35.8" cy="29.6" r="1.5" fill="#9C2542"/><path d="M27.4 35.2Q32 39.6 36.8 34.8" stroke="#9C2542" stroke-width="1.7" stroke-linecap="round" fill="none"/></svg>')


def _years(months: int) -> str:
    y, m = divmod(months, 12)
    ys = {0: "", 1: "سنة", 2: "سنتان"}.get(y, f"{y} سنوات" if y <= 10 else f"{y} سنة")
    ms = {0: "", 1: "شهر", 2: "شهران"}.get(m, f"{m} أشهر" if m <= 10 else f"{m} شهراً")
    return " و".join(x for x in (ys, ms) if x) or "أقل من شهر"


def _ages(lo: int, hi: int) -> str:
    if lo == 0 and hi >= 216:
        return "لكل الأعمار"
    start = "من الولادة" if lo == 0 else f"من {lo // 12} سنوات" if lo // 12 > 2 else f"من {_years(lo)}"
    return f"{start} حتى {hi // 12} سنوات" if hi < 132 else f"{start} حتى {hi // 12} سنة"


def _count(n: int) -> str:
    return {1: "اقتراح واحد", 2: "اقتراحان"}.get(n, f"{n} اقتراحات")


def _link(x: dict) -> str:
    if x["official"]:
        btn = f'<a class="btn" href="{escape(x["official"])}" target="_blank" rel="noopener">الموقع الرسمي للجهة</a>'
    else:
        btn = f'<a class="btn" href="{escape(x["source"])}" target="_blank" rel="noopener">تفاصيل من المصدر</a>'
    src = (f'<a class="src" href="{escape(x["source"])}" target="_blank" rel="noopener">المصدر المنشور</a>'
           if x["official"] and x["source"] != x["official"] else "")
    return f'<div class="links">{btn}{src}</div>'


def _facts(rows: list[tuple[str, str]]) -> str:
    return '<ul class="facts">' + "".join(f"<li><b>{k}:</b> {escape(v)}</li>" for k, v in rows) + "</ul>"


def _now_card(x: dict, name: str) -> str:
    when = "متاح طوال العام" if x["status"] == "ongoing" else x["when"]["ar"]
    rows = [("الجهة", x["organizer"]["ar"])]
    if x["venue"] != x["organizer"]["ar"]:
        rows.append(("المكان", x["venue"]))
    rows += [("الفئة العمرية", _ages(*x["ages"])), ("الرسوم", COST[x["cost"]]), ("المواعيد", when)]
    facts = _facts(rows)
    if x["service"]:
        why = (f"اقترحناها من ملف {name}: الدعم المبكر يصنع فرقاً كبيراً في هذا العمر. "
               "هذا اقتراح فقط، والقرار قراركم.")
        consent = f'''<div class="consent" data-consent>
<p class="ch">موافقتكم أولاً</p>
<dl>
<dt>ماذا نشارك؟</dt><dd>اسم {name} وعمره، وأنكم تطلبون لقاءً تعريفياً.</dd>
<dt>مع من؟</dt><dd>{escape(x["programme"]["ar"])} فقط.</dd>
<dt>لماذا؟</dt><dd>ليتواصل معكم ويرتّب موعداً يناسبكم.</dd>
<dt>وإن لم ترغبوا؟</dt><dd>لا يُرسل شيء للجهة ولا يُحجز أي موعد. ويتواصل معكم منسّق الحالة ليسمع منكم ويجيب عن أسئلتكم.</dd>
</dl>
<div class="choice"><button type="button" data-yes>أوافق على التواصل</button><button type="button" class="ghost" data-no>ليس الآن</button></div>
<p class="state" data-state aria-live="polite"></p>
</div>'''
        return f'''<article class="card service">
<div class="head"><span class="chip">خدمة حكومية</span><h3>{escape(x["programme"]["ar"])}</h3></div>
<p class="why">{why}</p>
{facts}
{_link(x)}
{consent}
</article>'''
    reasons = " · ".join(escape(r["ar"]) for r in x["reasons"])
    note = f'<p class="note">{escape(x["note"])}</p>' if x["note"] else ""
    return f'''<article class="card">
<div class="head"><span class="chip warm">للأسرة</span><h3>{escape(x["programme"]["ar"])}</h3></div>
<p class="why">{reasons}</p>
{note}
{facts}
{_link(x)}
</article>'''


def _watch_card(x: dict) -> str:
    month = x["when"]["ar"].split(" — ")[0].replace("متوقعة في ", "")
    reasons = " · ".join(escape(r["ar"]) for r in x["reasons"])
    return f'''<article class="card small">
<p class="month">{escape(month)}</p>
<h3>{escape(x["programme"]["ar"])}</h3>
<p class="org">{escape(x["organizer"]["ar"])} · {_ages(*x["ages"])}</p>
<p class="why">{reasons}</p>
<p class="pending">الموعد الرسمي لم يُعلن بعد، وننبهكم فور إعلانه.</p>
{_link(x)}
</article>'''


CSS = """
@page{size:A4;margin:12mm}
*{box-sizing:border-box}
body{margin:0;background:#F3E6D3;font-family:'Noto Kufi Arabic','Noto Sans Arabic',Tahoma,sans-serif;color:#2B1B24;line-height:1.75}
.page{max-width:820px;margin:0 auto;padding:28px 20px 40px}
header{background:#4A0F22;color:#FBF6EE;border-radius:28px 28px 120px 120px / 28px 28px 36px 36px;padding:28px 34px 34px;text-align:center}
.brand{display:flex;align-items:center;justify-content:center;gap:12px;margin-bottom:6px}
.brand p{margin:0;font-weight:700;color:#F4DCCB;font-size:15px}
.brand p span{color:#E0A040}
h1{margin:4px 0 2px;font-size:34px;line-height:1.4}
.month-tag{display:inline-block;background:#E0A040;color:#4A0F22;font-weight:700;border-radius:999px;padding:2px 18px;font-size:15px;margin:6px 0 12px}
header .greet{margin:0 auto;max-width:640px;color:#F4DCCB;font-size:16px}
h2{font-size:22px;color:#7A1A33;margin:30px 4px 4px}
.sub{margin:0 4px 14px;color:#6A5560;font-size:15px}
.card{background:#FBF6EE;border:2px solid #E7C98C;border-radius:24px;padding:20px 24px;margin:0 0 16px}
.card.service{border-color:#9C2542}
.head{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.head h3{margin:0;font-size:20px;color:#4A0F22;line-height:1.5}
.chip{background:#9C2542;color:#fff;border-radius:999px;padding:1px 12px;font-size:13px;font-weight:700;white-space:nowrap}
.chip.warm{background:#E0A040;color:#4A0F22}
.why{margin:10px 0 6px;font-size:16px;color:#2B1B24}
.note{margin:0 0 6px;font-size:14px;color:#6A5560}
.facts{list-style:none;padding:0;margin:6px 0 12px;font-size:15px}
.facts li{padding:2px 0}
.facts li::before{content:'';display:inline-block;width:8px;height:8px;border-radius:50%;background:#E0A040;margin-inline-end:8px}
.facts b{color:#7A1A33}
.links{display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.btn{display:inline-block;background:#B5462E;color:#fff;text-decoration:none;font-weight:700;border-radius:999px;padding:8px 22px;font-size:15px}
.btn:hover{background:#9C2542}
.src{color:#7A1A33;font-size:14px}
.consent{margin-top:16px;background:#fff;border-inline-start:6px solid #9C2542;border-radius:16px;padding:14px 18px}
.consent .ch{margin:0 0 6px;font-weight:700;color:#9C2542;font-size:17px}
.consent dl{display:grid;grid-template-columns:max-content 1fr;gap:4px 12px;margin:0 0 12px;font-size:15px}
.consent dt{font-weight:700;color:#4A0F22}
.consent dd{margin:0}
.choice{display:flex;gap:10px;flex-wrap:wrap}
.choice button{font:inherit;font-weight:700;border:2px solid #9C2542;background:#9C2542;color:#fff;border-radius:999px;padding:6px 20px;cursor:pointer}
.choice button.ghost{background:#fff;color:#9C2542}
.state{margin:8px 0 0;font-size:14px;color:#1F6F6B;min-height:1em}
.grid3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.card.small{padding:16px 18px;margin:0;display:flex;flex-direction:column}
.card.small h3{margin:2px 0 2px;font-size:17px;color:#4A0F22;line-height:1.5}
.card.small .month{margin:0;font-weight:700;color:#B5462E;font-size:14px}
.card.small .org{margin:0;font-size:13px;color:#6A5560}
.card.small .why{font-size:14px;margin:8px 0 4px}
.card.small .pending{font-size:13px;color:#6A5560;margin:0 0 10px;flex-grow:1}
.card.small .btn{padding:6px 14px;font-size:13px}
.how{background:#FBF6EE;border-radius:24px;padding:18px 24px}
.how ol,.how ul{margin:0;padding-inline-start:22px;font-size:15px}
footer{margin-top:22px;border-top:1px solid #D8C3A5;padding-top:10px;font-size:13px;color:#6A5560;text-align:center}
@media (max-width:720px){.grid3{grid-template-columns:1fr}h1{font-size:28px}}
@media print{body{background:#fff}.keep{break-inside:avoid}h2{break-after:avoid}.page{padding:0}.card,.how{break-inside:avoid}.choice{display:none}}
"""

SCRIPT = """
document.querySelectorAll('[data-consent]').forEach(function(box){
  var s=box.querySelector('[data-state]');
  box.querySelector('[data-yes]').onclick=function(){s.textContent='سُجّلت موافقتكم (نموذج تجريبي: لم يُرسل شيء).';};
  box.querySelector('[data-no]').onclick=function(){s.textContent='وصلنا ردّكم. لن يُرسل شيء للجهة، وسيتصل بكم منسّق الحالة ليسمع منكم ويجيب عن أسئلتكم.';};
});
"""


def render_pack(child: ChildProfile, on: date, name: str = "طفلكم", programmes=None) -> str:
    programmes = programmes if programmes is not None else load_programmes()
    d = suggest(child, programmes, on, {"ar": name, "en": name})
    loves = "، ".join(STRENGTHS[k]["ar"] for k in child.strengths) or "اللعب والاكتشاف"
    month = f"{AR_MONTHS[on.month - 1]} {on.year}"
    now = "".join(_now_card(x, name) for x in d["now"]) or '<p class="sub">لا جديد متاحاً هذا الشهر.</p>'
    watch = "".join(_watch_card(x) for x in d["watch"])
    checked = max(p.checked_on for p in programmes)
    checked_text = f"{checked.day} {AR_MONTHS[checked.month - 1]} {checked.year}"
    return f'''<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>شهر {escape(name)} مع أسرته · {month}</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Kufi+Arabic:wght@400;700&display=swap">
<style>{CSS}</style>
</head>
<body>
<div class="page">
<header>
<div class="brand">{MARK}<p>إشراقة · <span>أطفال الشارقة 360</span></p></div>
<h1>شهر {escape(name)} مع أسرته</h1>
<span class="month-tag">{month}</span>
<p class="greet">ولي الأمر الكريم، السلام عليكم ورحمة الله.<br>
اخترنا لكم هذا الشهر من فعاليات الشارقة وخدماتها الحكومية الحقيقية ما يناسب {escape(name)}، وعمره {_years(d["age_months"])}، ويحب {escape(loves)}.
كل طفل ينمو بإيقاعه، و{escape(name)} يخطو خطواته بجمال.</p>
</header>

<h2>متاح لكم الآن</h2>
<p class="sub">{_count(len(d["now"]))} هذا الشهر، الأنسب أولاً.</p>
{now}

<h2>قادم هذا العام</h2>
<p class="sub">فعاليات سنوية تناسب {escape(name)}. لم تُعلن مواعيدها الرسمية بعد، فلا نذكر إلا الشهر المتوقع من دوراتها السابقة.</p>
<div class="grid3">{watch}</div>

<section class="keep"><h2>كيف اخترناها؟</h2>
<div class="how"><ul>
<li>عمر {escape(name)} يوم إعداد الرسالة، والفئة العمرية التي تعلنها كل جهة.</li>
<li>اهتماماته كما لاحظتها الأسرة والحضانة: {escape(loves)}.</li>
<li>احتياجه من ملفه، دون أن يُذكر أي تشخيص في الإشعارات.</li>
<li>ثلاثة اقتراحات في الشهر بحد أقصى، والمكان الواحد لا يتكرر.</li>
</ul></div></section>

<section class="keep"><h2>ماذا يحدث بعد ذلك؟</h2>
<div class="how"><ol>
<li>تختارون ما يناسبكم، وتأخذون وقتكم.</li>
<li>لا تتواصل أي جهة معكم إلا بعد موافقتكم، ولا تُشارك أي بيانات قبلها.</li>
<li>حين تعلن جهة موعد فعالية من قائمة «قادم هذا العام» نرسل لكم تنبيهاً واحداً.</li>
<li>يمكنكم إيقاف الاقتراحات في أي وقت من الإعدادات.</li>
</ol></div></section>

<footer>نموذج تجريبي: بيانات {escape(name)} افتراضية، أما الفعاليات والجهات فحقيقية ولكل واحدة رابط مصدرها. آخر تحقق من المصادر: {checked_text}. لم يُرسل شيء ولم تُشارك أي بيانات.</footer>
</div>
<script>{SCRIPT}</script>
</body>
</html>
'''
