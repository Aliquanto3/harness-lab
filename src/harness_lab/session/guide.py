"""Lot H (H1): the scripted guided tour, without any model (report I-01).

A scenario may declare `guide_steps`, one per sentence of `do_steps_text`: the element to
point at (`target`), the condition that checks the step (`done_when`) and what « Faire cette
étape » does (`action`, optional). The vocabulary is closed, checked when the content loads,
and copied in `app.js` (`GUIDE_TARGETS`, `GUIDE_ACTIONS`; a test reads both).

`evaluate` is pure: from the facts the session observed since the scenario's launch, in
order, it says which steps are done. Rules:

- `turn_completed:n`: at least `n` turns completed since the launch, the last one after the
  previous step was done (« renvoyez le second prompt » after turning the memory off);
- `brick_off:x`, `prompt_changed`: a state, true while it holds (the prompt must have changed
  since the launch and differ from the default);
- `prompt_filled:i`, `compare_opened`: signalled by the page; `manual`: only by a tick.

The first step not done that waits for the session (`turn_completed`, `brick_off`,
`prompt_changed`) stops the evaluation: a later one is not checked before it. A step done
checks the earlier ones too (doing step 3 means steps 1 and 2 were passed).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

# `None`: no argument; `prompt`: a suggested prompt's index (from 0); `count`: from 1;
# `brick`: a brick id (checked against the registry by `load_scenarios`).
ArgKind = Literal["prompt", "count", "brick"] | None

TARGETS: dict[str, ArgKind] = {
    "chip": "prompt",
    "send": None,
    "brick": "brick",
    "system_prompt_edit": None,
    "replay": None,
    "answer": None,
    "reasoning": None,
    "compare": None,
}
CONDITIONS: dict[str, ArgKind] = {
    "turn_completed": "count",
    "brick_off": "brick",
    "prompt_filled": "prompt",
    "prompt_changed": None,
    "compare_opened": None,
    "manual": None,
}
ACTIONS: dict[str, ArgKind] = {
    "fill": "prompt",
    "send": "prompt",
    "brick_off": "brick",
    "set_system_prompt": None,
    "replay": None,
    "open_reasoning": None,
    "open_compare": None,
}
# Conditions the page signals (`guide_mark` with `signal`), and the ones that never wait for
# the session: a later step is evaluated past them.
FRONT_CONDITIONS = frozenset({"prompt_filled", "compare_opened"})
NON_BLOCKING = FRONT_CONDITIONS | {"manual"}

# A fact the session observed, in order: `("turn",)` a turn completed; `("bricks", wanted,
# prompt_text, prompt_is_default)` the bricks' state; `("signal", condition)` from the page;
# `("mark", index, done)` a tick, or « Faire cette étape » on a step the session cannot see.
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
    if kind == "brick":
        return name, arg
    if not arg.isdigit() or (kind == "count" and int(arg) < 1):
        raise ValueError(f"guide: {term!r} needs a number from {1 if kind == 'count' else 0}")
    return name, int(arg)


def evaluate(conditions: Sequence[str], facts: Sequence[Fact]) -> list[bool]:
    """Which steps are done, from their `done_when` and the facts since the launch."""
    parsed = [parse(c, CONDITIONS) for c in conditions]
    done_at: list[int | None] = [None] * len(parsed)
    turns, last_turn = 0, -1
    wanted: frozenset[str] | None = None
    prompt_text: str | None = None
    prompt_custom = False  # changed since the launch, and not the default
    signals: set[str] = set()

    def previous(j: int) -> int:
        return max((d for d in done_at[:j] if d is not None), default=-1)

    def holds(j: int) -> bool:
        name, arg = parsed[j]
        if name == "turn_completed":
            return turns >= int(arg or 0) and last_turn > previous(j)
        if name == "brick_off":
            return wanted is not None and arg not in wanted
        if name == "prompt_changed":
            return prompt_custom
        if name in FRONT_CONDITIONS:
            return conditions[j] in signals
        return False  # manual

    def check(j: int, seq: int) -> None:
        for k in range(j + 1):
            if done_at[k] is None:
                done_at[k] = seq

    for seq, fact in enumerate(facts):
        kind = fact[0]
        if kind == "turn":
            turns, last_turn = turns + 1, seq
        elif kind == "bricks":
            wanted = frozenset(fact[1])  # type: ignore[arg-type]
            text, is_default = fact[2], bool(fact[3])
            if prompt_text is not None and text != prompt_text:
                prompt_custom = not is_default
            elif is_default:
                prompt_custom = False
            prompt_text = text  # type: ignore[assignment]
        elif kind == "signal":
            signals.add(str(fact[1]))
        elif kind == "mark":
            index, on = int(fact[1]), bool(fact[2])  # type: ignore[call-overload]
            if 0 <= index < len(done_at):
                if on:
                    check(index, seq)
                else:
                    done_at[index:] = [None] * (len(done_at) - index)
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
    return [d is not None for d in done_at]


def current(done: Sequence[bool]) -> int | None:
    """The first step not done; `None` once all are (the tour is over) or without steps."""
    return next((i for i, d in enumerate(done) if not d), None)
