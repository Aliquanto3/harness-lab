"""J5 (lot J, AM-5): the model each category serves the brick, read from `settings.json`
(`active_models`, SPEC contract 3) before `harness-lab.toml`'s declaration. J6 (AM-6): the
embedding too, with the index each model builds for the brick (the shipped one stays
`[rag.embedding]`'s) and what its rebuild would take.

Pure functions: the session calls them at each load, the registry at each read. The RAG
workshop keeps its own choice per experiment (D1 A) and never reads the active model.
A choice `settings.json` could not keep (`unsaved`, the session's) passes before it, so the
brick and the cards follow what the session serves.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from harness_lab import config
from harness_lab.cloud import embedding_warning
from harness_lab.config import (
    CloudEmbedding,
    EmbeddingModel,
    GuardrailModel,
    LocalModelSpec,
    RerankerModel,
)
from harness_lab.guardrails.availability import model_installed
from harness_lab.messages import Message
from harness_lab.models.cloud_embedding import CorpusFigures, corpus_figures
from harness_lab.models.download import missing_files
from harness_lab.models.load_registry import EMBEDDING, RERANKER, LoadRegistry
from harness_lab.session.effects import SettingWrite, apply_setting

# What the intention accepts (SPEC contract 3), and what it can really make active in J5:
# `decision` has no consumer in the brick (only System One of the workshop reads a classifier).
# J6: `embedding` too (fastembed excepted: the workshop's only). J14: `compression`, the variant.
# S15: `guardrail`, the injection models only (kept under `guardrail_injection`).
INTENTION_CATEGORIES = ("embedding", "reranking", "decision", "compression", "guardrail")
ACTIVABLE_CATEGORIES = ("embedding", "reranking", "compression", "guardrail")
INJECTION = "guardrail_injection"  # the key of `settings.json` `active_models`
INDEX_FOLDER = "rag"  # J6: under the data folder, the indexes of the models the toml does not name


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


@dataclass(frozen=True)
class EmbeddingChoice:
    """J6: `active`, the embedding the brick serves; `declared`, `[rag.embedding]`'s (the
    shipped index's model, and the workshop's « declared » option, D1 A); `stale`, as for
    the reranker. J9: `blocked`, why the cloud embedding chosen was left out of the
    configuration (its provider disabled, its entry removed…): `active` is then `None`, never
    a local model."""

    active: EmbeddingModel | CloudEmbedding | None
    declared: EmbeddingModel | None
    stale: str | None
    blocked: str | None = None


def embedding_candidates(cfg: config.Config) -> dict[str, EmbeddingModel | CloudEmbedding]:
    """J6: every embedding the brick may serve, by id: `[rag.embedding]`, then
    `[[rag_lab.embeddings]]` (fastembed is never one: the workshop's only), then J9's
    `[[cloud.embeddings]]`."""
    candidates: dict[str, EmbeddingModel | CloudEmbedding] = {}
    declared, _ = cfg.rag_embedding
    if declared is not None:
        candidates[declared.id] = declared
    for model in (*cfg.rag_lab_embeddings[0], *cfg.cloud_embeddings[0]):
        candidates.setdefault(model.id, model)
    return candidates


def resolve_embedding(
    cfg: config.Config, unsaved: Mapping[str, str] | None = None
) -> EmbeddingChoice:
    """J6: `unsaved` > `active_models.embedding` > `[rag.embedding]`, as `resolve_reranker`."""
    declared, _ = cfg.rag_embedding
    wanted = (unsaved or {}).get("embedding") or cfg.active_models.get("embedding")
    if wanted is None or declared is None:
        return EmbeddingChoice(declared, declared, None)
    chosen = embedding_candidates(cfg).get(wanted)
    if chosen is None:
        blocked = cfg.cloud_embedding_set_aside(wanted)
        if blocked is not None:
            return EmbeddingChoice(None, declared, None, blocked)
        return EmbeddingChoice(declared, declared, wanted)
    return EmbeddingChoice(chosen, declared, None)


@dataclass(frozen=True)
class InjectionChoice:
    """S15: `active`, the injection model that serves or is proposed; `chosen`, whether the
    learner chose it; `stale`, as for the reranker."""

    active: GuardrailModel | None
    chosen: bool
    stale: str | None


def resolve_injection(
    cfg: config.Config, unsaved: Mapping[str, str] | None = None
) -> InjectionChoice:
    """S15: `unsaved` > `active_models.guardrail_injection` > the gated model (Prompt Guard)
    already installed here, which an update never replaces > the one that needs no token. A
    chosen model whose files are gone stays the choice: nothing replaces it silently."""
    models = cfg.injection_models
    wanted = (unsaved or {}).get(INJECTION) or cfg.active_models.get(INJECTION)
    if wanted in models:
        return InjectionChoice(models[wanted], True, None)
    installed = next((m for m in models.values() if m.gated and model_installed(m)), None)
    free = next((m for m in models.values() if not m.gated), None)
    fallback = installed or free or next(iter(models.values()), None)
    return InjectionChoice(fallback, False, wanted)


def index_path(cfg: config.Config, model_id: str, lang: str = config.DEFAULT_LANGUAGE) -> Path:
    """J6: the brick's index built by `model_id` in `lang`. `[rag.embedding]`'s is the shipped
    one (`[rag] index_path`); another model's lives in the data folder
    (`rag/rag_index.<id>[.<lang>].sqlite`), so the shipped file is never written by it and
    making the toml's model active again needs no rebuild."""
    declared, _ = cfg.rag_embedding
    if not model_id or (declared is not None and model_id == declared.id):
        return cfg.rag_index_path(lang)  # never another model's, even `[rag.embedding]` invalid
    name = re.sub(r"[^A-Za-z0-9._-]", "_", model_id)
    if name != model_id.lower():  # « a:b » and « a_b », « E5 » and « e5 » (Windows): two files
        name += "-" + hashlib.sha256(model_id.encode("utf-8")).hexdigest()[:8]
    lang = config.as_language(lang)
    suffix = "" if lang == config.DEFAULT_LANGUAGE else f".{lang}"
    return config.data_dir() / INDEX_FOLDER / f"rag_index.{name}{suffix}.sqlite"


def built_by(path: Path, model: EmbeddingModel | CloudEmbedding) -> bool:
    """J6: the index at `path` exists and was built by `model` (its id and dimensions; J9: for
    a cloud one, its declaration too)."""
    from harness_lab.rag import index as rag_index

    if not path.is_file():
        return False
    try:
        meta = rag_index.read_meta(path)
    except Exception:  # noqa: BLE001 - unreadable: not built by anyone usable
        return False
    if meta.embedding_model_id != model.id or meta.dims != model.dims:
        return False
    return not isinstance(model, CloudEmbedding) or meta.declaration == model.declaration


def consent_id(model: CloudEmbedding, lang: str, chunks: list[Any], figures: CorpusFigures) -> str:
    """J9: names what a cloud embedding's warning shows (this model, this language, these
    excerpts, J10: these figures, price and rate included): the page sends it back, so a tab
    left open cannot confirm something else."""
    from harness_lab.rag import index as rag_index

    digest = rag_index.corpus_digest(chunks)
    # The title leaves with each excerpt and `corpus_digest`, kept in every index, ignores it.
    titles = repr([chunk.title_text for chunk in chunks])
    shown = "\x1f".join((model.id, model.declaration, lang, digest, titles, repr(figures)))
    return hashlib.sha256(shown.encode("utf-8")).hexdigest()


def corpus_warning(
    model: CloudEmbedding, cfg: config.Config, lang: str, chunks: list[Any], **kw: Any
) -> dict[str, Any] | None:
    """J10: the warning of a cloud embedding about `chunks`, those that would leave."""
    figures = corpus_figures(model, chunks, cfg)
    consent = consent_id(model, lang, chunks, figures)
    return embedding_warning(model, lang, figures=figures, consent_id=consent, **kw)


def index_fits(
    path: Path, model: EmbeddingModel | CloudEmbedding, chunks: list[Any], max_chars: int
) -> bool:
    """J6: the index at `path` is `model`'s and up to date with `chunks` (the corpus cut at
    `max_chars`): making `model` active needs no rebuild."""
    from harness_lab.rag import index as rag_index

    if not built_by(path, model):
        return False
    try:
        meta = rag_index.read_meta(path)
    except Exception:  # noqa: BLE001 - replaced since: no
        return False
    return meta.chunk_max_chars == max_chars and meta.corpus_sha256 == rag_index.corpus_digest(
        chunks
    )


def ms_per_chunk(cfg: config.Config, model: EmbeddingModel, lang: str) -> tuple[float, str] | None:
    """J6: how long `model` takes per excerpt, and where it comes from: `measured` (the last
    build of the brick's index by this model, in `lang` first, else in another language: its
    duration kept next to the index over its excerpts), else `declared`
    (`measured_ms_per_chunk` of the toml), else `None`."""
    from harness_lab.rag import index as rag_index
    from harness_lab.rag import lab as rag_lab

    for each in (lang, *(other for other in config.LANGUAGES if other != lang)):
        path = index_path(cfg, model.id, each)
        if not built_by(path, model):
            continue
        try:
            chunks = rag_index.read_meta(path).chunks
        except Exception:  # noqa: BLE001 - replaced since it was read: no measure there
            continue
        record = rag_lab.read_build_costs(rag_lab.brick_costs_path(path)).get("embedding")
        duration = record.get("duration_ms") if isinstance(record, dict) else None
        valid = isinstance(duration, int | float) and not isinstance(duration, bool)
        if chunks > 0 and valid and duration > 0:
            return float(duration) / chunks, "measured"
    if model.measured_ms_per_chunk:
        return float(model.measured_ms_per_chunk), "declared"
    return None


def embedding_budget_refusal(
    registry: LoadRegistry, model: EmbeddingModel, current: EmbeddingModel | None
) -> Message | None:
    """J6: the refusal in figures when `model` would not fit in place of the brick's embedding
    (slot `EMBEDDING`, counted as a replacement)."""
    cost = registry.component_cost(model.measured_rss_mb, [f.size for f in model.files])
    label = Message("session.rag.embedding_label", label=model.label_text)
    refusal = registry.check_component(label, cost, EMBEDDING, preview=True)
    if refusal is None:
        return None
    return refused_budget(refusal, current)


def refused_budget(refusal: Message, current: LocalModelSpec | None) -> Message:
    """Z2: the budget refusal naming the model that stays active; with none, a sentence alone."""
    if current is None:
        return Message("other_models.active.refused_budget_none", refusal=refusal)
    return Message(
        "other_models.active.refused_budget", refusal=refusal, current=current.label_text
    )


def absent_refusal(model: LocalModelSpec | GuardrailModel) -> Message | None:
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
    """The refusal in figures when `model` would not fit: a replacement of the loaded reranker,
    else an addition (Z2: checked from the click, loaded or not)."""
    cost = registry.component_cost(model.measured_rss_mb, [f.size for f in model.files])
    refusal = registry.check_component(
        Message("session.rerank.label", label=model.label_text), cost, RERANKER, preview=True
    )
    if refusal is None:
        return None
    return refused_budget(refusal, current)


def record(
    category: str, model_id: str, unsaved: MutableMapping[str, str], *, cloud: bool = False
) -> Exception | None:
    """Writes `{category: model_id}` into `active_models` (merged); J9: with `cloud`, the id is
    also kept as a cloud choice, in the same write. On failure, the choice is
    kept in `unsaved` for the session and the error is returned (AD-16: the choice stays)."""
    value = {category: model_id}
    if cloud:
        value[config.CLOUD_EMBEDDING_CHOICE] = model_id
    try:
        apply_setting(SettingWrite(key="active_models", value=value, merge=True))
    except Exception as exc:  # noqa: BLE001 - AD-16: the choice made stays made
        unsaved[category] = model_id
        return exc
    unsaved.pop(category, None)
    return None


def index_absent(
    model: EmbeddingModel | CloudEmbedding,
    declared: EmbeddingModel | None,
    path: Path,
    build: str,
    lang: str,
) -> tuple[str, Message]:
    """J6: the index absent, and how to build it: from the card or by the script (with
    `--model <id>` for another model than `[rag.embedding]`). J9: from the card only for a
    cloud model, whose warning the script does not show."""
    if isinstance(model, CloudEmbedding):
        return "absent", Message(
            "session.rag.cloud.index_absent", path=config.shown_path(path), build=build
        )
    script = "scripts/build_rag_index.py"
    if declared is not None and model.id != declared.id:
        script += f" --model {model.id}"
    if lang != config.DEFAULT_LANGUAGE:  # languages (4/5): the script's option
        script += f" --lang {lang}"
    return "absent", Message(
        "session.rag.index_absent", path=config.shown_path(path), build=build, script=script
    )


def build_unchanged(
    cfg: config.Config,
    model: EmbeddingModel | CloudEmbedding,
    previous: EmbeddingModel | CloudEmbedding | None,
    path: Path,
    lang: str,
) -> Message:
    """J6: a build stopped or failed keeps the index as it was; and the model a choice replaced,
    when its own index fits, can serve again without any rebuild (no automatic return)."""
    unchanged = Message("session.build.unchanged", path=config.shown_path(path))
    if previous is None or previous.id == model.id:
        return unchanged
    if not built_by(index_path(cfg, previous.id, lang), previous):
        return unchanged
    hint = Message("other_models.active.embedding_revert", model=previous.label_text)
    return Message("other_models.active.embedding_unchanged", unchanged=unchanged, hint=hint)


def download_target(
    declared: EmbeddingModel | None, model: EmbeddingModel | CloudEmbedding, brick: str
) -> str:
    """J6: the `download_model` target of the brick's `model`: `brick` (`rag_embedding`) for
    `[rag.embedding]`'s, else its workshop target."""
    if declared is None or declared.id == model.id:
        return brick
    return f"rag_lab_embedding:{model.id}"


def file_refusal(model: EmbeddingModel, declared: EmbeddingModel | None) -> Message | None:
    """J6: why the build cannot use `model`'s file (another sha256 than declared, unreadable),
    checked before the first excerpt; `None`: it can."""
    from harness_lab.models.embedding import model_path
    from harness_lab.rag import index as rag_index

    path = model_path(model)
    expected = model.load_file.sha256
    if not expected:
        return None
    try:
        actual = rag_index.file_sha256(path)
    except OSError as exc:
        return Message("session.build.embedder_failed", kind=type(exc).__name__, cause=exc)
    if actual == expected.lower():
        return None
    section = (
        "rag.embedding" if declared is None or declared.id == model.id else "rag_lab.embeddings"
    )
    return Message("session.rag.sha256", path=config.shown_path(path), section=section)


def shipped_meta(cfg: config.Config, path: Path, lang: str) -> Any:
    """J6: the `meta` of the shipped index when `path` (an absent index) is another model's:
    the brick then says « index construit par un autre modèle ». `None` otherwise."""
    from harness_lab.rag import index as rag_index

    shipped = cfg.rag_index_path(lang)
    if path == shipped or not shipped.is_file():
        return None
    try:
        return rag_index.read_meta(shipped)
    except Exception:  # noqa: BLE001 - unreadable: the index is said absent
        return None


def download_offer(model: LocalModelSpec, label: str, target: str) -> dict[str, str] | None:
    """J6: « Télécharger » for `model`'s missing files (`label` takes `{size_mb}`), or `None`."""
    missing = missing_files(model.files, config.models_dir())
    if not missing:
        return None
    size_mb = max(1, round(sum(f.size for f in missing) / 1_000_000))
    return {"target": target, "label_text": label.format(size_mb=size_mb)}
