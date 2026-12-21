"""J5 (lot J): the model each category serves the brick (`active_models` of settings.json).

The index is the real one of `rag/` with `FakeEmbedder`; the rerankers are `FakeReranker`.
Files live under the test's data folder; nothing touches the network.
"""

from __future__ import annotations

import threading

import pytest
from fake_reranker import MODEL_ID
from starlette.testclient import TestClient
from test_bricks import HEADERS
from test_rag import build, place_model
from test_rag_rerank import (
    URL,
    Rerankers,
    place_reranker,
    rag_card,
    rerank_config,
    session_for,
    turn,
)

from harness_lab import config
from harness_lab.models import other_models
from harness_lab.models.load_registry import RERANKER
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
            "guardrail_injection": "x",
            "unknown": "y",
        }
    )
    assert cfg.active_models == {"reranking": "a", "compression": "rules"}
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


def test_with_reranking_off_a_budget_refusal_comes_in_writing_at_the_next_load(index):
    place_model()
    place_reranker()
    place_second()
    values = values_with_second(index, second_rss=900, measured_rss_mb=100)
    rss = (4096 - 400) * 1024 * 1024
    session, rerankers = session_for(values, rss=rss, rerank=False)
    assert select(client_for(session)).status_code == 200  # nothing loaded: nothing to keep
    mark = get_journal().last_seq()
    session.set_rag_rerank(True)
    session.join()
    session.join()
    option = rag_card(session)["rerank"]
    assert option["available"] is False
    assert "Second reranker" in option["reason_text"]
    assert "Mémoire insuffisante" in option["reason_text"]
    errors = [e for e in get_journal().events_since(mark) if e.kind == "harness_error"]
    assert [e.component for e in errors] == ["rag.reranker"]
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
