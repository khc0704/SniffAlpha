from __future__ import annotations

from sniffalpha.llm.validator import extract_numbers, validate_report

EVIDENCE = [
    {"id": "price.last", "value": 97123.5, "unit": "USDT"},
    {"id": "price.ret_24h", "value": -2.41, "unit": "%"},
    {"id": "deriv.funding_rate", "value": 0.0051, "unit": "%"},
    {"id": "deriv.oi_usd", "value": 1995768980.0, "unit": "USD"},
    {"id": "deriv.long_short_account_ratio", "value": 2.94, "unit": "ratio"},
    {"id": "news.item_1", "value": "Bitcoin may stay in $60K–$90K range", "unit": "text"},
]


def _report(text: str, ids: list[str] | None = None) -> dict:
    return {
        "title": "t", "summary": text, "direction": "neutral", "confidence": "low", "confidence_reason": "",
        "horizon": "swing", "key_evidence": [{"claim": "c", "evidence_ids": ids or ["price.last"]}],
        "cross_validation": [], "counter_arguments": [], "scenarios": [], "invalidation": [],
        "portfolio_impact": None, "sections": [], "disclaimer": "",
    }


def test_ignores_time_markers_dates_and_small_integers() -> None:
    text = "1h、4h、24h、7d、30d、200 日均線、RSI(14)、MA200、2026-12-03、2026 年、3 個來源、price.ma200_1d"
    assert extract_numbers(text) == []


def test_traces_numbers_with_scaling_and_rounding() -> None:
    text = "最新價 97,123.5 USDT（約 97,100），跌 2.41%，資金費率 0.0051%，未平倉量 19.96 億 USD（約 2.0B），多空比 2.94，$60K"
    result = validate_report(_report(text), EVIDENCE)
    assert result["untraced"] == []
    assert result["passed"] is True
    assert result["numbers_total"] == result["numbers_traced"] == 8


def test_flags_untraced_numbers_and_unknown_ids() -> None:
    result = validate_report(_report("目標價 120,000 USDT，漲幅 15.5%", ["price.last", "deriv.nope"]), EVIDENCE)
    assert result["passed"] is False
    assert result["untraced"] == ["120,000", "15.5%"]
    assert result["unknown_evidence_ids"] == ["deriv.nope"]
    assert result["numbers_total"] == 2 and result["numbers_traced"] == 0
