from __future__ import annotations

import json
import re
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path

import httpx
import pytest
import respx
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

FIXTURES = Path(__file__).parent / "fixtures"
SOURCES = FIXTURES / "sources"
CSRF = {"X-Requested-With": "sniffalpha"}


def load(name: str):
    path = SOURCES / name
    return json.loads(path.read_text()) if path.suffix == ".json" else path.read_bytes()


@pytest.fixture(autouse=True)
def _env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("SNIFFALPHA_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("SNIFFALPHA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SNIFFALPHA_LLM_DIR", str(FIXTURES / "llm"))
    monkeypatch.setenv("SNIFFALPHA_LLM_PROVIDER", "mock")
    monkeypatch.setenv("SNIFFALPHA_MASTER_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("SNIFFALPHA_AUTO_SYNC_INSTRUMENTS", "false")
    monkeypatch.setenv("SNIFFALPHA_BOOTSTRAP_ADMIN_PASSWORD", "admin1234")
    for key in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    from sniffalpha import security
    from sniffalpha.adapters import http
    from sniffalpha.config import get_settings
    from sniffalpha.db import reset_engine
    from sniffalpha.services import radar

    get_settings.cache_clear()
    reset_engine()
    security.reset_fernet()
    http.clear_cache()
    http.reset_health()
    http.RateLimiter.enabled = False
    radar.clear_cache()
    yield
    reset_engine()
    get_settings.cache_clear()
    security.reset_fernet()


@pytest.fixture
def client() -> Iterator[TestClient]:
    from sniffalpha.main import create_app

    with TestClient(create_app(), base_url="http://127.0.0.1") as c:
        yield c


def login(c: TestClient, username: str = "admin", password: str = "admin1234") -> dict:
    r = c.post("/api/auth/login", json={"username": username, "password": password}, headers=CSRF)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def admin(client: TestClient) -> TestClient:
    login(client)
    return client


def make_user(c: TestClient, username: str, role: str, password: str = "password123") -> dict:
    r = c.post(
        "/api/admin/users",
        json={"username": username, "display_name": username.title(), "password": password, "role": role},
        headers=CSRF,
    )
    assert r.status_code == 200, r.text
    return r.json()


def _shift_klines(rows: list[list]) -> list[list]:
    step = rows[1][0] - rows[0][0]
    now = int(time.time() * 1000) // step * step
    offset = now - rows[-1][0]
    return [[r[0] + offset, *r[1:6], r[6] + offset, *r[7:]] for r in rows]


def _fresh_feed(xml: bytes) -> bytes:
    now = datetime.now(UTC)
    counter = iter(range(10_000))

    def stamp(_m: re.Match[bytes]) -> bytes:
        published = now - timedelta(minutes=20 * next(counter) + 5)
        return b"<pubDate>" + format_datetime(published).encode() + b"</pubDate>"

    return re.sub(rb"<pubDate>[^<]*</pubDate>", stamp, xml)


@pytest.fixture
def sources() -> Iterator[respx.MockRouter]:
    now_ms = int(time.time() * 1000)
    with respx.mock(assert_all_called=False, assert_all_mocked=True) as mock:

        def klines(request: httpx.Request) -> httpx.Response:
            interval = request.url.params.get("interval")
            rows = load("bn_klines_1h.json") if interval in ("1h", "15m", "4h") else load("bn_klines_1d.json")
            limit = int(request.url.params.get("limit", "500"))
            return httpx.Response(200, json=_shift_klines(rows)[-limit:])

        def book_ticker(request: httpx.Request) -> httpx.Response:
            sym = request.url.params.get("symbol")
            rows = [t for t in load("bn_tickers.json") if t["symbol"] == sym]
            if not rows:
                return httpx.Response(400, json={"code": -1121, "msg": "Invalid symbol."})
            return httpx.Response(200, json={k: rows[0][k] for k in ("symbol", "bidPrice", "askPrice")})

        def ticker(request: httpx.Request) -> httpx.Response:
            if "symbols" in request.url.params:
                wanted = json.loads(request.url.params["symbols"])
                rows = [t for t in load("bn_tickers.json") if t["symbol"] in wanted]
                if len(rows) != len(wanted):
                    return httpx.Response(400, json={"code": -1121, "msg": "Invalid symbol."})
                return httpx.Response(200, json=rows)
            sym = request.url.params.get("symbol")
            rows = [t for t in load("bn_tickers.json") if t["symbol"] == sym]
            if not rows:
                return httpx.Response(400, json={"code": -1121, "msg": "Invalid symbol."})
            return httpx.Response(200, json=rows[0])

        mock.get("https://data-api.binance.vision/api/v3/klines").mock(side_effect=klines)
        mock.get("https://data-api.binance.vision/api/v3/ticker/24hr").mock(side_effect=ticker)
        mock.get("https://data-api.binance.vision/api/v3/ticker/bookTicker").mock(side_effect=book_ticker)
        mock.get("https://data-api.binance.vision/api/v3/exchangeInfo").respond(json=load("bn_exchange_info.json"))

        def funding(request: httpx.Request) -> httpx.Response:
            if request.url.params.get("instId") == "ANY":
                return httpx.Response(200, json=load("okx_fr_any.json"))
            return httpx.Response(200, json=load("okx_fr.json"))

        def funding_hist(request: httpx.Request) -> httpx.Response:
            data = load("okx_frh.json")
            last = int(data["data"][0]["fundingTime"])
            shift = now_ms - last
            for row in data["data"]:
                row["fundingTime"] = str(int(row["fundingTime"]) + shift)
            return httpx.Response(200, json=data)

        def liqs(request: httpx.Request) -> httpx.Response:
            data = load("okx_liq.json")
            details = data["data"][0]["details"]
            after = request.url.params.get("after")
            shift = (int(after) - 1 if after else now_ms) - int(details[0]["ts"])
            for d in details:
                d["ts"] = str(int(d["ts"]) + shift)
            return httpx.Response(200, json=data)

        def open_interest(request: httpx.Request) -> httpx.Response:
            data = load("okx_oi_all.json")
            inst = request.url.params.get("instId")
            if inst:
                data["data"] = [d for d in data["data"] if d["instId"] == inst]
            return httpx.Response(200, json=data)

        okx = "https://www.okx.com/api/v5"
        mock.get(f"{okx}/public/funding-rate").mock(side_effect=funding)
        mock.get(f"{okx}/public/funding-rate-history").mock(side_effect=funding_hist)
        mock.get(f"{okx}/public/open-interest").mock(side_effect=open_interest)
        mock.get(f"{okx}/rubik/stat/contracts/open-interest-history").mock(
            side_effect=lambda request: httpx.Response(
                200, json=load("okx_oih_4h.json" if request.url.params.get("period") == "4H" else "okx_oih.json")
            )
        )
        mock.get(f"{okx}/rubik/stat/contracts/long-short-account-ratio-contract").respond(json=load("okx_lsr.json"))
        mock.get(f"{okx}/rubik/stat/taker-volume-contract").respond(json=load("okx_taker.json"))
        mock.get(f"{okx}/public/liquidation-orders").mock(side_effect=liqs)
        mock.get(f"{okx}/public/instruments").respond(json=load("okx_inst.json"))
        mock.get(f"{okx}/public/mark-price").respond(json=load("okx_mark.json"))
        mock.get(f"{okx}/market/index-tickers").respond(json=load("okx_idx.json"))
        mock.get(f"{okx}/market/ticker").respond(json=load("okx_ticker.json"))
        mock.get("https://api.exchange.coinbase.com/products/USDT-USD/ticker").respond(json=load("cb_usdt.json"))
        mock.get(url__regex=r"https://api\.exchange\.coinbase\.com/products/.*/ticker").respond(json=load("cb.json"))
        mock.get("https://www.deribit.com/api/v2/public/get_volatility_index_data").respond(json=load("dvol.json"))
        mock.get("https://www.deribit.com/api/v2/public/get_book_summary_by_currency").respond(
            json=load("deribit_book.json")
        )
        mock.get("https://api.alternative.me/fng/").respond(json=load("fng.json"))
        mock.get("https://api.coingecko.com/api/v3/global").respond(json=load("cg.json"))
        mock.get("https://stablecoins.llama.fi/stablecoincharts/all").respond(json=load("llama.json"))
        mock.get(url__regex=re.compile(r"https://(www\.)?coindesk\.com/.*")).respond(
            content=_fresh_feed(load("rss_coindesk.xml"))
        )
        mock.get(url__regex=re.compile(r"https://decrypt\.co/.*")).respond(content=_fresh_feed(load("rss_decrypt.xml")))
        mock.get(url__regex=re.compile(r"https://(cointelegraph\.com|www\.theblock\.co|bitcoinmagazine\.com)/.*")).respond(
            status_code=503
        )
        yield mock
