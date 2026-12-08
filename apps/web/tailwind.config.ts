import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "var(--color-bg)",
        surface: {
          1: "var(--color-surface-1)",
          2: "var(--color-surface-2)",
          3: "var(--color-surface-3)",
        },
        line: "var(--color-border)",
        ink: {
          1: "var(--color-text-1)",
          2: "var(--color-text-2)",
          3: "var(--color-text-3)",
        },
        accent: {
          DEFAULT: "var(--color-accent)",
          strong: "var(--color-accent-strong)",
          soft: "var(--color-accent-soft)",
        },
        positive: {
          DEFAULT: "var(--color-positive)",
          soft: "var(--color-positive-soft)",
        },
        negative: {
          DEFAULT: "var(--color-negative)",
          strong: "var(--color-negative-strong)",
          soft: "var(--color-negative-soft)",
        },
        warning: {
          DEFAULT: "var(--color-warning)",
          soft: "var(--color-warning-soft)",
        },
        info: {
          DEFAULT: "var(--color-info)",
          soft: "var(--color-info-soft)",
        },
        chart: {
          1: "var(--color-chart-1)",
          2: "var(--color-chart-2)",
          3: "var(--color-chart-3)",
          4: "var(--color-chart-4)",
          5: "var(--color-chart-5)",
          6: "var(--color-chart-6)",
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)"],
        fa: ["var(--font-fa)"],
        mono: ["var(--font-mono)"],
      },
      fontSize: {
        "large-title": [
          "var(--text-large-title)",
          { lineHeight: "var(--leading-large-title)", fontWeight: "var(--weight-large-title)" },
        ],
        title: [
          "var(--text-title)",
          { lineHeight: "var(--leading-title)", fontWeight: "var(--weight-title)" },
        ],
        headline: [
          "var(--text-headline)",
          { lineHeight: "var(--leading-headline)", fontWeight: "var(--weight-headline)" },
        ],
        body: [
          "var(--text-body)",
          { lineHeight: "var(--leading-body)", fontWeight: "var(--weight-body)" },
        ],
        caption: [
          "var(--text-caption)",
          { lineHeight: "var(--leading-caption)", fontWeight: "var(--weight-caption)" },
        ],
        "number-hero": [
          "var(--text-number-hero)",
          {
            lineHeight: "var(--leading-number-hero)",
            fontWeight: "var(--weight-number-hero)",
          },
        ],
        "number-md": [
          "var(--text-number-md)",
          { lineHeight: "var(--leading-number-md)", fontWeight: "var(--weight-number-md)" },
        ],
      },
      borderRadius: {
        button: "var(--radius-button)",
        card: "var(--radius-card)",
        input: "var(--radius-input)",
        sheet: "var(--radius-sheet)",
      },
      boxShadow: {
        sheet: "var(--shadow-sheet)",
      },
      transitionTimingFunction: {
        out: "var(--ease-out)",
      },
      zIndex: {
        header: "10",
        sheet: "40",
        toast: "50",
      },
    },
  },
  plugins: [],
} satisfies Config;
