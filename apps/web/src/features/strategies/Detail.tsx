/** Strategy detail, version history and disclaimer. */

import { ArrowLeft } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { StateView } from "../../design/StateView";
import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { Chip } from "../../design/primitives/Chip";
import type { StrategyClient, StrategyDetail, VersionDetail } from "./types";

interface DetailProps {
  client: StrategyClient;
  token: string;
  strategyKey: string;
}

type Status = "loading" | "ready" | "error";

export function Detail({ client, token, strategyKey }: DetailProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [status, setStatus] = useState<Status>("loading");
  const [detail, setDetail] = useState<StrategyDetail | null>(null);
  const [selected, setSelected] = useState<VersionDetail | null>(null);
  const [loadingVersion, setLoadingVersion] = useState<string | null>(null);
  const [versionError, setVersionError] = useState(false);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    client
      .detail(token, strategyKey, language)
      .then((response) => {
        if (active) {
          setDetail(response);
          setSelected(response.latest);
          setStatus("ready");
        }
      })
      .catch(() => {
        if (active) {
          setStatus("error");
        }
      });
    return () => {
      active = false;
    };
  }, [client, language, reload, strategyKey, token]);

  const retry = () => {
    setStatus("loading");
    setReload((current) => current + 1);
  };

  const choose = async (version: string) => {
    if (version === selected?.version) {
      return;
    }
    setVersionError(false);
    setLoadingVersion(version);
    try {
      setSelected(await client.version(token, strategyKey, version, language));
    } catch {
      setVersionError(true);
    } finally {
      setLoadingVersion(null);
    }
  };

  if (status === "loading") {
    return <StateView state="loading" title={t("strategies.loading")} />;
  }
  if (status === "error" || detail === null || selected === null) {
    return (
      <StateView
        state="error"
        title={t("strategies.error")}
        description={t("strategies.errorBody")}
        actionLabel={t("strategies.retry")}
        onAction={retry}
      />
    );
  }

  return (
    <div className="space-y-4">
      <Button
        variant="ghost"
        size="sm"
        leadingIcon={<ArrowLeft size={16} className="rtl:-scale-x-100" aria-hidden />}
        onClick={() => navigate("/strategies")}
      >
        {t("strategies.back")}
      </Button>

      <Card className="space-y-2">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h1 className="text-title text-ink-1">{detail.name}</h1>
            <p className="mt-1 text-body text-ink-2">{detail.description}</p>
          </div>
          <Badge tone="accent">v{selected.version}</Badge>
        </div>
        <p className="text-caption text-ink-3">
          {t("strategies.minEngine", { version: selected.min_engine_version })}
        </p>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-headline text-ink-1">{t("strategies.versions")}</h2>
        <div className="flex flex-wrap gap-2">
          {detail.versions.map((version) => (
            <Chip
              key={version.version}
              selected={selected.version === version.version}
              disabled={loadingVersion !== null}
              onClick={() => void choose(version.version)}
            >
              {loadingVersion === version.version
                ? t("strategies.loadingVersion")
                : `v${version.version}`}
            </Chip>
          ))}
        </div>
        {versionError && (
          <Banner tone="negative" title={t("strategies.versionError")}>
            {t("strategies.errorBody")}
          </Banner>
        )}
      </Card>

      <Card className="space-y-2">
        <h2 className="text-headline text-ink-1">{t("strategies.changelog")}</h2>
        <p className="whitespace-pre-line text-body text-ink-2">{selected.changelog[language]}</p>
      </Card>

      <Card className="space-y-2 border-warning/40">
        <h2 className="text-headline text-warning">{t("strategies.disclaimerTitle")}</h2>
        <p className="whitespace-pre-line text-caption text-ink-2">{selected.disclaimer}</p>
      </Card>

      <Button
        fullWidth
        onClick={() => navigate(`/strategies/${strategyKey}/${selected.version}/setup`)}
      >
        {t("strategies.useVersion")}
      </Button>
    </div>
  );
}
