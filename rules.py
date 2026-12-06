"""Deterministic eligibility engine. NO LLM here. Same input -> same output.

Every criterion returns one of three states:
    "pass"    - the profile meets it
    "fail"    - the profile does not meet it
    "unknown" - the profile field needed for it is missing (None / not given)

Overall verdict:
    any criterion fails          -> "not_eligible"
    else any criterion unknown   -> "maybe"   (answer more questions to decide)
    else                         -> "eligible"

Rule keys (all optional; a missing or null key means "no restriction"):
    min_age, max_age                 int, inclusive
    max_income                       int, annual family income in Rs, inclusive
    genders, states, areas, categories, occupations,
    marital_statuses, study_levels   list of allowed values
    exclude_occupations              list of values that disqualify
    min_disability_percent           int, inclusive
    max_land_acres                   number, inclusive
    min_years_in_state               int, inclusive
    max_children_in_family           int, inclusive
    requires                         {boolean_profile_field: required_value}
    any_of                           list of sub-rule dicts; at least one must pass
"""

PASS, FAIL, UNKNOWN = "pass", "fail", "unknown"

# Fields a profile may contain. Anything missing or None is treated as "unknown".
PROFILE_FIELDS = {
    "age": "Age",
    "gender": "Gender",
    "state": "State",
    "area": "Area (rural/urban)",
    "category": "Category",
    "occupation": "Occupation",
    "income": "Annual family income",
    "marital_status": "Marital status",
    "study_level": "Currently studying in",
    "disability_percent": "Disability percentage",
    "land_acres": "Farmland owned (acres)",
    "bpl_card": "BPL / Antyodaya / priority ration card",
    "owns_farmland": "Owns farmland",
    "has_pucca_house": "Family owns a pucca house",
    "owns_house": "Owns the house they live in (in their own name)",
    "is_minority": "Belongs to a notified minority community",
    "income_tax_payer": "Pays income tax",
    "govt_employee_in_family": "Regular government employee in family",
    "is_pregnant_or_lactating": "Pregnant or breastfeeding",
    "epf_esic_member": "Member of EPF / ESIC / NPS",
    "wants_business": "Planning to start or expand a business",
    "preparing_for_exams": "Preparing for competitive exams (UPSC, JEE, NEET, SSC…)",
    "has_lpg_connection": "Household has an LPG gas connection",
    "years_in_state": "Years lived in the state",
    "children_in_family": "Number of children in the family",
    "marriage_planned": "Marriage planned in the coming months",
    "final_year_student": "In the final year of the course",
    "technical_course": "In an AICTE-approved technical course (engineering, pharmacy, etc.)",
    "class12_top20_percentile": "In the top 20 percentile of the Class 12 board",
    "nmms_cleared": "Cleared the NMMS scholarship exam",
    "quality_institution": "Admitted to a notified top institution (NIRF-ranked / scheme list)",
    "admitted_abroad": "Has an admission offer from a university abroad",
    "on_pmjay_list": "Family's name is on the Ayushman Bharat (PM-JAY) list",
    "on_awaas_list": "Family's name is on the PMAY-Gramin (Awaas) list",
}

LIST_RULES = [
    # rule key, profile field, label
    ("genders", "gender", "Gender"),
    ("states", "state", "State"),
    ("areas", "area", "Area"),
    ("categories", "category", "Category"),
    ("occupations", "occupation", "Occupation"),
    ("marital_statuses", "marital_status", "Marital status"),
    ("study_levels", "study_level", "Course / class"),
]


def _inr(v):
    """Indian digit grouping: 1,20,000."""
    n = str(int(v))
    if len(n) <= 3:
        return "Rs " + n
    head, tail = n[:-3], n[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "Rs " + ",".join(([head] if head else []) + groups) + "," + tail


def _or(values):
    values = list(values)
    return values[0] if len(values) == 1 else ", ".join(values[:-1]) + " or " + values[-1]


def _missing(profile, field):
    return profile.get(field) is None


def _yes_no(value):
    return "Yes" if value else "No"


def _evaluate(profile: dict, rules: dict) -> list:
    checks = []

    def add(name, field, status, detail):
        checks.append({"criterion": name, "field": field, "status": status,
                       "passed": status == PASS, "detail": detail})

    def num_rule(key, field, name, op, fmt):
        limit = rules.get(key)
        if limit is None:
            return
        need = f"at least {fmt(limit)}" if op == ">=" else f"at most {fmt(limit)}"
        if _missing(profile, field):
            add(name, field, UNKNOWN, f"{name} must be {need} (not answered yet)")
            return
        value = profile[field]
        ok = value >= limit if op == ">=" else value <= limit
        if ok:
            text = f"{name} {fmt(value)} — must be {need}"
        else:
            text = f"{name} {fmt(value)} is {'below' if op == '>=' else 'above'} the " \
                   f"{'minimum' if op == '>=' else 'limit'} of {fmt(limit)}"
        add(name, field, PASS if ok else FAIL, text)

    plain = lambda v: f"{v:g}" if isinstance(v, float) else str(v)

    num_rule("min_age", "age", "Age", ">=", plain)
    num_rule("max_age", "age", "Age", "<=", plain)
    num_rule("max_income", "income", "Family income", "<=", _inr)
    num_rule("min_disability_percent", "disability_percent", "Disability", ">=",
             lambda v: f"{v}%")
    num_rule("max_land_acres", "land_acres", "Farmland", "<=",
             lambda v: f"{v:g} acres")
    num_rule("min_years_in_state", "years_in_state", "Years lived in the state", ">=", plain)
    num_rule("max_children_in_family", "children_in_family", "Children in the family", "<=", plain)

    for key, field, label in LIST_RULES:
        allowed = rules.get(key)
        if not allowed:
            continue
        if _missing(profile, field):
            add(label, field, UNKNOWN, f"{label}: only for {_or(allowed)} (not answered yet)")
        elif profile[field] in allowed:
            add(label, field, PASS, f"{label}: {profile[field]}")
        else:
            add(label, field, FAIL, f"{label} is {profile[field]}, but this is only for {_or(allowed)}")

    excluded = rules.get("exclude_occupations")
    if excluded:
        if _missing(profile, "occupation"):
            add("Occupation", "occupation", UNKNOWN, f"Not open to {_or(excluded)} (not answered yet)")
        elif profile["occupation"] not in excluded:
            add("Occupation", "occupation", PASS, f"Not a {_or(excluded).lower()}")
        else:
            add("Occupation", "occupation", FAIL, f"Not open to {profile['occupation'].lower()}s")

    for field, required in (rules.get("requires") or {}).items():
        label = PROFILE_FIELDS.get(field, field)
        if _missing(profile, field):
            add(label, field, UNKNOWN, f"{label}? Needs '{_yes_no(required)}' (not answered yet)")
        elif bool(profile[field]) == bool(required):
            add(label, field, PASS, f"{label}: {_yes_no(profile[field])}")
        else:
            add(label, field, FAIL,
                f"{label}: {_yes_no(profile[field])} — this needs '{_yes_no(required)}'")

    any_of = rules.get("any_of")
    if any_of:
        options = [_evaluate(profile, sub) for sub in any_of]
        states = [_overall(c) for c in options]
        if "eligible" in states:
            status = PASS
            winner = options[states.index("eligible")]
            descr = "; ".join(c["detail"] for c in winner)
        elif "maybe" in states:
            status = UNKNOWN
            descr = "Depends on one of: " + " OR ".join(
                "(" + "; ".join(c["detail"] for c in opt) + ")"
                for opt, st in zip(options, states) if st == "maybe")
        else:
            status = FAIL
            descr = "Meets none of the options: " + " OR ".join(
                "(" + "; ".join(c["detail"] for c in opt if c["status"] == FAIL) + ")"
                for opt in options)
        add("One of several conditions", "any_of", status, descr)
        # surface which fields would resolve an unknown any_of
        if status == UNKNOWN:
            checks[-1]["unknown_fields"] = sorted({
                c["field"] for opt in options for c in opt if c["status"] == UNKNOWN})

    return checks


def _overall(checks: list) -> str:
    statuses = {c["status"] for c in checks}
    if FAIL in statuses:
        return "not_eligible"
    if UNKNOWN in statuses:
        return "maybe"
    return "eligible"


def evaluate_all(profile: dict, schemes: list) -> dict:
    """Run every scheme through the engine and group by verdict (order is preserved)."""
    groups = {"eligible": [], "maybe": [], "not_eligible": []}
    for s in schemes:
        v = check(profile, s.get("rules"))
        groups[v["status"]].append((s, v))
    return groups


def missing_field_counts(maybe: list) -> list:
    """For 'maybe' results: which unanswered fields would decide the most schemes.
    Returns [(field, number_of_schemes)] sorted by most useful first."""
    counts = {}
    for _, v in maybe:
        for f in v["missing_fields"]:
            counts[f] = counts.get(f, 0) + 1
    return sorted(counts.items(), key=lambda x: (-x[1], x[0]))


def check(profile: dict, rules: dict) -> dict:
    """Evaluate one scheme's rules against a profile.

    Returns {"status": "eligible"|"maybe"|"not_eligible",
             "eligible": bool,            # kept for backward compatibility
             "checks": [...],
             "missing_fields": [...]}     # fields that would turn "maybe" into a decision
    """
    checks = _evaluate(profile, rules or {})
    status = _overall(checks)
    missing = []
    if status == "maybe":
        for c in checks:
            if c["status"] != UNKNOWN:
                continue
            for f in c.get("unknown_fields", [c["field"]]):
                if f not in missing:
                    missing.append(f)
    return {"status": status, "eligible": status == "eligible",
            "checks": checks, "missing_fields": missing}
