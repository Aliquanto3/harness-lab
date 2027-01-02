"""V1.5 story 6 (CAP-6): the harness glossary, `content/glossary.yaml` and its translations,
its route, its citations from the texts of the bricks and the scenarios, its button in the
shared navigation."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pytest
import yaml
from test_bricks import _client
from test_i18n import _session

from harness_lab import config, glossary

CONTENT = config.content_dir()
STATIC = config.repo_root() / "src" / "harness_lab" / "web" / "static"
TRANSLATED = ("en", "de")
PAGES = ("index", "llm", "rag", "mcp", "security", "evaluation", "diagnostic")
# The glossaries themselves (and the MCP demo's) are not citing texts.
NOT_CITING = ("glossary.yaml", "mcp_local/glossary.yaml")


@pytest.fixture(autouse=True)
def _fresh_caches():
    config.clear_content_caches()
    yield
    config.clear_content_caches()


def _raw(lang: str) -> dict:
    return yaml.safe_load(config.content_file("glossary.yaml", lang).read_text(encoding="utf-8"))


def test_the_french_glossary_has_40_to_71_valid_terms():
    # Ceiling raised 60 -> 70 (story 16.5, CAP-3): guide/capteur calculé/capteur déduit added,
    # then 71 (lot U, U1): « Démo » removed, « Top-p » and « Min-p » added.
    terms = glossary.load_terms("fr")
    assert 40 <= len(terms) <= 71
    for key, entry in terms.items():
        assert glossary.KEY.fullmatch(key)
        assert entry["term"].strip() and entry["definition"].strip()
    # The terms the evaluation module needs.
    needed = {
        "call_ceiling", "pass_at_k", "pass_hat_k", "benchmark", "regression", "llm_judge",
        "agent_case", "check", "replay", "witness_replay", "journal", "context_window",
        "compaction", "prompt_cache", "kv_cache", "reasoning", "memory", "system_prompt",
        "tool", "rag", "mcp", "skill", "hook", "subagent",
    }  # fmt: skip
    assert needed <= terms.keys(), sorted(needed - terms.keys())


@pytest.mark.parametrize("lang", TRANSLATED)
def test_the_translation_mirrors_the_french_glossary(lang):
    path = config.content_file("glossary.yaml", lang)
    assert path == CONTENT / "i18n" / lang / "glossary.yaml"
    french, translated = glossary.load_terms("fr"), glossary.load_terms(lang)
    assert list(translated) == list(french), "mêmes clés, dans le même ordre"
    assert set(_raw(lang)) == {"terms"}
    for key, entry in french.items():
        assert set(translated[key]) == {"term", "definition"}
        assert translated[key]["definition"] != entry["definition"], key


def test_citation_syntax():
    text = "Voir [[g:tool]], [[g:pass_at_k|le pass@k]], [[page]], [[g:Pas une clé]], [[g:x]]."
    assert glossary.cited_keys(text) == {"tool", "pass_at_k", "x"}
    match = glossary.CITATION.search("[[g:pass_at_k|le pass@k]]")
    assert match and match.groups() == ("pass_at_k", "le pass@k")
    assert glossary.cited_keys("aucune") == set()


def test_glossary_js_uses_the_same_citation_pattern():
    script = (STATIC / "glossary.js").read_text(encoding="utf-8")
    assert glossary.CITATION.pattern in script


def _citing_files() -> list[Path]:
    skipped = {CONTENT / name for name in NOT_CITING}
    skipped |= {CONTENT / "i18n" / lang / name for lang in TRANSLATED for name in NOT_CITING}
    return sorted(
        p
        for p in CONTENT.rglob("*")
        if p.is_file() and p.suffix in {".yaml", ".md"} and p not in skipped
    )


def _unknown_citations(paths: list[Path], root: Path) -> list[str]:
    """The citations of `paths` whose key is missing from a language of the glossary."""
    known = [set(glossary.load_terms(lang)) for lang in ("fr", *TRANSLATED)]
    unknown = []
    for path in paths:
        for key in sorted(glossary.cited_keys(path.read_text(encoding="utf-8-sig"))):
            if not all(key in keys for keys in known):
                unknown.append(f"{path.relative_to(root).as_posix()} : [[g:{key}]]")
    return unknown


def test_every_term_cited_by_a_content_text_exists_in_every_language():
    """The texts of the bricks and of the scenarios (and every other text of `content/`)
    cite only terms of the glossary, in French and in its translations."""
    unknown = _unknown_citations(_citing_files(), CONTENT)
    assert not unknown, unknown


def test_a_citation_of_an_unknown_term_would_be_found(tmp_path):
    """The check above looks at the `.yaml` and `.md` texts under `content/` (bricks included)
    and reports a key the glossary does not know, not a known one."""
    files = _citing_files()
    assert CONTENT / "bricks" / "guardrails.yaml" in files
    assert CONTENT / "glossary.yaml" not in files
    text = tmp_path / "brick.yaml"
    text.write_text("explanation_text:\n  - Un [[g:inconnu]] et un [[g:tool|outil]].\n", "utf-8")
    assert _unknown_citations([text], tmp_path) == ["brick.yaml : [[g:inconnu]]"]


@pytest.mark.parametrize("lang", ["fr", *TRANSLATED])
def test_the_route_serves_the_terms_in_the_settings_language(lang):
    _, session = _session(language=lang)
    body = _client(session).get("/api/glossary").json()
    expected = glossary.load_terms(lang)
    assert body["language"] == lang
    assert [t["key"] for t in body["terms"]] == list(expected)
    first = body["terms"][0]
    assert first == {"key": first["key"], **expected[first["key"]]}
    session.close()


def test_the_route_falls_back_to_french_on_a_broken_translation(tmp_path, monkeypatch):
    broken = tmp_path / "i18n" / "de" / "glossary.yaml"
    broken.parent.mkdir(parents=True)
    broken.write_text("terms: {tool: {term: ''}}\n", encoding="utf-8")
    _, session = _session(language="de")
    real = config.content_file
    monkeypatch.setattr(
        config,
        "content_file",
        lambda rel, lang=None: (
            broken if (rel, lang) == ("glossary.yaml", "de") else real(rel, lang)
        ),
    )
    body = _client(session).get("/api/glossary").json()
    assert body["language"] == "fr"
    assert len(body["terms"]) == len(glossary.load_terms("fr"))
    session.close()


def test_the_route_falls_back_to_french_on_a_malformed_yaml_translation(tmp_path, monkeypatch):
    broken = tmp_path / "glossary.yaml"
    broken.write_text("terms: {tool: {term: Outil, definition: x\n", encoding="utf-8")
    _, session = _session(language="en")
    real = config.content_file
    monkeypatch.setattr(
        config,
        "content_file",
        lambda rel, lang=None: (
            broken if (rel, lang) == ("glossary.yaml", "en") else real(rel, lang)
        ),
    )
    response = _client(session).get("/api/glossary")
    assert response.status_code == 200
    assert response.json()["language"] == "fr"
    session.close()


def test_an_invalid_glossary_is_refused(tmp_path, monkeypatch):
    bad = tmp_path / "glossary.yaml"
    for text in ("terms: {}\n", "terms: {Bad-Key: {term: a, definition: b}}\n",
                 "terms: {ok: {term: a, definition: ' '}}\n",
                 "terms: {ok: {term: 404, definition: b}}\n",
                 "terms: {ok: {term: a, definition: [b]}}\n",
                 "terms: {ok: {term: a, definition: b\n"):  # fmt: skip
        bad.write_text(text, encoding="utf-8")
        monkeypatch.setattr(config, "content_file", lambda rel, lang=None: bad)
        with pytest.raises(glossary.GlossaryError):
            glossary.load_terms("fr")


@pytest.mark.parametrize("page", PAGES)
def test_every_page_has_the_glossary_button_in_its_navigation_and_loads_the_script(page):
    html = (STATIC / f"{page}.html").read_text(encoding="utf-8")
    nav = html[html.index('<nav class="site-nav"') : html.index("</nav>")]
    assert re.search(
        r'<button[^>]*id="glossary-toggle"[^>]*>.*?'
        r'<span class="glossary-word"[^>]*>Glossaire</span></button>',
        nav,
    )
    assert html.count('src="/static/glossary.js"') == 1


E4_TERMS = ("bare_llm", "brick", "top_k", "bm25", "recall_at_k", "mrr", "json_rpc", "oauth")


@pytest.mark.parametrize("lang", ["fr", *TRANSLATED])
def test_the_terms_added_by_e4_have_a_simple_definition_with_a_comparison(lang):
    """E4: a short definition (one plain sentence, then a comparison from everyday life)."""
    terms = glossary.load_terms(lang)
    # Every language under the same ceiling as the first test;
    # a new term raises it there, with its justification, not here.
    assert len(terms) <= 71
    for key in E4_TERMS:
        definition = terms[key]["definition"]
        assert 20 <= len(definition.split()) <= 60, key
        assert "[[" not in definition, key


# Texts E4 links to the glossary: one link per term and per text, on its first occurrence.
E4_LINKED = {
    "bare_llm": {"agent", "harness", "brick", "bare_llm"},
    "short_memory": {"harness", "history"},
    "system_prompt": {"system_prompt", "harness"},
    "reasoning": {"reasoning", "token"},
    "native_tools": {"tool", "harness"},
    "global_memory": {"memory"},
    "agent_loop": {"agent", "agent_loop", "call_ceiling"},
    "network_tools": {"tool"},
    "rag": {"rag"},
    "rag_agentic": {"rag", "tool"},
    "mcp_full": {"mcp_server", "context_window"},
    "mcp_lazy": {"lazy_loading", "context_window"},
    "skills": {"skill", "context_window"},
    "explain_simply": {"skill", "context_window"},
    "hooks": {"hook"},
    "injection_doc": {"prompt_injection", "confirmation", "guardrail"},
    "guardrails_on": {"guardrail"},
    "lethal_trio": {"agent"},
    "subagent": {"subagent", "context_window"},
    "compression": {"compression", "headroom", "caveman"},
    "compaction": {"context_window", "history", "compaction"},
}


@pytest.mark.parametrize("lang", ["fr", *TRANSLATED])
def test_the_scenarios_of_modules_1_to_8_link_the_same_terms_in_every_language(lang):
    scenarios = yaml.safe_load(
        config.content_file("scenarios.yaml", lang).read_text(encoding="utf-8")
    )["scenarios"]
    for scenario_id, expected in E4_LINKED.items():
        brief = scenarios[scenario_id]["brief"]
        text = " ".join(brief[k] for k in ("see_text", "do_text", "remember_text"))
        cited = [m.group(1) for m in glossary.CITATION.finditer(text)]
        assert set(cited) == expected, (scenario_id, cited)
        assert len(cited) == len(set(cited)), f"{scenario_id}: a term is linked twice"


@pytest.mark.parametrize("lang", ["fr", *TRANSLATED])
def test_every_brick_card_cites_the_glossary_and_the_other_texts_of_e4_too(lang):
    for brick in sorted((CONTENT / "bricks").glob("*.yaml")):
        text = config.content_file(f"bricks/{brick.name}", lang).read_text(encoding="utf-8")
        cited = [m.group(1) for m in glossary.CITATION.finditer(text)]
        assert cited, (lang, brick.name)
        assert len(cited) == len(set(cited)), f"{brick.name}: a term is linked twice"
    rel = {
        "rag_evaluation.yaml": {"recall_at_k", "mrr"},
        "mcp_lab.yaml": {"json_rpc"},
        "llm_lab.yaml": {"top_k", "fragment"},
    }
    for name, keys in rel.items():
        text = config.content_file(name, lang).read_text(encoding="utf-8")
        assert keys <= glossary.cited_keys(text), (lang, name)


U1_TITLES = {
    "fr": {
        "llm": "LLM (Large Language Model)",
        "slm": "SLM (Small Language Model)",
        "rag": "RAG (Retrieval-Augmented Generation)",
        "lazy_loading": "Lazy loading (chargement à la demande)",
        "embedding": "Embedding (vectorisation)",
        "llm_judge": "LLM-as-a-judge (juge LLM)",
        "chunk": "Chunk (extrait)",
        "harness": "Harness (harnais)",
        "reranking": "Reranking (reclassement)",
        "guardrail": "Guardrail (garde-fou)",
        "prompt_injection": "Prompt injection (injection de prompt)",
        "replay": "Replay (rejeu)",
        "benchmark": "Benchmark (banc d'essai)",
        "context_window": "Fenêtre de contexte",
        "guide": "Guide",
        "sensor_computed": "Capteur calculé",
        "sensor_inferred": "Capteur déduit",
        "top_p": "Top-p",
        "min_p": "Min-p",
    },
    "en": {
        "llm": "LLM (Large Language Model)",
        "lazy_loading": "Lazy loading (loading on demand)",
        "guide": "Guide",
        "sensor_computed": "Computed sensor",
        "sensor_inferred": "Inferred sensor",
        "top_p": "Top-p",
        "min_p": "Min-p",
    },
    "de": {
        "lazy_loading": "Lazy Loading (Laden bei Bedarf)",
        "replay": "Replay (Wiedergabe)",
        "chunk": "Chunk (Auszug)",
        "embedding": "Embedding (Vektorisierung)",
        "llm_judge": "LLM-as-a-judge (LLM-Richter)",
        "sensor_computed": "Berechneter Sensor",
        "sensor_inferred": "Abgeleiteter Sensor",
        "top_p": "Top-p",
        "min_p": "Min-p",
    },
}


@pytest.mark.parametrize("lang", ["fr", *TRANSLATED])
def test_u1_titles_71_entries_and_no_demo_entry(lang):
    terms = glossary.load_terms(lang)
    assert len(terms) == 71
    assert "demo" not in terms
    assert {key: terms[key]["term"] for key in U1_TITLES[lang]} == U1_TITLES[lang]


# The names the glossary showed before U1, the parts of « LLM (grand modèle…) » apart.
U1_OLD_NAMES = {
    "fr": [
        ("Harnais", "harness"),
        ("grand modèle de langage", "llm"),
        ("petit modèle de langage", "slm"),
        ("Chargement paresseux", "lazy_loading"),
        ("génération augmentée par la recherche", "rag"),
        ("Extrait", "chunk"),
        ("plongement", "embedding"),
        ("Garde-fou", "guardrail"),
        ("Injection de prompt", "prompt_injection"),
        ("Rejeu", "replay"),
        ("Démo", "benchmark"),
        ("Banc d'essai", "benchmark"),
        ("Juge LLM", "llm_judge"),
    ],
    "en": [("Demo", "benchmark"), ("LLM judge", "llm_judge")],
    "de": [
        ("großes Sprachmodell", "llm"),
        ("kleines Sprachmodell", "slm"),
        ("verzögertes Laden", "lazy_loading"),
        ("Leitplanke", "guardrail"),
        ("Wiedergabe", "replay"),
        ("Demo", "benchmark"),
        ("LLM-Richter", "llm_judge"),
    ],
}


def _fold(text: str) -> str:
    """`fold` of glossary.js: without accents, in lower case."""
    marks = (c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))
    return "".join(marks).lower()


@pytest.mark.parametrize(
    ("lang", "word", "key"),
    [(lang, word, key) for lang, names in U1_OLD_NAMES.items() for word, key in names],
)
def test_u1_the_old_names_still_find_the_term(lang, word, key):
    # The search of glossary.js: the word anywhere in the title or the definition.
    entry = glossary.load_terms(lang)[key]
    assert _fold(word) in _fold(f"{entry['term']} {entry['definition']}")


def test_u1_top_k_tells_sampling_from_search():
    definition = glossary.load_terms("fr")["top_k"]["definition"]
    assert "Au tirage" in definition and "À la recherche" in definition


# K2: the labels followed by a « ? », the list validated by Anaël (no other without her).
K2_LABELS = {
    "main.pane_titles.bricks": "brick",
    "main.pane_titles.ctx": "context_window",
    "main.pane_titles.orch": "orchestration",
    "main.pane_titles.schema": "harness",
    "mcp.title": "mcp",
    "mcp.servers.legend": "mcp_server",
    "mcp.panes.seq": "json_rpc",
    "security.title": "harness",
    "security.matrix.column_tool": "tool",
    "security.controls.title": "guardrail",
    "evaluation.title": "regression",
    "diagnostic.path_label": "gguf",
}


def test_k2_the_list_has_the_validated_labels_and_no_text():
    assert glossary.load_labels() == K2_LABELS
    assert len(K2_LABELS) <= 15
    data = yaml.safe_load((CONTENT / "glossary_labels.yaml").read_text(encoding="utf-8"))
    assert set(data) == {"labels"}


@pytest.mark.parametrize("lang", ["fr", *TRANSLATED])
def test_k2_every_label_exists_in_ui_yaml_and_every_term_in_the_glossary(lang):
    ui = yaml.safe_load(config.content_file("ui.yaml", lang).read_text(encoding="utf-8"))
    terms = glossary.load_terms(lang)
    for label, term in glossary.load_labels().items():
        node = ui
        for part in label.split("."):
            assert part in node, (lang, label)
            node = node[part]
        assert isinstance(node, str) and node.strip(), (lang, label)
        assert term in terms, (lang, term)
    assert "{label}" in ui["common"]["glossary"]["what"]


def test_k2_every_label_is_a_data_i18n_element_of_a_page():
    html = "".join((STATIC / f"{page}.html").read_text(encoding="utf-8") for page in PAGES)
    for label in glossary.load_labels():
        assert f'data-i18n="{label}"' in html, label


def test_k2_the_route_serves_the_labels():
    _, session = _session(language="de")
    assert _client(session).get("/api/glossary").json()["labels"] == K2_LABELS
    session.close()


@pytest.mark.parametrize("text", [None, "labels: {a.b: x\n", "labels: [a]\n"])
def test_k2_an_unreadable_list_only_costs_the_help_buttons(tmp_path, monkeypatch, caplog, text):
    _, session = _session(language="fr")
    client = _client(session)
    (tmp_path / "glossary.yaml").write_bytes((CONTENT / "glossary.yaml").read_bytes())
    if text is not None:
        (tmp_path / "glossary_labels.yaml").write_text(text, encoding="utf-8")
    monkeypatch.setattr(config, "content_dir", lambda: tmp_path)
    response = client.get("/api/glossary")
    assert response.status_code == 200
    body = response.json()
    assert body["labels"] == {}
    assert "context_window" in {entry["key"] for entry in body["terms"]}
    assert "glossary_labels.yaml" in caplog.text
    session.close()


def test_k2_an_invalid_list_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "content_dir", lambda: tmp_path)
    for text in ("labels: [a]\n", "labels: {a.b: Bad-Key}\n", "labels: {a.b: 3}\n",
                 "autre: {}\n", "labels: {a.b: x\n"):  # fmt: skip
        (tmp_path / "glossary_labels.yaml").write_text(text, encoding="utf-8")
        with pytest.raises(glossary.GlossaryError):
            glossary.load_labels()
