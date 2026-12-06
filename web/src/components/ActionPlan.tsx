import { useState } from "react";
import Markdown from "react-markdown";
import { errorText } from "../errors";
import { useI18n } from "../i18n";

interface Props { language: string; load: () => Promise<string>; stale: string }

export default function ActionPlan({ language, load, stale }: Props) {
  const { lang, t } = useI18n();
  // the plan is tied to the confirmed schemes AND the language; either change hides the old one
  const [plan, setPlan] = useState<{ key: string; text: string } | null>(null);
  const [state, setState] = useState<{ key: string; s: "idle" | "loading" | "error"; e?: unknown }>({ key: "", s: "idle" });
  const current = plan && plan.key === stale ? plan.text : null;
  const status = state.key === stale ? state.s : "idle";

  async function run() {
    const key = stale;
    setState({ key, s: "loading" });
    try {
      const text = await load();
      setPlan({ key, text });
      setState({ key, s: "idle" });
    } catch (e) {
      setState({ key, s: "error", e });
    }
  }

  return (
    <section aria-labelledby="plan-h" className="mt-10">
      <h2 id="plan-h" className="text-2xl font-extrabold">{t("plan_title")}</h2>
      {current ? (
        <>
          <div className="plan mt-2 max-w-[68ch]"><Markdown>{current}</Markdown></div>
          <p className="mt-3 text-sm text-ink-soft">{t("plan_note")}</p>
        </>
      ) : (
        <>
          <p className="mt-1 max-w-[60ch] text-ink-soft">{t("plan_intro", { language })}</p>
          <button onClick={run} disabled={status === "loading"}
            className="mt-3 rounded-md border-2 border-ink px-4 py-2 font-bold hover:bg-paper-deep disabled:opacity-60">
            {status === "loading" ? t("plan_loading") : t("plan_button", { language })}
          </button>
          {status === "error" && <p className="mt-2 text-red-800" role="alert">{errorText(lang, state.e)}</p>}
        </>
      )}
    </section>
  );
}
