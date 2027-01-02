"""U7: the tries of one case side by side, step by step, with what each rule says of each try
and what each try cost.

Pure, like `runs.py`: it reads the envelopes the executor kept, never the session, the disk nor
the clock. Nothing here judges: the verdicts are `verify`'s, the cost and the footprint are the
sums of the calls' own measures (a call with none is counted apart, never as 0).

The steps are `steps.py`'s, their texts cut to a cell (`transcript.py` gives them whole). Two steps
are « the same » when their `key` is: the tool and its arguments, the hook and its decision, the
tool and its status. The wording of an answer, of a delegated task or of a tool's result changes at
each try: it is shown, not compared.
"""

from __future__ import annotations

import json
from collections.abc import Hashable, Iterable
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel

from harness_lab.agent_eval.checks import rule_text
from harness_lab.agent_eval.runs import ANSWER_MAX, ARGUMENTS_MAX, MESSAGE_MAX, CaseResult, cut
from harness_lab.agent_eval.steps import Actor, RawStep, broken_rules, mark_faults, read_steps
from harness_lab.messages import msg
from harness_lab.trace.envelope import Envelope

RESULT_MAX = 160  # characters of a tool's result in a cell
_SUMS = ("energy_wh", "gco2e", "water_l")


class StepCell(BaseModel):
    text: str | None  # `None`: this try has no such step
    differs: bool = False  # it departs from the other tries
    faults: list[str] = []  # the rules this step breaks


class StepRow(BaseModel):
    actor: Actor
    cells: list[StepCell | None]  # one per try; `None`: a try not run, never compared


class RuleCell(BaseModel):
    passed: bool
    reason_text: str


class RuleRow(BaseModel):
    text: str
    cells: list[RuleCell | None]  # `None`: a try not run


class TrialColumn(BaseModel):
    trial: int
    status: Literal["passed", "failed", "not_run"]
    reason_text: str | None = None  # why it was not run
    measure: dict[str, Any] | None = None  # `footprint-table.js`'s format; `None`: no call
    has_trace: bool = False


class SideBySide(BaseModel):
    run_id: str
    case_id: str
    trials: list[TrialColumn]
    total: dict[str, Any] | None
    steps: list[StepRow]
    rules: list[RuleRow]


@dataclass
class _Step:
    actor: Actor
    key: Hashable
    text: str
    seq: int  # where a failing check may point
    ran: int | None = None  # an `ask`: where its tool started
    faults: list[str] = field(default_factory=list)


# ---------- the steps of a try ----------


def _normal(value: object) -> str:
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True, default=str)
    return " ".join(text.split()).casefold()


def _asks(data: dict[str, Any], lang: str) -> tuple[Hashable, str]:
    name, arguments = data["tool"], data["arguments"]
    if isinstance(arguments, str):  # unreadable: compared and shown as the model wrote it
        shown = cut(arguments, ARGUMENTS_MAX)
        key = ("ask", name) if name == "delegate" else ("ask", name, _normal(arguments))
        return key, msg("agent_eval.step.ask", lang, tool=name, arguments=shown)
    if name == "delegate":
        task = cut(arguments.get("task", ""), MESSAGE_MAX)
        return ("ask", name), msg("agent_eval.step.delegate", lang, task=task)
    shown = cut(", ".join(f"{k} = {v}" for k, v in arguments.items()), ARGUMENTS_MAX)
    key = ("ask", name, tuple(sorted((k, _normal(v)) for k, v in arguments.items())))
    return key, msg("agent_eval.step.ask", lang, tool=name, arguments=shown)


def _short(step: RawStep, lang: str) -> tuple[Hashable, str]:
    """A step's key (what is compared) and its text, cut to a cell."""
    what, data = step.what, step.data
    text = cut(data.get("text", ""), RESULT_MAX)
    if what == "ask":
        return _asks(data, lang)
    if what == "answer":
        shown = cut(data["text"], ANSWER_MAX)
        return ("answer", True), msg("agent_eval.step.answer", lang, text=shown)
    if what == "no_answer" and data.get("withheld"):
        return ("answer", "withheld"), msg("agent_eval.transcript.withheld", lang)
    if what == "no_answer" and data.get("cut"):
        return ("answer", "cut"), msg("agent_eval.transcript.reasoning_cut", lang)
    if what == "no_answer":
        return ("answer", False), msg("agent_eval.step.no_answer", lang)
    if what == "summary":
        return ("summary",), msg("agent_eval.step.summary", lang)
    if what == "result":
        tool, status = data["tool"], data["status"]
        name = "failed" if status != "ok" else "result" if text else "result_empty"
        said = msg(f"agent_eval.step.{name}", lang, tool=tool, text=text)
        return ("result", tool, status), said
    if what == "malformed":
        return ("malformed", _normal(text)), msg("agent_eval.step.malformed", lang, detail=text)
    if what == "hook":
        hook, decision = data["hook"], data["decision"]
        name = decision if decision in ("block", "ask_human") else "other"
        said = msg(f"agent_eval.step.hook_{name}", lang, hook=hook.upper(), detail=text)
        return ("hook", hook, decision), said
    if what == "approval":
        decision = data["decision"]
        return ("approval", decision), msg(f"agent_eval.step.approval_{decision}", lang)
    if what == "guardrail":
        return ("guardrail", data["guardrail"], data["direction"]), text
    if what == "subagent":
        status = data["status"]
        if status == "completed":
            said = msg("agent_eval.step.subagent_result", lang, text=text)
        else:
            said = msg(f"agent_eval.step.subagent_{status}", lang)
        return ("subagent", status), said
    if what == "compacted":
        strategy = data["strategy"]
        return ("compacted", strategy), msg("agent_eval.trace.compacted", lang, strategy=strategy)
    if what == "limit":
        return ("limit", data["limit"]), text
    if what == "error":
        message = cut(data["text"], MESSAGE_MAX)
        return ("error", data["cause"]), msg("agent_eval.trace.error", lang, message=message)
    status = data["status"]
    return ("ended", status), msg(f"agent_eval.step.ended_{status}", lang)


def steps_of(envelopes: Iterable[Envelope], lang: str) -> list[_Step]:
    """A try's steps, in the journal's order (`steps.py`), cut to their cells."""
    return [_Step(s.actor, *_short(s, lang), s.seq, s.ran) for s in read_steps(envelopes)]


# ---------- side by side ----------


def _score(row: list[_Step | None], step: _Step) -> int | None:
    cells = [c for c in row if c is not None]
    if any(c.key == step.key and c.actor == step.actor for c in cells):
        return 3
    return 1 if cells[0].actor == step.actor else None


def _align(rows: list[list[_Step | None]], steps: list[_Step]) -> list[list[_Step | None]]:
    """`rows` and one more try, aligned: the same steps on the same row, else steps of the same
    actor facing each other, else a row of their own (longest common sequence, scored)."""
    n, m, width = len(rows), len(steps), len(rows[0]) if rows else 0
    best = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            score = _score(rows[i], steps[j])
            options = [best[i + 1][j], best[i][j + 1]]
            if score is not None:
                options.append(best[i + 1][j + 1] + score)
            best[i][j] = max(options)
    out: list[list[_Step | None]] = []
    i = j = 0
    while i < n or j < m:
        score = _score(rows[i], steps[j]) if i < n and j < m else None
        if score is not None and best[i][j] == best[i + 1][j + 1] + score:
            out.append([*rows[i], steps[j]])
            i, j = i + 1, j + 1
        elif j == m or (i < n and best[i][j] == best[i + 1][j]):
            out.append([*rows[i], None])
            i += 1
        else:
            out.append([*([None] * width), steps[j]])
            j += 1
    return out


def _departs(row: list[_Step | None]) -> list[bool]:
    """Which tries depart from the others at this step: those out of the majority, all of them
    when no action has one. A try without the step counts as another action."""
    keys = [None if c is None else c.key for c in row]
    if len(set(keys)) == 1:
        return [False] * len(keys)
    major = next((k for k in keys if keys.count(k) > len(keys) / 2), Ellipsis)
    return [k != major for k in keys]


def _step_rows(tries: list[list[_Step] | None]) -> list[StepRow]:
    played = [i for i, steps in enumerate(tries) if steps is not None]
    if not played:
        return []
    rows: list[list[_Step | None]] = [[s] for s in tries[played[0]] or []]
    for done, i in enumerate(played[1:], 1):
        steps = tries[i] or []
        rows = _align(rows, steps) if rows else [[*([None] * done), s] for s in steps]
    out = []
    for row in rows:
        cells: list[StepCell | None] = [None] * len(tries)
        for i, step, differs in zip(played, row, _departs(row), strict=True):
            cells[i] = StepCell(
                text=None if step is None else step.text,
                differs=differs,
                faults=[] if step is None else step.faults,
            )
        out.append(StepRow(actor=next(s for s in row if s is not None).actor, cells=cells))
    return out


# ---------- the cost and the footprint ----------


def measure(envelopes: Iterable[Envelope]) -> dict[str, Any] | None:
    """The sums of the model calls of `envelopes` (the sub-agent's included), as
    `footprint-table.js` reads a measure. `None` without a call. A cost missing for one call
    leaves the whole cost out rather than too low; the calls without a footprint, and those
    without a water figure (a local call never has one), are counted: the sum is then partial."""
    calls = [e.payload for e in envelopes if e.kind == "model_call_ended"]
    if not calls:
        return None
    hostings = {p.get("hosting") for p in calls}
    out: dict[str, Any] = {
        "hosting": hostings.pop() if len(hostings) == 1 else None,
        "mixed": {"network", "local"} <= {p.get("hosting") for p in calls},
        "duration_ms": sum(p.get("duration_ms") or 0 for p in calls),
        "cost_in_usd": None,
        "cost_out_usd": None,
        "cost_source": None,
        "unpriced": any(p.get("unpriced") for p in calls),
        "price_unknown": any(p.get("price_unknown") for p in calls),
    }
    priced = [p for p in calls if p.get("cost_in_usd") is not None]
    uncosted = [
        p
        for p in calls
        if p.get("hosting") == "network" and p.get("cost_in_usd") is None and not p.get("unpriced")
    ]
    if priced and not uncosted and not out["price_unknown"]:
        out["cost_in_usd"] = sum(p["cost_in_usd"] for p in priced)
        out["cost_out_usd"] = sum(p.get("cost_out_usd") or 0.0 for p in priced)
        estimated = any(p.get("cost_source") == "estimate" for p in priced)
        out["cost_source"] = "estimate" if estimated else "api"
    elif uncosted and not out["price_unknown"]:
        out["unpriced"] = False  # one call says nothing of its price: not measured
    measured = [p for p in calls if (p.get("energy_wh_max") or 0) > 0]
    for name in _SUMS:
        known = [p for p in measured if p.get(f"{name}_min") is not None]
        for bound in ("min", "max"):
            values = [p.get(f"{name}_{bound}", p[f"{name}_min"]) for p in known]
            out[f"{name}_{bound}"] = sum(values) if values else None
    out["unmeasured_calls"] = len(calls) - len(measured)
    out["calls"] = len(calls)
    out["water_measured"] = sum(1 for p in measured if p.get("water_l_min") is not None)
    return out


# ---------- the whole ----------


def side_by_side(
    run_id: str, result: CaseResult, envelopes: dict[int, list[Envelope]], lang: str
) -> SideBySide:
    """The tries of `result` played so far; `envelopes` by try number."""
    trials = result.trials
    tries: list[list[_Step] | None] = []
    for t in trials:
        if t.verdict is None:
            tries.append(None)
            continue
        steps = steps_of(envelopes.get(t.trial, []), lang)
        mark_faults(steps, broken_rules(t.verdict, lang))
        tries.append(steps)
    judged = next((t.verdict for t in trials if t.verdict is not None), None)
    rules = [
        RuleRow(
            text=rule_text(check.kind, check.params, lang),
            cells=[
                None
                if t.verdict is None
                else RuleCell(
                    passed=t.verdict.checks[at].passed, reason_text=t.verdict.checks[at].reason_text
                )
                for t in trials
            ],
        )
        for at, check in enumerate(judged.checks if judged else [])
    ]
    return SideBySide(
        run_id=run_id,
        case_id=result.case_id,
        trials=[
            TrialColumn(
                trial=t.trial,
                status=t.status,
                reason_text=t.reason_text,
                measure=measure(envelopes.get(t.trial, [])),
                has_trace=t.has_trace,
            )
            for t in trials
        ],
        total=measure(e for t in trials for e in envelopes.get(t.trial, [])),
        steps=_step_rows(tries),
        rules=rules,
    )
