/** Blocks the Mini App until Telegram auth and current consent are complete. */

import { MessageCircle } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { LanguageSwitch } from "../../design/LanguageSwitch";
import { EmptyState } from "../../design/EmptyState";
import { Skeleton } from "../../design/Skeleton";
import { StateView } from "../../design/StateView";
import { useAuth } from "./AuthContext";
import { AuthBrand } from "./AuthBrand";
import { FirstLaunch } from "./FirstLaunch";

function Frame({ children }: { children: ReactNode }) {
  return (
    <div className="mx-auto flex min-h-screen w-full max-w-[430px] flex-col px-4 pb-6 pt-4">
      <header className="flex min-h-10 items-center justify-between gap-3">
        <AuthBrand />
        <LanguageSwitch />
      </header>
      <div className="flex flex-1 flex-col justify-center">{children}</div>
    </div>
  );
}

function LoadingScreen() {
  const { t } = useTranslation();

  return (
    <div className="mx-auto flex min-h-screen w-full max-w-[430px] flex-col px-4 pt-4">
      <AuthBrand />
      <div
        role="status"
        aria-busy="true"
        aria-label={t("auth.loading")}
        className="mt-10 space-y-4"
      >
        <Skeleton className="h-8 w-2/3" />
        <Skeleton variant="block" className="h-40" />
        <Skeleton className="h-4 w-1/2" />
      </div>
    </div>
  );
}

export function ConsentGate({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const auth = useAuth();

  if (auth.status === "ready") {
    return <>{children}</>;
  }

  if (auth.status === "needs_consent") {
    return <FirstLaunch />;
  }

  if (auth.status === "unauthenticated") {
    return (
      <Frame>
        <EmptyState
          icon={<MessageCircle strokeWidth={1.25} aria-hidden />}
          title={t("auth.telegramTitle")}
          description={t("auth.telegramBody")}
          actionLabel={t("auth.telegramAction")}
          onAction={auth.retry}
        />
      </Frame>
    );
  }

  if (auth.status === "error") {
    return (
      <Frame>
        <StateView
          state="error"
          title={t("auth.errorTitle")}
          description={t("auth.errorBody")}
          actionLabel={t("auth.retry")}
          onAction={auth.retry}
        />
      </Frame>
    );
  }

  return <LoadingScreen />;
}
