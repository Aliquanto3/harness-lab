"""The hooks of the `hooks` brick: deterministic code at fixed points of the turn (AD-13).

A hook is a pure function `hook(ctx) -> HookResult | None`: it reads a frozen view of the
turn and returns a decision, never writes a file or a state (AD-23). The session calls the
active hooks, validates their decision, emits it and applies its effects.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, NamedTuple, get_args

import httpx
import yaml
from pydantic import BaseModel, Field, model_validator

from harness_lab import config
from harness_lab.messages import msg
from harness_lab.permissions import (
    PROVIDED_RULES,
    Decision,
    Rule,
    evaluate,
    network_subject,
    path_subject,
)
from harness_lab.session.effects import AuditAppend, Effect
from harness_lab.tools.native import demo_relative, weekday
from harness_lab.tools.parser import ToolCall
from harness_lab.tools.registry import ToolError, ToolSpec
from harness_lab.trace.catalog import HookDecision, HookPoint
from harness_lab.trace.envelope import Envelope

POINTS: tuple[HookPoint, ...] = get_args(HookPoint)
# AD-13: the decisions each point accepts; any other is traced and counts as `allow`.
ALLOWED: dict[HookPoint, frozenset[HookDecision]] = {
    "on_user_message": frozenset({"allow", "modify"}),
    "before_model_call": frozenset({"allow", "block"}),
    "before_tool": frozenset({"allow", "block", "modify", "ask_human"}),
    "after_tool": frozenset({"allow"}),
    "on_turn_end": frozenset({"allow", "block"}),
}
CONFIDENTIAL = "confidentiel"  # the sub-folder of `content/demo_files/` H1 protects
AUDIT = "file.audit"  # the component of the audit log's node and `effect_applied`
_MONTHS_FR = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)
# Languages (1/5): H3's date in English and German, days from Monday.
_WEEKDAYS = {
    "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
    "de": ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"),
}
_MONTHS = {
    "en": (
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ),
    "de": (
        "Januar",
        "Februar",
        "März",
        "April",
        "Mai",
        "Juni",
        "Juli",
        "August",
        "September",
        "Oktober",
        "November",
        "Dezember",
    ),
}


class HookText(BaseModel):
    label_text: str = Field(min_length=1)
    description_text: str = Field(min_length=1)


class HooksContent(BaseModel):
    """`content/hooks.yaml` (AD-19)."""

    hooks: dict[str, HookText]
    points: dict[HookPoint, str]
    injection: str = Field(min_length=1)  # H3's text, `{date}` replaced at each turn
    audit_label_text: str = Field(min_length=1)
    # Languages (1/5): the language the texts were asked in, set by `load_hooks_content`
    # (never in the file); H3 writes its date in it.
    language: str = config.DEFAULT_LANGUAGE

    @model_validator(mode="after")
    def _every_point_labelled(self) -> HooksContent:
        missing = set(POINTS) - set(self.points)
        if missing:
            raise ValueError(f"missing point labels for {sorted(missing)}")
        return self


def load_hooks_content(ids: Iterable[str], lang: str | None = None) -> HooksContent:
    """Raises on a missing or invalid file, or a declared hook without text. `language` is
    the one of the file read (H3's date follows its sentence): French when it answered."""
    asked = config.as_language(lang) if lang is not None else config.current_language()
    path = config.content_file("hooks.yaml", asked)
    language = asked if path != config.content_file("hooks.yaml", "fr") else "fr"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    content = HooksContent.model_validate(data).model_copy(update={"language": language})
    missing = [i for i in ids if i not in content.hooks]
    if missing:
        raise ValueError(f"{path}: no text for hooks {missing}")
    return content


@dataclass(frozen=True)
class HookContext:
    """A read-only view of the turn at one point (AD-13)."""

    point: HookPoint
    turn_id: str
    call: ToolCall | None = None  # before_tool, after_tool: the resolved call
    spec: ToolSpec | None = None
    result: str | None = None  # after_tool: the text reinjected
    events: tuple[Envelope, ...] = ()  # the turn's events so far
    status: str | None = None  # on_turn_end: the turn's status
    context_id: str = "main"  # `main` or a sub-agent's `sub{n}` (AD-11)
    content: HooksContent | None = None
    now: datetime = field(default_factory=lambda: datetime.now().astimezone())
    # Languages (5/5): the session's language, that of every text a hook writes (refusal,
    # audit line, decision), never `settings.json`'s.
    language: str = config.DEFAULT_LANGUAGE
    # P5: the permission table H1 and H5 read, the turn's frozen copy (`TurnState`).
    permission_rules: tuple[Rule, ...] = PROVIDED_RULES


@dataclass(frozen=True)
class HookResult:
    decision: HookDecision
    detail_text: str
    effects: tuple[Effect, ...] = ()
    injection: str | None = None  # on_user_message `modify`: the text placed before it
    arguments: dict[str, Any] | None = None  # before_tool `modify`: the new arguments
    preview: dict[str, str] | None = None  # before_tool `ask_human`: {method, url, body}
    # P5: the permission rule that decided (`hook_decided.rule_id`, `rule_text`).
    rule_id: str | None = None
    rule_text: str | None = None


class Hook(NamedTuple):
    id: str
    points: frozenset[HookPoint]
    fn: Callable[[HookContext], HookResult | None]


# ---------- H1: sensitive file guard ----------


def rule_text(decision: Decision, lang: str) -> str:
    """« Refuser read_file(confidentiel/**) », the verb in `lang`; the scope's default named
    as such when no rule matched."""
    if decision.rule is None:
        return msg(f"hooks.permissions.default.{decision.effect}", lang)
    verb = msg(f"hooks.permissions.verbs.{decision.rule.effect}", lang)
    return f"{verb} {decision.rule.text}"


def _decided(kind: str, decision: Decision, text: str, lang: str, **kw: Any) -> HookResult:
    rule = decision.rule
    return HookResult(
        kind,  # type: ignore[arg-type]
        text,
        rule_id=rule.rule_id if rule else None,
        rule_text=rule_text(decision, lang),
        **kw,
    )


def guard(ctx: HookContext) -> HookResult | None:
    """Blocks any `reads_local_path` tool whose path, resolved as `read_file` resolves it,
    a deny rule of the permission table matches (P5; the rule shipped: the confidential
    folder and what it holds). Compares the path relative to the demonstration folder
    (AD-14), case-folded: `confidentiel/…` is refused whatever the language, and whatever
    folder the file is finally read from (languages 3/5)."""
    spec, call = ctx.spec, ctx.call
    if spec is None or call is None or not spec.reads_local_path:
        return None
    path = call.arguments.get(spec.reads_local_path)
    if not isinstance(path, str):
        return None
    rel = demo_relative(path)
    if rel is None:
        return None  # outside the demo folder: `read_file`'s confinement refuses it (AD-14)
    lang = ctx.language
    decision = evaluate(ctx.permission_rules, "path", call.name, path_subject(rel.as_posix()))
    rule = decision.rule
    if decision.effect == "deny":
        assert rule is not None  # the path default is `allow`
        if rule.rule_id == CONFIDENTIAL:  # the rule shipped keeps H1's own sentence
            text = msg("hooks.h1.blocked", lang, path=path)
        else:
            text = msg("hooks.h1.denied", lang, path=path, rule=rule_text(decision, lang))
        return _decided("block", decision, text, lang)
    if rule is None:
        return _decided("allow", decision, msg("hooks.h1.allowed", lang, path=path), lang)
    text = msg("hooks.h1.allowed_rule", lang, path=path, rule=rule_text(decision, lang))
    return _decided("allow", decision, text, lang)


def hidden(rules: Iterable[Rule], tool: str) -> Callable[[str], bool]:
    """P5: `rel` (relative to the demonstration folder) a deny rule of `rules` covers for
    `tool`: `read_file`'s listing and its « absent » message never name it."""
    rules = tuple(rules)

    def covered(rel: str) -> bool:
        return evaluate(rules, "path", tool, path_subject(rel)).effect == "deny"

    return covered


# ---------- H2: audit log ----------


def _line(ts: datetime, turn_id: str, what: str, detail: str, status: str) -> str:
    detail = " ".join(detail.replace("|", "/").split()) or "-"
    stamp = ts.astimezone().isoformat(timespec="seconds")
    return f"{stamp} | {turn_id} | {what} | {detail} | {status}"


def audit(ctx: HookContext) -> HookResult | None:
    """Stateless: logs the turn's events after its last write (`effect_applied` on
    `file.audit`), so the file stays in order though it writes at two points."""
    events, lang = ctx.events, ctx.language
    last = max(
        (i for i, e in enumerate(events) if e.kind == "effect_applied" and e.component == AUDIT),
        default=-1,
    )
    lines = []
    # Each `tool_ended` names the tool its `tool_started` (same step) ran: a delegation's
    # sub-agent runs its own tools in between (story 19), maybe logged before it ends.
    started = {
        e.step_id: f"{e.payload['tool']} {json.dumps(e.payload['arguments'], ensure_ascii=False)}"
        for e in events
        if e.kind == "tool_started"
    }
    asked = {  # a refused call has no `tool_started`: its tool and host come from here
        e.payload["approval_id"]: e.payload for e in events if e.kind == "approval_requested"
    }

    def where(event: Envelope) -> str:
        """The turn, and a sub-agent's context when the event is its own (story 19)."""
        context = event.context_id or ""
        return f"{ctx.turn_id}.{context}" if context.startswith("sub") else ctx.turn_id

    for event in events[last + 1 :]:
        p = event.payload
        if event.kind == "model_call_ended":
            read, made = p["prompt_tokens"], p["output_tokens"]
            detail = msg("hooks.h2.tokens", lang, read=read, made=made)
            what = msg("hooks.h2.model_call", lang)
            lines.append(_line(event.ts, where(event), what, detail, p["stop_reason"]))
        elif event.kind == "tool_ended":
            tool = started.get(event.step_id, "?")
            what = msg("hooks.h2.tool_call", lang)
            lines.append(_line(event.ts, where(event), what, tool, p["status"]))
        elif event.kind == "tool_call_malformed":
            what, status = msg("hooks.h2.tool_refused", lang), msg("hooks.h2.refused", lang)
            lines.append(_line(event.ts, where(event), what, p["detail_text"], status))
        elif event.kind == "hook_decided" and p["decision"] == "block":
            what = msg("hooks.h2.blocked_by", lang, hook=p["hook"].upper())
            status = msg("hooks.h2.blocked", lang)
            lines.append(_line(event.ts, where(event), what, p["detail_text"], status))
        elif event.kind == "approval_resolved":
            request = asked.get(p["approval_id"], {"tool": "?", "destination": "?"})
            detail = msg(
                "hooks.h2.towards", lang, tool=request["tool"], destination=request["destination"]
            )
            status = msg(f"hooks.h2.approval.{p['decision']}", lang)
            what = msg("hooks.h2.human_validation", lang)
            lines.append(_line(event.ts, where(event), what, detail, status))
    if ctx.point == "on_turn_end":
        what = msg("hooks.h2.turn_end", lang)
        lines.append(_line(ctx.now, ctx.turn_id, what, "", ctx.status or "?"))
    if not lines:
        return None
    return HookResult(
        "allow",
        msg("hooks.h2.lines", lang, count=len(lines)),
        effects=(AuditAppend(lines=lines),),
    )


# ---------- H3: context injection ----------


def date_fr(now: datetime) -> str:
    """« jeudi 24 septembre 2026, 10 h 12 »."""
    day = f"{weekday(now, 'fr')} {now.day} {_MONTHS_FR[now.month - 1]} {now.year}"
    return f"{day}, {now.hour} h {now.minute:02d}"


def date_text(now: datetime, lang: str) -> str:
    """H3's date in `lang`: « Thursday 24 September 2026, 10:12 », « Donnerstag, 24.
    September 2026, 10:12 Uhr »; French (`date_fr`) for any other language."""
    if lang == "en":
        day = f"{_WEEKDAYS['en'][now.weekday()]} {now.day} {_MONTHS['en'][now.month - 1]}"
        return f"{day} {now.year}, {now.hour}:{now.minute:02d}"
    if lang == "de":
        day = f"{_WEEKDAYS['de'][now.weekday()]}, {now.day}. {_MONTHS['de'][now.month - 1]}"
        return f"{day} {now.year}, {now.hour}:{now.minute:02d} Uhr"
    return date_fr(now)


def inject(ctx: HookContext) -> HookResult | None:
    """Adds the workstation's date and the mission's rules before the user's message."""
    if ctx.content is None:
        return None
    text = ctx.content.injection.replace("{date}", date_text(ctx.now, ctx.content.language))
    return HookResult("modify", msg("hooks.h3.injected", ctx.language), injection=text)


# ---------- H5: human validation ----------


def ask(ctx: HookContext) -> HookResult | None:
    """Asks a human before any network tool sends its request, showing exactly what would
    leave the workstation, unless a rule of the permission table decides (P5): a deny
    blocks it, an allow lets it leave without asking. A refused preview sends nothing: the
    executor refuses the call. A destination without host, or an MCP server's tool (out of
    the rules' reach, P5), always asks."""
    spec, call = ctx.spec, ctx.call
    if spec is None or call is None or not spec.network or spec.preview is None:
        return None
    try:
        preview = spec.preview(**call.arguments)
    except ToolError:
        return None
    lang, name, target = ctx.language, call.name, host(preview["url"])
    if spec.is_mcp:  # rules name the native tools only: an MCP server always asks (as before)
        return HookResult(
            "ask_human", msg("hooks.h5.ask", lang, name=name, host=target), preview=preview
        )
    subject = network_subject(preview["url"])
    decision = (
        evaluate(ctx.permission_rules, "network", name, subject)
        if subject is not None
        else Decision("ask", None)  # no host: never allowed by a rule
    )
    if decision.effect == "deny":
        rule = rule_text(decision, lang)
        text = msg("hooks.h5.denied", lang, name=name, host=target, rule=rule)
        return _decided("block", decision, text, lang)
    if decision.effect == "allow":
        rule = rule_text(decision, lang)
        text = msg("hooks.h5.allowed", lang, name=name, host=target, rule=rule)
        return _decided("allow", decision, text, lang)
    text = msg("hooks.h5.ask", lang, name=name, host=target)
    return _decided("ask_human", decision, text, lang, preview=preview)


def host(url: str) -> str:
    """The destination as the sender parses it (`httpx`), never another parser."""
    try:
        return httpx.URL(url).host or url
    except (httpx.InvalidURL, ValueError):  # ValueError: an invalid IDNA host
        return url


DEMO_HOOKS = (
    Hook("h1", frozenset({"before_tool"}), guard),
    Hook("h2", frozenset({"after_tool", "on_turn_end"}), audit),
    Hook("h3", frozenset({"on_user_message"}), inject),
    Hook("h5", frozenset({"before_tool"}), ask),
)
