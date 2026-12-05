import "@fontsource-variable/inter";
import "@fontsource-variable/vazirmatn";

import React from "react";
import ReactDOM from "react-dom/client";

import { App } from "./app/App";
import { DesignRoute } from "./design/DesignRoute";
import "./design/tokens.css";
import "./lib/i18n";
import "./styles/tailwind.css";

const root = document.getElementById("root");
if (!root) {
  throw new Error("Root element not found");
}

const isDesignRoute = window.location.pathname.replace(/\/+$/, "") === "/design";

ReactDOM.createRoot(root).render(
  <React.StrictMode>{isDesignRoute ? <DesignRoute /> : <App />}</React.StrictMode>,
);
