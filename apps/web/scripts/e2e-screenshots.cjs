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

    await login(page);
    await page.waitForSelector("table.data-table tbody tr", { timeout: 60000 });
    await shot(page, vp, "02-board");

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
