from datetime import date

import pytest

from child360.knowledge import CONDITIONS
from child360.programmes import (MAX_PER_MONTH, PILOT_IDS, family_digest, load_programmes,
                                 organiser_demand, pilot_registry, suggest)

ON = date(2026, 12, 9)


@pytest.fixture(scope="module")
def registry():
    return pilot_registry()


@pytest.fixture(scope="module")
def programmes():
    return load_programmes()


def test_every_programme_is_real_and_sourced(programmes):
    assert len(programmes) >= 12
    for p in programmes:
        assert p.source_url.startswith("https://"), p.id
        assert p.checked_on <= ON
        assert p.dates_status in {"ongoing", "confirmed", "expected"}
        assert p.age_min_months <= p.age_max_months


def test_expected_dates_are_never_announced_as_fact(registry, programmes):
    expected = {p.id for p in programmes if p.dates_status == "expected"}
    for d in family_digest(registry.values(), ON, set(registry), programmes):
        assert not expected & {x["id"] for x in d["now"]}


def test_the_lock_screen_line_never_names_a_condition(registry, programmes):
    words = ["توحد", "نطق", "سمع", "تأخر", "autism", "speech", "hearing", "delay"]
    words += [c["label"][lang] for c in CONDITIONS.values() for lang in ("ar", "en")]
    for d in family_digest(registry.values(), ON, set(registry), programmes):
        for x in d["now"] + d["watch"]:
            line = (x["headline"]["ar"] + " " + x["headline"]["en"]).lower()
            assert not any(w.lower() in line for w in words), line


def test_suggestions_are_few_and_fit_the_child_s_age(registry, programmes):
    camp = next(p for p in programmes if p.id == "SMACAMP")       # ages 7 to 12
    for d in family_digest(registry.values(), ON, set(registry), programmes):
        assert len(d["now"]) <= MAX_PER_MONTH and len(d["watch"]) <= MAX_PER_MONTH
        if d["age_months"] < camp.age_min_months - 12:
            assert "SMACAMP" not in {x["id"] for x in d["now"] + d["watch"]}


def test_only_families_who_opted_in_hear_anything(registry, programmes):
    digest = family_digest(registry.values(), ON, {"CH004"}, programmes)
    assert [d["child_id"] for d in digest] == ["CH004"]


def test_a_child_s_strengths_and_needs_both_bring_suggestions(registry, programmes):
    d = suggest(registry["CH004"], programmes, ON)      # 2 years, nature, a developmental delay
    ids = {x["id"] for x in d["now"]}
    assert "SCHSEI" in ids and "DESERT" in ids
    gifted = suggest(registry["CH005"], programmes, ON)
    assert any("إثراء" in r["ar"] for x in gifted["watch"] for r in x["reasons"])


def test_organisers_see_counts_with_small_groups_hidden(registry, programmes):
    rows = organiser_demand(registry.values(), ON, programmes)
    assert rows and all(r["children"] is None or r["children"] >= 5 for r in rows)
    tiny = organiser_demand([registry[i] for i in PILOT_IDS], ON, programmes)
    assert all(r["children"] in (None, 0) for r in tiny)


def test_the_family_letter_links_to_real_sources_and_invents_no_dates(registry, programmes):
    import re

    from child360.pack import render_pack

    html = render_pack(registry["CH001"], ON, "محمد", programmes)
    d = suggest(registry["CH001"], programmes, ON)
    for x in d["now"] + d["watch"]:
        assert (x["official"] or x["source"]) in html
    assert "الموعد الرسمي لم يُعلن بعد" in html
    # Only months appear, never a specific day the organiser has not announced.
    assert not re.search(r"\b\d{1,2} (يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر)\b", html)
