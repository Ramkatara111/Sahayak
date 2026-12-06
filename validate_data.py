"""Validate data/schemes.json against the schema and vocabularies.

Run:  python validate_data.py
Exits with code 1 if any problem is found. Also used by tests/test_data.py.
"""
import json
import sys
from pathlib import Path

from rules import PROFILE_FIELDS
from vocab import BOOLEAN_FIELDS, LIST_RULE_VOCAB, STATES

DATA_FILE = Path(__file__).parent / "data" / "schemes.json"

REQUIRED_KEYS = {"id", "name", "level", "department", "description", "benefits", "documents",
                 "apply_url", "source_url", "tags", "rules", "notes", "verification"}
NUMERIC_RULES = {"min_age", "max_age", "max_income", "min_disability_percent", "max_land_acres",
                 "min_years_in_state", "max_children_in_family"}
KNOWN_RULES = NUMERIC_RULES | set(LIST_RULE_VOCAB) | {"requires", "any_of"}
VERIFICATION_STATUSES = {"unverified", "spot-checked", "verified"}


def check_rules(rules, where, errors):
    if not isinstance(rules, dict):
        errors.append(f"{where}: rules must be an object")
        return
    for key, value in rules.items():
        if key not in KNOWN_RULES:
            errors.append(f"{where}: unknown rule key '{key}'")
        elif value is None:
            continue
        elif key in NUMERIC_RULES:
            if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
                errors.append(f"{where}: {key} must be a non-negative number, got {value!r}")
        elif key in LIST_RULE_VOCAB:
            if not isinstance(value, list) or not value:
                errors.append(f"{where}: {key} must be a non-empty list")
                continue
            bad = [v for v in value if v not in LIST_RULE_VOCAB[key]]
            if bad:
                errors.append(f"{where}: {key} has values not in vocab.py: {bad}")
        elif key == "requires":
            if not isinstance(value, dict):
                errors.append(f"{where}: requires must be an object")
                continue
            for field, req in value.items():
                if field not in BOOLEAN_FIELDS:
                    errors.append(f"{where}: requires uses unknown boolean field '{field}'")
                if not isinstance(req, bool):
                    errors.append(f"{where}: requires.{field} must be true/false")
        elif key == "any_of":
            if not isinstance(value, list) or len(value) < 2:
                errors.append(f"{where}: any_of must list at least 2 alternatives")
                continue
            for i, sub in enumerate(value):
                check_rules(sub, f"{where}.any_of[{i}]", errors)

    lo, hi = rules.get("min_age"), rules.get("max_age")
    if lo is not None and hi is not None and lo > hi:
        errors.append(f"{where}: min_age {lo} > max_age {hi}")


def validate(schemes) -> list:
    errors = []
    if not isinstance(schemes, list) or not schemes:
        return ["schemes.json must be a non-empty list"]
    seen = set()
    for i, s in enumerate(schemes):
        where = s.get("id", f"#{i}") if isinstance(s, dict) else f"#{i}"
        if not isinstance(s, dict):
            errors.append(f"{where}: entry must be an object")
            continue
        missing = REQUIRED_KEYS - s.keys()
        if missing:
            errors.append(f"{where}: missing keys {sorted(missing)}")
        if s.get("id") in seen:
            errors.append(f"{where}: duplicate id")
        seen.add(s.get("id"))
        for key in ("name", "description", "benefits", "department"):
            if not str(s.get(key, "")).strip():
                errors.append(f"{where}: '{key}' is empty")
        for key in ("apply_url", "source_url"):
            if not str(s.get(key, "")).startswith("https://"):
                errors.append(f"{where}: {key} must be an https URL")
        if not isinstance(s.get("documents"), list) or not s.get("documents"):
            errors.append(f"{where}: documents must be a non-empty list")

        level = s.get("level")
        rules = s.get("rules") or {}
        if level != "Central":
            if level not in STATES:
                errors.append(f"{where}: level must be 'Central' or a state name, got {level!r}")
            elif rules.get("states") != [level]:
                errors.append(f"{where}: state scheme must have rules.states == ['{level}']")

        check_rules(rules, where, errors)

        v = s.get("verification") or {}
        if v.get("status") not in VERIFICATION_STATUSES:
            errors.append(f"{where}: verification.status must be one of {sorted(VERIFICATION_STATUSES)}")
        if v.get("status") in {"spot-checked", "verified"}:
            if not v.get("checked_on") or not str(v.get("checked_against", "")).startswith("https://"):
                errors.append(f"{where}: checked schemes need checked_on and an https checked_against")
    return errors


def load():
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def main():
    schemes = load()
    errors = validate(schemes)
    if errors:
        print(f"{len(errors)} problem(s) in {DATA_FILE.name}:")
        for e in errors:
            print("  -", e)
        sys.exit(1)

    levels = {}
    for s in schemes:
        levels[s["level"]] = levels.get(s["level"], 0) + 1
    checked = sum(s["verification"]["status"] != "unverified" for s in schemes)
    used_fields = set()

    def collect(r):
        for k, v in r.items():
            if k == "requires":
                used_fields.update(v)
            elif k == "any_of":
                for sub in v:
                    collect(sub)
            else:
                used_fields.add(k)
    for s in schemes:
        collect(s["rules"])

    print(f"OK: {len(schemes)} schemes, {checked} spot-checked/verified")
    for lvl, n in sorted(levels.items(), key=lambda x: (x[0] != "Central", x[0])):
        print(f"  {lvl:<15} {n}")
    unused = [f for f in PROFILE_FIELDS if f not in used_fields
              and f not in {"age", "income", "gender", "state", "area", "category", "occupation",
                            "marital_status", "study_level", "disability_percent", "land_acres",
                            "years_in_state", "children_in_family"}]
    if unused:
        print("  profile fields not used by any rule:", unused)

    # Translations (display only; never affect eligibility). Unsafe entries fail the check,
    # stale or missing ones only fall back to English at runtime.
    try:
        import i18n
    except ImportError:
        return
    bad = []
    total = sum(bool(x.get(f)) for x in schemes for f in i18n.CONTENT_FIELDS) + \
        len({d for x in schemes for d in x.get("documents", [])})
    print(f"  translatable fields per language: {total}")
    for code in i18n.CODES:
        if code == "en":
            continue
        r = i18n.audit_translations(schemes, code)
        bad += r["errors"]
        note = "" if r["present"] else "  (no file yet: run scripts/translate_content.py)"
        print(f"  translations {code}: {r['missing']:>3} missing, {r['stale']} stale, "
              f"{len(r['errors'])} unsafe{note}")
    if bad:
        print(f"{len(bad)} unsafe translation(s):")
        for e in bad:
            print("  -", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
