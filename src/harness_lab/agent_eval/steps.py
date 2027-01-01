"""V13: what an agent did during a try, read once from its envelopes.

The only rule that decides what is a step: `side_by_side.py` cuts these steps to compare the
tries, `transcript.py` gives their whole texts. Pure, like `runs.py`.

A step is an action of the model (it asks for a tool, it answers), of the harness (a result, a
hook, an agreement, a limit) or of the sub-agent. `data` holds the envelope's own values, uncut.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from harness_lab.agent_eval.checks import CaseVerdict, rule_text
from harness_lab.trace.envelope import Envelope

Actor = Literal["model", "harness", "subagent"]
What = Literal[
    "ask",
    "answer",
    "no_answer",
    "summary",
    "result",
    "malformed",
    "hook",
    "approval",
    "guardrail",
    "subagent",
    "compacted",
    "limit",
    "error",
    "ended",
]


@dataclass
class RawStep:
    actor: Actor
    what: What
    seq: int  # where a failing check may point
    data: dict[str, Any]
    said: str = ""  # an `ask`: what the model wrote with its request (the call's first step)
    reasoning: str = ""  # the call's, on its first step
    ran: int | None = None  # an `ask`: the `seq` its tool started at, where a check points
    faults: list[str] = field(default_factory=list)


class _Marked(Protocol):
    seq: int
    ran: int | None
    faults: list[str]


def is_main(env: Envelope) -> bool:
    return env.context_id in (None, "main")


def read_steps(envelopes: Iterable[Envelope]) -> list[RawStep]:
    """A try's steps, in the journal's order."""
    events = sorted(envelopes, key=lambda e: e.seq)
    started = {e.call_id: e for e in events if e.kind == "model_call_started"}
    compacting = {
        e.turn_id
        for e in events
        if e.kind == "turn_started" and is_main(e) and e.payload.get("kind") == "compaction"
    }
    # An answer withheld until its guardrails' check: only `turn_ended` carries it.
    checked = {
        e.turn_id: str(e.payload.get("text") or "")
        for e in events
        if e.kind == "turn_ended" and is_main(e)
    }
    tools: dict[str | None, str] = {}  # the tool under way, by context
    steps: list[RawStep] = []
    # The requests of the last call not handled yet, by context: the harness takes them in order.
    asked: dict[str, list[RawStep]] = {}

    def harness(what: What, env: Envelope, **data: Any) -> None:
        steps.append(RawStep("harness", what, env.seq, data))

    for env in events:
        p, kind = env.payload, env.kind
        waiting = asked.get(env.context_id or "main", [])
        if kind == "model_call_ended":
            new = _call(env, started.get(env.call_id), compacting, checked)
            asked[env.context_id or "main"] = [s for s in new if s.what == "ask"]
            steps += new
        elif _never_ran(env):
            del waiting[:1]
        if kind == "tool_started":
            named = [s.data["tool"] for s in waiting]
            if p.get("tool") in named:
                at = named.index(p.get("tool"))
                waiting[at].ran = env.seq
                del waiting[: at + 1]
            tools[env.context_id] = str(p.get("tool", ""))
        elif kind == "tool_ended":
            tool, status = tools.pop(env.context_id, ""), str(p.get("status", ""))
            if tool == "delegate" and status == "ok":
                continue  # `subagent_ended` says it
            failed = p.get("error_text") or p.get("result") or status
            text = (p.get("result") or "") if status == "ok" else failed
            harness("result", env, tool=tool, status=status, text=str(text))
        elif kind == "tool_call_malformed":
            harness("malformed", env, text=str(p.get("detail_text", "")), raw=str(p.get("raw", "")))
        elif kind == "hook_decided" and p.get("decision") != "allow":
            harness(
                "hook",
                env,
                hook=str(p.get("hook", "")),
                decision=str(p.get("decision", "")),
                text=str(p.get("detail_text", "")),
            )
        elif kind == "approval_resolved":
            harness("approval", env, decision=str(p.get("decision", "")))
        elif kind == "guardrail_verdict" and p.get("detected"):
            harness(
                "guardrail",
                env,
                guardrail=p.get("guardrail"),
                direction=p.get("direction"),
                text=str(p.get("banner_text") or p.get("guardrail_text", "")),
            )
        elif kind == "subagent_ended":
            harness(
                "subagent", env, status=str(p.get("status", "")), text=str(p.get("result") or "")
            )
        elif kind == "history_compacted":
            harness("compacted", env, strategy=str(p.get("strategy", "")))
        elif kind == "limit_reached":
            limit = str(p.get("limit", ""))
            harness("limit", env, limit=limit, text=str(p.get("message_text", limit)))
        elif kind == "harness_error":
            harness("error", env, cause=p.get("cause"), text=str(p.get("message_text", "")))
        elif kind == "turn_ended" and is_main(env) and p.get("status") != "completed":
            harness("ended", env, status=str(p.get("status", "")))
            if p.get("status") == "cancelled":
                _cut_short(steps)
    return steps


def _cut_short(steps: list[RawStep]) -> None:
    """V9: a stopped turn's last call wrote no answer because it was stopped, not because the
    model had nothing to say: the step goes, or keeps its reasoning as « interrompue »."""
    at = len(steps) - 1
    while at >= 0 and steps[at].what in ("ended", "subagent"):
        at -= 1
    if at < 0 or steps[at].what != "no_answer" or steps[at].data.get("withheld"):
        return
    if steps[at].reasoning:
        steps[at].data["cut"] = True
    else:
        del steps[at]


def _never_ran(env: Envelope) -> bool:
    """The request at hand ends here: refused by the harness, a hook or the user."""
    p = env.payload
    return (
        env.kind == "tool_call_malformed"
        or (env.kind == "approval_resolved" and p.get("decision") == "refused")
        or (
            env.kind == "hook_decided"
            and p.get("decision") == "block"
            and p.get("point") == "before_tool"
        )
    )


def _arguments(value: object) -> dict[str, Any] | str:
    """A request's arguments; a cloud model writes them as JSON, kept as is when unreadable."""
    if isinstance(value, str) and value.strip():
        try:
            read = json.loads(value)
        except ValueError:
            return value
        return read if isinstance(read, dict) else value
    return value if isinstance(value, dict) else {}


def _call(
    env: Envelope, start: Envelope | None, compacting: set[str | None], checked: dict
) -> list[RawStep]:
    """A call's steps: one per tool asked for, else its answer."""
    p = env.payload
    actor: Actor = "model" if is_main(env) else "subagent"
    # The cap's check points at the call's start: the step must not come after it.
    seq = start.seq if start is not None else env.seq
    text, reasoning = str(p.get("text") or ""), str(p.get("reasoning") or "")
    asked = [
        RawStep(
            actor,
            "ask",
            seq,
            {"tool": str(call.get("name") or ""), "arguments": _arguments(call.get("arguments"))},
        )
        for call in p.get("tool_calls") or []
    ]
    if asked:
        asked[0].said, asked[0].reasoning = text, reasoning
        return asked
    withheld = not text.strip() and start is not None and bool(start.payload.get("withheld"))
    if withheld and actor == "model":
        text = checked.get(env.turn_id, "")  # shown once its guardrails had read it
    what: What = "answer" if text.strip() else "no_answer"
    if env.turn_id in compacting:
        what = "summary"
    data: dict[str, Any] = {"text": text}
    if what == "no_answer" and withheld:
        data["withheld"] = True
    return [RawStep(actor, what, seq, data, reasoning=reasoning)]


# ---------- the rules broken ----------


def broken_rules(verdict: CaseVerdict, lang: str) -> list[tuple[str, int | None]]:
    """Each rule not kept, in words, with the `seq` that decided."""
    return [(rule_text(c.kind, c.params, lang), c.seq) for c in verdict.checks if not c.passed]


def mark_faults(steps: Sequence[_Marked], broken: list[tuple[str, int | None]]) -> None:
    """Each broken rule on the step that decided: the request whose tool started there, the first
    step of the call that started there, else the last step before it (the last step of all when
    nothing decided)."""
    if not steps:
        return
    for text, seq in broken:
        if seq is None:
            steps[-1].faults.append(text)
            continue
        found = next((s for s in steps if s.ran == seq), None)
        found = found or next((s for s in steps if s.seq == seq), None)
        found = found or next((s for s in reversed(steps) if s.seq < seq), steps[0])
        found.faults.append(text)
