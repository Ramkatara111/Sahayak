"""Adaptive follow-up questions. Deterministic — no LLM decides what to ask.

After the short form, many schemes are "maybe" because a detail is missing. We ask
the ONE question that settles the most of them, apply the answer, re-run the rule
engine, and repeat. "Don't know" is respected: that question is never asked again.
"""
from questions import ASK_ORDER, QUESTIONS
from rules import evaluate_all, missing_field_counts


def _rank(field):
    return ASK_ORDER.index(field) if field in ASK_ORDER else len(ASK_ORDER)


def next_question(profile: dict, schemes: list, skipped=()):
    """Return the most useful next question, or None when nothing is left to ask.

    {"field", "question" (spec from questions.py), "decides": [scheme, ...]}
    """
    groups = evaluate_all(profile, schemes)
    candidates = [(f, n) for f, n in missing_field_counts(groups["maybe"])
                  if f not in skipped and f in QUESTIONS]
    if not candidates:
        return None
    best = max(n for _, n in candidates)
    field = min((f for f, n in candidates if n == best), key=_rank)
    decides = [s for s, v in groups["maybe"] if field in v["missing_fields"]]

    # Ask "do you own farmland?" before "how many acres?"
    if field == "land_acres" and profile.get("owns_farmland") is None \
            and "owns_farmland" not in skipped:
        field = "owns_farmland"
    return {"field": field, "question": QUESTIONS[field], "decides": decides}


def apply_answer(profile: dict, field: str, value) -> dict:
    """Return a new profile with the answer filled in (None = "don't know", left unknown)."""
    p = dict(profile)
    if value is None:
        return p
    p[field] = value
    if field == "owns_farmland" and value is False:
        p["land_acres"] = 0.0
    if field == "land_acres" and value > 0:
        p["owns_farmland"] = True
    if field == "disability_percent" and value is not None:
        p[field] = int(value)
    return p


def run_followups(profile: dict, schemes: list, answer, max_questions=None):
    """Ask questions until nothing is left (or max_questions), using answer(field) -> value|None.

    Returns (final_profile, [(field, value), ...]). Used by the eval and by tests; the app
    does the same loop one question per page refresh.
    """
    asked, skipped = [], set()
    while max_questions is None or len(asked) < max_questions:
        q = next_question(profile, schemes, skipped)
        if q is None:
            break
        value = answer(q["field"])
        asked.append((q["field"], value))
        if value is None:
            skipped.add(q["field"])
        else:
            profile = apply_answer(profile, q["field"], value)
    return profile, asked
