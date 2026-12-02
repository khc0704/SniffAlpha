"""Technical indicators (numpy). All functions return None when data is insufficient."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np


def sig(x: float | None, digits: int = 6) -> float | None:
    """Round to ``digits`` significant digits (prices)."""
    if x is None or not math.isfinite(x):
        return None
    if x == 0:
        return 0.0
    places = digits - int(math.floor(math.log10(abs(x)))) - 1
    v = round(x, places)
    return float(int(v)) if places <= 0 else v


def rnd(x: float | None, places: int = 2) -> float | None:
    if x is None or not math.isfinite(x):
        return None
    v = round(x, places)
    return 0.0 if v == 0 else v


def sma(values: Sequence[float], n: int) -> float | None:
    if len(values) < n or n <= 0:
        return None
    return float(np.mean(np.asarray(values[-n:], dtype=float)))


def rsi(closes: Sequence[float], n: int = 14) -> float | None:
    """Wilder's RSI."""
    arr = np.asarray(closes, dtype=float)
    if arr.size < n + 1:
        return None
    deltas = np.diff(arr)
    gains = np.clip(deltas, 0, None)
    losses = np.clip(-deltas, 0, None)
    avg_gain = gains[:n].mean()
    avg_loss = losses[:n].mean()
    for g, lo in zip(gains[n:], losses[n:], strict=True):
        avg_gain = (avg_gain * (n - 1) + g) / n
        avg_loss = (avg_loss * (n - 1) + lo) / n
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return float(100 - 100 / (1 + rs))


def atr(highs: Sequence[float], lows: Sequence[float], closes: Sequence[float], n: int = 14) -> float | None:
    """Wilder's ATR."""
    h = np.asarray(highs, dtype=float)
    lo = np.asarray(lows, dtype=float)
    c = np.asarray(closes, dtype=float)
    if c.size < n + 1:
        return None
    prev = c[:-1]
    tr = np.maximum.reduce([h[1:] - lo[1:], np.abs(h[1:] - prev), np.abs(lo[1:] - prev)])
    val = tr[:n].mean()
    for t in tr[n:]:
        val = (val * (n - 1) + t) / n
    return float(val)


def realized_vol(closes: Sequence[float], n: int = 30, periods_per_year: int = 365) -> float | None:
    """Annualised realised volatility (%) from the last ``n`` log returns."""
    arr = np.asarray(closes, dtype=float)
    if arr.size < n + 1 or np.any(arr <= 0):
        return None
    rets = np.diff(np.log(arr[-(n + 1) :]))
    return float(np.std(rets, ddof=1) * math.sqrt(periods_per_year) * 100)


def zscore(value: float, history: Sequence[float]) -> float | None:
    arr = np.asarray(history, dtype=float)
    if arr.size < 5:
        return None
    sd = float(np.std(arr, ddof=1))
    if sd == 0:
        return None
    return float((value - float(np.mean(arr))) / sd)


def pct_change(new: float | None, old: float | None) -> float | None:
    if new is None or old is None or old == 0:
        return None
    return (new / old - 1) * 100


def trend(closes: Sequence[float], last: float) -> tuple[str | None, dict]:
    """up / down / range from MA alignment and MA50 slope over 5 days."""
    ma20 = sma(closes, 20)
    ma50 = sma(closes, 50)
    ma50_prev = sma(closes[:-5], 50) if len(closes) >= 55 else None
    if ma20 is None or ma50 is None or ma50_prev is None:
        return None, {}
    slope = (ma50 / ma50_prev - 1) * 100
    meta = {"rule": "up: price>MA20>MA50 且 MA50 5 日斜率>0；down: price<MA20<MA50 且斜率<0；其餘 range",
            "ma50_slope_5d_pct": rnd(slope, 3)}
    if last > ma20 > ma50 and slope > 0:
        return "up", meta
    if last < ma20 < ma50 and slope < 0:
        return "down", meta
    return "range", meta


def percentile_rank(value: float | None, history: Sequence[float]) -> float | None:
    if value is None or not history:
        return None
    below = sum(1 for h in history if h < value)
    equal = sum(1 for h in history if h == value)
    return (below + 0.5 * equal) / len(history) * 100
