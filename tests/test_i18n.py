"""Localisation layer: dictionaries, eligibility reasons, scheme content, safety checks,
fallbacks and the Gemini translation script. Eligibility itself never depends on language."""
import json
import re
import sys
from pathlib import Path

import pytest

import i18n
from evals import run_eval
from rag import load_schemes
from rules import check, evaluate_all

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import translate_content  # noqa: E402

CODES = i18n.CODES
NON_EN = [c for c in CODES if c != "en"]
SCHEMES = load_schemes()
BY_ID = {s["id"]: s for s in SCHEMES}
PROFILES = run_eval.load()[0]
SCRIPT = {"hi": r"[ऀ-ॿ]", "mr": r"[ऀ-ॿ]", "bn": r"[ঀ-৿]",
          "pa": r"[਀-੿]", "gu": r"[઀-૿]", "ta": r"[஀-௿]",
          "te": r"[ఀ-౿]", "kn": r"[ಀ-೿]", "ml": r"[ഀ-ൿ]"}
PH = re.compile(r"\{(\w+)\}")


def in_script(code, text):
    """True if the text is in the language's script, or has no words of its own to translate
    (e.g. the template "{label}: {value}")."""
    words = re.sub(r"\{\w+\}", "", text or "")
    return bool(re.search(SCRIPT[code], words)) or not re.search(r"[A-Za-z]", words)


def leaves(d, prefix=""):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from leaves(v, f"{prefix}{k}.")
        else:
            yield f"{prefix}{k}", v


# ------------------------------------------------------------------ languages
def test_supported_languages_and_aliases():
    assert CODES == ["en", "hi", "bn", "ta", "te", "mr", "gu", "kn", "ml", "pa"]
    assert i18n.normalize("Hindi") == i18n.normalize("hi") == i18n.normalize(" HI ") == "hi"
    assert i18n.normalize("") == i18n.normalize(None) == i18n.normalize("Klingon") == "en"
    assert i18n.is_supported("Tamil") and not i18n.is_supported("Klingon")


# ------------------------------------------------------------------ static dictionaries
@pytest.mark.parametrize("code", NON_EN)
def test_locale_has_every_key_with_same_placeholders(code):
    en = dict(leaves(i18n._read(i18n.LOCALES / "en.json")))
    raw = dict(leaves(i18n._read(i18n.LOCALES / f"{code}.json")))
    en = {k: v for k, v in en.items() if not k.startswith("_")}          # _comment etc.
    missing = [k for k in en if not str(raw.get(k, "")).strip()]
    assert not missing, f"{code} missing {missing[:10]}"
    for k, v in en.items():
        assert sorted(PH.findall(raw[k])) == sorted(PH.findall(v)), f"{code}:{k}"


@pytest.mark.parametrize("code", NON_EN)
def test_locale_text_is_in_the_target_script(code):
    L = i18n.locale(code)
    for section in ("fields", "reasons", "num_names", "guide", "words"):
        for k, v in L[section].items():
            assert in_script(code, v), f"{code}.{section}.{k} = {v!r}"
    for f, q in L["questions"].items():
        assert in_script(code, q["text"]), f"{code} question {f}"
    for field, values in L["options"].items():
        for value, label in values.items():
            if not re.fullmatch(r"[A-Z]{2,4}", value):          # OBC / SC / ST may stay Latin
                assert in_script(code, label), f"{code} {field}={value}: {label}"


@pytest.mark.parametrize("code", NON_EN)
def test_question_help_keeps_official_links(code):
    from questions import QUESTIONS
    for f, spec in QUESTIONS.items():
        for url in re.findall(r"https?://\S+|\b[\w-]+\.(?:gov|nic)\.in\b", spec.get("help", "")):
            assert url in i18n.question_text(code, f).get("help", ""), f"{code} {f} lost {url}"


def test_missing_locale_keys_fall_back_to_english(tmp_path, monkeypatch):
    (tmp_path / "en.json").write_text((i18n.LOCALES / "en.json").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "hi.json").write_text(json.dumps({"fields": {"age": "आयु"}}), encoding="utf-8")
    monkeypatch.setattr(i18n, "LOCALES", tmp_path)
    i18n.locale.cache_clear()
    try:
        assert i18n.field_label("hi", "age") == "आयु"
        assert i18n.field_label("hi", "income") == i18n.field_label("en", "income")
        assert i18n.question_text("hi", "bpl_card")["text"] == i18n.question_text("en", "bpl_card")["text"]
    finally:
        i18n.locale.cache_clear()


def test_broken_locale_file_does_not_crash(tmp_path, monkeypatch):
    (tmp_path / "en.json").write_text((i18n.LOCALES / "en.json").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "ta.json").write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(i18n, "LOCALES", tmp_path)
    i18n.locale.cache_clear()
    try:
        assert i18n.option_label("ta", "area", "Rural") == i18n.option_label("en", "area", "Rural")
    finally:
        i18n.locale.cache_clear()


def test_web_option_labels_are_in_sync_with_backend():
    """scripts/sync_web_locales.py copies these; this fails if someone edits only one side."""
    import sync_web_locales
    for code in CODES:
        web = json.loads((ROOT / "web" / "src" / "locales" / f"{code}.json").read_text(encoding="utf-8"))
        assert web["options"] == sync_web_locales.web_options(code), f"run scripts/sync_web_locales.py ({code})"


# ------------------------------------------------------------------ eligibility reasons
def _profiles():
    for p in PROFILES:
        yield p["id"] + "/full", run_eval.profile_for(p, "all_answered", SCHEMES)[0]
        yield p["id"] + "/short", run_eval.profile_for(p, "as_entered", SCHEMES)[0]


@pytest.mark.parametrize("code", CODES)
def test_reasons_match_the_engine_for_every_eval_pair(code):
    """10,400 (profile, scheme) pairs per language: one localised sentence per engine check,
    never a fallback, and the numbers are the engine's numbers."""
    for pid, profile in _profiles():
        for s in SCHEMES:
            v = check(profile, s["rules"])
            texts, ok = i18n.localize_checks(code, profile, s["rules"], v["checks"])
            assert ok and len(texts) == len(v["checks"]), f"{code} {pid} {s['id']}"
            for c, t in zip(v["checks"], texts):
                assert i18n._nums(c["detail"]) <= i18n._nums(t), f"{code} {pid} {s['id']}: {c['detail']!r} vs {t!r}"
                if code != "en":
                    assert in_script(code, t), f"{code} {s['id']}: {t!r}"


def test_english_reasons_are_the_engine_text_unchanged():
    p = run_eval.profile_for(PROFILES[0], "as_entered", SCHEMES)[0]
    for s in SCHEMES:
        v = check(p, s["rules"])
        assert i18n.localize_checks("en", p, s["rules"], v["checks"]) == ([c["detail"] for c in v["checks"]], True)


def test_reason_mismatch_falls_back_to_english_not_a_crash():
    s = BY_ID["pm-kisan"]
    p = run_eval.profile_for(PROFILES[0], "all_answered", SCHEMES)[0]
    v = check(p, s["rules"])
    texts, ok = i18n.localize_checks("hi", p, {"min_age": 99}, v["checks"])    # rules don't match checks
    assert not ok and texts == [c["detail"] for c in v["checks"]]


@pytest.mark.parametrize("code", CODES)
def test_language_never_changes_verdicts(code):
    """Localising is display-only: evaluating, then localising, leaves the groups untouched."""
    for p in PROFILES[:20]:
        profile = run_eval.profile_for(p, "all_answered", SCHEMES)[0]
        before = {k: [s["id"] for s, _ in v] for k, v in evaluate_all(profile, SCHEMES).items()}
        for s in SCHEMES:
            i18n.localize_scheme(code, s)
        after = {k: [s["id"] for s, _ in v] for k, v in evaluate_all(profile, SCHEMES).items()}
        assert before == after


# ------------------------------------------------------------------ scheme content
def test_hindi_content_is_complete_and_marked_unofficial():
    data = json.loads((i18n.TRANSLATIONS / "hi.json").read_text(encoding="utf-8"))
    assert data["reviewed"] is False and data["unofficial"] is True
    report = i18n.audit_translations(SCHEMES, "hi")
    assert report == {"errors": [], "stale": 0, "missing": 0, "present": True}
    for s in SCHEMES:
        loc = i18n.localize_scheme("hi", s)
        assert loc["translated"], s["id"]
        assert in_script("hi", loc["name"]) and in_script("hi", loc["description"]), s["id"]
        assert all(in_script("hi", d) for d in loc["documents"]), s["id"]


def test_localize_scheme_never_touches_rules_urls_or_ids():
    for code in CODES:
        for s in SCHEMES:
            before = json.dumps(s, sort_keys=True)
            loc = i18n.localize_scheme(code, s)
            assert json.dumps(s, sort_keys=True) == before                   # input not mutated
            assert set(loc) == {*i18n.CONTENT_FIELDS, "documents", "translated", "missing"}


@pytest.mark.parametrize("code", [c for c in NON_EN if c != "hi"])
def test_languages_without_content_show_english_marked_as_missing(code):
    if (i18n.TRANSLATIONS / f"{code}.json").exists():
        pytest.skip(f"{code} content has been generated")
    loc = i18n.localize_scheme(code, BY_ID["pm-kisan"])
    assert loc["name"] == "PM-KISAN" and not loc["translated"] and "name" in loc["missing"]


def test_stale_translation_falls_back_to_english():
    s = dict(BY_ID["pm-kisan"], benefits="Rs 9,000 a year.")                # English changed
    loc = i18n.localize_scheme("hi", s)
    assert loc["benefits"] == "Rs 9,000 a year." and "benefits" in loc["missing"]
    assert loc["name"] != s["name"]                                             # other fields still Hindi
    assert not loc["translated"]


def test_missing_or_broken_translation_file_falls_back(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "TRANSLATIONS", tmp_path)
    i18n.content.cache_clear()
    try:
        assert i18n.localize_scheme("hi", BY_ID["pm-kisan"])["name"] == "PM-KISAN"
        (tmp_path / "hi.json").write_text("{broken", encoding="utf-8")
        i18n.content.cache_clear()
        assert i18n.localize_scheme("hi", BY_ID["pm-kisan"])["name"] == "PM-KISAN"
        assert i18n.document_label("hi", "Aadhaar card") == "Aadhaar card"
    finally:
        i18n.content.cache_clear()


def test_translation_checks_catch_changed_numbers_urls_and_abbreviations():
    tp = i18n.translation_problems
    assert tp("benefits", "Rs 6,000 a year", "₹6,000 सालाना") == []
    assert tp("benefits", "Rs 6,000 a year", "₹600 सालाना")
    assert tp("notes", "Check pmkisan.gov.in https://pmkisan.gov.in/", "जाँचें") != []
    assert tp("notes", "BPL families only", "केवल गरीब परिवार")
    assert tp("name", "Pradhan Mantri Kisan (PM-KMY)", "प्रधानमंत्री किसान") == []    # names exempt


# ------------------------------------------------------------------ translation script (mocked Gemini)
def _hindi_generator(calls, broken=()):
    hi = json.loads((i18n.TRANSLATIONS / "hi.json").read_text(encoding="utf-8"))

    def gen(prompt):
        calls.append(prompt)
        items = json.loads(prompt.split("Input:\n", 1)[1])
        out = {}
        for k, fields in items.items():
            out[k] = {}
            for f, en in fields.items():
                good = hi["documents"][en]["text"] if k.startswith("doc") else hi["schemes"][k][f]
                out[k][f] = "₹1 गलत" if (k, f) in broken and len(calls) == 1 else good
        return json.dumps(out, ensure_ascii=False)
    return gen


def test_script_translates_checks_and_retries_bad_fields(tmp_path):
    calls = []
    sample = SCHEMES[:6]
    out = translate_content.translate("hi", sample, generate=_hindi_generator(calls, {("pm-kisan", "benefits")}),
                                      out_dir=tmp_path, log=lambda *a: None)
    assert out["unofficial"] is True and out["reviewed"] is False
    hi = json.loads((i18n.TRANSLATIONS / "hi.json").read_text(encoding="utf-8"))
    assert out["schemes"]["pm-kisan"]["benefits"] == hi["schemes"]["pm-kisan"]["benefits"]   # retried
    assert any("Strict rules" in c for c in calls)
    assert all(f"{s['id']}" not in c or s["apply_url"] not in c for c in calls for s in sample)  # no URLs sent
    # a second run reuses everything: no API calls
    again = []
    translate_content.translate("hi", sample, generate=_hindi_generator(again), out_dir=tmp_path, log=lambda *a: None)
    assert again == []


def test_script_never_writes_unsafe_text(tmp_path, monkeypatch):
    monkeypatch.setattr(translate_content.time, "sleep", lambda s: None)

    def liar(prompt):                                   # always changes the numbers
        items = json.loads(prompt.split("Input:\n", 1)[1])
        return json.dumps({k: {f: "₹1" for f in v} for k, v in items.items()})
    out = translate_content.translate("ta", [BY_ID["pm-kisan"]], generate=liar, out_dir=tmp_path, log=lambda *a: None)
    assert "benefits" not in out["schemes"]["pm-kisan"]                       # left in English


def test_script_survives_gemini_failures(tmp_path, monkeypatch):
    monkeypatch.setattr(translate_content.time, "sleep", lambda s: None)

    def down(prompt):
        raise RuntimeError("quota exceeded")
    out = translate_content.translate("bn", SCHEMES[:3], generate=down, out_dir=tmp_path, log=lambda *a: None)
    assert all(set(e) == {"src"} for e in out["schemes"].values())
    assert (tmp_path / "bn.json").exists()


def test_script_rejects_english_and_bad_json(tmp_path, monkeypatch):
    monkeypatch.setattr(translate_content.time, "sleep", lambda s: None)
    with pytest.raises(ValueError):
        translate_content.translate("en", SCHEMES[:1], generate=lambda p: "{}", out_dir=tmp_path)
    out = translate_content.translate("te", SCHEMES[:1], generate=lambda p: "not json", out_dir=tmp_path,
                                      log=lambda *a: None)
    assert set(out["schemes"][SCHEMES[0]["id"]]) == {"src"}


# ------------------------------------------------------------------ resumable script
def _counting(calls, fail_after=None, broken_json=False):
    hi = json.loads((i18n.TRANSLATIONS / "hi.json").read_text(encoding="utf-8"))

    def gen(prompt):
        if fail_after is not None and len(calls) >= fail_after:
            raise KeyboardInterrupt                     # simulates Ctrl-C / a killed process
        items = json.loads(prompt.split("Input:\n", 1)[1])
        calls.append(sorted(items))
        return json.dumps({k: {f: (hi["documents"][en]["text"] if k.startswith("doc") else hi["schemes"][k][f])
                               for f, en in v.items()} for k, v in items.items()}, ensure_ascii=False)
    return gen


def test_script_resumes_after_interruption(tmp_path):
    sample = SCHEMES[:20]                                # 20 schemes -> 3 batches of up to 8
    first = []
    with pytest.raises(KeyboardInterrupt):
        translate_content.translate("hi", sample, generate=_counting(first, fail_after=1),
                                    out_dir=tmp_path, log=lambda *a: None)
    saved = json.loads((tmp_path / "hi.json").read_text(encoding="utf-8"))
    done = [sid for sid, e in saved["schemes"].items() if "name" in e]
    assert sorted(done) == first[0] and len(done) == translate_content.BATCH   # batch 1 kept on disk
    second = []
    translate_content.translate("hi", sample, generate=_counting(second), out_dir=tmp_path, log=lambda *a: None)
    asked = {k for batch in second for k in batch if not k.startswith("doc")}
    assert asked == {s["id"] for s in sample} - set(done)                    # only the rest
    third = []
    translate_content.translate("hi", sample, generate=_counting(third), out_dir=tmp_path, log=lambda *a: None)
    assert third == []                                                       # nothing left to do


def test_script_keeps_existing_translations_and_review_status(tmp_path):
    original = json.loads((i18n.TRANSLATIONS / "hi.json").read_text(encoding="utf-8"))
    reviewed = {**original, "reviewed": True}
    (tmp_path / "hi.json").write_text(json.dumps(reviewed, ensure_ascii=False), encoding="utf-8")
    calls = []
    out = translate_content.translate("hi", SCHEMES, generate=_counting(calls), out_dir=tmp_path, log=lambda *a: None)
    assert calls == []                                                       # all 104 reused
    assert out["schemes"] == original["schemes"] and out["documents"] == original["documents"]
    assert out["reviewed"] is True and out["generated_by"] == original["generated_by"]


def test_script_marks_unreviewed_only_when_something_changed(tmp_path):
    data = json.loads((i18n.TRANSLATIONS / "hi.json").read_text(encoding="utf-8"))
    data["reviewed"] = True
    del data["schemes"]["pm-kisan"]["benefits"]                              # one field missing
    (tmp_path / "hi.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    calls = []
    out = translate_content.translate("hi", SCHEMES, generate=_counting(calls), out_dir=tmp_path, log=lambda *a: None)
    assert calls == [["pm-kisan"]]                                           # only that field asked
    assert out["reviewed"] is False and "updated by Gemini" in out["generated_by"]


def test_script_subset_run_keeps_other_schemes(tmp_path):
    (tmp_path / "hi.json").write_text((i18n.TRANSLATIONS / "hi.json").read_text(encoding="utf-8"), encoding="utf-8")
    out = translate_content.translate("hi", SCHEMES[:3], generate=_counting([]), out_dir=tmp_path, log=lambda *a: None)
    assert len(out["schemes"]) == len(SCHEMES) and len(out["documents"]) == 59


def test_script_survives_a_corrupt_existing_file(tmp_path):
    (tmp_path / "ta.json").write_text("{half a file", encoding="utf-8")
    translate_content.translate("ta", SCHEMES[:2], generate=lambda p: "{}", out_dir=tmp_path, log=lambda *a: None)
    assert list(tmp_path.glob("ta.broken-*.json"))                           # kept for inspection
    assert json.loads((tmp_path / "ta.json").read_text(encoding="utf-8"))["language"] == "ta"


# ------------------------------------------------------------------ coverage per language
@pytest.mark.parametrize("code", NON_EN)
def test_every_question_and_option_is_translated(code):
    from questions import QUESTIONS
    for f, spec in QUESTIONS.items():
        q = i18n.question_text(code, f)
        assert q.get("text") and q["text"] != spec["text"] and in_script(code, q["text"]), f
        for k in ("help", "no_label"):
            if spec.get(k):
                assert q.get(k) and q[k] != spec[k], (f, k)
        for o in spec.get("options", []):
            assert i18n.option_label(code, f, o) != o or re.fullmatch(r"[A-Z]{2,4}", o), (f, o)


def test_hindi_document_labels_complete():
    docs = sorted({d for s in SCHEMES for d in s["documents"]})
    assert len(docs) == 59
    for d in docs:
        assert in_script("hi", i18n.document_label("hi", d)), d


def test_frontend_and_backend_support_the_same_languages():
    src = (ROOT / "web" / "src" / "i18n.tsx").read_text(encoding="utf-8")
    web = re.findall(r'\{ code: "(\w+)", name: "([^"]+)", native: "([^"]+)" \}', src)
    assert web == [(l["code"], l["name"], l["native"]) for l in i18n.LANGS]
    for code in CODES:
        assert (i18n.LOCALES / f"{code}.json").exists()
        assert (ROOT / "web" / "src" / "locales" / f"{code}.json").exists()
    en = json.loads((ROOT / "web" / "src" / "locales" / "en.json").read_text(encoding="utf-8"))["ui"]
    for code in NON_EN:
        ui = json.loads((ROOT / "web" / "src" / "locales" / f"{code}.json").read_text(encoding="utf-8"))["ui"]
        assert sorted(ui) == sorted(en), code                                 # no missing UI keys at all


def test_content_status_values():
    assert i18n.content_status("hi", SCHEMES) == {"status": "full", "schemes_translated": 104, "schemes_total": 104}
    changed = [dict(SCHEMES[0], description="changed"), *SCHEMES[1:]]
    assert i18n.content_status("hi", changed)["status"] == "partial"
    if not (i18n.TRANSLATIONS / "ta.json").exists():
        assert i18n.content_status("ta", SCHEMES)["status"] == "none"


@pytest.mark.parametrize("code", NON_EN)
def test_question_units_are_translated(code):
    from questions import QUESTIONS
    import api.main as api
    for f, spec in QUESTIONS.items():
        unit = spec.get("unit")
        if unit and unit != "%":
            q = api.question_out({"field": f, "question": spec, "decides": []}, code, 1)
            assert q["unit"] != unit and in_script(code, q["unit"]), (f, q["unit"])


def test_no_op_run_does_not_rewrite_files(tmp_path):
    src = (i18n.TRANSLATIONS / "hi.json").read_bytes()
    (tmp_path / "hi.json").write_bytes(src)
    translate_content.translate("hi", SCHEMES, generate=_counting([]), out_dir=tmp_path, log=lambda *a: None)
    assert (tmp_path / "hi.json").read_bytes() == src                        # byte-identical


def test_script_requires_a_key_and_never_prints_it(monkeypatch, capsys):
    import config
    monkeypatch.setattr(config, "API_KEY", None)
    with pytest.raises(SystemExit) as e:
        translate_content.main(["ta"])
    assert e.value.code == 2
    monkeypatch.setattr(config, "API_KEY", "SECRET-KEY-123")
    monkeypatch.setattr(translate_content.time, "sleep", lambda s: None)

    def leaky(prompt):
        raise RuntimeError("bad request for key SECRET-KEY-123")
    logs = []
    translate_content._ask({"x": {"name": "PM-KISAN"}}, "ta", leaky, logs.append)
    assert logs and all("SECRET-KEY-123" not in line for line in logs)


# ------------------------------------------------------------------ script checks (real Gemini output)
def test_script_checks_catch_mixed_scripts_and_untranslated_text():
    tp = i18n.translation_problems
    assert tp("department", "Ministry of Agriculture", "কৃষি एवं किसान कल्याण मंत्रालय", "gu")    # Bengali+Hindi in Gujarati
    assert tp("name", "Pradhan Mantri Shram Yogi", "ప్రధాన మంత్రి శ్రమ యోగী মানধন్", "te")         # Bengali letters in Telugu
    assert tp("department", "Ministry of Agriculture", "Ministry of Agriculture", "ta")          # left in English
    assert tp("name", "PM-KISAN", "PM-KISAN", "ta") == []                                        # abbreviation may stay
    assert tp("benefits", "Rs 6,000 a year.", "বছরে ₹6,000।", "bn") == []                         # shared danda is fine
    assert tp("benefits", "Rs 6,000 a year.", "ਸਾਲ ਦੇ ₹6,000।", "pa") == []
    assert tp("notes", "Only for BPL families", "केवल BPL परिवारों के लिए", "mr") == []           # Marathi uses Devanagari


def test_bad_stored_translations_are_never_shown(tmp_path, monkeypatch):
    s = BY_ID["pm-kisan"]
    data = {"schemes": {"pm-kisan": {"department": "কৃষি एवं किसान कल्याण मंत्रालय",
                                     "src": {"department": i18n.fingerprint(s["department"])}}}, "documents": {}}
    (tmp_path / "gu.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(i18n, "TRANSLATIONS", tmp_path)
    i18n.content.cache_clear()
    try:
        loc = i18n.localize_scheme("gu", s)
        assert loc["department"] == s["department"] and "department" in loc["missing"]
    finally:
        i18n.content.cache_clear()


def test_script_retranslates_entries_that_fail_the_new_checks(tmp_path):
    s = BY_ID["pm-kisan"]
    bad = {"language": "gu", "schemes": {"pm-kisan": {"department": "Ministry of Agriculture & Farmers Welfare",
                                                      "src": {"department": i18n.fingerprint(s["department"])}}},
           "documents": {}}
    (tmp_path / "gu.json").write_text(json.dumps(bad), encoding="utf-8")
    asked = []

    def gen(prompt):
        items = json.loads(prompt.split("Input:\n", 1)[1])
        asked.append(items)
        assert "Write ONLY in the Gujarati script" in prompt
        return json.dumps({k: {f: "કૃષિ મંત્રાલય " + ("₹6,000" if "6,000" in en else "") for f, en in v.items()}
                           for k, v in items.items()}, ensure_ascii=False)
    out = translate_content.translate("gu", [s], generate=gen, out_dir=tmp_path, log=lambda *a: None)
    assert "department" in asked[0]["pm-kisan"]                                # bad entry re-asked
    assert out["schemes"]["pm-kisan"]["department"].startswith("કૃષિ")
