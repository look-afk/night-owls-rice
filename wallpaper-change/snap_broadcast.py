#!/usr/bin/env python3
"""Send the snap-telegram preset message to @pcrc1224_bot via Telethon.

Reuses ~/snap-telegram/.env (TELEGRAM_RECIPIENT / TELEGRAM_MESSAGE, currently
@pcrc1224_bot / "/broadcast shutdown 0") and its already-authorized userbot
session, so no new login is needed. Run with that project's venv python
(it has telethon + python-dotenv); snap_action_config.resolve() does that.

Usage:
    snap_broadcast.py            # actually send (shutdown all PCs!)
    snap_broadcast.py --dry-run  # connect, resolve bot, print, send nothing
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

SNAP_TELEGRAM_DIR = Path.home() / "snap-telegram"
DEFAULT_RECIPIENT = "@pcrc1224_bot"
DEFAULT_MESSAGE = "/broadcast shutdown 0"
BROADCAST_TIMEOUT = 60


def load_env_file(path: Path) -> None:
    """Minimal .env loader (same result as dotenv for this file)."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)


def parse_recipient(raw: str) -> int | str:
    value = raw.strip() or "me"
    if value in {"me", "self", "saved", "saved-messages"}:
        return "me"
    if value.lstrip("-").isdigit():
        return int(value)
    return value


async def main_async(dry_run: bool) -> int:
    try:
        from telethon import TelegramClient
    except ImportError:
        print("snap_broadcast: telethon not installed; run with "
              "~/snap-telegram/.venv/bin/python", file=sys.stderr)
        return 2

    load_env_file(SNAP_TELEGRAM_DIR / ".env")

    api_id_raw = os.getenv("TELEGRAM_API_ID", "").strip()
    api_hash = os.getenv("TELEGRAM_API_HASH", "").strip()
    if not api_id_raw or not api_hash:
        print("snap_broadcast: TELEGRAM_API_ID/TELEGRAM_API_HASH missing "
              f"in {SNAP_TELEGRAM_DIR / '.env'}", file=sys.stderr)
        return 2
    try:
        api_id = int(api_id_raw)
    except ValueError:
        print("snap_broadcast: TELEGRAM_API_ID must be an integer", file=sys.stderr)
        return 2

    recipient = parse_recipient(os.getenv("TELEGRAM_RECIPIENT", "").strip()
                                 or DEFAULT_RECIPIENT)
    message = os.getenv("TELEGRAM_MESSAGE", "").strip() or DEFAULT_MESSAGE

    session_name = os.getenv("TELEGRAM_SESSION", "snap_telegram_userbot").strip() \
        or "snap_telegram_userbot"
    session = Path(session_name)
    if not session.is_absolute():
        session = SNAP_TELEGRAM_DIR / session

    client = TelegramClient(str(session), api_id, api_hash)
    try:
        await client.connect()
        if not await client.is_user_authorized():
            print("snap_broadcast: session is not authorized; log in once with "
                  "~/snap-telegram/snap_telegram.py", file=sys.stderr)
            return 2
        entity = await client.get_entity(recipient)
        who = getattr(entity, "username", None) or str(recipient)
        if dry_run:
            me = await client.get_me()
            print(f"dry-run: would send {message!r} to @{who} "
                  f"(id={entity.id}) as {me.username}; NOT sending")
            return 0
        sent = await client.send_message(entity, message)
        print(f"Sent {message!r} to @{who} (message id={sent.id})", flush=True)
        return 0
    except Exception as exc:  # network, FloodWait, locked session, ...
        print(f"snap_broadcast failed: {exc}", file=sys.stderr, flush=True)
        return 1
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true",
                        help="connect and resolve the recipient, but send nothing")
    args = parser.parse_args()
    try:
        return asyncio.run(asyncio.wait_for(main_async(args.dry_run),
                                            timeout=BROADCAST_TIMEOUT))
    except asyncio.TimeoutError:
        print(f"snap_broadcast: timed out after {BROADCAST_TIMEOUT}s",
              file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
