from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from .conftest import CSRF, load, login, make_user

TICKER_URL = "https://data-api.binance.vision/api/v3/ticker/24hr"
DECISIONS_REVISION = "1f8ab3823784"
DECISION_KEYS = {
    "id", "symbol", "action", "report_id", "report_title", "report_direction", "thesis", "invalidation",
    "review_at", "tags", "price_at_decision", "price_now", "ret_since_pct", "status", "outcome_note",
    "created_by", "created_at", "updated_at", "report_outcome",
}


class Ticker:
    def __init__(self) -> None:
        self.prices = {t["symbol"]: t["lastPrice"] for t in load("bn_tickers.json")}
        self.fail = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if self.fail:
            return httpx.Response(503)
        wanted = json.loads(request.url.params["symbols"]) if "symbols" in request.url.params else [
            request.url.params["symbol"]
        ]
        rows = [t | {"lastPrice": self.prices[t["symbol"]]} for t in load("bn_tickers.json") if t["symbol"] in wanted]
        if "symbol" in request.url.params:
            return httpx.Response(200, json=rows[0])
        return httpx.Response(200, json=rows)


@dataclass
class Team:
    admin: TestClient
    trader: TestClient
    trader2: TestClient
    researcher: TestClient
    ticker: Ticker
    route: respx.Route
    report_id: int


def _client(app: Any, username: str, password: str) -> TestClient:
    c = TestClient(app, base_url="http://127.0.0.1")
    login(c, username, password)
    return c


def _seed() -> int:
    from sniffalpha.db import SessionLocal
    from sniffalpha.models import Instrument, Report

    with SessionLocal() as db:
        for base in ("BTC", "ETH", "SOL"):
            db.add(Instrument(symbol=f"{base}USDT", base=base, quote="USDT"))
        report = Report(type="coin_deep_dive", symbol="BTCUSDT", status="completed", provider="mock",
                        model="mock-v1", is_mock=True, created_by_id=1, title="BTC 深度報告：偏空",
                        direction="bearish", confidence="medium")
        db.add(report)
        db.commit()
        return report.id


@pytest.fixture
def team() -> Iterator[Team]:
    from sniffalpha.adapters import http
    from sniffalpha.main import create_app

    app = create_app()
    ticker = Ticker()
    with TestClient(app, base_url="http://127.0.0.1") as admin, respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        route = mock.get(TICKER_URL).mock(side_effect=ticker)
        login(admin)
        make_user(admin, "trader", "trader")
        make_user(admin, "trader2", "trader")
        make_user(admin, "reader", "researcher")
        report_id = _seed()
        yield Team(admin, _client(app, "trader", "password123"), _client(app, "trader2", "password123"),
                   _client(app, "reader", "password123"), ticker, route, report_id)
    http.clear_cache()


def _create(c: TestClient, **fields: Any) -> httpx.Response:
    body = {"symbol": "BTCUSDT", "action": "open_long", "thesis": "資金費率轉負、空方擁擠"} | fields
    return c.post("/api/decisions", json=body, headers=CSRF)


def _patch(c: TestClient, decision_id: int, **fields: Any) -> httpx.Response:
    return c.patch(f"/api/decisions/{decision_id}", json=fields, headers=CSRF)


def test_create_fills_price_report_and_author(team: Team) -> None:
    r = _create(team.trader, action="open_short", report_id=team.report_id, invalidation="站回 30 日高點",
                review_at="2026-12-10", tags=["swing", " swing ", "funding"])
    assert r.status_code == 201, r.text
    d = r.json()
    assert set(d) == DECISION_KEYS
    assert d["symbol"] == "BTCUSDT" and d["action"] == "open_short" and d["status"] == "open"
    assert d["report_id"] == team.report_id
    assert (d["report_title"], d["report_direction"]) == ("BTC 深度報告：偏空", "bearish")
    assert d["price_at_decision"] == d["price_now"] == 59338.51
    assert d["ret_since_pct"] == 0.0
    assert d["review_at"] == "2026-12-10"
    assert d["tags"] == ["swing", "funding"]
    assert d["outcome_note"] is None and d["invalidation"] == "站回 30 日高點"
    assert d["created_by"]["username"] == "trader" and set(d["created_by"]) == {"id", "username"}
    assert d["created_at"].endswith("Z") and d["updated_at"].endswith("Z")
    assert team.trader.get(f"/api/decisions/{d['id']}").json() == d


def test_symbol_is_normalised_and_report_is_optional(team: Team) -> None:
    d = _create(team.admin, symbol=" eth ").json()
    assert d["symbol"] == "ETHUSDT" and d["report_id"] is None and d["report_title"] is None
    assert d["price_at_decision"] == 1662.4


@pytest.mark.parametrize(("fields", "code"), [
    ({"symbol": "NOPEUSDT"}, "unknown_symbol"),
    ({"report_id": 9999}, "unknown_report"),
])
def test_unknown_symbol_and_report(team: Team, fields: dict[str, Any], code: str) -> None:
    r = _create(team.trader, **fields)
    assert r.status_code == 422 and r.json()["code"] == code
    assert team.trader.get("/api/decisions").json() == []


@pytest.mark.parametrize("fields", [
    {"thesis": ""},
    {"thesis": "   "},
    {"thesis": "x" * 2001},
    {"action": "buy"},
    {"tags": [f"t{i}" for i in range(9)]},
    {"tags": ["x" * 25]},
    {"tags": [""]},
    {"review_at": "next week"},
    {"status": "closed"},
])
def test_input_validation(team: Team, fields: dict[str, Any]) -> None:
    r = _create(team.trader, **fields)
    assert r.status_code == 422 and r.json()["code"] == "validation_error"


def test_limits_are_inclusive(team: Team) -> None:
    r = _create(team.trader, thesis="x" * 2000, tags=[f"{i}" * 24 for i in range(1, 9)])
    assert r.status_code == 201, r.text


def test_researcher_is_read_only(team: Team) -> None:
    d = _create(team.trader).json()
    assert _create(team.researcher).status_code == 403
    assert _patch(team.researcher, d["id"], status="closed").status_code == 403
    assert team.researcher.get("/api/decisions").json()[0]["id"] == d["id"]
    assert team.researcher.get(f"/api/decisions/{d['id']}").status_code == 200


def test_requires_login_and_csrf(team: Team) -> None:
    anon = TestClient(team.admin.app, base_url="http://127.0.0.1")
    assert anon.get("/api/decisions").status_code == 401
    r = team.trader.post("/api/decisions", json={"symbol": "BTCUSDT", "action": "hold", "thesis": "x"})
    assert r.status_code == 403


def test_price_fetch_failure_still_creates(team: Team) -> None:
    team.ticker.fail = True
    r = _create(team.trader)
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["price_at_decision"] is None and d["price_now"] is None and d["ret_since_pct"] is None
    listed = team.trader.get("/api/decisions")
    assert listed.status_code == 200 and listed.json()[0]["price_now"] is None


def test_price_fetch_network_error_still_creates(team: Team) -> None:
    team.route.side_effect = httpx.ConnectError("boom")
    r = _create(team.trader)
    assert r.status_code == 201 and r.json()["price_at_decision"] is None


def test_patch_permissions(team: Team) -> None:
    d = _create(team.trader).json()
    assert _patch(team.trader2, d["id"], status="closed").status_code == 403
    assert _patch(team.trader, 9999, status="closed").status_code == 404
    r = _patch(team.trader, d["id"], status="closed", outcome_note="停損出場")
    assert r.status_code == 200, r.text
    assert (r.json()["status"], r.json()["outcome_note"]) == ("closed", "停損出場")
    r = _patch(team.admin, d["id"], status="invalidated")
    assert r.status_code == 200 and r.json()["status"] == "invalidated"


def test_patch_only_allows_four_fields(team: Team) -> None:
    d = _create(team.trader, review_at="2026-12-10", invalidation="跌破 MA200").json()
    for field, value in (("thesis", "改寫論點"), ("symbol", "ETHUSDT"), ("action", "close"),
                         ("price_at_decision", 1.0), ("tags", ["x"]), ("report_id", None)):
        r = _patch(team.trader, d["id"], **{field: value})
        assert r.status_code == 422, field
    assert _patch(team.trader, d["id"], status=None).status_code == 422
    assert _patch(team.trader, d["id"], status="archived").status_code == 422
    r = _patch(team.trader, d["id"], review_at=None, invalidation="  ", outcome_note="檢討：進場過早")
    assert r.status_code == 200
    after = r.json()
    assert after["review_at"] is None and after["invalidation"] is None
    assert after["outcome_note"] == "檢討：進場過早" and after["status"] == "open"
    assert {k: after[k] for k in ("thesis", "symbol", "action", "tags", "price_at_decision", "created_at")} == {
        k: d[k] for k in ("thesis", "symbol", "action", "tags", "price_at_decision", "created_at")
    }
    assert after["updated_at"] >= d["updated_at"]


def test_no_delete_endpoint(team: Team) -> None:
    d = _create(team.trader).json()
    assert team.admin.delete(f"/api/decisions/{d['id']}", headers=CSRF).status_code == 405


def test_list_uses_one_batch_price_call_and_filters(team: Team) -> None:
    from sniffalpha.adapters import http

    btc = _create(team.trader).json()
    eth = _create(team.trader2, symbol="ETHUSDT", action="stand_aside").json()
    btc2 = _create(team.admin, action="reduce").json()
    _patch(team.trader, btc["id"], status="closed")

    http.clear_cache()
    team.ticker.prices |= {"BTCUSDT": "60525.28", "ETHUSDT": "1645.776"}
    before = team.route.call_count
    rows = team.trader.get("/api/decisions").json()
    assert team.route.call_count == before + 1
    assert json.loads(team.route.calls.last.request.url.params["symbols"]) == ["BTCUSDT", "ETHUSDT"]
    assert [r["id"] for r in rows] == [btc2["id"], eth["id"], btc["id"]]
    by_id = {r["id"]: r for r in rows}
    assert by_id[btc["id"]]["price_now"] == 60525.28 and by_id[btc["id"]]["ret_since_pct"] == 2.0
    assert by_id[eth["id"]]["ret_since_pct"] == -1.0
    assert by_id[btc["id"]]["status"] == "closed"

    def ids(**params: Any) -> list[int]:
        r = team.trader.get("/api/decisions", params=params)
        assert r.status_code == 200, r.text
        return [row["id"] for row in r.json()]

    assert ids(symbol="btc") == [btc2["id"], btc["id"]]
    assert ids(status="closed") == [btc["id"]]
    assert ids(mine="true") == [btc["id"]]
    assert ids(limit=1) == [btc2["id"]]
    assert team.trader.get("/api/decisions", params={"status": "archived"}).status_code == 422
    assert team.trader.get("/api/decisions", params={"limit": 0}).status_code == 422


def test_list_with_failed_prices_still_returns_rows(team: Team) -> None:
    from sniffalpha.adapters import http

    _create(team.trader)
    http.clear_cache()
    team.ticker.fail = True
    rows = team.trader.get("/api/decisions").json()
    assert rows[0]["price_at_decision"] == 59338.51
    assert rows[0]["price_now"] is None and rows[0]["ret_since_pct"] is None


class OutcomeStub:
    def __init__(self) -> None:
        self.calls: list[tuple[int, float | None]] = []
        self.fail = False

    def __call__(self, report: Any, price_now: float | None, now: Any) -> dict[str, Any]:
        self.calls.append((report.id, price_now))
        if self.fail:
            raise RuntimeError("boom")
        return {"report_id": report.id, "direction": report.direction, "hit": False, "ret_since_pct": 2.0,
                "frozen": False, "matured": True, "price_now": price_now}


@pytest.fixture
def outcomes(monkeypatch: pytest.MonkeyPatch) -> OutcomeStub:
    from sniffalpha.services import scoreboard

    stub = OutcomeStub()
    monkeypatch.setattr(scoreboard, "outcome_of", stub, raising=False)
    return stub


def _add_report(**fields: Any) -> int:
    from sniffalpha.db import SessionLocal
    from sniffalpha.models import Report

    with SessionLocal() as db:
        report = Report(**({"type": "coin_deep_dive", "symbol": "ETHUSDT", "status": "completed", "provider": "mock",
                            "model": "mock-v1", "is_mock": True, "created_by_id": 1, "direction": "bullish"} | fields))
        db.add(report)
        db.commit()
        return report.id


OUTCOME = {"direction": "bearish", "hit": False, "ret_since_pct": 2.0, "frozen": False, "matured": True}


def test_report_outcome_on_every_endpoint(team: Team, outcomes: OutcomeStub) -> None:
    linked = _create(team.trader, report_id=team.report_id).json()
    assert linked["report_outcome"] == OUTCOME
    assert outcomes.calls == [(team.report_id, 59338.51)]
    assert team.trader.get(f"/api/decisions/{linked['id']}").json()["report_outcome"] == OUTCOME
    assert _patch(team.trader, linked["id"], status="closed").json()["report_outcome"] == OUTCOME
    assert team.trader.get("/api/decisions").json()[0]["report_outcome"] == OUTCOME

    plain = _create(team.trader).json()
    brief = _create(team.trader, report_id=_add_report(type="daily_brief", symbol=None)).json()
    before = len(outcomes.calls)
    assert plain["report_outcome"] is None and brief["report_outcome"] is None
    assert team.trader.get(f"/api/decisions/{brief['id']}").json()["report_outcome"] is None
    assert len(outcomes.calls) == before


def test_list_computes_each_report_once_in_one_price_call(team: Team, outcomes: OutcomeStub) -> None:
    from sniffalpha.adapters import http

    eth_report = _add_report()
    frozen_report = _add_report(symbol="SOLUSDT", maturity_price=150.0)
    for _ in range(3):
        _create(team.trader, report_id=team.report_id)
    _create(team.trader, report_id=eth_report)
    _create(team.trader, report_id=frozen_report)
    http.clear_cache()
    outcomes.calls.clear()
    before = team.route.call_count
    rows = team.trader.get("/api/decisions").json()
    assert team.route.call_count == before + 1
    assert json.loads(team.route.calls.last.request.url.params["symbols"]) == ["BTCUSDT", "ETHUSDT"]
    assert sorted(outcomes.calls) == sorted([(team.report_id, 59338.51), (eth_report, 1662.4), (frozen_report, None)])
    assert [r["report_outcome"]["direction"] for r in rows] == ["bullish", "bullish", "bearish", "bearish", "bearish"]


def test_report_outcome_failure_is_null(team: Team, outcomes: OutcomeStub) -> None:
    outcomes.fail = True
    r = _create(team.trader, report_id=team.report_id)
    assert r.status_code == 201 and r.json()["report_outcome"] is None
    assert team.trader.get("/api/decisions").json()[0]["report_outcome"] is None


def test_report_id_filter_combines_with_others(team: Team, outcomes: OutcomeStub) -> None:
    other = _add_report()
    a = _create(team.trader, report_id=team.report_id).json()
    b = _create(team.trader2, report_id=team.report_id).json()
    c = _create(team.trader, report_id=other, symbol="ETHUSDT").json()
    _create(team.trader)
    _patch(team.trader, a["id"], status="closed")

    def ids(**params: Any) -> list[int]:
        r = team.trader.get("/api/decisions", params=params)
        assert r.status_code == 200, r.text
        return [row["id"] for row in r.json()]

    assert ids(report_id=team.report_id) == [b["id"], a["id"]]
    assert ids(report_id=team.report_id, mine="true") == [a["id"]]
    assert ids(report_id=team.report_id, status="open") == [b["id"]]
    assert ids(report_id=other, symbol="eth") == [c["id"]]
    assert ids(report_id=other, symbol="btc") == []
    assert ids(report_id=9999) == []
    assert team.trader.get("/api/decisions", params={"report_id": 0}).status_code == 422
    assert team.trader.get("/api/decisions", params={"report_id": "x"}).status_code == 422


def test_report_outcome_uses_scoreboard_calculation(team: Team) -> None:
    from datetime import timedelta

    from sniffalpha.db import SessionLocal
    from sniffalpha.models import Snapshot
    from sniffalpha.timeutil import utcnow

    with SessionLocal() as db:
        snap = Snapshot(scope="coin", symbol="BTCUSDT", evidence=[{"id": "price.last", "value": 60000.0}])
        db.add(snap)
        db.commit()
        snap_id = snap.id
    old = utcnow() - timedelta(days=2)
    live = _add_report(symbol="BTCUSDT", direction="bearish", snapshot_id=snap_id, output={"horizon": "swing"},
                       created_at=old)
    matured = _add_report(symbol="BTCUSDT", direction="bullish", snapshot_id=snap_id,
                          output={"horizon": "intraday"}, created_at=old, maturity_price=61200.0)
    a = _create(team.trader, report_id=live).json()
    b = _create(team.trader, report_id=matured).json()
    assert a["report_outcome"] == {"direction": "bearish", "hit": True, "ret_since_pct": -1.1, "frozen": False,
                                   "matured": False}
    assert b["report_outcome"] == {"direction": "bullish", "hit": True, "ret_since_pct": 2.0, "frozen": True,
                                   "matured": True}
    rows = {r["id"]: r for r in team.trader.get("/api/decisions").json()}
    assert rows[a["id"]]["report_outcome"] == a["report_outcome"]
    assert rows[b["id"]]["report_outcome"] == b["report_outcome"]


def test_get_unknown_decision_is_404(team: Team) -> None:
    r = team.trader.get("/api/decisions/9999")
    assert r.status_code == 404 and r.json()["code"] == "not_found"


def _engine():
    from sniffalpha.config import get_settings

    return create_engine(get_settings().resolved_database_url)


def test_migration_upgrades_empty_database() -> None:
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from sniffalpha.db import Base
    from sniffalpha.migrate import upgrade_db

    upgrade_db()
    engine = _engine()
    with engine.connect() as conn:
        assert "decisions" in inspect(conn).get_table_names()
        diffs = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()
    assert [d for d in diffs if "decisions" in repr(d)] == []


def test_migration_upgrades_existing_database() -> None:
    from alembic import command
    from alembic.script import ScriptDirectory

    from sniffalpha.migrate import alembic_config

    cfg = alembic_config()
    previous = ScriptDirectory.from_config(cfg).get_revision(DECISIONS_REVISION).down_revision
    command.upgrade(cfg, previous)
    engine = _engine()
    with engine.begin() as conn:
        assert "decisions" not in inspect(conn).get_table_names()
        conn.execute(text(
            "INSERT INTO users (id, username, display_name, role, is_active, created_at, updated_at) "
            "VALUES (1, 'old', 'Old', 'trader', 1, '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
        ))
        conn.execute(text(
            "INSERT INTO instruments (symbol, base, quote, venue, market, asset_class, status, updated_at) "
            "VALUES ('BTCUSDT', 'BTC', 'USDT', 'binance', 'spot', 'crypto', 'TRADING', '2026-12-01 00:00:00')"
        ))

    command.upgrade(cfg, "head")
    with engine.begin() as conn:
        assert conn.execute(text("SELECT username FROM users")).scalar_one() == "old"
        conn.execute(text(
            "INSERT INTO decisions (symbol, action, thesis, tags, status, created_by_id, created_at, updated_at) "
            "VALUES ('BTCUSDT', 'hold', 'x', '[]', 'open', 1, '2026-12-02 00:00:00', '2026-12-02 00:00:00')"
        ))
        assert conn.execute(text("SELECT count(*) FROM decisions")).scalar_one() == 1

    command.downgrade(cfg, previous)
    with engine.connect() as conn:
        assert "decisions" not in inspect(conn).get_table_names()
        assert conn.execute(text("SELECT count(*) FROM instruments")).scalar_one() == 1
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        assert "decisions" in inspect(conn).get_table_names()
    engine.dispose()
