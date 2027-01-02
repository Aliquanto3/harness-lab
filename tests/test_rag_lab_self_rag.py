"""Q7: Self-RAG in the RAG workshop, the `self_rag` preset.

A router that decides « search or not » (`search_gate`), dense search, the passage filter, the
generation, then the grounding check with `regenerate_once`: a sentence not grounded gives one
more generation with the passages kept and the instruction to stay within them, then a second
check; still not grounded, the workshop answers « je ne sais pas ». The models are fakes: the
NLI classifier of the decision tests (a claim with « licornes » is never grounded), the fake
reranker, and `FakeEngine` whose scripted outputs are the first and the second answer.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from test_rag import build
from test_rag_lab import QUESTION, run, run_status, stage
from test_rag_lab_decision import FakeClassifier, ready, with_stage
from test_rag_lab_generation import own_chain
from test_rag_lab_no_index import facts, summary

from harness_lab.rag import exposed
from harness_lab.rag import lab as rag_lab

GOOD = "Le télétravail est possible deux jours par semaine."
BAD = f"{GOOD} Les licornes votent."
ABSTAIN = "Je ne sais pas"


@pytest.fixture
def index(tmp_path) -> Path:
    path = tmp_path / "rag_index.sqlite"
    build(path)
    return path


class Gate(FakeClassifier):
    """The decision tests' classifier; `choice` answers the router's « search or not » by
    `search` (the probability of a search), the strategies as before."""

    def __init__(self, search: float = 0.9) -> None:
        super().__init__()
        self.search = search

    def choice(self, question, options):  # noqa: ANN001, ANN201
        if "search" in options:
            self.calls.append(("choice", question, dict(options)))
            return {"search": self.search, "no_search": 1 - self.search}, False
        return super().choice(question, options)


def self_rag(session, **checks: int) -> rag_lab.Pipeline:  # noqa: ANN001
    """The preset on its own index (chunks of 300 characters, the memory store)."""
    chain = session._rag_lab_catalog(rag_lab.load_lab_content()).preset_pipeline("self_rag")
    stage(chain, "chunking").params["chunk_max_chars"] = 300
    stage(chain, "vector_store").option = "memory"
    stage(chain, "grounding_check").params |= checks
    return chain


def opened(index: Path, *answers: str, search: float = 0.9):
    """A session whose model gives `answers` in turn (the last one repeated)."""
    session, _ = ready(index)
    gate = Gate(search)
    session._decision_classifier_factory = lambda model: gate
    session._engine.outputs = list(answers)
    return session, gate


def ended(events: list, kind: str) -> dict:
    """The stage's own `rag_lab_stage_ended` (its parts set apart)."""
    found = [
        e.payload
        for e in events
        if e.kind == "rag_lab_stage_ended"
        and e.payload["kind"] == kind
        and e.payload.get("part") is None
    ]
    assert len(found) == 1, (kind, len(found))
    return found[0]


def parts(events: list, part: str) -> dict:
    found = [
        e.payload
        for e in events
        if e.kind == "rag_lab_stage_ended" and e.payload.get("part") == part
    ]
    assert len(found) == 1, (part, len(found))
    return found[0]


def regenerations(events: list) -> list:
    return [e for e in events if e.payload.get("part") in ("regenerate", "recheck")]


# ---------- the preset, its settings, its family ----------


def test_the_preset_is_the_router_dense_search_the_filter_and_a_regenerating_check(index):
    session, _ = opened(index, GOOD)
    catalog = session._rag_lab_catalog(rag_lab.load_lab_content())
    chain = catalog.preset_pipeline("self_rag")
    assert [(s.kind, s.option) for s in chain.stages[3:-3]] == [
        ("router", "local"),
        ("vector_search", "cosine"),
        ("passage_filter", "local"),
    ]
    assert [(s.kind, s.option) for s in chain.stages[-3:]] == [
        ("context", "excerpts"),
        ("generation", "active"),
        ("grounding_check", "local"),
    ]
    assert stage(chain, "router").params["search_gate"] == 1
    assert stage(chain, "grounding_check").params["regenerate_once"] == 1
    assert rag_lab.check_pipeline(chain, catalog) is None
    assert rag_lab.PRESET_FAMILIES["search"] == ("dense", "hybrid", "rerank", "self_rag", "crag")
    shown = {p["id"]: p for p in session.rag_lab_state()["catalog"]["presets"]}
    preset = shown["self_rag"]
    assert preset["family"] == "search" and preset["available"]
    assert [(s["kind"], s["option"]) for s in preset["segment"]] == [
        ("router", "local"),
        ("vector_search", "cosine"),
        ("passage_filter", "local"),
    ]
    assert preset["checks"] == [
        {
            "kind": "grounding_check",
            "option": "local",
            "params": {"decision_threshold": 20, "judge_cascade": 0, "regenerate_once": 1},
        }
    ]
    assert shown["crag"]["checks"] == []
    refused = exposed.refusal(chain, catalog, 700, exposed.load_texts("fr"))
    assert refused is not None and refused.reason == "model_stage"
    session.close()


def test_the_settings_are_a_zero_or_a_one():
    assert rag_lab.BOUNDS["regenerate_once"] == rag_lab.BOUNDS["judge_cascade"] == (0, 1)
    assert rag_lab.BOUNDS["search_gate"] == (0, 1)
    for option in ("local", "cloud"):
        assert rag_lab.PARAMS[("grounding_check", option)] == (
            "decision_threshold",
            "judge_cascade",
            "regenerate_once",
        )
        assert rag_lab.PARAMS[("router", option)] == (
            "decision_threshold",
            "judge_cascade",
            "search_gate",
        )
        assert rag_lab.PARAMS[("passage_filter", option)] == (
            "decision_threshold",
            "judge_cascade",
        )


def test_a_regeneration_setting_out_of_its_bounds_is_refused(index):
    session, _ = opened(index, GOOD)
    catalog = session._rag_lab_catalog(rag_lab.load_lab_content())
    chain = self_rag(session, regenerate_once=2)
    reason, where = rag_lab.check_pipeline(chain, catalog)
    assert where == stage(chain, "grounding_check").id and "entre 0 et 1" in reason
    session.close()


# ---------- criterion 1: a sentence not grounded, one more generation ----------


def test_a_sentence_not_grounded_gives_one_more_generation_that_replaces_the_first(index):
    session, gate = opened(index, BAD, GOOD)
    events = run(session, QUESTION, self_rag(session))
    assert run_status(events) == "ok"
    assert ended(events, "generation")["output_text"] == BAD
    # The second generation: its own events under the grounding check, the passages kept
    # and the instruction to stay within them.
    second = parts(events, "regenerate")
    assert second["kind"] == "generation" and second["status"] == "ok"
    assert second["output_text"] == GOOD
    assert "t'en tenant strictement aux passages" in second["prompt_text"]
    assert QUESTION in second["prompt_text"]
    # The second check reads the second answer, every sentence grounded.
    recheck = parts(events, "recheck")
    assert recheck["kind"] == "grounding_check" and recheck["status"] == "ok"
    assert [d["verdict"] for d in recheck["decisions"]] == ["grounded"]
    grounding = ended(events, "grounding_check")
    assert [d["verdict"] for d in grounding["decisions"]] == ["grounded", "not_grounded"]
    info = grounding["self_rag"]
    assert info["outcome"] == "replaced"
    assert (info["first_answer"], info["second_answer"], info["final_answer"]) == (BAD, GOOD, GOOD)
    assert "sa réponse remplace la première" in grounding["output_text"]
    # The claims checked: the two of the first answer, then the one of the second.
    claims = [c[2]["claim"] for c in gate.calls if c[0] == "grounding"]
    assert claims == [GOOD, "Les licornes votent.", GOOD]
    # The regeneration costs a second generation and a second check, each in the query time,
    # counted once in the run's total.
    regenerated = [c for c in second["costs"] if c["phase"] == "query"]
    assert regenerated and sum(c["tokens"] or 0 for c in regenerated) > 0
    assert [c["kind"] for c in regenerated] == ["generation"]
    assert [c["phase"] for c in recheck["costs"]] == ["query"]
    spent = sum(
        c["tokens"] or 0
        for e in events
        if e.kind == "rag_lab_stage_ended"
        for c in e.payload["costs"]
        if c["phase"] == "query"
    )
    assert summary(events, "query")["tokens"] == spent
    first = sum(c["tokens"] or 0 for c in ended(events, "generation")["costs"])
    assert spent >= first + sum(c["tokens"] or 0 for c in regenerated)
    session.close()


def test_an_answer_fully_grounded_is_not_regenerated(index):
    session, _ = opened(index, GOOD, "jamais lue")
    events = run(session, QUESTION, self_rag(session))
    grounding = ended(events, "grounding_check")
    assert grounding["status"] == "ok" and grounding["self_rag"] is None
    assert not regenerations(events)
    session.close()


def test_without_the_setting_a_check_never_regenerates(index):
    session, _ = opened(index, BAD, GOOD)
    chain = with_stage(own_chain(session), "grounding_check", decision_threshold=50)
    events = run(session, QUESTION, chain)
    grounding = ended(events, "grounding_check")
    assert [d["verdict"] for d in grounding["decisions"]] == ["grounded", "not_grounded"]
    assert grounding["self_rag"] is None
    assert not regenerations(events)
    session.close()


# ---------- criterion 2: still not grounded, « je ne sais pas » ----------


def test_the_second_generation_still_not_grounded_ends_in_i_do_not_know(index):
    other = "Les dragons votent aussi. Les licornes votent."
    session, _ = opened(index, BAD, other)
    events = run(session, QUESTION, self_rag(session))
    assert run_status(events) == "ok"
    assert parts(events, "regenerate")["output_text"] == other
    recheck = parts(events, "recheck")
    assert "not_grounded" in [d["verdict"] for d in recheck["decisions"]]
    grounding = ended(events, "grounding_check")
    info = grounding["self_rag"]
    assert info["outcome"] == "abstained" and info["second_answer"] == other
    assert info["final_answer"].startswith(ABSTAIN)
    assert "je ne sais pas" in grounding["output_text"]
    # One regeneration, not more: a single generation part, a single second check.
    done = [e for e in regenerations(events) if e.kind == "rag_lab_stage_ended"]
    assert [e.payload["part"] for e in done] == ["regenerate", "recheck"]
    session.close()


def test_a_regeneration_without_a_model_keeps_the_first_answer_and_says_so(index):
    session, _ = opened(index, BAD)
    chain = self_rag(session)
    session._rag_lab_generate_original = session._rag_lab_generate
    calls = []

    def once(ask, cancel):  # noqa: ANN001, ANN202
        calls.append(ask.question)
        if len(calls) > 1:
            raise rag_lab.StageSkipped(rag_lab.Message("rag_lab.generation.no_model"))
        return session._rag_lab_generate_original(ask, cancel)

    session._rag_lab_generate = once
    events = run(session, QUESTION, chain)
    grounding = ended(events, "grounding_check")
    assert grounding["status"] == "ok"
    assert grounding["self_rag"]["outcome"] == "unavailable"
    assert grounding["self_rag"]["final_answer"] == BAD
    assert "Seconde génération impossible" in grounding["warning_text"]
    assert parts(events, "regenerate")["status"] == "skipped"
    session.close()


# ---------- the router decides « search or not » ----------


def test_the_router_not_to_search_gives_a_generation_without_any_passage(index):
    session, _ = opened(index, "Bonjour, je réponds sans document.", search=0.1)
    events = run(session, QUESTION, self_rag(session))
    assert run_status(events) == "ok"
    router = ended(events, "router")
    (decision,) = router["decisions"]
    assert decision["verdict"] == "no_search" and decision["author"] == "classifier"
    assert set(decision["probabilities"]) == {"search", "no_search"}
    assert "ne pas chercher" in router["output_text"]
    for kind in ("vector_search", "passage_filter"):
        left = ended(events, kind)
        assert left["status"] == "skipped" and "ne demande pas de recherche" in left["error_text"]
    assert ended(events, "context")["items"] == []
    generation = ended(events, "generation")
    assert generation["status"] == "ok"
    assert generation["output_text"] == "Bonjour, je réponds sans document."
    # No passage to check the answer against: the check is skipped, nothing regenerated.
    grounding = ended(events, "grounding_check")
    assert grounding["status"] == "skipped" and "Aucun passage" in grounding["error_text"]
    assert not regenerations(events)
    session.close()


def test_the_router_to_search_runs_the_chain_as_usual(index):
    session, _ = opened(index, GOOD, search=0.9)
    events = run(session, QUESTION, self_rag(session))
    (decision,) = ended(events, "router")["decisions"]
    assert decision["verdict"] == "search"
    assert ended(events, "vector_search")["status"] == "ok"
    assert ended(events, "passage_filter")["status"] == "ok"
    assert ended(events, "context")["items"]
    session.close()


def test_the_router_without_the_gate_is_system_ones_unchanged(index):
    session, _ = opened(index, GOOD)
    chain = self_rag(session)
    stage(chain, "router").params["search_gate"] = 0
    events = run(session, QUESTION, chain)
    router = ended(events, "router")
    assert router["status"] == "skipped" and "au moins deux" in router["error_text"]
    session.close()


def test_a_second_check_that_cannot_run_keeps_the_second_answer_and_says_so(index):
    session, gate = opened(index, BAD, GOOD)
    noul = gate.noul

    def failing(task, lang, state):  # noqa: ANN001, ANN202
        if state.get("claim") == GOOD and sum(c[0] == "grounding" for c in gate.calls) >= 2:
            raise RuntimeError("classifier down")
        return noul(task, lang, state)

    gate.noul = failing
    events = run(session, QUESTION, self_rag(session))
    assert run_status(events) == "ok"
    assert parts(events, "recheck")["status"] == "error"
    grounding = ended(events, "grounding_check")
    info = grounding["self_rag"]
    assert (info["outcome"], info["final_answer"]) == ("unchecked", GOOD)
    assert "Second contrôle impossible" in grounding["warning_text"]
    assert "sans être vérifiée" in grounding["output_text"]
    assert facts(grounding)["Réponse finale"] == "la seconde réponse, non vérifiée"
    session.close()
