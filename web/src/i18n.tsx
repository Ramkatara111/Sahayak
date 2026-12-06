/* Localisation for the interface.
 *
 * - UI text and option labels come from bundled dictionaries (src/locales/*.json), so switching
 *   language is instant and never calls Gemini.
 * - Option labels are copied from the backend's locales/ by scripts/sync_web_locales.py; the
 *   engine always receives the English values, only the displayed label changes.
 * - Anything missing in a language falls back to English; nothing here throws.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import en from "./locales/en.json";

export const LANGS = [
  { code: "en", name: "English", native: "English" },
  { code: "hi", name: "Hindi", native: "हिन्दी" },
  { code: "bn", name: "Bengali", native: "বাংলা" },
  { code: "ta", name: "Tamil", native: "தமிழ்" },
  { code: "te", name: "Telugu", native: "తెలుగు" },
  { code: "mr", name: "Marathi", native: "मराठी" },
  { code: "gu", name: "Gujarati", native: "ગુજરાતી" },
  { code: "kn", name: "Kannada", native: "ಕನ್ನಡ" },
  { code: "ml", name: "Malayalam", native: "മലയാളം" },
  { code: "pa", name: "Punjabi", native: "ਪੰਜਾਬੀ" },
] as const;

export type Lang = (typeof LANGS)[number]["code"];
export type Key = keyof typeof en.ui;
type Vars = Record<string, string | number>;
interface Locale { ui: Partial<Record<string, string>>; options?: Record<string, Record<string, string>> }

// English ships in the main bundle; other languages are separate small files, loaded before the
// first paint for the saved language and prefetched in the background, so switching is instant.
const LOCALES: Partial<Record<Lang, Locale>> = { en };
const LOADERS = import.meta.glob<{ default: Locale }>(["./locales/*.json", "!./locales/en.json"]);
const STORAGE_KEY = "sahayak.lang";

export const isLang = (x: unknown): x is Lang => LANGS.some((l) => l.code === x);
export const isLoaded = (l: Lang) => !!LOCALES[l];

/** Load a language's dictionary. Never rejects: on failure the app keeps showing English. */
export async function loadLocale(l: Lang): Promise<boolean> {
  if (LOCALES[l]) return true;
  const load = LOADERS[`./locales/${l}.json`];
  if (!load) return false;
  try {
    LOCALES[l] = (await load()).default;
    return true;
  } catch {
    return false;
  }
}

export function prefetchAll() {
  const go = () => LANGS.forEach((l) => { void loadLocale(l.code); });
  const idle = (window as unknown as { requestIdleCallback?: (cb: () => void) => void }).requestIdleCallback;
  if (idle) idle(go); else setTimeout(go, 1500);
}

export function translate(lang: Lang, key: Key, vars: Vars = {}): string {
  const dict = LOCALES[lang]?.ui ?? {};
  const base = en.ui as Record<string, string>;
  let s: string | undefined;
  if (vars.n === 1) s = dict[`${key}_one`] ?? (lang === "en" ? base[`${key}_one`] : undefined);
  s = s ?? dict[key] ?? base[key] ?? key;
  return s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
}

export function optionLabel(lang: Lang, field: string, value: string): string {
  return LOCALES[lang]?.options?.[field]?.[value] ?? en.options?.[field as keyof typeof en.options]?.[value as never] ?? value;
}

export function levelLabel(lang: Lang, level: string): string {
  return level === "Central" ? optionLabel(lang, "levels", "Central") : optionLabel(lang, "state", level);
}

/** ₹ amounts: Western digits with Indian grouping in every language; lakh/crore words localised. */
export function money(lang: Lang, n: number): string {
  if (n >= 10000000) return `₹${+(n / 10000000).toFixed(2)} ${translate(lang, "crore")}`;
  if (n >= 100000) return `₹${+(n / 100000).toFixed(2)} ${translate(lang, "lakh")}`;
  return `₹${n.toLocaleString("en-IN")}`;
}

export function listNames(lang: Lang, names: string[], max = 2): string {
  if (names.length <= max) return names.join(` ${translate(lang, "list_and")} `);
  return translate(lang, "list_more", { names: names.slice(0, max).join(", "), n: names.length - max });
}

export function nativeName(lang: Lang): string {
  return LANGS.find((l) => l.code === lang)?.native ?? "English";
}

export function readStored(): Lang {
  try {
    const v = window.localStorage.getItem(STORAGE_KEY);
    return isLang(v) ? v : "en";
  } catch {
    return "en";                         // private mode / storage blocked
  }
}

interface Ctx {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (key: Key, vars?: Vars) => string;
  opt: (field: string, value: string) => string;
}

const I18n = createContext<Ctx>({
  lang: "en", setLang: () => {}, t: (k, v) => translate("en", k, v), opt: (f, v) => optionLabel("en", f, v),
});

export function I18nProvider({ children, initial }: { children: ReactNode; initial?: Lang }) {
  const [lang, setLangState] = useState<Lang>(() => {
    const l = initial ?? readStored();
    return isLoaded(l) ? l : "en";       // main.tsx loads the saved language before rendering
  });

  useEffect(() => {
    document.documentElement.lang = lang;
    try { window.localStorage.setItem(STORAGE_KEY, lang); } catch { /* storage blocked: still works */ }
  }, [lang]);

  const setLang = useCallback((l: Lang) => {
    const next = isLang(l) ? l : "en";
    if (isLoaded(next)) setLangState(next);
    else void loadLocale(next).then((ok) => setLangState(ok ? next : "en"));
  }, []);
  const value = useMemo<Ctx>(() => ({
    lang, setLang,
    t: (k, v) => translate(lang, k, v),
    opt: (f, v) => optionLabel(lang, f, v),
  }), [lang, setLang]);
  return <I18n.Provider value={value}>{children}</I18n.Provider>;
}

export const useI18n = () => useContext(I18n);
