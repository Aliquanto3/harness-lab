"""Story B5b (audit externe, Mo-02 et S-06): a missing optional component says one plain
sentence to the learner; the `uv sync …` command travels apart (`install_command`) and the web
folds it in a « Pour l'installateur » detail. Nothing is cut out of a sentence by a regex."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml
from fake_engine import FakeEngine, booted_session

from harness_lab import config
from harness_lab.guardrails import availability
from harness_lab.messages import KeyedError, Message, Said, install_command, load_messages
from harness_lab.trace import journal

CONTENT = config.repo_root() / "content"
STATIC = config.repo_root() / "src" / "harness_lab" / "web" / "static"
LANGUAGES = ("fr", "en", "de")


def test_no_learner_text_contains_the_command() -> None:
    """fr, en, de: no value of any content file (messages, ui, scenarios, workshops…) names
    `uv sync`: the command lives in the code and comes out through `install_command`."""
    offenders = [
        str(path.relative_to(CONTENT))
        for path in sorted(CONTENT.rglob("*.yaml"))
        if "uv sync" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []
    for lang in LANGUAGES:
        assert [k for k, v in load_messages(lang).items() if "uv sync" in str(v)] == []


@pytest.mark.parametrize("lang", LANGUAGES)
def test_the_missing_component_sentence_is_plain_and_the_command_apart(lang: str) -> None:
    missing = availability.missing_fr()
    reason = Message("guardrails.missing", command=availability.INSTALL_COMMAND)
    text = reason.render(lang)
    assert "uv sync" not in text and "--extra" not in text and "`" not in text
    assert install_command(reason) == "uv sync --extra guardrails --inexact"
    assert (missing is None) or install_command(missing) == "uv sync --extra guardrails --inexact"
    if lang == "fr":
        assert text.startswith("Non installés sur ce poste : demandez à votre formateur.")


def test_install_command_reads_data_not_text() -> None:
    nested = Message("compression.missing", version="0.38.0", command="uv sync --extra compression")
    assert install_command(nested) == "uv sync --extra compression"
    assert install_command(Said(nested, "en")) == "uv sync --extra compression"
    assert install_command(KeyedError(nested)) == "uv sync --extra compression"
    wrapper = Message("session.unavailable", reason=nested)
    assert install_command(wrapper) == "uv sync --extra compression"
    # not an install command (an MCP server's), a plain text, nothing at all
    assert install_command(Message("mcp.stdio" if False else "common.verbatim", text="x")) is None
    assert install_command("Installez avec `uv sync --extra compression`") is None
    assert install_command(None) is None


def _bricks(session) -> list[dict]:
    session.join()
    changed = [e for e in journal.get_journal().all_events() if e.kind == "bricks_changed"]
    return changed[-1].payload["bricks"]


def test_payload_carries_the_command_beside_the_sentence_and_only_when_missing() -> None:
    session = booted_session(FakeEngine(output="ok"))
    session._guardrails_missing = availability.missing_fr() or Message(
        "guardrails.missing", command=availability.INSTALL_COMMAND
    )
    session.set_brick("guardrails", True)
    brick = next(b for b in _bricks(session) if b["id"] == "guardrails")
    assert brick["install_command"] == "uv sync --extra guardrails --inexact"
    assert "uv sync" not in brick["reason_text"]
    cards = brick["guardrails"]
    assert len(cards) == 3
    assert all(c["install_command"] == "uv sync --extra guardrails --inexact" for c in cards)
    assert all("uv sync" not in c["install_text"] for c in cards)

    session._guardrails_missing = None  # installed: no detail anywhere
    session._emit_bricks()
    brick = next(b for b in _bricks(session) if b["id"] == "guardrails")
    assert brick["install_command"] is None
    assert all(c.get("install_command") is None for c in brick["guardrails"])


def test_the_summary_is_translated_and_the_web_folds_the_command() -> None:
    summaries = {}
    for lang, name in (("fr", "ui.yaml"), ("en", "i18n/en/ui.yaml"), ("de", "i18n/de/ui.yaml")):
        tree = yaml.safe_load((CONTENT / name).read_text(encoding="utf-8"))
        summaries[lang] = tree["common"]["b5b_installer_summary"]
    assert summaries == {
        "fr": "Pour l'installateur",
        "en": "For the installer",
        "de": "Für den Installateur",
    }
    hint = (STATIC / "install-hint.js").read_text(encoding="utf-8")
    assert "common.b5b_installer_note" in hint  # where to run it, why `--inexact`
    assert 'createElement("details")' in hint and 'createElement("code")' in hint
    assert "if (!command) return null" in hint  # installed component: no detail
    assert re.search(r"\.open\s*=|setAttribute\(\"open\"", hint) is None  # closed by default
    for page in ("app.js", "rag.js", "rag-tree.js", "security.js"):
        assert "installDetails(" in (STATIC / page).read_text(encoding="utf-8"), page


def test_content_texts_for_the_other_languages_have_no_command() -> None:
    for lang in ("en", "de"):
        for path in sorted(Path(CONTENT / "i18n" / lang).rglob("*.yaml")):
            assert "uv sync" not in path.read_text(encoding="utf-8"), path.name


def test_one_command_per_extra_shown_as_the_app_runs_it(monkeypatch) -> None:
    """Review of B5b: the detail shows the very command the brick's « Installer » runs (one
    source, `harness_lab.extras`), and every command keeps the other extras (`--inexact`)."""
    import subprocess

    from harness_lab import extras, greenops
    from harness_lab.compression import headroom_adapter
    from harness_lab.rag import lab as rag_lab
    from harness_lab.trace import otel

    shown = {
        "compression": headroom_adapter.INSTALL_COMMAND,
        "greenops": greenops.INSTALL_COMMAND,
        "guardrails": availability.INSTALL_COMMAND,
        "rag-alt": rag_lab.INSTALL_COMMAND,
        "decision": rag_lab.DECISION_INSTALL_COMMAND,
        "otel": otel.INSTALL_COMMAND,
    }
    for extra, command in shown.items():
        assert command == f"uv sync --extra {extra} --inexact", extra
    assert extras.install_command("compression", "otel") == (
        "uv sync --extra compression --extra otel --inexact"
    )

    calls: list[list[str]] = []

    def fake_run(args, **kw):
        calls.append(args)
        return subprocess.CompletedProcess(args, 1, "", "refused")

    monkeypatch.setattr("harness_lab.session.app_session.subprocess.run", fake_run)
    session = booted_session(FakeEngine(output="ok"))
    session._guardrails_missing = Message(
        "guardrails.missing", command=availability.INSTALL_COMMAND
    )
    session._run_install_extra(None)
    [args] = calls
    assert ["uv", *args[1:]][: len(availability.INSTALL_COMMAND.split())] == (
        availability.INSTALL_COMMAND.split()
    )
    assert args[-1] == "--no-install-project"  # only for a run while HarnessLab is open
