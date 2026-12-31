"""U7: the page Évaluation's texts (`evaluation.*`, three languages), its modules' contract, and
what the Harnais keeps (the badge, « En faire un cas » leading to the tab)."""

from __future__ import annotations

import re

import pytest
import yaml

from harness_lab import config

STATIC = config.repo_root() / "src" / "harness_lab" / "web" / "static"
MODULES = ("evaluation.js", "evaluation-case.js", "evaluation-compare.js", "evaluation-ui.js")
SCRIPTS = {name: (STATIC / name).read_text(encoding="utf-8") for name in MODULES}
SCRIPT = "\n".join(SCRIPTS.values())
PAGE = (STATIC / "evaluation.html").read_text(encoding="utf-8")
LANGS = ("fr", "en", "de")
_VARIABLE = re.compile(r"\{(\w+)\}")
# The keys built at run time, with every value the server can send.
DYNAMIC = (
    [f"status.{s}" for s in ("never", "passed", "failed", "not_run", "running", "pending")]
    + [f"progress.{s}" for s in ("cancelled", "budget", "error")]
    + [f"result.actor.{a}" for a in ("model", "harness", "subagent")]
    + [f"compare.{s}" for s in ("before", "after", "fixed", "regressed")]
    + [f"compare.diff_{d}" for d in ("model", "system_prompt", "both")]
    + [f"compare.change.{c}" for c in ("regressed", "fixed", "unchanged", "not_run")]
    + [f"compare.end.{s}" for s in ("cancelled", "budget", "error")]
)


def _ui(lang: str) -> dict:
    return yaml.safe_load(config.content_file("ui.yaml", lang).read_text(encoding="utf-8"))


def _leaves(tree: dict, prefix: str = "") -> dict[str, str]:
    found: dict[str, str] = {}
    for key, value in tree.items():
        if isinstance(value, dict):
            found |= _leaves(value, f"{prefix}{key}.")
        else:
            found[prefix + key] = value
    return found


def _used_keys(known: set[str]) -> set[str]:
    """Every key the page names: a literal of its modules, an attribute of its HTML."""
    literals = set(re.findall(r'"([a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*)"', SCRIPT)) & known
    called = set(re.findall(r'\bte\(\s*"([a-z0-9_.]+)"', SCRIPT))
    page = set(re.findall(r'data-i18n(?:-[a-z-]+)?="evaluation\.([a-z0-9_.]+)"', PAGE))
    return literals | called | page | set(DYNAMIC)


@pytest.mark.parametrize("lang", LANGS)
def test_every_text_the_page_asks_for_exists_and_none_is_left_unused(lang):
    known = {re.sub(r"\.(one|other)$", "", key) for key in _leaves(_ui(lang)["evaluation"])}
    assert _used_keys(known) == known


@pytest.mark.parametrize("lang", ("en", "de"))
def test_the_translation_mirrors_the_french_keys_and_variables(lang):
    french, translated = (_leaves(_ui(code)["evaluation"]) for code in ("fr", lang))
    assert set(translated) == set(french)
    for key, value in translated.items():
        assert set(_VARIABLE.findall(value)) == set(_VARIABLE.findall(french[key])), (lang, key)


def test_every_plural_is_asked_with_its_count():
    plurals = {
        key.removesuffix(".one") for key in _leaves(_ui("fr")["evaluation"]) if key.endswith(".one")
    }
    assert plurals == {
        "list.provided",
        "list.clear_ask",
        "case.history",
        "progress.finished",
        "result.title",
        "result.mixed",
        "compare.fixed",
        "compare.regressed",
        "compare.uneven_note",
    }
    for key in plurals - {"compare.fixed", "compare.regressed"}:
        calls = re.findall(rf'te\("{re.escape(key)}", \{{([^}}]*)\}}', SCRIPT)
        assert calls and all(re.search(r"\bcount\b", call) for call in calls), key
    assert "te(`compare.${change}`, { count: count(change) })" in SCRIPT


def test_the_page_says_its_purpose_its_steps_and_what_a_launch_costs():
    french = _ui("fr")["evaluation"]
    assert french["title"] == "L'agent marche-t-il encore après un changement ?"
    assert [french["steps"][k] for k in ("run", "read", "compare")] == [
        "1. Lancer les cas",
        "2. Lire les échecs",
        "3. Changer une chose, comparer",
    ]
    assert french["settings"]["judge_value"] == "règles fixes sur le journal, sans LLM"
    assert french["launch_note"] == (
        "Lancer un cas vide la conversation de l'onglet Harnais. "
        "Votre configuration est rétablie à la fin."
    )
    assert list(french["compare"]["change"].values()) == [
        "régressé",
        "corrigé",
        "inchangé",
        "non lancé",
    ]
    positions = [PAGE.index(f'data-step="{n}"') for n in (1, 2, 3)]
    assert PAGE.index("evaluation.lede") < positions[0] < positions[1] < positions[2]
    # The three launches are described by that note.
    assert SCRIPTS["evaluation.js"].count('"aria-describedby", "ev-launch-note"') == 2


def test_the_session_state_has_its_label_in_the_event_log():
    assert _ui("fr")["main"]["log"]["session_states"]["agent_eval"] == "évaluation de l'agent"
    for lang in ("en", "de"):
        assert _ui(lang)["main"]["log"]["session_states"]["agent_eval"].strip()


# ---------- the modules' contract ----------


def test_the_data_never_go_through_html():
    for gone in ("innerHTML", "insertAdjacentHTML", "localStorage", "setInterval"):
        assert gone not in SCRIPT, gone
    assert "const POLL_MS = 1000;" in SCRIPT  # the next request leaves a second after the answer


def test_the_page_reuses_the_footprint_table_and_changes_only_the_window():
    assert 'from "./footprint-table.js"' in SCRIPTS["evaluation-case.js"]
    intentions = set(re.findall(r"/api/intentions/(\w+)", SCRIPT))
    assert intentions == {"stop", "context_window"}


def test_the_harness_keeps_the_badge_and_leads_to_the_tab():
    index = (STATIC / "index.html").read_text(encoding="utf-8")
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    badge = (STATIC / "agent-eval-badge.js").read_text(encoding="utf-8")
    assert "agent-eval-toggle" not in index and "Évaluer l'agent" not in index
    assert not (STATIC / "agent-eval.js").exists() and not (STATIC / "agent-eval.css").exists()
    assert 'import { caseBadge } from "./agent-eval-badge.js";' in app
    assert "if (turn.caseId) nodes.push(caseBadge(turn.caseId));" in app
    assert 'state?.state !== "agent_eval"' in app
    assert "`/evaluation?case=${encodeURIComponent(caseId)}`" in badge
    assert _ui("fr")["main"]["agent_case"]["form"]["open_view"] == "Ouvrir Évaluation"
    # The tab's « Changer » links: the model menu, the prompt's drawer.
    links = set(re.findall(r'"/\?open=(\w+)"', SCRIPT))
    assert links == {"model", "system_prompt"} and 'params.get("open")' in app
