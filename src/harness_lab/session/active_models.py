"""J5 (lot J, AM-5): the model each category serves the brick, read from `settings.json`
(`active_models`, SPEC contract 3) before `harness-lab.toml`'s declaration.

Pure functions: the session calls them at each load, the registry at each read. The RAG
workshop keeps its own choice per experiment (D1 A) and never reads the active model.
A choice `settings.json` could not keep (`unsaved`, the session's) passes before it, so the
brick and the cards follow what the session serves.
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from pathlib import PurePosixPath

from harness_lab import config
from harness_lab.config import RerankerModel
from harness_lab.messages import Message
from harness_lab.models.download import missing_files
from harness_lab.models.load_registry import RERANKER, LoadRegistry
from harness_lab.session.effects import SettingWrite, apply_setting

# What the intention accepts (SPEC contract 3), and what it can really make active in J5:
# `decision` has no consumer in the brick (only System One of the workshop reads a classifier).
INTENTION_CATEGORIES = ("reranking", "decision")
ACTIVABLE_CATEGORIES = ("reranking",)


@dataclass(frozen=True)
class RerankerChoice:
    """`active`: the reranker the brick serves; `declared`: `[rag.reranker]`'s (the workshop's
    « declared » option); `stale`: the id `settings.json` names that no declaration has any
    more (the toml's model serves, the card says so)."""

    active: RerankerModel | None
    declared: RerankerModel | None
    stale: str | None


def reranker_candidates(cfg: config.Config) -> dict[str, RerankerModel]:
    """Every reranker the brick may serve, by id: `[rag.reranker]`, then `[[rag_lab.rerankers]]`."""
    candidates: dict[str, RerankerModel] = {}
    declared, _ = cfg.rag_reranker
    if declared is not None:
        candidates[declared.id] = declared
    for model in cfg.rag_lab_rerankers[0]:
        candidates.setdefault(model.id, model)
    return candidates


def resolve_reranker(
    cfg: config.Config, unsaved: Mapping[str, str] | None = None
) -> RerankerChoice:
    """`unsaved` (a choice of this session settings.json refused) > `active_models.reranking`
    (read from `settings.json` now) > `[rag.reranker]`."""
    declared, _ = cfg.rag_reranker
    wanted = (unsaved or {}).get("reranking") or cfg.active_models.get("reranking")
    if wanted is None:
        return RerankerChoice(declared, declared, None)
    chosen = reranker_candidates(cfg).get(wanted)
    if chosen is None:
        return RerankerChoice(declared, declared, wanted)
    return RerankerChoice(chosen, declared, None)


def absent_refusal(model: RerankerModel) -> Message | None:
    """The refusal naming `model`'s files missing under `models/`; `None`: it can be loaded."""
    absent = missing_files(model.files, config.models_dir())
    if not absent:
        return None
    return Message(
        "other_models.active.absent",
        model=model.label_text,
        files=", ".join(PurePosixPath(f.path).name for f in absent),
        folder=config.shown_path(config.models_dir()),
    )


def budget_refusal(
    registry: LoadRegistry, model: RerankerModel, current: RerankerModel | None
) -> Message | None:
    """The refusal in figures when `model` would not fit in place of the loaded reranker."""
    cost = registry.component_cost(model.measured_rss_mb, [f.size for f in model.files])
    refusal = registry.check_component(
        Message("session.rerank.label", label=model.label_text), cost, RERANKER
    )
    if refusal is None:
        return None
    return Message(
        "other_models.active.refused_budget",
        refusal=refusal,
        current=current.label_text if current else "",
    )


def record(category: str, model_id: str, unsaved: MutableMapping[str, str]) -> Exception | None:
    """Writes `{category: model_id}` into `active_models` (merged). On failure, the choice is
    kept in `unsaved` for the session and the error is returned (AD-16: the choice stays)."""
    try:
        apply_setting(SettingWrite(key="active_models", value={category: model_id}, merge=True))
    except Exception as exc:  # noqa: BLE001 - AD-16: the choice made stays made
        unsaved[category] = model_id
        return exc
    unsaved.pop(category, None)
    return None
