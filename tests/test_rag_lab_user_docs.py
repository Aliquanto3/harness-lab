"""« Mes documents » in the RAG workshop (Q2): what a chain reads, where its indexes go, what an
erasure stops and deletes. What never leaves to a cloud model is in `test_rag_lab_cloud_copy`."""

from __future__ import annotations

import base64
import threading

import pytest
from test_rag_lab import QUESTION, ended, ready, run, run_status, stage, wait_idle
from test_rag_lab_no_index import index, lab, preset  # noqa: F401 (fixture)

from harness_lab import config
from harness_lab.config import LOCAL_OWNER
from harness_lab.messages import render
from harness_lab.models.engine import CancelToken
from harness_lab.rag import lab as rag_lab
from harness_lab.rag import user_docs, workcopy
from harness_lab.session.app_session import AppSession, SendRefused
from harness_lab.trace.journal import get_journal

MENTION = "document de l'apprenant, non fiable"
CHESTS = "Le coffre de Zorglub est au sous-sol, à côté des archives. " * 12
SHIPS = "La navette de Bulgroz part du quai sept chaque mardi matin. " * 12


def add(session: AppSession, name: str, text: str) -> str:
    data = base64.b64encode(text.encode("utf-8")).decode("ascii")
    return session.import_user_doc(name, data)["doc_id"]


def user_chain(session: AppSession, key: str = "dense") -> rag_lab.Pipeline:
    chain = preset(session, key)
    chain.corpus = "user"
    return chain


def files() -> list[str]:
    root = config.user_docs_dir(LOCAL_OWNER)
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def refused(call) -> str:  # noqa: ANN001
    with pytest.raises(SendRefused) as raised:
        call()
    return render(raised.value.reason_text, "fr")


def test_without_a_document_the_chain_is_refused_with_its_reason(index):  # noqa: F811
    session = lab(index)
    reason = "« Mes documents » est vide : importez un document, ou choisissez le corpus Exemplia."
    chain = user_chain(session)
    assert refused(lambda: session.run_rag_lab(QUESTION, chain)) == reason
    assert session.state == "idle"
    refusals = session.validate_rag_lab(chain)["refusals"]
    assert [(r["stage_id"], render(r["reason_text"], "fr")) for r in refusals] == [(None, reason)]
    add(session, "coffre.txt", CHESTS)
    assert session.validate_rag_lab(chain)["refusals"] == []
    session.close()


def test_a_chain_reads_the_two_documents_and_marks_each_excerpt(index):  # noqa: F811
    session = lab(index)
    ids = {add(session, "coffre.txt", CHESTS), add(session, "navette.md", SHIPS)}
    events = run(session, "Où est le coffre ?", user_chain(session))
    assert run_status(events) == "ok"
    started = next(e.payload for e in events if e.kind == "rag_lab_run_started")
    assert started["corpus"] == "user"
    chunking = ended(events, "chunking")
    assert chunking["input_text"] == "2 documents de « Mes documents »."
    assert "« Mes documents », découpés pour cette exécution" in chunking["output_text"]
    assert chunking["chunks"] and all(c["untrusted"] for c in chunking["chunks"])
    for kind in ("vector_search", "context"):
        payload = ended(events, kind)
        rows = payload["items"] + payload["dropped"]
        assert rows and {i["doc_id"] for i in rows} <= ids, kind
        assert all(i["untrusted"] is True for i in rows), kind
    context = ended(events, "context")["output_text"]
    assert "Exemplia" not in context
    assert session.rag_lab_state()["content"]["user_docs"]["untrusted_text"] == MENTION
    session.close()


def test_the_shipped_corpus_is_neither_marked_nor_mixed(index):  # noqa: F811
    session, _ = ready(index)
    own = add(session, "coffre.txt", CHESTS)
    events = run(session, QUESTION, preset(session, "dense"))
    started = next(e.payload for e in events if e.kind == "rag_lab_run_started")
    assert started["corpus"] == "shipped"
    items = ended(events, "vector_search")["items"]
    assert items and own not in {i["doc_id"] for i in items}
    assert not any(i["untrusted"] for i in items)
    session.close()


def test_a_changed_work_copy_is_not_read_with_the_users_documents(index):  # noqa: F811
    session = lab(index)
    own = add(session, "coffre.txt", CHESTS)
    copy = workcopy.apply(
        session._rag_content, workcopy.load("fr"), "modify", "mots_de_passe", "", "Poire. " * 40
    )
    workcopy.save(copy, "fr")
    events = run(session, QUESTION, user_chain(session))
    assert {i["doc_id"] for i in ended(events, "vector_search")["items"]} == {own}
    session.close()


@pytest.mark.parametrize("key", ["graphrag", "raptor", "llm_wiki"])
def test_the_structures_written_for_exemplia_say_it(index, key):  # noqa: F811
    session = lab(index)
    add(session, "coffre.txt", CHESTS)
    events = run(session, QUESTION, user_chain(session, key))
    assert run_status(events) == "ok"
    assert ended(events, "context")["warning_text"].startswith(
        "Les entités, résumés et concepts livrés viennent d'Exemplia : sur « Mes documents », "
        "cette structure est vide ou incomplète."
    )
    session.close()


def test_the_vectors_go_with_the_documents(index):  # noqa: F811
    """A real sqlite-vec file, under the owner's folder only; gone with one document or all."""
    session = lab(index)
    first = add(session, "coffre.txt", CHESTS)
    second = add(session, "navette.txt", SHIPS)
    shared = config.rag_lab_dir()
    before = sorted(shared.rglob("*")) if shared.is_dir() else []
    chain = user_chain(session)
    assert stage(chain, "vector_store").option == "sqlite_vec"
    run(session, QUESTION, chain)
    kept = files()
    assert any(f.startswith("rag_lab/") and f.endswith("index.sqlite") for f in kept)
    assert (sorted(shared.rglob("*")) if shared.is_dir() else []) == before
    report = session.erase_user_docs(first)
    assert [d["doc_id"] for d in report["documents"]] == [first]
    assert report["remaining"] == [] and files() == [f"{second}.json"]
    events = run(session, QUESTION, chain)  # computed again, from what is left
    assert {i["doc_id"] for i in ended(events, "vector_search")["items"]} == {second}
    report = session.erase_user_docs()
    assert report["remaining"] == [] and len(report["files"]) == len(kept) - 1
    assert not config.user_docs_dir(LOCAL_OWNER).exists()
    session.close()


def held_in_embedding(session: AppSession) -> tuple[threading.Event, threading.Event]:
    """The run stops in the computation of the vectors until it is let go."""
    reached, go = threading.Event(), threading.Event()
    original = session._rag_lab_embedder

    def embedder(option, loans):  # noqa: ANN001, ANN202
        lent = original(option, loans)
        real = lent.model

        class Slow:
            model_id, dims = real.model_id, real.dims

            def embed_queries(self, texts):  # noqa: ANN001, ANN202
                return real.embed_queries(texts)

            def embed_passages(self, texts):  # noqa: ANN001, ANN202
                reached.set()
                go.wait(20)
                return real.embed_passages(texts)

        lent.model = Slow()
        return lent

    session._rag_lab_embedder = embedder
    return reached, go


def test_erasing_during_a_run_stops_it_and_leaves_nothing(index):  # noqa: F811
    session = lab(index)
    add(session, "coffre.txt", CHESTS)
    reached, go = held_in_embedding(session)
    mark = get_journal().last_seq()
    session.run_rag_lab(QUESTION, user_chain(session))
    assert reached.wait(20)
    reports: list[dict] = []
    eraser = threading.Thread(target=lambda: reports.append(session.erase_user_docs()))
    eraser.start()
    eraser.join(0.3)
    assert eraser.is_alive() and reports == []  # it waits for the run's files to be closed
    go.set()
    eraser.join(20)
    wait_idle(session)
    events = [e for e in get_journal().events_since(mark) if e.context_id == "rag_lab"]
    assert run_status(events) == "cancelled"
    assert reports[0]["remaining"] == []
    assert not config.user_docs_dir(LOCAL_OWNER).exists()
    session.close()


def test_an_erasure_that_cannot_wait_is_finished_by_the_run(index, monkeypatch):  # noqa: F811
    session = lab(index)
    monkeypatch.setattr(session, "USER_DOCS_STOP_S", 0.01)
    add(session, "coffre.txt", CHESTS)
    reached, go = held_in_embedding(session)
    session.run_rag_lab(QUESTION, user_chain(session))
    assert reached.wait(20)
    session.erase_user_docs()
    left = user_docs.lab_dir(LOCAL_OWNER)  # what a step under way may still write
    left.mkdir(parents=True)
    (left / "vectors.npy").write_bytes(b"x")
    go.set()
    wait_idle(session)
    assert not left.exists() and session._user_docs_run is None
    session.close()


def test_an_unknown_document_stops_no_run(index):  # noqa: F811
    session = lab(index)
    add(session, "coffre.txt", CHESTS)
    reached, go = held_in_embedding(session)
    mark = get_journal().last_seq()
    session.run_rag_lab(QUESTION, user_chain(session))
    assert reached.wait(20)
    with pytest.raises(LookupError):
        session.erase_user_docs("0" * 32)
    go.set()
    wait_idle(session)
    events = [e for e in get_journal().events_since(mark) if e.context_id == "rag_lab"]
    assert run_status(events) == "ok"
    session.close()


def test_a_run_on_erased_documents_is_not_drawn_again(index):  # noqa: F811
    session = lab(index)
    own = add(session, "coffre.txt", CHESTS)
    run(session, QUESTION, user_chain(session))
    assert session.rag_lab_state()["last_run"][0]["payload"]["corpus"] == "user"
    session.erase_user_docs(own)
    assert session.rag_lab_state()["last_run"] == []
    run(session, QUESTION, preset(session, "dense"))
    session.erase_user_docs()
    assert session.rag_lab_state()["last_run"][0]["payload"]["corpus"] == "shipped"
    session.close()


def test_the_prompt_never_calls_them_exemplias(index):  # noqa: F811
    session = lab(index)
    add(session, "coffre.txt", CHESTS)
    for key in ("dense", "long_context"):
        events = run(session, QUESTION, user_chain(session, key))
        context = ended(events, "context")["output_text"]
        assert "importés par l'utilisateur" in context, key
        assert "Exemplia" not in context, key
    session.close()


def test_erasing_them_keeps_exemplias_cag_and_drops_theirs(index):  # noqa: F811
    session = lab(index)
    add(session, "coffre.txt", CHESTS)
    run(session, QUESTION, preset(session, "cag"))
    shipped = session._cag_cache
    assert shipped is not None and not shipped.private
    session.erase_user_docs()
    assert session._cag_cache is shipped
    add(session, "coffre.txt", CHESTS)
    run(session, QUESTION, user_chain(session, "cag"))
    assert session._cag_cache is not None and session._cag_cache.private
    session.erase_user_docs()
    assert session._cag_cache is None
    session.close()


def test_a_run_never_started_holds_no_erasure(index):  # noqa: F811
    session = lab(index)
    add(session, "coffre.txt", CHESTS)
    chain = user_chain(session)
    session._executor.shutdown(wait=True)
    with pytest.raises(RuntimeError):
        session.run_rag_lab(QUESTION, chain)
    assert session._user_docs_run is None
    assert len(session.erase_user_docs()["documents"]) == 1


def test_a_chain_that_lost_its_run_never_reads_exemplia(index):  # noqa: F811
    session = lab(index)
    add(session, "coffre.txt", CHESTS)
    texts = rag_lab.load_lab_content()
    catalog = session._rag_lab_catalog(texts)
    mark = get_journal().last_seq()
    chain = user_chain(session)
    session._run_rag_lab("lab9", QUESTION, chain, texts, catalog, CancelToken(), None)
    events = [e for e in get_journal().events_since(mark) if e.context_id == "rag_lab"]
    assert not [e for e in events if e.kind.startswith("rag_lab_")]
    assert session.state == "idle"
    session.close()


@pytest.mark.parametrize("store", ["sqlite_vec", "memory", "faiss", "lancedb"])
def test_no_store_keeps_a_file_of_erased_documents(index, store):  # noqa: F811
    """Each store closes its files at the end of a run: Windows deletes them at once."""
    session = lab(index)
    add(session, "coffre.txt", CHESTS)
    chain = user_chain(session)
    stage(chain, "vector_store").option = store
    try:
        events = run(session, QUESTION, chain)
    except SendRefused:
        session.close()
        pytest.skip(f"{store} is not installed here")
    assert run_status(events) == "ok"
    report = session.erase_user_docs()
    assert report["remaining"] == []
    assert not config.user_docs_dir(LOCAL_OWNER).exists()
    session.close()


def test_the_confirmation_says_what_the_journal_keeps_and_how_to_finish():
    """An erasure leaves the Journal of the session: the question itself says it."""
    said = {
        lang: rag_lab.load_lab_content(lang).user_docs.confirm_text for lang in ("fr", "en", "de")
    }
    for lang, (journal, restart) in {
        "fr": ("Le Journal garde en mémoire", "redémarrez ensuite HarnessLab"),
        "en": ("The Journal keeps in memory", "restart HarnessLab afterwards"),
        "de": ("Das Journal behält", "starten Sie HarnessLab danach neu"),
    }.items():
        assert journal in said[lang] and restart in said[lang], lang
