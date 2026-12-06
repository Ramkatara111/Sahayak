"""Sahayak REST API.

Run locally (from the project root):
    uvicorn api.main:app --reload

The API is stateless: the client sends the 9 short-form fields plus the list of follow-up
answers so far, and the server replays them, runs the rule engine and returns the results
and the next question. Eligibility never depends on an LLM.
"""
import json
import os
import sys
import time
from collections import defaultdict, deque
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, File, HTTPException, Request, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

import config  # noqa: E402
import i18n  # noqa: E402
from followup import apply_answer, next_question  # noqa: E402
from questions import QUESTIONS  # noqa: E402
from rag import load_schemes, retrieve  # noqa: E402
from rules import PROFILE_FIELDS, evaluate_all  # noqa: E402
from vocab import (AREAS, CATEGORIES, CORE_FIELDS, GENDERS,  # noqa: E402
                   MARITAL_STATUSES, OCCUPATIONS, STATES, STUDY_LEVELS)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}
MAX_HISTORY = 40

app = FastAPI(title="Sahayak API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv(
        "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# ---------------------------------------------------------------- rate limiting
# Only endpoints that spend Gemini quota are limited. In-memory sliding window per client IP:
# fine for one instance (Render free tier); use Redis if you scale to several instances.
LIMITS = {"explain": (5, 60), "certificate": (5, 60)}
_hits: dict = defaultdict(deque)


PROXY_HOPS = int(os.getenv("TRUSTED_PROXY_HOPS", "1"))   # Render / Railway / Vercel: 1


def client_ip(request: Request) -> str:
    """The client's IP as seen by our own proxy. Earlier X-Forwarded-For entries are set by the
    client and can be faked, so we take the one our proxy appended (counted from the end)."""
    fwd = [x.strip() for x in request.headers.get("x-forwarded-for", "").split(",") if x.strip()]
    if PROXY_HOPS and len(fwd) >= PROXY_HOPS:
        return fwd[-PROXY_HOPS]
    return request.client.host if request.client else "?"


def allowed(request: Request, bucket: str) -> bool:
    limit, window = LIMITS[bucket]
    now = time.monotonic()
    q = _hits[(client_ip(request), bucket)]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


class ApiError(HTTPException):
    """Errors carry a stable machine code (the frontend shows it in the user's language) and an
    English message (for logs and API users)."""
    def __init__(self, status: int, code: str, message: str, headers=None):
        super().__init__(status, {"code": code, "message": message}, headers=headers)


def rate_limit(request: Request, bucket: str):
    if not allowed(request, bucket):
        raise ApiError(429, "rate_limited", "Too many requests. Try again in a minute.",
                       headers={"Retry-After": str(LIMITS[bucket][1])})


def require_gemini():
    if not config.API_KEY:
        raise ApiError(503, "no_gemini", "This feature needs a Gemini API key on the server.")


# ---------------------------------------------------------------- data + caches
@lru_cache(maxsize=1)
def schemes_by_id():
    return {s["id"]: s for s in load_schemes()}


@lru_cache(maxsize=512)
def ranked_ids(base_json: str):
    ranked, used = retrieve(json.loads(base_json))
    return tuple(s["id"] for s in ranked), used


VOCAB = {"gender": GENDERS, "state": STATES, "area": AREAS, "category": CATEGORIES,
         "occupation": OCCUPATIONS, "marital_status": MARITAL_STATUSES, "study_level": STUDY_LEVELS}


def lang_code(language) -> str:
    """Accepts a code ('hi') or an English name ('Hindi'). Unknown -> 422, so typos are visible."""
    if not i18n.is_supported(language):
        raise ApiError(422, "bad_language",
                       f"Unsupported language {language!r}. Use one of: {', '.join(i18n.CODES)}")
    return i18n.normalize(language)


# ---------------------------------------------------------------- request models
class Answer(BaseModel):
    field: str
    value: Any = None          # None = "don't know"


class EvaluateRequest(BaseModel):
    profile: dict
    history: list[Answer] = Field(default_factory=list, max_length=MAX_HISTORY)
    language: str = Field("en", max_length=20)     # code ("hi") or English name ("Hindi")


def clean_profile(raw: dict) -> dict:
    """Validate the short form. Only CORE_FIELDS are accepted from the form."""
    p = {f: None for f in PROFILE_FIELDS}
    for f in CORE_FIELDS:
        v = raw.get(f)
        if v is None or v == "":
            if f == "marital_status":
                continue                      # optional on the form
            raise ApiError(422, "missing_field", f"'{f}' is required")
        if f in VOCAB and v not in VOCAB[f]:
            raise ApiError(422, "bad_value", f"'{v}' is not a valid {f}")
        if f == "age" and not (isinstance(v, int) and 0 <= v <= 120):
            raise ApiError(422, "bad_age", "age must be a whole number from 0 to 120")
        if f == "income" and not (isinstance(v, int) and 0 <= v <= 100_000_000):
            raise ApiError(422, "bad_income", "income must be a whole number of rupees")
        p[f] = v
    return p


def clean_answer(a: Answer):
    spec = QUESTIONS.get(a.field)
    if spec is None:
        raise ApiError(422, "bad_question", f"'{a.field}' is not a follow-up question")
    v = a.value
    if v is None:
        return None
    if spec["kind"] == "yes_no" and not isinstance(v, bool):
        raise ApiError(422, "bad_answer", f"'{a.field}' needs true or false")
    if spec["kind"] == "choice" and v not in spec["options"]:
        raise ApiError(422, "bad_answer", f"'{v}' is not an option for '{a.field}'")
    if spec["kind"] == "number":
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not spec["min"] <= v <= spec["max"]:
            raise ApiError(422, "bad_answer",
                           f"'{a.field}' must be a number from {spec['min']} to {spec['max']}")
    return v


def build_state(req: EvaluateRequest):
    base = clean_profile(req.profile)
    profile, skipped = dict(base), set()
    for a in req.history:
        v = clean_answer(a)
        if v is None:
            skipped.add(a.field)
        else:
            profile = apply_answer(profile, a.field, v)
    order, used = ranked_ids(json.dumps(base, sort_keys=True))
    by_id = schemes_by_id()
    schemes = [by_id[i] for i in order]
    return base, profile, skipped, schemes, used


# ---------------------------------------------------------------- localised output
# Everything below only changes how results are displayed. Verdicts, rules, limits, IDs and
# URLs come straight from the engine and the data file in every language.

def localized_name(code, s) -> str:
    return i18n.localize_scheme(code, s)["name"]


def scheme_out(s, v, code, profile):
    loc = i18n.localize_scheme(code, s)
    texts, reasons_ok = i18n.localize_checks(code, profile, s["rules"], v["checks"])
    out = {
        "id": s["id"], "name": loc["name"], "name_official": s["name"],
        "level": s["level"], "level_label": i18n.level_label(code, s["level"]),
        "department": loc["department"], "description": loc["description"],
        "benefits": loc["benefits"], "documents": loc["documents"],
        "apply_url": s["apply_url"], "source_url": s["source_url"], "notes": loc["notes"],
        "source_checked": s["verification"]["status"] != "unverified",
        "checks": [{"status": c["status"], "detail": t} for c, t in zip(v["checks"], texts)],
        "translated": loc["translated"] and reasons_ok,
    }
    if code != "en":                       # for the "Show English original" toggle
        out["original"] = {
            "name": s["name"], "department": s["department"], "description": s["description"],
            "benefits": s["benefits"], "documents": s["documents"], "notes": s.get("notes", ""),
            "checks": [c["detail"] for c in v["checks"]],
        }
    return out


def question_out(q, code, number: int):
    spec, field = q["question"], q["field"]
    qt = i18n.question_text(code, field)
    options = spec.get("options", [])
    out = {
        "field": field, "kind": spec["kind"], "number": number,
        "text": qt.get("text") or spec["text"],
        "help": qt.get("help") or spec.get("help") or None,
        "link": spec.get("link"),
        "no_label": qt.get("no_label") or spec.get("no_label") or None,
        "no_value": spec.get("no_value"),
        "options": [{"value": o, "label": i18n.option_label(code, field, o)} for o in options],
        "decides": [localized_name(code, s) for s in q["decides"]],
    }
    if spec["kind"] == "number":
        unit = spec.get("unit")
        out.update(min=spec["min"], max=spec["max"], step=spec["step"],
                   unit=i18n.locale(code)["words"].get(unit, unit) if unit else None)   # "%" stays
    return out


def languages_out():
    """Every language with how much scheme content is translated, so the interface can say
    plainly when scheme details are still in English."""
    schemes = list(schemes_by_id().values())
    return [{**l, "content": i18n.content_status(l["code"], schemes)} for l in i18n.LANGS]


# ---------------------------------------------------------------- endpoints
@app.get("/api/health")
def health():
    return {"status": "ok", "schemes": len(schemes_by_id()), "gemini": bool(config.API_KEY)}


@app.get("/api/meta")
def meta(language: str = "en"):
    code = lang_code(language)
    schemes = list(schemes_by_id().values())
    states = sorted({s["level"] for s in schemes if s["level"] != "Central"})
    return {
        "language": code,
        "options": VOCAB,                                     # engine values (send these back)
        "option_labels": {f: {v: i18n.option_label(code, f, v) for v in vals}
                          for f, vals in VOCAB.items()},      # what to show
        "languages": languages_out(), "core_fields": CORE_FIELDS,
        "scheme_count": len(schemes),
        "central_count": sum(s["level"] == "Central" for s in schemes),
        "states_with_schemes": states,
        "states_with_schemes_labels": [i18n.option_label(code, "state", st) for st in states],
        "gemini": bool(config.API_KEY),
    }


@app.post("/api/evaluate")
def evaluate(req: EvaluateRequest, request: Request):
    code = lang_code(req.language)
    base, profile, skipped, schemes, used_ranking = build_state(req)
    groups = evaluate_all(profile, schemes)
    q = next_question(profile, schemes, skipped)

    docs: dict = {}
    for s, _ in groups["eligible"]:
        for d in s["documents"]:
            docs.setdefault(d, []).append(localized_name(code, s))
    answered = sum(1 for a in req.history if a.value is not None)

    eligible = [scheme_out(s, v, code, profile) for s, v in groups["eligible"]]
    maybe = [{**scheme_out(s, v, code, profile),
              "missing": [i18n.field_label(code, f) for f in v["missing_fields"]]}
             for s, v in groups["maybe"]]
    not_eligible = []
    for s, v in groups["not_eligible"]:
        texts, ok = i18n.localize_checks(code, profile, s["rules"], v["checks"])
        loc = i18n.localize_scheme(code, s)
        not_eligible.append({
            "id": s["id"], "name": loc["name"], "name_official": s["name"], "level": s["level"],
            "level_label": i18n.level_label(code, s["level"]),
            "reasons": [t for c, t in zip(v["checks"], texts) if c["status"] == "fail"],
            "translated": ok and "name" not in loc["missing"],
        })
    shown = eligible + maybe + not_eligible
    untranslated = sum(not x["translated"] for x in shown)
    return {
        "language": {"code": code, "requested": req.language,
                     "untranslated": untranslated,
                     "unofficial": code != "en",
                     "content": i18n.content_status(code, list(schemes_by_id().values()))},
        "counts": {k: len(v) for k, v in groups.items()},
        "eligible": eligible,
        "maybe": maybe,
        "not_eligible": not_eligible,
        "question": question_out(q, code, len(req.history) + 1) if q else None,
        "answered": answered,
        "documents": [{"name": i18n.document_label(code, d), "name_official": d, "for": names}
                      for d, names in sorted(docs.items(), key=lambda x: (-len(x[1]), x[0]))],
        "semantic_ranking": used_ranking,
    }


@app.post("/api/explain")
def explain_endpoint(req: EvaluateRequest, request: Request):
    code = lang_code(req.language)
    require_gemini()
    rate_limit(request, "explain")
    import explain
    _, profile, _, schemes, _ = build_state(req)       # recompute: never trust client results
    eligible = evaluate_all(profile, schemes)["eligible"]
    if not eligible:
        raise ApiError(400, "nothing_to_explain", "There are no confirmed schemes to explain yet.")
    try:
        if code == "en":
            md = explain.explain_payload(explain.build_payload(eligible), "English")
        else:
            items = []
            for s, v in eligible:
                loc = i18n.localize_scheme(code, s)
                texts, _ = i18n.localize_checks(code, profile, s["rules"], v["checks"])
                items.append({
                    "name": loc["name"], "official_name": s["name"],
                    "benefits": loc["benefits"], "documents": loc["documents"],
                    "apply_url": s["apply_url"],
                    "why_eligible": [t for c, t in zip(v["checks"], texts) if c["status"] == "pass"],
                    "important_conditions": loc["notes"],
                })
            lang = i18n.BY_CODE[code]
            md = explain.explain_localized(explain.build_payload_localized(items), lang["name"],
                                           lang["native"], i18n.locale(code)["guide"])
    except Exception:
        raise ApiError(502, "explain_failed",
                       "Could not write the action plan right now. Try again in a minute.")
    if not isinstance(md, str) or not md.strip():
        raise ApiError(502, "explain_failed",
                       "Could not write the action plan right now. Try again in a minute.")
    return {"markdown": md, "language": code}


@app.post("/api/extract-certificate")
async def extract_certificate(request: Request, file: UploadFile = File(...)):
    require_gemini()
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise ApiError(415, "bad_image_type", "Upload a PNG, JPG or WEBP image of the certificate.")
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise ApiError(413, "image_too_large", "The image is larger than 5 MB.")
    rate_limit(request, "certificate")
    from vision import extract_fields
    try:
        raw = extract_fields(data, file.content_type)   # image is processed in memory, never saved
    except Exception:
        raise ApiError(502, "certificate_failed", "Could not read the certificate. Try a clearer photo.")
    out = {}
    if isinstance(raw.get("age"), int) and 0 <= raw["age"] <= 120:
        out["age"] = raw["age"]
    if isinstance(raw.get("annual_income"), int) and raw["annual_income"] >= 0:
        out["income"] = raw["annual_income"]
    for f in ("category", "state", "gender"):
        if raw.get(f) in VOCAB[f]:
            out[f] = raw[f]
    return {"fields": out}


# ---------------------------------------------------------------- serve the built frontend
DIST = ROOT / "web" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = DIST / path
        if path and f.is_file() and DIST in f.resolve().parents:
            return FileResponse(f)
        return FileResponse(DIST / "index.html")
