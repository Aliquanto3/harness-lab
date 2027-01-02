"""P5 (spec v2-agents): permission rules, H1 and H5 decided by a table deny, allow, ask."""

from __future__ import annotations

import os

import httpx
import pytest
from test_bricks import HEADERS, _client
from test_hooks import (
    HOLIDAYS,
    SECRET,
    _run,
    answer,
    call,
    decisions,
    h5_session,
    hooks_session,
    run_asked,
    since,
)
from test_subagent import delegation, of, run, sub_session
from test_tools import web  # noqa: F401 - fixture

from harness_lab import permissions
from harness_lab.hooks import HookContext, ask, guard, hidden
from harness_lab.messages import msg
from harness_lab.permissions import (
    PROVIDED_RULES,
    Decision,
    Rule,
    RuleError,
    evaluate,
    load_provided,
    matches,
    network_subject,
    parse_rule,
    path_subject,
)
from harness_lab.tools.native import NATIVE_TOOLS, demo_relative, read_file
from harness_lab.tools.parser import ToolCall
from harness_lab.tools.registry import ToolError, ToolSpec
from harness_lab.trace.journal import get_journal

SCOPES: dict[str, permissions.Scope] = {
    "read_file": "path",
    "fetch_page": "network",
    "wikipedia_summary": "network",
    "public_holidays": "network",
}
READ = next(s for s in NATIVE_TOOLS if s.name == "read_file")


def rule(effect: str, text: str, rule_id: str = "r") -> Rule:
    return parse_rule(effect, text, SCOPES, rule_id=rule_id)


def reason(exc: RuleError) -> str:
    return exc.value.render("fr")


def page(url: str) -> tuple[str, str]:
    subject = network_subject(url)
    assert subject is not None
    return subject


def h1(path: str, rules=PROVIDED_RULES):
    ctx = HookContext(
        "before_tool",
        "t1",
        call=ToolCall("read_file", {"path": path}),
        spec=READ,
        permission_rules=tuple(rules),
    )
    return guard(ctx)


def network_spec(url: str) -> ToolSpec:
    return ToolSpec(
        name="fetch_page",
        run=lambda **kw: "",
        params={"url": "string"},
        component="tools.fetch_page",
        network=True,
        preview=lambda **kw: {"method": "GET", "url": url, "body": ""},
    )


def h5(url: str, rules=PROVIDED_RULES):
    ctx = HookContext(
        "before_tool",
        "t1",
        call=ToolCall("fetch_page", {"url": url}),
        spec=network_spec(url),
        permission_rules=tuple(rules),
    )
    return ask(ctx)


# ---------- the rule's form ----------


def test_a_rule_is_parsed_with_its_scope_and_its_text():
    deny = rule("deny", "read_file(confidentiel/**)", "c")
    assert deny == Rule("c", "deny", "read_file", "confidentiel/**", "path")
    assert deny.text == "read_file(confidentiel/**)"
    wiki = rule("allow", " fetch_page( fr.wikipedia.org/* ) ")
    assert (wiki.tool, wiki.pattern, wiki.scope) == ("fetch_page", "fr.wikipedia.org/*", "network")
    assert rule("ask", "*(*)").scope == "network"


@pytest.mark.parametrize(
    ("effect", "text", "expected"),
    [
        ("block", "read_file(a)", "Effet inconnu : « block »."),
        ("deny", "read_file a", "Règle illisible : « read_file a »."),
        ("deny", "read_file()", "Le motif est vide"),
        ("deny", "read_file(" + "a" * 201 + ")", "Motif trop long : 200 caractères au plus."),
        ("deny", "write_file(a)", "Outil inconnu ou hors des règles : « write_file »."),
        ("ask", "read_file(notes.txt)", "« Demander » ne s'applique qu'aux outils réseau"),
        ("deny", "read_file(confidentiel\\plan.md)", "Le motif contient « \\ »"),
        ("deny", "read_file(/etc/passwd)", "Le motif est un chemin absolu"),
        ("deny", "read_file(C:/x)", "Le motif est un chemin absolu"),
        ("deny", "read_file(../README.md)", "« . » ou « .. »"),
        ("deny", "read_file(confidentiel//x)", "un dossier vide"),
        ("deny", "read_file(conf**)", "« ** » s'écrit seul"),
        ("allow", "fetch_page(https://fr.wikipedia.org)", "sans « https:// »"),
        ("allow", "fetch_page(fr.wikipedia.org:443)", "Hôte invalide : « fr.wikipedia.org:443 »."),
        ("allow", "fetch_page(user@fr.wikipedia.org)", "Hôte invalide"),
        ("allow", "fetch_page(bücher.example)", "punycode"),
        ("allow", "fetch_page(fr.wikipedia.org/../x)", "« . » ou « .. »"),
        ("deny", "read_file(a\x00)", "caractère invisible"),
    ],
)
def test_a_malformed_rule_is_refused_with_its_reason(effect, text, expected):
    with pytest.raises(RuleError) as exc:
        rule(effect, text)
    assert expected in reason(exc)


def test_the_backslash_reason_is_written_in_every_language():
    with pytest.raises(RuleError) as exc:
        rule("deny", "read_file(a\\b)")
    assert exc.value.render("fr") == "Le motif contient « \\ » : séparez les dossiers par « / »."
    assert exc.value.render("en") == "The pattern holds “\\”: separate folders with “/”."
    assert exc.value.render("de") == "Das Muster enthält „\\“: Trennen Sie Ordner mit „/“."


# ---------- evaluation ----------


def test_deny_wins_whatever_the_order_then_allow_then_ask():
    allow = rule("allow", "fetch_page(fr.wikipedia.org)", "a")
    deny = rule("deny", "fetch_page(fr.wikipedia.org/wiki/secret)", "d")
    ask_rule = rule("ask", "fetch_page(*)", "q")
    rules = (ask_rule, allow, deny)
    secret = page("https://fr.wikipedia.org/wiki/Secret")
    assert evaluate(rules, "network", "fetch_page", secret) == Decision("deny", deny)
    other = page("https://fr.wikipedia.org/wiki/Paris")
    assert evaluate(rules, "network", "fetch_page", other) == Decision("allow", allow)
    elsewhere = page("https://calendrier.api.gouv.fr/x")
    assert evaluate(rules, "network", "fetch_page", elsewhere) == Decision("ask", ask_rule)


def test_the_first_rule_of_a_group_decides():
    first = rule("allow", "fetch_page(fr.wikipedia.org)", "first")
    second = rule("allow", "fetch_page(*.wikipedia.org)", "second")
    subject = page("https://fr.wikipedia.org/wiki/X")
    assert evaluate((first, second), "network", "fetch_page", subject).rule is first
    assert evaluate((second, first), "network", "fetch_page", subject).rule is second


def test_with_no_rule_a_path_is_allowed_and_the_network_asks():
    assert evaluate((), "path", "read_file", "notes.txt") == Decision("allow", None)
    subject = page("https://fr.wikipedia.org/")
    assert evaluate((), "network", "fetch_page", subject) == Decision("ask", None)


def test_a_rule_of_the_other_scope_or_tool_never_applies():
    wiki = rule("deny", "wikipedia_summary(fr.wikipedia.org)")
    assert not matches(wiki, "fetch_page", page("https://fr.wikipedia.org/x"))
    assert evaluate((wiki,), "path", "read_file", "fr.wikipedia.org") == Decision("allow", None)


@pytest.mark.parametrize(
    ("pattern", "subject", "expected"),
    [
        ("confidentiel/**", "confidentiel", True),  # the folder itself, as H1 did
        ("confidentiel/**", "confidentiel/budget_projet.txt", True),
        ("confidentiel/**", "confidentiel/a/b/c.txt", True),
        ("confidentiel/**", "CONFIDENTIEL/Budget.txt", True),  # case-folded both sides
        ("CONFIDENTIEL/**", "confidentiel/x", True),
        ("confidentiel/*", "confidentiel/a/b.txt", False),  # `*` stays in its segment
        ("confidentiel/*", "confidentiel/b.txt", True),
        ("**/plan.md", "a/b/plan.md", True),
        ("**/plan.md", "plan.md", True),
        ("notes_*.txt", "notes_reunion.txt", True),
        ("notes_*.txt", "sub/notes_reunion.txt", False),
        ("confidentiel/**", "confidentiel_bis/x", False),
    ],
)
def test_path_patterns(pattern, subject, expected):
    assert matches(rule("deny", f"read_file({pattern})"), "read_file", subject) is expected


@pytest.mark.parametrize(
    ("pattern", "url", "expected"),
    [
        ("fr.wikipedia.org", "https://fr.wikipedia.org/wiki/X", True),  # the host alone
        ("fr.wikipedia.org", "https://fr.wikipedia.org/w/index.php?title=X", True),
        ("fr.wikipedia.org/*", "https://fr.wikipedia.org/wiki/X", True),  # acceptance 2
        ("fr.wikipedia.org/wiki/*", "https://fr.wikipedia.org/wiki/A/B/C", True),  # deep page
        ("fr.wikipedia.org/wiki/*/edit", "https://fr.wikipedia.org/wiki/A/B/edit", False),
        ("fr.wikipedia.org/wiki/*/edit", "https://fr.wikipedia.org/wiki/A/edit", True),
        ("fr.wikipedia.org/wiki/**", "https://fr.wikipedia.org/wiki/A/B", True),
        ("fr.wikipedia.org/wiki/secret", "https://fr.wikipedia.org/wiki/public/../secret", True),
        ("fr.wikipedia.org", "https://FR.Wikipedia.ORG/x", True),
        ("fr.wikipedia.org", "https://fr.wikipedia.org:8443/x", True),  # the port is not compared
        ("fr.wikipedia.org", "https://fr.wikipedia.org.evil.com/", False),
        ("fr.wikipedia.org", "https://evil.com/fr.wikipedia.org", False),
        ("fr.wikipedia.org", "https://fr.wikipedia.org@evil.com/", False),
        ("*.wikipedia.org", "https://fr.wikipedia.org/", True),
        ("*.wikipedia.org", "https://wikipedia.org/", False),
        ("*.wikipedia.org", "https://evilwikipedia.org/", False),
        ("xn--bcher-kva.example", "https://bücher.example/", True),
        ("*", "https://anything.example/x/y", True),
    ],
)
def test_network_patterns(pattern, url, expected):
    allow = rule("allow", f"fetch_page({pattern})")
    assert matches(allow, "fetch_page", page(url)) is expected


def test_a_url_without_host_has_no_subject():
    assert network_subject("file:///etc/passwd") is None
    assert network_subject("not a url") is None


# ---------- the table shipped ----------


def test_the_shipped_table_is_the_built_in_one_and_names_real_tools():
    """Breaks if `read_file` or a network tool is renamed, or the table drifts."""
    mark = get_journal().last_seq()
    _, session = hooks_session(tools=False)
    scopes = session._permission_scopes()
    assert {n: s for n, s in scopes.items() if n in SCOPES} == SCOPES
    assert load_provided(scopes) == (PROVIDED_RULES, None)
    card = next(
        b for b in since(mark, "bricks_changed")[-1].payload["bricks"] if b["id"] == "hooks"
    )
    assert card["permission_rules"] == [
        {
            "rule_id": "confidentiel",
            "rule_text": "Refuser read_file(confidentiel/**)",
            "effect": "deny",
            "added": False,
        },
        {"rule_id": "reseau", "rule_text": "Demander *(*)", "effect": "ask", "added": False},
    ]
    assert card["note_text"] is None
    session.close()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("rules: [", "fichier illisible"),
        ("other: 1", "la liste des règles manque"),
        ("rules:\n  - id: a\n    effect: deny\n", "la liste des règles manque"),
        (
            "rules:\n  - {id: a, effect: deny, rule: 'read_files(confidentiel/**)'}\n",
            "Outil inconnu ou hors des règles : « read_files »",
        ),
        (
            "rules:\n  - {id: a, effect: ask, rule: 'read_file(x)'}\n",
            "« Demander » ne s'applique qu'aux outils réseau",
        ),
        (
            "rules:\n  - {id: a, effect: deny, rule: 'read_file(x)'}\n"
            "  - {id: a, effect: deny, rule: 'read_file(y)'}\n",
            "deux règles portent l'identifiant « a »",
        ),
    ],
)
def test_an_invalid_table_falls_back_to_the_built_in_rules_with_its_reason(
    tmp_path, text, expected
):
    path = tmp_path / "permissions.yaml"
    path.write_text(text, encoding="utf-8")
    rules, error = load_provided(SCOPES, path)
    assert rules == PROVIDED_RULES
    assert error is not None and expected in error.render("fr")
    note = msg("hooks.permissions.fallback", "fr", reason=error.render("fr"))
    assert note.startswith("La table de permissions fournie est invalide (")
    assert load_provided(SCOPES, tmp_path / "absent.yaml")[0] == PROVIDED_RULES


def test_a_network_tool_without_preview_is_refused_at_registration():
    with pytest.raises(ValueError, match="network tool 'x' has no preview"):
        ToolSpec(name="x", run=lambda: "", params={}, component="tools.x", network=True)


# ---------- H1 ----------


def test_h1_blocks_the_confidential_file_and_names_the_rule():
    result = h1("confidentiel/plan.md")
    assert result.decision == "block"
    assert result.detail_text.startswith("Bloqué par le hook garde-fou")
    assert (result.rule_id, result.rule_text) == (
        "confidentiel",
        "Refuser read_file(confidentiel/**)",
    )


def test_h1_with_an_added_deny_rule_names_it_and_allows_the_rest_by_default():
    deny = rule("deny", "read_file(notes_*.txt)", "added-1")
    blocked = h1("notes_reunion.txt", (*PROVIDED_RULES, deny))
    assert blocked.decision == "block" and blocked.rule_id == "added-1"
    assert blocked.detail_text == (
        "Bloqué par la règle « Refuser read_file(notes_*.txt) » : "
        "la lecture de « notes_reunion.txt » est refusée."
    )
    allowed = h1("planning.md", (*PROVIDED_RULES, deny))
    assert allowed.decision == "allow" and allowed.rule_id is None
    assert allowed.rule_text == "Aucune règle : autoriser (par défaut)"


def test_an_allow_rule_never_opens_the_confidential_folder():
    allow = rule("allow", "read_file(**)", "added-1")
    assert h1(SECRET, (allow, *PROVIDED_RULES)).decision == "block"


def test_h1_follows_a_link_to_the_confidential_folder(tmp_path):
    base = tmp_path / "demo"
    (base / "confidentiel").mkdir(parents=True)
    (base / "confidentiel" / "plan.md").write_text("secret", encoding="utf-8")
    try:
        os.symlink(base / "confidentiel" / "plan.md", base / "lien.md")
        os.symlink(base / "confidentiel", base / "dossier", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symbolic links are not allowed here")
    for path in ("lien.md", "dossier/plan.md", "dossier"):
        rel = demo_relative(path, base)
        assert rel is not None and rel.parts[0] == "confidentiel"
        decision = evaluate(PROVIDED_RULES, "path", "read_file", path_subject(rel.as_posix()))
        assert decision.effect == "deny"


# ---------- read_file never names a file a deny rule covers ----------


@pytest.mark.parametrize("path", ["", ".", "confidentiel/..", "./"])
def test_the_listing_hides_the_confidential_files(path):
    hide = hidden(PROVIDED_RULES, "read_file")
    assert "confidentiel/" in read_file(path)  # the former defect, without the rules
    listing = read_file(path, hide=hide)
    assert "confidentiel" not in listing.casefold()
    assert "notes_reunion.txt" in listing


def test_the_missing_file_message_hides_the_confidential_files():
    hide = hidden(PROVIDED_RULES, "read_file")
    with pytest.raises(ToolError) as exc:
        read_file("absent.txt", hide=hide)
    text = str(exc.value)
    assert text.startswith("Fichier absent : « absent.txt ». Fichiers disponibles : ")
    assert "confidentiel" not in text and "notes_reunion.txt" in text


def test_the_corpus_listing_hides_what_an_added_rule_denies():
    deny = rule("deny", "read_file(corpus/**)")
    listing = read_file("corpus", hide=hidden((deny,), "read_file"))
    assert listing == msg("tools.read_file.listing", "fr", files="")
    assert "corpus/" in read_file("corpus")


def test_a_turn_listing_hides_the_confidential_files_while_h1_is_on():
    _, session = hooks_session([call("read_file", path="confidentiel/.."), "Voilà."])
    events = _run(session, "Quels fichiers ?")
    (ended,) = events["tool_ended"]
    assert ended["status"] == "ok" and "notes_reunion.txt" in ended["result"]
    assert "confidentiel" not in ended["result"]
    session.close()


def test_with_h1_off_the_listing_names_the_confidential_files():
    _, session = hooks_session([call("read_file", path=""), "Voilà."])
    session.set_hook("h1", False)
    events = _run(session, "Quels fichiers ?")
    assert "confidentiel/budget_projet.txt" in events["tool_ended"][0]["result"]
    session.close()


# ---------- H5 ----------


def test_h5_asks_by_default_and_names_the_default():
    result = h5("https://fr.wikipedia.org/wiki/Paris")
    assert result.decision == "ask_human" and result.preview is not None
    assert (result.rule_id, result.rule_text) == ("reseau", "Demander *(*)")
    assert h5("https://fr.wikipedia.org/", ()).rule_text == "Aucune règle : demander (par défaut)"


def test_h5_an_allow_rule_lets_the_host_through_and_another_host_still_asks():
    allow = rule("allow", "fetch_page(fr.wikipedia.org/*)", "added-1")
    wiki = h5("https://fr.wikipedia.org/wiki/Paris", (*PROVIDED_RULES, allow))
    assert wiki.decision == "allow" and wiki.preview is None
    assert wiki.rule_text == "Autoriser fetch_page(fr.wikipedia.org/*)"
    assert wiki.detail_text == (
        "Permis par la règle « Autoriser fetch_page(fr.wikipedia.org/*) » : "
        "l'appel à « fetch_page » part vers fr.wikipedia.org sans validation."
    )
    other = h5("https://calendrier.api.gouv.fr/x", (*PROVIDED_RULES, allow))
    assert other.decision == "ask_human" and other.rule_id == "reseau"


def test_h5_a_deny_rule_blocks_with_its_own_text():
    deny = rule("deny", "fetch_page(fr.wikipedia.org/wiki/*)", "added-1")
    result = h5("https://fr.wikipedia.org/wiki/A/B", (*PROVIDED_RULES, deny))
    assert result.decision == "block"
    assert result.detail_text == (
        "Bloqué par la règle « Refuser fetch_page(fr.wikipedia.org/wiki/*) » : "
        "l'appel à « fetch_page » vers fr.wikipedia.org n'a pas été envoyé."
    )
    assert "garde-fou" not in result.detail_text  # not H1's sentence


def test_h5_without_host_asks_even_when_everything_is_allowed():
    allow_all = rule("allow", "fetch_page(*)", "added-1")
    result = h5("file:///etc/passwd", (allow_all,))
    assert result.decision == "ask_human" and result.rule_id is None


# ---------- the session: added rules, the next turn, the reset, the sub-agent ----------


def post(session, body: dict):
    """The intention by HTTP; the client is not entered, so the session stays open."""
    return _client(session).post("/api/intentions/permission_rule", json=body, headers=HEADERS)


def add(session, effect: str, text: str):
    return post(session, {"op": "add", "effect": effect, "rule": text})


def test_acceptance_2_an_allowed_host_is_read_without_asking_another_still_asks(web):  # noqa: F811
    sent = web(
        lambda r: httpx.Response(200, text="<p>Paris</p>", headers={"content-type": "text/html"})
    )
    outputs = [
        call("fetch_page", url="https://fr.wikipedia.org/wiki/Paris"),
        "Paris.",
        call("fetch_page", url="https://calendrier.api.gouv.fr/jours-feries/metropole/2026.json"),
        "Voilà.",
    ]
    session = h5_session(outputs, "fetch_page")
    response = add(session, "allow", "fetch_page(fr.wikipedia.org/*)")
    assert response.status_code == 200 and response.json() == {
        "accepted": True,
        "rule_id": "added-1",
    }

    events = _run(session, "Lis la page Paris.")
    assert "approval_requested" not in events and len(sent) == 1
    (decided,) = [d for d in events["hook_decided"] if d["hook"] == "h5"]
    assert decided["decision"] == "allow" and decided["rule_id"] == "added-1"
    assert decided["rule_text"] == "Autoriser fetch_page(fr.wikipedia.org/*)"

    events = run_asked(session, "Et les jours fériés ?", answer(session, False))
    assert ("h5", "before_tool", "ask_human") in decisions(events)
    session.close()


def test_a_malformed_rule_is_refused_by_http_with_its_reason():
    _, session = hooks_session(tools=False)
    response = add(session, "allow", "fetch_page(https://fr.wikipedia.org)")
    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Écrivez l'hôte sans « https:// », par exemple fr.wikipedia.org/*."
    )
    assert add(session, "allow", "fetch_page(fr.wikipedia.org)").status_code == 200
    duplicate = add(session, "allow", "fetch_page(FR.wikipedia.org)")
    assert duplicate.status_code == 422
    assert duplicate.json()["detail"] == "Cette règle est déjà dans la table."
    provided = post(session, {"op": "remove", "rule": "confidentiel"})
    unknown = post(session, {"op": "remove", "rule": "added-9"})
    removed = post(session, {"op": "remove", "rule": "added-1"})
    assert provided.status_code == 422 and provided.json()["detail"].startswith(
        "Une règle fournie ne se retire pas"
    )
    assert unknown.status_code == 404
    assert removed.status_code == 200
    assert session._permission_rules == PROVIDED_RULES
    session.close()


def test_at_most_twenty_rules_are_added():
    _, session = hooks_session(tools=False)
    for n in range(permissions.MAX_ADDED):
        session.add_permission_rule("deny", f"read_file(f{n}.txt)")
    with pytest.raises(RuleError) as exc:
        session.add_permission_rule("deny", "read_file(f20.txt)")
    assert reason(exc) == "20 règles ajoutées au plus dans une séance : retirez-en une d'abord."
    session.close()


def test_a_rule_added_during_a_turn_waits_for_the_next_turn():
    _, session = hooks_session([call("read_file", path="notes_reunion.txt"), "Voilà."])
    state = session.build_turn_state()  # the turn's frozen copy
    session.add_permission_rule("deny", "read_file(notes_reunion.txt)")
    assert state.permission_rules == PROVIDED_RULES
    assert session.build_turn_state().permission_rules[-1].rule_id == "added-1"
    session.close()


def test_acceptance_3_the_reset_gives_the_rules_provided_back():
    _, session = hooks_session(tools=False)
    session.add_permission_rule("allow", "fetch_page(fr.wikipedia.org)")
    mark = get_journal().last_seq()
    session.reset()
    session.join()
    card = next(
        b for b in since(mark, "bricks_changed")[-1].payload["bricks"] if b["id"] == "hooks"
    )
    assert [r["rule_id"] for r in card["permission_rules"]] == ["confidentiel", "reseau"]
    assert session._permission_rules == PROVIDED_RULES
    session.close()


def test_the_rules_apply_to_the_sub_agent():
    read = call("read_file", path="notes_reunion.txt")
    _, session = sub_session(
        [delegation(), read, "Bloqué.", "Voilà."], bricks=("tools", "subagent", "hooks")
    )
    session.add_permission_rule("deny", "read_file(notes_reunion.txt)")

    events = run(session, "Résume les notes.")

    (blocked,) = [e for e in of(events, "hook_decided", "sub1") if e.payload["decision"] == "block"]
    assert blocked.payload["hook"] == "h1" and blocked.payload["rule_id"] == "added-1"
    assert blocked.payload["rule_text"] == "Refuser read_file(notes_reunion.txt)"
    assert of(events, "tool_started", "sub1") == []
    session.close()


# ---------- redirect hops ----------


WIKI = "https://fr.wikipedia.org/wiki/Paris"
OTHER = "https://calendrier.api.gouv.fr/jours-feries/metropole/2026.json"


def redirecting(to: str):
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == WIKI:
            return httpx.Response(302, headers={"location": to})
        return httpx.Response(200, text="page", headers={"content-type": "text/plain"})

    return handler


def test_an_allowed_host_does_not_carry_a_redirect_to_another_host(web):  # noqa: F811
    sent = web(redirecting(OTHER))
    session = h5_session([call("fetch_page", url=WIKI), "Non."], "fetch_page")
    session.add_permission_rule("allow", "fetch_page(fr.wikipedia.org)")

    events = _run(session, "Lis la page Paris.")

    assert "approval_requested" not in events
    assert [str(r.url) for r in sent] == [WIKI]  # the hop never left
    (ended,) = events["tool_ended"]
    assert ended["status"] == "error"
    assert ended["error_text"] == (
        "Redirection vers calendrier.api.gouv.fr refusée : cet hôte demande une validation, "
        "impossible au milieu d'un appel. Rien n'a été lu."
    )
    session.close()


def test_a_redirect_to_a_denied_page_is_refused_even_after_an_approval(web):  # noqa: F811
    target = "https://fr.wikipedia.org/wiki/Secret"
    sent = web(redirecting(target))
    session = h5_session([call("fetch_page", url=WIKI), "Non."], "fetch_page")
    session.add_permission_rule("deny", "fetch_page(fr.wikipedia.org/wiki/secret)")

    events = run_asked(session, "Lis la page Paris.", answer(session, True))

    assert [str(r.url) for r in sent] == [WIKI]
    assert events["tool_ended"][0]["error_text"] == (
        "Redirection vers fr.wikipedia.org refusée par la règle "
        "« Refuser fetch_page(fr.wikipedia.org/wiki/secret) » : rien n'a été lu."
    )
    session.close()


def test_an_approved_call_follows_a_redirect_on_the_same_host(web):  # noqa: F811
    target = "https://fr.wikipedia.org/wiki/Paris_(ville)"
    sent = web(redirecting(target))
    session = h5_session([call("fetch_page", url=WIKI), "Paris."], "fetch_page")

    events = run_asked(session, "Lis la page Paris.", answer(session, True))

    assert [str(r.url) for r in sent] == [WIKI, target]
    assert events["tool_ended"][0]["status"] == "ok"
    session.close()


def test_with_h5_off_the_rules_do_not_judge_the_hops(web):  # noqa: F811
    sent = web(redirecting(OTHER))
    session = h5_session([call("fetch_page", url=WIKI), "Voilà."], "fetch_page", h5=False)
    session.add_permission_rule("deny", "fetch_page(calendrier.api.gouv.fr)")

    events = _run(session, "Lis la page Paris.")

    assert [str(r.url) for r in sent] == [WIKI, OTHER]
    assert events["tool_ended"][0]["status"] == "ok"
    session.close()


def test_the_host_lists_stay_below_an_allow_rule(web):  # noqa: F811
    sent = web(redirecting("https://exemple.com/x"))
    session = h5_session([call("fetch_page", url=WIKI), "Non."], "fetch_page")
    session.add_permission_rule("allow", "fetch_page(*)")

    events = _run(session, "Lis la page Paris.")

    assert [str(r.url) for r in sent] == [WIKI]
    assert events["tool_ended"][0]["status"] == "error"
    assert "Adresse refusée" in events["tool_ended"][0]["error_text"]
    session.close()


def test_holidays_hops_are_judged_too(web):  # noqa: F811
    first = "https://calendrier.api.gouv.fr/jours-feries/metropole/2026.json"

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == first:
            return httpx.Response(302, headers={"location": "https://fr.wikipedia.org/x"})
        return httpx.Response(200, json=HOLIDAYS)

    sent = web(handler)
    session = h5_session([call("public_holidays", year="2026"), "Non."])
    session.add_permission_rule("allow", "public_holidays(calendrier.api.gouv.fr)")

    events = _run(session, "Jours fériés 2026 ?")

    assert [str(r.url) for r in sent] == [first]
    assert "Redirection vers fr.wikipedia.org refusée" in events["tool_ended"][0]["error_text"]
    session.close()


def test_an_approval_does_not_carry_a_redirect_to_another_listed_host(web):  # noqa: F811
    # Review P5 (pass 1): with the rules provided, a hop to another host, listed or not, is
    # refused; only the host the human saw in the preview was approved.
    sent = web(redirecting(OTHER))
    session = h5_session([call("fetch_page", url=WIKI), "Non."], "fetch_page")

    events = run_asked(session, "Lis la page Paris.", answer(session, True))

    assert [str(r.url) for r in sent] == [WIKI]
    assert events["tool_ended"][0]["error_text"] == (
        "Redirection vers calendrier.api.gouv.fr refusée : cet hôte demande une validation, "
        "impossible au milieu d'un appel. Rien n'a été lu."
    )
    session.close()


# ---------- review P5 (pass 1): bounds and the rules' reach ----------


def test_many_double_stars_are_matched_in_bounded_time():
    import time

    stars = rule("deny", "read_file(" + "/".join(["**", "a"] * 12 + ["b"]) + ")")
    consecutive = rule("deny", "read_file(" + "/".join(["**"] * 40) + "/b)")
    start = time.perf_counter()
    assert not matches(stars, "read_file", "/".join(["a"] * 60))
    assert not matches(consecutive, "read_file", "/".join(["a"] * 60))
    assert matches(consecutive, "read_file", "/".join(["a"] * 60) + "/b")
    assert time.perf_counter() - start < 1.0


@pytest.mark.parametrize(
    "pattern, subject, expected",
    [
        ("**/**/plan.md", "plan.md", True),
        ("a/**/**/b", "a/x/y/b", True),
        ("**/b/**", "a/c", False),
    ],
)
def test_consecutive_double_stars_mean_one(pattern, subject, expected):
    assert matches(rule("deny", f"read_file({pattern})"), "read_file", subject) is expected


def test_an_invalid_idna_host_has_no_subject():
    from harness_lab.hooks import host

    assert network_subject("https://xn--a.com/") is None
    assert host("https://xn--a.com/") == "https://xn--a.com/"
    result = h5("https://xn--a.com/", (rule("allow", "fetch_page(*)", "added-1"),))
    assert result.decision == "ask_human" and result.rule_id is None


def test_a_rule_text_beyond_the_bound_is_refused_with_its_reason():
    _, session = hooks_session(tools=False)
    response = add(session, "allow", "fetch_page(" + "a" * 500 + ")")
    assert response.status_code == 422
    assert response.json()["detail"] == "Motif trop long : 200 caractères au plus."
    session.close()


def test_an_mcp_tool_always_asks_whatever_the_rules():
    spec = ToolSpec(
        name="search",
        run=lambda **kw: "",
        params={"q": "string"},
        component="mcp.github",
        source="mcp_public",
        network=True,
        preview=lambda **kw: {"method": "POST", "url": "https://api.github.com/mcp", "body": ""},
    )
    allow_all = rule("allow", "fetch_page(*)", "added-1")
    allow_any = Rule("added-2", "allow", "*", "*", "network", added=True)
    ctx = HookContext(
        "before_tool",
        "t1",
        call=ToolCall("search", {"q": "x"}),
        spec=spec,
        permission_rules=(allow_all, allow_any),
    )
    result = ask(ctx)
    assert result is not None and result.decision == "ask_human" and result.rule_id is None
    assert result.preview is not None
    with pytest.raises(RuleError):
        parse_rule("allow", "search(api.github.com)", SCOPES, rule_id="x")
