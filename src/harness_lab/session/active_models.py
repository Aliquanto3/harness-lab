"""J5 (lot J, AM-5): the model each category serves the brick, read from `settings.json`
(`active_models`, SPEC contract 3) before `harness-lab.toml`'s declaration.

Pure functions: the session calls them at each load, the registry at each read. The RAG
workshop keeps its own choice per experiment (D1 A) and never reads the active model.
"""

from __future__ import annotations

from dataclasses import dataclass

from harness_lab import config
from harness_lab.config import RerankerModel
from harness_lab.models.download import missing_files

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


def resolve_reranker(cfg: config.Config) -> RerankerChoice:
    """`active_models.reranking` (read from `settings.json` now) > `[rag.reranker]`."""
    declared, _ = cfg.rag_reranker
    wanted = cfg.active_models.get("reranking")
    if wanted is None:
        return RerankerChoice(declared, declared, None)
    chosen = reranker_candidates(cfg).get(wanted)
    if chosen is None:
        return RerankerChoice(declared, declared, wanted)
    return RerankerChoice(chosen, declared, None)


def absent_files(model: RerankerModel) -> list[str]:
    """The names of `model`'s files missing under `models/` (empty: it can be loaded)."""
    return [f.path for f in missing_files(model.files, config.models_dir())]
