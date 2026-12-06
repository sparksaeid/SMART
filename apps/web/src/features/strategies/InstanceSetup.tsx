/** Instance setup shell: execution fields + the published schema form. */

import { ArrowLeft } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { SchemaForm } from "../../design/schema-form/SchemaForm";
import type { Params, ParamsSchema, SchemaProperty } from "../../design/schema-form/types";
import { StateView } from "../../design/StateView";
import { Badge } from "../../design/primitives/Badge";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import type { StrategyClient, VersionDetail } from "./types";

const SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD"];
const TIMEFRAMES = ["M15", "H1", "H4", "D1"];

const RUNTIME_PROPERTIES: Record<string, SchemaProperty> = {
  symbols: {
    type: "array",
    items: { type: "string", enum: SYMBOLS },
    default: ["EURUSD"],
    "x-ui": "chips",
    "x-i18n": {
      en: { title: "Symbols", description: "Instruments this instance trades." },
      fa: { title: "نمادها", description: "نمادهایی که این نمونه معامله می‌کند." },
    },
  },
  timeframe: {
    type: "string",
    enum: TIMEFRAMES,
    default: "M15",
    "x-ui": "segmented",
    "x-i18n": {
      en: { title: "Timeframe", description: "Closed-bar timeframe." },
      fa: { title: "تایم‌فریم", description: "تایم‌فریم کندل بسته." },
    },
  },
};

interface InstanceSetupProps {
  client: StrategyClient;
  token: string;
  strategyKey: string;
  version: string;
}

type Status = "loading" | "ready" | "error";

export function InstanceSetup({ client, token, strategyKey, version }: InstanceSetupProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [status, setStatus] = useState<Status>("loading");
  const [detail, setDetail] = useState<VersionDetail | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    client
      .version(token, strategyKey, version, language)
      .then((response) => {
        if (active) {
          setDetail(response);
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
  }, [client, language, reload, strategyKey, token, version]);

  const retry = () => {
    setStatus("loading");
    setReload((current) => current + 1);
  };

  const schema = useMemo<ParamsSchema | null>(() => {
    if (detail === null) {
      return null;
    }
    return {
      ...detail.params_schema,
      properties: { ...RUNTIME_PROPERTIES, ...detail.params_schema.properties },
      required: [...new Set([...(detail.params_schema.required ?? []), "symbols", "timeframe"])],
    };
  }, [detail]);

  if (status === "loading") {
    return <StateView state="loading" title={t("strategies.loadingSetup")} />;
  }
  if (status === "error" || detail === null || schema === null) {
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

  const save = async (values: Params) => {
    const params = { ...values };
    delete params.symbols;
    delete params.timeframe;
    const symbols = Array.isArray(values.symbols)
      ? values.symbols.filter((item): item is string => typeof item === "string")
      : [];
    await client.createInstance(token, {
      strategy_key: detail.key,
      version: detail.version,
      params,
      symbols,
      timeframe: typeof values.timeframe === "string" ? values.timeframe : "M15",
    });
    navigate("/strategies", { state: { created: true } });
  };

  return (
    <div className="space-y-4">
      <Button
        variant="ghost"
        size="sm"
        leadingIcon={<ArrowLeft size={16} className="rtl:-scale-x-100" aria-hidden />}
        onClick={() => navigate(`/strategies/${strategyKey}`)}
      >
        {t("strategies.back")}
      </Button>

      <Card className="space-y-1">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h1 className="text-title text-ink-1">
              {t("strategies.setupTitle", { name: detail.name })}
            </h1>
            <p className="mt-1 text-body text-ink-2">{t("strategies.setupBody")}</p>
          </div>
          <Badge tone="accent">v{detail.version}</Badge>
        </div>
        <p className="text-caption text-ink-3">
          {t("strategies.minEngine", { version: detail.min_engine_version })}
        </p>
      </Card>

      <Card className="space-y-2 border-warning/40">
        <h2 className="text-caption font-semibold text-warning">
          {t("strategies.disclaimerTitle")}
        </h2>
        <p className="max-h-40 overflow-y-auto whitespace-pre-line text-caption text-ink-2">
          {detail.disclaimer}
        </p>
      </Card>

      <SchemaForm
        schema={schema}
        initialValues={{ ...detail.defaults, symbols: ["EURUSD"], timeframe: "M15" }}
        onSubmit={save}
      />
    </div>
  );
}
