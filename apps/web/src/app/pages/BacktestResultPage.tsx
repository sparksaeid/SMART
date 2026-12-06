/** Route wrapper for a finished backtest result. */

import { useParams } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { resultClient } from "../../features/backtest/result/client";
import { BacktestResult } from "../../features/backtest/result/BacktestResult";

export function BacktestResultPage() {
  const { token } = useAuth();
  const { runId } = useParams<{ runId: string }>();
  if (!token || !runId) {
    return null;
  }
  return <BacktestResult client={resultClient} token={token} runId={runId} />;
}
