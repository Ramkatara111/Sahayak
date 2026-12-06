import { useRef, useState } from "react";
import { ApiError, readCertificate, type Profile } from "../api";
import { errorText } from "../errors";
import { useI18n } from "../i18n";

export default function CertificateUpload({ onFields }: { onFields: (f: Profile) => void }) {
  const { lang, t } = useI18n();
  const input = useRef<HTMLInputElement>(null);
  const [state, setState] = useState<"idle" | "reading" | "error">("idle");
  const [error, setError] = useState<unknown>(null);

  async function pick(file: File | undefined) {
    if (!file) return;
    setState("reading");
    try {
      const { fields } = await readCertificate(file);
      if (Object.keys(fields).length === 0) throw new ApiError("empty", "nothing read");
      onFields(fields);
      setState("idle");
    } catch (e) {
      setError(e);
      setState("error");
    } finally {
      if (input.current) input.current.value = "";
    }
  }
  const message = error instanceof ApiError && error.code === "empty" ? t("cert_none") : errorText(lang, error);

  return (
    <div className="rounded-md border border-dashed border-rule p-4">
      <p className="font-medium">{t("cert_title")}</p>
      <p className="mt-1 text-sm text-ink-soft">{t("cert_body")}</p>
      <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" className="sr-only"
        id="cert" onChange={(e) => pick(e.target.files?.[0])} />
      <label htmlFor="cert"
        className="mt-3 inline-block cursor-pointer rounded-md border border-ink px-3 py-1.5 font-medium hover:bg-paper-deep">
        {state === "reading" ? t("cert_reading") : t("cert_upload")}
      </label>
      {state === "error" && <p className="mt-2 text-sm text-red-800" role="alert">{message}</p>}
    </div>
  );
}
