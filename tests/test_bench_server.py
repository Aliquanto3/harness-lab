"""I0: the trial's tooling (`tools/bench_server/`) works, without network or real key."""

from __future__ import annotations

import asyncio
import contextlib
import importlib.util
import os
import socket
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest

BENCH = Path(__file__).resolve().parent.parent / "tools" / "bench_server"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_fake_provider_answers_after_its_latency():
    bench = _load("bench_sessions", BENCH / "bench_sessions.py")
    provider = bench.FakeProvider(0.2)
    start = time.monotonic()
    answer = provider(httpx.Request("POST", "http://fake.invalid/chat"))
    assert time.monotonic() - start >= 0.2
    assert answer.status_code == 200
    assert b"data: [DONE]" in answer.content
    assert provider.requests == 1


def test_percentile_nearest_rank():
    bench = _load("bench_sessions", BENCH / "bench_sessions.py")
    assert bench.percentile([], 95) is None
    assert bench.percentile([float(i) for i in range(1, 101)], 95) == 95.0
    assert bench.percentile([3.0, 1.0, 2.0], 50) == 2.0


def test_quick_run_gives_the_expected_keys(monkeypatch):
    bench = _load("bench_sessions", BENCH / "bench_sessions.py")
    monkeypatch.delenv(bench.KEY_VARIABLE, raising=False)
    data_dir = os.environ["HARNESS_LAB_DATA_DIR"]
    report = bench.run([1], duration_s=1.0, interval_s=1.0, latency_s=0.1)
    (level,) = report["levels"]
    assert level["sessions"] == 1
    assert level["turns"] == 1 and level["error_count"] == 0
    assert level["provider_requests"] == 1
    for key in ("rss_peak_mb", "rss_per_session_mb", "threads_peak", "turn_latency_s"):
        assert key in level
    assert 0.1 <= level["turn_latency_s"]["p95"] < 5
    assert "RSS pic" in bench.summary(report)
    # Review I0: the fake key and the throwaway data dir do not outlive the run.
    assert bench.KEY_VARIABLE not in os.environ
    assert os.environ["HARNESS_LAB_DATA_DIR"] == data_dir


def test_sse_stub_numbers_resume_and_health(monkeypatch):
    stub = _load("sse_stub_app", BENCH / "sse_stub" / "app.py")
    monkeypatch.setattr(stub, "BEAT_S", 0.2)
    monkeypatch.setattr(stub, "STARTED", time.monotonic())
    assert stub.parse_last_event_id("abc") == stub.current_event()
    assert stub.parse_last_event_id("-3") == stub.current_event()
    assert stub.parse_last_event_id("0") == 0
    assert stub.parse_last_event_id("9999") == stub.current_event()  # never ahead

    from starlette.testclient import TestClient

    health = TestClient(stub.app).get("/healthz")
    assert health.status_code == 200 and health.json()["status"] == "ok"

    time.sleep(0.7)  # three beats are due

    async def first_frames() -> list[str]:
        out = []
        async for chunk in stub.stream(0):
            out.append(chunk)
            if len(out) == 4:
                return out
        return out

    frames = asyncio.run(first_frames())
    assert frames[0] == ": connected\n\n"
    assert [f.splitlines()[0] for f in frames[1:]] == ["id: 1", "id: 2", "id: 3"]  # no gap


@contextlib.contextmanager
def _serve(app):
    uvicorn = pytest.importorskip("uvicorn")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 5
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started
        # `started` only says the socket is bound: wait until a real request is answered, so a
        # slow first connection (Windows loopback, loaded CI) does not eat the load window.
        url = f"http://127.0.0.1:{port}"
        ready_deadline = time.monotonic() + 15
        while True:
            try:
                if httpx.get(url + "/healthz", timeout=2.0).status_code == 200:
                    break
            except httpx.HTTPError:
                if time.monotonic() > ready_deadline:
                    raise
            else:
                assert time.monotonic() <= ready_deadline, "/healthz never answered 200"
            time.sleep(0.05)
        yield url
    finally:
        server.should_exit = True
        thread.join(5)


def test_sse_load_client_against_a_local_stub(monkeypatch):
    stub = _load("sse_stub_app", BENCH / "sse_stub" / "app.py")
    load = _load("sse_load", BENCH / "sse_load.py")
    monkeypatch.setattr(stub, "BEAT_S", 0.3)
    monkeypatch.setattr(stub, "STARTED", time.monotonic())
    with _serve(stub.app) as url:
        stats = asyncio.run(load.run(url, 3, 1.5, 0.1))
    assert stats["opened"] == 3 and stats["refused"] == 0 and stats["gaps"] == 0
    assert stats["events"] >= 3 * 3  # about 4 beats each in 1.5 s
    assert stats["instances"] == [stub.INSTANCE] and stats["restarts"] == 0


def test_sse_load_tells_a_restart_from_a_gap(monkeypatch):
    """Review I0: a restarted stub numbers from 0 again; a silent stream counts as a break."""
    stub = _load("sse_stub_app", BENCH / "sse_stub" / "app.py")
    load = _load("sse_load", BENCH / "sse_load.py")
    monkeypatch.setattr(stub, "BEAT_S", 0.2)
    monkeypatch.setattr(stub, "STARTED", time.monotonic())

    def restart() -> None:  # the old streams fall silent, the new id is served
        stub.INSTANCE = "restarted"
        stub.STARTED = time.monotonic()

    timer = threading.Timer(0.8, restart)
    with _serve(stub.app) as url:
        timer.start()
        try:
            stats = asyncio.run(load.run(url, 2, 2.5, 0.05, read_timeout_s=0.5))
        finally:
            timer.cancel()
    assert stats["restarts"] == 2 and len(stats["instances"]) == 2
    assert stats["gaps"] == 0
    assert stats["errors"].get("ReadTimeout", 0) >= 2 and stats["held_s_min"] is not None


def test_sse_load_silent_mode_ends_on_time(monkeypatch):
    """Review I0: with no beat and no read timeout, the run still ends at its deadline."""
    stub = _load("sse_stub_app", BENCH / "sse_stub" / "app.py")
    load = _load("sse_load", BENCH / "sse_load.py")
    with _serve(stub.app) as url:
        start = time.monotonic()
        stats = asyncio.run(load.run(url, 2, 1.0, 0.1, silent=True))
        elapsed = time.monotonic() - start
    assert elapsed < 4
    assert stats["opened"] == 2 and stats["breaks"] == 0 and stats["events"] == 0
    assert stats["silent"] is True


def test_pg_probe_without_url_fails_cleanly(monkeypatch, capsys):
    probe = _load("pg_probe", BENCH / "pg_probe.py")
    monkeypatch.delenv("HL_PG_URL", raising=False)
    assert probe.main() == 2
    assert "HL_PG_URL is not set" in capsys.readouterr().err
