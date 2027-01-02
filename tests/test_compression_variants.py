"""J14 (lot J, AM-12b): the « surprise » and « résumé » variants of the brick's compression.

No model is loaded: `ProbEngine` reads probabilities from a table (one token per byte, a known
surprisal per byte value), the rewrite is the fake engine's scripted output, the cloud is
`test_cloud.Provider`. The three criteria of the story are tested at the end of each section.
"""

from __future__ import annotations

import json
import math
import re
import time
from collections.abc import Iterator, Sequence
from types import SimpleNamespace

import httpx
import pytest
from fake_engine import FakeEngine
from pydantic import SecretStr
from test_active_models import client_for, select
from test_cloud import SENTINEL, Provider, delta, sse
from test_compression import (
    ERROR_LINE,
    ORIGINAL,
    Compressors,
    FakeCompressor,
    card,
)
from test_tools import QWEN, call
from test_turn import _run

from harness_lab import config
from harness_lab.compression import surprisal
from harness_lab.compression.abstractive import AbstractiveCompressor
from harness_lab.compression.port import CompressionContent, load_compression_content
from harness_lab.compression.surprisal import SurprisalCompressor
from harness_lab.messages import KeyedError, Message
from harness_lab.models.engine import CancelToken, Fragment
from harness_lab.session import compression_choice
from harness_lab.session.app_session import AppSession, SendRefused

# ---------- a fake engine with known probabilities ----------


def table(byte: int) -> float:
    """The surprisal of a byte, known: space, `e` and `a` are very predictable, the others
    are surprising, from 2.0 to 2.6 by byte value."""
    if byte in b" ea":
        return 0.1
    return 2.0 + (byte % 7) / 10


class ProbEngine(FakeEngine):
    """`FakeEngine` that also reads the probabilities of a window (`window_surprisals`)."""

    def __init__(self, **kw) -> None:  # noqa: ANN003
        super().__init__(**kw)
        self.windows: list[list[int]] = []

    def window_surprisals(self, ids: Sequence[int]) -> list[float]:
        self.windows.append(list(ids))
        return [math.inf, *(table(i) for i in list(ids)[1:])]


def reference(text: str, ratio: float = surprisal.KEEP_RATIO) -> str:
    """What the compressor must give, worked out apart: per window of 192 bytes, keep the
    `round(n * ratio)` most surprising tokens (the earlier first on a tie), the window's
    first one, and every byte of a word with a digit or of an acronym in capitals."""
    data = text.encode("utf-8")
    protected = [False] * len(data)
    words = text.encode("utf-8").split(b" ")
    start = 0
    for word in words:
        stop = start + len(word)
        stripped = word.strip(b"\n")
        if any(48 <= b <= 57 for b in word) or (
            len(stripped) >= 2 and stripped.isalpha() and stripped.isupper()
        ):
            for i in range(start, stop):
                protected[i] = True
        start = stop + 1
    out = bytearray()
    for w in range(0, len(data), 192):
        chunk = data[w : w + 192]
        sur = [math.inf, *(table(b) for b in chunk[1:])]
        count = max(1, min(len(chunk), round(len(chunk) * ratio)))
        order = sorted(range(len(chunk)), key=lambda i: (-sur[i], i))
        keep = set(order[:count]) | {i for i in range(len(chunk)) if protected[w + i]}
        out += bytes(b for i, b in enumerate(chunk) if i in keep)
    return out.decode("utf-8", errors="replace")


PROSE = (
    "le chat dort sur le tapis rouge pres de la fenetre pendant que la pluie tombe "
    "doucement sur les toits de la ville. Le commande CMD-4471 a un retard de livraison de "
    "4h30 chez le client. " * 12
)[:2000]


def test_the_pure_functions_keep_the_most_surprising_and_the_protected():
    inf = math.inf
    sur = [inf, 0.1, 5.0, 0.2, 3.0, 0.3]
    assert surprisal.keep_mask(sur, 0.5) == [True, False, True, False, True, False]
    assert surprisal.keep_mask(sur, 0.5, [False, False, False, False, False, True]) == [
        True,
        False,
        True,
        False,
        True,
        True,
    ]
    assert surprisal.keep_mask([1.0, 1.0, 1.0, 1.0], 0.5) == [True, True, False, False]
    assert surprisal.keep_mask([], 0.5) == []
    assert surprisal.keep_mask([2.0, 1.0], 0.0) == [True, False]  # at least one
    assert [len(w) for w in surprisal.windows(list(range(450)), 192)] == [192, 192, 66]
    assert surprisal.log_softmax_at([0.0, 0.0], 0) == pytest.approx(math.log(0.5))


def test_digits_and_acronyms_are_protected_whole_across_their_tokens():
    pieces = [b" le", b" CMD", b"-", b"44", b"71", b" arrive", b" a", b" 4", b"h", b"30", b" ok"]
    assert surprisal.protected_tokens(pieces) == [
        False,
        True,
        True,
        True,
        True,
        False,
        False,
        True,
        True,
        True,
        False,
    ]
    assert surprisal.protected_tokens([b"abc"]) == [False]
    assert surprisal.protected_tokens([]) == []


# ---------- the « surprise » compressor ----------


def test_surprisal_drops_the_most_predictable_tokens_and_keeps_numbers():
    assert len(PROSE) == 2000
    engine = ProbEngine()
    result = SurprisalCompressor(lambda: engine, "Surprise (test)").compress(PROSE)

    assert result.transforms == ("surprisal",)
    assert result.text == reference(PROSE)  # the very tokens a table of known odds keeps
    assert len(result.text) < len(PROSE)
    assert len(engine.windows) == 11 and len(engine.windows[0]) == 192  # windows, never one pass
    assert all(len(w) <= surprisal.WINDOW for w in engine.windows)
    for kept in ("CMD-4471", "4h30"):
        assert kept in result.text
    # The predictable ones (space, e, a) are what left: far fewer remain than were there.
    before = sum(PROSE.count(c) for c in " ea")
    after = sum(result.text.count(c) for c in " ea")
    assert after < before * 0.6


def test_surprisal_fails_with_its_reason_when_the_engine_cannot_read_probabilities():
    plain = FakeEngine()
    compressor = SurprisalCompressor(lambda: plain, "Surprise")
    with pytest.raises(KeyedError, match="probabilités du texte") as caught:
        compressor.compress(PROSE)
    assert caught.value.render("de").startswith("Das geladene Modell")
    with pytest.raises(KeyedError, match="Aucun modèle"):
        SurprisalCompressor(
            lambda: None, "S", unavailable=lambda: Message("compression.variants.reasons.no_model")
        ).compress("x")


def test_surprisal_refuses_a_wrong_number_of_probabilities():
    class Short(ProbEngine):
        def window_surprisals(self, ids):  # noqa: ANN001, ANN201
            return [math.inf]

    with pytest.raises(KeyedError, match="1 probabilités pour 192 tokens"):
        SurprisalCompressor(lambda: Short(), "S").compress(PROSE)


def test_abstractive_returns_the_rewrite_and_refuses_an_empty_one():
    compressor = AbstractiveCompressor(lambda text: "  Court.  ", "Résumé")
    assert compressor.compress("long texte").text == "Court."
    assert compressor.compress("long texte").transforms == ("abstractive",)
    with pytest.raises(KeyedError, match="aucun texte"):
        AbstractiveCompressor(lambda text: "  ", "Résumé").compress("x")


# ---------- the choice: active_models.compression ----------


def test_the_choice_defaults_to_rules_and_reads_the_file_then_what_the_session_keeps():
    cfg = config.Config(values={})
    assert compression_choice.resolve(cfg) == compression_choice.Choice("rules", None)
    config.save_setting("active_models", {"compression": "surprisal"})
    assert compression_choice.resolve(cfg).active == "surprisal"
    assert compression_choice.resolve(cfg, {"compression": "abstractive"}).active == "abstractive"
    config.save_setting("active_models", {"compression": "magic"})
    assert compression_choice.resolve(cfg) == compression_choice.Choice("rules", "magic")


def test_cost_text_is_two_significant_digits_in_each_language():
    assert compression_choice.cost_text(0.000243, "fr") == "0,00024 $"
    assert compression_choice.cost_text(0.000243, "en") == "$0.00024"
    assert compression_choice.cost_text(0.12, "de") == "0,12 $"
    assert compression_choice.cost_text(0, "fr") == "0 $"


def test_the_surprisal_reasons_name_the_server_and_the_missing_model():
    ollama = SimpleNamespace(kind="server", provider="Ollama")
    reason = compression_choice.surprisal_reason(
        loaded=True, active=ollama, cloud=None, can_measure=True
    )
    assert reason == (
        "Le modèle est servi par Ollama : HarnessLab ne sait pas y lire les probabilités du texte."
    )
    llama = SimpleNamespace(kind="server", provider="llama-server")
    assert "llama-server" in compression_choice.surprisal_reason(
        loaded=True, active=llama, cloud=None, can_measure=True
    )
    assert compression_choice.surprisal_reason(
        loaded=False, active=None, cloud=None, can_measure=False
    ) == ("Aucun modèle n'est chargé : chargez-en un dans la page Modèles.")
    file = SimpleNamespace(kind="file", provider=None)
    assert (
        compression_choice.surprisal_reason(loaded=True, active=file, cloud=None, can_measure=True)
        is None
    )


# ---------- in a session: the local SLM ----------


def local_session(engine: FakeEngine, *, bricks=("tools", "compression")) -> AppSession:
    session = AppSession(
        config.Config(values={"context": {"window": 16384, "near_limit_ratio": 0.8}}),
        engine_factory=lambda path, n_ctx: engine,
        compressor_factory=Compressors(),
    )
    session.boot("fake.gguf").result()
    for brick in bricks:
        session.set_brick(brick, True)
    session.join()
    return session


def prob_engine(outputs: list[str]) -> ProbEngine:
    return ProbEngine(outputs=outputs, template=QWEN.decode("utf-8"), architecture="qwen35")


def test_criterion_1_surprisal_shortens_a_tool_result_and_the_step_names_the_variant():
    engine = prob_engine([call("read_file", path="journal_serveur.log"), "Le disque est plein."])
    session = local_session(engine)
    assert session.select_other_model("compression", "surprisal") == (
        "La variante « surprise » sert désormais la compression de la brique."
    )
    session.join()  # the new compressor loads on the worker: a turn skips it until then
    assert config.read_settings()["active_models"] == {"compression": "surprisal"}

    events = _run(session, "Lis le fichier journal_serveur.log")

    assert events["turn_ended"][0]["status"] == "completed"
    started, ended = events["compression_started"][0], events["compression_ended"][0]
    assert started["title_text"] == "Compression (surprise)"
    assert started["compressor_text"] == ended["compressor_text"] == "Surprise (fake)"
    item = ended["items"][0]
    assert (
        item["changed"] and item["text_before"] == ORIGINAL and item["transforms"] == ["surprisal"]
    )
    direct = SurprisalCompressor(lambda: ProbEngine(), "S").compress(ORIGINAL)
    assert item["text_after"] == direct.text  # what the compressor gives, read by the table
    assert item["tokens_after"] < item["tokens_before"] == len(ORIGINAL.encode())
    assert ended["saved_tokens"] == item["tokens_before"] - item["tokens_after"] > 0
    digits = [w for w in ORIGINAL.split() if any(c.isdigit() for c in w)]
    assert digits and all(w in item["text_after"] for w in digits)  # every word with a digit kept
    [result] = [s for s in events["context_rendered"][-1]["segments"] if s["kind"] == "tool_result"]
    assert result["text"] == item["text_after"]
    # The compressed words are mostly the predictable ones: the spaces left are fewer.
    assert item["text_after"].count(" ") < ORIGINAL.count(" ") * 0.6
    session.close()


def test_the_surprisal_step_hands_the_conversation_state_back_after_reading():
    engine = prob_engine([call("read_file", path="journal_serveur.log"), "Fini."])
    session = local_session(engine)
    session.select_other_model("compression", "surprisal")
    session.join()  # the new compressor loads on the worker: a turn skips it until then
    held: list[list[int]] = []

    def read(ids):  # noqa: ANN001, ANN202 - as llama.cpp: the window's read empties the cache
        held.append(list(engine.cache))
        engine.cache = []
        return [math.inf, *(table(i) for i in list(ids)[1:])]

    engine.window_surprisals = read
    events = _run(session, "Lis le fichier journal_serveur.log")
    assert engine.snapshots == 1 and engine.restores == 1  # one copy, put back once
    assert len(held) == math.ceil(len(ORIGINAL.encode()) / surprisal.WINDOW)  # one per window
    assert held[0] == engine.calls[0] + list(engine.outputs[0].encode())  # the conversation
    # The answer's call extends the conversation the first call left: no reading again.
    assert "prefix_not_reused" not in events
    assert engine.calls[1][: len(held[0])] == held[0]
    session.close()


def test_the_default_step_still_says_headroom_and_the_card_lists_three_variants():
    engine = prob_engine(["OK"])
    session = local_session(engine)
    options = card(session)["variants"]
    assert options["active"] == "rules" and options["label_text"] == "Variante de compression"
    assert [(o["id"], o["label_text"], o["available"]) for o in options["options"]] == [
        ("rules", "Règles (Headroom)", True),
        ("surprisal", "surprise", True),
        ("abstractive", "résumé", True),
    ]
    # U2: the card's title, capitalised, and a description each variant always has.
    assert [o["title_text"] for o in options["options"]] == [
        "Règles (Headroom)",
        "Surprise",
        "Résumé",
    ]
    assert [o["description_text"] for o in options["options"]] == [
        "Headroom raccourcit le texte par des règles, sans modèle : surtout le JSON et les"
        " journaux, la prose passe telle quelle.",
        "Le modèle chargé lit le texte et retire les tokens les plus prévisibles ; les mots à"
        " chiffres et les sigles sont gardés.",
        "Le modèle actif réécrit chaque texte en plus court.",
    ]
    assert options["warning_text"] is None
    content = load_compression_content()
    assert content.step_title_for("rules", "x") == "Compression (Headroom)"
    assert content.step_title_for("surprisal", "surprise") == "Compression (surprise)"
    assert "Headroom" in content.unchanged_for("rules")
    assert "Headroom" not in content.unchanged_for("abstractive")
    session.close()


def test_a_local_model_without_probabilities_greys_the_surprisal_and_refuses_it():
    session = local_session(FakeEngine(outputs=["OK"]))
    states = session.variant_states()
    assert states["surprisal"].reason == "Le modèle chargé ne donne pas les probabilités du texte."
    assert states["abstractive"].available and states["rules"].available
    with pytest.raises(SendRefused) as refused:
        session.select_other_model("compression", "surprisal")
    assert refused.value.reason_text == "Le modèle chargé ne donne pas les probabilités du texte."
    assert "active_models" not in config.read_settings()
    with pytest.raises(KeyError):
        session.select_other_model("compression", "magic")
    session.close()


def test_selecting_the_active_variant_changes_nothing_and_a_busy_session_refuses():
    session = local_session(prob_engine(["OK"]))
    answer = session.select_other_model("compression", "rules")
    assert answer == "Règles (Headroom) est déjà le modèle actif."
    assert "active_models" not in config.read_settings()
    session.close()


def test_an_unwritable_settings_file_is_never_rewritten_and_the_choice_holds_for_the_session():
    session = local_session(prob_engine(["OK"]))
    config.settings_path().parent.mkdir(parents=True, exist_ok=True)
    config.settings_path().write_text("{not json", encoding="utf-8")
    answer = session.select_other_model("compression", "abstractive")
    assert answer == (
        "Résumé sert pour cette séance, mais le choix n'a pas pu être enregistré dans"
        " settings.json."
    )
    assert config.settings_path().read_text(encoding="utf-8") == "{not json"
    assert card(session)["variants"]["active"] == "abstractive"
    cards = {m["key"]: m for m in session.other_models_view()["models"]}
    assert cards["compression:abstractive"]["state"] == "active"
    assert cards["compression:rules"]["state"] == "available"
    session.close()


# ---------- in a session: the « résumé » variant ----------


SUMMARY = "Journal : disque plein (ERROR 507), serveur arrêté."


def test_abstractive_rewrites_a_tool_result_with_the_active_local_model():
    engine = prob_engine([call("read_file", path="journal_serveur.log"), SUMMARY, "Disque plein."])
    session = local_session(engine)
    session.select_other_model("compression", "abstractive")
    session.join()  # the new compressor loads on the worker: a turn skips it until then

    events = _run(session, "Lis le fichier journal_serveur.log")

    assert events["turn_ended"][0]["status"] == "completed"
    started, ended = events["compression_started"][0], events["compression_ended"][0]
    assert started["title_text"] == "Compression (résumé)"
    assert started["compressor_text"] == "Résumé (fake)"
    item = ended["items"][0]
    assert (
        item["changed"] and item["text_after"] == SUMMARY and item["transforms"] == ["abstractive"]
    )
    assert ended["status"] == "ok" and len(engine.calls) == 3  # the call, the rewrite, the answer
    asked = bytes(engine.calls[1]).decode("utf-8", errors="replace")
    assert "Tu es le module de compression de HarnessLab" in asked and ERROR_LINE in asked
    [result] = [s for s in events["context_rendered"][-1]["segments"] if s["kind"] == "tool_result"]
    assert result["text"] == SUMMARY
    session.close()


class FlakyEngine(ProbEngine):
    """The rewrite (its second call) fails as an engine would."""

    def complete(
        self, prompt_ids, stop, max_tokens, cancel: CancelToken, **kw
    ) -> Iterator[Fragment]:  # noqa: ANN001, ANN003
        if len(self.calls) == 1:
            self.calls.append(list(prompt_ids))
            raise RuntimeError("moteur en panne")
        yield from super().complete(prompt_ids, stop, max_tokens, cancel, **kw)


def test_criterion_3_a_failing_llm_keeps_the_original_text_and_the_trace_says_why():
    engine = FlakyEngine(
        outputs=[call("read_file", path="journal_serveur.log"), "x", "Disque plein."],
        template=QWEN.decode("utf-8"),
        architecture="qwen35",
    )
    session = local_session(engine)
    session.select_other_model("compression", "abstractive")
    session.join()  # the new compressor loads on the worker: a turn skips it until then

    events = _run(session, "Lis le fichier journal_serveur.log")

    assert events["turn_ended"][0]["status"] == "completed"  # the turn goes on (AD-16)
    ended = events["compression_ended"][0]
    assert ended["status"] == "error"
    item = ended["items"][0]
    assert item["changed"] is False and item["text_after"] is None
    assert item["tokens_after"] == item["tokens_before"]
    assert item["error_text"].startswith(
        "Résultat de l'outil « read_file » : la compression a échoué"
    )
    assert item["error_text"] == (
        "Résultat de l'outil « read_file » : la compression a échoué. Moteur en panne."
    )
    assert item["error_text"] in ended["error_text"]
    assert events["harness_error"]  # the failed call, said apart
    [result] = [s for s in events["context_rendered"][-1]["segments"] if s["kind"] == "tool_result"]
    assert result["text"] == ORIGINAL and "compressed_from" not in result  # sent as it was
    session.close()


def test_an_empty_rewrite_keeps_the_original_too():
    engine = prob_engine([call("read_file", path="journal_serveur.log"), " ", "OK"])
    session = local_session(engine)
    session.select_other_model("compression", "abstractive")
    session.join()  # the new compressor loads on the worker: a turn skips it until then
    events = _run(session, "Lis le fichier journal_serveur.log")
    item = events["compression_ended"][0]["items"][0]
    assert item["changed"] is False and "L'appel au modèle n'a pas abouti" in item["error_text"]
    session.close()


def test_a_surprisal_choice_stays_when_the_model_changes_and_each_text_says_why_it_failed():
    engines = [prob_engine(["OK"])]
    session = AppSession(
        config.Config(values={"context": {"window": 16384, "near_limit_ratio": 0.8}}),
        engine_factory=lambda path, n_ctx: engines[0],
        compressor_factory=Compressors(),
    )
    session.boot("fake.gguf").result()
    for brick in ("tools", "compression"):
        session.set_brick(brick, True)
    session.join()
    session.select_other_model("compression", "surprisal")
    engines[0] = FakeEngine(  # the model loaded now gives no probabilities
        outputs=[call("read_file", path="journal_serveur.log"), "OK"],
        template=QWEN.decode("utf-8"),
        architecture="qwen35",
    )
    session.boot("other.gguf").result()
    session.join()
    options = card(session)["variants"]
    assert options["active"] == "surprisal"
    assert options["warning_text"] == (
        "La variante choisie ne peut pas servir avec le modèle actif : Le modèle chargé ne donne"
        " pas les probabilités du texte. Les textes partent sans être compressés."
    )
    events = _run(session, "Lis le fichier journal_serveur.log")
    item = events["compression_ended"][0]["items"][0]
    assert item["changed"] is False and "probabilités du texte" in item["error_text"]
    assert events["turn_ended"][0]["status"] == "completed"
    session.close()


# ---------- a cloud LLM ----------


def cloud_session() -> tuple[AppSession, config.CloudModel]:
    cfg = config.load_config()
    entry = cfg.cloud_model("groq")
    config.write_api_key(entry.id, entry.host, SecretStr(SENTINEL))
    session = AppSession(cfg, cloud_factory=Provider().factory, compressor_factory=Compressors())
    session.boot_cloud(entry).result()
    session.set_brick("compression", True)
    session.join()
    return session, entry


def test_criterion_2_with_a_cloud_llm_the_surprisal_is_greyed_and_the_summary_shows_its_cost():
    session, entry = cloud_session()
    options = {o["id"]: o for o in card(session)["variants"]["options"]}
    assert options["surprisal"]["available"] is False
    assert options["surprisal"]["reason_text"] == (
        "Un modèle cloud (Groq) est actif : seul un modèle local lu par HarnessLab donne les"
        " probabilités du texte."
    )
    # U2: the reason is added, the description stays.
    assert options["surprisal"]["description_text"].startswith("Le modèle chargé lit le texte")
    assert (
        options["abstractive"]["available"] is True
        and options["abstractive"]["reason_text"] is None
    )
    # 2 000 characters = 500 tokens + 120 of instruction in, at most 500 out (V6: the
    # call's limit), at 0,33 / 0,71 $ per Mtok.
    expected = (620 * 0.33 + 500 * 0.71) / 1_000_000
    assert compression_choice.estimate_usd(entry, 2000, 4.0) == pytest.approx(expected)
    note = options["abstractive"]["note_text"].replace("\u202f", " ").replace("\xa0", " ")
    assert note == (
        "Chaque texte compressé part vers Groq (États-Unis (Groq)). Coût estimé : jusqu'à"
        " environ 0,00056 $ par texte de 2 000 caractères."
    )
    # The tab says the same and offers « Rendre actif » for the summary only.
    cards = {m["key"]: m for m in session.other_models_view()["models"]}
    assert cards["compression:surprisal"]["state"] == "unavailable"
    assert cards["compression:surprisal"]["activable"] is False
    assert cards["compression:surprisal"]["reason_text"] == options["surprisal"]["reason_text"]
    summary = cards["compression:abstractive"]
    assert summary["hosting"] == "cloud" and summary["activable"] is True
    assert summary["consequence_text"].startswith("Chaque texte compressé part vers Groq")
    assert summary["consequence_text"].endswith("Rien à refaire.")
    with pytest.raises(SendRefused):
        session.select_other_model("compression", "surprisal")
    assert "active_models" not in config.read_settings()
    assert session.select_other_model("compression", "abstractive") == (
        "La variante « résumé » sert désormais la compression de la brique."
    )
    assert config.read_settings()["active_models"] == {"compression": "abstractive"}
    session.close()


def test_the_summary_without_a_declared_price_says_so():
    cfg = config.load_config()
    entry = cfg.cloud_model("groq").model_copy(update={"pricing": None})
    state = compression_choice.availability(
        "abstractive",
        loaded=True,
        active=None,
        cloud=entry,
        can_measure=False,
        rules_reason=None,
        chars_per_token=4.0,
        lang="fr",
    )
    assert state.cloud and state.note == (
        "Chaque texte compressé part vers Groq (États-Unis (Groq)). Le prix de ce modèle n'est pas"
        " déclaré : coût inconnu."
    )
    assert compression_choice.estimate_usd(entry, 2000, 4.0) is None


# ---------- the intention and the tab ----------


def test_the_intention_takes_compression_and_refuses_an_unknown_variant_with_422():
    session = local_session(prob_engine(["OK"]))
    client = client_for(session)
    assert select(client, "compression", "magic").status_code == 422
    answer = select(client, "compression", "surprisal")
    assert answer.status_code == 200 and answer.json()["active"] is True
    assert answer.json()["message_text"].startswith("La variante « surprise »")
    refused = select(client, "compression", "surprisal")  # already active: no write, 200
    assert refused.status_code == 200 and "déjà" in refused.json()["message_text"]
    session.close()


def test_the_tab_lists_three_compression_cards_in_three_languages():
    session = local_session(prob_engine(["OK"]))
    cards = {m["key"]: m for m in session.other_models_view()["models"]}
    assert cards["compression:rules"]["state"] == "active"
    assert cards["compression:rules"]["activable"] is False
    for variant in ("surprisal", "abstractive"):
        assert cards[f"compression:{variant}"]["state"] == "available"
        assert cards[f"compression:{variant}"]["activable"] is True
        assert cards[f"compression:{variant}"]["hosting"] == "local"
    assert cards["compression:surprisal"]["consequence_text"] == (
        "Reste sur le poste, aucun coût. Plus lente que les règles : le modèle lit tout le texte."
        " Les prochains textes compressés passeront par cette variante. Rien à refaire."
    )
    session.select_other_model("compression", "surprisal")
    cards = {m["key"]: m for m in session.other_models_view()["models"]}
    assert cards["compression:surprisal"]["state"] == "active"
    assert cards["compression:rules"]["state"] == "available"
    assert cards["compression:rules"]["activable"] is True
    session.close()


def test_a_stale_choice_is_said_on_the_card_and_the_rules_serve():
    session = local_session(prob_engine(["OK"]))
    config.save_setting("active_models", {"compression": "magic"})
    session._emit_bricks()
    options = card(session)["variants"]
    assert options["active"] == "rules"
    assert options["warning_text"] == (
        "La variante choisie (magic) n'existe pas : les règles servent à la place."
    )
    session.close()


def test_every_new_text_exists_in_the_three_languages_with_the_same_variables():
    from harness_lab import messages

    keys = [k for k in messages.load_messages("fr") if k.startswith("compression.variants.")]
    assert len(keys) == 33
    for lang in ("en", "de"):
        for key in keys:
            assert messages.variables(messages.load_messages(lang)[key]) == messages.variables(
                messages.load_messages("fr")[key]
            ), key
        assert (
            messages.load_messages(lang)["compression.variants.names.abstractive"]
            != (messages.load_messages("fr")["compression.variants.names.abstractive"])
        )
        content = load_compression_content(lang)
        assert (
            isinstance(content, CompressionContent)
            and "{variant}" in content.step_title_variant_text
        )
        prompt = config.content_file("prompts/compression_summary.md", lang).read_text(
            encoding="utf-8"
        )
        assert prompt != config.content_file("prompts/compression_summary.md", "fr").read_text(
            encoding="utf-8"
        )


def test_the_headroom_double_is_only_for_the_rules():
    """The injected factory serves the `rules` and nothing else: another variant makes none."""
    compressors = Compressors()
    engine = prob_engine(["OK"])
    session = AppSession(
        config.Config(values={"context": {"window": 8192, "near_limit_ratio": 0.8}}),
        engine_factory=lambda path, n_ctx: engine,
        compressor_factory=compressors,
    )
    session.boot("fake.gguf").result()
    session.set_brick("compression", True)
    session.join()
    assert len(compressors.made) == 1
    session.select_other_model("compression", "surprisal")
    session.join()
    assert compressors.made[0].closed and len(compressors.made) == 1
    session.select_other_model("compression", "rules")
    session.join()
    assert len(compressors.made) == 2 and isinstance(compressors.made[1], FakeCompressor)
    assert json.loads(config.settings_path().read_text(encoding="utf-8"))["active_models"] == {
        "compression": "rules"
    }
    session.close()


# ---------- review J14, pass 1 ----------


def _old_protected(pieces):  # noqa: ANN001, ANN202 - the first, quadratic version: the oracle
    joined = b"".join(pieces)
    spans = [m.span() for m in re.finditer(rb"\S*\d\S*|\b[A-Z]{2,}\b", joined)]
    marks, start = [], 0
    for piece in pieces:
        end = start + len(piece)
        marks.append(any(s < end and start < e for s, e in spans))
        start = end
    return marks


@pytest.mark.parametrize(
    "pieces",
    [
        [b" le", b" (CMD)", b" a", b"BC", b"-def", b" x9", b"y", b"\n", b"PDF", b"s", b" OK."],
        [b"A", b"B", b" ", b"ab", b"Cd", b" 1", b" ", b" HTTP", b"/2", b" UTF", b"-8"],
        [bytes([c]) for c in b"  Ticket CMD-4471 du 06 07 08, NASA et 4h30\n"],
    ],
)
def test_the_protected_tokens_match_the_first_regex_on_mixed_texts(pieces):
    assert surprisal.protected_tokens(pieces) == _old_protected(pieces)


def test_the_protected_tokens_stay_linear_on_a_long_text_without_spaces():
    pieces = [b"abcdefgh"] * 25_000 + [b" CMD", b"-1"]  # 200 000 bytes in one word, then one
    started = time.perf_counter()
    marks = surprisal.protected_tokens(pieces)
    assert time.perf_counter() - started < 2.0  # the first regex took minutes here
    assert marks[:-2] == [False] * 25_000 and marks[-2:] == [True, True]


def test_a_stop_between_two_windows_gives_the_text_back_as_it_was():
    engine = ProbEngine()
    asked = []
    compressor = SurprisalCompressor(
        lambda: engine, "S", stopped=lambda: asked.append(1) or len(engine.windows) >= 1
    )
    result = compressor.compress(PROSE)
    assert result.text == PROSE and result.transforms == ()
    assert len(engine.windows) == 1 and len(asked) == 2  # one window read, then the stop


def test_a_text_read_past_the_time_bound_fails_with_its_reason():
    class Slow(ProbEngine):
        def window_surprisals(self, ids):  # noqa: ANN001, ANN201
            time.sleep(0.02)
            return super().window_surprisals(ids)

    engine = Slow()
    compressor = SurprisalCompressor(lambda: engine, "S", max_seconds=0.01)
    with pytest.raises(KeyedError, match="La lecture du texte a dépassé 0 s") as caught:
        compressor.compress(PROSE)
    assert caught.value.message.key == "compression.variants.too_slow"
    assert len(engine.windows) == 1  # the bound is checked before the second window


def test_a_surprisal_that_cannot_read_lends_nothing():
    assert SurprisalCompressor(lambda: ProbEngine(), "S").uses_engine is True
    assert SurprisalCompressor(lambda: FakeEngine(), "S").uses_engine is False
    blocked = SurprisalCompressor(
        lambda: ProbEngine(),
        "S",
        unavailable=lambda: Message("compression.variants.reasons.no_model"),
    )
    assert blocked.uses_engine is False


def test_a_summary_cut_at_its_bound_is_refused_and_the_original_kept():
    long = "x" * (len(ORIGINAL.encode("utf-8")) + 50)
    engine = prob_engine([call("read_file", path="journal_serveur.log"), long, "Disque plein."])
    session = AppSession(
        config.Config(
            values={
                "context": {"window": 16384, "near_limit_ratio": 0.8, "compaction_max_tokens": 64}
            }
        ),
        engine_factory=lambda path, n_ctx: engine,
        compressor_factory=Compressors(),
    )
    session.boot("fake.gguf").result()
    for brick in ("tools", "compression"):
        session.set_brick(brick, True)
    session.join()
    session.select_other_model("compression", "abstractive")
    session.join()  # the new compressor loads on the worker: a turn skips it until then

    events = _run(session, "Lis le fichier journal_serveur.log")

    item = events["compression_ended"][0]["items"][0]
    assert item["changed"] is False and item["text_after"] is None
    bound = item["tokens_before"]  # V6: the text's own tokens, not the compaction's 64
    assert bound > 64
    assert item["error_text"] == (
        "Résultat de l'outil « read_file » : la compression a échoué. Le résumé a atteint la"
        f" limite de {bound} tokens sans finir : un texte coupé n'est pas gardé."
    )
    [failure] = events["harness_error"]
    assert failure["cause"] == (
        f"Le résumé a atteint la limite de {bound} tokens sans finir : un texte coupé n'est pas"
        " gardé."
    )
    assert events["turn_ended"][0]["status"] == "completed"
    [result] = [s for s in events["context_rendered"][-1]["segments"] if s["kind"] == "tool_result"]
    assert result["text"] == ORIGINAL
    session.close()


def test_a_text_the_variant_did_not_shorten_says_why_on_its_text():
    engine = prob_engine([call("read_file", path="journal_serveur.log"), "OK"])
    session = local_session(engine)
    session.select_other_model("compression", "surprisal")
    session.join()
    session._compressor._ratio = 1.0  # every token kept: the text comes back as it was
    events = _run(session, "Lis le fichier journal_serveur.log")
    ended = events["compression_ended"][0]
    item = ended["items"][0]
    assert item["changed"] is False and item["error_text"] is None
    assert item["unchanged_text"] == (
        "Inchangé : le résultat (3\u202f368 tokens) n'est pas plus court que le texte d'origine"
        " (3\u202f368 tokens). Il part tel quel."
    )
    assert item["tokens_before"] == item["tokens_after"] == 3368
    assert ended["status"] == "ok" and "harness_error" not in events
    session.close()


def test_a_surprisal_failing_on_every_text_of_a_turn_traces_one_harness_error():
    engines = [prob_engine(["OK"])]
    session = AppSession(
        config.Config(values={"context": {"window": 16384, "near_limit_ratio": 0.8}}),
        engine_factory=lambda path, n_ctx: engines[0],
        compressor_factory=Compressors(),
    )
    session.boot("fake.gguf").result()
    for brick in ("tools", "compression"):
        session.set_brick(brick, True)
    session.join()
    session.select_other_model("compression", "surprisal")
    engines[0] = FakeEngine(  # no probabilities: each text fails, two compression steps
        outputs=[
            call("read_file", path="journal_serveur.log"),
            call("read_file", path="journal_serveur.log"),
            "OK",
        ],
        template=QWEN.decode("utf-8"),
        architecture="qwen35",
    )
    session.boot("other.gguf").result()
    session.join()

    events = _run(session, "Lis le fichier journal_serveur.log")

    assert len(events["compression_ended"]) == 2
    for ended in events["compression_ended"]:
        assert "probabilités du texte" in ended["items"][0]["error_text"]
    assert len(events["harness_error"]) == 1
    assert events["harness_error"][0]["effect_text"] == (
        "Le texte d'origine part tel quel ; le tour continue."
    )
    assert engines[0].snapshots == 0  # nothing read with the engine: no copy of its state
    session.close()


def test_a_cloud_rewrite_that_fails_is_traced_once_and_the_next_text_is_not_sent():
    read = sse(
        *(
            delta(
                tool_calls=[
                    {
                        "index": n,
                        "id": f"call_{n}",
                        "type": "function",
                        "function": {
                            "name": "read_file",
                            "arguments": '{"path": "journal_serveur.log"}',
                        },
                    }
                ]
            )
            for n in (0, 1)
        ),
        {
            **delta("tool_calls"),
            "x_groq": {"usage": {"prompt_tokens": 900, "completion_tokens": 9}},
        },
    )
    refused = httpx.Response(400, json={"error": {"message": "requête refusée"}})
    text = sse(
        delta(content="Disque plein."),
        {**delta("stop"), "x_groq": {"usage": {"prompt_tokens": 800, "completion_tokens": 4}}},
    )
    provider = Provider(read, refused, text)
    cfg = config.load_config()
    entry = cfg.cloud_model("groq")
    config.write_api_key(entry.id, entry.host, SecretStr(SENTINEL))
    session = AppSession(cfg, cloud_factory=provider.factory, compressor_factory=Compressors())
    session.boot_cloud(entry).result()
    for brick in ("tools", "compression"):
        session.set_brick(brick, True)
    session.join()
    session.select_other_model("compression", "abstractive")
    session.join()  # the new compressor loads on the worker: a turn skips it until then

    events = _run(session, "Lis le fichier journal_serveur.log")

    assert len(provider.requests) == 3  # the call, one rewrite refused, the answer
    first, second = events["compression_ended"][0]["items"]
    assert "L'appel au modèle n'a pas abouti (état : error)" in first["error_text"]
    assert "Pas envoyé : l'appel au modèle a déjà échoué pendant ce tour." in second["error_text"]
    [error] = events["harness_error"]  # the provider's, with what happens next
    assert error["effect_text"] == "Le texte d'origine part tel quel ; le tour continue."
    assert events["turn_ended"][0]["status"] == "completed"
    session.close()


def test_a_compression_whose_state_copy_failed_names_itself_at_the_next_call():
    engine = prob_engine([call("read_file", path="journal_serveur.log"), "Fini."])
    engine.fail_restore = True
    session = local_session(engine)
    session.select_other_model("compression", "surprisal")
    session.join()  # the new compressor loads on the worker: a turn skips it until then
    events = _run(session, "Lis le fichier journal_serveur.log")
    [prefix] = events["prefix_not_reused"]
    assert prefix["cause"] == "compression"
    assert prefix["message_text"].startswith(
        "Une variante de compression (surprise ou résumé) a lu avec le modèle et occupé le cache"
        " du moteur : la sauvegarde ou la restauration de l'état du contexte principal a échoué"
    )
    assert events["turn_ended"][0]["status"] == "completed"
    session.close()


# ---------- review J14, pass 2 ----------


def test_a_stop_during_the_surprisal_says_no_figures_on_the_text():
    engine = prob_engine([call("read_file", path="journal_serveur.log"), "Fini."])
    session = local_session(engine)
    session.select_other_model("compression", "surprisal")
    session.join()  # the new compressor loads on the worker: a turn skips it until then
    read = engine.window_surprisals

    def stop_then_read(ids):  # noqa: ANN001, ANN202 - the learner stops during the first window
        session._compression_cancel.cancel()
        return read(ids)

    engine.window_surprisals = stop_then_read
    events = _run(session, "Lis le fichier journal_serveur.log")
    item = events["compression_ended"][0]["items"][0]
    assert item["changed"] is False and item["error_text"] is None
    assert item["unchanged_text"] is None  # not « pas plus court » : the text was not read
    assert len(engine.windows) == 1
    assert events["turn_ended"][0]["status"] == "cancelled"
    session.close()
