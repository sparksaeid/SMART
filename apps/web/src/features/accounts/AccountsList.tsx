/** Tenant account list with status and last sync. */

import { Plus, UserRound } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { EmptyState } from "../../design/EmptyState";
import { StateView } from "../../design/StateView";
import { Badge } from "../../design/primitives/Badge";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { ListRow } from "../../design/primitives/ListRow";
import { formatDateTime } from "../../lib/format";
import type { AccountClient, AccountRecord } from "./types";

type LoadState = "loading" | "error" | "ready";

const STATUS_TONE = {
  connected: "positive",
  error: "negative",
  pending: "warning",
  disabled: "neutral",
} as const;

interface AccountsListProps {
  client: AccountClient;
  token: string;
}

export function AccountsList({ client, token }: AccountsListProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [state, setState] = useState<LoadState>("loading");
  const [accounts, setAccounts] = useState<AccountRecord[]>([]);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    client
      .list(token)
      .then((response) => {
        if (active) {
          setAccounts(response.items);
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
  }, [client, reload, token]);

  if (state === "loading") {
    return <StateView state="loading" title={t("accounts.loading")} />;
  }
  if (state === "error") {
    return (
      <StateView
        state="error"
        title={t("accounts.loadErrorTitle")}
        description={t("accounts.loadErrorBody")}
        actionLabel={t("accounts.retry")}
        onAction={() => {
          setState("loading");
          setReload((value) => value + 1);
        }}
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h1 className="text-title-2 font-semibold text-ink-1">{t("accounts.listTitle")}</h1>
          <p className="mt-1 text-body text-ink-2">{t("accounts.listSubtitle")}</p>
        </div>
        <Button
          size="sm"
          leadingIcon={<Plus size={16} aria-hidden />}
          onClick={() => navigate("/accounts/add")}
        >
          {t("accounts.add")}
        </Button>
      </div>

      {accounts.length === 0 ? (
        <Card>
          <EmptyState
            icon={<UserRound strokeWidth={1.25} aria-hidden />}
            title={t("accounts.emptyTitle")}
            description={t("accounts.emptyBody")}
            actionLabel={t("accounts.add")}
            onAction={() => navigate("/accounts/add")}
          />
        </Card>
      ) : (
        <Card padded={false} className="px-4">
          {accounts.map((account) => (
            <ListRow
              key={account.id}
              title={<span dir="ltr">{account.login_masked}</span>}
              subtitle={`${account.server} · ${
                account.last_sync_at
                  ? t("accounts.lastSync", {
                      value: formatDateTime(new Date(account.last_sync_at), language),
                    })
                  : t("accounts.neverSynced")
              }`}
              leading={
                <Badge
                  tone={STATUS_TONE[account.status as keyof typeof STATUS_TONE] ?? "neutral"}
                  dot
                >
                  {t(`accounts.status.${account.status}`, { defaultValue: account.status })}
                </Badge>
              }
              onClick={() => navigate(`/accounts/${account.id}`)}
            />
          ))}
        </Card>
      )}
    </div>
  );
}
