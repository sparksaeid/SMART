import "@fontsource-variable/inter";
import "@fontsource-variable/vazirmatn";

import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import { AppRoutes } from "./app/router";
import "./design/tokens.css";
import { AuthProvider } from "./features/auth/AuthProvider";
import "./lib/i18n";
import { initTelegram } from "./lib/telegram";
import { initTheme } from "./lib/theme";
import "./styles/tailwind.css";

const root = document.getElementById("root");
if (!root) {
  throw new Error("Root element not found");
}

initTelegram();
initTheme();

ReactDOM.createRoot(root).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
