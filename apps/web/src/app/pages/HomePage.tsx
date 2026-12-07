import { ChartLine, FlaskConical, Plus, Sparkles } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Badge } from "../../design/primitives/Badge";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { EmptyState } from "../../design/EmptyState";

export function HomePage() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  return (
    <div className="space-y-4">
      <Card className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-caption text-ink-3">{t("shell.equity")}</p>
            <p className="mt-1 text-number-hero text-ink-1" dir="ltr">
              —
            </p>
          </div>
          <Badge tone="neutral">{t("shell.noAccount")}</Badge>
        </div>
        <p className="mt-3 text-body text-ink-2">{t("shell.homeEmptyBody")}</p>
        <Button
          className="mt-4"
          fullWidth
          leadingIcon={<Plus size={18} aria-hidden />}
          onClick={() => navigate("/accounts/add")}
        >
          {t("shell.connectAccount")}
        </Button>
      </Card>

      <div className="grid grid-cols-2 gap-3">
        <Button
          variant="secondary"
          leadingIcon={<FlaskConical size={18} aria-hidden />}
          onClick={() => navigate("/backtest")}
        >
          {t("shell.newBacktest")}
        </Button>
        <Button
          variant="secondary"
          leadingIcon={<Sparkles size={18} aria-hidden />}
          onClick={() => navigate("/strategies")}
        >
          {t("shell.exploreStrategies")}
        </Button>
      </div>

      <Card>
        <EmptyState
          icon={<ChartLine strokeWidth={1.25} aria-hidden />}
          title={t("shell.noPositions")}
          description={t("shell.noPositionsBody")}
          actionLabel={t("shell.openPositions")}
          onAction={() => navigate("/positions")}
        />
      </Card>
    </div>
  );
}
