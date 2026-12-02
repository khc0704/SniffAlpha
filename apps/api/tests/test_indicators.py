from __future__ import annotations

import math

from sniffalpha.services import indicators as ind


def test_rounding() -> None:
    assert ind.sig(97123.456) == 97123.5
    assert ind.sig(0.000123456789) == 0.000123457
    assert ind.sig(1995768980.95) == 1995770000.0
    assert ind.rnd(-0.0001, 2) == 0.0
    assert ind.rnd(float("nan")) is None


def test_sma_and_pct_change() -> None:
    assert ind.sma([1, 2, 3, 4], 2) == 3.5
    assert ind.sma([1], 2) is None
    assert ind.pct_change(110, 100) == pytest_approx(10.0)
    assert ind.pct_change(1, 0) is None


def pytest_approx(v: float):
    import pytest

    return pytest.approx(v)


def test_rsi_extremes_and_reference() -> None:
    assert ind.rsi(list(range(1, 30))) == 100.0
    assert ind.rsi(list(range(30, 1, -1))) == 0.0
    closes = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28]
    assert ind.rsi(closes, 14) == pytest_approx(70.46) or abs(ind.rsi(closes, 14) - 70.46) < 0.1
    assert ind.rsi([1, 2], 14) is None


def test_atr_and_realized_vol() -> None:
    highs = [11.0] * 20
    lows = [9.0] * 20
    closes = [10.0] * 20
    assert ind.atr(highs, lows, closes, 14) == 2.0
    flat = [100.0] * 40
    assert ind.realized_vol(flat, 30) == 0.0
    alt = [100.0 * (1.01 if i % 2 else 1.0) for i in range(40)]
    vol = ind.realized_vol(alt, 30)
    assert vol is not None and 15 < vol < 25
    assert math.isfinite(vol)


def test_zscore_and_trend() -> None:
    assert ind.zscore(10, [1, 2, 3, 4, 5]) > 3
    assert ind.zscore(1, [1, 1, 1, 1, 1]) is None
    up = [100 + i for i in range(80)]
    assert ind.trend(up, up[-1] + 1)[0] == "up"
    down = [200 - i for i in range(80)]
    assert ind.trend(down, down[-1] - 1)[0] == "down"
    assert ind.trend(up[:30], 130)[0] is None
