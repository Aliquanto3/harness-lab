"""Story 13 (CAP-5): the brick's « Installer » (the `guardrails` extra, a real `uv sync`) and
Prompt Guard 2's own install (a Hugging Face token, then its ONNX download). No real
subprocess, no real download, no real file written under the user's data dir: `subprocess.run`
and the manager's classifier are faked; `config.write_hf_token` is monkeypatched."""

from __future__ import annotations

import subprocess
import time

import pytest
from fake_engine import FakeEngine, booted_session

from harness_lab.guardrails.manager import GuardrailsManager
from harness_lab.session.app_session import AppSession, SendRefused
from harness_lab.trace.journal import get_journal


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


def test_install_guardrails_extra_refused_when_already_installed() -> None:
    session = _session()
    session._guardrails_missing = None
    with pytest.raises(SendRefused):
        session.install_guardrails_extra()


def test_install_guardrails_extra_activates_the_brick_live_on_success(monkeypatch) -> None:
    session = _session()
    session._guardrails_missing = "non installés"
    monkeypatch.setattr(
        "harness_lab.session.app_session.subprocess.run",
        lambda *a, **k: subprocess.CompletedProcess(a[0] if a else [], 0, "", ""),
    )
    monkeypatch.setattr(
        "harness_lab.session.app_session.guardrails_availability.missing_fr", lambda: None
    )
    mark = get_journal().last_seq()

    reason = session.install_guardrails_extra()
    assert "install" in reason.lower() or "Install" in reason
    wait_idle(session)

    assert session._guardrails_missing is None
    kinds = [e.kind for e in get_journal().events_since(mark)]
    assert "harness_error" not in kinds
    effects = [e.payload for e in get_journal().events_since(mark) if e.kind == "effect_applied"]
    assert any(e["effect"] == "guardrails_extra_installed" for e in effects)


def test_install_guardrails_extra_failure_keeps_not_installed(monkeypatch) -> None:
    session = _session()
    session._guardrails_missing = "non installés"
    monkeypatch.setattr(
        "harness_lab.session.app_session.subprocess.run",
        lambda *a, **k: subprocess.CompletedProcess(a[0] if a else [], 1, "", "proxy refused"),
    )
    mark = get_journal().last_seq()

    session.install_guardrails_extra()
    wait_idle(session)

    assert session._guardrails_missing is not None  # unchanged: still "non installés"
    kinds = [e.kind for e in get_journal().events_since(mark)]
    assert "harness_error" in kinds


def test_install_prompt_guard_refused_without_token() -> None:
    session = _session()
    session._guardrails_missing = None
    with pytest.raises(SendRefused):
        session.install_prompt_guard("   ")


def test_install_prompt_guard_refused_when_extra_missing() -> None:
    session = _session()
    session._guardrails_missing = "non installés"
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


def test_uv_sync_offers_no_stop_and_targets_this_environment(monkeypatch) -> None:
    import sys
    import threading

    session = _session()
    session._guardrails_missing = "non installés"
    release = threading.Event()
    calls: list = []

    def fake_run(args, **kw):
        calls.append((args, kw))
        release.wait(5)
        return subprocess.CompletedProcess(args, 1, "", "proxy refused")

    monkeypatch.setattr("harness_lab.session.app_session.subprocess.run", fake_run)
    mark = get_journal().last_seq()
    session.install_guardrails_extra()
    states = [e.payload for e in get_journal().events_since(mark) if e.kind == "session_state"]
    assert states[-1]["state"] == "download" and states[-1]["stoppable"] is False
    assert session.stop() is False  # nothing to interrupt: `uv sync` runs to its end
    release.set()
    wait_idle(session)
    [(args, kw)] = calls
    assert args[1:] == ["sync", "--extra", "guardrails", "--inexact", "--no-install-project"]
    assert kw["env"]["UV_PROJECT_ENVIRONMENT"] == sys.prefix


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
    model = session.cfg.guardrail_model("toxicity")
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
        errors = [e for e in get_journal().events_since(mark) if e.kind == "harness_error"]
        assert [(e.brick, e.component) for e in errors] == [("guardrails", "guardrails.toxicity")]
        assert "classifieur de toxicité" in errors[0].payload["message_text"]
        assert _toxicity_rows(mark)[-1]["download"]["target"] == f"guardrail:{TOX_ID}"
    finally:
        session.close()


def test_toxicity_card_is_the_usual_switch_once_its_files_are_there(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("harness_lab.config.models_dir", lambda: tmp_path)
    session = _declared_session()
    for entry in session.cfg.guardrail_model("toxicity").files:
        path = tmp_path / entry.path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * entry.size)
    card = _toxicity_card(session)
    assert "download" not in card
    assert [m["id"] for m in card["modes"]] == ["block", "flag", "off"]
