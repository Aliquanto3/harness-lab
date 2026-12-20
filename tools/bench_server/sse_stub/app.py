"""I0 (b): a minimal ASGI server for the Scaleway Serverless Containers trial.

`GET /events` is an SSE stream with a numbered event every `BEAT_S` seconds (15 by default).
The number is a function of the time since the process started, so a client that comes back
with `Last-Event-ID: k` receives the events k+1..now at once, then goes on. `GET /healthz`
answers 200. Each process draws an instance id at start (header `X-Instance`, field
`instance`): a client that sees it change knows the numbers restarted (new or restarted
instance), not lost. `GET /events?silent=1` sends the `: connected` comment then nothing: it
measures the cut of an idle connection, which the beats would hide. Starlette only: no state,
no file, no other dependency than uvicorn.
"""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import time
from collections.abc import AsyncIterator

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

BEAT_S = float(os.environ.get("BEAT_S", "15"))
STARTED = time.monotonic()
INSTANCE = secrets.token_hex(4)
HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


def current_event() -> int:
    """Number of the last event due: 0 until the first beat."""
    return int((time.monotonic() - STARTED) // BEAT_S)


def parse_last_event_id(value: str | None) -> int:
    """`Last-Event-ID` as a number; anything else (absent, garbage, negative) starts at now."""
    try:
        number = int(value) if value is not None else None
    except ValueError:
        number = None
    if number is None or number < 0:
        return current_event()
    return min(number, current_event())  # never ahead of the server (e.g. after a restart)


def frame(number: int) -> str:
    uptime = round(time.monotonic() - STARTED, 1)
    data = json.dumps({"n": number, "instance": INSTANCE, "uptime_s": uptime})
    return f"id: {number}\nevent: beat\ndata: {data}\n\n"


async def stream(last: int) -> AsyncIterator[str]:
    yield ": connected\n\n"  # lets the client see the headers at once
    sent = last
    while True:
        due = current_event()
        while sent < due:
            sent += 1
            yield frame(sent)
        wake = STARTED + (sent + 1) * BEAT_S - time.monotonic()
        await asyncio.sleep(max(0.05, wake))


async def silent() -> AsyncIterator[str]:
    yield ": connected\n\n"
    while True:  # no byte until the platform or the client cuts the connection
        await asyncio.sleep(3600)


async def events(request: Request) -> Response:
    if request.query_params.get("silent") == "1":
        body = silent()
    else:
        body = stream(parse_last_event_id(request.headers.get("last-event-id")))
    headers = {**HEADERS, "X-Instance": INSTANCE}  # INSTANCE read here: tests may patch it
    return StreamingResponse(body, media_type="text/event-stream", headers=headers)


async def healthz(request: Request) -> Response:
    return JSONResponse({"status": "ok", "event": current_event(), "instance": INSTANCE})


app = Starlette(routes=[Route("/events", events), Route("/healthz", healthz)])

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))  # noqa: S104
