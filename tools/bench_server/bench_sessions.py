"""I0 (a): how many AppSession one process holds.

N sessions share one process; each asks one turn every `--interval-s` seconds, answered by a
fake cloud engine that waits `--fake-latency-s` (2 s) and sends a short SSE answer. The
fake provider is an `httpx.MockTransport`: nothing leaves the machine. Measures the total and
per-session RSS (psutil), the thread count and the 95th percentile of a turn's latency.

    uv run python tools/bench_server/bench_sessions.py --sessions 10 50 100 150
    uv run python tools/bench_server/bench_sessions.py --quick
"""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx
import psutil

DEFAULT_SIZES = (10, 50, 100, 150)
MODEL_ID = "groq"
KEY_VARIABLE = "GROQ_API_KEY"


def _sse(*chunks: dict[str, Any]) -> bytes:
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return body.encode()


def _chunk(finish: str | None = None, **fields: Any) -> dict[str, Any]:
    return {"choices": [{"index": 0, "delta": fields, "finish_reason": finish}]}


ANSWER = _sse(_chunk(content="Réponse simulée du banc."), _chunk("stop"))


class FakeProvider:
    """An OpenAI-compatible provider that answers after `latency_s`, without any network."""

    def __init__(self, latency_s: float) -> None:
        self.latency_s = latency_s
        self.requests = 0
        self._lock = threading.Lock()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        with self._lock:
            self.requests += 1
        time.sleep(self.latency_s)
        return httpx.Response(200, content=ANSWER, headers={"content-type": "text/event-stream"})

    def factory(self, entry: Any, key: Any) -> Any:
        from harness_lab.models.openai_chat import OpenAIChatEngine

        return OpenAIChatEngine(entry, key, transport=httpx.MockTransport(self))


def percentile(values: list[float], q: float) -> float | None:
    """Nearest-rank percentile (q in 0..100); None without data."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(q / 100 * len(ordered)))
    return ordered[rank - 1]


def _r(value: float | None) -> float | None:
    return None if value is None else round(value, 3)


def _rss_mb() -> float:
    return psutil.Process().memory_info().rss / 1_048_576


def run_level(n: int, duration_s: float, interval_s: float, latency_s: float) -> dict[str, Any]:
    """One level: N sessions, turns every `interval_s` for `duration_s`."""
    import harness_lab.web.app  # noqa: F401 - the server's imports count in the base RSS
    from harness_lab import config
    from harness_lab.session.app_session import AppSession

    cfg = config.load_config()
    entry = cfg.cloud_model(MODEL_ID)
    provider = FakeProvider(latency_s)
    base_rss, base_threads = _rss_mb(), threading.active_count()
    sessions: list[Any] = []
    t_create = time.monotonic()
    for _ in range(n):
        session = AppSession(cfg, cloud_factory=provider.factory)
        session.boot_cloud(entry).result()
        sessions.append(session)
    create_s = time.monotonic() - t_create
    loaded_rss, loaded_threads = _rss_mb(), threading.active_count()

    latencies: list[float] = []
    errors: list[str] = []
    peak_rss, peak_threads = loaded_rss, loaded_threads
    lock = threading.Lock()

    def turn(session: Any, number: int) -> None:
        start = time.monotonic()
        session.send(f"Question {number} du banc.")  # raises SendRefused when not idle
        session.join()
        elapsed = time.monotonic() - start
        with lock:
            latencies.append(elapsed)

    t0 = time.monotonic()
    rounds = max(1, int(duration_s // interval_s))
    workers = min(64, max(4, n))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = []
        for k in range(rounds):
            for i, session in enumerate(sessions):  # staggered over the interval
                due = t0 + k * interval_s + i * interval_s / n
                futures.append((due, session, k))
        futures.sort(key=lambda item: item[0])
        pending = []
        for due, session, k in futures:
            while (wait := due - time.monotonic()) > 0:
                time.sleep(min(wait, 1.0))
                peak_rss = max(peak_rss, _rss_mb())
                peak_threads = max(peak_threads, threading.active_count())
            pending.append(pool.submit(turn, session, k))
        while (remaining := t0 + duration_s - time.monotonic()) > 0:  # last turns: sampled
            time.sleep(min(remaining, 1.0))
            peak_rss = max(peak_rss, _rss_mb())
            peak_threads = max(peak_threads, threading.active_count())
        for fut in pending:
            try:
                fut.result()
            except Exception as exc:  # noqa: BLE001 - the bench records and goes on
                errors.append(f"{type(exc).__name__}: {exc}")
        peak_rss = max(peak_rss, _rss_mb())
        peak_threads = max(peak_threads, threading.active_count())

    for session in sessions:
        session.close()
    return {
        "sessions": n,
        "duration_s": duration_s,
        "interval_s": interval_s,
        "fake_latency_s": latency_s,
        "turns": len(latencies),
        "provider_requests": provider.requests,
        "errors": errors[:10],
        "error_count": len(errors),
        "create_s": round(create_s, 2),
        "rss_base_mb": round(base_rss, 1),
        "rss_loaded_mb": round(loaded_rss, 1),
        "rss_peak_mb": round(peak_rss, 1),
        "rss_per_session_mb": round((peak_rss - base_rss) / n, 2),
        "threads_base": base_threads,
        "threads_loaded": loaded_threads,
        "threads_peak": peak_threads,
        # The sessions' own threads, before the bench's pool (up to 64 workers) starts.
        "threads_per_session": round((loaded_threads - base_threads) / n, 2),
        "turn_latency_s": {
            "mean": round(statistics.fmean(latencies), 3) if latencies else None,
            "p50": _r(percentile(latencies, 50)),
            "p95": _r(percentile(latencies, 95)),
            "max": _r(max(latencies)) if latencies else None,
        },
    }


def summary(report: dict[str, Any]) -> str:
    lines = [
        f"Banc de séances, {report['python']} sur {report['platform']} "
        f"({report['cpu_count']} CPU, {report['ram_total_gb']} Go)",
        f"{'N':>5} {'RSS pic Mo':>11} {'Mo/séance':>10} {'threads':>8} {'p95 tour s':>11} "
        f"{'tours':>6} {'erreurs':>8}",
    ]
    for level in report["levels"]:
        p95 = level["turn_latency_s"]["p95"]
        lines.append(
            f"{level['sessions']:>5} {level['rss_peak_mb']:>11} {level['rss_per_session_mb']:>10} "
            f"{level['threads_peak']:>8} {p95 if p95 is not None else '-':>11} "
            f"{level['turns']:>6} {level['error_count']:>8}"
        )
    return "\n".join(lines)


def run(sizes: list[int], duration_s: float, interval_s: float, latency_s: float) -> dict[str, Any]:
    # A throwaway data dir and a dummy key for the fake provider: no real file, no real key.
    saved = {name: os.environ.get(name) for name in ("HARNESS_LAB_DATA_DIR", KEY_VARIABLE)}
    try:
        with tempfile.TemporaryDirectory(prefix="hl-bench-") as data:
            os.environ["HARNESS_LAB_DATA_DIR"] = data
            os.environ[KEY_VARIABLE] = "bench-fake-key"
            levels = [run_level(n, duration_s, interval_s, latency_s) for n in sizes]
    finally:  # the caller's environment comes back as it was (tests share one process)
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    return _report(levels)


def _report(levels: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "cpu_count": os.cpu_count(),
        "ram_total_gb": round(psutil.virtual_memory().total / 2**30, 1),
        "levels": levels,
    }


def run_isolated(
    sizes: list[int], duration_s: float, interval_s: float, latency_s: float
) -> dict[str, Any]:
    """One fresh process per level: no memory left over by the previous level."""
    levels = []
    for n in sizes:
        command = [
            sys.executable, str(Path(__file__).resolve()), "--in-process", "--json-only",
            "--sessions", str(n), "--duration-min", str(duration_s / 60),
            "--interval-s", str(interval_s), "--fake-latency-s", str(latency_s),
        ]  # fmt: skip
        # The child writes UTF-8 whatever the console code page (Windows pipes default to cp1252).
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        done = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env
        )
        if done.returncode != 0:
            raise RuntimeError(f"level {n} failed: {done.stderr.strip()[-500:]}")
        levels.extend(json.loads(done.stdout.strip().splitlines()[-1])["levels"])
    return _report(levels)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sessions", type=int, nargs="+", default=list(DEFAULT_SIZES))
    parser.add_argument("--duration-min", type=float, default=10.0)
    parser.add_argument("--interval-s", type=float, default=30.0)
    parser.add_argument("--fake-latency-s", type=float, default=2.0)
    parser.add_argument("--quick", action="store_true", help="N=2, 20 s, a turn every 8 s")
    parser.add_argument("--out", type=Path, help="JSON file (default: stdout summary only)")
    parser.add_argument(
        "--in-process", action="store_true", help="all levels in this process (no subprocess)"
    )
    parser.add_argument("--json-only", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.quick:
        sizes, duration_s, interval_s = [2], 20.0, 8.0
    else:
        sizes, duration_s, interval_s = args.sessions, args.duration_min * 60, args.interval_s
    runner = run if args.in_process or len(sizes) == 1 else run_isolated
    report = runner(sizes, duration_s, interval_s, args.fake_latency_s)
    if not args.json_only:
        print(summary(report))
    if args.out:
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
