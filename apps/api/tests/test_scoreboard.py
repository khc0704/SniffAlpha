from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from sniffalpha.services import scoreboard as sb
from sniffalpha.timeutil import utcnow

from .conftest import login, make_user

TICKER_URL = "https://data-api.binance.vision/api/v3/ticker/24hr"
KLINES_URL = "https://data-api.binance.vision/api/v3/klines"


@pytest.fixture
def api() -> Iterator[TestClient]:
    from sniffalpha.main import create_app
    from sniffalpha.routers import scoreboard as scoreboard_router

    app = create_app()
    if "/api/scoreboard" not in app.openapi()["paths"]:
        app.include_router(scoreboard_router.router)
    with TestClient(app, base_url="http://127.0.0.1") as c:
        yield c


@pytest.fixture
def authed(api: TestClient) -> TestClient:
    login(api)
    return api


@pytest.fixture(autouse=True)
def _reset_freeze_failures() -> Iterator[None]:
    sb.freeze_failures.clear()
    yield
    sb.freeze_failures.clear()


@pytest.fixture
def prices(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    state: dict[str, Any] = {"prices": {}, "calls": [], "closes": {}, "close_calls": []}

    async def fake(symbols: list[str]) -> dict[str, float]:
        state["calls"].append(list(symbols))
        return {s: p for s, p in state["prices"].items() if s in symbols}

    async def fake_close(symbol: str, maturity_at: Any, now: Any) -> float | None:
        state["close_calls"].append(symbol)
        close = state["closes"].get(symbol)
        if isinstance(close, Exception):
            raise close
        return close

    monkeypatch.setattr(sb, "current_prices", fake)
    monkeypatch.setattr(sb, "maturity_close", fake_close)
    return state


def add_report(
    *,
    symbol: str = "BTCUSDT",
    direction: str = "bullish",
    confidence: str = "medium",
    horizon: str = "swing",
    age_hours: float = 1,
    price: float | None = 100.0,
    provider: str = "mock",
    is_mock: bool = True,
    type_: str = "coin_deep_dive",
    status: str = "completed",
) -> int:
    from sniffalpha.db import SessionLocal
    from sniffalpha.models import Report, Snapshot

    evidence = [{"id": "price.ret_24h", "value": 1.2, "unit": "%"}]
    if price is not None:
        evidence.append({"id": "price.last", "value": price, "unit": "USDT"})
    created = utcnow() - timedelta(hours=age_hours)
    with SessionLocal() as db:
        snap = Snapshot(scope="coin", symbol=symbol, evidence=evidence, errors=[], created_at=created)
        db.add(snap)
        db.flush()
        r = Report(
            type=type_,
            symbol=symbol,
            status=status,
            provider=provider,
            model="mock-v1" if is_mock else f"{provider}-model",
            is_mock=is_mock,
            created_by_id=1,
            created_at=created,
            snapshot_id=snap.id,
            direction=direction,
            confidence=confidence,
            output={"direction": direction, "confidence": confidence, "horizon": horizon},
        )
        db.add(r)
        db.commit()
        return r.id


def get(c: TestClient, **params: Any) -> dict[str, Any]:
    r = c.get("/api/scoreboard", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def by_id(board: dict[str, Any]) -> dict[int, dict[str, Any]]:
    return {i["report_id"]: i for i in board["items"]}


class TestUnits:
    @pytest.mark.parametrize(
        ("direction", "ret", "expected"),
        [
            ("bullish", 1.5, True),
            ("bullish", -0.2, False),
            ("bearish", -3.0, True),
            ("bearish", 0.4, False),
            ("bullish", 0.0, False),
            ("neutral", 5.0, None),
            ("bullish", None, None),
        ],
    )
    def test_judge(self, direction, ret, expected):
        assert sb.judge(direction, ret) is expected

    def test_return_pct(self):
        assert sb.return_pct(59201.0, 60123.4) == 1.56
        assert sb.return_pct(0.0, 10.0) is None
        assert sb.return_pct(None, 10.0) is None
        assert sb.return_pct(10.0, None) is None

    def test_rate(self):
        assert sb.rate(0, 0) is None
        assert sb.rate(2, 3) == 0.6667


def test_requires_login(api: TestClient):
    assert api.get("/api/scoreboard").status_code == 401


def test_empty_board_has_null_rates(authed: TestClient, prices):
    board = get(authed)
    assert board["as_of"].endswith("Z")
    s = board["summary"]
    assert (s["total"], s["directional"], s["matured"], s["hits"]) == (0, 0, 0, 0)
    assert s["hit_rate"] is None and s["provisional_hit_rate"] is None
    assert s["by_confidence"] == {
        level: {"directional": 0, "matured": 0, "hits": 0, "hit_rate": None}
        for level in ("high", "medium", "low")
    }
    assert s["by_provider"] == {}
    assert board["items"] == []
    assert prices["calls"] == [[]]


def test_hits_misses_maturity_and_summary(authed: TestClient, prices):
    prices["prices"] = {"BTCUSDT": 110.0, "ETHUSDT": 90.0}
    bull_hit = add_report(
        symbol="BTCUSDT", direction="bullish", confidence="high", horizon="swing", age_hours=200
    )
    bear_miss = add_report(
        symbol="BTCUSDT", direction="bearish", confidence="high", horizon="intraday", age_hours=30
    )
    bear_hit = add_report(
        symbol="ETHUSDT", direction="bearish", confidence="low", horizon="position", age_hours=48
    )
    bull_young = add_report(
        symbol="BTCUSDT", direction="bullish", confidence="medium", horizon="swing", age_hours=2
    )
    neutral = add_report(
        symbol="ETHUSDT", direction="neutral", confidence="medium", horizon="swing", age_hours=300
    )

    board = get(authed)
    items = by_id(board)
    assert [i["report_id"] for i in board["items"]] == [bull_young, bear_miss, bear_hit, bull_hit, neutral]

    a = items[bull_hit]
    assert set(a) == {
        "report_id",
        "symbol",
        "created_at",
        "provider",
        "model",
        "is_mock",
        "direction",
        "confidence",
        "horizon",
        "horizon_hours",
        "price_at_report",
        "price_now",
        "ret_since_pct",
        "matured",
        "hit",
        "maturity_at",
        "price_at_maturity",
        "frozen",
        "decision_count",
    }
    assert (a["price_at_report"], a["price_now"], a["ret_since_pct"]) == (100.0, 110.0, 10.0)
    assert (a["horizon_hours"], a["matured"], a["hit"]) == (168, True, True)
    assert (items[bear_miss]["horizon_hours"], items[bear_miss]["matured"], items[bear_miss]["hit"]) == (
        24,
        True,
        False,
    )
    assert items[bear_hit]["ret_since_pct"] == -10.0
    assert (items[bear_hit]["horizon_hours"], items[bear_hit]["matured"], items[bear_hit]["hit"]) == (
        720,
        False,
        True,
    )
    assert (items[bull_young]["matured"], items[bull_young]["hit"]) == (False, True)
    assert items[neutral]["matured"] is True
    assert items[neutral]["hit"] is None

    s = board["summary"]
    assert (s["total"], s["directional"], s["matured"], s["hits"]) == (5, 4, 2, 1)
    assert s["hit_rate"] == 0.5
    assert (s["provisional_hits"], s["provisional_hit_rate"]) == (3, 0.75)
    assert s["by_confidence"]["high"] == {"directional": 2, "matured": 2, "hits": 1, "hit_rate": 0.5}
    assert s["by_confidence"]["medium"] == {"directional": 1, "matured": 0, "hits": 0, "hit_rate": None}
    assert s["by_confidence"]["low"] == {"directional": 1, "matured": 0, "hits": 0, "hit_rate": None}
    assert s["by_provider"] == {"mock": {"directional": 4, "matured": 2, "hits": 1, "hit_rate": 0.5}}
    assert prices["calls"] == [["BTCUSDT", "ETHUSDT"]]


def test_missing_prices_give_null_hit(authed: TestClient, prices):
    prices["prices"] = {"BTCUSDT": 120.0}
    no_snapshot_price = add_report(symbol="BTCUSDT", price=None, age_hours=200)
    no_current_price = add_report(symbol="SOLUSDT", age_hours=200)
    zero_price = add_report(symbol="BTCUSDT", price=0.0, age_hours=200)

    board = get(authed)
    items = by_id(board)
    assert items[no_snapshot_price]["price_at_report"] is None
    assert items[no_snapshot_price]["price_now"] == 120.0
    assert items[no_current_price]["price_now"] is None
    assert items[zero_price]["price_at_report"] == 0.0
    for rid in (no_snapshot_price, no_current_price, zero_price):
        assert items[rid]["ret_since_pct"] is None
        assert items[rid]["hit"] is None
        assert items[rid]["matured"] is True
    s = board["summary"]
    assert (s["directional"], s["matured"], s["hits"], s["hit_rate"]) == (3, 0, 0, None)
    assert (s["provisional_hits"], s["provisional_hit_rate"]) == (0, None)


def test_include_mock_false(authed: TestClient, prices):
    prices["prices"] = {"BTCUSDT": 110.0}
    add_report(provider="mock", is_mock=True)
    real = add_report(provider="gemini", is_mock=False, age_hours=200)

    with_mock = get(authed)
    assert with_mock["summary"]["total"] == 2
    assert set(with_mock["summary"]["by_provider"]) == {"gemini", "mock"}

    board = get(authed, include_mock="false")
    assert [i["report_id"] for i in board["items"]] == [real]
    assert board["items"][0]["is_mock"] is False
    assert board["summary"]["by_provider"] == {
        "gemini": {"directional": 1, "matured": 1, "hits": 1, "hit_rate": 1.0}
    }


def test_days_symbol_provider_filters(authed: TestClient, prices):
    prices["prices"] = {"BTCUSDT": 110.0, "ETHUSDT": 110.0}
    recent = add_report(symbol="BTCUSDT", age_hours=24 * 5)
    old = add_report(symbol="BTCUSDT", age_hours=24 * 40)
    eth = add_report(symbol="ETHUSDT", provider="anthropic", is_mock=False)

    assert {i["report_id"] for i in get(authed)["items"]} == {recent, eth}
    assert {i["report_id"] for i in get(authed, days=7)["items"]} == {recent, eth}
    assert {i["report_id"] for i in get(authed, days=60)["items"]} == {recent, old, eth}
    assert [i["report_id"] for i in get(authed, days=60, symbol="btcusdt")["items"]] == [recent, old]
    assert [i["report_id"] for i in get(authed, provider="anthropic")["items"]] == [eth]
    assert get(authed, symbol="")["summary"]["total"] == 2
    assert authed.get("/api/scoreboard", params={"days": 0}).status_code == 422


def test_only_completed_coin_reports(authed: TestClient, prices):
    keep = add_report()
    add_report(type_="daily_brief")
    add_report(status="failed")
    add_report(status="running")
    assert [i["report_id"] for i in get(authed)["items"]] == [keep]


def test_one_batch_ticker_call_and_soft_failure(authed: TestClient):
    for symbol in ("BTCUSDT", "ETHUSDT", "BTCUSDT", "ETHUSDT", "BTCUSDT"):
        add_report(symbol=symbol, age_hours=200)

    def ticker(request: httpx.Request) -> httpx.Response:
        wanted = json.loads(request.url.params["symbols"])
        return httpx.Response(200, json=[{"symbol": s, "lastPrice": "125.5"} for s in wanted])

    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        route = mock.get(TICKER_URL).mock(side_effect=ticker)
        mock.get(KLINES_URL).respond(status_code=503)
        board = get(authed)
    assert route.call_count == 1
    assert json.loads(route.calls[0].request.url.params["symbols"]) == ["BTCUSDT", "ETHUSDT"]
    assert all(i["price_now"] == 125.5 and i["hit"] is True for i in board["items"])
    assert board["summary"]["hit_rate"] == 1.0

    from sniffalpha.adapters import http

    http.clear_cache()
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        mock.get(TICKER_URL).respond(status_code=503)
        mock.get(KLINES_URL).respond(status_code=503)
        board = get(authed)
    assert all(
        i["price_now"] is None and i["ret_since_pct"] is None and i["hit"] is None for i in board["items"]
    )
    s = board["summary"]
    assert (s["total"], s["directional"], s["matured"], s["hit_rate"], s["provisional_hit_rate"]) == (
        5,
        5,
        0,
        None,
        None,
    )


def maturity_price_in_db(report_id: int) -> float | None:
    from sniffalpha.db import SessionLocal
    from sniffalpha.models import Report

    with SessionLocal() as db:
        return db.get(Report, report_id).maturity_price


class TestFreezing:
    def test_freeze_writes_close_and_drives_hit(self, authed: TestClient, prices):
        rid = add_report(direction="bullish", age_hours=200, price=100.0)
        fresh = add_report(direction="bullish", age_hours=10, price=100.0)
        prices["prices"] = {"BTCUSDT": 90.0}
        prices["closes"] = {"BTCUSDT": 130.0}
        items = by_id(get(authed))
        item = items[rid]
        assert (item["frozen"], item["price_at_maturity"], item["price_now"]) == (True, 130.0, 90.0)
        assert (item["ret_since_pct"], item["hit"], item["matured"]) == (30.0, True, True)
        created = datetime.fromisoformat(item["created_at"].removesuffix("Z"))
        assert item["maturity_at"] == sb.iso(created + timedelta(hours=168))
        assert items[fresh]["frozen"] is False and items[fresh]["hit"] is False
        assert maturity_price_in_db(rid) == 130.0
        assert prices["close_calls"] == ["BTCUSDT"]

        board = get(authed)
        assert prices["close_calls"] == ["BTCUSDT"]
        assert by_id(board)[rid]["price_at_maturity"] == 130.0
        s = board["summary"]
        assert (s["matured"], s["hits"], s["hit_rate"]) == (1, 1, 1.0)
        assert (s["provisional_hits"], s["provisional_hit_rate"]) == (1, 0.5)

    def test_failed_or_missing_close_stays_unfrozen(self, authed: TestClient, prices):
        btc = add_report(symbol="BTCUSDT", direction="bullish", age_hours=200, price=100.0)
        eth = add_report(symbol="ETHUSDT", direction="bullish", age_hours=200, price=100.0)
        prices["prices"] = {"BTCUSDT": 90.0, "ETHUSDT": 110.0}
        prices["closes"] = {"BTCUSDT": RuntimeError("boom"), "ETHUSDT": None}
        items = by_id(get(authed))
        for rid, hit in ((btc, False), (eth, True)):
            assert (items[rid]["frozen"], items[rid]["price_at_maturity"], items[rid]["hit"]) == (False, None, hit)
            assert maturity_price_in_db(rid) is None
        get(authed)
        assert sorted(prices["close_calls"]) == ["BTCUSDT", "BTCUSDT", "ETHUSDT", "ETHUSDT"]

    def test_batch_limit_continues_next_request(self, authed: TestClient, prices):
        ids = [add_report(age_hours=200 + i, price=100.0) for i in range(sb.FREEZE_BATCH + 5)]
        prices["closes"] = {"BTCUSDT": 120.0}
        first = by_id(get(authed))
        assert sum(first[i]["frozen"] for i in ids) == sb.FREEZE_BATCH
        assert all(first[i]["frozen"] for i in ids[-sb.FREEZE_BATCH:])
        second = by_id(get(authed))
        assert all(second[i]["frozen"] for i in ids)
        assert len(prices["close_calls"]) == len(ids)


class TestFreezeCooldown:
    T0 = datetime(2026, 12, 3, 0, 0)

    class Db:
        def __init__(self) -> None:
            self.commits = 0

        def commit(self) -> None:
            self.commits += 1

    def report(self, rid: int) -> Any:
        from sniffalpha.models import Report

        return Report(id=rid, symbol="BTCUSDT", created_at=self.T0 - timedelta(hours=200), output={"horizon": "swing"})

    def fetcher(self, result: dict[str, Any], calls: list[datetime]) -> Any:
        async def fetch_close(symbol: str, maturity: datetime, now: datetime) -> float | None:
            calls.append(now)
            return result["close"]

        return fetch_close

    async def fail_until_cooling(self, failures: Any, report: Any, fetch_close: Any, start: datetime) -> datetime:
        at = start
        for _ in range(sb.FREEZE_MAX_FAILURES):
            assert await sb.freeze_matured(self.Db(), [report], at, fetch_close, failures) == 0
            at += timedelta(minutes=1)
        return at - timedelta(minutes=1)

    async def test_skipped_after_consecutive_failures_and_retried_after_cooldown(self):
        failures, report, calls, result = sb.FreezeFailures(), self.report(1), [], {"close": None}
        fetch_close = self.fetcher(result, calls)
        last_fail = await self.fail_until_cooling(failures, report, fetch_close, self.T0)
        assert len(calls) == sb.FREEZE_MAX_FAILURES

        for at in (last_fail + timedelta(minutes=1), last_fail + sb.FREEZE_COOLDOWN - timedelta(seconds=1)):
            await sb.freeze_matured(self.Db(), [report], at, fetch_close, failures)
        assert len(calls) == sb.FREEZE_MAX_FAILURES

        retry_at = last_fail + sb.FREEZE_COOLDOWN
        result["close"] = 123.0
        db = self.Db()
        assert await sb.freeze_matured(db, [report], retry_at, fetch_close, failures) == 1
        assert (calls[-1], report.maturity_price, db.commits) == (retry_at, 123.0, 1)
        assert (failures.counts, failures.until) == ({}, {})

    async def test_failure_after_cooldown_cools_again_and_success_resets(self):
        failures, report, calls, result = sb.FreezeFailures(), self.report(1), [], {"close": None}
        fetch_close = self.fetcher(result, calls)
        last_fail = await self.fail_until_cooling(failures, report, fetch_close, self.T0)
        retry_at = last_fail + sb.FREEZE_COOLDOWN
        await sb.freeze_matured(self.Db(), [report], retry_at, fetch_close, failures)
        await sb.freeze_matured(self.Db(), [report], retry_at + timedelta(minutes=1), fetch_close, failures)
        assert len(calls) == sb.FREEZE_MAX_FAILURES + 1
        assert failures.cooling(report.id, retry_at + timedelta(minutes=1))

        other = self.report(2)
        for _ in range(sb.FREEZE_MAX_FAILURES - 1):
            await sb.freeze_matured(self.Db(), [other], self.T0, fetch_close, failures)
        result["close"] = 50.0
        await sb.freeze_matured(self.Db(), [other], self.T0, fetch_close, failures)
        assert other.id not in failures.counts and not failures.cooling(other.id, self.T0)

    async def test_not_yet_closed_candle_is_neither_fetched_nor_counted(self):
        failures, report, calls = sb.FreezeFailures(), self.report(1), []
        fetch_close = self.fetcher({"close": None}, calls)
        due = sb.maturity_at(report)
        for minutes in range(5):
            await sb.freeze_matured(self.Db(), [report], due + timedelta(minutes=minutes), fetch_close, failures)
        assert (calls, failures.counts) == ([], {})

    def test_cooling_reports_free_their_slots(self, authed: TestClient, prices):
        dead = [add_report(symbol="DEADUSDT", age_hours=300 + i, price=100.0) for i in range(sb.FREEZE_BATCH)]
        live = [add_report(symbol="BTCUSDT", age_hours=200 + i, price=100.0) for i in range(5)]
        prices["closes"] = {"BTCUSDT": 120.0}
        for _ in range(sb.FREEZE_MAX_FAILURES):
            board = by_id(get(authed))
            assert not any(board[i]["frozen"] for i in dead + live)
        assert prices["close_calls"] == ["DEADUSDT"] * sb.FREEZE_BATCH * sb.FREEZE_MAX_FAILURES

        board = by_id(get(authed))
        assert prices["close_calls"][-len(live):] == ["BTCUSDT"] * len(live)
        assert len(prices["close_calls"]) == sb.FREEZE_BATCH * sb.FREEZE_MAX_FAILURES + len(live)
        assert all(board[i]["frozen"] for i in live)
        assert not any(board[i]["frozen"] for i in dead)


def add_decision(report_id: int | None, user_id: int, symbol: str = "BTCUSDT") -> None:
    from sniffalpha.db import SessionLocal
    from sniffalpha.models import Decision

    with SessionLocal() as db:
        db.add(Decision(symbol=symbol, action="hold", report_id=report_id, thesis="t", created_by_id=user_id))
        db.commit()


def load_report(report_id: int) -> Any:
    from sniffalpha.db import SessionLocal
    from sniffalpha.models import Report

    with SessionLocal() as db:
        report = db.get(Report, report_id)
        _ = report.snapshot
        return report


class TestDecisionCount:
    def test_counts_all_users_in_one_query(self, authed: TestClient, prices):
        from sqlalchemy import event

        from sniffalpha.db import get_engine

        trader = make_user(authed, "trader1", "trader")
        busy = add_report(age_hours=5)
        lonely = add_report(age_hours=6)
        other = add_report(age_hours=7)
        for user_id in (1, 1, trader["id"]):
            add_decision(busy, user_id)
        add_decision(other, trader["id"])
        add_decision(None, 1)

        statements: list[str] = []

        def record(conn, cursor, statement, *args):
            statements.append(statement)

        engine = get_engine()
        event.listen(engine, "before_cursor_execute", record)
        try:
            items = by_id(get(authed))
        finally:
            event.remove(engine, "before_cursor_execute", record)
        assert {rid: items[rid]["decision_count"] for rid in (busy, lonely, other)} == {busy: 3, lonely: 0, other: 1}
        assert sum("FROM decisions" in s for s in statements) == 1

    def test_empty_board_skips_query(self, authed: TestClient, prices):
        assert get(authed)["items"] == []


class TestReportOutcome:
    FIELDS = ("direction", "hit", "ret_since_pct", "frozen", "matured")

    def test_matches_score_item_including_frozen(self, authed: TestClient, prices):
        frozen = add_report(direction="bullish", age_hours=200, price=100.0)
        young = add_report(symbol="ETHUSDT", direction="bearish", age_hours=3, price=100.0)
        prices["prices"] = {"BTCUSDT": 90.0, "ETHUSDT": 95.0}
        prices["closes"] = {"BTCUSDT": 130.0}
        items = by_id(get(authed))
        calls_before = len(prices["calls"])

        frozen_outcome = asyncio.run(sb.report_outcome(None, load_report(frozen)))
        young_outcome = asyncio.run(sb.report_outcome(None, load_report(young)))
        assert frozen_outcome == {k: items[frozen][k] for k in self.FIELDS}
        assert frozen_outcome == {
            "direction": "bullish", "hit": True, "ret_since_pct": 30.0, "frozen": True, "matured": True
        }
        assert young_outcome == {k: items[young][k] for k in self.FIELDS}
        assert young_outcome == {
            "direction": "bearish", "hit": True, "ret_since_pct": -5.0, "frozen": False, "matured": False
        }
        assert prices["calls"][calls_before:] == [["ETHUSDT"]]

    def test_does_not_freeze(self, authed: TestClient, prices):
        rid = add_report(direction="bullish", age_hours=200, price=100.0)
        prices["prices"] = {"BTCUSDT": 90.0}
        prices["closes"] = {"BTCUSDT": 130.0}
        outcome = asyncio.run(sb.report_outcome(None, load_report(rid)))
        assert outcome == {"direction": "bullish", "hit": False, "ret_since_pct": -10.0, "frozen": False, "matured": True}
        assert prices["close_calls"] == []
        assert maturity_price_in_db(rid) is None

    def test_none_or_other_report_type(self, authed: TestClient, prices):
        brief = add_report(type_="daily_brief", age_hours=200)
        assert asyncio.run(sb.report_outcome(None, None)) is None
        assert asyncio.run(sb.report_outcome(None, load_report(brief))) is None
        assert prices["calls"] == []

    def test_price_failure_gives_null_hit(self, authed: TestClient, prices):
        rid = add_report(direction="bullish", age_hours=3, price=100.0)
        outcome = asyncio.run(sb.report_outcome(None, load_report(rid)))
        assert outcome == {"direction": "bullish", "hit": None, "ret_since_pct": None, "frozen": False, "matured": False}

    def test_batch_uses_one_price_call(self, authed: TestClient, prices):
        ids = [add_report(symbol=s, age_hours=3, price=100.0) for s in ("BTCUSDT", "ETHUSDT", "BTCUSDT")]
        brief = add_report(type_="daily_brief", age_hours=3)
        prices["prices"] = {"BTCUSDT": 110.0, "ETHUSDT": 120.0}
        outcomes = asyncio.run(sb.report_outcomes(None, [load_report(i) for i in [*ids, brief]]))
        assert prices["calls"] == [["BTCUSDT", "ETHUSDT"]]
        assert [outcomes[i]["ret_since_pct"] for i in ids] == [10.0, 20.0, 10.0]
        assert outcomes[brief] is None

    def test_outcome_of_is_pure(self):
        report = TestFreezeCooldown().report(1)
        report.type, report.direction, report.maturity_price = "coin_deep_dive", "bearish", None
        now = TestFreezeCooldown.T0
        assert sb.outcome_of(report, 90.0, now) == {
            "direction": "bearish", "hit": None, "ret_since_pct": None, "frozen": False, "matured": True
        }


class TestMaturityClose:
    NOW = datetime(2026, 12, 3, 0, 30)

    def candle(self, start: datetime, close: str = "61000.5", closed: bool = True) -> list[Any]:
        open_ms = sb._ms(start)
        close_ms = open_ms + 3_599_999 if closed else sb._ms(self.NOW) + 1000
        return [[open_ms, "1", "2", "0.5", close, "10", close_ms, "100", 1, "5", "50", "0"]]

    @pytest.fixture(autouse=True)
    def _clean_cache(self):
        from sniffalpha.adapters import http

        http.clear_cache()
        yield
        http.clear_cache()

    async def test_closed_candle_returns_close(self):
        maturity = datetime(2026, 12, 2, 22, 15)
        with respx.mock(assert_all_mocked=True) as mock:
            route = mock.get(KLINES_URL).respond(json=self.candle(datetime(2026, 12, 2, 22)))
            assert await sb.maturity_close("BTCUSDT", maturity, self.NOW) == 61000.5
        params = route.calls[0].request.url.params
        assert (params["interval"], params["limit"]) == ("1h", "1")
        assert int(params["startTime"]) == sb._ms(datetime(2026, 12, 2, 22))

    async def test_candle_not_closed_is_not_frozen(self):
        with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
            route = mock.get(KLINES_URL).respond(json=self.candle(datetime(2026, 12, 3, 0)))
            assert await sb.maturity_close("BTCUSDT", datetime(2026, 12, 3, 0, 10), self.NOW) is None
        assert route.call_count == 0
        with respx.mock(assert_all_mocked=True) as mock:
            mock.get(KLINES_URL).respond(json=self.candle(datetime(2026, 12, 2, 23), closed=False))
            assert await sb.maturity_close("BTCUSDT", datetime(2026, 12, 2, 23, 5), self.NOW) is None

    @pytest.mark.parametrize("response", [{"status_code": 503}, {"json": []}, {"json": [["x"]]}])
    async def test_fetch_failure_returns_none(self, response):
        with respx.mock(assert_all_mocked=True) as mock:
            mock.get(KLINES_URL).respond(**response)
            assert await sb.maturity_close("BTCUSDT", datetime(2026, 12, 2, 21, 5), self.NOW) is None

    async def test_wrong_candle_is_rejected(self):
        with respx.mock(assert_all_mocked=True) as mock:
            mock.get(KLINES_URL).respond(json=self.candle(datetime(2026, 12, 2, 20)))
            assert await sb.maturity_close("BTCUSDT", datetime(2026, 12, 2, 21, 5), self.NOW) is None
