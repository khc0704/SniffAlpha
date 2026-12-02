from __future__ import annotations

import json

import pytest

from sniffalpha.llm.validator import evidence_numbers, extract_numbers, validate_report

from .conftest import FIXTURES

EVIDENCE = [
    {"id": "price.last", "label": "最新價", "value": 97123.5, "unit": "USDT"},
    {"id": "price.ret_24h", "label": "24 小時報酬率", "value": -3.12, "unit": "%"},
    {"id": "price.ret_7d", "label": "7 日報酬率", "value": 5.4, "unit": "%"},
    {"id": "price.ma200_1d", "label": "200 日均線", "value": 94500.0, "unit": "USDT"},
    {"id": "price.quote_volume_24h", "label": "24 小時成交額", "value": 1234000000.0, "unit": "USDT"},
    {"id": "price.volume_zscore_24h", "label": "成交額 z 分數", "value": -0.84, "unit": "z"},
    {"id": "price.pos_in_30d_range", "label": "30 日區間位置", "value": 0.962, "unit": "ratio"},
    {"id": "deriv.funding_rate", "label": "永續資金費率（每 8 小時）", "value": 0.0189, "unit": "%"},
    {"id": "deriv.basis_pct", "label": "基差", "value": 0.058, "unit": "%"},
    {"id": "deriv.oi_usd", "label": "未平倉量", "value": 1995768980.0, "unit": "USD"},
    {"id": "deriv.long_short_account_ratio", "label": "多空帳戶比", "value": 2.94, "unit": "ratio"},
    {"id": "market.btc_dominance_pct", "label": "BTC 市占率", "value": 57.3, "unit": "%"},
    {"id": "news.item_1", "label": "新聞 1（CoinDesk）", "value": "Bitcoin to hit $100K by year end, analyst says",
     "unit": "text"},
    {"id": "news.item_2", "label": "新聞 2（The Block）", "value": "Bitcoin may stay in $60K–$90K range",
     "unit": "text"},
]


def _report(text: str, ids: list[str] | None = None) -> dict:
    return {
        "title": "t", "summary": text, "direction": "neutral", "confidence": "low", "confidence_reason": "",
        "horizon": "swing", "key_evidence": [{"claim": "c", "evidence_ids": ids or ["price.last"]}],
        "cross_validation": [], "counter_arguments": [], "scenarios": [], "invalidation": [],
        "portfolio_impact": None, "sections": [], "disclaimer": "",
    }


def _check(text: str) -> dict:
    return validate_report(_report(text), EVIDENCE)


def _kinds(result: dict) -> list[tuple[str, str]]:
    return [(w["kind"], w["token"]) for w in result["warnings"]]


def test_ignores_time_markers_dates_and_counts() -> None:
    text = ("1h、4h、24h、7d、30d、200 日均線、200DMA、RSI(14)、MA200、2026-12-03、2026/12/03、2026 年、"
            "2026-12-03T01:23:45Z、01:00 UTC、12 月 3 日、3 個來源、300 根 K 線、1,000 筆、price.ma200_1d")
    assert extract_numbers(text) == []


def test_extracts_signs_scales_and_basis_points() -> None:
    assert extract_numbers("-3.12%、+5.4%、−0.84、19.96 億、2.0B、$60K、5.8 bp、97,123.5") == [
        ("-3.12%", -3.12), ("+5.4%", 5.4), ("-0.84", -0.84), ("19.96億", 1996000000.0), ("2.0B", 2000000000.0),
        ("60K", 60000.0), ("5.8bp", 0.058), ("97,123.5", 97123.5),
    ]


def test_english_words_after_numbers_are_not_time_markers() -> None:
    assert extract_numbers("100 million、1.2 million") == [("100", 100.0), ("1.2", 1.2)]


def test_range_dash_is_not_a_minus_sign() -> None:
    assert extract_numbers("3%-5.4%") == [("3%", 3.0), ("5.4%", 5.4)]


def test_traces_numbers_with_scaling_and_rounding() -> None:
    text = "最新價 97,123.5 USDT（約 97,100），未平倉量 19.96 億 USD（約 2.0B），多空比 2.94，資金費率 0.0189%"
    result = _check(text)
    assert result["passed"] is True
    assert result["untraced"] == [] and result["warnings"] == []
    assert result["numbers_total"] == result["numbers_traced"] == 6


def test_flags_untraced_numbers_and_unknown_ids() -> None:
    result = validate_report(_report("目標價 120,000 USDT，漲幅 15.5%", ["price.last", "deriv.nope"]), EVIDENCE)
    assert result["passed"] is False
    assert result["untraced"] == ["120,000", "15.5%"]
    assert result["unknown_evidence_ids"] == ["deriv.nope"]
    assert result["numbers_total"] == 2 and result["numbers_traced"] == 0


def test_made_up_threshold_is_not_traced_by_truncation() -> None:
    result = _check("基差高於 0.05% 才算偏熱")
    assert result["passed"] is False and result["untraced"] == ["0.05%"]


@pytest.mark.parametrize(("text", "traced"), [
    ("資金費率 0.018%", False),
    ("資金費率 0.019%", True),
    ("資金費率 0.02%", True),
    ("基差 0.06%", True),
    ("成交額 1.2B", True),
    ("成交額 1.3B", False),
    ("成交額 12 億", True),
])
def test_rounding_is_half_up_in_the_tokens_own_unit(text: str, traced: bool) -> None:
    assert _check(text)["passed"] is traced


def test_wrong_direction_word_passes_but_warns() -> None:
    result = _check("BTC 24h 上漲 3.12%")
    assert result["passed"] is True
    assert _kinds(result) == [("direction", "3.12%")]
    assert "price.ret_24h" in result["warnings"][0]["message"]


def test_news_headline_number_is_traced_with_warning() -> None:
    result = _check("BTC 有望挑戰 100K")
    assert result["passed"] is True and result["numbers_traced"] == 1
    assert _kinds(result) == [("news_number", "100K")]
    assert "新聞 1（CoinDesk）" in result["warnings"][0]["message"]


@pytest.mark.parametrize("text", [
    "24h 下跌 3.12%",
    "24h 跌幅 3.12%",
    "24h 報酬 -3.12%",
    "7 日上漲 5.4%，24h 下跌 3.12%",
    "7 日報酬 +5.4%",
    "反彈後再度下跌 3.12%",
    "漲跌幅 3.12%",
    "成交額 z 分數 -0.84",
    "30 日區間位置 96.2%（0.962）",
    "成交額 12.34 億 USDT、123,400 萬 USDT、1.2B",
    "基差 5.8 bp",
    "最新價 97,123.5 USDT，2026-12-03 01:00 UTC 更新",
    "價格跌破 MA200（94,500 USDT）",
    "BTC 市占回落至 57.3%",
    "價格回落 97,123.5 USDT",
    "24h 下跌 3.12% 至 94,500 USDT",
    "過去 200 days 的高點 97,123.5",
])
def test_correct_writing_is_not_flagged(text: str) -> None:
    result = _check(text)
    assert result["passed"] is True, result["untraced"]
    assert result["warnings"] == []


@pytest.mark.parametrize("text", [
    "上漲，3.12%",
    "上漲,3.12%",
    "上漲。3.12%",
    "上漲；3.12%",
    "上漲;3.12%",
    "上漲\n3.12%",
    "上漲" + "之" * 11 + " 3.12%",
])
def test_direction_word_outside_clause_or_window_is_ignored(text: str) -> None:
    assert _check(text)["warnings"] == []


@pytest.mark.parametrize(("text", "token"), [
    ("上漲" + "之" * 9 + " 3.12%", "3.12%"),
    ("24h 走高 3.12%", "3.12%"),
    ("▲3.12%", "3.12%"),
    ("7 日下跌 5.4%", "5.4%"),
    ("7 日回落 5.4%", "5.4%"),
    ("7 日報酬 -5.4%", "-5.4%"),
    ("24h 報酬 +3.12%", "+3.12%"),
])
def test_direction_mismatch_is_warned(text: str, token: str) -> None:
    result = _check(text)
    assert result["passed"] is True
    assert _kinds(result) == [("direction", token)]


def test_no_direction_warning_when_a_same_sign_candidate_exists() -> None:
    evidence = [*EVIDENCE, {"id": "price.atr14_1d_pct", "value": 3.12, "unit": "%"}]
    assert validate_report(_report("上漲 3.12%"), evidence)["warnings"] == []


def test_numeric_evidence_takes_precedence_over_news() -> None:
    evidence = [*EVIDENCE, {"id": "price.high_30d", "value": 100000.0, "unit": "USDT"}]
    assert validate_report(_report("30 日高點 100K"), evidence)["warnings"] == []


def test_decimal_multiples_must_be_traced() -> None:
    assert _check("多空帳戶比 2.94 倍")["passed"] is True
    assert _check("資金費率是 7 日均值的 2.3 倍")["untraced"] == ["2.3"]


def test_warnings_are_deduplicated_across_fields() -> None:
    output = _report("上漲 3.12%")
    output["sections"] = [{"heading": "價格", "body_md": "上漲 3.12%", "evidence_ids": ["price.ret_24h"]}]
    result = validate_report(output, EVIDENCE)
    assert result["numbers_total"] == 2
    assert _kinds(result) == [("direction", "3.12%")]


def test_evidence_numbers_keeps_backward_compatible_shape() -> None:
    nums = evidence_numbers(EVIDENCE)
    assert 97123.5 in nums and 96.2 in nums and 294.0 in nums
    assert 100000.0 in nums and 60000.0 in nums


def _wording(result: dict) -> list[str]:
    return [w["token"] for w in result["warnings"] if w["kind"] == "wording"]


@pytest.mark.parametrize("name", ["mock_coin_deep_dive_btc", "mock_daily_brief"])
def test_traditional_mock_report_has_no_warnings(name: str) -> None:
    case = json.loads((FIXTURES / "validator" / f"{name}.json").read_text())
    result = validate_report(case["output"], case["evidence"])
    assert result["passed"] is True, result["untraced"]
    assert result["warnings"] == []


def test_simplified_characters_are_warned_once_each() -> None:
    output = _report("这个价格还会继续涨，资金费率偏高")
    output["sections"] = [{"heading": "价格", "body_md": "这里的价格", "evidence_ids": ["price.last"]}]
    result = validate_report(output, EVIDENCE)
    assert result["passed"] is True
    assert _wording(result) == ["这", "价", "还", "会", "继", "续", "涨", "资", "费"]
    assert all(w["message"] == f"「{w['token']}」是簡體字，請改用繁體" for w in result["warnings"])


def test_contract_example_characters_are_simplified_only() -> None:
    result = _check("这们对产价币汇发经过进还时实点")
    assert _wording(result) == list("这们对产价币汇发经过进还时实点")


@pytest.mark.parametrize("text", [
    "這個價格還會繼續漲，資金費率偏高，後續觀察發展與經過",
    "對於產業與幣價的匯率時點實際上沒有影響",
    "保證金不足時容易被清算",
    "資金費率年化值仍低於無風險利率",
    "不保證、未必漲、不一定會跌、並非無風險、無法保證",
])
def test_traditional_text_and_exempt_phrases_are_not_warned(text: str) -> None:
    assert _wording(_check(text)) == []


def test_certainty_words_are_warned() -> None:
    result = _check("BTC 必漲、ETH 必跌，保證穩賺、穩賠，這是無風險機會，一定會漲也一定會跌")
    assert result["passed"] is True
    assert _wording(result) == ["必漲", "必跌", "保證", "穩賺", "穩賠", "無風險", "一定會漲", "一定會跌"]
    assert result["warnings"][0]["message"] == "「必漲」是確定性語氣，報告不應使用"


def test_repeated_wording_tokens_are_deduplicated() -> None:
    output = _report("必漲！必漲！这这这")
    output["key_evidence"] = [{"claim": "必漲，这", "evidence_ids": ["price.last"]}]
    assert _wording(validate_report(output, EVIDENCE)) == ["必漲", "这"]
