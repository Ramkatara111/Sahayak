"""Copy the option labels (gender, state, occupation, ...) from locales/<code>.json into
web/src/locales/<code>.json so the browser can switch language instantly without an API call.
locales/ stays the single source; tests/test_i18n.py fails if the two drift apart.

    python scripts/sync_web_locales.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import i18n  # noqa: E402

WEB = ROOT / "web" / "src" / "locales"


def web_options(code):
    return {**i18n.locale(code)["options"], "levels": i18n.locale(code)["levels"]}


def main():
    for code in i18n.CODES:
        path = WEB / f"{code}.json"
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"ui": {}}
        data["options"] = web_options(code)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("synced", path.relative_to(ROOT))


if __name__ == "__main__":
    main()
