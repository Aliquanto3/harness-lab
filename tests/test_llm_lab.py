"""Story 29: the « LLM nu » screen (context `llm`, no turn), one test per row of the I/O matrix
where it can run without a real model: `FakeEngine`, the servers' simulated transport, a
synthetic GGUF header, a scripted cloud provider."""

from __future__ import annotations

import json
import random
import re
import shutil
import threading
import time
from dataclasses import replace

import httpx
import pytest
import yaml
from fake_engine import FakeEngine, booted_session
from gguf_writer import write_gguf
from starlette.testclient import TestClient
from test_cloud import Provider, _cloud_session, delta, sse
from test_model_servers import GIB, LLAMA_URL, FakeServer, _booted, _candidate, _session
from test_probe import LFM3_1_7B

from harness_lab import config
from harness_lab.cloud import chat_fields
from harness_lab.models import gguf_meta, servers
from harness_lab.models.candidates import (
    TOP,
    candidates_from_logits,
    distribution,
    draw_index,
    dropped_by,
    top_from_logits,
)
from harness_lab.models.engine import EngineMetadata, Sampling
from harness_lab.session import llm_lab
from harness_lab.session.app_session import (
    CANDIDATES,
    AppSession,
    DistributionMissing,
    SendRefused,
)
from harness_lab.session.diagnostic import DiagnosticSession
from harness_lab.trace.journal import get_journal
from harness_lab.web.app import STATIC_DIR as _STATIC_DIR
from harness_lab.web.app import create_app

ORIGIN = {"Origin": "http://127.0.0.1:8420"}
TEXT = "Bonjour <|im_end|> 🙂"


def _lab(session, run) -> list:
    """The events of the screen's context emitted while `run` ran, the worker joined."""
    mark = get_journal().last_seq()
    run()
    session.join()
    return [e for e in get_journal().events_since(mark) if e.context_id == "llm"]


def _tokenized(session, text: str = TEXT) -> dict:
    events = _lab(session, lambda: session.llm_tokenize(text))
    found = [e for e in events if e.kind == "llm_tokenized"]
    assert len(found) == 1, [(e.kind, e.payload) for e in events]
    envelope = found[0]
    assert envelope.turn_id is None and envelope.step_id == envelope.payload["request_id"]
    return envelope.payload


# ---------- pure functions ----------


def test_token_rows_mark_the_specials_cap_at_512_and_show_partial_bytes():
    ids = list(range(600))
    pieces = [b"<|im_end|>", "é".encode()[:1], b" a"] + [b"x"] * 597
    rows, more = llm_lab.token_rows(ids, pieces, ("<|im_end|>",))
    assert len(rows) == 512 and more == 88
    assert rows[0] == {"id": 0, "text": "<|im_end|>", "special": True}
    assert rows[1]["text"] == "⟨C3⟩" and not rows[1]["special"]  # half a character
    assert rows[2] == {"id": 2, "text": " a", "special": False}
    assert llm_lab.token_rows([1, 2], [b"a", b"b"], ())[1] == 0


def test_dimensions_from_a_synthetic_gguf_header(tmp_path):
    path = write_gguf(
        tmp_path / "qwen.gguf",
        {
            "general.architecture": "qwen35",
            "qwen35.embedding_length": 2048,
            "qwen35.block_count": 24,
            "qwen35.attention.head_count": [16, 16, 8, 16],  # one value per layer
        },
    )
    dims = gguf_meta.dimensions_from_header(gguf_meta.read_metadata(path))
    assert dims == {
        "embedding_length": 2048,
        "layer_count": 24,
        "head_count": 16,
        "context_length": None,  # absent: unknown
    }
    payload = llm_lab.dimensions_payload(dims | {"vocab_size": 151936}, "Lues dans l'en-tête.")
    assert payload["embedding_params"] == 151936 * 2048
    assert payload["figures_text"]["embedding_length"] == "2 048"
    assert payload["figures_text"]["context_length"] is None
    assert payload["source_text"] == "Lues dans l'en-tête. Inconnus : le contexte natif."
    assert payload["figures_text"]["embedding_params"] == "311 millions"
    assert "2 048 nombres" in llm_lab.dimensions_fr(payload)
    assert llm_lab.dimensions_from_header(None)["embedding_length"] is None


def test_the_content_file_is_valid():
    content = llm_lab.load_lab_content()
    assert content.title_text == "Atelier LLM : l'intérieur du modèle"
    sections = content.sections.model_dump()
    assert list(sections) == [
        "tokenization",
        "sampling",
        "loading",
        "reading",
        "generation",
        "reasoning",
    ]


# ---------- tokenization in the session ----------


class SpecialEngine(FakeEngine):
    """One token per byte, `<|im_end|>` one special token (id 1002), and its sizes."""

    def tokenize(self, text: str) -> list[int]:
        ids: list[int] = []
        for i, part in enumerate(text.split("<|im_end|>")):
            if i:
                ids.append(1002)
            ids += list(part.encode("utf-8"))
        return ids

    def token_pieces(self, ids) -> list[bytes]:  # noqa: ANN001
        return [b"<|im_end|>" if i == 1002 else bytes([i]) for i in ids]

    def dimensions(self) -> dict:
        return {
            "vocab_size": 1004,
            "embedding_length": 2048,
            "layer_count": 24,
            "head_count": 16,
            "context_length": 32768,
            "source_text": "Lues dans le faux moteur.",
        }


def test_local_tokenization_is_exact_with_the_special_token_and_the_sizes():
    session = booted_session(SpecialEngine())
    payload = _tokenized(session)
    utf8 = TEXT.replace("<|im_end|>", "").encode("utf-8")
    assert payload["exact"] and payload["hosting"] == "local"
    assert payload["token_count"] == len(utf8) + 1 == len(payload["tokens"])
    assert payload["char_count"] == len(TEXT)
    special = [t for t in payload["tokens"] if t["special"]]
    assert special == [{"id": 1002, "text": "<|im_end|>", "special": True}]
    assert payload["tokens"][0] == {"id": ord("B"), "text": "B", "special": False}
    assert payload["tokens"][-1]["text"] == "⟨82⟩"  # the emoji's last byte, alone
    assert payload["figures_text"]["token_count"] == str(payload["token_count"])
    dims = payload["dimensions"]
    assert dims["figures_text"]["embedding_length"] == "2 048"
    assert dims["figures_text"]["vocab_size"] == "1 004"
    assert dims["embedding_params"] == 1004 * 2048
    assert payload["unavailable_text"] is None and payload["estimate"] is None
    assert session.state == "idle"


def test_an_engine_without_dimensions_says_they_are_unknown():
    session = booted_session(FakeEngine())
    payload = _tokenized(session, "abc")
    assert payload["exact"] and [t["text"] for t in payload["tokens"]] == ["a", "b", "c"]
    dims = payload["dimensions"]
    assert dims["embedding_length"] is None and dims["vocab_size"] is None
    assert dims["source_text"].startswith("Ce moteur ne dit pas les dimensions")
    assert payload["dimensions_text"].startswith("Dimension d'embedding inconnue")


def test_long_text_shows_512_chips_and_the_rest():
    session = booted_session(FakeEngine())
    payload = _tokenized(session, "a" * 2000)
    assert payload["token_count"] == 2000 and len(payload["tokens"]) == 512
    assert payload["more"] == 1488 and payload["figures_text"]["more"] == "1 488"


def test_cloud_tokenizer_is_at_the_provider_with_the_estimate():
    provider = Provider(sse(delta(content="ok"), delta("stop")))
    session = _cloud_session("groq", provider)
    payload = _tokenized(session, "Bonjour tout le monde")
    assert payload["exact"] is False and payload["tokens"] == []
    assert payload["hosting"] == "network"
    assert payload["estimate"] == config.estimate_tokens(
        "Bonjour tout le monde", session.cfg.chars_per_token
    )
    assert "chez Groq" in payload["unavailable_text"]
    assert payload["dimensions"] is None and "Groq" in payload["dimensions_text"]
    assert not provider.requests  # nothing left the workstation to cut the text


def test_tokenization_is_refused_outside_idle():
    session = booted_session(FakeEngine())
    session.state, session.reason_text = "turn", "Un tour est en cours."
    with pytest.raises(SendRefused):
        session.llm_tokenize("abc")


# ---------- the servers' sizes ----------


class SizedServer(FakeServer):
    """The real llama-server gives `n_vocab` and `n_embd` in `/v1/models`."""

    def _llama(self, path: str, body: dict) -> httpx.Response:
        if path == "/v1/models":
            meta = {"n_ctx_train": 32768, "size": 2 * GIB, "n_vocab": 1004, "n_embd": 2048}
            return httpx.Response(200, json={"data": [{"id": "qwen", "meta": meta}]})
        return super()._llama(path, body)


def test_llama_server_sizes_and_special_token(monkeypatch):
    server = SizedServer()
    monkeypatch.setattr(servers, "default_transport", httpx.MockTransport(server))
    session = _booted("llama_server")
    payload = _tokenized(session)
    assert [t["id"] for t in payload["tokens"] if t["special"]] == [1002]
    dims = payload["dimensions"]
    assert (dims["vocab_size"], dims["embedding_length"]) == (1004, 2048)
    assert dims["layer_count"] is None  # the server's file is not on this disk
    assert "llama-server (/v1/models)" in dims["source_text"]
    assert "llama-server (/tokenize)" in payload["tokenizer_text"]
    assert not server.posts("/completion")


def test_ollama_sizes_from_the_blob_header(monkeypatch, tmp_path):
    blob = write_gguf(
        tmp_path / "blob",
        {"general.architecture": "qwen35", "qwen35.embedding_length": 1024},
    )

    class Tokenizer:
        def tokenize(self, text):  # noqa: ANN001, ANN202
            return list(text.encode())

        def token_pieces(self, ids):  # noqa: ANN001, ANN202
            return [bytes([i]) for i in ids]

        def metadata(self):  # noqa: ANN202
            return EngineMetadata("qwen35", "x", None, "", "", ())

        def vocab_size(self):  # noqa: ANN202
            return 151936

        def close(self):  # noqa: ANN202
            pass

    engine = servers.OllamaRawEngine(
        "http://127.0.0.1:11434", "m", str(blob), 4096, tokenizer=Tokenizer()
    )
    dims = engine.dimensions()
    assert dims["vocab_size"] == 151936 and dims["embedding_length"] == 1024
    assert dims.get("layer_count") is None and "en-tête" in dims["source_text"]


def test_llama_server_dimensions_read_its_file_header_when_local(tmp_path, monkeypatch):
    server = SizedServer()
    header = write_gguf(
        tmp_path / "model.gguf",
        {"general.architecture": "qwen35", "qwen35.block_count": 24},
    )
    server.model_path = str(header)
    monkeypatch.setattr(servers, "default_transport", httpx.MockTransport(server))
    engine = servers.LlamaServerEngine(LLAMA_URL)
    dims = engine.dimensions()
    assert dims["layer_count"] == 24 and dims["vocab_size"] == 1004
    assert "en-tête GGUF" in dims["source_text"]


# ---------- the web routes ----------


def _web(session) -> TestClient:
    diagnostic = DiagnosticSession(session.cfg, port=8420)
    app = create_app(diagnostic, port=8420, version="test", app_session=session)
    return TestClient(app, base_url="http://127.0.0.1:8420")


def test_routes_answer_refuse_and_validate():
    session = booted_session(SpecialEngine())
    client = _web(session)
    for path in ("/llm", "/static/llm.js", "/static/llm-transfo.js", "/static/llm.css"):
        assert client.get(path).status_code == 200, path
    lab = client.get("/api/llm_lab").json()
    assert lab["content"]["title_text"] == "Atelier LLM : l'intérieur du modèle"
    assert lab["content_error_text"] is None and lab["tokenizer"]["exact"] is True
    assert lab["session_state"]["state"] == "idle" and lab["active_model"]["hosting"] == "local"
    assert lab["seq"] <= get_journal().last_seq()

    post = lambda body: client.post(  # noqa: E731
        "/api/intentions/llm_tokenize", json=body, headers=ORIGIN
    )
    answer = post({"text": "abc"})
    assert answer.status_code == 200 and answer.json()["request_id"].startswith("llm")
    session.join()
    assert post({"text": ""}).status_code == 422
    assert post({"text": "a" * 2001}).status_code == 422
    session.state, session.reason_text = "turn", "Un tour est en cours."
    busy = post({"text": "abc"})
    assert busy.status_code == 409 and busy.json()["detail"].startswith("Refusé pour l'instant")


def test_invalid_content_is_traced_and_the_page_stays_served(monkeypatch, tmp_path):
    content = tmp_path / "content"
    shutil.copytree(config.content_dir(), content)
    (content / "llm_lab.yaml").write_text("title_text: 3\n", encoding="utf-8")
    monkeypatch.setattr(config, "content_dir", lambda: content)
    llm_lab.load_lab_content.cache_clear()
    try:
        session = booted_session(FakeEngine())
        mark = get_journal().last_seq()
        response = _web(session).get("/api/llm_lab")
        assert response.status_code == 200
        body = response.json()
        assert body["content"] is None and "llm_lab.yaml" in body["content_error_text"]
        errors = [e for e in get_journal().events_since(mark) if e.kind == "harness_error"]
        assert len(errors) == 1 and errors[0].context_id == "llm"
        assert _web(session).get("/llm").status_code == 200
    finally:
        llm_lab.load_lab_content.cache_clear()


# ---------- increment 2: sampling, prompt reading, token by token ----------

SCREEN = Sampling(temperature=0.2, top_k=5, top_p=0.9, min_p=0.05)


def _generate(session, prompt: str = "Bonjour", sampling=SCREEN, **kwargs) -> list:
    """Every event emitted while the screen generated, the worker joined (all contexts)."""
    mark = get_journal().last_seq()
    session.llm_generate(prompt, sampling, **kwargs)
    session.join()
    return get_journal().events_since(mark)


def test_screen_generation_events_and_sampling_sent_to_the_engine():
    engine = FakeEngine(output="Salut !", delay=0.005)
    session = booted_session(engine)
    history = list(session._history)
    events = _generate(session)
    assert engine.samplings == [SCREEN]
    kinds = [e.kind for e in events if e.kind != "model_delta"]
    assert kinds[0] == "session_state" and events[0].payload["state"] == "llm_lab"
    assert kinds[1:4] == ["llm_generation_started", "model_call_started", "model_first_token"]
    tokens = [e for e in events if e.kind == "llm_token"]
    assert [t.payload["text"] for t in tokens] == list("Salut !")
    assert [t.payload["index"] for t in tokens] == list(range(7))
    # V1.3 CAP-3: the call's cache cells join the bilan (launch column), right after its end,
    # in the same order as a cloud call (`run_call`)
    assert kinds[-4:] == [
        "model_call_ended",
        "consumption_updated",
        "llm_generation_ended",
        "session_state",
    ]
    assert events[-1].payload["state"] == "idle" and session.state == "idle"
    # The workshop's projections read it: out of the screen's context.
    assert events[-1].context_id is None and events[-1].step_id is None
    lab = [e for e in events if e.kind != "session_state"]
    assert all(e.context_id == "llm" and e.turn_id is None for e in lab)
    assert all(e.step_id == e.call_id == "llm1" for e in lab if e.kind != "session_state")
    assert not [e for e in events if e.kind.startswith("context_")]
    started = next(e.payload for e in events if e.kind == "llm_generation_started")
    assert started["rendered"] == "<|im_start|>user\nBonjour<|im_end|>\n<|im_start|>assistant\n"
    assert started["prompt_tokens"] == len(started["rendered"].encode()) and started["exact"]
    assert started["reserve"] == 512 and started["reasoning"] is False
    call = next(e.payload for e in events if e.kind == "model_call_started")
    assert call["sampling"] == {
        "temperature": 0.2,
        "top_k": 5,
        "top_p": 0.9,
        "min_p": 0.05,
        "source": "screen",
        "note_text": None,
    }
    ended = next(e.payload for e in events if e.kind == "llm_generation_ended")
    assert ended["status"] == "completed" and ended["answer_tokens"] == 7
    assert ended["reasoning_tokens"] == 0 and ended["read_tps"] is not None
    assert session._history == history  # the workshop's conversation got nothing


def test_the_workshop_turn_after_the_screen_is_rendered_as_without_it():
    alone = booted_session(FakeEngine())
    alone.send("Bonjour")
    alone.join()
    mark = get_journal().last_seq()
    alone.send("Et ensuite ?")
    alone.join()
    alone_events = get_journal().events_since(mark)
    expected = [e.payload for e in alone_events if e.kind == "context_rendered"]
    alone_causes = [e.payload["cause"] for e in alone_events if e.kind == "prefix_not_reused"]

    engine = FakeEngine()
    session = booted_session(engine)
    session.send("Bonjour")
    session.join()
    _generate(session, "Une question de l'écran")
    mark = get_journal().last_seq()
    session.send("Et ensuite ?")
    session.join()
    events = get_journal().events_since(mark)
    rendered = [e.payload for e in events if e.kind == "context_rendered"]
    strip = lambda p: [(s["kind"], s["text"]) for s in p["segments"]]  # noqa: E731
    assert [strip(p) for p in rendered] == [strip(p) for p in expected]
    assert engine.restores == 1  # the main context's state came back
    causes = [e.payload["cause"] for e in events if e.kind == "prefix_not_reused"]
    assert causes == alone_causes and "llm" not in causes  # the same reading as without it
    call = next(e.payload for e in events if e.kind == "model_call_started")
    assert call["sampling"]["source"] == "harness"  # the workshop's own defaults, traced
    assert (call["sampling"]["temperature"], call["sampling"]["top_k"]) == (0.7, 20)
    assert engine.samplings == [SCREEN]  # the workshop's call passed no sampling


def test_a_stateless_engine_says_the_screen_took_its_cache():
    session = booted_session(FakeEngine(stateful=False))
    session.send("Bonjour")
    session.join()
    _generate(session)
    mark = get_journal().last_seq()
    session.send("Et ensuite ?")
    session.join()
    causes = [e.payload for e in get_journal().events_since(mark) if e.kind == "prefix_not_reused"]
    assert [c["cause"] for c in causes] == ["llm"]
    assert causes[0]["message_text"].startswith("L'Atelier LLM a occupé le cache du moteur")


def test_stop_ends_the_screen_generation_cancelled():
    gate = threading.Event()
    engine = FakeEngine(output="x" * 200, delay=0.01, gate=gate)
    session = booted_session(engine)
    mark = get_journal().last_seq()
    session.llm_generate("Bonjour", SCREEN)
    assert session.state == "llm_lab"
    with pytest.raises(SendRefused):
        session.send("Pendant l'écran")
    assert session.stop() is True
    gate.set()
    session.join()
    ended = [
        e.payload for e in get_journal().events_since(mark) if e.kind == "llm_generation_ended"
    ]
    assert ended[0]["status"] == "cancelled" and session.state == "idle"


def test_screen_refused_outside_idle_and_bounds_validated():
    session = booted_session(FakeEngine())
    client = _web(session)
    post = lambda body: client.post(  # noqa: E731
        "/api/intentions/llm_generate", json=body, headers=ORIGIN
    )
    good = {"temperature": 0.2, "top_k": 5, "top_p": 0.9, "min_p": 0.05}
    answer = post({"prompt": "Bonjour", "sampling": good})
    assert answer.status_code == 200 and answer.json()["request_id"].startswith("llm")
    session.join()
    for field, value in (("temperature", 2.5), ("top_k", -1), ("top_p", 0.01), ("min_p", 0.6)):
        bad = post({"prompt": "Bonjour", "sampling": good | {field: value}})
        assert bad.status_code == 422, field
    assert post({"prompt": "", "sampling": good}).status_code == 422
    session.state, session.reason_text = "turn", "Un tour est en cours."
    busy = post({"prompt": "Bonjour", "sampling": good})
    assert busy.status_code == 409 and "Un tour est déjà en cours" in busy.json()["detail"]
    lab = client.get("/api/llm_lab").json()["sampling"]
    assert lab["defaults"] == {"temperature": 0.7, "top_k": 20, "top_p": 0.8, "min_p": 0.0}
    assert lab["bounds"]["top_k"] == [0, 100]  # 0: top-k off
    assert post({"prompt": "Bonjour", "sampling": good | {"top_k": 0}}).status_code == 409
    assert set(lab["supported"].values()) == {None}  # a local model takes all four


def test_llama_server_and_ollama_receive_the_screen_sampling(monkeypatch):
    server = FakeServer(outputs=["Salut"])
    monkeypatch.setattr(servers, "default_transport", httpx.MockTransport(server))
    session = _booted("llama_server")
    events = _generate(session)
    body = server.posts("/completion")[-1]
    assert (body["temperature"], body["top_k"], body["top_p"], body["min_p"]) == (
        0.2,
        5,
        0.9,
        0.05,
    )
    tokens = [e.payload["text"] for e in events if e.kind == "llm_token"]
    assert "".join(tokens) == "Salut"
    # The workshop's request is unchanged: the engine's defaults.
    session.send("Bonjour")
    session.join()
    body = server.posts("/completion")[-1]
    assert (body["temperature"], body["top_k"], body["top_p"], body["min_p"]) == (
        0.7,
        20,
        0.8,
        0.0,
    )

    session = _booted("ollama")
    _generate(session)
    options = server.posts("/api/generate")[-1]["options"]
    assert (options["temperature"], options["top_k"], options["top_p"], options["min_p"]) == (
        0.2,
        5,
        0.9,
        0.05,
    )


def test_chat_fields_send_the_declared_sampling_only():
    cfg = config.load_config()
    groq = cfg.cloud_model("groq")
    assert groq.sampling == ["temperature", "top_p"]
    fields = chat_fields(groq, 512, sampling=SCREEN)
    assert list(fields)[:4] == ["model", "stream", "max_tokens", "temperature"]
    assert fields["temperature"] == 0.2 and fields["top_p"] == 0.9
    assert "top_k" not in fields and "min_p" not in fields
    assert "temperature" not in chat_fields(groq, 512)  # the workshop's body: unchanged
    bare = groq.model_copy(update={"sampling": []})
    assert "temperature" not in chat_fields(bare, 512, sampling=SCREEN)


def test_cloud_screen_generation_traces_what_the_provider_takes():
    provider = Provider(sse(delta(content="Sa"), delta(content="lut"), delta("stop")))
    session = _cloud_session("groq", provider)
    events = _generate(session)
    body = json.loads(provider.requests[-1].content)
    assert body["temperature"] == 0.2 and body["top_p"] == 0.9 and "top_k" not in body
    assert body["messages"] == [{"role": "user", "content": "Bonjour"}]
    call = next(e.payload for e in events if e.kind == "model_call_started")
    assert call["sampling"]["source"] == "screen"
    assert call["sampling"]["top_k"] is None and call["sampling"]["min_p"] is None
    assert "non réglables chez Groq" in call["sampling"]["note_text"]
    fragments = [e.payload for e in events if e.kind == "llm_token"]
    assert [f["text"] for f in fragments] == ["Sa", "lut"]
    assert all(f["token_id"] is None for f in fragments)
    assert not [e for e in events if e.kind == "context_reconciled"]
    assert session.lab_state()["reasoning"]["refuses_sampling"] is False  # Z7: Groq takes them
    undeclared = session._active.entry.model_copy(update={"sampling": []})  # as a catalog model
    assert session._reasoning_info(None, undeclared, 0)["refuses_sampling"] is False
    lab = session.lab_state()["sampling"]
    assert lab["supported"]["temperature"] is None
    assert "non réglable chez Groq" in lab["supported"]["top_k"]

    # The workshop's cloud call: no sampling sent, traced as the provider's.
    mark = get_journal().last_seq()
    session.send("Bonjour")
    session.join()
    body = json.loads(provider.requests[-1].content)
    assert "temperature" not in body
    call = next(
        e.payload for e in get_journal().events_since(mark) if e.kind == "model_call_started"
    )
    assert call["sampling"]["source"] == "provider" and call["sampling"]["temperature"] is None


def test_cloud_screen_generation_carries_its_cost_next_to_the_debit():
    """Story 16.2 (retours du 27/10, CAP-6): `llm_generation_ended` reads back the call's own
    cost (FinOps) from `model_call_ended`, for a provider with declared prices (Groq)."""
    provider = Provider(sse(delta(content="Salut"), delta("stop")))
    session = _cloud_session("groq", provider)
    events = _generate(session)
    call = next(e.payload for e in events if e.kind == "model_call_ended")
    ended = next(e.payload for e in events if e.kind == "llm_generation_ended")
    assert ended["cost_in_usd"] == call["cost_in_usd"] > 0
    assert ended["cost_out_usd"] == call["cost_out_usd"] > 0
    assert ended["cost_source"] == call["cost_source"]
    # GreenOps (EcoLogits for a cloud call): the footprint and its method copied as is too.
    assert call["impact_method"] and call["impact_note_text"] and call["energy_wh_min"] > 0
    for key in (
        "energy_wh_min", "energy_wh_max", "gco2e_min", "gco2e_max", "impact_method",
        "impact_note_text",
    ):  # fmt: skip
        assert ended[key] == call[key], key


def test_free_cloud_screen_generation_has_no_cost_but_is_marked_unpriced():
    """Story 17.2 (recette v1.7.0): Gemma declares no `pricing` (its free offer): no
    `cost_in_usd`/`cost_out_usd`, but `unpriced` is True, the bar's own classification, so
    the screen can say « 0 $, offre gratuite » instead of nothing. Its footprint still shows
    (EcoLogits, `impacts` declared)."""
    provider = Provider(sse(delta(content="Salut"), delta("stop")))
    session = _cloud_session("gemma", provider)
    events = _generate(session)
    call = next(e.payload for e in events if e.kind == "model_call_ended")
    ended = next(e.payload for e in events if e.kind == "llm_generation_ended")
    assert call.get("cost_in_usd") is None and call.get("cost_out_usd") is None
    assert call["unpriced"] is True
    assert ended["cost_in_usd"] is None and ended["cost_out_usd"] is None
    assert ended["unpriced"] is True
    assert ended["energy_wh_min"] > 0


def test_catalog_model_with_unknown_price_is_not_counted_never_a_free_offer():
    """C3 (T5, decision 2, revue): a model of a provider's list with no price is
    `price_unknown`, never `unpriced`: the Atelier LLM says « non compté », not « 0 $, offre
    gratuite »."""
    from test_cloud_providers import seed_catalog

    seed_catalog("mistral", [{"id": "open-mistral-nemo"}])
    model_id = config.catalog_model_id("mistral", "open-mistral-nemo")
    provider = Provider(sse(delta(content="Salut"), delta("stop")))
    session = _cloud_session(model_id, provider)
    events = _generate(session)
    call = next(e.payload for e in events if e.kind == "model_call_ended")
    ended = next(e.payload for e in events if e.kind == "llm_generation_ended")
    assert call["price_unknown"] is True and "unpriced" not in call
    assert ended["price_unknown"] is True and ended["unpriced"] is False
    assert ended["cost_in_usd"] is None and ended["cost_out_usd"] is None


def test_local_screen_generation_has_no_cost(monkeypatch):
    """A local call never costs anything: no `cost_*` field joins `llm_generation_ended`."""
    engine = FakeEngine(output="Salut !")
    monkeypatch.setattr(
        "harness_lab.greenops._find_spec", lambda name: None
    )  # CodeCarbon absent: no footprint either, deterministic
    session = booted_session(engine)
    events = _generate(session)
    ended = next(e.payload for e in events if e.kind == "llm_generation_ended")
    assert ended["cost_in_usd"] is None and ended["cost_out_usd"] is None
    assert ended["unpriced"] is False  # a local call is free, never « sans prix déclaré »
    assert ended["energy_wh_min"] is None  # CodeCarbon absent: no footprint either
    assert "CodeCarbon" in ended["impact_note_text"]  # why there is none, said as is


def test_cloud_without_declaration_sends_no_sampling(monkeypatch):
    provider = Provider(sse(delta(content="ok"), delta("stop")))
    session = _cloud_session("groq", provider)
    monkeypatch.setattr(session, "_cloud", session._cloud.model_copy(update={"sampling": []}))
    events = _generate(session)
    body = json.loads(provider.requests[-1].content)
    assert not {"temperature", "top_p", "top_k", "min_p"} & set(body)
    call = next(e.payload for e in events if e.kind == "model_call_started")
    assert call["sampling"]["source"] == "provider"


# ---------- increment 3: the model's load and the reasoning ----------


def _load_events(mark: int) -> list:
    return [e for e in get_journal().events_since(mark) if e.kind.startswith("model_load")]


def test_a_file_load_emits_its_steps_and_its_memory(tmp_path):
    from test_model_switch import Tracker, _files, _session

    tracker = Tracker({"A": FakeEngine()})
    paths = _files(tmp_path, "A")
    rss = iter([100 * 2**20] + [300 * 2**20] * 50)
    session = _session(tracker, rss=lambda: next(rss))
    mark = get_journal().last_seq()
    assert session.boot(paths["A"]).result() == "ok"
    events = _load_events(mark)
    steps = [e.payload for e in events if e.kind == "model_load_step"]
    assert [s["step"] for s in steps] == ["release", "check", "engine", "ready"]
    assert "copie des poids en mémoire vive" in steps[2]["label_text"]
    assert all(e.turn_id is None and e.step_id is None for e in events)
    assert [s["elapsed_ms"] for s in steps] == sorted(s["elapsed_ms"] for s in steps)
    ended = events[-1].payload
    assert ended["status"] == "ok"
    memory = ended["memory"]
    assert memory["rss_before"] == 100 * 2**20 and memory["rss_after"] == 300 * 2**20
    assert memory["where_text"].startswith(
        "Mémoire vive (RAM) du processeur, pas de carte graphique"
    )
    lab = session.lab_state()
    assert [e["kind"] for e in lab["last_load"]][0] == "model_load_started"
    assert lab["last_load"][-1]["kind"] == "model_load_ended"


def test_a_served_model_and_a_cloud_model_load_steps(monkeypatch):
    server = FakeServer()
    monkeypatch.setattr(servers, "default_transport", httpx.MockTransport(server))
    mark = get_journal().last_seq()
    _booted("llama_server")
    steps = [e.payload for e in _load_events(mark) if e.kind == "model_load_step"]
    assert [s["step"] for s in steps] == ["release", "check", "engine", "ready"]
    assert steps[2]["label_text"] == "Connexion à llama-server"
    ended = _load_events(mark)[-1].payload
    assert "dans son propre processus, en RAM de ce poste" in ended["memory"]["where_text"]

    mark = get_journal().last_seq()
    provider = Provider(sse(delta(content="ok"), delta("stop")))
    _cloud_session("groq", provider)
    events = _load_events(mark)
    steps = [e.payload for e in events if e.kind == "model_load_step"]
    assert steps[2]["label_text"] == "Préparation, sans chargement (modèle cloud)"
    memory = events[-1].payload["memory"]
    assert memory["cost_bytes"] == 0
    assert memory["where_text"].startswith(
        "Aucune mémoire sur ce poste : le modèle tourne chez Groq"
    )


QWEN_TEMPLATE = (
    "{% for message in messages %}<|im_start|>{{ message.role }}\n{{ message.content }}"
    "<|im_end|>\n{% endfor %}{% if add_generation_prompt %}<|im_start|>assistant\n"
    "{% if enable_thinking is defined and enable_thinking is false %}<think>\n\n</think>\n\n"
    "{% else %}<think>\n{% endif %}{% endif %}"
)


def _reasoning_session(output: str, **values) -> tuple[FakeEngine, object]:
    engine = FakeEngine(output=output, template=QWEN_TEMPLATE, architecture="qwen35")
    return engine, booted_session(engine, window=8192, values=values or None)


def test_reasoning_sets_the_template_variable_and_counts_both_channels():
    engine, session = _reasoning_session("Je réfléchis.\n</think>\n\nRéponse.")
    lab = session.lab_state()["reasoning"]
    assert lab["mode"] == "toggle" and lab["reserve"] == 1536
    assert lab["refuses_sampling"] is False  # a local model takes the settings (Z7)
    events = _generate(session, "Combien ?", reasoning=True)
    started = next(e.payload for e in events if e.kind == "llm_generation_started")
    assert started["rendered"].endswith("<|im_start|>assistant\n<think>\n")
    assert started["reserve"] == 1536 and started["reasoning"] is True
    tokens = [e.payload for e in events if e.kind == "llm_token"]
    thinking = "".join(t["text"] for t in tokens if t["channel"] == "reasoning")
    assert thinking.startswith("Je réfléchis.")
    ended = next(e.payload for e in events if e.kind == "llm_generation_ended")
    assert ended["reasoning_tokens"] > 0 and ended["answer_tokens"] > 0
    assert ended["reasoning_tokens"] + ended["answer_tokens"] == len(tokens)

    off = _generate(session, "Combien ?")
    started = next(e.payload for e in off if e.kind == "llm_generation_started")
    assert started["rendered"].endswith("<think>\n\n</think>\n\n") and started["reserve"] == 512


def test_a_long_reasoning_is_cut_in_the_screen_context():
    engine, session = _reasoning_session("x" * 900, reasoning={"budget_tokens": 200})
    events = _generate(session, "Combien ?", reasoning=True)
    cuts = [e for e in events if e.kind == "reasoning_cut"]
    assert len(cuts) == 1 and cuts[0].context_id == "llm"


def test_reasoning_refused_without_it_and_forced_when_always():
    session = booted_session(FakeEngine())  # CHATML: no reasoning variable
    assert session.lab_state()["reasoning"]["mode"] == "never"
    with pytest.raises(SendRefused) as refused:
        session.llm_generate("Bonjour", SCREEN, reasoning=True)
    assert "raisonn" in refused.value.reason_text
    assert session.state == "idle"

    provider = Provider(sse(delta(reasoning="Hmm."), delta(content="Oui."), delta("stop")))
    cloud = _cloud_session("groq", provider)  # gpt-oss always reasons
    assert cloud.lab_state()["reasoning"]["mode"] == "always"
    events = _generate(cloud, "Bonjour")
    started = next(e.payload for e in events if e.kind == "llm_generation_started")
    assert started["reasoning"] is True and started["reserve"] == 1536
    body = json.loads(provider.requests[-1].content)
    assert body["reasoning_effort"] == "low"


# ---------- increment 4: the candidates' probabilities ----------


def _softmax(values: list[float]) -> list[float]:
    import math

    top = max(values)
    weights = [math.exp(v - top) for v in values]
    return [w / sum(weights) for w in weights]


LOGITS = [4.0, 3.0, 2.0, 1.0, 0.5, 0.0, -1.0, -2.0]


def _by_id(rows: list[dict]) -> dict[int, dict]:
    return {r["token_id"]: r for r in rows}


def test_candidates_at_temperature_one_keep_all():
    rows = candidates_from_logits(LOGITS, Sampling(1.0, 100, 1.0, 0.0), chosen_id=1)
    p = _softmax(LOGITS)
    assert [r["token_id"] for r in rows] == [0, 1, 2, 3, 4]
    assert [round(r["p"], 6) for r in rows] == [round(x, 6) for x in p[:5]]
    assert all(r["kept"] for r in rows)
    assert [round(r["p_sampled"], 6) for r in rows] == [round(x, 6) for x in p[:5]]
    assert [r["chosen"] for r in rows] == [False, True, False, False, False]
    assert sum(r["p"] for r in rows) <= 1


def test_candidates_temperature_changes_the_chance_not_the_probability():
    rows = candidates_from_logits(LOGITS, Sampling(0.5, 100, 1.0, 0.0), chosen_id=0)
    sharp = _softmax([v / 0.5 for v in LOGITS])
    assert round(rows[0]["p"], 6) == round(_softmax(LOGITS)[0], 6)
    assert round(rows[0]["p_sampled"], 6) == round(sharp[0], 6)


def test_candidates_greedy_top_k_top_p_min_p():
    greedy = _by_id(candidates_from_logits(LOGITS, Sampling(0.0, 100, 1.0, 0.0), chosen_id=0))
    assert greedy[0]["p_sampled"] == 1.0 and greedy[1]["p_sampled"] == 0.0

    top_k = _by_id(candidates_from_logits(LOGITS, Sampling(1.0, 2, 1.0, 0.0), chosen_id=0))
    assert [top_k[t]["kept"] for t in range(5)] == [True, True, False, False, False]
    assert round(top_k[0]["p_sampled"] + top_k[1]["p_sampled"], 6) == 1.0

    # top-p 0.8: the renormalized cumulated sum reaches it at the second token (0.62 + 0.23).
    top_p = _by_id(candidates_from_logits(LOGITS, Sampling(1.0, 100, 0.8, 0.0), chosen_id=0))
    assert [top_p[t]["kept"] for t in range(4)] == [True, True, False, False]

    # min-p 0.3: kept when p >= 0.3 × p_max, i.e. logit >= 4 + ln 0.3 ≈ 2.8.
    min_p = _by_id(candidates_from_logits(LOGITS, Sampling(1.0, 100, 1.0, 0.3), chosen_id=0))
    assert [min_p[t]["kept"] for t in range(3)] == [True, True, False]


def test_the_token_drawn_outside_the_five_is_added_and_marked():
    rows = candidates_from_logits(LOGITS, Sampling(1.0, 100, 1.0, 0.0), chosen_id=6)
    assert len(rows) == 6 and rows[-1]["token_id"] == 6 and rows[-1]["chosen"]
    assert rows[-1]["kept"] and rows[-1]["p_sampled"] > 0


def test_candidates_reach_llm_token_with_their_text():
    script = [
        [{"token_id": 83, "p": 0.6, "kept": True, "p_sampled": 0.8, "chosen": True}],
        [{"token_id": 97, "p": 0.3, "kept": True, "p_sampled": 0.2, "chosen": True}],
    ]
    engine = FakeEngine(output="Sa", candidates_script=script)
    session = booted_session(engine)
    assert session.lab_state()["candidates"] == {"available": True, "reason_text": None, "n": 5}
    events = _generate(session, candidates=True)
    tokens = [e.payload for e in events if e.kind == "llm_token"]
    assert tokens[0]["candidates"] == [
        {"token_id": 83, "text": "S", "p": 0.6, "kept": True, "p_sampled": 0.8, "chosen": True}
    ]
    assert engine.candidates == [5]
    plain = _generate(session)  # unchecked: nothing asked, nothing carried
    assert all(e.payload.get("candidates") is None for e in plain if e.kind == "llm_token")
    assert engine.candidates == [5]


def test_candidates_unavailable_on_servers_and_the_cloud(monkeypatch):
    server = FakeServer()
    monkeypatch.setattr(servers, "default_transport", httpx.MockTransport(server))
    session = _booted("llama_server")
    lab = session.lab_state()["candidates"]
    assert lab["available"] is False and "llama-server" in lab["reason_text"]
    with pytest.raises(SendRefused):
        session.llm_generate("Bonjour", SCREEN, candidates=True)
    assert session.state == "idle"
    ollama = _booted("ollama").lab_state()["candidates"]
    assert ollama["available"] is False and "Ollama" in ollama["reason_text"]
    provider = Provider(sse(delta(content="ok"), delta("stop")))
    cloud = _cloud_session("groq", provider).lab_state()["candidates"]
    assert cloud["available"] is False and "Groq" in cloud["reason_text"]


@pytest.mark.model
def test_real_engine_candidates(tmp_path):
    import os

    path = os.environ.get("HARNESS_LAB_TEST_GGUF")
    if not path:
        pytest.skip("HARNESS_LAB_TEST_GGUF not set to a real GGUF file")
    from harness_lab.models.engine import CancelToken, LlamaCppEngine

    engine = LlamaCppEngine(path, n_ctx=512)
    try:
        ids = engine.tokenize("La capitale de la France est")
        fragments = list(engine.complete(ids, (), 4, CancelToken(), sampling=SCREEN, candidates=5))
        rows = [f.candidates for f in fragments if f.candidates]
        assert rows
        for candidates in rows:
            assert sum(c["p"] for c in candidates[:5]) <= 1.0 + 1e-6
            chosen = [c for c in candidates if c["chosen"]]
            assert len(chosen) == 1 and chosen[0]["kept"]
    finally:
        engine.close()


# ---------- review fixes ----------


def test_large_counts_take_their_unit_from_the_rounded_value():
    assert llm_lab.fr_count(999_600_000) == "1 milliard"
    assert llm_lab.fr_count(1_999_000_000) == "2 milliards"
    assert llm_lab.fr_count(311_000_000) == "311 millions"


def test_the_screen_is_refused_like_a_turn_when_idle_carries_a_reason():
    session = booted_session(FakeEngine())
    session.reason_text = "Envoi indisponible : le modèle n'a pas pu être chargé."
    for ask in (lambda: session.llm_tokenize("abc"), lambda: session.llm_generate("a", SCREEN)):
        with pytest.raises(SendRefused):
            ask()
    assert session.reason_text.startswith("Envoi indisponible")  # never wiped


def test_the_final_fragment_of_held_text_is_no_chip_and_lanes_have_decoded_text():
    engine = FakeEngine(output="Oui 🙂")
    session = booted_session(engine)
    events = _generate(session)
    tokens = [e.payload for e in events if e.kind == "llm_token"]
    assert len(tokens) == len("Oui 🙂")
    assert "".join(p["text"] for t in tokens for p in t["parts"]) == "Oui 🙂"


def test_the_content_is_read_again_once_the_file_changed(monkeypatch, tmp_path):
    content = tmp_path / "content"
    shutil.copytree(config.content_dir(), content)
    monkeypatch.setattr(config, "content_dir", lambda: content)
    llm_lab.load_lab_content.cache_clear()
    try:
        assert llm_lab.load_lab_content().title_text == "Atelier LLM : l'intérieur du modèle"
        path = content / "llm_lab.yaml"
        path.write_text(path.read_text("utf-8").replace("l'intérieur", "le dedans"), "utf-8")
        import os

        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10**9))
        assert llm_lab.load_lab_content().title_text == "Atelier LLM : le dedans du modèle"
        path.write_text("", "utf-8")
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2 * 10**9))
        session = booted_session(FakeEngine())
        body = _web(session).get("/api/llm_lab")
        assert body.status_code == 200 and body.json()["content_error_text"]  # no IndexError
    finally:
        llm_lab.load_lab_content.cache_clear()


def test_sampling_intention_bounds_are_the_engine_bounds():
    from harness_lab.models.engine import SAMPLING_BOUNDS
    from harness_lab.web.app import SamplingIntention

    schema = SamplingIntention.model_json_schema()["properties"]
    for name, (low, high) in SAMPLING_BOUNDS.items():
        assert (schema[name]["minimum"], schema[name]["maximum"]) == (low, high)


# ---------- story 5 of 2026-09-30: the live distribution, the comparison A/B ----------

# The oracle's samplings: those of the candidates' tests above, and a few combined.
ORACLE_SAMPLINGS = [
    Sampling(1.0, 100, 1.0, 0.0),
    Sampling(0.5, 100, 1.0, 0.0),
    Sampling(0.0, 100, 1.0, 0.0),
    Sampling(1.0, 2, 1.0, 0.0),
    Sampling(1.0, 100, 0.8, 0.0),
    Sampling(1.0, 100, 1.0, 0.3),
    Sampling(0.7, 3, 0.9, 0.05),
    Sampling(1.0, 0, 0.8, 0.0),
    Sampling(1.5, 5, 0.95, 0.1),
]
OPEN = {"temperature": 1.0, "top_k": 20, "top_p": 1.0, "min_p": 0.0}
# One list of logits per token of the fake's output (a vocabulary of 8: the ids are the
# positions); the second token's most probable is id 7.
LOGITS_SCRIPT = [LOGITS, list(reversed(LOGITS)), LOGITS]


@pytest.mark.parametrize("sampling", ORACLE_SAMPLINGS)
def test_distribution_agrees_with_the_candidates_oracle(sampling):
    """The same logits: `distribution`, from the probabilities kept, gives the same `kept`
    and `p_sampled` as `candidates_from_logits` for the five first."""
    rows = candidates_from_logits(LOGITS, sampling, chosen_id=0)
    ids, probs, tail = top_from_logits(LOGITS)
    drawn = distribution(probs, tail, sampling)
    assert ids[:5] == [r["token_id"] for r in rows[:5]]
    for row, again in zip(rows[:5], drawn[:5], strict=True):
        assert again["kept"] == row["kept"], (sampling, row)
        assert again["p"] == pytest.approx(row["p"])
        assert again["p_sampled"] == pytest.approx(row["p_sampled"], abs=1e-9)


def test_distribution_top_p_counts_the_tail_when_top_k_is_off():
    """Top-k off: top-p cumulates over the whole vocabulary, the tail included (`base`). A
    peaked head and a long flat tail: 300 tokens, the 200 past the `TOP` read weigh about
    a fifth; at top-p 0.75 the cut falls among the 100 read, as the oracle's."""
    logits = [6.0, 5.0, 4.0, 3.0, 2.0] + [0.0] * 295
    sampling = Sampling(1.0, 0, 0.75, 0.0)
    rows = candidates_from_logits(logits, sampling, chosen_id=0, n=TOP)
    ids, probs, tail = top_from_logits(logits)
    assert tail > 0.15
    drawn = distribution(probs, tail, sampling)
    kept = [r["kept"] for r in rows[:TOP]]
    assert 5 < kept.count(True) < TOP  # the cut is among the tokens read
    assert [r["kept"] for r in drawn] == kept
    for row, again in zip(rows[:5], drawn[:5], strict=True):
        assert again["p_sampled"] == pytest.approx(row["p_sampled"], abs=1e-9)
    # Without the tail in the sum, the cut would fall among the five first.
    assert distribution(probs, 0.0, sampling)[5]["kept"] is False


def test_distribution_matrix_open_greedy_and_top_k():
    probs, tail = [0.5, 0.2, 0.1, 0.05, 0.05], 0.1
    # T = 1, filters open: p / (1 - tail), the tail never drawn here (the approximation).
    opened = distribution(probs, tail, Sampling(1.0, 0, 1.0, 0.0))
    assert all(r["kept"] for r in opened)
    for r in opened:
        assert r["p_sampled"] == pytest.approx(r["p"] / (1 - tail))
    # T = 0: the first at 100 %, the others at 0.
    greedy = distribution(probs, tail, Sampling(0.0, 0, 1.0, 0.0))
    assert [r["p_sampled"] for r in greedy] == [1.0, 0.0, 0.0, 0.0, 0.0]
    # top-k 3: three kept, renormalized among them; the model's probability does not move.
    top3 = distribution(probs, tail, Sampling(1.0, 3, 1.0, 0.0))
    assert [r["kept"] for r in top3] == [True, True, True, False, False]
    assert sum(r["p_sampled"] for r in top3) == pytest.approx(1.0)
    assert [r["p"] for r in top3] == probs
    # min-p 0.5: p >= 0.25, the first one only (at least one always stays).
    min_p = distribution(probs, tail, Sampling(1.0, 0, 1.0, 0.5))
    assert [r["kept"] for r in min_p] == [True, False, False, False, False]
    assert distribution([], 1.0, Sampling(1.0, 0, 1.0, 0.0)) == []


def test_top_from_logits_keeps_the_most_probable_and_the_tail():
    logits = [float(i % 7) for i in range(150)]
    ids, probs, tail = top_from_logits(logits)
    assert len(ids) == len(probs) == TOP
    assert probs == sorted(probs, reverse=True)
    assert tail == pytest.approx(1 - sum(probs)) and 0 < tail < 1
    small_ids, _, small_tail = top_from_logits(LOGITS)
    assert small_ids == list(range(len(LOGITS))) and small_tail == pytest.approx(0, abs=1e-9)


def test_distribution_route_redraws_the_last_generation_without_generating():
    engine = FakeEngine(output="abc", logits_script=LOGITS_SCRIPT)
    session = booted_session(engine)
    client = _web(session)

    def post(body: dict):
        return client.post("/api/llm_lab/distribution", json=body, headers=ORIGIN)

    missing = post({"index": 0, "sampling": OPEN})
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Générez d'abord un texte avec un modèle local."
    assert client.get("/api/llm_lab").json()["distribution"] == {"tokens": 0}

    events = _generate(session, candidates=True)
    tokens = [e.payload for e in events if e.kind == "llm_token"]
    assert len(tokens) == 3
    assert all(len(t["candidates"]) <= 6 for t in tokens)  # never the 100 in the journal
    assert client.get("/api/llm_lab").json()["distribution"] == {"tokens": 3}
    calls = len(engine.calls)

    wide = post({"index": 0, "sampling": OPEN}).json()
    assert wide["index"] == 0 and wide["token_text"] == "a"
    assert len(wide["candidates"]) == len(LOGITS)  # a vocabulary of 8: all read
    assert all(c["kept"] for c in wide["candidates"]) and wide["kept_count"] == len(LOGITS)
    assert set(wide["candidates"][0]) == {"text", "p", "kept", "p_sampled"}
    # The acceptance criterion: top-k from 20 to 3, three kept, the chances renormalized.
    narrow = post({"index": 0, "sampling": OPEN | {"top_k": 3}}).json()
    assert [c["kept"] for c in narrow["candidates"]].count(True) == 3
    assert narrow["kept_count"] == 3
    assert [c["p"] for c in narrow["candidates"]] == [c["p"] for c in wide["candidates"]]
    assert sum(c["p_sampled"] for c in narrow["candidates"]) == pytest.approx(1.0)
    assert len(engine.calls) == calls  # no new generation

    assert post({"sampling": OPEN}).json()["index"] == 0  # the first token by default
    second = post({"index": 1, "sampling": OPEN}).json()
    assert second["token_text"] == "b"
    assert second["candidates"][0]["p"] == pytest.approx(wide["candidates"][0]["p"])
    out = post({"index": 3, "sampling": OPEN})
    assert out.status_code == 404 and "4" in out.json()["detail"] and "3" in out.json()["detail"]
    for field, value in (("temperature", 2.5), ("top_k", -1), ("top_p", 0.01), ("min_p", 0.6)):
        assert post({"index": 0, "sampling": OPEN | {field: value}}).status_code == 422, field
    assert post({"index": -1, "sampling": OPEN}).status_code == 422
    # A read: answered in any state.
    session.state, session.reason_text = "turn", "Un tour est en cours."
    assert post({"index": 0, "sampling": OPEN}).status_code == 200


def test_a_new_generation_erases_the_kept_distribution():
    engine = FakeEngine(output="ab", logits_script=LOGITS_SCRIPT)
    session = booted_session(engine)
    _generate(session, candidates=True)
    assert session.lab_state()["distribution"]["tokens"] == 2
    _generate(session)  # without the candidates: nothing kept any more
    assert session.lab_state()["distribution"]["tokens"] == 0
    with pytest.raises(DistributionMissing):
        session.llm_distribution(0, SCREEN)
    engine.output = "xyz"
    _generate(session, candidates=True)
    assert session.lab_state()["distribution"]["tokens"] == 3
    assert session.llm_distribution(2, SCREEN)["token_text"] == "z"


def test_a_switch_of_model_makes_the_kept_distribution_stale(tmp_path):
    from test_model_switch import _booted, _record_probe, _switch

    from harness_lab.models.load_registry import ModelChoice

    first = FakeEngine(output="ab", logits_script=LOGITS_SCRIPT)
    session, tracker, paths = _booted(tmp_path, {"A": first, "B": FakeEngine()})
    _generate(session, candidates=True)
    assert session.lab_state()["distribution"] == {"tokens": 2}
    _record_probe(paths["B"])
    _, status = _switch(session, ModelChoice("file", paths["B"]), tracker.probe(paths["B"]))
    assert status == "ok"
    session.join()
    assert session.lab_state()["distribution"] == {"tokens": 0}
    with pytest.raises(DistributionMissing):
        session.llm_distribution(0, SCREEN)


def test_the_distribution_is_unavailable_with_the_cloud():
    provider = Provider(sse(delta(content="ok"), delta("stop")))
    cloud = _cloud_session("groq", provider)
    _generate(cloud)
    assert cloud.lab_state()["distribution"] == {"tokens": 0}
    assert cloud.lab_state()["candidates"]["available"] is False
    with pytest.raises(DistributionMissing):
        cloud.llm_distribution(0, SCREEN)


def test_compare_runs_a_then_b_under_one_state():
    engine = FakeEngine(output="Oui", logits_script=LOGITS_SCRIPT)
    session = booted_session(engine)
    # A answers « Oui », B « Non! »: the distribution kept tells them apart.
    engine.outputs = [engine.output] * len(engine.calls) + ["Oui", "Non!"]
    asked = len(engine.candidates)
    hot = Sampling(1.2, 20, 0.8, 0.0)
    mark = get_journal().last_seq()
    request_id = session.llm_compare("Bonjour", SCREEN, hot, candidates=True)
    assert session.state == "llm_lab"
    session.join()
    events = get_journal().events_since(mark)
    lab = [e for e in events if e.context_id == "llm"]
    started = [e.payload["request_id"] for e in lab if e.kind == "llm_generation_started"]
    ended = [e for e in lab if e.kind == "llm_generation_ended"]
    assert started == [f"{request_id}.a", f"{request_id}.b"]
    assert [e.payload["request_id"] for e in ended] == started
    assert all(e.payload["status"] == "completed" for e in ended)
    # B starts after A ended: one after the other, never in parallel.
    first_b = next(e.seq for e in lab if e.step_id == f"{request_id}.b")
    assert ended[0].seq < first_b
    # The state held from A's start to B's end: back to idle once, after B.
    idle = [e for e in events if e.kind == "session_state" and e.payload.get("state") == "idle"]
    assert len(idle) == 1 and idle[0].seq > ended[-1].seq
    assert engine.samplings[-2:] == [SCREEN, hot]
    # The live distribution is A's (« Oui », 3 tokens; B's « Non! » has 4), and B ran
    # without the candidates.
    assert session.lab_state()["distribution"]["tokens"] == 3
    assert session.llm_distribution(0, SCREEN)["token_text"] == "O"
    assert session.llm_distribution(2, SCREEN)["token_text"] == "i"
    assert engine.candidates[asked:] == [CANDIDATES]
    b_tokens = [e.payload for e in lab if e.kind == "llm_token" and e.step_id == f"{request_id}.b"]
    assert "".join(t["text"] for t in b_tokens) == "Non!"
    assert not any(t.get("candidates") for t in b_tokens)
    assert session.state == "idle"


def _twice_zero(session, engine=None, answers=(), sampling=SCREEN):
    """K4: « Deux fois à température 0 » run to its end; returns (ids, A's end, B's end)."""
    if engine is not None:
        engine.outputs = [engine.output] * len(engine.calls) + list(answers)
    mark = get_journal().last_seq()
    request_id = session.llm_compare(
        "Bonjour", sampling, Sampling(2.0, 1, 0.5, 0.5), twice_zero=True
    )
    session.join()
    ended = {
        e.payload["request_id"]: e.payload
        for e in get_journal().events_since(mark)
        if e.kind == "llm_generation_ended"
    }
    return request_id, ended[f"{request_id}.a"], ended[f"{request_id}.b"]


def test_twice_zero_local_identical_runs_both_lanes_at_zero_and_says_it_is_expected():
    engine = FakeEngine(output="Oui")
    session = booted_session(engine)
    request_id, first, second = _twice_zero(session, engine, ["Le chat dort", "Le chat dort"])
    # A's settings but the temperature, for both lanes (B's own settings are ignored).
    zero = replace(SCREEN, temperature=0.0)
    assert engine.samplings[-2:] == [zero, zero]
    assert (first["status"], second["status"]) == ("completed", "completed")
    assert first["twice_zero_verdict"] is None and first["twice_zero_text"] is None
    assert second["twice_zero_verdict"] == "identical" and second["twice_zero_word"] is None
    assert second["twice_zero_text"].startswith("Identiques")
    assert "C'est attendu" in second["twice_zero_text"]
    assert request_id.startswith("llm") and session.state == "idle"


def test_twice_zero_local_different_gives_the_first_differing_word():
    engine = FakeEngine(output="Oui")
    session = booted_session(engine)
    _, _, second = _twice_zero(session, engine, ["Le chat dort ici", "Le chien dort ici"])
    assert second["twice_zero_verdict"] == "different" and second["twice_zero_word"] == 2
    assert second["twice_zero_text"].startswith("Différentes à partir du mot 2.")
    assert "presque à égalité" in second["twice_zero_text"]  # why two draws can differ
    # One answer ending the other's: the verdict points at the first missing word.
    _, _, shorter = _twice_zero(session, engine, ["Le chat dort", "Le chat"])
    assert shorter["twice_zero_word"] == 3
    # Blanks alone do not make two answers differ.
    _, _, spaced = _twice_zero(session, engine, ["Le chat", "Le  chat\n"])
    assert spaced["twice_zero_verdict"] == "identical"


def test_twice_zero_has_no_verdict_when_a_lane_did_not_complete():
    engine = FakeEngine(output="Oui", delay=0.01)
    session = booted_session(engine)
    engine.outputs = [engine.output] * len(engine.calls) + ["Oui", "x" * 400]
    mark = get_journal().last_seq()
    request_id = session.llm_compare("Bonjour", SCREEN, SCREEN, twice_zero=True)

    def b_started() -> bool:
        return any(
            e.kind == "llm_token" and e.step_id == f"{request_id}.b"
            for e in get_journal().events_since(mark)
        )

    deadline = time.monotonic() + 10
    while not b_started():
        assert time.monotonic() < deadline, "B never produced a token"
        time.sleep(0.01)
    assert session.stop() is True
    session.join()
    ended = {
        e.payload["request_id"]: e.payload
        for e in get_journal().events_since(mark)
        if e.kind == "llm_generation_ended"
    }
    assert ended[f"{request_id}.b"]["status"] == "cancelled"
    assert ended[f"{request_id}.b"]["twice_zero_verdict"] is None
    assert ended[f"{request_id}.b"]["twice_zero_text"] is None


def test_twice_zero_with_a_priced_cloud_model_names_no_cause_after():
    provider = _ByTemperature(
        {
            0.0: sse(delta(content="Salut"), delta(content=" toi"), delta("stop")),
        }
    )
    session = _cloud_session("groq", provider)
    assert "twice_zero" not in session.lab_state()  # S6: the page asks the witness only
    before = len(provider.requests)
    _, first, second = _twice_zero(session)
    bodies = [json.loads(r.content) for r in provider.requests[before:]]
    assert [b["temperature"] for b in bodies] == [0.0, 0.0]
    assert second["twice_zero_verdict"] == "identical"
    assert "attendu" not in second["twice_zero_text"]  # the cause is not asserted
    assert first["cost_in_usd"] is not None and second["cost_in_usd"] is not None


def test_twice_zero_cloud_difference_does_not_name_a_cause():
    class _Alternating(Provider):
        def __call__(self, request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            word = "Salut" if len(self.requests) % 2 else "Bonjour"
            return httpx.Response(
                200,
                content=sse(delta(content=f"{word} toi"), delta("stop")),
                headers={"content-type": "text/event-stream"},
            )

    session = _cloud_session("groq", _Alternating(b""))
    _, _, second = _twice_zero(session)
    assert second["twice_zero_verdict"] == "different" and second["twice_zero_word"] == 1
    assert second["twice_zero_text"].startswith("Différentes à partir du mot 1.")
    assert "ne vérifie pas ce que fait le fournisseur" in second["twice_zero_text"]


def test_twice_zero_is_refused_when_the_cloud_model_does_not_take_the_temperature(monkeypatch):
    provider = Provider(sse(delta(content="ok"), delta("stop")))
    session = _cloud_session("groq", provider)
    monkeypatch.setattr(session, "_cloud", session._cloud.model_copy(update={"sampling": []}))
    before = len(provider.requests)
    with pytest.raises(SendRefused) as refused:
        session.llm_compare("Bonjour", SCREEN, SCREEN, twice_zero=True)
    assert "ne laisse pas régler la température" in str(refused.value.reason_text)
    assert session.state == "idle" and len(provider.requests) == before


def test_twice_zero_two_answers_without_text_give_no_identical_verdict():
    """Review K4: two empty answers (reasoning only, or the reserve reached while reasoning)
    are not « Identiques »: the verdict says there is no text to compare."""
    engine = FakeEngine(output="Oui")
    session = booted_session(engine)
    _, first, second = _twice_zero(session, engine, ["", " \n"])
    assert (first["status"], second["status"]) == ("completed", "completed")
    assert second["twice_zero_verdict"] == "no_text" and second["twice_zero_word"] is None
    assert second["twice_zero_text"].startswith("Pas de verdict")
    assert "Identiques" not in second["twice_zero_text"]
    # One answer with text, the other without: they differ from the first word.
    _, _, one = _twice_zero(session, engine, ["", "Le chat"])
    assert one["twice_zero_verdict"] == "different" and one["twice_zero_word"] == 1


def test_twice_zero_verdicts_in_english_and_german():
    engine = FakeEngine(output="Oui")
    session = booted_session(engine)
    expected = {
        "en": ("Identical:", "Different from word 2 on.", "No verdict:"),
        "de": ("Identisch:", "Unterschiedlich ab Wort 2.", "Kein Urteil:"),
    }
    for lang, (same, other, none) in expected.items():
        session.set_language(lang)
        _, _, identical = _twice_zero(session, engine, ["Le chat", "Le chat"])
        _, _, different = _twice_zero(session, engine, ["Le chat", "Le chien"])
        _, _, empty = _twice_zero(session, engine, ["", ""])
        assert identical["twice_zero_text"].startswith(same)
        assert different["twice_zero_text"].startswith(other)
        assert empty["twice_zero_text"].startswith(none)
        assert "{" not in identical["twice_zero_text"] + different["twice_zero_text"]


def test_twice_zero_the_session_cap_refuses_b_once_a_reached_it():
    """Review K4: the cap (CAP-4) applies to each of the two calls, as everywhere else: A's
    cost reaches it, B is not sent, ends in error and no verdict is given."""
    config.settings_path().parent.mkdir(parents=True, exist_ok=True)
    config.settings_path().write_text(
        json.dumps({"finops": {"max_session_usd": 1e-9}}), encoding="utf-8"
    )
    provider = Provider(sse(delta(content="Salut toi"), delta("stop")))
    session = _cloud_session("groq", provider)
    before = len(provider.requests)
    mark = get_journal().last_seq()
    _, first, second = _twice_zero(session)
    assert len(provider.requests) - before == 1  # A only
    assert first["status"] == "completed" and first["cost_in_usd"] is not None
    assert second["status"] == "error" and second["twice_zero_verdict"] is None
    errors = [e.payload for e in get_journal().events_since(mark) if e.kind == "harness_error"]
    assert [e["cause"] for e in errors] == ["max_session_usd"]
    assert session.state == "idle"


def test_twice_zero_route_and_page_texts():
    session = booted_session(FakeEngine(output="ok"))
    client = _web(session)
    good = {"temperature": 0.2, "top_k": 5, "top_p": 0.9, "min_p": 0.05}
    answer = client.post(
        "/api/intentions/llm_compare",
        json={"prompt": "Bonjour", "sampling_a": good, "sampling_b": good, "twice_zero": True},
        headers=ORIGIN,
    )
    assert answer.status_code == 200
    session.join()
    for lang, needle in (("fr", "température 0"), ("en", "temperature 0"), ("de", "Temperatur 0")):
        path = config.content_file("llm_lab.yaml", lang)
        compare = yaml.safe_load(path.read_text(encoding="utf-8"))["compare"]
        keys = [k for k in compare if k.startswith("twice_zero_")]
        assert sorted(keys) == [
            "twice_zero_button_text",
            "twice_zero_intro_text",
            "twice_zero_running_text",
            "twice_zero_verdict_label_text",
        ]
        assert needle in compare["twice_zero_intro_text"] + compare["twice_zero_button_text"]


def test_compare_route_refused_outside_idle_validated_and_stopped_whole():
    session = booted_session(FakeEngine())
    client = _web(session)
    good = {"temperature": 0.2, "top_k": 5, "top_p": 0.9, "min_p": 0.05}
    body = {"prompt": "Bonjour", "sampling_a": good, "sampling_b": good | {"temperature": 1.2}}

    def post(payload: dict):
        return client.post("/api/intentions/llm_compare", json=payload, headers=ORIGIN)

    answer = post(body)
    assert answer.status_code == 200
    request_id = answer.json()["request_id"]
    assert answer.json()["request_ids"] == [f"{request_id}.a", f"{request_id}.b"]
    session.join()
    assert post(body | {"sampling_b": good | {"top_k": -1}}).status_code == 422
    assert post(body | {"prompt": ""}).status_code == 422
    session.state, session.reason_text = "turn", "Un tour est en cours."
    mark = get_journal().last_seq()
    busy = post(body)
    assert busy.status_code == 409 and "Un tour est déjà en cours" in busy.json()["detail"]
    assert not [e for e in get_journal().events_since(mark) if e.context_id == "llm"]

    # « Arrêter » during A: neither A nor B goes on, back to idle.
    gate = threading.Event()
    engine = FakeEngine(output="x" * 200, delay=0.01, gate=gate)
    stopped = booted_session(engine)
    calls = len(engine.calls)
    mark = get_journal().last_seq()
    request_id = stopped.llm_compare("Bonjour", SCREEN, Sampling(1.2, 20, 0.8, 0.0))
    assert stopped.state == "llm_lab"
    with pytest.raises(SendRefused):
        stopped.llm_generate("Pendant la comparaison", SCREEN)
    assert stopped.stop() is True
    gate.set()
    stopped.join()
    lab = [e for e in get_journal().events_since(mark) if e.context_id == "llm"]
    ended = {
        e.payload["request_id"]: e.payload["status"]
        for e in lab
        if e.kind == "llm_generation_ended"
    }
    assert ended == {f"{request_id}.a": "cancelled", f"{request_id}.b": "cancelled"}
    started = [e.payload["request_id"] for e in lab if e.kind == "llm_generation_started"]
    assert started == [f"{request_id}.a"]
    assert len(engine.calls) <= calls + 1  # B never reached the engine
    assert stopped.state == "idle"


@pytest.mark.parametrize("when", ["a_done", "b_opens"])
def test_stop_between_a_and_b_keeps_a_and_writes_nothing_in_b(when):
    """Review S6: « Arrêter » as A gives its last token, or as B opens its call."""

    class Stopping(FakeEngine):
        armed = 0

        def complete(self, *args, **kwargs):
            if self.armed:
                self.armed += 1
            if self.armed == 3 and when == "b_opens":
                session.stop()
            yield from super().complete(*args, **kwargs)
            if self.armed == 2 and when == "a_done":
                session.stop()

    engine = Stopping(output="Oui")
    session = booted_session(engine)
    engine.armed = 1
    mark = get_journal().last_seq()
    request_id = session.llm_compare("Bonjour", SCREEN, SCREEN)
    session.join()
    lab = [e for e in get_journal().events_since(mark) if e.context_id == "llm"]
    ended = [e.payload for e in lab if e.kind == "llm_generation_ended"]
    assert [e["request_id"] for e in ended] == [f"{request_id}.a", f"{request_id}.b"]
    assert ended[1]["status"] == "cancelled"
    lanes = [e.payload["request_id"] for e in lab if e.kind == "llm_token"]
    assert lanes == [f"{request_id}.a"] * 3
    assert session.state == "idle"


def test_stop_during_b_keeps_a_completed_and_ends_b_cancelled():
    """Restes du 2026-10-01 (story 5, IA3 and BH10): « Arrêter » while B runs, A done."""
    engine = FakeEngine(output="Oui", delay=0.01)
    session = booted_session(engine)
    engine.outputs = [engine.output] * len(engine.calls) + ["Oui", "x" * 400]
    hot = Sampling(1.2, 20, 0.8, 0.0)
    mark = get_journal().last_seq()
    request_id = session.llm_compare("Bonjour", SCREEN, hot)
    first, second = f"{request_id}.a", f"{request_id}.b"

    def b_tokens() -> list:
        return [
            e
            for e in get_journal().events_since(mark)
            if e.kind == "llm_token" and e.step_id == second
        ]

    deadline = time.monotonic() + 10
    while not b_tokens():
        assert time.monotonic() < deadline, "B never produced a token"
        time.sleep(0.01)
    assert session.state == "llm_lab"
    with pytest.raises(SendRefused):
        session.send("Pendant B")
    assert session.stop() is True
    session.join()

    events = get_journal().events_since(mark)
    lab = [e for e in events if e.context_id == "llm"]
    ended = {
        e.payload["request_id"]: e.payload["status"]
        for e in lab
        if e.kind == "llm_generation_ended"
    }
    assert ended == {first: "completed", second: "cancelled"}
    started = [e.payload["request_id"] for e in lab if e.kind == "llm_generation_started"]
    assert started == [first, second]
    assert 0 < len(b_tokens()) < 400  # B began, then stopped
    assert engine.samplings[-2:] == [SCREEN, hot]
    idle = [e for e in events if e.kind == "session_state" and e.payload.get("state") == "idle"]
    assert len(idle) == 1 and session.state == "idle"
    assert session.stop() is False  # nothing left to stop


class _ByTemperature(Provider):
    """A provider whose answer depends on the temperature sent: A and B told apart."""

    def __init__(self, answers: dict[float, bytes]) -> None:
        super().__init__(b"")
        self.answers = answers

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        self.sent_at.append(time.monotonic())
        body = json.loads(request.content)
        answer = self.answers.get(body.get("temperature"))
        if answer is None:  # a clear failure, not a KeyError inside the transport
            return httpx.Response(500, json={"unexpected": body})
        return httpx.Response(200, content=answer, headers={"content-type": "text/event-stream"})


def test_compare_with_a_cloud_model_calls_the_provider_twice_a_then_b():
    """Restes du 2026-10-01 (story 5, IA3 and BH10): A/B with a cloud model, `_lab_cloud_call`
    twice, one after the other, each with its own sampling (what the provider takes)."""
    provider = _ByTemperature(
        {
            0.2: sse(delta(content="Sa"), delta(content="lut"), delta("stop")),
            1.2: sse(delta(content="No"), delta(content="n"), delta("stop")),
        }
    )
    session = _cloud_session("groq", provider)
    before = len(provider.requests)
    hot = Sampling(1.2, 20, 0.8, 0.0)
    mark = get_journal().last_seq()
    request_id = session.llm_compare("Bonjour", SCREEN, hot)
    session.join()

    bodies = [json.loads(r.content) for r in provider.requests[before:]]
    assert [(b["temperature"], b["top_p"]) for b in bodies] == [(0.2, 0.9), (1.2, 0.8)]
    assert all("top_k" not in b and "min_p" not in b for b in bodies)
    assert all(b["messages"] == [{"role": "user", "content": "Bonjour"}] for b in bodies)

    events = get_journal().events_since(mark)
    lab = [e for e in events if e.context_id == "llm"]
    first, second = f"{request_id}.a", f"{request_id}.b"
    started = [e for e in lab if e.kind == "llm_generation_started"]
    ended = [e for e in lab if e.kind == "llm_generation_ended"]
    assert [e.payload["request_id"] for e in started] == [first, second]
    assert [e.payload["request_id"] for e in ended] == [first, second]
    assert all(e.payload["status"] == "completed" for e in ended)
    assert ended[0].seq < started[1].seq  # never in parallel
    assert all(e.payload["unit"] == "fragment" and not e.payload["exact"] for e in started)
    calls = [e.payload["sampling"] for e in lab if e.kind == "model_call_started"]
    assert [(c["temperature"], c["source"]) for c in calls] == [(0.2, "screen"), (1.2, "screen")]

    def text(step: str) -> str:
        return "".join(
            e.payload["text"] for e in lab if e.kind == "llm_token" and e.step_id == step
        )

    assert (text(first), text(second)) == ("Salut", "Non")
    idle = [e for e in events if e.kind == "session_state" and e.payload.get("state") == "idle"]
    assert len(idle) == 1 and idle[0].seq > ended[-1].seq
    # No live distribution with a cloud model, after a comparison as after « Générer ».
    assert session.lab_state()["distribution"] == {"tokens": 0}
    with pytest.raises(DistributionMissing):
        session.llm_distribution(0, SCREEN)


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_every_section_asks_its_questions(lang):
    content = llm_lab.load_lab_content(lang)
    for name, section in content.sections:
        assert section.questions_text, name
        assert all(q.strip() for q in section.questions_text), name


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_every_question_has_a_short_answer(lang):
    """F4 (L-01): one answer per question, two or three sentences at most."""
    content = llm_lab.load_lab_content(lang)
    for name, section in content.sections:
        assert len(section.answers_text) == len(section.questions_text), name
        for answer in section.answers_text:
            sentences = [s for s in re.split(r"[.!?]\s+", answer.strip()) if s]
            assert 1 <= len(sentences) <= 3, (name, answer)


def test_answers_must_match_the_questions():
    with pytest.raises(ValueError, match="one answer per question"):
        llm_lab.LabSection(title_text="t", intro_text="i", questions_text=["q"], answers_text=[])


@pytest.mark.parametrize(
    ("lang", "one", "other"),
    [
        ("fr", "1 autre candidat lu", "2 autres candidats lus"),
        ("en", "1 other candidate read", "2 other candidates read"),
        ("de", "1 weiterer gelesener Kandidat", "2 weitere gelesene Kandidaten"),
    ],
)
def test_other_candidates_agree(lang, one, other):
    """F4 (L-02): « 1 autre candidat » in the singular, the plural from 2 on."""
    more = llm_lab.load_lab_content(lang).distribution.more_text
    assert one in more.one.replace("{reste}", "1")
    assert other in more.other.replace("{reste}", "2")


@pytest.mark.parametrize(
    ("lang", "titles"),
    [
        ("fr", ("Entrée", "Transformation", "Sortie")),
        ("en", ("Input", "Transformation", "Output")),
        ("de", ("Eingabe", "Transformation", "Ausgabe")),
    ],
)
def test_stage_titles_are_written_in_the_page_language(lang, titles):
    """F4 (L-02): « Entrée, Transformation, Sortie », not the capitalised « INPUT »."""
    stages = llm_lab.load_lab_content(lang).stages
    assert (stages.input.title_text, stages.transfo.title_text, stages.output.title_text) == titles


def _essential_neutral() -> dict[str, float]:
    """`SAMPLING_NEUTRAL` of llm.js: what the hidden settings send in « Essentiel »."""
    js = (_STATIC_DIR / "llm.js").read_text(encoding="utf-8")
    body = re.search(r"const SAMPLING_NEUTRAL = \{([^}]*)\}", js).group(1)
    return {k: float(v) for k, v in re.findall(r"(\w+):\s*([\d.]+)", body)}


def test_essential_mode_hides_no_setting_that_acts():
    """F4 (revue, constat 2): in « Essentiel » the three hidden settings take a neutral value,
    inside the screen's bounds, that never leaves a candidate out: the Draw can never write
    « écarté (top-p) » for a setting the page does not show. The harness's own values would."""
    from harness_lab.models.engine import DEFAULT_SAMPLING, SAMPLING_BOUNDS

    neutral = _essential_neutral()
    assert set(neutral) == {"top_k", "top_p", "min_p"}
    for name, value in neutral.items():
        low, high = SAMPLING_BOUNDS[name]
        assert low <= value <= high, name
    rng = random.Random(4)
    for temperature in (0.0, 0.7, 1.5):
        sampling = Sampling(temperature=temperature, **neutral)
        for _ in range(50):
            raw = sorted((rng.random() ** 3 for _ in range(TOP)), reverse=True)
            total = sum(raw) / rng.uniform(0.6, 1.0)
            values = [v / total for v in raw]
            tail = max(0.0, 1.0 - sum(values))
            assert dropped_by(values, tail, sampling) == [None] * len(values)
    values = [0.5, 0.2, 0.1, 0.05, 0.01, 0.001]
    assert "top-p" in dropped_by(values, 1 - sum(values), DEFAULT_SAMPLING)


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_token_counts_agree_in_singular_and_plural(lang):
    """Correctif nuit du 2026-10-01 (restes différés) : « 1 tokens produits » n'accordait pas
    le singulier (section 5), de même « Réponse : 1 tokens » (schéma de la fenêtre) et
    `reasoning.count_text`. Every count-bearing text of `llm_lab.yaml` is now a `{one, other}`
    pair (`llm_lab.PluralText`), present and distinct in the three languages."""
    content = llm_lab.load_lab_content(lang)
    plural_fields = {
        "tokenization": ("token_noun", "character_noun", "more_text"),
        "reading": ("token_noun",),
        "generation": ("count_text", "fragments_text"),
        "reasoning": ("count_text", "fragments_count_text", "reserve_text"),
        "window": ("output_text", "output_fragments_text"),
    }
    for section_name, fields in plural_fields.items():
        section = getattr(content, section_name)
        for field in fields:
            forms = getattr(section, field)
            assert forms.one and forms.other, (section_name, field)
            # German « Zeichen » (character) is invariant; every other noun agrees.
            if (section_name, field) != ("tokenization", "character_noun") or lang != "de":
                assert forms.one != forms.other, (section_name, field)


def test_generation_started_carries_the_window_shares():
    session = booted_session(FakeEngine(output="ok"))
    events = _generate(session)
    started = next(e.payload for e in events if e.kind == "llm_generation_started")
    assert started["usable"] == session._window - started["reserve"]
    assert {"window", "usable", "reserve", "prompt_tokens"} <= set(started["figures_text"])


# ---------- lot 6 of 2026-10-04: the model's loop in three stages ----------

QWEN35_HEADER = {
    "general.architecture": "qwen35",
    "qwen35.block_count": 24,
    "qwen35.embedding_length": 2048,
    "qwen35.feed_forward_length": 6144,
    "qwen35.attention.head_count": 8,
    "qwen35.attention.head_count_kv": 2,
    "qwen35.full_attention_interval": 4,
    "qwen35.ssm.state_size": 128,
}
MOE_HEADER = {
    "general.architecture": "qwen3moe",
    "qwen3moe.feed_forward_length": 6144,
    "qwen3moe.expert_feed_forward_length": 768,
    "qwen3moe.expert_count": 128,
    "qwen3moe.expert_used_count": 8,
    "qwen3moe.attention.head_count_kv": 4,
}


def test_a_dense_header_is_dense_without_banner():
    arch = llm_lab.architecture_from_header(
        {
            "general.architecture": "qwen3",
            "qwen3.feed_forward_length": 3072,
            "qwen3.attention.head_count_kv": 8,
            "qwen3.expert_count": 0,
        }
    )
    assert arch["family"] == "dense" and arch["name"] == "qwen3"
    assert (arch["feed_forward_length"], arch["kv_head_count"]) == (3072, 8)
    assert arch["attention_interval"] is None and arch["expert_count"] is None
    assert arch["figures_text"]["feed_forward_length"] == "3 072"


def test_a_hybrid_header_says_its_full_attention_interval():
    arch = llm_lab.architecture_from_header(QWEN35_HEADER)
    assert arch["family"] == "hybrid" and arch["attention_interval"] == 4
    assert arch["figures_text"]["attention_interval"] == "4"
    assert arch["kv_head_count"] == 2 and arch["feed_forward_length"] == 6144
    # Without the interval key: a per-layer `head_count_kv` whose zeros are the recurrent
    # layers, every fourth one attending.
    per_layer = {
        "general.architecture": "qwen3next",
        "qwen3next.attention.head_count_kv": [0, 0, 0, 2] * 6,
    }
    arch = llm_lab.classify_header(per_layer)
    assert arch["family"] == "hybrid" and arch["attention_interval"] == 4
    irregular = {"general.architecture": "lfm2", "lfm2.attention.head_count_kv": [0, 8, 0, 0, 8]}
    arch = llm_lab.classify_header(irregular)
    assert arch["family"] == "hybrid" and arch["attention_interval"] is None
    assert llm_lab.classify_header({"general.architecture": "mamba2"})["family"] == "hybrid"
    for key in ("rwkv7.wkv.head_size", "rwkv7.shortconv.l_cache", "rwkv7.ssm.conv_kernel"):
        family = llm_lab.classify_header({"general.architecture": "rwkv7x", key: 64})["family"]
        assert family == "dense", key  # another architecture's keys: not its own
        own = key.replace("rwkv7.", "rwkv7x.")
        family = llm_lab.classify_header({"general.architecture": "rwkv7x", own: 64})["family"]
        assert family == "hybrid", own
    # Story 2 (LFM3): hybrid from its per-layer `head_count_kv` zeros, `lfm3` need not join
    # `HYBRID_ARCHITECTURES`.
    assert llm_lab.classify_header(LFM3_1_7B)["family"] == "hybrid"


def test_a_mixture_of_experts_and_a_hybrid_with_experts():
    arch = llm_lab.architecture_from_header(MOE_HEADER)
    assert arch["family"] == "moe"
    assert (arch["expert_count"], arch["expert_used_count"]) == (128, 8)
    assert arch["feed_forward_length"] == 768  # an expert's own width
    assert arch["figures_text"]["expert_count"] == "128"
    both = llm_lab.classify_header(
        QWEN35_HEADER | {"qwen35.expert_count": 256, "qwen35.expert_used_count": 8}
    )
    assert both["family"] == "hybrid" and both["attention_interval"] == 4
    assert (both["expert_count"], both["expert_used_count"]) == (256, 8)  # noted besides


def test_an_unread_header_is_unknown_and_never_fails(tmp_path):
    for meta in (None, {}, {"general.architecture": ""}, {"general.architecture": 3}):
        arch = llm_lab.architecture_from_header(meta)
        assert arch["family"] == "unknown" and arch["name"] is None
    assert llm_lab.read_architecture(None)["family"] == "unknown"
    assert llm_lab.read_architecture(tmp_path / "absent.gguf")["family"] == "unknown"
    (tmp_path / "not.gguf").write_bytes(b"NOPE")
    assert llm_lab.read_architecture(tmp_path / "not.gguf")["family"] == "unknown"


def test_the_header_is_read_once_per_modification_time(tmp_path, monkeypatch):
    import os

    path = write_gguf(tmp_path / "qwen35.gguf", QWEN35_HEADER)
    reads: list[str] = []
    real = gguf_meta.try_read_metadata
    monkeypatch.setattr(gguf_meta, "try_read_metadata", lambda p: reads.append(p) or real(p))
    llm_lab.read_architecture.cache_clear()
    try:
        first = llm_lab.read_architecture(path)
        again = llm_lab.read_architecture(path, lang="en")
        assert first["family"] == again["family"] == "hybrid" and len(reads) == 1
        first["figures_text"]["attention_interval"] = "x"  # the cache keeps its own copy
        assert llm_lab.read_architecture(path)["figures_text"]["attention_interval"] == "4"
        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10**9))
        assert llm_lab.read_architecture(path)["family"] == "hybrid" and len(reads) == 2
    finally:
        llm_lab.read_architecture.cache_clear()


def _booted_at(engine: FakeEngine, path) -> object:  # noqa: ANN001
    """`booted_session`, the active model's file at `path` (its header read by the screen)."""
    from harness_lab.session.app_session import AppSession

    context = {"context": {"window": 4096, "near_limit_ratio": 0.8}}
    session = AppSession(
        config.Config(values=config._deep_merge(context, {})),
        engine_factory=lambda p, n_ctx: engine,
    )
    session.boot(str(path)).result()
    return session


def test_the_tokenized_dimensions_carry_the_architecture(tmp_path):
    llm_lab.read_architecture.cache_clear()
    path = write_gguf(tmp_path / "qwen35.gguf", QWEN35_HEADER)
    session = _booted_at(SpecialEngine(), path)
    dims = _tokenized(session, "Le chat")["dimensions"]
    assert dims["architecture"]["family"] == "hybrid"
    assert dims["architecture"]["attention_interval"] == 4
    assert dims["figures_text"]["max_id"] == "1 003"  # « entre 0 et 1 003 »
    # No GGUF header to read (here a file that is not one): the architecture is unknown.
    unknown = _tokenized(booted_session(SpecialEngine()), "Le chat")["dimensions"]
    assert unknown["architecture"]["family"] == "unknown"
    assert llm_lab.dimensions_payload(None, "x")["architecture"] is None  # the default


class _ServedEngine(SpecialEngine):
    """A served model's adapter, as `OllamaRawEngine.dimensions` answers: its sizes and its
    source as a `Message` (never an empty dict: the header is read for the architecture)."""

    def dimensions(self) -> dict:
        from harness_lab.messages import Message

        return super().dimensions() | {"source_text": Message("models.servers.dimensions.ollama")}


def _served_at(engine: FakeEngine, gguf_path: str | None) -> object:
    """A booted session whose active model is one a server serves, its file at `gguf_path`."""
    from harness_lab.models.discovery import ModelCandidate
    from harness_lab.models.load_registry import ModelChoice

    session = booted_session(engine)
    candidate = ModelCandidate(
        source="server",
        path="llama_server/m.gguf",
        status="server",
        ref="llama_server/m.gguf",
        provider="llama-server",
        engine="llama_server",
        name="m.gguf",
        gguf_path=gguf_path,
    )
    session._active = ModelChoice.served(candidate)
    return session


def test_a_served_model_with_a_readable_file_shows_its_architecture(tmp_path):
    llm_lab.read_architecture.cache_clear()
    path = write_gguf(tmp_path / "served.gguf", QWEN35_HEADER)
    session = _served_at(_ServedEngine(), str(path))
    dims = _tokenized(session, "Le chat")["dimensions"]
    assert dims["architecture"]["family"] == "hybrid"
    assert dims["architecture"]["name"] == "qwen35"
    assert dims["architecture"]["attention_interval"] == 4
    assert dims["source_text"].startswith("Vocabulaire lu par le tokenizer")
    assert "inconnue" not in dims["source_text"]


def test_llama_server_with_a_readable_file_shows_its_architecture(monkeypatch, tmp_path):
    """N7 (AC 1): the real llama-server adapter, whose `/props` file is on this disk: its
    sizes come from the server, the architecture from the file's header."""
    llm_lab.read_architecture.cache_clear()
    path = write_gguf(tmp_path / "served.gguf", QWEN35_HEADER)
    server = SizedServer()
    server.model_path = str(path)  # `/props`: the file it loaded, on this disk
    monkeypatch.setattr(servers, "default_transport", httpx.MockTransport(server))
    candidate = _candidate("llama_server")
    candidate.gguf_path = servers.local_path(server.model_path)  # as discovery sets it
    session = _session()
    assert session.boot_server(candidate).result() == "ok"
    dims = _tokenized(session)["dimensions"]
    assert dims["architecture"]["family"] == "hybrid" and dims["architecture"]["name"] == "qwen35"
    assert dims["layer_count"] == 24  # the header's, the server not giving it
    assert "llama-server (/v1/models)" in dims["source_text"]
    assert "inconnue" not in dims["source_text"]


@pytest.mark.parametrize(
    ("language", "source", "reason"),
    [
        ("en", "Vocabulary read by the tokenizer", "The architecture stays unknown"),
        ("de", "Vokabular", "Die Architektur bleibt unbekannt"),
    ],
)
def test_a_served_model_source_and_reason_are_in_the_session_language(
    tmp_path, language, source, reason
):
    """N7: the adapter's `Message` and the reason, both in the session's language."""
    llm_lab.read_architecture.cache_clear()
    session = _served_at(_ServedEngine(), None)
    session.set_language(language)
    text = _tokenized(session, "Le chat")["dimensions"]["source_text"]
    assert text.startswith(source) and reason in text
    assert "Vocabulaire" not in text and "inconnue" not in text


def test_a_served_model_with_an_unreadable_relative_path_says_why(tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path / "data"))
    llm_lab.read_architecture.cache_clear()
    # A relative path under no models directory: HarnessLab never searches for it.
    session = _served_at(SpecialEngine(), "missing/served.gguf")
    dims = _tokenized(session, "Le chat")["dimensions"]
    assert dims["architecture"]["family"] == "unknown"
    assert dims["source_text"] == (
        "Lues dans le faux moteur. L'architecture reste inconnue : le serveur ne donne pas de "
        "fichier que cet ordinateur peut lire."
    )
    assert dims["embedding_length"] == 2048  # the sizes the adapter gave stay
    no_path = _tokenized(_served_at(SpecialEngine(), None), "Le chat")["dimensions"]
    assert no_path["architecture"]["family"] == "unknown"
    assert "L'architecture reste inconnue" in no_path["source_text"]


def test_a_served_model_with_a_readable_file_without_architecture_keeps_its_source(tmp_path):
    """N7: a file read but whose header names no architecture is not « no readable file »."""
    llm_lab.read_architecture.cache_clear()
    path = tmp_path / "not-a-gguf.gguf"
    path.write_bytes(b"not a gguf")
    dims = _tokenized(_served_at(SpecialEngine(), str(path)), "Le chat")["dimensions"]
    assert dims["architecture"]["family"] == "unknown"
    assert dims["source_text"] == "Lues dans le faux moteur."


@pytest.mark.parametrize("path", ["\\\\host\\share\\m.gguf", "//host/share/m.gguf", "\\\\.\\CON"])
def test_a_network_or_device_path_from_the_server_is_never_opened(path, monkeypatch):
    """N7: a path `/props` gives is never a network share nor a device (Windows would
    authenticate to the host or block): refused before any access to the disk."""

    def no_access(*args, **kwargs):  # noqa: ANN002, ANN003
        raise AssertionError("the path was accessed")

    monkeypatch.setattr(servers.Path, "is_file", no_access)
    assert servers.local_path(path) is None


def test_an_absolute_path_from_the_server_must_be_a_regular_file(tmp_path):
    """N7: an absolute path is kept only when it names a regular file of this disk."""
    target = tmp_path / "m.gguf"
    target.write_bytes(b"GGUF")
    assert servers.local_path(str(target)) == str(target)
    assert servers.local_path(str(tmp_path)) is None  # a directory
    assert servers.local_path(str(tmp_path / "missing.gguf")) is None


def test_a_loaded_file_without_header_keeps_its_plain_source_text(tmp_path):
    llm_lab.read_architecture.cache_clear()
    dims = _tokenized(booted_session(SpecialEngine()), "Le chat")["dimensions"]
    assert dims["source_text"] == "Lues dans le faux moteur."  # no served-model reason here


def _step(session, prompt="Bonjour", continuation=(), sampling=SCREEN) -> tuple[str, list]:  # noqa: ANN001
    mark = get_journal().last_seq()
    request_id = session.llm_step(prompt, list(continuation), sampling)
    session.join()
    return request_id, get_journal().events_since(mark)


def test_a_step_draws_one_token_with_its_candidates():
    engine = FakeEngine(output="xyz", logits_script=LOGITS_SCRIPT)
    session = booted_session(engine)
    history = list(session._history)
    request_id, events = _step(session)
    assert request_id.startswith("llm") and request_id.endswith(".step")
    lab = [e for e in events if e.context_id == "llm"]
    assert all(e.step_id == request_id for e in lab)
    tokens = [e.payload for e in lab if e.kind == "llm_token"]
    assert len(tokens) == 1 and tokens[0]["text"] == "x" and tokens[0]["candidates"]
    assert tokens[0]["request_id"] == request_id
    ended = next(e.payload for e in lab if e.kind == "llm_generation_ended")
    assert ended["request_id"] == request_id and ended["answer_tokens"] == 1
    assert engine.samplings[-1] == SCREEN and engine.candidates[-1] == CANDIDATES
    started = next(e.payload for e in lab if e.kind == "llm_generation_started")
    assert engine.calls[-1] == list(started["rendered"].encode())  # the text, no template
    # `/distribution` index 0 draws the step's token again, with what leaves each one out.
    assert session.lab_state()["distribution"] == {"tokens": 1}
    again = session.llm_distribution(0, Sampling(1.0, 2, 1.0, 0.0))
    assert again["token_text"] == "x"
    assert again["dropped_by"][:3] == [None, None, "top-k"]
    assert session.state == "idle" and session._history == history


def test_a_step_reads_the_input_ids_without_the_template_unlike_generate():
    """Spec « le pas de l'OUTPUT lit le texte de l'INPUT »: the engine reads the very ids of
    the INPUT (`llm_tokenize`), no template marker; « Générer » keeps the template."""
    engine = FakeEngine(output="xyz", logits_script=LOGITS_SCRIPT)
    session = booted_session(engine)
    text = "Le chat dort sur le"
    _, events = _step(session, text)
    assert engine.calls[-1] == engine.tokenize(text)
    started = next(e.payload for e in events if e.kind == "llm_generation_started")
    assert started["rendered"] == text and "<|im_start|>" not in started["rendered"]
    assert started["prompt_tokens"] == len(engine.tokenize(text))
    assert _tokenized(session, text)["bos_token"] is None  # no `adds_bos`: no BOS
    generated = _generate(session, text, candidates=True)
    rendered = next(e.payload for e in generated if e.kind == "llm_generation_started")
    assert rendered["rendered"].startswith("<|im_start|>user\n" + text)
    assert rendered["rendered"].endswith("<|im_start|>assistant\n")


def test_a_step_reads_the_tokens_already_added_and_draws_again_at_the_same_place():
    engine = FakeEngine(output="xyz", logits_script=LOGITS_SCRIPT)
    session = booted_session(engine)
    _, events = _step(session, "Bonjour", [65, 66])
    started = next(e.payload for e in events if e.kind == "llm_generation_started")
    assert started["rendered"] == "BonjourAB"
    assert engine.calls[-1] == engine.tokenize("Bonjour") + [65, 66]
    assert started["prompt_tokens"] == len(engine.calls[-1])
    first = list(engine.calls[-1])
    _step(session, "Bonjour", [65, 66])  # « Tirer » again: the same text, the same tokens
    assert engine.calls[-1] == first


class BosEngine(FakeEngine):
    """A vocabulary that asks a begin-of-text token (Gemma, Llama): `<s>`, id 1."""

    def __init__(self, bos_text: str = "<s>", **kwargs) -> None:  # noqa: ANN003
        super().__init__(**kwargs)
        self.bos_text = bos_text

    def adds_bos(self) -> int | None:
        return 1

    def metadata(self) -> EngineMetadata:
        return replace(super().metadata(), bos_token=self.bos_text)


def test_a_step_reads_the_bos_first_when_the_model_asks_one_and_names_it():
    engine = BosEngine(output="xyz", logits_script=LOGITS_SCRIPT)
    session = booted_session(engine)
    payload = _tokenized(session, "Le chat")
    assert payload["bos_token"] == "<s>"
    assert payload["token_count"] == len("Le chat")  # the chips and counts unchanged
    assert [t["id"] for t in payload["tokens"]] == engine.tokenize("Le chat")
    _, events = _step(session, "Le chat", [65])
    assert engine.calls[-1] == [1] + engine.tokenize("Le chat") + [65]
    started = next(e.payload for e in events if e.kind == "llm_generation_started")
    assert started["rendered"] == "<s>Le chatA"
    # A BOS without a text in the metadata: its piece names it.
    unnamed = booted_session(BosEngine(bos_text="", output="x", logits_script=LOGITS_SCRIPT))
    assert _tokenized(unnamed, "Le chat")["bos_token"] == "\x01"


def test_an_engine_whose_adds_bos_fails_reads_no_bos_and_never_fails():
    class Failing(FakeEngine):
        def adds_bos(self) -> int | None:
            raise RuntimeError("llama.cpp ne sait pas")

    engine = Failing(output="xyz", logits_script=LOGITS_SCRIPT)
    session = booted_session(engine)
    assert _tokenized(session, "Le chat")["bos_token"] is None
    _step(session, "Le chat")
    assert engine.calls[-1] == engine.tokenize("Le chat")
    assert session.state == "idle"


def test_a_step_never_reasons_even_for_a_model_that_always_reasons():
    engine, session = _reasoning_session("Réponse.")
    engine.logits_script = LOGITS_SCRIPT
    session._caps = replace(session._caps, reasoning_always=True)
    _, events = _step(session, "Le chat dort sur le")
    started = next(e.payload for e in events if e.kind == "llm_generation_started")
    assert started["reasoning"] is False and "<think>" not in started["rendered"]
    assert engine.calls[-1] == engine.tokenize("Le chat dort sur le")
    tokens = [e.payload for e in events if e.kind == "llm_token"]
    assert len(tokens) == 1 and tokens[0]["channel"] == "text"


def test_a_step_is_refused_outside_idle_without_an_engine_in_process_or_beyond_bounds(
    monkeypatch,
):
    session = booted_session(SpecialEngine())  # a vocabulary of 1 004 tokens
    mark = get_journal().last_seq()
    for continuation in ([1] * 65, [1004], [-1]):
        with pytest.raises(SendRefused):
            session.llm_step("Bonjour", continuation, SCREEN)
    session.state, session.reason_text = "turn", "Un tour est en cours."
    with pytest.raises(SendRefused):
        session.llm_step("Bonjour", [], SCREEN)
    session.state, session.reason_text = "idle", None
    assert not [e for e in get_journal().events_since(mark) if e.context_id == "llm"]
    request_id, _ = _step(session, "Bonjour", [1002] * 64)  # in the vocabulary, 64 of them
    assert request_id.endswith(".step") and session.state == "idle"

    server = FakeServer()
    monkeypatch.setattr(servers, "default_transport", httpx.MockTransport(server))
    served = _booted("llama_server")
    with pytest.raises(SendRefused) as refused:
        served.llm_step("Bonjour", [], SCREEN)
    assert "llama-server" in refused.value.reason_text and served.state == "idle"
    provider = Provider(sse(delta(content="ok"), delta("stop")))
    with pytest.raises(SendRefused):
        _cloud_session("groq", provider).llm_step("Bonjour", [], SCREEN)


def test_step_route_answers_validates_and_refuses():
    engine = SpecialEngine(output="ab", logits_script=LOGITS_SCRIPT)
    session = booted_session(engine)
    client = _web(session)
    good = {"temperature": 0.2, "top_k": 5, "top_p": 0.9, "min_p": 0.05}

    def post(body: dict):
        return client.post("/api/intentions/llm_step", json=body, headers=ORIGIN)

    answer = post({"prompt": "Bonjour", "continuation": [65], "sampling": good})
    assert answer.status_code == 200 and answer.json()["request_id"].endswith(".step")
    session.join()
    drawn = client.post(
        "/api/llm_lab/distribution", json={"index": 0, "sampling": good}, headers=ORIGIN
    )
    assert drawn.status_code == 200 and drawn.json()["token_text"] == "a"
    assert len(drawn.json()["dropped_by"]) == len(drawn.json()["candidates"])
    assert post({"prompt": "Bonjour", "sampling": good}).status_code == 200  # none added
    session.join()
    for bad in (
        {"prompt": "", "sampling": good},
        {"prompt": "Bonjour", "continuation": [1] * 1025, "sampling": good},
        {"prompt": "Bonjour", "continuation": [-1], "sampling": good},
        {"prompt": "Bonjour", "sampling": good | {"top_k": -1}},
    ):
        assert post(bad).status_code == 422, bad
    too_many = post({"prompt": "Bonjour", "continuation": [1] * 65, "sampling": good})
    assert too_many.status_code == 409 and "64" in too_many.json()["detail"]
    outside = post({"prompt": "Bonjour", "continuation": [1004], "sampling": good})
    assert outside.status_code == 409 and "1004" in outside.json()["detail"]
    session.state, session.reason_text = "turn", "Un tour est en cours."
    busy = post({"prompt": "Bonjour", "sampling": good})
    assert busy.status_code == 409 and "Un tour est déjà en cours" in busy.json()["detail"]


def _peek(session, prompt="Bonjour", continuation=(), sampling=SCREEN) -> tuple[str, list]:  # noqa: ANN001
    mark = get_journal().last_seq()
    request_id = session.llm_step(prompt, list(continuation), sampling, candidates_only=True)
    session.join()
    return request_id, get_journal().events_since(mark)


def test_a_candidates_only_step_reads_the_next_token_without_drawing_one():
    """Correction E of 2026-10-05: the OUTPUT's first load reads the candidates of the next
    token, nothing drawn nor added: no `llm_token`, no generation in the engine, the
    candidates kept as the token 0 (`/distribution` as for a step, no token named)."""
    engine = FakeEngine(output="xyz", logits_script=LOGITS_SCRIPT)
    session = booted_session(engine)
    history, calls, samplings = list(session._history), len(engine.calls), len(engine.samplings)
    snapshots, restores = engine.snapshots, engine.restores
    request_id, events = _peek(session, "Le chat", [65])
    assert request_id.startswith("llm") and request_id.endswith(".step")
    lab = [e for e in events if e.context_id == "llm"]
    assert [e.kind for e in lab] == ["llm_generation_started", "llm_generation_ended"]
    assert all(e.step_id == request_id for e in lab)
    assert not [e for e in events if e.kind in ("llm_token", "model_call_started", "model_delta")]
    started, ended = lab[0].payload, lab[1].payload
    assert started["candidates_only"] is True and started["rendered"] == "Le chatA"
    assert "aucun token tiré" in started["phase_label"]
    assert ended["candidates_only"] is True and ended["status"] == "completed"
    assert ended["answer_tokens"] == 0 and "aucun token tiré" in ended["message_text"]
    # The engine read the step's ids, generated nothing.
    assert engine.peeks == [engine.tokenize("Le chat") + [65]]
    assert len(engine.calls) == calls and len(engine.samplings) == samplings
    assert engine.snapshots == snapshots + 1 and engine.restores == restores + 1
    # The candidates kept: the same `distribution` and `dropped_by` as a drawn step's.
    assert session.lab_state()["distribution"] == {"tokens": 1}
    sampling = Sampling(1.0, 2, 1.0, 0.0)
    read = session.llm_distribution(0, sampling)
    ids, probs, tail = top_from_logits(LOGITS)
    assert read["token_text"] is None and read["tail"] == pytest.approx(tail)
    assert [c["text"] for c in read["candidates"]] == [bytes([i]).decode() for i in ids]
    assert [c["p"] for c in read["candidates"]] == pytest.approx(probs)
    assert read["dropped_by"] == dropped_by(probs, tail, sampling)
    _, drawn = _step(session, "Le chat", [65])  # « Tirer »: the same candidates, one drawn
    assert [e.payload["text"] for e in drawn if e.kind == "llm_token"] == ["x"]
    again = session.llm_distribution(0, sampling)
    assert again["token_text"] == "x" and again["candidates"] == read["candidates"]
    assert session.state == "idle" and session._history == history


def test_a_candidates_only_step_is_refused_as_a_step_and_ends_on_an_engine_failure(
    monkeypatch,
):
    session = booted_session(SpecialEngine(logits_script=LOGITS_SCRIPT))
    mark = get_journal().last_seq()
    for continuation in ([1] * 65, [1004]):
        with pytest.raises(SendRefused):
            session.llm_step("Bonjour", continuation, SCREEN, candidates_only=True)
    session.state, session.reason_text = "turn", "Un tour est en cours."
    with pytest.raises(SendRefused):
        session.llm_step("Bonjour", [], SCREEN, candidates_only=True)
    session.state, session.reason_text = "idle", None
    assert not [e for e in get_journal().events_since(mark) if e.context_id == "llm"]
    server = FakeServer()
    monkeypatch.setattr(servers, "default_transport", httpx.MockTransport(server))
    with pytest.raises(SendRefused):
        _booted("llama_server").llm_step("Bonjour", [], SCREEN, candidates_only=True)
    provider = Provider(sse(delta(content="ok"), delta("stop")))
    with pytest.raises(SendRefused):
        _cloud_session("groq", provider).llm_step("Bonjour", [], SCREEN, candidates_only=True)
    # The engine failing: the read ends in error, nothing kept, the session back to `idle`.
    broken = FakeEngine(logits_script=LOGITS_SCRIPT)
    failing = booted_session(broken)
    broken.fail = True
    _, events = _peek(failing)
    ended = next(e.payload for e in events if e.kind == "llm_generation_ended")
    assert ended["status"] == "error" and ended["candidates_only"] is True
    assert failing.lab_state()["distribution"] == {"tokens": 0}
    assert failing.state == "idle"


def test_a_candidates_only_step_too_long_or_cancelled_keeps_nothing():
    """Correction E of 2026-10-05: a text too long for « Tirer » is not read either (the
    same bound, `window - output_reserve(False)`); « Arrêter » before the read ends it
    `cancelled`; nothing kept in both cases, the session back to `idle`."""
    engine = FakeEngine(logits_script=LOGITS_SCRIPT)
    session = booted_session(engine, window=1024)
    long_text = "x" * 600  # 600 tokens > 1 024 - 512
    _, events = _peek(session, long_text)
    ended = next(e.payload for e in events if e.kind == "llm_generation_ended")
    assert ended["status"] == "error" and "trop long" in ended["message_text"]
    assert not engine.peeks and session.lab_state()["distribution"] == {"tokens": 0}
    _, drawn = _step(session, long_text)
    refused = next(e.payload for e in drawn if e.kind == "llm_generation_ended")
    assert refused["message_text"] == ended["message_text"]

    class Stopped(FakeEngine):
        def next_candidates(self, prompt_ids, cancel):  # noqa: ANN001, ANN201
            cancel.cancel()  # « Arrêter » pressed meanwhile
            return super().next_candidates(prompt_ids, cancel)

    stopped = booted_session(Stopped(logits_script=LOGITS_SCRIPT))
    _, events = _peek(stopped)
    ended = next(e.payload for e in events if e.kind == "llm_generation_ended")
    assert ended["status"] == "cancelled" and ended["candidates_only"] is True
    assert stopped.lab_state()["distribution"] == {"tokens": 0}
    assert stopped.state == "idle"


def test_step_route_takes_candidates_only():
    engine = SpecialEngine(output="ab", logits_script=LOGITS_SCRIPT)
    session = booted_session(engine)
    client = _web(session)
    calls = len(engine.calls)
    good = {"temperature": 0.2, "top_k": 5, "top_p": 0.9, "min_p": 0.05}
    answer = client.post(
        "/api/intentions/llm_step",
        json={"prompt": "Bonjour", "sampling": good, "candidates_only": True},
        headers=ORIGIN,
    )
    assert answer.status_code == 200 and answer.json()["request_id"].endswith(".step")
    session.join()
    assert engine.peeks and len(engine.calls) == calls
    read = client.post(
        "/api/llm_lab/distribution", json={"index": 0, "sampling": good}, headers=ORIGIN
    )
    assert read.status_code == 200 and read.json()["token_text"] is None


def test_dropped_by_names_the_first_setting_of_the_chain():
    probs, tail = [0.5, 0.2, 0.1, 0.05, 0.05], 0.1
    assert dropped_by(probs, tail, Sampling(1.0, 0, 1.0, 0.0)) == [None] * 5
    assert dropped_by(probs, tail, Sampling(1.0, 3, 1.0, 0.0)) == [None] * 3 + ["top-k"] * 2
    assert dropped_by(probs, tail, Sampling(1.0, 4, 0.75, 0.0)) == [
        None,
        None,
        "top-p",
        "top-p",
        "top-k",
    ]
    assert dropped_by(probs, tail, Sampling(1.0, 0, 1.0, 0.3)) == [None, None] + ["min-p"] * 3
    assert dropped_by([], tail, Sampling(1.0, 0, 1.0, 0.0)) == []
    for sampling in ORACLE_SAMPLINGS:
        kept = [r["kept"] for r in distribution(probs, tail, sampling)]
        assert [why is None for why in dropped_by(probs, tail, sampling)] == kept, sampling


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_three_stages_texts_are_valid(lang):
    stages = llm_lab.load_lab_content(lang).stages
    assert stages.show_all_text and stages.input.title_text not in ("", "INPUT")
    steps = ["sheets", "look", "compute", "layers", "hide", "film"]  # S9, S10
    assert list(stages.transfo.steps.model_dump()) == steps
    js = (_STATIC_DIR / "llm-transfo.js").read_text(encoding="utf-8")
    assert re.findall(r'\{ key: "(\w+)", draw: ', js) == steps
    assert len(stages.input.example_tokens) == 10
    assert "{reglage}" in stages.output.dropped_text
    assert "{n}" in stages.input.ids_count_text.one and "{max}" in stages.input.ids_count_text.other


# ---------- S9, S10, U8: the TRANSFORMATION in five steps and an experiment ----------


def _strings(tree, path=""):
    """Every text of `tree`, by its dotted path."""
    if isinstance(tree, str):
        return {path: tree}
    if isinstance(tree, list):
        tree = dict(enumerate(tree))
    if not isinstance(tree, dict):
        return {}
    found = {}
    for key, value in tree.items():
        found |= _strings(value, f"{path}.{key}" if path else str(key))
    return found


def _transfo_texts(lang: str) -> dict[str, str]:
    return _strings(llm_lab.load_lab_content(lang).stages.transfo.model_dump())


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_steps_never_say_transformer(lang):
    """U8: « vecteur » and « attention » are the steps' own words; « Transformer » and MLP stay in
    « Pour aller plus loin » (`more`), folded under the steps."""
    wrong = re.compile(r"transformer|transformeur|\bMLP\b|feed-forward", re.I)
    found = {path for path, text in _transfo_texts(lang).items() if wrong.search(text)}
    assert {path for path in found if not path.startswith("more.")} == set()
    assert "more.summary_text" in found


@pytest.mark.parametrize(
    ("lang", "old", "kept"),
    [
        ("fr", r"\bfiches?\b", {"generation.g5_prompt_text"}),  # « Invente la fiche d'un chat »
        ("en", r"\bsheets?\b", set()),
        ("de", r"steckbrief", set()),
    ],
)
def test_the_page_says_vector(lang, old, kept):
    """U8: one word for a token's numbers, on the whole page."""
    texts = _strings(llm_lab.load_lab_content(lang).model_dump())
    found = {path for path, text in texts.items() if re.search(old, text, re.I)}
    assert {path for path in found if path.split(".")[-1] != "g5_prompt_text"} == set()
    assert len(found) == len(kept)


@pytest.mark.parametrize(
    ("lang", "page", "step"),
    [
        ("fr", "un vecteur (une liste de nombres)", "un vecteur : une liste de {largeur} nombres"),
        ("en", "a vector (a list of numbers)", "a vector: a list of {largeur} numbers"),
        ("de", "einen Vektor geben (eine Liste von Zahlen)", "einen Vektor: eine Liste von"),
    ],
)
def test_vector_is_defined_where_it_first_comes(lang, page, step):
    content = llm_lab.load_lab_content(lang)
    word = "vecteur" if lang == "fr" else "ve[ck]tor"
    assert page in content.intro_text
    assert len(re.findall(word, content.intro_text, re.I)) == 1
    sheets = content.stages.transfo.steps.sheets
    assert step in sheets.text_text
    assert re.search(word, sheets.text_text, re.I).start() < sheets.text_text.index(step) + 20


@pytest.mark.parametrize(
    ("lang", "names", "answer", "slowed"),
    [
        (
            "fr",
            ("L'attention", "Répétition ({couches} couches)", "Expérience : cacher un mot"),
            "Le modèle ne fait pas cela quand il répond",
            "Ralenti : lisez ce qui se passe ici",
        ),
        (
            "en",
            ("Attention", "Repetition ({couches} layers)", "Experiment: hide a word"),
            "The model does not do this when it answers",
            "Slowed down: read what happens here",
        ),
        (
            "de",
            ("Attention", "Wiederholung ({couches} Schichten)", "Experiment: ein Wort verbergen"),
            "Das Modell tut das nicht, wenn es antwortet",
            "Verlangsamt: Lesen Sie, was hier passiert",
        ),
    ],
)
def test_the_names_of_the_steps_and_the_experiment(lang, names, answer, slowed):
    steps = llm_lab.load_lab_content(lang).stages.transfo.steps
    assert (steps.look.name_text, steps.layers.name_text, steps.hide.name_text) == names
    assert steps.hide.next_text in steps.hide.name_text
    assert answer in steps.hide.text_text
    assert steps.film.slowed_text == slowed
    look = re.compile(r"regarder|\blook\b|schauen", re.I)  # « attention » in the titles
    titles = (steps.look.title_text, steps.look.after_text, steps.film.look_text)
    assert not [title for title in titles if look.search(title)]


def test_the_experiment_is_the_only_step_without_a_number():
    js = (_STATIC_DIR / "llm-transfo.js").read_text(encoding="utf-8")
    assert re.findall(r'\{ key: "(\w+)", draw: \w+, aside: true \}', js) == ["hide"]


MORE_URLS = [
    "https://arxiv.org/abs/1409.0473",
    "https://arxiv.org/abs/1706.03762",
    "https://openai.com/index/chatgpt/",
    "https://arxiv.org/abs/2010.11929",
    "https://arxiv.org/abs/2104.01778",
    "https://arxiv.org/abs/2102.03334",
]


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_going_further_dates_and_sources_each_fact(lang):
    more = llm_lab.load_lab_content(lang).stages.transfo.more
    facts = [fact for block in more.blocks for fact in block.facts]
    assert [fact.url for fact in facts] == MORE_URLS
    for fact, year in zip(facts, ("2014", "2017", "2022"), strict=False):
        assert year in fact.fact_text
    assert "30" in facts[2].fact_text and "Google" in facts[1].fact_text
    assert len(more.names) == 2  # U8: « vecteur » and « attention » are said in the steps


def test_going_further_is_folded_and_its_links_open_apart():
    page = (_STATIC_DIR / "llm.html").read_text(encoding="utf-8")
    assert '<details class="llm-primer llm-transfo-more" id="transfo-more">' in page  # no `open`
    js = (_STATIC_DIR / "llm-transfo.js").read_text(encoding="utf-8")
    assert 'link.rel = "noopener noreferrer";' in js
    assert "arxiv" not in js + page and "openai.com" not in js + page


def test_a_link_of_going_further_is_https():
    transfo = llm_lab.load_lab_content("fr").stages.transfo.model_dump()
    transfo["more"]["blocks"][0]["facts"][0]["url"] = "http://arxiv.org/abs/1409.0473"
    with pytest.raises(ValueError, match="url"):
        llm_lab.TransfoStage.model_validate(transfo)


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_steps_quote_no_figure_nor_word_of_the_model(lang):
    """The measures change with the witness model: a text names a place for them only."""
    texts = {p: t for p, t in _transfo_texts(lang).items() if p.startswith("steps.")}
    figures = {p for p, t in texts.items() if re.search(r"\d", t)}
    assert figures == {"steps.sheets.scale_text"}  # the scale of a likeness: 1 and 0
    words = r"Paris|Rom\b|Rome|Madrid|Londres|London|Floren|Naples|Neapel|Fran[ck]|Ital|Spa"
    assert {p: t for p, t in texts.items() if re.search(words, t)} == {}


@pytest.mark.parametrize("lang", ["en", "de"])
def test_the_steps_fill_the_same_places_in_each_language(lang):
    french, other = _transfo_texts("fr"), _transfo_texts(lang)
    assert other.keys() == french.keys()  # the words' keys included
    places = lambda text: sorted(set(re.findall(r"\{\w+\}", text)))  # noqa: E731
    assert {p: places(t) for p, t in other.items()} == {p: places(t) for p, t in french.items()}


@pytest.mark.parametrize(
    ("lang", "last", "by_hand", "position"),
    [
        (
            "fr",
            "de",
            "Exemple écrit à la main, sans mesure :",
            "L'attention reçoit donc aussi la place",
        ),
        (
            "en",
            "of",
            "Example written by hand, not measured:",
            "attention is also given the position",
        ),
        ("de", "den", "Beispiel von Hand, nicht gemessen:", "Die Attention erhält"),
    ],
)
def test_the_hand_written_examples(lang, last, by_hand, position):
    """U14: the two beginnings end on the same word; the two sentences have the same words in
    another order. Step 2 says its example is not a measure, among measured figures, and that the
    position is given to the attention (it does not see the order by itself)."""
    steps = llm_lab.load_lab_content(lang).stages.transfo.steps
    quoted = lambda t: re.findall(r"[«“„]\s*(.+?)\s*[»”“]", t)  # noqa: E731
    first, expected_a, second, expected_b = quoted(steps.sheets.alone_text)
    assert first != second and expected_a != expected_b
    assert first.split()[-1] == second.split()[-1] == last
    one, other = (s.lower().split() for s in quoted(steps.look.order_text))
    assert one != other and sorted(one) == sorted(other)
    assert steps.look.order_text.startswith(by_hand)
    assert position in steps.look.order_text


def test_the_model_s_words_are_translated():
    words = {lang: llm_lab.load_lab_content(lang).stages.transfo.words for lang in ("fr", "de")}
    pairs = ("London", "city", "ciudad", "Monday", "dog", "Paris")
    assert [words["fr"][w] for w in pairs] == [
        "Londres",
        "ville",
        "ville",
        "lundi",
        "chien",
        "Paris",
    ]
    assert [words["de"][w] for w in pairs] == [
        "London",
        "Stadt",
        "Stadt",
        "Montag",
        "Hund",
        "Paris",
    ]


# What the page may show untouched: names spelt the same in the three languages, French words of
# the sentences, pieces of words, code and signs. « habit » is a piece (« habitants »,
# "inhabitants"), not the English word: translated, it would say what was not measured.
_SHOWN_AS_IS = {
    *("Lyon", "Marseille", "Canberra", "paris"),
    *("de", "De", "DE", "dé", "habit", "acers", "utenant", "hydro", "BindingUtil"),
    *("Mon", "New", "N", "M", "Pad", "cent", "Î", "체", "(de", ".Day", ")L"),
}


def _displayable(document: dict) -> set[str]:
    """Every token with a letter the steps can show, as `llm-transfo.js` picks them: three
    candidates per reading, the words whose sheets are compared, the likeliest token at each
    position of the film and the one that names a bar."""
    readings = []
    for phrase in document["phrases"]:
        decisive = phrase["key_layers"]["decisive"] - 1
        readings += [layer["after_compute"] for layer in phrase["layers"]]
        readings += [phrase["layers"][decisive]["after_look"], phrase["output"]]
        readings += [hidden[decisive]["candidates"] for hidden in phrase["hidden"].values()]
    tokens = {token.strip() for reading in readings for token, _ in reading[:3]}
    tokens |= {frame["top"][0].strip() for p in document["phrases"] for frame in p["film"]}
    tokens |= {group[0].strip() for key, group in document["film_groups"].items() if key != "city"}
    tokens |= set(document["similarity"])
    tokens |= {word for near in document["similarity"].values() for word, _ in near}
    return {t for t in tokens if any(c.isalpha() for c in t)}


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_every_word_the_steps_can_show_is_translated_or_known(lang):
    recorded = json.loads((config.content_dir() / "llm_transformation.json").read_text("utf-8"))
    words = llm_lab.load_lab_content(lang).stages.transfo.words
    shown = _displayable(recorded)
    assert {"London", "ciudad", "habit", "zdarma", "dog"} <= shown
    assert shown - set(words) == _SHOWN_AS_IS
    js = (_STATIC_DIR / "llm-transfo.js").read_text(encoding="utf-8")
    assert "const READ_WORDS = 3;" in js  # the three candidates counted above


def test_the_sentences_stay_french_with_their_translation():
    read = lambda lang: llm_lab.load_lab_content(lang).stages.transfo.phrases  # noqa: E731
    recorded = json.loads((config.content_dir() / "llm_transformation.json").read_text("utf-8"))
    for phrase in recorded["phrases"]:  # the same text in French: no translation shown
        assert getattr(read("fr"), phrase["id"]).translation_text == phrase["prompt"]
    assert read("en").italy.translation_text == "The capital of Italy is the city of"
    assert read("de").italy.translation_text == "Die Hauptstadt von Italien ist die Stadt"


def test_the_transformation_s_measures_are_served():
    client = _web(booted_session(SpecialEngine()))
    answer = client.get("/api/llm_lab/transformation")
    assert answer.status_code == 200
    body = answer.json()
    assert [p["id"] for p in body["phrases"]] == ["france", "italy", "spain"]
    assert body["phrases"][0]["layers"][26]["look"]["main"] == 5


@pytest.mark.parametrize("broken", [None, "{", '{"phrases": [{}]}', "[]"])
def test_unreadable_measures_leave_the_page_served(monkeypatch, tmp_path, broken):
    content = tmp_path / "content"
    shutil.copytree(config.content_dir(), content)
    path = content / "llm_transformation.json"
    path.unlink()
    if broken is not None:
        path.write_text(broken, encoding="utf-8")
    client = _web(booted_session(SpecialEngine()))
    monkeypatch.setattr(config, "content_dir", lambda: content)
    assert client.get("/api/llm_lab/transformation").status_code == 404
    assert client.get("/api/llm_lab").status_code == 200


# ---------- correction C of 2026-10-05: INPUT and OUTPUT never empty (an example) ----------


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_examples_are_valid_in_each_language(lang):
    stages = llm_lab.load_lab_content(lang).stages
    assert len(stages.input.example_ids) == len(stages.input.example_tokens) == 10
    assert stages.input.example_tag_text and stages.input.example_text
    example = stages.output.example
    assert example.tag_text and example.note_text
    assert example.drawn_text and "{texte}" in example.chip_label_text  # correction F
    values = [c.p for c in example.candidates]
    assert len(values) == 6 and values == sorted(values, reverse=True)
    assert sum(values) + example.tail == pytest.approx(1.0, abs=0.01)


def test_an_example_whose_ids_or_probabilities_do_not_fit_is_refused():
    content = llm_lab.load_lab_content("fr").model_dump()
    stage = content["stages"]["input"]
    with pytest.raises(ValueError, match="example_ids"):
        llm_lab.InputStage.model_validate(stage | {"example_ids": [1, 2]})
    with pytest.raises(ValueError, match="non-negative"):
        llm_lab.InputStage.model_validate(stage | {"example_ids": [-1, *stage["example_ids"][1:]]})
    with pytest.raises(ValueError, match="at least one token"):
        llm_lab.InputStage.model_validate(stage | {"example_tokens": [], "example_ids": []})
    example = content["stages"]["output"]["example"]
    first = example["candidates"][0]
    for wrong in (
        {"candidates": example["candidates"][:5]},
        {"candidates": list(reversed(example["candidates"]))},
        {"tail": 0.5},
        {"tail": example["tail"] + 0.02},  # beyond the 0.01 the sum may miss 1 by
        {"tail": -0.01},
        {"candidates": [first | {"p": 0.0}] + example["candidates"][1:]},
        {"candidates": [first | {"p": 1.2}] + example["candidates"][1:]},
    ):
        with pytest.raises(ValueError):
            llm_lab.OutputExample.model_validate(example | wrong)


# ---------- S5: one text for the page, the witness's recorded example, the field's limit ----------

FRANCE = "La capitale de la France est la ville de"


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_one_default_text_and_the_examples_offered(lang):
    content = llm_lab.load_lab_content(lang)
    texts = content.tokenization
    assert texts.default_text_text == FRANCE  # the Transformation's sentence, in French everywhere
    assert texts.example_texts == [FRANCE, "Janvier, février, mars,"]
    assert texts.counter_text == "{n} / {max}"
    assert "{tokens}" in texts.ready_text and "2" in texts.ready_text
    # The recorded example is the witness's cut of the default text, and its next token.
    stage = content.stages.input
    assert "".join(stage.example_tokens) == FRANCE
    assert stage.example_ids == [8921, 61510, 1604, 409, 1208, 9822, 1826, 1208, 39973, 409]
    example = content.stages.output.example
    assert (example.candidates[0].text, example.candidates[0].p) == (" Paris", 0.774)
    # The answer on top-k, top-p and min-p, and it alone, names the « Complet » button.
    answers = [
        answer
        for _, section in content.sections
        for answer in section.answers_text
        if "{complet}" in answer
    ]
    assert answers == [content.sections.sampling.answers_text[2]]


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_recorded_example_is_the_declared_witness_s(lang):
    # The tokens, ids and probabilities were recorded with this very file: another witness
    # declared means recording the example again, then changing these values.
    spec, invalid = config.load_config().llm_witness
    assert invalid is None
    assert spec.id == "granite-4.0-350m-q8_0"
    assert spec.load_file.sha256 == (
        "9595dafb4ed15aa02512c8ea26188744192a6f09530eae0a2747bd3ada96cd36"
    )
    assert spec.label_text.startswith("Granite 4.0 350M ")
    stages = llm_lab.load_lab_content(lang).stages
    example = stages.output.example
    for shown in (
        stages.input.example_tag_text,
        stages.input.example_text,
        example.tag_text,
        example.note_text,
    ):
        assert "Granite 4.0 350M" in shown


def test_the_field_s_limit_is_written_once_and_served():
    assert llm_lab.TEXT_LIMIT == 2000
    client = _web(booted_session(FakeEngine()))
    assert client.get("/api/llm_lab").json()["text_limit"] == 2000
    html = (_STATIC_DIR / "llm.html").read_text(encoding="utf-8")
    assert "maxlength" not in html
    body = {"text": "a" * 2001, "engine": "witness"}
    assert client.post("/api/intentions/llm_tokenize", json=body, headers=ORIGIN).status_code == 422


EXAMPLE_SAMPLINGS = [
    Sampling(0.7, 20, 0.8, 0.0),  # the harness's values
    Sampling(1.5, 0, 1.0, 0.0),
    Sampling(0.0, 0, 1.0, 0.0),
    Sampling(1.0, 2, 1.0, 0.0),
    Sampling(1.0, 0, 0.6, 0.2),
]


@pytest.mark.parametrize("sampling", EXAMPLE_SAMPLINGS)
def test_the_example_is_drawn_again_by_the_session_as_real_candidates(sampling):
    session = booted_session(FakeEngine(output="ab"))
    example = llm_lab.load_lab_content("fr").stages.output.example
    values = [c.p for c in example.candidates]
    body = session.llm_example_distribution(sampling)
    rows = distribution(values, example.tail, sampling)
    assert body["example"] is True and body["token_text"] is None and body["tokens"] == 0
    assert [c["text"] for c in body["candidates"]] == [c.text for c in example.candidates]
    assert [{k: c[k] for k in ("p", "kept", "p_sampled")} for c in body["candidates"]] == rows
    assert body["dropped_by"] == dropped_by(values, example.tail, sampling)
    assert body["kept_count"] == sum(r["kept"] for r in rows) and body["tail"] == example.tail


def test_the_example_is_served_without_any_model():
    session = AppSession(config.Config(values={}))  # never booted: no model at all
    client = _web(session)
    answer = client.post(
        "/api/llm_lab/example_distribution", json={"sampling": OPEN}, headers=ORIGIN
    )
    assert answer.status_code == 200 and answer.json()["example"] is True
    assert answer.json()["kept_count"] == 6


def test_the_example_needs_no_engine_in_process_nor_rest():
    cloud = _cloud_session("groq", Provider(sse(delta(content="ok"), delta("stop"))))
    assert cloud.lab_state()["candidates"]["available"] is False
    body = cloud.llm_example_distribution(Sampling(1.0, 2, 1.0, 0.0))
    assert body["kept_count"] == 2 and body["dropped_by"][2:] == ["top-k"] * 4
    cloud.state, cloud.reason_text = "turn", "Un tour est en cours."
    assert cloud.llm_example_distribution(SCREEN)["example"] is True


def test_example_route_answers_in_any_state_validates_and_real_reads_say_so():
    engine = FakeEngine(output="abc", logits_script=LOGITS_SCRIPT)
    session = booted_session(engine)
    client = _web(session)

    def post(body: dict):
        return client.post("/api/llm_lab/example_distribution", json=body, headers=ORIGIN)

    answer = post({"sampling": OPEN})
    assert answer.status_code == 200 and answer.json()["example"] is True
    assert len(answer.json()["candidates"]) == 6
    for field, value in (("temperature", 2.5), ("top_k", -1), ("top_p", 0.01), ("min_p", 0.6)):
        assert post({"sampling": OPEN | {field: value}}).status_code == 422, field
    session.state, session.reason_text = "turn", "Un tour est en cours."
    assert post({"sampling": OPEN}).status_code == 200
    session.state, session.reason_text = "idle", None
    _generate(session, candidates=True)
    real = client.post(
        "/api/llm_lab/distribution", json={"index": 0, "sampling": OPEN}, headers=ORIGIN
    )
    assert real.status_code == 200 and real.json()["example"] is False


def test_the_example_route_says_why_when_the_texts_cannot_be_read(monkeypatch):
    session = booted_session(FakeEngine(output="ab"))
    monkeypatch.setattr(session, "_lab_content", lambda: (None, "Contenu illisible (test)."))
    client = _web(session)
    answer = client.post(
        "/api/llm_lab/example_distribution", json={"sampling": OPEN}, headers=ORIGIN
    )
    assert answer.status_code == 404 and answer.json()["detail"] == "Contenu illisible (test)."


# ---------- correction F of 2026-10-05: « Tirer » draws in the example ----------


def _example_rows(sampling: Sampling) -> list[dict]:
    example = llm_lab.load_lab_content("fr").stages.output.example
    return distribution([c.p for c in example.candidates], example.tail, sampling)


@pytest.mark.parametrize("sampling", EXAMPLE_SAMPLINGS)
def test_draw_index_draws_among_the_kept_rows_only(sampling):
    rows = _example_rows(sampling)
    kept = {i for i, r in enumerate(rows) if r["kept"]}
    rng = random.Random(7)
    assert {draw_index(rows, rng) for _ in range(500)} <= kept


@pytest.mark.parametrize("sampling", [Sampling(0.0, 0, 1.0, 0.0), Sampling(1.5, 1, 1.0, 0.0)])
def test_draw_index_at_zero_temperature_or_top_k_one_is_the_first(sampling):
    rows = _example_rows(sampling)
    rng = random.Random(3)
    assert {draw_index(rows, rng) for _ in range(200)} == {0}


def test_draw_index_follows_the_chances_shown():
    rows = _example_rows(Sampling(1.0, 0, 1.0, 0.0))
    rng = random.Random(2026)
    draws = 20000
    counts = [0] * len(rows)
    for _ in range(draws):
        counts[draw_index(rows, rng)] += 1
    for count, row in zip(counts, rows, strict=True):
        assert count / draws == pytest.approx(row["p_sampled"], abs=0.015)


def test_draw_index_without_weight_or_kept_row():
    rng = random.Random(0)
    flat = [{"kept": False, "p_sampled": 0.0}, {"kept": True, "p_sampled": 0.0}]
    assert draw_index(flat, rng) == 1
    with pytest.raises(ValueError):
        draw_index([{"kept": False, "p_sampled": 0.0}], rng)


@pytest.mark.parametrize("sampling", EXAMPLE_SAMPLINGS)
def test_the_session_draws_in_the_example_by_its_chances(sampling):
    session = AppSession(config.Config(values={}))  # never booted: no model at all
    session._example_rng = random.Random(11)
    expected = random.Random(11)
    rows = _example_rows(sampling)
    example = llm_lab.load_lab_content("fr").stages.output.example
    mark = get_journal().last_seq()
    for _ in range(20):
        body = session.llm_example_draw(sampling)
        index = draw_index(rows, expected)
        assert body == {
            "index": index,
            "token_text": example.candidates[index].text,
            "example": True,
        }
        assert rows[body["index"]]["kept"]
    assert get_journal().events_since(mark) == []  # no event, nothing in the journal


def test_the_example_draw_route_without_model_in_cloud_busy_and_invalid(monkeypatch):
    example = llm_lab.load_lab_content("fr").stages.output.example
    texts = [c.text for c in example.candidates]

    clients: dict[int, TestClient] = {}

    def draw(session, sampling=OPEN):
        client = clients.setdefault(id(session), _web(session))
        return client.post("/api/llm_lab/example_draw", json={"sampling": sampling}, headers=ORIGIN)

    none = AppSession(config.Config(values={}))
    answer = draw(none)
    assert answer.status_code == 200 and answer.json()["example"] is True
    assert answer.json()["token_text"] == texts[answer.json()["index"]]

    provider = Provider(sse(delta(content="ok"), delta("stop")))
    cloud = _cloud_session("groq", provider)
    mark = get_journal().last_seq()
    greedy = {"temperature": 0.0, "top_k": 20, "top_p": 1.0, "min_p": 0.0}
    assert draw(cloud, greedy).json() == {"index": 0, "token_text": texts[0], "example": True}
    one = OPEN | {"top_k": 1}
    assert draw(cloud, one).json()["index"] == 0
    cloud.state, cloud.reason_text = "turn", "Un tour est en cours."
    assert draw(cloud).status_code == 200
    # Nothing of the screen, nothing of the session (the diagnostic `_web` builds emits its
    # own start, apart).
    emitted = [
        e for e in get_journal().events_since(mark) if e.payload.get("state") != "diagnostic"
    ]
    assert [(e.kind, e.context_id) for e in emitted] == []
    for field, value in (("temperature", 2.5), ("top_k", -1), ("top_p", 0.01), ("min_p", 0.6)):
        assert draw(cloud, OPEN | {field: value}).status_code == 422, field

    server = FakeServer()
    monkeypatch.setattr(servers, "default_transport", httpx.MockTransport(server))
    served = _booted("llama_server")
    assert served.lab_state()["candidates"]["available"] is False
    answer = draw(served, OPEN | {"top_k": 2})
    assert answer.status_code == 200 and answer.json()["index"] in (0, 1)


def test_the_example_draw_route_says_why_when_the_texts_cannot_be_read(monkeypatch):
    session = booted_session(FakeEngine(output="ab"))
    monkeypatch.setattr(session, "_lab_content", lambda: (None, "Contenu illisible (test)."))
    answer = _web(session).post(
        "/api/llm_lab/example_draw", json={"sampling": OPEN}, headers=ORIGIN
    )
    assert answer.status_code == 404 and answer.json()["detail"] == "Contenu illisible (test)."


# ---------- F7: the optional primer « Qu'est-ce qu'un LLM ? » ----------


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_primer_is_five_steps_of_thirty_minutes_in_three_blocks(lang):
    primer = llm_lab.load_lab_content(lang).primer
    assert len(primer.steps) == 5
    assert sum(step.minutes for step in primer.steps) == 30
    for step in primer.steps:
        assert step.title_text and step.see_text and step.do_text and step.remember_text


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_primer_steps_are_short_in_every_language(lang):
    # Decision of the F7 review: the primer is assumed shorter than the E3 briefs (60-120 words):
    # 30 to 80 words per step, its three blocks together.
    for step in llm_lab.load_lab_content(lang).primer.steps:
        words = len(f"{step.see_text} {step.do_text} {step.remember_text}".split())
        assert 30 <= words <= 80, (lang, step.title_text, words)


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_primer_names_the_interface_labels_exactly(lang):
    content = llm_lab.load_lab_content(lang)
    do = " ".join(" ".join(step.do_text.split()) for step in content.primer.steps)
    essential = " ".join(content.primer.essential_text.split())
    # Each quoted gesture is a label the screen really shows.
    for label in (
        content.tokenization.button_text,
        content.tokenization.prompt_label_text,
        content.generation.button_text,
        content.stages.transfo.next_text.split("{pas}")[0].rstrip(" :"),  # S9: « Suivant »
        content.sampling.settings.temperature.label_text,
        content.stages.input.title_text,
        content.stages.transfo.title_text,
        content.stages.output.title_text,
        content.stages.output.draw_title_text,
    ):
        assert f"« {label} »" in do, (lang, label)
    assert f"« {content.sampling.view_essential_text} »" in essential
    assert f"« {content.sampling.view_full_text} »" in essential
    assert f"« {content.stages.output.draw_title_text} »" in essential
    assert content.primer.see_label_text and content.primer.do_label_text
    assert content.primer.remember_label_text


def test_primer_block_labels_in_french():
    primer = llm_lab.load_lab_content("fr").primer
    assert primer.see_label_text == "Ce que vous allez voir"
    assert primer.do_label_text == "À faire"
    assert primer.remember_label_text == "À retenir"


# ---------- S4: the two sub-tabs ----------


def _ids_of_panel(page: str, panel: str, next_marker: str) -> list[str]:
    body = page.split(f'id="{panel}"', 1)[1].split(next_marker, 1)[0]
    return re.findall(r'<section[^>]*\bid="((?:stage|sec)-[a-z]+)"', body)


def test_the_two_sub_tabs_hold_their_sections_in_order():
    """S4: 1-4 in « Dans le modèle » (shown), A-D in « Autour du modèle » (hidden)."""
    page = (_STATIC_DIR / "llm.html").read_text(encoding="utf-8")
    inside = _ids_of_panel(page, "llm-panel-inside", 'id="llm-panel-around"')
    around = _ids_of_panel(page, "llm-panel-around", "</main>")
    assert inside == ["stage-input", "stage-transfo", "stage-output", "sec-generation"]
    assert around == ["sec-loading", "sec-reading", "sec-reasoning", "sec-structured"]
    assert re.findall(r'class="llm-stage-num" aria-hidden="true">(\w)<', page) == ["1", "2", "3"]
    assert re.findall(r'class="llm-step" aria-hidden="true">(\w)<', page) == list("4ABCD")
    assert re.search(r'id="llm-tab-inside"[^>]*aria-selected="true"', page)
    assert re.search(r'id="llm-tab-around"[^>]*aria-selected="false"', page)
    assert re.search(r'id="llm-panel-around"[^>]*\bhidden\b', page)
    assert not re.search(r'id="llm-panel-inside"[^>]*\bhidden\b', page)


def test_each_sub_tab_has_its_address():
    js = (_STATIC_DIR / "llm.js").read_text(encoding="utf-8")
    assert 'const TAB_HASH = { inside: "#dans-le-modele", around: "#autour-du-modele" };' in js


def test_the_recorded_generation_is_the_declared_witness_s_and_served():
    """S6: stage 4's example, the same file in every language, recorded in the witness."""
    spec, invalid = config.load_config().llm_witness
    assert invalid is None
    client = _web(booted_session(FakeEngine()))
    example = client.get("/api/llm_lab/generation_example").json()
    assert example["model"] == {"id": spec.id, "sha256": spec.load_file.sha256}
    assert example["prompt"] == "La capitale de la France est la ville de"
    assert (example["a"]["temperature"], example["b"]["temperature"]) == (0.2, 1.5)
    assert [t["text"] for t in example["a"]["tokens"]] == [" Paris", "."]
    assert len(example["b"]["tokens"]) == llm_lab.COMPARE_TOKENS == 40
    assert example["takes"] == 8
    for lang in ("fr", "en", "de"):  # chosen among 8 tries, texts of 40 tokens: said
        said = llm_lab.load_lab_content(lang).compare
        assert " 8 " in said.example_tag_text and " 40 " in said.limit_text
    for token in example["a"]["tokens"] + example["b"]["tokens"]:
        assert len(token["candidates"]) in (5, 6)  # a token drawn outside the five is added
        assert sum(c["chosen"] for c in token["candidates"]) == 1
        assert all(0.0 <= c["p"] <= 1.0 for c in token["candidates"])


@pytest.mark.parametrize("written", [None, "{}", "pas du JSON"])
def test_the_recorded_generation_absent_or_invalid_is_a_404(tmp_path, monkeypatch, written):
    client = _web(booted_session(FakeEngine()))
    if written is not None:
        (tmp_path / "llm_generation_example.json").write_text(written, encoding="utf-8")
    monkeypatch.setattr(config, "content_dir", lambda: tmp_path)
    assert client.get("/api/llm_lab/generation_example").status_code == 404


# ---------- S7: around the model ----------


@pytest.mark.parametrize(
    ("model_id", "start"),
    [
        ("groq", "Un appel payant : son coût s'affiche après la réponse. Plafond de dépense"),
        ("gemma", "Un appel au fournisseur. Ce modèle ne déclare pas de prix"),
    ],
)
def test_a_cloud_call_s_cost_is_said_before_the_click(model_id, start):
    session = _cloud_session(model_id, Provider(sse(delta("stop"))))
    lab = session.lab_state()
    assert lab["send_cost_text"].startswith(start)
    assert lab["active_model"]["warning_text"]
    if model_id == "groq":
        assert lab["send_cost_text"].endswith("Plafond de dépense de la séance : 5,00 $.")


def test_a_local_model_announces_no_cost():
    assert booted_session(FakeEngine()).lab_state()["send_cost_text"] is None


def test_part_b_has_its_own_field_its_button_and_its_answer_inside():
    page = (_STATIC_DIR / "llm.html").read_text(encoding="utf-8")
    part = page.split('id="sec-reading"', 1)[1].split('id="sec-reasoning"', 1)[0]
    for wanted in (
        "reading-prompt",
        "reading-problem",
        "reading-restore",
        "reading-cloud",
        "generate-button",
        "reading-answer",
        "reading-rendered",
        "window-diagram",
        "reading-first-token",
        "reading-measures",
    ):
        assert f'id="{wanted}"' in part, wanted
    # No `maxlength`: a text too long is said beside the field, never cut silently.
    assert "maxlength" not in part
    # Before any send, the answer's side is hidden and the button's sentence shows.
    assert '<div id="reading-body" hidden>' in part
    assert part.index('id="generate-button"') < part.index('id="reading-empty"')


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_part_b_names_its_button_and_part_a_its_blocks(lang):
    content = llm_lab.load_lab_content(lang)
    assert content.reading.send_text in content.reading.empty_text
    blocks = content.loading.blocks
    names = [b.name_text for b in (blocks.read, blocks.place, blocks.context, blocks.ready)]
    assert len(set(names)) == 4
    assert "{duree}" in content.loading.together_text
    assert "{max}" in content.reading.too_long_text


# ---------- S8: part C, the same question without thinking then with it ----------


def _compare_reasoning(session, **values) -> tuple[str, list]:
    ids: list[str] = []
    events = _lab(
        session,
        lambda: ids.append(session.llm_compare("Combien ?", SCREEN, SCREEN, **values)),
    )
    return ids[0], events


def test_s8_a_reads_without_reasoning_and_b_with_it():
    engine, session = _reasoning_session("Je réfléchis.\n</think>\n\nRéponse.")
    engine.outputs = [engine.output] * len(engine.calls) + ["Réponse.", engine.output]
    request_id, events = _compare_reasoning(session, reasoning=False, reasoning_b=True)
    started = [e.payload for e in events if e.kind == "llm_generation_started"]
    assert [s["request_id"] for s in started] == [f"{request_id}.a", f"{request_id}.b"]
    assert [s["reasoning"] for s in started] == [False, True]
    assert [s["reserve"] for s in started] == [512, 1536]
    assert started[0]["sampling"] == started[1]["sampling"]
    ended = [e.payload for e in events if e.kind == "llm_generation_ended"]
    assert ended[0]["reasoning_tokens"] == 0 and ended[0]["answer_tokens"] > 0
    assert ended[1]["reasoning_tokens"] > 0 and ended[1]["answer_tokens"] > 0
    channels = [
        {e.payload["channel"] for e in events if e.kind == "llm_token" and e.step_id == step}
        for step in (f"{request_id}.a", f"{request_id}.b")
    ]
    assert channels == [{"text"}, {"reasoning", "text"}]


@pytest.mark.parametrize("reasoning", [False, True])
def test_s8_without_reasoning_b_both_sides_reason_as_a(reasoning):
    _, session = _reasoning_session("Oui.")
    _, events = _compare_reasoning(session, reasoning=reasoning)
    started = [e.payload["reasoning"] for e in events if e.kind == "llm_generation_started"]
    assert started == [reasoning, reasoning]


def test_s8_reasoning_b_alone_is_refused_by_a_model_that_cannot_reason():
    session = booted_session(FakeEngine())
    with pytest.raises(SendRefused):
        session.llm_compare("Bonjour", SCREEN, SCREEN, reasoning_b=True)
    assert session.state == "idle"
    client = _web(session)
    good = {"temperature": 0.2, "top_k": 5, "top_p": 0.9, "min_p": 0.05}
    body = {"prompt": "Bonjour", "sampling_a": good, "sampling_b": good, "reasoning_b": True}
    refused = client.post("/api/intentions/llm_compare", json=body, headers=ORIGIN)
    assert refused.status_code == 409


def test_s8_cloud_says_two_paid_calls_before_the_click():
    provider = Provider(sse(delta(content="Oui."), delta("stop")))
    priced = _cloud_session("groq", provider).lab_state()["compare_cost_text"]
    assert priced.startswith("Deux appels payants") and "Plafond de dépense" in priced
    unpriced = _cloud_session("gemma", provider).lab_state()["compare_cost_text"]
    assert (
        unpriced.startswith("Deux appels au fournisseur") and "ne déclare pas de prix" in unpriced
    )
    assert booted_session(FakeEngine()).lab_state()["compare_cost_text"] is None


def test_s8_part_c_has_one_button_and_two_columns():
    page = (_STATIC_DIR / "llm.html").read_text(encoding="utf-8")
    part = page.split('id="sec-reasoning"', 1)[1].split('id="sec-structured"', 1)[0]
    assert 'id="reasoning-toggle"' not in page
    for wanted in ("twice-button", "twice-stop-button", "twice-status", "twice-a", "twice-b"):
        assert f'id="{wanted}"' in part, wanted
    # The reflection before the answer, in each column.
    for column in part.split('id="twice-a"', 1)[1].split('id="twice-b"'):
        assert column.index("twice-thought") < column.index("twice-answer")
    script = (_STATIC_DIR / "llm.js").read_text(encoding="utf-8")
    assert "reasoning: false,\n    reasoning_b: true," in script
