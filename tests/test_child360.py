import json
from datetime import date
from types import SimpleNamespace

import pytest

from child360.events import (
    ANNUAL_PLANNING, BIRTH_REGISTERED, DIAGNOSIS_RECORDED, IDENTITY_UPDATED, NURSERY_REGISTERED,
    SCHOOL_REGISTERED, Event,
)
from child360.forecasting import build_forecast
from child360.knowledge import AUTISM, EMIRATI, RESIDENT
from child360.models import ChildProfile, Diagnosis
from child360.scenario import STEPS, new_system, run_scenario, text_summary
from child360.summarizer import ClaudeSummarizer
from child360.system import Child360


@pytest.fixture(scope="module")
def snapshot():
    return run_scenario()


def born(system, child_id="T1", dob=date(2023, 1, 10), nationality=EMIRATI):
    system.dispatch(Event(BIRTH_REGISTERED, dob, source="icp", payload={
        "child_id": child_id, "dob": dob, "nationality": nationality, "residency": "sharjah_city"}))
    return system.get(child_id)


def diagnosed(system, child_id="T1", on=date(2025, 6, 1), consent=("schs",), status="approved"):
    return system.dispatch(Event(DIAGNOSIS_RECORDED, on, source="health", payload={
        "child_id": child_id, "condition": AUTISM, "status": status, "guardian_consent": list(consent)}))


# -- the two expected outputs -------------------------------------------------

def test_output_1_is_the_child_summary_from_the_concept_note(snapshot):
    assert text_summary(snapshot["steps"][-1]["profile"]) == (
        "Child ID: CH001\n"
        "Age: 3 years\n"
        "Condition: Clinically diagnosed autism\n"
        "Upcoming transition: Nursery\n"
        "Recommended action: Coordinate individualized support with the nursery."
    )


def test_output_2_is_the_illustrative_forecast(snapshot):
    forecast = snapshot["steps"][-1]["forecast"]
    assert forecast["target_date"] == "2027-09-01"
    assert forecast["total"] == 170
    assert forecast["by_nationality"] == {EMIRATI: 120, RESIDENT: 50}
    assert sum(row["total"] for row in forecast["by_condition"]) == 170
    assert sum(row["total"] for row in forecast["by_stage"]) == 170
    assert max(row["total"] for row in forecast["by_condition"]) <= 80  # fits the 0-80 axis


def test_pilot_children_match_the_synthetic_table(snapshot):
    rows = [(c["child_id"], c["age"]["en"], c["nationality"]["en"], c["condition_short"]["en"],
             c["upcoming_transition"]["en"]) for c in snapshot["children"]]
    assert rows == [
        ("CH001", "3 years", "Emirati", "Autism", "Nursery"),
        ("CH002", "4 years", "Emirati", "Speech delay", "Nursery"),
        ("CH003", "5 years", "Resident", "Hearing impairment", "School"),
        ("CH004", "2 years", "Emirati", "Developmental delay", "Early intervention"),
        ("CH005", "4 years", "Emirati", "No identified condition", "Nursery"),
    ]


def test_summaries_keep_up_with_the_child_s_age(snapshot):
    ch003 = snapshot["children"][2]  # diagnosed at age 1, now 5 and heading to school
    assert "aged 5 years" in ch003["narrative"]["en"] and "School" in ch003["narrative"]["en"]
    assert ch003["recommended_action"]["en"] == "Share the educational needs summary with the school."


def test_periodic_review_refreshes_only_stale_summaries():
    system = Child360()
    born(system, dob=date(2023, 1, 10))
    assert system.review(date(2023, 6, 1)) == []          # same age, same next stage
    assert system.review(date(2026, 6, 1)) == ["T1"]      # now 3
    assert system.audit[-1]["action"]["en"] == "Refreshed the summary in the periodic review"
    assert system.review(date(2026, 6, 2)) == []


# -- triggers reach the right agents ---------------------------------------------

def test_each_trigger_sets_the_expected_agents_to_work(snapshot):
    agents = [[a["agent"] for a in step["actions"]] for step in snapshot["steps"]]
    assert agents == [
        ["identity", "profile"],
        ["health", "profile", "transition"],
        ["transition", "profile", "transition"],
        ["forecasting"] * 4,
    ]


def test_diagnosis_before_age_three_refers_the_child_to_schs(snapshot):
    (referral,) = snapshot["steps"][1]["notifications"]
    assert (referral["recipient"], referral["kind"], referral["basis"]) == ("schs", "referral", "consent")


# -- permissions ---------------------------------------------------------------------

def test_nursery_gets_needs_but_not_the_clinical_record(snapshot):
    (notice,) = snapshot["steps"][2]["notifications"]
    shared = {item["field"] for item in notice["shared"]}
    assert notice["recipient"] == "nursery" and notice["basis"] == "consent"
    assert {"support_needs", "recommended_action", "start_date"} <= shared
    assert shared.isdisjoint(notice["withheld"])
    assert {"clinical_note", "provider", "dob", "nationality", "residency"} <= set(notice["withheld"])


def test_without_consent_nothing_about_the_child_is_shared():
    system = Child360()
    born(system)
    result = diagnosed(system, consent=())
    (request,) = result["notifications"]
    assert request["recipient"] == "guardian" and request["kind"] == "consent_request"
    assert request["shared"] == []
    assert result["actions"][-1]["basis"] == "no_consent" and result["actions"][-1]["fields"] == []


def test_unapproved_diagnosis_stays_out_of_the_profile():
    system = Child360()
    profile = born(system)
    result = diagnosed(system, status="suspected")
    assert profile.diagnoses == [] and result["notifications"] == []
    assert [a["basis"] for a in result["actions"]] == ["not_approved"]


def test_school_registration_shares_the_educational_needs_summary():
    system = new_system()
    result = system.dispatch(Event(SCHOOL_REGISTERED, date(2026, 12, 5), source="school", payload={
        "child_id": "CH003", "start_date": date(2027, 8, 30), "guardian_consent": True}))
    (notice,) = result["notifications"]
    assert notice["recipient"] == "school"
    assert "Seating close to the teacher" in dict((i["field"], i["value"]["en"]) for i in notice["shared"])["support_needs"]
    assert notice["body"]["en"].endswith("Share the educational needs summary with the school.")


def test_child_with_no_condition_triggers_no_notification():
    system = new_system()
    result = system.dispatch(Event(NURSERY_REGISTERED, date(2026, 12, 5), source="nursery", payload={
        "child_id": "CH005", "start_date": date(2027, 8, 30), "guardian_consent": True}))
    assert result["notifications"] == []


def test_new_diagnosis_reaches_a_nursery_the_child_is_already_registered_with():
    system = Child360()
    born(system, dob=date(2023, 1, 10))
    system.dispatch(Event(NURSERY_REGISTERED, date(2026, 6, 1), source="nursery", payload={
        "child_id": "T1", "start_date": date(2026, 8, 30), "guardian_consent": True}))
    result = diagnosed(system, on=date(2026, 7, 1), consent=())
    assert [n["recipient"] for n in result["notifications"]] == ["nursery"]


# -- forecasting ----------------------------------------------------------------------

def test_forecast_counts_a_child_only_once_diagnosed():
    system = new_system()
    for step in (STEPS[0], STEPS[2], STEPS[3]):  # skip the diagnosis
        event = step["event"]
        system.dispatch(Event(event.type, event.occurred_on, dict(event.payload), event.source))
    assert system.forecasts[-1]["total"] == 169


def test_forecast_messages_carry_counts_and_no_child(snapshot):
    notes = snapshot["steps"][3]["notifications"]
    assert [n["recipient"] for n in notes] == ["schs", "nurseries_sector", "schools_sector"]
    assert all(n["child_id"] is None and n["basis"] == "aggregate" for n in notes)
    assert "CH0" not in json.dumps(notes)


def test_small_cells_are_suppressed():
    def child(i, nationality):
        profile = ChildProfile(f"X{i}", date(2023, 1, 1), nationality, "sharjah_city", date(2023, 1, 1))
        profile.diagnoses.append(Diagnosis(AUTISM, date(2025, 1, 1), {}))
        return profile

    profiles = [child(i, EMIRATI) for i in range(6)] + [child(i + 6, RESIDENT) for i in range(2)]
    forecast = build_forecast(profiles, date(2027, 9, 1), date(2026, 12, 1))
    assert forecast["total"] == 8
    assert forecast["by_nationality"] == {EMIRATI: 6, RESIDENT: None}
    autism = forecast["by_condition"][0]
    assert (autism["total"], autism[EMIRATI], autism[RESIDENT]) == (8, 6, None)


def test_forecast_leaves_out_children_past_the_service_window():
    old = ChildProfile("X1", date(2019, 1, 1), EMIRATI, "sharjah_city", date(2019, 1, 1))
    old.diagnoses.append(Diagnosis(AUTISM, date(2021, 1, 1), {}))
    assert build_forecast([old], date(2027, 9, 1), date(2026, 12, 1), min_cell=1)["total"] == 0


# -- identity -----------------------------------------------------------------------------

def test_identity_update_changes_the_profile_and_refreshes_the_summary():
    system = Child360()
    profile = born(system)
    result = system.dispatch(Event(IDENTITY_UPDATED, date(2024, 1, 1), source="icp",
                                   payload={"child_id": "T1", "residency": "kalba"}))
    assert profile.residency == "kalba"
    assert [a["agent"] for a in result["actions"]] == ["identity", "profile"]


def test_duplicate_birth_does_not_overwrite_the_profile():
    system = Child360()
    profile = born(system)
    born(system, nationality=RESIDENT)
    assert system.get("T1") is profile and profile.nationality == EMIRATI


def test_bad_input_is_rejected():
    system = Child360()
    with pytest.raises(ValueError):
        born(system, nationality="martian")
    with pytest.raises(ValueError):
        diagnosed(system, child_id="nobody")
    with pytest.raises(ValueError):
        system.dispatch(Event("something.else", date(2026, 1, 1)))
    with pytest.raises(ValueError):
        system.dispatch(Event(ANNUAL_PLANNING, date(2026, 1, 1), payload={"target_date": "2025-09-01"}))


# -- the optional Claude summarizer ----------------------------------------------------

class StubClient:
    """Stands in for anthropic.Anthropic(); records the request it was given."""

    def __init__(self, stop_reason="end_turn"):
        self.requests = []
        self.stop_reason = stop_reason
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **request):
        self.requests.append(request)
        draft = {"narrative_ar": "ملخص", "narrative_en": "Drafted narrative.",
                 "support_needs": [{"ar": "ركن هادئ", "en": "A quiet corner"}]}
        return SimpleNamespace(stop_reason=self.stop_reason, model="claude-opus-5-5",
                               content=[SimpleNamespace(type="thinking", thinking=""),
                                        SimpleNamespace(type="text", text=json.dumps(draft))])


def test_claude_drafts_the_summary_from_deidentified_facts():
    client = StubClient()
    system = Child360(ClaudeSummarizer(client=client))
    born(system)
    system.dispatch(Event(DIAGNOSIS_RECORDED, date(2025, 6, 1), source="health", payload={
        "child_id": "T1", "condition": AUTISM, "status": "approved",
        "clinical_note": {"ar": "يتأثر بالأصوات", "en": "Sensitive to loud environments."},
        "guardian_consent": ["schs"]}))
    summary = system.get("T1").summary
    assert summary.narrative["en"] == "Drafted narrative."
    assert summary.support_needs == [{"ar": "ركن هادئ", "en": "A quiet corner"}]
    assert summary.generated_by == "claude-opus-5-5"
    # The action stays rule-based, and the model never sees who the child is.
    assert summary.recommended_action["en"] == "Refer the child to SCHS early intervention services."
    sent = client.requests[-1]["messages"][0]["content"]
    assert "Sensitive to loud environments." in sent
    for secret in ("T1", "2023-01-10", "Emirati", "emirati", "sharjah"):
        assert secret not in sent
    assert client.requests[-1]["model"] == "claude-opus-5-5"


def test_claude_refusal_falls_back_to_the_rules():
    summarizer = ClaudeSummarizer(client=StubClient(stop_reason="refusal"))
    system = Child360(summarizer)
    born(system)
    assert system.get("T1").summary.generated_by == "rules"
    assert "refusal" in summarizer.last_error


def test_snapshot_serializes_to_json(snapshot):
    assert json.loads(json.dumps(snapshot, ensure_ascii=False))["meta"]["registry_size"] == 605


def test_census_sees_every_child_s_strengths_not_only_needs(snapshot):
    census = snapshot["census"]
    assert census["total"] > 0
    assert census["with_strength"] == census["total"]
    kinds = {row["key"]: row["total"] for row in census["needs"]}
    assert set(kinds) == {"support", "enrichment", "routine"}
    assert kinds["enrichment"] == census["gifted"] and census["gifted"] >= 5
    # A gifted child can also need support, so the kinds may add up to more than the total.
    assert kinds["support"] + kinds["routine"] + kinds["enrichment"] - census["gifted_with_support"] == census["total"]
    assert sum(row["total"] for row in census["support_by_condition"]) == kinds["support"]
    assert "child_id" not in str(census)


def test_profile_card_carries_strengths(snapshot):
    cards = {c["child_id"]: c for c in snapshot["children"]}
    assert [s["en"] for s in cards["CH001"]["strengths"]] == ["Building and construction", "Music and rhythm"]
    assert cards["CH003"]["gifted"] and cards["CH003"]["has_condition"]
