"""Story 13 (CAP-5) and S13: « Installer » (an extra, a real `uv sync`) and
Prompt Guard 2's own install (a Hugging Face token, then its ONNX download). No real
subprocess, no real download, no real file written under the user's data dir: `subprocess.run`
and the manager's classifier are faked; `config.write_hf_token` is monkeypatched."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time

import psutil
import pytest
from fake_engine import FakeEngine, booted_session

from harness_lab import extras
from harness_lab.guardrails.manager import GuardrailsManager
from harness_lab.messages import Message
from harness_lab.session.app_session import AppSession, SendRefused
from harness_lab.trace.journal import get_journal

MISSING = Message("guardrails.missing", extra="guardrails")


@pytest.fixture(autouse=True)
def _environment(monkeypatch, tmp_path) -> None:
    """The environment an « Installer » changes: never the one that runs the tests."""
    monkeypatch.setattr(sys, "prefix", str(tmp_path))


def wait_idle(session: AppSession) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if session.state == "idle" and session._download_cancel is None:
            break
        time.sleep(0.01)
    time.sleep(0.05)  # the thread's last emission
    session.join()


def _session() -> AppSession:
    return booted_session(FakeEngine(output="ok"))


def _runner(monkeypatch, code=0, stderr="", calls=None):
    def fake_run(args, **kw):
        if calls is not None:
            calls.append((args, kw))
        return subprocess.CompletedProcess(args, code, "", stderr)

    monkeypatch.setattr("harness_lab.extras.run_program", fake_run)


def test_install_extra_refused_when_already_installed(monkeypatch) -> None:
    calls: list = []
    _runner(monkeypatch, calls=calls)
    session = _session()
    session._guardrails_missing = None
    with pytest.raises(SendRefused):
        session.install_extra("guardrails")
    assert calls == []


@pytest.mark.parametrize("name", ["nope", "", "guardrails --index-url http://x", "--all-extras"])
def test_an_unknown_extra_starts_no_program(monkeypatch, name: str) -> None:
    calls: list = []
    _runner(monkeypatch, calls=calls)
    session = _session()
    with pytest.raises(KeyError):
        session.install_extra(name)
    with pytest.raises(KeyError):
        extras.run_install(name, cwd=".", environment="x")
    assert calls == [] and session.state == "idle"


def test_install_extra_activates_the_brick_live_on_success(monkeypatch) -> None:
    session = _session()
    session._guardrails_missing = MISSING
    _runner(monkeypatch)
    monkeypatch.setattr("harness_lab.guardrails.availability.find_spec", lambda name: object())
    mark = get_journal().last_seq()

    reason = session.install_extra("guardrails")
    assert reason == "Installation en cours : bibliothèques des garde-fous…"
    wait_idle(session)

    assert session._guardrails_missing is None
    events = get_journal().events_since(mark)
    assert "harness_error" not in [e.kind for e in events]
    [effect] = [e.payload for e in events if e.kind == "effect_applied"]
    assert effect["effect"] == "extra_installed"
    assert effect["lines"] == ["Installation terminée : utilisable sans relancer HarnessLab."]
    brick = _brick(mark, "guardrails")
    assert brick["install"] is None


def test_install_extra_that_still_fails_to_import_asks_to_relaunch(monkeypatch) -> None:
    session = _session()
    session._guardrails_missing = MISSING
    _runner(monkeypatch)
    monkeypatch.setattr("harness_lab.guardrails.availability.find_spec", lambda name: None)
    mark = get_journal().last_seq()
    session.install_extra("guardrails")
    wait_idle(session)
    offer = _brick(mark, "guardrails")["install"]
    assert offer["restart"] is True
    assert "relancez HarnessLab" in offer["notice_text"] and offer["cause_text"] is None


def test_install_extra_failure_says_so_without_any_secret(monkeypatch) -> None:
    monkeypatch.setenv("HTTPS_PROXY", "http://jean:S3cr%40t@proxy.local:8080")
    monkeypatch.setenv("HF_TOKEN", "hf_abcdef123456")
    session = _session()
    session._guardrails_missing = MISSING
    noise = "x" * 5000
    _runner(
        monkeypatch,
        code=1,
        stderr=f"{noise}\nerror: tunnel via http://jean:S3cr%40t@proxy.local:8080 failed "
        "(password S3cr@t, hf_abcdef123456, bob:p4ss@other.local)\n"
        "Proxy-Authorization: Basic amVhbjpTM2NydA==",
    )
    mark = get_journal().last_seq()

    session.install_extra("guardrails")
    wait_idle(session)

    assert session._guardrails_missing is MISSING  # still greyed
    events = get_journal().events_since(mark)
    [error] = [e for e in events if e.kind == "harness_error"]
    assert (error.brick, error.component) == ("guardrails", "guardrails.install")
    offer = _brick(mark, "guardrails")["install"]
    assert offer["notice_text"].startswith("L'installation a échoué.")
    assert offer["cause_text"] == error.payload["cause"]
    cause = offer["cause_text"]
    assert cause.startswith("…") and len(cause) <= extras.OUTPUT_CHARS + 1
    assert "tunnel via http://***@proxy.local:8080 failed" in cause
    everything = str([e.payload for e in events])
    for secret in ("S3cr", "hf_abcdef", "p4ss", "amVhbj"):
        assert secret not in everything, secret


def test_a_missing_uv_is_a_readable_failure(monkeypatch) -> None:
    def fake_run(args, **kw):
        raise FileNotFoundError("uv")

    monkeypatch.setattr("harness_lab.extras.run_program", fake_run)
    assert extras.run_install("otel", cwd=".", environment="x") == "FileNotFoundError: uv"


def _brick(mark: int, brick_id: str) -> dict:
    changed = [e for e in get_journal().events_since(mark) if e.kind == "bricks_changed"]
    return next(b for b in changed[-1].payload["bricks"] if b["id"] == brick_id)


def test_install_prompt_guard_refused_without_token() -> None:
    session = _session()
    session._guardrails_missing = None
    with pytest.raises(SendRefused):
        session.install_prompt_guard("   ")


def test_install_prompt_guard_refused_when_extra_missing() -> None:
    session = _session()
    session._guardrails_missing = MISSING
    with pytest.raises(SendRefused):
        session.install_prompt_guard("a-token")


def test_install_prompt_guard_saves_token_then_loads_the_classifier(monkeypatch) -> None:
    session = _session()
    session._guardrails_missing = None

    class FakePromptGuard:
        loaded = False

        def ensure_loaded(self, on_progress=None, cancel=None) -> None:
            if on_progress is not None:
                on_progress(1, 1)
            self.loaded = True

        def classify(self, text):  # pragma: no cover - not exercised here
            raise AssertionError

        def mask(self, text, entities):  # pragma: no cover
            return text

        def unload(self) -> None:
            self.loaded = False

    fake = FakePromptGuard()
    session._guardrails = GuardrailsManager({"injection": lambda: fake})
    saved: list[str] = []
    monkeypatch.setattr(
        "harness_lab.config.write_hf_token", lambda key: saved.append(key.get_secret_value())
    )
    mark = get_journal().last_seq()

    reason = session.install_prompt_guard("hf_my_token")
    assert "Prompt Guard" in reason
    wait_idle(session)

    assert saved == ["hf_my_token"]
    assert session._guardrails.injection_ready() is True
    effects = [e.payload for e in get_journal().events_since(mark) if e.kind == "effect_applied"]
    assert any(e["effect"] == "model_download" for e in effects)


def test_install_prompt_guard_reports_a_download_failure(monkeypatch) -> None:
    session = _session()
    session._guardrails_missing = None

    class Failing:
        def ensure_loaded(self, on_progress=None, cancel=None) -> None:
            raise RuntimeError("401 unauthorized")

    session._guardrails = GuardrailsManager({"injection": lambda: Failing()})
    monkeypatch.setattr("harness_lab.config.write_hf_token", lambda key: None)
    mark = get_journal().last_seq()

    session.install_prompt_guard("bad-token")
    wait_idle(session)

    assert session._guardrails.injection_ready() is False
    kinds = [e.kind for e in get_journal().events_since(mark)]
    assert "harness_error" in kinds


# --- Review of story 13 ---------------------------------------------------------------


def test_one_installation_at_a_time_without_stop_in_this_environment(monkeypatch) -> None:
    session = _session()
    session._guardrails_missing = MISSING
    session._compression_missing = "absent"
    release = threading.Event()
    calls: list = []

    def fake_run(args, **kw):
        calls.append((args, kw))
        release.wait(5)
        return subprocess.CompletedProcess(args, 1, "", "proxy refused")

    monkeypatch.setattr("harness_lab.extras.run_program", fake_run)
    monkeypatch.setenv("UV", "uv")
    mark = get_journal().last_seq()
    session.install_extra("guardrails")
    states = [e.payload for e in get_journal().events_since(mark) if e.kind == "session_state"]
    assert states[-1]["state"] == "download" and states[-1]["stoppable"] is False
    assert states[-1]["download_target"] == "extra:guardrails"
    assert session.stop() is False  # nothing to interrupt: `uv sync` runs to its end
    with pytest.raises(SendRefused):
        session.install_extra("compression")
    release.set()
    wait_idle(session)
    [(args, kw)] = calls
    assert args == [
        "uv",
        "sync",
        "--extra",
        "guardrails",
        "--inexact",
        "--locked",
        "--no-install-project",
    ]
    assert kw["env"]["UV_PROJECT_ENVIRONMENT"] == sys.prefix
    assert not kw.get("shell") and kw["timeout"] == extras.TIMEOUT_S


def test_install_extra_route_checks_the_origin_and_the_name(monkeypatch) -> None:
    from starlette.testclient import TestClient

    from harness_lab import config
    from harness_lab.session.diagnostic import DiagnosticSession
    from harness_lab.web.app import create_app

    calls: list = []
    _runner(monkeypatch, calls=calls)
    session = _session()
    session._guardrails_missing = MISSING
    app = create_app(
        DiagnosticSession(config.load_config(), port=8421),
        port=8421,
        version="test",
        app_session=session,
    )
    client = TestClient(app, base_url="http://127.0.0.1:8421")
    url = "/api/intentions/install_extra"
    good = {"origin": "http://127.0.0.1:8421"}
    assert client.post(url, json={"extra": "guardrails"}).status_code == 403
    foreign = {"origin": "http://evil.example"}
    assert client.post(url, json={"extra": "guardrails"}, headers=foreign).status_code == 403
    unknown = client.post(url, json={"extra": "nope"}, headers=good)
    assert unknown.status_code == 404 and unknown.json() == {"detail": "Composant inconnu."}
    assert client.post(url, json={"extra": ["a"]}, headers=good).status_code == 422
    assert calls == []
    assert client.post(url, json={"extra": "guardrails"}, headers=good).status_code == 200
    wait_idle(session)
    assert [args[1] for args, _ in calls] == ["sync", "-I"]  # uv, then the import check


def test_install_prompt_guard_refused_outside_idle_saves_no_token(monkeypatch) -> None:
    session = _session()
    session._guardrails_missing = None
    saved: list = []
    monkeypatch.setattr("harness_lab.config.write_hf_token", lambda key: saved.append(key))
    session.state = "turn"
    with pytest.raises(SendRefused):
        session.install_prompt_guard("hf_token")
    assert saved == []
    session.state = "idle"


def test_install_prompt_guard_failure_shows_on_the_card(monkeypatch) -> None:
    session = _session()
    session._guardrails_missing = None

    class Failing:
        loaded = False

        def ensure_loaded(self, on_progress=None, cancel=None) -> None:
            raise RuntimeError("403 licence")

    session._guardrails = GuardrailsManager({"injection": lambda: Failing()})
    monkeypatch.setattr("harness_lab.config.write_hf_token", lambda key: None)
    session.install_prompt_guard("hf_token")
    wait_idle(session)
    [card] = [c for c in session._guardrails_card() if c["id"] == "injection"]
    assert card["status"] == "error" and "403 licence" in card["install_text"]


def test_install_prompt_guard_stop_reaches_the_download(monkeypatch) -> None:
    import threading

    from harness_lab.models.download import DownloadError

    session = _session()
    session._guardrails_missing = None
    started = threading.Event()

    class Slow:
        loaded = False

        def ensure_loaded(self, on_progress=None, cancel=None) -> None:
            started.set()
            for _ in range(500):
                if cancel.cancelled:
                    raise DownloadError("stopped", cancelled=True)
                time.sleep(0.01)

    session._guardrails = GuardrailsManager({"injection": lambda: Slow()})
    monkeypatch.setattr("harness_lab.config.write_hf_token", lambda key: None)
    mark = get_journal().last_seq()
    session.install_prompt_guard("hf_token")
    assert started.wait(5)
    assert session.stop() is True
    wait_idle(session)
    events = get_journal().events_since(mark)
    effects = [e.payload["effect"] for e in events if e.kind == "effect_applied"]
    assert "model_download_stopped" in effects
    assert "harness_error" not in [e.kind for e in events]
    assert session._guardrails.load_error("injection") is None


def test_install_prompt_guard_route_requires_the_licence_box(monkeypatch) -> None:
    from starlette.testclient import TestClient

    from harness_lab import config
    from harness_lab.session.diagnostic import DiagnosticSession
    from harness_lab.web.app import create_app

    session = _session()
    session._guardrails_missing = None
    saved: list = []
    monkeypatch.setattr("harness_lab.config.write_hf_token", lambda key: saved.append(key))
    app = create_app(
        DiagnosticSession(config.load_config(), port=8421),
        port=8421,
        version="test",
        app_session=session,
    )
    client = TestClient(app, base_url="http://127.0.0.1:8421")
    answer = client.post(
        "/api/intentions/install_prompt_guard",
        json={"token": "hf_x"},
        headers={"origin": "http://127.0.0.1:8421"},
    )
    assert answer.status_code == 409 and saved == []
    assert "hf_x" not in answer.text


# ---------- J7: the toxicity classifier's « Télécharger » on the brick's card ----------


def _declared_session() -> AppSession:
    """A session whose config declares the shipped classifiers (`[[guardrails.models]]`)."""
    from harness_lab import config

    session = booted_session(FakeEngine(output="ok"), values=config.load_config().values)
    session._guardrails_missing = None
    return session


def _toxicity_card(session: AppSession) -> dict:
    return next(g for g in session._guardrails_card() if g["id"] == "toxicity")


def test_toxicity_card_offers_the_shared_download_while_its_files_are_missing(
    monkeypatch, tmp_path
) -> None:
    monkeypatch.setattr("harness_lab.config.models_dir", lambda: tmp_path)
    session = _declared_session()
    model = session.cfg.toxicity_model
    card = _toxicity_card(session)
    assert card["status"] == "not_installed"
    assert card["modes"] == [] and card["examples"] == []
    # The target is the one of the « Autres modèles » card: one route, one download.
    assert card["download"]["target"] == f"guardrail:{model.id}"
    # 135 582 999 + 2 919 627 bytes declared in harness-lab.toml: 139 Mo.
    assert card["download"]["label_text"] == "Télécharger (139 Mo)"
    assert "Autres modèles" in card["install_text"]
    # The other two guardrails are untouched.
    others = {g["id"]: g for g in session._guardrails_card()}
    assert "download" not in others["pii"]


def _toxicity_rows(mark: int) -> list[dict]:
    """The toxicity row of each `bricks_changed` emitted since `mark` (what the card shows)."""
    rows = []
    for event in get_journal().events_since(mark):
        if event.kind != "bricks_changed":
            continue
        brick = next(b for b in event.payload["bricks"] if b["id"] == "guardrails")
        rows.append(next(g for g in brick["guardrails"] if g["id"] == "toxicity"))
    return rows


def test_toxicity_download_from_the_card_is_followed_by_the_card_and_the_state() -> None:
    """The card's target posted as is: the session says the target in flight, the card turns
    to `loading` as soon as the download starts (not only at its end), then to the switch."""
    import threading

    from test_guardrail_models import TOX_ID, Hub
    from test_guardrail_models import _session as hub_session

    gate = threading.Event()
    session = hub_session(Hub(gate=gate))
    try:
        mark = get_journal().last_seq()
        session._emit_bricks()
        offer = _toxicity_rows(mark)[-1]
        assert offer["status"] == "not_installed"
        assert offer["download"]["target"] == f"guardrail:{TOX_ID}"
        mark = get_journal().last_seq()
        session.download_model(offer["download"]["target"])
        states = [e.payload for e in get_journal().events_since(mark) if e.kind == "session_state"]
        assert states[-1]["state"] == "download"
        assert states[-1]["download_target"] == f"guardrail:{TOX_ID}"
        loading = _toxicity_rows(mark)[-1]
        assert loading["status"] == "loading" and loading["download"] is None
        assert loading["download_target"] == f"guardrail:{TOX_ID}"
        gate.set()
        wait_idle(session)
        states = [e.payload for e in get_journal().events_since(mark) if e.kind == "session_state"]
        assert states[-1]["state"] == "idle" and states[-1]["download_target"] is None
        done = _toxicity_rows(mark)[-1]
        assert "download" not in done
        assert [m["id"] for m in done["modes"]] == ["block", "flag", "off"]
    finally:
        gate.set()
        session.close()


def test_a_failed_toxicity_download_is_said_under_the_toxicity_component() -> None:
    """The card says the failure from this event (`brick` guardrails, `component`
    guardrails.toxicity), and offers « Télécharger » again."""
    import httpx
    from test_guardrail_models import TOX_ID
    from test_guardrail_models import _session as hub_session

    session = hub_session(lambda request: httpx.Response(503))  # the Hub out of order
    try:
        mark = get_journal().last_seq()
        session.download_model(f"guardrail:{TOX_ID}")
        wait_idle(session)
        # The card is sent again after `idle`, by the download's thread: waited for, not guessed.
        deadline = time.monotonic() + 10
        while not _toxicity_rows(mark)[-1].get("download") and time.monotonic() < deadline:
            time.sleep(0.01)
        errors = [e for e in get_journal().events_since(mark) if e.kind == "harness_error"]
        assert [(e.brick, e.component) for e in errors] == [("guardrails", "guardrails.toxicity")]
        assert "classifieur de toxicité" in errors[0].payload["message_text"]
        assert _toxicity_rows(mark)[-1]["download"]["target"] == f"guardrail:{TOX_ID}"
    finally:
        session.close()


def test_toxicity_card_is_the_usual_switch_once_its_files_are_there(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("harness_lab.config.models_dir", lambda: tmp_path)
    session = _declared_session()
    for entry in session.cfg.toxicity_model.files:
        path = tmp_path / entry.path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * entry.size)
    card = _toxicity_card(session)
    assert "download" not in card
    assert [m["id"] for m in card["modes"]] == ["block", "flag", "off"]


# --- Review of S13 ----------------------------------------------------------------------


def _python(code: str) -> list[str]:
    return [sys.executable, "-I", "-c", code]


def test_installed_but_not_loading_is_never_said_done(monkeypatch) -> None:
    """uv succeeds, then the import fails in a fresh process: greyed, its cause, a retry."""

    def fake_run(args, **kw):
        blocked = args[1] == "-I"
        return subprocess.CompletedProcess(args, int(blocked), "", "ImportError: DLL blocked")

    monkeypatch.setattr("harness_lab.extras.run_program", fake_run)
    monkeypatch.setattr("harness_lab.guardrails.availability.find_spec", lambda name: object())
    session = _session()
    session._guardrails_missing = MISSING
    mark = get_journal().last_seq()
    session.install_extra("guardrails")
    wait_idle(session)
    events = get_journal().events_since(mark)
    assert "effect_applied" not in [e.kind for e in events]
    brick = _brick(mark, "guardrails")
    assert not brick["available"] and "ne se charge pas" in brick["reason_text"]
    assert brick["install"]["restart"] is False
    assert brick["install"]["cause_text"] == "ImportError: DLL blocked"

    _runner(monkeypatch)  # the workstation's rule lifted: the same button repairs it
    session.install_extra("guardrails")
    wait_idle(session)
    assert _brick(mark, "guardrails")["install"] is None


def test_only_the_library_that_does_not_load_is_greyed(monkeypatch) -> None:
    def fake_run(args, **kw):
        blocked = args[1] == "-I" and "lancedb" in args[-1]
        return subprocess.CompletedProcess(args, int(blocked), "", "ImportError: blocked")

    monkeypatch.setattr("harness_lab.extras.run_program", fake_run)
    monkeypatch.setattr("harness_lab.rag.lab._find_spec", lambda name: None)
    session = _session()
    session.install_extra("rag-alt")
    wait_idle(session)
    assert set(session._rag_lab_import_errors) == {"lancedb"}


def test_load_error_imports_in_a_fresh_process() -> None:
    assert extras.load_error(["json", "sqlite3"]) is None
    cause = extras.load_error(["harness_lab_no_such_module"])
    assert "No module named 'harness_lab_no_such_module'" in cause


def test_the_import_check_loads_what_a_compression_loads() -> None:
    pytest.importorskip("headroom")

    def natives(code: str) -> set[str]:
        tail = "\nimport sys\nprint('LOADED', *sys.modules)"
        done = subprocess.run(
            [sys.executable, "-c", code + tail], capture_output=True, text=True, check=True
        )
        loaded = done.stdout.rpartition("LOADED ")[2].split()
        return {"headroom._core", "tiktoken._tiktoken"} & set(loaded)

    used = natives(
        "from harness_lab.compression.headroom_adapter import HeadroomCompressor\n"
        "HeadroomCompressor()"
    )
    assert used == {"headroom._core", "tiktoken._tiktoken"}
    assert natives(f"import {', '.join(extras.MODULES['compression'])}") == used


def test_closing_ends_the_running_program(monkeypatch, tmp_path) -> None:
    """A real child that would run for a minute: closing HarnessLab ends it (AD-21)."""
    monkeypatch.setattr(extras, "GRACE_S", 0.3)
    pid_file = tmp_path / "pid"
    code = (
        "import os, pathlib, sys, time;"
        "pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)"
    )
    real = extras.run_program
    monkeypatch.setattr(
        extras, "run_program", lambda args, **kw: real([*_python(code), str(pid_file)], **kw)
    )
    session = _session()
    session._guardrails_missing = MISSING
    session.install_extra("guardrails")
    deadline = time.monotonic() + 20
    while not (pid_file.exists() and pid_file.read_text()):
        assert time.monotonic() < deadline
        time.sleep(0.02)
    session.close()
    assert not session._install_thread.is_alive()
    deadline = time.monotonic() + 5  # Windows ends the launcher's child just after it
    while psutil.pid_exists(int(pid_file.read_text())):
        assert time.monotonic() < deadline
        time.sleep(0.02)
    assert extras.interrupted(str(tmp_path)) == ["guardrails"]  # said at the next launch


def test_a_program_gets_its_delay_to_end_by_itself(monkeypatch) -> None:
    stop = threading.Event()
    threading.Timer(0.3, stop.set).start()
    done = extras.run_program(
        _python("import time; time.sleep(1); print('fini')"), stop=stop, timeout=30
    )
    assert (done.returncode, done.stdout.strip()) == (0, "fini")
    with pytest.raises(extras.InstallStopped):  # closed already: nothing is started
        extras.run_program(["no-such-program"], stop=stop, timeout=1)


def test_a_cut_installation_is_offered_again_and_completed(monkeypatch, tmp_path) -> None:
    site = tmp_path / "Lib" / "site-packages"
    for name, files in {
        "multidict-6.9.1.dist-info": ["RECORD"],
        "ast_grep_cli-0.45.3.dist-info": ["METADATA", "RECORD"],
        "yarl-1.25.1.dist-info": ["METADATA", "RECORD", "INSTALLER"],
    }.items():
        (site / name).mkdir(parents=True)
        for file in files:
            (site / name / file).touch()
    (tmp_path / ".harness-lab-install-guardrails").touch()
    session = _session()
    assert "installation incomplète" in session._guardrails_missing
    offer = session._install_offer("guardrails")
    assert offer["notice_text"].startswith("La dernière installation a été interrompue.")

    calls: list = []
    _runner(monkeypatch, calls=calls)
    assert extras.run_install("guardrails", cwd=".", environment=str(tmp_path)) is None
    [(args, _)] = calls
    assert args[-4:] == [
        "--reinstall-package",
        "ast_grep_cli",
        "--reinstall-package",
        "multidict",
    ]
    assert extras.interrupted(str(tmp_path)) == []


def test_uv_is_started_by_its_whole_path_never_from_the_current_folder(
    monkeypatch, tmp_path
) -> None:
    name = "uv.exe" if sys.platform == "win32" else "uv"
    here, there = tmp_path / "here", tmp_path / "there"
    for folder in (here, there):
        folder.mkdir()
        (folder / name).touch(mode=0o755)
    monkeypatch.chdir(here)
    monkeypatch.delenv("UV", raising=False)
    monkeypatch.setenv("PATH", os.pathsep.join([".", str(there)]))
    assert extras.uv_program() == str(there / name)
    monkeypatch.setenv("PATH", ".")
    with pytest.raises(FileNotFoundError):
        extras.uv_program()


def test_masking_spares_ordinary_settings_and_reads_a_slash_in_a_password(monkeypatch) -> None:
    monkeypatch.setenv("TOKENIZERS_PARALLELISM", "false")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_abcdef")
    monkeypatch.setenv("HTTPS_PROXY", "http://jean:pa/ssw0rd@proxy.local:8080")
    text = extras.safe_output("offline=false ghp_abcdef http://jean:pa/ssw0rd@proxy.local:8080")
    assert text == "offline=false *** http://***@proxy.local:8080"
