from __future__ import annotations

import re

from ..adapters import rss

MAJORS = ("BTC", "ETH")

HACK_KEYWORDS = (r"\b(?:hack|hacked|hacker|hackers|exploit|exploited|drain|drains|drained|security breach"
                 r"|data breach)\b|駭|漏洞")

HACK_RETROSPECTIVE = (
    r"\b(?:anniversary|(?:a|one|two|\d+)?\s?(?:years?|months?|weeks?) after|look(?:s|ing)? back|lessons?|recap"
    r"|retrospective|post-?mortem"
    r"|sentenced|convicted|pleads? guilty|extradit\w*|arrest\w*|indict\w*|charged|charges|lawsuit|sues|sued|trial"
    r"|court|seiz\w*"
    r"|return(?:s|ed)?|recover\w*|refund\w*|reimburs\w*|compensat\w*|bount(?:y|ies)|white ?hat|negotiat\w*"
    r"|launder\w*|mixer|tornado cash|traced|tracing"
    r"|ethical hack\w*|patch(?:es|ed)?|audit\w* (?:finds|found|reveals|flags)"
    r"|responsibly disclosed|disclosure program|bug disclosure"
    r"|(?:bug|vulnerability|flaw|issue) (?:was |has been )?fixed|fixed (?:the|a) (?:bug|vulnerability|flaw)"
    r"|reopen\w*|restor\w*|resum\w*|relaunch\w*|back online)\b"
    r"|\b(?:linked|tied|connected|related) to\b[^.;:|]{0,40}\b(?:hack|exploit)"
    r"|\b(?:hacks|exploits)\b[^.;:|]{0,60}\b(?:in (?:19|20)\d\d|Q[1-4]|H[12]|first half|this year|report|data"
    r"|totaled|totalled|fell|rose|declined|surged)\b"
    r"|週年|周年|回顧|事件後|追回|歸還|返還|退還|賠償|補償|判刑|起訴|逮捕|洗錢|白帽|賞金|已修復|已修補"
)
HACK_AFTER = r"\b(?:after|following|since|amid|in the wake of)\b|\bpost-"
HACK_AFTER_MAX_WORDS = 8
HACK_LIVE_REACTION = (r"\b(?:halt\w*|paus\w*|suspend\w*|freez\w* (?:withdrawals|deposits|trading)|disabl\w*"
                      r"|under attack|ongoing|confirm\w*|investigat\w*|warn\w*|urg\w* users|lost|loses|losses)\b")
HACK_CHAIN_WORDS = r"(?:network|chain|mainnet|consensus|client|validators?|nodes?|core|layer[- ]?2|l2|bridge|foundation)"
HACK_ECOSYSTEM_WORDS = (r"(?:network|chain|mainnet|consensus|client|validators?|nodes?|core|layer[- ]?2|l2|bridge"
                        r"|foundation|based|protocol|defi|dex|wallet|ecosystem|token|treasury|multisig|staking|contract)")
HACK_DUMP = r"\b(?:dump\w*|sell\w*|sold|offload\w*)\b"
HACK_CLAUSE_SPLIT = r"[,;:!?|，。；：！？｜]|\s[-–—]\s"
_WORD = r"[\w$€.,%'’]+"
_GAP = r"(?:[\s/\"“”()]|(?<=\w)[-–](?=\w))+"


def is_hack_followup(title: str) -> bool:
    i = re.IGNORECASE
    hits = list(re.finditer(HACK_KEYWORDS, title, i))
    if re.search(HACK_RETROSPECTIVE, title, i):
        return True

    def in_after_clause(m: re.Match[str]) -> bool:
        for a in re.finditer(HACK_AFTER, title[:m.start()], i):
            gap = title[a.end():m.start()]
            if not re.search(r"[.;:|—]", gap) and len(gap.split()) <= HACK_AFTER_MAX_WORDS:
                return True
        return False

    return all(in_after_clause(m) for m in hits) and not re.search(HACK_LIVE_REACTION, title, i)


def classify_hack_headline(title: str, base: str) -> str | None:
    i = re.IGNORECASE
    kw = HACK_KEYWORDS
    if not re.search(kw, title, i) or not rss.matches_coin({"title": title}, base) or is_hack_followup(title):
        return None
    major = base.upper() in MAJORS
    names = "|".join(re.escape(n) for n in rss.COIN_NAMES.get(base.upper(), []))
    coin = rf"(?:(?-i:{re.escape(base.upper())})" + (f"|{names})" if names else ")")
    words = HACK_CHAIN_WORDS if major else HACK_ECOSYSTEM_WORDS
    chain_after = rf"(?:'s|’s)?(?:{_GAP}{_WORD}){{0,2}}?{_GAP}{HACK_CHAIN_WORDS}\b"
    asset = [rf"\b(?:in|of|worth(?: of)?|stolen|into|to|for){_GAP}(?:[$€]?[\d.,]+\s?(?:[KMB]|million|billion)?{_GAP})?"
             rf"(?P<c>{coin})\b(?!{chain_after})",
             rf"\b(?P<c>{coin}){_GAP}(?:stolen|taken)\b"]
    victim = [rf"\b(?P<c>{coin})(?:'s|’s)?(?:{_GAP}{_WORD}){{0,2}}?{_GAP}{words}\b",
              rf"(?:{kw})(?:{_GAP}{_WORD}){{0,3}}?{_GAP}(?:on|of|from|hits?|targets?|against|at){_GAP}(?:{_WORD}{_GAP})?"
              rf"(?P<c>{coin})" + (chain_after if major else r"\b")]
    if not major:
        victim += [rf"\b(?P<c>{coin})(?:'s|’s)?(?:{_GAP}{_WORD}){{0,3}}?{_GAP}(?:{kw})",
                   rf"(?P<c>{coin})[^，。；：！？|,;:]{{0,12}}?(?:駭|漏洞)"]
    asset_at = {m.start("c") for p in asset for m in re.finditer(p, title, i)}
    exchange_hit = bool(exchange_victims(title))
    exchange_wallet = {m.start("c") for m in re.finditer(rf"\b(?P<c>{coin}){_GAP}(?:(?:hot|cold){_GAP})?wallets?\b",
                                                         title, i)} if exchange_hit else set()
    if any(m.start("c") not in asset_at | exchange_wallet for p in victim for m in re.finditer(p, title, i)):
        return "victim"
    if asset_at:
        return "stolen_dump" if not major and re.search(HACK_DUMP, title, i) else None
    if major or exchange_hit:
        return None
    same_clause = any(re.search(kw, c, i) and rss.matches_coin({"title": c}, base)
                      for c in re.split(HACK_CLAUSE_SPLIT, title))
    return "incidental" if same_clause else None


EXCHANGES: dict[str, tuple[str, list[str]]] = {
    "binance-us": ("Binance.US", ["Binance.US", "Binance US", "Binance U.S."]),
    "binance": ("Binance", ["Binance", "幣安", "币安"]),
    "okx": ("OKX", ["OKX", "OKEx", "OKCoin", "歐易", "欧易"]),
    "bybit": ("Bybit", ["Bybit"]),
    "coinbase": ("Coinbase", ["Coinbase", "Coinbase Exchange", "Coinbase Pro", "Coinbase Prime"]),
    "bitget": ("Bitget", ["Bitget"]),
    "upbit": ("Upbit", ["Upbit", "Dunamu", "업비트", "두나무"]),
    "gate": ("Gate.io", ["Gate.io", "Gate.com", "Gate exchange", "芝麻開門", "芝麻开门"]),
    "mexc": ("MEXC", ["MEXC", "MEXC Global"]),
    "kucoin": ("KuCoin", ["KuCoin"]),
    "htx": ("HTX", ["HTX", "Huobi", "Huobi Global", "火幣", "火币"]),
    "cryptocom": ("Crypto.com", ["Crypto.com"]),
    "kraken": ("Kraken", ["Kraken"]),
    "bingx": ("BingX", ["BingX"]),
    "bitfinex": ("Bitfinex", ["Bitfinex"]),
    "lbank": ("LBank", ["LBank"]),
    "whitebit": ("WhiteBIT", ["WhiteBIT"]),
    "bitmart": ("BitMart", ["BitMart"]),
    "bithumb": ("Bithumb", ["Bithumb", "빗썸"]),
    "bitstamp": ("Bitstamp", ["Bitstamp"]),
    "deribit": ("Deribit", ["Deribit"]),
    "bitmex": ("BitMEX", ["BitMEX"]),
    "phemex": ("Phemex", ["Phemex"]),
    "gemini": ("Gemini", ["Gemini"]),
    "bitflyer": ("bitFlyer", ["bitFlyer"]),
    "coincheck": ("Coincheck", ["Coincheck"]),
    "dmm": ("DMM Bitcoin", ["DMM Bitcoin"]),
    "zaif": ("Zaif", ["Zaif"]),
    "coinone": ("Coinone", ["Coinone"]),
    "korbit": ("Korbit", ["Korbit"]),
    "bitkub": ("Bitkub", ["Bitkub"]),
    "bitvavo": ("Bitvavo", ["Bitvavo"]),
    "wazirx": ("WazirX", ["WazirX"]),
    "coindcx": ("CoinDCX", ["CoinDCX"]),
    "btcturk": ("BtcTurk", ["BtcTurk"]),
    "nobitex": ("Nobitex", ["Nobitex"]),
    "coinex": ("CoinEx", ["CoinEx"]),
    "poloniex": ("Poloniex", ["Poloniex"]),
    "bigone": ("BigONE", ["BigONE"]),
    "toobit": ("Toobit", ["Toobit"]),
    "coinw": ("CoinW", ["CoinW"]),
    "xt": ("XT.com", ["XT.com"]),
    "pionex": ("Pionex", ["Pionex"]),
    "bitrue": ("Bitrue", ["Bitrue"]),
    "robinhood": ("Robinhood", ["Robinhood"]),
    "bitopro": ("BitoPro", ["BitoPro", "幣託"]),
    "maicoin": ("MaiCoin", ["MaiCoin", "MAX Exchange", "MAX 交易所"]),
    "ace": ("ACE Exchange", ["ACE Exchange", "ACE 交易所"]),
    "indodax": ("Indodax", ["Indodax"]),
    "bitpanda": ("Bitpanda", ["Bitpanda"]),
    "bitso": ("Bitso", ["Bitso"]),
    "hashkey": ("HashKey Exchange", ["HashKey Exchange", "HashKey Global"]),
    "btse": ("BTSE", ["BTSE"]),
    "bitunix": ("Bitunix", ["Bitunix"]),
}
PLATFORM_TOKENS: dict[str, str] = {
    "binance": "BNB",
    "okx": "OKB",
    "bitget": "BGB",
    "kucoin": "KCS",
    "gate": "GT",
    "htx": "HT",
    "cryptocom": "CRO",
    "mexc": "MX",
}
GEMINI_NOT_EXCHANGE = r"\b(?:Google|AI|chatbot|model|LLM|app)\b"
EXCHANGE_FOLLOWUP_VERBS = (r"(?:freez\w*|froze|frozen)(?!\s+(?:withdrawals|deposits|trading)\b)|block\w*|flag\w*|seiz\w*"
                           r"|recover\w*|track\w*|trac\w*|return\w*|apolog\w*|compensat\w*|reimburs\w*")
EXCHANGE_FUNDS_TO = r"to|into|onto|via|through|deposit\w*|send\w*|sent|transfer\w*|mov\w*"
EXCHANGE_FUNDS_MOVE = (r"\b(?:deposit\w*|mov(?:e|es|ed|ing)|transferr?\w*|sen(?:d|ds|t)|launder\w*|cash\w* out|swap\w*"
                       r"|funnel\w*)\b")
EXCHANGE_PRODUCT = (r"(?:\s+(?:Wallet|Web3|Smart Chain|Chain|Labs|Ventures|Research|Academy|Launchpad|Launchpool|Pay"
                    r"|Card)\b|-(?:backed|listed|linked|owned|incubated|supported)\b)")
EXCHANGE_ACTOR = r"\s+(?:hackers?|exploiter|attacker)\b"
EXCHANGE_V1_MAX_WORDS = 4
EXCHANGE_HALT = r"(?:halt\w*|suspend\w*|paus\w*|disabl\w*|stop\w*|freez\w*)(?:\s+\w+){0,2}?\s+(?:withdrawals|deposits|trading)\b"
CLAUSE_BREAK = r"[;:|—!?]|\.(?:\s|$)|\s[-–]\s"


def _alias_pattern(alias: str) -> str:
    escaped = re.escape(alias)
    return rf"(?<![\w.]){escaped}(?![\w])" if alias.isascii() else escaped


_ALIASES = sorted(((a, slug) for slug, (_, aliases) in EXCHANGES.items() for a in aliases), key=lambda x: -len(x[0]))
_ALIAS_SLUG = {a.lower(): slug for a, slug in _ALIASES}
_EXCHANGE_ANY = "(?:" + "|".join(_alias_pattern(a) for a, _ in _ALIASES) + ")"


def _mentions(title: str) -> list[tuple[str, int, int]]:
    i = re.IGNORECASE
    gemini_ok = not re.search(GEMINI_NOT_EXCHANGE, title, i)
    out = []
    for m in re.finditer(_EXCHANGE_ANY, title, i):
        slug = _ALIAS_SLUG[m.group(0).lower()]
        if slug != "gemini" or gemini_ok:
            out.append((slug, m.start(), m.end()))
    return out


def _words_between(title: str, a: int, b: int) -> int | None:
    gap = title[a:b]
    return None if re.search(CLAUSE_BREAK, gap) else len(gap.split())


def _funds_destination(title: str, start: int) -> bool:
    i = re.IGNORECASE
    rest = title[:start]
    for _ in range(EXCHANGE_V1_MAX_WORDS + 1):
        rest = rest.rstrip(" ,")
        if re.search(rf"\b(?:{EXCHANGE_FUNDS_TO})$", rest, i):
            return True
        m = re.search(rf"(?:\band|\bor|{_EXCHANGE_ANY})$", rest, i)
        if not m:
            break
        rest = rest[:m.start()]
    return bool(re.search(rf"{EXCHANGE_FUNDS_MOVE}(?:{_GAP}{_WORD}){{0,4}}?{_GAP}(?:to|into|via|through|onto|at|on|out of)"
                          rf"{_GAP}(?:the{_GAP})?$", title[:start], i))


def _in_after_clause(title: str, start: int) -> bool:
    for a in re.finditer(HACK_AFTER, title[:start], re.IGNORECASE):
        n = _words_between(title, a.end(), start)
        if n is not None and n <= HACK_AFTER_MAX_WORDS:
            return True
    return False


def exchange_victims(title: str) -> list[str]:
    i = re.IGNORECASE
    kw = HACK_KEYWORDS
    keywords = list(re.finditer(kw, title, i))
    mentions = _mentions(title)
    if not keywords or not mentions or is_hack_followup(title):
        return []
    for _, _, end in mentions:
        if re.match(rf"(?:{_GAP}{_WORD}){{0,3}}?{_GAP}(?:{EXCHANGE_FOLLOWUP_VERBS})\b", title[end:], i):
            return []
    excluded = {start for _, start, end in mentions
                if _funds_destination(title, start) or _in_after_clause(title, start)
                or re.match(EXCHANGE_PRODUCT, title[end:], i) or re.match(EXCHANGE_ACTOR, title[end:], i)}
    victims: list[str] = []

    def add(slug: str, start: int) -> None:
        if start not in excluded and slug not in victims:
            victims.append(slug)

    for k in keywords:
        before = [m for m in mentions if m[2] <= k.start()]
        if before:
            slug, start, end = before[-1]
            n = _words_between(title, end, k.start())
            if n is not None and n <= EXCHANGE_V1_MAX_WORDS:
                add(slug, start)
    for slug, start, end in mentions:
        target = rf"(?:{kw})(?:{_GAP}{_WORD}){{0,3}}?{_GAP}(?:of|on|at|against|targets?|hits?|from){_GAP}(?:the{_GAP})?$"
        if re.search(target, title[:start], i):
            add(slug, start)
        if re.match(rf"(?:{_GAP}{_WORD}){{0,3}}?{_GAP}{EXCHANGE_HALT}", title[end:], i):
            add(slug, start)
    return victims
