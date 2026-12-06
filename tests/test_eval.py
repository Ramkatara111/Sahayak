"""The labelled eval set must stay valid, and the engine must not regress on it."""
import json
from pathlib import Path

from evals.run_eval import run
from rules import PROFILE_FIELDS

ROOT = Path(__file__).resolve().parent.parent
PROFILES = json.loads((ROOT / "evals" / "profiles.json").read_text(encoding="utf-8"))["profiles"]
SCHEME_IDS = {s["id"] for s in json.loads((ROOT / "data" / "schemes.json").read_text(encoding="utf-8"))}


def test_eval_set_is_well_formed():
    assert len(PROFILES) >= 50
    assert len({p["id"] for p in PROFILES}) == 50
    for p in PROFILES:
        assert set(p["profile"]) == set(PROFILE_FIELDS), p["id"]
        assert set(p["expected_eligible"]) <= SCHEME_IDS, p["id"]
        assert set(p["excluded_from_scoring"]) <= SCHEME_IDS, p["id"]
        for field in p["hidden_answers"]:
            assert p["profile"][field] is None, (p["id"], field)


def test_no_regressions():
    results = run(write=False)
    full = results["all_answered"]["metrics"]
    first = results["as_entered"]["metrics"]
    assert full["missed"] == 0          # never hide a scheme the person truly qualifies for
    assert first["missed"] == 0
    assert full["precision"] >= 0.95
    assert full["recall"] >= 0.99
    app = results["short_followup"]["metrics"]        # what the app actually does
    assert app["missed"] == 0
    assert app["precision"] >= 0.95
    assert app["recall"] >= 0.99
    assert app["avg_questions"] <= 10


def test_heldout_set_is_valid_and_blank_template_is_rejected():
    import sys
    from evals.run_eval import validate_profiles
    sys.path.insert(0, str(ROOT / "evals" / "heldout"))
    from new_profile import blank

    held = json.loads((ROOT / "evals" / "heldout" / "profiles.json").read_text(encoding="utf-8"))
    assert validate_profiles(held["profiles"], SCHEME_IDS) == []
    errors = validate_profiles([blank("h01")], SCHEME_IDS)
    assert any("still '?'" in e for e in errors)          # unfilled template can't be scored
    assert validate_profiles(PROFILES, SCHEME_IDS) == []
