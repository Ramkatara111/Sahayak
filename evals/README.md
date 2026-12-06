# Evaluation

> **For a number you can quote**, use the held-out kit in [`heldout/`](heldout/README.md). The 50 profiles below were also used to improve the rules, so their scores are optimistic.

Two evals:

| Eval | What it measures | Run |
|---|---|---|
| Eligibility engine | Does `rules.py` + `data/schemes.json` give the right verdict for real people? | `python evals/run_eval.py` |
| Certificate reading | Does `vision.py` read age, income, category, state and gender correctly? | `python evals/run_vision_eval.py` (needs `GEMINI_API_KEY`) |

`tests/test_eval.py` runs the eligibility eval on every `pytest` run and fails if the engine starts **missing** schemes or precision drops below 90%.

## 1. Eligibility engine

### How the labels were made
`profiles.json` has 50 hand-written people across UP, Delhi, Maharashtra, Rajasthan and 10 other states: farmers, widows, students, street vendors, PwD, transgender, pregnant women, babies, seniors, taxpayers.

For each person:
- `profile` – what they would type into the form (`null` = skipped the question)
- `facts` – real-world facts the form does **not** ask (on the PM-JAY list? has LPG? years in the state? final-year student?)
- `expected_eligible` – every scheme they truly qualify for **under the official criteria**, worked out from the facts, not from `schemes.json`. Every other scheme counts as not eligible.
- `excluded_from_scoring` – genuinely ambiguous cases, with the reason.

Labels were written **before** running the engine on them, so the eval measures what the simplified rules get wrong, not whether the code matches itself.

### Metrics
| Term | Meaning |
|---|---|
| Precision | Of the schemes shown as *eligible*, how many are right |
| Recall | Of the schemes the person truly qualifies for, how many are shown as *eligible* |
| **Missed** | Truly eligible but shown as *not eligible* — the worst error, the user never sees it |
| False eligible | Shown as *eligible* but the person does not qualify — a wrong promise |
| Deferred | Truly eligible, shown as *maybe* because a question was skipped |

Two modes: **as entered** (skipped questions stay unknown) and **all answered** (skipped questions filled in, as after follow-up questions).

### Results (50 profiles × 104 schemes, 5,193 scored pairs, 467 truly-eligible pairs)

| | Baseline (Phase 1 data) | After fixes |
|---|---|---|
| Precision | 79.8% | **92.1%** |
| Recall (as entered) | 92.3% | **97.4%** |
| Recall (all answered) | 94.7% | **100%** |
| Missed schemes | 25 | **0** |
| False eligible (as entered / all answered) | 109 / 110 | **39 / 40** |
| Profiles with zero errors (all answered) | 4 / 50 | **25 / 50** |

Live numbers and the per-scheme error table: [`RESULTS.md`](RESULTS.md) (regenerated on every run).

### What the eval found and how it was fixed
Rule bugs — the official rule differed from the data:

| Scheme | Bug | Fix |
|---|---|---|
| PMKVY | Only students/unemployed/homemakers matched; scheme is open to anyone 15–45 (incl. RPL for workers) | Exclude only government employees — fixed 16 misses |
| e-Shram | Farmers, self-employed and private salaried workers without EPF/ESIC were excluded | Added those occupations — fixed 6 misses |
| PM-SYM | Self-employed (own-account) workers were excluded | Added — fixed 1 miss |
| PM Internship | Homemakers excluded; non-students allowed from 18 | Students 18–25, others 21–24 |
| Lek Ladki | Matched any girl ≤18; only girls born on/after 1 Apr 2023 qualify | `max_age` 3 (needs yearly update) |
| Sukanya Samriddhi | Matched a girl aged exactly 10; account must open before 10 | `max_age` 9 |
| JSY | All pregnant women matched; in high-performing states only BPL/SC/ST qualify | OR-rule: low-performing state, or SC/ST, or BPL |
| PMMVY | Matched women already getting employer maternity benefit | Exclude EPF/ESIC members and government employees |
| Annapurna (MH) | No age limit — matched a 12-year-old | `min_age` 18 |
| Anuprati (RJ) | Ignored the category condition | SC/ST/OBC/EWS or minority |
| UP Krishak Durghatna | Matched wage labourers; scheme is for landholding farmers/sharecroppers | Farmers only |

Missing questions — the form could not express a real condition, so three optional questions were added:

| New question | Schemes it controls | False-eligible removed |
|---|---|---|
| Planning to start or expand a business? | Stand-Up India, Mudra, PMEGP, NLM, PMMSY (non-fishers), CM-YUVA | ~50 |
| Owns the house in their own name? | PM Surya Ghar | 13 |
| Preparing for competitive exams? | Abhyudaya (UP), Anuprati (RJ) | 4 |

### Remaining known errors after Phase 2 (40 false-eligible, zero misses)
*Most of these were fixed in Phase 3 — see section 2.*
These need information the form does not collect. Each scheme's `notes` already warns the user.

| Cause | Schemes | Possible fix |
|---|---|---|
| Must be on an official beneficiary list | PM-JAY, PMAY-G | Link to the official list check |
| Household LPG connection | PMUY, Annapurna | Add an "LPG connection?" question |
| Institution / rank / exam not captured | PM Vidyalaxmi, CSSS, NMMSS, Top-Class SC, Pragati, NOS | Ask course type and institution |
| Final-year student | PM Internship | Ask "final year?" for students |
| Sector of business | PMMSY, NLM | Ask business sector |
| Years of residence, family size, marriage planned | Delhi Laxmi, Kanya Sumangala, Samuhik Vivah | Scheme-specific follow-up questions (Phase 3) |

### Honest caveats
- One person wrote both the scheme rules and the labels. Labels came from official criteria and facts, but they share that person's reading of the rules. **Have someone else audit 10–15 profiles.**
- The fixes were made after looking at errors on these same 50 profiles, so the "after" numbers are optimistic. **Add 15–20 new profiles you haven't looked at** and report the score on those as the held-out result.
- Labels follow the stated labelling rules in `profiles.json` (e.g. business-loan schemes count only if the person wants a business).

## 2. Follow-up questions (Phase 3)

The app now uses a **9-field short form** (age, gender, state, area, category, occupation,
income, marital status, current course). Everything else is asked **one question at a time,
only if it decides a scheme that is still "maybe"** (`followup.py`):

1. Run the rule engine. Collect the *maybe* schemes and the fields each one is missing.
2. Ask the field that appears in the most *maybe* schemes (ties → the easier question first).
3. Apply the answer, re-run, repeat. "Don't know" is never asked again.

Because questions are only asked when they matter, Phase 3 could add 12 conditions that a
long form never could — e.g. *is your family on the PM-JAY list?*, *does your household have
an LPG connection?*, *years lived in Delhi*, *final-year student?*, *AICTE technical course?*
These were the causes of most Phase 2 errors.

The eval simulates a user who answers every question from the person's real facts, and says
"don't know" when the person wouldn't know.

| | Phase 2 full form (23 inputs) | Phase 3 short form + follow-ups |
|---|---|---|
| Precision | 92.1% | **98.9%** |
| Recall | 97.4% | **100%** |
| Missed schemes | 0 | **0** |
| False eligible | 39 | **5** |
| Profiles with zero errors | 23 / 50 | **47 / 50** |
| Inputs per person | 23 | **9 + 8.5 on average** (max 22) |

How fast the right schemes appear as questions are answered (recall):

| After … questions | 0 | 1 | 2 | 3 | 5 | 8 | all (avg 8.5) |
|---|---|---|---|---|---|---|---|
| Recall | 62.1% | 67.7% | 73.4% | 77.5% | 87.4% | 93.8% | **100%** |

Three question-ordering strategies were compared (most schemes decided; weighted by
1 / missing fields; "last missing piece" first). Total questions were identical and recall at
each step differed by ≤ 1.5 points, so the simplest rule was kept — it also lets the app tell
the user exactly why it is asking ("this decides N schemes").

**Remaining 5 errors:** fisheries (PMMSY) and livestock (NLM) schemes shown to people planning a
business in a different sector. Fix: ask the business sector when *wants_business* is Yes.

**Caveat (important):** the 12 new follow-up conditions were chosen by looking at the Phase 2
errors on these same 50 profiles, and their answers come from facts recorded on those profiles.
The 98.9% is therefore an *in-sample* number. A held-out set of new profiles is needed before
quoting it.

## 3. Certificate reading
`certificates/` holds 12 synthetic certificates (fictional people, **SAMPLE** watermark, no seals) with expected values in `labels.json`. They cover clean scans, blur, tilt, noise, low contrast, income in lakh, income in words, monthly income (must be ×12), and fields that are not on the document (the model must return null — anything else is counted as **hallucinated**).

```bash
python evals/certificates/make_samples.py   # regenerate images (already included)
python evals/run_vision_eval.py             # writes VISION_RESULTS.md
```
Not run yet — it needs a Gemini API key. Add 5–10 **real, redacted** certificates (especially Hindi ones) before quoting a number.
