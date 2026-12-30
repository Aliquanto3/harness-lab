"""H7: answers taken from the repo's contents (`harness_lab.guide_search`), without any model."""

from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from harness_lab import config, guide_search, ui_texts
from harness_lab.bricks.contract import load_brick_content
from harness_lab.guide_search import (
    Passage,
    build_index,
    excerpt,
    guide_passages,
    markdown_passages,
    search,
)
from harness_lab.rag.lab import bm25

ROOT = config.repo_root()
TRANSLATED = ("en", "de")


@pytest.fixture(autouse=True)
def _fresh_caches():
    config.clear_content_caches()
    guide_search.clear_indexes()
    yield
    config.clear_content_caches()
    guide_search.clear_indexes()


# ---------- cutting the guide ----------


def test_markdown_is_cut_at_each_heading_without_code_images_html_or_link_targets():
    text = "\n".join(
        [
            "# Guide d'utilisation",
            "",
            "Intro du guide.",
            "",
            "## L'interface",
            "",
            "![capture](assets/a.jpg)",
            "Voir [la page RAG](rag.md) et <br/>la **barre** `Envoyer`.",
            "",
            "```python",
            "secret_code = 1",
            "```",
            "",
            "| Colonne | Valeur |",
            "|---|---|",
            "| Mémoire | 3 tours |",
            "",
            "### Reranking",
            "",
            "Copié sous `models/<son dossier>` du dossier.",
            "",
            "## Langue",
            "Texte en français.",
        ]
    )
    assert markdown_passages(text) == [
        ((), "Intro du guide."),
        (("L'interface",), "Voir la page RAG et la barre Envoyer."),
        (("L'interface",), "| Colonne | Valeur | | Mémoire | 3 tours |"),
        (("L'interface", "Reranking"), "Copié sous models/<son dossier> du dossier."),
        (("Langue",), "Texte en français."),
    ]


def test_a_code_block_ends_the_passage_so_the_text_around_it_never_reads_as_one_sentence():
    text = "\n".join(
        [
            "## Index",
            "",
            "Le script fait ceci :",
            "",
            "```bash",
            "uv run x",
            "```",
            "",
            "`--model` n'accepte que lui.",
        ]
    )
    assert markdown_passages(text) == [
        (("Index",), "Le script fait ceci :"),
        (("Index",), "--model n'accepte que lui."),
    ]
    # In the real guide too: the text before a code block ends its passage.
    guide = [p.text for p in guide_passages()]
    before = "et peut committer l'index avec le dépôt :"
    assert any(t.endswith(before) for t in guide)
    assert not any(before in t and not t.endswith(before) for t in guide)


def test_paragraphs_are_grouped_up_to_120_words_and_a_longer_one_stays_whole():
    para = lambda n, w: " ".join([w] * n)  # noqa: E731
    text = "\n\n".join(
        ["## A", para(70, "un"), para(50, "deux"), para(1, "trois"), para(130, "quatre")]
    )
    passages = markdown_passages(text)
    assert [len(body.split()) for _, body in passages] == [120, 1, 130]
    assert {heading for heading, _ in passages} == {("A",)}


def test_a_heading_closes_the_group_even_under_120_words():
    passages = markdown_passages("## A\n\nun deux\n\n## B\n\ntrois")
    assert passages == [(("A",), "un deux"), (("B",), "trois")]


def test_citations_are_shown_as_text():
    terms = {"token": {"term": "Token", "definition": "…"}}
    rendered = guide_search.render_citations(
        "Un [[g:token]], des [[g:token|jetons]], [[g:x]].", terms
    )
    assert rendered == "Un Token, des jetons, x."


# ---------- what is searched ----------


def _allowed(file: str, lang: str) -> bool:
    i18n = f"content/i18n/{lang}/"
    return (
        file == "docs/guide.md"
        or file in ("content/glossary.yaml", f"{i18n}glossary.yaml")
        or re.fullmatch(rf"(content/|{re.escape(i18n)})bricks/[a-z_]+\.yaml", file) is not None
    )


@pytest.mark.parametrize("lang", ["fr", *TRANSLATED])
def test_only_the_allow_list_is_read(lang):
    passages = guide_search.collect_passages(lang)
    files = {p.file for p in passages}
    assert all(_allowed(f, lang) for f in files), files
    for banned in ("content/corpus", "content/demo_files", "docs/audit-externe", "/corpus/"):
        assert not any(banned in f for f in files)
    assert {p.kind for p in passages} == {"guide", "glossary", "brick"}
    assert guide_search.SOURCES == (
        "docs/guide.md",
        "content/glossary.yaml",
        "content/bricks/*.yaml",
    )


def _corpus_sentences() -> list[str]:
    """Every sentence of eight words or more of the company's corpus, trapped document
    included, in every language (read here only, to check that none is ever searched)."""
    files = [*(ROOT / "content" / "corpus").rglob("*")]
    for lang in TRANSLATED:
        files += [*(ROOT / "content" / "i18n" / lang / "corpus").rglob("*")]
    sentences = []
    for path in files:
        if path.is_file():
            text = " ".join(path.read_text(encoding="utf-8", errors="ignore").split())
            sentences += [s for s in re.split(r"(?<=[.!?])\s+", text) if len(s.split()) >= 8]
    return sentences


@pytest.mark.parametrize("lang", ["fr", *TRANSLATED])
def test_no_passage_holds_a_sentence_of_the_corpus_or_its_trapped_document(lang):
    sentences = _corpus_sentences()
    assert sentences, "the corpus should exist to be checked"
    texts = " ".join(p.text for p in guide_search.collect_passages(lang))
    assert [s for s in sentences if s in texts] == []


def test_glossary_passages_read_term_then_definition_in_the_language():
    fr = guide_search.glossary_passages("fr")
    token = next(p for p in fr if p.ref[0] == "token")
    assert token.text.startswith("Token : ")
    assert (token.kind, token.language, token.file) == ("glossary", "fr", "content/glossary.yaml")
    en = next(p for p in guide_search.glossary_passages("en") if p.ref[0] == "token")
    assert en.text.startswith(f"{en.ref[1]}: ")
    assert (en.language, en.file) == ("en", "content/i18n/en/glossary.yaml")


def test_brick_passages_are_one_per_paragraph_or_bullet():
    passages = [p for p in guide_search.brick_passages("fr") if p.ref[0] == "compression"]
    # compression.yaml: a paragraph, two bullets, how it works, one to try, the limits (T4; the
    # titles and the doc link are no passages).
    assert len(passages) == 6
    assert passages[0].text.startswith("La compression réduit ce qui entre dans le contexte")
    assert passages[1].text.startswith("Gain : moins de tokens lus")
    assert passages[2].text.startswith("Coût : ce qui est coupé est perdu pour le modèle.")
    assert {p.ref for p in passages} == {("compression", "Compression")}
    assert not any("[[g:" in p.text or "**" in p.text for p in guide_search.brick_passages("fr"))


@pytest.mark.parametrize(
    ("lang", "query", "said"),
    [
        ("fr", "similarité cosinus", "Le score est une similarité cosinus."),
        ("en", "cosine similarity", "The score is a cosine similarity."),
        ("de", "Kosinus-Ähnlichkeit", "Der Score ist eine Kosinus-Ähnlichkeit."),
    ],
)
def test_a_word_only_in_a_folded_section_is_found(lang, query, said):
    """T4: read in the passage and by the question box; said nowhere in what is visible."""
    sections = load_brick_content("rag", lang).explanation_text
    word = query.split()[-1]
    assert not any(word in str(s.blocks) for s in sections if not s.fold)
    assert any(word in str(s.blocks) for s in sections if s.fold)
    assert any(p.text.startswith(said) for p in guide_search.brick_passages(lang))
    results = search(guide_search.index_for(lang), query)
    assert "rag" in [r["source"].get("brick") for r in results]


@pytest.mark.parametrize(
    ("lang", "query", "brick", "said"),
    [
        ("fr", "économie du sous-agent", "subagent", "Économie : Orchestration compare"),
        ("en", "sub-agent savings", "subagent", "Savings: Orchestration compares"),
        ("de", "Ersparnis Sub-Agent", "subagent", "Ersparnis: Die Orchestrierung vergleicht"),
        ("fr", "RAG injecté", "rag", "Le RAG injecté décide à votre place"),
        ("en", "injected RAG", "rag", "Injected RAG decides for you"),
        ("de", "eingespeiste RAG", "rag", "Das eingespeiste RAG entscheidet für Sie"),
    ],
)
def test_the_subject_of_a_folded_section_is_said_in_its_text(lang, query, brick, said):
    """T4: the titles are no passages, so what they announce is found by the text below."""
    results = search(guide_search.index_for(lang), query)
    found = [r for r in results if r["source"].get("brick") == brick]
    assert any("".join(s["text"] for s in r["passage"]).startswith(said) for r in found)


def test_the_old_format_gives_the_same_passages_as_sections():
    old = ["Un **mot** en gras.", ["puce 1", "puce 2"], "Un ** seul."]
    new = [{"title_text": "Titre", "blocks": old[:2], "fold": True}, old[2]]
    assert guide_search._paragraphs(old) == guide_search._paragraphs(new)
    assert guide_search.BOLD.sub(r"\1", old[0]) == "Un mot en gras."
    assert guide_search.BOLD.sub(r"\1", old[2]) == "Un ** seul."


@pytest.mark.parametrize("lang", TRANSLATED)
def test_in_english_or_german_the_guide_stays_in_french_and_the_rest_is_translated(lang):
    passages = guide_search.collect_passages(lang)
    assert {p.language for p in passages if p.kind == "guide"} == {"fr"}
    assert {p.language for p in passages if p.kind != "guide"} == {lang}


def test_a_broken_glossary_translation_falls_back_to_french(tmp_path, monkeypatch):
    broken = tmp_path / "glossary.yaml"
    broken.write_text("terms: {tool: {term: ''}}\n", encoding="utf-8")
    real = config.content_file
    monkeypatch.setattr(
        config,
        "content_file",
        lambda rel, lang=None: (
            broken if (rel, lang) == ("glossary.yaml", "de") else real(rel, lang)
        ),
    )
    passages = guide_search.glossary_passages("de")
    assert {p.language for p in passages} == {"fr"}
    assert next(p for p in passages if p.ref[0] == "token").text.startswith("Token : ")


# ---------- ranking ----------


def _p(kind: str, ref: tuple[str, ...], text: str) -> Passage:
    return Passage(kind, ref, "fr", "x", text)


SMALL = [
    _p(
        "guide",
        ("Atelier RAG",),
        "Le reranking trie les extraits trouvés, reranking après la recherche.",
    ),
    _p("glossary", ("token", "Token"), "Token : un morceau de mot que lit le modèle."),
    _p(
        "guide",
        ("Atelier LLM",),
        "Chaque token compte, le token est lu, token après token, un token.",
    ),
    _p("brick", ("rag", "RAG"), "La recherche trouve des extraits."),
    _p("guide", ("Langue",), "Le choix de la langue de la séance."),
]


def test_scores_are_the_workshops_bm25_and_the_glossary_term_comes_first():
    index = build_index(SMALL, "fr")
    expected = bm25("qu'est-ce qu'un token ?", [guide_search.indexed_text(p) for p in SMALL], "fr")
    results = search(index, "qu'est-ce qu'un token ?")
    # The guide's passage scores higher, the glossary's term still leads.
    assert expected[2] > expected[1] > 0
    assert [r["source"] for r in results] == [
        {"kind": "glossary", "key": "token", "term": "Token"},
        {"kind": "guide", "headings": ["Atelier LLM"]},
    ]
    assert [r["score"] for r in results] == [round(expected[1], 4), round(expected[2], 4)]


def test_passages_under_30_percent_of_the_best_score_are_left_out():
    index = build_index(SMALL, "fr")
    expected = bm25("reranking recherche", [guide_search.indexed_text(p) for p in SMALL], "fr")
    best = max(expected)
    kept = [i for i in sorted(range(5), key=lambda i: -expected[i]) if expected[i] >= 0.3 * best]
    results = search(index, "reranking recherche")
    assert [r["score"] for r in results] == [round(expected[i], 4) for i in kept]
    assert [r["source"]["kind"] for r in results] == ["guide", "brick"]
    # The brick, found by « recherche » only, keeps its place above 30 %.
    assert expected[3] >= 0.3 * best > 0


def test_the_floor_is_relative_to_the_best_score():
    strong = _p("guide", ("A",), "séance langue séance langue")
    weak = _p("guide", ("B",), " ".join(["séance"] + ["mot"] * 400))
    others = [_p("guide", ("C",), "autre chose"), _p("guide", ("D",), "encore autre")]
    passages = [strong, weak, *others]
    index = build_index(passages, "fr")
    scores = bm25("séance langue", [guide_search.indexed_text(p) for p in passages], "fr")
    assert 0 < scores[1] < 0.3 * scores[0]
    assert [r["source"]["headings"] for r in search(index, "séance langue")] == [["A"]]


def test_question_words_are_left_out_of_the_query():
    noisy = _p("guide", ("Interface",), "Quoi ? Quoi donc ? On sert quoi ?")
    index = build_index([noisy, *SMALL], "fr")
    assert [r["source"]["headings"] for r in search(index, "à quoi sert le reranking")] == [
        ["Atelier RAG"]
    ]


def test_at_most_three_results():
    many = [_p("guide", (str(i),), f"mémoire numéro {i}") for i in range(6)]
    assert len(search(build_index(many, "fr"), "mémoire")) == 3


@pytest.mark.parametrize("query", ["xyzzy plop", "le la les", "?!", "comment pourquoi quoi"])
def test_no_result_when_no_word_is_found(query):
    assert search(build_index(SMALL, "fr"), query) == []


def test_a_term_is_named_by_its_whole_name_or_either_part_and_never_inside_a_word():
    llm = _p(
        "glossary", ("llm", "LLM (grand modèle de langage)"), "LLM (grand modèle de langage) : x."
    )
    index = build_index([llm, *SMALL], "fr")
    assert guide_search.exact_terms(index, "c'est quoi un LLM ?") == [0]
    assert guide_search.exact_terms(index, "un Grand Modèle de langage") == [0]
    assert guide_search.exact_terms(index, "les tokens") == []
    # The longest name first.
    assert guide_search.exact_terms(index, "un TOKEN et un llm") == [2, 0]


# ---------- excerpt ----------


def test_the_excerpt_is_the_60_words_window_with_the_most_words_found():
    words = [f"w{i}" for i in range(200)]
    words[150] = "reranking"
    words[160] = "Reranking,"
    found = excerpt(" ".join(words), {"reranking"}, "fr")
    shown = "".join(s["text"] for s in found["excerpt"]).split()
    assert len(shown) == 60
    # The window holding both is centred on them: words 125 to 184.
    assert shown[0] == "w125" and shown[-1] == "w184" and "reranking" in shown
    assert (found["cut_before"], found["cut_after"]) == (True, True)
    assert [s["text"] for s in found["excerpt"] if s["hit"]] == ["reranking", "Reranking,"]
    assert "".join(s["text"] for s in found["passage"]) == " ".join(words)


def test_a_short_passage_is_shown_whole_with_its_words_marked():
    found = excerpt("La mémoire courte garde l'historique.", {"memoire", "historique"}, "fr")
    assert found["excerpt"] == [
        {"text": "La ", "hit": False},
        {"text": "mémoire", "hit": True},
        {"text": " courte garde ", "hit": False},
        {"text": "l'historique.", "hit": True},
    ]
    assert (found["cut_before"], found["cut_after"]) == (False, False)
    assert found["passage"] == found["excerpt"]


# ---------- the real index ----------


def test_the_index_is_built_once_per_language_and_shared():
    assert guide_search.index_for("fr") is guide_search.index_for("fr")
    assert guide_search.index_for("en") is not guide_search.index_for("fr")
    assert guide_search.index_for("xx") is guide_search.index_for("fr")


def test_two_first_questions_at_once_build_the_index_once(monkeypatch):
    built = []
    real = guide_search.build_index

    def slow(passages, lang):
        built.append(lang)
        time.sleep(0.2)
        return real(passages, lang)

    monkeypatch.setattr(guide_search, "build_index", slow)
    with ThreadPoolExecutor(4) as pool:
        indexes = list(pool.map(guide_search.index_for, ["fr"] * 4))
    assert built == ["fr"]
    assert all(i is indexes[0] for i in indexes)


def test_the_other_language_marker_exists_and_is_written_in_each_language():
    markers = {
        lang: ui_texts.load_ui_texts(lang)["common"]["ask"]["in_french"]
        for lang in config.LANGUAGES
    }
    assert markers["fr"] == "(en français)"
    assert all(markers.values())
    assert len(set(markers.values())) == len(markers)


def test_real_questions_find_the_glossary_the_guide_and_the_bricks():
    index = guide_search.index_for("fr")
    token = search(index, "qu'est-ce qu'un token ?")
    assert token[0]["source"] == {"kind": "glossary", "key": "token", "term": "Token"}
    short = search(index, "comment éteindre la mémoire courte ?")
    assert {"kind": "brick", "brick": "short_memory", "label": "Mémoire courte"} in [
        r["source"] for r in short
    ]
    rerank = search(index, "à quoi sert le reranking")
    assert any(
        r["source"]["kind"] == "guide" and "Reranking" in " ".join(r["source"]["headings"])
        for r in rerank
    )


def test_the_module_reads_nothing_outside_its_allow_list():
    source = Path(guide_search.__file__).read_text(encoding="utf-8")
    for banned in ("corpus", "demo_files", "rag_", "skills", "prompts", "audit-externe"):
        assert banned not in source.split('"""', 2)[2], banned


@pytest.mark.parametrize(
    ("lang", "question", "key"),
    [
        ("fr", "c'est quoi le BM25 ?", "bm25"),
        ("fr", "que veut dire MRR ?", "mrr"),
        ("fr", "à quoi sert OAuth", "oauth"),
        ("fr", "qu'est-ce qu'un LLM nu ?", "bare_llm"),
        ("en", "what is BM25?", "bm25"),
        ("de", "was ist ein Baustein?", "brick"),
    ],
)
def test_the_new_glossary_terms_of_e4_are_found_by_the_question_box(lang, question, key):
    """E4: the index is built from glossary.yaml, so the terms it gained are searchable."""
    results = search(guide_search.index_for(lang), question)
    keys = [r["source"].get("key") for r in results if r["source"]["kind"] == "glossary"]
    assert key in keys, (question, keys)
