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

from harness_lab import config, extras
from harness_lab.messages import msg, number
from harness_lab.models import embedding as embedding_module
from harness_lab.models import gguf_meta
from harness_lab.models.download import missing_files
from harness_lab.models.engine import pooling_of, specialized_role
from harness_lab.session import active_models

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


def _read_key() -> str | None:
    from harness_lab.rag import decision

    return decision.read_key()


def other_models(
    cfg: config.Config,
    lang: str,
    *,
    download_target: str | None = None,
    decision_installed: bool | None = None,
    openrouter_key: bool | None = None,
    active_unsaved: dict[str, str] | None = None,
) -> dict[str, Any]:
    """The registry in `lang`: `{"categories", "models", "undeclared"}`.

    `download_target`: the `download_model` target now being downloaded (the session's), so
    its card says `downloading`. `decision_installed` and `openrouter_key`: what the session
    knows of the `decision` extra and of the OpenRouter key; read here when not given.
    `active_unsaved`: the session's choices settings.json refused (J5), which it serves."""
    lang = config.as_language(lang)
    build = _Builder(cfg, lang, download_target, decision_installed, openrouter_key)
    build.active_unsaved = active_unsaved or {}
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
            self._compression(),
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
        return self.t("reasons.extra_missing", command=extras.install_command(extra))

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
        fastembed = self._fastembed()
        if fastembed is not None:
            out.append(fastembed)
        return out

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
        has_key = self.openrouter_key if self.openrouter_key is not None else _read_key()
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
        )

    def _guardrails(self) -> list[OtherModel]:
        return [
            self._guardrail_classifier(
                "injection", publisher="Meta", first_use="reasons.to_download_token"
            ),
            self._guardrail_classifier(
                "toxicity", publisher="gravitee-io", first_use="reasons.to_download"
            ),
            self._spacy(),
        ]

    def _guardrail_classifier(self, kind: str, *, publisher: str, first_use: str) -> OtherModel:
        """J2: a classifier declared in `[[guardrails.models]]`, its files under
        `models/guardrails/<kind>`, downloaded by the target `guardrail:<id>`. Without a valid
        declaration the card stays, greyed, with the section's own reason. Prompt Guard also
        needs the saved token (`config.hf_token`): without it, the card says so."""
        model = self.cfg.guardrail_model(kind)
        common = dict(
            category="guardrail",
            name_text=self.t(f"names.{kind}"),
            publisher_text=publisher,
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
            has_token = kind != "injection" or config.hf_token() is not None
            state = "to_download"
            reason = self.t("reasons.to_download" if has_token else first_use, size=size)
        elif kind == "injection" and config.hf_token() is None:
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

    def _compression(self) -> OtherModel:
        """The rules of Headroom (`kompress_model = "disabled"`): no model, but the category
        is shown with this card (D3)."""
        installed = _installed(("headroom",))
        return OtherModel(
            key=f"compression:{RULES_ID}",
            category="compression",
            name_text=self.t("names.compression"),
            publisher_text="Headroom",
            role_text=self.t("roles.compression_rules"),
            used_by=[self.used("brick", "compression")],
            files_mb=None,
            ram_mb=None,
            ram_source=None,
            license=None,
            hosting="local",
            provider_text=None,
            state="active" if installed else "unavailable",
            reason_text=None if installed else self._extra_missing("compression"),
            download_target=None,
            activable=False,
            declared=True,
        )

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
