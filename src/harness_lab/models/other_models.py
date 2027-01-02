"""J1 (lot J): the registry of the models that are no chat model, read by
`GET /api/other_models` (SPEC contract 1).

One list, built from what `harness-lab.toml` and `settings.json` declare (`[rag.embedding]`,
`[rag.reranker]`, `[[rag_lab.embeddings]]`, `[[rag_lab.rerankers]]`,
`[rag_lab.decision.classifier]`, the fastembed setting, `[[guardrails.models]]`), then from the
GGUF files found under `models/` that nothing declares (E1). Reading it loads no model and
calls no network: only file sizes, GGUF headers (their head), the presence of Python packages
and of a key are looked at.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from importlib.util import find_spec
from pathlib import Path
from typing import Any

from harness_lab import config
from harness_lab.cloud import usd_price_fr
from harness_lab.messages import msg, number, render
from harness_lab.models import embedding as embedding_module
from harness_lab.models import gguf_meta
from harness_lab.models.cloud_embedding import key_refusal
from harness_lab.models.download import missing_files
from harness_lab.models.engine import pooling_of, specialized_role
from harness_lab.session import active_models, compression_choice

CATEGORIES = ("embedding", "reranking", "decision", "guardrail", "compression")

_MB = 1_000_000  # the sizes the cards say are decimal megabytes, like the download's progress

# Proper nouns, never translated: who published the model, by its declared id.
_PUBLISHERS = {
    "granite-embedding-107m-multilingual-q8_0": "IBM",
    "multilingual-e5-small": "intfloat",
    "qwen3-embedding-0.6b": "Qwen",
    "bge-reranker-v2-m3-q4_k_m": "BAAI",
    "qwen3-reranker-0.6b": "Qwen",
    "deberta-v3-xsmall-zeroshot": "MoritzLaurer",
    config.NEURALTRUST_ID: "NeuralTrust",
    config.PROMPT_GUARD_ID: "Meta",
    "distilbert-multilingual-toxicity": "gravitee-io",
}

# spaCy's model (a wheel, not a download; J2: the classifiers are `[[guardrails.models]]`'s).
PII_ID = "spacy-fr-core-news-sm"
OPENROUTER_ID = "openrouter"
RULES_ID = "rules"
SPACY_FILES_MB = 15  # `fr_core_news_sm`'s wheel, about 15 MB (cadrage § 1)

_ONNX_PACKAGES = ("onnxruntime", "tokenizers")
_SPACY_PACKAGES = ("spacy", "fr_core_news_sm")


@dataclass(frozen=True)
class OtherModel:
    """One card of the « Autres modèles » tab (SPEC contract 1). The texts are in the
    language of the request; `license` and sizes are `None` when nobody measured them."""

    key: str  # `<category>:<id>`, unique
    category: str
    name_text: str
    publisher_text: str | None
    role_text: str
    used_by: list[dict[str, str]]  # `{"where": "brick" | "rag_lab", "label_text"}`
    files_mb: int | None
    ram_mb: int | None
    ram_source: str | None  # `target` (measured on the target PC), `dev`, or `None`
    license: str | None
    hosting: str  # `local` | `cloud`
    provider_text: str | None
    state: str  # `active` | `available` | `to_download` | `downloading` | `unavailable`
    reason_text: str | None
    download_target: str | None
    activable: bool  # J5: « Rendre actif » is offered (a local reranker on the disk, not active)
    declared: bool
    # J6: what making this embedding active changes, read before « Confirmer » (the brick
    # unavailable until the rebuild, the dimensions, the rebuild's duration); `None` elsewhere.
    consequence_text: str | None = None
    # J6: « Reconstruire l'index » on the active embedding's card while its index does not fit.
    rebuild_index: bool = False
    # The variable a cloud card's key comes from; `None` when saved here, or without a key.
    key_env: str | None = None
    # J9: a cloud embedding's list price, and the warning to confirm before it is made active
    # (or, on the active card, before its index is built).
    price_text: str | None = None
    warning: dict[str, Any] | None = None
    # J10: what the warning would show was already confirmed this session: none is drawn, and
    # « Rendre actif » asks nothing.
    consented: bool = False

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _find_spec(name: str) -> Any:
    """`importlib.util.find_spec`, replaced by the tests to play an absent package."""
    try:
        return find_spec(name)
    except (ImportError, ValueError):
        return None


def _installed(names: Sequence[str]) -> bool:
    return all(_find_spec(name) is not None for name in names)


def _read_key(cfg: config.Config) -> str | None:
    from harness_lab.rag import decision

    return decision.read_key(cfg=cfg)


def _variable_name(cfg: config.Config) -> str | None:
    """The variable's name when no key is saved for OpenRouter, the saved one coming first."""
    from harness_lab.rag import decision

    return None if decision.saved_key(cfg) else decision.KEY_ENV


def other_models(
    cfg: config.Config,
    lang: str,
    *,
    download_target: str | None = None,
    decision_installed: bool | None = None,
    openrouter_key: bool | None = None,
    active_unsaved: dict[str, str] | None = None,
    rag_content: Any = None,
    rebuild_index: bool = False,
    compression: dict[str, compression_choice.Availability] | None = None,
    injection_serving: config.GuardrailModel | None = None,
    embedding_stop: str | None = None,
    consents: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    """The registry in `lang`: `{"categories", "models", "undeclared"}`.

    `download_target`: the `download_model` target now being downloaded (the session's), so
    its card says `downloading`. `decision_installed` and `openrouter_key`: what the session
    knows of the `decision` extra and of the OpenRouter key; read here when not given.
    `active_unsaved`: the session's choices settings.json refused (J5), which it serves.
    J6: `rag_content`, the session's corpus (`rag.yaml` read here when not given), whose
    excerpts the rebuild's estimate counts;
    `rebuild_index`: the RAG card offers « Construire l'index » (the index does not fit).
    J14: `compression`, what each variant of the brick's compression can do with the model
    loaded now (`AppSession.variant_states`); without it, no model is loaded.
    S15: `injection_serving`, the injection model loaded now, if any.
    J9: `embedding_stop`, why the active cloud embedding can serve no search now.
    J10: `consents`, the `consent_id`s confirmed since the launch."""
    lang = config.as_language(lang)
    build = _Builder(cfg, lang, download_target, decision_installed, openrouter_key)
    build.active_unsaved = active_unsaved or {}
    build.rag_content = rag_content
    build.rebuild_index = rebuild_index
    build.variants = compression
    build.injection_serving = injection_serving
    build.embedding_stop = embedding_stop
    build.consents = consents
    models = build.models()
    counts = {category: 0 for category in CATEGORIES}
    for model in models:
        counts[model.category] += 1
    return {
        "categories": [
            {
                "id": category,
                "label_text": msg(f"other_models.categories.{category}", lang),
                "count": counts[category],
            }
            for category in CATEGORIES
        ],
        "models": [model.as_dict() for model in models],
        "undeclared": build.undeclared(),
    }


class _Builder:
    def __init__(
        self,
        cfg: config.Config,
        lang: str,
        download_target: str | None,
        decision_installed: bool | None,
        openrouter_key: bool | None,
    ) -> None:
        self.cfg = cfg
        self.lang = lang
        self.download_target = download_target
        self.decision_installed = decision_installed
        self.openrouter_key = openrouter_key
        self.dest = config.models_dir()
        self.files: list[Path] = []  # every file a declared model owns, for the fusion by path
        self.active_unsaved: dict[str, str] = {}
        self.rag_content: Any = None
        self.rebuild_index = False
        self.variants: dict[str, compression_choice.Availability] | None = None
        self.injection_serving: config.GuardrailModel | None = None
        self.embedding_stop: str | None = None
        self.consents: frozenset[str] = frozenset()

    def t(self, key: str, **kw: Any) -> str:
        return msg(f"other_models.{key}", self.lang, **kw)

    def used(self, where: str, key: str) -> dict[str, str]:
        return {"where": where, "label_text": self.t(f"used_by.{key}")}

    def models(self) -> list[OtherModel]:
        out = [
            *self._embeddings(),
            *self._rerankers(),
            *self._decision(),
            *self._guardrails(),
            *self._compression(),
        ]
        seen: set[str] = set()
        unique = []
        for model in out:  # a key is one card: a second declaration of an id is left out
            if model.key not in seen:
                seen.add(model.key)
                unique.append(model)
        return unique

    # ---------- the models downloaded from `files` ----------

    def _local(
        self,
        category: str,
        spec: Any,
        *,
        role: str,
        used_by: list[dict[str, str]],
        target: str,
        ram_source: str,
        extra: tuple[str, tuple[str, ...]] | None = None,
    ) -> OtherModel:
        """A model of `files` (a `LocalModelSpec`): `available` once they are all under
        `models/`, else `to_download` with its size; `unavailable` when the package that
        runs it is missing (`extra`: its extra's name and its packages)."""
        self.files += [self.dest / f.path for f in spec.files]
        missing = missing_files(spec.files, self.dest)
        total = sum(f.size for f in spec.files)
        state, reason = "available", None
        if extra is not None and not self._extra_installed(*extra):
            state, reason = "unavailable", self._extra_missing(extra[0])
        elif self.download_target == target:
            state, reason = "downloading", self.t("reasons.downloading")
        elif missing:
            size = number(max(1, round(sum(f.size for f in missing) / _MB)), self.lang)
            state, reason = "to_download", self.t("reasons.to_download", size=size)
        return OtherModel(
            key=f"{category}:{spec.id}",
            category=category,
            name_text=spec.label_text,
            publisher_text=_PUBLISHERS.get(spec.id),
            role_text=self.t(f"roles.{role}"),
            used_by=used_by,
            files_mb=max(1, round(total / _MB)),
            ram_mb=spec.measured_rss_mb,
            ram_source=ram_source if spec.measured_rss_mb else None,
            license=spec.license,
            hosting="local",
            provider_text=None,
            state=state,
            reason_text=reason,
            download_target=target,
            activable=False,
            declared=True,
        )

    def _extra_installed(self, extra: str, packages: tuple[str, ...]) -> bool:
        if extra == "decision" and self.decision_installed is not None:
            return self.decision_installed
        return _installed(packages)

    def _extra_missing(self, extra: str) -> str:
        return self.t("reasons.extra_missing")

    def _embeddings(self) -> list[OtherModel]:
        out = []
        brick, _ = self.cfg.rag_embedding
        if brick is not None:
            out.append(
                self._local(
                    "embedding",
                    brick,
                    role="embedding",
                    used_by=[
                        self.used("brick", "rag_search"),
                        self.used("rag_lab", "rag_lab_brick_embedding"),
                    ],
                    target="rag_embedding",
                    ram_source="target",
                )
            )
        for model in self.cfg.rag_lab_embeddings[0]:
            out.append(
                self._local(
                    "embedding",
                    model,
                    role="embedding",
                    used_by=[self.used("rag_lab", "rag_lab_embedding_stage")],
                    target=f"rag_lab_embedding:{model.id}",
                    ram_source="dev",
                )
            )
        choice = active_models.resolve_embedding(self.cfg, self.active_unsaved)
        out += [self._cloud_embedding(model) for model in self.cfg.cloud_embeddings[0]]
        out = [self._embedding_activation(card, choice) for card in out]
        fastembed = self._fastembed()
        if fastembed is not None:
            out.append(fastembed)  # J6: the workshop's only, never made active
        return out

    def _embedding_activation(
        self, card: OtherModel, choice: active_models.EmbeddingChoice
    ) -> OtherModel:
        """J6: the active embedding's card says `active` (and « Reconstruire l'index » while its
        index does not fit); the others on the disk gain « Rendre actif » and its consequence."""
        model_id = card.key.split(":", 1)[1]
        active = choice.active
        if active is not None and model_id == active.id:
            used_by = card.used_by
            if not any(u["where"] == "brick" for u in used_by):
                used_by = [self.used("brick", "rag_search"), *used_by]
            reason = card.reason_text
            if choice.stale and choice.declared and choice.declared.id == model_id:
                reason = self.t("active.stale", id=choice.stale)
            if card.state != "available":
                return replace(card, used_by=used_by)
            if card.hosting == "cloud" and self.embedding_stop is not None:
                reason = render(self.embedding_stop, self.lang)
            return replace(
                card,
                state="active",
                reason_text=reason,
                used_by=used_by,
                rebuild_index=self.rebuild_index,
            )
        used_by = [u for u in card.used_by if u["where"] != "brick"]
        card = replace(card, used_by=used_by or card.used_by)
        model = active_models.embedding_candidates(self.cfg).get(model_id)
        if card.state != "available" or model is None:
            return card
        consequence = self._consequence(model, active)
        card = replace(card, activable=True, consequence_text=consequence)
        if isinstance(model, config.CloudEmbedding):
            card = self._warned(card, model, notice=consequence)
        return card

    def _cloud_embedding(self, model: config.CloudEmbedding) -> OtherModel:
        """J9 (AD-40): a `[[cloud.embeddings]]` entry, for the brick only; greyed without its
        provider's key, never read further than its presence."""
        missing = key_refusal(model, self.cfg)
        from_env = config.provider_key_source(model.source, self.cfg) == "env"
        checked = model.pricing.checked
        card = OtherModel(
            key=f"embedding:{model.id}",
            category="embedding",
            name_text=model.label_text,
            publisher_text=model.provider,
            role_text=self.t("roles.embedding_cloud", provider=model.provider),
            used_by=[self.used("brick", "rag_search_cloud")],
            files_mb=None,
            ram_mb=None,
            ram_source=None,
            license=model.license,
            hosting="cloud",
            provider_text=model.provider,
            state="available" if missing is None else "unavailable",
            reason_text=None if missing is None else missing.render(self.lang),
            download_target=None,
            activable=False,
            declared=True,
            key_env=model.source.key_env if from_env else None,
            price_text=self.t(
                "cloud.price",
                price=usd_price_fr(model.pricing.input_usd_per_mtok, self.lang),
                checked=f"{checked:%d.%m.%Y}" if self.lang == "de" else f"{checked:%d/%m/%Y}",
            ),
        )
        return self._warned(card, model, build=True)

    def _warned(self, card: OtherModel, model: config.CloudEmbedding, **kw: Any) -> OtherModel:
        """J9: `card` with the warning tied to what it shows; none when the corpus cannot be
        read, hence nothing to confirm, nor (J10) when it was already confirmed."""
        chunks = self._chunks(model)
        if chunks is None:
            return card
        warning = active_models.corpus_warning(model, self.cfg, self.lang, chunks, **kw)
        if warning is not None and warning["consent_id"] in self.consents:
            return replace(card, warning=None, consented=True)
        return replace(card, warning=warning)

    def _consequence(
        self, model: config.EmbeddingModel | config.CloudEmbedding, current: Any
    ) -> str:
        """J6: the brick unavailable until the rebuild, the dimensions X → Y and the rebuild's
        duration on the corpus of the session's language (or that its index is already built)."""
        chunks = self._chunks(model)
        path = active_models.index_path(self.cfg, model.id, self.lang)
        max_chars = self.cfg.rag_chunk_max_chars
        if chunks is not None and active_models.index_fits(path, model, chunks, max_chars):
            return self.t("embedding.index_ready")
        parts = [self.t("embedding.unavailable")]
        if current is None or current.dims == model.dims:
            parts.append(self.t("embedding.dims_same", dims=model.dims))
        else:
            parts.append(self.t("embedding.dims_change", old=current.dims, new=model.dims))
        if chunks is not None and not isinstance(model, config.CloudEmbedding):
            parts.append(self._duration(model, len(chunks)))
        return " ".join(parts)

    def _chunks(self, model: Any) -> list[Any] | None:
        """The corpus's excerpts in this language (the session's corpus, else `rag.yaml`) that
        the index of `model` holds."""
        from harness_lab.rag.corpus import chunk_corpus, load_rag_content
        from harness_lab.rag.outbound import indexed

        content = self.rag_content
        if content is None:
            try:
                content = load_rag_content(self.lang)
            except Exception:  # noqa: BLE001 - said by the RAG card; no duration here
                return None
        chunks = chunk_corpus(content, self.cfg.rag_chunk_max_chars, self.lang)
        return indexed(content, chunks, model)[0]

    def _duration(self, model: config.EmbeddingModel, chunks: int) -> str:
        speed = active_models.ms_per_chunk(self.cfg, model, self.lang)
        count = number(chunks, self.lang)
        if speed is None:
            return self.t("embedding.duration_unknown", chunks=count)
        ms, source = speed
        seconds = chunks * ms / 1000
        if seconds < 90:
            duration = self.t("embedding.seconds", n=number(max(1, round(seconds)), self.lang))
        else:
            duration = self.t("embedding.minutes", n=number(round(seconds / 60), self.lang))
        return self.t(
            f"embedding.duration_{source}",
            duration=duration,
            chunks=count,
            per_chunk=number(ms / 1000, self.lang, 2),
        )

    def _fastembed(self) -> OtherModel | None:
        """The model `settings.json` names (`rag_lab.fastembed`), copied by hand under
        `models/fastembed`: never downloaded, so its size and RAM are not known."""
        model, _ = self.cfg.rag_lab_fastembed
        if model is None:
            return None
        folder = embedding_module.fastembed_dir() / model.folder_name
        self.files.append(folder)
        state, reason = "available", None
        if not _installed(("fastembed",)):
            state, reason = "unavailable", self.t("reasons.fastembed_missing")
        elif not folder.is_dir():
            state = "unavailable"
            reason = self.t("reasons.fastembed_folder", folder=config.shown_path(folder))
        return OtherModel(
            key="embedding:fastembed",
            category="embedding",
            name_text=model.label_text,
            publisher_text=None,
            role_text=self.t("roles.embedding"),
            used_by=[self.used("rag_lab", "rag_lab_fastembed")],
            files_mb=None,
            ram_mb=None,
            ram_source=None,
            license=None,
            hosting="local",
            provider_text=None,
            state=state,
            reason_text=reason,
            download_target=None,
            activable=False,
            declared=True,
        )

    def _rerankers(self) -> list[OtherModel]:
        """J5: the brick's reranker is the `active_models` one, else the toml's. The active card
        says `active` and gains « Rendre actif » on the others that are on the disk; a stale
        `active_models` id puts its warning on the toml's card."""
        out = []
        choice = active_models.resolve_reranker(self.cfg, self.active_unsaved)
        brick = choice.declared
        if brick is not None:
            out.append(
                self._local(
                    "reranking",
                    brick,
                    role="reranking",
                    used_by=[
                        self.used("brick", "rag_rerank"),
                        self.used("brick", "system_one_filter"),
                    ],
                    target="rag_reranker",
                    ram_source="target",
                )
            )
        for model in self.cfg.rag_lab_rerankers[0]:
            out.append(
                self._local(
                    "reranking",
                    model,
                    role="reranking",
                    used_by=[self.used("rag_lab", "rag_lab_rerank_stage")],
                    target=f"rag_lab_reranker:{model.id}",
                    ram_source="dev",
                )
            )
        return [self._activation(card, choice) for card in out]

    def _activation(self, card: OtherModel, choice: active_models.RerankerChoice) -> OtherModel:
        model_id = card.key.split(":", 1)[1]
        active = choice.active
        if active is not None and model_id == active.id:
            used_by = card.used_by
            if not any(u["label_text"] == self.t("used_by.rag_rerank") for u in used_by):
                used_by = [self.used("brick", "rag_rerank"), *used_by]
            reason = card.reason_text
            if choice.stale and choice.declared and choice.declared.id == model_id:
                reason = self.t("active.stale", id=choice.stale)
            if card.state == "available":
                return replace(card, state="active", reason_text=reason, used_by=used_by)
            return replace(card, used_by=used_by)
        used_by = [u for u in card.used_by if u["where"] != "brick"]
        card = replace(card, used_by=used_by or card.used_by)
        if card.state == "available":
            return replace(card, activable=True)
        return card

    def _decision(self) -> list[OtherModel]:
        out = []
        classifier, _ = self.cfg.rag_lab_decision_classifier
        if classifier is not None:
            out.append(
                self._local(
                    "decision",
                    classifier,
                    role="decision_classifier",
                    used_by=[self.used("rag_lab", "rag_lab_system_one")],
                    target=f"rag_lab_decision:{classifier.id}",
                    ram_source="dev",
                    extra=("decision", _ONNX_PACKAGES),
                )
            )
        out.append(self._openrouter())
        # J5: no turn of the brick uses a decision model: nothing to make active, said on the card.
        return [
            replace(m, reason_text=m.reason_text or self.t("active.decision_none"))
            if m.state in ("available", "active")
            else m
            for m in out
        ]

    def _openrouter(self) -> OtherModel:
        """The decision API of OpenRouter: the cloud counterpart of the local classifier,
        greyed without its key (never read further than its presence)."""
        has_key = (
            self.openrouter_key
            if self.openrouter_key is not None
            else _read_key(self.cfg) is not None
        )
        return OtherModel(
            key=f"decision:{OPENROUTER_ID}",
            category="decision",
            name_text=self.t("names.openrouter"),
            publisher_text="OpenRouter",
            role_text=self.t("roles.decision_cloud"),
            used_by=[self.used("rag_lab", "rag_lab_system_one")],
            files_mb=None,
            ram_mb=None,
            ram_source=None,
            license=None,
            hosting="cloud",
            provider_text="OpenRouter",
            state="available" if has_key else "unavailable",
            reason_text=None
            if has_key
            else self.t("reasons.key_missing", env="OPENROUTER_API_KEY"),
            download_target=None,
            activable=False,
            declared=True,
            key_env=_variable_name(self.cfg) if has_key else None,
        )

    def _guardrails(self) -> list[OtherModel]:
        """S15: one card per injection model; the one that serves says `active`, the other
        gains « Rendre actif » once it can load."""
        choice = active_models.resolve_injection(self.cfg, self.active_unsaved)
        if self.injection_serving is not None:  # loaded: it serves, its files gone or not
            choice = replace(choice, active=self.injection_serving)
        cards = [
            self._injection_activation(self._guardrail_classifier("injection", model), choice)
            for model in self.cfg.injection_models.values()
        ]
        return [
            *(cards or [self._guardrail_classifier("injection", None)]),
            self._guardrail_classifier("toxicity", self.cfg.toxicity_model),
            self._spacy(),
        ]

    def _injection_activation(
        self, card: OtherModel, choice: active_models.InjectionChoice
    ) -> OtherModel:
        if choice.active is not None and card.key == f"guardrail:{choice.active.id}":
            reason = card.reason_text
            if choice.stale is not None:
                stale = self.t("active.injection_stale", id=choice.stale, model=card.name_text)
                reason = f"{reason} {stale}" if reason else stale
            state = "active" if card.state == "available" else card.state
            return replace(card, state=state, reason_text=reason)
        if card.state != "available":
            return card
        return replace(
            card,
            activable=True,
            consequence_text=self.t("active.injection_consequence", model=card.name_text),
        )

    def _guardrail_classifier(self, kind: str, model: config.GuardrailModel | None) -> OtherModel:
        """J2: a classifier declared in `[[guardrails.models]]`, its files under
        `models/guardrails/<kind>`, downloaded by the target `guardrail:<id>`. Without a valid
        declaration the card stays, greyed, with the section's own reason. A gated model
        (Prompt Guard) also needs the saved token (`config.hf_token`): without it, the card
        says so."""
        name = "injection_neuraltrust" if model and model.id == config.NEURALTRUST_ID else kind
        common = dict(
            category="guardrail",
            name_text=self.t(f"names.{name}"),
            publisher_text=_PUBLISHERS.get(model.id) if model is not None else None,
            role_text=self.t(f"roles.guardrail_{kind}"),
            used_by=[self.used("brick", f"guardrails_{kind}")],
            ram_source=None,
            hosting="local",
            provider_text=None,
            activable=False,
            declared=True,
        )
        if model is None:
            errors = self.cfg.guardrail_models[1]
            reason = errors[0].render(self.lang) if errors else ""
            return OtherModel(
                key=f"guardrail:{kind}",  # no declared id: the guardrail's own name
                files_mb=None,
                ram_mb=None,
                license=None,
                state="unavailable",
                reason_text=reason,
                download_target=None,
                **common,
            )
        target = f"guardrail:{model.id}"
        self.files += [self.dest / f.path for f in model.files]
        missing = missing_files(model.files, self.dest)
        state, reason = "available", None
        if not self._extra_installed("guardrails", _ONNX_PACKAGES):
            state, reason = "unavailable", self._extra_missing("guardrails")
        elif self.download_target == target:
            state, reason = "downloading", self.t("reasons.downloading")
        elif missing:
            size = number(max(1, round(sum(f.size for f in missing) / _MB)), self.lang)
            free = not model.gated or config.hf_token() is not None
            state = "to_download"
            reason = self.t(
                "reasons.to_download" if free else "reasons.to_download_token", size=size
            )
        elif model.gated and config.hf_token() is None:
            state, reason = "unavailable", self.t("reasons.token_required")
        return OtherModel(
            key=target,
            files_mb=max(1, round(sum(f.size for f in model.files) / _MB)),
            ram_mb=model.measured_rss_mb,
            license=model.license,
            state=state,
            reason_text=reason,
            download_target=target,
            **{**common, "ram_source": "dev" if model.measured_rss_mb else None},
        )

    def _spacy(self) -> OtherModel:
        """spaCy's French model is a wheel of the `guardrails` extra, not a download."""
        installed = _installed(_SPACY_PACKAGES)
        return OtherModel(
            key=f"guardrail:{PII_ID}",
            category="guardrail",
            name_text=self.t("names.pii"),
            publisher_text="Explosion",
            role_text=self.t("roles.guardrail_pii"),
            used_by=[self.used("brick", "guardrails_pii")],
            files_mb=SPACY_FILES_MB,
            ram_mb=None,
            ram_source=None,
            license=None,
            hosting="local",
            provider_text=None,
            state="available" if installed else "unavailable",
            reason_text=None if installed else self._extra_missing("guardrails"),
            download_target=None,
            activable=False,
            declared=True,
        )

    def _compression(self) -> list[OtherModel]:
        """The brick's compression variants (D3, J14): the rules of Headroom (no model), the
        « surprise » (the SLM loaded reads the text) and the « résumé » (the active LLM
        rewrites it). The chosen one says `active`; a variant the loaded model cannot serve
        is `unavailable` with its reason; an available one gains « Rendre actif »."""
        installed = _installed(("headroom",))
        choice = compression_choice.resolve(self.cfg, self.active_unsaved)
        states = self.variants or self._no_model_states(installed)
        cards = []
        for variant in compression_choice.VARIANTS:
            state = states[variant]
            if variant == "rules":  # the session says why Headroom cannot serve (its own check)
                missing = state.reason is not None if self.variants is not None else not installed
                reason = self._extra_missing("compression") if missing else None
            else:
                reason = state.reason.render(self.lang) if state.reason else None
            note = state.note.render(self.lang) if state.note else None
            if variant == choice.active:
                shown = "active" if reason is None or variant != "rules" else "unavailable"
                if choice.stale is not None:
                    reason = self.t("active.stale", id=choice.stale)
                activable, consequence = False, None
            else:
                shown = "available" if reason is None else "unavailable"
                activable = reason is None
                consequence = (
                    " ".join(filter(None, (note, self.t("compression.consequence"))))
                    if activable
                    else None
                )
            cards.append(
                OtherModel(
                    key=f"compression:{variant}",
                    category="compression",
                    name_text=self.t(
                        f"names.compression{'' if variant == 'rules' else '_' + variant}"
                    ),
                    publisher_text="Headroom" if variant == "rules" else None,
                    role_text=self.t(
                        f"roles.compression_{'rules' if variant == 'rules' else variant}"
                    ),
                    used_by=[self.used("brick", "compression")],
                    files_mb=None,
                    ram_mb=None,
                    ram_source=None,
                    license=None,
                    hosting="cloud" if state.cloud else "local",
                    provider_text=None,
                    state=shown,
                    reason_text=reason
                    if reason is not None
                    else (note if variant == choice.active else None),
                    download_target=None,
                    activable=activable,
                    declared=True,
                    consequence_text=consequence,
                )
            )
        return cards

    def _no_model_states(self, installed: bool) -> dict[str, compression_choice.Availability]:
        """No session: nothing is loaded, so only the rules can be chosen."""
        return {
            variant: compression_choice.availability(
                variant,
                loaded=False,
                active=None,
                cloud=None,
                can_measure=False,
                rules_reason=None,
                chars_per_token=self.cfg.chars_per_token,
                lang=self.lang,
            )
            for variant in compression_choice.VARIANTS
        }

    # ---------- the GGUF files nothing declares (E1) ----------

    def undeclared(self) -> list[dict[str, Any]]:
        """The embedding, reranking or encoder GGUF under `models/` that no declaration
        owns, by path (a declared one present on the disk is on its card, not here). The role
        comes from the header's head, read with no model loaded."""
        declared = {_key(path) for path in self.files}
        found = []
        try:
            candidates = sorted(self.dest.rglob("*.gguf")) if self.dest.is_dir() else []
        except OSError:
            return []
        for path in candidates:
            if _key(path) in declared:
                continue
            role = _gguf_role(path)
            if role is None:
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            found.append(
                {
                    "path": config.shown_path(path),
                    "role": role,
                    "role_text": self.t(f"undeclared_roles.{role}"),
                    "size_mb": max(1, round(size / _MB)),
                }
            )
        return found


def _key(path: Path) -> str:
    """A path as the file system compares it (case-insensitive on Windows)."""
    return os.path.normcase(os.path.normpath(path))


def _gguf_role(path: Path) -> str | None:
    """`embedding`, `reranking` or `encoder` read in the header's head, `None` for a chat
    model or a file that is not a readable GGUF."""
    head = gguf_meta.try_read_metadata(path, stop_at="tokenizer.")
    arch = head.get("general.architecture") if head else None
    if not isinstance(arch, str) or not arch:
        return None
    return specialized_role(arch, pooling_of(head.get(f"{arch}.pooling_type")))
