from __future__ import annotations

import httpx
from fastapi.testclient import TestClient

from .conftest import CSRF

COIN_IDS = {
    "price.last", "price.ret_1h", "price.ret_24h", "price.ret_7d", "price.ret_30d", "price.high_24h",
    "price.low_24h", "price.quote_volume_24h", "price.volume_zscore_24h", "price.ma20_1d", "price.ma50_1d",
    "price.ma200_1d", "price.dist_ma200_pct", "price.rsi14_1d", "price.rsi14_1h", "price.atr14_1d_pct",
    "price.realized_vol_30d", "price.high_30d", "price.low_30d", "price.pos_in_30d_range", "price.trend_1d",
    "deriv.funding_rate", "deriv.funding_rate_avg_7d", "deriv.funding_annualized", "deriv.oi_usd",
    "deriv.oi_change_24h_pct", "deriv.long_short_account_ratio", "deriv.taker_buy_sell_ratio_24h",
    "deriv.liq_long_usd_24h", "deriv.liq_short_usd_24h", "deriv.basis_pct", "cross.coinbase_premium_pct",
    "cross.okx_binance_spread_pct", "options.dvol", "options.put_call_oi_ratio", "market.fear_greed",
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
    assert COIN_IDS <= ids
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
    assert {"btc.price.ret_24h", "eth.price.ret_24h", "btc.deriv.funding_rate", "eth.deriv.oi_usd"} <= ids
    assert "price.last" not in ids and "options.dvol" not in ids
    by_id = {e["id"]: e for e in snap["evidence"]}
    assert by_id["btc.price.last"]["group"] == "price"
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
