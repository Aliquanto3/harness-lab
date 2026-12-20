"""I0 (b): load client for the SSE stub.

Opens M connections on `<url>/events` for D minutes. A connection that breaks or is refused
reconnects after one second with `Last-Event-ID`. Per run it reports: connections that
stayed up, refusals (HTTP status other than 200), breaks, the delay of each resumption (from
the break to the response headers) and the gaps (an event number skipped after a resumption).

    uv run python tools/bench_server/sse_load.py https://HOST --connections 150 --minutes 10
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from typing import Any

import httpx


def parse_events(lines: list[str]) -> int | None:
    """The `id:` of an SSE block given as its lines, or None."""
    for line in lines:
        if line.startswith("id:"):
            try:
                return int(line[3:].strip())
            except ValueError:
                return None
    return None


async def client(
    http: httpx.AsyncClient, url: str, deadline: float, stats: dict[str, Any], retry_s: float
) -> None:
    last_id: int | None = None
    broke_at: float | None = None
    while time.monotonic() < deadline:
        headers = {"Accept": "text/event-stream"}
        if last_id is not None:
            headers["Last-Event-ID"] = str(last_id)
        try:
            async with http.stream("GET", url, headers=headers) as response:
                if response.status_code != 200:
                    stats["refused"] += 1
                    stats["statuses"][str(response.status_code)] = (
                        stats["statuses"].get(str(response.status_code), 0) + 1
                    )
                    broke_at = broke_at or time.monotonic()
                    await asyncio.sleep(retry_s)
                    continue
                stats["opened"] += 1
                if broke_at is not None:
                    stats["resume_s"].append(round(time.monotonic() - broke_at, 3))
                    broke_at = None
                block: list[str] = []
                async for line in response.aiter_lines():
                    if time.monotonic() >= deadline:
                        return
                    if line:
                        block.append(line)
                        continue
                    number = parse_events(block)
                    block = []
                    if number is None:
                        continue
                    if last_id is not None and number != last_id + 1:
                        stats["gaps"] += 1
                    last_id = number
                    stats["events"] += 1
                raise httpx.RemoteProtocolError("stream ended by the server")
        except (httpx.HTTPError, OSError) as exc:
            stats["breaks"] += 1
            stats["errors"][type(exc).__name__] = stats["errors"].get(type(exc).__name__, 0) + 1
            broke_at = broke_at or time.monotonic()
            await asyncio.sleep(retry_s)


async def run(url: str, connections: int, seconds: float, retry_s: float) -> dict[str, Any]:
    stats: dict[str, Any] = {
        "opened": 0, "refused": 0, "breaks": 0, "gaps": 0, "events": 0,
        "resume_s": [], "statuses": {}, "errors": {},
    }  # fmt: skip
    limits = httpx.Limits(max_connections=connections + 10, max_keepalive_connections=0)
    timeout = httpx.Timeout(30.0, read=None)
    deadline = time.monotonic() + seconds
    async with httpx.AsyncClient(limits=limits, timeout=timeout) as http:
        endpoint = url.rstrip("/") + "/events"
        await asyncio.gather(
            *(client(http, endpoint, deadline, stats, retry_s) for _ in range(connections))
        )
    resume = stats.pop("resume_s")
    stats.update(
        connections=connections,
        seconds=seconds,
        resumed=len(resume),
        resume_s_max=max(resume) if resume else None,
        resume_s_mean=round(statistics.fmean(resume), 3) if resume else None,
        resume_s_all=resume[:50],
    )
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url", help="base URL of the stub, without /events")
    parser.add_argument("--connections", type=int, default=150)
    parser.add_argument("--minutes", type=float, default=10.0)
    parser.add_argument("--seconds", type=float, help="overrides --minutes (tests)")
    parser.add_argument("--retry-s", type=float, default=1.0)
    args = parser.parse_args(argv)
    seconds = args.seconds if args.seconds is not None else args.minutes * 60
    print(json.dumps(asyncio.run(run(args.url, args.connections, seconds, args.retry_s)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
