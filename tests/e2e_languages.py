"""Browser check of language switching against the real server and built frontend.
Not part of the pytest run (needs Chrome and a running server):

    cd web && npm run build && cd ..
    uvicorn api.main:app --port 8000 &
    python tests/e2e_languages.py [--url http://127.0.0.1:8000] [--shots docs/i18n]

Checks English -> Hindi -> English and Tamil -> Bengali, takes screenshots, and scans the
visible page for English words left over in each non-English language.
"""
import argparse
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import i18n  # noqa: E402

SCHEMES = __import__("json").loads((ROOT / "data" / "schemes.json").read_text(encoding="utf-8"))
KISAN = next(s for s in SCHEMES if s["id"] == "pm-kisan")

SCRIPT = {"hi": "ऀ-ॿ", "mr": "ऀ-ॿ", "bn": "ঀ-৿", "pa": "਀-੿",
          "gu": "઀-૿", "ta": "஀-௿", "te": "ఀ-౿", "kn": "ಀ-೿",
          "ml": "ഀ-ൿ"}
# Latin text that is allowed on a non-English page: brand, abbreviations, official names shown
# alongside translations, the language picker, URLs, and English shown on purpose for
# untranslated scheme content.
ALLOWED = re.compile(r"^(Sahayak|AI|PhD|Google|Gemini|PNG|JPG|WEBP|MB|[A-Z0-9-]{2,}|English|Hindi|Bengali|Tamil|"
                     r"Telugu|Marathi|Gujarati|Kannada|Malayalam|Punjabi)$")


def leftover_english(page, code):
    """Visible text nodes with English words that are not allowed, outside places where English is
    deliberate (official names, the English-original toggle content, untranslated content)."""
    texts = page.evaluate("""() => {
      const out = [];
      const skip = (el) => el.closest('[lang=en], select, option, a[href^=http], [data-scheme], .plan');
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      while (w.nextNode()) {
        const n = w.currentNode, el = n.parentElement;
        if (!el || skip(el) || !el.offsetParent) continue;
        const t = n.textContent.trim();
        if (t) out.push(t);
      }
      return out;
    }""")
    # a language without a data/translations/<code>.json shows scheme content in English on
    # purpose (marked "Not yet translated"); remove those known strings before scanning
    if not (i18n.TRANSLATIONS / f"{code}.json").exists():
        known = sorted({s["name"] for s in SCHEMES} | {d for s in SCHEMES for d in s["documents"]}, key=len, reverse=True)
        cleaned = []
        for t in texts:
            for k in known:
                t = t.replace(k, "")
            cleaned.append(t)
        texts = cleaned
    bad = []
    for t in texts:
        t = re.sub(r"\b[\w-]+(?:\.[\w-]+)*\.(?:gov|nic|org|com)\.in\b|\b[\w-]+\.(?:in|org|com)\b", "", t)  # official site addresses stay as-is
        words = re.findall(r"[A-Za-z][A-Za-z'-]+", t)
        if any(not ALLOWED.match(w) for w in words):
            bad.append(t)
    return bad


def run(url, shots, chrome):
    shots.mkdir(parents=True, exist_ok=True)
    problems = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        page = b.new_page(viewport={"width": 1280, "height": 900})
        page.on("console", lambda m: CONSOLE.append(f"console.{m.type}: {m.text}")
                if m.type == "error" and "status of 429" not in m.text else None)   # 429 = expected rate limit
        page.on("pageerror", lambda e: CONSOLE.append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: CONSOLE.append(f"requestfailed: {r.url} {r.failure}"))
        page.on("response", lambda r: BAD_RESPONSES.append(f"{r.status} {r.url}")
                if r.status >= 400 and "/api/" in r.url else None)
        langs_seen = []
        page.on("request", lambda r: langs_seen.append(r.post_data_json.get("language"))
                if r.url.endswith("/api/evaluate") else None)

        page.goto(url)
        page.wait_for_selector("text=Find my schemes")
        assert page.locator("html").get_attribute("lang") == "en"
        page.select_option("#occupation", "Farmer")
        page.fill("#income", "90000")
        page.click("button[type=submit]")
        page.wait_for_selector("text=Your schemes")
        page.screenshot(path=str(shots / "en.png"), full_page=False)

        def switch(code, title):
            page.select_option("[data-testid=language]", code)
            page.wait_for_selector(f"text={title}")
            page.wait_for_function(f"document.documentElement.lang === '{code}'")
            page.wait_for_timeout(300)

        switch("hi", i18n_ui("hi", "results_title"))
        page.screenshot(path=str(shots / "hi.png"))
        page.click("text=प्रधानमंत्री किसान सम्मान निधि")
        page.click("text=अंग्रेज़ी मूल दिखाएँ")
        page.get_by_text(KISAN["description"], exact=True).wait_for()
        page.screenshot(path=str(shots / "hi-original.png"))
        page.click("text=अंग्रेज़ी मूल छिपाएँ")
        problems += [f"hi: {t}" for t in leftover_english(page, "hi")]

        switch("en", "Your schemes")
        if page.locator("text=आपकी योजनाएँ").count():
            problems.append("en: Hindi heading still visible after switching back")

        for code in ("ta", "bn"):
            switch(code, i18n_ui(code, "results_title"))
            page.screenshot(path=str(shots / f"{code}.png"))
            problems += [f"{code}: {t}" for t in leftover_english(page, code)]

        if langs_seen[:5] != ["en", "hi", "en", "ta", "bn"]:
            problems.append(f"requests carried {langs_seen}")

        # every language, full journey: form -> every follow-up question -> results -> one
        # expanded scheme. Answers alternate so different question types are reached.
        for code in i18n.CODES[1:]:
            page.evaluate(f"localStorage.setItem('sahayak.lang', '{code}')")
            page.goto(url)
            page.wait_for_selector(f"text={i18n_ui(code, 'tagline')}")
            problems += [f"{code} form: {t}" for t in leftover_english(page, code)]
            if page.locator("[data-testid=content-status]").count() != 1:
                problems.append(f"{code}: no content-status banner")
            seen_all = set()
            for journey, (state, occupation, gender) in enumerate(JOURNEYS):
                if journey:
                    page.get_by_role("button", name=i18n_ui(code, "start_over")).click()
                    page.wait_for_selector("#occupation")
                page.select_option("#state", state)
                page.select_option("#occupation", occupation)
                page.select_option("#gender", gender)
                page.click("button[type=submit]")
                page.wait_for_selector(f"text={i18n_ui(code, 'results_title')}")
                seen_q = set()
                for _ in range(40):
                    card = page.locator("section[data-field]")
                    if not card.count():
                        break
                    field = card.get_attribute("data-field")
                    if field in seen_q:
                        problems.append(f"{code}: question {field} asked twice")
                        break
                    seen_q.add(field)
                    problems += [f"{code} q:{field}: {t}" for t in leftover_english(page, code)]
                    yes = card.get_by_role("button", name=i18n_ui(code, "yes"), exact=True)
                    if yes.count() and len(seen_q) % 2:
                        yes.click()
                    else:
                        card.get_by_role("button", name=i18n_ui(code, "dont_know")).click()
                    page.wait_for_function("n => !document.querySelector(`section[data-field='${n}']`)", arg=field)
                JOURNEY_LOG.append((code, journey, sorted(seen_q)))
                seen_all |= seen_q
            QUESTIONS_SEEN[code] = len(seen_all)
            problems += guide_check(page, code)
            page.locator("li[data-scheme] > button").first.click()
            problems += [f"{code} results: {t}" for t in leftover_english(page, code)]
            page.screenshot(path=str(shots / f"{code}-done.png"))
        b.close()
    return problems


QUESTIONS_SEEN = {}
CONSOLE, BAD_RESPONSES, GUIDES = [], [], {}


def guide_check(page, code):
    """'How to apply': button text in the language, request carries it, the guide comes back with
    that language's headings. Skipped when the server has no Gemini key (button hidden)."""
    native = next(l["native"] for l in i18n.LANGS if l["code"] == code)
    btn = page.get_by_role("button", name=i18n_ui(code, "plan_button").replace("{language}", native))
    if not btn.count():
        GUIDES[code] = "not offered (server has no Gemini key)"
        return []
    for attempt in range(2):
        btn.click()
        page.wait_for_selector(".plan h3, [role=alert]")
        if page.locator(".plan h3").count():
            break
        alert = page.locator("[role=alert]").inner_text()
        if alert != i18n_ui(code, "err_rate_limited"):
            return [f"{code} guide: unexpected error {alert!r}"]
        GUIDES[code + "_rate_limited_message_ok"] = True
        page.wait_for_timeout(61000)                      # limit is 5 guides / minute / IP
    heads = i18n.locale(code)["guide"].values()
    text = page.locator(".plan").inner_text()
    missing = [h for h in heads if h not in text]
    GUIDES[code] = "ok" if not missing else f"missing headings {missing}"
    return [f"{code} guide: missing headings {missing}"] if missing else []
JOURNEY_LOG = []
JOURNEYS = [("Uttar Pradesh", "Farmer", "Male"), ("Delhi", "Homemaker", "Female")]


def i18n_ui(code, key):
    import json
    return json.loads((ROOT / "web" / "src" / "locales" / f"{code}.json").read_text(encoding="utf-8"))["ui"][key]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--shots", default=str(ROOT / "docs" / "i18n"))
    ap.add_argument("--chrome", default="/usr/bin/google-chrome")
    a = ap.parse_args()
    found = run(a.url, Path(a.shots), a.chrome if Path(a.chrome).exists() else None)
    for f in found:
        print("PROBLEM", f)
    print("questions walked per language:", QUESTIONS_SEEN)
    print("how-to-apply guide per language:", GUIDES)
    print("console/page errors:", CONSOLE or "none")
    print("failed API responses:", [r for r in BAD_RESPONSES if not r.startswith("429")] or "none",
          f"(+{sum(r.startswith('429') for r in BAD_RESPONSES)} expected 429 from the guide rate limit)")
    found += [f"console: {c}" for c in CONSOLE]
    found += [f"api: {r}" for r in BAD_RESPONSES if not r.startswith("429")]
    print("ok" if not found else f"{len(found)} problem(s)")
    sys.exit(1 if found else 0)
