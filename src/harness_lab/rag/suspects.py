"""Q5: the passages of « Mes documents » an injection classifier judges suspect, by position.

A passage is a span of the document's text, cut as the shipped chain cuts it (paragraphs, a
long one at a sentence's end). Only its positions are kept, never its words. Excluding them
takes the spans out of the text before any chunking, so every chain and every index reads the
text without them.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from harness_lab.rag.corpus import _SENTENCE_END

Span = tuple[int, int]

_PARAGRAPH = re.compile(r"(?:[^\n]|\n(?![ \t\r]*\n))+")  # up to a blank line
_SPACE = re.compile(r"\s+")


def passages(text: str, max_chars: int) -> list[Span]:
    """The passages of `text`, in order: paragraphs merged while they fit in `max_chars`, a
    longer one cut at a sentence's end, else at the limit."""
    pieces: list[Span] = []
    for match in _PARAGRAPH.finditer(text):
        start, end = _trimmed(text, match.start(), match.end())
        while end - start > max_chars:
            ends = [m.end() for m in _SENTENCE_END.finditer(text[start : start + max_chars + 1])]
            cut = start + (ends[-1] if ends else max_chars)
            pieces.append(_trimmed(text, start, cut))
            start, end = _trimmed(text, cut, end)
        pieces.append((start, end))
    merged: list[Span] = []
    for start, end in pieces:
        if start >= end:
            continue
        if merged and end - merged[-1][0] <= max_chars:
            merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))
    return merged


def _trimmed(text: str, start: int, end: int) -> Span:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def without(text: str, spans: Sequence[Span]) -> str:
    """`text` with the spans taken out, a blank line in place of each; empty when nothing but
    blanks is left."""
    kept, at = [], 0
    for start, end in sorted(spans):
        kept.append(text[at:start])
        at = max(at, end)
    kept.append(text[at:])
    return "\n\n".join(k.strip() for k in kept if k.strip())


def _packed(text: str) -> str:
    return _SPACE.sub("", text)


class Marks:
    """The suspect passages of one document, to tell which excerpts of any chunking hold a
    part of one. Blanks are ignored: a chunking may join sentences its own way."""

    def __init__(self, text: str, spans: Sequence[Span]) -> None:
        self._text = _packed(text)
        self._spans = [
            (len(_packed(text[:start])), len(_packed(text[:end]))) for start, end in spans
        ]

    def touches(self, excerpt: str) -> bool:
        piece = _packed(excerpt)
        at = self._text.find(piece) if piece and self._spans else -1
        while at >= 0:
            if any(at < end and start < at + len(piece) for start, end in self._spans):
                return True
            at = self._text.find(piece, at + 1)
        return False
