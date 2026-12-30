from __future__ import annotations

import json
import subprocess
import threading
from pathlib import Path

import pytest
from fake_engine import FakeEngine
from pydantic import SecretStr, ValidationError
from starlette.testclient import TestClient

from harness_lab import config
from harness_lab.messages import render
from harness_lab.models import catalog, discovery, probe
from harness_lab.session import diagnostic as diagnostic_module
from harness_lab.session.app_session import AppSession
from harness_lab.session.diagnostic import DiagnosticSession
from harness_lab.trace.catalog import PAYLOAD_MODELS
from harness_lab.trace.journal import get_journal
from harness_lab.web import app as app_module
from harness_lab.web.app import create_app


def _client(app):
    # TrustedHostMiddleware only allows the app's own host:port; point the
    # test client's Host header there instead of starlette's default "testserver".
    return TestClient(app, base_url="http://127.0.0.1:8420")


def _build(monkeypatch, tmp_path, *, models=(), saved=None, app_session=None):
    """`models`: GGUF file names created in the models dir; `saved`: the stored choice."""
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path / "data"))
    if models:
        config.models_dir().mkdir(parents=True)
    for name in models:
        (config.models_dir() / name).write_bytes(b"placeholder")
    if saved:
        config.save_setting("selected_model", str(config.models_dir() / saved))
    # Isolate discovery from whatever Ollama/LM Studio/HF cache happens to be
    # installed on the machine running the tests: this story's diagnostic
    # tests must be deterministic regardless of the dev's local setup.
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path / "no-ollama"))
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "no-hf-cache"))
    monkeypatch.setattr(discovery, "_lm_studio_dirs", lambda: [tmp_path / "no-lmstudio"])
    monkeypatch.setattr(discovery, "_server_candidates", lambda cfg: [])

    cfg = config.load_config()
    session = DiagnosticSession(cfg, port=8420)
    # Keep these tests offline and process-free: story 1's network probe and
    # the subprocess GGUF probe are covered separately (test_net_guard.py,
    # test_probe.py); this file checks the diagnostic session/API wiring.
    monkeypatch.setattr(session, "check_network", lambda: None)
    monkeypatch.setattr(session, "_probe_candidate", lambda candidate, cancel=None: None)
    app = create_app(session, port=8420, version="test", app_session=app_session)
    return session, app


def test_health_endpoint(monkeypatch, tmp_path):
    _, app = _build(monkeypatch, tmp_path)
    response = _client(app).get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok" and body["version"] == "test"
    assert body["root"] == str(config.repo_root())
    assert body["commit"] is None or (isinstance(body["commit"], str) and body["commit"])
    if (config.repo_root() / ".git").exists():
        expected = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=config.repo_root(),
            capture_output=True,
            text=True,
            check=False,
        )
        if expected.returncode == 0:
            assert body["commit"] == expected.stdout.strip()


def test_the_commit_is_read_once_when_the_app_is_built(monkeypatch, tmp_path):
    calls = []

    def git_commit(root):
        calls.append(root)
        return "abc1234"

    monkeypatch.setattr(app_module, "_git_commit", git_commit)
    _, app = _build(monkeypatch, tmp_path)
    client = _client(app)

    assert [client.get("/api/health").json()["commit"] for _ in range(3)] == ["abc1234"] * 3
    assert calls == [config.repo_root()]


@pytest.mark.parametrize(
    "failure",
    [
        FileNotFoundError("git"),
        subprocess.TimeoutExpired(["git"], 2),
        subprocess.CompletedProcess(["git"], 128, "", "fatal: not a git repository"),
        subprocess.CompletedProcess(["git"], 0, "  \n", ""),
    ],
)
def test_a_failing_git_gives_no_commit(monkeypatch, tmp_path, failure):
    def run(*args, **kwargs):
        if isinstance(failure, BaseException):
            raise failure
        return failure

    (tmp_path / ".git").mkdir()
    monkeypatch.setattr(app_module.subprocess, "run", run)

    assert app_module._git_commit(tmp_path) is None


def test_a_folder_without_git_gives_no_commit_without_calling_git(monkeypatch, tmp_path):
    monkeypatch.setattr(app_module.subprocess, "run", lambda *a, **k: pytest.fail("git called"))

    assert app_module._git_commit(tmp_path) is None


def test_no_model_found_blocks_diagnostic(monkeypatch, tmp_path):
    session, app = _build(monkeypatch, tmp_path)

    result = session.check_model()
    assert result.ready is False
    assert result.blocking_checks == ["model"]

    body = _client(app).get("/api/diagnostic").json()
    assert body["ready"] is False
    assert body["blocking_checks"] == ["model"]

    events = get_journal().all_events()
    model_checks = [
        e for e in events if e.kind == "diagnostic_check" and e.payload["check"] == "model"
    ]
    assert model_checks[-1].payload["status"] == "fail"
    assert model_checks[-1].payload["blocking"] is True


def test_diagnostic_gives_the_journal_tip_for_the_page_replay(monkeypatch, tmp_path):
    """The page treats the stream's events up to this `seq` as history (no side effects)."""
    session, app = _build(monkeypatch, tmp_path)
    session.check_model()

    body = _client(app).get("/api/diagnostic").json()

    assert body["seq"] == get_journal().last_seq() > 0


def test_model_in_models_dir_passes_without_blocking(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path)
    models_dir = config.models_dir()
    models_dir.mkdir(parents=True)
    (models_dir / "demo.gguf").write_bytes(b"placeholder")

    result = session.check_model()
    assert result.ready is True
    assert result.blocking_checks == []


def test_select_model_intention_rechecks_the_given_path(monkeypatch, tmp_path):
    session, app = _build(monkeypatch, tmp_path)
    model_file = tmp_path / "picked.gguf"
    model_file.write_bytes(b"placeholder")

    response = _client(app).post(
        "/api/intentions/select_model",
        json={"path": str(model_file)},
        headers={"Origin": "http://127.0.0.1:8420"},
    )
    assert response.status_code == 200
    assert response.json()["ready"] is True
    assert session.selected_model_path == str(model_file)


def test_select_model_wrong_origin_is_refused(monkeypatch, tmp_path):
    _, app = _build(monkeypatch, tmp_path)
    response = _client(app).post(
        "/api/intentions/select_model",
        json={"path": "irrelevant.gguf"},
        headers={"Origin": "http://evil.test"},
    )
    assert response.status_code == 403


def test_select_model_missing_origin_is_refused(monkeypatch, tmp_path):
    _, app = _build(monkeypatch, tmp_path)
    response = _client(app).post(
        "/api/intentions/select_model",
        json={"path": "irrelevant.gguf"},
    )
    assert response.status_code == 403


def test_select_model_wrong_content_type_is_rejected(monkeypatch, tmp_path):
    _, app = _build(monkeypatch, tmp_path)
    response = _client(app).post(
        "/api/intentions/select_model",
        content="not json",
        headers={
            "Origin": "http://127.0.0.1:8420",
            "Content-Type": "text/plain",
        },
    )
    assert response.status_code == 415


def test_probe_failure_marks_candidate_incompatible_and_stays_blocking(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path)
    # _build() stubs _probe_candidate to a no-op; restore the real, bound method.
    monkeypatch.setattr(
        session, "_probe_candidate", DiagnosticSession._probe_candidate.__get__(session)
    )
    models_dir = config.models_dir()
    models_dir.mkdir(parents=True)
    (models_dir / "bad.gguf").write_bytes(b"not a real gguf")

    class _FakeCompletedProcess:
        stdout = '{"ok": false, "path": "bad.gguf", "reason": "Fichier corrompu."}'

    monkeypatch.setattr(diagnostic_module, "_run_probe", lambda *a, **k: _FakeCompletedProcess())

    before = get_journal().last_seq()
    result = session.check_model()

    assert result.ready is False
    assert result.blocking_checks == ["model"]
    errors = [e for e in get_journal().events_since(before) if e.kind == "harness_error"]
    # The journal is process-wide: an earlier test's background load may log its own error here.
    assert any("Fichier corrompu." in e.payload["cause"] for e in errors), errors


def test_probe_subprocess_crash_marks_candidate_incompatible(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path)
    monkeypatch.setattr(
        session, "_probe_candidate", DiagnosticSession._probe_candidate.__get__(session)
    )
    models_dir = config.models_dir()
    models_dir.mkdir(parents=True)
    (models_dir / "bad.gguf").write_bytes(b"not a real gguf")

    def _raise(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="probe", timeout=1)

    monkeypatch.setattr(diagnostic_module, "_run_probe", _raise)

    result = session.check_model()

    assert result.ready is False
    assert result.blocking_checks == ["model"]


def test_probe_failure_is_remembered_and_not_reprobed(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("bad.gguf",))
    monkeypatch.setattr(
        session, "_probe_candidate", DiagnosticSession._probe_candidate.__get__(session)
    )
    runs = []

    class _FakeCompletedProcess:
        stdout = '{"ok": false, "path": "bad.gguf", "reason": "Fichier corrompu."}'

    def _run(*args, **kwargs):
        runs.append(args)
        return _FakeCompletedProcess()

    monkeypatch.setattr(diagnostic_module, "_run_probe", _run)

    session.check_model()
    result = session.check_model()  # next launch: same file, same size and date

    assert len(runs) == 1
    assert result.candidates[0].status == "incompatible"
    assert result.candidates[0].reason == "Fichier corrompu."


def test_native_crash_is_remembered_python_error_is_not(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("crash.gguf",))
    monkeypatch.setattr(
        session, "_probe_candidate", DiagnosticSession._probe_candidate.__get__(session)
    )
    path = str(config.models_dir() / "crash.gguf")

    class _Died:
        stdout = ""
        returncode = 1  # Python error in the child: environment, not the file

    monkeypatch.setattr(diagnostic_module, "_run_probe", lambda *a, **k: _Died())
    session.check_model()
    assert "failed_probes" not in config.read_settings()

    _Died.returncode = 3221225477  # Windows access violation while loading
    session.check_model()
    assert path in config.read_settings()["failed_probes"]


def test_explicit_choice_of_a_remembered_failure_is_not_reprobed(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("bad.gguf",))
    path = str(config.models_dir() / "bad.gguf")
    probe.record_failure(path, "Fichier corrompu.")

    result = session.select_model(path)

    assert result.saved is False
    assert "Fichier corrompu." in result.message_text


def test_probe_timeout_is_not_remembered(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("slow.gguf",))
    monkeypatch.setattr(
        session, "_probe_candidate", DiagnosticSession._probe_candidate.__get__(session)
    )

    def _raise(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="probe", timeout=1)

    monkeypatch.setattr(diagnostic_module, "_run_probe", _raise)
    session.check_model()

    assert "failed_probes" not in config.read_settings()


def test_network_unreachable_warns_without_blocking(monkeypatch, tmp_path):
    # The session-wide guard fixture (conftest.py) allows only loopback hosts,
    # so this real check_network() call is refused by the guard exactly like
    # an unreachable host would be (AD-16: never an unhandled exception).
    session, _ = _build(monkeypatch, tmp_path)

    before = get_journal().last_seq()
    DiagnosticSession.check_network(session)  # _build() stubs the instance's check_network

    events = [
        e
        for e in get_journal().events_since(before)
        if e.kind == "diagnostic_check" and e.payload["check"] == "network"
    ]
    assert events[-1].payload["status"] == "warn"
    assert events[-1].payload["blocking"] is False


def test_full_run_emits_all_checks(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path)
    models_dir = config.models_dir()
    models_dir.mkdir(parents=True)
    (models_dir / "demo.gguf").write_bytes(b"placeholder")

    before = get_journal().last_seq()
    result = session.run()
    assert result.ready is True

    kinds_checked = {
        e.payload["check"]
        for e in get_journal().events_since(before)
        if e.kind == "diagnostic_check"
    }
    assert kinds_checked == {"memory", "model", "port"}


# ---------- story 3 (corrections 2026-09-30): the model search's progress ----------


def _progress(before: int) -> list[tuple[int, int]]:
    return [
        (e.payload["done"], e.payload["total"])
        for e in get_journal().events_since(before)
        if e.kind == "diagnostic_progress"
    ]


def test_discovery_emits_its_progress_zero_first_then_once_per_probe(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf", "c.gguf"))
    probed = []
    monkeypatch.setattr(
        session, "_probe_candidate", lambda candidate, cancel=None: probed.append(candidate.name)
    )

    before = get_journal().last_seq()
    session.check_model()

    assert len(probed) == 3
    assert _progress(before) == [(0, 3), (1, 3), (2, 3), (3, 3)]


def test_discovery_counts_only_the_probes_it_needs(monkeypatch, tmp_path):
    """A file already in the probe cache costs nothing: it is not in `total`."""
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"))
    calls = _fake_probe_ok(monkeypatch, session)
    session.check_model()  # both probed, then cached
    assert len(calls) == 2
    (config.models_dir() / "c.gguf").write_bytes(b"placeholder")

    before = get_journal().last_seq()
    session.check_model()

    assert calls[2:] == [str(config.models_dir() / "c.gguf")]
    assert _progress(before) == [(0, 1), (1, 1)]


def test_discovery_with_everything_cached_emits_a_single_zero_progress(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf",))
    _fake_probe_ok(monkeypatch, session)
    session.check_model()

    before = get_journal().last_seq()
    session.check_model()

    assert _progress(before) == [(0, 0)]


def test_ollama_tags_sharing_one_blob_are_probed_once(monkeypatch, tmp_path):
    """Review of story 3: the probes run after the loop, so a blob listed under two tags
    must still cost one probe, and both tags take its outcome."""
    session, _ = _build(monkeypatch, tmp_path)
    blob = _ollama_blob(tmp_path, "9b", "latest")
    calls = _fake_probe_ok(monkeypatch, session)

    before = get_journal().last_seq()
    result = session.check_model()

    assert calls == [str(blob)]
    assert _progress(before) == [(0, 1), (1, 1)]
    assert {c.architecture for c in result.candidates if c.path == str(blob)} == {"qwen35"}


def test_choosing_a_file_after_the_search_emits_no_progress(monkeypatch, tmp_path):
    """The progress is the launch search's: a later choice (`select_model`) is silent."""
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"))
    _fake_probe_ok(monkeypatch, session)
    session.check_model()

    before = get_journal().last_seq()
    session.select_model(str(config.models_dir() / "b.gguf"))

    assert _progress(before) == []


def test_diagnostic_progress_payload_is_validated_by_the_catalog():
    model = PAYLOAD_MODELS["diagnostic_progress"]
    assert model.model_validate({"done": 0, "total": 0}).model_dump() == {"done": 0, "total": 0}
    for bad in ({"done": -1, "total": 3}, {"done": 1}, {"done": 1, "total": -2}):
        with pytest.raises(ValidationError):
            model.model_validate(bad)


def test_diagnostic_says_searching_and_progress_until_the_model_check(monkeypatch, tmp_path):
    session, app = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"))
    client = _client(app)
    seen = []

    def probe_and_look(candidate, cancel=None):
        body = client.get("/api/diagnostic").json()
        seen.append((body["searching"], body["progress"], body["candidates"]))

    monkeypatch.setattr(session, "_probe_candidate", probe_and_look)
    get_journal().emit("diagnostic_progress", {"done": 7, "total": 9})  # an older search
    body = client.get("/api/diagnostic").json()
    assert body["searching"] is True
    assert body["progress"] == {"done": 7, "total": 9}  # the journal's last, whatever it is

    session.check_model()

    assert seen == [
        (True, {"done": 0, "total": 2}, []),
        (True, {"done": 1, "total": 2}, []),
    ]
    body = client.get("/api/diagnostic").json()
    assert body["searching"] is False and body["progress"] is None
    assert len(body["candidates"]) == 2


def test_diagnostic_before_any_progress_searches_without_a_count(monkeypatch, tmp_path):
    _, app = _build(monkeypatch, tmp_path)
    monkeypatch.setattr(get_journal(), "all_events", lambda: [])

    body = _client(app).get("/api/diagnostic").json()

    assert body["searching"] is True and body["progress"] is None
    assert body["candidates"] == []


# ---------- story 1b: model choice at the diagnostic ----------


def _recording_app_session(received):
    def factory(path, n_ctx):
        received.append(path)
        return FakeEngine()

    return AppSession(config.load_config(), engine_factory=factory)


def _select(app, path):
    return (
        _client(app)
        .post(
            "/api/intentions/select_model",
            json={"path": str(path)},
            headers={"Origin": "http://127.0.0.1:8420"},
        )
        .json()
    )


def _last_model_check(before):
    checks = [
        e.payload
        for e in get_journal().events_since(before)
        if e.kind == "diagnostic_check" and e.payload["check"] == "model"
    ]
    return checks[-1]


def _fake_probe_ok(monkeypatch, session, architecture="qwen35"):
    """Restore the real `_probe_candidate`, with a child process that always succeeds."""
    monkeypatch.setattr(
        session, "_probe_candidate", DiagnosticSession._probe_candidate.__get__(session)
    )
    calls = []

    def _run(cmd, **kwargs):
        path = cmd[-1]
        calls.append(path)
        stat = Path(path).stat()

        class _Done:
            stdout = probe.ProbeResult(
                ok=True,
                path=path,
                architecture=architecture,
                size_bytes=stat.st_size,
                mtime=stat.st_mtime,
            ).model_dump_json()

        return _Done()

    monkeypatch.setattr(diagnostic_module, "_run_probe", _run)
    return calls


def test_saved_choice_is_loaded_at_startup(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"), saved="b.gguf")

    result = session.check_model()

    assert result.ready is True
    assert result.model_path == str(config.models_dir() / "b.gguf")


def test_saved_choice_gone_warns_then_applies_startup_rule(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"), saved="gone.gguf")
    before = get_journal().last_seq()

    result = session.check_model()

    assert result.model_path is None and result.blocking_checks == ["model"]
    check = _last_model_check(before)
    assert "gone.gguf" in check["message_text"]
    assert "Plusieurs modèles trouvés" in check["message_text"]


def test_saved_choice_gone_with_single_file_loads_it_with_warning(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf",), saved="gone.gguf")
    before = get_journal().last_seq()

    result = session.check_model()

    assert result.model_path == str(config.models_dir() / "a.gguf")
    check = _last_model_check(before)
    assert check["status"] == "warn" and "gone.gguf" in check["message_text"]


def test_single_candidate_is_loaded_at_startup(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf",))

    result = session.check_model()

    assert result.ready is True
    assert result.model_path == str(config.models_dir() / "a.gguf")


def test_default_model_wins_without_a_saved_choice_and_is_not_saved(monkeypatch, tmp_path):
    session, _ = _build(
        monkeypatch, tmp_path, models=("MiniCPM5-2B-Q4_K_M.gguf", "qwen3.5-2b-q4_k_m.gguf")
    )

    result = session.check_model()

    assert result.ready is True
    assert result.model_path == str(config.models_dir() / "qwen3.5-2b-q4_k_m.gguf")
    assert session.selected_model_path is None


def test_saved_minicpm_is_kept_next_to_the_default_model(monkeypatch, tmp_path):
    session, _ = _build(
        monkeypatch,
        tmp_path,
        models=("MiniCPM5-2B-Q4_K_M.gguf", config.DEFAULT_MODEL_FILE),
        saved="MiniCPM5-2B-Q4_K_M.gguf",
    )

    result = session.check_model()

    assert result.model_path == str(config.models_dir() / "MiniCPM5-2B-Q4_K_M.gguf")


def test_several_candidates_block_until_a_choice(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"))
    before = get_journal().last_seq()

    result = session.check_model()

    assert result.ready is False and result.model_path is None
    assert result.blocking_checks == ["model"]
    check = _last_model_check(before)
    assert check["status"] == "warn" and check["blocking"] is True
    assert check["message_text"] == "Plusieurs modèles trouvés : choisissez-en un."


def test_choose_before_load_saves_and_loads_exactly_that_file(monkeypatch, tmp_path):
    received = []
    session, app = _build(
        monkeypatch,
        tmp_path,
        models=("a.gguf", "b.gguf"),
        app_session=_recording_app_session(received),
    )
    session.check_model()  # blocked: several candidates
    chosen = config.models_dir() / "b.gguf"

    body = _select(app, chosen)
    app.state.app_session.join()

    assert body["ready"] is True and body["saved"] is True and body["switching"] is True
    assert received == [str(chosen)]
    assert config.read_settings()["selected_model"] == {"kind": "file", "ref": str(chosen)}
    assert _client(app).get("/api/diagnostic").json()["ready"] is True  # "Ouvrir HarnessLab"

    # Relaunch: the saved choice is loaded with no further action.
    relaunched = DiagnosticSession(config.load_config(), port=8420)
    monkeypatch.setattr(relaunched, "_probe_candidate", lambda candidate, cancel=None: None)
    assert relaunched.check_model().model_path == str(chosen)


def test_typed_path_outside_locations_is_probed_saved_and_loaded(monkeypatch, tmp_path):
    received = []
    session, app = _build(
        monkeypatch,
        tmp_path,
        models=("a.gguf", "b.gguf"),
        app_session=_recording_app_session(received),
    )
    probed = _fake_probe_ok(monkeypatch, session)
    elsewhere = tmp_path / "elsewhere" / "picked.gguf"
    elsewhere.parent.mkdir()
    elsewhere.write_bytes(b"placeholder")

    body = _select(app, elsewhere)
    app.state.app_session.join()

    assert probed == [str(elsewhere)]  # only the chosen file, never the other candidates
    assert body["saved"] is True and received == [str(elsewhere)]
    assert config.read_settings()["selected_model"] == {"kind": "file", "ref": str(elsewhere)}
    listed = _client(app).get("/api/diagnostic").json()
    picked = next(c for c in listed["candidates"] if c["path"] == str(elsewhere))
    assert picked["name"] == "picked.gguf" and picked["architecture"] == "qwen35"
    assert listed["selected_model"] == str(elsewhere)


def test_invalid_path_is_neither_saved_nor_loaded(monkeypatch, tmp_path):
    received = []
    session, app = _build(
        monkeypatch,
        tmp_path,
        models=("a.gguf", "b.gguf"),
        app_session=_recording_app_session(received),
    )
    session.check_model()

    missing = _select(app, tmp_path / "missing.gguf")

    monkeypatch.setattr(
        session, "_probe_candidate", DiagnosticSession._probe_candidate.__get__(session)
    )

    class _Refused:
        stdout = '{"ok": false, "path": "bad.gguf", "reason": "Architecture inconnue."}'

    monkeypatch.setattr(diagnostic_module, "_run_probe", lambda *a, **k: _Refused())
    bad = tmp_path / "bad.gguf"
    bad.write_bytes(b"not a gguf")
    incompatible = _select(app, bad)
    app.state.app_session.join()

    assert "Fichier introuvable" in missing["message_text"]
    assert "Architecture inconnue." in incompatible["message_text"]
    for body in (missing, incompatible):
        assert body["saved"] is False and body["ready"] is False
    assert received == []  # no other candidate loaded instead
    assert "selected_model" not in config.read_settings()


def test_choice_after_load_is_a_hot_switch(monkeypatch, tmp_path):
    """Story 17 (CAP-34): no relaunch; the new file is probed by the application session
    once the loaded model is released, then loaded and saved."""
    received = []
    session, app = _build(
        monkeypatch, tmp_path, models=("a.gguf",), app_session=_recording_app_session(received)
    )
    first = session.check_model()
    assert first.model_path  # handed out at startup (cli.py boots it)
    session.hand_to(app.state.app_session, first, launch=True)
    app.state.app_session.join()
    probed = _fake_probe_ok(monkeypatch, session)
    other = tmp_path / "other.gguf"
    other.write_bytes(b"placeholder")

    body = _select(app, other)
    app.state.app_session.join()

    assert body["switching"] is True and body["message_text"] == "Chargement de other…"
    assert "Choix enregistré" not in body["message_text"] and "next_launch" not in body
    assert received == [first.model_path, str(other)] and probed == [str(other)]
    assert config.read_settings()["selected_model"] == {"kind": "file", "ref": str(other)}
    diagnostic = _client(app).get("/api/diagnostic").json()
    assert "next_launch_text" not in diagnostic
    assert diagnostic["loaded_model"] == diagnostic["selected_model"] == str(other)
    listed = next(c for c in diagnostic["candidates"] if c["path"] == str(other))
    assert listed["architecture"] == "qwen35"


def test_settings_write_failure_is_traced_and_model_still_loads(monkeypatch, tmp_path):
    received = []
    session, app = _build(
        monkeypatch,
        tmp_path,
        models=("a.gguf", "b.gguf"),
        app_session=_recording_app_session(received),
    )
    session.check_model()

    def _refuse(key, value):
        raise PermissionError("settings.json en lecture seule")

    monkeypatch.setattr(config, "save_setting", _refuse)
    before = get_journal().last_seq()
    chosen = config.models_dir() / "a.gguf"

    body = _select(app, chosen)
    app.state.app_session.join()

    assert body["ready"] is True and received == [str(chosen)]
    assert body["saved"] is False and "pas pu être mémorisé" in body["message_text"]
    errors = [e for e in get_journal().events_since(before) if e.kind == "harness_error"]
    assert any("lecture seule" in e.payload["cause"] for e in errors)


def _ollama_blob(tmp_path, *tags):
    """One Ollama blob, listed under `library/qwen3.5/<tag>` for each tag."""
    ollama = tmp_path / "no-ollama"  # the OLLAMA_MODELS root set by _build
    manifest_dir = ollama / "manifests" / "registry.ollama.ai" / "library" / "qwen3.5"
    manifest_dir.mkdir(parents=True)
    (ollama / "blobs").mkdir()
    blob = ollama / "blobs" / "sha256-aaaa"
    blob.write_bytes(b"fake gguf bytes")
    layer = {"mediaType": "application/vnd.ollama.image.model", "digest": "sha256:aaaa"}
    for tag in tags:
        (manifest_dir / tag).write_text(json.dumps({"layers": [layer]}), encoding="utf-8")
    return blob


def test_ollama_candidate_named_from_manifest_with_cached_architecture(monkeypatch, tmp_path):
    session, app = _build(monkeypatch, tmp_path)
    blob = _ollama_blob(tmp_path, "9b")
    stat = blob.stat()
    probe.record_success(
        probe.ProbeResult(
            ok=True,
            path=str(blob),
            architecture="qwen35",
            size_bytes=stat.st_size,
            mtime=stat.st_mtime,
            rss_bytes=1,  # lot E: a complete entry of the current probe, never probed again
            probe_version=probe.PROBE_VERSION,
            probe_window=4096,
            rss_eval_tokens=512,
        )
    )

    session.check_model()
    listed = _client(app).get("/api/diagnostic").json()["candidates"]

    assert [(c["name"], c["architecture"], c["status"]) for c in listed] == [
        ("qwen3.5:9b", "qwen35", "found")
    ]


def test_selected_ollama_blob_is_listed_once_under_its_name(monkeypatch, tmp_path):
    received = []
    session, app = _build(monkeypatch, tmp_path, app_session=_recording_app_session(received))
    blob = _ollama_blob(tmp_path, "9b")
    before = get_journal().last_seq()

    _select(app, blob)
    app.state.app_session.join()

    listed = _client(app).get("/api/diagnostic").json()
    assert [c["name"] for c in listed["candidates"] if c["path"] == str(blob)] == ["qwen3.5:9b"]
    assert listed["loaded_model"] == str(blob) and received == [str(blob)]
    assert "Modèle retenu : qwen3.5:9b" in _last_model_check(before)["message_text"]

    # Relaunch with the saved blob: still listed once.
    relaunched = DiagnosticSession(config.load_config(), port=8420)
    monkeypatch.setattr(relaunched, "_probe_candidate", lambda candidate, cancel=None: None)
    result = relaunched.check_model()
    assert result.model_path == str(blob)
    assert [c.path for c in result.candidates].count(str(blob)) == 1


def test_ollama_tags_sharing_one_blob_count_as_one_file(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path)
    blob = _ollama_blob(tmp_path, "9b", "latest")

    result = session.check_model()

    assert result.ready is True and result.model_path == str(blob)


def test_served_models_only_block_until_one_is_chosen(monkeypatch, tmp_path):
    """Story 18: a served model is never chosen by default (Ollama would load it)."""
    session, _ = _build(monkeypatch, tmp_path)
    server = discovery.ModelCandidate(
        source="server",
        status="server",
        server_url="http://127.0.0.1:11434",
        name="qwen3:0.6b",
        engine="ollama",
        ref="ollama/qwen3:0.6b",
        provider="Ollama",
    )
    monkeypatch.setattr(discovery, "_server_candidates", lambda cfg: [server])
    before = get_journal().last_seq()

    result = session.check_model()

    assert result.ready is False and result.blocking_checks == ["model"]
    assert result.model_path is None and result.server is None
    check = _last_model_check(before)
    assert check["blocking"] is True and "choisissez un modèle servi" in check["message_text"]


def test_failed_load_lets_a_new_choice_load(monkeypatch, tmp_path):
    received = []

    def factory(path, n_ctx):
        received.append(path)
        if path.endswith("a.gguf"):
            raise RuntimeError("chargement impossible")
        return FakeEngine()

    app_session = AppSession(config.load_config(), engine_factory=factory)
    session, app = _build(
        monkeypatch, tmp_path, models=("a.gguf", "b.gguf"), app_session=app_session
    )
    session.check_model()
    first, second = config.models_dir() / "a.gguf", config.models_dir() / "b.gguf"

    _select(app, first)
    app_session.join()
    assert not app_session.model_loaded and app_session.state == "idle"

    body = _select(app, second)
    app_session.join()

    assert body["switching"] is True  # story 17: loaded without relaunch
    assert received == [str(first), str(second)] and app_session.model_loaded


def test_quoted_pasted_path_is_accepted(monkeypatch, tmp_path):
    received = []
    session, app = _build(
        monkeypatch,
        tmp_path,
        models=("a.gguf", "b.gguf"),
        app_session=_recording_app_session(received),
    )
    chosen = config.models_dir() / "b.gguf"

    body = _select(app, f'  "{chosen}" ')
    app.state.app_session.join()

    assert body["saved"] is True and received == [str(chosen)]
    assert config.read_settings()["selected_model"] == {"kind": "file", "ref": str(chosen)}


def test_two_models_and_no_choice_launch_on_the_diagnostic_page(monkeypatch, tmp_path):
    """Story 11b: a blocked launch opens `/diagnostic`, a ready one `/`."""
    from harness_lab.session.diagnostic import launch_page

    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"))

    assert launch_page(session.check_model()) == "/diagnostic"

    session, _ = _build(monkeypatch, tmp_path / "one", models=("a.gguf",))
    assert launch_page(session.check_model()) == "/"


def test_launch_fallback_loads_the_file(monkeypatch, tmp_path):
    """Story 11b: a saved cloud model without key falls back on the file at launch."""
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path / "data"))
    config.save_setting("selected_model", {"kind": "cloud", "ref": "groq"})
    received = []
    session, app = _build(
        monkeypatch, tmp_path, models=("a.gguf",), app_session=_recording_app_session(received)
    )

    result = session.check_model()
    session.hand_to(app.state.app_session, result, launch=True)
    app.state.app_session.join()

    assert result.model_path and session.selected_cloud == "groq"
    diagnostic = _client(app).get("/api/diagnostic").json()
    assert diagnostic["loaded_model"] == result.model_path and "next_launch_text" not in diagnostic


def test_old_or_incomplete_probe_entries_are_probed_again(monkeypatch, tmp_path):
    """Lot E (E2): at launch, only the saved file about to boot is measured again when its
    entry is an older probe's (no `probe_version = 2`) or incomplete, at the window; the
    others keep their entry until chosen (`AppSession._load` probes them after the
    release). A remembered failure of the current probe wins over an older success."""
    names = ("old.gguf", "incomplete.gguf", "complete.gguf")
    session, _ = _build(monkeypatch, tmp_path, models=names)
    complete = {"rss_bytes": 1, "probe_version": probe.PROBE_VERSION, "probe_window": 4096}
    for name, fields in zip(
        names,
        (
            {"rss_bytes": 1, "kv_bytes_per_token": 128},  # story 17: no version
            {"probe_version": probe.PROBE_VERSION},  # no measure
            {**complete, "rss_eval_tokens": 512},
        ),
        strict=True,
    ):
        path = config.models_dir() / name
        stat = path.stat()
        probe.record_success(
            probe.ProbeResult(
                ok=True,
                path=str(path),
                architecture="qwen35",
                size_bytes=stat.st_size,
                mtime=stat.st_mtime,
                **fields,
            )
        )
    assert [probe.measured(str(config.models_dir() / n)) for n in names] == [False, False, True]
    windows = []
    calls = _fake_probe_ok(monkeypatch, session)
    real_run = diagnostic_module._run_probe

    def run(cmd, **kwargs):  # noqa: ANN001, ANN202
        windows.append(cmd[cmd.index("--window") + 1])
        return real_run(cmd, **kwargs)

    monkeypatch.setattr(diagnostic_module, "_run_probe", run)

    kept = session._discover(None)
    assert calls == [] and all(c.architecture == "qwen35" for c in kept)  # entries read

    session.selected_model_path = str(config.models_dir() / "old.gguf")
    assert session.check_model().model_path == session.selected_model_path
    assert [Path(c).name for c in calls] == ["old.gguf"]  # the saved one, about to boot
    assert windows == [str(session.cfg.context_window)]

    incomplete = str(config.models_dir() / "incomplete.gguf")
    monkeypatch.setattr(probe, "_llama_cpp_version", lambda: "0.3.35")
    probe.record_failure(incomplete, probe.incompatible_fr())  # its reprobe failed
    listed = session._discover(None, reprobe={incomplete})
    assert len(calls) == 1  # no endless reprobe
    failed = next(c for c in listed if c.path == incomplete)
    assert (failed.status, failed.reason) == ("incompatible", probe.incompatible_fr())


def test_the_search_warms_the_model_table_headers(monkeypatch, tmp_path):
    """R1: as soon as discovery lists the candidates, their headers are read in the
    background, not by the first `/api/diagnostic` after the search."""
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"))
    warmed = []
    monkeypatch.setattr(catalog, "warm_headers", lambda candidates: warmed.append(candidates))
    listed = session._discover(None)
    assert warmed == [listed] and len(listed) == 2


def test_transient_probe_failure_is_never_remembered(monkeypatch, tmp_path):
    """Lot E: a probe short of memory (or time) says nothing about the file."""
    import subprocess as sp

    session, _ = _build(monkeypatch, tmp_path, models=("m.gguf",))
    monkeypatch.setattr(
        session, "_probe_candidate", DiagnosticSession._probe_candidate.__get__(session)
    )
    monkeypatch.setattr(probe, "_llama_cpp_version", lambda: "0.3.35")
    path = str(config.models_dir() / "m.gguf")

    class _Done:
        returncode = 1
        stdout = probe.ProbeResult(
            ok=False, path=path, reason=probe.transient_fr(), detail="oom", transient=True
        ).model_dump_json()

    def timeout(cmd, **kwargs):  # noqa: ANN001, ANN202
        raise sp.TimeoutExpired(cmd, kwargs["timeout"])

    for run in (lambda cmd, **kw: _Done(), timeout):
        monkeypatch.setattr(diagnostic_module, "_run_probe", run)
        [candidate] = session._discover(None)
        assert (candidate.status, candidate.reason) == ("incompatible", probe.transient_fr())
        assert probe.failed_entry(path) is None
    assert diagnostic_module.PROBE_TIMEOUT_S == 300


def test_incompatible_probe_keeps_the_loader_message_as_the_cause(monkeypatch, tmp_path):
    """Lot E (E6): the reason in French, llama.cpp's own message as the technical detail."""
    session, _ = _build(monkeypatch, tmp_path, models=("bad.gguf",))
    monkeypatch.setattr(
        session, "_probe_candidate", DiagnosticSession._probe_candidate.__get__(session)
    )
    path = str(config.models_dir() / "bad.gguf")
    reason = probe.incompatible_fr()

    class _Done:
        returncode = 1
        stdout = probe.ProbeResult(
            ok=False, path=path, reason=reason, detail=f"Failed to load model from file: {path}"
        ).model_dump_json()

    monkeypatch.setattr(diagnostic_module, "_run_probe", lambda cmd, **kw: _Done())
    before = get_journal().last_seq()

    session.check_model()

    listed = next(c for c in session.last_result.candidates if c.path == path)
    assert (listed.status, listed.reason) == ("incompatible", reason)
    assert reason.startswith("llama-cpp-python") and "ne sait pas charger ce fichier" in reason
    # The journal is process-wide: an earlier test's background load may log its own error here.
    errors = [e.payload for e in get_journal().events_since(before) if e.kind == "harness_error"]
    error = next(e for e in errors if e.get("path") == path)
    assert error["message_text"] == f"Modèle incompatible : {reason}"
    assert error["cause"] == f"Failed to load model from file: {path}"
    # The page tells a file's probe failure from a workstation error by these two fields.
    assert (error["source"], error["path"]) == ("probe", path)


@pytest.mark.parametrize(
    ("language", "start"),
    [
        ("de", "Inkompatibles Modell: "),
        ("en", "Incompatible model: "),
        ("fr", "Modèle incompatible : "),
    ],
)
def test_the_probe_reason_of_the_journal_line_is_in_the_session_language(
    monkeypatch, tmp_path, language, start
):
    """N7: the journal line of a refused file keeps no French reason in a `de` or `en` session."""
    session, _ = _build(monkeypatch, tmp_path, models=("bad.gguf",))
    monkeypatch.setattr(
        session, "_probe_candidate", DiagnosticSession._probe_candidate.__get__(session)
    )
    session.language = lambda: language
    path = str(config.models_dir() / "bad.gguf")
    reason = probe.incompatible_fr("lfm3")

    class _Done:
        returncode = 1
        stdout = probe.ProbeResult(ok=False, path=path, reason=reason).model_dump_json()

    monkeypatch.setattr(diagnostic_module, "_run_probe", lambda cmd, **kw: _Done())
    before = get_journal().last_seq()

    session.check_model()

    errors = [e.payload for e in get_journal().events_since(before) if e.kind == "harness_error"]
    text = next(e for e in errors if e.get("path") == path)["message_text"]
    expected = render(probe.incompatible_fr("lfm3"), language)
    assert text == start + expected
    assert ("ne sait pas charger" in text) == (language == "fr")


@pytest.mark.parametrize("outcome", ["transient", "timeout", "garbage"])
def test_every_probe_failure_is_tagged_for_the_card(monkeypatch, tmp_path, outcome):
    """2026-12-18: whatever made the file « incompatible » (memory, time, an unreadable
    answer), its error carries `source: "probe"` and the path, so the Models page shows it on
    the card and never among the workstation checks."""
    session, _ = _build(monkeypatch, tmp_path, models=("bad.gguf",))
    monkeypatch.setattr(
        session, "_probe_candidate", DiagnosticSession._probe_candidate.__get__(session)
    )
    path = str(config.models_dir() / "bad.gguf")

    class _Done:
        returncode = 1
        stdout = (
            probe.ProbeResult(
                ok=False, path=path, reason=probe.transient_fr(), detail="oom", transient=True
            ).model_dump_json()
            if outcome == "transient"
            else "not json"
        )

    def run(cmd, **kwargs):  # noqa: ANN001, ANN202
        if outcome == "timeout":
            raise subprocess.TimeoutExpired(cmd, 1)
        return _Done()

    monkeypatch.setattr(diagnostic_module, "_run_probe", run)
    before = get_journal().last_seq()

    session.check_model()

    listed = next(c for c in session.last_result.candidates if c.path == path)
    assert listed.status == "incompatible"
    errors = [e.payload for e in get_journal().events_since(before) if e.kind == "harness_error"]
    mine = [e for e in errors if path in (e.get("message_text") or "") or e.get("path") == path]
    assert mine and all((e.get("source"), e.get("path")) == ("probe", path) for e in mine), mine


def _hf_gguf(monkeypatch, tmp_path, name="hf.gguf"):
    """A GGUF in the isolated Hugging Face cache of `_build` (read on demand only, CAP-4)."""
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path / "data"))
    hf_file = tmp_path / "no-hf-cache" / name
    hf_file.parent.mkdir(parents=True, exist_ok=True)
    hf_file.write_bytes(b"placeholder")
    return hf_file


def test_saved_hf_cache_model_still_boots_without_the_extended_search(monkeypatch, tmp_path):
    """CAP-4: a file saved from the Hugging Face cache is an explicit path, still read at
    launch although the cache itself is no longer searched."""
    hf_file = _hf_gguf(monkeypatch, tmp_path)
    config.save_setting("selected_model", str(hf_file))
    session, _ = _build(monkeypatch, tmp_path)

    result = session.check_model()

    assert result.ready is True and result.model_path == str(hf_file)
    assert [c.source for c in result.candidates if c.path == str(hf_file)] == ["explicit"]


def test_search_more_lists_hf_cache_without_probing_and_keeps_it(monkeypatch, tmp_path):
    """CAP-4: « Ajouter d'autres modèles… » lists the Hugging Face cache, probes nothing (a
    probe loads full weights; the chosen file is probed when chosen) and stays on."""
    hf_file = _hf_gguf(monkeypatch, tmp_path)
    session, app = _build(monkeypatch, tmp_path, models=("a.gguf",))
    probed = []
    monkeypatch.setattr(
        session, "_probe_candidate", lambda candidate, cancel=None: probed.append(candidate.path)
    )
    session.check_model()
    probed.clear()
    assert str(hf_file) not in {c.path for c in session.last_result.candidates}

    response = _client(app).post(
        "/api/intentions/search_more", json={}, headers={"Origin": "http://127.0.0.1:8420"}
    )

    assert response.status_code == 200
    assert str(hf_file) in {c["path"] for c in response.json()["candidates"]}
    assert probed == []
    assert session.last_result.ready is True  # what was ready stays ready
    other = session.select_model(str(config.models_dir() / "a.gguf"))
    assert str(hf_file) in {c.path for c in other.candidates if c.source == "hf_cache"}


# ---------- E2: a saved choice taken back at once, the search behind it ----------


def _measure(path: Path) -> None:
    """A complete entry of the current probe for `path` (`probe.measured`)."""
    stat = path.stat()
    probe.record_success(
        probe.ProbeResult(
            ok=True,
            path=str(path),
            architecture="qwen35",
            size_bytes=stat.st_size,
            mtime=stat.st_mtime,
            rss_bytes=1,
            kv_bytes_per_token=128,
            probe_version=probe.PROBE_VERSION,
            probe_window=4096,
            rss_eval_tokens=512,
        )
    )
    assert probe.measured(str(path))


def _saved_cloud(monkeypatch, tmp_path):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path / "data"))
    config.save_setting("selected_model", {"kind": "cloud", "ref": "groq"})
    config.write_api_key("groq", "api.groq.com", SecretStr("gsk_E2_0123456789_abcdefWXYZ"))


def _recorded(monkeypatch, session):
    """The order of probes (their file names) and network checks."""
    order = []

    def probe_ok(candidate, cancel=None):
        order.append(Path(candidate.path).name)
        candidate.architecture = "qwen35"

    monkeypatch.setattr(session, "_probe_candidate", probe_ok)
    monkeypatch.setattr(session, "check_network", lambda: order.append("network"))
    return order


def _checks(before: int) -> list[str]:
    return [
        e.payload["check"]
        for e in get_journal().events_since(before)
        if e.kind == "diagnostic_check"
    ]


def test_a_saved_cloud_model_is_handed_out_before_any_probe(monkeypatch, tmp_path):
    _saved_cloud(monkeypatch, tmp_path)
    session, app = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"))
    order = _recorded(monkeypatch, session)
    monkeypatch.setattr(
        discovery, "discover", lambda *a, **k: pytest.fail("no discovery for a cloud model")
    )
    before = get_journal().last_seq()

    result = session.run()

    assert order == []  # no probe, no network check before the model is handed out
    assert result.ready is True and result.blocking_checks == []
    assert result.cloud_model is not None and result.cloud_model.id == "groq"
    assert result.candidates == [] and session.handed_out and session.searching
    assert _checks(before) == ["memory", "port", "model"]
    body = _client(app).get("/api/diagnostic").json()
    assert body["searching"] is True and body["ready"] is True


def test_the_background_search_probes_publishes_then_checks_the_network(monkeypatch, tmp_path):
    _saved_cloud(monkeypatch, tmp_path)
    session, app = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"))
    order = _recorded(monkeypatch, session)
    result = session.run()
    before = get_journal().last_seq()

    session.finish_launch()

    assert order == ["a.gguf", "b.gguf", "network"]
    published = session.last_result
    assert published.ready is True and published.blocking_checks == []
    assert published.cloud_model is result.cloud_model and published.model_path is None
    assert sorted(Path(c.path).name for c in published.candidates) == ["a.gguf", "b.gguf"]
    assert {c.architecture for c in published.candidates} == {"qwen35"}
    assert session.searching is False
    assert _progress(before) == [(0, 2), (1, 2), (2, 2)]
    body = _client(app).get("/api/diagnostic").json()
    assert body["searching"] is False and body["progress"] is None
    assert len(body["candidates"]) == 2
    session.finish_launch()  # once only
    assert order == ["a.gguf", "b.gguf", "network"]


def test_the_background_search_without_probe_says_its_end(monkeypatch, tmp_path):
    _saved_cloud(monkeypatch, tmp_path)
    session, _ = _build(monkeypatch, tmp_path)
    order = _recorded(monkeypatch, session)
    session.run()
    before = get_journal().last_seq()

    session.finish_launch()

    assert order == ["network"] and _progress(before) == [(0, 0)]


def test_a_measured_saved_file_is_handed_out_without_probing_the_others(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"), saved="b.gguf")
    order = _recorded(monkeypatch, session)
    b = config.models_dir() / "b.gguf"
    _measure(b)
    before = get_journal().last_seq()

    result = session.run()

    assert order == [] and result.ready is True and result.model_path == str(b)
    assert _checks(before) == ["memory", "port", "model"] and session.searching
    session.finish_launch()
    assert order == ["a.gguf", "network"]
    assert session.last_result.model_path == str(b) and session.last_result.ready is True


@pytest.mark.parametrize("measured", [False, True])
def test_a_saved_file_to_probe_keeps_the_search_before_the_decision(
    monkeypatch, tmp_path, measured
):
    """E2: unmeasured, or with a remembered failure, the saved file needs the full search."""
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"), saved="b.gguf")
    order = _recorded(monkeypatch, session)
    b = config.models_dir() / "b.gguf"
    if measured:
        _measure(b)
        failed = {
            str(b): {
                "reason": "Fichier corrompu.",
                "size_bytes": b.stat().st_size,
                "mtime": b.stat().st_mtime,
                "llama_cpp_version": "1",
                "probe_version": probe.PROBE_VERSION,
            }
        }
        config.save_setting("failed_probes", failed)
        monkeypatch.setattr(probe, "_llama_cpp_version", lambda: "1")
        assert probe.failed_entry(str(b)) is not None
    before = get_journal().last_seq()

    result = session.run()

    assert order == (["a.gguf", "network"] if measured else ["a.gguf", "b.gguf", "network"])
    assert _checks(before) == ["memory", "port", "model"]  # network stubbed: no event
    assert session.searching is False and result.model_path == str(b)
    session.finish_launch()  # nothing left to do
    assert order.count("network") == 1


def test_without_saved_choice_the_launch_searches_first(monkeypatch, tmp_path):
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf",))
    order = _recorded(monkeypatch, session)

    result = session.run()

    assert order == ["a.gguf", "network"] and result.ready is True
    assert session.searching is False
    session.finish_launch()
    assert order == ["a.gguf", "network"]


def test_a_saved_served_model_is_taken_back_from_a_discovery_without_probe(monkeypatch, tmp_path):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path / "data"))
    config.save_setting("selected_model", {"kind": "server", "ref": "ollama/qwen3:1.7b"})
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf",))
    served = discovery.ModelCandidate(
        source="server",
        status="server",
        name="qwen3:1.7b",
        provider="ollama",
        server_url="http://127.0.0.1:11434",
        ref="ollama/qwen3:1.7b",
    )
    monkeypatch.setattr(discovery, "_server_candidates", lambda cfg: [served])
    order = _recorded(monkeypatch, session)

    result = session.run()

    assert order == [] and result.server is not None and result.server.ref == served.ref
    session.finish_launch()
    assert order == ["a.gguf", "network"] and session.last_result.server is result.server


def test_a_choice_during_the_background_search_does_not_wait_for_it(monkeypatch, tmp_path):
    _saved_cloud(monkeypatch, tmp_path)
    session, app = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"))
    b = config.models_dir() / "b.gguf"
    _measure(b)
    entered, release = threading.Event(), threading.Event()

    def blocked(candidate, cancel=None):
        entered.set()
        assert release.wait(10)

    monkeypatch.setattr(session, "_probe_candidate", blocked)
    session.run()
    worker = threading.Thread(target=session.finish_launch, daemon=True)
    worker.start()
    try:
        assert entered.wait(5)
        answers = []
        chooser = threading.Thread(
            target=lambda: answers.extend(
                [
                    session.select_model(str(b), hot=True),
                    session.select_cloud("groq", True, hot=True),
                ]
            ),
            daemon=True,
        )
        chooser.start()
        chooser.join(5)
        assert not chooser.is_alive(), "a choice waited for the background probes"
        file_answer, cloud_answer = answers
        assert file_answer.hot and file_answer.model_path == str(b)
        assert cloud_answer.hot and cloud_answer.cloud_model.id == "groq"
        assert _client(app).get("/api/diagnostic").json()["searching"] is True
    finally:
        release.set()
        worker.join(5)
    assert not worker.is_alive() and session.searching is False


def test_a_success_meanwhile_wins_over_the_background_failure(monkeypatch, tmp_path):
    """E2: the file probed twice (the background, a choice's own probe): the success wins."""
    _saved_cloud(monkeypatch, tmp_path)
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf",))
    a = config.models_dir() / "a.gguf"

    def crossed(candidate, cancel=None):
        _measure(a)  # the other probe of the same file succeeded meanwhile
        candidate.status, candidate.reason = "incompatible", "Mémoire insuffisante."

    monkeypatch.setattr(session, "_probe_candidate", crossed)
    session.run()
    session.finish_launch()

    [listed] = session.last_result.candidates
    assert (listed.status, listed.reason, listed.architecture) == ("found", None, "qwen35")


def test_a_failure_meanwhile_is_kept_over_the_background_listing(monkeypatch, tmp_path):
    _saved_cloud(monkeypatch, tmp_path)
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf",))
    a = str(config.models_dir() / "a.gguf")

    def failed_meanwhile(candidate, cancel=None):  # a hot switch's probe of it failed
        session.last_result.candidates.append(
            discovery.ModelCandidate(
                source="explicit", status="incompatible", path=a, name="a", reason="Corrompu."
            )
        )

    monkeypatch.setattr(session, "_probe_candidate", failed_meanwhile)
    session.run()
    session.finish_launch()

    [listed] = session.last_result.candidates
    assert (listed.status, listed.reason) == ("incompatible", "Corrompu.")


def test_a_background_error_keeps_the_model_and_checks_the_network(monkeypatch, tmp_path):
    """AD-16: traced, the thread lives, the handed-out model stays."""
    _saved_cloud(monkeypatch, tmp_path)
    session, _ = _build(monkeypatch, tmp_path, models=("a.gguf",))
    order = _recorded(monkeypatch, session)

    def broken(candidate, cancel=None):
        raise RuntimeError("boom")

    monkeypatch.setattr(session, "_probe_candidate", broken)
    result = session.run()
    before = get_journal().last_seq()

    session.finish_launch()

    assert order == ["network"] and session.searching is False
    assert session.last_result is result and result.ready and result.cloud_model is not None
    events = get_journal().events_since(before)
    assert any(e.kind == "harness_error" and "boom" in e.payload["cause"] for e in events)
    assert "model" not in _checks(before)
    assert _progress(before) == [(0, 1), (0, 0)]  # the end said: the page reads again


def test_a_transient_background_probe_leaves_the_file_found(monkeypatch, tmp_path):
    """E2 (review): beside the model just loaded, short of memory says nothing about the
    file: it stays « found », unprobed and unremembered, probed again when chosen."""
    _saved_cloud(monkeypatch, tmp_path)
    session, _ = _build(monkeypatch, tmp_path, models=("m.gguf",))
    monkeypatch.setattr(
        session, "_probe_candidate", DiagnosticSession._probe_candidate.__get__(session)
    )
    monkeypatch.setattr(session, "check_network", lambda: None)
    path = str(config.models_dir() / "m.gguf")

    class _Done:
        returncode = 1
        stdout = probe.ProbeResult(
            ok=False, path=path, reason=probe.transient_fr(), detail="oom", transient=True
        ).model_dump_json()

    monkeypatch.setattr(diagnostic_module, "_run_probe", lambda cmd, **kw: _Done())
    session.run()
    before = get_journal().last_seq()

    session.finish_launch()

    [listed] = session.last_result.candidates
    assert (listed.status, listed.reason) == ("found", None)
    assert not probe.measured(path) and probe.failed_entry(path) is None
    assert not any(e.kind == "harness_error" for e in get_journal().events_since(before))
    # Outside the background search, the same outcome still marks it, as before E2.
    [candidate] = session._discover(None)
    assert (candidate.status, candidate.reason) == ("incompatible", probe.transient_fr())


@pytest.mark.parametrize("kind", ["file", "cloud"])
def test_the_background_search_waits_for_a_local_launch_load(monkeypatch, tmp_path, kind):
    """E2 (review): no probe beside the local model the launch is loading; a cloud model
    has no such race and does not delay the search."""
    from concurrent.futures import Future

    if kind == "cloud":
        _saved_cloud(monkeypatch, tmp_path)
        session, _ = _build(monkeypatch, tmp_path, models=("a.gguf",))
    else:
        session, _ = _build(monkeypatch, tmp_path, models=("a.gguf", "b.gguf"), saved="b.gguf")
        _measure(config.models_dir() / "b.gguf")
    order = _recorded(monkeypatch, session)
    loading: Future[str] = Future()

    class _App:
        def boot(self, *args, **kwargs):
            return loading

        boot_cloud = boot_server = boot

    result = session.run()
    session.hand_to(_App(), result, launch=True)
    worker = threading.Thread(target=session.finish_launch, daemon=True)
    worker.start()
    worker.join(0.5)
    if kind == "file":
        assert worker.is_alive() and order == []
        loading.set_result("ok")
        worker.join(5)
    assert not worker.is_alive() and order == ["a.gguf", "network"]


def test_the_reason_says_the_diagnostic_runs_then_that_a_model_is_to_be_chosen(
    monkeypatch, tmp_path
):
    """Z8: the launch's diagnostic over without a model to load, « en cours » is false."""
    session, app = _build(
        monkeypatch, tmp_path, models=("a.gguf", "b.gguf"), app_session=_recording_app_session([])
    )
    app_session = app.state.app_session
    assert render(app_session.reason_text, "fr") == "Diagnostic de démarrage en cours."

    result = session.run()
    session.hand_to(app_session, result)  # not the launch's: nothing changes
    assert render(app_session.reason_text, "fr") == "Diagnostic de démarrage en cours."

    mark = get_journal().last_seq()
    session.hand_to(app_session, result, launch=True)

    reason = "Aucun modèle n'est prêt : choisissez-en un sur la page Modèles."
    assert not result.ready and app_session.state == "diagnostic"
    assert render(app_session.reason_text, "fr") == reason
    said = [e for e in get_journal().events_since(mark) if e.kind == "session_state"]
    assert [e.payload["state"] for e in said] == ["diagnostic"]
    assert render(said[0].payload["reason_text"], "fr") == reason


def test_a_model_chosen_meanwhile_keeps_its_reason(monkeypatch, tmp_path):
    _, app = _build(monkeypatch, tmp_path, app_session=_recording_app_session([]))
    app_session = app.state.app_session
    app_session.state, app_session.reason_text = "model_load", "Chargement de a…"

    app_session.no_model_ready()

    assert (app_session.state, app_session.reason_text) == ("model_load", "Chargement de a…")
