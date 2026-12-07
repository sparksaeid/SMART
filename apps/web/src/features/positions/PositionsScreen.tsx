/** Live positions for one account, fed by the account WebSocket. */

import { ArrowLeft, History, Wallet } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { EmptyState } from "../../design/EmptyState";
import { StateView } from "../../design/StateView";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { ListRow } from "../../design/primitives/ListRow";
import { formatNumber } from "../../lib/format";
import { usePositions } from "./usePositions";

interface PositionsScreenProps {
  token: string;
  accountId: string;
}

export function PositionsScreen({ token, accountId }: PositionsScreenProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const { update, status, unavailable } = usePositions(token, accountId);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <Button
          variant="ghost"
          size="sm"
          leadingIcon={<ArrowLeft size={16} aria-hidden />}
          onClick={() => navigate(`/accounts/${accountId}`)}
        >
          {t("accounts.back")}
        </Button>
        <Button
          variant="secondary"
          size="sm"
          leadingIcon={<History size={16} aria-hidden />}
          onClick={() => navigate(`/accounts/${accountId}/history`)}
        >
          {t("positions.history")}
        </Button>
      </div>

      <Card className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h1 className="text-title-2 font-semibold text-ink-1">{t("positions.title")}</h1>
            <p className="mt-1 text-body text-ink-2">{t("positions.subtitle")}</p>
          </div>
          <Wallet className="h-5 w-5 text-ink-3" aria-hidden />
        </div>
        {update && (
          <div className="mt-4 grid grid-cols-2 gap-2 rounded-card bg-surface-2 p-3">
            <div>
              <p className="text-caption text-ink-3">{t("positions.equity")}</p>
              <p className="text-body font-semibold text-ink-1" dir="ltr">
                {formatNumber(Number(update.equity), language)} {update.currency}
              </p>
            </div>
            <div>
              <p className="text-caption text-ink-3">{t("positions.floatingPnl")}</p>
              <p
                className={
                  Number(update.floating_pnl) >= 0
                    ? "text-body font-semibold text-positive"
                    : "text-body font-semibold text-negative"
                }
                dir="ltr"
              >
                {formatNumber(Number(update.floating_pnl), language)}
              </p>
            </div>
          </div>
        )}
      </Card>

      {unavailable && (
        <Banner tone="warning" title={t("positions.unavailable")}>
          {t("positions.unavailableBody")}
        </Banner>
      )}

      {!update && (status === "connecting" || status === "idle") ? (
        <StateView state="loading" title={t("positions.loading")} />
      ) : !update || update.positions.length === 0 ? (
        <Card>
          <EmptyState
            icon={<Wallet strokeWidth={1.25} aria-hidden />}
            title={t("positions.emptyTitle")}
            description={t("positions.emptyBody")}
          />
        </Card>
      ) : (
        <Card padded={false} className="px-4">
          {update.positions.map((position) => (
            <ListRow
              key={position.position_id}
              title={`${position.symbol} · ${t(`positions.${position.side}`)}`}
              subtitle={`${position.volume} · ${position.current_price}`}
              onClick={() => navigate(`/accounts/${accountId}`)}
              trailing={
                <span
                  dir="ltr"
                  className={
                    Number(position.floating_pnl) >= 0
                      ? "text-body font-semibold text-positive"
                      : "text-body font-semibold text-negative"
                  }
                >
                  {formatNumber(Number(position.floating_pnl), language)}
                </span>
              }
            />
          ))}
        </Card>
      )}
    </div>
  );
}
