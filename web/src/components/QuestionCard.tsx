import { useEffect, useRef, useState } from "react";
import type { Question } from "../api";
import { listNames, useI18n } from "../i18n";

interface Props {
  q: Question;
  busy: boolean;
  onAnswer: (value: boolean | number | string | null) => void;
}

const btn = "rounded-md px-5 py-2.5 text-base font-bold disabled:opacity-50";

export default function QuestionCard({ q, busy, onAnswer }: Props) {
  const { lang, t } = useI18n();
  const blankStart = q.no_label !== null;            // "No disability" button + empty box
  const [num, setNum] = useState<number | "">(blankStart ? "" : (q.min ?? 0));
  const [choice, setChoice] = useState<string>(q.options[0]?.value ?? "");
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {                       // new question: reset inputs, move focus for screen readers
    setNum(q.no_label !== null ? "" : (q.min ?? 0));
    setChoice(q.options[0]?.value ?? "");
    heading.current?.focus({ preventScroll: true });
  }, [q.field, q.min, q.options, q.no_label]);

  return (
    <section aria-labelledby="q-text" data-field={q.field} className="rounded-lg border-2 border-ink bg-white p-5 sm:p-6">
      <p className="text-ink-soft">{t("q_number", { n: q.number })}</p>
      <h2 id="q-text" ref={heading} tabIndex={-1} className="mt-1 text-xl font-bold leading-snug sm:text-2xl">
        {q.text}
      </h2>
      {q.help && (
        <p className="mt-2 text-ink-soft">
          {q.help}{" "}
          {q.link && <a href={q.link} target="_blank" rel="noreferrer" className="text-stamp underline">{t("q_open_site")}</a>}
        </p>
      )}

      <div className="mt-5">
        {q.kind === "yes_no" && (
          <div className="flex flex-wrap gap-3">
            <button className={btn + " bg-ink text-paper hover:bg-ink/90"} disabled={busy} onClick={() => onAnswer(true)}>{t("yes")}</button>
            <button className={btn + " border-2 border-ink text-ink hover:bg-paper-deep"} disabled={busy} onClick={() => onAnswer(false)}>{t("no")}</button>
          </div>
        )}

        {q.kind === "number" && (
          <form className="flex flex-wrap items-center gap-3" onSubmit={(e) => { e.preventDefault(); if (num !== "") onAnswer(num); }}>
            {q.no_label && q.no_value !== null && (
              <button type="button" className={btn + " w-full border-2 border-ink text-ink hover:bg-paper-deep sm:w-auto"}
                disabled={busy} onClick={() => onAnswer(q.no_value)}>{q.no_label}</button>
            )}
            {q.no_label && <span className="text-ink-soft">{t("or")}</span>}
            <label className="sr-only" htmlFor="q-num">{q.text}</label>
            <input id="q-num" type="number" inputMode="decimal" className="w-32 rounded-md border border-rule px-3 py-2.5 text-lg tabular focus:border-stamp focus:outline-none"
              min={q.min} max={q.max} step={q.step} value={num} required placeholder={blankStart ? "40" : undefined}
              onChange={(e) => setNum(e.target.value === "" ? "" : Number(e.target.value))} />
            {q.unit && <span className="text-ink-soft">{q.unit}</span>}
            <button type="submit" className={btn + " bg-ink text-paper hover:bg-ink/90"} disabled={busy}>{t("save_answer")}</button>
          </form>
        )}

        {q.kind === "choice" && (
          <form onSubmit={(e) => { e.preventDefault(); onAnswer(choice); }}>
            <fieldset className="grid gap-2 sm:grid-cols-2">
              <legend className="sr-only">{q.text}</legend>
              {q.options.map((o) => (
                <label key={o.value} className={"flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 " +
                  (choice === o.value ? "border-ink bg-paper-deep" : "border-rule")}>
                  <input type="radio" name="choice" value={o.value} checked={choice === o.value}
                    onChange={() => setChoice(o.value)} className="accent-stamp" />
                  {o.label}
                </label>
              ))}
            </fieldset>
            <button type="submit" className={btn + " mt-4 bg-ink text-paper hover:bg-ink/90"} disabled={busy}>{t("save_answer")}</button>
          </form>
        )}
      </div>

      <div className="mt-4 flex flex-wrap items-baseline justify-between gap-2 border-t border-rule pt-3">
        <button className="font-medium text-ink-soft underline decoration-rule underline-offset-4 hover:text-ink"
          disabled={busy} onClick={() => onAnswer(null)}>
          {t("dont_know")}
        </button>
        <p className="text-sm text-ink-soft">
          {t("settles", { n: q.decides.length, names: listNames(lang, q.decides) })}
        </p>
      </div>
    </section>
  );
}
