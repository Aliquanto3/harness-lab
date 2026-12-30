"""S11: the layers read on the learner's text, from the route to the memory: the session around
the real llama.cpp, the witness played by the small model shipped for the check."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import sys
import threading
import time
from types import SimpleNamespace

import httpx
import psutil
import pytest
from fake_engine import FakeEngine
from test_llm_lab import _web
from test_llm_witness import ORIGIN, _of, _run
from test_model_switch import _record_probe, _switch

from harness_lab import config
from harness_lab.models import layer_probe, layer_reader
from harness_lab.models.engine import LlamaCppEngine, Sampling
from harness_lab.models.gguf_meta import GGUFError
from harness_lab.models.load_registry import LLM_LAYERS, LLM_WITNESS, ModelChoice
from harness_lab.session import llm_layers, llm_witness
from harness_lab.session.app_session import AppSession, SendRefused
from harness_lab.trace.catalog import LlmLayersEndedPayload
from harness_lab.trace.journal import get_journal

MIB = 1024**2
NAME = "granite-4.0-350m-Q8_0.gguf"
KEPT = "Les phrases mesurées restent utilisables."
SAMPLING = Sampling(0.2, 5, 0.9, 0.05)


class Lab:
    """A session at rest, without an active model, whose witness is `layer_probe.gguf`."""

    def __init__(
        self,
        engine=None,  # noqa: ANN001
        *,
        budget_mb: int = 4000,
        file: bool = True,
        larger: dict[str, tuple[int, int]] | None = None,
    ) -> None:
        cfg = config.load_config()
        cfg.values["memory"] = {
            "budget_mode": "fixed", "budget_mb": budget_mb, "load_margin_mb": 0,
        }  # fmt: skip
        declared = cfg.values["llm_lab"]["witness"]
        data = layer_probe.MODEL.read_bytes()
        declared["files"] = [
            declared["files"][0] | {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        ]
        # S24: the larger models, the same file under other names, by id: (cost_mb, share_mb).
        cfg.values["llm_lab"]["layer_models"] = [
            {
                "id": id_, "label_text": f"{id_} (e2e)", "license": "Apache-2.0",
                "load_path": f"llm_lab/{id_}.gguf", "cost_mb": cost, "share_mb": share,
                "files": [declared["files"][0] | {"path": f"llm_lab/{id_}.gguf"}],
            }
            for id_, (cost, share) in (larger or {}).items()
        ]  # fmt: skip
        self.larger = {id_: config.models_dir() / f"llm_lab/{id_}.gguf" for id_ in larger or {}}
        for path in self.larger.values():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(layer_probe.MODEL, path)
        self.options: list[tuple[str, dict]] = []
        self.path = config.models_dir() / NAME
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if file:
            shutil.copy(layer_probe.MODEL, self.path)
        self.rss_mb = 200
        self.opened = 0

        def factory(path: str, n_ctx: int, **options):  # noqa: ANN003, ANN202
            self.opened += 1
            self.options.append((os.path.basename(path), options))
            return engine(path) if engine is not None else LlamaCppEngine(path, 256, **options)

        self.session = AppSession(cfg, engine_factory=factory, rss_fn=lambda: self.rss_mb * MIB)
        self.session.boot(None).result()

    def shown(self, id_: str) -> dict:
        return next(m for m in self.session.lab_state()["layer_models"] if m["id"] == id_)

    def read(self, text: str, model: str | None = None) -> dict:
        events = _run(self.session, lambda: self.session.llm_layers(text, model))
        (ended,) = _of(events, "llm_layers_ended")
        self.errors = _of(events, "harness_error")
        return ended

    @property
    def phrase(self) -> dict:
        return self.session.llm_layers_text()["phrases"][0]


@pytest.fixture
def make():
    labs = []

    def build(*args, **kw) -> Lab:  # noqa: ANN002, ANN003
        labs.append(Lab(*args, **kw))
        return labs[-1]

    yield build
    for lab in labs:
        lab.session.close()


@pytest.fixture
def passed(monkeypatch):
    """The child answers at once that all is well (one test runs the real one)."""
    _child(monkeypatch, "print('{\"ok\": true}')")


def _child(monkeypatch, code: str) -> None:  # noqa: ANN001
    monkeypatch.setattr(llm_layers, "probe_argv", lambda path: [sys.executable, "-c", code])


def _until(reached) -> None:  # noqa: ANN001
    """Waits for a state; the minute only ends a test that would never reach it."""
    deadline = time.monotonic() + 60
    while not reached():
        assert time.monotonic() < deadline
        time.sleep(0.02)


# ---------- the pure part ----------


@pytest.mark.parametrize(
    ("leads", "answer", "first", "changes"),
    [
        ([1, 2, 3], 3, 3, 2),
        ([3, 3, 3], 3, 1, 0),
        ([3, 2, 3, 3], 3, 3, 2),
        ([3, 3, 2], 3, None, 1),
        ([7], 7, 1, 0),
        ([7], 8, None, 0),
    ],
)
def test_settled_and_lead_changes(leads, answer, first, changes):
    assert llm_layers.settled(leads, answer) == first
    assert llm_layers.lead_changes(leads) == changes


def _document(leads: list[int], attention: list[float]) -> dict:
    """One layer; the output's two candidates (5, then 6) read the same."""
    frames = [SimpleNamespace(top=[(lead, 0.4)], groups=[0.31, 0.2]) for lead in leads]
    reading = SimpleNamespace(
        output=[(5, 0.31), (6, 0.2)], frames=frames, numbers=[[0.0]] * 3, attention=[attention]
    )
    pieces = lambda ids: [{5: b"\xf0", 6: b"\xf0", 9: b" x"}[i] for i in ids]  # noqa: E731
    return llm_layers.document("t", [9] * len(attention), reading, pieces, {"model": {}})


def test_the_leading_bar_is_named_by_its_token_not_by_its_text():
    document = _document([6, 5, 9], [0.5, 0.2, 0.3])
    assert document["film_groups"] == {"t1": ["\ufffd"], "t2": ["\ufffd"]}
    film = document["phrases"][0]["film"]
    assert [frame["lead"] for frame in film] == ["t2", "t1", None]
    assert film[0]["groups"] == {"t1": 0.31, "t2": 0.2} and film[0]["others"] == 0.49
    assert film[2]["top"] == [" x", 0.4]


@pytest.mark.parametrize("attention", [[1.0], [0.4, 0.6], [1.0, 0.0, 0.0]])
def test_without_any_arc_to_draw_the_look_is_null(attention):
    assert _document([5, 5, 5], attention)["phrases"][0]["layers"][0]["look"] is None


def test_from_three_tokens_the_look_is_the_recorded_one_s():
    look = _document([5, 5, 5], [0.5, 0.2, 0.3])["phrases"][0]["layers"][0]["look"]
    assert look == {"arcs": [[1, 0.4]], "main": 1}


def test_the_limit_is_the_reader_s():
    assert llm_layers.TOKEN_LIMIT == layer_reader.TOKEN_LIMIT == 64


# ---------- the contract ----------


def test_a_text_is_read_from_the_route_with_the_real_check(make):
    lab = make()
    client = _web(lab.session)
    check = client.get("/api/llm_lab/transformation/check").json()
    assert check == {"available": True, "reason_text": None, "token_limit": 64, "read": False}
    assert lab.opened == 0  # the witness is not loaded for it
    none = client.get("/api/llm_lab/transformation/text")
    assert (none.status_code, none.json()["detail"]) == (404, "Aucun texte lu pour l'instant.")

    mark = get_journal().last_seq()
    answer = client.post("/api/intentions/llm_layers", json={"text": "abcde"}, headers=ORIGIN)
    assert answer.status_code == 200, answer.text
    lab.session.join()
    (ended,) = _of(get_journal().events_since(mark), "llm_layers_ended")
    assert ended.pop("duration_ms") >= 0
    assert ended == {
        "request_id": answer.json()["request_id"],
        "model": "granite-4.0-350m-q8_0",
        "status": "completed",
        "token_count": 5,
        "message_text": "Texte lu : 5 sur 64 tokens au plus.",
        "figures_text": {"limit": "64", "token_count": "5"},
    }
    assert answer.json()["request_id"] == "llm1.layers"
    document = client.get("/api/llm_lab/transformation/text").json()
    assert document["live"] is True and document["file"] == NAME
    assert document["model"] == {
        "id": "granite-4.0-350m-q8_0",
        "name": "Granite 4.0 350M (IBM, GGUF Q8_0)",
        "layers": 3,
        "heads": 4,
        "width": 32,
        "vocabulary": 259,
    }
    (phrase,) = document["phrases"]
    assert phrase["prompt"] == "abcde" and phrase["tokens"] == list("abcde")
    assert (phrase["country_tokens"], phrase["city_tokens"], phrase["phases"]) == ([], [], [])
    assert (phrase["key_layers"], phrase["hidden"], document["similarity"]) == ({}, None, {})
    assert len(phrase["layers"]) == 3 and len(phrase["film"]) == 7
    assert list(document["film_groups"]) == ["t1", "t2", "t3", "t4", "t5"]
    assert phrase["answer"] == document["film_groups"]["t1"][0] == phrase["output"][0][0]
    assert phrase["film"][-1]["groups"]["t1"] == pytest.approx(phrase["answer_output"], abs=0.01)
    assert client.get("/api/llm_lab/transformation/check").json()["read"] is True
    assert lab.opened == 1


def test_the_output_is_the_step_s_and_its_candidates_are_kept(make, passed):
    lab = make()
    session = lab.session
    _run(session, lambda: session.llm_step("abcde", [], SAMPLING, True, engine="witness"))
    step = session.llm_distribution(0, SAMPLING)["candidates"]
    assert lab.read("abcde")["status"] == "completed"
    for (text, p), row in zip(lab.phrase["output"], step, strict=False):
        assert text == row["text"] or "\ufffd" in text  # « ⟨E8⟩ » there, for half a character
        assert p == pytest.approx(row["p"], abs=0.01)
    assert session.llm_distribution(0, SAMPLING)["candidates"] == step


def test_the_event_has_no_field_for_the_text():
    assert set(LlmLayersEndedPayload.model_fields) == {
        "request_id", "model", "status", "duration_ms", "token_count", "message_text",
        "figures_text",
    }  # fmt: skip


class Quoting(LlamaCppEngine):
    """A library whose error quotes the text it was given."""

    def tokenize(self, text: str) -> list[int]:
        raise RuntimeError(f"cannot cut {text}")


@pytest.mark.parametrize("fails", [False, True])
def test_the_text_goes_neither_to_the_journal_nor_to_the_logs(make, passed, caplog, capfd, fails):
    lab = make((lambda path: Quoting(path, n_ctx=256)) if fails else None)
    caplog.set_level(logging.DEBUG)
    secret = "zqxsentinelle"
    ended = lab.read(secret)
    assert ended["status"] == ("error" if fails else "completed")
    if fails:
        assert ended["message_text"] == f"La lecture des couches a échoué (RuntimeError). {KEPT}"
        assert [e["cause"] for e in lab.errors] == ["RuntimeError"]
    events = json.dumps([e.model_dump(mode="json") for e in get_journal().events_since(0)])
    out, err = capfd.readouterr()
    for place in (events, caplog.text, out, err):
        assert secret not in place


def test_sixty_four_tokens_pass_and_sixty_five_are_refused_whole(make, passed):
    lab = make()
    assert lab.read("a" * 64)["status"] == "completed"
    before = lab.session.llm_layers_text()
    ended = lab.read("b" * 65)
    assert (ended["status"], ended["token_count"]) == ("limit", 65)
    assert ended["message_text"] == (
        "Ce texte fait 65 tokens ; la limite est de 64. Raccourcissez-le à l'étape 1 : rien n'a "
        "été coupé ni lu."
    )
    assert lab.errors == []
    assert lab.session.llm_layers_text() is before
    assert lab.session.state == "idle"


@pytest.mark.parametrize(("text", "tokens"), [("a", ["a"]), (" ", [" "]), ("ab", ["a", "b"])])
def test_one_or_two_tokens_are_read_without_an_arc(make, passed, text, tokens):
    lab = make()
    assert lab.read(text)["status"] == "completed"
    assert lab.phrase["tokens"] == tokens
    assert [layer["look"] for layer in lab.phrase["layers"]] == [None] * 3


def test_a_cut_character_and_blanks_are_kept_as_they_are(make, passed):
    lab = make()
    assert lab.read("é\n<|im_end|>")["status"] == "completed"
    assert lab.phrase["tokens"][:3] == ["\ufffd", "\ufffd", "\n"]
    assert lab.phrase["prompt"] == "é\n<|im_end|>"


# ---------- refusals before the calculation ----------


def test_the_requests_refused_at_once(make, passed):
    lab = make(file=False)
    client = _web(lab.session)
    ask = lambda text: client.post(  # noqa: E731
        "/api/intentions/llm_layers", json={"text": text}, headers=ORIGIN
    )
    absent = ask("abc")
    assert absent.status_code == 409 and "n'est pas sur ce poste" in absent.json()["detail"]
    assert ask("").status_code == 422
    long = ask("zqxsentinelle" * 200)
    assert long.status_code == 422 and "zqx" not in long.text
    shutil.copy(layer_probe.MODEL, lab.path)
    lab.session.state, lab.session.reason_text = "turn", "Tour en cours."
    assert ask("abc").status_code == 409
    lab.session.state, lab.session.reason_text = "idle", None
    assert ask("abc").status_code == 200
    lab.session.join()
    assert lab.opened == 1


def test_no_memory_is_said_in_figures_and_the_witness_stays(make, passed):
    lab = make(budget_mb=1700)
    assert lab.read("abc")["status"] == "completed"
    before = lab.session.llm_layers_text()
    lab.rss_mb = 1501  # 200 more pass the budget; without the witness, they would not
    ended = lab.read("abcd")
    assert ended["status"] == "error"
    message = ended["message_text"].replace("\u202f", " ").replace("\u00a0", " ")
    for figure in ("la lecture des couches", "1 501", "200", "1 700"):
        assert figure in message
    assert lab.session._witness.loaded
    assert lab.session.llm_layers_text() is before
    lab.rss_mb = 1500
    assert lab.read("abcd")["status"] == "completed"  # nothing was kept against it
    assert lab.session._load_registry.granted(LLM_LAYERS) is None


# ---------- stops ----------


def _blocked(session: AppSession) -> threading.Event:
    """The worker held, so that a stop comes before the reading."""
    gate = threading.Event()
    session._executor.submit(gate.wait, 10)
    return gate


def test_a_stop_keeps_the_last_reading_and_the_next_one_works(make, passed):
    lab = make()
    lab.read("abc")
    before = lab.session.llm_layers_text()

    def stopped() -> None:
        gate = _blocked(lab.session)
        lab.session.llm_layers("abcd")
        lab.session.stop()
        gate.set()

    events = _run(lab.session, stopped)
    (ended,) = _of(events, "llm_layers_ended")
    assert (ended["status"], ended["message_text"]) == ("cancelled", "Lecture arrêtée.")
    assert _of(events, "harness_error") == []
    assert lab.session.llm_layers_text() is before
    assert lab.session.state == "idle"
    assert lab.session._load_registry.granted(LLM_LAYERS) is None
    assert lab.read("abcd")["status"] == "completed"


def test_a_stop_ends_the_child_too(make, monkeypatch, tmp_path):
    born = tmp_path / "pid"
    _child(
        monkeypatch,
        "import os, time\n"
        f"with open({str(born)!r}, 'w') as f: f.write(f'{{os.getpid()}}\\n')\n"
        "time.sleep(600)",
    )
    monkeypatch.setattr(llm_layers, "CHECK_TIMEOUT_S", 600.0)
    children: list[psutil.Process] = []
    lab = make()

    def stopped() -> None:
        lab.session.llm_layers("abcd")
        _until(lambda: born.exists() and born.read_text().endswith("\n"))
        children.append(psutil.Process(int(born.read_text())))
        lab.session.stop()

    events = _run(lab.session, stopped)
    assert _of(events, "llm_layers_ended")[0]["status"] == "cancelled"
    _until(lambda: not children[0].is_running())
    assert lab.opened == 0


def test_the_reset_forgets_the_reading(make, passed):
    lab = make()
    lab.read("abc")
    lab.session.reset()
    lab.session.join()
    assert lab.session.llm_layers_text() is None


def test_the_reading_is_forgotten_before_the_reset_is_said(make, passed):
    """Z7: a page asks again as soon as it gets `harness_reset`."""
    lab = make()
    lab.read("abc")
    seen: list[object] = []

    def said(envelope) -> None:  # noqa: ANN001
        if envelope.kind == "harness_reset":
            seen.append(lab.session.llm_layers_text())

    get_journal().subscribe(said)
    try:
        lab.session.reset()
    finally:
        get_journal().unsubscribe(said)

    assert seen == [None]


def test_a_witness_released_between_two_readings_is_loaded_again(make, passed):
    lab = make()
    lab.read("abc")
    assert lab.session._witness.release() is True
    assert lab.read("abc")["status"] == "completed"
    assert lab.opened == 2


# ---------- the check ----------


def _reason(lab: Lab) -> str | None:
    return _web(lab.session).get("/api/llm_lab/transformation/check").json()["reason_text"]


@pytest.mark.parametrize(
    ("code", "message"),
    [
        (
            """print('{"ok": false, "code": "interface", "detail": "l_out-0"}')""",
            "le moteur (llama-cpp-python {version}) a changé et ne se lit plus ici (l_out-0).",
        ),
        (
            """print('{"ok": false, "code": "weights", "detail": "q4_0"}')""",
            "cette page ne sait pas lire les poids de type q4_0 de ce fichier.",
        ),
        (
            "import os; print('{\"ok\": true}', flush=True); os._exit(9)",
            "la vérification du moteur s'est arrêtée brutalement (code 9).",
        ),
        ("import os; os._exit(7)", "la vérification du moteur s'est arrêtée brutalement (code 7)."),
    ],
)
def test_an_engine_that_changed_greys_the_button_and_the_sentences_stay(
    make, monkeypatch, code, message
):
    _child(monkeypatch, code)
    lab = make()
    expected = message.replace("{version}", llm_layers._version())
    assert _reason(lab) == f"Lecture des couches indisponible : {expected} {KEPT}"
    client = _web(lab.session)
    assert len(client.get("/api/llm_lab/transformation").json()["phrases"]) == 3
    refused = client.post("/api/intentions/llm_layers", json={"text": "abc"}, headers=ORIGIN)
    assert refused.status_code == 409 and expected in refused.json()["detail"]
    assert lab.opened == 0
    _child(monkeypatch, "print('{\"ok\": true}')")
    assert expected in _reason(lab)  # until a restart, or another file
    os.utime(lab.path, (1, 1))
    assert _reason(lab) is None


def test_a_check_too_long_is_asked_again(make, monkeypatch):
    _child(monkeypatch, "import time; time.sleep(60)")
    monkeypatch.setattr(llm_layers, "CHECK_TIMEOUT_S", 1.0)
    lab = make()
    assert _reason(lab) == (
        "La vérification du moteur a duré plus de 1 s : elle a été arrêtée et sera refaite à la "
        f"prochaine ouverture de ce pas. {KEPT}"
    )
    monkeypatch.setattr(llm_layers, "CHECK_TIMEOUT_S", 30.0)
    _child(monkeypatch, "print('{\"ok\": true}')")
    assert _reason(lab) is None


def test_the_requests_that_waited_for_a_check_too_long_get_its_answer(make, monkeypatch):
    children: list[str] = []

    def argv(path: str) -> list[str]:
        children.append(path)
        return [sys.executable, "-c", "import time; time.sleep(600)"]

    monkeypatch.setattr(llm_layers, "probe_argv", argv)
    monkeypatch.setattr(llm_layers, "CHECK_TIMEOUT_S", 1.0)
    lab = make()
    turn, waiting = threading.Lock(), set()

    class Turn:
        """The check's own lock, which says who waits for it."""

        def acquire(self, timeout: float) -> bool:
            waiting.add(threading.get_ident())
            return turn.acquire(timeout=timeout)

        def release(self) -> None:
            turn.release()

    lab.session._layers._checking = Turn()
    turn.acquire()
    answers: list[str] = []
    ask = lambda: answers.append(str(lab.session.llm_layers_check()["reason_text"]))  # noqa: E731
    threads = [threading.Thread(target=ask) for _ in range(3)]
    for thread in threads:
        thread.start()
    _until(lambda: len(waiting) == 3)
    turn.release()
    for thread in threads:
        thread.join()
    assert len(answers) == 3 and all("plus de 1 s" in answer for answer in answers)
    assert len(children) == 1


def test_a_file_that_could_not_be_read_is_tried_again(make, monkeypatch):
    _child(
        monkeypatch,
        """print('{"ok": false, "code": "unreadable", "detail": "PermissionError"}')""",
    )
    lab = make()
    assert _reason(lab) == (
        "Lecture des couches indisponible : le fichier du modèle témoin n'a pas pu être lu "
        "(PermissionError). Un autre programme l'utilise peut-être, ou il est incomplet : rouvrez "
        f"ce pas pour réessayer. {KEPT}"
    )
    _child(monkeypatch, "print('{\"ok\": true}')")
    assert _reason(lab) is None


def test_one_child_at_a_time_then_the_answer_is_kept(make, monkeypatch, tmp_path):
    log = tmp_path / "children"
    _child(
        monkeypatch,
        f"import time; open({str(log)!r}, 'a').write('x'); time.sleep(0.5);"
        " print('{\"ok\": true}')",
    )
    lab = make()
    answers: list[object] = []
    threads = [
        threading.Thread(target=lambda: answers.append(lab.session.llm_layers_check()["available"]))
        for _ in range(3)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert answers == [True] * 3 and log.read_text() == "x"


def test_a_request_without_a_check_runs_it_first(make, monkeypatch):
    _child(monkeypatch, "import os; os._exit(3)")
    lab = make()
    ended = lab.read("abc")
    assert ended["status"] == "error" and "(code 3)" in ended["message_text"]
    assert lab.opened == 0


# ---------- a reading that fails its check shows nothing ----------


def _shifted(path: str) -> LlamaCppEngine:
    """The engine opened on a copy whose table of words is moved by one row: the file on the
    disk is no longer what the engine computes with."""
    import llama_cpp

    table = layer_reader.Weights(layer_probe.MODEL, layer_reader.load_library(llama_cpp)).output
    data = bytearray(layer_probe.MODEL.read_bytes())
    end = table.offset + table.rows * table.row_bytes
    rows = data[table.offset : end]
    data[table.offset : end] = rows[table.row_bytes :] + rows[: table.row_bytes]
    other = config.models_dir().parent / "shifted.gguf"
    other.write_bytes(data)
    return LlamaCppEngine(str(other), n_ctx=256)


def test_a_failed_check_shows_nothing_and_greys_the_button(make, passed):
    lab = make(_shifted)
    ended = lab.read("abc")
    assert ended["status"] == "error"
    assert ended["message_text"].startswith(
        "Lecture des couches indisponible jusqu'au redémarrage : la lecture de contrôle ne redonne "
        "pas la sortie du moteur ("
    )
    assert lab.session.llm_layers_text() is None
    assert _reason(lab) == ended["message_text"]
    with pytest.raises(SendRefused, match="jusqu'au redémarrage"):
        lab.session.llm_layers("abc")
    assert lab.session.state == "idle"
    assert lab.session._load_registry.granted(LLM_LAYERS) is None
    assert lab.session._load_registry.granted(LLM_WITNESS) is not None


def test_an_engine_without_llama_cpp_is_said(make, passed):
    lab = make(lambda path: FakeEngine())
    ended = lab.read("abc")
    assert ended["message_text"] == (
        f"Lecture des couches indisponible : ce moteur ne donne pas accès à ses calculs. {KEPT}"
    )
    assert _reason(lab) == ended["message_text"]


def test_a_file_replaced_under_the_engine_is_not_read(make, passed):
    lab = make()
    lab.read("abc")
    before = lab.session.llm_layers_text()
    os.utime(lab.path, (1, 1))
    ended = lab.read("abcd")
    assert ended["message_text"] == (
        "Le fichier du modèle témoin a changé depuis son chargement. Relancez "
        "HarnessLab, puis réessayez."
    )
    assert lab.session.llm_layers_text() is before
    lab.session._witness.release()
    assert lab.read("abcd")["status"] == "completed"


@pytest.mark.parametrize("error", [PermissionError("locked"), GGUFError("cut")])
def test_a_file_that_closes_after_the_check_is_unreadable_then_read_again(
    make, passed, monkeypatch, error
):
    """Locked or cut between the check and the reading: said, and never kept."""
    lab = make()

    def refuse(path, *args, **kw):  # noqa: ANN001, ANN002, ANN003, ANN202
        raise error

    with monkeypatch.context() as patch:
        patch.setattr(layer_reader, "read_metadata", refuse)
        ended = lab.read("abc")
    assert ended["status"] == "error" and ended["message_text"] == (
        "Lecture des couches indisponible : le fichier du modèle témoin n'a pas pu être lu "
        f"({type(error).__name__}). Un autre programme l'utilise peut-être, ou il est incomplet : "
        f"rouvrez ce pas pour réessayer. {KEPT}"
    )
    assert _reason(lab) is None
    assert lab.read("abc")["status"] == "completed"


# ---------- S24: the larger models ----------

BOTH = {"moyen": (1400, 1100), "grand": (2700, 2200)}


def test_a_larger_model_reads_the_text_and_says_so(make):
    lab = make(larger=BOTH, file=False)  # without the witness too, the real check in its child
    client = _web(lab.session)
    path = "/api/llm_lab/transformation/check?model=moyen"
    assert client.get(path).json()["available"] is True
    mark = get_journal().last_seq()
    body = {"text": "abcde", "model": "moyen"}
    answer = client.post("/api/intentions/llm_layers", json=body, headers=ORIGIN)
    assert answer.status_code == 200, answer.text
    lab.session.join()
    (ended,) = _of(get_journal().events_since(mark), "llm_layers_ended")
    assert (ended["status"], ended["model"]) == ("completed", "moyen")
    document = lab.session.llm_layers_text()
    assert (document["model"]["id"], document["model"]["name"]) == ("moyen", "moyen (e2e)")
    assert (document["file"], document["model"]["layers"]) == ("moyen.gguf", 3)
    assert document["sha256"] == hashlib.sha256(layer_probe.MODEL.read_bytes()).hexdigest()
    assert (lab.shown("moyen")["state"], lab.shown("grand")["state"]) == ("loaded", "ready")
    assert lab.session.lab_state()["witness"]["state"] == "absent"
    # Another model chosen, refused before it reads: the reading keeps the name of its own.
    lab.larger["grand"].unlink()
    with pytest.raises(SendRefused):
        lab.session.llm_layers("abc", "grand")
    assert lab.session.llm_layers_text()["model"]["id"] == "moyen"


def test_only_the_larger_models_are_read_without_being_mapped(make, passed):
    lab = make(larger=BOTH)
    lab.read("abc")
    lab.read("abc", "grand")
    assert lab.options == [(NAME, {}), ("grand.gguf", {"use_mmap": False})]


def test_an_unknown_model_is_a_422_and_loads_nothing(make, passed):
    lab = make(larger=BOTH)
    client = _web(lab.session)
    body = {"text": "zqxsentinelle", "model": "autre"}
    for answer in (
        client.post("/api/intentions/llm_layers", json=body, headers=ORIGIN),
        client.get("/api/llm_lab/transformation/check?model=autre"),
    ):
        assert answer.status_code == 422
        assert answer.json()["detail"] == "Modèle inconnu de l'Atelier LLM."
    with pytest.raises(KeyError):
        lab.session.download_model("llm_layers:autre")
    assert lab.opened == 0 and lab.session.state == "idle"


@pytest.mark.parametrize(("budget_mb", "missing"), [(2900, None), (2899, "1"), (1600, "1 300")])
def test_the_missing_memory_is_said_to_the_megabyte_before_any_download(
    make, passed, budget_mb, missing
):
    """200 Mo of HarnessLab and 2 700 for the large model; the medium one fits from 1 600."""
    lab = make(larger=BOTH, budget_mb=budget_mb)
    lab.larger["grand"].unlink()
    shown = lab.shown("grand")
    assert lab.shown("moyen")["state"] == "ready"
    assert lab.session.lab_state()["witness"]["state"] == "ready"
    if missing is None:
        assert shown["state"] == "absent" and shown["download"]["target"] == "llm_layers:grand"
        assert "Apache-2.0" in shown["download"]["label_text"]
        assert "note_text" not in shown["download"]  # never a chat model
        return
    assert (shown["state"], shown["download"]) == ("refused", None)
    said = str(shown["reason_text"]).replace("\u202f", " ").replace("\u00a0", " ")
    assert said == (
        f"grand (e2e) ne tient pas dans la mémoire prévue pour HarnessLab : il manque {missing} "
        "Mo. Désactivez une brique ou relevez [memory] budget_mb dans settings.json."
    )


def test_a_part_of_a_megabyte_lacking_is_one_megabyte(make, passed):
    lab = make(larger=BOTH, budget_mb=2900)
    lab.session._load_registry._rss = lambda: 200 * MIB + 1
    assert "il manque 1 Mo" in lab.shown("grand")["reason_text"]


def test_memory_taken_between_the_state_and_the_click_is_said_in_figures(make, passed):
    lab = make(larger=BOTH, budget_mb=2900)
    assert lab.shown("grand")["state"] == "ready"

    def ask() -> None:
        gate = _blocked(lab.session)
        lab.session.llm_layers("abc", "grand")
        lab.rss_mb = 210
        gate.set()

    (ended,) = _of(_run(lab.session, ask), "llm_layers_ended")
    assert ended["status"] == "error" and "il manque 10 Mo" in ended["message_text"]
    assert lab.opened == 0 and lab.session.state == "idle"
    assert lab.session._load_registry.granted("llm_lab.layer_model.grand") is None


def test_a_failure_of_one_model_leaves_the_others(make, passed, monkeypatch):
    lab = make(larger=BOTH)
    code = """print('{"ok": false, "code": "architecture", "detail": "llama"}')"""
    _child(monkeypatch, code)
    said = lab.session.llm_layers_check("grand")["reason_text"]
    assert str(said) == (
        "Lecture des couches indisponible : cette page ne sait pas lire un modèle d'architecture "
        f"llama. {KEPT}"
    )
    _child(monkeypatch, "print('{\"ok\": true}')")
    shown = lab.shown("grand")
    assert (shown["state"], str(shown["reason_text"])) == ("refused", str(said))
    assert lab.opened == 0
    with pytest.raises(SendRefused):
        lab.session.llm_layers("abc", "grand")
    assert lab.shown("moyen")["state"] == "ready"
    assert lab.read("abc", "moyen")["status"] == "completed"
    assert lab.read("abc")["status"] == "completed"


def test_a_larger_file_that_cannot_be_read_is_named_and_tried_again(make, monkeypatch):
    lab = make(larger=BOTH)
    _child(monkeypatch, """print('{"ok": false, "code": "unreadable", "detail": "OSError"}')""")
    said = str(lab.session.llm_layers_check("moyen")["reason_text"])
    assert "le fichier de moyen (e2e) n'a pas pu être lu (OSError)" in said
    assert "témoin" not in said and lab.shown("moyen")["state"] == "ready"
    _child(monkeypatch, "print('{\"ok\": true}')")
    assert lab.session.llm_layers_check("moyen")["available"] is True


def test_a_damaged_larger_file_is_never_loaded(make, passed):
    lab = make(larger=BOTH)
    data = bytearray(lab.larger["moyen"].read_bytes())
    data[-1] ^= 1
    lab.larger["moyen"].write_bytes(data)
    ended = lab.read("abc", "moyen")
    assert ended["status"] == "error" and ended["message_text"] == (
        "Le fichier de moyen (e2e) est abîmé ou n'est pas celui attendu (sha256 différent) : "
        "supprimez models/llm_lab/moyen.gguf, puis téléchargez-le de nouveau."
    )
    assert lab.opened == 0 and lab.shown("moyen")["state"] == "refused"
    lab.larger["moyen"].unlink()
    assert lab.shown("moyen")["state"] == "absent"


@pytest.mark.parametrize("when", ["sha256", "load"])
def test_a_stop_during_a_long_load_is_heard_and_nothing_is_an_error(
    make, passed, monkeypatch, when
):
    """« Arrêter » pressed while the file is checked, or while the model loads: what was begun
    ends, then the reading stops."""
    lab = make(larger=BOTH)
    stop = lambda: lab.session.stop()  # noqa: E731
    if when == "sha256":
        real = llm_witness.file_sha256
        monkeypatch.setattr(llm_witness, "file_sha256", lambda p: (stop(), real(p))[1])
    else:
        real_factory = lab.session._engine_factory
        lab.session._engine_factory = lambda *a, **kw: (stop(), real_factory(*a, **kw))[1]
    ended = lab.read("abc", "grand")
    assert (ended["status"], ended["message_text"]) == ("cancelled", "Lecture arrêtée.")
    assert lab.errors == [] and lab.session.state == "idle"
    assert lab.opened == (0 if when == "sha256" else 1)
    assert lab.shown("grand")["state"] == ("ready" if when == "sha256" else "loaded")
    monkeypatch.undo()


def test_every_model_of_the_workshop_is_closed_with_the_session(make, passed):
    lab = make(larger=BOTH, budget_mb=9000)
    for model in (None, "moyen", "grand"):
        assert lab.read("abc", model)["status"] == "completed"
    models = [lab.session._witness, *lab.session._layer_models.values()]
    assert all(m.loaded for m in models)
    lab.session.close()
    assert not any(m.loaded for m in models)
    assert not lab.session._load_registry.has_releasable


def test_the_active_model_can_change_after_a_large_reading(make, passed, tmp_path):
    """The large model read first, then the active model loaded beside it: its base held the
    large one's share. Once that one left, a switch that fits must not be refused."""
    engines: set[str] = set()

    class Weighed(FakeEngine):
        def close(self) -> None:
            engines.discard(self.name)

    lab = make(larger=BOTH, budget_mb=4000)
    real_factory = lab.session._engine_factory

    def factory(path: str, **options):  # noqa: ANN003, ANN202
        name = os.path.basename(path)
        if name in ("A.gguf", "B.gguf"):
            engine = Weighed()
            engine.name = name
            engines.add(name)
            return engine
        return real_factory(path, **options)

    lab.session._engine_factory = factory
    large = lab.session._layer_models["grand"]
    weigh = {"A.gguf": 300, "B.gguf": 3700}
    lab.session._load_registry._rss = lambda: (
        (200 + sum(weigh[n] for n in engines) + (2200 if large.loaded else 0)) * MIB
    )
    for name, cost in weigh.items():
        (tmp_path / name).write_bytes(b"x")
        _record_probe(str(tmp_path / name), rss_bytes=cost * MIB, kv_bytes_per_token=0)
    assert lab.read("abc", "grand")["status"] == "completed"
    _switch(lab.session, ModelChoice("file", str(tmp_path / "A.gguf")))
    assert large.loaded and engines == {"A.gguf"}  # beside it: 200 + 2 200 + 300
    assert large.release() is True
    _, status = _switch(lab.session, ModelChoice("file", str(tmp_path / "B.gguf")))
    assert status == "ok" and engines == {"B.gguf"}  # 200 + 3 700 within 4 000


def test_the_chosen_model_is_downloaded_once_asked_without_a_token(make):
    asked: list[httpx.Request] = []

    def hub(request: httpx.Request) -> httpx.Response:
        asked.append(request)
        return httpx.Response(200, content=layer_probe.MODEL.read_bytes())

    lab = make(larger=BOTH)
    lab.session._download_transport = httpx.MockTransport(hub)
    lab.larger["grand"].unlink()
    assert lab.shown("grand")["state"] == "absent" and asked == []
    said = lab.session.download_model("llm_layers:grand")
    assert str(said).startswith("Téléchargement du modèle grand (e2e) :")
    for thread in threading.enumerate():
        if thread.name == "harness-lab-download":
            thread.join(10)
    assert lab.larger["grand"].read_bytes() == layer_probe.MODEL.read_bytes()
    assert lab.shown("grand")["state"] == "ready"
    assert len(asked) == 1 and "authorization" not in asked[0].headers


def test_a_failed_download_is_told_under_the_model_s_own_target(make):
    """The page puts the failure on the model's line by the event's context and step."""
    lab = make(larger=BOTH)
    lab.session._download_transport = httpx.MockTransport(lambda _: httpx.Response(503))
    lab.larger["grand"].unlink()
    seq = get_journal().last_seq()
    lab.session.download_model("llm_layers:grand")
    _until(lambda: lab.session.state == "idle")
    (error,) = [e for e in get_journal().events_since(seq) if e.kind == "harness_error"]
    assert (error.context_id, error.step_id) == ("llm", "llm_layers:grand")
    assert "grand (e2e)" in error.payload["message_text"] and "503" in error.payload["cause"]
    assert lab.shown("grand")["state"] == "absent" and not lab.larger["grand"].exists()


# ---------- the real file ----------


REAL = [
    ("granite-4.0-1b-q4_k_m", "granite-4.0-1b-Q4_K_M.gguf"),
    ("granite-4.2-3b-q4_k_m", "granite-4.2-3b-Q4_K_M.gguf"),
]


@pytest.mark.model
@pytest.mark.parametrize(("id_", "name"), REAL)
def test_a_real_larger_model_names_the_capitals_within_its_cost(
    real_models_dir, monkeypatch, id_, name
):
    if not (real_models_dir / name).is_file():
        pytest.skip(f"{name} is not in HARNESS_LAB_TEST_MODELS_DIR")
    monkeypatch.setattr(config, "models_dir", lambda: real_models_dir)
    cfg = config.load_config()
    for entry in cfg.values["llm_lab"]["layer_models"]:  # the test folder is flat
        entry["load_path"] = os.path.basename(entry["load_path"])
        entry["files"] = [entry["files"][0] | {"path": entry["load_path"]}]
    cfg.values["memory"] = {"budget_mode": "fixed", "budget_mb": 8000, "load_margin_mb": 0}
    session = AppSession(cfg)
    session.boot(None).result()
    recorded = json.loads((config.content_dir() / "llm_transformation.json").read_text("utf-8"))
    try:
        before = session._load_registry.baseline()
        assert session.llm_layers_check(id_)["available"] is True
        for want, city in zip(recorded["phrases"], ("Paris", "Rome", "Madrid"), strict=True):
            events = _run(session, lambda want=want: session.llm_layers(want["prompt"], id_))
            (ended,) = _of(events, "llm_layers_ended")
            assert ended["status"] == "completed", ended["message_text"]
            document = session.llm_layers_text()
            (got,) = document["phrases"]
            assert document["model"]["id"] == id_ and len(got["film"]) == 81
            assert city.startswith(got["answer"].strip())
            last = dict(map(tuple, got["layers"][-1]["after_compute"]))
            assert last[got["answer"]] == pytest.approx(got["answer_output"], abs=0.01)
        added = (session._load_registry.baseline() - before) / MIB
        model = session._layer_models[id_].model
        assert model.share_mb <= added <= model.cost_mb
    finally:
        session.close()


@pytest.mark.model
def test_the_real_witness_reads_the_recorded_sentences(real_models_dir, monkeypatch):
    if not (real_models_dir / NAME).is_file():
        pytest.skip(f"{NAME} is not in HARNESS_LAB_TEST_MODELS_DIR")
    monkeypatch.setattr(config, "models_dir", lambda: real_models_dir)
    session = AppSession(config.load_config())
    session.boot(None).result()
    recorded = json.loads((config.content_dir() / "llm_transformation.json").read_text("utf-8"))
    try:
        assert session.llm_layers_check()["available"] is True
        for want in recorded["phrases"]:
            _run(session, lambda want=want: session.llm_layers(want["prompt"]))
            (got,) = session.llm_layers_text()["phrases"]
            assert (got["tokens"], got["answer"]) == (want["tokens"], want["answer"])
            for a, b in zip(got["layers"], want["layers"], strict=True):
                assert a["attention"] == pytest.approx(b["attention"], abs=0.01)
                for step in ("after_look", "after_compute"):
                    assert [w for w, _ in a[step]] == [w for w, _ in b[step]]
                    assert [p for _, p in a[step]] == pytest.approx(
                        [p for _, p in b[step]], abs=0.01
                    )
            assert [f["top"][0] for f in got["film"]] == [f["top"][0] for f in want["film"]]

        text = "Le chat dort sur le tapis du salon pendant que la pluie tombe sur le toit de la"
        events = _run(session, lambda: session.llm_layers(text))
        assert _of(events, "llm_layers_ended")[0]["token_count"] >= 18
        (got,) = session.llm_layers_text()["phrases"]
        assert len(got["layers"]) == 28 and len(got["film"]) == 57
        _run(session, lambda: session.llm_step(text, [], SAMPLING, True, engine="witness"))
        step = {c["text"]: c["p"] for c in session.llm_distribution(0, SAMPLING)["candidates"]}
        for word, p in got["output"]:
            assert p == pytest.approx(step[word], abs=0.01)
        last = dict(map(tuple, got["layers"][-1]["after_compute"]))
        assert last[got["answer"]] == pytest.approx(got["answer_output"], abs=0.01)
    finally:
        session.close()
