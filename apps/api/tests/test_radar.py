from __future__ import annotations

import asyncio
import time
from typing import Any

import pytest
from fastapi.testclient import TestClient

from sniffalpha.services import radar

T = "2026-12-02T22:00:00Z"


def item(eid: str, value: Any, unit: str = "%", meta: dict | None = None, label: str | None = None) -> dict:
    return {"id": eid, "group": eid.split(".")[0], "label": label or eid, "value": value, "unit": unit,
            "source": "test", "as_of": T, "observed_at": T, "meta": meta or {}}


def signals(items: list[dict], symbol: str = "SOLUSDT", base: str = "SOL") -> dict[str, dict]:
    return {e["signal"]: e for e in radar.coin_events(symbol, base, items)}


PCTL_META = {"samples": 90, "ties": 5, "coverage_days": 30}


def test_stablecoin_depeg() -> None:
    hit = radar.stablecoin_depeg(radar._Ev([item("cross.usdt_usd", 0.9932, "USD")]))
    assert hit and hit["severity"] == "high" and hit["symbol"] is None and hit["direction_hint"] is None
    assert "0.9932 USD" in hit["detail"] and hit["id"] == "stablecoin_depeg:market"
    assert radar.stablecoin_depeg(radar._Ev([item("cross.usdt_usd", 0.99875, "USD")])) is None
    assert radar.stablecoin_depeg(radar._Ev([item("cross.usdt_usd", None, "USD")])) is None


def news(n: int, title: str, source: str) -> dict:
    return item(f"news.item_{n}", title, "text", {"source": source, "url": "u", "published_at": T, "summary": ""})


def test_hack_news_severity_by_source_count() -> None:
    one = signals([news(1, "Solana DeFi protocol drained of $5M", "CoinDesk"), news(2, "SOL ETF filing", "Decrypt")])
    assert one["hack_news"]["severity"] == "medium" and "待其他來源確認" in one["hack_news"]["detail"]
    assert one["hack_news"]["direction_hint"] == "bearish"
    assert [e["id"] for e in one["hack_news"]["evidence"]] == ["news.item_1"]
    two = signals([news(1, "Solana bridge exploit", "CoinDesk"), news(3, "Solana 跨鏈橋遭駭", "Decrypt")])
    assert two["hack_news"]["severity"] == "high"
    assert "hack_news" not in signals([news(1, "Solana hits new high in DEX volume", "CoinDesk")])


def test_funding_extreme_pctl_annualized_and_reliability() -> None:
    base = [item("deriv.funding_rate", 0.0125), item("deriv.funding_annualized", 13.69)]
    hit = signals(base + [item("deriv.funding_rate_pctl_30d", 99.0, "index", PCTL_META)])["funding_extreme"]
    assert hit["severity"] == "medium" and hit["direction_hint"] == "bearish"
    assert "0.0125%" in hit["detail"] and "99" in hit["detail"] and "13.69%" in hit["detail"]
    low = signals([item("deriv.funding_rate", -0.02), item("deriv.funding_annualized", -21.9),
                   item("deriv.funding_rate_pctl_30d", 1.0, "index", PCTL_META)])["funding_extreme"]
    assert low["direction_hint"] == "bullish"
    both = signals([item("deriv.funding_rate", 0.06), item("deriv.funding_annualized", 65.7),
                    item("deriv.funding_rate_pctl_30d", 100.0, "index", PCTL_META)])["funding_extreme"]
    assert both["severity"] == "high"
    ann_only = signals([item("deriv.funding_rate", 0.05), item("deriv.funding_annualized", 54.75),
                        item("deriv.funding_rate_pctl_30d", 60.0, "index", PCTL_META)])["funding_extreme"]
    assert ann_only["severity"] == "medium" and ann_only["title"] == "年化資金費率極端"
    tied = {"samples": 90, "ties": 60, "coverage_days": 30}
    short = {"samples": 40, "ties": 0, "coverage_days": 13.3}
    for meta in (tied, short):
        assert "funding_extreme" not in signals(base + [item("deriv.funding_rate_pctl_30d", 99.0, "index", meta)])
    assert "funding_extreme" not in signals(base + [item("deriv.funding_rate_pctl_30d", 50.0, "index", PCTL_META)])


def test_oi_build_no_move_thresholds_by_base() -> None:
    quiet = [item("price.ret_24h", -1.2), item("price.atr14_1d_pct", 4.5)]
    hit = signals(quiet + [item("deriv.oi_change_24h_pct", 9.1)], "BTCUSDT", "BTC")["oi_build_no_move"]
    assert hit["severity"] == "medium" and hit["direction_hint"] == "neutral" and "9.1%" in hit["detail"]
    assert "oi_build_no_move" not in signals(quiet + [item("deriv.oi_change_24h_pct", 9.1)], "SOLUSDT", "SOL")
    assert "oi_build_no_move" in signals(quiet + [item("deriv.oi_change_24h_pct", 15.0)], "SOLUSDT", "SOL")
    moving = [item("price.ret_24h", -6.0), item("price.atr14_1d_pct", 4.5), item("deriv.oi_change_24h_pct", 20.0)]
    assert "oi_build_no_move" not in signals(moving)


def test_range_break_needs_volume() -> None:
    rng = [item("price.high_30d", 81196.0, "USDT"), item("price.low_30d", 55130.0, "USDT")]
    up = signals(rng + [item("price.last", 81500.5, "USDT"), item("price.volume_zscore_24h", 2.4, "z")])
    assert up["range_break"]["direction_hint"] == "bullish" and "81500.5 USDT" in up["range_break"]["detail"]
    down = signals(rng + [item("price.last", 54000.0, "USDT"), item("price.volume_zscore_24h", 3.1, "z")])
    assert down["range_break"]["direction_hint"] == "bearish" and "55130 USDT" in down["range_break"]["detail"]
    assert "range_break" not in signals(rng + [item("price.last", 81500.5, "USDT"),
                                               item("price.volume_zscore_24h", 1.2, "z")])
    assert "range_break" not in signals(rng + [item("price.last", 60000.0, "USDT"),
                                               item("price.volume_zscore_24h", 5.0, "z")])


def test_coinbase_premium_extreme() -> None:
    pos = signals([item("cross.coinbase_premium_adj_pct", 0.1234)])["coinbase_premium_extreme"]
    assert pos["severity"] == "low" and pos["direction_hint"] == "bullish" and "0.1234%" in pos["detail"]
    neg = signals([item("cross.coinbase_premium_adj_pct", -0.15)])["coinbase_premium_extreme"]
    assert neg["direction_hint"] == "bearish"
    assert "coinbase_premium_extreme" not in signals([item("cross.coinbase_premium_adj_pct", -0.0072)])


def test_dvol_spike() -> None:
    hit = signals([item("options.dvol", 71.3, "index"), item("options.dvol_pctl_30d", 97.0, "index"),
                   item("options.dvol_change_24h", 6.42, "index")], "BTCUSDT", "BTC")["dvol_spike"]
    assert hit["severity"] == "medium" and hit["direction_hint"] == "neutral" and "6.42" in hit["detail"]
    falling = [item("options.dvol_pctl_30d", 97.0, "index"), item("options.dvol_change_24h", -1.5, "index")]
    assert "dvol_spike" not in signals(falling, "BTCUSDT", "BTC")
    assert "dvol_spike" not in signals([item("options.dvol_pctl_30d", 68.0, "index"),
                                        item("options.dvol_change_24h", 2.61, "index")], "BTCUSDT", "BTC")


def test_exchange_spread() -> None:
    hit = signals([item("cross.okx_binance_spread_pct", -0.62)])["exchange_spread"]
    assert hit["severity"] == "medium" and hit["direction_hint"] is None and "-0.62%" in hit["detail"]
    assert "exchange_spread" not in signals([item("cross.okx_binance_spread_pct", 0.5)])


def test_event_shape_and_sorting() -> None:
    events = radar.coin_events("SOLUSDT", "SOL", [
        item("cross.coinbase_premium_adj_pct", 0.2),
        item("cross.okx_binance_spread_pct", 0.8),
        news(1, "Solana exploit", "CoinDesk"), news(2, "Solana hack confirmed", "Decrypt"),
    ])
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
        return [*items, item("cross.okx_binance_spread_pct", 0.9)] if symbol == "SOLUSDT" else items

    monkeypatch.setattr(radar, "coin_evidence", flaky)
    body = admin.get("/api/radar", params={"symbols": "BTCUSDT,ETHUSDT,SOLUSDT"}).json()
    assert body["errors"] == [{"symbol": "ETHUSDT", "message": "okx: HTTP 500"}]
    assert body["scanned"] == ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
    assert any(e["signal"] == "exchange_spread" and e["symbol"] == "SOLUSDT" for e in body["events"])
    assert not any(e["symbol"] == "ETHUSDT" for e in body["events"])


def test_stablecoin_depeg_reported_once(admin: TestClient, sources) -> None:
    sources.get("https://api.exchange.coinbase.com/products/USDT-USD/ticker").respond(
        json={"price": "0.9921", "time": "2026-12-02T22:00:00.000Z"}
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

