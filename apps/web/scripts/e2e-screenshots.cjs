const { chromium } = require("playwright");
const fs = require("node:fs");
const path = require("node:path");

const BASE = process.env.WEB_URL ?? "http://127.0.0.1:3000";
const USER = process.env.SA_USER ?? "admin";
const PASS = process.env.SA_PASS ?? "admin1234";
const SYMBOL = process.env.SA_SYMBOL ?? "BTCUSDT";
const REPORT_ID = process.env.SA_REPORT_ID;
const OUT = path.join(__dirname, "..", ".screenshots");

const VIEWPORTS = [
  { name: "desktop", width: 1440, height: 900 },
  { name: "mobile", width: 390, height: 844 },
];

function log(...a) {
  console.log(new Date().toISOString().slice(11, 19), ...a);
}

async function login(page) {
  await page.goto(`${BASE}/login`);
  await page.fill("#login-username", USER);
  await page.fill("#login-password", PASS);
  await page.click('button[type="submit"]');
  await page.waitForURL(/\/board/, { timeout: 90000 });
}

async function shot(page, vp, name, fullPage = true) {
  await page.waitForTimeout(600);
  const file = path.join(OUT, `${name}-${vp.name}.png`);
  await page.screenshot({ path: file, fullPage });
  log("saved", file);
}

async function waitReport(page, id) {
  await page.goto(`${BASE}/reports/${id}`);
  await page.waitForFunction(
    () => !document.body.innerText.includes("[GENERATING]") && !document.body.innerText.includes("AUTHENTICATING"),
    null,
    { timeout: 240000, polling: 1000 },
  );
}

function fakeReport(status) {
  const now = new Date().toISOString();
  const names = ["price-structure", "derivatives-positioning", "cross-market-premium", "options-sentiment", "news-triage", "market-context", "portfolio-impact", "cross-validation", "devils-advocate"];
  const steps = [{ name: "snapshot", kind: "snapshot", status: "ok", started_at: now, finished_at: now, error: null }];
  names.forEach((name, i) => {
    const st = status === "failed" ? (i < 7 ? "ok" : i === 7 ? "error" : "pending") : i < 4 ? "ok" : i < 7 ? "running" : "pending";
    steps.push({ name, kind: "skill", status: name === "options-sentiment" ? "skipped" : st, started_at: st === "pending" ? null : now, finished_at: st === "ok" || st === "error" ? now : null, error: st === "error" ? "provider timeout after 60s" : null });
  });
  steps.push({ name: "report-writer", kind: "synthesis", status: "pending", started_at: null, finished_at: null, error: null });
  return {
    id: 900001, type: "coin_deep_dive", symbol: "ETHUSDT", status, error: status === "failed" ? "cross-validation: provider timeout after 60s" : null,
    provider: "mock", model: "mock-v1", is_mock: true, created_by: { id: 1, username: "admin" }, created_at: now, completed_at: null,
    snapshot_id: 1, agent: "coin-deep-dive", agent_version: "1.0.0", skill_versions: {}, steps, output: null, validation: null, evidence: [],
    feedback: { useful: 0, not_useful: 0, adopted: 0, mine: null },
  };
}

async function warningShot(page, vp, id) {
  const pattern = `**/api/reports/${id}`;
  await page.route(pattern, async (route) => {
    const res = await route.fetch();
    const json = await res.json();
    json.validation = {
      ...(json.validation ?? { numbers_total: 10, numbers_traced: 10, unknown_evidence_ids: [] }),
      passed: false,
      numbers_traced: (json.validation?.numbers_total ?? 10) - 1,
      untraced: ["3.12%"],
      warnings: [
        { kind: "direction", token: "1.57%", message: "「下降」後接的數字對應到正值證據 deriv.oi_change_24h_pct" },
        { kind: "news_number", token: "$50,000", message: "只在新聞標題中出現，沒有對應的數值證據" },
      ],
    };
    await route.fulfill({ response: res, json });
  });
  await page.goto(`${BASE}/reports/${id}`);
  await page.getByText("[CHECK FAILED]").first().waitFor({ timeout: 30000 });
  await shot(page, vp, "07-report-warnings-stub", false);
  await page.unroute(pattern);
}

async function stateShots(page, vp) {
  for (const status of ["running", "failed"]) {
    await page.route("**/api/reports/900001", (route) => route.fulfill({ json: fakeReport(status) }));
    await page.goto(`${BASE}/reports/900001`);
    await page.getByText(status === "running" ? "[GENERATING]" : "REPORT FAILED").first().waitFor({ timeout: 30000 });
    await shot(page, vp, `07-report-${status}-stub`, false);
    await page.unroute("**/api/reports/900001");
  }
}

async function run() {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  let reportId = REPORT_ID;
  const errors = [];
  for (const vp of VIEWPORTS) {
    const ctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    page.on("pageerror", (e) => errors.push(`[${vp.name}] pageerror: ${e.message}`));
    page.on("console", (m) => m.type() === "error" && errors.push(`[${vp.name}] console: ${m.text()}`));

    await page.goto(`${BASE}/login`);
    await page.waitForSelector("#login-username");
    await shot(page, vp, "01-login", false);
    await page.fill("#login-username", USER);
    await page.fill("#login-password", "wrong-password");
    await page.click('button[type="submit"]');
    await page.getByText("[ERROR]").first().waitFor({ timeout: 30000 });
    await shot(page, vp, "01-login-error", false);

    await login(page);
    await page.waitForSelector("table.data-table tbody tr", { timeout: 60000 });
    await shot(page, vp, "02-board");

    if (vp.name === "desktop") {
      const search = page.getByRole("combobox");
      await search.fill("ADA");
      await page.getByRole("option", { name: /ADAUSDT/ }).first().waitFor({ timeout: 30000 });
      await shot(page, vp, "02-board-search", false);
      await search.press("Enter");
      await page.getByRole("link", { name: /ADA\/USDT/ }).waitFor({ timeout: 60000 });
      log("watchlist add OK");
      await page.getByRole("button", { name: "從觀察清單移除 ADAUSDT" }).click();
      await page.getByRole("link", { name: /ADA\/USDT/ }).waitFor({ state: "detached", timeout: 60000 });
      log("watchlist remove OK");
    }

    await page.goto(`${BASE}/coins/${SYMBOL}`);
    await page.waitForSelector('[aria-label="K 線與成交量圖"] canvas', { timeout: 60000 });
    await page.getByRole("button", { name: /建立資料快照/ }).click();
    await page.waitForSelector("text=/SNAPSHOT #\\d+/", { timeout: 120000 }).catch(() => log("snapshot did not appear"));
    await shot(page, vp, "03-coin");
    await page.evaluate(() => window.scrollTo(0, 0));
    await shot(page, vp, "03-coin-top", false);

    if (!reportId && vp.name === "desktop") {
      await page.getByRole("button", { name: /產生深度報告/ }).click();
      await page.waitForURL(/\/reports\/\d+/, { timeout: 60000 });
      reportId = page.url().split("/").pop();
      log("report", reportId);
      await page.waitForTimeout(1200);
      await shot(page, vp, "04-report-generating", false);
    }
    if (reportId) {
      await waitReport(page, reportId);
      await shot(page, vp, "05-report");
      await page.evaluate(() => window.scrollTo(0, 0));
      await shot(page, vp, "05-report-top", false);
      const chip = page.locator(".evidence-chip").first();
      await chip.hover();
      await page.waitForTimeout(400);
      await shot(page, vp, "05-report-tooltip", false);
      const chipId = await chip.innerText();
      await chip.click();
      await page.locator(".evidence-highlight").first().waitFor({ timeout: 5000 });
      log("evidence chip →", chipId, "highlighted in rail");
      await page.waitForTimeout(500);
      await shot(page, vp, "05-report-chip-click", false);
      if (vp.name === "desktop") {
        await page.goto(`${BASE}/reports/${reportId}`);
        const useful = page.getByRole("button", { name: /有用/ });
        await useful.click();
        await page.waitForFunction(() => {
          const b = [...document.querySelectorAll("button")].find((x) => x.textContent?.includes("有用"));
          return b?.getAttribute("aria-pressed") === "true";
        }, null, { timeout: 15000 });
        log("feedback useful OK");
      }
      await warningShot(page, vp, reportId);
    }

    await stateShots(page, vp);

    if (vp.name === "desktop") {
      await page.goto(`${BASE}/board`);
      await page.waitForSelector("table.data-table tbody tr", { timeout: 60000 });
      await page.getByRole("button", { name: /產生每日晨報/ }).click();
      await page.waitForURL(/\/reports\/\d+/, { timeout: 60000 });
      const briefId = page.url().split("/").pop();
      await waitReport(page, briefId);
      await page.getByText("每日晨報").first().waitFor();
      log("daily brief", briefId, "OK");
      await shot(page, vp, "08-daily-brief");
    }

    await page.goto(`${BASE}/reports`);
    await page.locator("table.data-table tbody tr").or(page.getByText(/NO SIGNAL/)).first().waitFor({ timeout: 30000 });
    await shot(page, vp, "06-reports", false);
    await ctx.close();
  }
  await browser.close();
  if (errors.length) {
    console.log("--- browser errors ---");
    for (const e of [...new Set(errors)]) console.log(e);
  }
}

run().catch((e) => {
  console.error(e);
  process.exit(1);
});
