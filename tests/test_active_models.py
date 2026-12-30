"""J5 (lot J): the model each category serves the brick (`active_models` of settings.json).

The index is the real one of `rag/` with `FakeEmbedder`; the rerankers are `FakeReranker`.
Files live under the test's data folder; nothing touches the network.
"""

from __future__ import annotations

import threading

import pytest
from fake_embedder import DIMS, FakeEmbedder
from fake_embedder import MODEL_ID as EMB_MODEL_ID
from fake_reranker import MODEL_ID
from starlette.testclient import TestClient
from test_bricks import HEADERS
from test_rag import Embedders, build, place_model, rag_config, rag_session, session_nodes
from test_rag_rerank import (
    URL,
    Rerankers,
    place_reranker,
    rag_card,
    rerank_config,
    session_for,
    turn,
)

from harness_lab import config, greenops
from harness_lab.models import other_models
from harness_lab.models.load_registry import EMBEDDING, RERANKER
from harness_lab.rag import index as rag_index
from harness_lab.rag import lab as rag_lab
from harness_lab.rag.corpus import chunk_corpus, load_rag_content
from harness_lab.session import active_models
from harness_lab.session.diagnostic import DiagnosticSession
from harness_lab.trace.journal import get_journal
from harness_lab.web.app import create_app

SECOND_ID = "second-reranker"
SECOND_FILE = "reranker/second.gguf"
SECOND_SIZE = 700


@pytest.fixture
def index(tmp_path):
    path = tmp_path / "rag_index.sqlite"
    build(path)
    return path


def values_with_second(index, *, second_rss: int | None = None, **reranker) -> dict:
    values = rerank_config(index, **reranker)
    second = {
        "id": SECOND_ID,
        "backend": "llama_cpp",
        "label_text": "Second reranker",
        "license": "MIT",
        "max_tokens": 512,
        "load_path": SECOND_FILE,
        "files": [{"url": URL + "2", "path": SECOND_FILE, "size": SECOND_SIZE}],
    }
    if second_rss is not None:
        second["measured_rss_mb"] = second_rss
    values["rag_lab"] = {"rerankers": [second]}
    return values


def place_second() -> None:
    path = config.models_dir() / SECOND_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\0" * SECOND_SIZE)


def settings() -> dict:
    return config.read_settings()


def write_active(value) -> None:  # noqa: ANN001
    config.save_setting("active_models", value)


def client_for(session) -> TestClient:  # noqa: ANN001
    app = create_app(
        DiagnosticSession(config.load_config(), port=8421),
        port=8421,
        version="test",
        app_session=session,
    )
    return TestClient(app, base_url="http://127.0.0.1:8421")


def select(client, category="reranking", model_id=SECOND_ID):  # noqa: ANN001, ANN201
    return client.post(
        "/api/intentions/select_other_model",
        json={"category": category, "id": model_id},
        headers=HEADERS,
    )


def cards(session) -> dict:  # noqa: ANN001
    return {m["key"]: m for m in session.other_models_view()["models"]}


# ---------- reading active_models ----------


def test_active_models_is_read_tolerantly_at_each_call():
    cfg = config.Config(values={})
    assert cfg.active_models == {}
    write_active("nonsense")
    assert cfg.active_models == {}
    write_active(
        {
            "reranking": "a",
            "decision": 3,
            "embedding": "",
            "compression": "rules",
            "guardrail_injection": "g",
            "unknown": "y",
        }
    )
    assert cfg.active_models == {
        "reranking": "a",
        "compression": "rules",
        "guardrail_injection": "g",
    }
    write_active({"reranking": "b"})
    assert cfg.active_models == {"reranking": "b"}


def test_the_order_is_active_models_then_the_toml(index):
    cfg = config.Config(values=values_with_second(index))
    toml = active_models.resolve_reranker(cfg)
    assert (toml.active.id, toml.declared.id, toml.stale) == (MODEL_ID, MODEL_ID, None)
    write_active({"reranking": SECOND_ID})
    chosen = active_models.resolve_reranker(cfg)
    assert (chosen.active.id, chosen.declared.id, chosen.stale) == (SECOND_ID, MODEL_ID, None)
    write_active({"reranking": MODEL_ID})
    assert active_models.resolve_reranker(cfg).active.id == MODEL_ID


def test_an_id_no_longer_declared_falls_back_to_the_toml_with_a_warning(index):
    write_active({"reranking": "removed-id"})
    place_model()
    place_reranker()
    session, rerankers = session_for(values_with_second(index))
    assert session._rerank_model.id == MODEL_ID and session._rerank_stale == "removed-id"
    card = cards(session)[f"reranking:{MODEL_ID}"]
    assert card["state"] == "active"
    assert card["reason_text"] == (
        "Le modèle choisi (removed-id) n'existe plus : le modèle déclaré dans la configuration"
        " sert à sa place."
    )
    assert [r.model_id for r in rerankers.made] == [MODEL_ID]
    assert settings()["active_models"] == {"reranking": "removed-id"}  # kept, not erased
    session.close()


# ---------- the registry ----------


def test_the_registry_marks_the_active_card_and_offers_the_others(index):
    place_model()
    place_reranker()
    place_second()
    session, _ = session_for(values_with_second(index))
    found = cards(session)
    first, second = found[f"reranking:{MODEL_ID}"], found[f"reranking:{SECOND_ID}"]
    assert (first["state"], first["activable"]) == ("active", False)
    assert (second["state"], second["activable"]) == ("available", True)
    assert [u["where"] for u in second["used_by"]] == ["rag_lab"]
    session.close()


def test_a_model_missing_from_the_disk_is_not_activable(index):
    place_model()
    place_reranker()
    session, _ = session_for(values_with_second(index))
    second = cards(session)[f"reranking:{SECOND_ID}"]
    assert (second["state"], second["activable"]) == ("to_download", False)
    session.close()


def test_the_decision_cards_say_nothing_serves_them_and_are_not_activable():
    registry = other_models.other_models(
        config.load_config(), "fr", openrouter_key=True, decision_installed=True
    )
    decision = [m for m in registry["models"] if m["category"] == "decision"]
    assert len(decision) == 2
    for card in decision:
        assert card["activable"] is False
        if card["state"] == "available":
            assert card["reason_text"] == (
                "Aucun tour du Harnais ne passe par un modèle de décision pour l'instant."
            )
    assert any(card["state"] == "available" for card in decision)


# ---------- the intention ----------


def test_making_a_reranker_active_writes_the_setting_and_serves_the_next_turn(index):
    place_model()
    place_reranker()
    place_second()
    session, rerankers = session_for(values_with_second(index))
    client = client_for(session)
    assert [r.model_id for r in rerankers.made] == [MODEL_ID]

    answer = select(client)
    assert answer.status_code == 200
    assert answer.json() == {
        "category": "reranking",
        "id": SECOND_ID,
        "active": True,
        "message_text": "Second reranker sert désormais le reranking de la brique.",
    }
    session.join()
    session.join()
    assert settings()["active_models"] == {"reranking": SECOND_ID}
    turn(session)
    assert [r.model_id for r in rerankers.made] == [MODEL_ID, SECOND_ID]
    assert rerankers.made[0].closed is True and rerankers.made[1].closed is False
    found = cards(session)
    assert found[f"reranking:{SECOND_ID}"]["state"] == "active"
    assert found[f"reranking:{MODEL_ID}"]["state"] == "available"
    assert found[f"reranking:{MODEL_ID}"]["activable"] is True
    assert rag_card(session)["rerank"]["available"] is True
    session.close()


def test_the_choice_keeps_the_other_keys_of_active_models(index):
    place_model()
    place_reranker()
    place_second()
    write_active({"embedding": "kept-by-merge"})
    session, _ = session_for(values_with_second(index))
    assert select(client_for(session)).status_code == 200
    assert settings()["active_models"] == {"embedding": "kept-by-merge", "reranking": SECOND_ID}
    session.close()


def test_choosing_the_toml_model_again_writes_its_id_and_clears_a_stale_one(index):
    place_model()
    place_reranker()
    place_second()
    write_active({"reranking": "removed-id"})
    session, rerankers = session_for(values_with_second(index))
    client = client_for(session)
    assert select(client, model_id=MODEL_ID).status_code == 200
    assert settings()["active_models"] == {"reranking": MODEL_ID}
    assert session._rerank_stale is None and len(rerankers.made) == 1  # nothing reloaded
    assert cards(session)[f"reranking:{MODEL_ID}"]["reason_text"] is None
    again = select(client, model_id=MODEL_ID)
    assert again.status_code == 200
    assert again.json()["message_text"] == "Faux reranker est déjà le modèle actif."
    session.close()


def test_a_model_absent_from_the_disk_is_refused_and_nothing_is_written(index):
    place_model()
    place_reranker()
    session, rerankers = session_for(values_with_second(index))
    answer = select(client_for(session))
    assert answer.status_code == 409
    assert answer.json()["detail"].startswith(
        "Second reranker n'est pas sur le disque (second.gguf"
    )
    assert "active_models" not in settings()
    assert session._rerank_model.id == MODEL_ID and len(rerankers.made) == 1
    session.close()


def test_a_budget_refusal_is_in_figures_keeps_the_old_reranker_and_writes_nothing(index):
    place_model()
    place_reranker()
    place_second()
    values = values_with_second(index, second_rss=900, measured_rss_mb=100)
    rss = (4096 - 400) * 1024 * 1024  # the first fits (100 Mo), the second does not (900 Mo)
    session, rerankers = session_for(values, rss=rss)
    assert session._load_registry.holder(RERANKER) == "Faux reranker"
    answer = select(client_for(session))
    assert answer.status_code == 409
    detail = answer.json()["detail"]
    assert "Second reranker" in detail and detail.endswith("Faux reranker reste actif.")
    assert "active_models" not in settings()
    assert session._rerank_model.id == MODEL_ID
    assert session._load_registry.holder(RERANKER) == "Faux reranker"
    assert len(rerankers.made) == 1 and rerankers.made[0].closed is False
    session.close()


def test_the_intention_is_refused_outside_idle(index):
    place_model()
    place_reranker()
    place_second()
    session, _ = session_for(values_with_second(index))
    session.state = "turn"
    try:
        answer = select(client_for(session))
    finally:
        session.state = "idle"
    assert answer.status_code == 409
    assert "active_models" not in settings()
    session.close()


def test_an_unknown_id_or_category_is_refused(index):
    place_model()
    place_reranker()
    session, _ = session_for(values_with_second(index))
    client = client_for(session)
    assert select(client, model_id="nope").status_code == 422
    assert select(client, category="embedding").status_code == 422
    assert select(client, model_id="").status_code == 422
    session.close()


def test_the_decision_category_is_accepted_by_the_contract_but_refused_with_its_reason(index):
    place_model()
    place_reranker()
    session, _ = session_for(values_with_second(index))
    answer = select(client_for(session), category="decision", model_id="whatever")
    assert answer.status_code == 409
    assert answer.json()["detail"] == (
        "Aucun tour du Harnais ne passe par un modèle de décision pour l'instant."
    )
    assert "active_models" not in settings()
    session.close()


def test_an_unwritable_settings_file_keeps_the_choice_for_the_session_and_its_card(index):
    place_model()
    place_reranker()
    place_second()
    session, rerankers = session_for(values_with_second(index))
    config.settings_path().write_text("{not json", encoding="utf-8")  # a real refusal to write
    answer = select(client_for(session))
    assert answer.status_code == 200
    assert answer.json()["message_text"] == (
        "Second reranker sert pour cette séance, mais le choix n'a pas pu être enregistré dans"
        " settings.json."
    )
    session.join()
    session.join()
    assert config.settings_path().read_text(encoding="utf-8") == "{not json"  # left as it was
    found = cards(session)  # the cards say what the session serves, not the file
    assert found[f"reranking:{SECOND_ID}"]["state"] == "active"
    assert found[f"reranking:{MODEL_ID}"]["state"] == "available"
    assert found[f"reranking:{MODEL_ID}"]["activable"] is True
    session._load_rag()  # a reload of the brick keeps the unsaved choice
    assert session._rerank_model.id == SECOND_ID
    turn(session)
    assert [r.model_id for r in rerankers.made] == [MODEL_ID, SECOND_ID]
    session.close()


def test_a_new_reranker_that_fails_to_load_brings_the_old_one_back_in_writing(index):
    place_model()
    place_reranker()
    place_second()
    values = values_with_second(index)
    values["rag_lab"]["rerankers"][0]["files"][0]["sha256"] = "0" * 64  # a damaged file
    session, rerankers = session_for(values)
    mark = get_journal().last_seq()
    assert select(client_for(session)).status_code == 200
    session.join()
    session.join()
    assert session._rerank_model.id == MODEL_ID
    assert settings()["active_models"] == {"reranking": MODEL_ID}
    assert [r.model_id for r in rerankers.made] == [MODEL_ID, MODEL_ID]
    assert rerankers.made[0].closed is True and rerankers.made[1].closed is False
    errors = [e for e in get_journal().events_since(mark) if e.kind == "harness_error"]
    reverted = [e.payload for e in errors if "rag.reranker" == e.component][-1]
    assert reverted["message_text"] == "Second reranker n'a pas pu être chargé."
    assert reverted["effect_text"] == (
        "Le choix est annulé : Faux reranker sert de nouveau le reranking de la brique."
    )
    assert "sha256" in reverted["cause"]
    assert cards(session)[f"reranking:{MODEL_ID}"]["state"] == "active"
    assert rag_card(session)["rerank"]["available"] is True
    session.close()


def test_a_load_in_flight_of_the_old_reranker_is_not_kept_after_the_swap(index):
    place_model()
    place_reranker()
    place_second()
    gate = threading.Event()
    rerankers = Rerankers(gate=gate)
    session, _ = session_for(values_with_second(index), rerank=False, rerankers=rerankers)
    session.set_rag_rerank(True)  # the old one loads on the worker, held by the gate
    assert session.state == "idle"
    assert select(client_for(session)).status_code == 200
    gate.set()
    session.join()
    session.join()
    assert [r.model_id for r in rerankers.made] == [MODEL_ID, SECOND_ID]
    assert rerankers.made[0].closed is True
    assert session._reranker is rerankers.made[1]
    assert session._load_registry.holder(RERANKER) == "Second reranker"
    session.close()


def test_with_no_reranker_loaded_a_budget_refusal_comes_from_the_click_and_writes_nothing(index):
    place_model()
    place_reranker()
    place_second()
    values = values_with_second(index, second_rss=900, measured_rss_mb=100)
    rss = (4096 - 400) * 1024 * 1024  # an addition of 900 Mo does not fit
    session, rerankers = session_for(values, rss=rss, rerank=False)
    answer = select(client_for(session))
    assert answer.status_code == 409
    detail = answer.json()["detail"]
    assert "Second reranker" in detail and "Mémoire insuffisante" in detail
    assert detail.endswith("Faux reranker reste actif.")
    assert "active_models" not in settings()
    assert session._rerank_model.id == MODEL_ID
    assert rerankers.made == []
    session.close()


def test_with_no_reranker_declared_a_budget_refusal_is_a_whole_sentence(index):
    # Z2: no `[rag.reranker]`, no choice yet: the candidate only lives in `[[rag_lab.rerankers]]`.
    place_model()
    place_second()
    values = values_with_second(index, second_rss=900)
    del values["rag"]["reranker"]
    rss = (4096 - 400) * 1024 * 1024
    session, rerankers = session_for(values, rss=rss, rerank=False)
    assert session._rerank_model is None
    answer = select(client_for(session))
    assert answer.status_code == 409
    detail = answer.json()["detail"]
    assert "Second reranker" in detail and "Mémoire insuffisante" in detail
    assert detail.endswith(" Rien n'a changé.")
    assert "reste actif" not in detail and "  " not in detail
    assert "active_models" not in settings()
    assert session._rerank_model is None
    assert rerankers.made == []
    session.close()


def test_with_reranking_off_the_choice_is_written_without_loading(index):
    place_model()
    place_reranker()
    place_second()
    session, rerankers = session_for(values_with_second(index), rerank=False)
    assert rerankers.made == []
    assert select(client_for(session)).status_code == 200
    session.join()
    assert settings()["active_models"] == {"reranking": SECOND_ID}
    assert rerankers.made == []
    session.close()


# ---------- the workshop does not change (D1 A) ----------


def test_the_workshop_keeps_the_toml_reranker_whichever_model_the_brick_serves(index):
    place_model()
    place_reranker()
    place_second()
    session, _ = session_for(values_with_second(index))
    assert select(client_for(session)).status_code == 200
    session.join()
    session.join()
    assert session._rerank_model.id == SECOND_ID
    assert session._declared_rerank_model.id == MODEL_ID
    assert session._declared_rerank_offers() == (None, None)
    session.close()


def test_the_workshop_offers_the_toml_model_download_not_the_active_one(index):
    place_model()
    place_second()  # the toml's own file is missing, the active one is there
    write_active({"reranking": SECOND_ID})
    session, _ = session_for(values_with_second(index), rerank=False)
    assert session._rerank_model.id == SECOND_ID
    note, download = session._declared_rerank_offers()
    assert "Faux reranker" in note
    assert download["target"] == "rag_reranker"
    assert session._rerank_card()["download"] is None  # the brick's active model is on the disk
    session.close()


# ---------- J6: the brick's embedding ----------

EMB_ID = "second-embedding"
EMB_FILE = "embedding/second.gguf"
EMB_SIZE = 900
WIDE_ID = "wide-embedding"
WIDE_FILE = "embedding/wide.gguf"
CORPUS_CHUNKS = 73  # the French corpus cut at 700 characters (the shipped index says 73 too)


def embedding_values(index, *, ms: int | None = None, wide_ms: int | None = None, **extra):
    """`[rag]` of test_rag (the fake model, 64 dimensions) and two workshop embeddings: one of
    the same dimensions, one of 1024."""
    values = rag_config(index, **extra)

    def entry(model_id, label, path, dims, rate):
        model = {
            "id": model_id,
            "backend": "llama_cpp",
            "label_text": label,
            "license": "MIT",
            "dims": dims,
            "max_tokens": 512,
            "load_path": path,
            "files": [{"url": URL + model_id, "path": path, "size": EMB_SIZE}],
        }
        if rate is not None:
            model["measured_ms_per_chunk"] = rate
        return model

    values["rag_lab"] = {
        "embeddings": [
            entry(EMB_ID, "Second embedding", EMB_FILE, DIMS, ms),
            entry(WIDE_ID, "Large embedding", WIDE_FILE, 1024, wide_ms),
        ]
    }
    return values


def place_embedding(path: str = EMB_FILE) -> None:
    target = config.models_dir() / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"\0" * EMB_SIZE)


def own_index(model_id: str = EMB_ID, lang: str = "fr"):
    suffix = "" if lang == "fr" else f".{lang}"
    return config.data_dir() / "rag" / f"rag_index.{model_id}{suffix}.sqlite"


def wait_build(session) -> None:  # noqa: ANN001
    """The build's own thread ended (its last reads come after `idle`), then the worker."""
    for thread in threading.enumerate():
        if thread.name == "harness-lab-index-build":
            thread.join(timeout=10)
    session.join()
    session.join()


def test_the_embedding_order_is_active_models_then_the_toml(index):
    cfg = config.Config(values=embedding_values(index))
    toml = active_models.resolve_embedding(cfg)
    assert (toml.active.id, toml.declared.id, toml.stale) == (EMB_MODEL_ID, EMB_MODEL_ID, None)
    write_active({"embedding": EMB_ID})
    chosen = active_models.resolve_embedding(cfg)
    assert (chosen.active.id, chosen.declared.id, chosen.stale) == (EMB_ID, EMB_MODEL_ID, None)
    write_active({"embedding": "removed-id"})
    stale = active_models.resolve_embedding(cfg)
    assert (stale.active.id, stale.stale) == (EMB_MODEL_ID, "removed-id")
    assert active_models.resolve_embedding(cfg, {"embedding": WIDE_ID}).active.id == WIDE_ID
    assert list(active_models.embedding_candidates(cfg)) == [EMB_MODEL_ID, EMB_ID, WIDE_ID]


def test_each_model_but_the_toml_one_has_its_index_in_the_data_folder(index):
    cfg = config.Config(values=embedding_values(index))
    assert active_models.index_path(cfg, EMB_MODEL_ID, "fr") == index
    assert active_models.index_path(cfg, EMB_MODEL_ID, "de") == index.with_name(
        "rag_index.de.sqlite"
    )
    assert active_models.index_path(cfg, EMB_ID, "fr") == own_index()
    assert active_models.index_path(cfg, EMB_ID, "en") == own_index(lang="en")
    # An id that is not a file name as it is gets a short digest: two ids, two files.
    assert active_models.index_path(cfg, "a/b:c", "fr").name == "rag_index.a_b_c-3b07f80c.sqlite"
    assert active_models.index_path(cfg, "a:b", "fr").name == "rag_index.a_b-6783a31e.sqlite"
    assert active_models.index_path(cfg, "a_b", "fr").name == "rag_index.a_b.sqlite"


def test_making_an_embedding_active_makes_the_brick_unavailable_until_the_rebuild(index):
    place_model()
    place_embedding()
    session, embedders = rag_session(embedding_values(index))
    assert rag_card(session)["available"] is True and len(embedders.made) == 1
    before = index.read_bytes()

    answer = select(client_for(session), category="embedding", model_id=EMB_ID)

    assert answer.status_code == 200
    assert answer.json() == {
        "category": "embedding",
        "id": EMB_ID,
        "active": True,
        "message_text": "Second embedding est désormais l'embedding de la brique RAG. "
        "Reconstruisez l'index pour la rendre disponible.",
    }
    assert settings()["active_models"] == {"embedding": EMB_ID}
    assert embedders.made[0].closed is True  # the old one released, nothing loaded
    assert session._load_registry.holder(EMBEDDING) is None
    rag = rag_card(session)
    assert rag["available"] is False
    assert rag["reason_text"].startswith(
        "Indisponible : l'index a été construit avec le modèle d'embedding « fake-embedding »"
    )
    assert "alors que la brique RAG utilise « second-embedding »" in rag["reason_text"]
    assert rag["build_index"] == {"label_text": "Construire l'index"}
    found = cards(session)
    assert found[f"embedding:{EMB_ID}"]["state"] == "active"
    assert found[f"embedding:{EMB_ID}"]["rebuild_index"] is True
    toml = found[f"embedding:{EMB_MODEL_ID}"]
    assert (toml["state"], toml["activable"]) == ("available", True)
    assert toml["consequence_text"] == (
        "L'index de ce modèle est déjà construit : la brique RAG reste disponible, rien à "
        "reconstruire."
    )
    assert index.read_bytes() == before  # the shipped index, never written
    session.close()


def test_after_the_rebuild_the_search_goes_through_the_new_model_and_its_own_index(index):
    place_model()
    place_embedding()
    session, embedders = rag_session(embedding_values(index))
    before = index.read_bytes()
    assert select(client_for(session), category="embedding", model_id=EMB_ID).status_code == 200

    session.build_rag_index()
    wait_build(session)

    meta = rag_index.read_meta(own_index())
    assert (meta.embedding_model_id, meta.chunks) == (EMB_ID, CORPUS_CHUNKS)
    assert index.read_bytes() == before
    rag = rag_card(session)
    assert rag["available"] is True and rag["build_index"] is None, rag["reason_text"]
    assert cards(session)[f"embedding:{EMB_ID}"]["rebuild_index"] is False
    events = turn(session)
    started = next(e for e in events if e.kind == "rag_search_started")
    ended = next(e for e in events if e.kind == "rag_search_ended")
    assert started.component == "rag.retriever" and ended.payload["status"] == "ok"
    assert embedders.made[-1].model_id == EMB_ID and embedders.made[-1].queries
    nodes = {n["id"]: n for n in session_nodes()}
    assert nodes["rag.retriever"]["detail_text"] == f"Modèle d'embedding {EMB_ID}, processus local"
    assert "rag_index.second-embedding.sqlite" in nodes["file.rag_index"]["detail_text"]
    # The duration measured at this build is what the next estimate reads (another language).
    measured = active_models.ms_per_chunk(
        session.cfg, active_models.embedding_candidates(session.cfg)[EMB_ID], "en"
    )
    assert measured is not None and measured[1] == "measured"
    session.close()


def test_a_load_in_flight_of_the_old_embedding_is_not_kept_after_the_swap(index):
    place_model()
    place_embedding()
    own_index().parent.mkdir(parents=True, exist_ok=True)
    build(own_index(), model_id=EMB_ID)  # the new one's index fits: it loads after the swap
    gate = threading.Event()
    embedders = Embedders(gate=gate)
    session, _ = rag_session(embedding_values(index), embedders=embedders, bricks=())
    session.set_brick("rag", True)  # the old one loads on the worker, held by the gate
    assert session.state == "idle"
    assert select(client_for(session), category="embedding", model_id=EMB_ID).status_code == 200
    gate.set()
    session.join()
    session.join()
    assert [e.model_id for e in embedders.made] == [EMB_MODEL_ID, EMB_ID]
    assert embedders.made[0].closed is True
    assert session._embedder is embedders.made[1]
    assert session._load_registry.holder(EMBEDDING) == "Second embedding"
    assert rag_card(session)["available"] is True
    turn(session)
    assert embedders.made[1].queries and not embedders.made[0].queries
    session.close()


def test_making_the_toml_model_active_again_needs_no_rebuild(index):
    place_model()
    place_embedding()
    session, embedders = rag_session(embedding_values(index))
    client = client_for(session)
    assert select(client, category="embedding", model_id=EMB_ID).status_code == 200

    back = select(client, category="embedding", model_id=EMB_MODEL_ID)

    assert back.json()["message_text"] == (
        "Faux embedding est désormais l'embedding de la brique RAG ; son index est déjà construit."
    )
    assert settings()["active_models"] == {"embedding": EMB_MODEL_ID}
    rag = rag_card(session)
    assert rag["available"] is True and rag["build_index"] is None
    assert [e.model_id for e in embedders.made] == [EMB_MODEL_ID, EMB_MODEL_ID]
    session.close()


def test_the_consequence_gives_the_dimensions_and_a_duration_in_figures(index):
    place_model()
    place_embedding()
    place_embedding(WIDE_FILE)
    session, _ = rag_session(embedding_values(index, ms=550, wide_ms=2000))
    assert len(chunk_corpus(load_rag_content(), 700)) == CORPUS_CHUNKS
    found = cards(session)
    assert found[f"embedding:{EMB_ID}"]["consequence_text"] == (
        "La brique RAG sera indisponible jusqu'à la reconstruction de l'index. "
        "Dimensions des vecteurs : 64, inchangées. "
        "Reconstruction estimée : environ 40 s (73 extraits du corpus de la langue en cours "
        "× 0,55 s, durée déclarée dans la configuration)."
    )
    assert found[f"embedding:{WIDE_ID}"]["consequence_text"] == (
        "La brique RAG sera indisponible jusqu'à la reconstruction de l'index. "
        "Dimensions des vecteurs : 64 → 1024. "
        "Reconstruction estimée : environ 2 min (73 extraits du corpus de la langue en cours "
        "× 2,00 s, durée déclarée dans la configuration)."
    )
    assert found[f"embedding:{EMB_MODEL_ID}"]["consequence_text"] is None  # the active one
    session.close()


def test_without_measure_nor_declaration_the_duration_is_said_unknown(index):
    place_model()
    place_embedding()
    session, _ = rag_session(embedding_values(index))
    assert cards(session)[f"embedding:{EMB_ID}"]["consequence_text"] == (
        "La brique RAG sera indisponible jusqu'à la reconstruction de l'index. "
        "Dimensions des vecteurs : 64, inchangées. "
        "73 extraits du corpus de la langue en cours à indexer ; durée inconnue : ce modèle "
        "n'a jamais construit l'index de la brique sur ce poste."
    )
    session.close()


def test_a_measured_duration_comes_before_the_declared_one(index):
    place_model()
    place_embedding()
    cfg = config.Config(values=embedding_values(index, ms=550))
    model = active_models.embedding_candidates(cfg)[EMB_ID]
    assert active_models.ms_per_chunk(cfg, model, "fr") == (550.0, "declared")
    built = rag_index.build_index(
        load_rag_content(), FakeEmbedder(model_id=EMB_ID), own_index(), chunk_max_chars=700
    )
    rag_lab.write_build_cost(
        rag_lab.brick_costs_path(own_index()),
        "embedding",
        greenops.StageCost("build", "embedding", 1000, 14600.0, 0.0, None),
    )
    assert active_models.ms_per_chunk(cfg, model, "fr") == (14600.0 / built.chunks, "measured")
    assert active_models.ms_per_chunk(cfg, model, "de") == (14600.0 / built.chunks, "measured")


def test_the_fastembed_card_and_an_unknown_embedding_are_refused(index):
    place_model()
    session, _ = rag_session(embedding_values(index))
    client = client_for(session)
    assert select(client, category="embedding", model_id="fastembed").status_code == 422
    assert select(client, category="embedding", model_id="nope").status_code == 422
    assert "active_models" not in settings()
    session.close()


def test_with_rag_embedding_invalid_a_known_id_is_refused_with_the_reason(index):
    place_model()
    place_embedding()
    session, _ = rag_session(embedding_values(index, dims=0))  # `[rag.embedding]` invalid
    before = index.read_bytes()
    answer = select(client_for(session), category="embedding", model_id=EMB_ID)
    assert answer.status_code == 409
    assert answer.json()["detail"].startswith("La section [rag.embedding] est invalide")
    assert "active_models" not in settings()
    assert session._rag_model is None and index.read_bytes() == before
    # Never the shipped index for another model, whatever the declaration.
    cfg = config.Config(values=embedding_values(index, dims=0))
    assert active_models.index_path(cfg, EMB_ID, "fr") == own_index()
    session.close()


def test_an_embedding_absent_from_the_disk_or_outside_idle_is_refused(index):
    place_model()
    session, embedders = rag_session(embedding_values(index))
    client = client_for(session)
    absent = select(client, category="embedding", model_id=EMB_ID)
    assert absent.status_code == 409
    assert absent.json()["detail"].startswith(
        "Second embedding n'est pas sur le disque (second.gguf"
    )
    place_embedding()
    session.state = "turn"
    try:
        busy = select(client, category="embedding", model_id=EMB_ID)
    finally:
        session.state = "idle"
    assert busy.status_code == 409
    assert "active_models" not in settings()
    assert session._rag_model.id == EMB_MODEL_ID and embedders.made[0].closed is False
    session.close()


def test_an_embedding_budget_refusal_is_in_figures_and_keeps_the_old_one(index):
    place_model()
    place_embedding()
    values = embedding_values(index, measured_rss_mb=100)
    values["rag_lab"]["embeddings"][0]["measured_rss_mb"] = 900
    rss = (4096 - 400) * 1024 * 1024  # the first fits (100 Mo), the second does not (900 Mo)
    session, embedders = rag_session(values, rss=rss)
    assert session._load_registry.holder(EMBEDDING) == "Faux embedding"
    answer = select(client_for(session), category="embedding", model_id=EMB_ID)
    assert answer.status_code == 409
    detail = answer.json()["detail"]
    assert "Second embedding" in detail and detail.endswith("Faux embedding reste actif.")
    assert "active_models" not in settings()
    assert session._rag_model.id == EMB_MODEL_ID
    assert embedders.made[0].closed is False and rag_card(session)["available"] is True
    session.close()


def test_an_embedding_budget_refusal_also_comes_when_no_embedder_is_loaded(index):
    place_model()
    place_embedding()
    values = embedding_values(index, measured_rss_mb=100)
    values["rag_lab"]["embeddings"][0]["measured_rss_mb"] = 900
    rss = (4096 - 400) * 1024 * 1024
    session, _ = rag_session(values, rss=rss)
    session._load_registry.release(EMBEDDING)  # nothing loaded in the slot: an addition
    answer = select(client_for(session), category="embedding", model_id=EMB_ID)
    assert answer.status_code == 409
    assert "Second embedding" in answer.json()["detail"]
    assert "active_models" not in settings()
    assert session._rag_model.id == EMB_MODEL_ID
    session.close()


def test_a_stopped_rebuild_keeps_the_new_model_and_says_the_old_one_can_come_back(index):
    place_model()
    place_embedding()
    session, embedders = rag_session(embedding_values(index))
    assert select(client_for(session), category="embedding", model_id=EMB_ID).status_code == 200
    gate = threading.Event()
    embedders.gate = gate
    mark = get_journal().last_seq()
    session.build_rag_index()
    assert session.stop() is True
    gate.set()
    wait_build(session)

    error = [e for e in get_journal().events_since(mark) if e.kind == "harness_error"][0]
    assert error.payload["message_text"] == "Construction de l'index RAG arrêtée."
    assert error.payload["effect_text"].endswith(
        "Faux embedding peut redevenir actif sans reconstruction : son index est gardé."
    )
    assert (
        not own_index().exists() and not own_index().with_name(own_index().name + ".tmp").exists()
    )
    assert session._rag_model.id == EMB_ID  # no automatic return
    assert settings()["active_models"] == {"embedding": EMB_ID}
    assert rag_card(session)["available"] is False
    session.close()


def test_a_damaged_file_fails_the_rebuild_before_any_excerpt_and_keeps_the_old_index(index):
    place_model()
    place_embedding()
    values = embedding_values(index)
    values["rag_lab"]["embeddings"][0]["files"][0]["sha256"] = "0" * 64
    session, embedders = rag_session(values)
    assert select(client_for(session), category="embedding", model_id=EMB_ID).status_code == 200
    first = rag_index.build_index(
        load_rag_content(), FakeEmbedder(model_id=EMB_ID), own_index(), chunk_max_chars=650
    )
    mark = get_journal().last_seq()
    session.build_rag_index()
    wait_build(session)

    error = [e for e in get_journal().events_since(mark) if e.kind == "harness_error"][0]
    assert error.payload["message_text"] == "L'index RAG n'a pas pu être construit."
    assert "n'est pas le modèle déclaré" in error.payload["cause"]
    assert "[rag_lab.embeddings]" in error.payload["cause"]
    assert [e.model_id for e in embedders.made] == [EMB_MODEL_ID]  # never loaded
    assert rag_index.read_meta(own_index()) == first  # the old index, as it was
    assert session._rag_model.id == EMB_ID
    session.close()


def test_the_workshop_keeps_the_toml_embedding_and_its_shipped_index(index):
    place_model()
    place_embedding()
    write_active({"embedding": EMB_ID})
    session, _ = rag_session(embedding_values(index))
    assert session._rag_model.id == EMB_ID
    assert session._declared_rag_model.id == EMB_MODEL_ID
    assert session._rag_lab_identity("declared")["id"] == EMB_MODEL_ID
    assert session._rag_mcp_index_error() is None  # the shipped index fits the toml's model
    assert session._declared_rag_download() is None  # the toml's file is there
    assert rag_card(session)["available"] is False  # the brick waits for its own index
    session.close()


def test_the_workshop_offers_the_toml_embedding_download_not_the_active_one(index):
    place_embedding()  # the toml's own file is missing, the active one is there
    write_active({"embedding": EMB_ID})
    session, _ = rag_session(embedding_values(index))
    offer = session._declared_rag_download()
    assert offer is not None and offer["target"] == "rag_embedding"
    assert offer["label_text"].startswith("Télécharger")
    assert rag_card(session)["download"] is None  # the brick's active model is on the disk
    session.close()


def test_the_script_builds_the_active_embeddings_own_index(index, tmp_path, capsys, monkeypatch):
    import importlib.util

    place_model()
    place_embedding()
    # `[[rag_lab.embeddings]]` is read from harness-lab.toml only: the script is given the
    # test's configuration as the session is.
    cfg = config.Config(values=embedding_values(index))
    path = config.repo_root() / "scripts" / "build_rag_index.py"
    spec = importlib.util.spec_from_file_location("build_rag_index_j6", path)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    before = index.read_bytes()

    def factory(model, file):  # noqa: ANN001, ARG001
        return FakeEmbedder(model_id=model.id)

    write_active({"embedding": EMB_ID})
    assert script.main([], embedder_factory=factory, cfg=cfg) == 0
    assert rag_index.read_meta(own_index()).embedding_model_id == EMB_ID
    assert index.read_bytes() == before
    assert script.main(["--model", EMB_MODEL_ID], embedder_factory=factory, cfg=cfg) == 0
    assert rag_index.read_meta(index).embedding_model_id == EMB_MODEL_ID
    out = capsys.readouterr().out
    assert "Index written" in out and "is the id of a declared embedding" not in out
    # A file named as a declared id: the id wins, and the script says so.
    monkeypatch.chdir(tmp_path)
    (tmp_path / EMB_MODEL_ID).write_bytes(b"\0")
    assert script.main(["--model", EMB_MODEL_ID], embedder_factory=factory, cfg=cfg) == 0
    assert (
        f"\u201c{EMB_MODEL_ID}\u201d is the id of a declared embedding: that model is used, not "
        "the file of the same name. For the file, pass its path starting with ./"
    ) in capsys.readouterr().out
