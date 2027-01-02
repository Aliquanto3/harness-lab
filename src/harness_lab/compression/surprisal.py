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
import time
from collections.abc import Callable, Sequence
from typing import Protocol

from harness_lab.compression.port import Compressed
from harness_lab.messages import KeyedError, Message

WINDOW = 192  # tokens read at once
KEEP_RATIO = 0.7  # share of the tokens kept (J13: 0.5 was too hard, numbers and names went)
# J13 bench: 10 s for 2,000 characters on a CPU; past this bound between two windows, the text
# is left as it was with its reason (a stop asked by the learner is checked there too).
MAX_SECONDS = 120.0
# A word (a run without spaces) with a digit (`CMD-4471`, `4h30`) or an acronym in capitals:
# kept whole, whatever its surprise. Each run is read once (linear, no backtracking).
_WORD = re.compile(rb"\S+")
_DIGIT = re.compile(rb"\d")
_ACRONYM = re.compile(rb"\b[A-Z]{2,}\b")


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


def protected_spans(joined: bytes) -> list[tuple[int, int]]:
    """The byte spans kept whole, in order: each word with a digit, each acronym elsewhere."""
    spans: list[tuple[int, int]] = []
    for word in _WORD.finditer(joined):
        if _DIGIT.search(joined, word.start(), word.end()):
            spans.append(word.span())
        else:
            spans.extend(m.span() for m in _ACRONYM.finditer(joined, word.start(), word.end()))
    return spans


def protected_tokens(pieces: Sequence[bytes]) -> list[bool]:
    """Which tokens belong to a word carrying a digit or to an acronym in capitals, found on
    the bytes the tokens spell together (a word cut in several tokens is kept in full). The
    tokens and the spans are both in order: one sweep of each."""
    marks = [False] * len(pieces)
    spans = protected_spans(b"".join(pieces))
    k, start = 0, 0
    for i, piece in enumerate(pieces):
        end = start + len(piece)
        while k < len(spans) and spans[k][1] <= start:
            k += 1  # spans ended before this token: never met again
        marks[i] = k < len(spans) and spans[k][0] < end and start < spans[k][1]
        start = end
    return marks


class SurprisalCompressor:
    """`Compressor` of the « surprise » variant. `engine` is read at each text (the session
    hands its current engine): a model swapped meanwhile is the new one, and one that cannot
    read probabilities (a server, a cloud model) fails the text with its reason."""

    def __init__(
        self,
        engine: Callable[[], object | None],
        label_text: str,
        *,
        unavailable: Callable[[], Message | None] | None = None,
        ratio: float = KEEP_RATIO,
        stopped: Callable[[], bool] = lambda: False,
        max_seconds: float = MAX_SECONDS,
    ) -> None:
        self._engine = engine
        self._unavailable = unavailable
        self._ratio = ratio
        self._stopped = stopped
        self._max_seconds = max_seconds
        self.label_text = label_text

    @property
    def uses_engine(self) -> bool:
        """The session lends the context's engine (its state saved and restored) only when
        this variant will read with it: a model that cannot touches nothing."""
        why = self._unavailable() if self._unavailable is not None else None
        return why is None and hasattr(self._engine(), "window_surprisals")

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
        started = time.monotonic()
        for chunk in windows(ids):
            if self._stopped():
                return Compressed(text, ())  # a stop: the text goes on as it was
            if time.monotonic() - started > self._max_seconds:
                raise KeyedError("compression.variants.too_slow", seconds=round(self._max_seconds))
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
