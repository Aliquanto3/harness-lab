"""C6 (K-06, I-17): line pictograms in place of the emojis that carry meaning.

The drawings are local SVG (`static/icons.svg`, one `<symbol>` each, and `static/icons/*.svg`
for the CSS marks), aria-hidden, next to a label that is always written. These tests keep the
emojis out of the interface files and the names used by the code in the sprite.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "src" / "harness_lab" / "web" / "static"
CONTENT = ROOT / "content"

# What counts as an emoji (or a pictogram character) that carries a meaning.
EMOJI = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\u2b00-\u2bff\u231a-\u23ff\ufe0f]")

# Tolerated characters, each with its reason (decorative or a text glyph with a written name).
TOLERATED = {
    "\u26f6": "⛶ : the focus-mode control, named by its aria-label « Mode focus »",
}

# F3 and F4 have dropped their emojis: nothing is pending. A story running in parallel lists
# its files here, as an open point, and removes them when done.
PENDING_FILES = {}
# Keys of the catalogues read by those pages (path in the YAML tree).
PENDING_KEYS: set[str] = set()


def _strip_comments(path: Path, text: str) -> str:
    if path.suffix in {".css", ".js"}:
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        if path.suffix == ".js":
            text = re.sub(r"(?m)^\s*//.*$", "", text)
            text = re.sub(r"(?<=\s)//\s.*$", "", text, flags=re.M)
    elif path.suffix in {".html", ".svg"}:
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return text


def _emojis(text: str) -> set[str]:
    return {c for c in EMOJI.findall(text) if c not in TOLERATED}


def _walk(node, path=""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _walk(value, f"{path}.{key}" if path else str(key))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _walk(value, f"{path}[{i}]")
    elif isinstance(node, str):
        yield path, node


def _static_files():
    for path in sorted(STATIC.iterdir()):
        if path.suffix in {".js", ".css", ".html", ".svg"} and path.name not in PENDING_FILES:
            yield path
    yield from sorted((STATIC / "icons").glob("*.svg"))


def _content_files():
    for path in sorted(CONTENT.rglob("*.yaml")):
        if path.name not in PENDING_FILES:
            yield path


def _symbols() -> set[str]:
    tree = ET.parse(STATIC / "icons.svg")
    return {el.get("id", "").removeprefix("i-") for el in tree.iter() if el.tag.endswith("symbol")}


@pytest.mark.parametrize("path", list(_static_files()), ids=lambda p: p.name)
def test_no_meaningful_emoji_in_static_files(path: Path) -> None:
    found = _emojis(_strip_comments(path, path.read_text(encoding="utf-8")))
    assert not found, f"{path.name}: émojis porteurs de sens {sorted(found)} (utiliser icons.svg)"


@pytest.mark.parametrize(
    "path", list(_content_files()), ids=lambda p: p.relative_to(CONTENT).as_posix()
)
def test_no_meaningful_emoji_in_content(path: Path) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    found = {
        (key, sorted(chars))
        for key, text in _walk(data)
        if key not in PENDING_KEYS and (chars := _emojis(text))
    }
    assert not found, f"{path}: émojis dans les textes : {sorted(found, key=str)}"


def test_tolerated_list_is_explicit_and_short() -> None:
    # A new tolerated character needs a written reason here, not a silent regex change.
    assert set(TOLERATED) == {"\u26f6"}
    assert all(reason.strip() for reason in TOLERATED.values())


def test_sprite_is_local_and_complete() -> None:
    sprite = (STATIC / "icons.svg").read_text(encoding="utf-8")
    assert "http" not in sprite.replace("http://www.w3.org/2000/svg", "")
    symbols = _symbols()
    # one per brick of the harness frame, the states, the person of « Demander » and the globe
    bricks = {
        "brain",
        "scroll",
        "disk",
        "bulb",
        "wrench",
        "plug",
        "book",
        "hook",
        "users",
        "layers",
        "compress",
        "updown",
    }
    assert bricks <= symbols
    assert {"check", "warn", "cross", "person", "globe"} <= symbols


def test_every_name_used_by_the_code_is_in_the_sprite() -> None:
    symbols = _symbols()
    used: set[str] = set()
    for path in STATIC.glob("*"):
        if path.suffix not in {".js", ".html"}:
            continue
        text = path.read_text(encoding="utf-8")
        used |= set(re.findall(r"#i-([^\"'`$\s)]+)", text))
        used |= set(re.findall(r"data-icon=\"([a-z-]+)\"", text))
        used |= set(
            re.findall(r"\b(?:pictoEl|iconEl)\(\s*\"[a-z0-9]+\",\s*[^,]+,\s*\"([a-z-]+)\"", text)
        )
        used |= set(
            re.findall(
                r"\b(?:picto|icon|prependIcon|prependPicto|setPicto)\(\s*(?:[A-Za-z.]+,\s*)?\"([a-z-]+)\"",
                text,
            )
        )
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    # the tables of names: briques, outils, hooks, acteurs, rangées de l'orchestration
    for table in (
        "BRICK_ICONS",
        "COMPONENT_ICONS",
        "TOOL_ICONS",
        "HOOK_ICONS",
        "ACTOR_STYLES",
        "TRIGGER_STYLES",
    ):
        block = re.search(rf"const {table} = (\{{.*?\}});", app, flags=re.S).group(1)
        used |= set(re.findall(r"\"([a-z-]+)\"", block)) - {
            "is-model",
            "is-harness",
            "is-user",
            "trigger-badge-model",
        }
    # every literal of an `icon:` value, ternaries and fallbacks included (`a ? "x" : "y"`), and
    # any character: a name that is not a word (an emoji, an arrow) must fail here, not render empty
    for value in re.findall(r"\bicon: ((?:[^,{\"\n]|\{[^}]*\}|\"[^\"]*\")+)", app):
        # not the operand of a comparison or the argument of a call (`kind === "compaction"`)
        for literal in re.finditer(r"\"([^\"]*)\"", value):
            if not re.search(r"(?:===?|\()\s*$", value[: literal.start()]):
                used.add(literal.group(1))
    # the markers of the wires (diagram.js `marker(x, y, name, class)`)
    used |= set(re.findall(r"\bmarker\([^\"()]*\"([^\"]*)\"", app))
    for lang in ("", "i18n/en/", "i18n/de/"):
        cloud = yaml.safe_load((CONTENT / f"{lang}cloud.yaml").read_text(encoding="utf-8"))
        warning = cloud["warning"]
        used |= set(warning["icons"].values())
        used |= {row["icon"] for row in warning["rows"].values()}
    used -= {"rag", "mcp", "tools"}  # keys that are not drawings (never in the tables above)
    assert used, "aucun nom trouvé : l'extraction est cassée"
    assert used <= symbols, f"noms absents du sprite : {sorted(used - symbols)}"


def test_css_marks_point_at_existing_files() -> None:
    names = set()
    for css in STATIC.glob("*.css"):
        names |= set(
            re.findall(r"url\(/static/icons/([a-z-]+)\.svg\)", css.read_text(encoding="utf-8"))
        )
    assert {"check", "warn", "cross", "globe"} <= names
    for name in names:
        svg = (STATIC / "icons" / f"{name}.svg").read_text(encoding="utf-8")
        assert "http" not in svg.replace("http://www.w3.org/2000/svg", "")
        assert 'viewBox="0 0 24 24"' in svg


def test_pictogram_is_aria_hidden_and_the_label_stays_written() -> None:
    icons_js = (STATIC / "icons.js").read_text(encoding="utf-8")
    assert 'setAttribute("aria-hidden", "true")' in icons_js
    assert 'setAttribute("focusable", "false")' in icons_js
    # the common bar: V4 takes the pictogram of « Modèles » away; each tool's is hidden from a
    # screen reader, beside its written word
    for page in ("index", "llm", "rag", "mcp", "security", "evaluation", "diagnostic"):
        html = (STATIC / f"{page}.html").read_text(encoding="utf-8")
        link = re.search(r'<a href="/diagnostic"[^>]*>(.*?)</a>', html, flags=re.S).group(1)
        tag = re.search(r'<a href="/diagnostic"[^>]*>', html).group(0)
        assert "data-icon" not in tag, page
        for button, word in (
            ("bar-log-toggle", "Activité"),
            ("glossary-toggle", "Glossaire"),
            ("display-menu-toggle", "Affichage"),
        ):
            face = re.search(rf'<button[^>]*id="{button}".*?</button>', html, flags=re.S).group(0)
            drawing = re.search(r'<svg class="ico[^>]*>', face).group(0)
            assert 'aria-hidden="true"' in drawing and 'focusable="false"' in drawing, page
            assert f">{word}</span>" in face, (page, button)
        assert link.strip() == "Modèles", page
    for lang, word in (("", "Modèles"), ("i18n/en/", "Models"), ("i18n/de/", "Modelle")):
        ui = yaml.safe_load((CONTENT / f"{lang}ui.yaml").read_text(encoding="utf-8"))
        assert ui["common"]["links"]["diagnostic"] == word


def test_the_person_of_ask_has_the_orange_of_to_confirm() -> None:
    css = (STATIC / "pages.css").read_text(encoding="utf-8")
    ask = re.search(r"\.ico-ask \{([^}]*)\}", css).group(1)
    mid = re.search(r"\.status-chip-mid \{([^}]*)\}", css).group(1)
    token = "var(--color-warning-line)"
    assert token in ask and token in mid
    security = (STATIC / "security.js").read_text(encoding="utf-8")
    assert 'ask: "person"' in security and "ico-ask" in security


def test_a_pictogram_does_not_change_the_line_height() -> None:
    css = (STATIC / "pages.css").read_text(encoding="utf-8")
    ico = re.search(r"\n\.ico \{([^}]*)\}", css).group(1)
    assert "width: 1.1em" in ico and "height: 1.1em" in ico  # the size of the line, not a font
    assert "vertical-align" in ico
    assert "stroke: currentColor" in ico  # the theme and the projection follow the text colour
