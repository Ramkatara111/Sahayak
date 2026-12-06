export type Status = "pass" | "fail" | "unknown";

export interface Check { status: Status; detail: string }

/** The English source text, sent with every non-English result for "Show English original". */
export interface Original {
  name: string; department: string; description: string; benefits: string;
  documents: string[]; notes: string; checks: string[];
}

export interface Scheme {
  id: string; name: string; name_official: string; level: string; level_label: string;
  department: string; description: string; benefits: string; documents: string[];
  apply_url: string; source_url: string; notes: string; source_checked: boolean;
  checks: Check[]; missing?: string[]; translated: boolean; original?: Original;
}

export interface Question {
  field: string; kind: "yes_no" | "choice" | "number"; number: number; text: string;
  help: string | null; link: string | null; options: { value: string; label: string }[];
  decides: string[]; min?: number; max?: number; step?: number; unit?: string | null;
  no_label: string | null; no_value: number | null;
}

export interface NotEligible {
  id: string; name: string; name_official: string; level: string; level_label: string;
  reasons: string[]; translated: boolean;
}

export interface ContentStatus { status: "full" | "partial" | "none"; schemes_translated: number; schemes_total: number }

export interface Result {
  language: { code: string; requested: string; untranslated: number; unofficial: boolean; content: ContentStatus };
  counts: { eligible: number; maybe: number; not_eligible: number };
  eligible: Scheme[];
  maybe: Scheme[];
  not_eligible: NotEligible[];
  question: Question | null;
  answered: number;
  documents: { name: string; name_official: string; for: string[] }[];
  semantic_ranking: boolean;
}

export interface Meta {
  options: Record<string, string[]>; scheme_count: number; central_count: number;
  languages: { code: string; name: string; native: string; content: ContentStatus }[];
  states_with_schemes: string[]; gemini: boolean;
}

export type Profile = Record<string, string | number | null>;
export interface Answer { field: string; value: boolean | number | string | null }

/** Errors carry a code so the interface can show the message in the user's language. */
export class ApiError extends Error {
  constructor(public code: string, message: string, public status = 0) { super(message); }
}

const BASE = import.meta.env.VITE_API_URL ?? "";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path, init);
  } catch {
    throw new ApiError("network", "Can't reach the server.");
  }
  if (!res.ok) {
    let code = res.status === 422 ? "bad_input" : "server";
    let msg = `The server returned an error (${res.status}).`;
    try {
      const j = await res.json();
      if (j?.detail && typeof j.detail === "object" && typeof j.detail.code === "string") {
        code = j.detail.code; msg = j.detail.message ?? msg;
      } else if (typeof j?.detail === "string") {
        msg = j.detail;
      }
    } catch { /* keep defaults */ }
    throw new ApiError(code, msg, res.status);
  }
  return res.json();
}

const json = (body: unknown): RequestInit => ({
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

export const getMeta = () => call<Meta>("/api/meta");
export const evaluate = (profile: Profile, history: Answer[], language: string) =>
  call<Result>("/api/evaluate", json({ profile, history, language }));
export const explainPlan = (profile: Profile, history: Answer[], language: string) =>
  call<{ markdown: string; language: string }>("/api/explain", json({ profile, history, language }));
export const readCertificate = (file: File) => {
  const body = new FormData();
  body.append("file", file);
  return call<{ fields: Profile }>("/api/extract-certificate", { method: "POST", body });
};
