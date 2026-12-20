"""Lot K (K1, 2026-12-21): end of turn announced, « Ce qui se clique », the Journal's empty text.

The behaviour is played by the E2E scenarios `clavier_lecteur` and `bar_journal`; here the
texts in the three languages and the contract between the scripts and the keys.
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


def _common(lang: str) -> dict:
    return yaml.safe_load(LANGS[lang].read_text(encoding="utf-8"))["common"]


@pytest.mark.parametrize("lang", LANGS)
def test_k1_texts_exist_in_every_language(lang):
    k1 = _common(lang)["k1_ui"]
    assert "{time}" in k1["turn_done"]
    for form in ("one", "other"):
        assert "{count}" in k1["blocks"][form] and "{hooks}" in k1["blocks"][form]
    rows = int(
        re.search(
            r"const CLICKABLE_ROWS = (\d+);", (STATIC / "site-nav.js").read_text(encoding="utf-8")
        ).group(1)
    )
    assert rows == 6  # ▸ line, question card, filter chip, glossary term, greyed button, pane chip
    clickable = k1["clickable"]
    assert clickable["title"].strip()
    for n in range(1, rows + 1):
        assert clickable[f"r{n}_name"].strip() and clickable[f"r{n}_what"].strip(), (lang, n)
    assert f"r{rows + 1}_name" not in clickable


def test_k1_texts_are_translated_not_copied():
    fr, en, de = (_common(lang)["k1_ui"] for lang in ("fr", "en", "de"))
    assert fr["clickable"]["title"] == "Ce qui se clique"
    assert en["clickable"]["title"] == "What can be clicked"
    assert de["clickable"]["title"] == "Was sich anklicken lässt"
    assert fr["turn_done"] != en["turn_done"] != de["turn_done"]
    for n in range(1, 7):
        assert (
            len(
                {
                    fr["clickable"][f"r{n}_what"],
                    en["clickable"][f"r{n}_what"],
                    de["clickable"][f"r{n}_what"],
                }
            )
            == 3
        )


def test_the_journal_empty_text_names_refusals_blocks_and_calls():
    assert _common("fr")["bar"]["log"]["empty"] == (
        "Les refus, blocages et appels de la séance apparaîtront ici."
    )
    for lang in ("en", "de"):
        assert _common(lang)["bar"]["log"]["empty"].strip()
    assert "refusals, blocks and calls" in _common("en")["bar"]["log"]["empty"]


def test_the_turn_summary_is_read_before_the_answer_of_a_completed_turn_only():
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "announce(turn, p.duration_ms);" in app
    assert re.search(r"turnNote\(turn\) \|\| \[turnSummary\(turn, durationMs\), turn\.text\]", app)
    summary = app[app.index("function turnSummary") :]
    summary = summary[: summary.index("\n}\n")]
    assert 'turn.status !== "completed" || durationMs == null) return null' in summary
    assert 's.payload.decision === "block"' in summary
    assert "allSteps(turn).filter(" in summary  # a sub-agent's block is counted too
    assert 't("common.k1_ui.turn_done"' in summary and 't("common.k1_ui.blocks"' in summary


def test_the_security_page_legend_is_untouched():
    # The memo is the shortcuts' dialog (site-nav.js); the legend of the Sécurité page stays.
    security = (STATIC / "security.js").read_text(encoding="utf-8")
    assert "k1_ui" not in security
