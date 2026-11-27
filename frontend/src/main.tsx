import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { I18nProvider } from "./i18n/index";
import { PipelineProvider } from "./contexts/PipelineContext";
import { localApiProcessor } from "./services/localApiAdapter";
import "./styles/index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <I18nProvider>
        <PipelineProvider localProcessor={localApiProcessor}>
          <App />
        </PipelineProvider>
      </I18nProvider>
    </BrowserRouter>
  </StrictMode>,
);
