import { Navigate, Route, Routes } from "react-router-dom";

import { DesignRoute } from "../design/DesignRoute";
import { ConsentGate } from "../features/auth/ConsentGate";
import { NotificationPreferencesPage } from "../features/notifications/NotificationPreferencesPage";
import { NotificationsPage } from "../features/notifications/NotificationsPage";
import { AboutPage } from "../features/settings/AboutPage";
import { AdminStrategiesPage } from "./pages/AdminStrategiesPage";
import { AdminDataPage } from "./pages/AdminDataPage";
import { AdminNewsPage } from "./pages/AdminNewsPage";
import { AdminLogsPage } from "./pages/AdminLogsPage";
import {
  AdminDashboardPage,
  AdminFlagsPage,
  AdminInstancesPage,
  AdminUsersPage,
} from "./pages/AdminPages";
import { AdminLayout } from "../features/admin/shell/AdminLayout";
import { RiskProfilePage } from "./pages/RiskProfilePage";
import { SettingsPage } from "../features/settings/SettingsPage";
import { AddAccountPage } from "./pages/AddAccountPage";
import { SessionsPage } from "./pages/SessionsPage";
import { AccountDetailPage } from "./pages/AccountDetailPage";
import { AccountsPage } from "./pages/AccountsPage";
import { BacktestPage } from "./pages/BacktestPage";
import { HistoryPage } from "./pages/HistoryPage";
import { PositionsAccountPage } from "./pages/PositionsAccountPage";
import { StatsPage } from "./pages/StatsPage";
import { BacktestResultPage } from "./pages/BacktestResultPage";
import { ComparePage } from "./pages/ComparePage";
import { HomePage } from "./pages/HomePage";
import { InstanceSetupPage } from "./pages/InstanceSetupPage";
import { MorePage } from "./pages/MorePage";
import { NewsPage } from "./pages/NewsPage";
import { PaperInstancePage } from "./pages/PaperInstancePage";
import { PositionsPage } from "./pages/PositionsPage";
import { RunningBacktestPage } from "./pages/RunningBacktestPage";
import { StrategiesPage } from "./pages/StrategiesPage";
import { StrategyDetailPage } from "./pages/StrategyDetailPage";
import { VersioningPage } from "./pages/VersioningPage";
import { Shell } from "./Shell";

export function AppRoutes() {
  return (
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
        <Route path="notifications/preferences" element={<NotificationPreferencesPage />} />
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
  );
}
