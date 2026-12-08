import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import { Navigate, Route, Routes } from "react-router-dom";

import { StateView } from "../design/StateView";
import { ConsentGate } from "../features/auth/ConsentGate";
import { AdminLayout } from "../features/admin/shell/AdminLayout";
import { Shell } from "./Shell";

const DesignRoute = lazy(() =>
  import("../design/DesignRoute").then((module) => ({ default: module.DesignRoute })),
);
const HomePage = lazy(() =>
  import("./pages/HomePage").then((module) => ({ default: module.HomePage })),
);
const AccountsPage = lazy(() =>
  import("./pages/AccountsPage").then((module) => ({ default: module.AccountsPage })),
);
const AddAccountPage = lazy(() =>
  import("./pages/AddAccountPage").then((module) => ({ default: module.AddAccountPage })),
);
const AccountDetailPage = lazy(() =>
  import("./pages/AccountDetailPage").then((module) => ({
    default: module.AccountDetailPage,
  })),
);
const HistoryPage = lazy(() =>
  import("./pages/HistoryPage").then((module) => ({ default: module.HistoryPage })),
);
const PositionsAccountPage = lazy(() =>
  import("./pages/PositionsAccountPage").then((module) => ({
    default: module.PositionsAccountPage,
  })),
);
const StatsPage = lazy(() =>
  import("./pages/StatsPage").then((module) => ({ default: module.StatsPage })),
);
const PositionsPage = lazy(() =>
  import("./pages/PositionsPage").then((module) => ({ default: module.PositionsPage })),
);
const StrategiesPage = lazy(() =>
  import("./pages/StrategiesPage").then((module) => ({ default: module.StrategiesPage })),
);
const StrategyDetailPage = lazy(() =>
  import("./pages/StrategyDetailPage").then((module) => ({
    default: module.StrategyDetailPage,
  })),
);
const InstanceSetupPage = lazy(() =>
  import("./pages/InstanceSetupPage").then((module) => ({
    default: module.InstanceSetupPage,
  })),
);
const PaperInstancePage = lazy(() =>
  import("./pages/PaperInstancePage").then((module) => ({
    default: module.PaperInstancePage,
  })),
);
const VersioningPage = lazy(() =>
  import("./pages/VersioningPage").then((module) => ({ default: module.VersioningPage })),
);
const BacktestPage = lazy(() =>
  import("./pages/BacktestPage").then((module) => ({ default: module.BacktestPage })),
);
const ComparePage = lazy(() =>
  import("./pages/ComparePage").then((module) => ({ default: module.ComparePage })),
);
const RunningBacktestPage = lazy(() =>
  import("./pages/RunningBacktestPage").then((module) => ({
    default: module.RunningBacktestPage,
  })),
);
const BacktestResultPage = lazy(() =>
  import("./pages/BacktestResultPage").then((module) => ({
    default: module.BacktestResultPage,
  })),
);
const MorePage = lazy(() =>
  import("./pages/MorePage").then((module) => ({ default: module.MorePage })),
);
const NewsPage = lazy(() =>
  import("./pages/NewsPage").then((module) => ({ default: module.NewsPage })),
);
const SessionsPage = lazy(() =>
  import("./pages/SessionsPage").then((module) => ({ default: module.SessionsPage })),
);
const RiskProfilePage = lazy(() =>
  import("./pages/RiskProfilePage").then((module) => ({
    default: module.RiskProfilePage,
  })),
);
const NotificationsPage = lazy(() =>
  import("../features/notifications/NotificationsPage").then((module) => ({
    default: module.NotificationsPage,
  })),
);
const NotificationPreferencesPage = lazy(() =>
  import("../features/notifications/NotificationPreferencesPage").then((module) => ({
    default: module.NotificationPreferencesPage,
  })),
);
const SettingsPage = lazy(() =>
  import("../features/settings/SettingsPage").then((module) => ({
    default: module.SettingsPage,
  })),
);
const AboutPage = lazy(() =>
  import("../features/settings/AboutPage").then((module) => ({
    default: module.AboutPage,
  })),
);
const AdminDashboardPage = lazy(() =>
  import("./pages/AdminPages").then((module) => ({
    default: module.AdminDashboardPage,
  })),
);
const AdminUsersPage = lazy(() =>
  import("./pages/AdminPages").then((module) => ({ default: module.AdminUsersPage })),
);
const AdminInstancesPage = lazy(() =>
  import("./pages/AdminPages").then((module) => ({
    default: module.AdminInstancesPage,
  })),
);
const AdminFlagsPage = lazy(() =>
  import("./pages/AdminPages").then((module) => ({ default: module.AdminFlagsPage })),
);
const AdminStrategiesPage = lazy(() =>
  import("./pages/AdminStrategiesPage").then((module) => ({
    default: module.AdminStrategiesPage,
  })),
);
const AdminDataPage = lazy(() =>
  import("./pages/AdminDataPage").then((module) => ({ default: module.AdminDataPage })),
);
const AdminNewsPage = lazy(() =>
  import("./pages/AdminNewsPage").then((module) => ({ default: module.AdminNewsPage })),
);
const AdminLogsPage = lazy(() =>
  import("./pages/AdminLogsPage").then((module) => ({ default: module.AdminLogsPage })),
);

function RouteFallback() {
  const { t } = useTranslation();
  return <StateView state="loading" title={t("common.loading")} />;
}

export function AppRoutes() {
  return (
    <Suspense fallback={<RouteFallback />}>
      <Routes>
        <Route path="/design" element={<DesignRoute />} />
        <Route
          element={
            <ConsentGate>
              <Shell />
            </ConsentGate>
          }
        >
          <Route index element={<HomePage />} />
          <Route path="accounts" element={<AccountsPage />} />
          <Route path="accounts/add" element={<AddAccountPage />} />
          <Route path="accounts/:accountId" element={<AccountDetailPage />} />
          <Route path="accounts/:accountId/history" element={<HistoryPage />} />
          <Route path="accounts/:accountId/positions" element={<PositionsAccountPage />} />
          <Route path="accounts/:accountId/stats" element={<StatsPage />} />
          <Route path="positions" element={<PositionsPage />} />
          <Route path="strategies" element={<StrategiesPage />} />
          <Route path="strategies/:key" element={<StrategyDetailPage />} />
          <Route path="strategies/:key/:version/setup" element={<InstanceSetupPage />} />
          <Route path="instances/:instanceId" element={<PaperInstancePage />} />
          <Route path="instances/:instanceId/version" element={<VersioningPage />} />
          <Route path="backtest" element={<BacktestPage />} />
          <Route path="backtest/compare" element={<ComparePage />} />
          <Route path="backtest/:runId" element={<RunningBacktestPage />} />
          <Route path="backtest/:runId/result" element={<BacktestResultPage />} />
          <Route path="more" element={<MorePage />} />
          <Route path="news" element={<NewsPage />} />
          <Route path="sessions" element={<SessionsPage />} />
          <Route path="risk" element={<RiskProfilePage />} />
          <Route path="notifications" element={<NotificationsPage />} />
          <Route
            path="notifications/preferences"
            element={<NotificationPreferencesPage />}
          />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="settings/about" element={<AboutPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
        <Route
          element={
            <ConsentGate>
              <AdminLayout />
            </ConsentGate>
          }
        >
          <Route path="admin" element={<AdminDashboardPage />} />
          <Route path="admin/users" element={<AdminUsersPage />} />
          <Route path="admin/instances" element={<AdminInstancesPage />} />
          <Route path="admin/strategies" element={<AdminStrategiesPage />} />
          <Route path="admin/data" element={<AdminDataPage />} />
          <Route path="admin/news" element={<AdminNewsPage />} />
          <Route path="admin/logs" element={<AdminLogsPage />} />
          <Route path="admin/flags" element={<AdminFlagsPage />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
