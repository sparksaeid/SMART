/** Route wrapper for the new-backtest form. */

import { useAuth } from "../../features/auth/AuthContext";
import { NewBacktest } from "../../features/backtest/NewBacktest";
import { backtestClient } from "../../features/backtest/client";

export function BacktestPage() {
  const { token } = useAuth();
  if (!token) {
    return null;
  }
  return <NewBacktest client={backtestClient} token={token} />;
}
