"""Why the `guardrails` brick cannot be used (CAP-5), the same shape as
`compression.headroom_adapter.missing_fr`: an optional dependency, checked once."""

from __future__ import annotations

from importlib.util import find_spec

from harness_lab import config
from harness_lab.config import GuardrailModel
from harness_lab.messages import Message
from harness_lab.models.download import missing_files


def missing_fr() -> str | Message | None:
    """`None` once `onnxruntime`, `tokenizers`, `presidio_analyzer`/`presidio_anonymizer`,
    `spacy` and its `fr_core_news_sm` wheel are all importable; the brick reports "non
    installés" otherwise, naming the extra. The toxicity model is downloaded and every model
    loaded lazily, at its first use (story 4), never at this check."""
    missing = [
        name
        for name in (
            "onnxruntime",
            "tokenizers",
            "presidio_analyzer",
            "presidio_anonymizer",
            "spacy",
            "fr_core_news_sm",
        )
        if find_spec(name) is None
    ]
    if not missing:
        return None
    return Message("guardrails.missing", extra="guardrails")


def model_installed(model: GuardrailModel) -> bool:
    """S15: an injection model ready to load: its files at their size and, for a gated one,
    the token its licence asks for. Reads the disk only."""
    if missing_files(model.files, config.models_dir()):
        return False
    return not model.gated or config.hf_token() is not None
