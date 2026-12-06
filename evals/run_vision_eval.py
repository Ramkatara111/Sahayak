"""Measure how accurately vision.extract_fields reads certificates.

    python evals/certificates/make_samples.py    # once, to create the sample images
    python evals/run_vision_eval.py              # needs GEMINI_API_KEY; calls Gemini once per image

Scoring per field (age, annual_income, category, state, gender):
    correct          value matches the label (or both are missing)
    wrong            a value was returned but it does not match
    missed           the label has a value but nothing was returned
    hallucinated     a value was returned for a field that is NOT on the document (worst case:
                     it silently fills the form with invented data)
Writes evals/VISION_RESULTS.md.
"""
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CERT_DIR = ROOT / "evals" / "certificates"
REPORT = ROOT / "evals" / "VISION_RESULTS.md"
FIELDS = ["age", "annual_income", "category", "state", "gender"]


def same(field, got, want):
    if got is None or want is None:
        return got is None and want is None
    if field in ("age", "annual_income"):
        try:
            return int(got) == int(want)
        except (TypeError, ValueError):
            return False
    return str(got).strip().lower() == str(want).strip().lower()


def outcome(field, got, want):
    if same(field, got, want):
        return "correct"
    if want is None:
        return "hallucinated"
    if got is None:
        return "missed"
    return "wrong"


def main():
    from config import API_KEY
    if not API_KEY:
        sys.exit("GEMINI_API_KEY is not set: add it to .env first.")
    from vision import extract_fields

    labels = json.loads((CERT_DIR / "labels.json").read_text(encoding="utf-8"))
    counts = defaultdict(lambda: defaultdict(int))
    rows = []
    for item in labels:
        path = CERT_DIR / item["file"]
        try:
            got = extract_fields(path.read_bytes(), "image/png")
            error = ""
        except Exception as e:          # API error / invalid JSON counts as all fields missed
            got, error = {}, str(e)[:80]
        results = {f: outcome(f, got.get(f), item["expected"].get(f)) for f in FIELDS}
        for f, r in results.items():
            counts[f][r] += 1
        rows.append((item["file"], results, got, error))
        print(f"{item['file']:<28} " + " ".join(f"{f}:{r[:4]}" for f, r in results.items()))
        time.sleep(1)                   # stay well inside free-tier rate limits

    total = defaultdict(int)
    for f in FIELDS:
        for k, v in counts[f].items():
            total[k] += v
    n = sum(total.values())
    lines = ["# Certificate extraction – evaluation results", "",
             f"{len(labels)} synthetic sample certificates × {len(FIELDS)} fields = {n} checks.", "",
             "| Field | Correct | Wrong | Missed | Hallucinated |", "|---|---|---|---|---|"]
    for f in FIELDS + ["**All fields**"]:
        c = total if f.startswith("**") else counts[f]
        k = sum(c.values())
        lines.append(f"| {f} | {c['correct']}/{k} ({100 * c['correct'] / k:.0f}%) | {c['wrong']} | "
                     f"{c['missed']} | {c['hallucinated']} |")
    lines += ["", "## Per image", "", "| File | Wrong / missed / hallucinated fields | Model output |",
              "|---|---|---|"]
    for file, res, got, error in rows:
        bad = ", ".join(f"{f} ({r})" for f, r in res.items() if r != "correct") or "all correct"
        lines.append(f"| {file} | {bad} | `{json.dumps(got) if not error else 'ERROR: ' + error}` |")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    acc = total["correct"] / n
    print(f"\nfield accuracy {acc:.1%}  hallucinated {total['hallucinated']}  report: {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
