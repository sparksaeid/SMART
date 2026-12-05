import { Navigate, Route, Routes } from "react-router-dom";

import { DesignRoute } from "../design/DesignRoute";
import { ConsentGate } from "../features/auth/ConsentGate";
import { NotificationPreferencesPage } from "../features/notifications/NotificationPreferencesPage";
import { NotificationsPage } from "../features/notifications/NotificationsPage";
import { BacktestPage } from "./pages/BacktestPage";
import { HomePage } from "./pages/HomePage";
import { MorePage } from "./pages/MorePage";
import { PositionsPage } from "./pages/PositionsPage";
import { StrategiesPage } from "./pages/StrategiesPage";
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
        <Route path="positions" element={<PositionsPage />} />
        <Route path="strategies" element={<StrategiesPage />} />
        <Route path="backtest" element={<BacktestPage />} />
        <Route path="more" element={<MorePage />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="notifications/preferences" element={<NotificationPreferencesPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
