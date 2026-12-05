import { FlaskConical } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Card } from "../../design/primitives/Card";
import { EmptyState } from "../../design/EmptyState";

export function BacktestPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  return (
    <Card>
      <EmptyState
        icon={<FlaskConical strokeWidth={1.25} aria-hidden />}
        title={t("shell.backtestEmpty")}
        description={t("shell.backtestEmptyBody")}
        actionLabel={t("shell.openStrategies")}
        onAction={() => navigate("/strategies")}
      />
    </Card>
  );
}
