/** Route wrapper for comparing two finished backtests. */

import { useAuth } from "../../features/auth/AuthContext";
import { Compare } from "../../features/backtest/result/Compare";
import { compareClient } from "../../features/backtest/result/compareClient";

export function ComparePage() {
  const { token } = useAuth();
  if (!token) {
    return null;
  }
  return <Compare client={compareClient} token={token} />;
}
