import { useEffect } from "react";

import type { Language } from "./i18n";

export function useDirection(language: Language): void {
  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = language === "fa" ? "rtl" : "ltr";
  }, [language]);
}
