import "@fontsource-variable/inter";
import "@fontsource-variable/vazirmatn";

import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import { AppRoutes } from "./app/router";
import "./design/tokens.css";
import "./lib/i18n";
import { initTelegram } from "./lib/telegram";
import "./styles/tailwind.css";

const root = document.getElementById("root");
if (!root) {
  throw new Error("Root element not found");
}

initTelegram();

ReactDOM.createRoot(root).render(
  <React.StrictMode>
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  </React.StrictMode>,
);
