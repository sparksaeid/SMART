/** Notification center list with read state. */

import { BellOff, CheckCheck, Settings2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { EmptyState } from "../../design/EmptyState";
import { StateView } from "../../design/StateView";
import { Badge } from "../../design/primitives/Badge";
import { Banner } from "../../design/primitives/Banner";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { IconButton } from "../../design/primitives/IconButton";
import { ListRow } from "../../design/primitives/ListRow";
import { formatDateTime } from "../../lib/format";
import type { Language } from "../../lib/i18n";
import { TYPE_ICONS } from "./catalog";
import type { AppNotification, NotificationClient } from "./types";

export interface NotificationsScreenProps {
  client: NotificationClient;
  token: string;
  timezone?: string;
}

type Status = "loading" | "ready" | "error";

export function NotificationsScreen({ client, token, timezone = "UTC" }: NotificationsScreenProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language: Language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [status, setStatus] = useState<Status>("loading");
  const [items, setItems] = useState<AppNotification[]>([]);
  const [unread, setUnread] = useState(0);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [markingAll, setMarkingAll] = useState(false);
  const [actionError, setActionError] = useState(false);

  const applyList = useCallback((data: Awaited<ReturnType<NotificationClient["list"]>>) => {
    setItems(data.items);
    setUnread(data.unread_count);
    setStatus("ready");
  }, []);

  useEffect(() => {
    let active = true;
    client
      .list(token)
      .then((data) => {
        if (active) {
          applyList(data);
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
  }, [applyList, client, token]);

  const load = useCallback(async () => {
    setStatus("loading");
    try {
      applyList(await client.list(token));
    } catch {
      setStatus("error");
    }
  }, [applyList, client, token]);

  const markRead = async (item: AppNotification) => {
    if (item.read_at || busyId) {
      return;
    }
    setBusyId(item.id);
    setActionError(false);
    try {
      const updated = await client.markRead(token, item.id);
      setItems((current) => current.map((entry) => (entry.id === item.id ? updated : entry)));
      setUnread((current) => Math.max(0, current - 1));
    } catch {
      setActionError(true);
    } finally {
      setBusyId(null);
    }
  };

  const markAll = async () => {
    setMarkingAll(true);
    setActionError(false);
    try {
      await client.markAllRead(token);
      setItems((current) =>
        current.map((entry) => ({ ...entry, read_at: entry.read_at ?? new Date().toISOString() })),
      );
      setUnread(0);
    } catch {
      setActionError(true);
    } finally {
      setMarkingAll(false);
    }
  };

  if (status === "loading") {
    return <StateView state="loading" title={t("notifications.loading")} />;
  }

  if (status === "error") {
    return (
      <StateView
        state="error"
        title={t("notifications.error")}
        description={t("notifications.errorBody")}
        actionLabel={t("notifications.retry")}
        onAction={load}
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-caption text-ink-3">
          {unread > 0
            ? t("notifications.unreadCount", { value: unread })
            : t("notifications.allRead")}
        </p>
        <div className="flex items-center gap-1">
          {unread > 0 && (
            <Button
              size="sm"
              variant="ghost"
              disabled={markingAll}
              onClick={() => void markAll()}
              leadingIcon={<CheckCheck size={16} aria-hidden />}
            >
              {t("notifications.markAllRead")}
            </Button>
          )}
          <IconButton
            label={t("notifications.preferences")}
            onClick={() => navigate("/notifications/preferences")}
          >
            <Settings2 size={18} aria-hidden />
          </IconButton>
        </div>
      </div>

      {actionError && (
        <Banner tone="negative" title={t("notifications.actionError")}>
          {t("notifications.actionErrorBody")}
        </Banner>
      )}

      {items.length === 0 ? (
        <Card>
          <EmptyState
            icon={<BellOff strokeWidth={1.25} aria-hidden />}
            title={t("notifications.empty")}
            description={t("notifications.emptyBody")}
          />
        </Card>
      ) : (
        <Card padded={false} className="px-4">
          {items.map((item) => {
            const Icon = TYPE_ICONS[item.type];
            const message = item.payload.message;
            const subtitle =
              typeof message === "string" ? message : t(`notifications.types.${item.type}.body`);
            return (
              <ListRow
                key={item.id}
                title={t(`notifications.types.${item.type}.title`)}
                subtitle={subtitle}
                leading={
                  <span className="flex h-9 w-9 items-center justify-center rounded-full bg-surface-2 text-ink-2">
                    <Icon size={18} aria-hidden />
                  </span>
                }
                trailing={
                  <span className="flex flex-col items-end gap-1">
                    <span className="text-caption text-ink-3" dir="ltr">
                      {formatDateTime(new Date(item.created_at), language, timezone)}
                    </span>
                    {!item.read_at && (
                      <Badge tone="accent" dot>
                        {t("notifications.unread")}
                      </Badge>
                    )}
                  </span>
                }
                onClick={() => void markRead(item)}
              />
            );
          })}
        </Card>
      )}
    </div>
  );
}
