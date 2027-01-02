"""J9 (AD-40): the cloud embedding of the RAG brick.

Every provider answer comes from an `httpx.MockTransport` that keeps each request: nothing
leaves the machine. The session, the index and the texts are the real ones.
"""

from __future__ import annotations

import base64
import copy
import importlib.util
import json
import re
import threading
import time
from dataclasses import replace
from datetime import date

import httpx
import pytest
from fake_embedder import DIMS, vector
from fake_engine import FakeEngine
from pydantic import SecretStr
from test_active_models import cards, client_for, own_index, select, settings, wait_build
from test_bricks import HEADERS
from test_rag import (
    COVERED,
    Embedders,
    build,
    card,
    place_model,
    rag_values,
    session_nodes,
    turn_events,
)

from harness_lab import config
from harness_lab.messages import render, small_number
from harness_lab.models.cloud_base import CallCost, ProviderError, pace, record_spend
from harness_lab.models.cloud_embedding import CloudEmbedder, corpus_figures
from harness_lab.models.embedding import EmbedderRefused
from harness_lab.models.engine import CancelToken
from harness_lab.models.load_registry import EMBEDDING
from harness_lab.rag import index as rag_index
from harness_lab.rag import lab as rag_lab
from harness_lab.rag import outbound
from harness_lab.rag.corpus import chunk_corpus, load_rag_content
from harness_lab.session import active_models
from harness_lab.session.app_session import AppSession
from harness_lab.session.compression_choice import cost_text
from harness_lab.trace.journal import get_journal

SENTINEL = "sk-j9-sentinelle-ne-doit-jamais-sortir"
CLOUD_ID = "mistral_embed"
LABEL = "mistral-embed (Mistral AI)"
URL = "https://api.mistral.ai/v1/embeddings"
NO_KEY = (
    "Demande une clé Mistral AI : à saisir dans l'onglet LLM de la page Modèles, carte du "
    "fournisseur."
)
KEPT = "L'index reste sur le disque, et aucun modèle local ne prend le relais."
TOKENS = 1000  # per request, said by the fake provider
PRICE = TOKENS * 0.1 / 1_000_000


class Embeddings:
    """The provider: bag-of-words vectors, or `answer(rank, inputs)` instead."""

    def __init__(self, answer=None) -> None:  # noqa: ANN001
        self.requests: list[httpx.Request] = []
        self.answer = answer
        self.transport = httpx.MockTransport(self)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        inputs = json.loads(request.content)["input"]
        if self.answer is not None:
            given = self.answer(len(self.requests), inputs)
            if given is not None:
                return given
        return ok([vector(text) for text in inputs])

    @property
    def bodies(self) -> list[dict]:
        return [json.loads(r.content) for r in self.requests]

    @property
    def inputs(self) -> list[str]:
        return [text for body in self.bodies for text in body["input"]]


def ok(vectors: list, **fields) -> httpx.Response:  # noqa: ANN003
    data = [{"index": i, "embedding": v} for i, v in enumerate(vectors)]
    return httpx.Response(
        200,
        json={"data": data, "usage": {"prompt_tokens": TOKENS, "total_tokens": TOKENS}} | fields,
    )


def give_key(key: str = SENTINEL) -> None:
    config.write_api_key("provider:mistral", "api.mistral.ai", SecretStr(key))


def values_for(index, *, cap: float = 5.0, **entry) -> dict:  # noqa: ANN001, ANN003
    """The shipped declarations, `mistral_embed` at the fake vectors' dimensions and without
    the spacing between calls; `[rag]` of test_rag."""
    values = copy.deepcopy(config.load_config().values)
    values["context"] = {"window": 4096, "near_limit_ratio": 0.8}
    values["memory"] = {"budget_mb": 4096, "load_margin_mb": 1}
    values["rag"] = rag_values(index)
    values["finops"] = values.get("finops", {}) | {"max_session_usd": cap}
    for provider in values["cloud"]["providers"]:
        provider.get("defaults", {}).pop("min_interval_s", None)
    for model in values["cloud"]["embeddings"]:
        if model["id"] == CLOUD_ID:
            model |= {"dims": DIMS, "batch_max_inputs": 10} | entry
    return values


def cfg_for(index=None, **kw) -> config.Config:  # noqa: ANN001, ANN003
    return config.Config(values=values_for(index or "absent.sqlite", **kw))


@pytest.fixture
def index(tmp_path):  # noqa: ANN001, ANN201
    path = tmp_path / "rag_index.sqlite"
    build(path)
    return path


_opened: list[AppSession] = []


@pytest.fixture(autouse=True)
def _close_sessions():  # noqa: ANN202
    yield
    while _opened:
        _opened.pop().close()


def session_for(values: dict, provider: Embeddings) -> tuple[AppSession, Embedders]:
    embedders = Embedders()
    place_model()
    session = AppSession(
        config.Config(values=values),
        engine_factory=lambda path, n_ctx: FakeEngine(output="Quatorze caractères."),
        embedder_factory=embedders,
    )
    session._cloud_embedding_transport = provider.transport
    _opened.append(session)
    session.boot("fake.gguf").result()
    session.set_brick("rag", True)
    session.join()
    return session, embedders


def shown(client) -> str | None:  # noqa: ANN001
    """What the cloud card's warning carries, as the page reads it; `None` once accepted."""
    models = client.get("/api/other_models").json()["models"]
    warning = next(m for m in models if m["key"] == f"embedding:{CLOUD_ID}")["warning"]
    return None if warning is None else warning["consent_id"]


def page_body(client) -> dict:  # noqa: ANN001
    """What the page sends: the confirmation of the warning it drew, else nothing."""
    consent = shown(client)
    return {} if consent is None else {"acknowledged": True, "consent_id": consent}


def choose(client, **body):  # noqa: ANN001, ANN003, ANN201
    body = body or page_body(client)
    return client.post(
        "/api/intentions/select_other_model",
        json={"category": "embedding", "id": CLOUD_ID} | body,
        headers=HEADERS,
    )


def rebuild(client, **body):  # noqa: ANN001, ANN003, ANN201
    body = body or page_body(client)
    return client.post("/api/intentions/build_rag_index", json=body, headers=HEADERS)


def cloud_ready(index, provider: Embeddings, **kw):  # noqa: ANN001, ANN003, ANN201
    """A session whose brick serves the cloud embedding, its index built."""
    give_key()
    session, embedders = session_for(values_for(index, **kw), provider)
    client = client_for(session)
    assert choose(client).status_code == 200
    assert rebuild(client).status_code == 200
    wait_build(session)
    return session, client, embedders


def of(events, kind: str) -> list[dict]:  # noqa: ANN001
    return [e.payload for e in events if e.kind == kind]


def spend(session) -> float:  # noqa: ANN001
    return (session.consumption() or {"total_usd": 0.0})["total_usd"]


def corpus_chunks():  # noqa: ANN201
    content = load_rag_content()
    return content, chunk_corpus(content, 700, "fr")


def hr_documents() -> set[str]:
    content, _ = corpus_chunks()
    return {d.id for d in content.documents if d.audience == "hr"}


# ---------- the declarations ----------


def test_the_shipped_entries_inherit_their_provider_and_name_no_new_host():
    cfg = config.load_config()
    entries, errors = cfg.cloud_embeddings
    assert errors == []
    assert [
        (e.id, e.host, e.base_url, e.model, e.dims, e.max_tokens, e.pricing.input_usd_per_mtok)
        for e in entries
    ] == [
        (CLOUD_ID, "api.mistral.ai", "https://api.mistral.ai/v1", "mistral-embed", 1024, 8000, 0.1),
        (
            "gemini_embedding_001",
            "generativelanguage.googleapis.com",
            "https://generativelanguage.googleapis.com/v1beta/openai",
            "gemini-embedding-001",
            3072,
            2048,
            0.15,
        ),
        (
            "text_embedding_3_small",
            "api.openai.com",
            "https://api.openai.com/v1",
            "text-embedding-3-small",
            1536,
            8192,
            0.02,
        ),
    ]
    assert {e.pricing.checked for e in entries} == {date(2027, 1, 2)}
    without = copy.deepcopy(cfg.values)
    del without["cloud"]["embeddings"]
    assert config.Config(values=without).allowed_hosts == cfg.allowed_hosts


def _errors(change) -> tuple[list[str], list[str]]:  # noqa: ANN001
    values = values_for("x.sqlite")
    change(values, next(e for e in values["cloud"]["embeddings"] if e["id"] == CLOUD_ID))
    entries, errors = config.Config(values=values).cloud_embeddings
    return [e.id for e in entries], [render(e, "fr") for e in errors]


REST = ["gemini_embedding_001", "text_embedding_3_small"]


def test_without_a_price_the_entry_is_refused_at_load():
    ids, (error,) = _errors(lambda values, entry: entry.pop("pricing"))
    assert ids == REST
    assert "« mistral_embed » écarté" in error and "pricing" in error
    assert "Le prix (pricing) est obligatoire." in error


@pytest.mark.parametrize("price", [-1, "gratuit", float("nan"), float("inf")])
def test_an_unusable_price_is_refused_at_load(price):  # noqa: ANN001
    ids, errors = _errors(lambda v, e: e["pricing"].update(input_usd_per_mtok=price))
    assert ids == REST and len(errors) == 1


@pytest.mark.parametrize(
    ("change", "said"),
    [
        (lambda v, e: e.update(provider_id="inconnu"), "le fournisseur « inconnu » n'est pas"),
        (lambda v, e: e.update(dims=0), "déclaration invalide (dims)"),
        (lambda v, e: e.update(base_url="https://autre.example"), "invalide (base_url)"),
        (
            lambda v, e: next(p for p in v["cloud"]["providers"] if p["id"] == "mistral").update(
                enabled=False
            ),
            "son fournisseur « mistral » est désactivé",
        ),
        (lambda v, e: v["rag"]["embedding"].update(id=CLOUD_ID), "porte déjà cet id"),
    ],
    ids=["unknown-provider", "dims", "own-address", "provider-disabled", "duplicate"],
)
def test_a_wrong_entry_is_set_aside_with_its_reason(change, said):  # noqa: ANN001
    ids, (error,) = _errors(change)
    assert ids == REST
    assert said in error


def test_an_entry_switched_off_by_the_operator_is_left_out_without_an_error():
    assert _errors(lambda v, e: e.update(enabled=False)) == (REST, [])


# ---------- what may leave ----------


@pytest.mark.parametrize(
    ("origin", "audience", "leaves"),
    [
        ("corpus", "all", True),
        ("corpus", "hr", False),
        ("corpus", "All", False),
        ("corpus", "", False),
        ("corpus", None, False),
        ("learner", "all", False),
        ("learner", None, False),
        (None, "all", False),
    ],
)
def test_only_an_audience_of_exactly_all_leaves(origin, audience, leaves):  # noqa: ANN001
    assert outbound.may_leave(origin, audience, "mistral") is leaves


def test_an_excerpt_of_an_unknown_document_stays():
    content, chunks = corpus_chunks()
    kept, excluded = outbound.sendable(content, chunks, "mistral")
    hr = hr_documents()
    assert hr and {c.doc_id for c in kept}.isdisjoint(hr)
    assert excluded == len(hr & {c.doc_id for c in chunks})
    known = content.model_copy(update={"documents": content.documents[1:]})
    first = content.documents[0].id
    assert all(c.doc_id != first for c in outbound.sendable(known, chunks, "mistral")[0])


# ---------- the adapter ----------


def embedder_for(provider: Embeddings, cancel: CancelToken | None = None, **kw) -> CloudEmbedder:
    cfg = cfg_for(**kw)
    entry = next(e for e in cfg.cloud_embeddings[0] if e.id == CLOUD_ID)
    return CloudEmbedder(entry, cfg, transport=provider.transport, cancel=cancel)


def said(exc) -> str:  # noqa: ANN001
    return rag_index.exception_text(exc.value, "fr")


def test_the_request_and_the_vectors_follow_the_openai_dialect():
    give_key()
    # Out of order and not normalized: put back in place, normalized.
    rows = [
        {"index": 1, "embedding": [0.0] * (DIMS - 1) + [2.0]},
        {"index": 0, "embedding": [3.0] + [0.0] * (DIMS - 1)},
    ]
    provider = Embeddings(lambda rank, inputs: ok([], data=rows))
    embedder = embedder_for(provider, query_prefix="q: ", passage_prefix="p: ")

    vectors = embedder.embed_passages(["a", "b"])

    (request,) = provider.requests
    assert str(request.url) == URL and request.method == "POST"
    assert request.headers["authorization"] == f"Bearer {SENTINEL}"
    assert json.loads(request.content) == {
        "model": "mistral-embed",
        "input": ["p: a", "p: b"],
        "encoding_format": "float",
    }
    assert vectors == [[1.0] + [0.0] * (DIMS - 1), [0.0] * (DIMS - 1) + [1.0]]
    assert embedder.spent_usd == pytest.approx(PRICE)
    provider.answer = None
    embedder.embed_queries(["c"])
    assert provider.bodies[1]["input"] == ["q: c"]


def test_texts_go_by_batches_and_a_long_one_is_cut_and_counted():
    give_key()
    provider = Embeddings()
    embedder = embedder_for(provider, batch_max_inputs=2, max_tokens=10)
    embedder.embed_passages(["mot", "x" * 20, "y" * 21])
    assert [len(b["input"]) for b in provider.bodies] == [2, 1]
    assert provider.inputs == ["mot", "x" * 20, "y" * 20]
    assert embedder.last_truncated == 1


def test_wrong_dimensions_are_refused():
    give_key()
    embedder = embedder_for(Embeddings(lambda rank, inputs: ok([[1.0, 0.0, 0.0]])))
    with pytest.raises(EmbedderRefused) as exc:
        embedder.embed_queries(["a"])
    assert said(exc) == (
        "Le modèle mistral_embed rend des vecteurs de 3 dimensions, alors que "
        "[[cloud.embeddings]] en déclare 64."
    )
    assert embedder.spent_usd == pytest.approx(PRICE)  # answered, hence billed


GOOD = [1.0] + [0.0] * (DIMS - 1)


@pytest.mark.parametrize(
    "answer",
    [
        ok([GOOD]),
        ok([GOOD, GOOD, GOOD]),
        ok([], data=[{"index": 0, "embedding": GOOD}, {"index": 0, "embedding": GOOD}]),
        ok([], data=[{"index": 0, "embedding": GOOD}, {"index": 2, "embedding": GOOD}]),
        ok([], data=[{"index": 0, "embedding": GOOD}, {"index": 1}]),
        ok([GOOD, []]),
        ok([GOOD, ["1"] * DIMS]),
        ok([], data=None),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json=[]),
    ],
    ids=["one", "three", "twice", "range", "no-vector", "empty", "text", "none", "html", "list"],
)
def test_an_incomplete_answer_is_refused(answer):  # noqa: ANN001
    give_key()
    embedder = embedder_for(Embeddings(lambda rank, inputs: answer))
    with pytest.raises(EmbedderRefused) as exc:
        embedder.embed_passages(["a", "b"])
    assert said(exc) == (
        "Réponse de Mistral AI inutilisable : il manque des vecteurs, ou ils sont illisibles."
    )


def test_without_usage_the_tokens_are_estimated():
    give_key()
    embedder = embedder_for(Embeddings(lambda rank, inputs: ok([GOOD], usage=None)))
    embedder.embed_passages(["a" * 400])
    assert embedder.spent_usd == pytest.approx(100 * 0.1 / 1_000_000)


@pytest.mark.parametrize("status", [401, 429, 500])
def test_a_refusal_of_the_provider_is_a_provider_error_sent_once(status):  # noqa: ANN001
    give_key()
    provider = Embeddings(lambda rank, inputs: httpx.Response(status, json={"message": "non"}))
    with pytest.raises(ProviderError) as exc:
        embedder_for(provider).embed_queries(["a"])
    assert exc.value.http_status == status
    assert len(provider.requests) == 1
    assert SENTINEL not in repr([e.payload for e in get_journal().events_since(0)])


def test_without_a_key_or_with_one_of_another_host_nothing_leaves():
    provider = Embeddings()
    embedder = embedder_for(provider)
    with pytest.raises(EmbedderRefused) as exc:
        embedder.embed_queries(["a"])
    assert said(exc) == NO_KEY
    config.write_api_key("provider:mistral", "ailleurs.example", SecretStr(SENTINEL))
    with pytest.raises(EmbedderRefused) as exc:
        embedder.embed_queries(["a"])
    assert said(exc) == (
        "Clé Mistral AI à ressaisir dans l'onglet LLM de la page Modèles : l'adresse du "
        "fournisseur a changé."
    )
    give_key()
    assert len(embedder.embed_queries(["a mot"])) == 1  # read at each call
    assert len(provider.requests) == 1


def test_the_cap_is_checked_before_each_batch():
    give_key()
    provider = Embeddings()
    embedder = embedder_for(provider, batch_max_inputs=1, cap=PRICE * 2)
    with pytest.raises(ProviderError) as exc:
        embedder.embed_passages(["un", "deux", "trois"])
    assert exc.value.cause == "max_session_usd"
    assert provider.inputs == ["un", "deux"]


def test_a_cancelled_call_does_not_leave():
    give_key()
    provider, cancel = Embeddings(), CancelToken()
    cancel.cancel()
    with pytest.raises(EmbedderRefused) as exc:
        embedder_for(provider, cancel).embed_passages(["a"])
    assert said(exc) == "Envoi arrêté avant le départ du lot."
    assert provider.requests == []


# ---------- criterion 1: made active, then built ----------


def test_the_choice_needs_the_confirmed_warning_and_a_key(index):  # noqa: ANN001
    provider = Embeddings()
    session, _ = session_for(values_for(index), provider)
    client = client_for(session)
    found = cards(session)[f"embedding:{CLOUD_ID}"]
    assert (found["state"], found["activable"]) == ("unavailable", False)
    assert found["reason_text"] == NO_KEY

    refused = choose(client, acknowledged=False)
    assert refused.status_code == 409
    assert refused.json()["detail"] == (
        "Rien n'est parti : avertissement non confirmé. Lisez ce qui quitte le poste, puis "
        "confirmez."
    )
    assert choose(client).json()["detail"] == NO_KEY
    assert "active_models" not in settings()
    assert provider.requests == []


def test_the_card_says_what_leaves_the_price_and_carries_the_warning(index):  # noqa: ANN001
    give_key()
    session, _ = session_for(values_for(index), Embeddings())
    found = cards(session)[f"embedding:{CLOUD_ID}"]
    assert (found["hosting"], found["provider_text"]) == ("cloud", "Mistral AI")
    assert (found["files_mb"], found["ram_mb"], found["download_target"]) == (None, None, None)
    assert (found["state"], found["activable"]) == ("available", True)
    assert found["license"] == "Premier (modèle propriétaire de Mistral AI)"
    assert "0,1" in found["price_text"] and "02/01/2027" in found["price_text"]
    assert "chaque question" in found["role_text"] and "Mistral AI" in found["role_text"]
    warning = found["warning"]
    assert warning["title_text"] == "Cet embedding tourne hors de votre poste"
    assert "les extraits des documents ouverts à tous" in warning["sent_text"]
    assert "puis vos questions" in warning["sent_text"]
    assert warning["figure_rows"][3]["label_text"] == "À chaque tour"
    assert warning["figure_rows"][3]["value_text"] == "la question, avec la brique RAG"
    assert warning["figure_rows"][1]["value_text"].startswith("Mistral AI, France ;")
    assert "documents réservés aux RH" in warning["unseen_text"]
    assert warning["confirm_text"] == "Utiliser ce modèle"
    assert warning["catalog_text"] == found["consequence_text"]
    assert [r["key"] for r in warning["provider_rows"]][0] == "training"
    assert SENTINEL not in json.dumps(found)


def test_choice_then_build_every_batch_goes_to_the_provider_only(index):  # noqa: ANN001
    provider = Embeddings()
    give_key()
    session, embedders = session_for(values_for(index), provider)
    client = client_for(session)
    assert len(embedders.made) == 1  # the local model, before the choice
    before = spend(session)
    chosen = choose(client)
    assert chosen.status_code == 200, chosen.text
    assert settings()["active_models"] == {"embedding": CLOUD_ID, "embedding_cloud": CLOUD_ID}
    assert session._load_registry.holder(EMBEDDING) is None  # no memory counted
    assert provider.requests == []  # nothing leaves before the build
    mark = get_journal().last_seq()

    assert rebuild(client).status_code == 200
    wait_build(session)

    content, chunks = corpus_chunks()
    sent = outbound.sendable(content, chunks, "mistral")[0]
    batches = -(-len(sent) // 10)
    assert len(provider.requests) == batches > 1
    assert {str(r.url) for r in provider.requests} == {URL}
    events = get_journal().events_since(mark)
    traced = [e for e in events if e.kind == "outbound_request"]
    assert [e.payload["url"] for e in traced] == [URL] * batches
    assert {e.component for e in traced} == {"rag.retriever"}
    assert {(e.payload["origin"], e.turn_id) for e in traced} == {("model", None)}
    assert SENTINEL not in repr([e.payload for e in events])
    meta = rag_index.read_meta(own_index(CLOUD_ID))
    assert (meta.embedding_model_id, meta.dims, meta.chunks) == (CLOUD_ID, DIMS, len(sent))
    assert (meta.model_size, meta.model_sha256) == (0, "")
    assert spend(session) - before == pytest.approx(batches * PRICE)
    assert len(embedders.made) == 1  # no local model loaded since
    rag = card(session)
    assert rag["available"] is True and rag["reason_text"] is None and rag["build_index"] is None


def test_the_question_leaves_and_the_excerpts_come_back(index):  # noqa: ANN001
    provider = Embeddings()
    session, _, _ = cloud_ready(index, provider)
    before = len(provider.requests)
    conversation = session.consumption()["conversation"]
    events = turn_events(COVERED, session)
    assert provider.bodies[before:] == [
        {"model": "mistral-embed", "input": [COVERED], "encoding_format": "float"}
    ]
    (ended,) = of(events, "rag_search_ended")
    assert len(ended["excerpts"]) == 3
    assert session.consumption()["conversation"] != conversation
    nodes = {n["id"]: n for n in session_nodes()}
    assert nodes["rag.retriever"]["hosting"] == "network"
    assert nodes["rag.retriever"]["detail_text"] == f"Modèle d'embedding {LABEL}, hors du poste"


# ---------- criterion 2: no key ----------


def test_without_its_key_the_search_is_unavailable_and_never_local(index):  # noqa: ANN001
    provider = Embeddings()
    session, client, embedders = cloud_ready(index, provider)
    sent, made = len(provider.requests), len(embedders.made)
    config.delete_api_key("provider:mistral")

    events = turn_events(COVERED, session)

    rag = card(session)
    assert rag["available"] is False
    assert rag["reason_text"] == f"Recherche indisponible. {NO_KEY} {KEPT}"
    assert rag["build_index"] is None
    assert of(events, "rag_search_ended") == [] and of(events, "outbound_request") == []
    assert (len(provider.requests), len(embedders.made)) == (sent, made)
    assert own_index(CLOUD_ID).is_file()
    assert rebuild(client).status_code == 409
    assert cards(session)[f"embedding:{CLOUD_ID}"]["reason_text"] == NO_KEY

    give_key()  # back by itself, without a rebuild
    session.embedding_key_changed()
    assert card(session)["available"] is True
    assert len(of(turn_events(COVERED, session), "rag_search_ended")[0]["excerpts"]) == 3
    assert len(provider.requests) == sent + 1


def test_a_refused_key_stops_the_search_until_another_is_entered(index):  # noqa: ANN001
    provider = Embeddings()
    session, _, _ = cloud_ready(index, provider)
    provider.answer = lambda rank, inputs: httpx.Response(401, json={"message": "Unauthorized"})
    (ended,) = of(turn_events(COVERED, session), "rag_search_ended")
    assert ended["excerpts"] == []
    assert ended["error_text"].startswith("Recherche indisponible. ")
    assert ended["error_text"].endswith(" Le tour continue sans extraits RAG.")
    sent = len(provider.requests)
    rag = card(session)
    assert rag["available"] is False and rag["reason_text"].endswith(KEPT)

    turn_events(COVERED, session)
    assert len(provider.requests) == sent  # the same key is not sent again

    provider.answer = None
    give_key("sk-j9-autre")
    session.embedding_key_changed()
    assert card(session)["available"] is True
    turn_events(COVERED, session)
    assert provider.requests[-1].headers["authorization"] == "Bearer sk-j9-autre"


def test_an_outage_fails_one_turn_and_the_next_tries_again(index):  # noqa: ANN001
    provider = Embeddings()
    session, _, embedders = cloud_ready(index, provider)
    made = len(embedders.made)
    provider.answer = lambda rank, inputs: httpx.Response(429, json={"message": "slow down"})
    events = turn_events(COVERED, session)
    (ended,) = of(events, "rag_search_ended")
    assert ended["excerpts"] == []
    assert ended["error_text"].startswith("Recherche indisponible. ")
    assert "ProviderError" not in ended["error_text"]
    assert of(events, "turn_ended")
    rag = card(session)
    assert rag["available"] is True
    assert any(n.startswith("Dernier appel sans réponse utilisable.") for n in rag["index_notes"])
    provider.answer = None
    assert len(of(turn_events(COVERED, session), "rag_search_ended")[0]["excerpts"]) == 3
    assert not any("Dernier appel" in n for n in card(session)["index_notes"])
    assert len(embedders.made) == made
    assert own_index(CLOUD_ID).is_file()


def test_once_the_cap_is_reached_the_search_stops_with_the_figures(index):  # noqa: ANN001
    provider = Embeddings()
    session, _, _ = cloud_ready(index, provider, cap=1.0)
    sent = len(provider.requests)
    record_spend(CallCost(1.0, 0.0, "api"), 0.86)
    events = turn_events(COVERED, session)
    assert len(provider.requests) == sent
    assert of(events, "rag_search_ended") == []
    reason = card(session)["reason_text"]
    assert reason.startswith("Recherche indisponible. Plafond de dépense de la séance atteint : 1")
    assert reason.endswith(KEPT)


# ---------- criterion 3: the HR documents ----------


def test_no_excerpt_of_an_hr_document_is_sent_and_the_drawer_says_it(index):  # noqa: ANN001
    provider = Embeddings()
    session, _, _ = cloud_ready(index, provider)
    content, chunks = corpus_chunks()
    hr = hr_documents()
    private = [c for c in chunks if c.doc_id in hr]
    titles = [d.title_text for d in content.documents if d.id in hr]
    assert private and titles
    bodies = "\n".join(provider.inputs)
    assert not [c for c in private if c.text in bodies or c.text[:60] in bodies]
    assert not [title for title in titles if title in bodies]
    public = outbound.sendable(content, chunks, "mistral")[0]
    assert provider.inputs == [rag_index.passage_text(c) for c in public]

    count = len({c.doc_id for c in private})
    assert rag_index.read_meta(own_index(CLOUD_ID)).excluded_documents == count
    plural = (
        f"{count} documents réservés RH non indexés : ils ne quittent pas ce poste."
        if count > 1
        else "1 document réservé RH non indexé : il ne quitte pas ce poste."
    ) + " Ceux de thème RH ouverts à tous sont envoyés."
    assert "télétravail" in bodies.lower()  # on an HR topic, open to everyone: it does leave
    assert card(session)["index_notes"] == [
        f"Embedding cloud : chaque question posée avec cette brique part chez Mistral AI, pour "
        f"{'mistral-embed'}.",
        plural,
    ]


def test_a_local_index_says_nothing_of_it(index):  # noqa: ANN001
    session, _ = session_for(values_for(index), Embeddings())
    assert card(session)["index_notes"] == []
    assert rag_index.read_meta(index).excluded_documents == 0


# ---------- the build's failures ----------


@pytest.mark.parametrize("case", ["cap", "401", "429", "dims"])
def test_a_build_that_fails_midway_keeps_the_index_there_was(index, case):  # noqa: ANN001
    """The second batch fails; nothing goes out after it."""
    answers = {
        "401": httpx.Response(401, json={}),
        "429": httpx.Response(429, json={}),
        "dims": ok([[1.0]] * 10),
    }
    # « cap »: the second batch bills enough to reach the cap, above the estimate.
    usage = {"prompt_tokens": 99 * TOKENS, "total_tokens": 99 * TOKENS}

    def answer(rank, inputs):  # noqa: ANN001, ANN202
        if rank != 2:
            return None
        if case == "cap":
            return ok([vector(text) for text in inputs], usage=usage)
        return answers[case]

    provider = Embeddings(answer)
    give_key()
    cap = PRICE * 100 if case == "cap" else 5.0
    session, embedders = session_for(values_for(index, cap=cap), provider)
    client = client_for(session)
    assert choose(client).status_code == 200
    mark = get_journal().last_seq()
    assert rebuild(client).status_code == 200
    wait_build(session)
    assert len(provider.requests) == 2
    assert not own_index(CLOUD_ID).exists()
    assert session.state == "idle"
    (error,) = of(get_journal().events_since(mark), "harness_error")
    assert error["message_text"]
    billed_batches = {"cap": 100, "dims": 2}.get(case, 1)
    assert spend(session) == pytest.approx(PRICE * billed_batches)
    assert len(embedders.made) == 1
    rag = card(session)
    assert rag["available"] is False
    if case in ("cap", "401"):
        assert rag["reason_text"].startswith("Recherche indisponible. ")
        # « cap »: the third batch is refused here, before it leaves, by the cap itself.
        assert ("Plafond de dépense de la séance atteint" in rag["reason_text"]) is (case == "cap")
        assert rag["build_index"] is None
    else:  # can be tried again, confirmed again
        assert "warning" not in rag["build_index"]
    billed = {"cap": "0,01 $", "dims": "0,0002 $"}.get(case, "0,0001 $")
    lost = (
        f"Construction non aboutie : {billed} déjà facturés par Mistral AI, comptés dans la "
        "dépense de la séance."
    )
    assert lost in rag["index_notes"]
    if case == "429":  # the next build writes the index: nothing lost any more
        assert rebuild(client).status_code == 200
        wait_build(session)
        assert card(session)["available"] is True
        assert not any("non aboutie" in n for n in card(session)["index_notes"])


def test_a_stopped_build_sends_nothing_more(index):  # noqa: ANN001
    entered, release = threading.Event(), threading.Event()

    def hold(rank, inputs):  # noqa: ANN001, ANN202
        entered.set()
        release.wait(timeout=10)

    provider = Embeddings(hold)
    give_key()
    session, _ = session_for(values_for(index), provider)
    client = client_for(session)
    assert choose(client).status_code == 200
    assert rebuild(client).status_code == 200
    assert entered.wait(timeout=10)
    session.stop()
    release.set()
    wait_build(session)
    assert len(provider.requests) == 1
    assert not own_index(CLOUD_ID).exists() and session.state == "idle"


# ---------- the change of model, the restart ----------


def test_the_local_index_no_longer_serves_after_the_choice(index):  # noqa: ANN001
    provider = Embeddings()
    give_key()
    session, _ = session_for(values_for(index), provider)
    assert choose(client_for(session)).status_code == 200
    rag = card(session)
    assert rag["available"] is False
    assert rag["reason_text"] == (
        "Indisponible : l'index a été construit avec le modèle d'embedding « fake-embedding » "
        f"(64 dimensions), alors que la brique RAG utilise {LABEL}, à 64 dimensions. Cliquez "
        "sur « Construire l'index » sur la carte RAG pour le reconstruire."
    )
    assert "warning" not in rag["build_index"]  # confirmed by « Rendre actif »
    assert of(turn_events(COVERED, session), "rag_search_ended") == []
    assert provider.requests == []


def test_the_local_model_comes_back_only_by_a_click_and_without_a_rebuild(index):  # noqa: ANN001
    provider = Embeddings()
    session, client, embedders = cloud_ready(index, provider)
    sent = len(provider.requests)
    answer = select(client, category="embedding", model_id="fake-embedding")
    assert answer.status_code == 200, answer.text
    rag = card(session)
    assert rag["available"] is True and rag["index_notes"] == []
    assert len(of(turn_events(COVERED, session), "rag_search_ended")[0]["excerpts"]) == 3
    assert (len(embedders.made), len(provider.requests)) == (2, sent)


UNACKNOWLEDGED = (
    "Rien n'est parti : avertissement non confirmé. Lisez ce qui quitte le poste, puis confirmez."
)
CHANGED = (
    "Rien n'est parti : ce que montrait l'avertissement a changé (modèle, langue, corpus, prix "
    "ou taux de change). Relisez-le, puis confirmez."
)


def lose_index(session) -> None:  # noqa: ANN001
    """The same corpus, model and language; a build is offered again."""
    session._release_embedder()
    own_index(CLOUD_ID).unlink()
    session._rag_refresh()


def forget_consents(session) -> None:  # noqa: ANN001
    """As after a restart: the build warns again."""
    session._rag_consents.clear()
    session._emit_bricks()


def add_document(session) -> None:  # noqa: ANN001
    content = session._rag_content
    first = content.documents[0].model_copy(update={"id": "ajoute", "title_text": "Note ajoutée"})
    session._rag_content = content.model_copy(update={"documents": [*content.documents, first]})
    session._rag_refresh()


def build_warning(session):  # noqa: ANN001, ANN201
    return session._rag_offers()["build_index"].get("warning")


def test_an_unchanged_corpus_is_confirmed_once_a_session(index):  # noqa: ANN001
    """Criterion 2."""
    provider = Embeddings()
    session, client, _ = cloud_ready(index, provider)
    sent = len(provider.requests)
    lose_index(session)
    assert build_warning(session) is None
    card_ = cards(session)[f"embedding:{CLOUD_ID}"]
    assert (card_["warning"], card_["consented"]) == (None, True)
    assert rebuild(client, acknowledged=False).status_code == 200
    wait_build(session)
    assert len(provider.requests) == 2 * sent
    assert card(session)["available"] is True


def test_made_active_is_confirmed_for_the_build_and_the_next_choice(index):  # noqa: ANN001
    provider = Embeddings()
    give_key()
    session, _ = session_for(values_for(index), provider)
    client = client_for(session)
    assert cards(session)[f"embedding:{CLOUD_ID}"]["consented"] is False
    assert choose(client).status_code == 200
    assert build_warning(session) is None  # no second warning in a row
    assert select(client, category="embedding", model_id="fake-embedding").status_code == 200
    card_ = cards(session)[f"embedding:{CLOUD_ID}"]
    assert (card_["activable"], card_["warning"], card_["consented"]) == (True, None, True)
    assert choose(client, acknowledged=False).status_code == 200
    assert rebuild(client, acknowledged=False).status_code == 200
    wait_build(session)
    assert provider.requests


def test_a_document_added_asks_again_with_the_new_count(index):  # noqa: ANN001
    """Criterion 3; and back to a content already accepted, nothing is asked."""
    provider = Embeddings()
    session, client, _ = cloud_ready(index, provider)
    sent, before = len(provider.requests), len(provider.inputs)
    original = session._rag_content
    add_document(session)
    warning = build_warning(session)
    count = int(warning["figure_rows"][0]["value_text"].split()[0])
    assert count > before

    refused = rebuild(client, acknowledged=False)  # the page left open, drawn without warning

    assert refused.status_code == 409 and refused.json()["detail"] == CHANGED
    assert len(provider.requests) == sent
    assert rebuild(client).status_code == 200
    wait_build(session)
    assert len(provider.inputs) == before + count
    session._rag_content = original
    session._rag_refresh()
    assert build_warning(session) is None
    assert rebuild(client, acknowledged=False).status_code == 200
    wait_build(session)


def test_without_a_confirmation_no_request_leaves(index):  # noqa: ANN001
    provider = Embeddings()
    give_key()
    session, _ = session_for(values_for(index), provider)
    client = client_for(session)
    assert choose(client).status_code == 200
    session._rag_consents.clear()  # as after a restart
    for body in ({"acknowledged": False}, {"consent_id": shown(client)}):
        refused = rebuild(client, **body)
        assert (refused.status_code, refused.json()["detail"]) == (409, UNACKNOWLEDGED)
    for consent in (None, "autre"):
        refused = rebuild(client, acknowledged=True, consent_id=consent)
        assert (refused.status_code, refused.json()["detail"]) == (409, CHANGED)
    assert provider.requests == [] and session._rag_consents == {}


def test_a_confirmation_of_something_else_is_not_kept(index):  # noqa: ANN001
    """Accepted content needs no confirmation: what comes with the request is not recorded."""
    provider = Embeddings()
    session, client, _ = cloud_ready(index, provider)
    kept = dict(session._rag_consents)
    lose_index(session)
    assert rebuild(client, acknowledged=True, consent_id="jamais-vu").status_code == 200
    wait_build(session)
    assert session._rag_consents == kept


@pytest.mark.parametrize("how", ["failed", "stopped"])
def test_a_build_that_fails_or_is_stopped_keeps_the_confirmation(index, how):  # noqa: ANN001
    entered, release = threading.Event(), threading.Event()

    def answer(rank, inputs):  # noqa: ANN001, ANN202
        if how == "failed":
            return httpx.Response(429, json={})
        entered.set()
        release.wait(timeout=10)

    provider = Embeddings(answer)
    give_key()
    session, _ = session_for(values_for(index), provider)
    client = client_for(session)
    confirmed = {"acknowledged": True, "consent_id": shown(client)}
    assert choose(client, **confirmed).status_code == 200
    session._rag_consents.clear()  # only the build records here
    assert rebuild(client, **confirmed).status_code == 200
    if how == "stopped":
        assert entered.wait(timeout=10)
        session.stop()
        release.set()
    wait_build(session)
    assert not own_index(CLOUD_ID).exists()
    assert list(session._rag_consents) == [confirmed["consent_id"]]
    assert build_warning(session) is None


def test_the_cap_is_checked_at_every_build_confirmed_or_not(index):  # noqa: ANN001
    provider = Embeddings()
    session, client, _ = cloud_ready(index, provider, cap=1.0)
    sent = len(provider.requests)
    lose_index(session)
    record_spend(CallCost(1.0, 0.0, "api"), 0.86)
    refused = rebuild(client, acknowledged=False)
    assert refused.status_code == 409
    assert "Plafond de dépense de la séance atteint" in refused.json()["detail"]
    assert len(provider.requests) == sent


def test_reset_and_undo_neither_forget_nor_make_a_confirmation(index):  # noqa: ANN001
    provider = Embeddings()
    give_key()
    session, _ = session_for(values_for(index), provider)
    assert session.reset() is True
    session.undo_erase()
    session.join()
    assert session._rag_consents == {}
    assert choose(client_for(session)).status_code == 200
    kept = dict(session._rag_consents)
    assert len(kept) == 1
    session.reset()
    session.join()
    assert session._rag_consents == kept
    session.undo_erase()
    session.join()
    assert session._rag_consents == kept
    assert "consent" not in json.dumps(settings())


def test_after_a_restart_a_valid_index_serves_and_a_rebuild_asks_again(index):  # noqa: ANN001
    provider = Embeddings()
    session, _, _ = cloud_ready(index, provider)
    _opened.remove(session)
    session.close()

    again = Embeddings()
    session, embedders = session_for(values_for(index), again)
    assert embedders.made == [] and again.requests == []
    assert card(session)["available"] is True
    # What puts « Sort du poste » on the brick's row, before any question.
    assert card(session)["index_notes"][0].startswith("Embedding cloud : chaque question posée")
    assert len(of(turn_events(COVERED, session), "rag_search_ended")[0]["excerpts"]) == 3
    assert len(again.requests) == 1

    session._release_embedder()
    own_index(CLOUD_ID).unlink()
    session._rag_refresh()
    client = client_for(session)
    offer = session._rag_offers()["build_index"]
    assert offer["warning"]["confirm_text"] == "Envoyer et construire l'index"
    assert cards(session)[f"embedding:{CLOUD_ID}"]["warning"]["confirm_text"] == (
        "Envoyer et construire l'index"
    )
    refused = rebuild(client, acknowledged=False)
    assert refused.status_code == 409 and "avertissement non confirmé" in refused.json()["detail"]
    assert len(again.requests) == 1
    assert rebuild(client).status_code == 200
    wait_build(session)
    assert card(session)["available"] is True


def test_a_stale_tab_cannot_confirm_something_else(index):  # noqa: ANN001
    """The warning read in French, the session since in English: refused, nothing sent, and the
    warning drawn again passes. J10: once the content is accepted, what an old tab sends no
    longer matters, and it is not kept."""
    provider = Embeddings()
    give_key()
    session, _ = session_for(values_for(index), provider)
    client = client_for(session)
    old = {"acknowledged": True, "consent_id": shown(client)}
    session.set_language("en")
    session.join()
    for answer in (choose(client, **old), choose(client, acknowledged=True)):
        assert answer.status_code == 409
        assert answer.json()["detail"].startswith("Nothing was sent: what the warning showed has")
    assert "active_models" not in settings()
    assert choose(client).status_code == 200
    kept = dict(session._rag_consents)
    session._rag_consents.clear()  # as after a restart
    assert rebuild(client, **old).status_code == 409
    assert provider.requests == [] and session._rag_consents == {}
    session._rag_consents.update(kept)  # the English content accepted
    assert rebuild(client, **old).status_code == 200
    wait_build(session)
    assert session._rag_consents == kept


def test_what_the_warning_shows_has_its_own_id(index):  # noqa: ANN001
    content, chunks = corpus_chunks()
    cfg = cfg_for(index)
    entry, other = cfg.cloud_embeddings[0][:2]
    figures = corpus_figures(entry, chunks, cfg)
    ids = {
        active_models.consent_id(entry, "fr", chunks, figures),
        active_models.consent_id(other, "fr", chunks, figures),
        active_models.consent_id(entry, "en", chunks, figures),
        active_models.consent_id(entry, "fr", chunks[1:], figures),
        # The title leaves with the excerpt: another one of the same length is another text.
        active_models.consent_id(
            entry, "fr", [chunks[0]._replace(title_text="?"), *chunks[1:]], figures
        ),
        # J10: another price, rate or rate date is something else to confirm.
        active_models.consent_id(entry, "fr", chunks, replace(figures, usd=figures.usd * 2)),
        active_models.consent_id(entry, "fr", chunks, replace(figures, eur_per_usd=0.9)),
        active_models.consent_id(entry, "fr", chunks, replace(figures, rate_checked=None)),
    }
    assert len(ids) == 8


def test_a_build_dearer_than_what_is_left_of_the_cap_sends_nothing(index):  # noqa: ANN001
    provider = Embeddings()
    give_key()
    # Room for the warning to be chosen and confirmed, not for the corpus.
    session, _ = session_for(values_for(index, cap=0.0000001), provider)
    client = client_for(session)
    assert choose(client).status_code == 200
    content, chunks = corpus_chunks()
    entry = session.cfg.cloud_embeddings[0][0]
    usd = corpus_figures(entry, outbound.sendable(content, chunks, "mistral")[0], session.cfg).usd
    assert usd > 0.0000001

    refused = rebuild(client)

    assert refused.status_code == 409
    assert refused.json()["detail"] == (
        f"Rien n'a été envoyé : l'indexation coûterait environ {cost_text(usd, 'fr')} "
        "(estimation), plus que les 0,0000001 $ qui restent sous le plafond de dépense de la "
        "séance (0,0000001 $)."
    )
    assert provider.requests == [] and session.state == "idle" and spend(session) == 0
    assert not own_index(CLOUD_ID).is_file()


@pytest.mark.parametrize(("margin", "status"), [(0.0, 200), (-1e-9, 409)])
def test_an_estimate_equal_to_what_is_left_is_accepted(index, margin, status):  # noqa: ANN001
    content, chunks = corpus_chunks()
    cfg = cfg_for(index)
    entry = cfg.cloud_embeddings[0][0]
    usd = corpus_figures(entry, outbound.sendable(content, chunks, "mistral")[0], cfg).usd
    provider = Embeddings()
    give_key()
    session, _ = session_for(values_for(index, cap=usd + margin), provider)
    client = client_for(session)
    assert choose(client).status_code == 200
    assert rebuild(client).status_code == status
    if status == 200:
        wait_build(session)
    assert bool(provider.requests) is (status == 200)


def test_a_change_between_the_check_and_the_build_state_is_seen(index):  # noqa: ANN001
    """J10: the warning is checked again once `index_build` is taken; here the language changes
    just before it is."""
    provider = Embeddings()
    give_key()
    session, _ = session_for(values_for(index), provider)
    client = client_for(session)
    assert choose(client).status_code == 200
    confirmed = {"acknowledged": True, "consent_id": shown(client)}
    enter = session._enter_rag_job

    def language_first(*args):  # noqa: ANN002, ANN202
        session.set_language("en")
        return enter(*args)

    session._enter_rag_job = language_first

    refused = rebuild(client, **confirmed)

    assert refused.status_code == 409
    assert refused.json()["detail"].startswith("Nothing was sent: what the warning showed has")
    assert provider.requests == [] and session.state == "idle"


@pytest.mark.parametrize("margin", [1e-9, 1e-12])
def test_the_refusal_never_shows_the_same_amount_twice(index, margin):  # noqa: ANN001
    content, chunks = corpus_chunks()
    cfg = cfg_for(index)
    sent = outbound.sendable(content, chunks, "mistral")[0]
    usd = corpus_figures(cfg.cloud_embeddings[0][0], sent, cfg).usd
    provider = Embeddings()
    give_key()
    session, _ = session_for(values_for(index, cap=usd - margin), provider)
    client = client_for(session)
    assert choose(client).status_code == 200

    detail = rebuild(client).json()["detail"]

    found = re.search(r"environ ([\d,]+) \$ .* les ([\d,]+) \$ qui restent", detail)
    cost, room = (float(text.replace(",", ".")) for text in found.groups())
    assert cost > room, detail
    assert provider.requests == []


@pytest.mark.parametrize("price", [0.0, 0.1])
def test_a_cap_reached_before_the_build_starts_refuses_it(index, price):  # noqa: ANN001
    """The cap's own rule (a call refused once it is reached, even at a price of 0) is asked
    with the estimate's: no build starts that every batch would refuse."""
    provider = Embeddings()
    give_key()
    pricing = {"input_usd_per_mtok": price, "checked": "2027-01-02"}
    session, _ = session_for(values_for(index, pricing=pricing), provider)
    client = client_for(session)
    assert choose(client).status_code == 200
    enter = session._enter_rag_job

    def spent_first(*args):  # noqa: ANN002, ANN202
        record_spend(CallCost(5.0, 0.0, "api"), 0.86)
        return enter(*args)

    session._enter_rag_job = spent_first

    refused = rebuild(client)

    assert refused.status_code == 409
    assert "Plafond de dépense de la séance atteint" in refused.json()["detail"]
    assert provider.requests == [] and session.state == "idle"


def test_a_corpus_replaced_during_the_second_check_is_not_sent(index):  # noqa: ANN001
    """A language change under way swaps the corpus: what was read before the check is not sent
    under the agreement given for what the check read, even when both were accepted."""
    provider = Embeddings()
    session, client, _ = cloud_ready(index, provider)
    accepted = session._rag_content
    add_document(session)
    checks, refusal = [], session._rag_build_refusal
    confirmed = {"acknowledged": True, "consent_id": shown(client)}
    sent = len(provider.requests)

    def swapped(*args):  # noqa: ANN002, ANN202
        checks.append(1)
        if len(checks) == 2:
            session._rag_content = accepted
        return refusal(*args)

    session._rag_build_refusal = swapped

    refused = rebuild(client, **confirmed)

    assert (refused.status_code, refused.json()["detail"]) == (409, CHANGED)
    assert len(checks) == 2
    assert len(provider.requests) == sent and session.state == "idle"


def test_a_failed_second_check_gives_the_state_back(index):  # noqa: ANN001
    provider = Embeddings()
    give_key()
    session, _ = session_for(values_for(index), provider)
    client = client_for(session)
    assert choose(client).status_code == 200
    confirmed = {"acknowledged": True, "consent_id": shown(client)}
    enter, content = session._enter_rag_job, session._rag_content

    def unreadable_corpus(*args):  # noqa: ANN002, ANN202
        previous = enter(*args)
        session._rag_content = object()
        return previous

    session._enter_rag_job = unreadable_corpus
    with pytest.raises(AttributeError):
        session.build_rag_index(**confirmed)
    assert session.state == "idle" and provider.requests == []

    session._enter_rag_job, session._rag_content = enter, content
    assert rebuild(client, **confirmed).status_code == 200
    wait_build(session)
    assert provider.requests


def test_the_warning_figures_are_those_of_what_is_sent(index):  # noqa: ANN001
    provider = Embeddings()
    give_key()
    session, _ = session_for(values_for(index), provider)
    client = client_for(session)
    assert choose(client).status_code == 200
    forget_consents(session)
    rows = card(session)["build_index"]["warning"]["figure_rows"]
    assert rebuild(client).status_code == 200
    wait_build(session)

    size = sum(len(text.encode("utf-8")) for text in provider.inputs)
    assert [r["key"] for r in rows] == ["excerpts", "recipient", "cost", "turn"]
    assert rows[0]["value_text"] == (
        f"{len(provider.inputs)} extraits, {small_number(size / 1_000_000, 'fr')} Mo de texte"
    )


def test_the_learner_s_documents_never_enter_the_brick_s_index(index):  # noqa: ANN001
    """Q1's « Mes documents » stay on the workstation: neither counted, sent nor indexed."""
    provider = Embeddings()
    give_key()
    session, _ = session_for(values_for(index), provider)
    client = client_for(session)
    assert choose(client).status_code == 200
    forget_consents(session)
    before = card(session)["build_index"]["warning"]["figure_rows"]
    text = base64.b64encode("La phrase secrète de l'apprenant : cormoran violet.".encode()).decode()
    added = client.post(
        "/api/user_docs", json={"name": "notes.txt", "data_base64": text}, headers=HEADERS
    )
    assert added.status_code == 200, added.text
    assert client.get("/api/user_docs").json()["documents"]
    assert card(session)["build_index"]["warning"]["figure_rows"] == before

    assert rebuild(client).status_code == 200
    wait_build(session)

    content, chunks = corpus_chunks()
    sent = outbound.sendable(content, chunks, "mistral")[0]
    assert len(provider.inputs) == len(sent)
    assert not [t for t in provider.inputs if "cormoran" in t]
    assert rag_index.read_meta(own_index(CLOUD_ID)).chunks == len(sent)


def _restart(session, values, provider):  # noqa: ANN001, ANN202
    _opened.remove(session)
    session.close()
    return session_for(values, provider)


@pytest.mark.parametrize("field", ["model", "passage_prefix", "base_url", "provider_id"])
def test_another_declaration_under_the_same_id_needs_a_new_index(index, field):  # noqa: ANN001
    session, _, _ = cloud_ready(index, Embeddings())
    values = values_for(index)
    entry = next(e for e in values["cloud"]["embeddings"] if e["id"] == CLOUD_ID)
    if field == "base_url":
        mistral = next(p for p in values["cloud"]["providers"] if p["id"] == "mistral")
        mistral["base_url"] = "https://api.mistral.ai/v2"
    elif field == "provider_id":
        entry["provider_id"] = "openai"
        config.write_api_key("provider:openai", "api.openai.com", SecretStr(SENTINEL))
    else:
        entry[field] = "autre"
    provider = Embeddings()
    session, _ = _restart(session, values, provider)
    rag = card(session)
    assert rag["available"] is False
    assert "a changé depuis la construction de l'index" in rag["reason_text"]
    assert rag["build_index"]["warning"]
    assert of(turn_events(COVERED, session), "rag_search_ended") == []
    assert provider.requests == []


def test_the_question_s_prefix_keeps_the_index(index):  # noqa: ANN001
    session, _, _ = cloud_ready(index, Embeddings())
    session, _ = _restart(session, values_for(index, query_prefix="q: "), Embeddings())
    assert card(session)["available"] is True


def test_a_cloud_choice_removed_from_the_configuration_never_goes_back_to_local(index):  # noqa: ANN001
    session, _, _ = cloud_ready(index, Embeddings())
    values = values_for(index)
    values["cloud"]["embeddings"] = [
        e for e in values["cloud"]["embeddings"] if e["id"] != CLOUD_ID
    ]
    provider = Embeddings()
    session, embedders = _restart(session, values, provider)
    rag = card(session)
    assert rag["available"] is False
    assert rag["reason_text"] == (
        "Recherche indisponible. L'embedding cloud « mistral_embed » que vous aviez choisi n'est "
        "plus déclaré dans la configuration. Choisissez un autre modèle d'embedding sur la page "
        f"Modèles, onglet « Autres modèles ». {KEPT}"
    )
    assert of(turn_events(COVERED, session), "rag_search_ended") == []
    assert embedders.made == [] and provider.requests == []
    local = cards(session)["embedding:fake-embedding"]
    assert (local["state"], local["activable"]) == ("available", True)
    assert local["reason_text"] is None  # no « replaced by »: nothing replaced it

    answer = select(client_for(session), category="embedding", model_id="fake-embedding")
    assert answer.status_code == 200, answer.text
    assert card(session)["available"] is True
    assert len(of(turn_events(COVERED, session), "rag_search_ended")[0]["excerpts"]) == 3
    assert provider.requests == []


def test_stop_ends_the_wait_before_the_question_leaves(index):  # noqa: ANN001
    provider = Embeddings()
    session, _, _ = cloud_ready(index, provider)
    sent, mark = len(provider.requests), get_journal().last_seq()
    source = session._rag_model.source
    source.defaults.min_interval_s = 30.0  # the spacing of a real provider, made long
    assert pace(session._rag_model, CancelToken())  # a call has just left
    session.send(COVERED)
    for _ in range(200):
        if of(get_journal().events_since(mark), "rag_search_started"):
            break
        time.sleep(0.02)
    session.stop()
    session.join()
    events = get_journal().events_since(mark)
    (ended,) = of(events, "rag_search_ended")
    assert (ended["status"], ended["excerpts"]) == ("cancelled", [])
    assert ended["error_text"] == "Recherche arrêtée : la question n'est pas partie."
    assert of(events, "harness_error") == []
    assert ended["duration_ms"] < 10_000
    assert len(provider.requests) == sent
    assert not any("Dernier appel" in n for n in card(session)["index_notes"])


def test_an_index_with_an_hr_excerpt_too_many_is_stale(index):  # noqa: ANN001
    """An index built from every excerpt under the cloud id is not the one the brick serves."""
    session, _, _ = cloud_ready(index, Embeddings())
    content, chunks = corpus_chunks()
    meta = rag_index.read_meta(own_index(CLOUD_ID))
    entry = active_models.embedding_candidates(session.cfg)[CLOUD_ID]
    assert session._rag_index_mismatch(meta, entry, content, "", "fr") == (None, None)
    whole = meta._replace(corpus_sha256=rag_index.corpus_digest(chunks))
    assert session._rag_index_mismatch(whole, entry, content, "", "fr")[0] == "stale"


def test_a_disabled_provider_says_so_and_no_local_model_serves(index):  # noqa: ANN001
    config.save_setting("active_models", {"embedding": CLOUD_ID})
    give_key()
    values = values_for(index)
    next(p for p in values["cloud"]["providers"] if p["id"] == "mistral")["enabled"] = False
    session, embedders = session_for(values, Embeddings())
    rag = card(session)
    assert rag["available"] is False
    assert rag["reason_text"] == (
        "Recherche indisponible. Embedding cloud « mistral_embed » écarté : son fournisseur "
        "« mistral » est désactivé (enabled = false). Choisissez un autre modèle d'embedding sur "
        f"la page Modèles, onglet « Autres modèles ». {KEPT}"
    )
    assert embedders.made == [] and (rag["download"], rag["build_index"]) == (None, None)


# ---------- the workshop, the script ----------


def test_the_workshop_shows_the_entries_greyed_with_the_reason(index):  # noqa: ANN001
    give_key()
    session, _ = session_for(values_for(index), Embeddings())
    client = client_for(session)
    page = client.get("/api/rag_lab").json()
    found = next(s for s in page["catalog"]["stages"] if s["kind"] == "embedding")["options"]
    option = next(o for o in found if o["id"] == CLOUD_ID)
    assert option["available"] is False
    assert option["reason_text"] == "Réservé à la brique RAG dans cette version."


def test_the_users_documents_are_embedded_here_while_the_brick_serves_a_cloud_model(index):  # noqa: ANN001
    """Q2: the workshop's own embedding never borrows the brick's cloud one."""
    provider = Embeddings()
    session, client, embedders = cloud_ready(index, provider)
    before = len(provider.requests)
    text = f"Le coffre de Zorglub est au sous-sol. {COVERED} " * 5
    session.import_user_doc("coffre.txt", base64.b64encode(text.encode()).decode())
    chain = client.get("/api/rag_lab").json()["default_pipeline"]
    chain = rag_lab.Pipeline.model_validate(chain | {"corpus": "user"})
    mark = get_journal().last_seq()
    session.run_rag_lab("Où est le coffre ?", chain)
    session.join()
    ended = of(get_journal().events_since(mark), "rag_lab_stage_ended")
    search = next(e for e in ended if e["kind"] == "vector_search")
    assert search["status"] == "ok" and "Zorglub" in search["items"][0]["text"]
    assert len(provider.requests) == before
    session.close()


def test_the_script_sends_nothing(index, capsys):  # noqa: ANN001
    path = config.repo_root() / "scripts" / "build_rag_index.py"
    spec = importlib.util.spec_from_file_location("build_rag_index_j9", path)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    give_key()
    cfg = cfg_for(index)
    assert script.main(["--model", CLOUD_ID], cfg=cfg) == 2
    assert "is a cloud embedding: this script sends nothing." in capsys.readouterr().err
