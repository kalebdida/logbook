"""Keeps a free Render server from falling asleep.

Render's free plan stops a server after 15 minutes without a visitor, and
the next visitor waits up to a minute while it starts again. So while it's
up, the server visits its own public address every few minutes. Render sets
RENDER_EXTERNAL_URL itself; LOGBOOK_SELF_URL does the same anywhere else.
The visit goes to /ping, which never touches the database, so the database
can still rest (Neon's free plan counts its awake hours).

At night it stops, so the server can sleep: all free sites of a Render
workspace share 750 hours a month, and one that never sleeps uses nearly all
of them. A visit or a Telegram message still wakes it, in about a minute. It
stays up while a reminder is due that night. Something outside has to wake it
in the morning (a sleeping server can't): see docs/HOSTING.md.
LOGBOOK_SLEEP_HOURS changes the hours ("23:00-06:45", Addis time) or turns
this off ("off")."""

import asyncio
import logging
import os
import re
from datetime import datetime, timedelta, timezone

import httpx

from app import telegram

log = logging.getLogger("logbook")
EVERY_SECONDS = 8 * 60
ADDIS = timezone(timedelta(hours=3))    # no daylight saving there
SLEEP_HOURS = "23:00-06:45"             # ends before 7:00, so the morning message is on time


def self_url() -> str:
    return (os.environ.get("LOGBOOK_SELF_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")


def night_ends(now: datetime) -> "datetime | None":
    """When the current night is over, or None if it's day (or sleeping is off)."""
    m = re.fullmatch(r"(\d{1,2}):(\d\d)-(\d{1,2}):(\d\d)", (os.environ.get("LOGBOOK_SLEEP_HOURS") or SLEEP_HOURS).replace(" ", ""))
    if not m:
        return None
    h1, m1, h2, m2 = (int(x) for x in m.groups())
    if h1 > 23 or h2 > 23 or m1 > 59 or m2 > 59:
        return None
    local = now.astimezone(ADDIS)
    start = local.replace(hour=h1, minute=m1, second=0, microsecond=0)
    end = local.replace(hour=h2, minute=m2, second=0, microsecond=0)
    if start <= end:
        return end if start <= local < end else None
    if local < end:
        return end
    return end + timedelta(days=1) if local >= start else None


def may_sleep(now: "datetime | None" = None) -> bool:
    now = now or datetime.now(timezone.utc)
    until = night_ends(now)
    return until is not None and not telegram.reminder_before(until, now)


async def run(url: str, every: float = EVERY_SECONDS) -> None:
    misses = 0
    async with httpx.AsyncClient(timeout=20) as client:
        while True:
            await asyncio.sleep(every)
            if may_sleep():
                continue
            try:
                res = await client.get(url + "/ping")
                if res.status_code != 200:
                    raise RuntimeError(f"status {res.status_code}")
                if misses:
                    log.warning("logbook: keep-awake ping works again")
                misses = 0
            except Exception as exc:  # never let a failed ping stop the loop
                misses += 1
                if misses in (1, 10):
                    log.warning("logbook: keep-awake ping failed (%s)", exc)


def start() -> "asyncio.Task | None":
    url = self_url()
    if not url:
        return None
    log.warning("logbook: keeping %s awake", url)
    return asyncio.create_task(run(url))
