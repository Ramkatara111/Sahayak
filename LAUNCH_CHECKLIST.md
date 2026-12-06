# Launch checklist

The code is done. These steps need your accounts, your API key or real people, so they are
yours. Do them in this order; tick them off as you go.

## 1. Deploy (≈30 min)
- [ ] Push this folder to `github.com/Ramkatara111/Sahayak`
- [ ] Render → New + → Blueprint → pick the repo → set `GEMINI_API_KEY` → deploy
- [ ] Open `/api/health` on the Render URL — expect `"gemini": true`
- [ ] Walk through the app once: a few questions, **Write my steps**, upload one sample from
      `evals/certificates/`, switch language to Hindi and check a question is translated
- [ ] Replace the Streamlit link in the README badge and *Live Demo* section with the Render URL

## 2. Honest accuracy number (≈1 day)
- [ ] Write 15–20 new profiles in `evals/heldout/profiles.json` **from official sources**,
      before running anything (guide: `evals/heldout/README.md`)
- [ ] `python evals/run_eval.py --heldout` — once
- [ ] Put the **first run** row from `evals/heldout/RUNS.md` in the README table, replacing the
      in-sample numbers (or show both, clearly labelled)

## 3. Certificate reading number (≈1 hour)
- [ ] Add 5–10 real certificates with personal details blurred (at least 3 in Hindi) to
      `evals/certificates/` and to `labels.json`
- [ ] `python evals/run_vision_eval.py` → `evals/VISION_RESULTS.md`
- [ ] If any field is *hallucinated*, fix the prompt in `vision.py` before quoting a number

## 4. Data you can stand behind (ongoing)
- [ ] Verify at least the 20 most-used schemes against their official source
      (`data/VERIFICATION.md`), set `verification.status` to `verified`
- [ ] Every January: update Lek Ladki's `max_age` and re-check state pension amounts

## 5. Real users (≈1 afternoon)
- [ ] Watch 3–4 people (ideally someone who isn't a student) use it on their phone without help
- [ ] Note where they hesitate or quit; especially whether ~8 questions feels too long
- [ ] Fix the top 2 problems

## 6. Show it
- [ ] Post `docs/demo.gif` or the MP4 on LinkedIn with 3 lines: problem, approach, result
- [ ] Update the resume bullets with the held-out numbers from step 2
