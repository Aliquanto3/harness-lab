"""H7: the read-only route `GET /api/guide/search` (no session state, journal, cache, spend,
counter nor engine touched)."""

from __future__ import annotations

import pytest
from fake_engine import FakeEngine, booted_session
from test_bricks import _client

from harness_lab import config, guide_search
from harness_lab.trace.journal import get_journal


@pytest.fixture(autouse=True)
def _fresh_caches():
    config.clear_content_caches()
    guide_search._index_for.cache_clear()
    yield
    config.clear_content_caches()
    guide_search._index_for.cache_clear()


def _session(language: str = "fr"):
    engine = FakeEngine(outputs=["Voilà."])
    return engine, booted_session(engine, values={"language": language})


def test_the_route_answers_in_the_sessions_language():
    _, session = _session()
    body = _client(session).get("/api/guide/search", params={"q": "qu'est-ce qu'un token ?"}).json()
    assert body["language"] == "fr"
    assert body["query"] == "qu'est-ce qu'un token ?"
    assert body["results"][0]["source"] == {"kind": "glossary", "key": "token", "term": "Token"}
    assert body["results"][0]["language"] == "fr"
    session.close()


@pytest.mark.parametrize("query", ["", "   ", "x" * 201])
def test_an_empty_or_too_long_question_is_refused(query):
    _, session = _session()
    response = _client(session).get("/api/guide/search", params={"q": query})
    assert response.status_code == 422
    session.close()


def test_a_question_of_200_characters_is_accepted_and_a_missing_one_refused():
    _, session = _session()
    client = _client(session)
    assert client.get("/api/guide/search", params={"q": "é" * 200}).status_code == 200
    assert client.get("/api/guide/search").status_code == 422
    session.close()


def test_a_question_touches_no_journal_spend_counter_cache_nor_engine():
    engine, session = _session()
    client = _client(session)
    before_state = client.get("/api/state").json()
    before_events = [e.model_dump() for e in get_journal().all_events()]
    for q in ("mémoire courte", "xyzzy", "cache de prompt"):
        assert client.get("/api/guide/search", params={"q": q}).status_code == 200
    assert [e.model_dump() for e in get_journal().all_events()] == before_events
    assert client.get("/api/state").json() == before_state
    assert engine.calls == []
    session.close()


def test_route_in_english_marks_the_guide_in_french():
    _, session = _session("en")
    body = _client(session).get("/api/guide/search", params={"q": "reranking"}).json()
    assert body["language"] == "en"
    languages = {r["source"]["kind"]: r["language"] for r in body["results"]}
    assert languages.get("glossary") == "en"
    assert all(r["language"] == "fr" for r in body["results"] if r["source"]["kind"] == "guide")
    session.close()
