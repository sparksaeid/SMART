# Backtest metrics

All monetary values are `Decimal`; final metric fields are quantized to four decimals. Percentages
are expressed on a 0-100 scale. The risk-free rate is zero.

## Return and drawdown

- `net_profit = final_equity - initial_balance`
- `return_pct = net_profit / initial_balance * 100`
- Equity peak starts at the initial balance. For each equity point, `drawdown = peak - equity` and
  the maximum absolute and percentage drawdown are retained.

## Risk-adjusted returns

- Convert equity points to one value per UTC date (the last point of the day).
- Daily returns are `(current - previous) / previous`.
- `sharpe = mean(returns) / sample_stdev(returns) * sqrt(252)` when at least two returns and the
  deviation is positive, otherwise zero.
- `sortino = mean(returns) / downside_deviation * sqrt(252)`, where downside deviation is
  `sqrt(mean(min(return, 0)^2))` over all returns.

## Trades

- Wins have `pnl > 0`, losses have `pnl < 0`.
- `profit_factor = gross_wins / abs(gross_losses)`; null when there are no losses.
- `expectancy = net_pnl / trade_count`; `win_rate = wins / trade_count * 100`.
- `avg_win` and `avg_loss` are means of positive and negative trade P&Ls; average loss is negative.
- `avg_holding_minutes` is the mean entry-to-exit duration.
- `exposure = sum(trade durations) / (last equity time - first equity time)`, capped at 1.

## Breakdowns

- Monthly P&L groups trades by **exit** month in UTC (`YYYY-MM`).
- R distribution buckets: `<-2`, `-2..-1`, `-1..0`, `0..1`, `1..2`, `2..3`, `>3`; trades without an
  R multiple are skipped.
- Long/short, weekday and session groups expose trade count, wins, net P&L and win rate.
- Weekdays use the UTC entry time. Sessions use UTC entry hour: Asia `< 8`, London `8..12`,
  New York `13..20`, late `21..23`.
