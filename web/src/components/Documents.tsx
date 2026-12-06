import { useState } from "react";
import type { Result } from "../api";
import { listNames, useI18n } from "../i18n";

export default function Documents({ docs }: { docs: Result["documents"] }) {
  const { lang, t } = useI18n();
  // keyed by the official (English) name so ticks survive a language switch
  const [have, setHave] = useState<Record<string, boolean>>({});
  if (docs.length === 0) return null;
  const ready = docs.filter((d) => have[d.name_official]).length;
  return (
    <section aria-labelledby="docs-h" className="mt-10">
      <h2 id="docs-h" className="text-2xl font-extrabold">{t("docs_title")}</h2>
      <p className="mt-1 text-ink-soft">{t("docs_sub", { ready, total: docs.length })}</p>
      <ul className="mt-3">
        {docs.map((d) => (
          <li key={d.name_official} className="border-b border-rule last:border-b-0">
            <label className="flex cursor-pointer items-start gap-3 py-2.5">
              <input type="checkbox" className="mt-1.5 size-4 accent-stamp" checked={!!have[d.name_official]}
                onChange={(e) => setHave({ ...have, [d.name_official]: e.target.checked })} />
              <span>
                <span lang={lang !== "en" && d.name === d.name_official ? "en" : undefined}
                  className={"block font-medium " + (have[d.name_official] ? "text-ink-soft line-through" : "")}>{d.name}</span>
                <span className="block text-sm text-ink-soft">{t("docs_for", { names: listNames(lang, d.for, 2) })}</span>
              </span>
            </label>
          </li>
        ))}
      </ul>
    </section>
  );
}
