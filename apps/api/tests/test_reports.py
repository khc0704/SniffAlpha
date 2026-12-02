from __future__ import annotations

import json
import time

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from sniffalpha.llm.loader import LlmLibrary, parse_skill
from sniffalpha.llm.schemas import ReportOutput, SkillOutput, strict_json_schema

from .conftest import CSRF, FIXTURES

PHASE1 = ["price-structure", "derivatives-positioning", "cross-market-premium", "options-sentiment",
          "news-triage", "market-context", "portfolio-impact"]


def wait_done(c: TestClient, report_id: int, timeout: float = 20) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = c.get(f"/api/reports/{report_id}").json()
        if r["status"] in ("completed", "failed"):
            return r
        time.sleep(0.1)
    raise AssertionError("report did not finish")


def test_coin_deep_dive_mock_end_to_end(admin: TestClient, sources) -> None:
    admin.post("/api/portfolio/positions", json={"symbol": "BTCUSDT", "side": "long", "weight_pct": 15,
                                                 "entry_price": 60000}, headers=CSRF)
    r = admin.post("/api/reports", json={"type": "coin_deep_dive", "symbol": "BTCUSDT"}, headers=CSRF)
    assert r.status_code == 202, r.text
    queued = r.json()
    assert queued["status"] == "queued" and queued["is_mock"] is True and queued["model"] == "mock-v1"
    assert [s["name"] for s in queued["steps"]] == ["snapshot", *PHASE1, "cross-validation", "devils-advocate",
                                                    "report-writer", "validation"]
    report = wait_done(admin, queued["id"])
    assert report["status"] == "completed", report["error"]
    assert all(s["status"] == "ok" for s in report["steps"]), report["steps"]
    assert report["validation"]["passed"] is True, report["validation"]
    assert report["validation"]["warnings"] == []
    assert report["validation"]["numbers_total"] > 10
    out = ReportOutput.model_validate(report["output"])
    assert out.title.startswith("BTC 深度報告")
    assert out.cross_validation and out.scenarios and out.invalidation and out.sections
    assert out.portfolio_impact is not None
    assert out.portfolio_impact.items[0].symbol == "BTCUSDT"
    assert report["agent"] == "coin-deep-dive" and report["agent_version"] == "1.0.0-test"
    assert report["skill_versions"]["report-writer"] == "1.0.0-test"
    assert report["evidence"] and report["snapshot_id"]
    assert report["feedback"] == {"useful": 0, "not_useful": 0, "adopted": 0, "mine": None}
    assert report["completed_at"].endswith("Z")

    from sniffalpha.db import SessionLocal
    from sniffalpha.models import LlmCall

    with SessionLocal() as db:
        calls = db.scalars(select(LlmCall).where(LlmCall.report_id == report["id"])).all()
        assert len(calls) == 10
        assert all(c.status == "ok" and c.input["system"] and "## Evidence" in c.input["user"] for c in calls)
        writer = next(c for c in calls if c.step == "report-writer")
        assert "## Upstream Skill Outputs" in writer.input["user"]
        deriv = _prompt_evidence(next(c for c in calls if c.step == "derivatives-positioning").input["user"])
        pctl = next(e for e in deriv if e["id"] == "deriv.funding_rate_pctl_30d")
        assert {"samples", "ties", "coverage_days"} <= set(pctl["meta"])
        liq = next(e for e in deriv if e["id"] == "deriv.liq_long_usd_24h")
        assert {"records", "coverage_from", "truncated"} <= set(liq["meta"])
        news = [e for e in _prompt_evidence(next(c for c in calls if c.step == "news-triage").input["user"])
                if e["id"].startswith("news.item_")]
        assert news and all("url" not in e["meta"] and e["meta"]["summary"] is not None for e in news)

    summaries = admin.get("/api/reports", params={"symbol": "BTC"}).json()
    assert summaries[0]["id"] == report["id"] and summaries[0]["direction"] == out.direction
    assert set(summaries[0]) == {"id", "type", "symbol", "status", "title", "direction", "confidence", "provider",
                                 "model", "created_at", "created_by"}
    assert admin.get("/api/reports", params={"type": "daily_brief"}).json() == []


def test_daily_brief_missing_skill_is_skipped(admin: TestClient, sources) -> None:
    r = admin.post("/api/reports", json={"type": "daily_brief"}, headers=CSRF)
    report = wait_done(admin, r.json()["id"])
    assert report["status"] == "completed", report["error"]
    steps = {s["name"]: s["status"] for s in report["steps"]}
    assert steps["event-radar"] == "skipped"
    assert steps["report-writer"] == "ok"
    assert report["validation"]["passed"] is True, report["validation"]
    assert report["validation"]["warnings"] == []
    headings = [s["heading"] for s in report["output"]["sections"]]
    assert headings[:3] == ["市場總覽", "BTC", "ETH"]


def test_feedback_upsert(admin: TestClient, sources) -> None:
    rid = admin.post("/api/reports", json={"type": "coin_deep_dive", "symbol": "ETHUSDT"}, headers=CSRF).json()["id"]
    wait_done(admin, rid)
    assert admin.post(f"/api/reports/{rid}/feedback", json={"rating": "useful"}, headers=CSRF).status_code == 204
    assert admin.post(f"/api/reports/{rid}/feedback", json={"rating": "adopted", "comment": "ok"},
                      headers=CSRF).status_code == 204
    fb = admin.get(f"/api/reports/{rid}").json()["feedback"]
    assert fb == {"useful": 0, "not_useful": 0, "adopted": 1, "mine": "adopted"}
    assert admin.post("/api/reports/999/feedback", json={"rating": "useful"}, headers=CSRF).status_code == 404


def test_report_validation_errors(admin: TestClient) -> None:
    assert admin.post("/api/reports", json={"type": "coin_deep_dive"}, headers=CSRF).status_code == 422
    assert admin.post("/api/reports", json={"type": "weekly"}, headers=CSRF).status_code == 422
    assert admin.get("/api/reports/12345").status_code == 404


def _prompt_evidence(user_prompt: str) -> list[dict]:
    block = user_prompt.split("## Evidence\n```json\n", 1)[1].split("\n```", 1)[0]
    return json.loads(block)


def test_prompt_evidence_includes_meta_without_news_url() -> None:
    from sniffalpha.llm.prompt import build_user_prompt

    evidence = [
        {"id": "deriv.funding_rate_pctl_30d", "group": "deriv", "label": "百分位", "value": 48.0, "unit": "index",
         "source": "okx", "as_of": "2026-12-02T22:00:00Z", "observed_at": "2026-12-02T22:00:05Z",
         "meta": {"samples": 90, "ties": 3, "coverage_days": 30}},
        {"id": "news.item_1", "group": "news", "label": "新聞 1（CoinDesk）", "value": "Title", "unit": "text",
         "source": "rss", "as_of": "2026-12-02T21:00:00Z", "observed_at": "2026-12-02T22:00:05Z",
         "meta": {"url": "https://example.com/a", "source": "CoinDesk", "published_at": "2026-12-02T21:00:00Z",
                  "summary": "Summary"}},
    ]
    items = _prompt_evidence(build_user_prompt("# skill", {"report_type": "coin_deep_dive"}, evidence, None, "S"))
    assert [set(i) for i in items] == [{"id", "label", "value", "unit", "source", "as_of", "meta"}] * 2
    assert items[0]["meta"] == {"samples": 90, "ties": 3, "coverage_days": 30}
    assert items[1]["meta"] == {"source": "CoinDesk", "published_at": "2026-12-02T21:00:00Z", "summary": "Summary"}
    assert evidence[1]["meta"]["url"] == "https://example.com/a"


def test_loader_reads_fixture_library() -> None:
    lib = LlmLibrary(FIXTURES / "llm")
    agent = lib.agent("coin-deep-dive")
    assert agent.synthesis_skill == "report-writer"
    assert agent.stages[0].skills == PHASE1
    skill = lib.skill("cross-validation")
    assert skill is not None and skill.inputs_from_skills[0] == "price-structure"
    assert lib.skill("nope") is None
    assert "測試用系統 prompt" in lib.base_prompt()
    parsed = parse_skill("---\nname: x\nversion: 2.0.0\nevidence_groups: [deriv]\n---\n本文")
    assert parsed.version == "2.0.0" and parsed.body == "本文" and parsed.inputs_from_skills == []


def test_strict_schema_is_inline_and_closed() -> None:
    for model in (SkillOutput, ReportOutput):
        schema = strict_json_schema(model)
        text = str(schema)
        assert "$ref" not in text and "$defs" not in text and "'default'" not in text
        assert schema["additionalProperties"] is False
        assert set(schema["required"]) == set(schema["properties"])


def test_recover_interrupted_reports(admin: TestClient) -> None:
    from sniffalpha.db import SessionLocal
    from sniffalpha.models import Report
    from sniffalpha.services.reports import recover_interrupted_reports

    with SessionLocal() as db:
        db.add(Report(type="daily_brief", status="running", provider="mock", model="mock-v1", created_by_id=1,
                      steps=[]))
        db.commit()
    recover_interrupted_reports()
    with SessionLocal() as db:
        assert db.scalar(select(func.count(Report.id)).where(Report.status == "failed")) == 1


def test_mock_follows_report_writer_rules(admin: TestClient, sources) -> None:
    from sniffalpha.llm.providers.mock import DISCLAIMER

    sol = wait_done(admin, admin.post("/api/reports", json={"type": "coin_deep_dive", "symbol": "SOLUSDT"},
                                      headers=CSRF).json()["id"])
    btc = wait_done(admin, admin.post("/api/reports", json={"type": "coin_deep_dive", "symbol": "BTCUSDT"},
                                      headers=CSRF).json()["id"])
    sol_headings = [s["heading"] for s in sol["output"]["sections"]]
    btc_headings = [s["heading"] for s in btc["output"]["sections"]]
    assert btc_headings == ["價格結構", "衍生品與槓桿", "跨市場與資金流", "消息面", "選擇權", "市場情緒與總經"]
    assert "選擇權" not in sol_headings
    for report in (sol, btc):
        out = report["output"]
        assert out["disclaimer"] == DISCLAIMER
        assert out["portfolio_impact"] is None
        assert not any(ch.isdigit() for ch in out["title"])
        assert report["validation"]["passed"] is True, report["validation"]
        assert report["validation"]["warnings"] == []
        assert "億" not in json.dumps(out, ensure_ascii=False)
    cross = next(s for s in btc["output"]["sections"] if s["heading"] == "跨市場與資金流")
    assert "cross.coinbase_premium_adj_pct" in cross["evidence_ids"]
    news = [e for e in btc["evidence"] if e["id"].startswith("news.item_")]
    assert news and news[0]["label"].startswith("新聞 1（")
    assert news[0]["meta"]["source"] in ("CoinDesk", "Decrypt")
