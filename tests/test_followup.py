import json
from pathlib import Path

from followup import apply_answer, next_question, run_followups
from questions import QUESTIONS
from rules import PROFILE_FIELDS, evaluate_all
from vocab import CORE_FIELDS, LIST_RULE_VOCAB

ROOT = Path(__file__).resolve().parent.parent
SCHEMES = json.loads((ROOT / "data" / "schemes.json").read_text(encoding="utf-8"))
SHORT = {f: None for f in PROFILE_FIELDS}
SHORT.update(age=45, gender="Male", state="Uttar Pradesh", area="Rural", category="OBC",
             occupation="Farmer", income=120000, marital_status="Married", study_level="Not studying")

TOY = [
    {"id": "a", "name": "A", "rules": {"requires": {"bpl_card": True}}},
    {"id": "b", "name": "B", "rules": {"requires": {"bpl_card": True, "owns_house": True}}},
    {"id": "c", "name": "C", "rules": {"requires": {"owns_house": False}}},
    {"id": "d", "name": "D", "rules": {"requires": {"bpl_card": True}}},
]


def _fields_used(rules, out):
    for k, v in (rules or {}).items():
        if k == "requires":
            out.update(v)
        elif k == "any_of":
            for sub in v:
                _fields_used(sub, out)
        elif k in LIST_RULE_VOCAB:
            out.add({"genders": "gender", "states": "state", "areas": "area",
                     "categories": "category", "occupations": "occupation",
                     "exclude_occupations": "occupation", "marital_statuses": "marital_status",
                     "study_levels": "study_level"}[k])
    return out


def test_every_field_used_by_a_rule_can_be_asked():
    used = set()
    for s in SCHEMES:
        _fields_used(s["rules"], used)
    used -= {"age", "income"}            # numeric core fields, checked below
    assert used <= set(QUESTIONS) | set(CORE_FIELDS), used - set(QUESTIONS) - set(CORE_FIELDS)
    for key, field in [("min_disability_percent", "disability_percent"),
                       ("max_land_acres", "land_acres"),
                       ("min_years_in_state", "years_in_state"),
                       ("max_children_in_family", "children_in_family")]:
        if any(key in json.dumps(s["rules"]) for s in SCHEMES):
            assert field in QUESTIONS


def test_question_specs_are_valid():
    for field, spec in QUESTIONS.items():
        assert field in PROFILE_FIELDS, field
        assert spec["kind"] in {"yes_no", "choice", "number"}
        assert spec["text"].strip()
        if spec["kind"] == "choice":
            assert spec["options"]
        if spec["kind"] == "number":
            assert spec["min"] < spec["max"]


def test_asks_the_field_that_decides_most_schemes():
    q = next_question({"bpl_card": None, "owns_house": None}, TOY)
    assert q["field"] == "bpl_card"                   # in 3 maybe schemes vs 2
    assert {s["id"] for s in q["decides"]} == {"a", "b", "d"}


def test_answer_settles_schemes_and_question_moves_on():
    p = apply_answer({"bpl_card": None, "owns_house": None}, "bpl_card", False)
    groups = evaluate_all(p, TOY)
    assert {s["id"] for s, _ in groups["not_eligible"]} == {"a", "b", "d"}
    q = next_question(p, TOY)
    assert q["field"] == "owns_house" and [s["id"] for s in q["decides"]] == ["c"]


def test_no_question_when_nothing_is_maybe():
    assert next_question({"bpl_card": True, "owns_house": False}, TOY) is None


def test_dont_know_is_never_asked_again_and_loop_ends():
    final, asked = run_followups({"bpl_card": None, "owns_house": None}, TOY, lambda f: None)
    assert [f for f, _ in asked] == ["bpl_card", "owns_house"]
    assert final["bpl_card"] is None


def test_max_questions_cap():
    _, asked = run_followups(dict(SHORT), SCHEMES, lambda f: None, max_questions=3)
    assert len(asked) == 3


def test_land_question_comes_after_owning_land():
    scheme = [{"id": "x", "name": "X", "rules": {"max_land_acres": 5}}]
    assert next_question({"land_acres": None, "owns_farmland": None}, scheme)["field"] == "owns_farmland"
    p = apply_answer({"land_acres": None, "owns_farmland": None}, "owns_farmland", False)
    assert p["land_acres"] == 0.0 and next_question(p, scheme) is None


def test_full_run_on_real_data_resolves_everything_when_all_answers_known():
    truth = {**SHORT, "disability_percent": 0, "income_tax_payer": False, "owns_farmland": True,
             "land_acres": 3.0, "wants_business": False, "bpl_card": True, "has_pucca_house": False,
             "owns_house": False, "epf_esic_member": False, "on_pmjay_list": True,
             "on_awaas_list": True}
    final, asked = run_followups(dict(SHORT), SCHEMES, lambda f: truth.get(f))
    groups = evaluate_all(final, SCHEMES)
    assert groups["maybe"] == []
    assert len(asked) <= 12
    assert {"pm-kisan", "ab-pmjay", "pmay-g"} <= {s["id"] for s, _ in groups["eligible"]}
