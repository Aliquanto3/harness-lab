"""G5: the « LLM nu » screen's structured-output demonstration: the same request answered
free then bound to a GBNF grammar, the grammar handed to the engine, the answer checked."""

from __future__ import annotations

import json
import re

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
        'string ::= "\\"" [^"\\\\\\x00-\\x1f]{1,30} "\\""\n'
        'integer ::= "0" | [1-9] [0-9]{0,2}\n'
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
        ('{"name": "Mimi", "age": 4, "color": "gris", "x": 1}', (True, [], [], False)),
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


def test_validate_reports_the_fields_outside_the_schema():
    check = llm_structured.validate('{"name": "Mimi", "age": 4, "color": "gris", "x": 1}')
    assert check["extra"] == ["x"] and check["valid"] is False
    assert llm_structured.validate(GOOD)["extra"] == []


def _grammar_regex(grammar: str) -> re.Pattern[str]:
    """The test's own reading of the (non-recursive) GBNF the module writes: literals, character
    classes, `{m,n}`, `?`, `|` and rule names, turned into one Python regex."""
    rules = dict(line.split(" ::= ", 1) for line in grammar.strip().splitlines())
    token = re.compile(
        r'"((?:\\.|[^"\\])*)"|(\[(?:\\.|[^\]\\])*\])|(\{\d+,\d+\}|\?)|(\|)|([a-z]+)|\s+'
    )

    def expand(name: str) -> str:
        out = []
        for match in token.finditer(rules[name]):
            literal, klass, repeat, bar, ref = match.groups()
            if literal is not None:
                text = literal.encode().decode("unicode_escape")
                out.append(re.escape(text))
            elif klass:
                out.append(klass)
            elif repeat:
                out.append(repeat)
            elif bar:
                out.append("|")
            elif ref:
                out.append(f"(?:{expand(ref)})")
        return "".join(out)

    return re.compile(expand("root"))


def test_every_answer_the_grammar_accepts_is_json():
    """Second-avis finding: `04` and a raw tab were in the grammar, `json.loads` refuses both."""
    pattern = _grammar_regex(llm_structured.GRAMMAR)
    assert pattern.fullmatch(GOOD.replace(", ", ","))
    for age in ("0", "4", "42", "999"):
        answer = '{"name":"Mimi","age":' + age + ',"color":"gris"}'
        assert pattern.fullmatch(answer) and llm_structured.validate(answer)["valid"]
    for age in ("04", "00", "1000", "-1"):
        assert not pattern.fullmatch('{"name":"Mimi","age":' + age + ',"color":"gris"}')
    for code in range(0x00, 0x250):  # every character the string rule lets through is JSON
        answer = '{"name":"' + chr(code) + '","age":4,"color":"gris"}'
        if pattern.fullmatch(answer):
            assert llm_structured.validate(answer)["valid"], hex(code)
        else:
            assert code < 0x20 or chr(code) in '"\\', hex(code)


def test_stop_between_the_two_calls_returns_cancelled_and_idle():
    class StopsAfterFree(FakeEngine):
        def complete(self, prompt_ids, stop, max_tokens, cancel, *, grammar=None, **kwargs):
            pieces = list(
                super().complete(prompt_ids, stop, max_tokens, cancel, grammar=grammar, **kwargs)
            )
            cancel.cancel()  # « Arrêter » during the free call
            return pieces

    engine = StopsAfterFree(outputs=["libre", GOOD])
    session = booted_session(engine)
    result = session.llm_structured()
    assert result["cancelled"] is True and engine.grammars == []
    assert session.state == "idle"


def test_a_failing_engine_is_refused_with_why_and_the_main_state_put_back():
    engine = FakeEngine(fail=True)
    session = booted_session(engine)
    with pytest.raises(SendRefused) as refused:
        session.llm_structured()
    assert "structured.failed" in str(refused.value.reason_text.key)
    assert session.state == "idle" and engine.restores == 1


def test_the_main_state_is_put_back_after_the_demonstration():
    engine = FakeEngine(outputs=["libre", GOOD])
    session = booted_session(engine)
    session.llm_structured()
    assert engine.snapshots >= 1 and engine.restores == 1


def test_refused_while_the_workshop_already_runs():
    session = booted_session(FakeEngine())
    with session._memory_lock, session._lock:
        session._lab_begin(False, False)
    with pytest.raises(SendRefused):
        session.llm_structured()
    assert session.state == "llm_lab"


def test_the_constrained_call_gets_the_grammar_and_the_free_one_does_not():
    engine = FakeEngine(outputs=["Un chat gris, Mimi, 4 ans.", GOOD])
    session = booted_session(engine)
    result = session.llm_structured()
    assert engine.grammars == [llm_structured.GRAMMAR]
    assert len(engine.calls) == 2 and engine.calls[0] == engine.calls[1]  # the same request
    assert result["free"] == "Un chat gris, Mimi, 4 ans."
    assert result["free_check"]["parsed"] is False
    assert result["constrained"] == GOOD
    assert result["check"] == {
        "parsed": True,
        "missing": [],
        "wrong_type": [],
        "extra": [],
        "valid": True,
    }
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


def test_llama_cpp_reads_the_grammar():
    """The in-process engine hands the grammar to `LlamaGrammar.from_string`: it must parse."""
    llama_cpp = pytest.importorskip("llama_cpp")
    assert llama_cpp.LlamaGrammar.from_string(llm_structured.GRAMMAR, verbose=False)
