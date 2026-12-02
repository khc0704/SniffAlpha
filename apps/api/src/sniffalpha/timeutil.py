from __future__ import annotations

from datetime import UTC, datetime


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def iso(dt: datetime | None) -> str | None:
    """Format a (naive UTC or aware) datetime as ISO 8601 UTC with Z suffix."""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(UTC).replace(tzinfo=None)
    return dt.replace(microsecond=0).isoformat() + "Z"


def iso_ms(ms: int | float | str | None) -> str | None:
    if ms is None or ms == "":
        return None
    return iso(datetime.fromtimestamp(int(float(ms)) / 1000, UTC))


def now_iso() -> str:
    return iso(utcnow())  # type: ignore[return-value]
