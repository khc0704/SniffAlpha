from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

_NUM_RE = re.compile(
    r"(?<![A-Za-z_\d.])"
    r"([-+−]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[-+−]?\d+(?:\.\d+)?)"
    r"(?![\d])"
    r"\s?(%|兆|億|萬|千|[KkMBT](?![A-Za-z])|bps?)?"
)
_DATE_RE = re.compile(r"\b\d{4}[-/年]\d{1,2}(?:[-/月]\d{1,2}日?)?(?:[T ]\d{1,2}:\d{2}(?::\d{2})?Z?)?")
_TIME_RE = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?")
_WINDOW_SUFFIX = re.compile(
    r"^\s?(?:h|d|m|w|y|H|D|W|M(?=\b)|小時|分鐘|天|日|週|周|個月|月|年|期|根|筆|檔|則|條|倍|x|X)"
)
_UP_WORDS = re.compile(r"漲|上升|增加|走高|反彈|▲")
_DOWN_WORDS = re.compile(r"跌|下降|減少|走低|回落|▼")
_CLAUSE_BREAK = re.compile(r"[。，,；;]")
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


@dataclass
class NumberToken:
    token: str
    value: float
    start: int


def _blank(m: re.Match[str]) -> str:
    return " " * len(m.group(0))


def find_numbers(text: str) -> list[NumberToken]:
    text = _DATE_RE.sub(_blank, text)
    text = _TIME_RE.sub(_blank, text)
    out: list[NumberToken] = []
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
        scale = _SCALE.get(suffix, 1.0)
        if not (has_decimal or suffix == "%" or scale != 1.0 or abs(value) >= 100):
            continue
        if not has_decimal and not suffix and 1900 <= abs(value) <= 2100 and float(value).is_integer():
            continue
        if suffix in ("bp", "bps"):
            value = value / 100
        out.append(NumberToken(raw.replace("−", "-") + suffix, value * scale, m.start(1)))
    return out


def extract_numbers(text: str) -> list[tuple[str, float]]:
    return [(n.token, n.value) for n in find_numbers(text)]


def _decimals(token: str) -> int:
    m = re.search(r"\.(\d+)", token)
    return len(m.group(1)) if m else 0


def _close(value: float, token: str, candidate: float) -> bool:
    target, cv = abs(value), abs(candidate)
    if target == cv:
        return True
    if cv != 0 and abs(target - cv) / cv <= 0.01:
        return True
    dp = _decimals(token)
    return round(cv, dp) == target


def _matching(value: float, token: str, candidates: list[float]) -> list[float]:
    return [c for c in candidates if _close(value, token, c)]


def _numeric_candidates(evidence: list[dict[str, Any]]) -> list[float]:
    nums: list[float] = []
    for e in evidence:
        v = e.get("value")
        if isinstance(v, bool) or not isinstance(v, int | float):
            continue
        nums.append(float(v))
        if e.get("unit") == "ratio":
            nums.append(float(v) * 100)
    return nums


def _text_candidates(evidence: list[dict[str, Any]]) -> list[float]:
    nums: list[float] = []
    for e in evidence:
        v = e.get("value")
        if e.get("unit") == "text" and isinstance(v, str):
            nums.extend(n.value for n in find_numbers(v))
    return nums


def _direction_warning(text: str, num: NumberToken, matches: list[float]) -> str | None:
    has_pos = any(c > 0 for c in matches)
    has_neg = any(c < 0 for c in matches)
    if num.token.startswith("-") and has_pos and not has_neg:
        return f"「{num.token}」帶負號，但對應的證據值為正"
    if num.token.startswith("+") and has_neg and not has_pos:
        return f"「{num.token}」帶正號，但對應的證據值為負"
    window = re.split(_CLAUSE_BREAK, text[max(0, num.start - 12) : num.start])[-1]
    if _UP_WORDS.search(window) and has_neg and not has_pos:
        return f"「{num.token}」前面描述為上漲，但對應的證據值為負"
    if _DOWN_WORDS.search(window) and has_pos and not has_neg:
        return f"「{num.token}」前面描述為下跌，但對應的證據值為正"
    return None


def validate_report(output: dict[str, Any], evidence: list[dict[str, Any]]) -> dict[str, Any]:
    known_ids = {e["id"] for e in evidence}
    numeric = _numeric_candidates(evidence)
    textual = _text_candidates(evidence)
    total = traced = 0
    untraced: list[str] = []
    warnings: list[dict[str, str]] = []
    for text in _text_fields(output):
        for num in find_numbers(text):
            total += 1
            matches = _matching(num.value, num.token, numeric)
            if matches:
                traced += 1
                message = _direction_warning(text, num, matches)
                if message:
                    warnings.append({"kind": "direction", "token": num.token, "message": message})
            elif _matching(num.value, num.token, textual):
                traced += 1
                warnings.append({"kind": "news_number", "token": num.token,
                                 "message": f"「{num.token}」只出現在新聞標題，沒有對應的數值證據"})
            elif num.token not in untraced:
                untraced.append(num.token)
    unknown = sorted(_collect_ids(output) - known_ids)
    return {
        "passed": not untraced and not unknown,
        "numbers_total": total,
        "numbers_traced": traced,
        "untraced": untraced,
        "unknown_evidence_ids": unknown,
        "warnings": warnings,
    }
