"""S9: the recorded measures of the « Transformation » step (`content/llm_transformation.json`,
written by `scripts/record_llm_transformation.py`), completed with what the page draws from them
(AD-1: the page lays the figures out, it computes none).

Everything here is pure: no engine, no model, no network.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import Any

from harness_lab import config


def look(attention: Sequence[float], country: Sequence[int]) -> dict[str, Any]:
    """What the last token takes from each word before it, for one layer: `arcs` as
    `[token, share]` pairs and `main`, the token it takes the most from.

    The first token is left out of the drawing and of the shares (in the decisive layer of each
    sentence, it receives most of the look); the last token's look at itself counts in the total,
    without an arc. A country cut into several tokens is one arc, on its last token."""
    total = sum(attention[1:])
    if total <= 0:
        raise ValueError("attention: nothing but the first token")
    arcs = []
    for index in range(1, len(attention) - 1):
        if index in country[:-1]:
            continue
        weight = sum(attention[i] for i in country) if index in country else attention[index]
        arcs.append([index, round(weight / total, 4)])
    return {"arcs": arcs, "main": max(arcs, key=lambda arc: arc[1])[0]}


def phases(phrase: dict[str, Any], city_words: Sequence[str]) -> list[dict[str, Any]]:
    """The layers in four spans, `{key, first, last}`, counted from 1: `start`, `words` (a word
    for « ville » among the five read), `cities` (cities arrive), `answer` (the country counts).
    A span without any layer is left out."""
    cities, decisive = phrase["key_layers"]["cities"], phrase["key_layers"]["decisive"]
    words = next(
        (
            number
            for number, layer in enumerate(phrase["layers"], start=1)
            if any(word in city_words for word, _ in layer["after_compute"])
        ),
        cities,
    )
    starts = [("start", 1), ("words", min(words, cities)), ("cities", cities)]
    starts.append(("answer", decisive))
    ends = [first - 1 for _, first in starts[1:]] + [len(phrase["layers"])]
    return [
        {"key": key, "first": first, "last": last}
        for (key, first), last in zip(starts, ends, strict=True)
        if first <= last
    ]


def complete(document: dict[str, Any]) -> dict[str, Any]:
    """The recorded document, with each phrase's `phases` and each layer's `look`."""
    result = copy.deepcopy(document)
    for phrase in result["phrases"]:
        phrase["phases"] = phases(phrase, result["film_groups"]["city"])
        for layer in phrase["layers"]:
            layer["look"] = look(layer["attention"], phrase["country_tokens"])
    return result


@cache
def _read(path: str, mtime_ns: int) -> dict[str, Any]:
    return complete(json.loads(Path(path).read_text(encoding="utf-8")))


def load_transformation() -> dict[str, Any]:
    """The measures the page shows, read again once the file changed. The same file in every
    language: it holds no text of the interface. Raises on an absent or invalid file."""
    path = config.content_dir() / "llm_transformation.json"
    return _read(str(path), path.stat().st_mtime_ns)
