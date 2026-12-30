"""B4: technical accuracy of the texts, in the three languages (read from the files)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from test_docs_links import ROOT, _anchors

from harness_lab import glossary, guide_search

CONTENT = Path(__file__).resolve().parent.parent / "content"
LANGS = {"fr": CONTENT, "en": CONTENT / "i18n" / "en", "de": CONTENT / "i18n" / "de"}


def _text(lang: str, name: str) -> str:
    return (LANGS[lang] / name).read_text(encoding="utf-8")


def _flat(lang: str, name: str) -> str:
    return " ".join(_text(lang, name).split())


def test_german_overlays_do_not_keep_the_french_guardrail_word() -> None:
    """« Garde-fous » translated, and one German word for the brick everywhere."""
    for path in (LANGS["de"]).rglob("*.yaml"):
        # A link's anchor is that of the French page: only what is shown counts.
        text = glossary.DOC_CITATION.sub(r"\2", path.read_text(encoding="utf-8")).lower()
        assert "garde-fou" not in text, path
        assert "schutzmechanism" not in text, path
    assert "label_text: Leitplanken" in _text("de", "bricks/guardrails.yaml")
    for name in ("ui.yaml", "messages.yaml"):
        assert "leitplanke" in _text("de", name).lower()


@pytest.mark.parametrize(
    ("lang", "theory", "shown"),
    [
        ("fr", "Elle va de −1 à 1 en théorie", "affiche donc un score de 0 à 1"),
        ("en", "In theory it ranges from −1 to 1", "it shows a score from 0 to 1"),
        ("de", "Theoretisch reicht sie von −1 bis 1", "zeigt daher einen Score von 0 bis 1"),
    ],
)
def test_cosine_range_theory_and_clamped_score(lang: str, theory: str, shown: str) -> None:
    """The cosine goes from −1 to 1, the workshop clamps it to [0, 1] (`score_of`)."""
    text = _flat(lang, "bricks/rag.yaml")
    assert theory in text
    assert shown in text


def test_clamped_score_matches_the_text() -> None:
    from harness_lab.rag.retriever import score_of

    assert score_of(2.0) == 0.0  # opposite vectors: cosine −1, shown 0
    assert score_of(0.0) == 1.0


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_cursor_is_not_cited_in_the_rag_brick(lang: str) -> None:
    """Not among the « grep » harnesses, and no unread source attesting it either."""
    assert "cursor" not in _text(lang, "bricks/rag.yaml").lower()


@pytest.mark.parametrize(
    ("lang", "word"), [("fr", "quatre serveurs"), ("en", "four servers"), ("de", "vier server")]
)
def test_mcp_lab_counts_four_servers_with_github_not_public(lang: str, word: str) -> None:
    text = _flat(lang, "mcp_lab.yaml")
    assert word in text.lower()
    assert "GitHub" in text


@pytest.mark.parametrize(
    ("name", "urls"),
    [("rag_lab.yaml", ["https://arxiv.org/abs/2401.18059", "https://arxiv.org/abs/2401.15884"])],
)
@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_external_facts_cite_their_source(lang: str, name: str, urls: list[str]) -> None:
    text = _text(lang, name)
    for url in urls:
        assert url in text


# S18: the three longest brick details, shortened.
SHORT_BRICKS = ("hooks", "guardrails", "compression")


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_reasoning_brick_quotes_the_status_the_page_shows(lang: str) -> None:
    status = yaml.safe_load(_text(lang, "ui.yaml"))["main"]["bricks"]["status"]["imposed"]
    assert status in _text(lang, "bricks/reasoning.yaml")


def _explanation(lang: str, brick: str) -> list:
    return yaml.safe_load(_text(lang, f"bricks/{brick}.yaml"))["explanation_text"]


def _blocks(blocks: list) -> list:
    """The paragraphs and the lists, those of the titled sections (T4) included."""
    return [x for b in blocks for x in (b["blocks"] if isinstance(b, dict) else [b])]


def _words(blocks: list) -> int:
    """The words as the page shows them, titles aside: a citation counts for its displayed text,
    or for its term without one, a lone punctuation mark (bold's `**` too) for nothing."""
    text = " ".join(t for b in _blocks(blocks) for t in (b if isinstance(b, list) else [b]))
    text = guide_search.render_citations(text, glossary.load_terms("fr"))
    return sum(1 for word in text.split() if any(c.isalnum() for c in word))


def test_a_citation_counts_for_the_words_it_shows() -> None:
    assert _words(["Voir [[g:call_ceiling]] !"]) == 3  # « Plafond d'appels »
    assert _words(["Voir [[g:call_ceiling|le plafond]].", ["[[doc:guide.md#x|la page]]"]]) == 5


@pytest.mark.parametrize("brick", SHORT_BRICKS)
def test_the_french_explanation_holds_in_90_words(brick: str) -> None:
    assert 0 < _words(_explanation("fr", brick)) <= 90


@pytest.mark.parametrize("brick", SHORT_BRICKS)
@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_explanation_is_a_sentence_three_points_a_try_and_a_doc_link(
    lang: str, brick: str
) -> None:
    sections = _explanation(lang, brick)
    blocks = _blocks(sections)
    (first,) = sections[0]["blocks"]
    assert isinstance(first, str) and first.endswith(".")
    (points,) = (b for b in blocks if isinstance(b, list))
    assert len(points) <= 3
    prefix = {"fr": "À essayer", "en": "Try it", "de": "Ausprobieren"}[lang]
    assert len([b for b in blocks if isinstance(b, str) and b.startswith(prefix)]) == 1
    assert [s.get("fold", False) for s in sections] == [False] * (len(sections) - 1) + [True]
    (link,) = sections[-1]["blocks"]
    match = glossary.DOC_CITATION.fullmatch(link)
    assert match and "github.com" in match.group(2)
    page, anchor = match.group(1).split("#")
    assert anchor in _anchors(ROOT / "docs" / page), match.group(1)


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_licence_and_what_leaves_stay_on_screen(lang: str) -> None:
    guardrails = str(_explanation(lang, "guardrails"))
    assert "Llama" in guardrails and "Prompt Guard 2" in guardrails
    download = {
        "fr": "téléchargé depuis Hugging Face avec votre jeton",
        "en": "downloaded from Hugging Face with your token",
        "de": "mit Ihrem Token von Hugging Face heruntergeladen",
    }
    assert download[lang] in guardrails
    approval = {
        "fr": "envoyée seulement avec votre accord",
        "en": "sent only if you allow it",
        "de": "nur mit Ihrer Zustimmung gesendet",
    }
    assert approval[lang] in str(_explanation(lang, "hooks"))
    leaves = {"fr": "ne quitte le poste", "en": "leaves the workstation", "de": "Arbeitsplatz"}
    assert leaves[lang] in str(_explanation(lang, "compression"))


def test_a_doc_link_is_no_passage_of_the_question_box() -> None:
    passages = [p.text for p in guide_search.brick_passages("fr")]
    assert passages and not any("[[doc:" in p or "github.com" in p for p in passages)


def test_glossary_js_uses_the_same_doc_link_pattern() -> None:
    script = (ROOT / "src/harness_lab/web/static/glossary.js").read_text(encoding="utf-8")
    assert glossary.DOC_CITATION.pattern in script
