import { ApiError } from "./api";
import { translate, type Key, type Lang } from "./i18n";

const KNOWN = new Set([
  "network", "rate_limited", "no_gemini", "explain_failed", "certificate_failed", "bad_image_type",
  "image_too_large", "nothing_to_explain",
]);
const INPUT = new Set(["bad_input", "missing_field", "bad_value", "bad_age", "bad_income", "bad_question",
  "bad_answer", "bad_language"]);

/** A user-facing message for any error, in the user's language. */
export function errorText(lang: Lang, e: unknown): string {
  if (e instanceof ApiError) {
    if (KNOWN.has(e.code)) return translate(lang, `err_${e.code}` as Key);
    if (INPUT.has(e.code)) return translate(lang, "err_bad_input");
    return translate(lang, "err_server", { status: e.status || "?" });
  }
  return translate(lang, "err_server", { status: "?" });
}
