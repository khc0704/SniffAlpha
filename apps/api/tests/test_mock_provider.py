from __future__ import annotations

import pytest

from sniffalpha.llm.providers import LlmRequest, MockProvider
from sniffalpha.llm.providers import mock as mock_module
from sniffalpha.llm.providers.mock import DELAY_ENV, MAX_DELAY_S, oi_phrase


def ev(eid: str, value: float | str, base: str) -> dict:
    return {"id": eid, "value": value, "unit": "%", "meta": {"base": base}}


def deriv_evidence(base: str, oi_24h: float, oi_7d: float) -> list[dict]:
    return [
        ev("price.last", 59000.0, base),
        ev("price.trend_1d", "down", base),
        ev("price.ret_24h", -1.18, base),
        ev("price.ret_7d", -2.34, base),
        ev("price.atr14_1d_pct", 4.73, base),
        ev("price.low_24h", 58973.4, base),
        ev("deriv.funding_rate", 0.0036, base),
        ev("deriv.oi_change_24h_pct", oi_24h, base),
        ev("deriv.oi_change_7d_pct", oi_7d, base),
    ]


async def run_skill(skill: str, evidence: list[dict], provider: MockProvider | None = None) -> dict:
    req = LlmRequest(step=skill, system="", user="", schema_name="SkillOutput", schema={},
                     context={"skill": skill, "evidence": evidence, "all_evidence": evidence, "upstream": {}})
    return (await (provider or MockProvider(delay_s=0)).generate(req)).data


@pytest.mark.parametrize(
    ("change", "horizon", "alt", "expected"),
    [
        (6.71, "7d", False, "OI 增加但未達明顯變動"),
        (10.5, "7d", False, "OI 明顯增加"),
        (-21.0, "7d", False, "OI 劇烈減少"),
        (12.0, "7d", True, "OI 增加但未達明顯變動"),
        (25.0, "7d", True, "OI 明顯增加"),
        (2.0, "24h", False, "OI 增加但未達明顯變動"),
        (4.0, "24h", False, "OI 明顯增加"),
        (9.0, "24h", False, "OI 劇烈增加"),
        (4.0, "24h", True, "OI 增加但未達明顯變動"),
        (-6.0, "24h", True, "OI 明顯減少"),
        (0.0, "24h", False, "OI 持平"),
    ],
)
def test_oi_wording_follows_skill_thresholds(change, horizon, alt, expected):
    assert oi_phrase(change, horizon, alt) == expected


async def test_derivatives_does_not_call_sub_threshold_oi_change_flat():
    out = await run_skill("derivatives-positioning", deriv_evidence("BTC", 2.0, 6.71))
    quadrant = out["findings"][0]["point"]
    assert "以幣計 OI 7d 變化 6.71%，價格在兩倍日波動內持平、OI 增加但未達明顯變動" in quadrant
    assert "沒有明顯變化" not in quadrant


async def test_derivatives_names_quadrant_when_price_and_oi_both_move():
    evidence = deriv_evidence("BTC", 4.0, 12.0)
    evidence[2] = ev("price.ret_24h", -5.5, "BTC")
    quadrant = (await run_skill("derivatives-positioning", evidence))["findings"][0]["point"]
    assert "OI 24h 變化 4%，新空單進場（價格下跌、OI 明顯增加）" in quadrant
    assert "OI 7d 變化 12%，價格在兩倍日波動內持平、OI 明顯增加，部位在累積但方向未明" in quadrant


async def test_alt_coins_use_wider_oi_thresholds():
    out = await run_skill("derivatives-positioning", deriv_evidence("SOL", 4.0, 12.0))
    quadrant = out["findings"][0]["point"]
    assert "OI 24h 變化 4%，價格在一倍日波動內持平、OI 增加但未達明顯變動" in quadrant


def test_delay_defaults_to_zero(monkeypatch):
    monkeypatch.delenv(DELAY_ENV, raising=False)
    assert MockProvider().delay_s == 0


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("1.5", 1.5), ("0", 0.0), ("-2", 0.0), ("abc", 0.0), ("", 0.0), ("nan", 0.0), ("999", MAX_DELAY_S)],
)
def test_delay_reads_environment(monkeypatch, raw, expected):
    monkeypatch.setenv(DELAY_ENV, raw)
    assert MockProvider().delay_s == expected


async def test_delay_sleeps_before_answering(monkeypatch):
    slept: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        slept.append(seconds)

    monkeypatch.setattr(mock_module.asyncio, "sleep", fake_sleep)
    monkeypatch.setenv(DELAY_ENV, "2")
    await run_skill("derivatives-positioning", deriv_evidence("BTC", 2.0, 6.71), MockProvider())
    await run_skill("derivatives-positioning", deriv_evidence("BTC", 2.0, 6.71), MockProvider(delay_s=0))
    assert slept == [2.0]
