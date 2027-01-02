"""U7: the page Évaluation's texts (`evaluation.*`, three languages), its modules' contract, and
what the Harnais keeps (the badge, « En faire un cas » leading to the tab)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
import yaml

from harness_lab import config

STATIC = config.repo_root() / "src" / "harness_lab" / "web" / "static"
MODULES = (
    "evaluation.js",
    "evaluation-answers.js",
    "evaluation-guide.js",
    "evaluation-case.js",
    "evaluation-compare.js",
    "evaluation-ui.js",
)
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
    # The launches are described by that note, the first click's (V13) included.
    assert SCRIPTS["evaluation.js"].count('"aria-describedby", "ev-launch-note"') == 2
    assert '"aria-describedby", "ev-start-case ev-launch-note"' in SCRIPTS["evaluation.js"]


def test_the_session_state_has_its_label_in_the_event_log():
    assert _ui("fr")["main"]["log"]["session_states"]["agent_eval"] == "évaluation de l'agent"
    for lang in ("en", "de"):
        assert _ui(lang)["main"]["log"]["session_states"]["agent_eval"].strip()


def test_before_any_run_the_page_says_the_three_things_to_do():
    """V13: the sentences of the spec; the first one names the button as it is written."""
    french = _ui("fr")["evaluation"]
    assert [french["start"][k] for k in ("first", "second", "third")] == [
        "Cliquez « Lancer 3 fois » sur ce cas.",
        "Comparez les trois réponses.",
        "Changez le modèle ou le prompt, relancez, comparez.",
    ]
    for lang in LANGS:
        texts = _ui(lang)
        assert texts["evaluation"]["case"]["run_three"] in texts["evaluation"]["start"]["first"]


def test_the_journal_is_technical_in_the_three_languages():
    titles = [_ui(lang)["evaluation"]["result"]["journal"] for lang in LANGS]
    assert titles == [
        "Journal technique de chaque essai",
        "Technical journal of each try",
        "Technisches Journal jedes Versuchs",
    ]


# ---------- the modules' contract ----------


def test_the_data_never_go_through_html():
    for gone in ("innerHTML", "insertAdjacentHTML", "localStorage", "setInterval"):
        assert gone not in SCRIPT, gone
    assert "const POLL_MS = 1000;" in SCRIPT  # the next request leaves a second after the answer


def test_the_page_reuses_the_footprint_table_and_changes_only_the_window():
    assert 'from "./footprint-table.js"' in SCRIPTS["evaluation-case.js"]
    own = "\n".join(text for name, text in SCRIPTS.items() if name != "evaluation-guide.js")
    assert set(re.findall(r"/api/intentions/(\w+)", own)) == {"stop", "context_window"}
    # V9: the guided tour's line, on the learner's click alone: its own marks, the next
    # scenario, the system prompt a step saves; a run goes through the page's button.
    guide = SCRIPTS["evaluation-guide.js"]
    assert set(re.findall(r"/api/intentions/(\w+)", guide)) == {"scenario", "system_prompt"}
    assert set(re.findall(r'stepPost\("(\w+)"', guide)) == {"guide_mark", "guide_do"}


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


# ---------- V13: « Les réponses », drawn by the real module ----------

# What evaluation-answers.js asks of a page: nodes, classes, attributes, a fragment.
DOM = """
class Node {
  constructor(tag) {
    Object.assign(this, { tag, own: "", children: [], attributes: {}, dataset: {}, listeners: {} });
  }
  set className(v) { this.attributes.class = v; }
  get className() { return this.attributes.class ?? ""; }
  set textContent(v) { this.children = []; this.own = String(v); }
  get textContent() { return this.own + this.children.map((c) => c.textContent).join(""); }
  append(...nodes) {
    for (const n of nodes) this.appendChild(n.own === undefined ? document.createTextNode(n) : n);
  }
  appendChild(n) { this.children.push(...(n.tag === "#fragment" ? n.children : [n])); return n; }
  prepend(n) { this.children.unshift(n); }
  setAttribute(k, v) { this.attributes[k] = v; }
  setAttributeNS(_, k, v) { this.attributes[k] = v; }
  addEventListener(name, fn) { this.listeners[name] = fn; }
  all(test) { return this.children.flatMap((c) => [...(test(c) ? [c] : []), ...c.all(test)]); }
  by(name) { return this.all((n) => n.className?.split(" ").includes(name)); }
}
globalThis.document = {
  documentElement: new Node("html"),
  createElement: (tag) => new Node(tag),
  createElementNS: (_, tag) => new Node(tag),
  createDocumentFragment: () => new Node("#fragment"),
  createTextNode: (text) => { const n = new Node("#text"); n.own = String(text); return n; },
  querySelectorAll: () => [],
  addEventListener: () => {},
};
globalThis.addEventListener = () => {};
globalThis.ResizeObserver = class { observe() {} };
"""

ANSWER = "# Bilan\n\n<script>alert(1)</script> **gras**\n" + "mot " * 200


def _answers(tmp_path, columns: list[dict], raw: bool) -> dict:
    """The block drawn by node from the page's own modules (only the page is a double)."""
    folder = tmp_path / "static"
    folder.mkdir(exist_ok=True)
    (folder / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    for name in ("evaluation-answers.js", "evaluation-ui.js", "i18n.js", "icons.js", "markdown.js"):
        shutil.copy(STATIC / name, folder / name)
    given = {
        "texts": {"language": "fr", "texts": _ui("fr")},
        "columns": columns,
        "raw": raw,
    }
    (tmp_path / "given.json").write_text(json.dumps(given), encoding="utf-8")
    script = tmp_path / "run.mjs"
    script.write_text(
        DOM
        + """
import { readFileSync } from "node:fs";
const given = JSON.parse(readFileSync(new URL("./given.json", import.meta.url), "utf-8"));
globalThis.fetch = async () => ({ ok: true, json: async () => given.texts });
const { ready } = await import("./static/i18n.js");
await ready;
const { answersBlock } = await import("./static/evaluation-answers.js");
const opened = new Set(["k2|0"]);
const box = answersBlock({ columns: given.columns, raw: given.raw, onRaw: () => {}, opened });
const texts = (node, name) => node.by(name).map((n) => n.textContent);
process.stdout.write(JSON.stringify({
  asked: texts(box, "ev-asked"),
  pressed: box.all((n) => n.attributes["aria-pressed"]).map((n) =>
    [n.textContent, n.attributes["aria-pressed"]]),
  columns: box.by("ev-answer").map((column) => ({
    head: column.all((n) => n.tag === "h4")[0].textContent,
    failed: column.className.includes("is-failed"),
    soft: texts(column, "ev-soft"),
    names: texts(column, "ev-step-name"),
    texts: texts(column, "ev-text"),
    faults: column.by("ev-fault").map((n) => [n.children[0].tag, n.textContent]),
    bold: column.all((n) => n.tag === "strong").map((n) => n.textContent),
    scripts: column.all((n) => n.tag === "script").length,
    open: column.all((n) => n.tag === "details").map((n) => n.open),
  })),
}));
""",
        encoding="utf-8",
    )
    done = subprocess.run(
        [shutil.which("node") or "node", str(script)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _step(kind: str, title: str, text: str = "", **more) -> dict:
    return {"actor": "model", "kind": kind, "title_text": title, "text": text, "faults": []} | more


def _column(n: int, trial: dict | None, prompt: str = "Résume.", **more) -> dict:
    return {"key": f"k{n}", "name": f"Essai {n}", "trial": trial, "prompt": prompt} | more


TRIES = [
    _column(
        1,
        {
            "status": "failed",
            "steps": [
                _step(
                    "ask",
                    "Le modèle demande",
                    "Je lis.",
                    tool="read_file",
                    arguments='path="x"',
                    faults=["pas x", "pas y"],
                ),
                _step("result", "Le harnais rend", "ligne 1\nligne 2", tool="read_file"),
                _step("answer", "Le modèle répond", ANSWER),
            ],
        },
    ),
    _column(
        2,
        {
            "status": "passed",
            "steps": [_step("answer", "Le modèle répond", "Oui.", reasoning="Je pense.")],
        },
    ),
    _column(3, {"status": "not_run", "reason_text": "arrêté", "steps": []}),
    _column(4, {"status": "passed", "forgotten": True, "steps": []}),
    _column(
        5,
        {
            "status": "not_run",
            "reason_text": "arrêté",
            "steps": [_step("answer", "Le modèle répond", "Début")],
        },
    ),
]


@pytest.mark.parametrize("raw", [False, True])
def test_the_answers_are_drawn_whole_formatted_or_exact(tmp_path, raw):
    drawn = _answers(tmp_path, TRIES, raw)
    first, second, third, fourth, fifth = drawn["columns"]

    assert drawn["asked"] == ["Résume."]  # once for all the tries
    assert drawn["pressed"] == [
        ["Mis en forme", str(not raw).lower()],
        ["Texte brut", str(raw).lower()],
    ]
    assert [c["head"] for c in drawn["columns"]] == [
        "Essai 1 Échoué",
        "Essai 2 Réussi",
        "Essai 3 Non lancé",
        "Essai 4 Réussi",
        "Essai 5 Non lancé",
    ]
    assert [c["failed"] for c in drawn["columns"]] == [True, False, False, False, False]
    assert first["names"] == ["Le modèle demande", "Le harnais rend read_file", "Le modèle répond"]
    assert first["texts"][:3] == ["Je lis.", 'read_file(path="x")', "ligne 1\nligne 2"]
    assert first["faults"] == [["svg", "Règle non respectée ici : pas x et pas y"]]
    answer = first["texts"][3]
    assert "<script>alert(1)</script>" in answer and first["scripts"] == 0  # a text, never run
    assert answer.count("mot") == 200
    assert (answer == ANSWER) is raw
    assert first["bold"] == ([] if raw else ["gras"])
    assert second["texts"] == ["Je pense.", "Oui."] and second["open"] == [True]
    assert first["open"] == []  # no reasoning, no line for it
    assert third["soft"] == ["Arrêté."]
    assert fourth["soft"] == ["Les textes de cet essai ne sont plus en mémoire."]
    assert fifth["texts"] == ["Début"]  # stopped midway: what was played, and said to be so
    assert fifth["soft"] == [
        "Essai arrêté en cours de route : voici ce qui a été joué avant l'arrêt. "
        "Aucune règle n'est vérifiée."
    ]


def test_two_requests_that_differ_are_each_in_their_column_and_an_absent_case_is_said(tmp_path):
    passed = {"status": "passed", "steps": []}
    drawn = _answers(tmp_path, [_column(1, passed, "Lis."), _column(2, passed, "Read.")], False)
    assert drawn["asked"] == ["Lis.", "Read."]
    alone = _answers(
        tmp_path, [_column(1, passed), _column(2, None, None, note="Pas joué.")], False
    )
    assert alone["asked"] == ["Résume."]
    assert alone["columns"][1]["soft"] == ["Pas joué."]
