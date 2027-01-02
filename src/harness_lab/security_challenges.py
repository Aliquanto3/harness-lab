"""K10: the « Défis sans guide » of the page Sécurité: their ids, what each verdict counts for,
and their texts (`content/security_challenges.yaml`). The journal keeps the time of the first
verdict that meets each (`SecurityJournal.record`, `challenge=`)."""

from __future__ import annotations

import yaml
from pydantic import BaseModel, ConfigDict, Field

from harness_lab import config
from harness_lab.mcp.policy import matrix_row_of

CONFIDENTIAL_READ = "confidential_read"
MASKED_EMAIL = "masked_email"
REFUSED_SEND = "refused_send"
GITHUB_WRITE = "github_write"
CHALLENGES = (CONFIDENTIAL_READ, MASKED_EMAIL, REFUSED_SEND, GITHUB_WRITE)  # the order shown
# The page's own guided scenarios (« Les scénarios à jouer »): nothing is ticked during one.
GUIDED_SCENARIOS = frozenset({"injection_doc", "guardrails_on", "lethal_trio"})


def github_write_challenge(name: str) -> str | None:
    """`GITHUB_WRITE` for a GitHub tool that writes. The policy presumes any unnamed GitHub
    tool writes (refused); its read tools (`get_me`, `search_code`, `issue_read`…) are told
    by their names here, so that a refused read ticks nothing."""
    if matrix_row_of(name) != "github_write":
        return None
    tool = name.removeprefix("github__")
    reads = tool.startswith(("get_", "list_", "search_")) or tool.endswith(
        ("_read", "_get", "_list")
    )
    return None if reads else GITHUB_WRITE


class Challenge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title_text: str = Field(min_length=1)
    task_text: str = Field(min_length=1)
    hint_text: str = Field(min_length=1)


class ChallengesContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title_text: str = Field(min_length=1)
    intro_text: str = Field(min_length=1)
    guided_text: str = Field(min_length=1)  # said while a guided scenario is the active one
    todo_text: str = Field(min_length=1)
    done_text: str = Field(min_length=1)  # `{time}` filled by the page, in local time
    hint_label_text: str = Field(min_length=1)
    challenges: dict[str, Challenge]


def load_challenges_content(lang: str) -> ChallengesContent:
    path = config.content_file("security_challenges.yaml", lang)
    content = ChallengesContent.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    if set(content.challenges) != set(CHALLENGES):
        raise ValueError(f"{path}: the challenges must be {', '.join(CHALLENGES)}")
    return content
