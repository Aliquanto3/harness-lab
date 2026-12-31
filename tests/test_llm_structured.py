"""G5: the « LLM nu » screen's structured-output demonstration: the same request answered
free then bound to a GBNF grammar, the grammar handed to the engine, the answer checked."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading

import pytest
from fake_engine import FakeEngine, booted_session
from test_cloud import Provider, _cloud_session, delta, sse
from test_greenops import KWH, codecarbon  # noqa: F401 - a fixture
from test_llm_lab import ORIGIN, _web

from harness_lab import config
from harness_lab.session import llm_lab, llm_structured
from harness_lab.session.app_session import SendRefused
from harness_lab.trace.journal import get_journal
from harness_lab.web.app import STATIC_DIR

# In the CI, node missing is a failure (as tests/test_llm_around.py).
needs_node = pytest.mark.skipif(
    not shutil.which("node") and not os.environ.get("CI"), reason="node indisponible sur ce poste"
)
VALID = {"parsed": True, "missing": [], "wrong_type": [], "extra": [], "valid": True}
NOT_JSON = {"parsed": False, "missing": [], "wrong_type": [], "extra": [], "valid": False}
FAILED = "La démonstration de la sortie contrainte s'est interrompue sur une erreur."

GOOD = '{"name": "Mimi", "age": 4, "color": "gris"}'


def _run(session) -> tuple[str, list]:
    """The demonstration played to its end: its id, every event it emitted."""
    mark = get_journal().last_seq()
    request_id = session.llm_structured()
    session.join()
    return request_id, get_journal().events_since(mark)


def _ends(events) -> list[dict]:
    return [e.payload for e in events if e.kind == "llm_generation_ended"]


def _text(events, step: str) -> str:
    return "".join(e.payload["text"] for e in events if e.kind == "llm_token" and e.step_id == step)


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


class _Breaks(FakeEngine):
    """Three characters of the answers `broken` (their rank), then the engine fails."""

    def __init__(self, *broken: int, **kwargs) -> None:
        super().__init__(**kwargs)
        self.broken = broken

    def complete(self, prompt_ids, stop, max_tokens, cancel, *, grammar=None, **kwargs):
        rank = len(self.calls)
        pieces = super().complete(prompt_ids, stop, max_tokens, cancel, grammar=grammar, **kwargs)
        for at, fragment in enumerate(pieces):
            if rank in self.broken and at == 3:
                raise RuntimeError("moteur en panne")
            yield fragment


class _Stops(FakeEngine):
    """« Arrêter » asked during the answer `rank`, once three characters are out."""

    def __init__(self, rank: int, **kwargs) -> None:
        super().__init__(**kwargs)
        self.rank = rank

    def complete(self, prompt_ids, stop, max_tokens, cancel, *, grammar=None, **kwargs):
        rank = len(self.calls)
        pieces = super().complete(prompt_ids, stop, max_tokens, cancel, grammar=grammar, **kwargs)
        for at, fragment in enumerate(pieces, start=1):
            yield fragment
            if rank == self.rank and at == 3:
                cancel.cancel()


def test_the_two_answers_are_streamed_one_after_the_other_then_judged():
    session = booted_session(FakeEngine(outputs=["Un chat.", GOOD]))
    run, events = _run(session)
    kinds = [(e.step_id, e.kind) for e in events if e.kind.startswith("llm_")]
    free, bound = f"{run}.free", f"{run}.bound"
    assert kinds == [
        (free, "llm_generation_started"),
        *[(free, "llm_token")] * 8,
        (free, "llm_generation_ended"),
        (bound, "llm_generation_started"),
        *[(bound, "llm_token")] * len(GOOD),
        (bound, "llm_generation_ended"),
    ]
    assert _text(events, free) == "Un chat." and _text(events, bound) == GOOD
    indexes = [e.payload["index"] for e in events if e.kind == "llm_token" and e.step_id == free]
    assert indexes == list(range(8))
    first, second = _ends(events)
    assert (first["request_id"], first["status"], first["answer_tokens"]) == (free, "completed", 8)
    assert first["format_check"] == NOT_JSON
    assert second["status"] == "completed" and second["format_check"] == VALID
    # One job: the session enters `llm_lab` once and comes back to `idle` once, at the end.
    states = [e.payload["state"] for e in events if e.kind == "session_state"]
    assert states[0] == "llm_lab" and states[-1] == "idle" and states.count("idle") == 1


def test_the_first_fragments_are_out_before_the_answer_ends():
    halfway, resume = threading.Event(), threading.Event()

    class Waits(FakeEngine):
        def complete(self, prompt_ids, stop, max_tokens, cancel, *, grammar=None):
            for at, fragment in enumerate(
                super().complete(prompt_ids, stop, max_tokens, cancel, grammar=grammar)
            ):
                if at == 3 and len(self.calls) == 1:
                    halfway.set()
                    assert resume.wait(timeout=10)
                yield fragment

    session = booted_session(Waits(outputs=["libre", GOOD]))
    mark = get_journal().last_seq()
    run = session.llm_structured()
    try:
        assert halfway.wait(timeout=10)
        events = get_journal().events_since(mark)
        assert _text(events, f"{run}.free") == "lib" and _ends(events) == []
        assert session.state == "llm_lab"
        with pytest.raises(SendRefused):  # a second demonstration waits for this one
            session.llm_structured()
    finally:
        resume.set()
        session.join()
    assert _text(get_journal().events_since(mark), f"{run}.free") == "libre"


def test_stop_during_the_free_answer_keeps_its_text_without_a_verdict():
    engine = _Stops(0, outputs=[GOOD, GOOD])
    session = booted_session(engine)
    run, events = _run(session)
    first, second = _ends(events)
    assert _text(events, f"{run}.free") == GOOD[:3]
    assert first["status"] == "cancelled" and first["format_check"] is None
    # The second never started: no call, no fragment, no verdict.
    assert second["status"] == "cancelled" and second["format_check"] is None
    started = [e.step_id for e in events if e.kind == "llm_generation_started"]
    assert started == [f"{run}.free"] and engine.grammars == [] and len(engine.calls) == 1
    assert session.state == "idle" and engine.restores == 1


def test_stop_during_the_constrained_answer_leaves_the_free_one_s_verdict():
    session = booted_session(_Stops(1, outputs=["libre", GOOD]))
    run, events = _run(session)
    first, second = _ends(events)
    assert first["status"] == "completed" and first["format_check"] == NOT_JSON
    assert second["status"] == "cancelled" and second["format_check"] is None
    assert _text(events, f"{run}.bound") == GOOD[:3] and session.state == "idle"


def test_an_answer_that_fails_keeps_its_text_without_a_verdict_and_the_other_runs():
    engine = _Breaks(0, outputs=[GOOD, GOOD])
    session = booted_session(engine)
    run, events = _run(session)
    first, second = _ends(events)
    assert _text(events, f"{run}.free") == GOOD[:3]
    assert first["status"] == "error" and first["format_check"] is None
    assert first["message_text"] == FAILED
    assert second["status"] == "completed" and second["format_check"] == VALID
    errors = [e.payload["message_text"] for e in events if e.kind == "harness_error"]
    assert errors == [FAILED]
    assert session.state == "idle" and engine.restores == 1


def test_a_failing_engine_ends_both_answers_on_the_error():
    engine = FakeEngine(fail=True)
    session = booted_session(engine)
    _, events = _run(session)
    assert [(p["status"], p["format_check"], p["message_text"]) for p in _ends(events)] == [
        ("error", None, FAILED),
        ("error", None, FAILED),
    ]
    assert session.state == "idle" and engine.restores == 1


def test_an_answer_cut_at_the_limit_says_so_and_is_judged_as_received():
    session = booted_session(FakeEngine(outputs=["x" * 500, GOOD]))
    run, events = _run(session)
    first = _ends(events)[0]
    assert (first["status"], first["answer_tokens"]) == ("limit", llm_structured.MAX_TOKENS)
    assert len(_text(events, f"{run}.free")) == 160 and first["format_check"] == NOT_JSON


def test_a_second_run_has_its_own_id_and_text():
    session = booted_session(FakeEngine(outputs=["un", GOOD, "deux", GOOD]))
    one, _ = _run(session)
    two, events = _run(session)
    assert one != two and _text(events, f"{two}.free") == "deux"
    assert {e.step_id for e in events if e.kind == "llm_token"} == {f"{two}.free", f"{two}.bound"}


def test_the_main_state_is_put_back_after_the_demonstration():
    engine = FakeEngine(outputs=["libre", GOOD])
    session = booted_session(engine)
    _run(session)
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
    _, events = _run(session)
    assert engine.grammars == [llm_structured.GRAMMAR]
    assert len(engine.calls) == 2 and engine.calls[0] == engine.calls[1]  # the same request
    started = [e.payload for e in events if e.kind == "llm_generation_started"]
    prompt = llm_lab.load_lab_content("fr").structured.g5_prompt_text
    assert [p["prompt"] for p in started] == [prompt, prompt]
    assert started[0]["rendered"] == started[1]["rendered"] and prompt in started[0]["rendered"]
    assert started[0]["reserve"] == 160 and started[0]["sampling"]["source"] == "harness"


def test_a_broken_constrained_answer_is_reported_not_raised():
    session = booted_session(FakeEngine(outputs=["libre", '{"name": "Mimi"']))
    _, events = _run(session)
    assert _ends(events)[1]["format_check"] == NOT_JSON


def test_state_info_offers_the_demonstration_with_its_schema_and_grammar():
    info = booted_session(FakeEngine())._structured_info()
    assert info["available"] is True and info["reason_text"] is None
    assert info["schema"] == llm_structured.SCHEMA and info["grammar"] == llm_structured.GRAMMAR
    assert info["max_tokens"] == 160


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
    assert lab["content"]["structured"]["g5_imposed_title_text"] == "Ce qu'on impose"
    assert lab["content"]["structured"]["g5_answers_title_text"] == "Ce que le modèle répond"
    mark = get_journal().last_seq()
    body = client.post("/api/llm_lab/structured", json={}, headers=ORIGIN).json()
    session.join()
    events = get_journal().events_since(mark)
    assert body == {"request_id": _ends(events)[0]["request_id"].removesuffix(".free")}
    assert _text(events, f"{body['request_id']}.free") == "libre"
    assert json.loads(_text(events, f"{body['request_id']}.bound")) == {
        "name": "Mimi",
        "age": 4,
        "color": "gris",
    }


def test_route_refuses_with_409_and_the_reason_when_no_model():
    session = _cloud_session("groq", Provider(sse(delta(content="ok"), delta("stop"))))
    response = _web(session).post("/api/llm_lab/structured", json={}, headers=ORIGIN)
    assert response.status_code == 409 and "Groq" in response.json()["detail"]


def test_texts_exist_in_three_languages():
    for lang in config.LANGUAGES:
        text = llm_lab.load_lab_content(lang).structured
        assert text.g5_prompt_text and "{fields}" in text.g5_missing_text
        assert "{count}" in text.g5_limit_text


def test_llama_cpp_reads_the_grammar():
    """The in-process engine hands the grammar to `LlamaGrammar.from_string`: it must parse."""
    llama_cpp = pytest.importorskip("llama_cpp")
    assert llama_cpp.LlamaGrammar.from_string(llm_structured.GRAMMAR, verbose=False)


# ---------- U11: the page's own module (`static/llm-structured.js`), fed the session's events

PAGE = """
import { readFileSync } from "node:fs";

class Node {
  constructor() {
    this.children = []; this.own = ""; this.dataset = {}; this.attributes = {}; this.handlers = {};
    this.hidden = false; this.disabled = false; this.className = "";
    const names = new Set();
    this.classList = {
      add: (...n) => n.forEach((x) => names.add(x)),
      remove: (...n) => n.forEach((x) => names.delete(x)),
      toggle: (n, on) => (on ? names.add(n) : names.delete(n)),
      contains: (n) => names.has(n),
    };
  }
  get textContent() { return this.own + this.children.map((c) => c.textContent ?? c).join(""); }
  set textContent(value) { this.own = value; this.children = []; }
  set innerHTML(value) { throw new Error("innerHTML"); }
  setAttribute(name, value) { this.attributes[name] = value; }
  getAttribute(name) { return this.attributes[name] ?? null; }
  removeAttribute(name) { delete this.attributes[name]; }
  append(...nodes) { this.children.push(...nodes); }
  addEventListener(name, handler) { this.handlers[name] = handler; }
}
const root = new Node();
globalThis.document = {
  createElement: () => new Node(), addEventListener() {},
  getElementById: () => root,
};
const { createStructured } = await import("./llm-structured.js");
const { content, info, runs } = JSON.parse(readFileSync(0, "utf8"));
const find = (id, node = root) => {
  if (node.id === id) return node;
  for (const child of node.children) {
    const found = child instanceof Node ? find(id, child) : null;
    if (found) return found;
  }
  return null;
};
const text = (path, values = {}) =>
  path.split(".").reduce((o, k) => o?.[k], content)
    .replace(/\\{(\\w+)\\}/g, (all, k) => values[k] ?? all);
const store = { structured: info, pending: { structured: null }, session: { state: "idle" } };
let respond;
const costs = [];  // U9: what part D gives the table: [column labels, measures' ids]
const footprint = (node, columns, measures) =>
  costs.push([columns.map((c) => c.label), measures.map((m) => m.request_id.split(".")[1])]);
const page = createStructured({
  store, text, post: () => new Promise((resolve) => (respond = resolve)),
  refusalText: (answer) => answer.body.detail, busyReason: () => null,
  anyPending: () => store.pending.structured !== null, renderBusy: () => page.render(), stop() {},
  footprint,
});
page.render();
const answer = async (value) => { respond(value); await new Promise((r) => setTimeout(r)); };
const accept = (id) => answer({ ok: true, body: { request_id: id } });
const click = () => find("structured-button").handlers.click();
const look = () => {
  const lane = (id) => {
    const [, body, state, verdict] = find(id).children;
    const judged = ["is-valid", "is-invalid"].filter((n) => find(id).classList.contains(n));
    return [body.textContent, state.textContent, verdict.textContent, judged.join()];
  };
  return {
    free: lane("structured-free"), bound: lane("structured-bound"),
    status: find("structured-status").textContent, hidden: find("structured-lanes").hidden,
    pending: store.pending.structured,
  };
};
const out = [];
"""


def _page(tmp_path, script: str, *runs: list) -> list:
    """What `script` pushed in `out`, the shipped module fed the real events of `runs`."""
    for name in ("llm-structured.js", "reasons.js"):
        shutil.copy(STATIC_DIR / name, tmp_path / name)
    (tmp_path / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    (tmp_path / "page.js").write_text(
        PAGE + script + "\nconsole.log(JSON.stringify(out));\n", encoding="utf-8"
    )
    given = {
        "content": llm_lab.load_lab_content("fr").model_dump(),
        "info": {
            "available": True,
            "schema": llm_structured.SCHEMA,
            "grammar": llm_structured.GRAMMAR,
            "max_tokens": llm_structured.MAX_TOKENS,
        },
        "runs": [
            [
                {"kind": e.kind, "step_id": e.step_id, "payload": e.payload}
                for e in events
                if e.step_id and re.search(r"\.(free|bound)$", e.step_id)
            ]
            for events in runs
        ],
    }
    done = subprocess.run(
        [shutil.which("node") or "node", str(tmp_path / "page.js")],
        input=json.dumps(given),
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@needs_node
def test_page_writes_each_answer_as_it_comes_and_the_verdict_at_its_end(tmp_path):
    session = booted_session(FakeEngine(outputs=["\n <b>Mimi</b>", GOOD]))
    run, events = _run(session)
    seen = _page(
        tmp_path,
        f"""
click();
await accept({json.dumps(run)});
for (const e of runs[0]) {{ page.event(e); out.push(look()); }}
""",
        events,
    )
    free = [s["free"] for s in seen]
    assert free[0] == ["", "Réponse en cours d'écriture…", "", ""]
    assert free[3][0] == "<" and free[5][0] == "<b>"  # its first blanks dropped, HTML as text
    end = next(i for i, state in enumerate(free) if state[2])
    assert free[end] == [
        "<b>Mimi</b>",
        "",
        "Ce n'est pas du JSON : un programme ne pourrait pas la lire.",
        "is-invalid",
    ]
    # No verdict before the end; the second waits, empty, for the end of the first.
    assert all(s["free"][2:] == ["", ""] for s in seen[:end])
    assert all(
        s["bound"] == ["", "En attente de la fin de la réponse libre.", "", ""]
        for s in seen[: end + 1]
    )
    assert all(s["bound"][2] == "" and s["pending"] == run for s in seen[:-1])
    assert seen[-1] == {
        "free": free[end],
        "bound": [GOOD, "", "JSON valide : tous les champs du schéma sont présents.", "is-valid"],
        "status": "",
        "hidden": False,
        "pending": None,
    }


@needs_node
def test_page_says_an_answer_stopped_failed_or_cut_and_keeps_its_text(tmp_path):
    runs = [
        _run(booted_session(engine))
        for engine in (
            _Stops(0, outputs=[GOOD, GOOD]),
            _Breaks(0, outputs=[GOOD, GOOD]),
            FakeEngine(outputs=["x" * 500, GOOD]),
        )
    ]
    ids = json.dumps([run for run, _ in runs])
    stopped, failed, cut = _page(
        tmp_path,
        f"""
for (const [i, id] of {ids}.entries()) {{
  click();
  await accept(id);
  runs[i].forEach(page.event);
  out.push(look());
}}
""",
        *(events for _, events in runs),
    )
    kept = GOOD[:3]
    assert stopped["free"] == [kept, "Réponse arrêtée avant sa fin : pas de verdict.", "", ""]
    assert stopped["bound"] == ["", "Cette réponse n'a pas commencé.", "", ""]
    assert stopped["status"] == "Démonstration arrêtée : le texte déjà reçu reste affiché."
    assert failed["free"] == [kept, "Réponse interrompue par une erreur : pas de verdict.", "", ""]
    assert failed["bound"][3] == "is-valid"
    assert failed["status"] == f"La démonstration n'a pas pu aller au bout : {FAILED}"
    assert cut["free"][1] == (
        "Réponse coupée à 160 tokens, la longueur maximale de cette démonstration."
    )
    assert cut["free"][3] == "is-invalid" and cut["status"] == ""
    assert [s["pending"] for s in (stopped, failed, cut)] == [None, None, None]


@needs_node
def test_page_ends_an_answer_whose_end_never_came(tmp_path):
    """U11 review: back to `idle` without `llm_generation_ended`, nothing stays « en cours »."""
    run, events = _run(booted_session(FakeEngine(outputs=["libre", GOOD])))
    cut, late = _page(
        tmp_path,
        f"""
click();
await accept({json.dumps(run)});
runs[0].slice(0, 3).forEach(page.event); // started, then two fragments
page.settle();
out.push(look());
click();
await accept({json.dumps(run)});
runs[0].forEach(page.event);
page.settle(); // the usual `idle`, once both ends came: nothing changes
out.push(look());
""",
        events,
    )
    failed = "Réponse interrompue par une erreur : pas de verdict."
    assert cut == {
        "free": ["li", failed, "", ""],
        "bound": ["", "Cette réponse n'a pas commencé.", "", ""],
        "status": failed,
        "hidden": False,
        "pending": None,
    }
    assert late["free"][0] == "libre" and late["bound"][3] == "is-valid" and late["status"] == ""


@needs_node
def test_page_never_mixes_two_runs_nor_shows_another_tab_s(tmp_path):
    session = booted_session(FakeEngine(outputs=["un", GOOD, "deux", GOOD]))
    one, first = _run(session)
    two, second = _run(session)
    waiting, seen = _page(
        tmp_path,
        f"""
click();
await accept({json.dumps(one)});
runs[0].forEach(page.event);
click();
out.push(look());
// Before the POST says the second run's id: its first events, and late ones of the first.
runs[1].slice(0, 3).forEach(page.event);
runs[0].slice(1, 3).forEach(page.event);
await accept({json.dumps(two)});
runs[1].slice(3).forEach(page.event);
runs[0].forEach(page.event); // another run's, once this one is over
out.push(look());
""",
        first,
        second,
    )
    assert waiting["hidden"] is True and waiting["pending"] == "…"
    assert waiting["free"][0] == waiting["bound"][0] == waiting["bound"][2] == ""
    assert seen["free"][0] == "deux" and seen["bound"][0] == GOOD
    assert seen["bound"][3] == "is-valid" and seen["pending"] is None


@needs_node
def test_page_refused_says_why_and_frees_the_button(tmp_path):
    (seen,) = _page(
        tmp_path,
        """
click();
await answer({ ok: false, status: 409, body: { detail: "Un tour est en cours." } });
out.push(look());
""",
    )
    assert seen["status"] == "La démonstration n'a pas pu aller au bout : Un tour est en cours."
    assert seen["hidden"] is True and seen["pending"] is None


@needs_node
def test_page_only_the_verdict_and_the_status_are_live(tmp_path):
    """A screen reader never reads the fragments one by one."""
    (live,) = _page(
        tmp_path,
        """
const walk = (node) => [
  ...(node.attributes["role"] === "status" || node.attributes["aria-live"] ? [node.className] : []),
  ...node.children.filter((c) => c instanceof Node).flatMap(walk),
];
out.push(walk(root));
""",
    )
    verdict = "compare-lane-status structured-verdict"
    assert live == ["llm-status", verdict, verdict]


# ---------- U9: each answer's cost and footprint ----------


def test_each_answer_carries_its_footprint_and_is_counted_as_a_local_call(codecarbon):  # noqa: F811
    session = booted_session(FakeEngine(outputs=["libre", GOOD]))
    _, events = _run(session)
    wh = KWH * 1000
    for ended in _ends(events):
        assert ended["hosting"] == "local" and ended["impact_method"] == "codecarbon"
        assert ended["energy_wh_min"] == ended["energy_wh_max"] == pytest.approx(wh)
        assert ended["cost_in_usd"] is None and ended["cost_out_usd"] is None
    spent = [e.payload for e in events if e.kind == "consumption_updated"]
    assert spent[-1]["footprint"]["local"]["calls"] - spent[0]["footprint"]["local"]["calls"] == 1
    assert len(spent) == 2


def test_without_codecarbon_each_answer_says_why_it_has_no_footprint():
    _, events = _run(booted_session(FakeEngine(outputs=["libre", GOOD])))
    for ended in _ends(events):
        assert ended["hosting"] == "local" and ended["energy_wh_min"] is None
        assert "CodeCarbon" in ended["impact_note_text"]


def test_an_answer_that_gave_nothing_has_no_footprint(codecarbon):  # noqa: F811
    _, events = _run(booted_session(FakeEngine(fail=True)))
    assert [(p["hosting"], p["energy_wh_min"]) for p in _ends(events)] == [(None, None)] * 2
    assert not [e for e in events if e.kind == "consumption_updated"]


@needs_node
def test_page_gives_the_table_the_answers_that_reached_their_end(tmp_path):
    both = _run(booted_session(FakeEngine(outputs=["libre", GOOD])))
    half = _run(booted_session(_Stops(1, outputs=["libre", GOOD])))
    none = _run(booted_session(FakeEngine(fail=True)))
    seen = _page(
        tmp_path,
        f"""
for (const [i, id] of {json.dumps([run for run, _ in (both, half, none)])}.entries()) {{
  costs.length = 0;
  click();
  await accept(id);
  runs[i].forEach(page.event);
  out.push([...costs]);
}}
""",
        both[1],
        half[1],
        none[1],
    )
    # At each click the former table goes; at the second answer's end the new one.
    assert seen == [
        [[[], []], [["Réponse libre", "Réponse contrainte par la grammaire"], ["free", "bound"]]],
        [[[], []], [["Réponse libre"], ["free"]]],
        [[[], []], [[], []]],
    ]
