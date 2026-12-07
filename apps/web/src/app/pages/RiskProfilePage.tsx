/** Risk profile editor page. */

import { useState } from "react";
import { useTranslation } from "react-i18next";

import { RiskProfileForm } from "../../features/risk/RiskProfileForm";
import { CAPS, STANDARD, type RiskProfile } from "../../features/risk/types";

export function RiskProfilePage() {
  const { t } = useTranslation();
  const [profile, setProfile] = useState<RiskProfile>({ ...STANDARD });
  const [saved, setSaved] = useState(false);

  return (
    <div className="space-y-4">
      <header className="space-y-1">
        <h1 className="text-title text-ink-1">{t("risk.title")}</h1>
        <p className="text-body text-ink-2">{t("risk.subtitle")}</p>
      </header>
      <RiskProfileForm
        profile={profile}
        caps={CAPS}
        onChange={(next) => {
          setProfile(next);
          setSaved(false);
        }}
        onSave={() => setSaved(true)}
        saved={saved}
      />
    </div>
  );
}
