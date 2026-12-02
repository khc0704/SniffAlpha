"""Automatic report checks (CONTRACTS section 4.3): number traceability and evidence ids."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from typing import Any

# number, optional scale suffix / percent
_NUM_RE = re.compile(
    r"(?<![A-Za-z_\d.])"  # not part of an identifier such as MA200 or price.ma200_1d
    r"([-+−]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[-+−]?\d+(?:\.\d+)?)"
    r"(?![\d])"
    r"\s?(%|兆|億|萬|千|[KkMBT](?![A-Za-z])|bps?)?"
)
# Time / window markers and dates which do not count as data.
_DATE_RE = re.compile(r"\b\d{4}[-/年]\d{1,2}(?:[-/月]\d{1,2}日?)?(?:[T ]\d{1,2}:\d{2}(?::\d{2})?Z?)?")
_TIME_RE = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?")
_WINDOW_SUFFIX = re.compile(
    r"^\s?(?:h|d|m|w|y|H|D|W|M(?=\b)|小時|分鐘|天|日|週|周|個月|月|年|期|根|筆|檔|則|條|倍|x|X)"
)
_SCALE = {"兆": 1e12, "億": 1e8, "萬": 1e4, "千": 1e3, "K": 1e3, "k": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}


def _text_fields(output: dict[str, Any]) -> Iterable[str]:
    for k in ("title", "summary", "confidence_reason"):
        if output.get(k):
            yield str(output[k])
    for item in output.get("key_evidence") or []:
        yield str(item.get("claim", ""))
    for item in output.get("cross_validation") or []:
        yield str(item.get("signal", ""))
        yield str(item.get("note", ""))
    for item in output.get("counter_arguments") or []:
        yield str(item.get("point", ""))
    for item in output.get("scenarios") or []:
        for k in ("name", "trigger", "implication"):
            yield str(item.get(k, ""))
    for item in output.get("invalidation") or []:
        yield str(item.get("condition", ""))
    pi = output.get("portfolio_impact") or None
    if pi:
        yield str(pi.get("summary", ""))
        for item in pi.get("items") or []:
            yield str(item.get("note", ""))
    for sec in output.get("sections") or []:
        yield str(sec.get("heading", ""))
        yield str(sec.get("body_md", ""))


def _collect_ids(output: Any) -> set[str]:
    ids: set[str] = set()
    if isinstance(output, dict):
        for k, v in output.items():
            if k == "evidence_ids" and isinstance(v, list):
                ids.update(str(x) for x in v)
            else:
                ids |= _collect_ids(v)
    elif isinstance(output, list):
        for v in output:
            ids |= _collect_ids(v)
    return ids


def extract_numbers(text: str) -> list[tuple[str, float]]:
    """Return (token, value) for numbers that must be traced."""
    text = _DATE_RE.sub(" ", text)
    text = _TIME_RE.sub(" ", text)
    out: list[tuple[str, float]] = []
    for m in _NUM_RE.finditer(text):
        raw, suffix = m.group(1), m.group(2) or ""
        rest = text[m.end(1) :]
        if not suffix and _WINDOW_SUFFIX.match(rest):
            continue
        clean = raw.replace(",", "").replace("−", "-")
        try:
            value = float(clean)
        except ValueError:
            continue
        has_decimal = "." in clean
        is_pct = suffix == "%"
        scale = _SCALE.get(suffix, 1.0)
        if not (has_decimal or is_pct or scale != 1.0 or abs(value) >= 100):
            continue
        if not has_decimal and not suffix and 1900 <= abs(value) <= 2100 and float(value).is_integer():
            # bare year
            continue
        if suffix in ("bp", "bps"):
            value = value / 100  # basis points -> percent
        out.append((raw + suffix, value * scale))
    return out


def _decimals(token: str) -> int:
    m = re.search(r"\.(\d+)", token)
    return len(m.group(1)) if m else 0


def _matches(value: float, token: str, candidates: list[float]) -> bool:
    dp = _decimals(token)
    for c in candidates:
        for cv in (c, -c):
            if value == cv:
                return True
            if cv != 0 and abs(value - cv) / abs(cv) <= 0.01:
                return True
            if dp and (round(cv, dp) == value or math.trunc(cv * 10**dp) / 10**dp == value):
                return True
    return False


def evidence_numbers(evidence: list[dict[str, Any]]) -> list[float]:
    nums: list[float] = []
    for e in evidence:
        v = e.get("value")
        if isinstance(v, bool) or v is None:
            continue
        if isinstance(v, int | float):
            nums.append(float(v))
            if e.get("unit") == "ratio":
                nums.append(float(v) * 100)
        elif isinstance(v, str):
            for _, n in extract_numbers(v):
                nums.append(n)
    return nums


def validate_report(output: dict[str, Any], evidence: list[dict[str, Any]]) -> dict[str, Any]:
    known_ids = {e["id"] for e in evidence}
    candidates = evidence_numbers(evidence)
    total = 0
    traced = 0
    untraced: list[str] = []
    for text in _text_fields(output):
        for token, value in extract_numbers(text):
            total += 1
            if _matches(value, token, candidates):
                traced += 1
            elif token not in untraced:
                untraced.append(token)
    unknown = sorted(_collect_ids(output) - known_ids)
    return {
        "passed": not untraced and not unknown,
        "numbers_total": total,
        "numbers_traced": traced,
        "untraced": untraced,
        "unknown_evidence_ids": unknown,
    }
