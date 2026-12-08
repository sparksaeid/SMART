/** Measure First Contentful Paint under CDP network throttling. */
import { chromium } from "@playwright/test";
import { writeFileSync } from "node:fs";

const URL = process.env.SMART_WEB_URL ?? "http://127.0.0.1:4183";
const RUNS = Number(process.env.SMART_FCR_RUNS ?? "5");

const browser = await chromium.launch();
const samples = [];
try {
  for (let index = 0; index < RUNS; index += 1) {
    const context = await browser.newContext({
      viewport: { width: 390, height: 844 },
      locale: "en-US",
    });
    const page = await context.newPage();
    const client = await context.newCDPSession(page);
    await client.send("Network.enable");
    await client.send("Network.emulateNetworkConditions", {
      offline: false,
      latency: 150,
      downloadThroughput: (9 * 1024 * 1024) / 8,
      uploadThroughput: (1.5 * 1024 * 1024) / 8,
    });
    await page.addInitScript(() => window.localStorage.setItem("smart.language", "en"));
    await page.goto(URL, { waitUntil: "networkidle" });
    const fcp = await page.evaluate(() => {
      const entry = performance.getEntriesByName("first-contentful-paint")[0];
      return entry ? entry.startTime : null;
    });
    if (fcp !== null) {
      samples.push(fcp);
    }
    await context.close();
  }
} finally {
  await browser.close();
}

samples.sort((left, right) => left - right);
const median = samples[Math.floor(samples.length / 2)] ?? null;
const report = {
  url: URL,
  runs: samples.length,
  samples_ms: samples.map((value) => Math.round(value)),
  median_ms: median === null ? null : Math.round(median),
};
console.log(JSON.stringify(report, null, 2));
if (process.env.SMART_FCR_REPORT) {
  writeFileSync(process.env.SMART_FCR_REPORT, `${JSON.stringify(report, null, 2)}\n`);
}
