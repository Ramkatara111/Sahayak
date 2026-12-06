import json

import streamlit as st

from config import API_KEY

st.set_page_config(page_title="Sahayak", page_icon="🌉", layout="wide")

if not API_KEY:
    st.error("GEMINI_API_KEY missing. Add it to the .env file and restart.")
    st.stop()

from explain import build_payload, explain_payload, translate_texts  # noqa: E402
from followup import apply_answer, next_question  # noqa: E402
from rag import load_schemes, retrieve  # noqa: E402
from rules import PROFILE_FIELDS, evaluate_all  # noqa: E402
from vision import extract_fields  # noqa: E402
from vocab import (AREAS, CATEGORIES, GENDERS, LANGUAGES, MARITAL_STATUSES,  # noqa: E402
                   OCCUPATIONS, STATES, STUDY_LEVELS)

NOT_SURE = "Not sure / skip"
SS = st.session_state


def idx(options, value):
    return options.index(value) if value in options else 0


# ---------- cached helpers (avoid repeat API calls on every rerun) ----------
@st.cache_data(show_spinner=False)
def ranked_ids(profile_json: str):
    ranked, used = retrieve(json.loads(profile_json))
    return [s["id"] for s in ranked], used


@st.cache_data(show_spinner=False)
def cached_translate(texts: tuple, language: str):
    return translate_texts(texts, language)


@st.cache_data(show_spinner=False)
def cached_explain(payload: str, language: str):
    return explain_payload(payload, language)


@st.cache_data(show_spinner=False)
def all_schemes():
    return load_schemes()


def replay(base, history):
    """Rebuild the profile from the form answers + follow-up answers (enables undo)."""
    p = dict(base)
    for field, value in history:
        p = apply_answer(p, field, value)
    return p


def start(profile):
    SS.base_profile = profile
    SS.history = []          # [(field, value or None)]
    SS.guide = None
    SS.base_eligible = None


def record(field, value):
    SS.history = SS.history + [(field, value)]
    SS.guide = None
    st.rerun()


ex = SS.get("extracted", {})

# ---------- Sidebar ----------
with st.sidebar:
    st.header("Settings")
    language = st.selectbox("Language", LANGUAGES)
    st.divider()
    st.subheader("Optional: upload certificate")
    st.caption("Income / caste / domicile certificate (image). Fields auto-fill the form. "
               "The image is sent to Google Gemini to read it and is not stored by this app.")
    up = st.file_uploader("Certificate", type=["png", "jpg", "jpeg"])
    if up and st.button("Extract details"):
        with st.spinner("Reading document..."):
            try:
                SS["extracted"] = extract_fields(up.getvalue(), up.type)
                st.rerun()
            except Exception as e:
                st.error(f"Could not read document: {e}")
    if ex:
        st.success(f"Extracted: {ex}")

# ---------- Short form ----------
st.title("🌉 Sahayak")
st.caption("Fill 9 basic details about the person who will benefit. We check 100+ central and "
           "state schemes, then ask only the questions that matter for you.")

with st.form("profile"):
    c1, c2, c3 = st.columns(3)
    age = c1.number_input("Age", 0, 120, int(ex.get("age") or 30))
    gender = c1.selectbox("Gender", GENDERS, idx(GENDERS, ex.get("gender")),
                          help="'Other' means transgender / third gender.")
    occupation = c1.selectbox("Occupation", OCCUPATIONS)
    income = c2.number_input("Annual family income (Rs)", 0, 10_000_000,
                             int(ex.get("annual_income") or 100000), step=10000)
    category = c2.selectbox("Category", CATEGORIES, idx(CATEGORIES, ex.get("category")))
    state = c2.selectbox("State", STATES, idx(STATES, ex.get("state")))
    area = c3.selectbox("Area", AREAS)
    marital = c3.selectbox("Marital status", [NOT_SURE] + MARITAL_STATUSES)
    study = c3.selectbox("Currently studying in", STUDY_LEVELS)
    if st.form_submit_button("Find my schemes", type="primary"):
        base = {f: None for f in PROFILE_FIELDS}
        base.update({"age": int(age), "gender": gender, "occupation": occupation,
                     "income": int(income), "category": category, "state": state, "area": area,
                     "marital_status": None if marital == NOT_SURE else marital,
                     "study_level": study})
        start(base)

if "base_profile" not in SS:
    st.stop()

# ---------- Evaluate ----------
profile = replay(SS.base_profile, SS.history)
skipped = {f for f, v in SS.history if v is None}
by_id = {s["id"]: s for s in all_schemes()}
with st.spinner("Searching schemes and verifying eligibility..."):
    order, used_ranking = ranked_ids(json.dumps(SS.base_profile, sort_keys=True))
schemes = [by_id[i] for i in order if i in by_id]
groups = evaluate_all(profile, schemes)
eligible, maybe, not_eligible = groups["eligible"], groups["maybe"], groups["not_eligible"]
if SS.base_eligible is None:
    SS.base_eligible = len(eligible)

if not used_ranking:
    st.warning("Semantic ranking unavailable (embedding API issue). Results below are "
               "still correct; only the ordering is default.")

# ---------- Follow-up question ----------
answered = sum(1 for _, v in SS.history if v is not None)
gained = len(eligible) - SS.base_eligible
q = next_question(profile, schemes, skipped)

st.subheader("🗣️ Quick questions")
if SS.history:
    st.write(f"You answered **{answered}** question(s) → **{gained:+d}** scheme(s) confirmed "
             f"since the form. **{len(maybe)}** still need an answer.")

if q:
    spec = q["question"]
    texts = (spec["text"], spec.get("help", ""), "Yes", "No", "Don't know", "Save")
    texts += tuple(spec.get("options", []))
    tr = cached_translate(texts, language)
    q_text, q_help, t_yes, t_no, t_dk, t_save = tr[:6]
    opt_labels = tr[6:]
    names = [s["name"] for s in q["decides"]]
    with st.container(border=True):
        st.markdown(f"**Question {len(SS.history) + 1}.** {q_text}")
        if q_help:
            st.caption(q_help + (f" — [{spec['link']}]({spec['link']})" if spec.get("link") else ""))
        st.caption(f"This decides {len(names)} scheme(s): " + ", ".join(names[:3])
                   + (f" and {len(names) - 3} more" if len(names) > 3 else ""))
        key = f"q{len(SS.history)}"
        if spec["kind"] == "yes_no":
            b1, b2, b3, _ = st.columns([1, 1, 1, 3])
            if b1.button(t_yes, key=key + "y", type="primary", use_container_width=True):
                record(q["field"], True)
            if b2.button(t_no, key=key + "n", use_container_width=True):
                record(q["field"], False)
            if b3.button(t_dk, key=key + "d", use_container_width=True):
                record(q["field"], None)
        else:
            if spec["kind"] == "number":
                value = st.number_input(spec.get("unit", "Value"), spec["min"], spec["max"],
                                        spec["min"], step=spec["step"], key=key + "v")
            else:
                pick = st.selectbox(" ", opt_labels, key=key + "v", label_visibility="collapsed")
                value = spec["options"][opt_labels.index(pick)]
            b1, b2, _ = st.columns([1, 1, 4])
            if b1.button(t_save, key=key + "s", type="primary", use_container_width=True):
                record(q["field"], value)
            if b2.button(t_dk, key=key + "d", use_container_width=True):
                record(q["field"], None)
else:
    if maybe:
        st.info(f"No more questions we can ask. {len(maybe)} scheme(s) stay 'maybe' because of "
                "'Don't know' answers — check them on their official portals.")
    else:
        st.success("All done — every scheme is decided.")

u1, u2, _ = st.columns([1, 1, 4])
if SS.history and u1.button("↩ Undo last answer"):
    SS.history = SS.history[:-1]
    SS.guide = None
    st.rerun()
if u2.button("Start over"):
    for k in ("base_profile", "history", "guide", "base_eligible"):
        SS.pop(k, None)
    st.rerun()

# ---------- Results ----------
st.divider()
m1, m2, m3 = st.columns(3)
m1.metric("✅ Eligible", len(eligible), delta=gained or None)
m2.metric("❓ Maybe", len(maybe))
m3.metric("❌ Not eligible", len(not_eligible))
st.caption("Eligibility is decided by a deterministic rule engine (no AI). "
           "AI is used only to rank, translate questions and explain.")


def scheme_card(s, v):
    badge = "🏛️ Central" if s["level"] == "Central" else f"📍 {s['level']}"
    checked = " · ✔ source checked" if s["verification"]["status"] != "unverified" else ""
    with st.expander(f"{s['name']} — {badge}{checked}"):
        st.write(s["benefits"])
        for c in v["checks"]:
            icon = {"pass": "✅", "fail": "❌", "unknown": "❓"}[c["status"]]
            st.write(f"{icon} {c['detail']}")
        if s.get("notes"):
            st.info(s["notes"])
        st.markdown(f"[Apply / official portal]({s['apply_url']}) · [Source]({s['source_url']})")


st.subheader(f"✅ You qualify for {len(eligible)} scheme(s)")
for s, v in eligible:
    scheme_card(s, v)

if maybe:
    st.subheader(f"❓ You may qualify for {len(maybe)} more")
    for s, v in maybe:
        scheme_card(s, v)

if eligible:
    st.subheader("📋 Plain-language guide & action plan")
    payload = build_payload(eligible)
    if SS.get("guide") and SS.guide[0] == (payload, language):
        st.markdown(SS.guide[1])
    elif st.button(f"Write my action plan in {language}"):
        with st.spinner("Writing your action plan..."):
            try:
                SS.guide = ((payload, language), cached_explain(payload, language))
                st.rerun()
            except Exception as e:
                st.warning(f"Explanation failed ({e}). Eligibility results above are still valid.")

with st.expander(f"Schemes you do NOT qualify for ({len(not_eligible)})"):
    for s, v in not_eligible:
        failed = [c["detail"] for c in v["checks"] if c["status"] == "fail"]
        st.write(f"**{s['name']}** — " + "; ".join(failed))

st.info("Scheme rules are simplified from official sources and can change. "
        "Always confirm on the official portal before applying.")
