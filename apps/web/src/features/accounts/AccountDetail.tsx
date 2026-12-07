/** Account detail with the latest broker snapshot. */

import { ArrowLeft, BarChart3, History, RefreshCw, Trash2, Wallet } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { StateView } from "../../design/StateView";
import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { formatDateTime, formatNumber } from "../../lib/format";
import { DeleteSheet } from "./DeleteSheet";
import type { AccountClient, AccountDetail as AccountDetailRecord } from "./types";

type LoadState = "loading" | "error" | "ready";

const STATUS_TONE = {
  connected: "positive",
  error: "negative",
  pending: "warning",
  disabled: "neutral",
} as const;

interface AccountDetailProps {
  client: AccountClient;
  token: string;
  accountId: string;
}

export function AccountDetail({ client, token, accountId }: AccountDetailProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [state, setState] = useState<LoadState>("loading");
  const [account, setAccount] = useState<AccountDetailRecord | null>(null);
  const [reload, setReload] = useState(0);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(false);

  useEffect(() => {
    let active = true;
    client
      .get(token, accountId)
      .then((response) => {
        if (active) {
          setAccount(response);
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
  }, [accountId, client, reload, token]);

  if (state === "loading") {
    return <StateView state="loading" title={t("accounts.detailLoading")} />;
  }
  if (state === "error" || !account) {
    return (
      <StateView
        state="error"
        title={t("accounts.detailErrorTitle")}
        description={t("accounts.detailErrorBody")}
        actionLabel={t("accounts.retry")}
        onAction={() => {
          setState("loading");
          setReload((value) => value + 1);
        }}
      />
    );
  }

  const snapshot = account.snapshot;
  const money = (value: string) => formatNumber(Number(value), language);

  const remove = async () => {
    setDeleting(true);
    setDeleteError(false);
    try {
      await client.delete(token, accountId);
      navigate("/accounts");
    } catch {
      setDeleting(false);
      setDeleteError(true);
    }
  };

  return (
    <div className="space-y-4">
      <Button
        variant="ghost"
        size="sm"
        leadingIcon={<ArrowLeft size={16} aria-hidden />}
        onClick={() => navigate("/accounts")}
      >
        {t("accounts.back")}
      </Button>

      <Card className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-caption text-ink-3">{t("accounts.maskedLogin")}</p>
            <p className="text-title-2 font-semibold text-ink-1" dir="ltr">
              {account.login_masked}
            </p>
            <p className="mt-1 text-caption text-ink-3">{account.server}</p>
          </div>
          <Badge tone={STATUS_TONE[account.status as keyof typeof STATUS_TONE] ?? "neutral"} dot>
            {t(`accounts.status.${account.status}`, { defaultValue: account.status })}
          </Badge>
        </div>

        {snapshot ? (
          <>
            <div className="mt-5 rounded-card bg-surface-2 p-4">
              <p className="text-caption text-ink-3">{t("accounts.balance")}</p>
              <p className="mt-1 text-number-hero text-ink-1" dir="ltr">
                {money(snapshot.balance)} {snapshot.currency}
              </p>
              <p className="mt-1 text-caption text-ink-3">
                {t("accounts.asOf", {
                  value: formatDateTime(new Date(snapshot.as_of), language),
                })}
              </p>
            </div>
            <dl className="mt-4 grid grid-cols-2 gap-3">
              <Summary label={t("accounts.equity")} value={money(snapshot.equity)} ltr />
              <Summary label={t("accounts.leverage")} value={`1:${snapshot.leverage}`} ltr />
              <Summary label={t("accounts.marginUsed")} value={money(snapshot.margin_used)} ltr />
              <Summary label={t("accounts.freeMargin")} value={money(snapshot.free_margin)} ltr />
              <Summary
                label={t("accounts.tradeAllowed")}
                value={snapshot.trade_allowed ? t("accounts.yes") : t("accounts.no")}
              />
            </dl>
          </>
        ) : (
          <Banner tone="warning" title={t("accounts.liveUnavailable")} className="mt-5">
            {t("accounts.liveUnavailableBody")}
          </Banner>
        )}

        <p className="mt-4 text-caption text-ink-3">
          {account.last_sync_at
            ? t("accounts.lastSync", {
                value: formatDateTime(new Date(account.last_sync_at), language),
              })
            : t("accounts.neverSynced")}
        </p>
        <Button
          className="mt-4"
          fullWidth
          variant="secondary"
          leadingIcon={<RefreshCw size={16} aria-hidden />}
          onClick={() => setReload((value) => value + 1)}
        >
          {t("accounts.refresh")}
        </Button>
        <Button
          className="mt-2"
          fullWidth
          variant="ghost"
          leadingIcon={<History size={16} aria-hidden />}
          onClick={() => navigate(`/accounts/${accountId}/history`)}
        >
          {t("accounts.history")}
        </Button>
        <Button
          className="mt-2"
          fullWidth
          variant="ghost"
          leadingIcon={<BarChart3 size={16} aria-hidden />}
          onClick={() => navigate(`/accounts/${accountId}/stats`)}
        >
          {t("stats.title")}
        </Button>
        <Button
          className="mt-2"
          fullWidth
          variant="ghost"
          leadingIcon={<Wallet size={16} aria-hidden />}
          onClick={() => navigate(`/accounts/${accountId}/positions`)}
        >
          {t("accounts.viewPositions")}
        </Button>
        <Button
          className="mt-2"
          fullWidth
          variant="danger"
          leadingIcon={<Trash2 size={16} aria-hidden />}
          onClick={() => setSheetOpen(true)}
        >
          {t("accounts.disconnect")}
        </Button>
      </Card>

      <DeleteSheet
        open={sheetOpen}
        account={account}
        busy={deleting}
        error={deleteError}
        onCancel={() => {
          setSheetOpen(false);
          setDeleteError(false);
        }}
        onConfirm={() => void remove()}
      />
    </div>
  );
}

function Summary({ label, value, ltr }: { label: string; value: string; ltr?: boolean }) {
  return (
    <div>
      <dt className="text-caption text-ink-3">{label}</dt>
      <dd className="text-body font-medium text-ink-1" dir={ltr ? "ltr" : undefined}>
        {value}
      </dd>
    </div>
  );
}
