"""J14 (lot J, AM-12b): the « surprise » compressor. The SLM already loaded in the process
reads the text without generating, and the most predictable tokens (the least surprising) are
dropped until `KEEP_RATIO` of them stay. No second model is loaded (the J13 bench loaded one;
the product borrows the engine the conversation already holds).

The pure functions (`keep_mask`, `windows`, `log_softmax_at`) are the bench's
(`tools/bench/compression_variants.py` imports them from here: one copy). J13 found that at
half the tokens the digits and identifiers go first (Qwen cuts numbers into single digits,
very predictable): the words that carry a digit, and the acronyms in capitals, are kept whole.

The text is read by windows of `WINDOW` tokens, each its own small evaluation, never
`logits_all` over the whole context: the logits stay at `WINDOW` rows of the vocabulary.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Sequence
from typing import Protocol

from harness_lab.compression.port import Compressed
from harness_lab.messages import KeyedError, Message

WINDOW = 192  # tokens read at once
KEEP_RATIO = 0.7  # share of the tokens kept (J13: 0.5 was too hard, numbers and names went)
# A word with a digit (`CMD-4471`, `4h30`, `06 07`'s digits alone are tokens of such a word's
# own) or an acronym in capitals: kept whole, whatever its surprise.
_PROTECTED = re.compile(rb"\S*\d\S*|\b[A-Z]{2,}\b")


class SurprisalEngine(Protocol):
    """What the compressor asks of the engine: the in-process `LlamaCppEngine`'s."""

    def tokenize(self, text: str) -> list[int]: ...

    def token_pieces(self, ids: Sequence[int]) -> list[bytes]: ...

    def window_surprisals(self, ids: Sequence[int]) -> list[float]:
        """`-log p(token | the window's previous tokens)` of each token; the first has no
        past: `inf`."""
        ...


def log_softmax_at(logits: list[float], index: int) -> float:
    top = max(logits)
    total = math.log(sum(math.exp(v - top) for v in logits))
    return logits[index] - top - total


def keep_mask(
    surprisals: list[float], ratio: float, protected: Sequence[bool] | None = None
) -> list[bool]:
    """Keep the `ratio` most surprising tokens (at least one), plus every `protected` one;
    ties go to the earlier token so the result is deterministic. `inf` (a window's first
    token) is always kept."""
    n = len(surprisals)
    if n == 0:
        return []
    count = max(1, min(n, round(n * ratio)))
    must = {i for i in range(n) if protected is not None and protected[i]}
    order = sorted(range(n), key=lambda i: (-surprisals[i], i))
    chosen = set(order[:count]) | must
    return [i in chosen for i in range(n)]


def windows(ids: list[int], size: int = WINDOW) -> list[list[int]]:
    return [ids[i : i + size] for i in range(0, len(ids), size)]


def protected_tokens(pieces: Sequence[bytes]) -> list[bool]:
    """Which tokens belong to a word carrying a digit or to an acronym in capitals, found on
    the bytes the tokens spell together (a word cut in several tokens is kept in full)."""
    marks = [False] * len(pieces)
    joined = b"".join(pieces)
    spans = [m.span() for m in _PROTECTED.finditer(joined)]
    if not spans:
        return marks
    start = 0
    for i, piece in enumerate(pieces):
        end = start + len(piece)
        marks[i] = any(s < end and start < e for s, e in spans)
        start = end
    return marks


class SurprisalCompressor:
    """`Compressor` of the « surprise » variant. `engine` is read at each text (the session
    hands its current engine): a model swapped meanwhile is the new one, and one that cannot
    read probabilities (a server, a cloud model) fails the text with its reason."""

    uses_engine = True  # the session lends the context's engine: its state saved and restored

    def __init__(
        self,
        engine: Callable[[], object | None],
        label_text: str,
        *,
        unavailable: Callable[[], Message | None] | None = None,
        ratio: float = KEEP_RATIO,
    ) -> None:
        self._engine = engine
        self._unavailable = unavailable
        self._ratio = ratio
        self.label_text = label_text

    def compress(self, text: str) -> Compressed:
        why = self._unavailable() if self._unavailable is not None else None
        engine = self._engine()
        if why is not None or engine is None or not hasattr(engine, "window_surprisals"):
            if why is not None:
                raise KeyedError(why)
            raise KeyedError("compression.variants.no_probabilities")
        ids = engine.tokenize(text)
        if len(ids) < 2:
            return Compressed(text, ())
        pieces = engine.token_pieces(ids)
        protected = protected_tokens(pieces)
        kept: list[bytes] = []
        offset = 0
        for chunk in windows(ids):
            size = len(chunk)
            sur = engine.window_surprisals(chunk)
            if len(sur) != size:
                raise KeyedError("compression.variants.bad_probabilities", got=len(sur), size=size)
            mask = keep_mask(sur, self._ratio, protected[offset : offset + size])
            kept.extend(p for p, m in zip(pieces[offset : offset + size], mask, strict=True) if m)
            offset += size
        return Compressed(b"".join(kept).decode("utf-8", errors="replace"), ("surprisal",))

    def close(self) -> None:
        return None
