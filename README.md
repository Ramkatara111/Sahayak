# Sahayak – AI-Powered Government Scheme Assistant

**Tell it 9 things about yourself. It asks only the questions that matter, then shows which of 104 Indian government welfare schemes you qualify for — with the reason, the documents to keep ready, and the official link to apply.**

<p align="center"><img src="docs/demo.gif" alt="Sahayak demo: a 52-year-old widow in rural Uttar Pradesh fills 9 fields, answers 12 short questions, and gets 11 confirmed schemes" width="760"/></p>

| | |
|---|---|
| Schemes covered | 104 — 65 central + 39 from Uttar Pradesh, Delhi, Maharashtra, Rajasthan |
| Who decides eligibility | A deterministic rule engine. **AI never decides who qualifies.** |
| Questions per person | 9 form fields + 8.5 adaptive questions on average |
| Measured accuracy | 98.9% precision, 100% recall, 0 missed schemes on 50 hand-labelled profiles* |
| Tests | 235 backend tests passed (16 skipped) + 173 frontend tests passed |

<sub>*In-sample: these profiles were also used to improve the rules. A held-out evaluation kit is in [`evals/heldout/`](evals/heldout/README.md).</sub>

### Why it is built this way
- **Rules, not a chatbot, decide eligibility.** An LLM can sound sure and be wrong about a pension rule; a rule engine gives the same answer every time and shows each reason (✓ / ✗ / ?).
- **It asks only what matters.** After 9 basic fields, it picks the one question that settles the most undecided schemes, repeats, and stops — "I don't know" is always allowed.
- **It is measured.** A labelled eval set caught 11 rule bugs and 25 missed schemes before any user did.

<p align="center">
  <a href="https://sahayak-zeso.onrender.com/">
    <img src="https://img.shields.io/badge/Live%20Demo-Open%20Sahayak-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Open Sahayak"/>
  </a>
  <a href="https://github.com/Ramkatara111">
    <img src="https://img.shields.io/badge/GitHub-Ramkatara111-181717?style=for-the-badge&logo=github" alt="GitHub"/>
  </a>
  <a href="https://www.linkedin.com/in/ram-katara1115/">
    <img src="https://img.shields.io/badge/LinkedIn-Ram%20Katara-0A66C2?style=for-the-badge&logo=linkedin" alt="LinkedIn"/>
  </a>
</p>

---

## ✨ Features

- **104 Schemes, Central + State:** 65 central schemes plus 39 state schemes from Uttar Pradesh, Delhi, Maharashtra and Rajasthan, each linked to its official portal and source.
- **Three-way Eligibility (eligible / maybe / not eligible):** A deterministic Python rule engine (`rules.py`, no AI) checks age, income, gender, state, rural/urban, category, occupation, marital status, course, disability %, land holding and yes/no conditions (BPL card, pucca house, income-tax payer…). If a needed detail is missing, the scheme is marked **maybe** instead of guessed.
- **Short form + smart follow-up questions:** Only 9 basic fields up front. The app then asks one question at a time — always the one that settles the most undecided schemes — and stops when nothing is left to decide (8.5 questions on average). "Don't know" and undo are supported.
- **OR conditions:** Rules support alternatives, e.g. Stand-Up India (*SC/ST* **or** *women*) and UP pensions (*rural ≤ Rs 46,080* **or** *urban ≤ Rs 56,460*).
- **Explained results:** Every verdict lists each criterion with ✅ / ❌ / ❓ and the scheme's important conditions.
- **Documents checklist:** One combined list of the documents needed for every confirmed scheme.
- **10 languages:** English, हिन्दी, বাংলা, தமிழ், తెలుగు, मराठी, ગુજરાતી, ಕನ್ನಡ, മലയാളം, ਪੰਜਾਬੀ. The whole interface, form options, follow-up questions, eligibility reasons, error messages and the "how to apply" guide switch instantly; scheme content is fully translated in Hindi. See [Languages](#-languages).
- **AI-Powered Explanations:** Gemini explains scheme details in the user's selected language.
- **Semantic Ranking:** Gemini embeddings order schemes by relevance to the profile (ranking only — nothing is filtered out by AI).
- **Certificate Reading:** Upload certificates for Gemini-powered information extraction.

## 🌐 Languages

English is the default. Picking a language switches everything at once, without reloading:

| What | How it is translated |
|---|---|
| Interface, buttons, loading, empty and error states | Dictionaries in `web/src/locales/` (no API call) |
| Form options (state, category, occupation, …) | `locales/<code>.json`; the engine always receives the English value |
| Follow-up questions, eligibility reasons, "depends on" fields | Rebuilt from templates in `locales/` using the engine's own numbers; checked against the engine on 10,400 profile × scheme pairs per language |
| Scheme names, descriptions, benefits, notes, documents | `data/translations/<code>.json`, shown as *translated name* + official English name |
| "How to apply" guide | Gemini, with the localised content and fixed localised headings |

Eligibility never depends on language: verdicts, limits, IDs and official URLs are the same in
every language (tested). Nothing is translated by Gemini while a user waits, except the guide.

**Scheme content status:** Hindi is complete (written by hand, *unreviewed*). The other eight
languages show English scheme content until you generate it. Users always see which case they
are in: a banner under the header says whether scheme details are fully translated, partly
translated (with counts) or still in English, and each untranslated scheme is marked
"Not yet translated". `/api/meta` reports the same status per language.

```bash
# GEMINI_API_KEY in .env in the project root (see .env.example)
python scripts/translate_content.py all     # or one language: ta, bn, te, mr, gu, kn, ml, pa
                                            # ~170 calls, paced for the free tier: roughly 20-30 min
python validate_data.py                     # fails if any translation changed a number, link or abbreviation
```

The script is resumable: it saves after every batch, so an interrupted run (quota, network,
Ctrl-C) continues where it stopped, and existing translations, including the hand-written
Hindi, are reused unless their English source changed. It sends only display text (never rules or links), rejects any translation that
changes a number, URL or abbreviation, retries once, and leaves that field in English if it
still fails. Each entry stores a fingerprint of the English it came from, so when you edit a
scheme the old translation is ignored (English is shown) until you re-run the script. Have a
native speaker review a file before setting `"reviewed": true` in it.

If you change form options in `locales/`, run `python scripts/sync_web_locales.py` (a test
fails if the frontend copy drifts). Browser check: `python tests/e2e_languages.py` with the
server running.

<p align="center">
  <img src="docs/i18n/hi.png" alt="Results in Hindi with official English names under each scheme" width="640"/>
</p>

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Tailwind CSS 4, Vite |
| Backend | FastAPI (Python 3.12), Uvicorn |
| Eligibility | Deterministic rule engine (`rules.py`) + adaptive follow-up questions (`followup.py`) |
| AI | Google Gemini — embeddings for ranking, plain-language guides, certificate reading, one-off content translation |
| Languages | Dictionary-based localisation (`i18n/`, `locales/`, `web/src/locales/`), 10 languages, no AI at request time |
| Data | `data/schemes.json` — 104 schemes, validated by `validate_data.py` |
| Testing | pytest (235 passed, 16 skipped), vitest (173 tests), 50-profile labelled eval set, held-out eval kit, Playwright language check |
| Deployment | Docker → Render (API + app in one service); optional Vercel for the frontend |

## 🏗️ Architecture

```text
 Browser (React)                         FastAPI  (api/main.py)
 ───────────────                         ──────────────────────
 9-field short form  ──POST /api/evaluate──▶  validate input
 answers so far                             replay answers  (followup.apply_answer)
                                            rank schemes    (Gemini embeddings, cached; optional)
                                            rule engine     (rules.py — no AI)
 results + next question ◀───────────────   pick next question (followup.py — no AI)

 "How to apply"      ──POST /api/explain───▶  re-run rules server-side, Gemini writes the guide
 certificate photo   ──POST /api/extract-certificate──▶ Gemini reads it in memory (not stored)
```

The API is **stateless**: the browser sends the form and the list of answers each time, so
undo is just "send one answer fewer", and the server never trusts results computed by the
client. The Gemini key lives only on the server. Without a key, eligibility, questions and
results still work in every language; only ranking, guides and certificate reading are switched off.

## 🚀 Live Demo

**Try Sahayak:** https://sahayak-zeso.onrender.com/ (original Streamlit version — replace with the Render URL after deploying)

<p align="center">
  <img src="docs/screenshot-desktop.png" alt="Desktop: question card on the left, confirmed schemes with Eligible stamps on the right" width="640"/>
  <img src="docs/screenshot-mobile.png" alt="Mobile: the 9-field form" width="200"/>
</p>

## 📂 Project Structure

```text
Sahayak/
├── api/main.py          # FastAPI: /api/evaluate, /api/explain, /api/extract-certificate, /api/meta
├── web/                 # React + Tailwind frontend (Vite)
│   └── src/components/  # ProfileForm, QuestionCard, SchemeRow, Documents, ActionPlan, …
├── rules.py             # deterministic eligibility engine (eligible / maybe / not eligible)
├── followup.py          # picks the next most useful question (no AI)
├── questions.py         # wording + input type for every follow-up question
├── vocab.py             # allowed values for every field
├── rag.py               # semantic ranking with Gemini embeddings (cached)
├── explain.py           # plain-language guides (Gemini)
├── i18n/                # localisation: labels, eligibility reasons, scheme content, safety checks
├── locales/             # UI dictionaries for the API (10 languages)
├── vision.py            # certificate reading (Gemini)
├── llm.py               # lazy Gemini client (app works without a key)
├── validate_data.py     # schema + vocabulary checks for schemes.json
├── app.py               # original Streamlit app (still works)
├── scripts/             # translate_content.py (Gemini, checked), sync_web_locales.py
├── data/
│   ├── schemes.json     # 104 schemes with rules, sources and verification status
│   ├── translations/    # scheme content per language (hi.json done; others via the script)
│   └── VERIFICATION.md  # checklist for verifying each scheme against its source
├── evals/               # labelled eval set, scorers, results (see evals/README.md)
├── tests/               # 251 collected pytest tests (235 passed, 16 skipped): engine, data, follow-ups, eval, API, languages
├── docs/                # demo GIF and screenshots
├── Dockerfile           # builds the frontend, then serves it from the API
└── render.yaml          # one-click Render deploy
```

## ⚙️ Run Locally

You need Python 3.10+, Node 20+ and (optionally) a Gemini API key from
[Google AI Studio](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/Ramkatara111/Sahayak.git
cd Sahayak
python -m venv venv
source venv/bin/activate            # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env                # then put your GEMINI_API_KEY in .env
```

**Development (two terminals, hot reload):**

```bash
uvicorn api.main:app --reload       # API on http://localhost:8000  (docs: /docs)
cd web && npm install && npm run dev   # app on http://localhost:5173 (calls the API via a proxy)
```

**Production-like (one server):**

```bash
cd web && npm install && npm run build && cd ..
uvicorn api.main:app                # app + API on http://localhost:8000
```

**With Docker:**

```bash
docker build -t sahayak .
docker run -p 8000:8000 -e GEMINI_API_KEY=your_key sahayak
```

**Original Streamlit app:** `python -m streamlit run app.py`

## ☁️ Deployment

**Option A — Render, one service (recommended, free tier):**
1. Push the repo to GitHub.
2. Render → **New +** → **Blueprint** → choose the repo (it reads `render.yaml`).
3. Set `GEMINI_API_KEY` in the service's **Environment** tab. Deploy.
4. Open the service URL — the React app and the API are served together.

The free tier sleeps after inactivity, so the first visit can take ~30–60 seconds.

**Option B — frontend on Vercel, API on Render:**
1. Deploy the API as in option A.
2. Vercel → **Add New Project** → choose the repo → set **Root Directory** to `web`.
3. Add the environment variable `VITE_API_URL=https://<your-render-service>.onrender.com`.
4. On Render, set `ALLOWED_ORIGINS=https://<your-vercel-app>.vercel.app`.

**Security notes:** the Gemini key is only on the server; Gemini-backed endpoints are rate
limited per IP (5 guides and 5 certificate reads per minute); uploads are limited to 5 MB
PNG/JPG/WEBP and are never written to disk; all input is validated against `vocab.py`. The
rate limiter is in memory — fine for one instance; use Redis if you run several.

## 🧪 Run Tests

```bash
python -m pytest tests -q        # 235 passed, 16 skipped (251 collected)
cd web && npm test && cd ..      # 173 frontend tests (dictionaries, switching, toggle)
python validate_data.py          # checks every scheme against the schema and vocab.py
python evals/run_eval.py         # eligibility eval → evals/RESULTS.md
cd web && npm run build          # type-checks and builds the frontend
```

## 📊 Evaluation

The rule engine is scored against **50 hand-labelled profiles** (5,193 profile × scheme pairs), labelled from official criteria, not from the app's own rules. Details: [`evals/README.md`](evals/README.md).

| Metric | Phase 2 (long form) | Phase 3 (short form + follow-ups) |
|---|---|---|
| Precision (eligible verdicts that are correct) | 92.1% | **98.9%** |
| Recall | 97.4% | **100%** |
| Truly-eligible schemes hidden from the user | 0 | **0** |
| Questions per person | 23 | **9 + 8.5 on average** |

```bash
python evals/run_eval.py          # writes evals/RESULTS.md
python evals/run_vision_eval.py   # certificate-reading accuracy (needs GEMINI_API_KEY)
```

## 🗂️ Scheme Data Format

Each entry in `data/schemes.json` looks like this (trimmed):

```json
{
  "id": "mh-ladki-bahin",
  "name": "Mukhyamantri Majhi Ladki Bahin Yojana",
  "level": "Maharashtra",
  "benefits": "Rs 1,500 per month by DBT.",
  "apply_url": "https://ladakibahin.maharashtra.gov.in",
  "source_url": "https://myscheme.gov.in/schemes/mmlby",
  "rules": {
    "states": ["Maharashtra"], "genders": ["Female"],
    "min_age": 21, "max_age": 65, "max_income": 250000,
    "requires": {"income_tax_payer": false, "govt_employee_in_family": false}
  },
  "notes": "Excluded if a family member owns a four-wheeler…",
  "verification": {"status": "spot-checked", "checked_on": "2026-12-06", "checked_against": "https://…"}
}
```

Rule keys: `min_age`, `max_age`, `max_income`, `min_disability_percent`, `max_land_acres`, `min_years_in_state`, `max_children_in_family`, `genders`, `states`, `areas`, `categories`, `occupations`, `exclude_occupations`, `marital_statuses`, `study_levels`, `requires` (yes/no fields) and `any_of` (list of alternative rule sets). All values must come from `vocab.py`; `validate_data.py` rejects anything else.

`verification.status` is `unverified`, `spot-checked` (compared against the linked source on the given date) or `verified` (rule-by-rule check against the official guideline).

## 📝 Notes & Limitations

- Eligibility is decided only by the rule engine (`rules.py`). Gemini never decides who qualifies.
- Scheme rules are **simplified** from official sources. Conditions that can't be asked as
  simple questions (e.g. "one woman per family", "no criminal record") are listed in each
  scheme's `notes` and shown to the user under *Check before applying*.
- Only 17 of 104 schemes are marked `spot-checked`; the rest are `unverified` until checked
  against their official guidelines (`data/VERIFICATION.md`).
- Some rules depend on official lists the user must look up (PM-JAY, PMAY-Gramin); the
  question links to the official search page.
- Lek Ladki uses an age limit tied to the current year (born on/after 1 April 2023): update it
  every year.
- Eval numbers are measured on 50 profiles that were also used to improve the rules; see
  `evals/README.md` for the caveats and how to get a held-out score.
- Translations are unofficial and unreviewed. The official English text and websites are what
  count; every translated scheme has a "Show English original" toggle.
- Always verify scheme details on the official [myScheme portal](https://www.myscheme.gov.in/).
- Embeddings are cached in `data/embeddings.npz` with a hash of the scheme texts, so they
  rebuild automatically when any scheme is edited. Model names can be changed with the
  `CHAT_MODEL` / `EMBED_MODEL` environment variables.

---

## 👨‍💻 About the Developer

**Ram Katara**

Software Developer | Full-Stack Development | AI-Powered Applications

I'm passionate about building technology-driven solutions that solve real-world problems using software development and AI.

### Connect With Me

<p align="left">
  <a href="https://github.com/Ramkatara111">
    <img src="https://img.shields.io/badge/GitHub-Ramkatara111-181717?style=for-the-badge&logo=github" alt="GitHub"/>
  </a>
  <a href="https://www.linkedin.com/in/ram-katara1115/">
    <img src="https://img.shields.io/badge/LinkedIn-Ram%20Katara-0A66C2?style=for-the-badge&logo=linkedin" alt="LinkedIn"/>
  </a>
</p>

- **GitHub:** https://github.com/Ramkatara111
- **LinkedIn:** https://www.linkedin.com/in/ram-katara1115/
- **Live Project:** https://sahayak-zeso.onrender.com/

---

<p align="center">
  Made by <strong>Ram Katara</strong>
</p>


