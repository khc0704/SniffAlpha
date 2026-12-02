"""報告自動檢查（CONTRACTS §4.3）：數字可追溯、證據編號存在，以及方向、新聞數字與用字警告。"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

_NUM_RE = re.compile(
    r"(?<![A-Za-z_\d.])"
    r"([-+−－＋]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[-+−－＋]?\d+(?:\.\d+)?)"
    r"(?![\d])"
    r"\s?(%|％|兆|億|萬|千|[KkMBT](?![A-Za-z])|bps?)?"
)
_DATE_RE = re.compile(r"(?<!\d)\d{4}[-/年]\d{1,2}(?:[-/月]\d{1,2}日?)?(?:[T ]\d{1,2}:\d{2}(?::\d{2})?Z?)?")
_TIME_RE = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?")
_TIME_SUFFIX = re.compile(
    r"^\s?(?:(?:hours?|hrs?|days?|weeks?|months?|years?|mins?|[hdmwyHDW])(?![a-z])|M(?=\b)|小時|分鐘|天|日|週|周|個月|月|年)"
)
_COUNT_SUFFIX = re.compile(r"^\s?(?:期|根|筆|檔|則|條|倍|x|X)")
_RANGE_LEFT = re.compile(r"[%％)）\]萬億兆千]")
_SIGNS = {"-": "-", "−": "-", "－": "-", "+": "+", "＋": "+"}
_SCALE = {
    "兆": Decimal("1e12"), "億": Decimal("1e8"), "萬": Decimal("1e4"), "千": Decimal("1e3"),
    "K": Decimal("1e3"), "k": Decimal("1e3"), "M": Decimal("1e6"), "B": Decimal("1e9"), "T": Decimal("1e12"),
    "bp": Decimal("0.01"), "bps": Decimal("0.01"),
}
_REL_TOL = 0.01

_DIRECTION_WORD = re.compile(r"(漲|上升|增加|走高|反彈|▲)|(跌|下降|減少|走低|回落|▼)")
_NEUTRAL_WORD = re.compile(r"漲跌|升跌|增減|看漲|看跌")
_CLAUSE_BREAK = re.compile(r"[。，,；;\n\r]")
_LEVEL_MARK = re.compile(r"[至到破穿於在回向往站守\d]")
_DIRECTION_WINDOW = 12
_SIGNED_UNITS = frozenset({"%", "z"})

_SIMPLIFIED_ONLY = frozenset(
    "这们对产价币汇发经过进还时实点涨资费仓场买卖链区块险风势头长线现货权损亏额构监规报动态断结论证应该会将说让认为"
    "从两东国关当样题问间门开闭见观视觉车转轮软较输边达运远连选递迁处备夺宝审导层岁师带归录总战执扩护拟择换数敌旧显"
    "书来杂条标检欢毕汉测济润满灵热爱状独环电疗盘确积称稳简类纪约级组细终给统继续维综网职联脑节获药营虽补装计订讨议"
    "记讲许设访评识诉词试话询详误请读调谈谁质购贸贵赚赔赛轻载辆释钱银错键闻队际阶难预领频飞马验龙丝严临举义乐习乱争"
    "亚亲亿仅优传侧债储兴养军农击刚创剧办务劳华单卫压参双变吗员响团围图圆坚声学属帮库废弃拥敛暂杀树档楼欧沟涩渐湾灭"
    "炼牵画码础竞笔签紧红纯纳纸练织绍绝绩缓编缩罚艺虑讯训译语负财责败账贷趋跃轨辅逻销锁锋钟钢铁闪阅阳阴阵陆随隐韩页"
    "项顺须顾飘饭馆驱骤鸡"
)
_CERTAINTY_WORD = re.compile(r"保證|必漲|必跌|穩賺|穩賠|一定會漲|一定會跌|無風險")
_CERTAINTY_EXEMPT = re.compile(
    r"保證金|無風險利率|(?:不|未|非|無法|不能|沒有)(?:保證|必漲|必跌|穩賺|穩賠|一定會漲|一定會跌|無風險)"
)


@dataclass(frozen=True)
class NumberToken:
    token: str
    value: float
    start: int
    sign: str = ""
    digits: str = ""
    scale: Decimal = Decimal(1)

    @property
    def decimals(self) -> int:
        return len(self.digits.partition(".")[2])


@dataclass(frozen=True)
class Candidate:
    value: float
    evidence_id: str
    unit: str
    label: str


def _blank(m: re.Match[str]) -> str:
    return " " * len(m.group(0))


def find_numbers(text: str) -> list[NumberToken]:
    text = _DATE_RE.sub(_blank, text)
    text = _TIME_RE.sub(_blank, text)
    out: list[NumberToken] = []
    for m in _NUM_RE.finditer(text):
        literal, suffix, start = m.group(1), m.group(2) or "", m.start(1)
        sign = _SIGNS.get(literal[0], "")
        raw = literal[1:] if sign else literal
        if sign and start > 0 and _RANGE_LEFT.match(text[start - 1]):
            sign = ""
        digits = raw.replace(",", "")
        has_decimal = "." in digits
        rest = text[m.end(1) :]
        if not suffix and (_TIME_SUFFIX.match(rest) or (not has_decimal and _COUNT_SUFFIX.match(rest))):
            continue
        magnitude = float(digits)
        if not (has_decimal or suffix or magnitude >= 100):
            continue
        if not suffix and re.fullmatch(r"(?:19|20)\d\d", raw):
            continue
        scale = _SCALE.get(suffix, Decimal(1))
        value = float(Decimal(digits) * scale)
        out.append(NumberToken(sign + raw + suffix, -value if sign == "-" else value, start, sign, digits, scale))
    return out


def extract_numbers(text: str) -> list[tuple[str, float]]:
    return [(n.token, n.value) for n in find_numbers(text)]


def _as_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _numeric_candidates(evidence: list[dict[str, Any]]) -> list[Candidate]:
    out: list[Candidate] = []
    for e in evidence:
        v = _as_number(e.get("value"))
        if v is None:
            continue
        eid, unit, label = str(e.get("id", "")), str(e.get("unit") or ""), str(e.get("label") or "")
        out.append(Candidate(v, eid, unit, label))
        if unit == "ratio":
            out.append(Candidate(float(Decimal(repr(v)) * 100), eid, unit, label))
    return out


def _text_candidates(evidence: list[dict[str, Any]]) -> list[Candidate]:
    out: list[Candidate] = []
    for e in evidence:
        v = e.get("value")
        if e.get("unit") == "text" and isinstance(v, str):
            eid, label = str(e.get("id", "")), str(e.get("label") or "")
            out.extend(Candidate(n.value, eid, "text", label) for n in find_numbers(v))
    return out


def evidence_numbers(evidence: list[dict[str, Any]]) -> list[float]:
    return [c.value for c in _numeric_candidates(evidence) + _text_candidates(evidence)]


def _rounds_to(num: NumberToken, candidate: float) -> bool:
    try:
        in_unit = Decimal(repr(abs(candidate))) / num.scale
        quantum = Decimal(1).scaleb(-num.decimals)
        return in_unit.quantize(quantum, rounding=ROUND_HALF_UP) == Decimal(num.digits)
    except (InvalidOperation, ValueError):
        return False


def _number_matches(num: NumberToken, candidate: float) -> bool:
    target, cv = abs(num.value), abs(candidate)
    if target == cv:
        return True
    if cv and abs(target - cv) / cv <= _REL_TOL:
        return True
    return _rounds_to(num, candidate)


def _sign_of(value: float) -> int:
    return (value > 0) - (value < 0)


def _names(names: Iterable[str], limit: int = 2) -> str:
    unique = list(dict.fromkeys(names))
    return "、".join(unique[:limit]) + ("等" if len(unique) > limit else "")


def _ids(candidates: list[Candidate]) -> str:
    return _names(c.evidence_id for c in candidates)


def _direction_word(text: str, num: NumberToken) -> tuple[str, int] | None:
    window = _NEUTRAL_WORD.sub(_blank, text)[max(0, num.start - _DIRECTION_WINDOW) : num.start]
    clause = _CLAUSE_BREAK.split(window)[-1]
    found = list(_DIRECTION_WORD.finditer(clause))
    if not found:
        return None
    last = found[-1]
    if _LEVEL_MARK.search(clause[last.end() :]):
        return None
    return last.group(0), 1 if last.group(1) else -1


def _direction_warning(text: str, num: NumberToken, matches: list[Candidate]) -> str | None:
    if num.sign:
        claimed = 1 if num.sign == "+" else -1
        signed = [c for c in matches if _sign_of(c.value)]
        word = None
    else:
        hit = _direction_word(text, num)
        if hit is None:
            return None
        word, claimed = hit
        signed = [c for c in matches if c.unit in _SIGNED_UNITS and _sign_of(c.value)]
    opposite = [c for c in signed if _sign_of(c.value) == -claimed]
    if not opposite or len(opposite) < len(signed):
        return None
    actual = "負" if claimed > 0 else "正"
    if word is None:
        return f"「{num.token}」帶{'正' if claimed > 0 else '負'}號，但對應證據 {_ids(opposite)} 為{actual}值"
    return f"「{num.token}」前面寫「{word}」，但對應證據 {_ids(opposite)} 為{actual}值"


def _news_warning(num: NumberToken, sources: list[Candidate]) -> str:
    where = _names(c.label or c.evidence_id for c in sources)
    return f"「{num.token}」只能在{where}找到，沒有數值證據可對應"


def _wording_hits(text: str) -> list[tuple[str, str]]:
    hits = [(i, ch, f"「{ch}」是簡體字，請改用繁體") for i, ch in enumerate(text) if ch in _SIMPLIFIED_ONLY]
    masked = _CERTAINTY_EXEMPT.sub(_blank, text)
    hits += [(m.start(), m.group(0), f"「{m.group(0)}」是確定性語氣，報告不應使用")
             for m in _CERTAINTY_WORD.finditer(masked)]
    return [(token, message) for _, token, message in sorted(hits)]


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


def validate_report(output: dict[str, Any], evidence: list[dict[str, Any]]) -> dict[str, Any]:
    known_ids = {str(e.get("id")) for e in evidence}
    numeric = _numeric_candidates(evidence)
    textual = _text_candidates(evidence)
    total = traced = 0
    untraced: list[str] = []
    warnings: list[dict[str, str]] = []

    def warn(kind: str, token: str, message: str) -> None:
        entry = {"kind": kind, "token": token, "message": message}
        if entry not in warnings:
            warnings.append(entry)

    for text in _text_fields(output):
        for token, message in _wording_hits(text):
            warn("wording", token, message)
        for num in find_numbers(text):
            total += 1
            matches = [c for c in numeric if _number_matches(num, c.value)]
            if matches:
                traced += 1
                message = _direction_warning(text, num, matches)
                if message:
                    warn("direction", num.token, message)
                continue
            news = [c for c in textual if _number_matches(num, c.value)]
            if news:
                traced += 1
                warn("news_number", num.token, _news_warning(num, news))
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
