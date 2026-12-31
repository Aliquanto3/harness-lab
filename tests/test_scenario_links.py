"""Lot A (A4): the bridges from the programme to the workshops (`further_links`, the RAG card's
`workshop_link`) aim at routes the web app serves, in the three languages."""

from __future__ import annotations

import pytest
import yaml
from test_web_app import _build, _client

from harness_lab import config
from harness_lab.bricks.contract import load_brick_content
from harness_lab.scenarios import ScenariosContent

LANGS = ("fr", "en", "de")
EXPECTED = {
    "bare_llm": "/llm",
    "rag": "/rag",
    "mcp_full": "/mcp",
    "hooks": "/security",
    "injection_doc": "/security",  # E1
    "lethal_trio": "/security",
    "eval_suite": "/evaluation",  # U7
    "eval_compare": "/evaluation",
}


def _routes(app) -> set[str]:
    return {r.path for r in app.routes if "GET" in (getattr(r, "methods", None) or ())}


def _scenarios(lang: str) -> ScenariosContent:
    path = config.content_file("scenarios.yaml", lang)
    return ScenariosContent.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


@pytest.mark.parametrize("lang", LANGS)
def test_every_declared_link_aims_at_a_served_route(monkeypatch, tmp_path, lang):
    routes = _routes(_build(monkeypatch, tmp_path))
    declared = {
        sid: [link.href for link in s.further_links]
        for sid, s in _scenarios(lang).scenarios.items()
    }
    assert {sid: hrefs for sid, hrefs in declared.items() if hrefs} == {
        sid: [href] for sid, href in EXPECTED.items()
    }
    for hrefs in declared.values():
        for href in hrefs:
            assert href in routes, href
    card = load_brick_content("rag", lang).workshop_link
    assert card is not None and card.href == "/rag" and "/rag" in routes
    assert card.label_text


def test_labels_are_translated_and_addresses_identical():
    labels = {
        lang: _scenarios(lang).scenarios["bare_llm"].further_links[0].label_text for lang in LANGS
    }
    assert labels == {
        "fr": "Atelier LLM",
        "en": "LLM workshop",
        "de": "LLM-Werkstatt",
    }
    card_labels = {lang: load_brick_content("rag", lang).workshop_link.label_text for lang in LANGS}
    assert card_labels == {"fr": "Atelier RAG", "en": "RAG workshop", "de": "RAG-Werkstatt"}
    assert _scenarios("fr").scenarios["hooks"].further_links[0].label_text == "Page Sécurité"
    for lang in LANGS:
        assert [link.href for link in _scenarios(lang).scenarios["mcp_full"].further_links] == [
            "/mcp"
        ]


def test_payload_transmits_the_links():
    entry = {e["id"]: e for m in _scenarios("fr").payload()["modules"] for e in m["scenarios"]}
    assert entry["bare_llm"]["further_links"] == [{"label_text": "Atelier LLM", "href": "/llm"}]
    assert entry["reasoning"]["further_links"] == []


@pytest.mark.parametrize("path", ["/llm", "/rag", "/mcp", "/security", "/evaluation"])
def test_each_workshop_links_back_to_the_harness(monkeypatch, tmp_path, path):
    # The way back is the navigation's « Harnais » link (site-nav, the same on every page).
    page = _client(_build(monkeypatch, tmp_path)).get(path).text
    assert '<a href="/">Harnais</a>' in page
