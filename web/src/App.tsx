import { useEffect, useRef, useState } from "react";
import { evaluate, explainPlan, getMeta, type Answer, type ContentStatus, type Meta, type Profile, type Result } from "./api";
import { errorText } from "./errors";
import { LANGS, isLang, money, nativeName, useI18n, type Lang } from "./i18n";
import ActionPlan from "./components/ActionPlan";
import Documents from "./components/Documents";
import ProfileForm from "./components/ProfileForm";
import QuestionCard from "./components/QuestionCard";
import SchemeRow from "./components/SchemeRow";

export default function App() {
  const { lang, setLang, t, opt } = useI18n();
  const [meta, setMeta] = useState<Meta | null>(null);
  const [base, setBase] = useState<Profile | null>(null);
  const [editing, setEditing] = useState(true);
  const [history, setHistory] = useState<Answer[]>([]);
  const [result, setResult] = useState<Result | null>(null);
  const [firstCount, setFirstCount] = useState(0);
  const [fresh, setFresh] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);     // kept raw so it re-renders in a new language
  const seen = useRef<Set<string> | null>(null);
  const seq = useRef(0);                                  // drop responses that arrive out of order

  useEffect(() => { getMeta().then(setMeta).catch(setError); }, []);

  async function run(profile: Profile, hist: Answer[], language: Lang = lang, track = true) {
    const mine = ++seq.current;
    setBusy(true);
    setError(null);
    try {
      const r = await evaluate(profile, hist, language);
      if (mine !== seq.current) return null;              // a newer request (e.g. language switch) won
      if (track) {
        const ids = new Set(r.eligible.map((s) => s.id));
        setFresh(seen.current ? new Set([...ids].filter((i) => !seen.current!.has(i))) : new Set());
        seen.current = ids;
      }
      setHistory(hist);
      setResult(r);
      return r;
    } catch (e) {
      if (mine === seq.current) setError(e);
      return null;
    } finally {
      if (mine === seq.current) setBusy(false);
    }
  }

  function changeLanguage(value: string) {
    const next = isLang(value) ? value : "en";
    setLang(next);
    // UI text switches at once from the bundled dictionary; results are re-fetched in the new
    // language. Verdicts don't change, so the "newly confirmed" stamps are left alone.
    if (base && !editing) run(base, history, next, false);
  }

  async function submit(p: Profile) {
    seen.current = null;
    setBase(p);
    const r = await run(p, []);
    if (r) {
      setEditing(false);
      setFirstCount(r.counts.eligible);
      requestAnimationFrame(() => window.scrollTo({ top: 0, behavior: "smooth" }));
    }
  }

  function startOver() {
    seq.current++;
    setBase(null); setResult(null); setHistory([]); setEditing(true); seen.current = null; setBusy(false);
  }

  const q = result?.question ?? null;
  const gained = result ? result.counts.eligible - firstCount : 0;
  // never show results in a language other than the selected one (e.g. while a switch is loading)
  const shown = result && result.language.code === lang ? result : null;

  return (
    <div className="min-h-screen">
      <header className="border-b border-rule">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <p className="text-2xl font-extrabold tracking-tight">
            Sahayak <span lang="hi" className="font-medium text-ink-soft">सहायक</span>
          </p>
          <label className="flex items-center gap-2">
            <span className="sr-only text-ink-soft sm:not-sr-only">{t("lang_label")}</span>
            <select data-testid="language" className="rounded-md border border-rule bg-white px-2 py-1.5"
              value={lang} onChange={(e) => changeLanguage(e.target.value)}>
              {LANGS.map((l) => (
                <option key={l.code} value={l.code} lang={l.code}>
                  {l.native}{l.code !== "en" ? ` (${l.name})` : ""}
                </option>
              ))}
            </select>
          </label>
        </div>
      </header>

      {lang !== "en" && <ContentNotice status={meta?.languages.find((l) => l.code === lang)?.content ?? result?.language.content} />}

      <main className="mx-auto grid max-w-6xl gap-10 px-4 py-8 sm:px-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-14">
        <div className="lg:sticky lg:top-6 lg:self-start">
          {error != null && (
            <p role="alert" className="mb-4 rounded-md border border-red-800/40 bg-red-50 px-3 py-2 text-red-900">
              {errorText(lang, error)}
            </p>
          )}

          {editing || !base ? (
            <>
              <h1 className="text-[2.1rem] font-extrabold leading-[1.15] tracking-tight sm:text-[2.6rem]">
                {t("tagline")}
              </h1>
              <p className="mt-3 max-w-[46ch] text-lg text-ink-soft">
                {t("intro", { count: meta ? meta.scheme_count : "100+" })}
              </p>
              <div className="mt-7">
                {meta ? (
                  <ProfileForm meta={meta} initial={base} onSubmit={submit} busy={busy} />
                ) : error == null && <p className="text-ink-soft">{t("loading")}</p>}
              </div>
            </>
          ) : (
            <>
              <div className="flex items-start justify-between gap-3 border-b border-rule pb-4">
                <p className="text-ink-soft" data-testid="profile-summary">
                  {t("profile_summary", {
                    age: String(base.age), gender: opt("gender", String(base.gender)),
                    occupation: opt("occupation", String(base.occupation)),
                    category: opt("category", String(base.category)), area: opt("area", String(base.area)),
                    state: opt("state", String(base.state)), income: money(lang, Number(base.income)),
                  })}
                </p>
                <button className="shrink-0 font-medium underline underline-offset-4" onClick={() => setEditing(true)}>
                  {t("edit")}
                </button>
              </div>

              <div className="mt-6" aria-live="polite">
                {history.length > 0 && shown && (
                  <p className="mb-4">
                    {t("answered", { n: shown.answered })}{" "}
                    {gained > 0 ? <strong>{t("gained", { n: gained })}</strong> : t("no_new")}
                  </p>
                )}
                {shown && q ? (
                  <QuestionCard key={q.field + q.number} q={q} busy={busy}
                    onAnswer={(v) => base && run(base, [...history, { field: q.field, value: v }])} />
                ) : shown && (
                  <div className="rounded-lg border-2 border-stamp bg-white p-5">
                    <p className="text-xl font-bold">
                      {shown.counts.maybe === 0 ? t("all_decided_title") : t("no_more_title")}
                    </p>
                    <p className="mt-1 text-ink-soft">
                      {shown.counts.maybe === 0 ? t("all_decided_body") : t("no_more_body", { n: shown.counts.maybe })}
                    </p>
                  </div>
                )}
              </div>

              <div className="mt-4 flex gap-5">
                {history.length > 0 && (
                  <button className="font-medium underline underline-offset-4 disabled:opacity-50" disabled={busy}
                    onClick={() => base && run(base, history.slice(0, -1))}>
                    {t("undo")}
                  </button>
                )}
                <button className="font-medium text-ink-soft underline underline-offset-4" onClick={startOver}>
                  {t("start_over")}
                </button>
              </div>
            </>
          )}
        </div>

        <div className={busy && result ? "opacity-60 transition-opacity" : ""}>
          {shown && base && !editing ? (
            <Results result={shown} fresh={fresh}
              loadPlan={async () => (await explainPlan(base, history, lang)).markdown}
              planKey={JSON.stringify([shown.eligible.map((s) => s.id), lang])}
              gemini={!!meta?.gemini} />
          ) : result && base && !editing ? (
            <p className="text-ink-soft">{t("loading")}</p>
          ) : (
            <HowItWorks meta={meta} />
          )}
        </div>
      </main>

      <footer className="mx-auto max-w-6xl space-y-2 border-t border-rule px-4 py-6 text-sm text-ink-soft sm:px-6">
        <p>{t("footer")}</p>
        {lang !== "en" && <p>{t("footer_translation")}</p>}
      </footer>
    </div>
  );
}

function Results({ result, fresh, loadPlan, planKey, gemini }: {
  result: Result; fresh: Set<string>; loadPlan: () => Promise<string>; planKey: string; gemini: boolean;
}) {
  const { lang, t } = useI18n();
  const c = result.counts;
  return (
    <div>
      <h2 className="text-3xl font-extrabold tracking-tight">{t("results_title")}</h2>
      <p className="mt-1 text-lg text-ink-soft tabular">
        {t("results_counts", { eligible: c.eligible, maybe: c.maybe, not: c.not_eligible })}
      </p>
      {result.language.untranslated > 0 && result.language.content.status !== "none" && (
        <p className="mt-3 rounded-md bg-haldi-soft px-3 py-2 text-sm" data-testid="partial-notice">
          {t("partial_notice", { n: result.language.untranslated })}
        </p>
      )}

      {result.eligible.length > 0 ? (
        <ul className="mt-5 border-t-2 border-ink">
          {result.eligible.map((s) => <SchemeRow key={s.id} s={s} kind="eligible" fresh={fresh.has(s.id)} />)}
        </ul>
      ) : (
        <p className="mt-5 border-t-2 border-ink pt-4">{t("nothing_confirmed")}</p>
      )}

      {result.maybe.length > 0 && (
        <>
          <h3 className="mt-10 text-xl font-bold">{t("maybe_title")}</h3>
          <p className="text-ink-soft">{t("maybe_sub")}</p>
          <ul className="mt-3 border-t-2 border-haldi/60">
            {result.maybe.map((s) => <SchemeRow key={s.id} s={s} kind="maybe" fresh={false} />)}
          </ul>
        </>
      )}

      <Documents docs={result.documents} />

      {gemini && result.eligible.length > 0 && (
        <ActionPlan language={nativeName(lang)} load={loadPlan} stale={planKey} />
      )}

      <details className="mt-10 border-t border-rule pt-4">
        <summary className="cursor-pointer font-bold">{t("not_for_you", { n: c.not_eligible })}</summary>
        <ul className="mt-3 space-y-2">
          {result.not_eligible.map((s) => (
            <li key={s.id}>
              <span className="font-medium" lang={s.name === s.name_official ? "en" : undefined}>{s.name}</span>
              {s.name !== s.name_official && <span lang="en" className="text-sm text-ink-soft"> ({s.name_official})</span>}
              <span className="text-ink-soft"> — {s.reasons[0] ?? t("does_not_match")}</span>
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}

function HowItWorks({ meta }: { meta: Meta | null }) {
  const { lang, t, opt } = useI18n();
  const steps = [[t("how1_t"), t("how1_d")], [t("how2_t"), t("how2_d")], [t("how3_t"), t("how3_d")]];
  const states = meta?.states_with_schemes.map((s) => opt("state", s)) ?? [];
  const joined = states.length > 1
    ? `${states.slice(0, -1).join(", ")} ${t("list_and")} ${states[states.length - 1]}` : states.join("");
  return (
    <div className="lg:pt-3">
      <ol className="border-t-2 border-ink">
        {steps.map(([title, d], i) => (
          <li key={i} className="grid grid-cols-[2.5rem_1fr] border-b border-rule py-5">
            <span className="text-2xl font-extrabold text-stamp tabular">{i + 1}</span>
            <span>
              <span className="block text-lg font-bold">{title}</span>
              <span className="block text-ink-soft">{d}</span>
            </span>
          </li>
        ))}
      </ol>
      {meta && (
        <p className="mt-5 max-w-[60ch] text-ink-soft" lang={lang}>
          {t("coverage", { central: meta.central_count, states: joined })}
        </p>
      )}
    </div>
  );
}

/** Tells the user, before they read anything, whether scheme details are in their language. */
function ContentNotice({ status }: { status?: ContentStatus }) {
  const { lang, t } = useI18n();
  if (!status) return null;
  const language = nativeName(lang);
  const text = status.status === "full" ? t("content_full", { language })
    : status.status === "partial"
      ? t("content_partial", { language, done: status.schemes_translated, total: status.schemes_total })
      : t("content_none", { language });
  return (
    <div className="border-b border-rule bg-paper-deep">
      <p role="status" data-testid="content-status" data-status={status.status}
        className="mx-auto max-w-6xl px-4 py-2 text-sm sm:px-6">
        {text}
      </p>
    </div>
  );
}
