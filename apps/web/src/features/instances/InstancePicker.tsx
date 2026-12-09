/** Select the strategy instance whose settings are being edited. */

import { useTranslation } from "react-i18next";

import { Select } from "../../design/primitives/Select";
import type { InstanceSummary } from "./config";

interface InstancePickerProps {
  instances: InstanceSummary[];
  value: string;
  onChange: (value: string) => void;
}

export function InstancePicker({ instances, value, onChange }: InstancePickerProps) {
  const { t } = useTranslation();
  return (
    <Select
      label={t("instanceConfig.instance")}
      value={value}
      onChange={onChange}
      options={instances.map((instance) => ({
        value: instance.id,
        label: `${instance.name} · ${instance.symbols.join(", ")} ${instance.timeframe}`,
      }))}
    />
  );
}
