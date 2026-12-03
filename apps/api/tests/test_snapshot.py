from __future__ import annotations

import time
from datetime import UTC, datetime

import httpx
from fastapi.testclient import TestClient

from .conftest import CSRF, load

COIN_IDS = {
    "price.last", "price.ret_1h", "price.ret_24h", "price.ret_7d", "price.ret_30d", "price.high_24h",
    "price.low_24h", "price.quote_volume_24h", "price.volume_zscore_24h", "price.ma20_1d", "price.ma50_1d",
    "price.ma200_1d", "price.dist_ma200_pct", "price.rsi14_1d", "price.rsi14_1h", "price.atr14_1d_pct",
    "price.realized_vol_30d", "price.high_30d", "price.low_30d", "price.pos_in_30d_range", "price.trend_1d",
    "deriv.funding_rate", "deriv.funding_rate_avg_7d", "deriv.funding_annualized", "deriv.oi_usd",
    "deriv.oi_change_24h_pct", "deriv.long_short_account_ratio", "deriv.taker_buy_sell_ratio_24h",
    "deriv.liq_long_usd_24h", "deriv.liq_short_usd_24h", "deriv.basis_pct", "deriv.funding_rate_pctl_30d",
    "deriv.oi_change_7d_pct", "cross.coinbase_premium_pct", "cross.okx_binance_spread_pct", "cross.usdt_usd",
    "cross.coinbase_premium_adj_pct", "options.dvol", "options.put_call_oi_ratio", "options.dvol_change_24h",
    "options.dvol_pctl_30d", "market.fear_greed",
    "market.fear_greed_label", "market.btc_dominance_pct", "market.total_mcap_usd",
    "market.total_mcap_change_24h_pct", "market.stablecoin_mcap_usd", "market.stablecoin_mcap_change_7d_pct",
    "news.count_48h", "portfolio.gross_exposure_pct",
}
UNITS = {"USDT", "USD", "%", "ratio", "index", "count", "text", "z", "date"}


def test_coin_snapshot_has_full_catalog(admin: TestClient, sources) -> None:
    r = admin.post("/api/snapshots", json={"scope": "coin", "symbol": "BTCUSDT"}, headers=CSRF)
    assert r.status_code == 200, r.text
    snap = r.json()
    ids = {e["id"] for e in snap["evidence"]}
    assert COIN_IDS | {"price.rs_btc_7d_pct"} <= ids
    by_id = {e["id"]: e for e in snap["evidence"]}
    for eid in COIN_IDS - {"news.count_48h"}:
        assert by_id[eid]["value"] is not None, eid
    for e in snap["evidence"]:
        assert e["unit"] in UNITS
        assert e["as_of"].endswith("Z") and e["observed_at"].endswith("Z")
        assert set(e) == {"id", "group", "label", "value", "unit", "source", "as_of", "observed_at", "meta"}
    assert by_id["price.trend_1d"]["value"] in ("up", "down", "range")
    assert 0 <= by_id["price.pos_in_30d_range"]["value"] <= 1
    assert by_id["deriv.funding_rate"]["value"] == 0.0051
    assert by_id["deriv.funding_rate"]["meta"]["interval_hours"] == 8
    assert {e["source"] for e in snap["errors"]} <= {"rss"}
    assert admin.get(f"/api/snapshots/{snap['id']}").json()["evidence"] == snap["evidence"]
    assert by_id["price.rs_btc_7d_pct"]["value"] is None


def test_v03_evidence_calculations(admin: TestClient, sources) -> None:
    from sniffalpha.services.indicators import rnd, sig

    by_id = {e["id"]: e for e in admin.post("/api/snapshots", json={"scope": "coin", "symbol": "BTCUSDT"},
                                            headers=CSRF).json()["evidence"]}
    assert by_id["cross.usdt_usd"]["value"] == 0.99875
    adj = by_id["cross.coinbase_premium_adj_pct"]
    m = adj["meta"]
    assert adj["value"] == rnd((m["coinbase_price"] / (m["binance_price"] * m["usdt_usd"]) - 1) * 100, 4)
    assert adj["value"] != by_id["cross.coinbase_premium_pct"]["value"]

    dv = load("dvol.json")["result"]["data"]
    by_ts = {r[0]: r[4] for r in dv}
    assert by_id["options.dvol_change_24h"]["value"] == rnd(rnd(dv[-1][4], 2) - rnd(by_ts[dv[-1][0] - 86_400_000], 2), 2)
    window = [r[4] for r in dv if r[0] > dv[-1][0] - 30 * 86_400_000]
    below = sum(v < dv[-1][4] for v in window) + 0.5 * sum(v == dv[-1][4] for v in window)
    assert by_id["options.dvol_pctl_30d"]["value"] == rnd(below / len(window) * 100, 0)

    oih = load("okx_oih_4h.json")["data"]
    assert by_id["deriv.oi_change_7d_pct"]["value"] == rnd((float(oih[0][2]) / float(oih[42][2]) - 1) * 100, 2)
    pctl = by_id["deriv.funding_rate_pctl_30d"]
    m = pctl["meta"]
    assert 0 <= pctl["value"] <= 100 and 89 <= m["samples"] <= 91 and m["coverage_days"] == 30
    rate = float(load("okx_fr.json")["data"][0]["fundingRate"])
    hist = [float(r.get("realizedRate") or r["fundingRate"]) for r in load("okx_frh.json")["data"][: m["samples"]]]
    assert m["ties"] == sum(h == rate for h in hist)

    klines = load("bn_klines_1d.json")
    closed = [float(k[4]) for k in klines[:-1]]
    assert by_id["price.ma20_1d"]["value"] == sig(sum(closed[-20:]) / 20)
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    for eid in ("price.ma20_1d", "price.rsi14_1d", "price.atr14_1d_pct", "price.high_30d", "price.trend_1d"):
        assert by_id[eid]["as_of"] < today, eid


def liq_page(newest_ms: int, count: int, step_ms: int = 60_000) -> dict:
    data = load("okx_liq.json")
    template = data["data"][0]["details"][0]
    data["data"][0]["details"] = [{**template, "ts": str(newest_ms - i * step_ms)} for i in range(count)]
    return data


def liq_meta(admin: TestClient) -> dict:
    by_id = {e["id"]: e for e in admin.post("/api/snapshots", json={"scope": "coin", "symbol": "BTCUSDT"},
                                            headers=CSRF).json()["evidence"]}
    assert by_id["deriv.liq_long_usd_24h"]["meta"] == by_id["deriv.liq_short_usd_24h"]["meta"]
    return by_id["deriv.liq_long_usd_24h"]["meta"]


def test_liquidation_meta(admin: TestClient, sources) -> None:
    details = load("okx_liq.json")["data"][0]["details"]
    span_ms = int(details[0]["ts"]) - int(details[-1]["ts"])
    m = liq_meta(admin)
    assert {"records", "coverage_from", "truncated", "note"} <= set(m)
    assert span_ms * 3 < 86_400_000
    assert m["records"] == 300 and m["truncated"] is True
    calls = [c.request.url.params.get("after") for c in sources.calls
             if c.request.url.path.endswith("/liquidation-orders")]
    assert len(calls) == 3 and calls[0] is None and int(calls[1]) > int(calls[2])


def test_liquidation_not_truncated_below_limit(admin: TestClient, sources) -> None:
    sources.get("https://www.okx.com/api/v5/public/liquidation-orders").respond(
        json=liq_page(int(time.time() * 1000), 10))
    m = liq_meta(admin)
    assert m["records"] == 10 and m["truncated"] is False and m["coverage_from"].endswith("Z")


def test_liquidation_pages_stop_outside_window(admin: TestClient, sources) -> None:
    now_ms = int(time.time() * 1000)
    hour = 3_600_000
    pages = [liq_page(now_ms, 100), liq_page(now_ms - 7 * hour // 4, 100, step_ms=hour // 2)]
    seen: list[str | None] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.params.get("after"))
        return httpx.Response(200, json=pages[len(seen) - 1])

    sources.get("https://www.okx.com/api/v5/public/liquidation-orders").mock(side_effect=respond)
    m = liq_meta(admin)
    assert seen == [None, str(now_ms - 99 * 60_000)]
    assert m["truncated"] is False and m["records"] == 100 + 45
    assert m["coverage_from"] == datetime.fromtimestamp((now_ms - 7 * hour // 4 - 99 * hour // 2) / 1000, UTC).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def test_liquidation_later_page_failure_keeps_first_page(admin: TestClient, sources) -> None:
    now_ms = int(time.time() * 1000)
    responses = [httpx.Response(200, json=liq_page(now_ms, 100)), httpx.Response(500)]
    sources.get("https://www.okx.com/api/v5/public/liquidation-orders").mock(side_effect=responses)
    m = liq_meta(admin)
    assert m["records"] == 100 and m["truncated"] is True


def test_rs_btc_for_altcoin(admin: TestClient, sources) -> None:
    from sniffalpha.services.indicators import rnd

    by_id = {e["id"]: e for e in admin.post("/api/snapshots", json={"scope": "coin", "symbol": "SOLUSDT"},
                                            headers=CSRF).json()["evidence"]}
    rs = by_id["price.rs_btc_7d_pct"]
    assert rs["value"] is not None and rs["unit"] == "%"
    assert rs["value"] == rnd(by_id["price.ret_7d"]["value"] - rs["meta"]["btc_ret_7d_pct"], 2)


def test_failing_source_soft_lands(admin: TestClient, sources) -> None:
    sources.get("https://www.deribit.com/api/v2/public/get_volatility_index_data").mock(
        side_effect=httpx.ConnectTimeout("timeout")
    )
    sources.get("https://api.coingecko.com/api/v3/global").respond(status_code=429)
    r = admin.post("/api/snapshots", json={"scope": "coin", "symbol": "ETH"}, headers=CSRF)
    assert r.status_code == 200
    snap = r.json()
    by_id = {e["id"]: e for e in snap["evidence"]}
    assert by_id["options.dvol"]["value"] is None
    assert by_id["market.btc_dominance_pct"]["value"] is None
    errs = {(e["source"], e["message"].split(": ")[-1]) for e in snap["errors"]}
    assert ("deribit", "timeout") in errs
    assert ("coingecko", "HTTP 429") in errs
    health = {h["source"]: h for h in admin.get("/api/system/sources").json()}
    assert health["coingecko"]["status"] == "error" and health["okx"]["status"] == "ok"
    assert health["deribit"]["last_error"] == "timeout"
    assert set(health["okx"]) == {"source", "status", "last_ok_at", "last_error", "latency_ms"}


def test_non_options_coin_has_no_options_group(admin: TestClient, sources) -> None:
    snap = admin.post("/api/snapshots", json={"scope": "coin", "symbol": "SOLUSDT"}, headers=CSRF).json()
    assert not [e for e in snap["evidence"] if e["group"] == "options"]


def test_market_snapshot_prefixes(admin: TestClient, sources) -> None:
    admin.post("/api/portfolio/positions", json={"symbol": "BTCUSDT", "side": "long", "weight_pct": 20,
                                                 "entry_price": 50000}, headers=CSRF)
    admin.post("/api/portfolio/positions", json={"symbol": "ETHUSDT", "side": "short", "weight_pct": 5},
               headers=CSRF)
    snap = admin.post("/api/snapshots", json={"scope": "market"}, headers=CSRF).json()
    ids = {e["id"] for e in snap["evidence"]}
    assert snap["symbol"] is None
    assert {"btc.price.ret_24h", "eth.price.ret_24h", "btc.deriv.funding_rate", "eth.deriv.oi_usd",
            "btc.deriv.funding_rate_pctl_30d", "eth.deriv.oi_change_7d_pct", "eth.price.rs_btc_7d_pct"} <= ids
    assert "price.last" not in ids and "options.dvol" not in ids
    by_id = {e["id"]: e for e in snap["evidence"]}
    assert by_id["btc.price.last"]["group"] == "price"
    assert by_id["btc.price.rs_btc_7d_pct"]["value"] is None
    assert by_id["eth.price.rs_btc_7d_pct"]["value"] is not None
    for base in ("btc", "eth"):
        for name in ("cross.coinbase_premium_pct", "cross.coinbase_premium_adj_pct", "cross.usdt_usd",
                     "cross.okx_binance_spread_pct", "options.dvol", "options.put_call_oi_ratio",
                     "options.dvol_change_24h", "options.dvol_pctl_30d"):
            e = by_id[f"{base}.{name}"]
            assert e["value"] is not None, e["id"]
            assert e["group"] == name.split(".")[0] and e["meta"]["base"] == base.upper()
    assert by_id["eth.cross.coinbase_premium_adj_pct"]["label"].startswith("ETH ")
    assert not [i for i in ids if i.startswith(("cross.", "options."))]
    assert by_id["portfolio.btc.side"]["value"] == "long"
    assert by_id["portfolio.eth.side"]["value"] == "short"
    assert by_id["portfolio.gross_exposure_pct"]["value"] == 25.0
    assert "portfolio.btc.pnl_pct" in ids and "portfolio.eth.pnl_pct" not in ids


def test_board_klines_overview(admin: TestClient, sources) -> None:
    rows = admin.get("/api/market/board").json()
    assert [r["symbol"] for r in rows] == ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]
    btc = rows[0]
    assert btc["last_price"] > 0 and btc["funding_rate_pct"] is not None and btc["open_interest_usd"] > 0
    assert btc["sources"] == ["binance_spot", "okx"]
    assert rows[3]["funding_rate_pct"] is None
    kl = admin.get("/api/market/klines", params={"symbol": "BTCUSDT", "interval": "1h", "limit": 50}).json()
    assert len(kl) == 50 and set(kl[0]) == {"t", "o", "h", "l", "c", "v"}
    assert admin.get("/api/market/klines", params={"symbol": "BTCUSDT", "interval": "2h"}).status_code == 422
    ov = admin.get("/api/market/overview").json()
    assert ov["fear_greed"]["value"] == 12 and ov["btc_dominance_pct"] is not None
    assert set(ov) == {"fear_greed", "btc_dominance_pct", "total_mcap_usd", "total_mcap_change_24h_pct",
                       "stablecoin_mcap_usd", "as_of"}


def test_news_window_and_labels(admin: TestClient, sources) -> None:
    snap = admin.post("/api/snapshots", json={"scope": "market"}, headers=CSRF).json()
    by_id = {e["id"]: e for e in snap["evidence"]}
    assert by_id["news.count_48h"]["value"] > 0
    item = by_id["news.item_1"]
    assert item["label"] in ("新聞 1（CoinDesk）", "新聞 1（Decrypt）")
    assert set(item["meta"]) == {"url", "source", "published_at", "summary"}
    assert {e["message"].split(":")[0] for e in snap["errors"] if e["source"] == "rss"} == {
        "Cointelegraph", "The Block", "Bitcoin Magazine"}


def test_cross_prices_use_mid(admin: TestClient, sources) -> None:
    by_id = {e["id"]: e for e in admin.post("/api/snapshots", json={"scope": "coin", "symbol": "BTCUSDT"},
                                            headers=CSRF).json()["evidence"]}
    cb = load("cb.json")
    okt = load("okx_ticker.json")["data"][0]
    bn = next(t for t in load("bn_tickers.json") if t["symbol"] == "BTCUSDT")
    cb_mid = round((float(cb["bid"]) + float(cb["ask"])) / 2, 8)
    bn_mid = round((float(bn["bidPrice"]) + float(bn["askPrice"])) / 2, 8)
    ok_mid = round((float(okt["bidPx"]) + float(okt["askPx"])) / 2, 8)
    prem, spread = by_id["cross.coinbase_premium_pct"], by_id["cross.okx_binance_spread_pct"]
    assert prem["meta"]["coinbase_price"] == cb_mid and prem["meta"]["binance_price"] == bn_mid
    assert spread["meta"]["okx_price"] == ok_mid and spread["meta"]["binance_price"] == bn_mid
    for e in (prem, spread, by_id["cross.coinbase_premium_adj_pct"]):
        assert e["meta"]["price_basis"] == "mid" and 0 <= e["meta"]["as_of_gap_s"] < 30


def test_cross_prices_fall_back_to_last(admin: TestClient, sources) -> None:
    sources.get("https://data-api.binance.vision/api/v3/ticker/bookTicker").respond(status_code=500)
    by_id = {e["id"]: e for e in admin.post("/api/snapshots", json={"scope": "coin", "symbol": "BTCUSDT"},
                                            headers=CSRF).json()["evidence"]}
    prem = by_id["cross.coinbase_premium_pct"]
    assert prem["meta"]["price_basis"] == "last" and prem["meta"]["as_of_gap_s"] is None
    bn = next(t for t in load("bn_tickers.json") if t["symbol"] == "BTCUSDT")
    assert prem["meta"]["binance_price"] == float(bn["lastPrice"])
