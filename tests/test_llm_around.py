"""S7, « Autour du modèle »: the page's own code (`static/llm.js`, its sections run in node on
a bare document, the shipped texts and the session's real events). The page starts itself when
it is imported, so the sections are cut out of the file, never rewritten here."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import httpx
import pytest
from fake_engine import FakeEngine
from test_cloud import Provider, _cloud_session, delta, sse
from test_llm_lab import SCREEN, _compare_reasoning, _generate, _reasoning_session
from test_model_switch import Tracker, _files, _session

from harness_lab.session import llm_lab
from harness_lab.trace.journal import get_journal
from harness_lab.ui_texts import load_ui_texts
from harness_lab.web.app import STATIC_DIR

# In the CI, node missing is a failure: these tests are part B's only ones there.
needs_node = pytest.mark.skipif(
    not shutil.which("node") and not os.environ.get("CI"), reason="node indisponible sur ce poste"
)

HARNESS = """
import { readFileSync } from "node:fs";

class Node {
  constructor() {
    this.children = []; this.own = ""; this.value = ""; this.dataset = {}; this.attributes = {};
    this.hidden = false; this.open = false;
  }
  get textContent() { return this.own + this.children.map((c) => c.textContent ?? c).join(""); }
  set textContent(value) { this.own = value; this.children = []; }
  setAttribute(name, value) { this.attributes[name] = value; }
  append(...nodes) { this.children.push(...nodes); }
  appendChild(node) { this.children.push(node); return node; }
  replaceChildren(...nodes) { this.own = ""; this.children = nodes; }
  querySelector(query) {
    const step = query.match(/data-step="(\\w+)"/)[1];
    return this.children.find((c) => c.dataset.step === step) ?? null;
  }
  focus() {}
  // U10: what `footprintTable` asks of a table.
  createTHead() { return this.appendChild(new Node()); }
  createTBody() { return this.appendChild(new Node()); }
  insertRow() { return this.appendChild(new Node()); }
  insertCell() { return this.appendChild(new Node()); }
}
const nodes = {};
const $ = (id) => (nodes[id] ??= new Node());
const el = (tag, className, value) => {
  const node = new Node();
  if (value !== undefined) node.textContent = value;
  return node;
};
const kept = {};
globalThis.localStorage = {
  getItem: (k) => kept[k] ?? null, setItem: (k, v) => (kept[k] = v),
  removeItem: (k) => delete kept[k],
};
const { content, given, uiTexts } = JSON.parse(readFileSync(0, "utf8"));
const text = (path, values = {}) => {
  const found = path.split(".").reduce((o, k) => o?.[k], content) ?? "";
  const raw = typeof found === "object" ? found[values.count === 1 ? "one" : "other"] : found;
  return raw.replace(/\\{(\\w+)\\}/g, (all, k) => values[k] ?? all);
};
const t = (key) => key;
// U5: the page's own footprint module, on the shipped texts (`t` above only names its key).
const { measured, footprintNotes, footprintRows, footprintTable, pictoEl } = await (async () => {
  globalThis.document ??= {
    documentElement: { lang: "fr" }, createElement: el, createElementNS: () => el("svg", ""),
    readyState: "complete", querySelectorAll: () => [], querySelector: () => null,
    addEventListener() {}, getElementById: () => null,
  };
  globalThis.addEventListener ??= () => {};
  const real = globalThis.fetch;
  globalThis.fetch = async () => ({ ok: true, json: async () => uiTexts });
  await (await import("./static/i18n.js")).ready;
  globalThis.fetch = real;
  const { iconEl } = await import("./static/icons.js");
  return { ...(await import("./static/footprint-table.js")), pictoEl: iconEl };
})();
const section = () => ({});
const decimals = () => new Intl.NumberFormat("en-GB", { maximumFractionDigits: 1 });
const READING_KEY = "reading";
const store = {
  content, textLimit: 2000, activeModel: null, session: {}, dist: {}, load: { timer: null },
  pending: { generate: null }, reading: { own: false, cost: { model: null, text: null } },
};
// U11: part D is its own module (`llm-structured.js`, run whole in `test_llm_structured`).
const structured = { settled: 0, event() {}, settle() { this.settled += 1; } };
const out = [];
"""


def _part(source: str, start: str, end: str) -> str:
    assert source.count(start) == 1, start
    return start + source.split(start, 1)[1].split(end, 1)[0]


FIELD = ("// ---------- S7: part B's own text ----------", "\n// ---------- ")
LOAD = ("// ---------- section A: the model's load ----------", "\n// ---------- ")
DURATION = ("const duration = (ms) =>", "\n\n")
JOURNAL = ("function applyEnvelope(envelope) {", "\n}\n")
BLOCK = ("function footprintBlock(", "\n}\n")


def _run(tmp_path: Path, parts: list[tuple[str, str]], script: str, given=None):  # noqa: ANN001, ANN202
    """What `script` pushed in `out`, run after these parts of the page's code."""
    source = (STATIC_DIR / "llm.js").read_text(encoding="utf-8")
    code = [
        _part(source, *part) + ("\n}\n" if part in (JOURNAL, BLOCK) else "\n") for part in parts
    ]
    path = tmp_path / "around.mjs"
    path.write_text(
        HARNESS + "\n".join(code) + script + "\nconsole.log(JSON.stringify(out));\n",
        encoding="utf-8",
    )
    static = tmp_path / "static"
    static.mkdir(exist_ok=True)
    (static / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    for name in ("footprint-table.js", "i18n.js", "icons.js"):
        shutil.copy(STATIC_DIR / name, static / name)
    texts = {"language": "fr", "texts": load_ui_texts("fr")}
    lab = llm_lab.load_lab_content("fr").model_dump()
    done = subprocess.run(
        [shutil.which("node") or "node", str(path)],
        input=json.dumps({"content": lab, "given": given, "uiTexts": texts}),
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@needs_node
def test_a_real_load_s_time_is_the_one_the_blocks_show(tmp_path):
    """The engine's creation takes 0.4 s: the time shown for the first three blocks is the one
    the session measured around it, « Prêt » has the whole load's."""
    tracker = Tracker({"A": FakeEngine()})
    paths = _files(tmp_path, "A")
    session = _session(tracker)
    opened = tracker.factory

    def slow(path: str, n_ctx: int) -> FakeEngine:
        time.sleep(0.4)
        return opened(path, n_ctx)

    session._engine_factory = slow
    assert session.boot(paths["A"]).result() == "ok"
    events = session.lab_state()["last_load"]
    engine = next(e["payload"] for e in events if e["payload"].get("step") == "engine")
    whole = events[-1]["payload"]["duration_ms"]
    assert 390 <= engine["duration_ms"] <= whole

    blocks, together, total = _run(
        tmp_path,
        [DURATION, LOAD],
        """
store.lastLoad = given;
renderLastLoad();
const [group, ready] = $("loading-blocks").children;
const [brace, inner] = group.children;
const last = (b) => b.children.at(-1).textContent;
out.push([...inner.children.map(last), last(ready)]);
out.push(brace.textContent);
out.push(duration(given.at(-1).payload.duration_ms));
""",
        events,
    )
    # U10: the three steps carry no time of their own, the brace says it once.
    assert blocks == [  # each of the three: its title alone, then « Prêt » and its time
        "Lire le fichiersur le disque",
        "Placer en mémoireles poids du modèle",
        "Réserver le contextesa mémoire de travail",
        f"en tout : {total}",
    ]
    shown = (
        f"{engine['duration_ms']:.0f} ms"
        if engine["duration_ms"] < 999.5
        else f"{engine['duration_ms'] / 1000:.1f} s"
    )
    assert together == f"Mesurées ensemble : {shown}"


@needs_node
def test_the_detail_folded_during_a_load_stays_folded(tmp_path):
    step = {"step": "release", "label_text": "", "duration_ms": 1, "elapsed_ms": 1}
    before, after = _run(
        tmp_path,
        [DURATION, LOAD],
        """
renderLoadBlocks(null);  // as a load starts
renderLoadDetail();
appendLoadStep(given);
out.push([$("loading-detail").hidden, $("loading-detail").open]);
$("loading-detail").open = false;
appendLoadStep(given);
out.push([$("loading-detail").hidden, $("loading-detail").open]);
""",
        step,
    )
    assert before == [False, True] and after == [False, False]


@needs_node
def test_part_b_s_text_follows_the_input_until_changed_then_is_never_overwritten(tmp_path):
    follows, own, reloaded, restored, same = _run(
        tmp_path,
        [FIELD],
        """
const look = () => [$("reading-prompt").value, store.reading.own, $("reading-restore").hidden,
  $("reading-source").textContent, kept[READING_KEY] ?? null];
const input = (value) => { $("llm-prompt").value = value; followInput(); };
const type = (value) => { $("reading-prompt").value = value; editReading(); };
input("un"); input("deux");
out.push(look());
type("le mien"); input("trois");
out.push(look());
$("reading-prompt").value = ""; store.reading.own = false;  // the page reloaded
loadReading();
out.push(look());
restoreReading(); input("quatre");
out.push(look());
type("autre"); type("quatre"); input("cinq");
out.push(look());
""",
    )
    follow = "Ce texte suit celui de l'Entrée (étape 1) tant que vous ne le modifiez pas."
    changed = "Vous avez modifié ce texte : celui de l'Entrée ne le remplace plus."
    assert follows == ["deux", False, True, follow, None]
    assert own == reloaded == ["le mien", True, False, changed, "le mien"]
    assert restored == ["quatre", False, True, follow, None]
    assert same == ["cinq", False, True, follow, None]


@needs_node
def test_part_b_says_why_a_text_cannot_be_sent(tmp_path):
    problems = _run(
        tmp_path,
        [FIELD],
        """
for (const value of ["", " \\n", "a", "🙂".repeat(2000), "a".repeat(2001)]) {
  $("reading-prompt").value = value;
  renderReadingField();
  out.push([$("reading-problem").textContent, $("reading-prompt").attributes["aria-invalid"]]);
}
""",
    )
    empty = ["Écrivez un texte à envoyer.", "true"]
    # 2,000 characters as the session counts them (an emoji is one).
    assert problems[:4] == [empty, empty, ["", "false"], ["", "false"]]
    assert problems[4] == ["Texte trop long : 2,000 caractères au plus.", "true"]


@needs_node
def test_the_cost_said_before_the_click_is_the_active_model_s_or_none(tmp_path):
    """A switch from a cloud model to another: the former one's cost goes at once, and stays
    away when the new one's cannot be read."""
    shown = _run(
        tmp_path,
        [FIELD],
        """
const look = () => {
  renderCloudNotice();
  out.push([$("reading-cloud").hidden, $("reading-cloud-warning").textContent,
    $("reading-cloud-cost").textContent]);
};
store.activeModel = { id: "a", kind: "cloud", warning_text: "Chez A" };
store.reading.cost = { model: "a", text: "Coût de A" };
look();
store.activeModel = { id: "b", kind: "cloud", warning_text: "Chez B" };
look();
store.reading.cost = { model: "b", text: "Coût de B" };
look();
store.activeModel = { id: "f", kind: "file" };
look();
""",
    )
    assert shown == [
        [False, "Chez A", "Coût de A"],
        [False, "Chez B", ""],
        [False, "Chez B", "Coût de B"],
        [True, "", ""],
    ]


@needs_node
def test_back_to_rest_the_button_is_free_at_once(tmp_path):
    """The end of the generation never came (it could not be traced): the session's `idle` is
    enough, without waiting for `/api/llm_lab`."""
    free, asking = _run(
        tmp_path,
        [JOURNAL],
        """
function feedBar() {}
function renderModel() {}
function refreshWitness() {}
function renderBusy() { out.push(store.pending.generate); }
const idle = { seq: 1, kind: "session_state", payload: { state: "idle", reason_text: null } };
store.pending.generate = "llm3";
applyEnvelope(idle);
store.pending.generate = "…";  // the click's answer is still awaited
applyEnvelope(idle);
""",
    )
    assert free is None and asking == "…"


# ---------- S8: part C ----------

PART_C = ("// ---------- section C: reasoning", "\n// ---------- ")


@needs_node
def test_part_c_s_cost_is_the_active_model_s_or_none(tmp_path):
    shown = _run(
        tmp_path,
        [PART_C],
        """
function markBlocked() {}
function busyReason() { return null; }
function anyPending() { return false; }
store.reasoning = { mode: "toggle", reserve: 1536 };
store.twice = { cost: { model: "a", text: "Deux appels, chez A" } };
const look = () => {
  renderReasoning();
  out.push([$("twice-cloud").hidden, $("twice-cloud-cost").textContent]);
};
store.activeModel = { id: "a", kind: "cloud", warning_text: "Chez A" };
look();
store.activeModel = { id: "b", kind: "cloud", warning_text: "Chez B" };
look();
store.activeModel = { id: "f", kind: "file" };
look();
""",
    )
    assert shown == [[False, "Deux appels, chez A"], [False, ""], [True, ""]]


@needs_node
def test_back_to_rest_part_c_s_button_is_free_at_once(tmp_path):
    free, asking = _run(
        tmp_path,
        [JOURNAL],
        """
function feedBar() {}
function renderModel() {}
function refreshWitness() {}
function renderBusy() { out.push(store.pending.twice); }
const idle = { seq: 1, kind: "session_state", payload: { state: "idle", reason_text: null } };
store.pending.twice = "llm3";
applyEnvelope(idle);
store.pending.twice = "…";
applyEnvelope(idle);
""",
    )
    assert free is None and asking == "…"


@needs_node
def test_back_to_rest_and_only_then_part_d_is_settled(tmp_path):
    """U11: an answer whose end never came is closed by the session's `idle`, not before."""
    running, rest = _run(
        tmp_path,
        [JOURNAL],
        """
function feedBar() {}
function renderModel() {}
function refreshWitness() {}
function renderBusy() { out.push(structured.settled); }
for (const state of ["llm_lab", "idle"]) {
  applyEnvelope({ seq: 1, kind: "session_state", payload: { state, reason_text: null } });
}
""",
    )
    assert (running, rest) == (0, 1)


@needs_node
def test_part_c_s_greyed_button_says_a_whole_sentence(tmp_path):
    """The capabilities' reason is a clause, or already whole sentences; without a model, the
    page's own line says it."""
    always, never, small, none = _run(
        tmp_path,
        [PART_C],
        """
let blocked = null;
function markBlocked(button, value) { blocked = value; }
function busyReason() { return null; }
function anyPending() { return false; }
store.twice = { cost: { model: null, text: null } };
store.activeModel = { id: "f", kind: "file" };
const look = (mode, reason_text) => {
  store.reasoning = { mode, reason_text, reserve: 1536 };
  renderReasoning();
  out.push([blocked, $("reasoning-reason").textContent]);
};
look("always", "raisonne à chaque réponse");
look("never", "le gabarit n'a pas de variable de raisonnement");
look("never", "Indisponible : la fenêtre est trop petite. Agrandissez-la.");
store.activeModel = null;
look("unknown", "capacités non lues");
""",
    )
    assert always == [
        True,
        "Toujours : ce modèle raisonne à chaque réponse, impossible de lui poser la question"
        " sans réflexion.",
    ]
    assert never == [
        True,
        "Comparaison indisponible avec ce modèle : le gabarit n'a pas de variable de raisonnement.",
    ]
    assert small == [True, "Indisponible : la fenêtre est trop petite. Agrandissez-la."]
    assert none[1] == ""


# The page around part C: its nodes by class, the click's POST answered when the test says so.
TWICE = """
Node.prototype.querySelector = function (query) {
  this.named ??= {};
  const name = query.match(/\\.twice-(\\w+)/)[1];
  return (this.named[name] ??= new Node());
};
Object.defineProperty(Node.prototype, "classList", {
  get() { return { toggle() {}, remove() {}, add() {} }; },
});
const LANES = ["a", "b"];
const compareLane = (id) => /\\.(a|b)$/.exec(id || "")?.[1] ?? null;
const samplingFr = (trace) => `T ${trace.temperature}`;
const samplingToSend = () => ({});
const refusalText = (answer) => answer.body.detail;
const markBlocked = () => {};
const busyReason = () => null;
const anyPending = () => store.pending.twice !== null;
const renderBusy = () => renderReasoning();
store.pending.twice = null;
store.reasoning = { mode: "toggle", reserve: 1536 };
store.activeModel = { id: "f", kind: "file", label: "Modèle" };
store.twice = { id: null, asking: false, held: [], lanes: null, cost: { model: null, text: null } };
let reply;
const post = () => new Promise((resolve) => (reply = resolve));
const status = () => $("twice-status").textContent;
const side = (id) =>
  Object.fromEntries(
    ["thought", "answer", "state", "note"].map((n) => [n, twiceNode(id, n).textContent])
  );
$("reading-prompt").value = "Combien ?";
// U10: the common table's heading and rows, `null` while it is not shown.
const table = () => {
  const node = $("twice-footprint");
  if (node.hidden) return null;
  const [head, body] = node.children[0].children;
  return [...head.children, ...body.children].map((r) => r.children.map((c) => c.textContent));
};
const refuse = async () => {
  const asked = compareReasoning();
  reply({ ok: false, body: { detail: "Refus de test." } });
  await asked;
};
const start = async () => {
  const asked = compareReasoning();
  return async (id) => { reply({ ok: true, body: { request_id: id } }); await asked; };
};
"""


def _twice(tmp_path, events, script):  # noqa: ANN001, ANN202
    given = [
        {"kind": e.kind, "step_id": e.step_id, "payload": e.payload}
        for e in events
        if e.kind
        in ("llm_generation_started", "llm_token", "reasoning_cut", "llm_generation_ended")
    ]
    return _run(tmp_path, [DURATION, FIELD, PART_C, BLOCK], TWICE + script, given)


@needs_node
def test_part_c_shows_its_run_even_when_it_ends_before_the_click_s_answer(tmp_path):
    engine, session = _reasoning_session("")
    engine.outputs = ["Quatre.", "Je compte.\n</think>\n\nQuatre."]
    run, events = _compare_reasoning(session, reasoning=False, reasoning_b=True)
    early, late, after, refused, again = _twice(
        tmp_path,
        events,
        f"""
const answer = await start();
given.forEach(twiceEvent);  // all of it before the POST's answer: held
out.push(status());
await answer("{run}");
out.push([status(), side("a"), side("b"), store.pending.twice, table()]);
for (const e of given) {{  // stage 4's or another tab's run, afterwards
  const other = JSON.parse(JSON.stringify(e).replaceAll("{run}.", "llm99."));
  twiceEvent(other);
}}
out.push([status(), side("a").answer, side("b").answer]);
const figures = JSON.stringify(table());
await refuse();  // the former answers are still there, their figures too
out.push(status() === "Refus de test." && JSON.stringify(table()) === figures);
await start();  // asked again, not answered yet: the former figures are gone
out.push(table());
""",
    )
    assert early == "Sans réflexion d'abord, puis avec…"
    said, a, b, pending, table = late
    assert said == "Les deux réponses sont là." and pending is None
    assert a["thought"] == "" and a["answer"] == "Quatre."
    assert a["note"] == "Aucune réflexion demandée ni reçue."
    assert b["thought"].startswith("Je compte.") and b["answer"] == "Quatre."
    assert after == [said, "Quatre.", "Quatre."]
    ended = [e.payload for e in events if e.kind == "llm_generation_ended"]
    head, reasoning, answered, duration, cost, *rest = table
    assert head == ["", "Sans réflexion", "Avec réflexion"]
    thought = ended[1]["reasoning_tokens"]
    assert reasoning == ["Tokens de réflexion", "aucune reçue", f"{thought} tokens"]
    assert answered == ["Tokens de réponse"] + [f"{e['answer_tokens']} tokens" for e in ended]
    assert duration[0] == "Durée" and all(c.endswith(" s") for c in duration[1:])
    assert cost == ["Coût", "0 $ d'API", "0 $ d'API"]
    # CodeCarbon absent: « non mesuré », never a 0.
    assert rest == [
        [name, "non mesuré", "non mesuré"] for name in ("Électricité", "Carbone", "Eau")
    ]
    assert refused is True and again is None


@needs_node
def test_part_c_stopped_during_the_first_answer_never_announces_the_second(tmp_path):
    engine, session = _reasoning_session("Un long texte. " * 20)
    engine.delay = 0.01
    mark = get_journal().last_seq()
    run = session.llm_compare("Combien ?", SCREEN, SCREEN, reasoning=False, reasoning_b=True)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if any(e.kind == "llm_token" for e in get_journal().events_since(mark)):
            break
        time.sleep(0.01)
    session.stop()
    session.join()
    events = [e for e in get_journal().events_since(mark) if e.context_id == "llm"]
    seen, b, pending = _twice(
        tmp_path,
        events,
        f"""
const answer = await start();
await answer("{run}");
const seen = given.map((e) => (twiceEvent(e), status()));
out.push([...new Set(seen)], side("b"), [store.pending.twice, table()]);
""",
    )
    assert seen == ["Sans réflexion d'abord, puis avec…", "Comparaison arrêtée."]
    assert b["state"] == "La seconde réponse n'a pas eu lieu."
    assert pending[0] is None
    # The first answer's figures stay, its heading says it was cut; the second never ran.
    head, reasoning, answered, took, cost, *rest = pending[1]
    assert head == ["", "Sans réflexion (interrompue)", "Avec réflexion (n'a pas eu lieu)"]
    count = next(e.payload for e in events if e.kind == "llm_generation_ended")["answer_tokens"]
    assert count > 0 and answered[1].startswith(f"{count} token")
    assert reasoning[1] == "aucune reçue" and took[1].endswith(" s") and cost[1] == "0 $ d'API"
    # Never « 0 s » nor « aucune reçue » for an answer that did not happen.
    assert [row[2] for row in pending[1][1:]] == ["non mesuré"] * 7
    assert all(row[1] == "non mesuré" for row in rest)


@needs_node
def test_part_c_a_failed_first_answer_is_not_said_finished(tmp_path):
    engine, session = _reasoning_session("Je compte.\n</think>\n\nQuatre.")
    run, events = _compare_reasoning(session, reasoning=False, reasoning_b=True)
    second = [e for e in events if e.step_id == f"{run}.b"]
    first = [e for e in events if e.step_id == f"{run}.a" and e.kind == "llm_generation_started"]
    engine.fail = True
    broken, failed = _compare_reasoning(session, reasoning=False, reasoning_b=True)
    end = next(e for e in failed if e.kind == "llm_generation_ended" and e.step_id == f"{broken}.a")
    assert end.payload["status"] == "error"
    end.payload["request_id"] = f"{run}.a"
    seen, shown, b = _twice(
        tmp_path,
        [*first, end, *second],
        f"""
const answer = await start();
await answer("{run}");
const seen = given.map((e) => (twiceEvent(e), status()));
out.push([...new Set(seen)], table(), side("b"));
""",
    )
    assert seen == [
        "Sans réflexion d'abord, puis avec…",
        "La première réponse a échoué, la seconde est en cours.",
        "Comparaison terminée avec une erreur.",
    ]
    # One answer failed before any output: nothing known of it, the other keeps its figures.
    assert shown[0] == ["", "Sans réflexion (en erreur)", "Avec réflexion"]
    assert [row[1] for row in shown[1:]] == ["non mesuré"] * 7
    assert shown[2][2].endswith(" tokens") and shown[4][2] == "0 $ d'API"
    assert b["answer"] == "Quatre."


FULL = "Aucune réponse : la réflexion a rempli toute la place réservée à la sortie"


def _thinks(words: str) -> dict:
    return delta(content=[{"type": "thinking", "thinking": [{"type": "text", "text": words}]}])


@needs_node
@pytest.mark.parametrize(
    ("second", "answer", "state", "said"),
    [
        pytest.param(
            [_thinks("Je compte."), delta("length")],
            f"{FULL} (1,536 tokens).",
            "Réserve de sortie atteinte : la réponse est coupée.",
            "Comparaison terminée, mais une réponse au moins est vide.",
            id="reflection-only",
        ),
        pytest.param(
            [delta("length")],
            "Aucune réponse : toute la place réservée à la sortie (1,536 tokens) est prise. Ce"
            " modèle raisonne avant de répondre ; sa réflexion, que HarnessLab n'a pas reçue, a"
            " pu la remplir.",
            "Réserve de sortie atteinte : la réponse est coupée.",
            "Comparaison terminée, mais une réponse au moins est vide.",
            id="reflection-not-received",
        ),
        pytest.param(
            [_thinks("Je compte."), delta(content="Qua"), delta("length")],
            "Qua",
            "Réserve de sortie atteinte : la réponse est coupée. La réflexion a pris une partie"
            " de cette place (1,536 tokens).",
            "Les deux réponses sont là.",
            id="answer-cut",
        ),
    ],
)
def test_part_c_says_what_the_reflection_did_to_the_reserve(tmp_path, second, answer, state, said):
    """A cloud model: no cut by the harness, the provider stops at the reserve."""
    provider = Provider(sse(delta(content="Quatre."), delta("stop")), sse(*second))
    session = _cloud_session("mistral", provider)
    run, events = _compare_reasoning(session, reasoning=False, reasoning_b=True)
    shown, b = _twice(
        tmp_path,
        events,
        f"""
const answer = await start();
await answer("{run}");
given.forEach(twiceEvent);
out.push(status(), side("b"));
""",
    )
    assert shown == said
    assert (b["answer"], b["state"]) == (answer, state)


# ---------- S8: part B, a model that thinks although it is not asked to ----------

PART_B = (
    "// ---------- section B and stage 4: the prompt's reading, the generation token by token"
    " ----------",
    "\n// ---------- ",
)


# The page around part B: what its functions take from the rest of the file.
READING = """
Object.defineProperty(Node.prototype, "classList", {
  get() { return { toggle() {}, remove() {}, add() {} }; },
});
const samplingFr = () => "";
const quote = (value) => value;
const visibleBlanks = (value) => value;
const usd = String;
store.gen = {};
store.win = {};
$("window-diagram").hidden = true;
Node.prototype.querySelector = () => new Node();
Node.prototype.querySelectorAll = () => [0, 1].map(() => Object.assign(new Node(), { style: {} }));
Object.assign(globalThis.document, { querySelector: () => null });
function renderWindow() {}
function windowToken() {}
"""


@needs_node
@pytest.mark.parametrize(
    ("output", "answer", "status"),
    [
        ("<think>\n" + "x" * 900, f"{FULL} (512 tokens).", "Réserve de sortie atteinte"),
        (
            "<think>\nJe compte.\n</think>\n\n",
            "Aucune réponse : le modèle s'est arrêté après sa réflexion.",
            "Réponse terminée.",
        ),
        ("<think>\nJe compte.\n</think>\n\nQuatre.", "Quatre.", "Réponse terminée."),
        ("Quatre.", "Quatre.", "Réponse terminée."),
    ],
    ids=["reserve-full", "thought-only", "both", "no-thought"],
)
def test_part_b_shows_the_reflection_and_why_an_answer_is_empty(tmp_path, output, answer, status):
    _, session = _reasoning_session(output)
    events = [
        {"kind": e.kind, "step_id": e.step_id, "payload": e.payload}
        for e in _generate(session, "Combien ?")
        if e.kind in ("llm_generation_started", "llm_token", "llm_generation_ended")
    ]
    seconds = events[-1]["payload"]["duration_ms"] / 1000  # as the table writes it, in French
    took = f"{seconds:.1f}".removesuffix(".0").replace(".", ",") + " s"
    shown, said, hidden, thought, title, impact = _run(
        tmp_path,
        [PART_B, PART_C, BLOCK],
        READING
        + """
for (const { kind, payload } of given) {
  if (kind === "llm_generation_started") renderGenerationStarted(payload);
  else if (kind === "llm_token") renderToken(payload);
  else renderGenerationEnded(payload);
}
out.push($("reading-answer").textContent);
out.push($("generate-status").textContent, $("reading-thinking").hidden);
out.push($("reading-thought").textContent, $("reading-thinking-title").textContent);
const [table, ...notes] = $("reading-measures").children;
const line = (r) => r.children.map((c) => c.textContent).join(" : ");
const rows = table.children.at(-1).children.map(line);
out.push([...rows, ...notes.map((c) => c.textContent)]);
""",
        events,
    )
    assert shown == answer
    assert said.startswith(status)
    assert impact == [  # U5: CodeCarbon absent (`conftest`), said with its reason, never a 0
        "Débit de lecture : non mesuré",
        "Débit de sortie : non mesuré",
        "Durée : " + took,
        "Coût : 0 $ d'API",
        "Électricité : non mesuré",
        "Carbone : non mesuré",
        "Eau : non mesuré",
        "Empreinte locale indisponible : CodeCarbon n'est pas installé sur ce poste.",
    ]
    thinks = output.startswith("<think>")
    assert hidden is not thinks and bool(thought) is thinks
    if thinks:
        assert title.startswith("Réflexion avant la réponse : ") and "aucune" not in title


def _cut_stream(how: str):  # noqa: ANN202
    """A priced cloud model cut after its first words: « Arrêter », or the connection lost."""
    held = {}

    def stream():  # noqa: ANN202
        yield sse(delta(content="Quatre.")).split(b"data: [DONE]")[0]
        if how == "error":
            raise httpx.ReadError("coupure de test")
        held["session"].stop()
        yield sse(delta(content=" Cinq."))

    answer = httpx.Response(200, content=stream(), headers={"content-type": "text/event-stream"})
    held["session"] = _cloud_session("mistral", Provider(answer))
    return held["session"]


@needs_node
@pytest.mark.parametrize(
    ("how", "status", "heading"),
    [
        ("stop", "cancelled", "Réponse interrompue"),
        ("error", "error", "Réponse en erreur"),
    ],
)
def test_part_b_keeps_the_known_figures_of_a_call_cut_short(tmp_path, how, status, heading):
    """U10: a paid call stopped or failed on the way is billed: its cost stays on the screen."""
    events = [
        {"kind": e.kind, "step_id": e.step_id, "payload": e.payload}
        for e in _generate(_cut_stream(how), "Combien ?")
        if e.kind in ("llm_generation_started", "llm_token", "llm_generation_ended")
    ]
    end = events[-1]["payload"]
    assert end["status"] == status and end["cost_in_usd"] > 0
    refused = end | {"hosting": None, "cost_in_usd": None, "cost_out_usd": None}
    refused |= {"reasoning_tokens": 0, "answer_tokens": 0, "status": "error"}
    table, nothing = _run(
        tmp_path,
        [PART_B, PART_C, BLOCK],
        READING
        + """
for (const { kind, payload } of given.events) {
  if (kind === "llm_generation_started") renderGenerationStarted(payload);
  else if (kind === "llm_token") renderToken(payload);
  else renderGenerationEnded(payload);
}
const [head, body] = $("reading-measures").children[0].children;
out.push([...head.children, ...body.children].map((r) => r.children.map((c) => c.textContent)));
renderGenerationEnded(given.refused);
out.push($("reading-measures").hidden);
""",
        {"events": events, "refused": refused},
    )
    rows = dict(table)
    assert rows[""] == heading
    assert rows["Coût"].endswith(" $") and any(c in "123456789" for c in rows["Coût"])
    assert rows["Débit de lecture"] == "non mesuré" and rows["Durée"].endswith(" s")
    assert nothing is True  # refused before any answer: nothing known, no table of gaps
