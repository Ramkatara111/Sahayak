import json

from google.genai import types

from config import CHAT_MODEL
from llm import client

MAX_SCHEMES = 12   # keep the prompt (and the user's reading time) manageable


def build_payload(eligible) -> str:
    """eligible = list of (scheme, verdict). Returns a JSON string (hashable, for caching)."""
    return json.dumps([{
        "name": s["name"],
        "benefits": s["benefits"],
        "documents": s["documents"],
        "apply_url": s["apply_url"],
        "why_eligible": [c["detail"] for c in v["checks"] if c["status"] == "pass"],
        "important_conditions": s.get("notes", ""),
    } for s, v in eligible[:MAX_SCHEMES]], ensure_ascii=False)


def explain_payload(payload: str, language="English") -> str:
    """Gemini explains; it never decides."""
    prompt = f"""You help Indian citizens understand welfare schemes.
Write in {language}, in very simple words (Class 8 reading level).
Keep scheme names in English.

For EACH scheme below output markdown:
### <scheme name>
**Why you qualify:** one or two sentences using the facts in why_eligible.
**What you get:** one sentence.
**Check before applying:** one sentence from important_conditions (skip this line if empty).
**Documents needed:** bullet list.
**How to apply:** 3-5 short numbered steps and the official link.

STRICT RULES:
- Eligibility is ALREADY decided by a rule engine. Do not question or change it.
- Use ONLY the information provided. Do not invent amounts, dates or deadlines.
- If unsure about a step, say "check the official portal".

Schemes JSON:
{payload}
"""
    r = client().models.generate_content(model=CHAT_MODEL, contents=prompt)
    return r.text


def explain(profile, eligible, language="English"):
    """Backward-compatible wrapper."""
    if not eligible:
        return ""
    return explain_payload(build_payload(eligible), language)


def translate_texts(texts: tuple, language: str) -> list:
    """Translate short UI strings (follow-up questions). Returns the originals on any failure
    or length mismatch, so the app never breaks because of translation."""
    if language == "English" or not texts:
        return list(texts)
    prompt = (f"Translate each string into simple {language} for a rural Indian user. "
              f"Keep scheme names, abbreviations (BPL, LPG, EPF, NMMS, AICTE, PM-JAY) and website "
              f"addresses unchanged. Return ONLY a JSON list of {len(texts)} strings in the same order.\n"
              + json.dumps(list(texts), ensure_ascii=False))
    try:
        r = client().models.generate_content(
            model=CHAT_MODEL, contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json"))
        out = json.loads(r.text)
        if isinstance(out, list) and len(out) == len(texts) and all(isinstance(x, str) for x in out):
            return out
    except Exception:
        pass
    return list(texts)


# ---------------------------------------------------------------- multilingual guide (V2 API)
# Additive: the functions above are unchanged because the V1 Streamlit app imports them.

def build_payload_localized(items) -> str:
    """items: already-localised dicts with name, official_name, benefits, documents, apply_url,
    why_eligible, important_conditions. URLs are passed through untouched."""
    return json.dumps(items[:MAX_SCHEMES], ensure_ascii=False)


def explain_localized(payload: str, language: str, native: str, headings: dict) -> str:
    """Same guide as explain_payload, written fully in `language`, with fixed localised headings
    so every language gets the same structure. Gemini explains; it never decides."""
    h = headings
    prompt = f"""You help Indian citizens understand welfare schemes.
Write the whole answer in {language} ({native}), in very simple everyday words (Class 8 reading level).
The input text is already in {language}; keep its meaning exactly.

For EACH scheme below output markdown:
### <name> (<official_name>)
**{h['why']}:** one or two sentences using the facts in why_eligible.
**{h['get']}:** one sentence.
**{h['check']}:** one sentence from important_conditions (skip this line if empty).
**{h['docs']}:** bullet list.
**{h['how']}:** 3-5 short numbered steps and the official link.

STRICT RULES:
- Use the headings exactly as written above.
- Write <name> and <official_name> exactly as given; never translate official_name.
- Copy every link (apply_url) exactly. Keep numbers, amounts (₹), ages and abbreviations (BPL, SC, ST, LPG, DBT) unchanged, with Western digits.
- Eligibility is ALREADY decided by a rule engine. Do not question or change it.
- Use ONLY the information provided. Do not invent amounts, dates or deadlines.
- If unsure about a step, tell the reader to check the official portal (in {language}).

Schemes JSON:
{payload}
"""
    r = client().models.generate_content(model=CHAT_MODEL, contents=prompt)
    return r.text
