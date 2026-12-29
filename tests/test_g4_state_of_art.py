"""G4 (audit externe 2026-12): the seven state-of-the-art sheets of the « Fiches » tab.

Declared content: every fact has an https URL and a date, nothing is left « to confirm », and no
sheet presents the MCP handshake as mandatory.
"""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from harness_lab import config
from harness_lab.rag import sheets
from harness_lab.session.app_session import AppSession
from harness_lab.session.diagnostic import DiagnosticSession
from harness_lab.web.app import create_app

LANGS = ("fr", "en", "de")
IDS = [
    "a2a_mcp",
    "planning",
    "computer_use",
    "identity_trust",
    "memory_poisoning",
    "model_effort",
    "cost_per_success",
]
TO_CONFIRM = re.compile(
    r"à confirmer|to be confirmed|to confirm|zu bestätigen|noch zu klären", re.I
)
# Words of the MCP handshake and of a mandatory reading of it.
MANDATORY = re.compile(
    r"(must|doit|muss|required|obligatoire|erforderlich|pflicht)[^.]{0,60}(initialize|handshake|poignée)"
    r"|(initialize|handshake|poignée)[^.]{0,60}(must|doit|muss|required|obligatoire|erforderlich)",
    re.I,
)


def _all_text(art) -> list[str]:
    out = [art.group_title_text, art.hint_text, art.facts_title_text, art.shows_title_text]
    for s in art.sheets:
        out += [s.title_text, s.body_text, s.shows_text, *(f.text for f in s.facts)]
    return out


@pytest.mark.parametrize("lang", LANGS)
def test_seven_sheets_each_with_dated_sourced_facts(lang):
    art = sheets.load_sheets(lang).g4_state_of_art
    assert [s.id for s in art.sheets] == IDS
    assert art.consulted_on == "2026-12-20"
    for s in art.sheets:
        assert 3 <= len(re.findall(r"[.!?](?:\s|$)", s.body_text)) <= 6, s.id
        for fact in s.facts:
            assert fact.url.startswith("https://"), fact.url
            assert re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", fact.date), fact.date
            if not fact.published:
                assert fact.date == art.consulted_on, fact.url


def test_the_facts_are_the_same_in_the_three_languages():
    def keys(lang):
        art = sheets.load_sheets(lang).g4_state_of_art
        return [(s.id, [(f.url, f.date, f.published) for f in s.facts]) for s in art.sheets]

    assert keys("en") == keys("fr") == keys("de")


@pytest.mark.parametrize("lang", LANGS)
def test_nothing_is_left_to_confirm_and_the_handshake_is_never_mandatory(lang):
    for text in _all_text(sheets.load_sheets(lang).g4_state_of_art):
        assert not TO_CONFIRM.search(text), text
        assert not MANDATORY.search(text), text


@pytest.mark.parametrize("lang", LANGS)
def test_the_unconfirmed_facts_are_left_out(lang):
    blob = " ".join(_all_text(sheets.load_sheets(lang).g4_state_of_art))
    banned = ("Operator", "Agentic AI Foundation", "AAIF", "WorkBench", "LangGraph")
    banned += {"fr": ("12 mars",), "en": ("March 12",), "de": ("12. März",)}[lang]
    for word in banned:
        assert word not in blob


@pytest.mark.parametrize("lang", LANGS)
def test_the_mcp_sheet_points_to_the_dated_box_of_the_workshop(lang):
    a2a = next(s for s in sheets.load_sheets(lang).g4_state_of_art.sheets if s.id == "a2a_mcp")
    assert "2026" in a2a.shows_text and "notifications/initialized" in a2a.shows_text
    assert "2025-11-25" not in a2a.shows_text  # the workshop's version is not frozen here


def test_the_mcp_facts_follow_the_verified_table_of_the_spec():
    a2a = next(s for s in sheets.load_sheets("fr").g4_state_of_art.sheets if s.id == "a2a_mcp")
    by_url = {f.url: f for f in a2a.facts}
    assert by_url["https://modelcontextprotocol.io/specification/versioning"].date == "2026-07-28"
    changelog = by_url["https://modelcontextprotocol.io/specification/2026-07-28/changelog"]
    assert "retirés" in changelog.text and "server/discover" in changelog.text


@pytest.mark.parametrize("lang", LANGS)
def test_the_listing_and_the_page_serve_the_sheets(lang):
    session = AppSession(config.Config(values={"language": lang}))
    app = create_app(
        DiagnosticSession(session.cfg, port=8421), port=8421, version="t", app_session=session
    )
    client = TestClient(app, base_url="http://127.0.0.1:8421")
    body = client.get("/api/rag_lab/sheets").json()
    assert [s["id"] for s in body["state_of_art"]["sheets"]] == IDS
    js = (config.repo_root() / "src/harness_lab/web/static/rag-sheets.js").read_text("utf-8")
    # S31: the sheets become buttons of the grid (`allSheets`), and their type has its own drawing.
    assert "state_of_art" in js and '(art?.sheets ?? []).map((a) => ({ type: "art"' in js
    assert 'if (type === "art") {' in js and "artNodes(art, sheet)" in js
    for field in ("body_text", "shows_text", "facts", "published_text", "undated_text"):
        assert field in js, field
