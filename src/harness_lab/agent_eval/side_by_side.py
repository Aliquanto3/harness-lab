"""U7: the tries of one case side by side, step by step, with what each rule says of each try
and what each try cost.

Pure, like `runs.py`: it reads the envelopes the executor kept, never the session, the disk nor
the clock. Nothing here judges: the verdicts are `verify`'s, the cost and the footprint are the
sums of the calls' own measures (a call with none is counted apart, never as 0).

A step is an action of the model (it asks for a tool, it answers), of the harness (a result, a
hook, an agreement, a limit) or of the sub-agent. Two steps are « the same » when their `key` is:
the tool and its arguments, the hook and its decision, the tool and its status. The wording of an
answer, of a delegated task or of a tool's result changes at each try: it is shown, not compared.
"""

from __future__ import annotations

import json
from collections.abc import Hashable, Iterable
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel

from harness_lab.agent_eval.checks import rule_text
from harness_lab.agent_eval.runs import ANSWER_MAX, ARGUMENTS_MAX, MESSAGE_MAX, CaseResult, cut
from harness_lab.messages import msg
from harness_lab.trace.envelope import Envelope

Actor = Literal["model", "harness", "subagent"]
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
    faults: list[str] = field(default_factory=list)


# ---------- the steps of a try ----------


def _main(env: Envelope) -> bool:
    return env.context_id in (None, "main")


def _normal(value: object) -> str:
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True, default=str)
    return " ".join(text.split()).casefold()


def _asks(call: dict[str, Any], lang: str) -> tuple[Hashable, str]:
    name = str(call.get("name") or "")
    arguments = call.get("arguments")
    arguments = arguments if isinstance(arguments, dict) else {}
    if name == "delegate":
        task = cut(arguments.get("task", ""), MESSAGE_MAX)
        return ("ask", name), msg("agent_eval.step.delegate", lang, task=task)
    shown = cut(", ".join(f"{k} = {v}" for k, v in arguments.items()), ARGUMENTS_MAX)
    key = ("ask", name, tuple(sorted((k, _normal(v)) for k, v in arguments.items())))
    return key, msg("agent_eval.step.ask", lang, tool=name, arguments=shown)


def _hook(p: dict[str, Any], lang: str) -> tuple[Hashable, str]:
    hook, decision = str(p.get("hook", "")), str(p.get("decision", ""))
    name = decision if decision in ("block", "ask_human") else "other"
    detail = cut(p.get("detail_text", ""), RESULT_MAX)
    text = msg(f"agent_eval.step.hook_{name}", lang, hook=hook.upper(), detail=detail)
    return ("hook", hook, decision), text


def steps_of(envelopes: Iterable[Envelope], lang: str) -> list[_Step]:
    """A try's steps, in the journal's order."""
    events = sorted(envelopes, key=lambda e: e.seq)
    started = {e.call_id: e.seq for e in events if e.kind == "model_call_started"}
    compacting = {
        e.turn_id
        for e in events
        if e.kind == "turn_started" and _main(e) and e.payload.get("kind") == "compaction"
    }
    tools: dict[str | None, str] = {}  # the tool under way, by context
    steps: list[_Step] = []

    def add(actor: Actor, key: Hashable, text: str, seq: int) -> None:
        steps.append(_Step(actor, key, text, seq))

    for env in events:
        p, kind = env.payload, env.kind
        if kind == "model_call_ended":
            actor: Actor = "model" if _main(env) else "subagent"
            # The cap's check points at the call's start: the step must not come after it.
            seq = started.get(env.call_id, env.seq)
            text = str(p.get("text") or "").strip()
            calls = p.get("tool_calls") or []
            for call in calls:
                add(actor, *_asks(call, lang), seq)
            if calls:
                continue
            if env.turn_id in compacting:
                add(actor, ("summary",), msg("agent_eval.step.summary", lang), seq)
            elif text:
                shown = msg("agent_eval.step.answer", lang, text=cut(text, ANSWER_MAX))
                add(actor, ("answer", True), shown, seq)
            else:
                add(actor, ("answer", False), msg("agent_eval.step.no_answer", lang), seq)
        elif kind == "tool_started":
            tools[env.context_id] = str(p.get("tool", ""))
        elif kind == "tool_ended":
            tool, status = tools.pop(env.context_id, ""), str(p.get("status", ""))
            if tool == "delegate" and status == "ok":
                continue  # `subagent_ended` says it
            if status == "ok":
                shown = cut(p.get("result") or "", RESULT_MAX)
                name = "result" if shown else "result_empty"
                text = msg(f"agent_eval.step.{name}", lang, tool=tool, text=shown)
            else:
                why = cut(p.get("error_text") or p.get("result") or status, RESULT_MAX)
                text = msg("agent_eval.step.failed", lang, tool=tool, text=why)
            add("harness", ("result", tool, status), text, env.seq)
        elif kind == "tool_call_malformed":
            detail = cut(p.get("detail_text", ""), RESULT_MAX)
            text = msg("agent_eval.step.malformed", lang, detail=detail)
            add("harness", ("malformed", _normal(detail)), text, env.seq)
        elif kind == "hook_decided" and p.get("decision") != "allow":
            add("harness", *_hook(p, lang), env.seq)
        elif kind == "approval_resolved":
            decision = str(p.get("decision", ""))
            text = msg(f"agent_eval.step.approval_{decision}", lang)
            add("harness", ("approval", decision), text, env.seq)
        elif kind == "guardrail_verdict" and p.get("detected"):
            text = cut(p.get("banner_text") or p.get("guardrail_text", ""), RESULT_MAX)
            add("harness", ("guardrail", p.get("guardrail"), p.get("direction")), text, env.seq)
        elif kind == "subagent_ended":
            status = str(p.get("status", ""))
            if status == "completed":
                shown = cut(p.get("result", ""), RESULT_MAX)
                text = msg("agent_eval.step.subagent_result", lang, text=shown)
            else:
                text = msg("agent_eval.trace.subagent_ended", lang, status=status)
            add("harness", ("subagent", status), text, env.seq)
        elif kind == "history_compacted":
            strategy = str(p.get("strategy", ""))
            text = msg("agent_eval.trace.compacted", lang, strategy=strategy)
            add("harness", ("compacted", strategy), text, env.seq)
        elif kind == "limit_reached":
            limit = str(p.get("limit", ""))
            add("harness", ("limit", limit), cut(p.get("message_text", limit), RESULT_MAX), env.seq)
        elif kind == "harness_error":
            text = msg(
                "agent_eval.trace.error", lang, message=cut(p.get("message_text", ""), MESSAGE_MAX)
            )
            add("harness", ("error", p.get("cause")), text, env.seq)
        elif kind == "turn_ended" and _main(env) and p.get("status") != "completed":
            status = str(p.get("status", ""))
            text = msg("agent_eval.trace.ended", lang, status=status)
            add("harness", ("ended", status), text, env.seq)
    return steps


def _mark_faults(steps: list[_Step], broken: list[tuple[str, int | None]]) -> None:
    """Each broken rule on the last step before the envelope that decided (the last step of all
    when nothing decided)."""
    if not steps:
        return
    for text, seq in broken:
        before = [s for s in steps if seq is not None and s.seq <= seq]
        (before or (steps if seq is None else steps[:1]))[-1].faults.append(text)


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
        broken = [
            (rule_text(c.kind, c.params, lang), c.seq) for c in t.verdict.checks if not c.passed
        ]
        _mark_faults(steps, broken)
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
