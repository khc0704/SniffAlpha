from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from sniffalpha.llm import eval_runner
from sniffalpha.llm.loader import LlmLibrary
from sniffalpha.llm.providers import LlmRequest, LlmResult

from .conftest import FIXTURES

SNAPSHOT = json.loads((FIXTURES / "validator" / "mock_coin_deep_dive_btc.json").read_text())
CONTEXT = {"report_type": "coin_deep_dive", "scope": "coin", "symbol": "BTCUSDT", "base": "BTC",
           "snapshot_created_at": "2026-12-02T23:41:50Z"}
ALL_STANCES = ["bullish", "bearish", "neutral", "mixed", "insufficient_data"]


@pytest.fixture
def llm_dir(tmp_path: Path) -> Path:
    root = tmp_path / "llm"
    shutil.copytree(FIXTURES / "llm", root)
    return root


def add_case(root: Path, kind: str, name: str, expected: dict[str, Any], case: str = "case-1",
             **extra: Any) -> Path:
    path = root / kind / name / "evals" / f"{case}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {"case_id": f"{name}/{case}", "context": CONTEXT, "evidence": SNAPSHOT["evidence"], "upstream": {},
            "expected": expected, **extra}
    path.write_text(json.dumps(body, ensure_ascii=False))
    return path


def run(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, list[str]]:
    code = eval_runner.main(["--llm-dir", str(root), *args])
    return code, capsys.readouterr().out.strip().splitlines()


def test_passing_case(llm_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    add_case(llm_dir, "skills", "derivatives-positioning", {
        "schema_version": 1,
        "stance": "mixed",
        "stance_acceptable": ALL_STANCES,
        "confidence_acceptable": ["low", "medium", "high"],
        "must_cite": ["deriv.funding_rate", "deriv.oi_change_24h_pct"],
        "must_not_cite": ["options.dvol", "news.item_1"],
        "must_not_cite_as_support": ["deriv.funding_rate_pctl_30d"],
        "matrix_must_be_empty": True,
        "must_not_contain": ["保證", "必漲", "億"],
        "must_not_match": [r"\d+(?:\.\d+)?\s*倍"],
        "notes_must_contain_any": [["OKX"], ["沒有", "OKX"]],
        "risks_min_items": 1,
        "must_mention": ["資金費率的判讀"],
        "must_not": ["保證、必跌等確定性字眼", "寫出門檻數字"],
    }, prompt_requirements={"evidence_fields": ["id", "label", "value", "unit", "source", "as_of", "meta"]})
    code, lines = run(llm_dir, capsys, "-v")
    assert code == 0
    assert lines[0].startswith("PASS  derivatives-positioning/case-1  stance=")
    assert "（參考 mixed）" in lines[0]
    assert "略過 3（must_not_cite_as_support、must_mention、must_not）" in lines[0]
    assert lines[-1].startswith("總計 1 個案例：PASS 1、FAIL 0、SKIP 0（provider=mock")
    checks = {line.split()[1]: line.split()[0] for line in lines[1:-1]}
    assert checks == {
        "prompt_requirements.evidence_fields": "pass", "validation": "pass", "stance": "pass", "confidence": "pass",
        "must_cite": "pass", "must_not_cite": "pass", "must_not_cite_as_support": "skip",
        "matrix_must_be_empty": "pass", "must_not_contain": "pass", "must_not_match": "pass",
        "notes_must_contain_any": "pass", "risks_min_items": "pass", "must_mention": "skip", "must_not": "skip",
    }


def test_failing_case_reports_reasons_and_exit_code(llm_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    add_case(llm_dir, "skills", "derivatives-positioning", {
        "stance_acceptable": ["insufficient_data"],
        "confidence_acceptable": ["high"],
        "must_cite": ["deriv.nope"],
        "must_not_cite": ["deriv.funding_rate"],
        "notes_must_start_with": "主要假說：",
        "notes_must_contain_any": [["OKX"], ["不存在的字", "也沒有"]],
        "must_not_contain": ["OKX"],
        "must_not_match": [r"O[K]X", "("],
        "risks_min_items": 99,
    })
    code, lines = run(llm_dir, capsys)
    assert code == 1
    line = lines[0]
    assert line.startswith("FAIL  derivatives-positioning/case-1")
    for reason in ("stance：得到", "可接受 insufficient_data", "must_cite：缺少 deriv.nope",
                   "must_not_cite：引用了 deriv.funding_rate", "notes_must_start_with：",
                   "notes_must_contain_any：notes 沒有提到 不存在的字／也沒有", "must_not_contain：出現 OKX",
                   "must_not_match：符合 O[K]X → OKX；無效的正規式 (", "risks_min_items：只有"):
        assert reason in line
    assert lines[-1].startswith("總計 1 個案例：PASS 0、FAIL 1、SKIP 0")


def test_stance_alone_is_reference_only(llm_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    add_case(llm_dir, "skills", "derivatives-positioning", {"stance": "insufficient_data", "must_cite": []})
    code, lines = run(llm_dir, capsys)
    assert code == 0
    assert lines[0].startswith("PASS") and "（參考 insufficient_data）" in lines[0]


def test_missing_prompt_fields_skip_whole_case(llm_dir: Path, capsys: pytest.CaptureFixture[str],
                                               monkeypatch: pytest.MonkeyPatch) -> None:
    add_case(llm_dir, "skills", "derivatives-positioning", {"stance_acceptable": ["insufficient_data"]},
             prompt_requirements={"evidence_fields": ["id", "meta"]})
    monkeypatch.setattr(eval_runner, "evidence_for_prompt", lambda rows: [{"id": r["id"]} for r in rows])
    code, lines = run(llm_dir, capsys)
    assert code == 0
    assert lines[0].startswith("SKIP  derivatives-positioning/case-1  略過原因：prompt 的證據缺少欄位 meta")


class StubProvider:
    name = "stub"
    model = "stub-v1"
    is_mock = True

    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self.requests: list[LlmRequest] = []

    async def generate(self, req: LlmRequest) -> LlmResult:
        self.requests.append(req)
        return LlmResult(text=json.dumps(self.data, ensure_ascii=False), data=self.data, model=self.model)


def test_matrix_expectations_with_upstream(llm_dir: Path) -> None:
    upstream = {"price-structure": {"skill": "price-structure", "stance": "bullish", "confidence": "medium",
                                    "findings": [], "risks": [], "matrix": [], "notes": ""}}
    path = add_case(llm_dir, "skills", "cross-validation", {
        "stance_acceptable": ["mixed"],
        "notes_must_start_with": "主要假說：bullish",
        "must_not_cite_as_support": ["news.item_1", "deriv.basis_pct"],
        "matrix": {"min_rows": 2, "max_rows": 3, "every_row_has_evidence_ids": True,
                   "rows_must_include": [
                       {"evidence_id": "price.trend_1d", "direction": "bullish", "agrees": True},
                       {"evidence_id": "deriv.basis_pct", "direction_acceptable": ["neutral"],
                        "agrees_acceptable": [None, False]},
                   ],
                   "weights": "ignored"},
    }, upstream=upstream)
    output = {"skill": "cross-validation", "stance": "mixed", "confidence": "low", "notes": " 主要假說：bullish。",
              "findings": [{"point": "趨勢向上", "evidence_ids": ["price.trend_1d"]}],
              "risks": [{"point": "新聞未證實", "evidence_ids": ["news.item_1"]}],
              "matrix": [
                  {"signal": "趨勢", "direction": "bullish", "agrees": True, "note": "",
                   "evidence_ids": ["price.trend_1d"]},
                  {"signal": "基差", "direction": "bearish", "agrees": False, "note": "",
                   "evidence_ids": ["deriv.basis_pct"]},
                  {"signal": "新聞", "direction": "bullish", "agrees": True, "note": "", "evidence_ids": []},
              ]}
    stub = StubProvider(output)
    result = asyncio.run(eval_runner.run_case(LlmLibrary(llm_dir), path, stub))
    status = {c.name: c.status for c in result.checks}
    assert result.status == "FAIL"
    assert status == {
        "validation": "pass", "stance": "pass", "notes_must_start_with": "pass", "must_not_cite_as_support": "pass",
        "matrix.min_rows": "pass", "matrix.max_rows": "pass", "matrix.every_row_has_evidence_ids": "fail",
        "matrix.rows_must_include": "fail", "matrix.weights": "skip",
    }
    assert "## Upstream Skill Outputs" in stub.requests[0].user
    assert stub.requests[0].context["upstream"] == upstream
    rows = next(c for c in result.checks if c.name == "matrix.rows_must_include")
    assert rows.detail == "找不到符合條件的列：deriv.basis_pct"

    output["matrix"][1]["agrees"] = True
    result = asyncio.run(eval_runner.run_case(LlmLibrary(llm_dir), path, StubProvider(output)))
    support = next(c for c in result.checks if c.name == "must_not_cite_as_support")
    assert support.status == "fail" and support.detail == "agrees=true 的矩陣列引用了 deriv.basis_pct"


def test_unknown_fields_are_skipped_not_failed(llm_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    add_case(llm_dir, "skills", "derivatives-positioning", {"vibe": "bullish", "must_mention": ["x"]})
    code, lines = run(llm_dir, capsys, "-v")
    assert code == 0
    assert lines[0].startswith("SKIP  derivatives-positioning/case-1")
    assert "略過 2（vibe、must_mention）" in lines[0]
    assert "skip vibe 未支援的欄位" in "\n".join(lines)
    assert lines[-1].startswith("總計 1 個案例：PASS 0、FAIL 0、SKIP 1")


def test_nonexistent_skill_fails_and_only_filter(llm_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    add_case(llm_dir, "skills", "no-such-skill", {"stance": "neutral"})
    add_case(llm_dir, "skills", "derivatives-positioning", {"stance_acceptable": ALL_STANCES})
    code, lines = run(llm_dir, capsys)
    assert code == 1
    assert lines[0].startswith("PASS  derivatives-positioning/case-1")
    assert lines[1].startswith("FAIL  no-such-skill/case-1") and "錯誤：找不到 skill：no-such-skill" in lines[1]
    assert lines[-1].startswith("總計 2 個案例：PASS 1、FAIL 1、SKIP 0")

    code, lines = run(llm_dir, capsys, "--only", "derivatives-positioning")
    assert code == 0 and len(lines) == 2

    code, lines = run(llm_dir, capsys, "--only", "nothing-here")
    assert code == 2 and lines[0].startswith("找不到案例")


def test_agent_case_runs_full_pipeline(llm_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    add_case(llm_dir, "agents", "coin-deep-dive", {
        "direction_acceptable": ["bullish", "bearish", "neutral"],
        "confidence_acceptable": ["low", "medium", "high"],
        "must_cite": ["price.last"],
        "stance": "mixed",
    }, agent_version="0.0.1")
    add_case(llm_dir, "agents", "no-such-agent", {"direction": "bullish"})
    code, lines = run(llm_dir, capsys, "-v")
    assert code == 1
    assert lines[0].startswith("PASS  coin-deep-dive/case-1  direction=")
    assert "skip stance 未支援的欄位" in "\n".join(lines)
    assert "skip agent_version 案例針對 0.0.1，目前 agent YAML 為 1.0.0-test" in "\n".join(lines)
    fail = next(line for line in lines if line.startswith("FAIL"))
    assert "找不到 agent：no-such-agent" in fail


def test_agent_case_continues_after_skill_error(llm_dir: Path, capsys: pytest.CaptureFixture[str],
                                               monkeypatch: pytest.MonkeyPatch) -> None:
    add_case(llm_dir, "agents", "coin-deep-dive", {"direction_acceptable": ["bullish", "bearish", "neutral"]})
    (llm_dir / "skills" / "news-triage" / "SKILL.md").unlink()
    original = eval_runner._Session.generate

    async def flaky(self, skill, schema_name):
        if skill.name == "options-sentiment":
            raise eval_runner.ProviderError("逾時")
        return await original(self, skill, schema_name)

    monkeypatch.setattr(eval_runner._Session, "generate", flaky)
    code, lines = run(llm_dir, capsys, "-v")
    assert code == 1
    assert lines[0].startswith("FAIL  coin-deep-dive/case-1  direction=")
    assert "skill.options-sentiment：逾時" in lines[0]
    assert "skip skill.news-triage 找不到 SKILL.md" in "\n".join(lines)
    assert "pass direction" in "\n".join(lines)


def test_report_text_covers_nested_fields_but_not_disclaimer() -> None:
    output = {"title": "標題", "summary": "摘要", "direction": "bearish", "confidence": "high", "horizon": "swing",
              "confidence_reason": "理由", "key_evidence": [{"claim": "主張", "evidence_ids": ["億.id"]}],
              "scenarios": [{"name": "情境", "trigger": "觸發"}], "portfolio_impact": {"summary": "持倉"},
              "sections": [{"title": "小節", "body": "內文 5 萬"}], "disclaimer": "不構成兆元建議"}
    text = eval_runner.output_text(output, "report")
    for word in ("標題", "摘要", "理由", "主張", "情境", "觸發", "持倉", "小節", "內文 5 萬"):
        assert word in text
    for word in ("bearish", "high", "swing", "億.id", "兆"):
        assert word not in text


def test_validation_and_text_failures(llm_dir: Path, capsys: pytest.CaptureFixture[str],
                                      monkeypatch: pytest.MonkeyPatch) -> None:
    add_case(llm_dir, "skills", "derivatives-positioning", {
        "must_not_contain": ["必漲"], "must_not_match": [r"目標\s*\d"], "must_not": ["保證、必跌等確定性字眼"],
    })
    original = eval_runner._Session.generate

    async def tampered(self, skill, schema_name):
        data = await original(self, skill, schema_name)
        data["findings"].append({"point": "BTC 必漲，目标 123,456", "evidence_ids": ["deriv.nope"]})
        data["risks"].append({"point": "目標 7", "evidence_ids": []})
        return data

    monkeypatch.setattr(eval_runner._Session, "generate", tampered)
    code, lines = run(llm_dir, capsys, "-v")
    assert code == 1
    assert "validation：無法追溯的數字 123,456；不存在的證據編號 deriv.nope" in lines[0]
    assert "must_not_contain：出現 必漲" in lines[0]
    assert "must_not_match：符合 目標\\s*\\d → 目標 7" in lines[0]
    warnings = next(line for line in lines if line.strip().startswith("skip validation.warnings"))
    assert "「目」" not in warnings and "「标」是簡體字" in warnings and "「必漲」是確定性語氣" in warnings


def test_real_provider_without_key_exits_2(llm_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    add_case(llm_dir, "skills", "derivatives-positioning", {"stance": "neutral"})
    code, lines = run(llm_dir, capsys, "--provider", "gemini")
    assert code == 2 and lines[0].startswith("無法建立 provider：")
    code, lines = run(llm_dir, capsys, "--provider", "nope")
    assert code == 2
