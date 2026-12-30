"""F1 (R-02): the sentences which open the RAG workshop are three at most, the title is short,
French stays French. S26: they are the lead of « 0 Découvrir », the page's intro being gone."""

import re
from pathlib import Path

import pytest

from harness_lab.rag.lab import load_lab_content

# English technical terms that may only appear inside parentheses in the French text.
ENGLISH_TERMS = (
    "rag",
    "chunk",
    "chunks",
    "prompt",
    "build",
    "run",
    "vector",
    "vectors",
    "vector store",
    "embedding",
    "embeddings",
    "index",
    "store",
    "pipeline",
    "sandbox",
    "chunking",
    "reranker",
    "reranking",
    "workshop",
    "query",
    "retrieval",
    "augmented",
)


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def _outside_parentheses(text: str) -> str:
    return re.sub(r"\([^)]*\)", " ", text)


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_title_is_short_and_lead_has_three_sentences_at_most(lang):
    content = load_lab_content(lang)
    assert 0 < len(content.title_text) <= 40
    sentences = _sentences(content.discover.lead_text)
    assert len(sentences) == 3, sentences


def test_french_lead_has_no_english_term_outside_parentheses():
    lead = load_lab_content("fr").discover.lead_text
    words = re.findall(r"[a-zà-ÿ]+", _outside_parentheses(lead).lower())
    assert not [w for w in words if w in ENGLISH_TERMS]
    assert "vector store" not in _outside_parentheses(lead).lower()
    # The acronym is introduced after its French equivalent, once.
    assert "génération augmentée par la recherche (RAG)" in lead


def test_html_fallback_h1_matches_title_text():
    html = Path("src/harness_lab/web/static/rag.html").read_text(encoding="utf-8")
    match = re.search(r'<h1 id="rag-title">(.*?)</h1>', html)
    assert match
    assert match.group(1).replace("&#39;", "'") == load_lab_content("fr").title_text
