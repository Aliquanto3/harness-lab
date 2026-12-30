"""V1.2 story 19 (CAP-16, CAP-17): the component sheets and the architecture sheets, with the
seven-axis compliance sheet, of the « Fiches » tab.

Declared content, read only (AD-1): nothing is computed, no model, no network. One source per
datum: the label of an architecture, its erasure places and its update cost in words are read from
`rag_erasure.yaml` (story 18, `erasure.load_erasure`), `available` from `lab.PRESETS`, the levels
share the vocabulary of the Security page's risk matrix (`mcp.policy.RISKS`). A level states an
exposure, never a verdict of compliance; the regulatory axis has none.
"""

from __future__ import annotations

from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from harness_lab import config
from harness_lab.mcp.policy import RISKS
from harness_lab.rag import erasure, lab

FILE = "rag_sheets.yaml"
# The families of `lab.OPTIONS` whose component sheets are still to come: empty since story 19b
# (end of CAP-17). A family added to `OPTIONS` goes here until its sheets are written, or in
# `lab.SHEETED_KINDS` with them; `missing_sheets()` fails otherwise.
PENDING_SHEET_KINDS: tuple[str, ...] = ()
AXES = ("location", "copies", "erasure", "rights", "injection", "traceability", "regulatory")
DEMO_OF_AXIS = {
    "erasure": "rag-erasure-card",
    "rights": "rag-access-card",
    "injection": "rag-atk-title",
}
FIRST_READS = 3  # F3: the sheets « to read first », marked in the grid
# S31: the families of the grid, in order (labels: `texts.families`). A component sheet takes the
# family of its stage; the architecture and state-of-the-art sheets have their own.
FAMILIES = ("architectures", "prepare", "question", "search", "prompt", "answer", "agents")
ARCHITECTURE_FAMILY, ART_FAMILY = "architectures", "agents"
FAMILY_OF_KIND = {
    "chunking": "prepare",
    "embedding": "prepare",
    "vector_store": "prepare",
    "query": "question",
    "router": "question",
    "vector_search": "search",
    "lexical_search": "search",
    "fusion": "search",
    "rerank": "search",
    "passage_filter": "search",
    "context": "prompt",
    "generation": "answer",
    "grounding_check": "answer",
    "fallback": "answer",
}
LocationClass = Literal["local", "cloud_eu", "secnumcloud", "outside_eu", "depends_on_provider"]


class UnknownSheet(KeyError):
    """No such sheet: the endpoint answers 404."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class LocatedComponent(_Strict):
    id: Literal["documents", "index", "derived", "cache", "generation", "judge", "trace_export"]
    cls: LocationClass = Field(alias="class")


class Axis(_Strict):
    level: str | None = None
    text: str = Field(min_length=1)
    demo: str | None = None
    components: list[LocatedComponent] | None = None
    before_search: bool | None = None  # rights axis only: a check before the search is possible


class ArchitectureSheet(lab.SheetText):
    """The blocks of a component's sheet, and the seven axes of compliance."""

    id: erasure.Architecture
    story: int | None = None
    hypotheses: list[str] = Field(min_length=1)
    first_read_text: str = (
        ""  # non-empty: one of the sheets « to read first » (F3), with its reason
    )
    no_source_text: str | None = None
    axes: dict[str, Axis]

    @model_validator(mode="after")
    def _shape(self) -> ArchitectureSheet:
        if tuple(self.axes) != AXES:
            raise ValueError(f"{self.id}: exactly the axes {', '.join(AXES)}, in order")
        for name, axis in self.axes.items():
            if name == "regulatory":
                if axis.level is not None:
                    raise ValueError("the regulatory axis has no level")
            elif axis.level not in RISKS:
                raise ValueError(f"{self.id}.{name}: a level among {', '.join(RISKS)}")
            if axis.demo != DEMO_OF_AXIS.get(name):
                raise ValueError(f"{self.id}.{name}: demo {DEMO_OF_AXIS.get(name)!r}")
            if name == "location":
                if not axis.components:
                    raise ValueError(f"{self.id}.location: components are required")
            elif axis.components is not None:
                raise ValueError(f"{self.id}.{name}: components belong to the location axis")
            if (axis.before_search is not None) != (name == "rights"):
                raise ValueError(f"{self.id}.{name}: before_search belongs to the rights axis")
        if (self.id in lab.PRESETS) == (self.story is not None):
            raise ValueError(f"{self.id}: a story if and only if it is not a workshop preset")
        return self


class ArtFact(_Strict):
    """One dated, sourced fact of a state-of-the-art sheet (G4)."""

    text: str = Field(min_length=1)
    url: str = Field(pattern=r"^https://\S+$")
    date: str = Field(pattern=r"^\d{4}-\d{2}(-\d{2})?$")
    published: bool  # False: an online page with no publication date, `date` is the reading date


class ArtSheet(_Strict):
    id: str = Field(pattern=r"^[a-z0-9_]+$")
    title_text: str = Field(min_length=1)
    summary_text: str = Field(min_length=1, max_length=lab.SHEET_SUMMARY_MAX)
    body_text: str = Field(min_length=1)
    shows_text: str = ""
    facts: list[ArtFact] = Field(min_length=1)


class StateOfArt(_Strict):
    group_title_text: str
    hint_text: str
    consulted_label_text: str
    consulted_on: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    facts_title_text: str
    shows_title_text: str
    published_text: str
    undated_text: str
    sheets: list[ArtSheet] = Field(min_length=1)


class SheetsContent(_Strict):
    texts: dict[str, Any]
    architectures: list[ArchitectureSheet]
    g4_state_of_art: StateOfArt

    @model_validator(mode="after")
    def _shape(self) -> SheetsContent:
        if [a.id for a in self.architectures] != list(erasure.ARCHITECTURES):
            raise ValueError("one sheet per architecture of the erasure card, in order")
        first = [a.id for a in self.architectures if a.first_read_text]
        if len(first) != FIRST_READS:
            raise ValueError(f"exactly {FIRST_READS} sheets to read first, found {first}")
        if any(a.id not in lab.PRESETS for a in self.architectures if a.first_read_text):
            raise ValueError("a sheet to read first is an architecture the workshop runs")
        return self


def load_sheets(lang: str | None = None) -> SheetsContent:
    """Raises on a missing or invalid file: the content's own test is what fails."""
    path = config.content_file(FILE, lang)
    return SheetsContent.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def missing_sheets() -> list[str]:
    """What has no sheet: a preset without an architecture sheet, a family of options neither
    sheeted nor pending (or both). Empty when the partition holds."""
    problems = [
        f"family {k!r}: neither sheeted nor pending"
        for k in lab.OPTIONS
        if k not in lab.SHEETED_KINDS and k not in PENDING_SHEET_KINDS
    ]
    problems += [
        f"family {k!r}: both sheeted and pending"
        for k in lab.SHEETED_KINDS
        if k in PENDING_SHEET_KINDS
    ]
    problems += [
        f"family {k!r}: pending but not in OPTIONS"
        for k in PENDING_SHEET_KINDS
        if k not in lab.OPTIONS
    ]
    have = {a.id for a in load_sheets().architectures}
    problems += [f"preset {p!r}: no architecture sheet" for p in lab.PRESETS if p not in have]
    return problems


def listing(lang: str) -> dict[str, Any]:
    """`GET /api/rag_lab/sheets`: components sheeted, architectures, families pending."""
    lang = config.as_language(lang)
    content = load_sheets(lang)
    texts = content.texts
    lab_content = lab.load_lab_content(lang)
    info = erasure.load_erasure(lang)
    kinds = texts["kinds"]  # T8: the stage labels of the sheets, in the page's language
    components = [
        {
            "key": f"{kind}.{option}",
            "kind": kind,
            "family": FAMILY_OF_KIND.get(kind, ""),  # empty: the content's test names it
            "kind_label_text": kinds[kind],
            # the word of the other tabs, not translated: the filter finds it too
            "workshop_label_text": lab_content.stages[kind].label_text,
            "label_text": lab_content.options[kind][option].label_text,
            "summary_text": lab_content.sheets[f"{kind}.{option}"].summary_text,
        }
        for kind in lab.SHEETED_KINDS
        for option in lab.OPTIONS[kind]
    ]
    pending = [{"kind": k, "label_text": kinds[k]} for k in PENDING_SHEET_KINDS]
    return {
        "lang": lang,
        "texts": texts,
        "families": [{"id": f, "label_text": texts["families"][f]} for f in FAMILIES],
        "components": components,
        "architectures": [
            {
                "id": a.id,
                "family": ARCHITECTURE_FAMILY,
                "label_text": info.architecture(a.id).label_text,
                "summary_text": a.summary_text,
                "available": a.id in lab.PRESETS,
                "story": a.story,
                "first_read_text": a.first_read_text,
            }
            for a in content.architectures
        ],
        "state_of_art": _state_of_art(content),
        "pending": pending,
        "pending_text": (
            texts["pending_text"].format(kinds=", ".join(p["label_text"] for p in pending))
            if pending
            else ""
        ),
    }


def _state_of_art(content: SheetsContent) -> dict[str, Any]:
    art = content.g4_state_of_art.model_dump()
    art["sheets"] = [{**sheet, "family": ART_FAMILY} for sheet in art["sheets"]]
    return art


def component(lang: str, key: str) -> dict[str, Any]:
    """`GET /api/rag_lab/sheets/component/{kind}.{option}`: the blocks and the sources."""
    lang = config.as_language(lang)
    lab_content = lab.load_lab_content(lang)
    kind, _, option = key.partition(".")
    if kind not in lab.SHEETED_KINDS or option not in lab.OPTIONS.get(kind, ()):
        raise UnknownSheet(key)
    return {
        "key": key,
        "kind": kind,
        "kind_label_text": load_sheets(lang).texts["kinds"][kind],
        "label_text": lab_content.options[kind][option].label_text,
        **lab_content.sheets[key].model_dump(),
    }


def architecture(lang: str, arch_id: str) -> dict[str, Any]:
    """`GET /api/rag_lab/sheets/architecture/{id}`: the blocks, the sources, the seven axes, the
    erasure places and the update cost of the story 18 joined."""
    lang = config.as_language(lang)
    content = load_sheets(lang)
    sheet = next((a for a in content.architectures if a.id == arch_id), None)
    if sheet is None:
        raise UnknownSheet(arch_id)
    info = erasure.load_erasure(lang)
    base = info.architecture(arch_id)
    axes = []
    for name, axis in sheet.axes.items():
        row: dict[str, Any] = {
            "id": name,
            "level": axis.level,
            "text": axis.text,
            "demo": axis.demo,
        }
        if axis.components is not None:
            row["components"] = [{"id": c.id, "class": c.cls} for c in axis.components]
        if axis.before_search is not None:
            row["before_search"] = axis.before_search
        if name == "erasure":
            row["places"] = [
                {"id": p.id, "label_text": p.label_text}
                for p in info.places
                if arch_id in p.architectures
            ]
            row["update_text"] = base.update_text
        axes.append(row)
    return {
        "id": arch_id,
        "label_text": base.label_text,
        "available": arch_id in lab.PRESETS,
        "story": sheet.story,
        "hypotheses": sheet.hypotheses,
        **sheet.model_dump(include=set(lab.SheetText.model_fields)),
        "no_source_text": sheet.no_source_text,
        "axes": axes,
        "banner_text": content.texts["banner_text"],
    }
