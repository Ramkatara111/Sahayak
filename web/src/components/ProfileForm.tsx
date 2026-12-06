import { useState } from "react";
import type { Meta, Profile } from "../api";
import { money, useI18n } from "../i18n";
import CertificateUpload from "./CertificateUpload";

const PREFER_NOT = "";

interface Props {
  meta: Meta;
  initial: Profile | null;
  onSubmit: (p: Profile) => void;
  busy: boolean;
}

const field = "block w-full rounded-md border border-rule bg-white px-3 py-2.5 text-base text-ink " +
  "focus:border-stamp focus:outline-none focus:ring-2 focus:ring-stamp/30";

function Label({ htmlFor, children, hint }: { htmlFor: string; children: string; hint?: string }) {
  return (
    <label htmlFor={htmlFor} className="mb-1 block font-medium">
      {children}
      {hint && <span className="ml-1 font-normal text-ink-soft">{hint}</span>}
    </label>
  );
}

export default function ProfileForm({ meta, initial, onSubmit, busy }: Props) {
  const { lang, t, opt } = useI18n();
  const o = meta.options;
  const [p, setP] = useState<Profile>(initial ?? {
    age: 30, gender: "Female", occupation: "Homemaker", income: 100000, category: "General",
    state: "Uttar Pradesh", area: "Rural", marital_status: PREFER_NOT, study_level: "Not studying",
  });
  const [filled, setFilled] = useState<string[]>([]);
  const set = (k: string, v: string | number) => setP((prev) => ({ ...prev, [k]: v }));
  const income = Number(p.income) || 0;
  // values sent to the server stay the English engine values; only the visible label changes
  const choices = (f: string) => o[f].map((v) => <option key={v} value={v}>{opt(f, v)}</option>);
  const fieldName: Record<string, string> = {
    age: t("f_age"), income: t("f_income"), category: t("f_category"), state: t("f_state"), gender: t("f_gender"),
  };

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit({ ...p, age: Number(p.age), income, marital_status: p.marital_status || null });
      }}
      className="space-y-5"
    >
      <div className="grid grid-cols-2 gap-x-4 gap-y-5">
        <div>
          <Label htmlFor="age">{t("f_age")}</Label>
          <input id="age" type="number" inputMode="numeric" min={0} max={120} required
            className={field + " tabular"} value={p.age ?? ""}
            onChange={(e) => set("age", e.target.value === "" ? "" : Number(e.target.value))} />
        </div>
        <div>
          <Label htmlFor="gender">{t("f_gender")}</Label>
          <select id="gender" className={field} value={String(p.gender)} onChange={(e) => set("gender", e.target.value)}>
            {choices("gender")}
          </select>
        </div>

        <div className="col-span-2">
          <Label htmlFor="occupation">{t("f_occupation")}</Label>
          <select id="occupation" className={field} value={String(p.occupation)} onChange={(e) => set("occupation", e.target.value)}>
            {choices("occupation")}
          </select>
        </div>

        <div className="col-span-2">
          <Label htmlFor="income" hint={t("f_income_hint")}>{t("f_income")}</Label>
          <div className="flex items-center gap-3">
            <input id="income" type="number" inputMode="numeric" min={0} step={1000} required
              className={field + " tabular"} value={p.income ?? ""}
              onChange={(e) => set("income", e.target.value === "" ? "" : Number(e.target.value))} />
            <span className="w-32 shrink-0 text-ink-soft tabular" aria-live="polite">{money(lang, income)}</span>
          </div>
        </div>

        <div className="col-span-2 sm:col-span-1">
          <Label htmlFor="state">{t("f_state")}</Label>
          <select id="state" className={field} value={String(p.state)} onChange={(e) => set("state", e.target.value)}>
            {choices("state")}
          </select>
        </div>
        <fieldset className="col-span-2 sm:col-span-1">
          <legend className="mb-1 font-medium">{t("f_area")}</legend>
          <div className="flex rounded-md border border-rule bg-white p-1">
            {o.area.map((a) => (
              <label key={a} className={"flex-1 cursor-pointer rounded px-2 py-1.5 text-center " +
                (p.area === a ? "bg-ink text-paper" : "text-ink hover:bg-paper-deep")}>
                <input type="radio" name="area" value={a} checked={p.area === a}
                  onChange={() => set("area", a)} className="sr-only" />
                {opt("area", a)}
              </label>
            ))}
          </div>
        </fieldset>

        <div>
          <Label htmlFor="category">{t("f_category")}</Label>
          <select id="category" className={field} value={String(p.category)} onChange={(e) => set("category", e.target.value)}>
            {choices("category")}
          </select>
        </div>
        <div>
          <Label htmlFor="marital">{t("f_marital")}</Label>
          <select id="marital" className={field} value={String(p.marital_status ?? PREFER_NOT)}
            onChange={(e) => set("marital_status", e.target.value)}>
            <option value={PREFER_NOT}>{t("f_prefer_not")}</option>
            {choices("marital_status")}
          </select>
        </div>

        <div className="col-span-2">
          <Label htmlFor="study">{t("f_study")}</Label>
          <select id="study" className={field} value={String(p.study_level)} onChange={(e) => set("study_level", e.target.value)}>
            {choices("study_level")}
          </select>
        </div>
      </div>

      {meta.gemini && (
        <CertificateUpload
          onFields={(f) => { setP((prev) => ({ ...prev, ...f })); setFilled(Object.keys(f)); }}
        />
      )}
      {filled.length > 0 && (
        <p className="text-sm text-stamp" role="status">
          {t("cert_filled", { fields: filled.map((f) => fieldName[f] ?? f).join(", ") })}
        </p>
      )}

      <button type="submit" disabled={busy}
        className="w-full rounded-md bg-stamp px-5 py-3 text-lg font-bold text-white hover:bg-stamp/90 disabled:opacity-60">
        {busy ? t("submitting") : t("submit")}
      </button>
    </form>
  );
}
