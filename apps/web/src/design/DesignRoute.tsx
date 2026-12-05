import { ArrowRight, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { cx } from "../lib/cx";
import type { Language } from "../lib/i18n";
import { useDirection } from "../lib/useDirection";
import { LanguageSwitch } from "./LanguageSwitch";
import { ThemeToggle } from "./ThemeToggle";
import { Badge } from "./primitives/Badge";
import { Banner } from "./primitives/Banner";
import { Button } from "./primitives/Button";
import { Card } from "./primitives/Card";
import { Chip } from "./primitives/Chip";
import { ListRow } from "./primitives/ListRow";
import { NumberStepper } from "./primitives/NumberStepper";
import { ProgressRing } from "./primitives/ProgressRing";
import { Segmented } from "./primitives/Segmented";
import { Select } from "./primitives/Select";
import { Slider } from "./primitives/Slider";
import { Switch } from "./primitives/Switch";
import { Tabs } from "./primitives/Tabs";
import { StateView, type ViewState } from "./StateView";

const SYMBOLS = ["EURUSD", "XAUUSD"];

const SWATCHES = [
  { key: "surface1", className: "bg-surface-1" },
  { key: "surface2", className: "bg-surface-2" },
  { key: "surface3", className: "bg-surface-3" },
  { key: "accent", className: "bg-accent" },
  { key: "positive", className: "bg-positive" },
  { key: "negative", className: "bg-negative" },
  { key: "warning", className: "bg-warning" },
  { key: "info", className: "bg-info" },
] as const;

export function DesignRoute() {
  const { t, i18n } = useTranslation();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [notifications, setNotifications] = useState(true);
  const [risk, setRisk] = useState(2);
  const [lots, setLots] = useState(0.1);
  const [timeframe, setTimeframe] = useState("H1");
  const [tab, setTab] = useState("overview");
  const [period, setPeriod] = useState("1W");
  const [symbol, setSymbol] = useState(SYMBOLS[0]);
  const [viewState, setViewState] = useState<ViewState>("empty");

  useDirection(language);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  return (
    <main className="mx-auto max-w-5xl px-4 py-6">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <a href="/" className="text-caption text-ink-3 hover:text-ink-1">
            {t("design.back")}
          </a>
          <h1 className="mt-2 text-large-title text-ink-1">{t("design.title")}</h1>
          <p className="mt-1 text-body text-ink-2">{t("design.subtitle")}</p>
        </div>
        <div className="flex items-center gap-2">
          <ThemeToggle
            theme={theme}
            onToggle={() => setTheme((current) => (current === "dark" ? "light" : "dark"))}
            label={t("design.toggleTheme")}
          />
          <LanguageSwitch />
        </div>
      </header>

      <div className="mt-6 grid gap-4 md:grid-cols-2">
        <Card>
          <h2 className="text-headline text-ink-1">{t("design.tokens")}</h2>
          <div className="mt-4 flex flex-wrap gap-3">
            {SWATCHES.map((swatch) => (
              <div key={swatch.key}>
                <div
                  className={cx("h-10 w-16 rounded-input border border-line", swatch.className)}
                />
                <span className="mt-1 block text-caption text-ink-3">
                  {t(`design.${swatch.key}`)}
                </span>
              </div>
            ))}
          </div>
        </Card>

        <Card>
          <h2 className="text-headline text-ink-1">{t("design.buttons")}</h2>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button leadingIcon={<Plus size={18} aria-hidden />}>{t("design.primary")}</Button>
            <Button variant="secondary">{t("design.secondary")}</Button>
            <Button variant="ghost">{t("design.ghost")}</Button>
            <Button variant="danger" trailingIcon={<ArrowRight size={18} aria-hidden />}>
              {t("design.danger")}
            </Button>
          </div>
        </Card>

        <Card>
          <h2 className="text-headline text-ink-1">{t("design.inputs")}</h2>
          <div className="mt-4 space-y-4">
            <Switch
              checked={notifications}
              onChange={setNotifications}
              label={t("design.notifications")}
            />
            <Slider
              label={t("design.risk")}
              value={risk}
              min={0.5}
              max={5}
              step={0.5}
              unit="%"
              onChange={setRisk}
            />
            <NumberStepper
              label={t("design.lots")}
              value={lots}
              min={0.01}
              max={1}
              step={0.01}
              unit="lot"
              onChange={setLots}
            />
            <Select
              label={t("design.timeframe")}
              value={timeframe}
              onChange={setTimeframe}
              options={["M15", "H1", "H4"].map((value) => ({ value, label: value }))}
            />
          </div>
        </Card>

        <Card>
          <h2 className="text-headline text-ink-1">{t("design.navigation")}</h2>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Tabs
              label={t("design.navigation")}
              value={tab}
              onChange={setTab}
              items={[
                { id: "overview", label: t("design.overview") },
                { id: "trades", label: t("design.trades") },
                { id: "analysis", label: t("design.analysis") },
              ]}
            />
            <Segmented
              label={t("design.period")}
              value={period}
              onChange={setPeriod}
              options={[
                { value: "1D", label: t("design.oneDay") },
                { value: "1W", label: t("design.oneWeek") },
                { value: "1M", label: t("design.oneMonth") },
                { value: "ALL", label: t("design.all") },
              ]}
            />
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            {SYMBOLS.map((value) => (
              <Chip key={value} selected={symbol === value} onClick={() => setSymbol(value)}>
                {value}
              </Chip>
            ))}
          </div>
        </Card>

        <Card>
          <h2 className="text-headline text-ink-1">{t("design.status")}</h2>
          <div className="mt-4 flex flex-wrap gap-2">
            <Badge tone="positive" dot>
              {t("design.live")}
            </Badge>
            <Badge tone="info">{t("design.paper")}</Badge>
            <Badge tone="warning">{t("design.paused")}</Badge>
            <Badge tone="neutral">{t("design.stopped")}</Badge>
            <Badge tone="negative">{t("design.negative")}</Badge>
          </div>
          <Banner tone="warning" title={t("design.bannerTitle")} className="mt-4">
            {t("design.bannerBody")}
          </Banner>
        </Card>

        <Card>
          <h2 className="text-headline text-ink-1">{t("design.progress")}</h2>
          <div className="mt-4">
            <ProgressRing value={64} label={t("design.progressLabel")} />
          </div>
        </Card>

        <Card>
          <h2 className="text-headline text-ink-1">{t("design.states")}</h2>
          <div className="mt-4">
            <Segmented
              label={t("design.state")}
              value={viewState}
              onChange={(value) => setViewState(value as ViewState)}
              options={[
                { value: "loading", label: t("design.loading") },
                { value: "empty", label: t("design.empty") },
                { value: "error", label: t("design.error") },
                { value: "offline", label: t("design.offline") },
              ]}
            />
          </div>
          <div className="mt-4 overflow-hidden rounded-card border border-line">
            <StateView
              state={viewState}
              title={t(`design.stateTitles.${viewState}`)}
              description={t("design.stateBody")}
              actionLabel={t("design.retry")}
              onAction={() => setViewState("loading")}
            />
          </div>
        </Card>

        <Card>
          <h2 className="text-headline text-ink-1">{t("design.list")}</h2>
          <div className="mt-2">
            <ListRow
              title={t("design.listTitle")}
              subtitle={t("design.listSubtitle")}
              leading={<span className="h-2.5 w-2.5 rounded-full bg-positive" />}
              trailing={
                <Badge tone="positive" dot>
                  {t("design.live")}
                </Badge>
              }
            />
          </div>
        </Card>
      </div>
    </main>
  );
}
