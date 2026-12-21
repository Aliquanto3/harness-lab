"""Permission rules (spec v2-agents, P5): H1 and H5 decide from a table `Tool(pattern)`.

The table is read in three groups, deny, then allow, then ask; in each group the first rule
that matches decides, so a deny always wins. With no rule matching, a path tool is allowed
(H1 as before) and a network tool asks (removing a rule never opens the network).

`parse_rule`, `matches` and `evaluate` are pure (no I/O); `load_provided` reads the rules
shipped in `content/permissions.yaml` and never raises: an invalid table falls back to
`PROVIDED_RULES`, with its reason.
"""

from __future__ import annotations

import fnmatch
import posixpath
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import httpx
import yaml

from harness_lab import config
from harness_lab.messages import KeyedError

Effect = Literal["deny", "allow", "ask"]
Scope = Literal["path", "network"]
EFFECTS: tuple[Effect, ...] = ("deny", "allow", "ask")  # the evaluation order
ANY_TOOL = "*"  # every network tool
MAX_PATTERN = 200
MAX_RULE = 400  # the whole `tool(pattern)` text, the intention's bound too
MAX_ADDED = 20  # rules a learner may add in a session
DEFAULT_EFFECT: dict[Scope, Effect] = {"path": "allow", "network": "ask"}
_RULE = re.compile(r"^\s*([^()\s]+)\s*\((.*)\)\s*$", re.S)
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_HOST = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*$")


class RuleError(KeyedError):
    """A rule refused, with its reason (a key of `messages.yaml`, `hooks.permissions.invalid`)."""


@dataclass(frozen=True)
class Rule:
    rule_id: str
    effect: Effect
    tool: str  # a tool's exposed name, or `*` (every network tool)
    pattern: str  # as written, compared case-folded
    scope: Scope
    added: bool = False  # added in the session, removable

    @property
    def text(self) -> str:
        """`tool(pattern)`, never translated; the verb is the session's (`rule_text`)."""
        return f"{self.tool}({self.pattern})"


@dataclass(frozen=True)
class Decision:
    effect: Effect
    rule: Rule | None  # `None`: no rule matched, the scope's default


# The rules shipped with the application, the same as `content/permissions.yaml` (a test
# keeps them equal): the fallback of an invalid table.
PROVIDED_RULES: tuple[Rule, ...] = (
    Rule("confidentiel", "deny", "read_file", "confidentiel/**", "path"),
    Rule("reseau", "ask", ANY_TOOL, "*", "network"),
)


def _invalid(reason: str, **kw: Any) -> RuleError:
    return RuleError(f"hooks.permissions.invalid.{reason}", **kw)


def _check_path_pattern(pattern: str) -> None:
    if "\\" in pattern:
        raise _invalid("backslash")
    if pattern.startswith("/") or re.match(r"^[A-Za-z]:", pattern):
        raise _invalid("absolute")
    for part in pattern.split("/"):
        if part in ("", ".", ".."):
            raise _invalid("segment")
        if "**" in part and part != "**":
            raise _invalid("double_star")


def _check_network_pattern(pattern: str) -> None:
    if "\\" in pattern:
        raise _invalid("backslash")
    if "://" in pattern:
        raise _invalid("scheme")
    host, slash, path = pattern.partition("/")
    if host != "*":
        bare = host.removeprefix("*.").casefold()
        if not _HOST.match(bare):
            raise _invalid("host", host=host)
    if slash:
        for part in path.split("/"):
            if part in (".", ".."):
                raise _invalid("segment")
            if "**" in part and part != "**":
                raise _invalid("double_star")


def parse_rule(
    effect: str,
    text: str,
    scopes: Mapping[str, Scope],
    *,
    rule_id: str,
    added: bool = False,
) -> Rule:
    """The rule `effect` `text` (« read_file(confidentiel/**) »), checked against the tools
    `scopes` names (exposed name -> `path` or `network`); `RuleError` with its reason."""
    if effect not in EFFECTS:
        raise _invalid("effect", effect=effect)
    if len(text) > MAX_RULE:
        raise _invalid("too_long", max=MAX_PATTERN)
    if _CONTROL.search(text):
        raise _invalid("control")
    found = _RULE.match(text)
    if found is None:
        raise _invalid("form", text=text)
    tool, pattern = found.group(1), found.group(2).strip()
    if not pattern:
        raise _invalid("empty")
    if len(pattern) > MAX_PATTERN:
        raise _invalid("too_long", max=MAX_PATTERN)
    if tool == ANY_TOOL:
        scope: Scope = "network"
    elif tool in scopes:
        scope = scopes[tool]
    else:
        raise _invalid("tool", tool=tool)
    if effect == "ask" and scope != "network":
        raise _invalid("ask_local", tool=tool)
    if scope == "path":
        _check_path_pattern(pattern)
    else:
        _check_network_pattern(pattern)
    return Rule(rule_id, effect, tool, pattern, scope, added)  # type: ignore[arg-type]


def _match_segments(pattern: list[str], parts: list[str]) -> bool:
    """`**` matches any number of segments (none too), `*` and `?` stay in one segment.

    Dynamic programming over (pattern, path) positions: linear in their product whatever
    the number of `**` (a naive backtracking is exponential in it, a self-inflicted stall)."""
    pattern = [p for i, p in enumerate(pattern) if p != "**" or i == 0 or pattern[i - 1] != "**"]
    n = len(parts)
    # `after[j]`: `pattern[i + 1:]` matches `parts[j:]`, filled from the pattern's end.
    after = [j == n for j in range(n + 1)]
    for head in reversed(pattern):
        here = [False] * (n + 1)
        for j in range(n, -1, -1):
            if head == "**":
                here[j] = after[j] or (j < n and here[j + 1])
            else:
                here[j] = j < n and after[j + 1] and fnmatch.fnmatchcase(parts[j], head)
        after = here
    return after[0]


def path_subject(rel: str) -> str:
    """A path relative to the demonstration folder, as compared: `/`, case-folded."""
    return rel.replace("\\", "/").strip("/").casefold()


def network_subject(url: str) -> tuple[str, str] | None:
    """`(host, path)` of `url` as the sender parses it (`httpx`), case-folded, the path's dot
    segments resolved; `None` when it has no host."""
    try:
        parsed = httpx.URL(url)
        if not parsed.host:  # decoding it raises on an invalid IDNA label (`xn--a`)
            return None
    except (httpx.InvalidURL, TypeError, ValueError):
        return None
    path = posixpath.normpath("/" + parsed.path.lstrip("/")) if parsed.path else "/"
    # The host as sent on the wire: lower case, an accented one in punycode.
    return parsed.raw_host.decode("ascii").casefold(), path.casefold().lstrip("/")


def _match_host(pattern: str, host: str) -> bool:
    if pattern == "*":
        return True
    if pattern.startswith("*."):
        return host.endswith(pattern[1:])
    return host == pattern


def matches(rule: Rule, tool: str, subject: str | tuple[str, str]) -> bool:
    """`rule` applies to `tool` and its subject: a path (`path_subject`) for a path rule, a
    `(host, path)` (`network_subject`) for a network one."""
    if rule.tool not in (tool, ANY_TOOL):
        return False
    pattern = rule.pattern.casefold()
    if rule.scope == "path":
        if not isinstance(subject, str):
            return False
        parts = [p for p in subject.casefold().split("/") if p]
        return _match_segments(pattern.split("/"), parts)
    if not isinstance(subject, tuple):
        return False
    host, path = subject[0].casefold(), subject[1].casefold()
    host_pattern, slash, path_pattern = pattern.partition("/")
    if not _match_host(host_pattern, host):
        return False
    if not slash:  # the host alone: all its paths
        return True
    segments = path_pattern.split("/")
    if segments[-1] == "*":  # « hôte/* »: every page of the host, however deep
        segments[-1] = "**"
    return _match_segments([s for s in segments if s], [p for p in path.split("/") if p])


def evaluate(
    rules: Iterable[Rule], scope: Scope, tool: str, subject: str | tuple[str, str]
) -> Decision:
    """Deny, then allow, then ask: the first rule of each group that matches decides; else
    the scope's default (`allow` for a path, `ask` for the network)."""
    candidates = [r for r in rules if r.scope == scope]
    for effect in EFFECTS:
        for rule in candidates:
            if rule.effect == effect and matches(rule, tool, subject):
                return Decision(effect, rule)
    return Decision(DEFAULT_EFFECT[scope], None)


def ordered(rules: Iterable[Rule]) -> list[Rule]:
    """The table as shown: deny, then allow, then ask, each in its order."""
    rules = list(rules)
    return [r for effect in EFFECTS for r in rules if r.effect == effect]


def rules_from(data: Any, scopes: Mapping[str, Scope]) -> tuple[Rule, ...]:
    """The rules of `permissions.yaml`'s data; `RuleError` on the first fault."""
    if not isinstance(data, dict) or not isinstance(data.get("rules"), list) or not data["rules"]:
        raise _invalid("table")
    rules: list[Rule] = []
    for entry in data["rules"]:
        if not isinstance(entry, dict) or not all(
            isinstance(entry.get(k), str) for k in ("id", "effect", "rule")
        ):
            raise _invalid("table")
        if any(r.rule_id == entry["id"] for r in rules):
            raise _invalid("duplicate_id", id=entry["id"])
        rules.append(parse_rule(entry["effect"], entry["rule"], scopes, rule_id=entry["id"]))
    return tuple(rules)


def provided_path() -> Path:
    """The rules shipped, never translated (no visible text): the French file only."""
    return config.content_dir() / "permissions.yaml"


def load_provided(
    scopes: Mapping[str, Scope], path: Path | None = None
) -> tuple[tuple[Rule, ...], RuleError | None]:
    """The rules of `content/permissions.yaml` (or `path`), checked against `scopes`; never
    raises. An unreadable or invalid table gives `PROVIDED_RULES` and the reason."""
    try:
        data = yaml.safe_load((path or provided_path()).read_text(encoding="utf-8"))
        return rules_from(data, scopes), None
    except RuleError as exc:
        return PROVIDED_RULES, exc
    except (OSError, UnicodeDecodeError, yaml.YAMLError):
        return PROVIDED_RULES, _invalid("unreadable")
