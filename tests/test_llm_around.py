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

import pytest
from fake_engine import FakeEngine
from test_model_switch import Tracker, _files, _session

from harness_lab.session import llm_lab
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
  get textContent() { return this.own + this.children.map((c) => c.textContent).join(""); }
  set textContent(value) { this.own = value; this.children = []; }
  setAttribute(name, value) { this.attributes[name] = value; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.own = ""; this.children = nodes; }
  querySelector(query) {
    const step = query.match(/data-step="(\\w+)"/)[1];
    return this.children.find((c) => c.dataset.step === step) ?? null;
  }
  focus() {}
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
const { content, given } = JSON.parse(readFileSync(0, "utf8"));
const text = (path, values = {}) => {
  const raw = path.split(".").reduce((o, k) => o?.[k], content) ?? "";
  return raw.replace(/\\{(\\w+)\\}/g, (all, k) => values[k] ?? all);
};
const t = (key) => key;
const section = () => ({});
const decimals = () => new Intl.NumberFormat("en-GB", { maximumFractionDigits: 1 });
const READING_KEY = "reading";
const store = {
  content, textLimit: 2000, activeModel: null, session: {}, dist: {}, load: { timer: null },
  pending: { generate: null }, reading: { own: false, cost: { model: null, text: null } },
};
const out = [];
"""


def _part(source: str, start: str, end: str) -> str:
    assert source.count(start) == 1, start
    return start + source.split(start, 1)[1].split(end, 1)[0]


FIELD = ("// ---------- S7: part B's own text ----------", "\n// ---------- ")
LOAD = ("// ---------- section A: the model's load ----------", "\n// ---------- ")
DURATION = ("const duration = (ms) =>", "\n\n")
JOURNAL = ("function applyEnvelope(envelope) {", "\n}\n")


def _run(tmp_path: Path, parts: list[tuple[str, str]], script: str, given=None):  # noqa: ANN001, ANN202
    """What `script` pushed in `out`, run after these parts of the page's code."""
    source = (STATIC_DIR / "llm.js").read_text(encoding="utf-8")
    code = [_part(source, *part) + ("\n}\n" if part is JOURNAL else "\n") for part in parts]
    path = tmp_path / "around.mjs"
    path.write_text(
        HARNESS + "\n".join(code) + script + "\nconsole.log(JSON.stringify(out));\n",
        encoding="utf-8",
    )
    done = subprocess.run(
        [shutil.which("node") or "node", str(path)],
        input=json.dumps({"content": llm_lab.load_lab_content("fr").model_dump(), "given": given}),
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
out.push($("loading-blocks").children.map((b) => b.children.at(-1).textContent));
out.push($("loading-together").textContent, duration(given.at(-1).payload.duration_ms));
""",
        events,
    )
    assert blocks == ["durée commune"] * 3 + [f"en tout : {total}"]
    shown = (
        f"{engine['duration_ms']:.0f} ms"
        if engine["duration_ms"] < 999.5
        else f"{engine['duration_ms'] / 1000:.1f} s"
    )
    assert together.startswith(f"Lire, placer et réserver : {shown} pour les trois ensemble")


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
content.reasoning.reserve_text = "";  // a plural: the harness reads strings only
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
