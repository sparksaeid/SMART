/** Build a branded result card and share it as a PNG. */

import { formatNumber } from "../../../lib/format";
import type { Language } from "../../../lib/i18n";
import { money, percent, signedMoney, toNumber } from "./metrics";
import type { BacktestSummaryDto } from "./types";

export interface ShareMetrics {
  symbol: string;
  timeframe: string;
  netProfit: number | null;
  returnPct: number | null;
  maxDrawdownPct: number | null;
  winRate: number | null;
  trades: number;
  finalEquity: number | null;
}

export interface ShareLabels {
  title: string;
  netProfit: string;
  returnLabel: string;
  maxDrawdown: string;
  winRate: string;
  trades: string;
  finalEquity: string;
  footer: string;
}

export interface ShareCard {
  headline: string;
  returnText: string;
  rows: { label: string; value: string }[];
}

export function shareMetrics(summary: BacktestSummaryDto): ShareMetrics {
  return {
    symbol: summary.symbol,
    timeframe: summary.timeframe,
    netProfit: toNumber(summary.net_profit),
    returnPct: toNumber(summary.return_pct),
    maxDrawdownPct: toNumber(summary.max_drawdown_pct),
    winRate: toNumber(summary.win_rate),
    trades: summary.trade_count,
    finalEquity: toNumber(summary.final_equity),
  };
}

export function shareFileName(runId: string): string {
  return `smart-${runId}.png`;
}

export function buildShareCard(
  summary: BacktestSummaryDto,
  labels: ShareLabels,
  language: Language,
): ShareCard {
  const metrics = shareMetrics(summary);
  return {
    headline: signedMoney(metrics.netProfit, language),
    returnText: `${labels.returnLabel} ${percent(metrics.returnPct, language, true)}`,
    rows: [
      {
        label: labels.maxDrawdown,
        value: percent(
          metrics.maxDrawdownPct === null ? null : -Math.abs(metrics.maxDrawdownPct),
          language,
        ),
      },
      {
        label: labels.winRate,
        value: percent(metrics.winRate, language),
      },
      {
        label: labels.trades,
        value: formatNumber(metrics.trades, language),
      },
      {
        label: labels.finalEquity,
        value: money(metrics.finalEquity, language),
      },
    ],
  };
}

interface ShareOptions {
  runId: string;
  summary: BacktestSummaryDto;
  labels: ShareLabels;
  language: Language;
}

export async function shareResultImage({
  runId,
  summary,
  labels,
  language,
}: ShareOptions): Promise<"shared" | "downloaded" | "canceled"> {
  const canvas = document.createElement("canvas");
  canvas.width = 1080;
  canvas.height = 1350;
  const context = canvas.getContext("2d");
  if (context === null) {
    throw new Error("canvas is unavailable");
  }
  const styles = getComputedStyle(document.documentElement);
  const token = (name: string, fallback: string) =>
    styles.getPropertyValue(name).trim() || fallback;
  const background = token("--color-bg", "#0b0f17");
  const surface = token("--color-surface-1", "#141a24");
  const border = token("--color-border", "#273041");
  const ink1 = token("--color-text-1", "#f7f9fc");
  const ink3 = token("--color-text-3", "#8a94a6");
  const accent = token("--color-accent", "#2f7bff");
  const positive = token("--color-positive", "#21c48a");
  const negative = token("--color-negative", "#ff3b5c");

  const card = buildShareCard(summary, labels, language);
  const metrics = shareMetrics(summary);
  const rtl = language === "fa";
  const margin = 96;

  context.fillStyle = background;
  context.fillRect(0, 0, canvas.width, canvas.height);
  roundRect(context, margin, 96, canvas.width - margin * 2, 1158, 48);
  context.fillStyle = surface;
  context.fill();
  context.strokeStyle = border;
  context.lineWidth = 2;
  context.stroke();
  context.fillStyle = accent;
  context.fillRect(rtl ? canvas.width - margin - 220 : margin, 152, 220, 8);

  context.direction = rtl ? "rtl" : "ltr";
  context.textAlign = rtl ? "right" : "left";
  const x = rtl ? canvas.width - margin - 48 : margin + 48;

  context.fillStyle = ink1;
  context.font = "700 44px Inter, Vazirmatn, sans-serif";
  context.fillText("SMART", x, 236);
  context.fillStyle = ink3;
  context.font = "500 30px Inter, Vazirmatn, sans-serif";
  context.fillText(`${metrics.symbol} · ${metrics.timeframe}`, x, 288);

  context.fillStyle = ink3;
  context.font = "500 32px Inter, Vazirmatn, sans-serif";
  context.fillText(labels.netProfit, x, 404);
  context.fillStyle = metrics.netProfit !== null && metrics.netProfit < 0 ? negative : positive;
  context.font = "700 104px Inter, Vazirmatn, sans-serif";
  drawLtr(context, card.headline, x, 520, rtl);
  context.fillStyle = ink1;
  context.font = "500 40px Inter, Vazirmatn, sans-serif";
  context.fillText(card.returnText, x, 594);

  const rowY = 760;
  card.rows.forEach((row, index) => {
    const column = index % 2;
    const line = Math.floor(index / 2);
    const rowX = rtl ? x - column * 470 : x + column * 470;
    const y = rowY + line * 190;
    context.textAlign = rtl ? "right" : "left";
    context.fillStyle = ink3;
    context.font = "500 28px Inter, Vazirmatn, sans-serif";
    context.fillText(row.label, rowX, y);
    context.fillStyle = ink1;
    context.font = "600 44px Inter, Vazirmatn, sans-serif";
    drawLtr(context, row.value, rowX, y + 56, rtl);
  });

  context.textAlign = rtl ? "right" : "left";
  context.fillStyle = ink3;
  context.font = "500 26px Inter, Vazirmatn, sans-serif";
  context.fillText(labels.footer, x, 1196);
  context.fillStyle = accent;
  context.fillRect(rtl ? canvas.width - margin - 220 : margin, 1216, 220, 6);

  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
  if (blob === null) {
    throw new Error("share image could not be generated");
  }
  const filename = shareFileName(runId);
  const file = new File([blob], filename, { type: "image/png" });
  try {
    if (
      typeof navigator !== "undefined" &&
      typeof navigator.share === "function" &&
      navigator.canShare?.({ files: [file] })
    ) {
      await navigator.share({ files: [file], title: labels.title });
      return "shared";
    }
    download(blob, filename);
    return "downloaded";
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      return "canceled";
    }
    throw error;
  }
}

function drawLtr(
  context: CanvasRenderingContext2D,
  value: string,
  x: number,
  y: number,
  rtl: boolean,
) {
  context.save();
  context.direction = "ltr";
  context.textAlign = rtl ? "right" : "left";
  context.fillText(value, x, y);
  context.restore();
}

function roundRect(
  context: CanvasRenderingContext2D,
  x: number,
  y: number,
  width: number,
  height: number,
  radius: number,
) {
  context.beginPath();
  context.moveTo(x + radius, y);
  context.lineTo(x + width - radius, y);
  context.quadraticCurveTo(x + width, y, x + width, y + radius);
  context.lineTo(x + width, y + height - radius);
  context.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
  context.lineTo(x + radius, y + height);
  context.quadraticCurveTo(x, y + height, x, y + height - radius);
  context.lineTo(x, y + radius);
  context.quadraticCurveTo(x, y, x + radius, y);
  context.closePath();
}

function download(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}
