"""T5 (2026-12-30): the model menu of the bottom bar, its texts in the three languages and the
static contract of `model-menu.js`. The behaviour is played by the E2E scenario `model_menu`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "src" / "harness_lab" / "web" / "static"
LANGS = {
    "fr": ROOT / "content" / "ui.yaml",
    "en": ROOT / "content" / "i18n" / "en" / "ui.yaml",
    "de": ROOT / "content" / "i18n" / "de" / "ui.yaml",
}


def _source(name: str) -> str:
    return (STATIC / name).read_text(encoding="utf-8")


def _model(lang: str) -> dict:
    return yaml.safe_load(LANGS[lang].read_text(encoding="utf-8"))["main"]["model"]


def test_the_menu_s_groups_and_blocked_reason_in_every_language():
    said = {
        lang: [_model(lang)["menu"][k] for k in ("group_local", "group_network", "group_key")]
        for lang in LANGS
    }
    assert said["fr"] == [
        "Sur ce poste",
        "Réseau : le texte sort du poste",
        "À configurer : clé API manquante",
    ]
    assert said["en"] == [
        "On this workstation",
        "Network: the text leaves the workstation",
        "To set up: API key missing",
    ]
    assert said["de"] == [
        "Auf diesem Arbeitsplatz",
        "Netzwerk: Der Text verlässt den Arbeitsplatz",
        "Einzurichten: API-Schlüssel fehlt",
    ]
    assert _model("fr")["menu"]["loading"] == "Disponible après le chargement du modèle."


@pytest.mark.parametrize("lang", LANGS)
def test_every_text_of_the_menu_is_used_and_exists(lang):
    menu = _model(lang)["menu"]
    source = _source("model-menu.js") + _source("app.js")
    assert set(re.findall(r"main\.model\.menu\.([a-z_]+)", source)) == set(menu)
    for key in ("not_loaded", "gone", "already_active"):
        assert "{model}" in menu[key], key
    assert "{reason}" in menu["not_loaded"]
    assert all("{count}" in menu["found"][form] for form in ("one", "other"))
    # The two-step choice is gone, with its texts.
    assert not {"load", "choose", "open_table", "suffix_active"} & set(_model(lang))


def test_the_bar_has_a_button_and_no_second_step():
    html = _source("index.html")
    tag = re.search(r'<button[^>]*id="model-picker"[^>]*>', html)
    assert tag and 'type="button"' in tag.group(0)
    assert re.search(r'<div[^>]*id="model-menu" popover="manual">', html)
    # Outside the toolbar, whose arrows and projection sizes are not the menu's.
    assert html.index("</header>", html.index('class="top-bar"')) < html.index('id="model-menu"')
    for name in ("index.html", "app.js", "app.css", "toolbar.js"):
        assert "model-picker-apply" not in _source(name), name
    assert "#model-picker, #reset-button" in _source("toolbar.js")


def test_the_menu_is_a_filtered_listbox_written_as_text():
    source = _source("model-menu.js")
    for said in ('role: "combobox"', '"listbox"', '"option"', "aria-activedescendant"):
        assert said in source, said
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML", source)
    assert "https://" not in source and "http://" not in source
    assert "`/static/logos/${encodeURIComponent(item.logo)}`" in source


def test_a_missing_key_leads_to_its_field_on_the_models_page():
    assert "`/diagnostic#cle=${encodeURIComponent(card)}`" in _source("app.js")
    page = _source("diagnostic.html")
    assert "/^#cle=(.+)$/" in page
    assert "loadDiagnostic().then(openKeyFromHash).then(openStream);" in page
