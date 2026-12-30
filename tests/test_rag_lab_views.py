"""V1.2 story 4: the view tabs, the prepared-question selector and the comparison's texts
(CAP-2, CAP-9). The comparison itself is drawn by the page from the journal's events (checked
by the E2E scenario `rag_lab_views`); here the session's side: the questions the state hands
to the selector and the texts in the three languages.

Real code throughout; the doubles stand at the boundary (fake embedder, reranker and engine).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from test_bricks import HEADERS  # noqa: F401  (the fixtures of the RAG tests)
from test_rag import build
from test_rag_lab import _client, ready

from harness_lab.rag import lab as rag_lab
from harness_lab.rag.corpus import load_rag_questions

STATIC = Path(__file__).resolve().parent.parent / "src" / "harness_lab" / "web" / "static"


@pytest.fixture
def index(tmp_path: Path) -> Path:
    path = tmp_path / "rag_index.sqlite"
    build(path)
    return path


def test_the_state_hands_the_prepared_questions_to_the_selector(index):
    session, _ = ready(index)
    questions = session.rag_lab_state()["questions"]
    shipped = [q for q in load_rag_questions("fr") if not q.history]
    assert [q["id"] for q in questions] == [q.id for q in shipped]
    assert all(set(q) == {"id", "type", "question_text"} for q in questions)
    assert questions and {q["type"] for q in questions} >= {"factual", "no_answer", "temporal"}
    # Over HTTP too, the page's own source.
    assert _client(session).get("/api/rag_lab").json()["questions"] == questions


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_tab_prepared_and_compare_texts_exist_in_each_language(lang):
    content = rag_lab.load_lab_content(lang)
    assert content.tabs.compare_text and content.compare.pinned_text != content.compare.current_text
    assert content.prepared.types.factual_text and "{name}" in content.tabs.soon_text
    assert "{question}" in content.compare.pinned_status_text
    assert load_rag_questions(lang)  # the same questions, the same file in each language


def test_the_page_is_the_document_search_workshop_with_its_tabs():
    html = (STATIC / "rag.html").read_text(encoding="utf-8")
    for tab in ("discover", "build", "compare", "evaluate", "sheets"):
        assert f'data-tab="{tab}"' in html and f'id="rag-panel-{tab}"' in html
    assert (
        "Atelier recherche documentaire" not in html and "Atelier RAG :" in html.split("<main")[1]
    )
    # The common bar gains no tab; the lot 5 selectors stay (the A/B ids stay gone).
    assert html.count('class="site-nav-brand"') == 1 and 'id="rag-run"' in html
    assert 'id="rag-compare"' not in html and 'id="rag-comparison"' not in html


def test_a_broken_questions_file_leaves_the_page_without_questions(index, tmp_path, monkeypatch):
    # A YAML syntax error is no `ValueError`: without its own catch, `GET /api/rag_lab` failed
    # and the page waited for it forever (review of story 4).
    import shutil

    from harness_lab import config

    content = tmp_path / "content"
    shutil.copytree(config.content_dir(), content)
    (content / "rag_questions.yaml").write_text("questions: [unclosed\n", encoding="utf-8")
    session, _ = ready(index)
    monkeypatch.setattr(config, "content_dir", lambda: content)
    response = _client(session).get("/api/rag_lab")
    assert response.status_code == 200 and response.json()["questions"] == []


def test_the_page_loads_each_tab_file_after_the_shell():
    # The CI runs no E2E: a tab file left out of the page would go unseen.
    html = (STATIC / "rag.html").read_text(encoding="utf-8")
    shell = html.index('src="/static/rag.js"')
    for tab in ("discover", "build", "compare", "evaluate", "sheets"):
        script = f'<script type="module" src="/static/rag-{tab}.js"></script>'
        assert (STATIC / f"rag-{tab}.js").is_file() and html.index(script) > shell
        source = (STATIC / f"rag-{tab}.js").read_text(encoding="utf-8")
        assert f'registerTab("{tab}"' in source


def test_s36_the_line_is_above_the_views_and_s26_addresses_and_retry_are_wired():
    # The CI runs no E2E: the wiring is read in the sources.
    read = lambda name: (STATIC / name).read_text(encoding="utf-8")  # noqa: E731
    html, shell = read("rag.html"), read("rag.js")
    assert html.index('id="rag-progress"') < html.index('id="rag-views"')
    assert 'from "./rag-progress.js"' in shell and "renderStanding(entries);" in shell
    assert 'const BUILD_IDS = ["sec-chain", "rag-costs", "rag-question",' in shell
    assert 'button.id = "rag-disc-retry";' in read("rag-discover.js")
    assert ".rag-button-secondary[hidden] {\n  display: none;" in read("rag.css")
    for lang in ("fr", "en", "de"):
        assert rag_lab.load_lab_content(lang).discover.retry_text


def test_s23_the_stepper_gets_the_expected_steps_and_the_bars_their_width():
    # The CI runs no E2E: the three front fixes of S23 are read in the sources.
    read = lambda name: (STATIC / name).read_text(encoding="utf-8")  # noqa: E731
    assert "total: () => sequence().length" in read("rag.js")
    diagram = read("diagram.js")
    assert "const count = () => Math.max(frames.length, total?.() ?? 0);" in diagram
    assert "index >= reached - 1" in diagram  # ▶ stays bound to the steps reached
    assert "display: block" in read("rag.css").split(".rag-eval-bar-fill {")[1].split("}")[0]
    assert "!ws.claude_model_active" in read("window-picker.js")
    assert ".window-choices[hidden]" in read("pages.css")


def test_s28_the_attacks_left_for_the_security_page():
    html = (STATIC / "rag.html").read_text(encoding="utf-8")
    assert "rag-attack" not in html and 'data-tab="attack"' not in html
    assert '<a id="rag-security-link" href="/security#rag">' in html
    script = (STATIC / "rag.js").read_text(encoding="utf-8")
    # The former address leads there, first thing at load and when followed from the workshop.
    assert 'location.replace("/security#rag");' in script
    assert "async function main() {\n  if (leaveForSecurity()) return;" in script
    assert '"hashchange", () => {\n    if (leaveForSecurity()) return;' in script


def _imports(name: str) -> set[str]:
    source = (STATIC / name).read_text(encoding="utf-8")
    return set(re.findall(r"""(?:from|import\(?)\s*["']\./([\w-]+\.js)["']""", source))


def test_the_security_page_never_loads_the_workshop():
    """`rag.js` starts the RAG workshop when it is loaded: no path of imports leads to it."""
    html = (STATIC / "security.html").read_text(encoding="utf-8")
    todo = set(re.findall(r'src="/static/([\w-]+\.js)"', html))
    seen: set[str] = set()
    while todo:
        name = todo.pop()
        seen.add(name)
        todo |= _imports(name) - seen
    assert {"security.js", "security-rag.js", "rag-attack.js", "dom.js"} <= seen
    assert "rag.js" not in seen


def test_no_class_of_the_attacks_is_left_without_its_rule():
    """S28 review: the rules left with the cards; the workshop's page must not use them any more,
    and what the cards draw needs a rule in a sheet of the page Sécurité."""
    for file in [STATIC / "rag.html", *STATIC.glob("rag*.js")]:
        if not file.name.startswith("rag-attack"):
            source = file.read_text(encoding="utf-8")
            assert not re.search(r"\brag-(atk|era|acc)-", source), file.name
    assert ".rag-mcp-refused {" in (STATIC / "rag.css").read_text(encoding="utf-8")
    # The waiting line of `rag-loading.js` is drawn there too.
    assert ".rag-loading {" in (STATIC / "security.css").read_text(encoding="utf-8")


def test_the_rules_of_the_attacks_moved_and_are_written_once():
    rag, security = ((STATIC / f"{n}.css").read_text(encoding="utf-8") for n in ("rag", "security"))
    assert not re.search(r"\.rag-(atk|era|acc)-", rag)
    for selector in ("atk-columns", "atk-modes", "era-table", "acc-passage", "atk-answer"):
        assert len(re.findall(rf"(?m)^\.rag-{selector} \{{", security)) == 1, selector
