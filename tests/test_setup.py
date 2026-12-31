"""U6: « Tout installer » (`/api/setup`, `install_all`): the missing extras, then the missing
models. `uv` is a double of `extras.run_program` and the network an `httpx.MockTransport`:
nothing is installed, nothing leaves the machine, `sys.prefix` is a temporary folder."""

from __future__ import annotations

import errno
import hashlib
import json
import re
import subprocess
import sys
import threading
import time
from importlib.machinery import ModuleSpec
from importlib.util import find_spec
from pathlib import Path
from types import ModuleType, SimpleNamespace

import httpx
import pytest
from fake_engine import FakeEngine
from starlette.testclient import TestClient

from harness_lab import config, extras, greenops
from harness_lab.compression import headroom_adapter
from harness_lab.models.discovery import ModelCandidate
from harness_lab.session import setup
from harness_lab.session.app_session import AppSession, SendRefused
from harness_lab.session.diagnostic import DiagnosticResult, DiagnosticSession
from harness_lab.trace.journal import get_journal
from harness_lab.web.app import create_app

HUB = "https://huggingface.co/demo/resolve/main"
HEADERS = {"origin": "http://127.0.0.1:8421", "content-type": "application/json"}
QWEN, WITNESS, EMBED = "chat.gguf", "witness.gguf", "embedding/lab.gguf"
TOXICITY, LICENSED, LARGE = (
    "guardrails/toxicity/tox.onnx",
    "guardrails/injection/pg.onnx",
    "llm_lab/large.gguf",
)
SIZES = {QWEN: 900, WITNESS: 300, EMBED: 700, TOXICITY: 500, LICENSED: 400, LARGE: 5000}
ALL_EXTRAS = ["compression", "guardrails", "rag-alt", "greenops", "decision", "otel"]
LAB = "embedding:lab"
TOX = "guardrail:distilbert-multilingual-toxicity"


def _spec(name: str, path: str, **extra) -> dict:
    """A model of one file; `sha256` is the served content's."""
    sha = hashlib.sha256(b"x" * SIZES[path]).hexdigest()
    file = {"url": f"{HUB}/{path}", "path": path, "size": SIZES[path], "sha256": sha}
    return {"id": name, "label_text": f"Modèle {name}", "license": "MIT"} | {
        "load_path": path,
        "files": [file],
        **extra,
    }


def _values() -> dict:
    guards = []
    for model in config.load_config().guardrail_models[0]:
        path = {config.PROMPT_GUARD_ID: LICENSED, TOX.partition(":")[2]: TOXICITY}.get(model.id)
        if path is None:
            continue
        raw = model.model_dump(mode="json", exclude_none=True)
        raw["files"] = _spec("x", path)["files"]
        guards.append(raw)
    return {
        "context": {"window": 4096, "near_limit_ratio": 0.8},
        "setup": {"chat_model": _spec("qwen", QWEN)},
        "llm_lab": {
            "witness": _spec("temoin", WITNESS),
            "layer_models": [_spec("grand", LARGE, cost_mb=10, share_mb=5)],
        },
        "rag_lab": {
            "embeddings": [_spec("lab", EMBED, backend="llama_cpp", max_tokens=512, dims=64)]
        },
        "guardrails": {"models": guards},
        "net": {"allowed_hosts": ["huggingface.co"]},
    }


class Hub:
    """Serves each file at its size; `fail`: these answer 500; `gates`: these wait."""

    def __init__(self) -> None:
        self.fail: set[str] = set()
        self.gates: dict[str, threading.Event] = {}
        self.asked: list[str] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = str(request.url).removeprefix(f"{HUB}/")
        self.asked.append(path)
        if path in self.gates:
            assert self.gates[path].wait(timeout=10)
        if path in self.fail:
            return httpx.Response(500)
        return httpx.Response(200, content=b"x" * SIZES[path])


class World:
    """The packages said installed (through `sys.modules`, which `find_spec` reads first), and
    the `uv` that installs them: `calls` are its arguments, in order."""

    def __init__(self, monkeypatch) -> None:
        self.monkeypatch = monkeypatch
        self.calls: list[list[str]] = []
        self.fail: dict[str, str] = {}  # extra -> uv's stderr
        self.unseen: set[str] = set()  # installed, but this process does not see them
        self.blocked: set[str] = set()  # installed, but their import fails
        self.gates: dict[str, threading.Event] = {}
        self.running = threading.Event()

    def play(self, extra: str, present: bool) -> None:
        parts = [module.split(".") for module in extras.MODULES[extra]]
        for name in {".".join(p[: n + 1]) for p in parts for n in range(len(p))}:
            stub = ModuleType(name)
            stub.__spec__ = ModuleSpec(name, None)
            stub.__path__ = []
            self.monkeypatch.setitem(sys.modules, name, stub if present else None)

    def run(self, args, *, stop, **kw):
        if "sync" not in args:  # `load_error`: the import in a fresh process
            blocked = any(".".join(extras.MODULES[e][:1]) in args[-1] for e in self.blocked)
            code = 1 if blocked else 0
            return subprocess.CompletedProcess(args, code, "", "DLL bloquée" if blocked else "")
        self.calls.append(list(args))
        extra = args[args.index("--extra") + 1]
        self.running.set()
        gate = self.gates.get(extra)
        while gate is not None and not gate.is_set():
            if stop.is_set():
                raise extras.InstallStopped
            time.sleep(0.01)
        if extra in self.fail:
            return subprocess.CompletedProcess(args, 2, "", self.fail[extra])
        if extra not in self.unseen:
            self.play(extra, True)
        return subprocess.CompletedProcess(args, 0, "", "")

    @property
    def synced(self) -> list[str]:
        return [args[args.index("--extra") + 1] for args in self.calls]


@pytest.fixture
def world(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "env"))
    monkeypatch.setattr(greenops, "_find_spec", find_spec)  # `conftest` plays it absent
    monkeypatch.setattr(
        headroom_adapter, "_version", lambda name: headroom_adapter.HEADROOM_VERSION
    )
    monkeypatch.setenv("UV", "uv")
    world = World(monkeypatch)
    monkeypatch.setattr("harness_lab.extras.run_program", world.run)
    for extra in ALL_EXTRAS:
        world.play(extra, False)
    return world


@pytest.fixture
def hub():
    return Hub()


class App:
    """The two sessions and the web application, as `cli.main` builds them, without a model."""

    def __init__(self, hub: Hub, engine: FakeEngine | None = None, ready: bool = True) -> None:
        cfg = config.Config(values=_values())
        self.session = AppSession(
            cfg,
            engine_factory=lambda path, n_ctx: engine or FakeEngine(output="Bonjour."),
            download_transport=httpx.MockTransport(hub),
        )
        self.diagnostic = DiagnosticSession(cfg, port=8421)
        app = create_app(self.diagnostic, port=8421, version="test", app_session=self.session)
        self.client = TestClient(app, base_url="http://127.0.0.1:8421")
        if ready:  # the launch's diagnostic ended, without a model
            self.diagnostic.last_result = DiagnosticResult(ready=False, blocking_checks=["model"])
            self.session.no_model_ready()

    def view(self) -> dict:
        answer = self.client.get("/api/setup")
        assert answer.status_code == 200
        return answer.json()

    def post(self, name: str, body: dict | None = None, headers: dict | None = None):
        return self.client.post(
            f"/api/intentions/{name}", json=body or {}, headers=headers or HEADERS
        )

    def wait(self) -> dict:
        deadline = time.monotonic() + 15
        while self.session.state == "download" and time.monotonic() < deadline:
            time.sleep(0.01)
        self.session._install_thread.join(10)
        self.session.join()
        return self.view()


@pytest.fixture
def start(hub):
    made = []

    def make(**kw) -> App:
        made.append(App(hub, **kw))
        return made[-1]

    yield make
    for app in made:
        app.session.close()


def _until(condition) -> None:
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline, "attendu en vain"
        time.sleep(0.01)


def _on_disk() -> set[str]:
    root = config.models_dir()
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def _place(*paths: str) -> None:
    for path in paths:
        target = config.models_dir() / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"x" * SIZES[path])


def _texts(report: dict, kind: str) -> list[str]:
    return [line["text"] for line in report["lines"] if line["kind"] == kind]


# ---------- the pinned chat model ----------


def test_qwen_is_the_installers_one_revision_size_and_sha256():
    """One truth for three places: harness-lab.toml, install.ps1 and install.sh."""
    chat, invalid = config.load_config().setup_chat_model
    assert invalid is None and len(chat.files) == 1
    [file] = chat.files
    root = config.repo_root()
    for name, variable in (("install.ps1", r"\$Qwen"), ("install.sh", "QWEN_")):
        text = (root / name).read_text(encoding="utf-8")
        found = {
            key: re.search(rf"(?mi)^\s*{variable}{key}\s*=\s*['\"]([^'\"]+)['\"]", text).group(1)
            for key in ("Url", "File", "Sha256")
        }
        size = re.search(r"Revision epinglee \(([\d ]+) octets\)", text).group(1).replace(" ", "")
        assert found == {"Url": file.url, "File": file.path, "Sha256": file.sha256}, name
        assert int(size) == file.size == 1280835840, name
    assert "/resolve/main/" not in file.url
    assert chat.load_path == file.path


def test_a_chat_model_without_a_sha256_is_refused():
    values = _values()
    del values["setup"]["chat_model"]["files"][0]["sha256"]
    spec, reason = config.Config(values=values).setup_chat_model
    assert spec is None and "[setup.chat_model] est invalide" in reason.render("fr")
    spec, reason = config.Config(values={}).setup_chat_model
    assert spec is None and "[setup.chat_model] de harness-lab.toml est absente" in reason


# ---------- the inventory ----------


def test_everything_is_listed_with_its_size_and_nothing_goes_out(world, hub, start):
    app = start()
    mark = get_journal().last_seq()
    view = app.view()

    assert [e["extra"] for e in view["extras"]] == ALL_EXTRAS
    sizes = {e["extra"]: e["size_text"] for e in view["extras"]}
    assert sizes["greenops"] == "150 Mo" and sizes["otel"] == "5 Mo"
    # Qwen first, then the witness, then the registry; the guardrail waits for its extra.
    assert [m["key"] for m in view["models"]] == ["chat_model", "llm_witness", LAB, TOX]
    assert [m["extra_text"] for m in view["models"]] == [
        None,
        None,
        None,
        "après l'installation de : bibliothèques des garde-fous",
    ]
    assert view["extras_total_text"] == "1,4 Go"  # 285 + 500 + 390 + 150 + 100 + 5
    assert view["start_text"] == "Tout installer (1,4 Go)"
    assert view["chat_text"].startswith("Aucun modèle de conversation utilisable sur ce poste")
    assert view["refusal_text"] is None and view["progress"] is None and view["report"] is None
    assert view["missing"] is True and view["free_text"].startswith("Espace libre : ")

    assert hub.asked == [] and world.calls == [] and _on_disk() == set()
    assert get_journal().events_since(mark) == []


def test_codecarbon_is_named_by_what_it_brings(world, start):
    names = {e["extra"]: e["name_text"] for e in start().view()["extras"]}
    assert names["greenops"] == "CodeCarbon : l'empreinte des modèles locaux"


def test_a_licence_and_the_larger_models_are_left_out_with_a_link(world, start):
    excluded = {x["reason_text"]: x["href"] for x in start().view()["excluded"]}
    [licence] = [reason for reason in excluded if reason.startswith("Licence à accepter")]
    card = f"/diagnostic?cible=guardrail:{config.PROMPT_GUARD_ID}#autres-modeles"
    assert excluded[licence] == card
    assert excluded["1 Mo, à télécharger depuis l'Atelier LLM."] == "/llm"
    assert len(excluded) == 2


def test_nothing_missing_offers_nothing(world, start):
    for extra in ALL_EXTRAS:
        world.play(extra, True)
    _place(QWEN, WITNESS, EMBED, TOXICITY)
    app = start()
    app.diagnostic.last_result.candidates = [ModelCandidate(source="models_dir", status="found")]
    view = app.view()
    assert view["missing"] is False and view["start_text"] is None and view["open"] is False
    assert view["extras"] == [] and view["models"] == [] and view["chat_text"] is None
    refused = app.post("install_all")
    assert refused.status_code == 409
    assert refused.json()["detail"] == "Rien à installer : aucun composant ni modèle ne manque."


@pytest.mark.parametrize(("status", "taken"), [("found", False), ("incompatible", True)])
def test_a_usable_chat_model_already_there_leaves_qwen_out(world, start, status, taken):
    app = start()
    app.diagnostic.last_result.candidates = [ModelCandidate(source="ollama", status=status)]
    assert ("chat_model" in [m["key"] for m in app.view()["models"]]) is taken


def test_a_decision_role_taken_by_the_cloud_is_left_out(world, start, monkeypatch):
    shipped = config.load_config().rag_lab_decision_classifier[0]
    app = start()
    raw = shipped.model_dump(mode="json", exclude_none=True)
    app.session.cfg.values["rag_lab"]["decision"] = {"classifier": raw}
    key = f"decision:{shipped.id}"
    extra = {m["key"]: m["extra_text"] for m in app.view()["models"]}[key]
    assert extra == "après l'installation de : classifieur local"
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-never-shown")
    view = app.view()
    assert key not in [m["key"] for m in view["models"]]
    assert any(x["reason_text"].startswith("Rôle tenu par l'API") for x in view["excluded"])
    assert "never-shown" not in json.dumps(view)


# ---------- the job ----------


def test_extras_then_models_from_a_launch_without_a_model(world, hub, start):
    app = start()
    reason = app.session.reason_text
    listed = []
    app.session.chat_arrived = lambda: listed.append(app.session.state)
    mark = get_journal().last_seq()

    answer = app.post("install_all")
    assert answer.status_code == 200 and answer.json()["started"] is True
    view = app.wait()

    assert world.synced == ALL_EXTRAS  # one `uv sync` each
    for args in world.calls:
        assert args.count("--extra") == 1
        assert {"--inexact", "--locked", "--no-install-project"} <= set(args)
    assert hub.asked == [QWEN, WITNESS, EMBED, TOXICITY]  # the toxicity model: unlocked
    assert _on_disk() == {QWEN, WITNESS, EMBED, TOXICITY}
    # Back to the state it found, in one go; the chat models were listed again just before.
    assert (app.session.state, app.session.reason_text) == ("diagnostic", reason)
    assert listed == ["download"]
    states = [e.payload for e in get_journal().events_since(mark) if e.kind == "session_state"]
    changes = [
        s["state"] for i, s in enumerate(states) if not i or s["state"] != states[i - 1]["state"]
    ]
    assert changes == ["download", "diagnostic"]
    places = [
        (s["setup"]["phase"], s["setup"]["index"], s["setup"]["count"])
        for s in states
        if s["setup"]
    ]
    assert list(dict.fromkeys(places)) == [("extra", n, 6) for n in range(1, 7)] + [
        ("model", n, 4) for n in range(1, 5)
    ]
    assert states[-1]["setup"] is None and all(s["download_batch"] is None for s in states)

    report = view["report"]
    assert report["failed"] is False and report["retry"] is False
    assert _texts(report, "ok") == [
        "Composants installés, utilisables sans relancer : Headroom, bibliothèques des "
        "garde-fous, FAISS et LanceDB, CodeCarbon, classifieur local, export OpenTelemetry.",
        "Modèles téléchargés : Modèle qwen, Modèle temoin, Modèle lab, "
        "DistilBERT multilingue de toxicité (ONNX, gravitee-io).",
    ]
    assert "sans relancer HarnessLab" in _texts(report, "note")[0]


def test_the_downloaded_chat_model_can_be_chosen_without_a_new_launch(world, start, monkeypatch):
    monkeypatch.setattr(DiagnosticSession, "_probe_candidate", lambda self, c, cancel=None: None)
    monkeypatch.setenv("OLLAMA_MODELS", str(config.data_dir() / "no-ollama"))
    app = start()
    app.post("install_all")
    app.wait()
    path = str(config.models_dir() / QWEN)
    assert path in [c.path for c in app.diagnostic.last_result.candidates]


def test_greenops_installed_by_the_queue_measures_the_next_local_call(world, start, monkeypatch):
    """CodeCarbon absent → listed, installed, then a local call is measured, same session."""

    class Tracker:
        def __init__(self, **kwargs) -> None:
            self.final_emissions_data = SimpleNamespace(energy_consumed=2e-6, gpu_energy=0.0)

        def start(self) -> None: ...

        def stop(self) -> None: ...

    module = SimpleNamespace(OfflineEmissionsTracker=Tracker, count_physical_cpus=lambda: 1)
    monkeypatch.setattr(greenops, "_load_codecarbon", lambda: module)
    app = start()
    app.session.boot("fake.gguf").result()

    def measured() -> dict:
        mark = get_journal().last_seq()
        app.session.send("Bonjour")
        app.session.join()
        events = get_journal().events_since(mark)
        return next(e.payload for e in events if e.kind == "model_call_ended")

    assert "energy_wh_min" not in measured()
    assert "greenops" in [e["extra"] for e in app.view()["extras"]]
    app.session.install_all()
    app.wait()
    assert app.session.state == "idle" and "greenops" in world.synced
    ended = measured()
    assert ended["energy_wh_min"] == pytest.approx(2e-3)
    assert ended["impact_method"] == "codecarbon"


def test_a_failed_extra_stops_nothing_and_its_models_are_said(world, hub, start):
    world.fail["guardrails"] = "error: tunnel via http://jean:S3cret@proxy.local:8080 failed"
    app = start()
    app.post("install_all")
    view = app.wait()

    assert world.synced == ALL_EXTRAS and hub.asked == [QWEN, WITNESS, EMBED]
    report = view["report"]
    errors = [line for line in report["lines"] if line["kind"] == "error"]
    assert errors[0] == {
        "kind": "error",
        "text": "Échec : bibliothèques des garde-fous. Si un fichier est verrouillé, relancez "
        "HarnessLab, puis cliquez sur « Réessayer ».",
        "cause_text": "error: tunnel via http://***@proxy.local:8080 failed",
    }
    assert errors[1]["text"] == (
        "DistilBERT multilingue de toxicité (ONNX, gravitee-io) n'a pas été téléchargé : il lui "
        "faut d'abord bibliothèques des garde-fous."
    )
    assert report["failed"] is True and report["retry"] is True
    # « Réessayer » takes what is missing, and only it.
    assert [e["extra"] for e in view["extras"]] == ["guardrails"]
    world.fail.clear()
    app.post("install_all")
    report = app.wait()["report"]
    assert world.synced == [*ALL_EXTRAS, "guardrails"] and hub.asked[3:] == [TOXICITY]
    assert report["failed"] is False and report["retry"] is False


def test_a_missing_uv_fails_each_extra_and_the_models_follow(world, hub, start, monkeypatch):
    monkeypatch.delenv("UV")
    monkeypatch.setenv("PATH", "")
    app = start()
    app.post("install_all")
    report = app.wait()["report"]
    causes = [line["cause_text"] for line in report["lines"] if line["cause_text"]]
    assert causes == ["FileNotFoundError: uv"] * 6
    assert hub.asked == [QWEN, WITNESS, EMBED]


def test_a_failed_model_is_named_without_its_cause(world, hub, start):
    hub.fail.add(WITNESS)
    app = start()
    app.post("install_all")
    report = app.wait()["report"]
    assert hub.asked == [QWEN, WITNESS, EMBED, TOXICITY]
    assert _texts(report, "error") == [
        "Modèles en échec : Modèle temoin. La cause est dans le journal des événements."
    ]
    assert "huggingface" not in json.dumps(report) and report["retry"] is True


def test_an_unforeseen_failure_of_a_model_does_not_stop_the_next_ones(world, hub, start):
    hub.gates[WITNESS] = threading.Event()
    app = start()
    app.post("install_all")
    _until(lambda: WITNESS in hub.asked)
    app.session.cfg.__dict__["rag_lab_embeddings"] = ([], [])  # its target is unknown now
    hub.gates[WITNESS].set()
    report = app.wait()["report"]
    assert hub.asked == [QWEN, WITNESS, TOXICITY] and app.session.state == "diagnostic"
    assert _texts(report, "error") == [
        "Modèles en échec : Modèle lab. La cause est dans le journal des événements."
    ]


def test_blocked_and_waiting_for_a_launch_are_told_apart(world, start):
    world.blocked.add("rag-alt")
    world.unseen.add("otel")
    app = start()
    app.post("install_all")
    view = app.wait()
    report = view["report"]
    [broken] = [line for line in report["lines"] if line["kind"] == "error"]
    assert broken["text"].startswith("Installé, mais ne se charge pas : FAISS et LanceDB.")
    assert broken["cause_text"] == "DLL bloquée"
    assert "Relancez HarnessLab pour utiliser : export OpenTelemetry." in _texts(report, "note")
    # Retrying takes the blocked one, never the one that only waits for a launch.
    assert [e["extra"] for e in view["extras"]] == ["rag-alt"]
    assert view["restart_text"].endswith("export OpenTelemetry.")


def test_the_outcome_outlives_another_job(world, hub, start):
    app = start()
    app.session.boot("fake.gguf").result()
    hub.fail.add(EMBED)
    app.session.install_all()
    assert app.wait()["report"]["failed"] is True
    hub.fail.clear()
    app.session.download_model("rag_lab_embedding:lab")
    app.wait()
    assert app.view()["report"]["failed"] is True
    assert app.session.other_models_view()["batch"]["summary"] is None


# ---------- when it may start ----------


def test_refused_during_the_launch_diagnostic(world, hub, start):
    app = start(ready=False)
    view = app.view()
    assert view["refusal_text"] == "Diagnostic de démarrage en cours."
    refused = app.post("install_all")
    assert refused.status_code == 409
    assert refused.json()["detail"] == "Diagnostic de démarrage en cours."
    assert app.session.state == "diagnostic" and world.calls == [] and hub.asked == []


def test_refused_while_the_chat_models_are_still_searched(world, start):
    app = start()
    app.session.boot("fake.gguf").result()
    app.diagnostic.last_result, app.diagnostic.searching = DiagnosticResult(ready=True), True
    view = app.view()
    assert view["checking"] is True
    assert view["refusal_text"].startswith("HarnessLab cherche encore les modèles")
    with pytest.raises(SendRefused):
        app.session.install_all()


def test_a_choice_of_model_and_the_job_exclude_each_other(world, start):
    app = start()
    with app.session.choosing_model():
        with pytest.raises(SendRefused) as refused:
            app.session.install_all()
    assert refused.value.reason_text.startswith("Un modèle est en cours de choix")
    world.gates["compression"] = threading.Event()
    app.session.install_all()
    answer = app.post("select_model", {"kind": "file", "ref": "x.gguf"})
    assert answer.status_code == 409
    with pytest.raises(SendRefused), app.session.choosing_model():
        pass
    world.gates["compression"].set()
    app.wait()


def test_a_boot_on_its_way_holds_the_job_back(world, start):
    app = start()
    held = threading.Event()
    app.session._executor.submit(held.wait, 10)
    future = app.session.boot("fake.gguf")
    with pytest.raises(SendRefused):
        app.session.install_all()
    held.set()
    future.result()
    assert app.session.state == "idle"
    app.session.install_all()
    app.wait()
    assert app.session.state == "idle"


def test_a_second_click_is_refused_and_starts_nothing(world, start):
    world.gates["compression"] = threading.Event()
    app = start()
    assert app.post("install_all").status_code == 200
    second = app.post("install_all")
    assert second.status_code == 409
    world.gates["compression"].set()
    app.wait()
    assert world.synced == ALL_EXTRAS


def test_refused_while_an_extra_is_being_installed(world, hub, start):
    world.gates["otel"] = threading.Event()
    app = start()
    app.session.boot("fake.gguf").result()
    app.session.install_extra("otel")
    _until(lambda: world.synced == ["otel"])
    refused = app.post("install_all")
    assert refused.status_code == 409
    assert refused.json()["detail"] == app.view()["refusal_text"]
    assert "export OpenTelemetry" in refused.json()["detail"]
    world.gates["otel"].set()
    app.wait()
    assert world.synced == ["otel"] and hub.asked == [] and app.session.state == "idle"
    assert app.view()["report"] is None and app.view()["refusal_text"] is None


def test_refused_while_download_all_runs(world, hub, start):
    hub.gates[EMBED] = threading.Event()
    app = start()
    app.session.boot("fake.gguf").result()
    app.session.download_all()
    _until(lambda: hub.asked == [EMBED])
    refused = app.post("install_all")
    assert refused.status_code == 409
    assert refused.json()["detail"].startswith("1 sur 1 · ")
    hub.gates[EMBED].set()
    _until(lambda: app.session.state == "idle")
    assert world.calls == [] and hub.asked == [EMBED] and _on_disk() == {EMBED}
    assert app.session.other_models_view()["batch"]["summary"]["failed_keys"] == []


def test_another_origin_is_refused(world, hub, start):
    app = start()
    for name in ("install_all", "setup_later"):
        answer = app.post(name, headers=HEADERS | {"origin": "http://evil.example"})
        assert answer.status_code == 403
    assert world.calls == [] and hub.asked == [] and app.session.state == "diagnostic"


def test_run_installs_checks_the_whole_list_before_anything(world, tmp_path):
    with pytest.raises(KeyError):
        extras.run_installs(["otel", "nope"], cwd=".", environment=str(tmp_path))
    assert world.calls == []


# ---------- the room ----------


def test_the_two_volumes_are_added_up_when_they_are_one(monkeypatch, tmp_path):
    env, models = tmp_path / "env", tmp_path / "models"
    free = {"env": 100_000_000, "models": 100_000_000}
    monkeypatch.setattr("shutil.disk_usage", lambda path: SimpleNamespace(free=min(free.values())))
    assert setup.room(60_000_000, 40_000_000, env, models) is None  # exactly the room
    refusal = setup.room(60_000_000, 40_000_001, env, models)
    assert refusal.render("fr") == (
        "Place insuffisante : 101 Mo nécessaires, 100 Mo libres. Rien n'a été lancé. Libérez de "
        "la place, puis recommencez."
    )


def test_two_volumes_are_checked_each(monkeypatch, tmp_path):
    env, models = tmp_path / "env", tmp_path / "models"
    env.mkdir(), models.mkdir()
    free = {env: 50_000_000, models: 200_000_000}
    monkeypatch.setattr("shutil.disk_usage", lambda path: SimpleNamespace(free=free[path]))
    monkeypatch.setattr(setup, "volume", lambda path: 1 if path == env else 2)
    assert setup.room(50_000_000, 200_000_000, env, models) is None
    first = setup.room(50_000_001, 1, env, models)
    assert first.render("fr").startswith("Place insuffisante pour les composants : 51 Mo")
    second = setup.room(1, 200_000_001, env, models)
    assert second.render("fr").startswith("Place insuffisante pour les modèles : 201 Mo")


def test_a_disk_that_cannot_be_read_refuses_nothing(monkeypatch, tmp_path):
    def broken(path):
        raise OSError("illisible")

    monkeypatch.setattr("shutil.disk_usage", broken)
    assert setup.room(10**15, 10**15, tmp_path, tmp_path) is None


def test_no_room_starts_nothing(world, hub, start, monkeypatch):
    monkeypatch.setattr("shutil.disk_usage", lambda path: SimpleNamespace(free=1_000_000_000))
    app = start()
    refused = app.post("install_all")
    assert refused.status_code == 409
    assert refused.json()["detail"].startswith(
        "Place insuffisante : 1\u202f431 Mo nécessaires, 1\u202f000 Mo libres."
    )
    assert app.view()["refusal_text"] == refused.json()["detail"]
    assert world.calls == [] and hub.asked == [] and app.session.state == "diagnostic"


def test_the_room_of_the_models_is_checked_again_after_the_extras(world, hub, start, monkeypatch):
    def usage(path):
        return SimpleNamespace(free=10**10 if len(world.calls) < 6 else 100)

    monkeypatch.setattr("shutil.disk_usage", usage)
    app = start()
    app.post("install_all")
    report = app.wait()["report"]
    assert world.synced == ALL_EXTRAS and hub.asked == []
    assert any(t.startswith("Place insuffisante pour les modèles") for t in _texts(report, "error"))


def test_a_disk_that_fills_up_midway_fails_that_model_only(world, hub, start, monkeypatch):
    real = Path.open

    class Full:
        """The file of a volume without room left: opened, then its write is refused."""

        def __init__(self, file) -> None:
            self.file = file

        def __enter__(self):
            return self

        def __exit__(self, *exc) -> None:
            self.file.close()

        def write(self, data) -> int:
            raise OSError(errno.ENOSPC, "No space left on device")

    def opened(path, *args, **kw):
        file = real(path, *args, **kw)
        return Full(file) if path.name == f"{WITNESS}.part" else file

    monkeypatch.setattr(Path, "open", opened)
    app = start()
    app.post("install_all")
    report = app.wait()["report"]
    assert hub.asked == [QWEN, WITNESS, EMBED, TOXICITY] and app.session.state == "diagnostic"
    assert _on_disk() == {QWEN, EMBED, TOXICITY}  # no `.part` left
    assert _texts(report, "error") == [
        "Modèles en échec : Modèle temoin. La cause est dans le journal des événements."
    ]
    assert any("Modèle qwen" in text for text in _texts(report, "ok"))
    assert report["retry"] is True


# ---------- stopping and closing ----------


def test_stop_during_an_extra_lets_it_end_and_starts_nothing_else(world, hub, start):
    world.gates["guardrails"] = threading.Event()
    app = start()
    app.post("install_all")
    _until(lambda: world.synced == ["compression", "guardrails"])
    progress = app.view()["progress"]
    assert progress["position_text"] == "Composant 2 sur 6 : bibliothèques des garde-fous"
    assert progress["stop_text"] == "Arrêter après ce composant" and progress["stopping"] is False

    assert app.post("stop").json() == {"stopping": True}
    assert app.session._install_stop.is_set() is False  # uv is not killed
    assert app.view()["progress"]["stopping"] is True
    assert app.session.reason_text.render("fr") == (
        "Arrêt demandé : bibliothèques des garde-fous se termine, rien d'autre ne partira."
    )
    world.gates["guardrails"].set()
    view = app.wait()
    assert world.synced == ["compression", "guardrails"] and hub.asked == []
    assert app.session.state == "diagnostic"
    assert _texts(view["report"], "ok") == [
        "Composants installés, utilisables sans relancer : Headroom, bibliothèques des garde-fous."
    ]
    assert _texts(view["report"], "note") == ["Arrêté : ce qui est fini reste."]
    assert view["report"]["retry"] is True


def test_the_time_of_a_component_starts_again_with_the_next_one(world, hub, start, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr("harness_lab.session.setup.monotonic", lambda: clock[0])
    world.gates["compression"] = threading.Event()
    world.gates["guardrails"] = threading.Event()
    hub.gates[WITNESS] = threading.Event()
    app = start()
    app.post("install_all")
    _until(lambda: world.synced == ["compression"])
    assert app.view()["progress"]["elapsed_s"] == 0
    clock[0] += 125.9
    assert app.view()["progress"]["elapsed_s"] == 125  # whole seconds, the page counts on
    world.gates["compression"].set()
    _until(lambda: world.synced == ["compression", "guardrails"])
    clock[0] += 7
    progress = app.view()["progress"]
    assert (progress["index"], progress["elapsed_s"]) == (2, 7)
    world.gates["guardrails"].set()
    _until(lambda: WITNESS in hub.asked)
    progress = app.view()["progress"]
    assert (progress["phase"], progress["elapsed_s"]) == ("model", None)  # it has a percentage
    hub.gates[WITNESS].set()
    assert app.wait()["progress"] is None


def test_stop_during_a_model_is_immediate(world, hub, start):
    hub.gates[WITNESS] = threading.Event()
    app = start()
    app.post("install_all")
    _until(lambda: WITNESS in hub.asked)
    progress = app.view()["progress"]
    assert (progress["phase"], progress["index"], progress["count"]) == ("model", 2, 4)
    assert progress["position_text"] == "Modèle 2 sur 4 : Modèle temoin"
    assert progress["stop_text"] == "Arrêter"
    assert progress["stop_note_text"].startswith("« Arrêter » efface le fichier en cours")
    app.post("stop")
    hub.gates[WITNESS].set()
    report = app.wait()["report"]
    assert hub.asked == [QWEN, WITNESS] and _on_disk() == {QWEN}
    assert _on_disk() == {QWEN}  # no `.part` left
    assert (
        "Arrêté : ce qui est fini reste ; un fichier entamé est effacé, il repartira du début."
        in _texts(report, "note")
    )
    assert app.session.state == "diagnostic"


def test_an_unforeseen_error_is_never_told_as_a_success(world, hub, start, monkeypatch):
    calls = []

    def usage(path):  # the disk is read before the click, then again after the extras
        calls.append(path)
        if len(world.calls) == 6:
            raise RuntimeError("imprévu")
        return SimpleNamespace(free=10**12)

    monkeypatch.setattr("shutil.disk_usage", usage)
    app = start()
    app.post("install_all")
    app.session._install_thread.join(10)
    monkeypatch.setattr("shutil.disk_usage", lambda path: SimpleNamespace(free=10**12))
    report = app.wait()["report"]
    assert hub.asked == [] and app.session.state == "diagnostic"
    assert report["failed"] is True and report["retry"] is True
    [error] = _texts(report, "error")
    assert error.startswith("L'installation s'est interrompue sur une erreur imprévue")


def test_the_end_of_another_job_does_not_say_the_installation_stops(world, start, monkeypatch):
    """« Arrêter » of a job over meanwhile (`_stop` answers yes, this one's token unarmed)."""
    world.gates["compression"] = threading.Event()
    app = start()
    app.post("install_all")
    _until(lambda: world.synced == ["compression"])
    app.session._setup_stop_asked()
    assert app.view()["progress"]["stopping"] is False
    world.gates["compression"].set()
    app.wait()
    assert world.synced == ALL_EXTRAS


def test_closing_during_a_model_leaves_nothing_behind(world, hub, start):
    hub.gates[WITNESS] = threading.Event()
    app = start()
    app.post("install_all")
    _until(lambda: WITNESS in hub.asked)
    threading.Timer(0.3, hub.gates[WITNESS].set).start()  # the answer comes during the closing
    app.session.close()
    assert not app.session._install_thread.is_alive()
    assert hub.asked == [QWEN, WITNESS] and _on_disk() == {QWEN}


def test_closing_ends_the_whole_queue(world, hub, start):
    world.gates["compression"] = threading.Event()  # never opened: only the closing ends it
    app = start()
    app.post("install_all")
    assert world.running.wait(5)
    (config.data_dir()).mkdir(parents=True, exist_ok=True)
    app.session.close()
    assert not app.session._install_thread.is_alive()
    assert world.synced == ["compression"] and hub.asked == []


# ---------- the screen that opens by itself ----------


def _settings() -> dict:
    return config.read_settings()


def test_the_first_launch_opens_it_until_a_choice_is_made(world, start):
    app = start()
    assert app.diagnostic.first_launch() is True
    saved = _settings()
    assert list(saved) == ["setup_seen", "diagnostic_shown"]  # the first written first
    assert saved == {"setup_seen": False, "diagnostic_shown": True}
    assert app.view()["open"] is True and _settings() == saved  # showing it writes nothing
    # The page closed without a choice: the next launch opens it again.
    again = start()
    assert again.diagnostic.first_launch() is False and again.view()["open"] is True

    assert again.post("setup_later").json() == {"accepted": True}
    assert _settings()["setup_seen"] is True and again.view()["open"] is False
    later = start()
    assert later.diagnostic.first_launch() is False and later.view()["open"] is False


def test_accepting_is_a_choice_too(world, start):
    app = start()
    app.diagnostic.first_launch()
    app.post("install_all")
    assert _settings()["setup_seen"] is True
    view = app.wait()  # its outcome is said to be read, until it is closed
    assert view["open"] is False and view["report"]["dismissed"] is False
    app.post("setup_later")
    view = app.view()
    assert view["open"] is False and view["report"]["dismissed"] is True


def test_a_refused_start_is_no_choice(world, start, monkeypatch):
    monkeypatch.setattr("shutil.disk_usage", lambda path: SimpleNamespace(free=1))
    app = start()
    app.diagnostic.first_launch()
    assert app.post("install_all").status_code == 409
    assert _settings()["setup_seen"] is False


def test_an_older_workstation_sees_no_screen(world, start):
    config.save_setting("diagnostic_shown", True)
    app = start()
    assert app.diagnostic.first_launch() is False
    view = app.view()
    assert view["missing"] is True and view["open"] is False
    assert _settings() == {"diagnostic_shown": True}


@pytest.mark.parametrize("content", ["{pas du json", "[1, 2]"])
def test_unreadable_settings_keep_the_choice_in_memory(world, start, content):
    path = config.settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    app = start()
    assert app.diagnostic.first_launch() is True and app.view()["open"] is True
    assert app.post("setup_later").status_code == 200
    assert app.view()["open"] is False
    assert path.read_text(encoding="utf-8") == content


def test_a_refused_write_keeps_the_choice_in_memory(world, start, monkeypatch):
    def refuse(key, value):
        raise PermissionError("settings.json en lecture seule")

    monkeypatch.setattr(config, "save_setting", refuse)
    app = start()
    assert app.diagnostic.first_launch() is True and app.view()["open"] is True
    app.post("setup_later")
    assert app.view()["open"] is False and _settings() == {}
