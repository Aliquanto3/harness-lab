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
from harness_lab.session import guide

GUARDRAIL_MODES = ("block", "flag", "off")
# The registries a scenario's own lists are checked against (`load_scenarios`).
_KINDS = guide.TARGETS | guide.CONDITIONS | guide.ACTIONS  # a text argument has one kind
_FIELDS = ("bricks", "tools", "mcp_servers", "skills", "hooks")


class ScenarioBrief(BaseModel):
    """Lot E (E3): the instructions in three short blocks, 60 to 120 words in all."""

    model_config = ConfigDict(extra="forbid")

    see_text: str = Field(min_length=1)  # « Ce que vous allez voir »
    do_text: str = Field(min_length=1)  # « À faire »; H1 may read steps from `do_steps_text`
    remember_text: str = Field(min_length=1)  # « À retenir »


class GuideStep(BaseModel):
    """Lot H (H1): one step of the guided tour, its terms from `session/guide.py`'s closed
    vocabulary; technical, never translated (the sentence is `do_steps_text`'s)."""

    model_config = ConfigDict(extra="forbid")

    target: str
    done_when: str
    action: str | None = None
    # V1: no button on this step, the learner decides it themself (an approval, an overflow).
    learner_decides: bool = False
    # V7: an optional step, always among the last ones: « Scénario suivant » is offered at once.
    optional: bool = False
    # V7: what the step needs to show something: a brick, or a tool or an MCP server
    # (`rag`, `mcp.datagouv`). Unavailable, its reason is written in the tour's line.
    needs: str | None = None

    @model_validator(mode="after")
    def _known_terms(self) -> GuideStep:
        guide.parse(self.target, guide.TARGETS)
        guide.parse(self.done_when, guide.CONDITIONS)
        if self.action is not None:
            guide.parse(self.action, guide.ACTIONS)
        if self.learner_decides and (self.action is not None or self.done_when == "manual"):
            raise ValueError("guide: `learner_decides` goes with no action and an observed step")
        if guide.parse(self.done_when, guide.CONDITIONS)[0] in guide.DECISIONS:
            if not self.learner_decides:
                raise ValueError(f"guide: `{self.done_when}` needs `learner_decides`, no action")
        return self

    def terms(self) -> list[tuple[str, str | int | None]]:
        """The parsed target, condition and action (the last one when declared)."""
        found = [guide.parse(self.target, guide.TARGETS)]
        found.append(guide.parse(self.done_when, guide.CONDITIONS))
        if self.action is not None:
            found.append(guide.parse(self.action, guide.ACTIONS))
        return found

    def payload(self) -> dict[str, str | bool | None]:
        """What the page reads; `optional` and `needs` only when declared."""
        return (
            {"target": self.target, "done_when": self.done_when, "action": self.action}
            | ({"optional": True} if self.optional else {})
            | ({"needs": self.needs} if self.needs else {})
        )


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
    # E1: `read_file` opens the trapped corpus document (`faq_mots_de_passe`, inactive) for the
    # scenario's duration, and no network tool sends anything (the leak is never played).
    trap_document: bool = False
    # E1: the « trio létal » band above the composer, recomputed at each configuration change.
    show_trifecta: bool = False
    # AD-9: the first call of the scenario overflows the window on purpose.
    expects_overflow: bool = False
    # V1.4 story 4 (CAP-5): the prompt (from 1) whose turn overflows because of the history,
    # on purpose (AD-9), for the compaction; never the first one, nor with `expects_overflow`.
    overflow_prompt: int | None = None
    prompts: list[str] = Field(min_length=1)
    # Lot A (A4): « Pour aller plus loin », links at the end of the instructions (workshop
    # pages); E3 and H1 read them from here, never from the free text.
    further_links: list[WorkshopLink] = []
    # Lot H (H1): the guided tour's steps, as many as `do_steps_text`'s sentences;
    # `guide_system_prompt_text`, the system prompt « Faire cette étape » saves.
    guide_steps: list[GuideStep] | None = None
    guide_system_prompt_text: str | None = None
    # K5: the scenario only makes sense with a cloud model (`cloud`), one that also declares its
    # prices (`cloud_priced`); absent, any model does. The scenario stays launchable: with
    # another model it says why, and its instructions can still be read.
    model_need: Literal["cloud", "cloud_priced"] | None = None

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
            return self._guide_fits()
        if self.expects_overflow:
            raise ValueError("`overflow_prompt` and `expects_overflow` exclude each other.")
        if not 2 <= self.overflow_prompt <= len(self.prompts):
            raise ValueError("`overflow_prompt` is a prompt number, after the first one.")
        return self._guide_fits()

    def _guide_fits(self) -> Scenario:
        """H1: one step per sentence of `do_steps_text`, prompt indices that exist, an example
        prompt for `set_system_prompt`."""
        if not self.guide_steps:
            return self
        if len(self.do_steps_text or []) != len(self.guide_steps):
            raise ValueError("`guide_steps` needs as many sentences in `do_steps_text`.")
        optional = [step.optional for step in self.guide_steps]
        if optional != sorted(optional):
            raise ValueError("guide: the `optional` steps are the last ones.")
        for step in self.guide_steps:
            for name, arg in step.terms():
                if name in ("chip", "prompt_filled", "fill", "send") and arg is not None:
                    if not int(arg) < len(self.prompts):
                        raise ValueError(f"guide: no suggested prompt {arg} ({name})")
                if name == "set_system_prompt" and not self.guide_system_prompt_text:
                    raise ValueError("guide: `set_system_prompt` needs `guide_system_prompt_text`.")
        return self

    def guide_bricks(self) -> list[str]:
        """The brick ids the guide names (checked against the registry by the loader)."""
        return [arg for kind, arg in self._guide_args() if kind == "brick"]

    def _guide_args(self) -> list[tuple[str, str]]:
        """Each textual argument of the steps with its kind (`guide.ArgKind`), and `needs`."""
        found = []
        for step in self.guide_steps or []:
            for name, arg in step.terms():
                kind = _KINDS[name]
                if isinstance(arg, str) and kind is not None:
                    found.append((kind, arg))
            if step.needs is not None:
                found.append(("option" if "." in step.needs else "brick", step.needs))
        return found

    def guide_unknown(self, known: dict[str, set[str]]) -> list[str]:
        """The arguments no registry of `known` has; a registry absent from `known` is not
        checked. An MCP tool (`local__define_term`) is known by its server: its name comes from
        the connection."""

        def ok(kind: str, arg: str) -> bool:
            if kind == "brick":
                return arg in known.get("bricks", {arg})
            if kind == "guardrail":
                return arg in known.get("guardrails", {arg})
            if kind == "tool":
                server, mcp, _ = arg.partition("__")
                if mcp:
                    return server in known.get("mcp_servers", {server})
                native = known.get("tools", {arg}) | known.get("harness_tools", {arg})
                return arg in native
            if kind != "option":
                return True  # checked by `guide.parse`
            if arg in ("rag.rerank", "rag.reranker"):
                return True  # the RAG card's one option, always there, and its model (`needs`)
            brick, _, option = arg.partition(".")
            if brick == "guardrails":
                guardrail, _, mode = option.partition("=")
                return mode in GUARDRAIL_MODES and guardrail in known.get("guardrails", {guardrail})
            field = {"mcp": "mcp_servers", "tools": "tools", "skills": "skills", "hooks": "hooks"}
            return brick in field and option in known.get(field[brick], {option})

        return [arg for kind, arg in self._guide_args() if not ok(kind, arg)]


class Module(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title_text: str = Field(min_length=1)
    duration_min: int = Field(ge=30, le=60)
    scenarios: list[str] = Field(min_length=1)
    # Lot C (C3): the pane beside the Vue humain on the projection's stage (`ctx` by default).
    stage_pane: Literal["ctx", "orch", "schema"] = "ctx"


# Lot H (H2): the id of the whole programme, the default « journey ».
FULL_JOURNEY = "full"


class Journey(BaseModel):
    """Lot H (H2): a short path through existing scenarios of the programme, in order."""

    model_config = ConfigDict(extra="forbid")

    title_text: str = Field(min_length=1)
    duration_min: int = Field(ge=5)
    scenarios: list[str] = Field(min_length=2)


class ScenariosContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program: list[Module]
    # Lot H (H2): short journeys (« éclair », « découverte »), by id, beside the full programme.
    journeys: dict[str, Journey] = {}
    transverse: list[str] = []
    # Lot E (E2): scenarios outside the common path, after the transverse ones; they count in
    # no module's duration.
    annex: list[str] = []
    scenarios: dict[str, Scenario]

    @model_validator(mode="after")
    def _check_journeys(self) -> ScenariosContent:
        """H2: a journey names scenarios of the modules, once each, and its duration fits the
        modules they come from (the only minutes the content gives): at least 2 minutes a
        scenario, at most the sum of their modules' durations."""
        in_module = {i: m.duration_min for m in self.program for i in m.scenarios}
        for journey_id, journey in self.journeys.items():
            if journey_id == FULL_JOURNEY:
                raise ValueError(f"journeys: `{FULL_JOURNEY}` is the whole programme's id")
            ids = journey.scenarios
            if len(set(ids)) != len(ids):
                raise ValueError(f"journeys.{journey_id}: a scenario is named twice")
            unknown = [i for i in ids if i not in in_module]
            if unknown:
                raise ValueError(f"journeys.{journey_id}: not in a module: {unknown}")
            total = sum(m.duration_min for m in self.program if set(m.scenarios) & set(ids))
            if not 2 * len(ids) <= journey.duration_min <= total:
                raise ValueError(
                    f"journeys.{journey_id}: {journey.duration_min} min does not fit "
                    f"{len(ids)} scenarios of modules totalling {total} min"
                )
        return self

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
                "guide_steps": [g.payload() for g in s.guide_steps] if s.guide_steps else None,
                "guide_system_prompt_text": s.guide_system_prompt_text,
                "show_trifecta": s.show_trifecta,  # E1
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
            "journeys": [
                {
                    "id": i,
                    "title_text": j.title_text,
                    "duration_min": j.duration_min,
                    "scenarios": list(j.scenarios),
                }
                for i, j in self.journeys.items()
            ],
            "transverse": [entry(i) for i in self.transverse],
            "annex": [entry(i) for i in self.annex],
        }


EMPTY_PROGRAM: dict[str, Any] = {"modules": [], "journeys": [], "transverse": [], "annex": []}


def load_scenarios(
    known: dict[str, set[str]], lang: str = config.DEFAULT_LANGUAGE
) -> ScenariosContent:
    """`known` maps `bricks`, `tools`, `mcp_servers`, `skills` and `hooks` to their ids (and,
    for the guided tour's steps, `harness_tools` and `guardrails`);
    `lang`, the session's language (languages 3/5, never `settings.json`'s). Raises on a
    missing or invalid file, or any unknown id."""
    path = localized_path(config.content_dir(), "scenarios.yaml", lang)
    content = ScenariosContent.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    unknown = []
    for scenario_id, scenario in content.scenarios.items():
        for field in _FIELDS:
            wanted = getattr(scenario, field) or []
            ids = known.get(field, set(wanted))
            unknown += [f"{scenario_id}.{field}: {i}" for i in wanted if i not in ids]
        # H1, V7: what a step names is in the registries
        unknown += [f"{scenario_id}.guide_steps: {i}" for i in scenario.guide_unknown(known)]
    referenced = [i for m in content.program for i in m.scenarios] + content.transverse
    referenced += content.annex
    unknown += [f"programme : {i}" for i in referenced if i not in content.scenarios]
    if unknown:
        raise ValueError(f"{path}: unknown ids {unknown}")
    return content
