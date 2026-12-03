from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from sniffalpha.services import radar

from .conftest import CSRF


def ago(**delta: float) -> str:
    return (datetime.now(UTC) - timedelta(**delta)).strftime("%Y-%m-%dT%H:%M:%SZ")


NOW = ago(seconds=0)


def item(eid: str, value: Any, unit: str = "%", meta: dict | None = None, as_of: str | None = None) -> dict:
    t = as_of or NOW
    return {"id": eid, "group": eid.split(".")[0], "label": eid, "value": value, "unit": unit,
            "source": "test", "as_of": t, "observed_at": t, "meta": meta or {}}


def news(n: int, title: str, source: str, hours_ago: float = 1) -> dict:
    published = ago(hours=hours_ago)
    return item(f"news.item_{n}", title, "text",
                {"source": source, "url": "u", "published_at": published, "summary": ""}, published)


def signals(items: list[dict], symbol: str = "SOLUSDT", base: str = "SOL") -> dict[str, dict]:
    return {e["signal"]: e for e in radar.coin_events(symbol, base, items)}


PCTL_META = {"samples": 90, "ties": 5, "coverage_days": 30}


def test_stablecoin_depeg() -> None:
    hit = radar.stablecoin_depeg(radar._Ev([item("cross.usdt_usd", 0.9932, "USD")]))
    assert hit and hit["severity"] == "high" and hit["symbol"] is None and hit["direction_hint"] is None
    assert "0.9932 USD" in hit["detail"] and "折價" in hit["title"] and hit["id"] == "stablecoin_depeg:market"
    premium = radar.stablecoin_depeg(radar._Ev([item("cross.usdt_usd", 1.0061, "USD")]))
    assert premium and premium["severity"] == "medium" and "溢價" in premium["title"]
    for value in (0.99875, 0.9951, 1.0049, None):
        assert radar.stablecoin_depeg(radar._Ev([item("cross.usdt_usd", value, "USD")])) is None, value


def test_hack_news_severity_and_keywords() -> None:
    one = signals([news(1, "Solana DeFi protocol drained of $5M", "CoinDesk"), news(2, "SOL ETF filing", "Decrypt")])
    hit = one["hack_news"]
    assert hit["severity"] == "medium" and hit["title"].endswith("（待確認）") and hit["direction_hint"] == "bearish"
    assert [e["id"] for e in hit["evidence"]] == ["news.item_1"]
    two = signals([news(1, "Solana bridge exploited", "CoinDesk"), news(3, "Solana 跨鏈橋遭駭", "Decrypt")])
    assert two["hack_news"]["severity"] == "high" and "（待確認）" not in two["hack_news"]["title"]
    old = signals([news(1, "Solana bridge exploit", "CoinDesk"), news(2, "Solana exploit recap", "Decrypt", 30)])
    assert old["hack_news"]["severity"] == "medium" and old["hack_news"]["title"].endswith("（待確認）")
    btc = signals([news(1, "Bitcoin Core node bug exploited", "CoinDesk"), news(2, "Bitcoin network hacked", "Decrypt")],
                  "BTCUSDT", "BTC")
    assert btc["hack_news"]["severity"] == "medium"
    for title in ("SOL breaches $300", "Solana hackathon winners", "Court orders Solana hackers to pay",
                  "DeFi protocol drained of $5M", "Solana hits new high"):
        assert "hack_news" not in signals([news(1, title, "CoinDesk")]), title
    assert "hack_news" in signals([news(1, "Solana wallet provider reports data breach", "CoinDesk")])
    assert "hack_news" in signals([news(1, "Hackers drain $11M from FOO Protocol", "CoinDesk")], "FOOUSDT", "FOO")


HACK_CASES = [
    ("Solana lending protocol Lumen Finance exploited for $40M", "SOL", "victim"),
    ("Ethereum client bug exploited, some validators knocked offline", "ETH", "victim"),
    ("FOO Protocol treasury drained of $11M in multisig attack", "FOO", "victim"),
    ("Hackers drain $11M from FOO Protocol", "FOO", "victim"),
    ("Exchange halts withdrawals following $50M exploit on Solana bridge", "SOL", "victim"),
    ("Solana bridge hacked, $20M drained", "SOL", "victim"),
    ("Solana 跨鏈橋遭駭", "SOL", "victim"),
    ("Audited Solana lending protocol Lumen exploited for $12M", "SOL", "victim"),
    ("FOO Protocol discloses $5M exploit, pauses contracts", "FOO", "victim"),
    ("Solana fixed-rate protocol Lumen drained of $3M", "SOL", "victim"),
    ("ZedEx hacked; attacker dumps stolen FOO tokens", "FOO", "stolen_dump"),
    ("ZedEx hack rattles FOO holders", "FOO", "incidental"),
    ("ZedEx hack: FOO holders brace for volatility", "FOO", None),
    ("EXCLUSIVE: How THORChain reopened Ether trading after the $1.5B Bybit hack", "ETH", None),
    ("ZedEx hacked; attacker swaps stolen funds into ETH", "ETH", None),
    ("Lumen Finance exploiter sentenced to 5 years over Solana DeFi hack", "SOL", None),
    ("$1.5B in ETH stolen in Bybit hack", "ETH", None),
    ("Crypto hacks totaled $2.1B in H1, Ethereum protocols hit hardest", "ETH", None),
    ("Ethereum DeFi protocol Lumen exploited for $8M", "ETH", None),
    ("Bybit says Ether cold wallet hacked", "ETH", None),
    ("Tether freezes $9M in USDT linked to ZedEx hack", "USDT", None),
    ("ZedEx hacked; attacker swaps stolen funds into FOO", "FOO", None),
    ("Solana DeFi protocol since exploit: one year on", "SOL", None),
    ("Bitcoin exchange: how users recovered funds after hack", "BTC", None),
    ("Solana 跨鏈橋遭駭事件後首度重啟", "SOL", None),
    ("回顧：Solana 跨鏈橋遭駭", "SOL", None),
    ("Solana 漏洞事件一週年", "SOL", None),
    ("Solana rallies 8%; Bybit hacked wallet moves funds", "SOL", None),
    ("Solana ETF approved - exchange drained overnight", "SOL", None),
    ("Solana hackathon winners", "SOL", None),
    ("Solana validator bug fixed after white hat disclosure, no funds lost", "SOL", None),
    ("Audit finds Solana bridge exploit was a false alarm", "SOL", None),
]


def test_hack_headline_classification() -> None:
    for title, base, want in HACK_CASES:
        assert radar.classify_hack_headline(title, base) == want, title


def test_hack_news_severity_by_attribution() -> None:
    thorchain = "EXCLUSIVE: How THORChain reopened Ether trading after the $1.5B Bybit hack"
    assert "hack_news" not in signals([news(1, thorchain, "Cointelegraph")], "ETHUSDT", "ETH")
    dump = signals([news(1, "ZedEx hacked; attacker dumps stolen FOO tokens", "CoinDesk"),
                    news(2, "Attacker sells stolen FOO after ZedEx hack, halts nothing", "Decrypt")], "FOOUSDT", "FOO")
    assert dump["hack_news"]["severity"] == "medium"
    eth = signals([news(1, "Ethereum client bug exploited, some validators knocked offline", "CoinDesk"),
                   news(2, "Ethereum consensus client exploited", "Decrypt")], "ETHUSDT", "ETH")
    assert eth["hack_news"]["severity"] == "medium"
    foo = signals([news(1, "Hackers drain $11M from FOO Protocol", "CoinDesk"),
                   news(2, "FOO Protocol treasury drained of $11M in multisig attack", "Decrypt")], "FOOUSDT", "FOO")
    assert foo["hack_news"]["severity"] == "high"


def test_funding_extreme_pctl_branch() -> None:
    hot = [item("deriv.funding_rate", 0.02), item("deriv.funding_annualized", 21.9)]
    hit = signals(hot + [item("deriv.funding_rate_pctl_30d", 99.0, "index", PCTL_META)])["funding_extreme"]
    assert hit["severity"] == "medium" and hit["direction_hint"] == "bearish"
    assert "0.02%" in hit["detail"] and "99" in hit["detail"] and "21.9%" in hit["detail"]
    mild = [item("deriv.funding_rate", 0.0125), item("deriv.funding_annualized", 13.69),
            item("deriv.funding_rate_pctl_30d", 99.0, "index", PCTL_META)]
    assert "funding_extreme" not in signals(mild)
    low = signals([item("deriv.funding_rate", -0.02), item("deriv.funding_annualized", -21.9),
                   item("deriv.funding_rate_pctl_30d", 1.0, "index", PCTL_META)])["funding_extreme"]
    assert low["direction_hint"] == "bullish"
    positive_low = [item("deriv.funding_rate", 0.001), item("deriv.funding_annualized", 1.1),
                    item("deriv.funding_rate_pctl_30d", 1.0, "index", PCTL_META)]
    assert "funding_extreme" not in signals(positive_low)
    for meta in ({"samples": 90, "ties": 60, "coverage_days": 30}, {"samples": 40, "ties": 0, "coverage_days": 13.3}):
        assert "funding_extreme" not in signals(hot + [item("deriv.funding_rate_pctl_30d", 99.0, "index", meta)])
    assert "funding_extreme" not in signals(hot + [item("deriv.funding_rate_pctl_30d", 50.0, "index", PCTL_META)])


def test_funding_extreme_annualized_branch_by_tier() -> None:
    btc = [item("deriv.funding_rate", 0.05), item("deriv.funding_annualized", 54.75),
           item("deriv.funding_rate_pctl_30d", 60.0, "index", PCTL_META)]
    hit = signals(btc, "BTCUSDT", "BTC")["funding_extreme"]
    assert hit["severity"] == "medium" and hit["title"] == "年化資金費率極端"
    assert "funding_extreme" not in signals(btc, "SOLUSDT", "SOL")
    sol = [item("deriv.funding_rate", 0.1), item("deriv.funding_annualized", 109.5),
           item("deriv.funding_rate_pctl_30d", 100.0, "index", PCTL_META)]
    assert signals(sol)["funding_extreme"]["severity"] == "high"


def test_oi_build_no_move() -> None:
    quiet = [item("price.ret_24h", -1.2), item("price.atr14_1d_pct", 4.5)]
    hit = signals(quiet + [item("deriv.oi_change_24h_pct", 9.1), item("deriv.funding_rate", 0.0039)], "BTCUSDT",
                  "BTC")["oi_build_no_move"]
    assert hit["severity"] == "medium" and hit["direction_hint"] == "neutral" and "9.1%" in hit["detail"]
    assert {e["id"] for e in hit["evidence"]} == {"deriv.oi_change_24h_pct", "price.ret_24h", "price.atr14_1d_pct",
                                                  "deriv.funding_rate"}
    sol = quiet + [item("deriv.oi_change_24h_pct", 15.0)]
    assert "oi_build_no_move" not in signals(quiet + [item("deriv.oi_change_24h_pct", 9.1)])
    assert "oi_build_no_move" in signals(sol + [item("price.quote_volume_24h", 25000000.0, "USDT")])
    assert "oi_build_no_move" not in signals(sol + [item("price.quote_volume_24h", 9000000.0, "USDT")])
    moving = [item("price.ret_24h", -3.0), item("price.atr14_1d_pct", 4.5), item("deriv.oi_change_24h_pct", 20.0)]
    assert "oi_build_no_move" not in signals(moving, "BTCUSDT", "BTC")


def test_range_break_needs_volume_and_buffer() -> None:
    rng = [item("price.high_30d", 81196.0, "USDT"), item("price.low_30d", 55130.0, "USDT"),
           item("price.atr14_1d_pct", 4.5)]
    up = signals(rng + [item("price.last", 82500.5, "USDT"), item("price.volume_zscore_24h", 2.4, "z")])
    assert up["range_break"]["direction_hint"] == "bullish" and "82500.5 USDT" in up["range_break"]["detail"]
    assert up["range_break"]["title"].startswith("盤中") and "尚未經日線收盤確認" in up["range_break"]["detail"]
    down = signals(rng + [item("price.last", 54000.0, "USDT"), item("price.volume_zscore_24h", 3.1, "z")])
    assert down["range_break"]["direction_hint"] == "bearish" and "55130 USDT" in down["range_break"]["detail"]
    wick = rng + [item("price.last", 81500.5, "USDT"), item("price.volume_zscore_24h", 2.4, "z")]
    assert "range_break" not in signals(wick)
    thin = rng + [item("price.last", 82500.5, "USDT"), item("price.volume_zscore_24h", 1.2, "z")]
    assert "range_break" not in signals(thin)


def test_coinbase_premium_extreme_by_tier() -> None:
    pos = signals([item("cross.coinbase_premium_adj_pct", 0.1234)], "BTCUSDT", "BTC")["coinbase_premium_extreme"]
    assert pos["severity"] == "low" and pos["direction_hint"] == "bullish" and "0.1234%" in pos["detail"]
    assert pos["title"] == "Coinbase 溢價明顯偏離" and "偏強" in pos["detail"]
    assert "coinbase_premium_extreme" not in signals([item("cross.coinbase_premium_adj_pct", 0.1234)])
    neg = signals([item("cross.coinbase_premium_adj_pct", -0.35)])["coinbase_premium_extreme"]
    assert neg["direction_hint"] == "bearish"
    assert "coinbase_premium_extreme" not in signals([item("cross.coinbase_premium_adj_pct", -0.0072)], "BTCUSDT",
                                                     "BTC")


def test_dvol_spike() -> None:
    spike = [item("options.dvol", 71.3, "index"), item("options.dvol_pctl_30d", 97.0, "index"),
             item("options.dvol_change_24h", 6.42, "index")]
    hit = signals(spike, "BTCUSDT", "BTC")["dvol_spike"]
    assert hit["severity"] == "medium" and hit["direction_hint"] == "neutral" and "6.42" in hit["detail"]
    assert "排定的事件" in hit["detail"]
    creep = [item("options.dvol_pctl_30d", 97.0, "index"), item("options.dvol_change_24h", 2.61, "index")]
    assert "dvol_spike" not in signals(creep, "BTCUSDT", "BTC")
    eth = [item("options.dvol_pctl_30d", 97.0, "index"), item("options.dvol_change_24h", 3.5, "index")]
    assert "dvol_spike" not in signals(eth, "ETHUSDT", "ETH")
    normal = [item("options.dvol_pctl_30d", 68.0, "index"), item("options.dvol_change_24h", 6.42, "index")]
    assert "dvol_spike" not in signals(normal, "BTCUSDT", "BTC")


def test_exchange_spread_by_tier() -> None:
    last = item("price.last", 100.0, "USDT")
    hit = signals([last, item("cross.okx_binance_spread_pct", -0.62)], "BTCUSDT", "BTC")["exchange_spread"]
    assert hit["severity"] == "medium" and hit["direction_hint"] is None and "-0.62%" in hit["detail"]
    assert "exchange_spread" not in signals([last, item("cross.okx_binance_spread_pct", -0.62)])
    assert "exchange_spread" in signals([last, item("cross.okx_binance_spread_pct", 1.2)])
    assert "exchange_spread" not in signals([last, item("cross.okx_binance_spread_pct", 0.5)], "BTCUSDT", "BTC")


def test_event_shape_and_sorting() -> None:
    events = radar.coin_events("SOLUSDT", "SOL", [
        item("price.last", 100.0, "USDT"),
        item("cross.coinbase_premium_adj_pct", 0.4),
        item("cross.okx_binance_spread_pct", 1.5),
        news(1, "Solana exploit", "CoinDesk"), news(2, "Solana hack confirmed", "Decrypt"),
    ])
    assert {e["signal"] for e in events} == {"coinbase_premium_extreme", "exchange_spread", "hack_news"}
    assert sorted(events, key=radar._sort_key)[0]["severity"] == "high"
    for e in events:
        assert set(e) == {"id", "signal", "title", "symbol", "severity", "direction_hint", "detail", "evidence",
                          "observed_at"}
        assert all(set(r) == {"id", "label", "value", "unit"} for r in e["evidence"])
        assert e["id"] == f"{e['signal']}:SOLUSDT"


def test_radar_endpoint_scans_watchlist(admin: TestClient, sources) -> None:
    r = admin.get("/api/radar")
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) == {"as_of", "scanned", "errors", "events"}
    assert body["scanned"] == ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]
    assert body["errors"] == []
    order = [radar._sort_key(e) for e in body["events"]]
    assert order == sorted(order)
    assert admin.get("/api/radar").json()["as_of"] == body["as_of"]
    assert admin.get("/api/radar", params={"symbols": "BTCUSDT"}).json()["scanned"] == ["BTCUSDT"]


def test_radar_symbols_param_validation(admin: TestClient, sources) -> None:
    body = admin.get("/api/radar", params={"symbols": "btc, BAD-$ ,BTCUSDT"}).json()
    assert body["scanned"] == ["BTCUSDT"]
    assert [e["symbol"] for e in body["errors"]] == ["BAD-$"]
    many = ",".join(f"C{i}USDT" for i in range(radar.MAX_SYMBOLS + 1))
    r = admin.get("/api/radar", params={"symbols": many})
    assert r.status_code == 400 and r.json()["code"] == "too_many_symbols"
    assert TestClient(admin.app, base_url="http://127.0.0.1").get("/api/radar").status_code == 401


def test_one_symbol_failure_is_isolated(admin: TestClient, sources, monkeypatch: pytest.MonkeyPatch) -> None:
    real = radar.coin_evidence

    async def flaky(symbol: str, base: str) -> list[dict]:
        if symbol == "ETHUSDT":
            raise RuntimeError("okx: HTTP 500")
        items = await real(symbol, base)
        return [*items, item("cross.coinbase_premium_adj_pct", 0.5)] if symbol == "SOLUSDT" else items

    monkeypatch.setattr(radar, "coin_evidence", flaky)
    body = admin.get("/api/radar", params={"symbols": "BTCUSDT,ETHUSDT,SOLUSDT"}).json()
    assert body["errors"] == [{"symbol": "ETHUSDT", "message": "okx: HTTP 500"}]
    assert body["scanned"] == ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
    assert any(e["signal"] == "coinbase_premium_extreme" and e["symbol"] == "SOLUSDT" for e in body["events"])
    assert not any(e["symbol"] == "ETHUSDT" for e in body["events"])


def test_stablecoin_depeg_reported_once(admin: TestClient, sources) -> None:
    sources.get("https://api.exchange.coinbase.com/products/USDT-USD/ticker").respond(
        json={"price": "0.9921", "time": ago(seconds=10)}
    )
    body = admin.get("/api/radar", params={"symbols": "BTCUSDT,ETHUSDT,SOLUSDT"}).json()
    depeg = [e for e in body["events"] if e["signal"] == "stablecoin_depeg"]
    assert len(depeg) == 1 and depeg[0]["symbol"] is None and "0.9921 USD" in depeg[0]["detail"]
    assert body["events"][0]["signal"] == "stablecoin_depeg"


def test_rate_limiter_spaces_calls() -> None:
    from sniffalpha.adapters.http import RateLimiter

    limiter = RateLimiter(2, 0.2)
    RateLimiter.enabled = True
    try:
        started = time.monotonic()

        async def run() -> None:
            for _ in range(3):
                await limiter.acquire()

        asyncio.run(run())
        assert time.monotonic() - started >= 0.19
    finally:
        RateLimiter.enabled = False


BINANCE_FOLLOWUPS = [
    "Frozen USD1 from Binance hack returned to exchange",
    "You've Been Served: Binance Sends Court Orders to Hackers Using Bitcoin Dust",
    "Binance CEO Teng apologizes for $6.3 billion North Korea hack, leaves safety fund timeline open",
    "EXCLUSIVE: How THORChain reopened Ether trading after the $1.5B Bybit hack",
    "Trump-linked USD1’s administrator moves $28 million out of Binance hacker’s wallet",
    "Binance serves North Korean hackers a court order via 23,444 tiny bitcoin payments",
    "Judge backs six-week deadline to return crypto from Binance hack",
]
EXCHANGE_CASES = [
    ("Bybit hot wallet drained in $1.5B hack, exchange says client funds safe", ["bybit"]),
    ("Hackers drain $70M from Phemex hot wallets", ["phemex"]),
    ("Upbit operator Dunamu confirms Solana hot wallet exploit, halts deposits", ["upbit"]),
    ("Bybit hacked, $1.5B in ETH drained", ["bybit"]),
    ("OKX halts withdrawals after exploit", ["okx"]),
    ("Bybit confirms $1.5B cold wallet exploit", ["bybit"]),
    ("Coinbase CEO comments on Bybit hack", ["bybit"]),
    ("Exploit hits Crypto.com hot wallet", ["cryptocom"]),
    ("Huobi confirms hot wallet hack", ["htx"]),
    ("Binance.US suspends withdrawals amid exploit", ["binance-us"]),
    ("幣安熱錢包遭駭", ["binance"]),
    ("BitoPro confirms hot wallet hack, suspends withdrawals", ["bitopro"]),
    ("MAX 交易所熱錢包遭駭", ["maicoin"]),
    ("Binance U.S. halts withdrawals after exploit", ["binance-us"]),
    ("MAX function exploit found in spreadsheet app", []),
    ("HashKey Capital-backed protocol exploited for $3M", []),
    ("Bybit hacker moves $200M in stolen ETH to OKX and Binance deposit addresses", []),
    ("Binance freezes $5M in stolen funds from Nobitex exploit", []),
    ("Coinbase Wallet users lose $2M in phishing exploit", []),
    ("Lumen hacker deposits stolen funds into KuCoin", []),
    ("Google Gemini prompt-injection exploit exposes user data", []),
    ("Binance-listed token FOO exploited for $3M", []),
    ("OKX suspends DEX aggregator following Bybit hack", []),
    ("One year after the Bybit hack, exchanges tighten cold storage", []),
    ("Bybit recovers part of funds stolen in hack", []),
    ("Hacker deposits stolen ETH at Binance", []),
    ("Lazarus launders hacked funds through KuCoin", []),
    ("Solana bridge exploited for $20M", []),
    ("Exchange gate exploited in phishing scam", []),
    ("Binance hackathon winners announced", []),
    *[(t, []) for t in BINANCE_FOLLOWUPS],
]


def test_exchange_hack_cross_rule_with_hack_news() -> None:
    title = "Upbit operator Dunamu confirms Solana hot wallet exploit, halts deposits"
    assert radar.classify_hack_headline(title, "SOL") is None
    assert radar.classify_hack_headline("Binance-listed token FOO exploited for $3M", "FOO") == "victim"


def test_exchange_victims() -> None:
    for title, want in EXCHANGE_CASES:
        assert radar.exchange_victims(title) == want, title


def test_exchange_hack_severity() -> None:
    two = radar.exchange_hack(radar._Ev([news(1, "Bybit hacked, $1.5B in ETH drained", "CoinDesk"),
                                         news(2, "Bybit confirms $1.5B cold wallet exploit", "The Block"),
                                         news(3, "OKX halts withdrawals after exploit", "Decrypt")]))
    by_id = {e["id"]: e for e in two}
    assert set(by_id) == {"exchange_hack:bybit", "exchange_hack:okx"}
    bybit = by_id["exchange_hack:bybit"]
    assert bybit["severity"] == "high" and bybit["title"] == "交易所疑似遭駭：Bybit" and bybit["symbol"] is None
    assert bybit["direction_hint"] == "bearish" and [r["id"] for r in bybit["evidence"]] == ["news.item_1", "news.item_2"]
    okx = by_id["exchange_hack:okx"]
    assert okx["severity"] == "medium" and okx["title"] == "交易所疑似遭駭：OKX（待確認）"
    assert "待確認是否為新事件" in okx["detail"] and "Decrypt" in okx["detail"]
    stale = radar.exchange_hack(radar._Ev([news(1, "Bybit hacked, $1.5B in ETH drained", "CoinDesk"),
                                           news(2, "Bybit hacked", "The Block", 30)]))
    assert [e["severity"] for e in stale] == ["medium"]
    assert radar.exchange_hack(radar._Ev([news(n, t, "CoinDesk") for n, t in enumerate(BINANCE_FOLLOWUPS, 1)])) == []


def test_exchange_hack_scanned_with_empty_watchlist(admin: TestClient, sources,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_news() -> list[dict]:
        return [news(1, "Bybit hacked, $1.5B in ETH drained", "CoinDesk")]

    monkeypatch.setattr(radar, "market_news_items", fake_news)
    for w in admin.get("/api/watchlist").json():
        assert admin.delete(f"/api/watchlist/{w['id']}", headers=CSRF).status_code == 204
    body = admin.get("/api/radar").json()
    assert body["scanned"] == [] and body["errors"] == []
    assert [e["id"] for e in body["events"]] == ["exchange_hack:bybit"]
    assert admin.get("/api/radar", params={"symbols": "BTCUSDT"}).json()["scanned"] == ["BTCUSDT"]
    assert admin.get("/api/radar").json()["as_of"] == body["as_of"]


def test_cross_signals_skip_large_source_gap() -> None:
    def gap(seconds: float) -> dict:
        return {"as_of_gap_s": seconds, "price_basis": "mid"}

    last = item("price.last", 100.0, "USDT")
    assert "exchange_spread" in signals([last, item("cross.okx_binance_spread_pct", 1.2, meta=gap(30))])
    assert "exchange_spread" not in signals([last, item("cross.okx_binance_spread_pct", 1.2, meta=gap(30.1))])
    assert "coinbase_premium_extreme" in signals([item("cross.coinbase_premium_adj_pct", 0.5, meta=gap(2))])
    assert "coinbase_premium_extreme" not in signals([item("cross.coinbase_premium_adj_pct", 0.5, meta=gap(31))])
    assert radar.stablecoin_depeg(radar._Ev([item("cross.usdt_usd", 0.99, "USD", gap(5))])) is not None
    assert radar.stablecoin_depeg(radar._Ev([item("cross.usdt_usd", 0.99, "USD", gap(31))])) is None


def test_first_seen_at_tracking(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [datetime(2026, 12, 3, 0, 0, tzinfo=UTC)]
    monkeypatch.setattr(radar, "_now", lambda: clock[0])

    def run(*ids: str) -> dict[str, str]:
        events = [{"id": i} for i in ids]
        radar.track_first_seen(events)
        return {e["id"]: e["first_seen_at"] for e in events}

    assert run("a:X") == {"a:X": "2026-12-03T00:00:00Z"}
    clock[0] += timedelta(minutes=5)
    assert run("b:Y") == {"b:Y": "2026-12-03T00:05:00Z"}
    clock[0] += timedelta(minutes=9)
    assert run("a:X") == {"a:X": "2026-12-03T00:00:00Z"}
    clock[0] += timedelta(minutes=15, seconds=1)
    assert run("a:X", "b:Y") == {"a:X": "2026-12-03T00:29:01Z", "b:Y": "2026-12-03T00:29:01Z"}
    clock[0] += timedelta(minutes=15)
    assert run("a:X") == {"a:X": "2026-12-03T00:29:01Z"}


def test_first_seen_at_survives_result_cache(admin: TestClient, sources, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_news() -> list[dict]:
        return [news(1, "Bybit hacked, $1.5B in ETH drained", "CoinDesk")]

    clock = [datetime(2026, 12, 3, 0, 0, tzinfo=UTC)]
    monkeypatch.setattr(radar, "_now", lambda: clock[0])
    monkeypatch.setattr(radar, "market_news_items", fake_news)
    first = admin.get("/api/radar", params={"symbols": "BTCUSDT"}).json()["events"]
    assert all(e["first_seen_at"] == "2026-12-03T00:00:00Z" for e in first)
    clock[0] += timedelta(minutes=10)
    assert admin.get("/api/radar", params={"symbols": "BTCUSDT"}).json()["events"] == first
    radar._cache.clear()
    clock[0] += timedelta(minutes=10)
    again = admin.get("/api/radar", params={"symbols": "BTCUSDT"}).json()["events"]
    assert {e["id"]: e["first_seen_at"] for e in again}["exchange_hack:bybit"] == "2026-12-03T00:00:00Z"


def test_platform_token_event(admin: TestClient, sources, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_news() -> list[dict]:
        return [news(1, "Binance hot wallet hacked, withdrawals halted", "CoinDesk"),
                news(2, "Binance confirms $400M hot wallet exploit", "The Block")]

    monkeypatch.setattr(radar, "market_news_items", fake_news)
    with_bnb = {e["id"]: e for e in admin.get("/api/radar").json()["events"]}
    assert "BNBUSDT" in admin.get("/api/radar").json()["scanned"]
    market, token = with_bnb["exchange_hack:binance"], with_bnb["exchange_hack:binance:BNBUSDT"]
    assert token["symbol"] == "BNBUSDT" and token["signal"] == "exchange_hack" and token["direction_hint"] == "bearish"
    assert token["severity"] == market["severity"] == "high" and token["title"] == "平台幣曝險：Binance 疑似遭駭"
    assert token["evidence"] == market["evidence"]
    without = [e["id"] for e in admin.get("/api/radar", params={"symbols": "BTCUSDT,SOLUSDT"}).json()["events"]]
    assert "exchange_hack:binance" in without and not any(i.startswith("exchange_hack:binance:") for i in without)


def test_platform_token_only_for_listed_exchanges(admin: TestClient, sources, monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_news() -> list[dict]:
        return [news(1, "Binance confirms hot wallet exploit, suspends withdrawals", "CoinDesk"),
                news(2, "Bitget hot wallet drained in $20M exploit", "Decrypt"),
                news(3, "Binance.US halts withdrawals after hot wallet hack", "The Block")]

    monkeypatch.setattr(radar, "market_news_items", fake_news)
    events = admin.get("/api/radar", params={"symbols": "BNBUSDT,ETHUSDT"}).json()["events"]
    ids = [e["id"] for e in events if e["signal"] == "exchange_hack"]
    assert sorted(ids) == ["exchange_hack:binance", "exchange_hack:binance-us", "exchange_hack:binance:BNBUSDT",
                           "exchange_hack:bitget"]
    by_id = {e["id"]: e for e in events}
    assert by_id["exchange_hack:binance:BNBUSDT"]["severity"] == by_id["exchange_hack:binance"]["severity"]
    assert radar.PLATFORM_TOKENS == {"binance": ("BNB",)}
