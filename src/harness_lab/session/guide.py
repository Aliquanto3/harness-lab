"""Lot H (H1), lot V (V7): the scripted guided tour, without any model (report I-01).

A scenario may declare `guide_steps`, one per sentence of `do_steps_text`: the element to
point at (`target`), the condition that checks the step (`done_when`) and what « Faire cette
étape » does (`action`, optional). The vocabulary is closed, checked when the content loads,
and copied in `app.js` (`GUIDE_TARGETS`, `GUIDE_ACTIONS`…; a test reads both).

`evaluate` is pure: from the facts the session observed since the scenario's launch, in
order, it says which steps are done. Rules:

- a moment (`turn_completed:n`, `turn_ended:n`, `tool_called:x`, `tool_asked:x`,
  `approval_resolved`, `overflow_resolved`, `conversation_cleared`, `cache_cleared`,
  `eval_run_ended:n`) must come after the previous step was done; with `n`, it is at least the
  `n`-th since the launch (« renvoyez le second prompt » after turning the memory off); a turn
  must have started after the previous step, or the one whose tool call checked that step would
  also count for « envoyez le second prompt »;
- `tool_called:x`: the tool ran, even to an error; `tool_asked:x`: also when a hook blocked the
  call or the person refused it (the scenario where the block is what there is to see);
- a state (`brick_on:x`, `brick_off:x`, `option_on:x`, `option_off:x`, `trio_cut`,
  `prompt_changed`) is true while it holds (the prompt must have changed since the launch and
  differ from the default);
- signalled by the page: `prompt_filled:i` and `compare_opened` count even early; what the
  learner opens (`step_opened:type`, `drawer_opened:x`, `map_opened`, `spend_opened`) counts
  once the previous step is done; `manual`: only by a tick.

The first step not done that waits for the session stops the evaluation: a later one is not
checked before it. A step the page signals, or a `manual` one, does not stop it. A step done
checks the earlier ones too (doing step 3 means steps 1 and 2 were passed). A tick counts for the
moments it passes: after « Passer cette étape » on the first prompt never sent, the second one is
still « turn_completed:2 », once sent.

`missed` says that the current step waits for a tool and that the last turn ended without it: a
small local model often answers by itself, which is no error.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Literal

# `None`: no argument; `prompt`: a suggested prompt's index (from 0); `count`: from 1; `brick`,
# `option` (`tools.calculator`, `mcp.datagouv`, `hooks.h1`, `skills.caveman`,
# `guardrails.pii=block`, `rag.rerank`), `guardrail` and `tool` (`remember`,
# `local__define_term`): checked
# against the registries by `load_scenarios`; `step`: one of `STEP_TYPES`; `page`: of `PAGES`.
ArgKind = Literal["prompt", "count", "brick", "option", "guardrail", "tool", "step", "page"] | None

# The steps of Orchestration a tour may name: a tool's run (`tool_doc`: the loading of an MCP
# documentation), its result put back (`reinject`), a model call, the delegation, and
# `outbound`, any step that sent data out of the workstation.
STEP_TYPES = (
    "tool",
    "tool_doc",
    "reinject",
    "call",
    "delegate",
    "rag",
    "rerank",
    "compression",
    "hook",
    "outbound",
)
PAGES = ("/llm", "/rag", "/mcp", "/diagnostic", "/security", "/evaluation")

TARGETS: dict[str, ArgKind] = {
    "chip": "prompt",
    "send": None,
    "brick": "brick",
    "system_prompt_edit": None,
    "replay": None,
    "answer": None,
    "reasoning": None,
    "compare": None,
    "drawer": "brick",
    "option": "option",
    "clear": None,
    "clear_cache": None,
    "step": "step",
    "orchestration": None,
    "context": None,
    "schema": None,
    "gauge": None,
    "cache_gauge": None,
    "hooks_band": None,
    "approval": None,
    "overflow": None,
    "trifecta": None,
    "map": None,
    "spend": None,
    "page": "page",
}
CONDITIONS: dict[str, ArgKind] = {
    "turn_completed": "count",
    "brick_off": "brick",
    "prompt_filled": "prompt",
    "prompt_changed": None,
    "compare_opened": None,
    "manual": None,
    "turn_ended": "count",
    "brick_on": "brick",
    "option_on": "option",
    "option_off": "option",
    "trio_cut": None,
    "tool_called": "tool",
    "tool_asked": "tool",
    "approval_resolved": None,
    "overflow_resolved": None,
    "conversation_cleared": None,
    "cache_cleared": None,
    "eval_run_ended": "count",
    "step_opened": "step",
    "drawer_opened": "brick",
    "map_opened": None,
    "spend_opened": None,
}
ACTIONS: dict[str, ArgKind] = {
    "fill": "prompt",
    "send": "prompt",
    "brick_off": "brick",
    "set_system_prompt": None,
    "replay": None,
    "open_reasoning": None,
    "open_compare": None,
    "brick_on": "brick",
    "option_on": "option",
    "option_off": "option",
    "try_guardrail": "guardrail",
    "clear": None,
    "clear_cache": None,
    "open_step": "step",
    "open_drawer": "brick",
    "open_map": None,
    "open_spend": None,
    "open_page": "page",
    # V9: step 3 of the page Évaluation (the comparison and its answers).
    "open_eval_compare": None,
}
# Conditions the page signals (`guide_mark` with `signal`): the first ones count even before
# their step's turn, the others (an opening) once the previous step is done.
_EARLY = frozenset({"prompt_filled", "compare_opened"})
FRONT_CONDITIONS = _EARLY | {"step_opened", "drawer_opened", "map_opened", "spend_opened"}
# They never wait for the session: a later step is evaluated past them.
NON_BLOCKING = FRONT_CONDITIONS | {"manual"}
# The conditions a model may leave unmet by answering without the tool.
TOOL_CONDITIONS = frozenset({"tool_called", "tool_asked"})
# What only the learner decides: a step waiting for it never has an action that does it.
DECISIONS = frozenset({"approval_resolved", "overflow_resolved"})

# A fact the session observed, in order:
# - `("turn_start",)`; `("turn",)` a turn completed; `("turn_over", status)` a turn that ended
#   another way with something to read (`limit`, `blocked`, `overflow`);
# - `("tool", name, ran)`: a call over, `ran` false when it was blocked or refused;
# - `("bricks", wanted, prompt_text, prompt_is_default[, on])`: the bricks' state; `on`, the
#   options switched on (`tools.calculator`, `guardrails.pii=block`) and `trio` while the three
#   sides of the lethal trio are lit;
# - `("event", condition)`: a moment without argument, or `eval_run_ended`;
# - `("signal", condition)` from the page; `("mark", index, done)` a tick, or « Faire cette
#   étape » on a step the session cannot see.
Fact = tuple[object, ...]


def parse(term: str, vocabulary: dict[str, ArgKind]) -> tuple[str, str | int | None]:
    """`"turn_completed:2"` → `("turn_completed", 2)`. `ValueError` on an unknown name, a
    missing, extra or malformed argument."""
    name, sep, arg = term.partition(":")
    if name not in vocabulary:
        raise ValueError(f"guide: unknown term {term!r}")
    kind = vocabulary[name]
    if kind is None:
        if sep:
            raise ValueError(f"guide: {name!r} takes no argument ({term!r})")
        return name, None
    if not arg:
        raise ValueError(f"guide: {name!r} needs an argument ({term!r})")
    if kind == "step" and arg not in STEP_TYPES:
        raise ValueError(f"guide: {term!r}: no such step type, one of {', '.join(STEP_TYPES)}")
    if kind == "page" and arg not in PAGES:
        raise ValueError(f"guide: {term!r}: no such page, one of {', '.join(PAGES)}")
    if kind == "option" and not all(arg.partition(".")):
        raise ValueError(f"guide: {term!r} needs a brick and its option (`tools.calculator`)")
    if kind not in ("prompt", "count"):
        return name, arg
    if not arg.isdigit() or (kind == "count" and int(arg) < 1):
        raise ValueError(f"guide: {term!r} needs a number from {1 if kind == 'count' else 0}")
    return name, int(arg)


def _replay(conditions: Sequence[str], facts: Sequence[Fact]) -> list[int | None]:
    """The rank of the fact that checked each step, `None` while it is not done."""
    parsed = [parse(c, CONDITIONS) for c in conditions]
    done_at: list[int | None] = [None] * len(parsed)
    counts: Counter[str] = Counter()
    last: dict[str, int] = {}  # a moment or a signal → the rank of its last fact
    started: int | None = None  # the turn under way
    wanted: frozenset[str] | None = None
    options: frozenset[str] = frozenset()
    prompt_text: str | None = None
    prompt_custom = False  # changed since the launch, and not the default

    def holds(j: int) -> bool:
        name, arg = parsed[j]
        if name in ("brick_off", "brick_on"):
            return wanted is not None and (arg in wanted) == (name == "brick_on")
        if name in ("option_off", "option_on"):
            return wanted is not None and (arg in options) == (name == "option_on")
        if name == "trio_cut":
            return wanted is not None and "trio" not in options
        if name == "prompt_changed":
            return prompt_custom
        if name in _EARLY:
            return conditions[j] in last
        if name == "manual":
            return False
        counted = CONDITIONS[name] == "count"
        key = name if counted else conditions[j]
        if counted and counts[key] < int(arg or 0):
            return False
        return last.get(key, -1) > _previous(done_at, j)

    def check(j: int, seq: int) -> None:
        for k in range(j + 1):
            if done_at[k] is None:
                done_at[k] = seq

    for seq, fact in enumerate(facts):
        kind = fact[0]
        happened: tuple[str, ...] = ()
        if kind == "turn_start":
            started = seq
        elif kind == "turn":
            happened = ("turn_completed", "turn_ended")
        elif kind == "turn_over":
            happened = ("turn_ended",)
        elif kind == "tool":
            happened = (f"tool_asked:{fact[1]}",) + ((f"tool_called:{fact[1]}",) * bool(fact[2]))
        elif kind in ("event", "signal"):
            happened = (str(fact[1]),)
        elif kind == "bricks":
            wanted = frozenset(fact[1])  # type: ignore[arg-type]
            options = frozenset(fact[4]) if len(fact) > 4 else frozenset()  # type: ignore[arg-type]
            text, is_default = fact[2], bool(fact[3])
            if prompt_text is not None and text != prompt_text:
                prompt_custom = not is_default
            elif is_default:
                prompt_custom = False
            prompt_text = text  # type: ignore[assignment]
        elif kind == "mark":
            index, on = int(fact[1]), bool(fact[2])  # type: ignore[call-overload]
            if 0 <= index < len(done_at):
                if on:
                    check(index, seq)
                    _credit(parsed[: index + 1], counts)
                else:
                    done_at[index:] = [None] * (len(done_at) - index)
        for key in happened:
            counts[key] += 1
            last[key] = seq if started is None or kind not in ("turn", "turn_over") else started
        if kind in ("turn", "turn_over"):
            started = None
        advanced = True
        while advanced:
            advanced = False
            for j, (name, _) in enumerate(parsed):
                if done_at[j] is not None:
                    continue
                if holds(j):
                    check(j, seq)
                    advanced = True
                    break
                if name not in NON_BLOCKING:
                    break
    return done_at


def _credit(passed: Sequence[tuple[str, str | int | None]], counts: Counter[str]) -> None:
    """A tick passed these steps: the turns and the runs they wait for count as made, or the
    `n` of a later step would ask for one more."""
    turns = 0
    for name, arg in passed:
        if CONDITIONS[name] == "count":
            counts[name] = max(counts[name], int(arg or 0))
            turns = max(turns, int(arg or 0)) if name.startswith("turn_") else turns
        elif name in TOOL_CONDITIONS:
            turns += 1
    for name in ("turn_completed", "turn_ended"):
        counts[name] = max(counts[name], turns)


def _previous(done_at: Sequence[int | None], j: int) -> int:
    """The rank at which the steps before `j` were done, -1 without any."""
    return max((d for d in done_at[:j] if d is not None), default=-1)


def evaluate(conditions: Sequence[str], facts: Sequence[Fact]) -> list[bool]:
    """Which steps are done, from their `done_when` and the facts since the launch."""
    return [d is not None for d in _replay(conditions, facts)]


def missed(conditions: Sequence[str], facts: Sequence[Fact]) -> int | None:
    """The current step, when it waits for a tool and the last turn since the previous step
    ended without it; `None` otherwise, and again as soon as a new turn starts."""
    done_at = _replay(conditions, facts)
    at = current([d is not None for d in done_at])
    if at is None or parse(conditions[at], CONDITIONS)[0] not in TOOL_CONDITIONS:
        return None
    previous = _previous(done_at, at)
    started = max((i for i, f in enumerate(facts) if f[0] == "turn_start"), default=None)
    # V9: the turn whose tool call checked the previous step is not one that went without this
    # step's tool, however it ends (« envoyez le second prompt » was not sent yet).
    if started is not None and started < previous:
        return None
    since = facts[previous + 1 :]
    last = next((f for f in reversed(since) if f[0] in ("turn_start", "turn", "turn_over")), None)
    return at if last in (("turn",), ("turn_over", "limit")) else None


def waits_for(condition: str, conditions: Sequence[str], facts: Sequence[Fact]) -> bool:
    """Whether the moment `condition`, happening now, would check a step: clearing the
    conversation then goes on with the tour instead of starting it again."""
    before = evaluate(conditions, facts)
    after = evaluate(conditions, [*facts, ("event", condition)])
    return any(
        c == condition and a and not b for c, a, b in zip(conditions, after, before, strict=True)
    )


def current(done: Sequence[bool]) -> int | None:
    """The first step not done; `None` once all are (the tour is over) or without steps."""
    return next((i for i, d in enumerate(done) if not d), None)
