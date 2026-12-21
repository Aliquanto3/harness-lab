"""J16 (lot J, AM-12d): the « Comparer » view of the Compression card.

The compressors are J14's doubles: `FakeCompressor` for the rules, `ProbEngine` (known
probabilities) for the surprise, the fake engine's scripted output or `test_cloud.Provider` for
the summary. No model is loaded, nothing leaves the machine.
"""

from __future__ import annotations

import pytest
from fake_engine import FakeEngine
from pydantic import SecretStr
from starlette.testclient import TestClient
from test_active_models import client_for
from test_bricks import HEADERS
from test_cloud import SENTINEL, Provider, delta, sse
from test_compression import ERROR_LINE, Compressors, card
from test_compression_variants import ProbEngine, local_session, prob_engine
from test_tools import QWEN, call
from test_turn import _run

from harness_lab import config
from harness_lab.compression.port import load_compression_content
from harness_lab.compression.surprisal import SurprisalCompressor
from harness_lab.session import compression_choice
from harness_lab.session.app_session import AppSession, SendRefused

EXAMPLE = load_compression_content().compare_example_text.strip()
SUMMARY = "Disque plein (code 507) : la sauvegarde s'est arrêtée."


def plain(text: str) -> str:
    return text.replace("\u202f", " ").replace("\xa0", " ")


def rows(column: dict) -> dict[str, str]:
    return {r["label_text"]: plain(r["value_text"]) for r in column["rows"]}


def by_id(answer: dict) -> dict[str, dict]:
    return {c["id"]: c for c in answer["columns"]}


def cloud_session(provider: Provider) -> tuple[AppSession, config.CloudModel]:
    cfg = config.load_config()
    entry = cfg.cloud_model("groq")
    config.write_api_key(entry.id, entry.host, SecretStr(SENTINEL))
    session = AppSession(cfg, cloud_factory=provider.factory, compressor_factory=Compressors())
    session.boot_cloud(entry).result()
    session.set_brick("compression", True)
    session.join()
    return session, entry


def test_the_example_text_is_long_enough_to_be_compressed_in_three_languages():
    for lang in ("fr", "en", "de"):
        text = load_compression_content(lang).compare_example_text
        assert len(text) >= config.load_config().compression_min_chars
        assert sum(" INFO " in line for line in text.splitlines()) > 5


def test_criterion_1_the_example_goes_through_rules_and_surprisal_and_the_active_variant_stays():
    engine = prob_engine([])
    session = local_session(engine)
    loaded = session._compressor
    assert loaded is not None and session._compression_variant() == "rules"

    answer = session.compression_compare(("rules", "surprisal"))

    assert answer["source_kind"] == "example"
    assert plain(answer["source_text"]) == (
        f"Texte comparé : le texte d'exemple, {len(EXAMPLE)} caractères"
        " (aucun résultat d'outil à comparer pour l'instant)."
    )
    assert answer["active_text"] == (
        "La variante de la brique reste « Règles (Headroom) » : comparer ne la change pas."
    )
    columns = by_id(answer)
    assert list(columns) == ["rules", "surprisal"]
    rules, surprise = columns["rules"], columns["surprisal"]
    assert rules["active"] is True and surprise["active"] is False
    assert rules["state"] == surprise["state"] == "done"
    # The rules double keeps the WARN and ERROR lines and counts what it left out.
    kept = [line for line in EXAMPLE.splitlines() if " WARN " in line or " ERROR " in line]
    omitted = len(EXAMPLE.splitlines()) - len(kept)
    assert rules["text"] == "\n".join([*kept, f"[{omitted} lignes omises]"])
    assert ERROR_LINE.split(" ERROR ")[0] and " ERROR " in rules["text"]
    direct = SurprisalCompressor(lambda: ProbEngine(), "S").compress(EXAMPLE)
    assert surprise["text"] == direct.text
    for column in (rules, surprise):
        before, after = len(EXAMPLE.encode()), len(column["text"].encode())
        figures = rows(column)
        assert figures["Tokens avant → après"] == f"{before:,} → {after:,}".replace(",", " ")
        assert figures["Taux"] == f"{round((before - after) * 100 / before)} % de moins"
        assert figures["Durée"].endswith(" s") and figures["Mémoire ajoutée"].endswith("Mo")
        assert "Coût réel" not in figures
    # Nothing chose anything: variant, settings, loaded compressor and state are as they were.
    assert session._compression_variant() == "rules"
    assert "active_models" not in config.read_settings()
    assert session._compressor is loaded and not loaded.closed
    assert session.state == "idle"
    session.close()


def test_all_three_variants_run_with_a_local_model_and_the_summary_is_the_model_s():
    engine = prob_engine([SUMMARY])
    session = local_session(engine)

    answer = session.compression_compare()

    columns = by_id(answer)
    assert list(columns) == ["rules", "surprisal", "abstractive"]
    summary = columns["abstractive"]
    assert summary["state"] == "done" and summary["text"] == SUMMARY
    assert rows(summary)["Tokens avant → après"].endswith(f"→ {len(SUMMARY.encode())}")
    assert len(engine.calls) == 1  # one call to the model: the rewrite, none for the others
    assert "active_models" not in config.read_settings()
    session.close()


def test_a_model_without_probabilities_greys_the_surprise_with_its_reason():
    engine = FakeEngine(outputs=[SUMMARY], template=QWEN.decode("utf-8"), architecture="qwen35")
    session = local_session(engine)

    columns = by_id(session.compression_compare(("surprisal",)))

    surprise = columns["surprisal"]
    assert surprise["state"] == "unavailable"
    assert surprise["reason_text"] == "Le modèle chargé ne donne pas les probabilités du texte."
    assert surprise["text"] is None and surprise["rows"] == []
    session.close()


def test_criterion_2_a_cloud_llm_says_what_leaves_and_its_cost_before_sending_anything():
    provider = Provider(
        sse(
            delta(content=SUMMARY),
            {**delta("stop"), "x_groq": {"usage": {"prompt_tokens": 800, "completion_tokens": 4}}},
        )
    )
    session, entry = cloud_session(provider)

    answer = session.compression_compare()

    assert provider.requests == []  # the notice came first: nothing was sent
    columns = by_id(answer)
    surprise, summary = columns["surprisal"], columns["abstractive"]
    assert surprise["state"] == "unavailable"
    assert surprise["reason_text"] == (
        "Un modèle cloud (Groq) est actif : seul un modèle local lu par HarnessLab donne les"
        " probabilités du texte."
    )
    cost = compression_choice.cost_text(
        compression_choice.estimate_usd(entry, len(EXAMPLE), 4.0), "fr"
    )
    assert summary["state"] == "confirm" and summary["text"] is None
    assert plain(summary["notice_text"]) == (
        f"Part vers Groq (États-Unis (Groq)) : le texte de {len(EXAMPLE)} caractères est envoyé"
        f" tel quel pour être résumé. Coût estimé : environ {plain(cost)}. Rien n'est envoyé"
        " avant votre accord."
    )
    assert columns["rules"]["state"] == "done"
    # The click on « Envoyer et comparer »: only the summary, with the confirmation.
    sent = session.compression_compare(("abstractive",), confirm_cloud=True)

    assert len(provider.requests) == 1
    [done] = sent["columns"]
    assert done["state"] == "done" and done["text"] == SUMMARY
    figures = rows(done)
    assert figures["Tokens avant → après"].startswith("≈ ")
    assert figures["Coût réel"] == "0,00012 $"  # (800 × 0,15 + 4 × 0,60) / 1 000 000
    assert session._compression_variant() == "rules"
    assert "active_models" not in config.read_settings()
    session.close()


def test_an_unpriced_cloud_model_says_its_price_is_not_declared_and_still_waits():
    provider = Provider(sse(delta(content=SUMMARY), delta("stop")))
    session, entry = cloud_session(provider)
    session._cloud = entry.model_copy(update={"pricing": None})

    summary = by_id(session.compression_compare(("abstractive",)))["abstractive"]

    assert summary["state"] == "confirm" and provider.requests == []
    assert "Le prix de ce modèle n'est pas déclaré : coût inconnu." in summary["notice_text"]
    session.close()


def test_the_last_tool_result_is_the_compared_text_until_the_conversation_is_cleared():
    engine = prob_engine([call("read_file", path="journal_serveur.log"), "Le disque est plein."])
    session = local_session(engine)
    events = _run(session, "Lis le fichier journal_serveur.log")
    original = events["compression_ended"][0]["items"][0]["text_before"]

    answer = session.compression_compare(("rules",))

    assert answer["source_kind"] == "tool"
    assert plain(answer["source_text"]) == (
        "Texte comparé : Résultat de l'outil « read_file », "
        + f"{len(original):,}".replace(",", " ")
        + " caractères."
    )
    figures = rows(by_id(answer)["rules"])
    assert figures["Tokens avant → après"].startswith(
        f"{len(original.encode()):,}".replace(",", " ")
    )
    session.clear_conversation()
    assert session.compression_compare(("rules",))["source_kind"] == "example"
    session.close()


def test_a_failing_variant_is_its_own_column_with_its_reason_and_the_others_go_on():
    engine = prob_engine([SUMMARY])
    session = AppSession(
        config.Config(values={"context": {"window": 16384, "near_limit_ratio": 0.8}}),
        engine_factory=lambda path, n_ctx: engine,
        compressor_factory=Compressors(fail=True),
    )
    session.boot("fake.gguf").result()
    session.set_brick("compression", True)
    session.join()

    columns = by_id(session.compression_compare(("rules", "abstractive")))

    assert columns["rules"]["state"] == "error"
    assert columns["rules"]["reason_text"] == (
        "Cette variante a échoué (ValueError : format inattendu). Le texte reste tel quel."
    )
    assert columns["rules"]["text"] is None
    assert columns["abstractive"]["state"] == "done" and columns["abstractive"]["text"] == SUMMARY
    assert session.state == "idle"
    session.close()


def test_the_rules_run_with_a_temporary_headroom_when_another_variant_is_active():
    engine = prob_engine([])
    compressors = Compressors()
    session = AppSession(
        config.Config(values={"context": {"window": 16384, "near_limit_ratio": 0.8}}),
        engine_factory=lambda path, n_ctx: engine,
        compressor_factory=compressors,
    )
    session.boot("fake.gguf").result()
    session.set_brick("compression", True)
    session.join()
    session.select_other_model("compression", "surprisal")
    session.join()
    made = len(compressors.made)

    columns = by_id(session.compression_compare(("rules", "surprisal")))

    assert columns["rules"]["state"] == "done" and columns["surprisal"]["state"] == "done"
    assert columns["surprisal"]["active"] is True and columns["rules"]["active"] is False
    assert len(compressors.made) == made + 1 and compressors.made[-1].closed
    assert config.read_settings()["active_models"] == {"compression": "surprisal"}
    session.close()


# ---------- the intention ----------


def post(client: TestClient, body: dict):  # noqa: ANN201
    return client.post("/api/intentions/compression_compare", json=body, headers=HEADERS)


def test_the_intention_answers_the_columns_and_refuses_outside_idle():
    session = local_session(prob_engine([]))
    client = client_for(session)

    ok = post(client, {"only": ["rules"]})

    assert ok.status_code == 200
    [column] = ok.json()["columns"]
    assert column["id"] == "rules" and column["state"] == "done"
    with session._lock:
        session.state = "turn"
    busy = post(client, {})
    assert busy.status_code == 409
    assert busy.json()["detail"] == "Refusé pour l'instant : HarnessLab est occupé."
    with session._lock:
        session.state = "idle"
    assert post(client, {"only": ["inconnue"]}).status_code == 422
    session.close()


def test_the_intention_is_refused_without_a_model_and_the_cloud_never_leaves_unconfirmed():
    session = AppSession(config.Config(values={}), compressor_factory=Compressors())
    session.set_brick("compression", True)
    session.join()
    refused = post(client_for(session), {})
    assert refused.status_code == 409
    with pytest.raises(SendRefused):
        session.compression_compare()
    session.close()

    provider = Provider(sse(delta(content=SUMMARY), delta("stop")))
    cloud, _ = cloud_session(provider)
    answer = post(client_for(cloud), {"only": ["abstractive"], "confirm_cloud": False}).json()
    assert [c["state"] for c in answer["columns"]] == ["confirm"]
    assert provider.requests == []
    cloud.close()


def test_the_card_carries_the_compare_texts_and_the_reason_without_a_model():
    session = local_session(prob_engine([]))
    compare = card(session)["variants"]["compare"]
    assert compare["label_text"] == "Comparer les variantes" and compare["reason_text"] is None
    assert compare["confirm_text"] == "Envoyer et comparer"
    session.close()
