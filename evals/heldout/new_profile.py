"""Print a blank held-out profile to fill in, or the list of scheme IDs to label with.

    python evals/heldout/new_profile.py h01          # blank profile (paste into profiles.json)
    python evals/heldout/new_profile.py --schemes    # scheme IDs, names and OFFICIAL source links

The scheme list deliberately shows no rules from schemes.json: label from the official sources,
otherwise you are only testing whether the code agrees with itself.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from questions import QUESTIONS  # noqa: E402
from rules import PROFILE_FIELDS  # noqa: E402
from vocab import CORE_FIELDS, LIST_RULE_VOCAB  # noqa: E402


def blank(pid):
    allowed = {"gender": "genders", "state": "states", "area": "areas", "category": "categories",
               "occupation": "occupations", "marital_status": "marital_statuses",
               "study_level": "study_levels"}
    return {
        "id": pid,
        "description": "one line: who this person is",
        "labelled_by": "your name",
        "labelled_on": "YYYY-MM-DD",
        "_allowed_values": {f: LIST_RULE_VOCAB[k] for f, k in allowed.items()},
        "profile": {f: (None if f not in CORE_FIELDS else "FILL") for f in PROFILE_FIELDS},
        "hidden_answers": {f: "?" for f in QUESTIONS if f not in CORE_FIELDS},
        "facts": {"note": "anything else true about the person that matters for a scheme"},
        "expected_eligible": [],
        "excluded_from_scoring": {},
    }


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--schemes":
        schemes = json.loads((ROOT / "data" / "schemes.json").read_text(encoding="utf-8"))
        for s in schemes:
            print(f"{s['id']:<28} {s['level']:<14} {s['name']}\n{'':<28} {s['source_url']}")
    else:
        print(json.dumps(blank(sys.argv[1] if len(sys.argv) > 1 else "h01"), indent=2,
                         ensure_ascii=False))
