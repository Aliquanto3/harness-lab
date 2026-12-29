"""Story S13 (after B5b): no command reaches the screen. A missing optional component says one
plain sentence, names its extra apart (`missing_extra`) and gets « Installer (n Mo) »."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from fake_engine import FakeEngine, booted_session

from harness_lab import config, extras
from harness_lab.messages import KeyedError, Message, Said, load_messages, missing_extra
from harness_lab.trace import journal

CONTENT = config.repo_root() / "content"
STATIC = config.repo_root() / "src" / "harness_lab" / "web" / "static"
LANGUAGES = ("fr", "en", "de")


def test_no_learner_text_contains_a_command() -> None:
    """fr, en, de: no value of any content file names `uv sync`."""
    offenders = [
        str(path.relative_to(CONTENT))
        for path in sorted(CONTENT.rglob("*.yaml"))
        if "uv sync" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []
    for lang in LANGUAGES:
        messages = load_messages(lang)
        assert [k for k, v in messages.items() if "uv sync" in str(v)] == []
        assert "{command}" not in messages["other_models.reasons.extra_missing"]


def test_no_page_script_writes_a_command() -> None:
    for path in sorted(Path(STATIC).glob("*.js")):
        text = path.read_text(encoding="utf-8")
        assert "install_command" not in text and "b5b_installer" not in text, path.name
    hint = (STATIC / "install-hint.js").read_text(encoding="utf-8")
    assert "uv sync" not in hint and 'createElement("code")' not in hint
    for page in ("app.js", "rag.js", "rag-tree.js"):
        assert "installParts(" in (STATIC / page).read_text(encoding="utf-8"), page
    ui = yaml.safe_load((CONTENT / "ui.yaml").read_text(encoding="utf-8"))
    assert "b5b_installer_summary" not in ui["common"]


@pytest.mark.parametrize(
    ("lang", "start", "label"),
    [
        ("fr", "Non installés sur ce poste.", "Installer (500 Mo)"),
        ("en", "Not installed on this workstation.", "Install (500 MB)"),
        ("de", "Auf diesem Rechner nicht installiert.", "Installieren (500 MB)"),
    ],
)
def test_the_missing_component_sentence_is_plain_and_the_button_says_its_size(
    lang: str, start: str, label: str
) -> None:
    text = Message("guardrails.missing", extra="guardrails").render(lang)
    assert text.startswith(start) and "`" not in text and "--extra" not in text
    assert Message("install_extra.label", size=500).render(lang) == label


def test_missing_extra_reads_data_not_text() -> None:
    nested = Message("compression.missing", version="0.38.0", extra="compression")
    assert missing_extra(nested) == "compression"
    assert missing_extra(Said(nested, "en")) == "compression"
    assert missing_extra(KeyedError(nested)) == "compression"
    assert missing_extra(Message("session.unavailable", reason=nested)) == "compression"
    assert missing_extra(Message("common.verbatim", text="x")) is None
    assert missing_extra("Installez avec `uv sync --extra compression`") is None
    assert missing_extra(None) is None


def test_the_sizes_are_those_of_the_installation_guide() -> None:
    assert extras.EXTRAS_MB == {
        "compression": 285,
        "guardrails": 500,
        "rag-alt": 390,
        "greenops": 150,
        "decision": 100,
        "otel": 5,
    }
    guide = (config.repo_root() / "docs" / "installation.md").read_text(encoding="utf-8")
    for extra, size in extras.EXTRAS_MB.items():
        [row] = [line for line in guide.splitlines() if line.startswith(f"| `{extra}` |")]
        assert f"{size} Mo" in row, extra


def _bricks(session) -> list[dict]:
    session.join()
    changed = [e for e in journal.get_journal().all_events() if e.kind == "bricks_changed"]
    return changed[-1].payload["bricks"]


def test_payload_carries_the_offer_only_when_missing() -> None:
    session = booted_session(FakeEngine(output="ok"))
    session._guardrails_missing = Message("guardrails.missing", extra="guardrails")
    session.set_brick("guardrails", True)
    brick = next(b for b in _bricks(session) if b["id"] == "guardrails")
    assert brick["install"] == {
        "extra": "guardrails",
        "label_text": "Installer (500 Mo)",
        "source_text": "Téléchargé depuis PyPI (pypi.org) et GitHub (github.com, modèle français "
        "de spaCy), à votre clic seulement.",
        "notice_text": None,
        "cause_text": None,
        "restart": False,
    }
    cards = brick["guardrails"]
    assert len(cards) == 3 and all("install_command" not in c for c in cards)

    session._guardrails_missing = None  # installed: no button
    session._emit_bricks()
    brick = next(b for b in _bricks(session) if b["id"] == "guardrails")
    assert brick["install"] is None
