from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import CSRF, login, make_user


def test_new_user_gets_default_watchlist(admin: TestClient) -> None:
    items = admin.get("/api/watchlist").json()
    assert [i["symbol"] for i in items] == ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]
    assert items[0]["base"] == "BTC"


def test_add_remove_and_isolation(admin: TestClient) -> None:
    r = admin.post("/api/watchlist", json={"symbol": "doge", "note": "meme"}, headers=CSRF)
    assert r.status_code == 200
    item = r.json()
    assert item["symbol"] == "DOGEUSDT" and item["base"] == "DOGE" and item["note"] == "meme"
    assert admin.post("/api/watchlist", json={"symbol": "DOGEUSDT"}, headers=CSRF).status_code == 409

    make_user(admin, "tina", "trader")
    admin.post("/api/auth/logout", headers=CSRF)
    login(admin, "tina", "password123")
    assert "DOGEUSDT" not in [i["symbol"] for i in admin.get("/api/watchlist").json()]
    assert admin.delete(f"/api/watchlist/{item['id']}", headers=CSRF).status_code == 404


def test_instrument_sync_and_search(admin: TestClient, sources) -> None:
    r = admin.post("/api/instruments/sync", headers=CSRF)
    assert r.status_code == 200 and r.json()["count"] == 6
    found = admin.get("/api/instruments", params={"q": "eth"}).json()
    assert found[0] == {
        "symbol": "ETHUSDT", "base": "ETH", "quote": "USDT", "venue": "binance",
        "market": "spot", "asset_class": "crypto", "status": "TRADING",
    }
    r = admin.post("/api/watchlist", json={"symbol": "NOPEUSDT"}, headers=CSRF)
    assert r.status_code == 404
