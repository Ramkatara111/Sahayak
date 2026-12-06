import { useId, useState } from "react";
import type { Scheme } from "../api";
import { useI18n } from "../i18n";
import Stamp from "./Stamp";

const ICON = { pass: "✓", fail: "✗", unknown: "?" } as const;
const ICON_CLASS = { pass: "text-stamp", fail: "text-red-800", unknown: "text-haldi" } as const;

export default function SchemeRow({ s, kind, fresh }: { s: Scheme; kind: "eligible" | "maybe"; fresh: boolean }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [showOriginal, setShowOriginal] = useState(false);
  const id = useId();
  const o = showOriginal && s.original ? s.original : null;
  const renamed = s.name !== s.name_official;
  const sr = { pass: t("sr_pass"), fail: t("sr_fail"), unknown: t("sr_unknown") };

  return (
    <li className="border-b border-rule last:border-b-0" data-scheme={s.id}>
      <button
        className="grid w-full grid-cols-[1fr_auto] items-start gap-x-4 py-4 text-left sm:grid-cols-[7.5rem_1fr_auto]"
        aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}
      >
        <span className="col-span-2 text-sm text-ink-soft sm:col-span-1 sm:pt-0.5">{s.level_label}</span>
        <span>
          <span className="block font-bold leading-snug" lang={!renamed && s.original ? "en" : undefined}>{s.name}</span>
          {renamed && <span lang="en" className="block text-sm text-ink-soft">{s.name_official}</span>}
          <span className="mt-0.5 block text-ink-soft">{s.benefits}</span>
          {kind === "maybe" && s.missing && s.missing.length > 0 && (
            <span className="mt-1 block text-sm text-haldi">{t("depends_on", { fields: s.missing.join("; ") })}</span>
          )}
          {s.original && !s.translated && (
            <span className="mt-1 inline-block rounded border border-rule px-1.5 text-xs text-ink-soft">{t("not_translated")}</span>
          )}
        </span>
        <span className="pt-1">
          {kind === "eligible" ? <Stamp fresh={fresh} /> : (
            <span className="inline-block rounded-[3px] border-2 border-dashed border-haldi px-2 py-0.5 text-sm font-bold text-haldi">
              {t("badge_maybe")}
            </span>
          )}
        </span>
      </button>

      {open && (
        <div id={id} className="mb-5 space-y-3 sm:ml-[8.5rem]">
          {s.original && (
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-ink-soft">
              {s.translated && <span>{t("unofficial")}</span>}
              <button className="font-medium text-ink underline underline-offset-4" aria-pressed={showOriginal}
                onClick={() => setShowOriginal(!showOriginal)}>
                {showOriginal ? t("hide_original") : t("show_original")}
              </button>
            </p>
          )}
          <div lang={o ? "en" : undefined} className="space-y-3">
            {o && <p className="font-bold">{o.name}</p>}
            <p>{o ? o.description : s.description}</p>
            {o && <p className="text-ink-soft">{o.benefits}</p>}
            <ul className="space-y-1">
              {s.checks.map((c, i) => (
                <li key={i} className="flex gap-2">
                  <span aria-hidden className={"w-4 font-bold " + ICON_CLASS[c.status]}>{ICON[c.status]}</span>
                  <span><span className="sr-only">{sr[c.status]} </span>{o ? o.checks[i] : c.detail}</span>
                </li>
              ))}
            </ul>
            {(o ? o.notes : s.notes) && (
              <p className="rounded-md bg-haldi-soft px-3 py-2">
                <span className="font-bold">{t("check_before")} </span>{o ? o.notes : s.notes}
              </p>
            )}
            <p className="text-sm text-ink-soft">
              {o ? o.department : s.department}.{" "}
              {s.source_checked ? t("source_checked") : t("source_unchecked")}
            </p>
          </div>
          <div className="flex flex-wrap gap-4">
            <a href={s.apply_url} target="_blank" rel="noreferrer" className="font-bold text-stamp underline underline-offset-4">{t("apply")}</a>
            <a href={s.source_url} target="_blank" rel="noreferrer" className="text-ink-soft underline underline-offset-4">{t("source_link")}</a>
          </div>
        </div>
      )}
    </li>
  );
}
