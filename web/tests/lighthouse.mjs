// Mobile Lighthouse on both routes. Usage: node tests/lighthouse.mjs <base-url> <out.json>
import { writeFileSync, mkdirSync } from "node:fs";
import { dirname } from "node:path";
import { chromium } from "@playwright/test";
import * as launcher from "chrome-launcher";
import lighthouse from "lighthouse";

const [base = "http://localhost:4173/the-case-for-flight/", out = "../results/audit/lighthouse.json"] = process.argv.slice(2);
const chrome = await launcher.launch({ chromePath: chromium.executablePath(), chromeFlags: ["--headless=new", "--no-sandbox"] });
const results = {};
try {
  for (const route of ["", "drone/", "decision/", "weather/", "network/", "evidence/"]) {
    const { lhr } = await lighthouse(base + route, { port: chrome.port, output: "json", logLevel: "error", onlyCategories: ["performance", "accessibility", "best-practices"] });
    const scores = Object.fromEntries(Object.entries(lhr.categories).map(([k, v]) => [k, Math.round(v.score * 100)]));
    const failing = Object.values(lhr.audits).filter((a) => a.score !== null && a.score < 0.9 && a.scoreDisplayMode !== "informative" && a.scoreDisplayMode !== "manual").map((a) => `${a.id}: ${a.displayValue ?? a.score}`);
    results[route || "home"] = { scores, lcp_ms: Math.round(lhr.audits["largest-contentful-paint"].numericValue), cls: +lhr.audits["cumulative-layout-shift"].numericValue.toFixed(3), failing };
  }
} finally {
  await chrome.kill();
}
mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, JSON.stringify(results, null, 2));
console.log(JSON.stringify(results, null, 2));
const ok = Object.values(results).every(({ scores }) => scores.performance >= 85 && scores.accessibility >= 95 && scores["best-practices"] >= 95);
process.exit(ok ? 0 : 1);
