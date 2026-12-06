import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App";
import { I18nProvider, loadLocale, prefetchAll, readStored } from "./i18n";

const saved = readStored();
// load the saved language first so the page never flashes English, then fetch the rest quietly
loadLocale(saved).then((ok) => {
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <I18nProvider initial={ok ? saved : "en"}>
        <App />
      </I18nProvider>
    </StrictMode>,
  );
  prefetchAll();
});
