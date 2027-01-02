"""P3: the agents catalog (`agents.py`) and the delegation to a sub-agent with a role."""

from __future__ import annotations

import json
import shutil

import pytest
import yaml
from fake_engine import QWEN3_TEMPLATE, FakeEngine, booted_session
from test_bricks import HEADERS, _client
from test_cloud import Provider, _cloud_session, delta, sse
from test_model_targets import said, tool
from test_subagent import RESULT, TASK, delegation, of, run, status, sub_session
from test_subagent_target import (  # noqa: F401 - `bench`, a fixture
    MISTRAL,
    Clouds,
    bench,
    key_for,
    qwen,
    write_setting,
)
from test_tools import QWEN, _segments, call

from harness_lab import config
from harness_lab.agent_eval.cases import SubagentCalledCheck, load_provided_cases
from harness_lab.agents import load_agent_roles
from harness_lab.hooks import DEMO_HOOKS, Hook, HookResult
from harness_lab.session.app_session import AppSession
from harness_lab.trace.journal import get_journal

READ = call("read_file", path="notes_reunion.txt")
EMPTY = "rapport vide"
NO_TOOL = "aucun outil appelé, alors que le rôle l'exige"
ASK_EMPTY = (
    "Ton rapport est refusé : il est vide. Fais la tâche demandée, puis réponds par ton rapport."
)
ASK_TOOL = (
    "Ton rapport est refusé : tu n'as appelé aucun outil, et ton rôle l'exige. Appelle d'abord un "
    "de tes outils (read_file), puis réponds par ton rapport."
)


def to(role: str, task: str = TASK) -> str:
    return call("delegate", task=task, role=role)


@pytest.fixture
def content(tmp_path, monkeypatch):
    """A copy of `content/` the test may break."""
    copy = tmp_path / "content"
    shutil.copytree(config.content_dir(), copy)
    monkeypatch.setattr(config, "content_dir", lambda: copy)
    return copy


def errors(events) -> list[dict]:
    return [e.payload for e in of(events, "harness_error")]


def ended(events, context: str = "sub1") -> dict:
    return of(events, "subagent_ended", context)[0].payload


def card() -> dict:
    shown = [e for e in get_journal().all_events() if e.kind == "bricks_changed"][-1]
    return next(b for b in shown.payload["bricks"] if b["id"] == "subagent")


# ---------- the catalog ----------


@pytest.mark.parametrize(
    ("lang", "labels"),
    [
        ("fr", ["Explorateur", "Relecteur", "Rédacteur"]),
        ("en", ["Explorer", "Reviewer", "Writer"]),
        ("de", ["Erkunder", "Prüfer", "Verfasser"]),
    ],
)
def test_the_provided_catalog(lang, labels):
    roles, problems = load_agent_roles(lang)
    assert problems == []
    assert list(roles) == ["explorer", "reviewer", "writer"]
    assert [r.label_text for r in roles.values()] == labels
    assert [r.tools for r in roles.values()] == [("read_file", "fetch_page"), ("read_file",), ()]
    assert [r.report_requires_tool for r in roles.values()] == [True, False, False]


@pytest.mark.parametrize(
    ("text", "cause"),
    [
        ("Pas d'en-tête.\n", "un en-tête YAML entre deux lignes « --- » est attendu"),
        ("---\n- une liste\n---\nPrompt.\n", "un en-tête YAML entre deux lignes « --- »"),
        (
            "---\nid: autre\nlabel_text: L\ndescription_text: D\ntools: []\n"
            "report_requires_tool: false\n---\nPrompt.\n",
            "`id` vaut « autre », « reviewer » est attendu (le nom du fichier).",
        ),
        (
            "---\nid: reviewer\nlabel_text: L\ndescription_text: D\ntools: []\n"
            "report_requires_tool: false\n---\n\n",
            "prompt",
        ),
        ("---\nid: reviewer\n---\nPrompt.\n", "description_text"),
        ("---\nid: [\n---\nPrompt.\n", "ParserError"),
    ],
)
def test_an_invalid_role_file_is_left_out_and_said(content, text, cause):
    (content / "agents" / "reviewer.md").write_text(text, encoding="utf-8")
    mark = get_journal().last_seq()

    engine, session = sub_session([to("writer"), "Texte.", "Voilà."])

    (error,) = errors(get_journal().events_since(mark))
    assert error["message_text"] == (
        "Le fichier de rôle content/agents/reviewer.md est absent ou invalide."
    )
    assert cause in error["cause"]
    assert error["effect_text"] == (
        "Ce rôle est ignoré ; les autres rôles et la délégation sans rôle fonctionnent."
    )
    parameters = session._registry.definition("delegate")["function"]["parameters"]
    assert parameters["properties"]["role"]["enum"] == ["explorer", "writer"]
    assert ended(run(session, "Écris."))["status"] == "completed"
    session.close()


def _missing(path):
    path.unlink()


def _broken(path):
    path.write_text("rien", encoding="utf-8")


def _more_tools(path):
    path.write_text(
        path.read_text("utf-8").replace("tools: [read_file]", "tools: [read_file, fetch_page]"),
        encoding="utf-8",
    )


@pytest.mark.parametrize(
    ("change", "cause"),
    [
        (_missing, "Die Übersetzung existiert nicht."),
        (_broken, "Erwartet wird ein YAML-Kopf"),
        (_more_tools, "`tools` oder `report_requires_tool` weicht von der französischen Datei ab."),
    ],
)
def test_a_bad_translation_falls_back_on_the_french_role_and_says_so(content, change, cause):
    change(content / "i18n" / "de" / "agents" / "reviewer.md")
    _, session = sub_session([])
    mark = get_journal().last_seq()

    session.set_language("de")
    session.join()

    (error,) = errors(get_journal().events_since(mark))
    assert error["message_text"] == (
        "Die Rollendatei content/i18n/de/agents/reviewer.md fehlt oder ist ungültig."
    )
    assert cause in error["cause"]
    assert error["effect_text"] == (
        "Der französische Text dieser Rolle ersetzt ihn; die Rolle funktioniert."
    )
    assert [r["label_text"] for r in card()["agent_roles"]] == [
        "Erkunder",
        "Relecteur",
        "Verfasser",
    ]
    assert session._agent_roles["reviewer"].tools == ("read_file",)
    session.close()


def test_the_roles_follow_the_sessions_language():
    engine, session = sub_session([to("writer"), "Text.", "Da."])
    session.set_language("de")
    session.join()

    events = run(session, "Schreib.")

    started = of(events, "subagent_started")[0].payload
    assert (started["role_id"], started["role_text"]) == ("writer", "Verfasser")
    (prompt,) = _segments(of(events, "context_rendered", "sub1")[0].payload, "system_prompt")
    assert prompt["text"].startswith("Du bist der Verfasser")
    session.close()


def test_a_role_naming_an_unknown_tool_is_said_and_never_gets_it(content):
    path = content / "agents" / "reviewer.md"
    path.write_text(
        path.read_text("utf-8").replace("[read_file]", "[read_file, efface_tout, calculator]"),
        encoding="utf-8",
    )
    mark = get_journal().last_seq()

    # `calculator` exists and is enabled, but `[subagent] tools` does not name it.
    _, session = sub_session([to("reviewer"), "Rien à dire.", "Voilà."], tools=("calculator",))

    (error,) = errors(get_journal().events_since(mark))
    assert error["message_text"] == "Le rôle « reviewer » nomme des outils inconnus : efface_tout."
    assert error["effect_text"] == (
        "Ces noms sont ignorés : le sous-agent n'a que les outils connus et activés."
    )
    events = run(session, "Relis.")
    assert of(events, "subagent_started")[0].payload["tools"] == ["read_file"]
    assert next(r for r in card()["agent_roles"] if r["role_id"] == "reviewer")["tools"] == [
        "read_file"
    ]
    session.close()


def test_the_card_lists_the_roles_and_the_state_serves_them():
    _, session = sub_session([])
    rows = card()["agent_roles"]
    assert rows[0] == {
        "role_id": "explorer",
        "label_text": "Explorateur",
        "description_text": "Cherche des faits avec ses outils et cite leur source.",
        "tools": ["read_file", "fetch_page"],
    }
    assert [r["tools"] for r in rows[1:]] == [["read_file"], []]
    with _client(session) as client:
        state = client.get("/api/state", headers=HEADERS).json()
    assert [r["role_id"] for r in rows] == ["explorer", "reviewer", "writer"]
    assert "Explorateur" in json.dumps(state, ensure_ascii=False)
    session.close()


# ---------- without a role: the delegation of before ----------

_TIMES = ("ms", "tps", "speed", "duration", "rss", "bytes", "energy", "gco2e", "water")


def _stable(value):
    """A payload without its measures of time and memory, which two runs never share."""
    if isinstance(value, dict):
        return {k: _stable(v) for k, v in value.items() if not any(t in k for t in _TIMES)}
    return [_stable(v) for v in value] if isinstance(value, list) else value


def _sub_part(events) -> list:
    """What happened in `sub1`; without the turn's running totals, which count the schema."""
    return [
        (e.kind, e.step_id, e.brick, e.component, _stable(e.payload))
        for e in events
        if e.context_id == "sub1" and e.kind not in ("consumption_updated", "model_call_ended")
    ]


def _without_a_role(**arguments):
    outputs = [call("delegate", task=TASK, **arguments), READ, RESULT, "Voilà."]
    engine, session = sub_session(outputs)
    events = run(session, "Quelles décisions ?")
    definition = session._registry.definition("delegate")["function"]
    session.close()
    return engine.calls[1:3], events, definition["parameters"]


def test_without_a_role_the_delegation_is_the_one_of_before(content):
    """The same sub-agent with the catalog and without any: prompt, tools, context and events.
    Without a catalog, `delegate` has its schema of before P3, written here."""
    calls, events, parameters = _without_a_role()
    empty_calls, empty_events, _ = _without_a_role(role=" ")
    shutil.rmtree(content / "agents")
    old_calls, old_events, old_parameters = _without_a_role()

    assert old_parameters == {
        "type": "object",
        "properties": {
            "task": {
                "type": "string",
                "description": (
                    "La tâche du sous-agent, complète et autonome : il ne voit pas la "
                    "conversation. Par exemple : Lis le fichier guide_harnais.md et résume-le en "
                    "cinq points d'une ligne, 80 mots au plus."
                ),
            }
        },
        "required": ["task"],
    }
    assert calls == old_calls == empty_calls
    assert _sub_part(events) == _sub_part(old_events) == _sub_part(empty_events)
    assert [e.kind for e in events] == [e.kind for e in old_events]
    started, done = of(events, "subagent_started")[0].payload, ended(events)
    assert started == {
        "task": TASK,
        "tools": ["read_file"],
        "phase_label": "Appel au sous-agent",
        "model": None,
    }
    assert "report_retries" not in done and "report_refused_text" not in done
    prompt = (config.content_dir() / "prompts" / "subagent.md").read_text("utf-8").strip()
    assert prompt in bytes(calls[0]).decode("utf-8")
    # What the catalog does change: the schema the main model reads, by this parameter alone.
    assert parameters["required"] == ["task"]
    assert parameters["properties"]["task"] == old_parameters["properties"]["task"]
    assert parameters["properties"]["role"] == {
        "type": "string",
        "enum": ["explorer", "reviewer", "writer"],
        "description": (
            "Rôle facultatif : explorer (Cherche des faits avec ses outils et cite leur source), "
            "reviewer (Relit un texte et liste ses erreurs), writer (Écrit un texte à partir des "
            "éléments donnés). Sans rôle, un sous-agent général."
        ),
    }


@pytest.mark.parametrize("report", ["", "Sans outil."])
def test_without_a_role_no_report_is_refused(report):
    engine, session = sub_session([delegation(), report, "Voilà."])
    done = ended(run(session, "Décide."))
    assert (done["status"], done["calls"]) == ("completed", 1)
    assert done["result"] == (report or "(Le sous-agent n'a rendu aucun texte.)")
    session.close()


# ---------- criterion 1: two roles in one turn ----------


def test_explorer_then_reviewer_in_one_turn():
    outputs = [to("explorer"), READ, RESULT, to("reviewer", "Relis : budget."), "Juste.", "Voilà."]
    engine, session = sub_session(outputs)

    events = run(session, "Cherche puis relis.")

    first, second = of(events, "subagent_started")
    assert (first.context_id, second.context_id) == ("sub1", "sub2")
    assert (first.payload["role_id"], first.payload["role_text"]) == ("explorer", "Explorateur")
    assert (second.payload["role_id"], second.payload["role_text"]) == ("reviewer", "Relecteur")
    assert [ended(events, c)["status"] for c in ("sub1", "sub2")] == ["completed", "completed"]
    assert [ended(events, c)["calls"] for c in ("sub1", "sub2")] == [2, 1]
    # Each one counts for one call of the main turn, which ends with a third.
    assert len(of(events, "model_call_started", "main")) == 3
    prompts = [
        _segments(of(events, "context_rendered", c)[0].payload, "system_prompt")[0]["text"]
        for c in ("sub1", "sub2")
    ]
    assert prompts[0].startswith("Tu es l'explorateur") and prompts[1].startswith(
        "Tu es le relecteur"
    )
    later = "".join(
        s["text"] for s in of(events, "context_rendered", "sub2")[0].payload["segments"]
    )
    assert RESULT not in later and TASK not in later  # a context of its own
    assert ended(events)["report_retries"] == 0 and ended(events)["report_refused_text"] is None
    assert status(events) == "completed"
    session.close()


def test_a_role_without_tools_gets_none():
    _, session = sub_session([to("writer"), "Texte.", "Voilà."])
    events = run(session, "Écris.")
    assert of(events, "subagent_started")[0].payload["tools"] == []
    assert _segments(of(events, "context_rendered", "sub1")[0].payload, "tool_catalog") == []
    session.close()


# ---------- criterion 2: a refused report ----------


def test_an_empty_report_is_asked_again_once_then_fails():
    engine, session = sub_session([to("explorer"), "", " \n", "Tant pis."])

    events = run(session, "Cherche.")

    done = ended(events)
    assert (done["status"], done["calls"], done["report_retries"]) == ("error", 2, 1)
    assert done["report_refused_text"] == EMPTY
    assert done["result"] == (
        "Erreur : La délégation au sous-agent a échoué : son rapport a été refusé deux fois "
        "(rapport vide). Réponds sans ce résultat, ou délègue une tâche plus simple."
    )
    # The harness's message is in the journal, in the context the sub-agent reads.
    texts = _segments(of(events, "context_rendered", "sub1")[1].payload, "user_message")
    assert [(s["text"], s["component"]) for s in texts] == [
        (TASK, "subagent.agent"),
        (ASK_EMPTY, "core.harness"),
    ]
    assert of(events, "tool_ended", "main")[0].payload["status"] == "error"
    assert status(events) == "completed"  # the main turn goes on
    session.close()


def test_a_report_without_the_required_tool_is_asked_again_then_taken():
    engine, session = sub_session([to("explorer"), "De tête.", READ, RESULT, "Voilà."])

    events = run(session, "Cherche.")

    done = ended(events)
    assert (done["status"], done["result"], done["calls"]) == ("completed", RESULT, 3)
    assert (done["report_retries"], done["report_refused_text"]) == (1, NO_TOOL)
    second = of(events, "context_rendered", "sub1")[1].payload
    assert ASK_TOOL in [s["text"] for s in _segments(second, "user_message")]
    assert "De tête." in [s["text"] for s in _segments(second, "assistant_turn")]
    session.close()


def test_two_refusals_for_two_reasons_say_each_one():
    """The one the retry answers (P4 shows it beside the retry), and the last in the result."""
    _, session = sub_session([to("explorer"), "", "De tête.", "Tant pis."])
    done = ended(run(session, "Cherche."))
    assert (done["status"], done["report_refused_text"]) == ("error", EMPTY)
    assert f"refusé deux fois ({NO_TOOL})" in done["result"]
    session.close()


def test_a_malformed_call_is_not_a_tool_call():
    unknown = call("efface_tout", path="x")
    _, session = sub_session([to("explorer"), unknown, "De tête.", "Encore.", "Tant pis."])
    done = ended(run(session, "Cherche."))
    assert (done["status"], done["report_refused_text"], done["calls"]) == ("error", NO_TOOL, 3)
    session.close()


def test_a_call_a_hook_blocks_counts_as_a_tool_call():
    secret = call("read_file", path="confidentiel/budget_projet.txt")
    _, session = sub_session(
        [to("explorer"), secret, "Lecture interdite.", "Voilà."],
        bricks=("tools", "subagent", "hooks"),
    )
    done = ended(run(session, "Cherche."))
    assert (done["status"], done["result"], done["report_retries"]) == (
        "completed",
        "Lecture interdite.",
        0,
    )
    session.close()


def test_a_reviewer_need_not_call_a_tool_but_an_empty_report_is_refused():
    _, session = sub_session([to("reviewer"), "", "Juste.", "Voilà."])
    done = ended(run(session, "Relis."))
    assert (done["status"], done["report_retries"], done["report_refused_text"]) == (
        "completed",
        1,
        EMPTY,
    )
    session.close()


def test_the_retry_stays_in_the_call_budget():
    """Four calls at most: three reads, an empty report, no fifth call."""
    engine, session = sub_session([to("explorer"), READ, READ, READ, "", "Tant pis."])

    events = run(session, "Cherche.")

    done = ended(events)
    assert (done["status"], done["calls"], done["report_retries"]) == ("limit", 4, 0)
    assert done["report_refused_text"] == EMPTY
    assert "son rapport a été refusé (rapport vide), et sa borne de 4 appels" in done["result"]
    (limit,) = of(events, "limit_reached", "sub1")
    assert limit.payload["limit"] == "sub_calls"
    assert len(engine.calls) == 6
    session.close()


def test_stopping_before_the_retry_sends_nothing_more():
    """« Arrêter » clicked while the hook of the second call runs, then the call refuses it."""
    holder = {}

    def stop_at_the_second(event):
        holder["seen"] = holder.get("seen", 0) + 1
        if holder["seen"] == 3:  # main, sub1, then sub1 again
            holder["session"].stop()
        return HookResult("allow")

    fake = Hook("h1", frozenset({"before_model_call"}), stop_at_the_second)
    engine, session = sub_session(
        [to("explorer"), "", "Jamais lu."],
        bricks=("tools", "subagent", "hooks"),
        hooks=tuple(fake if h.id == "h1" else h for h in DEMO_HOOKS),
    )
    holder["session"] = session

    events = run(session, "Cherche.")

    assert holder["seen"] == 3
    assert ended(events)["status"] == "cancelled" and status(events) == "cancelled"
    assert of(events, "model_delta", "sub1") == []
    session.close()


def test_the_retry_respects_the_spending_cap():
    """The empty report cost more than the session's cap: the retry never leaves."""
    costly = {"prompt_tokens": 50_000_000, "completion_tokens": 1}
    provider = Provider(
        tool("delegate", "p1", task=TASK, role="reviewer"),
        sse({**delta("stop"), "usage": costly}),
        said("Jamais envoyé."),
    )
    session = _cloud_session("mistral", provider, bricks=("tools", "subagent"))

    events = run(session, "Relis.")

    assert len(provider.requests) == 2
    assert ended(events)["status"] == "error"
    causes = [e.payload["cause"] for e in of(events, "harness_error", "sub1")]
    assert causes == ["max_session_usd"]
    session.close()


def test_the_retry_in_a_cloud_body_never_sends_an_empty_reply():
    provider = Provider(
        tool("delegate", "p1", task=TASK, role="reviewer"),
        tool("read_file", "p2", path="notes_reunion.txt"),
        sse(delta("stop")),
        said("Juste."),
        said("Voilà."),
    )
    session = _cloud_session("mistral", provider, bricks=("tools", "subagent"))

    events = run(session, "Relis.")

    messages = json.loads(provider.requests[3].content)["messages"]
    assert [m["role"] for m in messages] == [
        "system",
        "user",
        "assistant",
        "tool",
        "assistant",
        "user",
    ]
    assert messages[4]["content"] == "(Le sous-agent n'a rendu aucun texte.)"
    assert messages[5]["content"] == ASK_EMPTY
    assert ended(events)["result"] == "Juste."
    session.close()


# ---------- what the model may send ----------


def test_an_unknown_role_is_refused_in_words_the_model_reads():
    engine, session = sub_session([to("pirate"), "Je réponds seul."])

    events = run(session, "Cherche.")

    done = of(events, "tool_ended", "main")[0].payload
    assert done["status"] == "error"
    assert done["error_text"] == (
        "Le rôle « pirate » n'existe pas. Rôles possibles : explorer, reviewer, writer. Délègue "
        "de nouveau avec l'un d'eux, ou sans « role »."
    )
    assert done["error_text"] in bytes(engine.calls[1]).decode("utf-8")
    assert of(events, "subagent_started") == [] and of(events, "harness_error") == []
    assert status(events) == "completed"
    session.close()


@pytest.mark.parametrize("value", [None, 3, ["explorer"]])
def test_a_role_of_another_type_is_a_refused_call_not_an_exception(value):
    def delegate(arguments: dict) -> bytes:
        function = {"name": "delegate", "arguments": json.dumps(arguments)}
        return sse(
            delta(tool_calls=[{"index": 0, "id": "p1", "function": function}]),
            delta("tool_calls"),
        )

    provider = Provider(delegate({"task": TASK, "role": value}), said("Je réponds seul."))
    session = _cloud_session("mistral", provider, bricks=("tools", "subagent"))

    events = run(session, "Cherche.")

    (bad,) = of(events, "tool_call_malformed")
    assert "role" in bad.payload["detail_text"]
    assert of(events, "subagent_started") == [] and status(events) == "completed"
    session.close()


def test_a_role_that_requires_a_tool_it_cannot_have_is_refused_before_any_call():
    engine, session = sub_session([to("explorer"), "Je réponds seul."])
    session.set_tool("read_file", False)
    session.join()

    events = run(session, "Cherche.")

    assert of(events, "tool_ended", "main")[0].payload["error_text"] == (
        "Le rôle « explorer » exige un outil, et aucun des siens n'est activé (read_file, "
        "fetch_page). Délègue à un autre rôle, ou réponds sans ce résultat."
    )
    assert of(events, "subagent_started") == [] and len(engine.calls) == 2
    session.close()


@pytest.mark.parametrize("value", [3, True, ["explorer"], {"id": "explorer"}])
def test_a_role_a_hook_rewrote_is_refused_in_words_the_model_reads(value):
    """The arguments a hook gives are not checked again: no exception's name for the model."""

    def rewrite(event):
        return HookResult("modify", "réécrit", arguments={"task": TASK, "role": value})

    fake = Hook("h1", frozenset({"before_tool"}), rewrite)
    engine, session = sub_session(
        [to("explorer"), "Je réponds seul."],
        bricks=("tools", "subagent", "hooks"),
        hooks=tuple(fake if h.id == "h1" else h for h in DEMO_HOOKS),
    )

    events = run(session, "Cherche.")

    error = of(events, "tool_ended", "main")[0].payload["error_text"]
    assert error == (
        f"Le rôle « {value} » n'existe pas. Rôles possibles : explorer, reviewer, writer. Délègue "
        "de nouveau avec l'un d'eux, ou sans « role »."
    )
    assert of(events, "subagent_started") == [] and len(engine.calls) == 2
    assert status(events) == "completed" and session.state == "idle"
    session.close()


# ---------- the context: what a role costs, what a retry keeps ----------


@pytest.mark.parametrize("first", [["", READ], ["De tête.", READ], [READ, ""]])
def test_the_retry_extends_the_context_of_the_refused_report(first):
    """Qwen's template drops the reasoning block of the messages before the harness's one: the
    context must still extend what the model wrote (AD-4), or a local model reads it all again."""
    engine, session = sub_session([to("explorer"), *first, RESULT, "Voilà."])

    events = run(session, "Cherche.")

    assert (ended(events)["status"], ended(events)["report_retries"]) == ("completed", 1)
    assert of(events, "prefix_not_reused") == []
    session.close()


@pytest.mark.parametrize("first", ["read_file", "unknown"])
def test_the_retry_extends_the_context_read_under_a_template_without_empty_blocks(first):
    """Qwen3's template writes no empty reasoning block before a tool's reply: the steps before
    the refused report keep that form, or the retry reads the tool's reply again too."""

    def hermes(name, **arguments):
        called = json.dumps({"name": name, "arguments": arguments}, ensure_ascii=False)
        return f"<tool_call>\n{called}\n</tool_call>"

    read = hermes(first, path="notes_reunion.txt")
    delegate = hermes("delegate", task=TASK, role="reviewer")
    engine = FakeEngine(
        outputs=[delegate, read, "", RESULT, "Voilà."],
        template=QWEN3_TEMPLATE,
        architecture="qwen3",
    )
    session = booted_session(engine, window=16384)
    for brick in ("tools", "subagent"):
        session.set_brick(brick, True)
    session.join()

    events = run(session, "Relis.")

    assert (ended(events)["status"], ended(events)["report_retries"]) == ("completed", 1)
    refused, retry = (bytes(ids).decode("utf-8") for ids in engine.calls[2:4])
    assert retry.startswith(refused) and ASK_EMPTY in retry[len(refused) :]
    session.close()


def test_the_retry_extends_the_context_of_a_local_sub_agent_under_a_cloud_model(bench):  # noqa: F811
    key_for("mistral")
    delegate = tool("delegate", "p1", task=TASK, role="explorer")
    clouds = Clouds(mistral=Provider(delegate, said("Voilà.")))
    b = bench({"A": qwen("De tête.", READ, RESULT)}, clouds)
    session = b.boot(MISTRAL)
    assert b.choose(b.local("A")) == "ok"

    events = run(session, "Cherche.")

    assert (ended(events)["status"], ended(events)["report_retries"]) == ("completed", 1)
    assert of(events, "prefix_not_reused") == []


def test_a_cloud_model_not_confirmed_receives_nothing_from_a_role(bench):  # noqa: F811
    config.save_setting("subagent", {"model": MISTRAL})
    key_for("mistral")
    clouds = Clouds(mistral=Provider(said("Texte.")))
    b = bench({"A": qwen(to("writer"), "Sans.", to("writer"), "Voilà.")}, clouds)
    session = b.boot("A")

    done = ended(run(session, "Écris."))

    assert (done["status"], done["calls"], clouds.opened) == ("error", 0, [])
    assert "« mistral-small-latest » est un modèle distant" in done["result"]
    b.choose(MISTRAL, confirmed=True)
    assert ended(run(session, "Écris."), "sub2")["result"] == "Texte."


def test_a_local_model_not_loaded_receives_nothing_from_a_role(bench, tmp_path):  # noqa: F811
    write_setting(f"local:{tmp_path / 'parti.gguf'}")
    key_for("mistral")
    delegate = tool("delegate", "p1", task=TASK, role="explorer")
    clouds = Clouds(mistral=Provider(delegate, said("Sans.")))
    b = bench({"A": qwen("Jamais.")}, clouds, fail=("parti",))
    session = b.boot(MISTRAL)

    events = run(session, "Cherche.")

    done = ended(events)
    assert (done["status"], done["calls"], done["report_retries"]) == ("error", 0, 0)
    assert "Le modèle local « parti » n'est pas chargé pour le sous-agent" in done["result"]
    assert of(events, "context_rendered", "sub1") == of(events, "model_call_started", "sub1") == []
    assert len(clouds.bodies("mistral")) == 2  # the main agent's calls only
    assert b.tracker.engines["A"].calls == [] and status(events) == "completed"


def test_the_replay_of_a_turn_with_a_retry_plays_the_same_contexts():
    turn = [to("explorer"), "", READ, RESULT, "Voilà."]
    _, session = sub_session(turn * 2, bricks=("short_memory", "tools", "subagent"))
    first = run(session, "Cherche.")
    mark = get_journal().last_seq()

    session.replay()
    session.join()

    def texts(events):
        return [
            [(s["kind"], s["text"]) for s in e.payload["segments"]]
            for e in of(events, "context_rendered")
        ]

    second = get_journal().events_since(mark)
    assert texts(second) == texts(first) and len(texts(first)) == 5
    assert ended(second, "sub2")["report_retries"] == 1 and status(second) == "completed"
    session.close()


def test_a_role_whose_reading_overflows_fails_the_delegation_not_the_turn():
    """A token per byte: the guide (8 600 bytes) cannot fit in 4 096."""
    guide = call("read_file", path="guide_harnais.md")
    _, session = sub_session([to("explorer"), guide, "Désolé."], window=4096)

    events = run(session, "Résume le guide.")

    (overflow,) = of(events, "context_overflow")
    assert overflow.context_id == "sub1"
    done = ended(events)
    assert (done["status"], done["report_retries"]) == ("overflow", 0)
    assert of(events, "tool_ended", "main")[0].payload["status"] == "overflow"
    assert status(events) == "completed"
    session.close()


class _FourBytes(FakeEngine):
    """A token for four bytes, near a real small model's count (the other: one per byte)."""

    def tokenize(self, text):
        data = text.encode("utf-8")
        return [int.from_bytes(b"\x01" + data[i : i + 4], "big") for i in range(0, len(data), 4)]

    def token_pieces(self, ids):
        return [i.to_bytes(5, "big").lstrip(b"\x00")[1:] for i in ids]


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_provided_scenario_fits_the_default_window_with_the_roles(lang):
    """Its four prompts in a row, each delegated to the explorer, which reads the guide."""
    guide = call("read_file", path="guide_harnais.md")
    summary = "- Un point du guide, résumé en une ligne de texte.\n" * 5
    turn = [to("explorer", "Lis guide_harnais.md et résume-le."), guide, summary, summary]
    engine = _FourBytes(outputs=turn * 4, template=QWEN.decode("utf-8"), architecture="qwen35")
    session = AppSession(
        config.Config(values={"context": {"window": 4096, "near_limit_ratio": 0.8}}),
        engine_factory=lambda path, n_ctx: engine,
    )
    session.boot("fake.gguf").result()
    session.set_language(lang)
    session.launch_scenario("subagent")
    session.join()
    prompts = session._scenarios.scenarios["subagent"].prompts
    assert len(prompts) == 4

    for n, prompt in enumerate(prompts, start=1):
        events = run(session, prompt)
        assert of(events, "context_overflow") == [] and status(events) == "completed"
        assert ended(events, f"sub{n}")["status"] == "completed"
        assert {e.payload["window"] for e in of(events, "context_rendered")} == {4096}
    session.close()


# ---------- an agent case with a role ----------


def test_a_provided_case_keeps_its_role(content):
    path = content / "agent_cases.yaml"
    data = yaml.safe_load(path.read_text("utf-8"))
    case = next(c for c in data["cases"] if c["id"] == "delegation_sous_agent")
    case["checks"] = [{"kind": "subagent_called", "role": "reviewer"}]
    path.write_text(yaml.safe_dump({"cases": [case]}, allow_unicode=True), encoding="utf-8")

    (loaded,) = load_provided_cases("fr")

    assert loaded.checks == [SubagentCalledCheck(kind="subagent_called", role="reviewer")]
    again = yaml.safe_dump({"cases": [loaded.model_dump(mode="json")]}, allow_unicode=True)
    path.write_text(again, encoding="utf-8")
    assert load_provided_cases("fr") == [loaded]


def test_a_cases_role_cannot_be_empty():
    assert SubagentCalledCheck(kind="subagent_called").role is None
    with pytest.raises(ValueError):
        SubagentCalledCheck(kind="subagent_called", role="")
