import { useI18n } from "../i18n";

export default function Stamp({ fresh }: { fresh: boolean }) {
  const { t } = useI18n();
  return (
    <span
      className={"stamp inline-block select-none whitespace-nowrap rounded-[3px] border-2 border-stamp px-2 py-0.5 text-sm font-extrabold " +
        "text-stamp shadow-[inset_0_0_0_2px_var(--color-paper),inset_0_0_0_3px_var(--color-stamp)] " +
        (fresh ? "stamp-new" : "")}
    >
      {t("badge_eligible")}
    </span>
  );
}
