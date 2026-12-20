"""G5: the « LLM nu » screen's structured-output demonstration: the same request answered
free then bound to a GBNF grammar, the grammar handed to the engine, the answer checked."""

from __future__ import annotations

import json

import pytest
from fake_engine import FakeEngine, booted_session
from test_cloud import Provider, _cloud_session, delta, sse
from test_llm_lab import ORIGIN, _web

from harness_lab import config
from harness_lab.session import llm_lab, llm_structured
from harness_lab.session.app_session import SendRefused

GOOD = '{"name": "Mimi", "age": 4, "color": "gris"}'


def test_grammar_lists_every_field_in_order_with_bounded_values():
    assert llm_structured.GRAMMAR == (
        'root ::= "{" ws "\\"name\\"" ws ":" ws string "," ws "\\"age\\"" ws ":" ws integer'
        ' "," ws "\\"color\\"" ws ":" ws string ws "}"\n'
        'string ::= "\\"" [^"\\\\\\n]{1,30} "\\""\n'
        "integer ::= [0-9]{1,3}\n"
        "ws ::= [ \\n]?\n"
    )


def test_grammar_refuses_a_type_it_does_not_know():
    schema = {"properties": {"x": {"type": "array"}}, "required": ["x"]}
    with pytest.raises(ValueError, match="unsupported type: array"):
        llm_structured.grammar_for(schema)


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (GOOD, (True, [], [], True)),
        ("Voici : " + GOOD, (False, [], [], False)),
        ("[1, 2]", (False, [], [], False)),
        ('{"name": "Mimi", "age": 4}', (True, ["color"], [], False)),
        ('{"name": "Mimi", "age": "4", "color": "gris"}', (True, [], ["age"], False)),
        ('{"name": "Mimi", "age": true, "color": 3}', (True, [], ["age", "color"], False)),
    ],
)
def test_validate_reads_the_answer_against_the_schema(answer, expected):
    check = llm_structured.validate(answer)
    assert (check["parsed"], check["missing"], check["wrong_type"], check["valid"]) == expected


def test_the_constrained_call_gets_the_grammar_and_the_free_one_does_not():
    engine = FakeEngine(outputs=["Un chat gris, Mimi, 4 ans.", GOOD])
    session = booted_session(engine)
    result = session.llm_structured()
    assert engine.grammars == [llm_structured.GRAMMAR]
    assert len(engine.calls) == 2 and engine.calls[0] == engine.calls[1]  # the same request
    assert result["free"] == "Un chat gris, Mimi, 4 ans."
    assert result["free_check"]["parsed"] is False
    assert result["constrained"] == GOOD
    assert result["check"] == {"parsed": True, "missing": [], "wrong_type": [], "valid": True}
    assert result["cancelled"] is False and result["grammar"] == llm_structured.GRAMMAR
    assert result["prompt"] == llm_lab.load_lab_content("fr").structured.g5_prompt_text
    assert session.state == "idle"


def test_a_broken_constrained_answer_is_reported_not_raised():
    session = booted_session(FakeEngine(outputs=["libre", '{"name": "Mimi"']))
    result = session.llm_structured()
    assert result["check"]["parsed"] is False and result["check"]["valid"] is False


def test_state_info_offers_the_demonstration_with_its_schema_and_grammar():
    info = booted_session(FakeEngine())._structured_info()
    assert info["available"] is True and info["reason_text"] is None
    assert info["schema"] == llm_structured.SCHEMA and info["grammar"] == llm_structured.GRAMMAR


def test_an_engine_without_grammar_is_refused_with_its_reason():
    class NoGrammar(FakeEngine):
        def complete(self, prompt_ids, stop, max_tokens, cancel, *, sampling=None, candidates=0):
            return super().complete(
                prompt_ids, stop, max_tokens, cancel, sampling=sampling, candidates=candidates
            )

    session = booted_session(NoGrammar())
    info = session._structured_info()
    assert info["available"] is False
    assert "ne sait pas imposer une grammaire" in str(session._text(info["reason_text"]))
    with pytest.raises(SendRefused):
        session.llm_structured()
    assert session.state == "idle"


def test_a_cloud_model_is_greyed_with_the_provider_named():
    session = _cloud_session("groq", Provider(sse(delta(content="ok"), delta("stop"))))
    info = session._structured_info()
    assert info["available"] is False
    assert "Groq" in session._text(info["reason_text"])
    with pytest.raises(SendRefused):
        session.llm_structured()


def test_routes_serve_the_state_and_the_demonstration():
    session = booted_session(FakeEngine(outputs=["libre", GOOD]))
    client = _web(session)
    lab = client.get("/api/llm_lab").json()
    assert lab["structured"]["available"] is True
    assert lab["content"]["structured"]["g5_title_text"] == "Imposer le format de la réponse"
    body = client.post("/api/llm_lab/structured", json={}, headers=ORIGIN).json()
    assert body["free"] == "libre" and body["check"]["valid"] is True
    assert json.loads(body["constrained"]) == {"name": "Mimi", "age": 4, "color": "gris"}


def test_route_refuses_with_409_and_the_reason_when_no_model():
    session = _cloud_session("groq", Provider(sse(delta(content="ok"), delta("stop"))))
    response = _web(session).post("/api/llm_lab/structured", json={}, headers=ORIGIN)
    assert response.status_code == 409 and "Groq" in response.json()["detail"]


def test_texts_exist_in_three_languages():
    for lang in config.LANGUAGES:
        text = llm_lab.load_lab_content(lang).structured
        assert text.g5_prompt_text and "{fields}" in text.g5_missing_text
