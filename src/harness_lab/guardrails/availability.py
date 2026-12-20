"""Why the `guardrails` brick cannot be used (CAP-5), the same shape as
`compression.headroom_adapter.missing_fr`: an optional dependency, checked once."""

from __future__ import annotations

from importlib.util import find_spec

from harness_lab import extras
from harness_lab.messages import Message

INSTALL_COMMAND = extras.install_command("guardrails")  # B5b: the « Installer » runs it too


def missing_fr() -> str | Message | None:
    """`None` once `onnxruntime`, `tokenizers`, `presidio_analyzer`/`presidio_anonymizer`,
    `spacy` and its `fr_core_news_sm` wheel are all importable; the brick reports "non
    installés" with the command otherwise. The toxicity model is downloaded and every model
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
    return Message("guardrails.missing", command=INSTALL_COMMAND)
