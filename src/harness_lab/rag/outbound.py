"""What may leave the workstation towards a cloud embedding (J9, AD-40 §5).

`may_leave` is the only place that decides, for each excerpt, before anything is batched.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal

from harness_lab.rag.corpus import Chunk, RagContent


def may_leave(
    origin: Literal["corpus", "learner"] | None, audience: str | None, provider_id: str
) -> bool:
    """An excerpt of the shipped corpus leaves only when its document's audience is exactly
    `all`: any other value, today's or a later one, is restricted. A learner's document has no
    audience and no permission for a provider yet (Q3): it stays, as does any text whose origin
    is unknown."""
    return origin == "corpus" and audience == "all"


def sendable(
    content: RagContent, chunks: Sequence[Chunk], provider_id: str
) -> tuple[list[Chunk], int]:
    """The corpus excerpts that may go to `provider_id`, and how many documents are left out."""
    audience = {document.id: document.audience for document in content.documents}
    kept = [
        c
        for c in chunks
        if may_leave(
            "corpus" if c.doc_id in audience else None, audience.get(c.doc_id), provider_id
        )
    ]
    return kept, len({c.doc_id for c in chunks} - {c.doc_id for c in kept})


def indexed(content: RagContent, chunks: Sequence[Chunk], model: Any) -> tuple[list[Chunk], int]:
    """The excerpts the index of `model` (a declaration or an embedder) holds: all of them for a
    local one, the `sendable` ones for a cloud one (`provider_id`)."""
    provider_id = getattr(model, "provider_id", None)
    return (list(chunks), 0) if provider_id is None else sendable(content, chunks, provider_id)
