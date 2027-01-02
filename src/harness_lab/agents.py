"""The agents catalog (P3): one role per `content/agents/{role}.md`, for the sub-agents with a
role (P3) and the team (M1). The French file decides a role's tools and what its report
requires; a translation only brings its texts."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from harness_lab import config
from harness_lab.messages import KeyedError

FOLDER = "agents"
_FRONT_MATTER = re.compile(r"---\n(.*?)\n---\n(.*)", re.DOTALL)
_CAUSE = "session.subagent.role_cause"


class AgentRole(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")  # the file's name, what `delegate` receives
    label_text: str = Field(min_length=1)
    description_text: str = Field(min_length=1)  # on the card, and read by the main model
    tools: tuple[str, ...]  # among `[subagent] tools`, when enabled
    report_requires_tool: bool  # a report without any tool call is refused
    prompt: str = Field(min_length=1)  # the sub-agent's system prompt


@dataclass(frozen=True)
class RoleProblem:
    file: str  # under `content/`
    cause: Exception
    in_french: bool  # the French role answers; else the role is left out


def _read(path: Path, role_id: str) -> AgentRole:
    match = _FRONT_MATTER.fullmatch(path.read_text(encoding="utf-8-sig"))
    if match is None:
        raise KeyedError(f"{_CAUSE}.front_matter")
    data: Any = yaml.safe_load(match[1])
    if not isinstance(data, dict):
        raise KeyedError(f"{_CAUSE}.front_matter")
    role = AgentRole.model_validate({**data, "prompt": match[2].strip()})
    if role.id != role_id:
        raise KeyedError(f"{_CAUSE}.id", found=role.id, expected=role_id)
    return role


def load_agent_roles(lang: str) -> tuple[dict[str, AgentRole], list[RoleProblem]]:
    """The roles in `lang`, by id, and what could not be read, for the caller to trace. Never
    raises: an invalid French file leaves its role out, a missing or invalid translation
    leaves the role in French."""
    roles: dict[str, AgentRole] = {}
    problems: list[RoleProblem] = []
    for path in sorted((config.content_dir() / FOLDER).glob("*.md")):
        rel = f"{FOLDER}/{path.name}"
        try:
            role = _read(path, path.stem)
        except Exception as exc:  # noqa: BLE001 - AD-16: traced by the caller, the others stay
            problems.append(RoleProblem(rel, exc, in_french=False))
            continue
        roles[role.id] = role
        if lang == config.DEFAULT_LANGUAGE:
            continue
        translated = config.content_file(rel, lang)
        try:
            if translated == path:
                raise KeyedError(f"{_CAUSE}.missing")
            other = _read(translated, role.id)
            if (other.tools, other.report_requires_tool) != (role.tools, role.report_requires_tool):
                raise KeyedError(f"{_CAUSE}.differs")
            roles[role.id] = other
        except Exception as exc:  # noqa: BLE001 - as above
            problems.append(RoleProblem(f"i18n/{lang}/{rel}", exc, in_french=True))
    return roles, problems
