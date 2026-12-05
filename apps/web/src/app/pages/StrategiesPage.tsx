import { Layers } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Card } from "../../design/primitives/Card";
import { EmptyState } from "../../design/EmptyState";

export function StrategiesPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  return (
    <Card>
      <EmptyState
        icon={<Layers strokeWidth={1.25} aria-hidden />}
        title={t("shell.strategiesEmpty")}
        description={t("shell.strategiesEmptyBody")}
        actionLabel={t("shell.backHome")}
        onAction={() => navigate("/")}
      />
    </Card>
  );
}
