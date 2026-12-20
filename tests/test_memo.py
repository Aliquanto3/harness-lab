"""Lot H (H5): the session memo, a Markdown download with no conversation and no secret."""

from __future__ import annotations

import json
import re

import pytest
from fake_engine import FakeEngine, booted_session
from test_bricks import _client

from harness_lab import config, glossary
from harness_lab.models.cloud_base import CallCost, record_spend
from harness_lab.session.app_session import AppSession

PROMPT = "ZQXPROMPTMARKER7 que valent mes notes secretes ?"
ANSWER = "ZQXANSWERMARKER9 voici la reponse du faux fournisseur"
KEY = "sk-test-MEMOKEY-0123456789"


def _done(session: AppSession, scenario: str = "bare_llm") -> None:
    session.launch_scenario(scenario)
    session.join()
    session.send(PROMPT)
    session.join()


@pytest.fixture
def session():
    s = booted_session(FakeEngine(output=ANSWER))
    yield s
    s.close()


def _sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    current = ""
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:]
            out[current] = []
        elif current:
            out[current].append(line)
    return out


def test_an_empty_session_says_so_in_every_section(session):
    name, text = session.session_memo("fr")
    assert re.fullmatch(r"memo-seance-\d{4}-\d{2}-\d{2}\.md", name)
    sections = _sections(text)
    assert list(sections) == [
        "Scénarios faits",
        "Briques vues",
        "Termes rencontrés",
        "Coût de la séance",
    ]
    assert "Aucun scénario terminé pour l'instant." in sections["Scénarios faits"]
    assert "Aucune brique vue pour l'instant." in sections["Briques vues"]
    assert "Aucun terme du glossaire rencontré pour l'instant." in sections["Termes rencontrés"]
    assert "Aucun appel compté pour l'instant." in sections["Coût de la séance"]
    assert text.startswith("# Mémo de séance HarnessLab\n")
    assert "Programme complet (0 sur " in text


def test_a_done_scenario_gives_its_title_bricks_and_terms_and_nothing_said(session):
    config.api_keys_path().parent.mkdir(parents=True, exist_ok=True)
    config.api_keys_path().write_text(json.dumps({"provider:x": {"host": "h", "key": KEY}}))
    config.save_setting("note", f"{KEY} C:\\Users\\Secret\\dossier")
    _done(session, "bare_llm")
    name, text = session.session_memo("fr")
    scenario = session._scenarios.scenarios["bare_llm"]
    sections = _sections(text)
    assert f"- {scenario.title_text}" in sections["Scénarios faits"]
    assert "Programme complet (1 sur " in text
    # the terms the three blocks cite, with their definition, in the glossary's order
    terms = glossary.load_terms("fr")
    cited = [k for k in terms if k in glossary.cited_keys(scenario.visible_text)]
    assert cited and len(cited) >= 3  # brick, agent, harness, bare_llm
    expected = [f"- **{terms[k]['term']}** : {terms[k]['definition']}" for k in cited]
    assert [x for x in sections["Termes rencontrés"] if x] == expected
    # no marker of the conversation, no key, no path, no file name
    for forbidden in (
        PROMPT,
        ANSWER,
        "ZQXPROMPTMARKER7",
        "ZQXANSWERMARKER9",
        KEY,
        "Secret",
        "C:\\",
        "sk-",
    ):
        assert forbidden not in text, forbidden
    assert "[[" not in text  # no raw citation left
    assert name.endswith(".md")


def test_bricks_seen_are_those_of_the_done_scenarios_only(session):
    _done(session, "bare_llm")
    memory_scenario = session._scenarios.scenarios["short_memory"]
    _, text = session.session_memo("fr")
    bricks = [x for x in _sections(text)["Briques vues"] if x]
    labels = {f"- {session._label(b)}" for b in memory_scenario.bricks}
    assert memory_scenario.bricks and not labels & set(bricks)  # not done: not seen
    _done(session, "short_memory")
    _, text = session.session_memo("fr")
    bricks = [x for x in _sections(text)["Briques vues"] if x]
    assert labels <= set(bricks)
    assert len(bricks) == len(set(bricks))  # once each


def test_the_cost_is_the_spend_bilan(session):
    record_spend(CallCost(input_usd=0.0123, output_usd=0.0045, source="api"), 1.0)
    record_spend(CallCost(input_usd=0.0, output_usd=0.0, source="api"), 1.0)
    _, text = session.session_memo("fr")
    cost = [x for x in _sections(text)["Coût de la séance"] if x]
    assert "- Appels payants : 2, pour 0,0168 $ (entrée 0,0123 $, sortie 0,0045 $)." in cost
    assert not any("Aucun appel" in x for x in cost)


def test_the_memo_follows_the_language_in_the_three_languages(session):
    _done(session, "bare_llm")
    titles = {}
    for lang, heading, none in (
        ("en", "## Scenarios done", "No glossary term met yet."),
        ("de", "## Erledigte Szenarien", "Noch kein Begriff"),
        ("fr", "## Scénarios faits", "Aucun terme"),
    ):
        name, text = session.session_memo(lang)
        assert heading in text and none not in text
        titles[lang] = (name.split("-")[1], session._scenarios.scenarios["bare_llm"].title_text)
        for forbidden in (PROMPT, ANSWER):
            assert forbidden not in text
        assert re.search(r"\d{4}-\d{2}-\d{2}\.md$", name)
    assert [titles[k][0] for k in ("en", "de", "fr")] == ["session", "sitzung", "seance"]
    en = session.session_memo("en")[1]
    de = session.session_memo("de")[1]
    assert "Full programme (1 of " in en and "Gesamtprogramm (1 von " in de
    assert "- **" in en and "**:" in en  # the English terms, from the translated glossary
    en_title = session.session_memo("en")[1]
    assert (
        session._scenarios.scenarios["bare_llm"].title_text not in en_title
    )  # the scenario is translated


def test_an_empty_session_in_english_and_german(session):
    _, en = session.session_memo("en")
    _, de = session.session_memo("de")
    assert "No scenario finished yet." in en and "No call counted yet." in en
    assert "Noch kein Szenario abgeschlossen." in de and "Noch kein Aufruf gezählt." in de
    assert "none of your questions" in en and "keinen Dateipfad" in de


def test_an_unknown_language_gives_the_sessions_own(session):
    assert session.session_memo("xx") == session.session_memo(None)


def test_the_route_downloads_the_memo_as_a_markdown_attachment(session):
    _done(session, "bare_llm")
    client = _client(session)
    response = client.get("/api/memo")
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/markdown; charset=utf-8"
    disposition = response.headers["content-disposition"]
    assert re.fullmatch(r'attachment; filename="memo-seance-\d{4}-\d{2}-\d{2}\.md"', disposition)
    assert PROMPT not in response.text and ANSWER not in response.text
    assert "## Scénarios faits" in response.text
    english = client.get("/api/memo", params={"lang": "en"})
    assert "## Scenarios done" in english.text
    assert 'filename="memo-session-' in english.headers["content-disposition"]
    assert client.get("/api/memo", params={"lang": "xx"}).text.startswith("# Mémo")


def test_the_memo_is_built_from_the_state_and_writes_nothing(session, tmp_path):
    _done(session, "bare_llm")
    before = sorted(p.name for p in config.data_dir().rglob("*"))
    session.session_memo("fr")
    assert sorted(p.name for p in config.data_dir().rglob("*")) == before
