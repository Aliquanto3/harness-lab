"""I0 (b): load client for the SSE stub.

Opens M connections on `<url>/events` for D minutes. A connection that breaks or is refused
reconnects after one second with `Last-Event-ID`. Per run it reports: connections that
stayed up, refusals (HTTP status other than 200), breaks (a read silent for `--read-timeout-s`
counts as one), how long each stream held before it broke, the delay of each resumption (from
the break to the response headers), the gaps (an event number skipped after a resumption), and
the stub's instance ids seen (`restarts`: the id changed, the numbers restarted). `--silent`
asks the stub for no beat at all, to see when the platform cuts an idle connection.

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
    """One connection until `deadline`; the run's overall timeout stops a stalled read."""
    try:
        async with asyncio.timeout(max(0.0, deadline - time.monotonic())):
            await _client(http, url, deadline, stats, retry_s)
    except TimeoutError:
        pass


async def _client(
    http: httpx.AsyncClient, url: str, deadline: float, stats: dict[str, Any], retry_s: float
) -> None:
    last_id: int | None = None
    instance: str | None = None
    broke_at: float | None = None
    opened_at: float | None = None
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
                opened_at = time.monotonic()
                if broke_at is not None:
                    stats["resume_s"].append(round(time.monotonic() - broke_at, 3))
                    broke_at = None
                seen = response.headers.get("x-instance")
                if seen:
                    stats["instances"].add(seen)
                    if instance is not None and seen != instance:
                        stats["restarts"] += 1  # numbers restart: not a gap, not a loss
                        last_id = None
                    instance = seen
                block: list[str] = []
                async for line in response.aiter_lines():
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
            if time.monotonic() >= deadline:
                return
            stats["breaks"] += 1
            if opened_at is not None:  # how long the stream held (the idle cut in --silent)
                stats["held_s"].append(round(time.monotonic() - opened_at, 1))
                opened_at = None
            stats["errors"][type(exc).__name__] = stats["errors"].get(type(exc).__name__, 0) + 1
            broke_at = broke_at or time.monotonic()
            await asyncio.sleep(retry_s)


async def run(
    url: str,
    connections: int,
    seconds: float,
    retry_s: float,
    read_timeout_s: float | None = 60.0,
    silent: bool = False,
) -> dict[str, Any]:
    """`read_timeout_s` (4 beats) counts a dead connection as a break; `silent` asks the stub
    for no beat at all (idle cut), with no read timeout: only the platform cuts."""
    stats: dict[str, Any] = {
        "opened": 0, "refused": 0, "breaks": 0, "gaps": 0, "events": 0, "restarts": 0,
        "resume_s": [], "held_s": [], "statuses": {}, "errors": {}, "instances": set(),
    }  # fmt: skip
    limits = httpx.Limits(max_connections=connections + 10, max_keepalive_connections=0)
    timeout = httpx.Timeout(30.0, read=None if silent else read_timeout_s)
    async with httpx.AsyncClient(limits=limits, timeout=timeout) as http:
        deadline = time.monotonic() + seconds  # after the client is built: it costs time
        endpoint = url.rstrip("/") + "/events" + ("?silent=1" if silent else "")
        await asyncio.gather(
            *(client(http, endpoint, deadline, stats, retry_s) for _ in range(connections))
        )
    resume = stats.pop("resume_s")
    stats.update(
        connections=connections,
        seconds=seconds,
        silent=silent,
        instances=sorted(stats["instances"]),
        resumed=len(resume),
        resume_s_max=max(resume) if resume else None,
        resume_s_mean=round(statistics.fmean(resume), 3) if resume else None,
        resume_s_all=resume[:50],
    )
    held = stats.pop("held_s")
    stats.update(
        held_s_min=min(held) if held else None,
        held_s_max=max(held) if held else None,
        held_s_all=held[:50],
    )
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url", help="base URL of the stub, without /events")
    parser.add_argument("--connections", type=int, default=150)
    parser.add_argument("--minutes", type=float, default=10.0)
    parser.add_argument("--seconds", type=float, help="overrides --minutes (tests)")
    parser.add_argument("--retry-s", type=float, default=1.0)
    parser.add_argument(
        "--read-timeout-s", type=float, default=60.0, help="silence that counts as a break"
    )
    parser.add_argument(
        "--silent", action="store_true", help="no beat: measures the cut of an idle connection"
    )
    args = parser.parse_args(argv)
    seconds = args.seconds if args.seconds is not None else args.minutes * 60
    stats = asyncio.run(
        run(args.url, args.connections, seconds, args.retry_s, args.read_timeout_s, args.silent)
    )
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
