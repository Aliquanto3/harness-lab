"""Story B2 (2026-12-19): one name per object in the visible texts, the bottom bar named as such.

The lexicon is in `_bmad-output/specs/spec-harness-lab-audit-externe-2026-12/lexique.md`; the
banned names are checked here in the values of every `content/**/*.yaml` (fr, and the en and de
overlays), and in the pages' HTML. The fictional RAG corpora (`content/corpus`, `demo_files`)
and the recorded MCP snapshots are not visible interface texts and are not read.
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

# (language, pattern, why). Case-insensitive.
BANNED = [
    ("fr", r"page d.accueil", "« Harnais » : l'écran principal"),
    ("fr", r"barre haute", "les commandes du modèle et de l'évaluation sont dans la barre du bas"),
    ("fr", r"atelier recherche documentaire", "« Atelier RAG »"),
    (
        "fr",
        r"plafond de (la )?s(éance|ession)",
        "« plafond de dépense » (argent) ≠ « plafond d'appels »",
    ),
    ("fr", r"« Comparer »|>\s*Comparer\s*<", "trois « Comparer » : tours, réglages, exécutions"),
    ("en", r"home page", "« Harness » : the main screen"),
    ("en", r"document search workshop", "« RAG workshop »"),
    ("en", r"session'?s? cap", "« spending cap » (money) ≠ « call limit » (calls)"),
    ("en", r"“Compare”", "three « Compare »: turns, settings, runs"),
    ("de", r"Startseite", "« Harness » : der Hauptbildschirm"),
    ("de", r"Werkstatt Dokumentensuche", "« RAG-Werkstatt »"),
    ("de", r"Sitzungslimit|(?<!ausgaben)obergrenze der Sitzung", "« Ausgabenobergrenze » (Geld)"),
    ("de", r"„Vergleichen“", "drei « Vergleichen »: Runden, Einstellungen, Läufe"),
]
# K6: Anaël validated this sentence of « La facture » word for word (2027-01-02, point 7).
VALIDATED = "Le plafond de la séance bloque les appels payants une fois atteint."
# The top bar holds « Dépense » and « Journal »; the bottom bar holds everything else.
TOP_BAR = {
    "fr": re.compile(r"barre du haut", re.I),
    "en": re.compile(r"top bar", re.I),
    "de": re.compile(r"obere Leiste", re.I),
}
TOP_BAR_OK = {
    "fr": re.compile(r"«\s*(Dépense|Activité)"),
    "en": re.compile(r"[“«]\s*(Spend|Activity)\b"),
    "de": re.compile(r"[„«]\s*(Ausgaben|Aktivität)"),
}
SKIPPED = ("corpus", "demo_files", "mcp_snapshots", "i18n")


def _strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from _strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from _strings(value)


def _texts(lang: str) -> list[tuple[str, str]]:
    base = CONTENT if lang == "fr" else CONTENT / "i18n" / lang
    files = sorted(
        path
        for path in base.rglob("*.yaml")
        if not set(path.relative_to(base).parts[:-1]) & set(SKIPPED)
    )
    out = []
    for path in files:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        out += [(path.relative_to(ROOT).as_posix(), s) for s in _strings(data)]
    return out


def _html(page: str) -> str:
    text = (STATIC / f"{page}.html").read_text(encoding="utf-8")
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_banned_names_are_gone_from_the_visible_texts(lang):
    texts = _texts(lang)
    assert len(texts) > 1000  # the scan reads something
    found = [
        f"{where}: {pattern!r} ({why}) in {text[:80]!r}"
        for code, pattern, why in BANNED
        if code == lang
        for where, text in texts
        if re.search(pattern, text.replace(VALIDATED, ""), re.I)
    ]
    assert not found, "\n".join(found[:10])


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_top_bar_only_names_what_is_in_it(lang):
    bad = [
        f"{where}: {text[:100]!r}"
        for where, text in _texts(lang)
        if TOP_BAR[lang].search(text) and not TOP_BAR_OK[lang].search(text)
    ]
    assert not bad, "\n".join(bad[:10])


def test_the_pages_html_has_no_banned_name():
    for page in PAGES:
        html = _html(page)
        for lang, pattern, why in BANNED:
            if lang == "fr":
                assert not re.search(pattern, html, re.I), (page, pattern, why)


@pytest.mark.parametrize("page", PAGES)
def test_each_page_has_its_own_meta_description(page):
    html = _html(page)
    found = re.findall(r'<meta name="description" content="([^"]+)"', html)
    assert len(found) == 1 and len(found[0]) > 40
    assert f'data-i18n-content="common.b2_ui.meta.{page}"' in html
    others = {re.findall(r'<meta name="description" content="([^"]+)"', _html(p))[0] for p in PAGES}
    assert len(others) == len(PAGES)  # one description per page, none shared


def test_the_models_link_has_a_tooltip_on_every_page():
    for page in PAGES:
        link = re.search(r'<a href="/diagnostic"[^>]*>', _html(page)).group(0)
        assert (
            'title="Modèles : ' in link
            and 'data-i18n-title="common.b2_ui.diagnostic_title"' in link
        )


def test_the_bottom_bar_is_a_named_toolbar():
    """B2 named it « Barre du bas : … » (a region); D3 made it a real `role="toolbar"`, with the
    arrow keys of `toolbar.js`: the name stays."""
    html = _html("index")
    tag = re.search(r'<header class="top-bar"[^>]*>', html).group(0)
    assert 'role="toolbar"' in tag and 'role="region"' not in tag
    assert re.search(r'aria-label="Barre du bas : [^"]{10,}"', tag)
    assert 'data-i18n-aria-label="common.b2_ui.toolbar_label"' in tag


# D4: one name per journal. Bar button « Activité », event log « Journal des événements »,
# security page « Journal de sécurité », hook file « Journal d'audit ».
JOURNALS = {
    "fr": {
        "bar": "Activité",
        "events": "Journal des événements",
        "security": "Journal de sécurité",
    },
    "en": {"bar": "Activity", "events": "Event log", "security": "Security journal"},
    "de": {"bar": "Aktivität", "events": "Ereignisprotokoll", "security": "Sicherheitsprotokoll"},
}


def _ui(lang: str) -> dict:
    base = CONTENT if lang == "fr" else CONTENT / "i18n" / lang
    return yaml.safe_load((base / "ui.yaml").read_text(encoding="utf-8"))


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_each_journal_has_its_own_name(lang):
    ui = _ui(lang)
    names = JOURNALS[lang]
    assert ui["common"]["bar"]["log"]["label"] == names["bar"]
    assert ui["main"]["log"]["label"] == names["events"]
    assert ui["security"]["journal"]["title"] == names["security"]
    assert ui["security"]["path"]["journal"]["title"] == names["security"]
    assert len({*names.values(), ui["main"]["audit"]["title"]}) == 4  # four objects, four names
    for text in (ui["common"]["bar"]["log"]["aria_label"]["other"],):
        assert text.startswith(names["bar"] + ",")


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_the_bar_link_says_where_it_goes(lang):
    link = _ui(lang)["common"]["bar"]["log"]["all_link"]
    assert JOURNALS[lang]["security"].split()[-1].lower() in link.lower()
    page = {"fr": "Sécurité", "en": "Security", "de": "Sicherheit"}[lang]
    assert page in link
    assert link != {"fr": "Tout le journal", "en": "Whole log", "de": "Gesamtes Protokoll"}[lang]


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_no_bare_journal_names_the_top_bar_button(lang):
    banned = {
        "fr": r"«\s*Journal\s*»",
        "en": r"[“«]\s*Log\s*[”»]",
        "de": r"[„«]\s*Protokoll\s*[“»]",
    }
    found = [w for w, t in _texts(lang) if re.search(banned[lang], t)]
    assert not found, found
    if lang == "fr":  # index.html's fallback text belongs to D2's file: aligned with the merge
        for page in PAGES:
            if page != "index":
                assert ">Journal<" not in _html(page)
