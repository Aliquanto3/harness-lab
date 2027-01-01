"""V13: the whole texts of a case's tries: nothing cut, the steps and the faults of the tries side
by side, what the model wrote beside its requests, its reasoning, and nothing the envelopes hide."""

from __future__ import annotations

import pytest
from test_agent_eval_runs import env
from test_agent_eval_side_by_side import CASE, ENDED, Try, reading

from harness_lab.agent_eval import runs
from harness_lab.agent_eval.runs import CaseResult
from harness_lab.agent_eval.side_by_side import steps_of
from harness_lab.agent_eval.steps import broken_rules, mark_faults
from harness_lab.agent_eval.transcript import transcript

COUNTS = dict.fromkeys(("context_tokens", "result_tokens", "saved_tokens", "calls"), 1)
NEVER = "read_file n'est jamais exécuté avec « rapport » dans path"


def told(*journals: Try | None, the_case=CASE, lang: str = "fr", keep: bool = True, **classify):
    """`None`: a try not run. `keep=False`: the envelopes gone from memory."""
    trials = [
        runs.not_run(n, "cancelled", "arrêté")
        if j is None
        else runs.classify_trial(the_case, n, j.envs, lang, **classify)
        for n, j in enumerate(journals, 1)
    ]
    result = CaseResult(
        case_id="c1",
        title_text="T",
        brick="tools",
        brick_label_text="Outils",
        source="fourni",
        max_model_calls=the_case.max_model_calls,
        k=3,
        trials=trials,
    )
    given = {n: j.envs for n, j in enumerate(journals, 1) if j is not None and keep}
    return transcript("r1", result, given, lang)


def titles(trial) -> list[tuple[str, str, str]]:
    return [(s.actor, s.kind, s.title_text) for s in trial.steps]


def test_a_long_text_is_whole_to_the_character():
    answer = "  # Titre\n\n" + "mot **gras**\n" * 100 + "fin  "
    listing = "\n".join(f"fichier_{n}.txt" for n in range(100))
    told_all = told(reading("dossier/" + "x" * 200, answer, listing))

    ask, result, said = told_all.trials[0].steps

    assert (told_all.run_id, told_all.case_id, told_all.prompt) == ("r1", "c1", "m")
    assert (ask.kind, ask.tool, ask.text) == ("ask", "read_file", "")
    assert ask.arguments == 'path="dossier/' + "x" * 200 + '"'
    assert (result.title_text, result.tool, result.text) == (
        "Le harnais rend",
        "read_file",
        listing,
    )
    assert (said.title_text, said.text, said.reasoning) == ("Le modèle répond", answer, None)


def test_a_call_with_a_text_and_requests_gives_both_and_its_reasoning_once():
    j = Try()
    j.start()
    asked = [("read_file", {"path": ".", "depth": 2}), ("get_datetime", {})]
    j.said("Je regarde le dossier.", *asked, reasoning="Il me faut la liste.\nPuis l'heure.")
    j.ran("read_file", "", path=".")
    j.said("Voilà.")
    j.end(text="Voilà.")

    first, second, empty, answer = told(j).trials[0].steps

    assert (first.text, first.arguments) == ("Je regarde le dossier.", 'path=".", depth=2')
    assert first.reasoning == "Il me faut la liste.\nPuis l'heure."
    assert (second.tool, second.text, second.arguments, second.reasoning) == (
        "get_datetime",
        "",
        "",
        None,
    )
    assert (empty.kind, empty.title_text) == ("result", "Le harnais rend un résultat vide")
    assert answer.reasoning is None


@pytest.mark.parametrize(
    ("given", "shown"),
    [
        ('{"path": "a b.txt", "n": 2}', 'path="a b.txt", n=2'),  # a cloud model's: JSON
        ("{}", ""),
        ('{"path": ', '{"path": '),
        ("[1]", "[1]"),
        (None, ""),
    ],
)
def test_the_arguments_a_cloud_model_writes_as_json_read_like_the_others(given, shown):
    j = Try()
    j.start()
    j.said("", tool_calls=[{"name": "read_file", "arguments": given}])
    (step,) = told(j).trials[0].steps
    assert step.arguments == shown


def everything() -> Try:
    """A try with every kind of step."""
    j = Try()
    j.start()
    j.said("Je délègue.", ("delegate", {"task": "Lire  le guide"}))
    j.tool("delegate", task="Lire le guide")
    j.said("", ("read_file", {"path": "guide.md"}), ctx="sub1")
    j.ran("read_file", "introuvable", "error", ctx="sub1", path="guide.md")
    j.said("Résumé", ctx="sub1")
    env(j, "subagent_ended", {"status": "completed", "result": "Résumé"} | COUNTS, "sub1")
    env(j, "tool_ended", {"status": "ok", "result": "Résumé", "duration_ms": 1})
    j.hook("h1", "allow")
    j.hook("h1", "block")
    j.hook("h5", "ask_human")
    env(j, "approval_resolved", {"approval_id": "a", "decision": "refused", "hook_disabled": False})
    broken = {"raw": '{"oops": ', "fragment": "f", "reaction": "retry", "detail_text": "JSON coupé"}
    env(j, "tool_call_malformed", broken)
    env(j, "subagent_ended", {"status": "limit", "result": "trop d'appels"} | COUNTS, "sub2")
    env(j, "limit_reached", {"limit": "calls", "message_text": "Six appels au plus."})
    env(j, "harness_error", {"message_text": "Serveur absent", "cause": "c"})
    j.said("")
    j.end(status="limit")
    return j


def test_every_kind_of_step_has_its_title_its_kind_and_its_text():
    (trial,) = told(everything()).trials
    assert titles(trial) == [
        ("model", "ask", "Le modèle délègue au sous-agent"),
        ("subagent", "ask", "Le sous-agent demande"),
        ("harness", "error", "Le harnais rend une erreur"),
        ("subagent", "answer", "Le sous-agent répond"),
        ("harness", "result", "Le sous-agent rend"),
        ("harness", "notice", "Le hook H1 bloque"),
        ("harness", "notice", "Le hook H5 demande l'accord"),
        ("harness", "notice", "Accord refusé par le harnais, comme le cas le prévoit"),
        ("harness", "error", "Le harnais ne peut pas lire la demande"),
        ("harness", "error", "Sous-agent arrêté : limite atteinte"),
        ("harness", "notice", "Limite atteinte"),
        ("harness", "error", "Erreur du harnais"),
        ("model", "answer", "Le modèle ne répond rien"),
        ("harness", "notice", "Tour arrêté : limite atteinte"),
    ]
    assert [s.text for s in trial.steps] == [
        "Je délègue.",
        "",
        "introuvable",
        "Résumé",
        "Résumé",
        "d",
        "d",
        "",
        "JSON coupé",
        "trop d'appels",
        "Six appels au plus.",
        "Serveur absent",
        "",
        "",
    ]
    assert trial.steps[0].arguments == 'task="Lire  le guide"'
    assert trial.steps[8].arguments == '{"oops": '


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
@pytest.mark.parametrize(
    "journal",
    [
        reading(".", "Absent."),
        reading("rapport.docx", "Voici.", "introuvable", "error"),
        everything(),
    ],
    ids=["passed", "failed", "everything"],
)
def test_the_steps_and_the_faults_are_those_of_the_tries_side_by_side(journal, lang):
    verdict = runs.classify_trial(CASE, 1, journal.envs, lang).verdict
    compared = steps_of(journal.envs, lang)
    mark_faults(compared, broken_rules(verdict, lang))

    (trial,) = told(journal, lang=lang).trials

    assert [(s.actor, s.faults) for s in trial.steps] == [(s.actor, s.faults) for s in compared]
    assert any(s.faults for s in compared) == (trial.status == "failed")
    assert all(s.title_text and not s.title_text.startswith("agent_eval") for s in trial.steps)


def test_a_broken_rule_is_on_the_step_that_breaks_it():
    bad, good = told(reading("rapport.docx", "Voici."), reading(".", "Absent.")).trials
    assert [s.faults for s in bad.steps] == [[NEVER], [], []]
    assert [s.faults for s in good.steps] == [[], [], []]


def test_a_try_not_run_a_try_stopped_midway_and_one_forgotten():
    absent, played = told(None, reading(".", "x")).trials
    assert (absent.status, absent.reason_text, absent.forgotten) == ("not_run", "arrêté", False)
    assert absent.steps == [] and len(played.steps) == 3

    cut_short = Try()
    cut_short.start()
    cut_short.said("", ("read_file", {"path": "rapport.docx"}))
    cut_short.end(status="cancelled")
    (stopped,) = told(cut_short, stop_requested=True).trials
    assert (stopped.status, stopped.reason_text) == ("not_run", "arrêté")
    assert [s.faults for s in stopped.steps] == [[], []]  # shown, never judged

    gone = told(reading(".", "x"), None, keep=False)
    assert [(t.forgotten, t.steps) for t in gone.trials] == [(True, []), (False, [])]
    assert gone.prompt == ""


@pytest.mark.parametrize(
    ("checked", "title", "text"),
    [
        ("Réponse vérifiée.", "Le modèle répond", "Réponse vérifiée."),
        ("", "Réponse retenue par les garde-fous", ""),
    ],
)
def test_an_answer_withheld_is_the_one_checked_never_said_to_be_empty(checked, title, text):
    j = Try()
    j.start()
    env(j, "model_call_started", {"phase_label": "p", "withheld": True}, "main", "c1")
    ended = ENDED | {"text": "", "tool_calls": [], "duration_ms": 1}
    env(j, "model_call_ended", ended, "main", "c1")
    j.end(text=checked)
    (step,) = told(j).trials[0].steps
    assert (step.kind, step.title_text, step.text) == ("answer", title, text)


def test_the_summary_of_a_compaction_is_read_whole_and_is_not_the_prompt():
    j = Try()
    j.start(kind="compaction")
    j.said("Le code est TLV-7731-QZ. " * 30)
    (step,) = told(j).trials[0].steps
    assert step.title_text == "Le modèle résume l'historique"
    assert step.text == "Le code est TLV-7731-QZ. " * 30
    assert told(j).prompt == ""


def test_nothing_else_of_the_envelopes_comes_out():
    """The provider's own fields and the exact output stay in the journal."""
    j = Try()
    j.start()
    call = {
        "name": "read_file",
        "arguments": {"path": "."},
        "provider_id": "HIDDEN-1",
        "extra_content": {"signature": "HIDDEN-2"},
    }
    j.said("Je lis.", raw_output="HIDDEN-3", tool_calls=[call], body="HIDDEN-4")
    j.end(text="")
    told_all = told(j)
    assert told_all.trials[0].steps[0].arguments == 'path="."'
    assert "HIDDEN" not in told_all.model_dump_json()


@pytest.mark.parametrize(
    ("lang", "cut", "ended"),
    [
        ("fr", "Réflexion interrompue", "Tour arrêté avant la fin"),
        ("en", "Reasoning cut short", "Turn stopped before its end"),
        ("de", "Überlegung abgebrochen", "Runde vor dem Ende gestoppt"),
    ],
)
def test_a_stopped_try_never_says_the_model_answers_nothing(lang, cut, ended):
    """V9: the call that was stopped wrote nothing: no « Le modèle ne répond rien » before the
    end of the turn; its reasoning, when there is one, stays under « interrompue »."""

    def stopped(reasoning: str) -> Try:
        j = Try()
        j.start()
        j.said("", reasoning=reasoning)
        j.end(status="cancelled")
        return j

    def end_of(j: Try) -> list[tuple[str, str]]:
        (trial,) = told(j, lang=lang, stop_requested=True).trials
        return [(s.title_text, s.reasoning or "") for s in trial.steps]

    assert end_of(stopped("")) == [(ended, "")]
    assert [s.text for s in steps_of(stopped("").envs, lang)] == [ended]
    assert end_of(stopped("je cherche")) == [(cut, "je cherche"), (ended, "")]
    assert [s.text for s in steps_of(stopped("je cherche").envs, lang)] == [cut, ended]
    # A turn that went to its end with nothing to say still says it.
    silent = Try()
    silent.start()
    silent.said("")
    silent.end(text="")
    assert len(steps_of(silent.envs, lang)) == 1
