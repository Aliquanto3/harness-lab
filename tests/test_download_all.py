"""S20: « Tout télécharger » (`download_all`), the queue the session holds over `download_model`'s
download. `httpx.MockTransport`: nothing leaves the machine."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import threading
from importlib.machinery import ModuleSpec
from types import ModuleType, SimpleNamespace

import httpx
import pytest
from fake_engine import FakeEngine
from test_rag import MODEL_SIZE, build, rag_config
from test_rag_download import client_of, download_session, wait_download

from harness_lab import config
from harness_lab.bricks.registry import BRICKS
from harness_lab.session import download_batch
from harness_lab.session.app_session import AppSession, SendRefused
from harness_lab.trace.journal import get_journal

HUB = "https://huggingface.co/demo/resolve/main"
EMBED, RERANK = "rag_embedding", "rag_reranker"
LAB_A, LAB_B = "rag_lab_embedding:lab-a", "rag_lab_embedding:lab-b"
FILES = {  # target -> (file, size): the registry's order is embeddings, then rerankers
    EMBED: ("embedding/fake.gguf", MODEL_SIZE),
    LAB_A: ("embedding/lab-a.gguf", 700),
    LAB_B: ("embedding/lab-b.gguf", 600),
    RERANK: ("reranker/rerank.gguf", 500),
}
ORDER = [EMBED, LAB_A, LAB_B, RERANK]


def _files(path: str, size: int, **extra) -> list[dict]:
    return [{"url": f"{HUB}/{path}", "path": path, "size": size} | extra]


def _model(model_id: str, target: str, **extra) -> dict:
    path, size = FILES[target]
    return {
        "id": model_id,
        "backend": "llama_cpp",
        "label_text": f"Modèle {model_id}",
        "license": "MIT",
        "max_tokens": 512,
        "load_path": path,
        "files": _files(path, size),
    } | extra


def values(index) -> dict:
    out = rag_config(index)
    path, size = FILES[EMBED]
    out["rag"]["embedding"]["files"] = _files(path, size)
    out["rag"]["reranker"] = _model("rerank", RERANK)
    out["rag_lab"] = {
        "embeddings": [_model("lab-a", LAB_A, dims=64), _model("lab-b", LAB_B, dims=64)]
    }
    return out


class Hub:
    """Serves each declared file at its size; `fail`: these answer 500; `gates`: these wait."""

    def __init__(self, fail: tuple[str, ...] = (), gates: dict[str, threading.Event] | None = None):
        self.fail, self.gates = fail, gates or {}
        self.urls: list[str] = []
        self.asked: dict[str, threading.Event] = {t: threading.Event() for t in FILES}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.urls.append(str(request.url))
        for target, (path, size) in FILES.items():
            if str(request.url) == f"{HUB}/{path}":
                self.asked[target].set()
                if target in self.gates:
                    assert self.gates[target].wait(timeout=10)
                if target in self.fail:
                    return httpx.Response(500)
                return httpx.Response(200, content=b"x" * size)
        return httpx.Response(404)


@pytest.fixture
def index(tmp_path):
    path = tmp_path / "rag_index.sqlite"
    build(path)
    return path


@pytest.fixture(autouse=True)
def packages(monkeypatch):
    """The extras said installed, through `sys.modules` (`find_spec` reads it first: a stub's
    `__spec__`, or `None` for an absent package)."""

    def play(name: str, present: bool) -> None:
        stub = ModuleType(name)
        stub.__spec__ = ModuleSpec(name, None)
        monkeypatch.setitem(sys.modules, name, stub if present else None)

    for name in (
        *("onnxruntime", "tokenizers", "spacy", "fr_core_news_sm", "headroom"),
        *("presidio_analyzer", "presidio_anonymizer"),
    ):
        play(name, True)
    return play


def _session(index, hub, extra: dict | None = None):
    session, _ = download_session(values(index) | (extra or {}), hub)
    return session


def _path(target: str):
    return config.models_dir() / FILES[target][0]


def _batch(session) -> dict:
    return session.other_models_view()["batch"]


def test_the_header_says_the_count_and_the_computed_total_before_starting(index):
    session = _session(index, Hub())
    batch = _batch(session)
    assert batch["count"] == 4 and batch["progress"] is None and batch["summary"] is None
    # 1000 + 700 + 600 + 500 bytes: under 100 MB, said in MB, rounded up to 1.
    assert batch["header_text"] == "4 modèles à télécharger, environ 1 Mo en tout."
    session.close()


@pytest.mark.parametrize(
    ("size", "lang", "text"),
    [
        (99_000_000, "fr", "99 Mo"),
        (100_000_000, "fr", "0,1 Go"),
        (2_140_000_000, "fr", "2,1 Go"),
        (2_140_000_000, "en", "2.1 GB"),
    ],
)
def test_the_total_switches_to_gigabytes(size, lang, text):
    assert download_batch.size_text(size, lang) == text


def test_the_queue_takes_them_one_by_one_and_a_failure_does_not_stop_it(index):
    gate = threading.Event()
    hub = Hub(fail=(LAB_A,), gates={LAB_A: gate})
    session = _session(index, hub)
    mark = get_journal().last_seq()

    reason = session.download_all()
    assert reason == "Tout télécharger : modèles à la suite (4)."
    assert hub.asked[LAB_A].wait(timeout=10)
    # The second of four, the first already on the disk, the third not asked.
    batch = _batch(session)
    assert batch["progress"] == {
        "index": 2,
        "count": 4,
        "key": "embedding:lab-a",
        "position_text": "2 sur 4 : Modèle lab-a",
    }
    assert session.reason_text.render("fr").startswith(
        "2 sur 4 · Téléchargement du modèle d'embedding : 0 %"
    )
    assert _path(EMBED).is_file() and not hub.asked[LAB_B].is_set()
    gate.set()
    wait_download(session)

    assert [u.removeprefix(f"{HUB}/") for u in hub.urls] == [FILES[t][0] for t in ORDER]
    assert [_path(t).is_file() for t in ORDER] == [True, False, True, True]
    events = get_journal().events_since(mark)
    states = [e.payload for e in events if e.kind == "session_state"]
    # `download` for the whole queue: one way in, one way out.
    changes = [
        s["state"] for i, s in enumerate(states) if not i or s["state"] != states[i - 1]["state"]
    ]
    assert changes == ["download", "idle"]
    positions = [s["download_batch"]["index"] for s in states if s.get("download_batch")]
    assert sorted(set(positions)) == [1, 2, 3, 4]
    assert states[-1]["download_batch"] is None
    assert len([e for e in events if e.kind == "harness_error"]) == 1

    batch = _batch(session)
    assert batch["summary"] == {
        "text": "Tout télécharger, modèles téléchargés : 3 sur 4. Échec : Modèle lab-a.",
        "failed_keys": ["embedding:lab-a"],
    }
    assert batch["count"] == 1 and batch["progress"] is None
    assert batch["header_text"] == "1 modèle à télécharger, environ 1 Mo en tout."
    session.close()


def test_stop_ends_the_current_file_keeps_the_finished_ones_and_starts_no_other(index):
    gate = threading.Event()
    hub = Hub(gates={LAB_A: gate})
    session = _session(index, hub)
    session.download_all()
    assert hub.asked[LAB_A].wait(timeout=10)

    assert session.stop() is True
    gate.set()
    wait_download(session)

    assert [_path(t).is_file() for t in ORDER] == [True, False, False, False]
    assert not _path(LAB_A).with_name("lab-a.gguf.part").exists()
    assert not hub.asked[LAB_B].is_set() and not hub.asked[RERANK].is_set()
    assert session.state == "idle"
    assert _batch(session)["summary"] == {
        "text": (
            "Tout télécharger, modèles téléchargés : 1 sur 4. Arrêté : les modèles finis restent."
        ),
        "failed_keys": [],
    }
    session.close()


def test_a_second_click_does_not_double_the_queue(index):
    gate = threading.Event()
    hub = Hub(gates={EMBED: gate})
    session = _session(index, hub)
    session.download_all()
    with pytest.raises(SendRefused):
        session.download_all()
    with pytest.raises(SendRefused):
        session.download_model(RERANK)
    gate.set()
    wait_download(session)
    assert len(hub.urls) == 4
    session.close()


def test_the_room_for_the_whole_queue_is_checked_before_anything_starts(index, monkeypatch):
    hub = Hub()
    session = _session(index, hub)
    # Room for the first model alone, not for the 2 800 bytes of the four.
    monkeypatch.setattr(shutil, "disk_usage", lambda path: SimpleNamespace(free=MODEL_SIZE + 1))
    with pytest.raises(SendRefused) as refused:
        session.download_all()
    text = refused.value.reason_text.render("fr")
    assert text.startswith("Place insuffisante : 1 Mo à télécharger en tout, 0 Mo libres dans ")
    assert "Rien n'a été lancé" in text
    assert hub.urls == [] and session.state == "idle"
    session.close()


def test_a_revision_or_sha256_mismatch_fails_that_model_only(index):
    """The queue is `download_model`'s own download: the declared sha256 is checked."""
    over = values(index)
    over["rag_lab"]["embeddings"][0]["files"][0]["sha256"] = hashlib.sha256(b"else").hexdigest()
    hub = Hub()
    session, _ = download_session(over, hub)
    session.download_all()
    wait_download(session)
    assert not _path(LAB_A).exists() and _path(RERANK).is_file()
    assert _batch(session)["summary"]["failed_keys"] == ["embedding:lab-a"]
    session.close()


def test_a_single_download_drops_the_last_queue_outcome(index):
    session = _session(index, Hub(fail=(LAB_A,)))
    session.download_all()
    wait_download(session)
    assert _batch(session)["summary"] is not None
    session.download_model(LAB_A)
    wait_download(session)
    assert _batch(session)["summary"] is None
    session.close()


def test_nothing_left_is_refused(index):
    session = _session(index, Hub())
    session.download_all()
    wait_download(session)
    batch = _batch(session)
    assert batch["count"] == 0 and batch["header_text"] is None
    with pytest.raises(SendRefused) as refused:
        session.download_all()
    assert refused.value.reason_text.render("fr").startswith("Rien à télécharger d'un seul geste")
    session.close()


def test_the_route_starts_the_queue_and_answers_409_while_it_runs(index):
    gate = threading.Event()
    session = _session(index, Hub(gates={EMBED: gate}))
    client = client_of(session)
    headers = {"origin": "http://127.0.0.1:8421", "content-type": "application/json"}
    started = client.post("/api/intentions/download_all", headers=headers)
    assert started.status_code == 200
    assert started.json() == {
        "started": True,
        "reason_text": "Tout télécharger : modèles à la suite (4).",
    }
    assert client.post("/api/intentions/download_all", headers=headers).status_code == 409
    gate.set()
    wait_download(session)
    session.close()


# ---------- what the queue leaves out ----------


def test_a_licence_a_missing_extra_and_a_role_taken_by_the_cloud_are_left_out(
    index, monkeypatch, packages
):
    shipped = config.load_config()
    guards = [m.model_dump(mode="json", exclude_none=True) for m in shipped.guardrail_models[0]]
    classifier = shipped.rag_lab_decision_classifier[0].model_dump(mode="json", exclude_none=True)
    over = values(index)
    over["guardrails"] = {"models": guards}
    over["net"] = {"allowed_hosts": shipped.get("net", "allowed_hosts")}
    over["rag_lab"]["decision"] = {"classifier": classifier}
    session, _ = download_session(over, Hub())
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-saved-never-shown")

    batch = _batch(session)
    excluded = {x["key"]: x["reason_text"] for x in batch["excluded"]}
    injection = f"guardrail:{config.PROMPT_GUARD_ID}"
    decision = f"decision:{classifier['id']}"
    assert set(excluded) == {injection, decision}
    assert excluded[injection].startswith("Licence à accepter")
    assert excluded[decision].startswith("Rôle tenu par l'API de décision d'OpenRouter")
    assert batch["count"] == 6  # the four, the toxicity classifier and, S15, NeuralTrust
    assert "sk-or-v1" not in json.dumps(session.other_models_view())

    # Without the key, the local classifier is taken; without its extra, left out with why.
    monkeypatch.delenv("OPENROUTER_API_KEY")
    assert batch["count"] + 1 == _batch(session)["count"]
    packages("tokenizers", False)
    out = {x["key"]: x["reason_text"] for x in _batch(session)["excluded"]}
    assert out[decision].startswith("Non installé sur ce poste")
    session.close()


def test_prompt_guard_is_never_fetched_by_the_queue(index):
    shipped = config.load_config()
    over = values(index)
    over["guardrails"] = {
        "models": [
            m.model_dump(mode="json", exclude_none=True) for m in shipped.guardrail_models[0]
        ]
    }
    over["net"] = {"allowed_hosts": shipped.get("net", "allowed_hosts")}
    hub = Hub()
    session, _ = download_session(over, hub)
    session.download_all()
    wait_download(session)
    # No address of a model with a licence: Meta's probe, nor any copy of its weights.
    assert not any("meta-llama" in url.lower() for url in hub.urls)
    free = "https://huggingface.co/Ali-quanto/prompt-guard-oss-small-int8/resolve/"
    guards = [url for url in hub.urls if "prompt-guard" in url.lower()]
    assert [url for url in guards if not url.startswith(free)] == []
    gated = [m for m in session.cfg.guardrail_models[0] if m.gated_probe]
    assert [m.id for m in gated] == [config.PROMPT_GUARD_ID]
    assert not {f.url for m in gated for f in m.files} & set(hub.urls)
    # S15: the injection model that asks for no licence is taken, by its published address.
    assert any("/Ali-quanto/prompt-guard-oss-small-int8/resolve/" in url for url in hub.urls)
    session.close()


@pytest.mark.parametrize(
    ("absent", "left_out"),
    [
        (
            "guardrails",
            {
                "guardrail:neuraltrust-prompt-guard-small",
                "guardrail:distilbert-multilingual-toxicity",
            },
        ),
        ("rag", {"embedding:fake-embedding", "reranking:rerank"}),
    ],
)
def test_a_model_whose_brick_is_absent_is_left_out_with_its_reason(index, absent, left_out):
    """The registry declares it, the session refuses its target: listed, never an error 500."""
    shipped = config.load_config()
    over = values(index)
    over["guardrails"] = {
        "models": [
            m.model_dump(mode="json", exclude_none=True) for m in shipped.guardrail_models[0]
        ]
    }
    over["net"] = {"allowed_hosts": shipped.get("net", "allowed_hosts")}
    session = AppSession(
        config.Config(values=over),
        engine_factory=lambda path, n_ctx: FakeEngine(output="Bonjour."),
        bricks=[b for b in BRICKS if b.id != absent],
    )
    answer = client_of(session).get("/api/other_models")
    assert answer.status_code == 200
    reasons = {x["key"]: x["reason_text"] for x in answer.json()["batch"]["excluded"]}
    unserved = "Aucune brique de cette session ne se sert de ce modèle."
    assert {key for key, text in reasons.items() if text == unserved} == left_out
    session.close()


def test_a_stopped_queue_starts_again_with_what_is_left(index):
    gate = threading.Event()
    hub = Hub(gates={LAB_A: gate})
    session = _session(index, hub)
    session.download_all()
    assert hub.asked[LAB_A].wait(timeout=10)
    session.stop()
    gate.set()
    wait_download(session)

    assert session.download_all() == "Tout télécharger : modèles à la suite (3)."
    wait_download(session)
    assert [_path(t).is_file() for t in ORDER] == [True, True, True, True]
    assert _batch(session)["summary"] == {
        "text": "Tout télécharger, modèles téléchargés : 3 sur 3.",
        "failed_keys": [],
    }
    session.close()


def test_a_key_saved_from_the_tab_serves_the_decision_card_and_the_llm_tab(index):
    """The Décision card sends the LLM tab's intention: one slot, never repeated back. The
    provider's list read that follows is stopped by the tests' network guard."""
    secret = "sk-or-v1-typed-in-the-card-0123456789"
    providers = {"providers": config.load_config().get("cloud", "providers")}
    session, _ = download_session(values(index) | {"cloud": providers}, Hub())
    client = client_of(session)
    headers = {"origin": "http://127.0.0.1:8421"}

    def card():
        models = session.other_models_view()["models"]
        return next(m for m in models if m["key"] == "decision:openrouter")

    assert card()["state"] == "unavailable"
    answer = client.post(
        "/api/intentions/set_provider_key",
        json={"provider": "openrouter", "key": secret},
        headers=headers,
    )
    assert answer.status_code == 200 and secret not in answer.text
    assert answer.json()["provider"]["key_state"] == "stored"  # what the LLM tab draws
    assert card()["state"] == "available"
    assert secret not in json.dumps(session.other_models_view())
    assert secret not in json.dumps([e.payload for e in get_journal().events_since(0)])
    session.close()
