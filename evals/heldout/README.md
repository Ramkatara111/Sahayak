# Held-out evaluation — the honest number

The 50 profiles in `evals/profiles.json` were used to find and fix rule errors, so their score
(98.9% precision) is **optimistic**. To get a number you can put on a resume, score the app on
profiles it has never been tuned on.

## Rules (they are what make the number honest)
1. **Write all profiles and their labels before running anything.** Do not look at the app's
   output for these people first.
2. **Label from official sources, not from `data/schemes.json`.** Use the source links from
   `python evals/heldout/new_profile.py --schemes` (myScheme, ministry and state portals).
3. **Ideally, have someone else label** (a friend who hasn't seen the rules), or at least
   label on a different day from when you wrote the rules.
4. **Quote the first run only.** `run_eval.py --heldout` logs every run in `RUNS.md` with a hash
   of the profiles file and marks the first run. If you then fix rules based on those errors,
   move these profiles into `evals/profiles.json` and write a fresh held-out set.
5. Aim for **15–20 people**, spread across states, ages, occupations and categories, including
   a few "tricky" ones (someone who qualifies for almost nothing, a minor, a PwD, a taxpayer).

## Steps
```bash
python evals/heldout/new_profile.py h01      # copy the output into profiles.json → "profiles": [ ... ]
python evals/heldout/new_profile.py --schemes   # IDs to use in expected_eligible, with official links
```
For each person:
- `profile`: fill the 9 short-form fields (`FILL`). Leave every other field `null`.
- `hidden_answers`: the true answer to each follow-up question (`true` / `false` / a number /
  one of the allowed values). **Delete a line** if the person genuinely wouldn't know it —
  the app will then get "I don't know", like in real life.
- `expected_eligible`: every scheme ID the person truly qualifies for under the official rules.
  Every scheme not listed counts as "not eligible".
- `excluded_from_scoring`: `{ "scheme-id": "why it's genuinely ambiguous" }` — use rarely.
- Delete the `_allowed_values` helper block when done (it is ignored either way).

Then, once:
```bash
python evals/run_eval.py --heldout           # writes evals/heldout/RESULTS.md and logs RUNS.md
```
The **short form + follow-ups** column is what the app does. Quote precision, recall and missed
from the row marked **first run** in `RUNS.md`.
