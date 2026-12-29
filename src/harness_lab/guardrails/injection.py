"""Prompt Guard 2 injection guardrail (CAP-5, story 13): `gravitee-io`'s ONNX quantized
export of `meta-llama/Llama-Prompt-Guard-2-22M`, run by `onnxruntime` — no torch, the same
choice and the same reason as `toxicity.py` (torch CPU would blow the brick's 1.5 Go budget).
Both `onnxruntime` and `tokenizers` are already required by the `guardrails` extra: Prompt
Guard needs no dependency of its own.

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

from collections.abc import Callable
from pathlib import Path

import numpy as np

from harness_lab import config
from harness_lab.config import ModelFile
from harness_lab.guardrails.contract import Classification, Entity, NotInstalled
from harness_lab.messages import Message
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
# (`[[guardrails.models]]`, checked 2026-10-16), read through `config.guardrail_model`.
THRESHOLD = 0.5
MALICIOUS_LABEL = 1  # config.json: id2label.1 == "MALICIOUS"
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


def declared() -> config.GuardrailModel:
    """The injection classifier of `[[guardrails.models]]`; `NotInstalled` (with the reason
    the section gave) when there is none, so a turn reports `not_installed`, never crashes."""
    cfg = config.load_config()
    model = cfg.guardrail_model("injection")
    if model is None:
        errors = cfg.guardrail_models[1]
        raise NotInstalled(str(errors[0] if errors else Message("config.guardrail_models.absent")))
    return model


def check_licence(token: str, *, transport=None, probe: str | None = None) -> None:
    """A HEAD on a small file of Meta's gated repo (no weights fetched): 401/403 means the
    licence is not accepted (or the token is wrong). `probe`: its url, the toml's
    `gated_probe` by default. Raises `DownloadError`."""
    url = probe or declared().gated_probe or ""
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
        raise ValueError("Prompt Guard: non-finite logits")
    exp = np.exp(logits - logits.max())
    return float(exp[MALICIOUS_LABEL] / exp.sum())


class PromptGuardGuardrail:
    """Lazy, like `ToxicityGuardrail`: nothing loaded, no token read, before `classify` or an
    explicit `ensure_loaded` (the brick's « Installer », story 13)."""

    def __init__(self) -> None:
        self._session = None
        self._tokenizer = None

    @property
    def loaded(self) -> bool:
        return self._session is not None

    @staticmethod
    def is_installed() -> bool:
        """Its files on disk and a token saved: ready to load, without loading (the card
        after a restart or after the brick freed its RAM)."""
        model = config.load_config().guardrail_model("injection")
        return (
            model is not None
            and config.hf_token() is not None
            and not missing_files(model.files, _dest())
        )

    def ensure_loaded(
        self,
        on_progress: Callable[[int, int], None] | None = None,
        cancel: CancelToken | None = None,
    ) -> None:
        """The explicit load (the brick's « Installer »): downloads the missing files,
        Meta's licence checked first."""
        self._load(on_progress, cancel, download=True)

    def _load(
        self,
        on_progress: Callable[[int, int], None] | None = None,
        cancel: CancelToken | None = None,
        *,
        download: bool,
    ) -> None:
        if self.loaded:
            return
        token = config.hf_token()
        if token is None:
            raise NotInstalled(str(Message("guardrails.injection.no_token")))
        model = declared()
        dest = _dest()
        missing = missing_files(model.files, dest)
        if missing and not download:
            # J2 review: no silent download at a turn, token saved or not (like toxicity):
            # « Installer » or the `guardrail:<id>` target is the learner's choice.
            raise NotInstalled(str(Message("guardrails.injection.not_installed")))
        import onnxruntime as ort
        from tokenizers import Tokenizer

        if missing:
            check_licence(token.get_secret_value(), probe=model.gated_probe)
            headers = {"Authorization": f"Bearer {token.get_secret_value()}"}
            download_files(
                model.files,
                dest,
                cancel or CancelToken(),
                on_progress or (lambda done, total: None),
                headers=headers,
            )
        folder = dest / "guardrails" / "injection"
        self._tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self._tokenizer.enable_truncation(max_length=_WINDOW, stride=_STRIDE)
        self._tokenizer.no_padding()
        self._session = ort.InferenceSession(
            str(folder / "model.quant.onnx"), providers=["CPUExecutionProvider"]
        )

    def classify(self, text: str) -> Classification:
        self._load(download=False)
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
        self._load(download=False)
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


__all__ = ["PromptGuardGuardrail", "DownloadError"]
