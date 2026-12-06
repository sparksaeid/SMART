/** Route wrapper for a running backtest. */

import { useParams } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { runningBacktestClient } from "../../features/backtest/client";
import { RunningBacktest } from "../../features/backtest/RunningBacktest";

export function RunningBacktestPage() {
  const { token } = useAuth();
  const { runId } = useParams<{ runId: string }>();
  if (!token || !runId) {
    return null;
  }
  return <RunningBacktest client={runningBacktestClient} token={token} runId={runId} />;
}
