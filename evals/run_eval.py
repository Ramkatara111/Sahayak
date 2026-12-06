"""Score the rule engine against hand-labelled profiles.

Usage:
    python evals/run_eval.py                 # prints summary, writes evals/RESULTS.md + results.json
    python evals/run_eval.py --details p14   # show every verdict for one profile
    python evals/run_eval.py --heldout       # score evals/heldout/profiles.json (see its README)

Modes scored:
    as_entered        - Phase 2 full form; skipped fields and follow-up-only fields stay unknown
    short_followup    - the Phase 3 app: 9-field short form, then adaptive follow-up questions
                        answered from the person's true facts ("don't know" if they don't know)
    short_followup_5  - same, but stop after 5 questions
    all_answered      - every field the person knows is filled in (upper bound)

For every (profile, scheme) pair the truth is binary (eligible / not), the engine says
eligible / maybe / not_eligible:
    TP       truly eligible, engine says eligible
    FP       not eligible,   engine says eligible           -> wrong promise
    missed   truly eligible, engine says not_eligible       -> worst error: user never sees it
    deferred truly eligible, engine says maybe              -> needs one more answer
"""
import argparse
import datetime
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from followup import run_followups  # noqa: E402
from rules import PROFILE_FIELDS, check  # noqa: E402
from vocab import CORE_FIELDS  # noqa: E402

MODES = ("as_entered", "short_followup", "short_followup_5", "all_answered")

PROFILES_FILE = ROOT / "evals" / "profiles.json"
SCHEMES_FILE = ROOT / "data" / "schemes.json"
REPORT_FILE = ROOT / "evals" / "RESULTS.md"
JSON_FILE = ROOT / "evals" / "results.json"


HELDOUT_DIR = ROOT / "evals" / "heldout"


def validate_profiles(profiles, scheme_ids) -> list:
    """Problems that would make a score meaningless. Empty list = OK."""
    errors, seen = [], set()
    for p in profiles:
        pid = p.get("id", "?")
        if pid in seen:
            errors.append(f"{pid}: duplicate id")
        seen.add(pid)
        if set(p.get("profile", {})) != set(PROFILE_FIELDS):
            missing = set(PROFILE_FIELDS) - set(p.get("profile", {}))
            extra = set(p.get("profile", {})) - set(PROFILE_FIELDS)
            errors.append(f"{pid}: profile fields wrong (missing {sorted(missing)}, extra {sorted(extra)})")
        for f in CORE_FIELDS:
            if f != "marital_status" and p.get("profile", {}).get(f) is None:
                errors.append(f"{pid}: short-form field '{f}' must be filled in")
        for f, v in p.get("hidden_answers", {}).items():
            if f not in PROFILE_FIELDS:
                errors.append(f"{pid}: hidden_answers has unknown field '{f}'")
            elif v == "?":
                errors.append(f"{pid}: hidden_answers.{f} still '?' (fill it in, or delete it if "
                              f"the person wouldn't know)")
            elif p["profile"].get(f) is not None:
                errors.append(f"{pid}: '{f}' is in both profile and hidden_answers")
        for sid in list(p.get("expected_eligible", [])) + list(p.get("excluded_from_scoring", {})):
            if sid not in scheme_ids:
                errors.append(f"{pid}: unknown scheme id '{sid}'")
    return errors


def load(profiles_file=PROFILES_FILE):
    profiles = json.loads(Path(profiles_file).read_text(encoding="utf-8"))["profiles"]
    schemes = json.loads(SCHEMES_FILE.read_text(encoding="utf-8"))
    errors = validate_profiles(profiles, {s["id"] for s in schemes})
    if errors:
        sys.exit("Fix these before scoring:\n  - " + "\n  - ".join(errors))
    return profiles, schemes


def truth_of(p):
    return {**p["profile"], **p["hidden_answers"]}


def profile_for(p, mode, schemes=None):
    """Returns (profile_to_score, questions_asked)."""
    if mode == "as_entered":
        return dict(p["profile"]), []
    truth = truth_of(p)
    if mode == "all_answered":
        return truth, []
    short = {f: (truth.get(f) if f in CORE_FIELDS else None) for f in PROFILE_FIELDS}
    cap = 5 if mode == "short_followup_5" else None
    return run_followups(short, schemes, lambda f: truth.get(f), max_questions=cap)


def score(profiles, schemes, mode):
    c = defaultdict(int)
    per_scheme = defaultdict(lambda: defaultdict(list))
    per_profile = {}
    questions = []
    for p in profiles:
        prof, asked = profile_for(p, mode, schemes)
        questions.append(len(asked))
        truth = set(p["expected_eligible"])
        excluded = set(p["excluded_from_scoring"])
        errs = defaultdict(list)
        for s in schemes:
            sid = s["id"]
            if sid in excluded:
                continue
            pred = check(prof, s["rules"])["status"]
            real = sid in truth
            if real and pred == "eligible":
                c["tp"] += 1
            elif real and pred == "maybe":
                c["deferred"] += 1
                errs["deferred"].append(sid)
                per_scheme[sid]["deferred"].append(p["id"])
            elif real:
                c["missed"] += 1
                errs["missed"].append(sid)
                per_scheme[sid]["missed"].append(p["id"])
            elif pred == "eligible":
                c["fp"] += 1
                errs["fp"].append(sid)
                per_scheme[sid]["fp"].append(p["id"])
            elif pred == "maybe":
                c["maybe_not"] += 1
            else:
                c["tn"] += 1
            c["pairs"] += 1
        per_profile[p["id"]] = errs

    pos = c["tp"] + c["deferred"] + c["missed"]
    predicted_pos = c["tp"] + c["fp"]
    m = {
        "mode": mode,
        "profiles": len(profiles),
        "schemes": len(schemes),
        "pairs_scored": c["pairs"],
        "truly_eligible": pos,
        "tp": c["tp"], "fp": c["fp"], "missed": c["missed"], "deferred": c["deferred"],
        "maybe_but_not_eligible": c["maybe_not"], "tn": c["tn"],
        "precision": round(c["tp"] / predicted_pos, 4) if predicted_pos else 0.0,
        "recall": round(c["tp"] / pos, 4) if pos else 0.0,
        "coverage": round((c["tp"] + c["deferred"]) / pos, 4) if pos else 0.0,
        "miss_rate": round(c["missed"] / pos, 4) if pos else 0.0,
        "accuracy": round((c["tp"] + c["tn"]) / c["pairs"], 4),
        "perfect_profiles": sum(1 for e in per_profile.values()
                                if not e["fp"] and not e["missed"] and not e["deferred"]),
        "avg_questions": round(sum(questions) / len(questions), 2),
        "max_questions": max(questions),
    }
    return m, per_scheme, per_profile


def pct(x):
    return f"{x * 100:.1f}%"


def write_report(results, schemes, report_file=REPORT_FILE, source="evals/profiles.json"):
    names = {s["id"]: s["name"] for s in schemes}
    lines = ["# Eligibility engine – evaluation results", "",
             f"Generated by `python evals/run_eval.py`. Profiles and labels: `{source}`.", "",
             "| Metric | Long form, no follow-ups | Short form + follow-ups | Same, max 5 questions "
             "| Everything answered |", "|---|---|---|---|---|"]
    ms = [results[m]["metrics"] for m in MODES]
    rows = [
        ("Profiles × schemes scored", "pairs_scored", str),
        ("Truly eligible pairs", "truly_eligible", str),
        ("**Precision** (eligible verdicts that are right)", "precision", pct),
        ("**Recall** (true schemes shown as eligible)", "recall", pct),
        ("Coverage (eligible + maybe)", "coverage", pct),
        ("**Missed** (true scheme shown as not eligible)", "missed", str),
        ("Wrong promises (false eligible)", "fp", str),
        ("Deferred to 'maybe'", "deferred", str),
        ("Profiles with zero errors", "perfect_profiles", str),
        ("Questions asked after the form (avg)", "avg_questions", str),
        ("Questions asked after the form (max)", "max_questions", str),
    ]
    for label, key, fmt in rows:
        lines.append(f"| {label} | " + " | ".join(fmt(m[key]) for m in ms) + " |")
    lines += ["", "*Long form, no follow-ups*: the 23-input form from Phase 2, scored on the current "
              "data; follow-up-only conditions stay unknown, so those schemes show as maybe. *Short form + follow-ups*: "
              "the app — 9 basic fields, then one question at a time, answered from the person's "
              "real facts (\"don't know\" when they wouldn't know). *Everything answered*: upper "
              "bound.", ""]

    per_scheme = results["short_followup"]["per_scheme"]
    if per_scheme:
        lines += ["## Errors by scheme (short form + follow-ups)", "",
                  "| Scheme | False eligible | Missed |", "|---|---|---|"]
        for sid, e in sorted(per_scheme.items(),
                             key=lambda x: -(len(x[1].get("fp", [])) + len(x[1].get("missed", [])))):
            fp, missed = e.get("fp", []), e.get("missed", [])
            if fp or missed:
                lines.append(f"| {names.get(sid, sid)} (`{sid}`) | {', '.join(fp) or '–'} | "
                             f"{', '.join(missed) or '–'} |")
    report_file.write_text("\n".join(lines) + "\n", encoding="utf-8")


def file_hash(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


def log_heldout_run(results, profiles_file):
    """Append every held-out run to RUNS.md. The FIRST run of a profile set is the honest score;
    later runs of the same set (after changing rules) are no longer held-out."""
    log = HELDOUT_DIR / "RUNS.md"
    prof_h, data_h = file_hash(profiles_file), file_hash(SCHEMES_FILE)
    previous = log.read_text(encoding="utf-8") if log.exists() else ""
    first = f"profiles `{prof_h}`" not in previous
    m = results["short_followup"]["metrics"]
    if not previous:
        previous = ("# Held-out runs\n\nQuote the row marked **first run**. Later rows for the same "
                    "profiles hash were run after you had seen the errors, so they are not held-out.\n\n"
                    "| When | Profiles | schemes.json | n | Precision | Recall | Missed | Avg questions | |\n"
                    "|---|---|---|---|---|---|---|---|---|\n")
    row = (f"| {datetime.datetime.now():%Y-%m-%d %H:%M} | profiles `{prof_h}` | `{data_h}` | "
           f"{m['profiles']} | {pct(m['precision'])} | {pct(m['recall'])} | {m['missed']} | "
           f"{m['avg_questions']} | {'**first run**' if first else 'repeat'} |\n")
    log.write_text(previous + row, encoding="utf-8")
    return first


def run(write=True, profiles_file=PROFILES_FILE, out_dir=None):
    profiles, schemes = load(profiles_file)
    if not profiles:
        sys.exit(f"No profiles in {profiles_file}. See evals/heldout/README.md.")
    results = {}
    for mode in MODES:
        m, per_scheme, per_profile = score(profiles, schemes, mode)
        results[mode] = {"metrics": m,
                         "per_scheme": {k: dict(v) for k, v in per_scheme.items()},
                         "per_profile": {k: dict(v) for k, v in per_profile.items()}}
    if write:
        out = Path(out_dir) if out_dir else REPORT_FILE.parent
        write_report(results, schemes, out / "RESULTS.md",
                     source=str(Path(profiles_file).resolve().relative_to(ROOT)))
        (out / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def details(pid, profiles_file=PROFILES_FILE):
    profiles, schemes = load(profiles_file)
    p = next((x for x in profiles if x["id"] == pid), None)
    if not p:
        sys.exit(f"no profile {pid}")
    print(f"{pid}: {p['description']}\nfacts: {p['facts']}\n")
    truth = set(p["expected_eligible"])
    for mode in MODES:
        prof, asked = profile_for(p, mode, schemes)
        print(f"--- {mode}" + (f"  (asked: {', '.join(f'{f}={v}' for f, v in asked)})" if asked else ""))
        for s in schemes:
            v = check(prof, s["rules"])["status"]
            real = s["id"] in truth
            if s["id"] in p["excluded_from_scoring"]:
                tag = "excluded"
            elif real and v == "eligible":
                tag = "ok"
            elif not real and v == "not_eligible":
                continue
            else:
                tag = {("eligible", False): "FALSE ELIGIBLE", ("maybe", True): "deferred",
                       ("maybe", False): "maybe (truly no)",
                       ("not_eligible", True): "MISSED"}[(v, real)]
            print(f"  {tag:<17} {s['id']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--details", metavar="PROFILE_ID")
    ap.add_argument("--heldout", action="store_true", help="score evals/heldout/profiles.json")
    args = ap.parse_args()
    pfile = HELDOUT_DIR / "profiles.json" if args.heldout else PROFILES_FILE
    if args.details:
        details(args.details, pfile)
        return
    results = run(profiles_file=pfile, out_dir=HELDOUT_DIR if args.heldout else None)
    if args.heldout:
        first = log_heldout_run(results, pfile)
        print("FIRST RUN of this profile set — this is your held-out score." if first else
              "Repeat run of an already-scored profile set: NOT a held-out score any more.")
    for mode in MODES:
        m = results[mode]["metrics"]
        print(f"{mode:<16} q~{m['avg_questions']:<5} precision {pct(m['precision'])}  recall {pct(m['recall'])}  "
              f"coverage {pct(m['coverage'])}  missed {m['missed']}  false-eligible {m['fp']}  "
              f"deferred {m['deferred']}  perfect profiles {m['perfect_profiles']}/{m['profiles']}")
    out = HELDOUT_DIR if args.heldout else REPORT_FILE.parent
    print(f"report: {(out / 'RESULTS.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
