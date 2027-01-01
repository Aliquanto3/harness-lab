"""V13: the whole texts of a case's tries, to read side by side what the agent really said.

Pure, and never cut: the steps, their order and their faults are `side_by_side.py`'s (one reading,
`steps.py`), their texts are the envelopes' own. Served from memory (`GET …/transcript`), never
written to the disk nor to a log.
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel

from harness_lab.agent_eval.runs import CaseResult
from harness_lab.agent_eval.steps import (
    Actor,
    RawStep,
    broken_rules,
    is_main,
    mark_faults,
    read_steps,
)
from harness_lab.messages import msg
from harness_lab.trace.envelope import Envelope

StepKind = Literal["ask", "answer", "result", "error", "notice"]


class TranscriptStep(BaseModel):
    actor: Actor
    kind: StepKind
    title_text: str  # « Le modèle demande », « Le harnais rend »…
    tool: str | None = None
    arguments: str | None = None  # an `ask`: the arguments; a request unreadable: as written
    text: str  # whole, as the envelope has it; an `ask`: what the model wrote with its request
    reasoning: str | None = None
    faults: list[str] = []  # the rules this step breaks


class TrialTranscript(BaseModel):
    trial: int
    status: Literal["passed", "failed", "not_run"]
    reason_text: str | None = None  # why it was not run
    forgotten: bool = False  # it was played, its envelopes are no longer in memory
    steps: list[TranscriptStep] = []


class Transcript(BaseModel):
    run_id: str
    case_id: str
    prompt: str  # as sent; empty when no try was sent
    trials: list[TrialTranscript]


def _arguments(value: object) -> str:
    """`k="v", n=2`; a cloud model's arguments are the JSON it wrote, kept as is when unreadable."""
    if isinstance(value, str):
        try:
            read = json.loads(value)
        except ValueError:
            read = None
        value = read if isinstance(read, dict) else value
    if not isinstance(value, dict):
        return str(value or "")
    return ", ".join(
        f'{k}="{v}"' if isinstance(v, str) else f"{k}={json.dumps(v, ensure_ascii=False)}"
        for k, v in value.items()
    )


def _step(raw: RawStep, lang: str) -> TranscriptStep:
    data, text = raw.data, str(raw.data.get("text", ""))

    def step(kind: StepKind, title: str, **shown: object) -> TranscriptStep:
        shown = {"text": text, "reasoning": raw.reasoning or None} | shown
        return TranscriptStep(
            actor=raw.actor, kind=kind, title_text=title, faults=raw.faults, **shown
        )

    def titled(kind: StepKind, key: str, **shown: object) -> TranscriptStep:
        return step(kind, msg(f"agent_eval.transcript.{key}", lang), **shown)

    what = raw.what
    who = "subagent" if raw.actor == "subagent" else "model"
    if what == "ask":
        key = "delegate" if data["tool"] == "delegate" else f"ask_{who}"
        arguments = _arguments(data["arguments"])
        return titled("ask", key, tool=data["tool"], arguments=arguments, text=raw.said)
    if what == "no_answer":
        if data.get("checked"):  # withheld until its guardrails' check, then shown
            return titled("answer", f"answer_{who}", text=data["checked"])
        return titled("answer", "withheld" if data.get("withheld") else f"no_answer_{who}")
    if what in ("answer", "summary"):
        return titled("answer", f"answer_{who}" if what == "answer" else "summary")
    if what == "result":
        if data["status"] != "ok":
            return titled("error", "failed", tool=data["tool"])
        return titled("result", "result" if text.strip() else "result_empty", tool=data["tool"])
    if what == "malformed":
        return titled("error", "malformed", arguments=data["raw"] or None)
    if what == "hook":
        decision = data["decision"] if data["decision"] in ("block", "ask_human") else "other"
        hook = data["hook"].upper()
        return step("notice", msg(f"agent_eval.transcript.hook_{decision}", lang, hook=hook))
    if what == "approval":
        return step("notice", msg(f"agent_eval.step.approval_{data['decision']}", lang))
    if what == "subagent":
        if data["status"] == "completed":
            return titled("result", "subagent_result")
        return step("error", msg("agent_eval.trace.subagent_ended", lang, status=data["status"]))
    if what == "compacted":
        return step("notice", msg("agent_eval.trace.compacted", lang, strategy=data["strategy"]))
    if what == "ended":
        return step("notice", msg("agent_eval.trace.ended", lang, status=data["status"]))
    return titled("error" if what == "error" else "notice", what)  # guardrail, limit, error


def _prompt(envelopes: dict[int, list[Envelope]]) -> str:
    sent = (
        str(e.payload.get("message") or "")
        for trial in sorted(envelopes)
        for e in sorted(envelopes[trial], key=lambda e: e.seq)
        if e.kind == "turn_started" and is_main(e) and e.payload.get("kind") != "compaction"
    )
    return next(sent, "")


def transcript(
    run_id: str, result: CaseResult, envelopes: dict[int, list[Envelope]], lang: str
) -> Transcript:
    """The tries of `result` played so far; `envelopes` by try number. A try stopped midway shows
    what it did, without a fault: nothing judged it."""
    trials = []
    for t in result.trials:
        kept = envelopes.get(t.trial, [])
        steps = read_steps(kept)
        if t.verdict is not None:
            mark_faults(steps, broken_rules(t.verdict, lang))
        trials.append(
            TrialTranscript(
                trial=t.trial,
                status=t.status,
                reason_text=t.reason_text,
                forgotten=t.has_trace and not kept,
                steps=[_step(s, lang) for s in steps],
            )
        )
    return Transcript(
        run_id=run_id, case_id=result.case_id, prompt=_prompt(envelopes), trials=trials
    )
