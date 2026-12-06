import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import SchemeRow from "./components/SchemeRow";
import type { Scheme } from "./api";
import { ApiError } from "./api";
import { errorText } from "./errors";
import { I18nProvider, LANGS, isLoaded, listNames, loadLocale, money, optionLabel, translate, type Key, type Lang } from "./i18n";
import en from "./locales/en.json";
import fixtures from "./test/fixtures.json";

const CODES = LANGS.map((l) => l.code) as Lang[];
const NON_EN = CODES.filter((c) => c !== "en");
const placeholders = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
const modules = import.meta.glob("./locales/*.json", { eager: true }) as Record<string, { default: { ui: Record<string, string>; options: Record<string, Record<string, string>> } }>;
const locale = (c: string) => modules[`./locales/${c}.json`].default;
const SCRIPT: Record<string, RegExp> = {
  hi: /[ऀ-ॿ]/, mr: /[ऀ-ॿ]/, bn: /[ঀ-৿]/, pa: /[਀-੿]/,
  gu: /[઀-૿]/, ta: /[஀-௿]/, te: /[ఀ-౿]/, kn: /[ಀ-೿]/, ml: /[ഀ-ൿ]/,
};

beforeAll(async () => { await Promise.all(CODES.map(loadLocale)); });

describe("dictionaries", () => {
  it("loads every language", () => { for (const c of CODES) expect(isLoaded(c), c).toBe(true); });

  const keys = Object.keys(en.ui);                       // every key, singular forms included

  it.each(NON_EN)("%s has every UI key with the same placeholders, in its own script", (c) => {
    const ui = locale(c).ui;
    for (const k of keys) {
      expect(ui[k], `${c}.${k}`).toBeTruthy();
      expect(placeholders(ui[k]), `${c}.${k}`).toEqual(placeholders((en.ui as Record<string, string>)[k]));
      expect(SCRIPT[c].test(ui[k]), `${c}.${k} is not in the ${c} script: ${ui[k]}`).toBe(true);
    }
  });

  it.each(NON_EN)("%s has a label for every form option, in its own script", (c) => {
    for (const [field, values] of Object.entries(en.options)) {
      for (const v of Object.keys(values)) {
        const label = optionLabel(c, field, v);
        expect(label, `${c} ${field}=${v}`).toBeTruthy();
        // abbreviations (OBC, SC, ST) and English-named categories may legitimately stay Latin
        if (!/^[A-Z]{2,4}$/.test(v)) expect(SCRIPT[c].test(label), `${c} ${field}=${v}: ${label}`).toBe(true);
      }
    }
  });

  it("falls back to English for a missing key and keeps unknown placeholders", () => {
    expect(translate("hi", "nope" as Key)).toBe("nope");
    expect(translate("ta", "q_number", {})).toContain("{n}");
    expect(optionLabel("hi", "state", "Atlantis")).toBe("Atlantis");
  });

  it.each(CODES)("%s has its own singular and plural sentences (never English)", (c) => {
    for (const k of ["answered", "gained", "no_more_body", "settles"] as Key[]) {
      const one = translate(c, k, { n: 1, names: "X" });
      const many = translate(c, k, { n: 3, names: "X" });
      expect(one).toBe((locale(c).ui[`${k}_one`]).replace("{names}", "X"));
      expect(many).toContain("3");
      if (c !== "en") {
        expect(SCRIPT[c].test(one), `${c}.${k}_one`).toBe(true);
        expect(one).not.toBe(translate("en", k, { n: 1, names: "X" }));
      }
    }
    expect(translate("en", "answered", { n: 1 })).toBe("You've answered 1 question.");
  });

  it("frontend and backend list the same 10 languages", () => {
    const backend = (fixtures.meta.languages as { code: string; native: string; name: string }[]);
    expect(LANGS.map((l) => [l.code, l.name, l.native])).toEqual(backend.map((l) => [l.code, l.name, l.native]));
    expect(Object.keys(modules).sort()).toEqual(CODES.map((c) => `./locales/${c}.json`).sort());
  });

  it.each(CODES)("money keeps Western digits and the ₹ sign in %s", (c) => {
    expect(money(c, 90000)).toBe("₹90,000");
    expect(money(c, 250000)).toBe(`₹2.5 ${translate(c, "lakh")}`);
    expect(money(c, 25000000)).toBe(`₹2.5 ${translate(c, "crore")}`);
  });

  it("joins names in the selected language", () => {
    expect(listNames("hi", ["A", "B"])).toBe("A और B");
    expect(listNames("en", ["A", "B", "C", "D"])).toBe("A, B and 2 more");
  });

  it.each(CODES)("shows API errors in %s from their code, not the English server message", (c) => {
    const msg = errorText(c, new ApiError("rate_limited", "Too many requests.", 429));
    expect(msg).toBe(translate(c, "err_rate_limited"));
    expect(errorText(c, new ApiError("missing_field", "'age' is required", 422))).toBe(translate(c, "err_bad_input"));
  });
});

// ------------------------------------------------------------------ the app, with a fake API
type Call = { path: string; language?: string };
let calls: Call[];

function fakeFetch(fail = false) {
  return vi.fn(async (path: string, init?: RequestInit) => {
    const body = init?.body ? JSON.parse(String(init.body)) : {};
    calls.push({ path, language: body.language });
    if (fail) return new Response(JSON.stringify({ detail: { code: "rate_limited", message: "x" } }), { status: 429 });
    if (path.startsWith("/api/meta")) return Response.json(fixtures.meta);
    const data = (fixtures.evaluate as Record<string, unknown>)[body.language] ?? fixtures.evaluate.en;
    return Response.json(data);
  });
}

async function submitForm() {
  await screen.findByRole("button", { name: /find my schemes|मेरी योजनाएँ खोजें/i });
  fireEvent.submit(document.querySelector("form")!);
}

const select = () => screen.getByTestId("language") as HTMLSelectElement;
const change = (c: string) => act(() => { fireEvent.change(select(), { target: { value: c } }); });

beforeEach(() => {
  calls = [];
  localStorage.clear();
  vi.stubGlobal("fetch", fakeFetch());
  window.scrollTo = vi.fn() as never;
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("switching language", () => {
  it("defaults to English and lists every language by its own name", async () => {
    render(<I18nProvider><App /></I18nProvider>);
    expect(select().value).toBe("en");
    expect([...select().options].map((o) => o.value)).toEqual(CODES);
    expect(select().options[1].textContent).toBe("हिन्दी (Hindi)");
    expect(document.documentElement.lang).toBe("en");
  });

  it("English → Hindi → English switches the interface and the results, and every request carries the language", async () => {
    render(<I18nProvider><App /></I18nProvider>);
    await submitForm();
    await screen.findByText("Your schemes");
    expect(screen.getByText("PM-KISAN")).toBeTruthy();

    change("hi");
    await screen.findByText("आपकी योजनाएँ");
    expect(document.documentElement.lang).toBe("hi");
    expect(screen.getByText("प्रधानमंत्री किसान सम्मान निधि")).toBeTruthy();   // translated name …
    expect(screen.getAllByText("PM-KISAN").length).toBeGreaterThan(0);        // … official name kept
    expect(screen.getByTestId("profile-summary").textContent).toContain("गृहिणी");
    expect(screen.getByRole("heading", { level: 2, name: /क्या आपको कोई दिव्यांगता है/ })).toBeTruthy();
    expect(localStorage.getItem("sahayak.lang")).toBe("hi");

    change("en");
    await screen.findByText("Your schemes");
    expect(screen.queryByText("आपकी योजनाएँ")).toBeNull();
    expect(screen.queryByText("प्रधानमंत्री किसान सम्मान निधि")).toBeNull();

    const langs = calls.filter((c) => c.path === "/api/evaluate").map((c) => c.language);
    expect(langs).toEqual(["en", "hi", "en"]);
  });

  it("Tamil → Bengali switches between two non-English languages", async () => {
    localStorage.setItem("sahayak.lang", "ta");
    render(<I18nProvider><App /></I18nProvider>);
    expect(select().value).toBe("ta");
    await screen.findByText(translate("ta", "tagline"));
    fireEvent.submit(document.querySelector("form")!);
    await screen.findByText(translate("ta", "results_title"));
    // Tamil scheme content is not translated yet: English is shown, and the user is told so
    expect(screen.getByTestId("content-status").textContent).toBe(translate("ta", "content_none", { language: "தமிழ்" }));
    expect(screen.queryByTestId("partial-notice")).toBeNull();                 // no duplicate notice
    expect(screen.getAllByText(translate("ta", "not_translated")).length).toBeGreaterThan(0);

    change("bn");
    await screen.findByText(translate("bn", "results_title"));
    expect(screen.queryByText(translate("ta", "results_title"))).toBeNull();
    expect(calls.filter((c) => c.path === "/api/evaluate").map((c) => c.language)).toEqual(["ta", "bn"]);
  });

  it("shows the English original on request", async () => {
    localStorage.setItem("sahayak.lang", "hi");
    render(<I18nProvider><App /></I18nProvider>);
    fireEvent.submit(await screen.findByRole("button", { name: "मेरी योजनाएँ खोजें" }).then((b) => b.closest("form")!));
    fireEvent.click(await screen.findByText("प्रधानमंत्री किसान सम्मान निधि"));
    expect(screen.getByText("अनौपचारिक अनुवाद")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "अंग्रेज़ी मूल दिखाएँ" }));
    const en = [...fixtures.evaluate.en.eligible, ...fixtures.evaluate.en.maybe].find((s) => s.id === "pm-kisan")!;
    expect(screen.getByText(en.description)).toBeTruthy();
  });

  it("stored garbage or blocked storage falls back to English", () => {
    localStorage.setItem("sahayak.lang", "xx");
    render(<I18nProvider><App /></I18nProvider>);
    expect(select().value).toBe("en");
    cleanup();
    const spy = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked"); });
    render(<I18nProvider><App /></I18nProvider>);
    expect(select().value).toBe("en");
    spy.mockRestore();
  });

  it("server errors are shown in the selected language", async () => {
    vi.stubGlobal("fetch", fakeFetch(true));
    localStorage.setItem("sahayak.lang", "kn");
    render(<I18nProvider><App /></I18nProvider>);
    await waitFor(() => expect(screen.getByRole("alert").textContent).toBe(translate("kn", "err_rate_limited")));
    change("ml");
    expect(screen.getByRole("alert").textContent).toBe(translate("ml", "err_rate_limited"));
  });
});

describe("content availability", () => {
  it("says Hindi scheme details are translated", async () => {
    localStorage.setItem("sahayak.lang", "hi");
    render(<I18nProvider><App /></I18nProvider>);
    const st = await screen.findByTestId("content-status");
    expect(st.dataset.status).toBe("full");
    expect(st.textContent).toBe(translate("hi", "content_full", { language: "हिन्दी" }));
  });

  it.each(["ta", "bn", "te", "mr", "gu", "kn", "ml", "pa"] as Lang[])("says %s scheme details are still in English", async (c) => {
    localStorage.setItem("sahayak.lang", c);
    render(<I18nProvider><App /></I18nProvider>);
    const st = await screen.findByTestId("content-status");
    expect(st.dataset.status).toBe("none");
    expect(SCRIPT[c].test(st.textContent ?? "")).toBe(true);
  });

  it("shows no banner in English and updates it on switching", async () => {
    render(<I18nProvider><App /></I18nProvider>);
    await screen.findByText("Find my schemes");
    expect(screen.queryByTestId("content-status")).toBeNull();
    change("ta");
    expect((await screen.findByTestId("content-status")).dataset.status).toBe("none");
    change("hi");
    await waitFor(() => expect(screen.getByTestId("content-status").dataset.status).toBe("full"));
  });
});

describe("English original toggle", () => {
  const all = fixtures.all_hi as unknown as Scheme[];

  it("covers all 104 Hindi schemes", () => { expect(all.length).toBe(104); });

  it.each(all.map((s) => [s.id, s] as const))("%s: shows the English original and back, verdict unchanged", (_id, s) => {
    const fetchSpy = vi.fn(); vi.stubGlobal("fetch", fetchSpy);
    const kind = s.checks.some((c) => c.status === "unknown") ? "maybe" : "eligible";
    render(<I18nProvider initial="hi"><ul><SchemeRow s={s} kind={kind} fresh={false} /></ul></I18nProvider>);
    const row = document.querySelector(`[data-scheme="${s.id}"]`)!;
    const badge = () => row.querySelector(".stamp, .border-dashed")?.textContent;
    const before = badge();
    fireEvent.click(row.querySelector("button")!);
    expect(screen.getByText(s.description)).toBeTruthy();                       // Hindi first
    fireEvent.click(screen.getByRole("button", { name: "अंग्रेज़ी मूल दिखाएँ" }));
    const o = s.original!;
    expect(screen.getAllByText(o.description).length).toBeGreaterThan(0);
    o.checks.forEach((c) => expect(screen.getAllByText(c).length).toBeGreaterThan(0));
    if (o.notes) expect(screen.getAllByText(o.notes).length).toBeGreaterThan(0);
    expect(row.querySelector("[lang=en]")).toBeTruthy();                         // marked as English
    expect(row.querySelector("a")!.getAttribute("href")).toBe(s.apply_url); // link untouched
    fireEvent.click(screen.getByRole("button", { name: "अंग्रेज़ी मूल छिपाएँ" }));
    expect(screen.getByText(s.description)).toBeTruthy();
    expect(badge()).toBe(before);                                                // verdict unchanged
    expect(fetchSpy).not.toHaveBeenCalled();                                      // purely local
  });
});
