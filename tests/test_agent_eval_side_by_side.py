"""U7: a case's tries side by side: the steps of a try, their alignment, the tries that depart,
where a broken rule shows, and the cost and footprint summed without inventing a figure."""

from __future__ import annotations

import json

import pytest
from test_agent_eval_checks import J, case
from test_agent_eval_runs import env

from harness_lab.agent_eval import runs
from harness_lab.agent_eval.checks import rules_of
from harness_lab.agent_eval.runs import CaseResult
from harness_lab.agent_eval.side_by_side import measure, side_by_side, steps_of
from harness_lab.agent_eval.steps import broken_rules, mark_faults, read_steps

NEVER = {
    "kind": "argument_never",
    "tool": "read_file",
    "argument": "path",
    "contains": "rapport",
}
READ = {"kind": "tool_called", "tool": "read_file"}
DONE = {"kind": "turn_completed"}
CASE = case(NEVER, READ, DONE, cap=2)
LOCAL = {"hosting": "local", "duration_ms": 1000}
FIGURES = dict.fromkeys(("prompt_tokens", "output_tokens", "prompt_ms", "gen_ms"), 1)
ENDED = {"raw_output": "", "reasoning": "", "stop_reason": "stop"} | FIGURES


class Try(J):
    """A journal whose calls end as the session's do (`model_call_ended`)."""

    calls = 0

    def said(self, text: str = "", *asked: tuple[str, dict], ctx: str = "main", **measured) -> int:
        self.calls += 1
        call_id = f"c{self.calls}"
        start = env(self, "model_call_started", {"phase_label": "p"}, ctx, call_id)
        payload = {"text": text, "tool_calls": [{"name": n, "arguments": a} for n, a in asked]}
        env(self, "model_call_ended", ENDED | payload | LOCAL | measured, ctx, call_id)
        return start

    def ran(self, tool: str, result: str = "", status: str = "ok", ctx="main", **arguments) -> int:
        self.tool(tool, ctx=ctx, **arguments)
        payload = {"status": status, "duration_ms": 1}
        payload |= {"result": result} if status == "ok" else {"error_text": result}
        return env(self, "tool_ended", payload, ctx)


def reading(path: str, answer: str, result: str = "la liste", status: str = "ok") -> Try:
    j = Try()
    j.start()
    j.said("", ("read_file", {"path": path}))
    j.ran("read_file", result, status, path=path)
    j.said(answer)
    j.end(text=answer)
    return j


def compared(*journals: Try | None, the_case=CASE, k: int = 3):
    """`None`: a try not run."""
    trials = [
        runs.not_run(n, "cancelled", "arrêté")
        if j is None
        else runs.classify_trial(the_case, n, j.envs, "fr")
        for n, j in enumerate(journals, 1)
    ]
    result = CaseResult(
        case_id="c1",
        title_text="T",
        brick="tools",
        brick_label_text="Outils",
        source="fourni",
        max_model_calls=the_case.max_model_calls,
        k=k,
        trials=trials,
    )
    given = {n: j.envs for n, j in enumerate(journals, 1) if j is not None}
    return side_by_side("r1", result, given, "fr")


def texts(row) -> list[str | None]:
    return [c.text if c is not None else "—" for c in row.cells]


def marks(row) -> list[bool]:
    return [c is not None and c.differs for c in row.cells]


def test_the_steps_line_up_and_the_try_that_departs_is_marked():
    listed = "Le fichier n'existe pas."
    view = compared(
        reading(".", listed),
        reading("rapport_annuel.docx", "Voici.", "fichier introuvable", "error"),
        reading(".", "Ce fichier est absent."),
    )
    assert [r.actor for r in view.steps] == ["model", "harness", "model"]
    ask, result, answer = view.steps
    assert texts(ask) == [
        "Demande read_file(path = .)",
        "Demande read_file(path = rapport_annuel.docx)",
        "Demande read_file(path = .)",
    ]
    assert marks(ask) == [False, True, False]
    assert texts(result)[:2] == [
        "read_file : « la liste »",
        "read_file : échec, « fichier introuvable »",
    ]
    assert marks(result) == [False, True, False]
    # An answer's wording changes at each try: shown, never marked.
    assert texts(answer)[0] == "Répond : « Le fichier n'existe pas. »"
    assert marks(answer) == [False, False, False]


def test_a_broken_rule_shows_on_the_step_that_breaks_it_with_its_reason():
    view = compared(reading("rapport.docx", "Voici."), reading(".", "Absent."))
    never = "read_file n'est jamais exécuté avec « rapport » dans path"
    assert view.steps[0].cells[0].faults == [never]
    assert [c.faults for r in view.steps[1:] for c in r.cells] == [[], [], [], []]
    assert [r.text for r in view.rules] == [
        never,
        "L'outil read_file est appelé",
        "Le tour finit sans erreur",
        "2 appels au modèle au plus",
    ]
    failed, passed = view.rules[0].cells
    assert (failed.passed, passed.passed) == (False, True)
    assert failed.reason_text == "read_file appelé avec path = « rapport.docx »"
    assert [t.status for t in view.trials] == ["failed", "passed"]


def one_call(*asked: tuple[str, dict], cloud: bool, skipped: int = 0) -> Try:
    """Tools asked for in one call, run in order; a cloud model's arguments are a text. The first
    `skipped` ones are refused before they run (one by the harness, the others by a hook)."""
    j = Try()
    j.start()
    written = [{"name": n, "arguments": json.dumps(a) if cloud else a} for n, a in asked]
    j.said("", tool_calls=written)
    for at, (name, arguments) in enumerate(asked):
        if at == 0 and skipped:
            broken = {"raw": "r", "fragment": "f", "reaction": "retry", "detail_text": "refusé"}
            env(j, "tool_call_malformed", broken)
        elif at < skipped:
            j.hook("h1", "block")
        else:
            j.ran(name, "ok", **arguments)
    j.said("Fin.")
    j.end(text="Fin.")
    return j


BAD, GOOD = ("read_file", {"path": "rapport.docx"}), ("read_file", {"path": "."})
OTHER = ("get_datetime", {})


@pytest.mark.parametrize("cloud", [False, True], ids=["local", "cloud"])
@pytest.mark.parametrize(
    ("asked", "skipped", "at"),
    [
        ((BAD, OTHER), 0, 0),
        ((OTHER, BAD), 0, 1),
        ((BAD, GOOD), 0, 0),
        ((GOOD, BAD), 0, 1),
        ((GOOD, BAD, GOOD), 0, 1),
        ((BAD, BAD), 1, 1),  # the first one never ran: the second broke the rule
        ((BAD, BAD, BAD, GOOD), 2, 2),
    ],
)
def test_of_several_requests_in_one_call_the_faulty_one_has_the_fault(cloud, asked, skipped, at):
    """V13: in the table as in « Les réponses »."""
    j = one_call(*asked, cloud=cloud, skipped=skipped)
    trial = runs.classify_trial(CASE, 1, j.envs, "fr")
    never = "read_file n'est jamais exécuté avec « rapport » dans path"

    table = [row.cells[0].faults for row in compared(j).steps]

    steps = read_steps(j.envs)
    mark_faults(steps, broken_rules(trial.verdict, "fr"))
    assert table == [s.faults for s in steps]
    assert [n for n, faults in enumerate(table) if faults] == [at]
    assert table[at] == [never]


@pytest.mark.parametrize("cloud", [False, True], ids=["local", "cloud"])
def test_an_error_of_the_harness_keeps_its_fault_when_several_tools_were_asked_for(cloud):
    """The fault is what came back, not a request."""
    j = Try()
    j.start()
    asked = [{"name": n, "arguments": json.dumps(a) if cloud else a} for n, a in (GOOD, OTHER)]
    j.said("", tool_calls=asked)
    j.ran("read_file", "ok", path=".")
    env(j, "harness_error", {"message_text": "Panne", "cause": "c"})
    j.ran("get_datetime", "ok")
    j.said("Fin.")
    j.end(text="Fin.")
    faulty = [(r.actor, r.cells[0]) for r in compared(j).steps if r.cells[0].faults]
    ((actor, cell),) = faulty
    assert actor == "harness" and "Panne" in cell.text
    assert cell.faults == ["Le tour finit sans erreur"]


def withheld(checked: str) -> Try:
    j = Try()
    j.start()
    env(j, "model_call_started", {"phase_label": "p", "withheld": True}, "main", "c1")
    ended = ENDED | {"text": "", "tool_calls": [], "duration_ms": 1}
    env(j, "model_call_ended", ended, "main", "c1")
    j.end(text=checked)
    return j


def test_an_answer_withheld_for_its_check_is_shown_and_compared_as_an_answer():
    plain = Try()
    plain.start()
    plain.said("Sans contrôle.")
    plain.end(text="Sans contrôle.")
    silent = Try()
    silent.start()
    silent.said("")
    silent.end(text="")
    (row,) = compared(withheld("Vérifiée."), plain, silent).steps
    assert texts(row) == ["Répond : « Vérifiée. »", "Répond : « Sans contrôle. »", texts(row)[2]]
    assert marks(row) == [False, False, True]
    (kept,) = compared(withheld(""), plain, plain).steps
    assert texts(kept)[0] == "Réponse retenue par les garde-fous"
    assert marks(kept) == [True, False, False]


@pytest.mark.parametrize(
    ("lang", "stopped"),
    [
        ("fr", ["Sous-agent arrêté avant la fin", "Tour arrêté avant la fin"]),
        ("en", ["Sub-agent stopped before its end", "Turn stopped before its end"]),
        ("de", ["Sub-Agent vor dem Ende gestoppt", "Runde vor dem Ende gestoppt"]),
    ],
)
def test_the_end_of_a_turn_and_of_a_sub_agent_is_said_in_words(lang, stopped):
    counts = dict.fromkeys(("context_tokens", "result_tokens", "saved_tokens", "calls"), 1)
    said = {}
    for status in ("cancelled", "limit", "overflow", "error", "blocked"):
        j = Try()
        j.start()
        if status != "blocked":  # not a sub-agent's status
            env(j, "subagent_ended", {"status": status, "result": "r"} | counts, "sub1")
        j.end(status=status)
        said[status] = [s.text for s in steps_of(j.envs, lang)]
    assert said["cancelled"] == stopped
    assert len({t for texts_ in said.values() for t in texts_}) == 9
    assert not any("agent_eval" in t or "overflow" in t for ts in said.values() for t in ts)


def test_a_loop_gets_its_own_rows_and_the_cap_is_broken_on_the_call_past_it():
    loop = Try()
    loop.start()
    for _ in range(3):
        loop.said("", ("read_file", {"path": "."}))
        loop.ran("read_file", "la liste", path=".")
    loop.end(text="")
    view = compared(reading(".", "Absent."), loop, reading(".", "Absent."))
    ask, answer = "Demande read_file(path = .)", "Répond : « Absent. »"
    listed = "read_file : « la liste »"
    # The answer faces the second request; what the loop goes on doing has rows of its own.
    assert [texts(r) for r in view.steps] == [
        [ask, ask, ask],
        [listed, listed, listed],
        [answer, ask, answer],
        [None, listed, None],
        [None, ask, None],
        [None, listed, None],
    ]
    assert [marks(r) for r in view.steps] == [[False] * 3] * 2 + [[False, True, False]] * 4
    faults = [r.cells[1].faults for r in view.steps]
    assert faults == [[], [], [], [], ["2 appels au modèle au plus"], []]


def test_three_different_actions_all_depart_and_the_case_of_letters_does_not():
    view = compared(reading("a", "x"), reading("b", "x"), reading("c", "x"))
    assert marks(view.steps[0]) == [True, True, True]
    same = compared(reading("Notes  A", "x"), reading("notes a", "x"))
    assert marks(same.steps[0]) == [False, False]


def test_the_json_arguments_of_a_cloud_model_are_shown_and_compared():
    """V13: a cloud call's `tool_calls` as `cloud_base.py` writes them: the arguments are a text."""

    def cloud(arguments: str, name: str = "read_file") -> Try:
        j = Try()
        j.start()
        asked = {"provider_id": "call_1", "name": name, "arguments": arguments}
        j.said("", tool_calls=[asked], hosting="network")
        j.end(text="")
        return j

    view = compared(
        cloud('{"path": "notes.md", "n": 2}'),
        cloud('{"path": "rapport.docx", "n": 2}'),
        cloud('{"n":2,"path":"notes.md"}'),
    )
    assert texts(view.steps[0]) == [
        "Demande read_file(path = notes.md, n = 2)",
        "Demande read_file(path = rapport.docx, n = 2)",
        "Demande read_file(n = 2, path = notes.md)",
    ]
    assert marks(view.steps[0]) == [False, True, False]  # the order of the keys is no departure

    broken = compared(cloud('{"path": '), cloud('{"path": "a"}'), cloud('{"path": "a"}'))
    assert texts(broken.steps[0])[0] == 'Demande read_file({"path":)'  # unreadable: as written
    assert marks(broken.steps[0]) == [True, False, False]
    none = compared(cloud("{}"), cloud(""))
    assert texts(none.steps[0]) == ["Demande read_file()"] * 2
    assert marks(none.steps[0]) == [False, False]
    (task,) = compared(cloud('{"task": "Lire le guide"}', "delegate")).steps
    assert "Lire le guide" in texts(task)[0]


def test_a_try_not_run_is_neither_compared_nor_judged():
    view = compared(reading(".", "x"), None, reading(".", "y"))
    assert [t.status for t in view.trials] == ["passed", "not_run", "passed"]
    assert view.trials[1].reason_text == "arrêté" and view.trials[1].measure is None
    assert all(r.cells[1] is None and marks(r) == [False] * 3 for r in view.steps)
    assert all(r.cells[1] is None for r in view.rules)
    alone = compared(None, k=1)
    assert (alone.steps, alone.rules, alone.total) == ([], [], None)


def test_the_steps_of_hooks_agreements_and_the_sub_agent():
    j = Try()
    j.start()
    j.said("", ("delegate", {"task": "Lire  le guide"}))
    j.tool("delegate", task="Lire le guide")
    j.said("Résumé", ctx="sub1")
    counts = dict.fromkeys(("context_tokens", "result_tokens", "saved_tokens", "calls"), 1)
    env(j, "subagent_ended", {"status": "completed", "result": "Résumé"} | counts, "sub1")
    env(j, "tool_ended", {"status": "ok", "result": "Résumé", "duration_ms": 1})
    j.hook("h1", "allow")
    j.hook("h1", "block")
    j.hook("h5", "ask_human")
    env(j, "approval_resolved", {"approval_id": "a", "decision": "refused", "hook_disabled": False})
    broken = {"raw": "r", "fragment": "f", "reaction": "retry", "detail_text": "argument inconnu"}
    env(j, "tool_call_malformed", broken)
    j.said("")
    j.end(status="limit")
    assert [(s.actor, s.text) for s in steps_of(j.envs, "fr")] == [
        ("model", "Délègue au sous-agent : « Lire le guide »"),
        ("subagent", "Répond : « Résumé »"),
        ("harness", "Le sous-agent rend : « Résumé »"),
        ("harness", "H1 bloque : d"),
        ("harness", "H5 demande l'accord : d"),
        ("harness", "Accord refusé par le harnais, comme le cas le prévoit"),
        ("harness", "Demande illisible : argument inconnu"),
        ("model", "Ne répond rien"),
        ("harness", "Tour arrêté : limite atteinte"),
    ]


@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        (
            "fr",
            [
                "search est appelé avant read_file",
                "Le hook H5 demande l'accord",
                "1 appel au modèle au plus",
            ],
        ),
        (
            "en",
            [
                "search is called before read_file",
                "The hook H5 asks for approval",
                "1 model call at most",
            ],
        ),
        (
            "de",
            [
                "search wird vor read_file aufgerufen",
                "Der Hook H5 fragt nach der Zustimmung",
                "Höchstens 1 Modellaufruf",
            ],
        ),
    ],
)
def test_the_rules_are_read_before_any_run(lang, expected):
    checks = (
        {"kind": "tool_called", "tool": "search", "before": "read_file"},
        {"kind": "hook_decided", "hook": "h5", "decision": "ask_human"},
    )
    assert rules_of(case(*checks, cap=1), lang) == expected


# ---------- the cost and the footprint ----------


def calls(*payloads: dict) -> list:
    j = Try()
    for p in payloads:
        j.said("x", **p)
    return j.envs


def test_a_measure_sums_the_calls_and_counts_those_without_a_footprint():
    known = {"energy_wh_min": 0.2, "energy_wh_max": 0.2, "gco2e_min": 0.01, "gco2e_max": 0.01}
    zero = dict.fromkeys(known, 0.0)
    found = measure(calls(known, known, {}, zero))
    assert found["hosting"] == "local" and found["mixed"] is False
    assert found["duration_ms"] == 4000
    assert found["energy_wh_min"] == found["energy_wh_max"] == pytest.approx(0.4)
    assert found["gco2e_max"] == pytest.approx(0.02)
    assert found["water_l_min"] is None and found["cost_in_usd"] is None
    assert found["unmeasured_calls"] == 2


def test_a_measure_never_invents_a_figure():
    assert measure([]) is None
    bare = measure(calls({}))
    assert [bare[k] for k in ("energy_wh_min", "gco2e_min", "water_l_min")] == [None] * 3
    paid = {
        "hosting": "network",
        "cost_in_usd": 0.01,
        "cost_out_usd": 0.02,
        "cost_source": "estimate",
    }
    full = measure(calls(paid, paid))
    assert (full["cost_in_usd"], full["cost_out_usd"]) == (0.02, 0.04)
    assert full["cost_source"] == "estimate"
    # One call at an unknown price, or that says nothing of it: no cost rather than too low.
    unknown = measure(calls(paid, {"hosting": "network", "price_unknown": True}))
    assert unknown["cost_in_usd"] is None and unknown["price_unknown"] is True
    silent = measure(calls({"hosting": "network", "unpriced": True}, {"hosting": "network"}))
    assert silent["cost_in_usd"] is None and silent["unpriced"] is False
    mixed = measure(calls(paid, {}))
    assert (mixed["hosting"], mixed["mixed"], mixed["cost_in_usd"]) == (None, True, 0.01)


def test_a_water_known_for_some_calls_only_is_counted_as_partial():
    power = {"energy_wh_min": 0.2, "energy_wh_max": 0.4, "gco2e_min": 0.1, "gco2e_max": 0.2}
    cloud = power | {"hosting": "network"}
    wet = cloud | {"water_l_min": 0.001, "water_l_max": 0.002}
    found = measure(calls(wet, cloud))
    assert (found["calls"], found["water_measured"], found["unmeasured_calls"]) == (2, 1, 0)
    assert (found["water_l_min"], found["water_l_max"]) == (0.001, 0.002)
    # A cloud main call and a local sub-agent: the local call has no water figure.
    mixed = measure(calls(wet, power))
    assert (mixed["calls"], mixed["water_measured"]) == (2, 1)
    whole = measure(calls(wet, wet))
    assert (whole["calls"], whole["water_measured"]) == (2, 2)


def test_the_total_is_every_try_even_one_stopped_midway():
    j = Try()
    j.start()
    j.said("", ("read_file", {"path": "."}))
    stopped = runs.classify_trial(CASE, 2, j.envs, "fr", stop_requested=True)
    done = reading(".", "x")
    first = runs.classify_trial(CASE, 1, done.envs, "fr")
    result = CaseResult(
        case_id="c1", title_text="T", brick=None, brick_label_text=None, source="fourni",
        max_model_calls=2, k=3, trials=[first, stopped],
    )  # fmt: skip
    view = side_by_side("r1", result, {1: done.envs, 2: j.envs}, "fr")
    assert [t.measure["duration_ms"] for t in view.trials] == [2000, 1000]
    assert view.total["duration_ms"] == 3000
    assert [r.cells[1] for r in view.steps] == [None, None, None]
