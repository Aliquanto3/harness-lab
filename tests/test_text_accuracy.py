"""B4: technical accuracy of the texts, in the three languages (read from the files)."""

from __future__ import annotations

from pathlib import Path

import pytest

CONTENT = Path(__file__).resolve().parent.parent / "content"
LANGS = {"fr": CONTENT, "en": CONTENT / "i18n" / "en", "de": CONTENT / "i18n" / "de"}


def _text(lang: str, name: str) -> str:
    return (LANGS[lang] / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["ui.yaml", "messages.yaml"])
def test_german_overlays_do_not_keep_the_french_guardrail_word(name: str) -> None:
    text = _text("de", name).lower()
    assert "garde-fou" not in text
    assert "leitplanke" in text


@pytest.mark.parametrize(
    ("lang", "old", "new"),
    [
        ("fr", "Le score va de 0 à 1", "Le score va de −1 à 1"),
        ("en", "ranges from 0 to 1", "ranges from −1 to 1"),
        ("de", "reicht von 0 bis 1", "reicht von −1 bis 1"),
    ],
)
def test_cosine_range_is_minus_one_to_one(lang: str, old: str, new: str) -> None:
    text = " ".join(_text(lang, "bricks/rag.yaml").split())
    assert old not in text
    assert new in text


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_cursor_is_not_listed_among_grep_tools(lang: str) -> None:
    lines = _text(lang, "bricks/rag.yaml").splitlines()
    assert not [line for line in lines if "Cursor" in line and not line.startswith("#")]


@pytest.mark.parametrize(
    ("lang", "word"), [("fr", "quatre serveurs"), ("en", "four servers"), ("de", "vier server")]
)
def test_mcp_lab_counts_four_servers(lang: str, word: str) -> None:
    assert word in " ".join(_text(lang, "mcp_lab.yaml").split()).lower()
