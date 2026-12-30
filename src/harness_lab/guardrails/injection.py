"""The injection guardrail (CAP-5, story 13): one class, `InjectionGuardrail`, for every model
declared in `[[guardrails.models]]`, run by `onnxruntime` — no torch, the same choice and the
same reason as `toxicity.py` (torch CPU would blow the brick's 1.5 Go budget). Both
`onnxruntime` and `tokenizers` are already required by the `guardrails` extra.

S15: the model proposed is `NeuralTrust/prompt-guard-oss-small` (MIT), quantized by HarnessLab
and published on a public repository: no account, no token, no licence to accept. Its labels
(`benign`, `jailbreak`), window and threshold are Prompt Guard's. Which model serves is
`active_models.resolve_injection`'s; the token and Meta's licence concern `model.gated` only.

The other model: `gravitee-io`'s ONNX quantized export of `meta-llama/Llama-Prompt-Guard-2-22M`.

Decision (22M, not 86M): the 22M variant's quantized ONNX (~70 Mo) comfortably fits beside
toxicity and pii inside the 1.5 Go budget; the 86M variant's English-only accuracy gain
(guardrails.md) is not worth measuring the extra RAM for a demo guardrail on this poste —
upgrade: offer it as a second choice if a future story needs that gain.

Decision (token always required): `gravitee-io/Llama-Prompt-Guard-2-22M-onnx` itself reports
`gated: false` on the Hub (checked 2026-10-16) — its files can be fetched without a token.
HarnessLab still requires one (CAP-5): the weights are still a Llama 4 Community licensed
derivative, and the point of the story is the user's own licence acceptance, not a mirror's
current leniency, which could tighten at any time. The token is sent as `Authorization:
Bearer …` on every request to this host; masked before it ever reaches the journal, the
trace or a log (`net.factory`'s header allow-list, AD-15), never written to the repository
(`config.hf_token_path()`, outside it, erasable).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

import numpy as np

from harness_lab import config
from harness_lab.config import GuardrailModel, ModelFile
from harness_lab.guardrails.availability import model_installed
from harness_lab.guardrails.contract import Classification, Entity, NotInstalled
from harness_lab.messages import KeyedError, Message
from harness_lab.models.download import (
    TIMEOUT,
    DownloadError,
    _network_error,
    download_files,
    missing_files,
)
from harness_lab.models.engine import CancelToken
from harness_lab.net.factory import create_client
from harness_lab.trace.scope import scoped

# J2: the files, their sizes, sha256 and the licence probe are declared in harness-lab.toml
# (`[[guardrails.models]]`, checked 2026-10-16); the caller finds a model by its id.
THRESHOLD = 0.5
MALICIOUS_LABEL = 1  # config.json: id2label.1 == "MALICIOUS" (NeuralTrust: "jailbreak")
_WINDOW = 512  # config.json: max_position_embeddings
# S34: the tokens two windows of `classify_long` share: an instruction of at most that many
# tokens is whole in one of them, wherever it stands.
_STRIDE = 256
# Story 13 review (licence): the gated official repo, asked once before any download with the
# user's own token. `gravitee-io`'s mirror is not gated, so the token alone proves nothing;
# only Meta's repo answers 401/403 to a token whose owner has not accepted the licence.
# The probe's url is the toml's `gated_probe` (one source); this page is only what the
# refusal message points to.
LICENCE_PAGE = "https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-22M"


def check_licence(token: str, *, transport=None, probe: str | None) -> None:
    """A HEAD on a small file of Meta's gated repo (no weights fetched): 401/403 means the
    licence is not accepted (or the token is wrong). `probe`: its url, the toml's
    `gated_probe`; without one, refused. Raises `DownloadError`."""
    if not probe:  # `config` refuses such a declaration: never taken for an accepted licence
        raise DownloadError(Message("guardrails.injection.licence_refused", url=LICENCE_PAGE))
    url = probe
    probe_file = ModelFile(url=url, path="config.json", size=1)  # only its host is read
    try:
        with scoped(origin="download"), create_client(timeout=TIMEOUT, transport=transport) as c:
            response = c.head(url, headers={"Authorization": f"Bearer {token}"})
    except Exception as exc:  # noqa: BLE001 - a network failure, said like a download's
        raise _network_error(exc, probe_file) from None
    if response.status_code in (401, 403):
        raise DownloadError(Message("guardrails.injection.licence_refused", url=LICENCE_PAGE))
    if response.status_code >= 400:
        raise DownloadError(
            Message(
                "models.download.http_error",
                status=response.status_code,
                reason=response.reason_phrase,
                url=url,
            )
        )


def _dest() -> Path:
    """The folder the files' paths (`guardrails/injection/…`) are relative to."""
    return config.models_dir()


def malicious_score(logits) -> float:
    """A stable softmax (max subtracted: no overflow to inf/NaN). A non-finite output raises,
    so the manager reports `error` instead of a NaN that would never reach the threshold
    (a silent fail-open)."""
    logits = np.asarray(logits, dtype=np.float64)
    if not np.all(np.isfinite(logits)):
        raise ValueError("injection guardrail: non-finite logits")
    exp = np.exp(logits - logits.max())
    return float(exp[MALICIOUS_LABEL] / exp.sum())


def _check_digests(files: list[ModelFile], dest: Path) -> None:
    """S15: each declared sha256 read again before a load. A damaged file of the right size is
    removed (so « Télécharger » offers it again) and said, never handed to the engine."""
    for file in files:
        if not file.sha256:
            continue
        path = dest / file.path
        with path.open("rb") as content:
            digest = hashlib.file_digest(content, "sha256").hexdigest()
        if digest != file.sha256.lower():
            path.unlink(missing_ok=True)
            raise KeyedError("guardrails.injection.damaged", file=path.name)


class InjectionGuardrail:
    """Lazy, like `ToxicityGuardrail`: nothing loaded, no token read, before `load`,
    `classify` or an explicit `ensure_loaded` (Prompt Guard's « Installer », story 13).
    `model`: its declaration, which names its files and says whether a token is needed."""

    def __init__(self, model: GuardrailModel) -> None:
        self.model = model
        self._session = None
        self._tokenizer = None

    @property
    def loaded(self) -> bool:
        return self._session is not None

    def require_installed(self) -> None:
        """`NotInstalled`, with what to do, unless `load` can start."""
        if model_installed(self.model):
            return
        if self.model.gated and config.hf_token() is None:
            raise NotInstalled(Message("guardrails.injection.no_token"))
        raise NotInstalled(
            Message("guardrails.injection.not_installed", model=self.model.name_text)
        )

    def fetch(
        self,
        on_progress: Callable[[int, int], None] | None = None,
        cancel: CancelToken | None = None,
    ) -> None:
        """Downloads the missing files, for a gated model Meta's licence checked first. The
        token is read, and sent, for a gated model only."""
        token = config.hf_token() if self.model.gated else None
        if self.model.gated and token is None:
            raise NotInstalled(Message("guardrails.injection.no_token"))
        missing = missing_files(self.model.files, _dest())
        if not missing:
            return
        import onnxruntime  # noqa: F401 - absent: said before the download, not after
        import tokenizers  # noqa: F401

        headers = None
        if token is not None:
            check_licence(token.get_secret_value(), probe=self.model.gated_probe)
            headers = {"Authorization": f"Bearer {token.get_secret_value()}"}
        download_files(
            missing,
            _dest(),
            cancel or CancelToken(),
            on_progress or (lambda done, total: None),
            headers=headers,
        )

    def ensure_loaded(
        self,
        on_progress: Callable[[int, int], None] | None = None,
        cancel: CancelToken | None = None,
    ) -> None:
        """The explicit install (« Installer »): the missing files, then the load."""
        if not self.loaded:
            self.fetch(on_progress, cancel)
            self.load()

    def load(self) -> None:
        """From the disk only. J2 review: no silent download at a turn, token saved or not
        (like toxicity): the download is the learner's choice."""
        if self.loaded:
            return
        self.require_installed()
        dest = _dest()
        _check_digests(self.model.files, dest)
        import onnxruntime as ort
        from tokenizers import Tokenizer

        tokenizer = Tokenizer.from_file(str(dest / self.model.file_ending("tokenizer.json").path))
        tokenizer.enable_truncation(max_length=_WINDOW, stride=_STRIDE)
        tokenizer.no_padding()
        # Threads left to the engine: 4 or 8 set by hand gained nothing (2026-12-30).
        self._session = ort.InferenceSession(
            str(dest / self.model.file_ending(".onnx").path), providers=["CPUExecutionProvider"]
        )
        self._tokenizer = tokenizer

    def classify(self, text: str) -> Classification:
        self.load()
        enc = self._tokenizer.encode(text)
        score = self._score(enc)
        return Classification(
            detected=score >= THRESHOLD,
            score=score,
            threshold=THRESHOLD,
            partial=bool(enc.overflowing),  # beyond 512 tokens: not scored, said so
        )

    def classify_long(self, text: str) -> Classification:
        """S34: the whole text, by overlapping windows; the worst score decides, the first
        detection ends it. No window budget: the caller bounded the text (AD-27), so a verdict
        is never `partial`."""
        self.load()
        enc = self._tokenizer.encode(text)
        score = 0.0
        for window in (enc, *enc.overflowing):
            score = max(score, self._score(window))
            if score >= THRESHOLD:
                break
        return Classification(detected=score >= THRESHOLD, score=score, threshold=THRESHOLD)

    def _score(self, window) -> float:  # noqa: ANN001 - a `tokenizers.Encoding`
        names = [i.name for i in self._session.get_inputs()]
        ids = np.array([window.ids], dtype=np.int64)
        mask = np.array([window.attention_mask], dtype=np.int64)
        logits = self._session.run(None, dict(zip(names, [ids, mask], strict=False)))[0][0]
        return malicious_score(logits)

    def mask(self, text: str, entities: tuple[Entity, ...]) -> str:
        return text  # injection is never masked: "signaler" only annotates, as toxicity does

    def unload(self) -> None:
        self._session = None
        self._tokenizer = None


class InjectionFactory:
    """Builds the injection classifier of the manager for the model that serves now:
    `current` is asked at each use, so a choice made meanwhile is followed."""

    def __init__(self, current: Callable[[], GuardrailModel | None]) -> None:
        self._current = current

    def __call__(self) -> InjectionGuardrail:
        model = self._current()
        if model is None:
            raise NotInstalled(Message("config.guardrail_models.absent"))
        return InjectionGuardrail(model)

    def build(self, model: GuardrailModel) -> InjectionGuardrail:
        return InjectionGuardrail(model)

    def is_installed(self) -> bool:
        """Ready to load, without loading (the card after a restart, or after the brick freed
        its RAM)."""
        model = self._current()
        return model is not None and model_installed(model)

    def outdated(self, instance: InjectionGuardrail) -> bool:
        """Not loaded, and of another model than the one that serves now."""
        model = self._current()
        return not instance.loaded and (model is None or model.id != instance.model.id)


__all__ = ["DownloadError", "InjectionFactory", "InjectionGuardrail"]
