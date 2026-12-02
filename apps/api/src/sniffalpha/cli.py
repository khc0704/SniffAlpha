"""`sniffalpha` command line: serve, create-admin, sync-instruments."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import logging
import sys


def _serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("sniffalpha.main:app", host=args.host, port=args.port, reload=args.reload, log_level="info")
    return 0


def _create_admin(args: argparse.Namespace) -> int:
    from sqlalchemy import func, select

    from .db import SessionLocal
    from .errors import ApiError
    from .migrate import upgrade_db
    from .models import User
    from .security import hash_password
    from .services.users import create_user

    password = args.password or getpass.getpass("Password: ")
    if len(password) < 8:
        print("password must be at least 8 characters", file=sys.stderr)
        return 2
    upgrade_db()
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(func.lower(User.username) == args.username.lower()))
        if existing is not None:
            existing.password_hash = hash_password(password)
            existing.role = "admin"
            existing.is_active = True
            db.commit()
            print(f"updated existing user '{existing.username}' -> admin")
            return 0
        try:
            create_user(db, username=args.username, password=password, role="admin", display_name=args.display_name)
        except ApiError as exc:
            print(exc.detail, file=sys.stderr)
            return 1
    print(f"created admin '{args.username}'")
    return 0


def _sync_instruments(_args: argparse.Namespace) -> int:
    from .adapters.http import close_client
    from .migrate import upgrade_db
    from .services.instruments import sync_instruments

    upgrade_db()

    async def run() -> int:
        try:
            return await sync_instruments()
        finally:
            await close_client()

    count = asyncio.run(run())
    print(f"synced {count} instruments")
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(prog="sniffalpha")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("serve", help="run the API server")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--reload", action="store_true")
    p.set_defaults(func=_serve)

    p = sub.add_parser("create-admin", help="create (or reset) an admin user")
    p.add_argument("--username", default="admin")
    p.add_argument("--password")
    p.add_argument("--display-name", default=None)
    p.set_defaults(func=_create_admin)

    p = sub.add_parser("sync-instruments", help="sync Binance spot USDT pairs")
    p.set_defaults(func=_sync_instruments)

    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
