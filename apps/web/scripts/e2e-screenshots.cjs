const { chromium } = require("playwright");
const fs = require("node:fs");
const path = require("node:path");

const BASE = process.env.WEB_URL ?? "http://127.0.0.1:3000";
const USER = process.env.SA_USER ?? "admin";
const PASS = process.env.SA_PASS ?? "admin1234";
const SYMBOL = process.env.SA_SYMBOL ?? "BTCUSDT";
const REPORT_ID = process.env.SA_REPORT_ID;
const ONLY = process.env.SA_ONLY;
const OUT = path.join(__dirname, "..", ".screenshots");

const VIEWPORTS = [
  { name: "desktop", width: 1440, height: 900 },
  { name: "mobile", width: 390, height: 844, hasTouch: true },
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
        { kind: "wording", token: "这", message: "出現簡體字「这」" },
        { kind: "wording", token: "保證", message: "確定性語氣用詞「保證」" },
        { kind: "future_kind", token: "<b>x</b>", message: "未知種類也以純文字顯示" },
      ],
    };
    await route.fulfill({ response: res, json });
  });
  await page.goto(`${BASE}/reports/${id}`);
  await page.getByText("[CHECK FAILED]").first().waitFor({ timeout: 30000 });
  await page.getByText("其他（future_kind）").first().waitFor();
  await shot(page, vp, "07-report-warnings-stub", false);
  await page.unroute(pattern);

  await page.route(pattern, async (route) => {
    const res = await route.fetch();
    const json = await res.json();
    const total = json.validation?.numbers_total ?? 10;
    json.validation = {
      passed: true,
      numbers_total: total,
      numbers_traced: total,
      untraced: [],
      unknown_evidence_ids: [],
      warnings: [
        { kind: "wording", token: "们", message: "出現簡體字「们」" },
        { kind: "wording", token: "必漲", message: "確定性語氣用詞「必漲」" },
      ],
    };
    await route.fulfill({ response: res, json });
  });
  await page.goto(`${BASE}/reports/${id}`);
  await page.getByText("用詞").first().waitFor({ timeout: 30000 });
  await shot(page, vp, "07-report-wording-stub", false);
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

function todayTpe() {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Taipei", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
}

async function latestDeepDive(page) {
  const res = await page.request.get(`${BASE}/api/reports?type=coin_deep_dive&symbol=${SYMBOL}&limit=10`);
  const rows = res.ok() ? await res.json() : [];
  return rows.find((r) => r.status === "completed")?.id;
}

async function logDecision(page, vp, { action, thesis, invalidation, reviewAt, tags, shotName }) {
  const dialog = page.getByRole("dialog");
  await dialog.waitFor();
  if (shotName) await shot(page, vp, `${shotName}-empty`, false);
  await dialog.locator("select").first().selectOption(action);
  await dialog.getByPlaceholder("為什麼做這個決定？依據哪些證據？").fill(thesis);
  if (invalidation) await dialog.getByPlaceholder("什麼情況代表我錯了？").fill(invalidation);
  if (reviewAt) await dialog.locator('input[type="date"]').fill(reviewAt);
  if (tags) await dialog.getByPlaceholder("swing, macro").fill(tags);
  if (shotName) await shot(page, vp, `${shotName}-filled`, false);
  await dialog.getByRole("button", { name: /^LOG DECISION/ }).click();
  await dialog.waitFor({ state: "detached", timeout: 30000 });
}

async function decisionFlow(page, vp, reportId) {
  if (vp.name === "desktop") {
    if (reportId) {
      await waitReport(page, reportId);
      await page.getByRole("button", { name: /記錄決策/ }).click();
      await logDecision(page, vp, {
        action: "open_short",
        thesis: "報告指出資金費率偏高且 OI 創高，多方槓桿擁擠；價格在前高下方量縮，先以小部位試空。",
        invalidation: "4h 收盤站上前高且資金費率轉負。",
        reviewAt: todayTpe(),
        tags: "swing, e2e",
        shotName: "09-decision-dialog",
      });
      log("decision from report OK");
    }
    await page.goto(`${BASE}/coins/${SYMBOL}`);
    await page.getByRole("button", { name: /記錄決策/ }).click();
    await logDecision(page, vp, { action: "hold", thesis: "現貨部位續抱，等待下一份深度報告再評估。", tags: "spot" });
    log("decision from coin OK");

    await page.goto(`${BASE}/decisions`);
    await page.getByRole("button", { name: /記錄決策/ }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByPlaceholder("BTCUSDT").fill("ZZZZUSDT");
    await dialog.locator("select").first().selectOption("stand_aside");
    await dialog.getByPlaceholder("為什麼做這個決定？依據哪些證據？").fill("e2e：不存在的交易對應回 unknown_symbol。");
    await dialog.getByRole("button", { name: /^LOG DECISION/ }).click();
    await dialog.getByText(/找不到此交易對/).waitFor({ timeout: 20000 });
    await shot(page, vp, "09-decision-unknown-symbol", false);
    await page.keyboard.press("Escape");
    log("unknown_symbol mapped OK");
  }

  if (vp.name === "mobile" && reportId) {
    await waitReport(page, reportId);
    await page.getByRole("button", { name: /記錄決策/ }).click();
    await page.getByRole("dialog").waitFor();
    await shot(page, vp, "09-decision-dialog-empty", false);
    await page.keyboard.press("Escape");
  }

  await page.goto(`${BASE}/decisions`);
  await page.getByText("ENTRIES").first().or(page.getByText(/NO SIGNAL/).first()).waitFor({ timeout: 30000 });
  await shot(page, vp, "10-decisions");

  const open = vp.name === "desktop" ? page.locator("table.data-table tbody tr button").first() : page.locator('ol[aria-label="決策列表"] button').first();
  if (await open.count()) {
    await open.click();
    await page.getByRole("dialog").waitFor();
    await page.waitForTimeout(500);
    await shot(page, vp, "10-decision-drawer", false);
    if (vp.name === "desktop") {
      const drawer = page.getByRole("dialog");
      await drawer.locator("select").selectOption("closed");
      await drawer.getByPlaceholder("結果如何？當初的判斷哪裡對、哪裡錯？").fill("續抱期間未觸發失效條件，依計畫結束。");
      await drawer.getByRole("button", { name: /SAVE/ }).click();
      await drawer.locator(".badge", { hasText: "CLOSED" }).first().waitFor({ timeout: 15000 });
      log("decision PATCH closed OK");
      await shot(page, vp, "10-decision-drawer-closed", false);
    }
    await page.keyboard.press("Escape");
  }

  if (vp.name === "desktop") {
    const mePattern = "**/api/auth/me";
    await page.route(mePattern, async (route) => {
      const res = await route.fetch();
      const me = await res.json();
      await route.fulfill({ response: res, json: { ...me, role: "researcher" } });
    });
    const res = await page.request.get(`${BASE}/api/decisions?limit=1`);
    const firstId = res.ok() ? (await res.json())[0]?.id : undefined;
    await page.goto(`${BASE}/decisions${firstId ? `?id=${firstId}` : ""}`);
    await page.getByText("READ ONLY").first().waitFor({ timeout: 30000 });
    if (firstId) await page.getByRole("dialog").getByText("研究員為唯讀").waitFor({ timeout: 15000 });
    await shot(page, vp, "12-decisions-researcher-stub", false);
    log("researcher read-only view OK");
    await page.unroute(mePattern);
  }

  if (vp.name === "mobile") {
    await page.getByRole("button", { name: "更多頁面" }).click();
    await page.getByRole("dialog").waitFor();
    await shot(page, vp, "11-nav-more-sheet", false);
    await page.keyboard.press("Escape");
  }
}

const RADAR_ROUTE = /\/api\/radar(\?|$)/;

function fakeRadar(kind, scope) {
  const as_of = new Date().toISOString();
  const scanned = scope ? [scope] : ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XYZUSDT"];
  if (kind === "clear") return { as_of, scanned: scanned.filter((s) => s !== "XYZUSDT"), errors: [], events: [] };
  const hoursAgo = (h) => new Date(Date.now() - h * 3_600_000).toISOString();
  const ev = (o) => ({ observed_at: as_of, first_seen_at: hoursAgo(0.2), direction_hint: null, ...o });
  const events = [
    ev({
      id: "stablecoin_depeg:market", signal: "stablecoin_depeg", title: "USDT 偏離 1 美元", symbol: null, severity: "high",
      detail: "USDT/USD 0.9921，偏離 0.79%，超過 0.5% 門檻。",
      evidence: [{ id: "cross.usdt_usd", label: "USDT/USD 價格", value: 0.9921, unit: "USD" }],
    }),
    ev({
      id: "exchange_hack:binance", signal: "exchange_hack", title: "交易所疑似遭駭：Binance", symbol: null, severity: "high", direction_hint: "bearish",
      first_seen_at: hoursAgo(3.4),
      detail: "24 小時內兩家媒體標題指出 Binance 熱錢包遭駭，出金可能暫停。",
      evidence: [
        { id: "news.item_1", label: "新聞 1（CoinDesk）", value: "Binance hot wallet hacked, withdrawals paused", unit: "text" },
        { id: "news.item_4", label: "新聞 4（The Block）", value: "Exchange Binance confirms security breach", unit: "text" },
      ],
    }),
    ev({
      id: "exchange_hack:binance:BNBUSDT", signal: "exchange_hack", title: "平台幣曝險：Binance 疑似遭駭", symbol: "BNBUSDT", severity: "high", direction_hint: "bearish",
      first_seen_at: hoursAgo(3.4),
      detail: "BNB 為 Binance 平台幣，交易所遭駭可能影響其價格。",
      evidence: [{ id: "news.item_1", label: "新聞 1（CoinDesk）", value: "Binance hot wallet hacked, withdrawals paused", unit: "text" }],
    }),
    ev({
      id: "hack_news:ETHUSDT", signal: "hack_news", title: "ETH 疑似駭客／漏洞事件（待確認）", symbol: "ETHUSDT", severity: "medium", direction_hint: "bearish",
      detail: "48 小時內一家媒體標題同時提到 exploit 與 ETH，尚待其他來源確認。",
      evidence: [{ id: "news.item_2", label: "新聞 2（CoinDesk）", value: "DeFi lending protocol exploit drains $40M in ETH", unit: "text" }],
    }),
    ev({
      id: "funding_extreme:BTCUSDT", signal: "funding_extreme", title: "資金費率處於 30 日極端", symbol: "BTCUSDT", severity: "medium", direction_hint: "bearish",
      detail: "資金費率位於 30 日第 99 百分位，年化 54.8%，多方槓桿擁擠。",
      evidence: [
        { id: "deriv.funding_rate_pctl_30d", label: "資金費率 30 日百分位", value: 99, unit: "index" },
        { id: "deriv.funding_annualized", label: "年化資金費率", value: 54.8, unit: "%" },
      ],
    }),
    ev({
      id: "range_break:SOLUSDT", signal: "range_break", title: "盤中放量突破 30 日區間", symbol: "SOLUSDT", severity: "medium", direction_hint: "bullish",
      detail: "價格 182.4 高於 30 日高點 178.9，成交量 z 分數 2.6。",
      evidence: [
        { id: "price.last", label: "最新價", value: 182.4, unit: "USDT" },
        { id: "price.high_30d", label: "30 日最高價", value: 178.9, unit: "USDT" },
        { id: "price.volume_zscore_24h", label: "24 小時成交額 z 分數", value: 2.6, unit: "z" },
      ],
    }),
    ev({
      id: "coinbase_premium_extreme:BTCUSDT", signal: "coinbase_premium_extreme", title: "Coinbase 溢價偏高", symbol: "BTCUSDT", severity: "low", direction_hint: "bullish",
      detail: "調整後 Coinbase 溢價 +0.12%，超過 0.1% 門檻。",
      evidence: [{ id: "cross.coinbase_premium_adj_pct", label: "Coinbase 溢價（調整後）", value: 0.12, unit: "%" }],
    }),
  ];
  return {
    as_of,
    scanned,
    errors: scope ? [] : [{ symbol: "XYZUSDT", message: "binance_spot: HTTP 400 Invalid symbol" }],
    events: scope ? events.filter((e) => e.symbol === scope || e.symbol === null) : events,
  };
}

async function stubRadar(page, kind) {
  await page.unroute(RADAR_ROUTE);
  await page.route(RADAR_ROUTE, (route) => {
    const scope = new URL(route.request().url()).searchParams.get("symbols");
    return route.fulfill({ json: fakeRadar(kind, scope) });
  });
}

async function showRadar(page) {
  const panel = page.locator('section[aria-label="事件雷達"]');
  await panel.getByText(/ALL CLEAR|雷達只標示異常/).first().waitFor({ timeout: 60000 });
  await panel.evaluate((n) => window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 48));
  return panel;
}

async function chartFlow(page, vp) {
  await page.goto(`${BASE}/coins/${SYMBOL}`);
  const panel = page.locator("section", { has: page.getByRole("group", { name: "K 線週期" }) }).first();
  await panel.locator("canvas").first().waitFor({ timeout: 60000 });
  await panel.evaluate((n) => window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 48));
  await page.waitForTimeout(800);
  await shot(page, vp, "15-coin-chart", false);
  const toggle = panel.getByRole("button", { name: /TABLE/ });
  await toggle.click();
  const controls = await toggle.getAttribute("aria-controls");
  if ((await toggle.getAttribute("aria-pressed")) !== "true" || !controls) throw new Error("TABLE toggle missing aria-pressed/aria-controls");
  await page.locator(`[id="${controls}"]`).waitFor({ timeout: 10000 });
  await shot(page, vp, "15-coin-chart-table", false);
  await toggle.click();
  log("chart TABLE toggle in panel actions OK");
}

const DECISIONS_ROUTE = /\/api\/decisions(\/\d+)?(\?|$)/;
const OUTCOMES = [
  { hit: true, ret_since_pct: -1.84, frozen: true, matured: true },
  { hit: false, ret_since_pct: 0.62, frozen: false, matured: false },
  { hit: null, ret_since_pct: null, frozen: false, matured: true },
];

function withOutcome(d, i) {
  if (d.report_id == null || d.report_outcome) return d;
  return { ...d, report_outcome: { direction: d.report_direction ?? "bearish", ...OUTCOMES[(i + 1) % OUTCOMES.length] } };
}

async function outcomeFlow(page, vp) {
  await page.route(DECISIONS_ROUTE, async (route) => {
    if (route.request().method() !== "GET") return route.continue();
    const res = await route.fetch();
    const body = await res.json();
    if (!Array.isArray(body)) return route.fulfill({ response: res, json: withOutcome(body, body.id ?? 0) });
    const rid = Number(new URL(route.request().url()).searchParams.get("report_id")) || null;
    const rows = rid ? body.filter((d) => d.report_id === rid) : body;
    return route.fulfill({ response: res, json: rows.map((d) => withOutcome(d, d.id)) });
  });
  const res = await page.request.get(`${BASE}/api/decisions?limit=100`);
  const rows = res.ok() ? await res.json() : [];
  const linked = rows.find((d) => d.report_id != null);
  await page.goto(`${BASE}/decisions`);
  await page.getByText("ENTRIES").first().waitFor({ timeout: 30000 });
  await shot(page, vp, "16-decisions-outcome-stub", false);
  if (linked) {
    await page.goto(`${BASE}/decisions?report=${linked.report_id}&id=${linked.id}`);
    await page.getByRole("dialog").getByLabel("報告結果").waitFor({ timeout: 15000 });
    await shot(page, vp, "16-decision-drawer-outcome-stub", false);
    await page.keyboard.press("Escape");
    await page.getByText(`REPORT #${linked.report_id}`).first().waitFor();
    await shot(page, vp, "16-decisions-report-filter-stub", false);
    await page.getByRole("button", { name: `清除報告 #${linked.report_id} 篩選` }).click();
    await page.waitForFunction(() => !location.search.includes("report="), null, { timeout: 10000 });
    log("decision outcome + report filter OK");
  }
  await page.unroute(DECISIONS_ROUTE);
}

async function radarFlow(page, vp) {
  await page.goto(`${BASE}/board`);
  const live = await showRadar(page);
  await shot(page, vp, "13-board-radar-live", false);
  const liveLink = live.locator('ul[aria-label="雷達事件"] a').first();
  if (await liveLink.count()) {
    await liveLink.click();
    await page.waitForURL(/\/coins\//, { timeout: 30000 });
    await showRadar(page);
    await shot(page, vp, "14-coin-radar-live", false);
    log("live radar event → coin page", page.url().split("/").pop());
  }

  await stubRadar(page, "clear");
  await page.goto(`${BASE}/board`);
  await (await showRadar(page)).getByText("ALL CLEAR").waitFor();
  await shot(page, vp, "13-board-radar-clear-stub", false);

  await stubRadar(page, "high");
  await page.goto(`${BASE}/board`);
  const panel = await showRadar(page);
  await panel.getByText("HIGH").first().waitFor();
  await panel.locator("li", { hasText: "交易所疑似遭駭：Binance" }).getByText("MARKET").waitFor();
  await panel.locator("li", { hasText: "平台幣曝險" }).getByText("持續 3h").waitFor();
  await shot(page, vp, "13-board-radar-high-stub", false);
  if (vp.name === "desktop") {
    await panel.locator(".evidence-chip", { hasText: "news.item_2" }).hover();
    await page.waitForTimeout(400);
    await shot(page, vp, "13-board-radar-tooltip-stub", false);
  }
  const chip = panel.locator(".evidence-chip", { hasText: "deriv.funding_rate_pctl_30d" });
  if (vp.hasTouch) await chip.tap();
  else await chip.click();
  await panel.getByRole("region", { name: "證據 deriv.funding_rate_pctl_30d" }).waitFor({ timeout: 5000 });
  await page.waitForTimeout(500);
  if (!page.url().endsWith("/board")) throw new Error(`chip tap navigated to ${page.url()}`);
  await chip.evaluate((n) => window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 200));
  await shot(page, vp, "13-board-radar-chip-tap-stub", false);
  log("radar chip", vp.hasTouch ? "tap" : "click", "→ inline value, no navigation OK");
  await panel.locator("li", { hasText: "平台幣曝險" }).first().click({ position: { x: 8, y: 8 } });
  await page.waitForURL(/\/coins\/BNBUSDT/, { timeout: 30000 });
  log("radar row → coin page OK");

  await page.goto(`${BASE}/coins/${SYMBOL}`);
  await (await showRadar(page)).getByText("HIGH").first().waitFor();
  await shot(page, vp, "14-coin-radar-stub", false);
  await page.unroute(RADAR_ROUTE);
  log("radar stubs OK");
}

async function run() {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  let reportId = REPORT_ID;
  const errors = [];
  for (const vp of VIEWPORTS) {
    const ctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height }, deviceScaleFactor: 1, hasTouch: Boolean(vp.hasTouch) });
    const page = await ctx.newPage();
    page.on("pageerror", (e) => errors.push(`[${vp.name}] pageerror: ${e.message}`));
    page.on("console", (m) => m.type() === "error" && errors.push(`[${vp.name}] console: ${m.text()}`));

    if (ONLY === "outcome") {
      await login(page);
      await outcomeFlow(page, vp);
      await ctx.close();
      continue;
    }

    if (ONLY === "chart") {
      await login(page);
      await chartFlow(page, vp);
      await ctx.close();
      continue;
    }

    if (ONLY === "warnings") {
      await login(page);
      const id = reportId ?? (await latestDeepDive(page));
      if (id) await warningShot(page, vp, id);
      await ctx.close();
      continue;
    }

    if (ONLY === "radar") {
      await login(page);
      await radarFlow(page, vp);
      await ctx.close();
      continue;
    }

    if (ONLY === "decisions") {
      await login(page);
      reportId = reportId ?? (await latestDeepDive(page));
      await decisionFlow(page, vp, reportId);
      await ctx.close();
      continue;
    }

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

    await decisionFlow(page, vp, reportId);
    await radarFlow(page, vp);
    await chartFlow(page, vp);
    await outcomeFlow(page, vp);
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
