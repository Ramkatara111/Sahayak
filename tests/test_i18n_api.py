"""Every endpoint in every language: the language travels with each request, everything a user
reads comes back in that language, and verdicts, URLs and limits are identical across languages."""
import json
import re

import pytest
from fastapi.testclient import TestClient

import api.main as api
import explain
import i18n
import llm

client = TestClient(api.app)
CODES = i18n.CODES
NON_EN = [c for c in CODES if c != "en"]
SCRIPT = {"hi": r"[ऀ-ॿ]", "mr": r"[ऀ-ॿ]", "bn": r"[ঀ-৿]",
          "pa": r"[਀-੿]", "gu": r"[઀-૿]", "ta": r"[஀-௿]",
          "te": r"[ఀ-౿]", "kn": r"[ಀ-೿]", "ml": r"[ഀ-ൿ]"}
FARMER = dict(age=45, gender="Male", state="Uttar Pradesh", area="Rural", category="OBC",
              occupation="Farmer", income=120000, marital_status="Married", study_level="Not studying")
WIDOW = dict(age=67, gender="Female", state="Maharashtra", area="Urban", category="SC",
             occupation="Homemaker", income=40000, marital_status="Widowed", study_level="Not studying")
HISTORY = [{"field": "owns_farmland", "value": True}, {"field": "income_tax_payer", "value": False},
           {"field": "bpl_card", "value": True}, {"field": "disability_percent", "value": 0}]
DATA = {s["id"]: s for s in api.load_schemes()}


def script(code, text):
    return bool(re.search(SCRIPT[code], text or ""))


@pytest.fixture(autouse=True)
def no_gemini_at_request_time(monkeypatch):
    """Static text must never need Gemini: any call fails the test (explain tests opt out)."""
    api._hits.clear()

    def boom():
        raise AssertionError("Gemini was called")
    monkeypatch.setattr(llm, "client", boom)
    monkeypatch.setattr(explain, "client", boom)
    yield
    api._hits.clear()


def ev(language, profile=FARMER, history=HISTORY):
    r = client.post("/api/evaluate", json={"profile": profile, "history": history, "language": language})
    assert r.status_code == 200, r.text
    return r.json()


def ids(res):
    return {k: [s["id"] for s in res[k]] for k in ("eligible", "maybe", "not_eligible")}


# ------------------------------------------------------------------ evaluate
@pytest.mark.parametrize("profile", [FARMER, WIDOW])
@pytest.mark.parametrize("code", CODES)
def test_verdicts_urls_and_counts_identical_in_every_language(code, profile):
    en, res = ev("en", profile), ev(code, profile)
    assert ids(res) == ids(en) and res["counts"] == en["counts"]
    assert res["language"]["code"] == code
    for s in res["eligible"] + res["maybe"]:
        d = DATA[s["id"]]
        assert s["apply_url"] == d["apply_url"] and s["source_url"] == d["source_url"]
        assert s["name_official"] == d["name"] and s["level"] == d["level"]
        assert [c["status"] for c in s["checks"]] == [c["status"] for c in
                next(x for x in en["eligible"] + en["maybe"] if x["id"] == s["id"])["checks"]]
    assert [d["name_official"] for d in res["documents"]] == [d["name"] for d in en["documents"]]


@pytest.mark.parametrize("code", NON_EN)
def test_everything_static_is_in_the_selected_language(code):
    res = ev(code)
    q = res["question"]
    assert q and script(code, q["text"]), q
    for o in q["options"]:
        assert o["label"] == i18n.option_label(code, q["field"], o["value"])
    for s in res["eligible"] + res["maybe"]:
        assert script(code, s["level_label"])
        for c in s["checks"]:
            assert script(code, c["detail"]), (s["id"], c["detail"])
        for m in s.get("missing", []):
            assert script(code, m), m
        assert s["original"]["name"] == DATA[s["id"]]["name"]                # English kept for the toggle
    for s in res["not_eligible"]:
        assert s["reasons"] and all(script(code, r) for r in s["reasons"]), s


def test_hindi_scheme_content_is_translated_with_official_name_alongside():
    res = ev("hi")
    assert res["language"] == {"code": "hi", "requested": "hi", "untranslated": 0, "unofficial": True,
                               "content": {"status": "full", "schemes_translated": 104, "schemes_total": 104}}
    for s in res["eligible"] + res["maybe"]:
        assert s["translated"]
        for f in ("name", "description", "benefits", "department"):
            assert script("hi", s[f]), (s["id"], f, s[f])
        assert all(script("hi", d) for d in s["documents"])
    kisan = next(s for s in res["eligible"] + res["maybe"] if s["id"] == "pm-kisan")
    assert kisan["name"] == "प्रधानमंत्री किसान सम्मान निधि" and kisan["name_official"] == "PM-KISAN"
    assert "₹6,000" in kisan["benefits"]                                     # numbers unchanged
    assert all(script("hi", d["name"]) for d in res["documents"])


@pytest.mark.parametrize("code", [c for c in NON_EN if c != "hi"])
def test_untranslated_content_is_english_and_flagged(code):
    if (i18n.TRANSLATIONS / f"{code}.json").exists():
        pytest.skip("content generated for this language")
    res = ev(code)
    shown = res["eligible"] + res["maybe"] + res["not_eligible"]
    assert res["language"]["untranslated"] == len(shown)
    assert all(not s["translated"] for s in shown)
    s = (res["eligible"] + res["maybe"])[0]
    assert s["name"] == DATA[s["id"]]["name"] and s["description"] == DATA[s["id"]]["description"]


def test_english_output_is_unchanged_engine_text():
    res = ev("en")
    assert res["language"]["unofficial"] is False
    for s in res["eligible"] + res["maybe"]:
        d = DATA[s["id"]]
        assert s["name"] == d["name"] and s["benefits"] == d["benefits"] and "original" not in s
        assert s["level_label"] == ("Central govt" if d["level"] == "Central" else d["level"])


def test_switching_back_and_forth_is_stateless():
    a, b, c = ev("en"), ev("hi"), ev("en")
    assert a == c and b != a
    t, bn = ev("ta"), ev("bn")
    assert ids(t) == ids(bn) and t["question"]["text"] != bn["question"]["text"]


@pytest.mark.parametrize("name,code", [("Hindi", "hi"), ("tamil", "ta"), ("PA", "pa"), ("English", "en")])
def test_language_names_and_codes_both_accepted(name, code):
    assert ev(name)["language"]["code"] == code


def test_unknown_language_is_a_coded_422():
    r = client.post("/api/evaluate", json={"profile": FARMER, "language": "Klingon"})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "bad_language"


def test_errors_carry_a_code_for_the_frontend():
    r = client.post("/api/evaluate", json={"profile": {**FARMER, "age": None}, "language": "hi"})
    assert r.status_code == 422 and r.json()["detail"] == {"code": "missing_field", "message": "'age' is required"}


# ------------------------------------------------------------------ meta
@pytest.mark.parametrize("code", CODES)
def test_meta_labels_in_every_language(code):
    m = client.get(f"/api/meta?language={code}").json()
    assert m["language"] == code
    assert [l["code"] for l in m["languages"]] == CODES
    assert m["languages"][1]["native"] == "हिन्दी"
    assert m["options"] == api.VOCAB                                           # values never translated
    for f, vals in api.VOCAB.items():
        assert list(m["option_labels"][f]) == vals
    if code != "en":
        assert script(code, m["option_labels"]["area"]["Rural"])


# ------------------------------------------------------------------ explain (AI instructions)
def explain_body(code):
    return {"profile": FARMER, "history": HISTORY, "language": code}


@pytest.mark.parametrize("code", NON_EN)
def test_guide_prompt_gets_language_localized_content_and_headings(code, monkeypatch):
    monkeypatch.setattr(api.config, "API_KEY", "test")
    seen = {}

    def fake(payload, language, native, headings):
        seen.update(payload=json.loads(payload), language=language, native=native, headings=headings)
        return "### ok"
    monkeypatch.setattr(explain, "explain_localized", fake)
    monkeypatch.setattr(explain, "explain_payload", lambda *a: pytest.fail("English path used"))
    r = client.post("/api/explain", json=explain_body(code))
    assert r.status_code == 200 and r.json() == {"markdown": "### ok", "language": code}
    assert seen["language"] == i18n.english_name(code) and seen["native"] == i18n.BY_CODE[code]["native"]
    assert seen["headings"] == i18n.locale(code)["guide"]
    for item in seen["payload"]:
        d = next(s for s in DATA.values() if s["name"] == item["official_name"])
        assert item["apply_url"] == d["apply_url"]                             # links untouched
        assert all(script(code, w) for w in item["why_eligible"])
    if code == "hi":
        assert any(i["name"] == "प्रधानमंत्री किसान सम्मान निधि" for i in seen["payload"])


def test_english_guide_uses_the_original_prompt(monkeypatch):
    monkeypatch.setattr(api.config, "API_KEY", "test")
    seen = {}
    monkeypatch.setattr(explain, "explain_payload", lambda p, l: seen.update(lang=l) or "### en")
    monkeypatch.setattr(explain, "explain_localized", lambda *a: pytest.fail("localized path used"))
    assert client.post("/api/explain", json=explain_body("en")).json()["markdown"] == "### en"
    assert seen["lang"] == "English"


def test_localized_prompt_contains_headings_and_rules(monkeypatch):
    """The real prompt builder (Gemini mocked at the client level)."""
    captured = {}

    class Models:
        def generate_content(self, model, contents, **kw):
            captured["prompt"] = contents
            return type("R", (), {"text": "### x"})()
    monkeypatch.setattr(explain, "client", lambda: type("C", (), {"models": Models()})())
    h = i18n.locale("ta")["guide"]
    assert explain.explain_localized("[]", "Tamil", "தமிழ்", h) == "### x"
    p = captured["prompt"]
    assert "Tamil (தமிழ்)" in p and all(f"**{v}:**" in p for v in h.values())
    assert "never translate official_name" in p and "Copy every link" in p


@pytest.mark.parametrize("failure", ["raise", "empty"])
def test_guide_failure_is_a_coded_502_not_a_crash(failure, monkeypatch):
    monkeypatch.setattr(api.config, "API_KEY", "test")

    def bad(*a):
        if failure == "raise":
            raise RuntimeError("Gemini down")
        return "  "
    monkeypatch.setattr(explain, "explain_localized", bad)
    r = client.post("/api/explain", json=explain_body("bn"))
    assert r.status_code == 502 and r.json()["detail"]["code"] == "explain_failed"
    assert ev("bn")["language"]["code"] == "bn"                               # app still works


def test_explain_rejects_unknown_language_before_spending_quota(monkeypatch):
    monkeypatch.setattr(api.config, "API_KEY", "test")
    r = client.post("/api/explain", json={**explain_body("en"), "language": "xx"})
    assert r.status_code == 422 and not api._hits


# ------------------------------------------------------------------ availability + toggle data
def test_meta_reports_content_status_for_every_language():
    langs = {l["code"]: l["content"] for l in client.get("/api/meta").json()["languages"]}
    assert set(langs) == set(CODES)
    assert langs["en"]["status"] == langs["hi"]["status"] == "full"
    for code in NON_EN:
        st = langs[code]
        assert st["schemes_total"] == len(DATA)
        exists = (i18n.TRANSLATIONS / f"{code}.json").exists()
        assert st["status"] in (("full", "partial") if exists else ("none",)), (code, st)
        assert ev(code)["language"]["content"] == st                          # same on evaluate


@pytest.mark.parametrize("code", NON_EN)
def test_english_original_is_the_exact_source_for_every_scheme(code):
    """What the "Show English original" toggle displays, for all 104 schemes, and verdicts identical."""
    from rules import check
    profile = api.clean_profile(FARMER)
    for s in DATA.values():
        v = check(profile, s["rules"])
        out, en = api.scheme_out(s, v, code, profile), api.scheme_out(s, v, "en", profile)
        o = out["original"]
        assert (o["name"], o["description"], o["benefits"], o["notes"], o["department"], o["documents"]) == \
               (s["name"], s["description"], s["benefits"], s.get("notes", ""), s["department"], s["documents"])
        assert o["checks"] == [c["detail"] for c in en["checks"]]
        assert [c["status"] for c in out["checks"]] == [c["status"] for c in en["checks"]]
        assert out["apply_url"] == en["apply_url"] and out["source_url"] == en["source_url"]
