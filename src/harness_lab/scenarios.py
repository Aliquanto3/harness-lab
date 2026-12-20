"""The training programme and its scenarios, from `content/scenarios.yaml` (AD-19, FR-38).

A scenario declares its whole configuration, not a difference from the previous one:
launching it applies the launch configuration, then its own.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from harness_lab import config
from harness_lab.bricks.contract import WorkshopLink
from harness_lab.config import localized_path


class ScenarioBrief(BaseModel):
    """Lot E (E3): the instructions in three short blocks, 60 to 120 words in all."""

    model_config = ConfigDict(extra="forbid")

    see_text: str = Field(min_length=1)  # « Ce que vous allez voir »
    do_text: str = Field(min_length=1)  # « À faire »; H1 may read steps from `do_steps_text`
    remember_text: str = Field(min_length=1)  # « À retenir »


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title_text: str = Field(min_length=1)
    brief: ScenarioBrief
    # E3: settings and teaching notes, in a folded « Pour le formateur » detail (H4 shows it).
    trainer_notes_text: str = Field(min_length=1)
    # E3: optional, one sentence per step of `brief.do_text`, for H1's « 1 sur 3 ».
    do_steps_text: list[str] | None = None
    # Lot A (A1): the one-line « À faire » above the suggested prompts, an action sentence (not
    # the whole instructions); E3 keeps it beside its three blocks, H1 reads the steps.
    todo_text: str = Field(min_length=1)
    bricks: list[str] = []
    # Sub-options enabled; `None` (absent) keeps the launch values.
    tools: list[str] | None = None
    mcp_servers: list[str] | None = None
    skills: list[str] | None = None
    hooks: list[str] | None = None
    mcp_lazy: bool = False
    rag_rerank: bool = False  # story 16: the RAG brick's reranking sub-option
    # Story 21: launching the scenario restores the demonstration global memory, as the
    # reset does (a module started directly always starts from the same memory).
    restore_memory: bool = False
    # AD-9: the first call of the scenario overflows the window on purpose.
    expects_overflow: bool = False
    # V1.4 story 4 (CAP-5): the prompt (from 1) whose turn overflows because of the history,
    # on purpose (AD-9), for the compaction; never the first one, nor with `expects_overflow`.
    overflow_prompt: int | None = None
    prompts: list[str] = Field(min_length=1)
    # Lot A (A4): « Pour aller plus loin », links at the end of the instructions (workshop
    # pages); E3 and H1 read them from here, never from the free text.
    further_links: list[WorkshopLink] = []

    @property
    def visible_text(self) -> str:
        """The three blocks the learner reads (tests: what must be seen, not only said)."""
        brief = self.brief
        return " ".join([brief.see_text, brief.do_text, brief.remember_text])

    @property
    def full_text(self) -> str:
        """The three blocks then the trainer's notes, as one text (tests, search)."""
        brief = self.brief
        return " ".join(
            [brief.see_text, brief.do_text, brief.remember_text, self.trainer_notes_text]
        )

    @model_validator(mode="after")
    def _overflow_prompt_after_an_exchange(self) -> Scenario:
        if self.overflow_prompt is None:
            return self
        if self.expects_overflow:
            raise ValueError("`overflow_prompt` and `expects_overflow` exclude each other.")
        if not 2 <= self.overflow_prompt <= len(self.prompts):
            raise ValueError("`overflow_prompt` is a prompt number, after the first one.")
        return self


class Module(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title_text: str = Field(min_length=1)
    duration_min: int = Field(ge=30, le=60)
    scenarios: list[str] = Field(min_length=1)
    # Lot C (C3): the pane beside the Vue humain on the projection's stage (`ctx` by default).
    stage_pane: Literal["ctx", "orch", "schema"] = "ctx"


class ScenariosContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program: list[Module]
    transverse: list[str] = []
    # Lot E (E2): scenarios outside the common path, after the transverse ones; they count in
    # no module's duration.
    annex: list[str] = []
    scenarios: dict[str, Scenario]

    def payload(self, fill: Callable[[str], str] = str) -> dict[str, Any]:
        """`scenario_changed.program`: modules, transverse then annex, scenarios inlined; `fill`
        completes the instructions with the configuration's values (story 16: `{candidates}`,
        `{keep}`)."""

        def entry(scenario_id: str) -> dict[str, Any]:
            s = self.scenarios[scenario_id]
            return {
                "id": scenario_id,
                "title_text": s.title_text,
                "brief": {
                    "see_text": fill(s.brief.see_text),
                    "do_text": fill(s.brief.do_text),
                    "remember_text": fill(s.brief.remember_text),
                },
                "trainer_notes_text": fill(s.trainer_notes_text),
                "do_steps_text": [fill(t) for t in s.do_steps_text] if s.do_steps_text else None,
                "todo_text": s.todo_text,
                "prompts": s.prompts,
                "further_links": [link.model_dump() for link in s.further_links],
            }

        return {
            "modules": [
                {
                    "title_text": m.title_text,
                    "duration_min": m.duration_min,
                    "stage_pane": m.stage_pane,
                    "scenarios": [entry(i) for i in m.scenarios],
                }
                for m in self.program
            ],
            "transverse": [entry(i) for i in self.transverse],
            "annex": [entry(i) for i in self.annex],
        }


EMPTY_PROGRAM: dict[str, Any] = {"modules": [], "transverse": [], "annex": []}


def load_scenarios(
    known: dict[str, set[str]], lang: str = config.DEFAULT_LANGUAGE
) -> ScenariosContent:
    """`known` maps `bricks`, `tools`, `mcp_servers`, `skills` and `hooks` to their ids;
    `lang`, the session's language (languages 3/5, never `settings.json`'s). Raises on a
    missing or invalid file, or any unknown id."""
    path = localized_path(config.content_dir(), "scenarios.yaml", lang)
    content = ScenariosContent.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    unknown = []
    for scenario_id, scenario in content.scenarios.items():
        for field, ids in known.items():
            wanted = getattr(scenario, field) or []
            unknown += [f"{scenario_id}.{field}: {i}" for i in wanted if i not in ids]
    referenced = [i for m in content.program for i in m.scenarios] + content.transverse
    referenced += content.annex
    unknown += [f"programme : {i}" for i in referenced if i not in content.scenarios]
    if unknown:
        raise ValueError(f"{path}: unknown ids {unknown}")
    return content
