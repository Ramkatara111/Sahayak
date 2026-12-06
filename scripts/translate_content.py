"""Translate scheme content (names, descriptions, benefits, notes, departments, documents)
into one language with Gemini, check every field, and write data/translations/<code>.json.

    python scripts/translate_content.py ta          # one language
    python scripts/translate_content.py all         # every language that is not English
    python scripts/translate_content.py ta --force  # redo entries that are still fresh

Resumable and safe to re-run: the file is saved after every batch, and entries already made
from the current English text are kept (including hand-written ones), so an interrupted run
continues where it stopped and only new or changed schemes cost API calls. Calls are paced (TRANSLATE_DELAY, default 6 s) for the free
tier, and rate-limit errors wait 20-60 s before retrying. "reviewed" and
"generated_by" are kept unless something was actually re-translated. A field that fails the checks (a number, URL or abbreviation
changed or dropped) is retried once, then left out, and the app shows English for it.
Eligibility rules, limits and URLs are never sent and never written. Output is marked
unofficial and unreviewed; a native speaker should review it before you set "reviewed": true.
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import i18n  # noqa: E402

BATCH = 8

PROMPT = """You translate Indian government welfare scheme text from English into {native} ({english}).
Audience: ordinary citizens, many with little formal education. Use simple, everyday {english},
the words people actually say, not heavy official vocabulary.

Strict rules:
- Keep every number exactly as written, with Western digits (0-9): amounts, ages, years, percentages, dates.
- Keep "Rs" amounts as ₹ followed by the same number (Rs 6,000 -> ₹6,000). Keep "lakh"/"crore" meaning.
- Keep every abbreviation in Latin letters unchanged: BPL, SC, ST, OBC, LPG, DBT, UDID, PM-KISAN, NFSA, etc.
- Keep every URL and website name unchanged.
- Keep English month names (April 2025, Oct 2025) as written.
- For "name": write the scheme name the way it is commonly said in {english}; transliterate Hindi
  scheme names (Yojana, Nidhi) into the {english} script rather than translating their meaning.
- Do not add, drop or soften any condition, limit or exception.
- Write ONLY in the {english} script. Never use letters from another script (Devanagari, Bengali,
  Tamil, etc.) unless that is the {english} script. Translate ministry and department names too.
- Return JSON only: an object mapping each id to an object with exactly the same keys you were given.

Input:
{payload}"""


def default_generate(prompt: str) -> str:
    from config import CHAT_MODEL
    from llm import client
    r = client().models.generate_content(
        model=CHAT_MODEL, contents=prompt,
        config={"response_mime_type": "application/json", "temperature": 0.2})
    return r.text or ""


def _parse(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text).strip()
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    return data


PACE_SECONDS = float(os.getenv("TRANSLATE_DELAY", "6"))   # ~10 requests/min: Gemini free tier
_last_call = [0.0]
RATE_LIMITED = ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "overloaded")


def _redact(text: str) -> str:
    """Never let the API key reach the terminal or a log file."""
    try:
        from config import API_KEY
    except Exception:
        API_KEY = None
    return text.replace(API_KEY, "***") if API_KEY else text


def _ask(items, code, generate, log, attempts=4):
    """items: {key: {field: english}} -> {key: {field: translation}} (may be partial)."""
    lang = next(l for l in i18n.LANGS if l["code"] == code)
    prompt = PROMPT.format(native=lang["native"], english=lang["name"],
                           payload=json.dumps(items, ensure_ascii=False, indent=1))
    for attempt in range(attempts):
        wait = PACE_SECONDS - (time.monotonic() - _last_call[0])
        if wait > 0 and generate is default_generate:
            time.sleep(wait)                          # stay under the per-minute limit
        _last_call[0] = time.monotonic()
        try:
            return _parse(generate(prompt))
        except Exception as e:            # network, quota, bad JSON: wait and retry, then give up
            msg = _redact(f"{type(e).__name__}: {e}")[:300]
            limited = any(m in msg for m in RATE_LIMITED)
            log(f"    batch failed ({msg}); attempt {attempt + 1}/{attempts}")
            if attempt + 1 < attempts:
                time.sleep((20 if limited else 2) * (attempt + 1))   # rate limit: 20s, 40s, 60s
    return {}


def _accept(field, english, translated, code=None):
    return (isinstance(translated, str) and translated.strip()
            and not i18n.translation_problems(field, english, translated, code))


def translate(code, schemes, generate=default_generate, force=False, log=print, out_dir=None):
    code = i18n.normalize(code)
    if code == "en":
        raise ValueError("English is the source language")
    out_dir = Path(out_dir) if out_dir else i18n.TRANSLATIONS
    path = out_dir / f"{code}.json"
    old = {}
    if path.exists():
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(old, dict):
                raise ValueError("not a JSON object")
        except Exception as e:                    # keep the damaged file for inspection
            backup = path.with_suffix(f".broken-{int(time.time())}.json")
            path.replace(backup)
            log(f"{code}: existing file could not be read ({e}); moved to {backup.name}")
            old = {}
    old_schemes, old_docs = old.get("schemes", {}), old.get("documents", {})

    # 1. work out what is needed (reuse entries made from the current English text).
    #    Entries for schemes/documents not in this run are carried over untouched.
    ids = {s["id"] for s in schemes}
    result = {sid: e for sid, e in old_schemes.items() if sid not in ids}
    todo = {}
    for s in schemes:
        prev = old_schemes.get(s["id"], {})
        entry = {"src": {}}
        for f in i18n.CONTENT_FIELDS:
            en = s.get(f) or ""
            if not en:
                continue
            t = None if force else i18n._lookup(prev, f, en)
            if t is not None and _accept(f, en, t, code):
                entry[f] = t
                entry["src"][f] = i18n.fingerprint(en)
            else:
                todo.setdefault(s["id"], {})[f] = en
        result[s["id"]] = entry
    docs = sorted({d for s in schemes for d in s.get("documents", [])})
    doc_result = {d: e for d, e in old_docs.items() if d not in set(docs)}
    doc_todo = {}
    for i, d in enumerate(docs):
        t = None if force else i18n._lookup(old_docs.get(d), "text", d)
        if t is not None and _accept("document", d, t, code):
            doc_result[d] = {"text": t, "src": {"text": i18n.fingerprint(d)}}
        else:
            doc_todo[f"doc{i}"] = d
    log(f"{code}: {len(todo)} schemes and {len(doc_todo)} documents to translate")

    # 2. translate in batches. After EVERY batch the file is saved, so an interrupted run
    #    (quota, network, Ctrl-C) keeps what it finished and the next run picks up from there.
    changed = [False]

    def save():
        reviewed = bool(old.get("reviewed")) and not changed[0]
        by = old.get("generated_by") or "Gemini via scripts/translate_content.py"
        if changed[0] and "translate_content.py" not in by:
            by += "; updated by Gemini via scripts/translate_content.py"
        out = {"language": code, "generated_by": by, "reviewed": reviewed, "unofficial": True,
               "schemes": result, "documents": dict(sorted(doc_result.items()))}
        if old and out == old:
            return out                                 # nothing changed: leave the file untouched
        out_dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)                                  # atomic: never a half-written file
        return out

    def commit_scheme(sid, f, en, t):
        result[sid][f] = t
        result[sid]["src"][f] = i18n.fingerprint(en)
        changed[0] = True

    def commit_doc(key, d, t):
        doc_result[d] = {"text": t, "src": {"text": i18n.fingerprint(d)}}
        changed[0] = True

    def run(items, check_field, commit):
        """items: {key: {field: english}}. Commits accepted fields batch by batch; returns failures."""
        failed = {}
        keys = list(items)
        for i in range(0, len(keys), BATCH):
            chunk = {k: items[k] for k in keys[i:i + BATCH]}
            log(f"  batch {i // BATCH + 1}/{(len(keys) + BATCH - 1) // BATCH}: {len(chunk)} item(s)")
            got = _ask(chunk, code, generate, log)
            for k, fields in chunk.items():
                for f, en in fields.items():
                    t = got.get(k, {}).get(f) if isinstance(got.get(k), dict) else None
                    if _accept(check_field(f), en, t, code):
                        commit(k, f, en, t)
                    else:
                        failed.setdefault(k, {})[f] = en
            save()
        return failed

    doc_items = {k: {"text": d} for k, d in doc_todo.items()}
    sch_fail = run(todo, lambda f: f, commit_scheme)
    doc_fail = run(doc_items, lambda f: "document", lambda k, f, en, t: commit_doc(k, en, t))
    for label, failed, check, commit in (
            ("scheme", sch_fail, lambda f: f, commit_scheme),
            ("document", doc_fail, lambda f: "document", lambda k, f, en, t: commit_doc(k, en, t))):
        if failed:
            log(f"  retrying {sum(len(v) for v in failed.values())} {label} field(s) that failed the checks")
            for k, fields in run(failed, check, commit).items():
                for f in fields:
                    log(f"    left in English: {k}.{f}")

    # 3. final write with the unofficial / unreviewed marks
    out = save()
    i18n.content.cache_clear()
    if out_dir == i18n.TRANSLATIONS:
        report = i18n.audit_translations(schemes, code)
        log(f"{code}: written. {report['missing']} field(s) still in English, "
            f"{report['stale']} stale, {len(report['errors'])} unsafe")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("language", help="language code or name, or 'all'")
    ap.add_argument("--force", action="store_true", help="re-translate entries that are still fresh")
    a = ap.parse_args(argv)
    from config import API_KEY                        # reads .env in the project root
    if not API_KEY:
        ap.exit(2, "GEMINI_API_KEY is not set. Put it in .env in the project root (see .env.example).\n")
    schemes = json.loads((ROOT / "data" / "schemes.json").read_text(encoding="utf-8"))
    if a.language == "all":
        codes = [c for c in i18n.CODES if c != "en"]
    else:
        if not i18n.is_supported(a.language):
            ap.error(f"unsupported language {a.language!r}; choose from {', '.join(i18n.CODES)}")
        codes = [i18n.normalize(a.language)]
    for code in codes:
        if code == "en":
            ap.error("English is the source language")
        translate(code, schemes, force=a.force)


if __name__ == "__main__":
    main()
