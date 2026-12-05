/** About: version, links and legal summary. */

import { BookOpen, LifeBuoy, Scale } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { StateView } from "../../design/StateView";
import { Card } from "../../design/primitives/Card";
import { ListRow } from "../../design/primitives/ListRow";
import type { Language } from "../../lib/i18n";
import { openExternalLink } from "../../lib/telegram";
import type { AboutInfo, SettingsClient } from "./types";

export interface AboutScreenProps {
  client: SettingsClient;
}

export function AboutScreen({ client }: AboutScreenProps) {
  const { t, i18n } = useTranslation();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [about, setAbout] = useState<AboutInfo | null>(null);

  const load = useCallback(async () => {
    setStatus("loading");
    try {
      setAbout(await client.about(language));
      setStatus("ready");
    } catch {
      setStatus("error");
    }
  }, [client, language]);

  useEffect(() => {
    let active = true;
    client
      .about(language)
      .then((value) => {
        if (active) {
          setAbout(value);
          setStatus("ready");
        }
      })
      .catch(() => {
        if (active) {
          setStatus("error");
        }
      });
    return () => {
      active = false;
    };
  }, [client, language]);

  if (status === "loading") {
    return <StateView state="loading" title={t("settings.aboutLoading")} />;
  }

  if (status === "error" || about === null) {
    return (
      <StateView
        state="error"
        title={t("settings.aboutError")}
        description={t("settings.errorBody")}
        actionLabel={t("settings.retry")}
        onAction={load}
      />
    );
  }

  return (
    <div className="space-y-4">
      <Card className="text-center">
        <p className="text-caption text-ink-3">{t("settings.version")}</p>
        <p className="mt-1 text-number-md text-ink-1" dir="ltr">
          {about.version}
        </p>
        <p className="mt-2 text-body text-ink-2">{t("settings.aboutBody")}</p>
      </Card>

      <Card padded={false} className="px-4">
        <ListRow
          title={t("settings.docs")}
          leading={<BookOpen size={18} className="text-ink-2" aria-hidden />}
          trailing={<span className="text-caption text-accent">{t("settings.openLink")}</span>}
          onClick={() => openExternalLink(about.docs_url)}
        />
        <ListRow
          title={t("settings.support")}
          leading={<LifeBuoy size={18} className="text-ink-2" aria-hidden />}
          trailing={<span className="text-caption text-accent">{t("settings.openLink")}</span>}
          onClick={() => openExternalLink(about.support_url)}
        />
      </Card>

      <Card className="space-y-2">
        <div className="flex items-center gap-2">
          <Scale size={17} className="text-ink-3" aria-hidden />
          <h2 className="text-headline text-ink-1">{t("settings.legal")}</h2>
        </div>
        <p dir={language === "fa" ? "rtl" : "ltr"} className="text-body text-ink-2">
          {about.legal}
        </p>
      </Card>
    </div>
  );
}
