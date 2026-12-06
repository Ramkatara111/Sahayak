"""Checks on the real scheme data: schema validity plus a few hand-checked personas."""
import copy

import pytest

from rules import check
from validate_data import load, validate

SCHEMES = load()
BY_ID = {s["id"]: s for s in SCHEMES}

BASE = {"age": 30, "gender": "Male", "state": "Bihar", "area": "Rural", "category": "General",
        "occupation": "Other", "income": 150000, "marital_status": "Married",
        "study_level": "Not studying", "disability_percent": 0, "land_acres": 0.0,
        "bpl_card": False, "owns_farmland": False, "has_pucca_house": True, "is_minority": False,
        "income_tax_payer": False, "govt_employee_in_family": False,
        "is_pregnant_or_lactating": False, "epf_esic_member": False, "owns_house": False,
        "wants_business": False, "preparing_for_exams": False}
BASE.update({f: None for f in ("has_lpg_connection", "years_in_state", "children_in_family",
                               "marriage_planned", "final_year_student", "technical_course",
                               "class12_top20_percentile", "nmms_cleared", "quality_institution",
                               "admitted_abroad", "on_pmjay_list", "on_awaas_list")})


def verdict(scheme_id, **changes):
    return check({**BASE, **changes}, BY_ID[scheme_id]["rules"])["status"]


def test_data_is_valid():
    assert validate(SCHEMES) == []


def test_has_at_least_100_schemes_across_central_and_4_states():
    assert len(SCHEMES) >= 100
    levels = {s["level"] for s in SCHEMES}
    assert {"Central", "Uttar Pradesh", "Delhi", "Maharashtra", "Rajasthan"} <= levels


def test_every_scheme_has_a_source():
    assert all(s["source_url"].startswith("https://") for s in SCHEMES)


@pytest.mark.parametrize("mutate, expected", [
    (lambda s: s["rules"].update(categories=["SC", "Dalit"]), "not in vocab.py"),
    (lambda s: s["rules"].update(foo=1), "unknown rule key"),
    (lambda s: s["rules"].update(min_age=50, max_age=40), "min_age 50 > max_age 40"),
    (lambda s: s.update(source_url="http://x.in"), "https URL"),
    (lambda s: s["rules"].update(requires={"has_car": True}), "unknown boolean field"),
])
def test_validator_catches_bad_data(mutate, expected):
    bad = copy.deepcopy(SCHEMES)
    mutate(bad[0])
    errors = validate(bad)
    assert any(expected in e for e in errors), errors


def test_validator_catches_duplicate_ids():
    bad = copy.deepcopy(SCHEMES) + [copy.deepcopy(SCHEMES[0])]
    assert any("duplicate id" in e for e in validate(bad))


# ---- hand-checked personas against the official criteria ----
def test_senior_70_gets_vay_vandana_regardless_of_income():
    assert verdict("ayushman-vay-vandana", age=72, income=2_000_000) == "eligible"
    assert verdict("ayushman-vay-vandana", age=69) == "not_eligible"


def test_delhi_laxmi():
    woman = dict(gender="Female", state="Delhi", area="Urban", age=35, income=200000, years_in_state=12)
    assert verdict("delhi-laxmi", **woman) == "eligible"
    assert verdict("delhi-laxmi", **{**woman, "years_in_state": 4}) == "not_eligible"
    assert verdict("delhi-laxmi", **{**woman, "years_in_state": None}) == "maybe"
    assert verdict("delhi-laxmi", **{**woman, "income": 300000}) == "not_eligible"
    assert verdict("delhi-laxmi", **{**woman, "state": "Uttar Pradesh"}) == "not_eligible"
    assert verdict("delhi-laxmi", **{**woman, "age": 61}) == "not_eligible"


def test_ladki_bahin_excludes_tax_payers():
    woman = dict(gender="Female", state="Maharashtra", age=40, income=200000)
    assert verdict("mh-ladki-bahin", **woman) == "eligible"
    assert verdict("mh-ladki-bahin", **woman, income_tax_payer=True) == "not_eligible"
    assert verdict("mh-ladki-bahin", **woman, govt_employee_in_family=None) == "maybe"


def test_pm_kisan_needs_land_and_not_govt_employee():
    farmer = dict(occupation="Farmer", age=45)
    assert verdict("pm-kisan", **farmer, owns_farmland=True) == "eligible"
    assert verdict("pm-kisan", **farmer, owns_farmland=None) == "maybe"
    assert verdict("pm-kisan", **farmer, owns_farmland=False) == "not_eligible"
    assert verdict("pm-kisan", occupation="Government Employee", owns_farmland=True) == "not_eligible"


def test_post_matric_sc_student():
    student = dict(category="SC", occupation="Student", study_level="Undergraduate", income=200000)
    assert verdict("post-matric-sc", **student) == "eligible"
    assert verdict("post-matric-sc", **{**student, "study_level": "Class 9-10"}) == "not_eligible"
    assert verdict("pre-matric-sc", **{**student, "study_level": "Class 9-10"}) == "eligible"


def test_pm_internship_age_and_family_income():
    youth = dict(age=23, occupation="Unemployed / Job Seeker", income=500000)
    assert verdict("pm-internship", **youth) == "eligible"
    assert verdict("pm-internship", **{**youth, "age": 26}) == "not_eligible"
    assert verdict("pm-internship", **{**youth, "income": 900000}) == "not_eligible"
    assert verdict("pm-internship", **youth, govt_employee_in_family=True) == "not_eligible"


def test_pmay_urban_vs_gramin():
    family = dict(has_pucca_house=False, income=500000)
    assert verdict("pmay-u-2", area="Urban", **family) == "eligible"
    assert verdict("pmay-u-2", area="Rural", **family) == "not_eligible"
    assert verdict("pmay-g", area="Rural", **family) == "maybe"          # list status unknown
    assert verdict("pmay-g", area="Rural", on_awaas_list=True, **family) == "eligible"
    assert verdict("pmay-g", area="Rural", on_awaas_list=False, **family) == "not_eligible"
    assert verdict("pmay-u-2", area="Urban", has_pucca_house=True) == "not_eligible"


def test_up_old_age_pension_rural_urban_income_limits():
    senior = dict(state="Uttar Pradesh", age=65)
    assert verdict("up-old-age-pension", area="Rural", income=46080, **senior) == "eligible"
    assert verdict("up-old-age-pension", area="Rural", income=50000, **senior) == "not_eligible"
    assert verdict("up-old-age-pension", area="Urban", income=50000, **senior) == "eligible"


def test_rajasthan_pension_different_ages_for_men_and_women():
    base = dict(state="Rajasthan", income=40000)
    assert verdict("rj-old-age-pension", gender="Female", age=55, **base) == "eligible"
    assert verdict("rj-old-age-pension", gender="Male", age=55, **base) == "not_eligible"
    assert verdict("rj-old-age-pension", gender="Male", age=58, **base) == "eligible"


def test_stand_up_india_sc_or_women_starting_a_business():
    assert verdict("stand-up-india", category="SC", wants_business=True) == "eligible"
    assert verdict("stand-up-india", gender="Female", wants_business=True) == "eligible"
    assert verdict("stand-up-india", wants_business=True) == "not_eligible"
    assert verdict("stand-up-india", category="SC", wants_business=False) == "not_eligible"
    assert verdict("stand-up-india", category="SC", wants_business=None) == "maybe"


def test_bugs_found_by_eval_stay_fixed():
    # each of these was wrong before the Phase 2 eval
    assert verdict("pmkvy", age=30, occupation="Farmer") == "eligible"
    assert verdict("eshram", age=30, occupation="Self-employed / Small Business") == "eligible"
    assert verdict("pm-internship", age=20, occupation="Homemaker") == "not_eligible"
    assert verdict("pm-internship", age=22, occupation="Homemaker") == "eligible"
    assert verdict("mh-lek-ladki", gender="Female", state="Maharashtra", age=12, income=80000) == "not_eligible"
    assert verdict("ssy", gender="Female", age=10) == "not_eligible"
    assert verdict("mh-annapurna", gender="Female", state="Maharashtra", age=12) == "not_eligible"
    pregnant = dict(gender="Female", age=27, is_pregnant_or_lactating=True)
    assert verdict("jsy", state="Delhi", **pregnant) == "not_eligible"
    assert verdict("jsy", state="Uttar Pradesh", **pregnant) == "eligible"
    assert verdict("jsy", state="Delhi", category="SC", **pregnant) == "eligible"
    assert verdict("pm-surya-ghar", has_pucca_house=True, owns_house=False) == "not_eligible"


def test_state_schemes_never_match_other_states():
    for s in SCHEMES:
        if s["level"] == "Central":
            continue
        other = "Bihar"
        assert check({**BASE, "state": other}, s["rules"])["status"] == "not_eligible", s["id"]
