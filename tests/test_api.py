import pytest
from fastapi.testclient import TestClient

import api.main as api
import explain
import vision

client = TestClient(api.app)

FARMER = dict(age=45, gender="Male", state="Uttar Pradesh", area="Rural", category="OBC",
              occupation="Farmer", income=120000, marital_status="Married",
              study_level="Not studying")


@pytest.fixture(autouse=True)
def reset_limits():
    api._hits.clear()
    yield
    api._hits.clear()


def post(history=(), **profile_changes):
    return client.post("/api/evaluate", json={"profile": {**FARMER, **profile_changes},
                                              "history": list(history)})


def test_health_and_meta():
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["schemes"] >= 100
    m = client.get("/api/meta").json()
    assert "Uttar Pradesh" in m["options"]["state"]
    assert set(m["states_with_schemes"]) >= {"Delhi", "Maharashtra", "Rajasthan", "Uttar Pradesh"}


def test_evaluate_returns_groups_question_and_documents():
    r = post().json()
    assert r["counts"] == {"eligible": 9, "maybe": 12, "not_eligible": 83}
    assert r["question"]["field"] == "disability_percent"
    assert r["question"]["no_label"] == "No disability"
    assert r["documents"] and all(d["for"] for d in r["documents"])
    assert {"pm-kisan"} & {s["id"] for s in r["maybe"]}          # land not answered yet


def test_history_is_replayed_and_dont_know_is_not_asked_again():
    hist = [{"field": "disability_percent", "value": 0},
            {"field": "income_tax_payer", "value": False},
            {"field": "owns_farmland", "value": True}]
    r = post(hist).json()
    assert r["answered"] == 3
    assert "pm-kisan" in {s["id"] for s in r["eligible"]}
    nxt = r["question"]["field"]
    r2 = post(hist + [{"field": nxt, "value": None}]).json()
    assert r2["question"] is None or r2["question"]["field"] != nxt
    assert r2["answered"] == 3


@pytest.mark.parametrize("changes, history, msg", [
    (dict(state="Narnia"), [], "not a valid state"),
    (dict(age=200), [], "age"),
    (dict(income=-5), [], "income"),
    (dict(occupation=None), [], "'occupation' is required"),
    ({}, [{"field": "bpl_card", "value": "yes"}], "true or false"),
    ({}, [{"field": "favourite_colour", "value": True}], "not a follow-up question"),
    ({}, [{"field": "study_level", "value": "Kindergarten"}], "not an option"),
    ({}, [{"field": "disability_percent", "value": 150}], "from 0 to 100"),
])
def test_rejects_bad_input(changes, history, msg):
    r = post(history, **changes)
    assert r.status_code == 422
    assert msg in r.text


def test_client_cannot_inject_non_form_fields():
    # follow-up fields can only come through `history`, never through the form payload
    r = post(owns_farmland=True, income_tax_payer=False, disability_percent=0).json()
    assert r["counts"]["eligible"] == 9


def test_history_length_is_capped():
    hist = [{"field": "bpl_card", "value": None}] * (api.MAX_HISTORY + 1)
    assert post(hist).status_code == 422


def test_bad_language_rejected():
    r = client.post("/api/evaluate", json={"profile": FARMER, "language": "Klingon"})
    assert r.status_code == 422


def test_explain_needs_gemini(monkeypatch):
    monkeypatch.setattr(api.config, "API_KEY", None)
    assert client.post("/api/explain", json={"profile": FARMER}).status_code == 503


def test_explain_recomputes_eligibility_and_is_rate_limited(monkeypatch):
    monkeypatch.setattr(api.config, "API_KEY", "test")
    seen = {}

    def fake(payload, language, native, headings):
        seen["payload"], seen["language"], seen["headings"] = payload, language, headings
        return "### PM-KISAN\nsteps"
    monkeypatch.setattr(explain, "explain_localized", fake)
    body = {"profile": FARMER, "history": [{"field": "owns_farmland", "value": True},
                                           {"field": "income_tax_payer", "value": False}],
            "language": "Hindi"}
    r = client.post("/api/explain", json=body)
    assert r.status_code == 200 and r.json()["markdown"].startswith("### PM-KISAN")
    assert "PM-KISAN" in seen["payload"] and seen["language"] == "Hindi"
    assert "प्रधानमंत्री किसान सम्मान निधि" in seen["payload"]          # localized name sent
    assert seen["headings"]["why"] == "आप पात्र क्यों हैं"
    for _ in range(api.LIMITS["explain"][0] - 1):
        assert client.post("/api/explain", json=body).status_code == 200
    blocked = client.post("/api/explain", json=body)
    assert blocked.status_code == 429 and blocked.headers["retry-after"] == "60"


def test_certificate_checks_type_and_size(monkeypatch):
    monkeypatch.setattr(api.config, "API_KEY", "test")
    r = client.post("/api/extract-certificate", files={"file": ("x.pdf", b"%PDF", "application/pdf")})
    assert r.status_code == 415
    big = b"0" * (api.MAX_UPLOAD_BYTES + 1)
    r = client.post("/api/extract-certificate", files={"file": ("x.png", big, "image/png")})
    assert r.status_code == 413


def test_certificate_output_is_filtered_to_valid_values(monkeypatch):
    monkeypatch.setattr(api.config, "API_KEY", "test")
    monkeypatch.setattr(vision, "extract_fields", lambda data, mime: {
        "age": 34, "annual_income": 120000, "category": "Dalit", "state": "Uttar Pradesh",
        "gender": "Female"})
    r = client.post("/api/extract-certificate", files={"file": ("c.png", b"\x89PNG", "image/png")})
    assert r.status_code == 200
    assert r.json()["fields"] == {"age": 34, "income": 120000, "state": "Uttar Pradesh",
                                  "gender": "Female"}           # invalid category dropped


def test_works_without_gemini_key(monkeypatch):
    monkeypatch.setattr(api.config, "API_KEY", None)
    r = client.post("/api/evaluate", json={"profile": FARMER, "language": "Hindi"})
    assert r.status_code == 200                       # static locale text: no Gemini needed
    assert r.json()["question"]["text"].startswith("क्या आपको कोई दिव्यांगता है")


def test_rate_limit_cannot_be_dodged_with_a_fake_forwarded_header(monkeypatch):
    monkeypatch.setattr(api.config, "API_KEY", "test")
    monkeypatch.setattr(explain, "explain_payload", lambda p, l: "ok")
    body = {"profile": FARMER, "history": [{"field": "owns_farmland", "value": True},
                                           {"field": "income_tax_payer", "value": False}]}
    codes = [client.post("/api/explain", json=body,
                         headers={"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.7"}).status_code
             for i in range(api.LIMITS["explain"][0] + 1)]
    assert codes[-1] == 429          # same real client (last hop) despite changing first entry
