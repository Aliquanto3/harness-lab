"""Lot D (D3, 2026-12-20): keyboard and screen-reader access, what the files say.

The behaviour (one panel at a time, focus trap, arrow keys) is played by the E2E scenario
`clavier_lecteur`; here the static contract: the « Aller au contenu » link and its target on
the seven pages, the names of the « Mode focus » buttons, the toolbar, the shortcuts' memo and
the texts in the three languages.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
STATIC = ROOT / "src" / "harness_lab" / "web" / "static"
PAGES = ("index", "llm", "rag", "mcp", "security", "evaluation", "diagnostic")
LANGS = {
    "fr": CONTENT / "ui.yaml",
    "en": CONTENT / "i18n" / "en" / "ui.yaml",
    "de": CONTENT / "i18n" / "de" / "ui.yaml",
}


def _html(page: str) -> str:
    return (STATIC / f"{page}.html").read_text(encoding="utf-8")


def _js(name: str) -> str:
    return (STATIC / name).read_text(encoding="utf-8")


def _d3(lang: str) -> dict:
    return yaml.safe_load(LANGS[lang].read_text(encoding="utf-8"))["common"]["d3_ui"]


@pytest.mark.parametrize("page", PAGES)
def test_every_page_starts_on_the_skip_link_and_has_its_target(page):
    html = _html(page)
    body = html[html.index("<body") :]
    first_link = re.search(r"<(a|button|input|select|textarea)\b[^>]*>", body)
    assert first_link and 'class="skip-link"' in first_link.group(0), page
    assert 'href="#main-content"' in first_link.group(0)
    assert 'data-i18n="common.d3_ui.skip_link"' in body[: body.index("</a>")]
    target = re.findall(r'<[a-z0-9]+\b[^>]*\bid="main-content"[^>]*>', html)
    assert len(target) == 1, page
    assert 'tabindex="-1"' in target[0], page
    # The target is the page's own content (`main`, or the title of the two pages whose `main`
    # keeps its `layout` id for panes.js).
    assert target[0].startswith(("<main", "<h1")), page


@pytest.mark.parametrize("lang", LANGS)
def test_the_skip_link_and_the_focus_buttons_are_written_in_every_language(lang):
    d3 = _d3(lang)
    assert d3["skip_link"].strip()
    assert "{pane}" in d3["focus_named"] and ":" in d3["focus_named"]
    assert d3["focus_sequence"].startswith(d3["focus_named"].split(":")[0])


def test_the_skip_link_texts_differ_by_language():
    assert [_d3(lang)["skip_link"] for lang in LANGS] == [
        "Aller au contenu",
        "Skip to content",
        "Zum Inhalt springen",
    ]


def test_the_focus_buttons_are_named_after_their_pane():
    panes = _js("panes.js")
    assert 't("common.d3_ui.focus_named", { pane: labels[id] })' in panes
    for page in ("index", "mcp"):
        # No static key left to put the generic name back at the language's load.
        assert not re.search(r"data-action=\"focus\"[^>]*data-i18n", _html(page)), page
    rag = _html("rag")
    button = rag[rag.index('id="rag-seq-expand"') : rag.index("⛶")]
    assert 'aria-label="Mode focus : Séquence"' in button
    assert 'data-i18n-aria-label="common.d3_ui.focus_sequence"' in button


def test_the_security_page_scrolls_smoothly_only_without_reduced_motion():
    source = _js("security.js")
    assert 'matchMedia("(prefers-reduced-motion: reduce)")' in source
    assert 'behavior: reduced ? "auto" : "smooth"' in source
    assert 'behavior: "smooth"' not in source


def test_the_bottom_bar_is_a_toolbar_with_its_roving_stops():
    html = _html("index")
    tag = re.search(r'<header class="top-bar"[^>]*>', html).group(0)
    assert 'role="toolbar"' in tag and 'aria-label="Barre du bas : ' in tag
    toolbar = _js("toolbar.js")
    items = re.search(r'const ITEMS =\s*((?:"[^"]*"\s*\+?\s*)+);', toolbar).group(1)
    selectors = "".join(re.findall(r'"([^"]*)"', items))
    assert "select" not in selectors  # ← and → belong to a select
    bar = html[
        html.index('<header class="top-bar"') : html.index(
            "</header>", html.index('<header class="top-bar"')
        )
    ]
    for ident in re.findall(r"#([a-z-]+)", selectors):
        if ident == "window-toggle":  # built by window-picker.js
            continue
        assert f'id="{ident}"' in bar, ident
    assert "initToolbar(" in _js("app.js")


def test_the_shortcuts_memo_has_as_many_rows_as_texts_in_every_language():
    rows = int(re.search(r"const SHORTCUT_ROWS = (\d+);", _js("site-nav.js")).group(1))
    for lang in LANGS:
        shortcuts = _d3(lang)["shortcuts"]
        for n in range(1, rows + 1):
            assert shortcuts[f"r{n}_keys"].strip() and shortcuts[f"r{n}_what"].strip(), (lang, n)
        assert f"r{rows + 1}_keys" not in shortcuts, lang
        assert (
            shortcuts["open"].strip() and shortcuts["title"].strip() and shortcuts["close"].strip()
        )
    assert _d3("fr")["shortcuts"]["open"] == "Raccourcis clavier"
    assert _d3("en")["shortcuts"]["open"] == "Keyboard shortcuts"
    assert _d3("de")["shortcuts"]["open"] == "Tastenkürzel"


def test_every_floating_panel_announces_itself_and_closes_for_the_others():
    for name, ident in (
        ("bar.js", "closeWhenOtherOpens(toggle"),
        ("site-nav.js", 'closeWhenOtherOpens("display-menu"'),
        ("glossary.js", 'closeWhenOtherOpens("glossary"'),
        ("window-picker.js", 'closeWhenOtherOpens("window"'),
        ("model-menu.js", "closeWhenOtherOpens(id,"),  # L4: one menu per `id`
        ("app.js", 'closeWhenOtherOpens("more-menu"'),
        ("app.js", 'closeWhenOtherOpens("pane-menu"'),
    ):
        assert ident in _js(name), (name, ident)
    for name, ident in (
        ("bar.js", "announceFloating(toggleId)"),
        ("site-nav.js", 'announceFloating("display-menu")'),
        ("glossary.js", 'announceFloating("glossary")'),
        ("window-picker.js", 'announceFloating("window")'),
        ("model-menu.js", "announceFloating(id)"),
        ("model-menu.js", 'id = "model-menu",'),  # L4: the bottom bar's by default
        ("app.js", 'announceFloating("more-menu")'),
        ("app.js", 'announceFloating("pane-menu")'),
    ):
        assert ident in _js(name), (name, ident)


def test_the_detail_drawer_keeps_the_focus_and_gives_it_back():
    """T3: the system prompt and the memory are edited in it, no other drawer is left."""
    drawer = _js("detail-drawer.js")
    assert 'panel.addEventListener("keydown", (event) => trapTab(event, panel))' in drawer
    assert "opener = from;" in drawer
    assert "if (isComposing(event)) return;" in drawer  # an IME's Escape does not close it
    page = _html("index")
    for gone in ("edit-drawer", "memory-drawer", "drawer-text", "memory-x"):
        assert f'id="{gone}"' not in page, gone


def test_the_drafts_are_kept_and_forgotten_where_the_page_says_so():
    """T3: the tab's storage, emptied with the last draft and by « Réinitialiser » on a replay
    too; its undo gives them back."""
    source, app = _js("brick-editors.js"), _js("app.js")
    assert "sessionStorage.removeItem(STORAGE_KEY)" in source
    assert "localStorage" not in source and "innerHTML" not in source
    reset = app[app.index('case "harness_reset":') :]
    reset = reset[: reset.index("break;")]
    assert reset.index("forgetDrafts(envelope.ts, isLive(envelope))") < reset.index(
        "if (!isLive(envelope))"
    )
    assert "if (!live && keptAt > Date.parse(ts)) return;" in source  # live: no clock compared
    assert 'if (p.kind === "reset") draftsBack();' in app


def test_the_composer_reason_is_a_status_linked_to_its_field():
    """claude-code-53: the reason under the conversation is read, and the field points to it."""
    assert 'id="composer-reason" role="status"' in _html("index")
    app = _js("app.js")
    assert 'field.setAttribute("aria-describedby", "composer-reason")' in app
    assert 'field.removeAttribute("aria-describedby")' in app


def test_the_field_sends_with_enter_but_not_while_characters_are_composed():
    """S35: a text area; Shift+Enter goes to the next line, an IME's Enter sends nothing."""
    assert re.search(r'<textarea id="composer-input" rows="1"', _html("index"))
    source = _js("composer-field.js")
    assert "event.isComposing || event.keyCode === 229" in source
    assert 'event.key !== "Enter" || isComposing(event)' in source
    assert "if (isComposing(event)) {" in _js("mcp-attach.js")  # a prompt's form too
    assert "if (event.shiftKey || event.altKey) return;" in source


def test_the_mcp_panel_keeps_the_focus_and_writes_a_server_s_texts_as_text():
    """S35: « + MCP » is one floating panel among the others; a server's words are never HTML."""
    source = _js("mcp-attach.js")
    assert 'announceFloating("mcp-attach")' in source
    assert 'closeWhenOtherOpens("mcp-attach"' in source and "trapTab(event, panel())" in source
    for name in ("mcp-attach.js", "composer-field.js"):
        assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML", _js(name)), name


def test_the_transformation_is_walked_with_the_keyboard():
    """S9: the step's title takes the focus, the step shown is marked, the scrolled zones are
    reachable, and a choice is said."""
    source, page = _js("llm-transfo.js"), _html("llm")
    assert '$("transfo-step-title").focus()' in source
    assert 'node.setAttribute("aria-current", "step")' in source
    assert 'id="transfo-step-title" tabindex="-1"' in page
    assert 'id="transfo-phrase" role="region" tabindex="0"' in page
    assert 'id="transfo-status" role="status"' in page


def test_the_film_is_silent_while_it_plays_and_stops_out_of_sight():
    """S10: a gesture is said on a pause or a step, never by the timer, but for a key layer (U8),
    once; the timer stops with the step, the sub-tab, the page."""
    source = _js("llm-transfo.js")
    tick = source.split("self.timer = setTimeout(", 1)[1].split("}, hold", 1)[0]
    assert tick.count("speak()") == 1 and tick.index("else {") < tick.index("speak()")  # the end
    assert tick.count("tellSlow()") == 1 and tick.index("tellSlow()") < tick.index("else {")
    assert "if (slowedOn() === told) return;" in source
    play = source.split('play.addEventListener("click"', 1)[1].split("\n  });", 1)[0]
    assert play.index("wait();") < play.index("tellSlow();")  # started on a key layer: said too
    assert "function renderStep() {\n  pauseFilm();" in source
    assert 'if (!$("transfo-phrase").clientWidth) pauseFilm();' in source
    assert "document.hidden && pauseFilm()" in source
    assert 'window.addEventListener("pagehide", pauseFilm)' in source
    assert 'slider.setAttribute("aria-valuetext"' in source


@pytest.mark.parametrize("lang", LANGS)
def test_a_greyed_stepper_arrow_says_why(lang):
    d3 = _d3(lang)
    assert (
        d3["step_first"].strip() and d3["step_last"].strip() and d3["step_first"] != d3["step_last"]
    )
    diagram = _js("diagram.js")
    assert 't(atFirst ? "common.d3_ui.step_first" : "common.diagram.prev")' in diagram
    assert 't(atLast ? "common.d3_ui.step_last" : "common.diagram.next")' in diagram


def test_the_workshops_buttons_stay_hidden_when_the_page_hides_them() -> None:
    """Z3: `display: inline-flex` of the common button template beat the `hidden` attribute:
    the RAG workshop's OTLP export showed with no collector configured."""
    css = re.sub(r"/\*.*?\*/", "", _js("pages.css"), flags=re.S)
    rules = [
        ([s.strip() for s in selectors.split(",")], body.strip())
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
    ]
    # The common template (K-13): every selector it draws, each with its hidden counterpart.
    [template] = [
        selectors
        for selectors, body in rules
        if ".trifecta-go" in selectors and body.startswith("display: inline-flex")
    ]
    assert ".rag-button-secondary" in template and ".llm-button-primary" in template
    hidden = [rule for rule in rules if ".rag-button-secondary[hidden]" in rule[0]]
    # The selectors exactly: a rule split by this one would hide every primary button.
    assert hidden == [([f"{selector}[hidden]" for selector in template], "display: none;")]


def test_the_shortcuts_veil_darkens_the_page_in_both_themes() -> None:
    [body] = re.findall(r"\.shortcuts-dialog::backdrop \{([^}]*)\}", _js("pages.css"))
    light, dark = re.findall(r"color-mix\(in srgb, var\((--color-[a-z-]+)\) (\d+)%", body)
    assert "light-dark(" in body
    assert (light, dark) == (("--color-ink", "45"), ("--color-surface", "75"))
