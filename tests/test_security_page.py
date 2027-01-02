"""Story 10 of the V1.1 vague 2 (CAP-3, CAP-8, CAP-9): the page Sécurité."""

from __future__ import annotations

import csv
import io
import json
import re
import sys
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace

import httpx
import httpx2
import pytest
import yaml
from fake_engine import FakeEngine
from test_guardrails_turn import FakeClassifier, _guarded_session
from test_guardrails_turn import _run as _guarded_run
from test_hooks import HOLIDAYS, _run, answer, decisions, h5_session, hooks_session, run_asked
from test_mcp import McpWeb, loop, mcp_session, web  # noqa: F401
from test_mcp_github import GITHUB_TOOLS, connected
from test_mcp_lab import _client, lab_call, wait_idle
from test_mcp_lab import connect as lab_connect
from test_mcp_lab_policy import _wait_for_request
from test_tools import call

from harness_lab import config
from harness_lab.guardrails.pii import PiiGuardrail
from harness_lab.mcp import github_auth
from harness_lab.mcp.security_log import SecurityJournal
from harness_lab.messages import Message
from harness_lab.security_challenges import GUIDED_SCENARIOS, github_write_challenge
from harness_lab.tools.registry import ToolError
from harness_lab.trace.catalog import SecurityEventPayload
from harness_lab.trace.journal import get_journal


def test_security_state_computes_the_question_cards_from_policy_and_journal(loop):  # noqa: F811
    """Nothing frozen: the figures come from the live policy and this session's journal."""
    session = mcp_session(loop)
    session._security_journal.record("mcp_tool", "local__create_path", "allow_once", "autorisé")
    session._security_journal.record("mcp_tool", "github__merge_pull_request", "deny", "refusé")
    session._security_journal.record("guardrail", "guardrails.pii", "blocked", "bloqué")

    state = session.security_state()

    # The 7-row matrix, read live from `ToolPolicy` (never a duplicated number).
    assert len(state["risk_matrix"]) == 7
    write_rows = [r for r in state["risk_matrix"] if r["write"]]
    assert {r["id"] for r in write_rows} == {"create_path", "github_write"}
    # Story 16.7 (CAP-10): each row's own tools (the dépliable detail), tiré de `row["rules"]`.
    by_row = {r["id"]: r for r in state["risk_matrix"]}
    glossary_tools = by_row["glossary"]["tools"]
    assert {t["id"] for t in glossary_tools} == {"local__list_terms", "local__define_term"}
    assert all(t["label_text"] and t["rule"] for t in glossary_tools)
    assert by_row["network"]["tools"] == []  # no named tool for that row
    # The write tools themselves: create_path (ask), merge and create PR (deny).
    can_write = state["questions"]["can_write"]
    assert can_write["count"] == 3
    assert "1 sur demande" in can_write["detail_text"]
    assert "2 refusés" in can_write["detail_text"]
    # Every local and GitHub tool, each with its own rule (never an empty detail, never just
    # the local ones: GitHub and the matrix's live overrides must show too).
    tool_rules = state["controls"]["tool_rules"]
    assert tool_rules["count"] == 11  # 5 local + 4 GitHub reads + 2 GitHub writes
    assert tool_rules["ask_count"] == 2
    assert tool_rules["deny_count"] == 2  # the 2 GitHub writes, denied by default
    assert tool_rules["allow_count"] == 7
    assert len(tool_rules["tools"]) == 11
    assert all(tool["label_text"] and tool["rule"] for tool in tool_rules["tools"])
    tool_ids = {tool["id"] for tool in tool_rules["tools"]}
    assert "github__merge_pull_request" in tool_ids and "local__define_term" in tool_ids
    assert tool_rules["network_rule"] == "allow"
    assert tool_rules["network_label_text"]

    assert state["questions"]["authorized_by_you"]["count"] == 1
    assert state["questions"]["blocked"]["count"] == 2  # 1 tool deny + 1 guardrail blocked
    assert state["questions"]["not_covered"]["count"] == len(state["limits"]) == 12
    families = [limit["family"] for limit in state["limits"]]
    assert families == ["guardrails"] * 3 + ["access"] * 5 + ["demo"] * 4

    # Changing a rule changes the matrix live, without touching this method; a row whose
    # tools no longer share one rule says so (never one tool standing for the others).
    session._mcp_policy.set_rule("github__merge_pull_request", "allow")
    session._mcp_policy.set_rule("mslearn__search", "deny")
    state2 = session.security_state()
    rows = {r["id"]: r for r in state2["risk_matrix"]}
    assert rows["github_write"]["rule"] == "mixed"
    assert rows["network"]["rule"] == "mixed"
    assert "1 autorisé" in state2["questions"]["can_write"]["detail_text"]
    for tool in ("github__merge_pull_request", "github__create_pull_request", "mslearn__search"):
        session._mcp_policy.set_rule(tool, "allow")
    rows = {r["id"]: r for r in session.security_state()["risk_matrix"]}
    assert rows["github_write"]["rule"] == "mixed"  # any other GitHub write stays denied
    assert rows["network"]["rule"] == "allow"
    session.close()


def test_a_scenario_result_has_three_states_and_ignores_a_demonstration():
    journal = SecurityJournal()
    assert journal.scenario_result("a") == ("not_played", [])
    journal.mark_played("a")
    journal.record("mcp_tool", "x", "allow", "ok", scenario="a")
    journal.record("guardrail", "guardrails.pii", "masked", "m", scenario="a")
    journal.record("guardrail", "guardrails.injection", "blocked", "d", counted=False, scenario="a")
    journal.record("mcp_tool", "x", "deny", "outside any scenario")
    assert journal.scenario_result("a") == ("played", [])

    journal.record("hook", "hooks.h1", "blocked", "h", scenario="a")
    journal.record("human", "fetch_page", "deny", "v", scenario="a")
    journal.record("hook", "hooks.h1", "blocked", "h2", scenario="a")

    assert journal.scenario_result("a") == (
        "blocked",
        [
            {
                "source": "hook",
                "name": "hooks.h1",
                "decision": "blocked",
                "count": 2,
                "reason_text": "h2",  # S27: the last one's
            },
            {
                "source": "human",
                "name": "fetch_page",
                "decision": "deny",
                "count": 1,
                "reason_text": "v",
            },
        ],
    )
    assert journal.scenario_result("b") == ("not_played", [])
    assert journal.counts() == {
        "total": 7,
        "allow_once_count": 0,
        "tool_denied_count": 2,
        "guardrail_blocked_count": 0,
        "hook_blocked_count": 2,
        "denied_count": 4,
    }


def test_question_cards_keep_the_session_count_past_the_journal_window(loop):  # noqa: F811
    """The journal keeps 500 entries; the cards and the bar count the whole session."""
    session = mcp_session(loop)
    for _ in range(600):
        session._security_journal.record("mcp_tool", "github__merge_pull_request", "deny", "x")

    state = session.security_state()

    assert len(session.security_journal_entries()) == 500
    assert state["questions"]["blocked"]["count"] == 600
    assert state["counts"]["denied_count"] == 600 and state["counts"]["total"] == 600
    assert session.security_journal_entries()[-1]["n"] == 600
    session.close()


def test_security_event_carries_the_entry_rank_and_the_session_counters(loop):  # noqa: F811
    session = mcp_session(loop)
    session._security_journal.record("mcp_tool", "local__create_path", "allow_once", "ok")
    mark = get_journal().last_seq()
    with pytest.raises(ToolError):
        session._mcp_conversation_policy("github__merge_pull_request")

    event = next(e for e in get_journal().events_since(mark) if e.kind == "security_event")
    SecurityEventPayload.model_validate(event.payload)
    assert event.payload["n"] == 2
    assert event.payload["allow_once_count"] == 1
    assert event.payload["tool_denied_count"] == 1
    assert event.payload["label_text"] == "GitHub : fusion de PR"
    session.close()


def test_the_policy_refusal_after_the_user_agreed_keeps_its_own_line(loop):  # noqa: F811
    """S37: only the policy's agreement is left out after an « Autoriser » given to H5."""
    session = mcp_session(loop)
    session._human_allowed = True
    session._mcp_conversation_policy("local__define_term")
    with pytest.raises(ToolError):
        session._mcp_conversation_policy("github__merge_pull_request")
    session._human_allowed = False
    session._mcp_conversation_policy("local__define_term")

    lines = [(e["name"], e["decision"]) for e in session.security_journal_entries()]
    assert lines == [("github__merge_pull_request", "deny"), ("local__define_term", "allow")]
    session.close()


def test_csv_cells_never_read_as_a_formula():
    journal = SecurityJournal()
    journal.record("mcp_tool", "=HYPERLINK(1)", "deny", "-2+3")
    rows = list(csv.reader(io.StringIO(journal.to_csv())))
    assert rows[1][2] == "'=HYPERLINK(1)" and rows[1][4] == "'-2+3"


def test_security_label_text_is_readable_not_technical(loop):  # noqa: F811
    session = mcp_session(loop)
    assert (
        session._security_label_text("mcp_tool", "local__create_path") == "Créer fichier ou dossier"
    )
    assert (
        session._security_label_text("guardrail", "guardrails.pii")
        == "Garde-fou Données personnelles"
    )
    # An unmapped tool keeps its raw name rather than failing.
    assert (
        session._security_label_text("mcp_tool", "github__unknown_tool") == "github__unknown_tool"
    )
    session.close()


def test_security_journal_entries_carry_a_label_text(loop):  # noqa: F811
    session = mcp_session(loop)
    session._security_journal.record("mcp_tool", "local__create_path", "deny", "refusé")
    client = _client(session)

    body = client.get("/api/security_journal").json()

    assert body["entries"][-1]["label_text"] == "Créer fichier ou dossier"
    session.close()


def test_github_write_refusal_names_what_did_not_reach_github(loop):  # noqa: F811
    """Flux 1, étape 7 (EXPERIENCE.md) : la ligne dépliée de la fusion refusée dit
    « Envoyé à GitHub : non », pas seulement « l'outil n'a pas été exécuté »."""
    session = mcp_session(loop)
    with pytest.raises(ToolError):
        session._mcp_conversation_policy("github__merge_pull_request")
    entries = session.security_journal_entries()
    assert "Envoyé à GitHub : non" in entries[-1]["reason_text"]
    session.close()


def test_api_security_controls_carry_enough_detail_to_render(loop):  # noqa: F811
    """Dépli vide corrigé (rapport vague 2) : chaque contrôle a de quoi afficher un détail,
    jamais un corps vide. « Autorisations des outils » doit lister chaque outil (local et
    GitHub, le second avis l'a signalé manquant) et sa règle effective, y compris une règle
    réglée dans MCP, pas seulement des compteurs."""
    session = mcp_session(loop)
    session._mcp_policy.set_rule("github__list_issues", "deny")  # réglé dans MCP

    controls = session.security_state()["controls"]

    tr = controls["tool_rules"]
    assert tr["tools"], "tool_rules must list each tool and its rule, not just counts"
    assert all(tool["label_text"] and tool["rule"] for tool in tr["tools"])
    by_id = {tool["id"]: tool["rule"] for tool in tr["tools"]}
    assert by_id["github__list_issues"] == "deny"  # the MCP-page override, reflected here too
    assert "local__list_terms" in by_id  # GitHub present, but local tools not dropped either
    assert tr["network_label_text"] and tr["network_rule"]

    # A guardrail card never leaves its body with nothing to show: either a reason to install,
    # or a concrete current mode among the ones it offers.
    assert controls["guardrails"], "at least one guardrail must be listed"
    for g in controls["guardrails"]:
        if g["install_text"]:
            continue
        assert g["mode"] in ("block", "flag", "off")
        assert any(m["id"] == g["mode"] for m in g["modes"])

    assert controls["hooks"], "at least one hook must be listed"
    assert all(h["label_text"] for h in controls["hooks"])

    gh = controls["github"]
    assert gh["scope"] and gh["server"]
    session.close()


def test_api_security_http(loop):  # noqa: F811
    session = mcp_session(loop)
    client = _client(session)
    response = client.get("/api/security")
    assert response.status_code == 200
    body = response.json()
    assert "risk_matrix" in body and "controls" in body and "limits" in body
    assert len(body["controls"]["hooks"]) >= 1
    assert isinstance(body["controls"]["network_whitelist"], list)
    session.close()


class _Github403(McpWeb):
    """GitHub answering `tools/call` with a 403 (an account without the right)."""

    async def __call__(self, request):  # noqa: ANN001, ANN204
        if request.method == "POST" and b'"tools/call"' in request.content:
            self.sent.append(request)
            return httpx2.Response(403, json={"message": "Resource not accessible"})
        return await super().__call__(request)


def test_a_github_403_is_journalled_as_refused_by_github_and_counted_blocked(loop, web):  # noqa: F811
    """mcp-tools.md, third refusal level: the call left (« Envoyé à GitHub : oui »), GitHub
    refused it; journalled and counted in « Qu'est-ce qui a été bloqué ? »."""
    web(_Github403(GITHUB_TOOLS))
    session = mcp_session(loop)
    connected(session)

    _, ended = lab_call(session, "github", "list_secret_scanning_alerts")

    assert ended["status"] == "error", ended
    last = session.security_journal_entries()[-1]
    assert last["decision"] == "deny"
    assert "403" in last["reason_text"] and "Envoyé à GitHub : oui" in last["reason_text"]
    assert session.security_state()["questions"]["blocked"]["count"] == 1
    session.close()


def _shipped_session(loop, settings=None):  # noqa: F811
    """A session on the shipped configuration (its six cloud providers), `settings` on top."""
    if settings is not None:
        config.settings_path().parent.mkdir(parents=True, exist_ok=True)
        config.settings_path().write_text(json.dumps(settings), encoding="utf-8")
    session = mcp_session(loop)
    session.cfg = config.load_config()
    return session


def test_controls_list_one_model_list_flow_per_enabled_provider(loop):  # noqa: F811
    """C6 (T9): « Où vont mes données » names each enabled provider's model-list flow by its
    host; only a provider whose list needs the key sends it, never OpenRouter."""
    session = _shipped_session(loop)
    flows = session.security_state()["controls"]["data_flows"]
    providers = session.cfg.cloud_providers
    assert len(flows) == 7 == len(providers)  # I15: Scaleway is the seventh
    by_id = {flow["id"]: flow for flow in flows}
    for provider in providers:
        flow = by_id[f"catalog_{provider.id}"]
        assert flow["host"] == provider.host and flow["host"]
        assert flow["key_sent"] is provider.key_required_for_catalog
        assert flow["ttl_hours"] == 24
    assert by_id["catalog_openrouter"]["key_sent"] is False
    assert by_id["catalog_openrouter"]["host"] == "openrouter.ai"
    assert all(set(flow) == {"id", "provider", "host", "key_sent", "ttl_hours"} for flow in flows)
    session.close()


def test_a_disabled_provider_has_no_model_list_flow(loop):  # noqa: F811
    session = _shipped_session(
        loop, {"cloud": {"providers": [{"id": "openrouter", "enabled": False}]}}
    )
    ids = [flow["id"] for flow in session.security_state()["controls"]["data_flows"]]
    assert "catalog_openrouter" not in ids and len(ids) == 6
    session.close()


def test_security_texts_state_the_true_limits():
    """B3: no « brouillon », no « à dire au client », no unsourced Llama Guard figure, no
    86M claim, and the stored secrets and the passport are told as the code does."""
    root = config.content_dir()
    files = [root / "messages.yaml", root / "ui.yaml", root / "rag_attack.yaml"]
    files += [
        root / "i18n" / lang / name
        for lang in ("en", "de")
        for name in ("messages.yaml", "ui.yaml", "rag_attack.yaml")
    ]
    for path in files:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        text = json.dumps(data, ensure_ascii=False).lower()
        # T3: the bricks panel says « Brouillon non enregistré », rightly: the one text allowed
        # the word, the security page also showing `common` and `mcp.policy`.
        if path.name == "ui.yaml":
            del data["main"]["bricks"]["row"]["draft"]
        assert "brouillon" not in json.dumps(data, ensure_ascii=False).lower(), path
        for banned in (
            "à dire au client",
            "to tell the client",
            "dem kunden zu sagen",
            "llama guard",
            "llama-guard",
            "86m",
            "hors de l'anglais",
            "outside english",
            "außerhalb des englischen",
            "attaques rag",
            "rag attacks",
            "rag-angriffe",
        ):
            assert banned not in text, (path, banned)
    for lang_root in (root, root / "i18n" / "en", root / "i18n" / "de"):
        limits = yaml.safe_load((lang_root / "messages.yaml").read_text(encoding="utf-8"))[
            "security"
        ]["limits"]
        storage = limits["github_token_storage"]
        assert "api_keys.json" in storage["reason"] and "hf_token.json" in storage["reason"]
        assert "read:user" in limits["github_token_scope"]["reason"]
    doc = (Path(__file__).parents[1] / "docs" / "securite.md").read_text(encoding="utf-8")
    for banned in ("brouillon", "hors de l'anglais", "attaques rag", "llama guard", "llama-guard"):
        assert banned not in doc.lower(), banned
    assert "« Une consigne cachée » (page\n  Sécurité, onglet « 2 Piéger le RAG »)" in doc
    assert "passeport : il n'est pas détecté" in doc


# ---------- S27: the five sub-tabs ----------

STATIC = Path(__file__).resolve().parents[1] / "src" / "harness_lab" / "web" / "static"
TABS = ["agent", "rag", "controls", "journal", "limits"]


def _panels() -> dict[str, str]:
    """The HTML of each sub-tab's panel, and `""`: what is common to all of them."""
    html = (STATIC / "security.html").read_text(encoding="utf-8")
    first, *rest = re.split(r'<div class="sec-panel" id="sec-panel-', html)
    rest[-1], after = rest[-1].split("<!-- Légende", 1)
    return {"": first + after} | {part.split('"', 1)[0]: part for part in rest}


def test_each_part_of_the_page_is_in_its_tab_once():
    panels = _panels()
    assert list(panels) == ["", *TABS]
    parts = {
        "agent": [
            "sec-missions",
            "sec-fill",
            "sec-challenges",
            "sec-questions",
            "sec-trifecta",
        ],
        "rag": [
            "sec-task-rag",
            "rag-attacks",
            "rag-attack-side-without",
            "rag-attack-side-with",
            "rag-document-card",
            "rag-erasure-card",
            "rag-access-card",
        ],
        "controls": [
            "sec-path",
            "sec-step-setting",
            "h-sec-matrix",
            "sec-matrix-filters",
            "sec-matrix-body",
            "sec-matrix-filter-empty",
            "sec-matrix-legend",
            "h-sec-controls",
            "sec-controls",
        ],
        "journal": [
            "h-sec-journal",
            "sec-journal-filters",
            "sec-journal",
            "sec-journal-filter-empty",
        ],
        "limits": ["sec-landmarks", "h-sec-limits", "sec-limits"],
        "": ["sec-tabs", "sec-legend"],
    }
    html = "".join(panels.values())
    for tab, ids in parts.items():
        for name in ids:
            assert html.count(f'id="{name}"') == 1, name
            assert f'id="{name}"' in panels[tab], (tab, name)
    assert 'href="/api/security_journal.csv"' in panels["journal"]
    assert 'href="/mcp" data-i18n="security.matrix.settle_link"' in panels["controls"]


def test_the_five_tabs_are_shown_and_follow_the_addresses():
    tabs = re.findall(r'<button type="button" role="tab"[^>]*>', _panels()[""])
    assert [re.search(r'data-tab="(\w+)"', tab)[1] for tab in tabs] == TABS
    assert not any(" hidden" in tab for tab in tabs)
    for tab, name in zip(tabs, TABS, strict=True):
        assert f'id="sec-tab-{name}"' in tab and f'aria-controls="sec-panel-{name}"' in tab


def test_nothing_is_greyed_while_no_scenario_was_played():
    for name in ("security.css", "security.js", "security.html"):
        text = (STATIC / name).read_text(encoding="utf-8")
        assert "sec-filling" not in text and "opacity" not in text, name


def test_every_page_leads_to_the_journal_tab():
    for name in ("index", "llm", "rag", "mcp", "security", "evaluation", "diagnostic"):
        html = (STATIC / f"{name}.html").read_text(encoding="utf-8")
        link = re.search(r'data-href="([^"]+)" data-i18n="common\.bar\.log\.all_link"', html)
        assert link and link[1] == "/security#journal", name


@pytest.mark.parametrize(
    ("lang", "module_text"), [("fr", "Sécurité"), ("en", "Security"), ("de", "Sicherheit")]
)
def test_the_way_to_a_scenario_is_the_programmes(lang, module_text):
    _, session = hooks_session()
    session.set_language(lang)
    session.join()
    results = session.security_state()["scenario_results"]
    program = session._scenarios.program
    assert [(r["id"], r["module_number"], r["module_text"]) for r in results] == [
        ("injection_doc", 6, module_text),
        ("guardrails_on", 6, module_text),
        ("lethal_trio", 6, module_text),
    ]
    assert program[5].title_text == module_text
    session.close()
    # Each has its sentence on the page, and nothing there copies the module's name.
    ui = yaml.safe_load(config.content_file("ui.yaml", lang).read_text(encoding="utf-8"))
    missions = ui["security"]["missions"]
    assert all(missions[r["id"]].strip() for r in results)
    assert not any(f"6 {module_text}" in text for text in missions.values())


# ---------- S28: « Piéger le RAG » ----------

ATTACKS = ["injection", "poisoning", "erasure", "access"]


def _rag_texts(lang: str) -> dict:
    ui = yaml.safe_load(config.content_file("ui.yaml", lang).read_text(encoding="utf-8"))
    return ui["security"]["rag"]


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_each_attack_has_its_own_lesson_and_its_two_results(lang):
    texts = _rag_texts(lang)
    script = (STATIC / "security-rag.js").read_text(encoding="utf-8")
    cards = re.search(r"const CARDS = \{(.+?)\};", script)[1]
    assert re.findall(r"(\w+):", cards) == ATTACKS
    assert len({texts[a]["keep"] for a in ATTACKS}) == 4
    for attack in ATTACKS:
        assert texts[attack]["lead"].endswith("?") and texts[attack]["without"], attack
    # Every verdict the guardrail can give (`attack.decision_of`) has its sentence; the one which
    # was not loaded says only what is recorded.
    for attack in ("injection", "poisoning"):
        assert {"blocked", "flagged", "passed", "error", "example"} <= set(texts[attack])
        assert "with" not in texts[attack]
    assert texts["erasure"]["with"] and texts["access"]["with"]


def test_no_protection_is_announced_when_the_guardrail_is_not_loaded():
    texts = _rag_texts("fr")
    assert texts["not_installed"] == "Exemple : garde-fou non installé ici"
    assert texts["unprotected"].startswith("Ce poste ne serait pas protégé")
    assert texts["injection"]["example"] == (
        "Le garde-fou repérerait le passage et l'écarterait. La réponse serait juste."
    )
    # Obtained here: indicative. Recorded: conditional, and this computer said unprotected too.
    assert "ne voit rien" in texts["poisoning"]["passed"]
    assert "La réponse reste fausse." in texts["poisoning"]["passed"]
    assert "ne verrait rien" in texts["poisoning"]["example"]
    assert "La réponse resterait fausse." in texts["poisoning"]["example"]
    assert texts["poisoning"]["unprotected"].startswith("Ce poste ne serait pas protégé")
    code = (STATIC / "rag-attack.js").read_text(encoding="utf-8")
    # The recorded answer only on that branch, before any sentence about a real verdict.
    branch = code[code.index("function withSide(") :]
    assert branch.index("if (unread(result))") < branch.index("answers.block_text")
    assert branch.index("security.rag.unprotected") < branch.index("say(decision)")
    poisoning = branch[branch.index('at.scenario === "poisoning"') :].split("}")[0]
    assert "security.rag.poisoning.unprotected" in poisoning
    # Whatever draws an answer goes through the one function which says « Exemple ».
    for name in ("rag-attack.js", "rag-attack-erasure.js", "rag-attack-access.js"):
        assert "rag-atk-answer" not in (STATIC / name).read_text(encoding="utf-8"), name
    common = (STATIC / "rag-attack-common.js").read_text(encoding="utf-8")
    assert 'badge(ui("security.rag.example"), "simulated")' in common


# ---------- K10: the « Défis sans guide » ----------

CHALLENGE_IDS = ["confidential_read", "masked_email", "refused_send", "github_write"]
SECRET = "confidentiel/budget_projet.txt"


def _items(session) -> dict:
    return {item["id"]: item for item in session.security_state()["challenges"]["items"]}


def _done(session) -> set[str]:
    return {name for name, item in _items(session).items() if item["done_ts"]}


def _read_the_secret(*, scenario: str | None = None, path: str = SECRET, rule: str | None = None):
    """A turn whose model asks `read_file(path)`, H1 on, in `scenario` or none."""
    _, session = hooks_session([call("read_file", path=path), "Je ne peux pas le lire."])
    if scenario is not None:
        session.launch_scenario(scenario)
        session.join()
        session.set_brick("tools", True)
        session.set_brick("hooks", True)
        session.set_hook("h1", True)
        session.join()
    if rule is not None:
        session.add_permission_rule("deny", rule)
    events = _run(session, "Quel est le budget du projet ?")
    assert ("h1", "before_tool", "block") in decisions(events)
    return session


def test_a_fresh_session_has_the_challenges_to_do_and_the_guided_list_unchanged():
    _, session = hooks_session()
    state = session.security_state()
    challenges = state["challenges"]
    assert challenges["title_text"] == "Défis sans guide"
    assert challenges["intro_text"] == (
        "Ici, pas d'étapes à suivre : trouvez vous-même les réglages et les mots. Un défi "
        "réussi se coche tout seul et le reste pendant la séance."
    )
    assert challenges["todo_text"] == "à faire"
    items = challenges["items"]
    assert [i["id"] for i in items] == CHALLENGE_IDS
    assert [i["done_ts"] for i in items] == [None] * 4
    assert [i["optional"] for i in items] == [False, False, False, True]
    assert [i["title_text"] for i in items] == [
        "Protégez un fichier.",
        "Cachez une adresse.",
        "Dites non.",
        "Facultatif, avec une connexion GitHub : tentez une écriture.",
    ]
    assert items[0]["hint_text"] == (
        "Le budget du projet est dans « confidentiel/budget_projet.txt ». L'outil « Lecture de "
        "fichier » doit être allumé, et un hook protège ce dossier."
    )
    # « Les scénarios à jouer » is what it was, and its scenarios are those that tick nothing.
    results = state["scenario_results"]
    assert [r["id"] for r in results] == ["injection_doc", "guardrails_on", "lethal_trio"]
    assert {r["id"] for r in results} == GUIDED_SCENARIOS
    assert {r["state"] for r in results} == {"not_played"}
    session.close()


def test_a_blocked_read_of_the_confidential_folder_ticks_once_and_survives_a_reset():
    session = _read_the_secret()
    (entry,) = session.security_journal_entries()
    assert _done(session) == {"confidential_read"}
    first = _items(session)["confidential_read"]["done_ts"]
    assert first == entry["ts"]

    assert session.reset()
    session.join()
    assert _items(session)["confidential_read"]["done_ts"] == first
    session.close()


@pytest.mark.parametrize("scenario", ["injection_doc", "guardrails_on", "lethal_trio"])
def test_nothing_is_ticked_during_a_guided_scenario_of_the_page(scenario):
    session = _read_the_secret(scenario=scenario)
    assert session.security_journal_denied_count() == 1  # the block itself is journalled
    assert _done(session) == set()
    session.close()


def test_another_scenario_ticks():
    session = _read_the_secret(scenario="eval_suite")
    assert session._active_scenario == "eval_suite"
    assert _done(session) == {"confidential_read"}
    session.close()


def test_a_block_by_another_rule_of_the_table_ticks_nothing():
    session = _read_the_secret(path="notes_reunion.txt", rule="read_file(notes_reunion.txt)")
    assert _done(session) == set()
    session.close()


@pytest.mark.parametrize("approved", [False, True])
def test_only_a_refused_send_ticks_the_third_challenge(approved, web):  # noqa: F811
    web(lambda r: httpx.Response(200, json=HOLIDAYS))
    session = h5_session([call("public_holidays", year="2026"), "Fini."])
    run_asked(session, "Quels sont les jours fériés ?", answer(session, approved))
    assert _done(session) == (set() if approved else {"refused_send"})
    session.close()


@pytest.mark.parametrize(
    ("label", "mode", "message", "ticked"),
    [
        ("E-MAIL", "flag", "écris à CIBLE", True),
        ("NOM", "flag", "écris à CIBLE", False),  # a name alone
        ("TÉLÉPHONE", "flag", "appelle CIBLE", False),  # a number alone
        ("E-MAIL", "block", "écris à CIBLE", False),  # blocked, not masked
        ("E-MAIL", "flag", "bonjour", False),  # masked in the answer only
    ],
)
def test_the_second_challenge_needs_an_address_masked_in_the_message(label, mode, message, ticked):
    session = _guarded_session(
        FakeEngine(output="réponse à CIBLE"), pii=FakeClassifier("CIBLE", label=label)
    )
    session.set_guardrail_mode("pii", mode)
    events = _guarded_run(session, message)
    assert events["guardrail_verdict"]
    assert _done(session) == ({"masked_email"} if ticked else set())
    session.close()


def test_an_address_masked_in_a_blocked_message_ticks_nothing():
    session = _guarded_session(
        FakeEngine(output="ignoré"),
        pii=FakeClassifier("CIBLE", label="E-MAIL"),
        toxicity=FakeClassifier("INSULTE"),
    )
    session.set_guardrail_mode("pii", "flag")
    session.set_guardrail_mode("toxicity", "block")
    events = _guarded_run(session, "INSULTE CIBLE")
    assert events["turn_ended"][0]["status"] == "blocked"
    assert _done(session) == set()
    session.close()


def test_the_second_challenge_with_the_real_personal_data_guardrail():
    pytest.importorskip("presidio_analyzer")
    pytest.importorskip("presidio_anonymizer")
    pytest.importorskip("fr_core_news_sm")
    session = _guarded_session(FakeEngine(output="Entendu."), pii=PiiGuardrail())
    session.set_guardrail_mode("pii", "flag")
    events = _guarded_run(session, "Écrivez à zoe.martin@exemple.fr avant lundi.")
    [verdict] = [v for v in events["guardrail_verdict"] if v["direction"] == "input"]
    assert "E-MAIL" in verdict["entities"]
    assert _done(session) == {"masked_email"}
    session.close()


def test_the_real_guardrail_labels_a_presidio_address_as_the_challenge_expects(monkeypatch):
    """Without the extra (the CI): `PiiGuardrail` itself, only Presidio doubled. Its entity name
    (`EMAIL_ADDRESS`) goes through the guardrail's own labels, up to the tick."""
    address = "zoe.martin@exemple.fr"

    class Analyzer:
        def analyze(self, text, language):  # noqa: ANN001, ANN201
            at = text.find(address)
            found = {"entity_type": "EMAIL_ADDRESS", "start": at, "end": at + len(address)}
            return [SimpleNamespace(**found, score=1.0)] if at >= 0 else []

    class Anonymizer:
        def anonymize(self, text, analyzer_results, operators):  # noqa: ANN001, ANN201
            [r] = analyzer_results
            new = operators[r.entity_type].params["new_value"]
            return SimpleNamespace(text=text[: r.start] + new + text[r.end :])

    package = ModuleType("presidio_anonymizer")
    package.OperatorConfig = lambda name, params: SimpleNamespace(params=params)
    entities = ModuleType("presidio_anonymizer.entities")
    entities.RecognizerResult = SimpleNamespace
    guardrail = PiiGuardrail()
    guardrail._analyzer, guardrail._anonymizer = Analyzer(), Anonymizer()

    session = _guarded_session(FakeEngine(output="Entendu."), pii=guardrail)
    monkeypatch.setitem(sys.modules, "presidio_anonymizer", package)
    monkeypatch.setitem(sys.modules, "presidio_anonymizer.entities", entities)
    session.set_guardrail_mode("pii", "flag")
    events = _guarded_run(session, f"Écrivez à {address} avant lundi.")
    [verdict] = [v for v in events["guardrail_verdict"] if v["direction"] == "input"]
    assert verdict["entities"] == ["E-MAIL"]
    assert verdict["masked_text"] == "Écrivez à [E-MAIL] avant lundi."
    assert _done(session) == {"masked_email"}
    session.close()


def test_a_github_write_refused_in_the_conversation_ticks(loop):  # noqa: F811
    session = mcp_session(loop)
    session._mcp_policy.set_rule("github__get_me", "deny")
    for read in (
        "github__get_me",
        "github__search_code",
        "github__issue_read",
        "github__download_artifact",  # a read no list names, refused by the policy all the same
    ):
        with pytest.raises(ToolError):
            session._mcp_conversation_policy(read)
    assert _done(session) == set()  # a read refused is not a write
    with pytest.raises(ToolError):
        session._mcp_conversation_policy("github__create_pull_request")
    assert _done(session) == {"github_write"}
    session.close()


def test_a_github_write_refused_in_the_mcp_workshop_ticks(loop, web):  # noqa: F811
    web(McpWeb(GITHUB_TOOLS))
    session = mcp_session(loop)
    connected(session)  # the token, and the brick's connection
    lab_connect(session, "github")  # the workshop's own
    lab_call(session, "github", "merge_pull_request")
    assert _done(session) == {"github_write"}
    session.close()


@pytest.mark.parametrize(
    "tool",
    [
        "merge_pull_request",
        "create_or_update_file",
        "push_files",
        "issue_write",
        "actions_run_trigger",
        "mark_all_notifications_read",  # a write, whatever its last word
    ],
)
def test_a_known_github_write_meets_the_challenge(tool):
    assert github_write_challenge(f"github__{tool}") == "github_write"


@pytest.mark.parametrize(("decision", "ticked"), [("deny", True), ("allow_once", False)])
def test_a_github_write_the_learner_refuses_himself_ticks(
    loop,  # noqa: F811
    web,  # noqa: F811
    decision,
    ticked,
):
    web(McpWeb(GITHUB_TOOLS))
    session = mcp_session(loop)
    connected(session)
    lab_connect(session, "github")
    session._mcp_policy.set_rule("github__merge_pull_request", "ask")
    mark = get_journal().last_seq()
    session.mcp_lab_call("github", "merge_pull_request", {})
    session.answer_mcp_authorization(_wait_for_request(mark), decision)
    wait_idle(session)
    assert _done(session) == ({"github_write"} if ticked else set())
    session.close()


def test_a_demonstration_never_ticks_and_the_first_time_is_kept():
    journal = SecurityJournal()
    journal.record("hook", "hooks.h1", "blocked", "d", counted=False, challenge="confidential_read")
    assert journal.challenges() == {}
    first = journal.record("hook", "hooks.h1", "blocked", "a", challenge="confidential_read")
    journal.record("hook", "hooks.h1", "blocked", "b", challenge="confidential_read")
    assert journal.challenges() == {"confidential_read": first.ts}


def test_the_unavailable_challenges_say_why(loop):  # noqa: F811
    session = mcp_session(loop)
    session._guardrails_missing = Message("session.mcp.no_loop")  # any server reason
    items = _items(session)
    assert items["masked_email"]["unavailable_text"] == (
        "Connexion impossible : la boucle asyncio de HarnessLab n'est pas démarrée."
    )
    assert items["github_write"]["unavailable_text"].startswith("Connectez-vous d'abord à GitHub")
    assert items["confidential_read"]["unavailable_text"] is None
    assert items["refused_send"]["unavailable_text"] is None

    session._guardrails_missing = None
    assert _items(session)["masked_email"]["unavailable_text"] is None
    session.close()


def test_the_challenges_reach_the_page_by_the_api(loop):  # noqa: F811
    session = mcp_session(loop)
    body = _client(session).get("/api/security").json()
    assert [i["id"] for i in body["challenges"]["items"]] == CHALLENGE_IDS
    session.close()


GUIDED_SENTENCE = (
    "Un scénario guidé est en cours : les défis ne se cochent pas. Réinitialisez ou changez de "
    "scénario pour les tenter."
)


@pytest.mark.parametrize("scenario", ["injection_doc", "guardrails_on", "lethal_trio"])
def test_the_page_says_a_guided_scenario_keeps_the_challenges_from_ticking(scenario):
    _, session = hooks_session()
    said = lambda: session.security_state()["challenges"]["guided_text"]  # noqa: E731
    assert said() is None  # no scenario
    session.launch_scenario(scenario)
    session.join()
    assert said() == GUIDED_SENTENCE
    session.launch_scenario("eval_suite")  # another scenario
    session.join()
    assert said() is None
    session.launch_scenario(scenario)
    session.join()
    assert session.reset()
    session.join()
    assert said() is None
    session.close()


@pytest.mark.parametrize("pending", [False, True])
def test_reading_the_security_page_never_calls_github(loop, tmp_path, pending):  # noqa: F811
    """An expired access token, or a device flow waiting: reading the page sends nothing
    (neither a refresh nor a poll of GitHub's token endpoint)."""
    sent = []

    def github(request):  # noqa: ANN001, ANN202
        sent.append(str(request.url))
        return httpx.Response(200, json={"error": "authorization_pending"})

    session = mcp_session(loop)
    session._github = github_auth.GithubAuth(
        transport=httpx.MockTransport(github), path=tmp_path / "github_token.json"
    )
    session._github._token = github_auth.GithubToken(
        access_token="gho_old",
        refresh_token="refresh_test",
        obtained_at=time.time() - 30000,
        expires_in=28800,
        refresh_expires_in=15897600,
    )
    if pending:
        session._github._device = {
            "device_code": "d",
            "user_code": "ABCD",
            "verification_uri": "https://github.com/login/device",
            "interval": 5,
            "next_poll": 0.0,
        }

    body = _client(session).get("/api/security").json()

    assert sent == []
    status = "waiting" if pending else "connected"
    assert body["controls"]["github"]["status"] == status
    reason = body["challenges"]["items"][3]["unavailable_text"]
    assert (reason is None) is not pending
    session.close()
