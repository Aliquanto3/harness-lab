"""S3: the LLM workshop's witness model served beside the active one: its state, the `engine`
parameter of the four intentions, its load under the budget, its release and its download.

No real model but in the `model` test: fake engines, a small file in the models folder, an
injected RSS that follows the engines open."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest
from fake_engine import FakeEngine
from pydantic import SecretStr
from test_cloud import SENTINEL, Provider, delta, sse
from test_llm_lab import _web
from test_model_switch import Tracker, _record_probe, _switch

from harness_lab import config
from harness_lab.guardrails.contract import Classification
from harness_lab.models import discovery
from harness_lab.models.engine import Sampling
from harness_lab.models.load_registry import (
    EMBEDDING,
    GENERATIVE,
    LLM_WITNESS,
    LoadRegistry,
    ModelChoice,
)
from harness_lab.session import llm_lab, llm_witness
from harness_lab.session.app_session import AppSession, SendRefused
from harness_lab.trace.journal import get_journal
from harness_lab.web.app import STATIC_DIR

MIB = 1024**2
ORIGIN = {"Origin": "http://127.0.0.1:8420"}
DATA = b"witness"
NAME = "granite-4.0-350m-Q8_0"
LABEL = "Granite 4.0 350M (IBM, GGUF Q8_0)"
SAMPLING = Sampling(0.2, 5, 0.9, 0.05)
SCREEN = {"temperature": 0.2, "top_k": 5, "top_p": 0.9, "min_p": 0.05}
LOGITS = [[1.0, 3.0, 0.5], [2.0, 0.1, 0.3]]
SHARES = {NAME: 440, "A": 300, "B": 300}  # Mo in memory, by engine open
ABSENT = (
    f"Le modèle témoin {LABEL} n'est pas sur ce poste : il manque le fichier {NAME}.gguf dans "
    "models. Téléchargez-le pour lancer le calcul."
)


class Bench:
    """A session whose engines are `A` and `B` (active models) and the witness."""

    def __init__(
        self,
        tmp_path: Path,
        *,
        budget_mb: int = 4000,
        file: bytes | None = DATA,
        fail: tuple[str, ...] = (),
        transport: httpx.BaseTransport | None = None,
        **witness: object,
    ) -> None:
        witness.setdefault("logits_script", LOGITS)
        witness.setdefault("output", "Paris")
        self.witness = FakeEngine(**witness)
        self.active = FakeEngine()
        self.tracker = Tracker({"A": self.active, "B": FakeEngine(), NAME: self.witness}, fail)
        cfg = config.load_config()
        cfg.values["memory"] = {
            "budget_mode": "fixed", "budget_mb": budget_mb, "load_margin_mb": 0,
        }  # fmt: skip
        declared = cfg.values["llm_lab"]["witness"]
        declared["files"] = [
            declared["files"][0] | {"size": len(DATA), "sha256": hashlib.sha256(DATA).hexdigest()}
        ]
        self.path = config.models_dir() / f"{NAME}.gguf"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if file is not None:
            self.path.write_bytes(file)
        self.paths = {}
        for name in ("A", "B"):
            path = tmp_path / f"{name}.gguf"
            path.write_bytes(b"x")
            _record_probe(str(path), rss_bytes=300 * MIB, kv_bytes_per_token=0)
            self.paths[name] = str(path)
        self.provider = Provider(sse(delta(content="ok"), delta("stop")))
        self.session = AppSession(
            cfg,
            engine_factory=self.tracker.factory,
            cloud_factory=self.provider.factory,
            rss_fn=self.rss,
            download_transport=transport,
        )

    def rss(self) -> int:
        return (200 + sum(SHARES[name] for name in self.tracker.open)) * MIB

    def local(self) -> AppSession:
        assert self.session.boot(self.paths["A"]).result() == "ok"
        return self.session

    def cloud(self) -> AppSession:
        entry = self.session.cfg.cloud_model("groq")
        config.write_api_key(entry.id, entry.host, SecretStr(SENTINEL))
        assert self.session.boot_cloud(entry).result() == "ok"
        return self.session

    def state(self) -> tuple[str, str | None]:
        shown = self.session.lab_state()["witness"]
        return shown["state"], shown["reason_text"]


def _run(session: AppSession, ask) -> list:  # noqa: ANN001
    mark = get_journal().last_seq()
    ask()
    session.join()
    return get_journal().events_since(mark)


def _of(events: list, kind: str) -> list[dict]:
    return [e.payload for e in events if e.kind == kind]


def _bodies() -> dict[str, dict]:
    return {
        "llm_tokenize": {"text": "abc"},
        "llm_generate": {"prompt": "abc", "sampling": SCREEN},
        "llm_step": {"prompt": "abc", "sampling": SCREEN},
        "llm_compare": {"prompt": "abc", "sampling_a": SCREEN, "sampling_b": SCREEN},
    }


# ---------- the four intentions ----------


def test_a_step_with_a_cloud_model_active_draws_a_token_without_any_request(tmp_path):
    bench = Bench(tmp_path)
    session = bench.cloud()
    before = session.active_model()
    assert bench.state() == ("ready", None)

    events = _run(session, lambda: session.llm_step("Le chat", [33], SAMPLING, engine="witness"))

    (token,) = _of(events, "llm_token")
    assert token["text"] == "P"
    assert [c["token_id"] for c in token["candidates"]] == [1, 0, 2]
    (started,) = _of(events, "llm_generation_started")
    assert started["rendered"] == "Le chat!" and started["prompt_tokens"] == 8
    assert (started["unit"], started["exact"], started["usable"]) == ("token", True, 1536)
    assert started["sampling"] == SCREEN | {"source": "screen", "note_text": None}
    assert _of(events, "llm_generation_ended")[0]["status"] == "limit"
    assert bench.witness.calls == [list(b"Le chat!")]
    assert bench.provider.requests == []
    assert session.active_model() == before and session.state == "idle"
    assert bench.state() == ("loaded", None)
    # Drawn again in memory, with the cloud model still active.
    assert session.lab_state()["distribution"] == {"tokens": 1}
    assert session.llm_distribution(0, SAMPLING)["token_text"] == "P"


def test_a_peek_reads_the_witness_and_leaves_the_active_engine_alone(tmp_path):
    bench = Bench(tmp_path)
    session = bench.local()
    events = _run(
        session,
        lambda: session.llm_step("Le chat", [], SAMPLING, candidates_only=True, engine="witness"),
    )
    assert bench.witness.peeks == [list(b"Le chat")] and _of(events, "llm_token") == []
    assert _of(events, "llm_generation_ended")[0]["status"] == "completed"
    assert session.lab_state()["distribution"] == {"tokens": 1}
    assert (bench.active.snapshots, bench.active.restores, bench.active.peeks) == (0, 0, [])


def test_generate_continues_the_text_without_template_nor_reasoning(tmp_path):
    bench = Bench(tmp_path)
    session = bench.local()
    history = list(session._history)
    events = _run(
        session, lambda: session.llm_generate("abc", SAMPLING, reasoning=True, engine="witness")
    )
    (started,) = _of(events, "llm_generation_started")
    assert started["rendered"] == "abc" and started["reasoning"] is False
    tokens = _of(events, "llm_token")
    assert "".join(t["text"] for t in tokens) == "Paris"
    assert tokens[0]["candidates"] and bench.witness.candidates == [5]  # never asked, read
    assert bench.active.calls == [] and bench.active.snapshots == 0
    assert session._history == history and session._read_tps == {} and session._gen_tps == {}


def test_compare_reads_the_candidates_of_both_lanes_without_template(tmp_path):
    bench = Bench(tmp_path, output="ab")
    session = bench.cloud()
    hot = Sampling(1.2, 20, 0.8, 0.0)
    events = _run(session, lambda: session.llm_compare("abc", SAMPLING, hot, engine="witness"))

    started = _of(events, "llm_generation_started")
    assert [(p["request_id"], p["rendered"]) for p in started] == [
        ("llm1.a", "abc"), ("llm1.b", "abc"),
    ]  # fmt: skip
    tokens = _of(events, "llm_token")
    assert [t["request_id"] for t in tokens] == ["llm1.a", "llm1.a", "llm1.b", "llm1.b"]
    assert all(len(t["candidates"]) == 3 for t in tokens)
    assert bench.witness.samplings == [SAMPLING, hot]
    assert bench.tracker.log.count(f"open {NAME}") == 1 and bench.provider.requests == []


def test_twice_zero_with_the_witness_never_asks_the_cloud(tmp_path):
    bench = Bench(tmp_path, output="ab")
    session = bench.cloud()
    events = _run(
        session,
        lambda: session.llm_compare("a", SAMPLING, SAMPLING, twice_zero=True, engine="witness"),
    )
    last = _of(events, "llm_generation_ended")[-1]
    assert last["twice_zero_verdict"] == "identical"
    assert [s.temperature for s in bench.witness.samplings] == [0.0, 0.0]
    assert bench.provider.requests == []


def test_tokenize_with_the_witness_names_it(tmp_path):
    bench = Bench(tmp_path)
    session = bench.cloud()
    events = _run(session, lambda: session.llm_tokenize("abc", engine="witness"))
    (payload,) = _of(events, "llm_tokenized")
    assert payload["exact"] is True and payload["token_count"] == 3
    assert (payload["model_label"], payload["hosting"]) == (LABEL, "local")
    assert payload["tokenizer_text"] == "Découpage exact, par le tokenizer du modèle témoin."


def test_without_engine_the_witness_is_never_loaded(tmp_path):
    bench = Bench(tmp_path)
    session = bench.local()
    client = _web(session)
    for name, body in _bodies().items():
        answer = client.post(f"/api/intentions/{name}", json=body, headers=ORIGIN)
        assert answer.status_code == 200, answer.text
        session.join()
    assert bench.tracker.log == ["open A"]
    refused = _bodies()["llm_step"] | {"engine": "other"}
    assert client.post("/api/intentions/llm_step", json=refused, headers=ORIGIN).status_code == 422


def test_the_witness_works_without_an_active_model_and_the_reason_comes_back(tmp_path):
    bench = Bench(tmp_path)
    session = bench.session
    session.boot(None).result()
    reason = session.reason_text
    assert reason.startswith("Envoi indisponible : aucun modèle")
    events = _run(session, lambda: session.llm_step("abc", [], SAMPLING, engine="witness"))
    assert len(_of(events, "llm_token")) == 1
    assert (session.state, session.reason_text) == ("idle", reason)


def test_stop_ends_the_witness_generation(tmp_path):
    gate = threading.Event()
    bench = Bench(tmp_path, output="x" * 200, gate=gate)
    session = bench.cloud()
    mark = get_journal().last_seq()
    session.llm_compare("abc", SAMPLING, SAMPLING, engine="witness")
    assert session.state == "llm_lab"
    with pytest.raises(SendRefused, match="L'Atelier LLM génère une réponse"):
        session.llm_step("abc", [], SAMPLING, engine="witness")
    assert session.stop() is True
    gate.set()
    session.join()
    ended = _of(get_journal().events_since(mark), "llm_generation_ended")
    assert [e["status"] for e in ended] == ["cancelled", "cancelled"]
    assert session.state == "idle" and bench.state()[0] == "loaded"


@pytest.mark.parametrize("candidates_only", [False, True])
def test_an_id_out_of_the_vocabulary_never_reaches_the_engine(tmp_path, candidates_only):
    bench = Bench(tmp_path)
    bench.witness.dimensions = lambda: {"vocab_size": 256}
    session = bench.cloud()
    events = _run(
        session,
        lambda: session.llm_step(
            "a", [256], SAMPLING, candidates_only=candidates_only, engine="witness"
        ),
    )
    (ended,) = _of(events, "llm_generation_ended")
    assert ended["status"] == "error" and "256" in ended["message_text"]
    assert bench.witness.calls == bench.witness.peeks == [] and session.state == "idle"


# ---------- absent, refused, damaged ----------


def test_absent_every_intention_is_a_409_and_nothing_is_downloaded(tmp_path):
    asked: list = []
    hub = httpx.MockTransport(lambda request: asked.append(request) or httpx.Response(500))
    bench = Bench(tmp_path, file=None, transport=hub)
    session = bench.cloud()
    client = _web(session)
    for name, body in _bodies().items():
        answer = client.post(
            f"/api/intentions/{name}", json=body | {"engine": "witness"}, headers=ORIGIN
        )
        assert answer.status_code == 409
        assert answer.json()["detail"] == f"Refusé pour l'instant : {ABSENT}"
    assert asked == [] and session.state == "idle" and bench.tracker.log == []
    assert client.get("/api/llm_lab").json()["witness"] == {
        "state": "absent",
        "reason_text": ABSENT,
        "id": "granite-4.0-350m-q8_0",
        "label_text": LABEL,
        "license": "Apache-2.0",
        "size_mb": 1,
        "download": {
            "target": "llm_witness",
            "label_text": "Télécharger le modèle témoin (1 Mo)",
        },
    }


@pytest.mark.parametrize(("budget_mb", "state"), [(1140, "ready"), (1139, "refused")])
def test_refused_for_lack_of_memory_in_figures(tmp_path, budget_mb, state):
    """200 Mo of HarnessLab, 300 of A and 640 for the witness: 1 140 Mo."""
    bench = Bench(tmp_path, budget_mb=budget_mb)
    session = bench.local()
    assert bench.state()[0] == state
    if state == "ready":
        _run(session, lambda: session.llm_step("a", [], SAMPLING, engine="witness"))
        assert bench.state()[0] == "loaded"
        return
    with pytest.raises(SendRefused) as refused:
        session.llm_generate("a", SAMPLING, engine="witness")
    text = str(refused.value.reason_text)
    assert text.startswith(f"Mémoire insuffisante pour charger le modèle témoin {LABEL}")
    assert "640" in text and session.lab_state()["witness"]["download"] is None
    assert bench.tracker.log == ["open A"] and session.state == "idle"


def test_absent_and_without_memory_it_is_refused_then_offered_once_the_memory_is_back(tmp_path):
    """T6: the same 1 140 Mo as a witness on the disk; A gone, 840 are enough."""
    bench = Bench(tmp_path, budget_mb=1139, file=None)
    session = bench.local()
    shown = session.lab_state()["witness"]
    assert shown["state"] == "refused" and shown["download"] is None
    assert shown["reason_text"].startswith(
        f"Mémoire insuffisante pour charger le modèle témoin {LABEL}"
    )
    with pytest.raises(SendRefused, match="Mémoire insuffisante"):
        session.llm_step("a", [], SAMPLING, engine="witness")
    bench.cloud()
    shown = session.lab_state()["witness"]
    assert (shown["state"], shown["reason_text"]) == ("absent", ABSENT)
    assert shown["download"]["target"] == "llm_witness"


def test_absent_with_just_enough_memory_it_is_offered(tmp_path):
    bench = Bench(tmp_path, budget_mb=1140, file=None)
    assert bench.local().lab_state()["witness"]["download"] is not None


def test_an_absent_witness_makes_no_other_model_leave(tmp_path):
    """500 Mo of HarnessLab and A, 300 of them a larger model's: 640 more fit without it."""
    bench = Bench(tmp_path, budget_mb=1000, file=None)
    session = bench.local()
    registry, gone = session._load_registry, []
    registry.releasable["llm_lab.layer_model.x"] = lambda: gone.append("x") or True
    registry.grant("X", 300 * MIB, "llm_lab.layer_model.x", share=300 * MIB)
    assert session._witness.status(preview=False)[0] == "absent" and gone == []


def test_a_damaged_file_is_refused_until_it_is_replaced(tmp_path):
    bench = Bench(tmp_path, file=b"wotness")  # the size declared, another sha256
    session = bench.cloud()
    events = _run(session, lambda: session.llm_step("a", [], SAMPLING, engine="witness"))
    said = _of(events, "llm_generation_ended")[0]["message_text"]
    assert said == (
        "Le fichier du modèle témoin est abîmé ou n'est pas celui attendu (sha256 différent) : "
        f"supprimez models/{NAME}.gguf, puis téléchargez-le de nouveau."
    )
    assert bench.state() == ("refused", said) and bench.tracker.log == []
    with pytest.raises(SendRefused):
        session.llm_step("a", [], SAMPLING, engine="witness")
    bench.path.unlink()
    assert bench.state()[0] == "absent"
    bench.path.write_bytes(DATA)
    assert bench.state() == ("ready", None)


def test_a_failed_load_is_said_and_can_be_tried_again(tmp_path):
    bench = Bench(tmp_path, fail=(NAME,))
    session = bench.cloud()
    for ask in (
        lambda: session.llm_generate("a", SAMPLING, engine="witness"),
        lambda: session.llm_tokenize("a", engine="witness"),
    ):
        events = _run(session, ask)
        (error,) = _of(events, "harness_error")
        assert error["message_text"].startswith(
            f"Le modèle témoin {LABEL} n'a pas pu être chargé (RuntimeError)."
        )
        assert error["cause"] == f"RuntimeError: chargement impossible de {NAME}"
        assert session.state == "idle" and bench.state() == ("ready", None)
    bench.tracker.fail.clear()
    _run(session, lambda: session.llm_step("a", [], SAMPLING, engine="witness"))
    assert bench.state()[0] == "loaded"


# ---------- the memory: the witness leaves first ----------


def _loaded(tmp_path, budget_mb: int) -> Bench:
    bench = Bench(tmp_path, budget_mb=budget_mb)
    session = bench.local()
    _run(session, lambda: session.llm_step("a", [], SAMPLING, engine="witness"))
    assert bench.tracker.open == {"A", NAME}
    return bench


@pytest.mark.parametrize(("size_mb", "kept"), [(560, True), (561, False)])
def test_a_model_switch_releases_the_witness_only_when_it_lacks_memory(tmp_path, size_mb, kept):
    """1 200 Mo of budget, 200 of HarnessLab, 440 of the witness: 560 left beside it."""
    bench = _loaded(tmp_path, 1200)
    path = bench.paths["B"]
    _record_probe(path, rss_bytes=size_mb * MIB, kv_bytes_per_token=0)
    mark = len(bench.tracker.log)
    _, status = _switch(bench.session, ModelChoice("file", path))
    assert status == "ok" and bench.session.active_model()["label"] == "B"
    released = [] if kept else [f"close {NAME}"]
    assert bench.tracker.log[mark:] == ["close A", *released, "open B"]
    assert bench.state()[0] == ("loaded" if kept else "ready")


def test_a_model_too_big_even_without_the_witness_releases_nothing(tmp_path):
    bench = _loaded(tmp_path, 1200)
    _record_probe(bench.paths["B"], rss_bytes=1001 * MIB, kv_bytes_per_token=0)
    with pytest.raises(SendRefused):
        bench.session.switch_model(ModelChoice("file", bench.paths["B"]))
    assert bench.tracker.open == {"A", NAME}


def test_a_component_releases_the_witness_first_and_a_preview_releases_nothing(tmp_path):
    bench = _loaded(tmp_path, 1200)
    registry = bench.session._load_registry
    assert registry.check_component("X", 260 * MIB, EMBEDDING) is None
    assert bench.tracker.open == {"A", NAME}  # 940 + 260: it fits beside it
    assert registry.check_component("X", 701 * MIB, EMBEDDING) is not None
    assert registry.check_component("X", 700 * MIB, EMBEDDING, preview=True) is None
    assert bench.tracker.open == {"A", NAME}
    assert registry.check_component("X", 700 * MIB, EMBEDDING) is None
    assert bench.tracker.open == {"A"} and registry.holder(LLM_WITNESS) is None
    # The next calculation loads it again when the room is back.
    _run(bench.session, lambda: bench.session.llm_step("a", [], SAMPLING, engine="witness"))
    assert bench.tracker.open == {"A", NAME}


def test_a_window_reload_is_checked_again_once_the_witness_is_released(tmp_path):
    """The witness closed gives back 340 Mo, not the 440 counted: the reload no longer fits, the
    model comes back with its window."""
    bench = _loaded(tmp_path, 1200)
    session = bench.session
    before = session._window
    freed = bench.rss
    session._load_registry._rss = lambda: freed() + (0 if NAME in bench.tracker.open else 100 * MIB)
    # 200 Mo of HarnessLab, 300 of weights and 650 of KV: 1 150 without the witness, 1 250 then.
    _record_probe(bench.paths["A"], rss_bytes=300 * MIB, kv_bytes_per_token=650 * MIB // 8192)
    mark = get_journal().last_seq()
    _, future = session.set_context_window(8192)
    assert future.result() == "restored"
    assert bench.tracker.open == {"A"} and session.state == "idle"
    ended = _of(get_journal().events_since(mark), "model_load_ended")
    assert ended[0]["status"] == "restored"
    assert "A demanderait environ 950 Mo" in ended[0]["reason_text"] and session._window == before


class LazyClassifier:
    """A guardrail's classifier whose model loads at the first `classify`, as the real ones."""

    def __init__(self, bench: Bench) -> None:
        self.bench, self.loaded, self.seen = bench, False, []

    def ensure_loaded(self, on_progress=None, cancel=None) -> None:  # noqa: ANN001
        self.seen.append(NAME in self.bench.tracker.open)
        self.loaded = True

    def classify(self, text: str) -> Classification:
        if not self.loaded:
            self.ensure_loaded()
        return Classification(detected=False, score=0.1, threshold=0.5)


@pytest.mark.parametrize(("budget_mb", "kept"), [(1440, True), (1439, False)])
@pytest.mark.parametrize("install", [False, True])
def test_a_guardrail_load_releases_the_witness_when_memory_lacks(
    tmp_path, budget_mb, kept, install
):
    """200 Mo of HarnessLab, 300 of A, 440 of the witness and 500 for the guardrail: 1 440."""
    bench = _loaded(tmp_path, budget_mb)
    guardrails = bench.session._guardrails
    classifier = LazyClassifier(bench)
    guardrails._factories = {"injection": lambda: classifier}
    guardrails.set_mode("injection", "flag")
    if install:
        guardrails.install_injection(lambda done, total: None)
    (verdict,) = guardrails.check("input", "bonjour")
    assert verdict.status == "active"
    assert classifier.seen == [kept]
    assert bench.state()[0] == ("loaded" if kept else "ready")


def test_the_witness_is_never_offered_as_a_chat_model(monkeypatch):
    root = config.models_dir()
    root.mkdir(parents=True, exist_ok=True)
    for name in (f"{NAME}.gguf", "granite-4.0-350m-Q4_K_M.gguf"):
        (root / name).write_bytes(b"GGUF")
    monkeypatch.setattr(discovery, "_ollama_candidates", lambda: [])
    monkeypatch.setattr(discovery, "_server_candidates", lambda cfg: [])
    listed = {c.name for c in discovery.discover() if c.source == "models_dir"}
    assert listed == {"granite-4.0-350m-Q4_K_M.gguf"}


def test_the_witness_is_never_closed_under_a_calculation(tmp_path, monkeypatch):
    """Another thread's load waits for the calculation's end; the calculation's own thread
    (CodeCarbon, imported within the call) never waits for itself."""
    gate = threading.Event()
    bench = Bench(tmp_path, gate=gate)
    session = bench.cloud()
    own: list[bool] = []
    entered = threading.Event()
    real = bench.witness.complete

    def complete(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        own.append(session._witness.release())
        entered.set()
        return real(*args, **kwargs)

    monkeypatch.setattr(bench.witness, "complete", complete)
    mark = get_journal().last_seq()
    session.llm_generate("a", SAMPLING, engine="witness")
    assert entered.wait(5) and own == [False]
    released: list[bool] = []
    other = threading.Thread(target=lambda: released.append(session._witness.release()))
    other.start()
    other.join(0.2)
    assert other.is_alive() and NAME in bench.tracker.open
    gate.set()
    other.join(5)
    session.join()
    assert released == [True] and bench.tracker.open == set()
    events = get_journal().events_since(mark)
    assert _of(events, "llm_generation_ended")[0]["status"] == "completed"
    assert "".join(t["text"] for t in _of(events, "llm_token")) == "Paris"


def test_a_release_gives_up_when_the_calculation_lasts(tmp_path, monkeypatch):
    monkeypatch.setattr(llm_witness, "RELEASE_WAIT_S", 0.05)
    gate = threading.Event()
    bench = Bench(tmp_path, gate=gate)
    session = bench.cloud()
    session.llm_generate("a", SAMPLING, engine="witness")
    while not bench.witness.calls:
        time.sleep(0.01)
    assert session._witness.release() is False and NAME in bench.tracker.open
    gate.set()
    session.join()
    assert session._witness.release() is True
    assert session._witness.release() is False  # nothing left to release


def test_the_session_closes_the_witness(tmp_path):
    bench = _loaded(tmp_path, 4000)
    bench.session.close()
    assert bench.tracker.open == set()


def test_a_base_measured_with_the_witness_goes_down_with_it():
    """The active model loaded after the witness: its base (640 Mo) held the witness's 440."""
    rss = [940 * MIB]
    registry = LoadRegistry(1000 * MIB, 0, rss_fn=lambda: rss[0])
    registry.releasable[LLM_WITNESS] = lambda: False
    registry.grant("témoin", 640 * MIB, LLM_WITNESS, share=440 * MIB)
    registry.grant("A", 300 * MIB, GENERATIVE, share=300 * MIB, base=640 * MIB)
    assert registry.check("B", 800 * MIB) is None  # 200 without both
    assert registry.check("B", 801 * MIB) is not None
    registry.release(LLM_WITNESS)
    rss[0] = 500 * MIB
    assert registry.check("B", 800 * MIB) is None
    assert registry.check("B", 801 * MIB) is not None


def _workshop(budget_mb: int, held: tuple[str, ...] = ()) -> tuple[LoadRegistry, set, list]:
    """S24: 200 Mo of HarnessLab, then `grand` (2 200), `moyen` (1 100) and the witness (440)."""
    shares = {"grand": 2200, "moyen": 1100, LLM_WITNESS: 440}
    loaded, left = set(shares), []
    registry = LoadRegistry(
        budget_mb * MIB, 0, rss_fn=lambda: (200 + sum(shares[s] for s in loaded)) * MIB
    )

    def leave(slot: str) -> bool:
        left.append(slot)
        if slot in held:
            return False
        loaded.discard(slot)
        registry.release(slot)
        return True

    for slot, share in shares.items():
        registry.releasable[slot] = lambda slot=slot: leave(slot)
        registry.grant(slot, share * MIB, slot)
    return registry, loaded, left


@pytest.mark.parametrize(
    ("cost_mb", "left"),
    [
        (60, []),
        (61, ["grand"]),
        (2260, ["grand"]),
        (2261, ["grand", "moyen"]),
        (3360, ["grand", "moyen"]),
        (3361, ["grand", "moyen", LLM_WITNESS]),
        (3800, ["grand", "moyen", LLM_WITNESS]),
    ],
)
def test_the_larger_models_leave_first_and_only_as_many_as_needed(cost_mb, left):
    """4 000 Mo of budget, 3 940 taken."""
    registry, _, gone = _workshop(4000)
    assert registry.check_component("X", cost_mb * MIB, EMBEDDING, preview=True) is None
    assert gone == []
    assert registry.check_component("X", cost_mb * MIB, EMBEDDING) is None
    assert gone == left


def test_a_load_too_big_without_all_of_them_releases_none():
    registry, loaded, gone = _workshop(4000)
    assert registry.check_component("X", 3801 * MIB, EMBEDDING) is not None
    assert registry.shortfall(3801 * MIB, preview=False) == MIB
    assert gone == [] and len(loaded) == 3


def test_a_model_held_by_a_calculation_stays_and_the_next_one_leaves():
    registry, loaded, gone = _workshop(4000, held=("grand",))
    assert registry.check_component("X", 1000 * MIB, EMBEDDING) is None
    assert gone == ["grand", "moyen"] and loaded == {"grand", LLM_WITNESS}


def test_the_memory_is_counted_while_another_thread_loads():
    """The routes read the registry while the worker grants and releases."""
    registry, _, _ = _workshop(4000)
    for n in range(300):
        registry.releasable[f"m{n}"] = lambda: False
        registry.grant(f"m{n}", 0, f"m{n}")
    over, failed = threading.Event(), []

    def move() -> None:
        while not over.is_set():
            registry.grant("X", 0, "x")
            registry.release("x")

    worker = threading.Thread(target=move)
    before = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    worker.start()
    try:
        for _ in range(2000):
            registry.shortfall(MIB)
    except RuntimeError as exc:
        failed.append(str(exc))
    finally:
        over.set()
        worker.join()
        sys.setswitchinterval(before)
    assert failed == []


def test_a_base_goes_down_by_each_model_it_held_and_by_no_other():
    """The active model loaded beside `grand` and the witness, `moyen` come later."""
    registry, loaded, _ = _workshop(4000)
    registry.releasable["moyen"]()
    registry.grant("A", 300 * MIB, GENERATIVE, share=300 * MIB, base=2840 * MIB)
    registry.grant("moyen", 1100 * MIB, "moyen")
    grant = registry.granted()
    assert grant.base_with == {"grand", LLM_WITNESS}
    registry.release("moyen")
    assert grant.base == 2840 * MIB
    registry.releasable["grand"]()
    assert (grant.base, grant.base_with) == (640 * MIB, {LLM_WITNESS})
    registry.releasable[LLM_WITNESS]()
    assert (grant.base, grant.base_with) == (200 * MIB, frozenset()) and loaded == set()


# ---------- the declaration and the download ----------


def test_the_declaration_is_read_strictly_from_the_toml_alone():
    config.data_dir().mkdir(parents=True, exist_ok=True)
    (config.data_dir() / "settings.json").write_text(
        '{"llm_lab": {"witness": {"load_path": "other.gguf"}, "kept": 1}}', encoding="utf-8"
    )
    cfg = config.load_config()
    model, reason = cfg.llm_witness
    assert reason is None and model.load_path == f"{NAME}.gguf" and cfg.get("llm_lab", "kept") == 1
    assert model.load_file.size == 378138016

    shipped = cfg.get("llm_lab", "witness")
    broken = config.Config(values={"llm_lab": {"witness": shipped | {"backend": "x"}}})
    model, reason = broken.llm_witness
    assert model is None and "[llm_lab.witness] est invalide (backend)" in reason
    model, reason = config.Config(values={}).llm_witness
    assert model is None and "[llm_lab.witness] de harness-lab.toml est absente" in reason
    session = AppSession(config.Config(values={}))
    witness = session.lab_state()["witness"]
    assert (witness["state"], witness["reason_text"]) == ("refused", reason)
    assert witness["id"] is witness["size_mb"] is witness["download"] is None


def test_the_larger_models_are_shipped_and_read_from_the_toml_alone():
    """S24: two at most, in the screen's order, never settings.json's."""
    config.data_dir().mkdir(parents=True, exist_ok=True)
    (config.data_dir() / "settings.json").write_text(
        '{"llm_lab": {"layer_models": [], "kept": 1}}', encoding="utf-8"
    )
    cfg = config.load_config()
    models, errors = cfg.llm_layer_models
    assert errors == [] and cfg.get("llm_lab", "kept") == 1
    assert [(m.id, m.license, m.cost_mb, m.share_mb, m.load_file.size) for m in models] == [
        ("granite-4.0-1b-q4_k_m", "Apache-2.0", 1400, 1100, 1023645440),
        ("granite-4.2-3b-q4_k_m", "Apache-2.0", 2700, 2200, 2244011552),
    ]
    for model in models:
        assert "/resolve/main/" not in model.load_file.url and len(model.load_file.sha256) == 64


def test_an_invalid_larger_model_leaves_the_others_and_the_witness():
    lab = config.load_config().get("llm_lab")
    first, second = lab["layer_models"]
    entries = [
        first | {"share_mb": 1400},  # the bound: as much as the cost
        second | {"cost_mb": 0},
        second | {"id": lab["witness"]["id"]},
        first,
        second | {"share_mb": 2701},
        "x",
        second,
    ]
    cfg = config.Config(values={"llm_lab": lab | {"layer_models": entries}})
    models, errors = cfg.llm_layer_models
    assert [m.id for m in models] == [first["id"], second["id"]]
    assert cfg.llm_witness[1] is None
    assert [str(e).split(" de [[")[0] for e in errors] == [
        f"Indisponible : le modèle « {second['id']} »",
        f"Indisponible : l'identifiant « {lab['witness']['id']} »",
        f"Indisponible : l'identifiant « {first['id']} »",
        f"Indisponible : le modèle « {second['id']} »",
        "Indisponible : le modèle « #6 »",
    ]
    assert "est invalide (cost_mb)" in errors[0] and "est déjà pris" in errors[1]
    assert config.Config(values={}).llm_layer_models == ([], [])


def test_the_download_is_asked_shown_and_makes_the_witness_ready(tmp_path):
    asked: list[str] = []
    answer = threading.Event()

    def hub(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        answer.wait(5)
        return httpx.Response(200, content=DATA)

    bench = Bench(tmp_path, file=None, transport=httpx.MockTransport(hub))
    session = bench.cloud()
    mark = get_journal().last_seq()
    assert session.download_model("llm_witness").startswith("Téléchargement du modèle témoin :")
    state, reason = bench.state()
    assert state == "downloading" and reason.startswith("Téléchargement du modèle témoin :")
    with pytest.raises(SendRefused):
        session.llm_step("a", [], SAMPLING, engine="witness")
    answer.set()
    for thread in threading.enumerate():
        if thread.name == "harness-lab-download":
            thread.join(10)
    assert bench.path.read_bytes() == DATA and bench.state() == ("ready", None)
    assert len(asked) == 1 and "/ibm-granite/granite-4.0-350m-GGUF/resolve/" in asked[0]
    done = [e for e in get_journal().events_since(mark) if e.kind == "effect_applied"]
    assert [e.context_id for e in done] == ["llm"]
    with pytest.raises(SendRefused, match="Rien à télécharger"):
        session.download_model("llm_witness")


# ---------- the real file ----------


@pytest.mark.model
def test_the_real_witness_beside_a_cloud_model(real_models_dir, monkeypatch):
    if not (real_models_dir / f"{NAME}.gguf").is_file():
        pytest.skip(f"{NAME}.gguf is not in HARNESS_LAB_TEST_MODELS_DIR")
    monkeypatch.setattr(config, "models_dir", lambda: real_models_dir)
    provider = Provider(sse(delta(content="ok"), delta("stop")))
    session = AppSession(config.load_config(), cloud_factory=provider.factory)
    entry = session.cfg.cloud_model("groq")
    config.write_api_key(entry.id, entry.host, SecretStr(SENTINEL))
    session.boot_cloud(entry).result()
    greedy = Sampling(0.0, 0, 1.0, 0.0)
    prompt = "La capitale de la France est la ville de"
    try:
        events = _run(session, lambda: session.llm_step(prompt, [], greedy, engine="witness"))
        (token,) = _of(events, "llm_token")
        assert token["text"] == " Paris" and len(token["candidates"]) == 5
        assert session.lab_state()["witness"]["state"] == "loaded"
        base = session._load_registry.baseline()
        events = _run(
            session, lambda: session.llm_compare(prompt, greedy, greedy, engine="witness")
        )
        lanes = {"llm2.a": "", "llm2.b": ""}
        for token in _of(events, "llm_token"):
            assert len(token["candidates"]) >= 5
            lanes[token["request_id"]] += token["text"]
        assert lanes["llm2.a"] == lanes["llm2.b"] and lanes["llm2.a"].startswith(" Paris")
        assert session._witness.release() is True
        assert base - session._load_registry.baseline() > 100 * MIB
        assert provider.requests == []
    finally:
        session.close()


def test_each_text_of_the_witness_s_comparison_stops_at_forty_tokens(tmp_path):
    """S6: two short texts side by side; the output reserve (512) is not asked of the witness."""
    bench = Bench(tmp_path, output="x" * 100)
    session = bench.local()
    events = _run(session, lambda: session.llm_compare("a", SAMPLING, SAMPLING, engine="witness"))
    tokens = [t["request_id"] for t in _of(events, "llm_token")]
    assert (tokens.count("llm1.a"), tokens.count("llm1.b")) == (40, 40)
    assert [e["status"] for e in _of(events, "llm_generation_ended")] == ["limit", "limit"]


# ---------- T6: the download at stage 1 too ----------

PARTS = ("box", "reason", "download", "stop", "error")

BOXES_HARNESS = """
const nodes = {};
const $ = (id) => (nodes[id] ??= {
  id, hidden: true, textContent: "", attrs: {}, writes: 0,
  getAttribute(name) { return this.attrs[name] ?? null; },
  setAttribute(name, value) { this.attrs[name] = value; },
  contains(other) { return Boolean(other) && other.id.startsWith(this.id.replace(/box$/, "")); },
  focus() { document.activeElement = this; },
});
const document = { activeElement: null };
const store = {
  witness: null, witnessNotice: "", witnessNoticeSeq: 0, lastSeq: 0, step: {}, dist: {},
};
const exampleMode = () =>
  Boolean(store.witness) && !["ready", "loaded"].includes(store.witness.state);
const witnessBusy = () => (store.witness.state === "downloading" ? "busy" : null);
const markBlocked = (control, blocked) => { control.blocked = blocked; };
$("input-witness-reason").attrs.role = "status";
const out = [];
"""


def test_the_two_stages_have_the_same_box_under_their_own_ids():
    page = (STATIC_DIR / "llm.html").read_text(encoding="utf-8")
    ids = re.findall(r'\sid="([^"]+)"', page)
    assert len(ids) == len(set(ids))
    stage_1 = page.split('id="stage-input"', 1)[1].split('id="stage-transfo"', 1)[0]
    stage_3 = page.split('id="stage-output"', 1)[1]
    for part in PARTS:
        assert f'id="input-witness-{part}"' in stage_1, part
        assert f'id="witness-{part}"' in stage_3, part
    assert stage_1.index('id="tokenize-button"') < stage_1.index('id="input-witness-box"')
    # One live region only for one sentence: stage 1's box.
    assert 'id="input-witness-reason" role="status"' in stage_1
    assert 'id="input-witness-error" role="alert"' in stage_1
    assert 'id="witness-reason"></p>' in stage_3
    assert 'id="witness-error" hidden></p>' in stage_3


@pytest.mark.parametrize(
    ("lang", "said"),
    [
        ("fr", "Découpage indisponible : le modèle témoin ne peut pas calculer."),
        ("en", "Splitting unavailable: the reference model cannot compute."),
        ("de", "Zerlegung nicht möglich: Das Referenzmodell kann nicht rechnen."),
    ],
)
def test_stage_1_no_longer_sends_to_stage_3(lang, said):
    content = llm_lab.load_lab_content(lang).model_dump()
    assert content["tokenization"]["witness_missing_text"] == said
    for text in (
        content["tokenization"]["witness_missing_text"],
        content["compare"]["missing_text"],
    ):
        assert not re.search(r"(étape|step|stage|schritt) 3", text, re.IGNORECASE), text


@pytest.mark.skipif(
    not shutil.which("node") and not os.environ.get("CI"), reason="node indisponible sur ce poste"
)
def test_the_last_failure_is_dropped_by_a_newer_state_only(tmp_path):
    """T6: a failure stays through a late answer of the download, and is over with a new
    attempt or once the witness is there."""
    source = (STATIC_DIR / "llm.js").read_text(encoding="utf-8")
    start = "function noteWitness(why) {"
    code = start + source.split(start, 1)[1].split("let witnessAsked", 1)[0]
    script = """
const at = (state, seq) => { setWitness({ state }, seq); out.push(store.witnessNotice); };
const fail = (seq) => { store.lastSeq = seq; noteWitness("échec"); };
fail(10);
at("downloading", 9);
at("absent", 11);
at("refused", 12);
at("downloading", 13);
fail(20);
at("ready", 21);
at("absent", 22);
"""
    path = tmp_path / "notice.mjs"
    path.write_text(
        BOXES_HARNESS + code + script + "console.log(JSON.stringify(out));\n", encoding="utf-8"
    )
    done = subprocess.run(
        [shutil.which("node") or "node", str(path)],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == ["échec", "échec", "échec", "", "", ""]


@pytest.mark.skipif(
    not shutil.which("node") and not os.environ.get("CI"), reason="node indisponible sur ce poste"
)
def test_one_function_draws_both_boxes_and_the_focus_follows(tmp_path):
    source = (STATIC_DIR / "llm.js").read_text(encoding="utf-8")
    start = "const WITNESS_BOXES = ["
    code = start + source.split(start, 1)[1].split("async function downloadWitness()", 1)[0]
    script = """
const parts = ["box", "reason", "download", "stop", "error"];
const look = () => ["input-", ""].map((p) => parts.map((k) => {
  const n = $(p + "witness-" + k);
  return [n.hidden, n.textContent, n.blocked ?? null];
}));
const offer = { target: "llm_witness", label_text: "Télécharger (378 Mo)" };
const draw = (state, reason_text, download, focus) => {
  store.witness = { state, reason_text, download };
  if (focus) $(focus).focus();
  renderWitness();
  out.push([look(), document.activeElement?.id ?? null]);
};
draw("absent", "absent", offer);
draw("downloading", "40 %", null, "input-witness-download");
out.push($("input-witness-reason").attrs["aria-live"]);
draw("absent", "absent", offer);
draw("downloading", "40 %", null, "witness-download");
draw("ready", null, null);
draw("absent", "absent", offer);
draw("ready", null, null, "input-witness-download");
store.witnessNotice = "échec";
draw("refused", "mémoire insuffisante", null);
"""
    path = tmp_path / "boxes.mjs"
    path.write_text(
        BOXES_HARNESS + code + script + "console.log(JSON.stringify(out));\n", encoding="utf-8"
    )
    done = subprocess.run(
        [shutil.which("node") or "node", str(path)],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    absent, loading, live, back, loading_3, ready_3, _, ready_1, refused = json.loads(done.stdout)
    for drawn in (absent, loading, back, loading_3, refused):
        (first, third), _focus = drawn
        assert [n[:2] for n in first] == [n[:2] for n in third]
    box, reason, download, stop, error = absent[0][0]
    assert box[0] is False and reason[1] == "absent"
    assert download == [False, "Télécharger (378 Mo)", False]
    assert stop[0] is True and error[0] is True
    assert loading[0][0][2][0] is True and loading[0][0][3][0] is False and live == "off"
    assert [loading[1], back[1], loading_3[1]] == [
        "input-witness-stop",
        "input-witness-download",
        "witness-stop",
    ]
    assert ready_3[1] == "llm-step-button" and ready_1[1] == "tokenize-button"
    assert ready_1[0][0][0][0] is True and ready_1[0][1][0][0] is True
    # Refused for lack of memory: said, with neither button.
    box, reason, download, stop, error = refused[0][0]
    assert box[0] is False and reason[1] == "mémoire insuffisante"
    assert download[0] is True and stop[0] is True and error[:2] == [False, "échec"]
