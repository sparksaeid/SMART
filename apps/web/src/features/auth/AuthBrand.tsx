/** Brand row shared by the first-launch and gate screens. */

import { Sparkles } from "lucide-react";
import { useTranslation } from "react-i18next";

export function AuthBrand() {
  const { t } = useTranslation();

  return (
    <div className="flex items-center gap-2">
      <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-accent-strong text-white">
        <Sparkles size={18} aria-hidden />
      </span>
      <span className="text-headline font-semibold text-ink-1">{t("auth.brand")}</span>
    </div>
  );
}
