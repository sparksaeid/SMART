/** Account statistics screen with loading/error/retry. */

import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { StateView } from "../../design/StateView";
import { Button } from "../../design/primitives/Button";
import { statsClient } from "./client";
import { AccountStats } from "./AccountStats";
import type { AccountStatsData } from "./types";

type LoadState = "loading" | "error" | "ready";

interface StatsScreenProps {
  token: string;
  accountId: string;
}

export function StatsScreen({ token, accountId }: StatsScreenProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [state, setState] = useState<LoadState>("loading");
  const [stats, setStats] = useState<AccountStatsData | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    statsClient
      .get(token, accountId)
      .then((response) => {
        if (active) {
          setStats(response);
          setState("ready");
        }
      })
      .catch(() => {
        if (active) {
          setState("error");
        }
      });
    return () => {
      active = false;
    };
  }, [accountId, reload, token]);

  if (state === "loading") {
    return <StateView state="loading" title={t("stats.loading")} />;
  }
  if (state === "error" || !stats) {
    return (
      <StateView
        state="error"
        title={t("stats.errorTitle")}
        description={t("stats.errorBody")}
        actionLabel={t("stats.retry")}
        onAction={() => {
          setState("loading");
          setReload((value) => value + 1);
        }}
      />
    );
  }

  return (
    <div className="space-y-4">
      <Button variant="ghost" size="sm" onClick={() => navigate(`/accounts/${accountId}`)}>
        {t("accounts.back")}
      </Button>
      <AccountStats stats={stats} />
    </div>
  );
}
