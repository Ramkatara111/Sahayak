"""Localisation for everything the API shows to users.

Design rules
- Eligibility never depends on language: the rule engine runs on English values; this module only
  changes how results are *displayed*.
- Static text (options, field labels, questions, reason templates) comes from locales/<code>.json —
  no Gemini at request time.
- Scheme content comes from data/translations/<code>.json. Every entry stores a fingerprint of the
  English text it was translated from; if the English changes, the stale entry is ignored and the
  English text is shown (marked as not translated) until it is re-translated.
- Anything missing or broken falls back to English. Nothing here may raise during a request.
"""
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

import rules as engine   # read-only use: LIST_RULES, _evaluate, _overall, _inr

ROOT = Path(__file__).resolve().parent.parent
LOCALES = ROOT / "locales"
TRANSLATIONS = ROOT / "data" / "translations"

LANGS = [
    {"code": "en", "name": "English", "native": "English"},
    {"code": "hi", "name": "Hindi", "native": "हिन्दी"},
    {"code": "bn", "name": "Bengali", "native": "বাংলা"},
    {"code": "ta", "name": "Tamil", "native": "தமிழ்"},
    {"code": "te", "name": "Telugu", "native": "తెలుగు"},
    {"code": "mr", "name": "Marathi", "native": "मराठी"},
    {"code": "gu", "name": "Gujarati", "native": "ગુજરાતી"},
    {"code": "kn", "name": "Kannada", "native": "ಕನ್ನಡ"},
    {"code": "ml", "name": "Malayalam", "native": "മലയാളം"},
    {"code": "pa", "name": "Punjabi", "native": "ਪੰਜਾਬੀ"},
]
CODES = [l["code"] for l in LANGS]
BY_CODE = {l["code"]: l for l in LANGS}
_ALIASES = {**{l["code"]: l["code"] for l in LANGS}, **{l["name"].lower(): l["code"] for l in LANGS}}


def normalize(lang) -> str:
    """'hi', 'Hindi', 'HINDI' -> 'hi'. Unknown or empty -> 'en'."""
    return _ALIASES.get(str(lang or "").strip().lower(), "en")


def is_supported(lang) -> bool:
    return str(lang or "").strip().lower() in _ALIASES


def english_name(code: str) -> str:
    return BY_CODE[normalize(code)]["name"]


# ------------------------------------------------------------------ static locale files
def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _merge(base: dict, over: dict) -> dict:
    out = {}
    for k, v in base.items():
        o = over.get(k) if isinstance(over, dict) else None
        if isinstance(v, dict):
            out[k] = _merge(v, o if isinstance(o, dict) else {})
        else:
            out[k] = o if isinstance(o, str) and o.strip() else v
    return out


@lru_cache(maxsize=None)
def locale(code: str) -> dict:
    """Locale for `code`, with any missing key filled from English."""
    en = _read(LOCALES / "en.json")
    code = normalize(code)
    return en if code == "en" else _merge(en, _read(LOCALES / f"{code}.json"))


def field_label(code, field):
    return locale(code)["fields"].get(field, field)


def option_label(code, field, value):
    return locale(code)["options"].get(field, {}).get(value, value)


def option_labels(code) -> dict:
    return locale(code)["options"]


def question_text(code, field) -> dict:
    return locale(code)["questions"].get(field, {})


def level_label(code, level):
    if level == "Central":
        return locale(code)["levels"]["Central"]
    return option_label(code, "state", level)


# ------------------------------------------------------------------ formatting
def money(v) -> str:
    return "₹" + engine._inr(v)[3:]          # reuse the engine's Indian digit grouping


def _fmt(code, field, v):
    if field == "income":
        return money(v)
    if field == "disability_percent":
        return f"{v}%"
    if field == "land_acres":
        return f"{v:g} {locale(code)['words']['acres']}"
    return f"{v:g}" if isinstance(v, float) else str(v)


def _or(code, values):
    values = list(values)
    if len(values) == 1:
        return values[0]
    return ", ".join(values[:-1]) + f" {locale(code)['words']['or']} " + values[-1]


# ------------------------------------------------------------------ eligibility reasons
NUM_RULES = [("min_age", "age", "min"), ("max_age", "age", "max"), ("max_income", "income", "max"),
             ("min_disability_percent", "disability_percent", "min"),
             ("max_land_acres", "land_acres", "max"), ("min_years_in_state", "years_in_state", "min"),
             ("max_children_in_family", "children_in_family", "max")]
_STATUS = {"pass": "pass", "fail": "fail", "unknown": "unknown"}


class _Mismatch(Exception):
    pass


def _walk(code, profile, rules, checks):
    """Rebuild the engine's checks in the engine's own order, using templates of `code`.
    Raises _Mismatch if the structure ever differs from what the engine produced."""
    L, R, out, i = locale(code), locale(code)["reasons"], [], 0

    def take(field):
        nonlocal i
        if i >= len(checks) or checks[i]["field"] != field:
            raise _Mismatch(field)
        c = checks[i]
        i += 1
        return c["status"]

    for key, field, kind in NUM_RULES:
        limit = rules.get(key)
        if limit is None:
            continue
        st = take(field)
        out.append(R[f"{kind}_{st}"].format(
            name=L["num_names"][key], limit=_fmt(code, field, limit),
            value=_fmt(code, field, profile.get(field)) if st != "unknown" else ""))

    for key, field, _ in engine.LIST_RULES:
        allowed = rules.get(key)
        if not allowed:
            continue
        st = take(field)
        out.append(R[f"list_{st}"].format(
            label=field_label(code, field),
            value=option_label(code, field, profile.get(field)),
            allowed=_or(code, [option_label(code, field, a) for a in allowed])))

    excluded = rules.get("exclude_occupations")
    if excluded:
        st = take("occupation")
        out.append(R[f"exclude_{st}"].format(
            excluded=_or(code, [option_label(code, "occupation", e) for e in excluded]),
            value=option_label(code, "occupation", profile.get("occupation"))))

    yes, no = L["words"]["yes"], L["words"]["no"]
    for field, required in (rules.get("requires") or {}).items():
        st = take(field)
        out.append(R[f"req_{st}"].format(
            label=field_label(code, field), answer=yes if profile.get(field) else no,
            required=yes if required else no))

    any_of = rules.get("any_of")
    if any_of:
        st = take("any_of")
        subs = [engine._evaluate(profile, sub) for sub in any_of]
        states = [engine._overall(c) for c in subs]
        texts = [_walk(code, profile, sub, c) for sub, c in zip(any_of, subs)]
        if st == "pass":
            out.append("; ".join(texts[states.index("eligible")]))
        elif st == "unknown":
            out.append(R["any_unknown"].format(options=f" {L['words']['or']} ".join(
                "(" + "; ".join(t) + ")" for t, s in zip(texts, states) if s == "maybe")))
        else:
            parts = []
            for t, c in zip(texts, subs):
                fails = [tx for tx, ck in zip(t, c) if ck["status"] == "fail"]
                parts.append("(" + "; ".join(fails) + ")")
            out.append(R["any_fail"].format(options=f" {L['words']['or']} ".join(parts)))

    if i != len(checks):
        raise _Mismatch("extra checks")
    return out


def localize_checks(code, profile, rules, checks):
    """Display text for each engine check. English returns the engine's own text unchanged.
    Returns (texts, translated: bool)."""
    code = normalize(code)
    if code == "en":
        return [c["detail"] for c in checks], True
    try:
        texts = _walk(code, profile, rules or {}, checks)
        return [t.replace("  ", " ").strip() for t in texts], True
    except Exception:
        return [c["detail"] for c in checks], False


# ------------------------------------------------------------------ scheme content
CONTENT_FIELDS = ("name", "description", "benefits", "notes", "department")


def fingerprint(text: str) -> str:
    return hashlib.sha1((text or "").encode("utf-8")).hexdigest()[:10]


@lru_cache(maxsize=None)
def content(code: str) -> dict:
    code = normalize(code)
    if code == "en":
        return {}
    return _read(TRANSLATIONS / f"{code}.json")


def _lookup(entry, field, english):
    """Translated text if present AND made from the current English text; else None."""
    if not entry or not english:
        return None
    text = entry.get(field)
    if not isinstance(text, str) or not text.strip():
        return None
    if entry.get("src", {}).get(field) != fingerprint(english):
        return None                      # English changed since translation -> stale
    return text


def localize_scheme(code, s) -> dict:
    """Display fields of a scheme in `code`. URLs, IDs and rules are never touched."""
    code = normalize(code)
    out = {f: s.get(f, "") for f in CONTENT_FIELDS}
    out["documents"] = list(s.get("documents", []))
    out["translated"] = True
    out["missing"] = []
    if code == "en":
        return out
    data = content(code)
    entry = data.get("schemes", {}).get(s["id"], {})
    for f in CONTENT_FIELDS:
        t = _usable(code, f, s.get(f, ""), _lookup(entry, f, s.get(f, "")))
        if t is not None:
            out[f] = t
        elif s.get(f):
            out["missing"].append(f)
    docs = data.get("documents", {})
    loc_docs = []
    for d in s.get("documents", []):
        t = _usable(code, "document", d, _lookup(docs.get(d), "text", d))
        loc_docs.append(t if t is not None else d)
        if t is None:
            out["missing"].append(f"document:{d}")
    out["documents"] = loc_docs
    out["translated"] = not out["missing"]
    return out


@lru_cache(maxsize=20000)
def _usable(code, field, english, translated):
    """A stored translation is shown only if it passes every check; otherwise English is shown and
    the field counts as not translated. Protects users even if a bad file gets deployed."""
    if translated is None or translation_problems(field, english, translated, code):
        return None
    return translated


def document_label(code, english):
    code = normalize(code)
    if code == "en":
        return english
    t = _usable(code, "document", english, _lookup(content(code).get("documents", {}).get(english), "text", english))
    return t if t is not None else english


# ------------------------------------------------------------------ safety checks for translations
_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
_URL = re.compile(r"https?://\S+")
_ABBR = re.compile(r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*\b")
_SPELLED_OUT_OK = {"UP"}          # state short forms may be written out in full


def _nums(text):
    return {n.replace(",", "").rstrip(".") for n in _NUM.findall(text or "")}


_SCRIPT = {"hi": "\u0900-\u097F", "mr": "\u0900-\u097F", "bn": "\u0980-\u09FF", "pa": "\u0A00-\u0A7F",
           "gu": "\u0A80-\u0AFF", "ta": "\u0B80-\u0BFF", "te": "\u0C00-\u0C7F", "kn": "\u0C80-\u0CFF",
           "ml": "\u0D00-\u0D7F"}
_DANDA = "\u0964\u0965"          # "।" "॥": shared full stops, used in Bengali and Punjabi too


def _script_problems(code, english, translated) -> list:
    """The text must be in the language's own script (no letters from another Indian script), and
    real English words must not be left untranslated. Pure abbreviations (PM-KISAN, AICTE) may stay."""
    own = _SCRIPT.get(code)
    if not own or not translated:
        return []
    others = "".join(sorted({r for c, r in _SCRIPT.items() if r != own}))
    stray = {ch for ch in re.findall(f"[{others}]", translated) if ch not in _DANDA}
    out = []
    if stray:
        out.append(f"letters from another script: {''.join(sorted(stray))[:12]}")
    if re.search(r"[a-z]{3,}", english or "") and not re.search(f"[{own}]", translated):
        out.append("not translated (no text in the language's own script)")
    return out


def translation_problems(field, english, translated, code=None) -> list:
    """Numbers, URLs and abbreviations in the English text must survive translation unchanged;
    with `code`, the text must also really be in that language's script."""
    problems = _script_problems(code, english, translated) if code else []
    missing = _nums(english) - _nums(translated)
    if missing:
        problems.append(f"numbers changed or missing: {sorted(missing)}")
    for u in _URL.findall(english or ""):
        if u not in (translated or ""):
            problems.append(f"URL missing: {u}")
    if field not in ("name", "department"):           # official titles are translated whole
        abbrs = {a for a in _ABBR.findall(english or "") if len(a) >= 2} - _SPELLED_OUT_OK
        lost = [a for a in abbrs if a not in (translated or "")]
        if lost:
            problems.append(f"abbreviations missing: {sorted(lost)}")
    return problems


def audit_translations(schemes, code) -> dict:
    """Report on data/translations/<code>.json: unsafe entries (errors), stale and missing ones."""
    code = normalize(code)
    data = _read(TRANSLATIONS / f"{code}.json") if (TRANSLATIONS / f"{code}.json").exists() else {}
    errors, stale, missing = [], 0, 0
    ent_all = data.get("schemes", {})
    for s in schemes:
        entry = ent_all.get(s["id"], {})
        for f in CONTENT_FIELDS:
            en = s.get(f) or ""
            if not en:
                continue
            if _lookup(entry, f, en) is None:
                if entry.get(f):
                    stale += 1
                else:
                    missing += 1
                continue
            for p in translation_problems(f, en, entry[f], code):
                errors.append(f"{code}/{s['id']}.{f}: {p}")
    docs = data.get("documents", {})
    for d in sorted({d for s in schemes for d in s.get("documents", [])}):
        t = _lookup(docs.get(d), "text", d)
        if t is None:
            missing += 1
        else:
            for p in translation_problems("document", d, t, code):
                errors.append(f"{code}/document '{d}': {p}")
    return {"errors": errors, "stale": stale, "missing": missing, "present": bool(data)}


@lru_cache(maxsize=None)
def _content_status(code: str, schemes_key: str) -> dict:
    import json as _json
    schemes = _json.loads(schemes_key)
    code = normalize(code)
    if code == "en":
        return {"status": "full", "schemes_translated": len(schemes), "schemes_total": len(schemes)}
    done = sum(1 for s in schemes if localize_scheme(code, s)["translated"])
    status = "full" if done == len(schemes) else ("none" if done == 0 else "partial")
    return {"status": status, "schemes_translated": done, "schemes_total": len(schemes)}


def content_status(code, schemes) -> dict:
    """How much scheme content (names, descriptions, documents...) is available in `code`:
    "full", "partial" or "none". Interface text is always complete (tests enforce it)."""
    import json as _json
    return _content_status(normalize(code), _json.dumps(schemes, sort_keys=True))
