"""T4: a brick's explanation in titled sections, bold and folded parts (« texte structuré »)."""

from __future__ import annotations

import pytest
from fake_engine import FakeEngine, booted_session
from pydantic import ValidationError

from harness_lab import config, glossary, guide_search
from harness_lab.bricks.contract import BrickContent, ExplanationSection, load_brick_content
from harness_lab.trace.catalog import BrickState
from harness_lab.trace.journal import get_journal

BRICKS = sorted(p.stem for p in (config.content_dir() / "bricks").glob("*.yaml"))
LANGS = config.LANGUAGES
# The titles, in their order: what a brick says nothing of is left out, never moved.
TITLES = {
    "fr": ["En bref", "Gain et coût", "Comment ça marche", "Limites"],
    "en": ["In brief", "Gain and cost", "How it works", "Limits"],
    "de": ["Kurz gesagt", "Nutzen und Kosten", "So funktioniert es", "Grenzen"],
}
MORE = {"fr": "Pour aller plus loin", "en": "Going further", "de": "Mehr dazu"}
MAX_WORDS = 150


@pytest.fixture(autouse=True)
def _fresh_content_caches():
    config.clear_content_caches()
    yield
    config.clear_content_caches()


def _content(blocks: list) -> dict:
    return {
        "label_text": "X",
        "summary_text": "x",
        "category_text": "x",
        "hosting_text": "Local",
        "explanation_text": blocks,
    }


def _strings(block) -> list[str]:
    if isinstance(block, str):
        return [block]
    items = block["blocks"] if isinstance(block, dict) else block
    title = [block["title_text"]] if isinstance(block, dict) else []
    return title + [s for item in items for s in _strings(item)]


def _words(texts: list[str], lang: str) -> int:
    text = guide_search.render_citations(" ".join(texts), glossary.load_terms(lang))
    return sum(any(c.isalnum() for c in word) for word in text.split())


def _cards(lang: str) -> dict[str, dict]:
    mark = get_journal().last_seq()
    session = booted_session(FakeEngine(), values={"language": lang})
    events = [e for e in get_journal().events_since(mark) if e.kind == "bricks_changed"]
    session.close()
    return {b["id"]: b for b in events[-1].payload["bricks"]}


def test_there_are_twelve_bricks():
    assert len(BRICKS) == 12


@pytest.mark.parametrize("lang", LANGS)
def test_what_shows_without_unfolding_holds_in_150_words(lang):
    """As the drawer shows it: the titles, the texts and what leaves the workstation, with the
    network tools and the public servers really declared in place of `{tools}` and `{servers}`."""
    cards = _cards(lang)
    assert sorted(cards) == BRICKS
    assert "Microsoft Learn" in cards["mcp"]["outbound_text"]
    assert "Microsoft Learn" in cards["tools"]["outbound_text"]
    counts = {}
    for brick, card in cards.items():
        visible = [s for b in card["explanation_text"] if not b["fold"] for s in _strings(b)]
        counts[brick] = _words([*visible, card["outbound_text"] or ""], lang)
        assert not any("{" in s for b in card["explanation_text"] for s in _strings(b)), brick
    assert {b: n for b, n in counts.items() if not 0 < n <= MAX_WORDS} == {}


@pytest.mark.parametrize("brick", BRICKS)
@pytest.mark.parametrize("lang", LANGS)
def test_the_sections_are_titled_and_in_the_same_order_everywhere(lang, brick):
    sections = load_brick_content(brick, lang).explanation_text
    assert all(isinstance(s, ExplanationSection) for s in sections)
    shown = [s.title_text for s in sections if not s.fold]
    assert shown == [t for t in TITLES[lang] if t in shown]
    assert shown[0] == TITLES[lang][0] and TITLES[lang][2] in shown
    folds = [s.fold for s in sections]
    assert folds == sorted(folds)  # the folded ones last
    more = [s.title_text for s in sections if s.fold]
    assert all(t == MORE[lang] or t.startswith(MORE[lang]) and ":" in t for t in more)
    assert len(set(more)) == len(more)
    french = load_brick_content(brick, "fr").explanation_text
    assert [TITLES["fr"].index(s.title_text) for s in french if not s.fold] == [
        TITLES[lang].index(t) for t in shown
    ]


@pytest.mark.parametrize("brick", BRICKS)
@pytest.mark.parametrize("lang", LANGS)
def test_every_bold_mark_is_closed(lang, brick):
    for block in load_brick_content(brick, lang).model_dump()["explanation_text"]:
        for text in _strings(block):
            assert "**" not in guide_search.BOLD.sub(r"\1", text), text


def test_the_old_format_is_loaded_and_sent_unchanged():
    blocks = ["Un paragraphe, <b>tel quel</b>.", ["puce 1", "puce 2"], "Un ** seul."]
    content = BrickContent(**_content(blocks))
    assert content.explanation_text == blocks
    session = booted_session(FakeEngine())
    assert session._explanation(content) == blocks
    session.close()


def test_a_section_is_filled_like_a_paragraph():
    blocks = [{"title_text": "Titre", "blocks": ["Garde {keep}.", ["{keep}"]], "fold": True}]
    session = booted_session(FakeEngine(), values={"rag": {"top_k": 7}})
    keep = str(session.cfg.rag_top_k)
    sent = session._explanation(BrickContent(**_content([*blocks, "Et {keep}."])))
    session.close()
    assert sent == [
        {"title_text": "Titre", "blocks": [f"Garde {keep}.", [keep]], "fold": True},
        f"Et {keep}.",
    ]


@pytest.mark.parametrize(
    "section",
    [
        {"blocks": ["x"]},
        {"title_text": "", "blocks": ["x"]},
        {"title_text": " ", "blocks": ["x"]},
        {"title_text": "T", "blocks": []},
        {"title_text": "T", "blocks": ["x"], "folded": True},
        {"title_text": "T", "blocks": [{"title_text": "U", "blocks": ["x"]}]},
    ],
    ids=["no title", "empty title", "blank title", "no block", "unknown key", "nested"],
)
def test_a_malformed_section_is_refused(section):
    with pytest.raises(ValidationError):
        BrickContent(**_content([section]))


def test_a_section_is_not_folded_by_default():
    (section,) = BrickContent(**_content([{"title_text": "T", "blocks": ["x"]}])).explanation_text
    assert section == ExplanationSection(title_text="T", blocks=["x"], fold=False)


def test_the_trace_reads_both_formats():
    """A journal of before T4 keeps its paragraphs and lists; a section keeps its three keys."""
    field = BrickState.model_fields["explanation_text"]
    from pydantic import TypeAdapter

    adapter = TypeAdapter(field.annotation)
    old = ["p", ["a", "b"]]
    new = [{"title_text": "T", "blocks": old, "fold": True}]
    assert adapter.dump_python(adapter.validate_python(old)) == old
    assert adapter.dump_python(adapter.validate_python(new)) == new


@pytest.mark.parametrize(
    ("text", "plain"),
    [
        ("un **mot** et **deux mots**", "un mot et deux mots"),
        ("**[[g:x|lien]]**", "[[g:x|lien]]"),
        ("**a**", "a"),
        ("un ** seul", "un ** seul"),
        ("un **non fermé", "un **non fermé"),
        ("2 ** 3 ** 4", "2 ** 3 ** 4"),
    ],
)
def test_the_bold_pattern(text, plain):
    assert guide_search.BOLD.sub(r"\1", text) == plain


def test_the_page_uses_the_same_bold_pattern_and_never_innerhtml():
    static = config.repo_root() / "src" / "harness_lab" / "web" / "static"
    script = (static / "structured-text.js").read_text(encoding="utf-8")
    assert f"const BOLD = /{guide_search.BOLD.pattern}/g;" in script
    assert "innerHTML" not in script and "insertAdjacentHTML" not in script
