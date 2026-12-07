import { ChartLine } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Card } from "../../design/primitives/Card";
import { EmptyState } from "../../design/EmptyState";

export function PositionsPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  return (
    <Card>
      <EmptyState
        icon={<ChartLine strokeWidth={1.25} aria-hidden />}
        title={t("shell.positionsEmpty")}
        description={t("shell.positionsEmptyBody")}
        actionLabel={t("shell.connectAccount")}
        onAction={() => navigate("/accounts/add")}
      />
    </Card>
  );
}
