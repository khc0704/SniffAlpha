"""Instrument master: sync Binance spot USDT pairs, search."""

from __future__ import annotations

import logging
import re

from sqlalchemy import case, func, or_, select

from ..adapters import binance_spot
from ..adapters.http import SourceError
from ..db import SessionLocal
from ..models import Instrument
from ..timeutil import utcnow

log = logging.getLogger("sniffalpha.instruments")

SYMBOL_RE = re.compile(r"^[A-Z0-9]{1,20}USDT$")


def instrument_out(i: Instrument) -> dict:
    return {
        "symbol": i.symbol,
        "base": i.base,
        "quote": i.quote,
        "venue": i.venue,
        "market": i.market,
        "asset_class": i.asset_class,
        "status": i.status,
    }


async def sync_instruments() -> int:
    pairs = await binance_spot.usdt_pairs()
    now = utcnow()
    with SessionLocal() as db:
        existing = {
            i.symbol: i
            for i in db.scalars(select(Instrument).where(Instrument.venue == "binance", Instrument.market == "spot"))
        }
        for p in pairs:
            inst = existing.get(p["symbol"])
            if inst is None:
                inst = Instrument(symbol=p["symbol"], venue="binance", market="spot", asset_class="crypto")
                db.add(inst)
            inst.base = p["base"]
            inst.quote = p["quote"]
            inst.status = p["status"]
            inst.tick_size = p["tick_size"]
            inst.updated_at = now
        seen = {p["symbol"] for p in pairs}
        for sym, inst in existing.items():
            if sym not in seen:
                inst.status = "DELISTED"
        db.commit()
    log.info("synced %d instruments", len(pairs))
    return len(pairs)


async def sync_if_empty() -> None:
    with SessionLocal() as db:
        count = db.scalar(select(func.count(Instrument.id)))
    if count:
        return
    try:
        await sync_instruments()
    except SourceError as exc:
        log.warning("instrument auto-sync failed: %s", exc.message)
    except Exception:  # pragma: no cover - never crash startup
        log.exception("instrument auto-sync failed")


def search(db, q: str, limit: int) -> list[Instrument]:
    q = q.strip().upper()
    stmt = select(Instrument)
    if q:
        stmt = stmt.where(or_(Instrument.symbol.like(f"{q}%"), Instrument.base.like(f"{q}%")))
        rank = case((Instrument.base == q, 0), (Instrument.symbol == q, 0), (Instrument.base.like(f"{q}%"), 1), else_=2)
        stmt = stmt.order_by(rank, (Instrument.status != "TRADING"), func.length(Instrument.base), Instrument.symbol)
    else:
        stmt = stmt.order_by((Instrument.status != "TRADING"), Instrument.symbol)
    return list(db.scalars(stmt.limit(limit)))


def resolve_symbol(db, symbol: str) -> tuple[str, str]:
    """Normalise a symbol and return (symbol, base). Accepts 'BTC' or 'BTCUSDT'."""
    s = symbol.strip().upper().replace("-", "").replace("/", "")
    if not s.endswith("USDT"):
        s = s + "USDT"
    inst = db.scalar(select(Instrument).where(Instrument.symbol == s))
    if inst is not None:
        return inst.symbol, inst.base
    has_any = db.scalar(select(func.count(Instrument.id)))
    if has_any or not SYMBOL_RE.match(s):
        from ..errors import ApiError

        raise ApiError(404, "unknown_symbol", f"找不到交易對 {s}")
    return s, s[: -len("USDT")]
