/** Session window contracts mirroring the engine session config. */

export interface SessionWindow {
  start: string;
  end: string;
  close_positions: boolean;
}

export interface SessionConfig {
  timezone: string;
  windows: Record<number, SessionWindow[]>;
}

export const DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"] as const;

export function preset(name: "tokyo" | "london" | "new_york" | "overlap" | "24x5"): SessionConfig {
  const windows: Record<number, SessionWindow[]> = {};
  if (name === "24x5") {
    for (let day = 0; day < 5; day += 1) {
      windows[day] = [{ start: "00:00", end: "00:00", close_positions: false }];
    }
    return { timezone: "UTC", windows };
  }
  const zone =
    name === "tokyo" ? "Asia/Tokyo" : name === "new_york" ? "America/New_York" : "Europe/London";
  const range =
    name === "tokyo"
      ? ["09:00", "18:00"]
      : name === "new_york"
        ? ["08:00", "17:00"]
        : name === "overlap"
          ? ["13:00", "16:00"]
          : ["08:00", "17:00"];
  for (let day = 0; day < 5; day += 1) {
    windows[day] = [{ start: range[0], end: range[1], close_positions: false }];
  }
  return { timezone: zone, windows };
}

export function minutes(value: string): number {
  const [hour = "0", minute = "0"] = value.split(":");
  return Number(hour) * 60 + Number(minute);
}

export function splitWindow(window: SessionWindow): { start: number; end: number }[] {
  const start = minutes(window.start);
  const end = minutes(window.end);
  if (start === end) {
    return [{ start: 0, end: 1440 }];
  }
  if (end > start) {
    return [{ start, end }];
  }
  return [
    { start, end: 1440 },
    { start: 0, end },
  ];
}
