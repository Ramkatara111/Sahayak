from rules import check, evaluate_all, missing_field_counts

P = {"age": 30, "income": 90000, "category": "SC", "state": "Delhi", "area": "Urban",
     "gender": "Female", "occupation": "Student", "marital_status": "Unmarried",
     "study_level": "Undergraduate", "disability_percent": 0, "land_acres": 0.0,
     "bpl_card": False, "owns_farmland": False, "has_pucca_house": True,
     "is_minority": False, "income_tax_payer": False, "govt_employee_in_family": False,
     "is_pregnant_or_lactating": False, "epf_esic_member": False}


def status(profile, rules):
    return check(profile, rules)["status"]


# ---- original behaviour still holds ----
def test_pass():
    assert check(P, {"max_income": 100000, "categories": ["SC"]})["eligible"]


def test_income_fail():
    assert not check({**P, "income": 500000}, {"max_income": 100000})["eligible"]


def test_age_window():
    assert not check({**P, "age": 45}, {"min_age": 18, "max_age": 40})["eligible"]


def test_no_rules_means_everyone_eligible():
    assert status(P, {}) == "eligible"
    assert status(P, None) == "eligible"


# ---- boundaries are inclusive ----
def test_income_exactly_at_limit_passes():
    assert status({**P, "income": 250000}, {"max_income": 250000}) == "eligible"
    assert status({**P, "income": 250001}, {"max_income": 250000}) == "not_eligible"


def test_age_exactly_at_min_and_max_passes():
    rules = {"min_age": 18, "max_age": 40}
    assert status({**P, "age": 18}, rules) == "eligible"
    assert status({**P, "age": 40}, rules) == "eligible"
    assert status({**P, "age": 17}, rules) == "not_eligible"
    assert status({**P, "age": 41}, rules) == "not_eligible"


def test_disability_and_land_thresholds():
    assert status({**P, "disability_percent": 40}, {"min_disability_percent": 40}) == "eligible"
    assert status({**P, "disability_percent": 39}, {"min_disability_percent": 40}) == "not_eligible"
    assert status({**P, "land_acres": 4.94}, {"max_land_acres": 4.94}) == "eligible"
    assert status({**P, "land_acres": 5.0}, {"max_land_acres": 4.94}) == "not_eligible"


# ---- unknown fields -> maybe ----
def test_missing_field_gives_maybe_and_reports_it():
    v = check({**P, "marital_status": None}, {"marital_statuses": ["Widowed"]})
    assert v["status"] == "maybe"
    assert v["missing_fields"] == ["marital_status"]
    assert v["checks"][0]["status"] == "unknown"


def test_absent_key_is_treated_as_unknown():
    profile = {k: v for k, v in P.items() if k != "bpl_card"}
    assert status(profile, {"requires": {"bpl_card": True}}) == "maybe"


def test_fail_beats_unknown():
    profile = {**P, "income": 900000, "bpl_card": None}
    v = check(profile, {"max_income": 100000, "requires": {"bpl_card": True}})
    assert v["status"] == "not_eligible"
    assert v["missing_fields"] == []      # no point asking: it already failed


def test_zero_is_a_real_answer_not_unknown():
    assert status({**P, "income": 0}, {"max_income": 100000}) == "eligible"
    assert status({**P, "disability_percent": 0}, {"min_disability_percent": 40}) == "not_eligible"


# ---- booleans ----
def test_requires_true_and_false():
    assert status({**P, "bpl_card": True}, {"requires": {"bpl_card": True}}) == "eligible"
    assert status({**P, "bpl_card": False}, {"requires": {"bpl_card": True}}) == "not_eligible"
    assert status({**P, "income_tax_payer": False}, {"requires": {"income_tax_payer": False}}) == "eligible"
    assert status({**P, "income_tax_payer": True}, {"requires": {"income_tax_payer": False}}) == "not_eligible"


def test_exclude_occupations():
    rules = {"exclude_occupations": ["Government Employee"]}
    assert status({**P, "occupation": "Farmer"}, rules) == "eligible"
    assert status({**P, "occupation": "Government Employee"}, rules) == "not_eligible"
    assert status({**P, "occupation": None}, rules) == "maybe"


# ---- any_of (OR conditions) ----
STAND_UP = {"min_age": 18, "any_of": [{"categories": ["SC", "ST"]}, {"genders": ["Female"]}]}


def test_any_of_passes_if_one_branch_passes():
    assert status({**P, "category": "General", "gender": "Female"}, STAND_UP) == "eligible"
    assert status({**P, "category": "ST", "gender": "Male"}, STAND_UP) == "eligible"


def test_any_of_fails_if_all_branches_fail():
    assert status({**P, "category": "General", "gender": "Male"}, STAND_UP) == "not_eligible"


def test_any_of_unknown_when_no_branch_passes_but_one_is_unknown():
    v = check({**P, "category": "General", "gender": None}, STAND_UP)
    assert v["status"] == "maybe"
    assert v["missing_fields"] == ["gender"]


def test_any_of_with_compound_branches():
    # UP-style pension: rural <= 46,080 OR urban <= 56,460
    rules = {"any_of": [{"areas": ["Rural"], "max_income": 46080},
                        {"areas": ["Urban"], "max_income": 56460}]}
    assert status({**P, "area": "Urban", "income": 50000}, rules) == "eligible"
    assert status({**P, "area": "Rural", "income": 50000}, rules) == "not_eligible"


# ---- grouping helpers ----
def test_evaluate_all_groups_and_keeps_order():
    schemes = [
        {"id": "a", "rules": {"max_income": 100000}},
        {"id": "b", "rules": {"requires": {"bpl_card": True}}},
        {"id": "c", "rules": {"max_income": 10}},
        {"id": "d", "rules": {}},
    ]
    groups = evaluate_all({**P, "bpl_card": None}, schemes)
    assert [s["id"] for s, _ in groups["eligible"]] == ["a", "d"]
    assert [s["id"] for s, _ in groups["maybe"]] == ["b"]
    assert [s["id"] for s, _ in groups["not_eligible"]] == ["c"]


def test_missing_field_counts_ranks_most_useful_first():
    profile = {**P, "bpl_card": None, "owns_farmland": None}
    schemes = [
        {"id": "x", "rules": {"requires": {"bpl_card": True}}},
        {"id": "y", "rules": {"requires": {"bpl_card": True, "owns_farmland": True}}},
        {"id": "z", "rules": {"requires": {"bpl_card": True}}},
    ]
    maybe = evaluate_all(profile, schemes)["maybe"]
    assert missing_field_counts(maybe) == [("bpl_card", 3), ("owns_farmland", 1)]


def test_deterministic():
    rules = {"max_income": 100000, "any_of": [{"genders": ["Male"]}, {"categories": ["SC"]}]}
    assert check(P, rules) == check(dict(P), dict(rules))
