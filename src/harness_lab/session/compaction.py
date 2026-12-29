"""V1.4 story 4 (CAP-5): compaction and sliding window of the main chat's short memory.

Pure helpers of the session: which strategies apply and how many exchanges they keep
(`compaction_plan`), the transcript the summary call reads (`transcript_entries`), and the
local documentations still read in the history once old exchanges left it (`kept_docs`).
Spec v2-agents P6: the first tier, `clear_tool_results` (the old tool results replaced by a
marker, no model call, `clear_plan`), and the summary written in sections (`sectioned`).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from typing import Any, Literal, NamedTuple

Strategy = Literal["compaction", "sliding_window", "clear_tool_results"]
# The strategies that summarize or remove whole exchanges (`compaction_plan`, overflow cards).
STRATEGIES: tuple[Strategy, ...] = ("compaction", "sliding_window")
# P6: the first tier, which keeps every exchange and only clears their old tool results.
CLEAR_TOOL_RESULTS: Strategy = "clear_tool_results"
ALL_STRATEGIES: tuple[Strategy, ...] = (*STRATEGIES, CLEAR_TOOL_RESULTS)
TOOL_RESULT = "tool_result"  # `SegmentKind.TOOL_RESULT`: the only steps the clearing touches
SECTIONS = ("goal", "decisions", "facts", "todo")  # `session.compaction.sections.*`
COMPONENT = "short_memory.compaction"  # the summary call's and the summary's component
LOAD_TOOL_DOC = "load_tool_doc"  # the lazy loading meta-tool (AD-25)
LABELS = ("previous", "user", "assistant", "tool", "resource")  # `session.compaction.transcript.*`


class Plan(NamedTuple):
    """One strategy for a history of `n` exchanges: `kept` recent ones stay, the `n - kept`
    oldest are summarized or removed; unavailable, `reason` is the key under
    `session.overflow.choices.unavailable`."""

    strategy: Strategy
    available: bool
    kept: int
    removed: int
    reason: str | None = None


def _largest(low: int, high: int, fits: Callable[[int], bool]) -> int:
    """The largest `k` of `[low, high]` that fits, `fits(low)` being true and `fits`
    monotone (fewer exchanges kept, smaller context): a dichotomy, O(log n) calls."""
    while low < high:
        middle = (low + high + 1) // 2
        if fits(middle):
            low = middle
        else:
            high = middle - 1
    return low


def compaction_plan(
    n: int,
    fits: Callable[[int, bool], bool] | None,
    keep: int,
    overflow: bool,
) -> dict[Strategy, Plan]:
    """The two strategies for `n` exchanges (a summary already there counts as one).

    At an overflow, `fits(k, compacted)` says whether the refused call holds with the `k`
    most recent exchanges (after a summary when `compacted`): the sliding window keeps at
    least the last one and removes at least one; the compaction summarizes at least one.
    A choice whose minimum still does not hold is unavailable (`still_too_long`). Outside
    an overflow, both keep `keep` exchanges and need more than that (`too_few`)."""
    if not overflow:
        enough = n > keep
        reason = None if enough else "too_few"
        return {s: Plan(s, enough, min(keep, n), max(0, n - keep), reason) for s in STRATEGIES}
    assert fits is not None
    plans: dict[Strategy, Plan] = {}
    if n == 0:
        return {s: Plan(s, False, 0, 0, "too_few") for s in STRATEGIES}
    if not fits(0, True):
        plans["compaction"] = Plan("compaction", False, 0, n, "still_too_long")
    else:
        kept = _largest(0, n - 1, lambda k: fits(k, True))
        plans["compaction"] = Plan("compaction", True, kept, n - kept)
    if n == 1:
        plans["sliding_window"] = Plan("sliding_window", False, 1, 0, "single")
    elif not fits(1, False):
        plans["sliding_window"] = Plan("sliding_window", False, 1, n - 1, "still_too_long")
    else:
        kept = _largest(1, n - 1, lambda k: fits(k, False))
        plans["sliding_window"] = Plan("sliding_window", True, kept, n - kept)
    return {s: plans[s] for s in STRATEGIES}


class Cleared(NamedTuple):
    """`clear_tool_results`' outcome: the history with its old tool results replaced, how
    many were (`results`), their tokens before (`tokens`) and the tokens freed (`saved`,
    their tokens minus the markers')."""

    exchanges: tuple[Any, ...]
    results: int
    tokens: int
    saved: int


def clear_tool_results(
    exchanges: Sequence[Any], keep: int, marker: str, count: Callable[[str], int]
) -> Cleared:
    """P6, pure: the tool results of every exchange but the `keep` most recent (at least one,
    the last exchange stays whole) replaced by `marker` (`{tokens}`: the result's tokens by
    `count`), without any model call. Only a tool result proper is cleared (a loaded
    documentation or skill stays, the model still needs it), one already cleared is not
    counted again. The exchanges are `NamedTuple`s with `steps`; a cleared step keeps its
    other keys and gets `cleared` (its tokens)."""
    cut = max(0, len(exchanges) - max(1, keep))
    out: list[Any] = []
    results = tokens = saved = 0
    for i, ex in enumerate(exchanges):
        if i >= cut or getattr(ex, "summary", False):
            out.append(ex)
            continue
        steps = []
        for step in ex.steps:
            content = step.get("content")
            clearable = (
                step.get("role") == "tool"
                and step.get("kind", TOOL_RESULT) == TOOL_RESULT
                and "cleared" not in step
                and isinstance(content, str)
                and content
            )
            if not clearable:
                steps.append(step)
                continue
            before = count(content)
            text = marker.format(tokens=before)
            if count(text) >= before:  # a marker as long as the result frees nothing
                steps.append(step)
                continue
            kept = {k: v for k, v in step.items() if k != "compressed_from"}
            steps.append(kept | {"content": text, "cleared": before})
            results, tokens, saved = results + 1, tokens + before, saved + before - count(text)
        changed = any(a is not b for a, b in zip(steps, ex.steps, strict=True))
        out.append(ex._replace(steps=tuple(steps)) if changed else ex)
    return Cleared(tuple(out), results, tokens, saved)


def clear_plan(cleared: Cleared, n: int, keep: int) -> Plan:
    """P6: the `clear_tool_results` choice for `n` exchanges; `removed` counts the tool
    results it clears. Unavailable with no more exchanges than `keep` (`too_few`) or no
    old tool result to clear (`no_tool_results`)."""
    kept = min(keep, n)
    if n <= keep:
        return Plan(CLEAR_TOOL_RESULTS, False, kept, 0, "too_few")
    if not cleared.results:
        return Plan(CLEAR_TOOL_RESULTS, False, kept, 0, "no_tool_results")
    return Plan(CLEAR_TOOL_RESULTS, True, kept, cleared.results)


def _heading(line: str) -> str:
    """A line read as a title: its `#`, `*` and trailing `:` left out, case folded."""
    return line.strip().lstrip("#*").strip().rstrip(":*").strip().casefold()


def sectioned(text: str, titles: dict[str, str], empty: str) -> str:
    """P6: the summary in its four sections (`SECTIONS`, titles in the session's language).
    The model is asked for them; a title counts only on a line of its own (« ## Objectif »,
    « **Objectif :** »), never inside a sentence. A title it left out is added at the end
    with `empty`, and a summary without any of them goes whole under the first one. The
    caller passes as `empty` what is true of a missing section: nothing to report, or the
    summary cut at its output bound."""
    text = text.strip()
    headings = {_heading(line) for line in text.splitlines()}
    missing = [key for key in SECTIONS if titles[key].casefold() not in headings]
    if not missing:
        return text
    if len(missing) == len(SECTIONS):
        first, *rest = SECTIONS
        parts = [f"## {titles[first]}\n{text}"] + [f"## {titles[k]}\n{empty}" for k in rest]
        return "\n".join(parts)
    return "\n".join([text, *(f"## {titles[k]}\n{empty}" for k in missing)])


def transcript_entries(exchanges: Iterable[Any], labels: dict[str, str]) -> list[str]:
    """One text per exchange to summarize, oldest first: the previous summary, or the user's
    message (already masked by the guardrails) and the final answer; a tool result is named
    with its size only, and so is an MCP resource joined to the message (S34). `labels`:
    `previous`, `user`, `assistant`, `tool` and `resource` (`{name}`, `{chars}`)."""
    entries = []
    for ex in exchanges:
        if getattr(ex, "summary", False):
            entries.append(f"{labels['previous']} {ex.text}".strip())
            continue
        lines = [f"{labels['user']} {ex.user}"]
        for joined in getattr(ex, "attachments", ()):
            # Its address as the guardrails left it in its header; masked there, its server only.
            header = joined.text.partition("\n")[0]
            name = joined.uri if joined.uri in header else joined.server
            lines.append(labels["resource"].format(name=name, chars=len(joined.text)))
        for step in ex.steps:
            if step.get("role") == "tool":
                content = step.get("content")
                size = len(content) if isinstance(content, str) else 0
                lines.append(labels["tool"].format(name=step.get("name") or "?", chars=size))
        lines.append(f"{labels['assistant']} {ex.text}")
        entries.append("\n".join(lines))
    return entries


def kept_docs(exchanges: Sequence[Any], loaded: Iterable[str]) -> set[str]:
    """D16-b (local mode): the documentations still read in the history, those whose
    `load_tool_doc` call is in a kept exchange's steps."""
    named = {
        call.get("arguments", {}).get("tool")
        for ex in exchanges
        for step in ex.steps
        if step.get("role") == "assistant"
        for call in step.get("tool_calls") or []
        if call.get("name") == LOAD_TOOL_DOC and isinstance(call.get("arguments"), dict)
    }
    return {d for d in loaded if d in named}
