/** Risk profile editor bound to one strategy instance. */

import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { useAuth } from "../../features/auth/AuthContext";
import { InstancePicker } from "../../features/instances/InstancePicker";
import {
  instanceConfigClient,
  numeric,
  type InstanceSummary,
} from "../../features/instances/config";
import { RiskProfileForm } from "../../features/risk/RiskProfileForm";
import { CAPS, STANDARD, type RiskCaps, type RiskProfile } from "../../features/risk/types";

export function RiskProfilePage() {
  const { t } = useTranslation();
  const { token } = useAuth();
  const [instances, setInstances] = useState<InstanceSummary[]>([]);
  const [instanceId, setInstanceId] = useState("");
  const [profile, setProfile] = useState<RiskProfile>({ ...STANDARD });
  const [caps, setCaps] = useState<RiskCaps>(CAPS);
  const [clamped, setClamped] = useState<string[]>([]);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!token) {
      return;
    }
    instanceConfigClient
      .list(token)
      .then((result) => {
        setInstances(result.items);
        setInstanceId((current) => current || result.items[0]?.id || "");
      })
      .catch(() => setError(true));
  }, [token]);

  useEffect(() => {
    if (!token || !instanceId) {
      return;
    }
    instanceConfigClient
      .get(token, instanceId)
      .then((config) => {
        setProfile(numeric(config.risk_profile) as unknown as RiskProfile);
        setCaps(numeric(config.caps) as unknown as RiskCaps);
        setClamped(config.clamped.map((item) => item.field));
        setSaved(false);
        setError(false);
      })
      .catch(() => setError(true));
  }, [instanceId, token]);

  const save = async () => {
    if (!token || !instanceId) {
      return;
    }
    try {
      const config = await instanceConfigClient.save(token, instanceId, {
        risk_profile: profile as unknown as Record<string, unknown>,
      });
      setProfile(numeric(config.risk_profile) as unknown as RiskProfile);
      setCaps(numeric(config.caps) as unknown as RiskCaps);
      setClamped(config.clamped.map((item) => item.field));
      setSaved(true);
      setError(false);
    } catch {
      setError(true);
    }
  };

  return (
    <div className="space-y-4">
      <header className="space-y-1">
        <h1 className="text-title text-ink-1">{t("risk.title")}</h1>
        <p className="text-body text-ink-2">{t("risk.subtitle")}</p>
      </header>
      {instances.length > 0 ? (
        <InstancePicker instances={instances} value={instanceId} onChange={setInstanceId} />
      ) : (
        <p className="text-body text-ink-2">{t("instanceConfig.empty")}</p>
      )}
      {clamped.length > 0 && (
        <p className="text-caption text-warning">
          {t("instanceConfig.clamped", { fields: clamped.join(", ") })}
        </p>
      )}
      {error && <p className="text-caption text-negative">{t("instanceConfig.loadError")}</p>}
      <RiskProfileForm
        profile={profile}
        caps={caps}
        onChange={(next) => {
          setProfile(next);
          setSaved(false);
        }}
        onSave={() => void save()}
        saved={saved}
      />
    </div>
  );
}
