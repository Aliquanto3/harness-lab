"""S36: the line above the views, saying where the chain stands (`rag-progress.js`), run by
node on the sequence's real steps and the shipped texts; the run's `rag_lab_model_loading`
event; a sentence for every step in the three languages.

The only double is a few lines of DOM: the module imports nothing.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from test_rag import build
from test_rag_lab import KINDS, ready, run

from harness_lab import config
from harness_lab.rag import lab as rag_lab
from harness_lab.trace.catalog import PAYLOAD_MODELS

STATIC = Path(__file__).resolve().parent.parent / "src" / "harness_lab" / "web" / "static"
TEN = (
    "documents",
    "chunking",
    "embed_passages",
    "vector_store",
    "question",
    "embed_query",
    "vector_search",
    "rerank",
    "context",
    "generation",
)
# In the CI, node missing is a failure: these tests are the line's only ones there.
needs_node = pytest.mark.skipif(
    not shutil.which("node") and not os.environ.get("CI"), reason="node indisponible sur ce poste"
)

HARNESS = """
import { readFileSync } from "node:fs";
import { renderProgress } from "./progress.mjs";

class Node {
  constructor() {
    this.children = []; this.textContent = ""; this.className = ""; this.dataset = {};
  }
  setAttribute() {}
  append(...nodes) { for (const n of nodes) { n.parent = this; this.children.push(n); } }
  remove() { this.parent.children.splice(this.parent.children.indexOf(this), 1); }
  get childElementCount() { return this.children.length; }
  get lastElementChild() { return this.children.at(-1); }
}
globalThis.document = { createElement: () => new Node() };

const { steps, content, calls } = JSON.parse(readFileSync(0, "utf8"));
const text = (path, values = {}) => {
  const raw = path.split(".").reduce((o, k) => o?.[k], content) ?? "";
  return raw.replace(/\\{(\\w+)\\}/g, (all, k) => values[k] ?? all);
};
const host = new Node();
const shown = calls.map(({ run, view = null, other = false }) => {
  renderProgress(host, {
    entries: steps.map((step) => ({ step })), run, other, view, text,
    phases: [{ id: "build", label_text: "Indexing" }, { id: "run", label_text: "Retrieval" }],
    labelOfKind: (kind) => `<${kind}>`,
  });
  const [line, bar, phases, say, notes, live] = host.children;
  return {
    line: line.textContent, bar: bar.children.map((s) => s.className), phases: phases.textContent,
    say: say.textContent, notes: notes.textContent, live: live.textContent,
  };
});
console.log(JSON.stringify(shown));
"""


def steps_of(keys: tuple[str, ...], content) -> list[dict]:  # noqa: ANN001
    return [
        {
            "key": key,
            "phase": rag_lab.STEPS[key].phase,
            "stage": rag_lab.STEPS[key].stage,
            "own": rag_lab.STEPS[key].own,
            "part": rag_lab.STEPS[key].part,
            "label_text": content.steps[key].label_text,
            "now_text": content.steps[key].now_text,
        }
        for key in keys
    ]


def shown(tmp_path: Path, calls: list[dict], keys: tuple[str, ...] = TEN) -> list[dict]:
    content = rag_lab.load_lab_content("fr")
    shutil.copy(STATIC / "rag-progress.js", tmp_path / "progress.mjs")
    (tmp_path / "harness.mjs").write_text(HARNESS, encoding="utf-8")
    given = {"steps": steps_of(keys, content), "content": content.model_dump(), "calls": calls}
    done = subprocess.run(
        [shutil.which("node") or "node", str(tmp_path / "harness.mjs")],
        input=json.dumps(given),
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def a_run(statuses: dict, ended: str | None = None, run_id: str = "lab1", **extra) -> dict:
    """The page's projection of a run: each stage's status (others waiting), `extra[kind]`
    merged into its stage."""
    stages = [
        {"kind": k, "status": statuses.get(k, "waiting"), "parts": {}} | extra.get(k, {})
        for k in ("chunking", "embedding", "vector_store", "vector_search", "rerank")
    ]
    stages += [
        {"kind": k, "status": statuses.get(k, "waiting"), "parts": {}} | extra.get(k, {})
        for k in ("context", "generation")
    ]
    return {"runId": run_id, "stages": stages, "ended": {"status": ended} if ended else None}


BEFORE = dict.fromkeys(("chunking", "embedding", "vector_store", "vector_search"), "ok")
ALL_OK = BEFORE | dict.fromkeys(("rerank", "context", "generation"), "ok")


@needs_node
def test_the_eighth_of_ten_steps_runs_and_only_the_end_says_finished(tmp_path):
    running = a_run(BEFORE | {"rerank": "running"})
    between = a_run(BEFORE | {"rerank": "ok"})
    last = a_run(ALL_OK)  # every stage ended, the run not yet
    ready_, one, again, gap, not_yet, end = shown(
        tmp_path,
        [{"run": None}, {"run": running}, {"run": running}, {"run": between}, {"run": last}]
        + [{"run": a_run(ALL_OK, "ok")}],
    )
    assert ready_["line"] == "Prêt : 10 étapes" and ready_["live"] == ""
    assert one["line"] == "Étape 8 sur 10, en cours : Reranking"
    assert one["say"] == "Un second modèle relit ces passages et refait le classement."
    assert one["bar"] == ["is-done"] * 7 + ["is-current", "", ""]
    assert one["phases"] == (
        "Indexing : 4 sur 4 (étapes 1 à 4) · Retrieval : 3 sur 6 (étapes 5 à 10)"
    )
    assert one["notes"] == "" and one["live"] == one["line"] == again["live"]
    assert gap["line"] == "Étape 8 sur 10 passée : Reranking"
    assert gap["live"] == one["line"]  # nothing announced between two steps
    assert "Terminé" not in not_yet["line"]
    assert end["line"] == "Terminé : 10 étapes sur 10" == end["live"]
    assert end["say"] == "La réponse est affichée plus bas."
    assert end["bar"] == ["is-done"] * 10


@needs_node
def test_a_failure_or_a_stop_names_the_step_and_its_reason_then_a_new_run_is_clean(tmp_path):
    rest = {"context": "skipped", "generation": "skipped"}
    failed = a_run(
        BEFORE | rest | {"rerank": "error"},
        "error",
        rerank={"ended": {"error_text": "Le reranking a échoué."}},
    )
    stopped = a_run(BEFORE | rest | {"rerank": "cancelled"}, "cancelled", "lab2")
    soft = a_run(ALL_OK | {"rerank": "error"}, "ok", "lab3")
    fresh = a_run({"chunking": "running"}, run_id="lab4")
    first, second, third, fourth = shown(
        tmp_path, [{"run": r} for r in (failed, stopped, soft, fresh)]
    )
    assert first["line"] == "Échec à l'étape 8 sur 10 : Reranking. Le reranking a échoué."
    assert first["bar"][7:] == ["is-failed", "is-skipped", "is-skipped"]
    assert first["live"] == ""  # a run that was never seen going on: not announced
    assert second["line"] == (
        "Arrêtée à l'étape 8 sur 10 : Reranking. Vous avez arrêté l'exécution."
    )
    assert third["line"] == "Échec à l'étape 8 sur 10 : Reranking."
    assert third["say"] == "La chaîne a continué sans cette étape."
    assert fourth["line"] == "Étape 2 sur 10, en cours : Chunking"
    assert fourth["bar"] == ["is-done", "is-current"] + [""] * 8 and fourth["notes"] == ""


@needs_node
def test_a_run_cut_short_names_the_step_under_way_and_an_early_end_is_announced(tmp_path):
    # What `closeStaleRun` (rag.js) leaves: the step under way skipped, and marked cut.
    cut = a_run(BEFORE | {"rerank": "skipped"}, "error", rerank={"cut": True})
    started, early, during, gap = shown(
        tmp_path,
        [
            {"run": a_run({})},
            {"run": a_run({}, "error")},
            {"run": cut},
            {"run": a_run(BEFORE, "error")},
        ],
    )
    assert started["line"] == "Exécution en cours : 10 étapes" and started["live"] == ""
    assert (
        early["line"]
        == early["live"]
        == ("Exécution interrompue avant la première des 10 étapes, sans raison annoncée.")
    )
    assert during["line"] == (
        "Exécution interrompue pendant l'étape 8 sur 10 : Reranking, sans raison annoncée."
    )
    assert during["bar"][7:] == ["is-failed", "is-skipped", "is-skipped"]
    assert gap["line"] == (
        "Exécution interrompue après l'étape 7 sur 10 : Dense retrieval, sans raison annoncée."
    )


@needs_node
def test_a_chain_of_seven_steps_counts_seven_and_says_what_did_not_run(tmp_path):
    seven = TEN[:4] + ("question", "context", "generation")
    ok = BEFORE | {"context": "ok", "generation": "ok"}
    (whole,) = shown(tmp_path, [{"run": a_run(ok, "ok")}], seven)
    assert whole["line"] == "Terminé : 7 étapes sur 7" and len(whole["bar"]) == 7
    (partial,) = shown(tmp_path, [{"run": a_run(ok | {"generation": "not_run"}, "ok")}], seven)
    assert partial["line"] == "Terminé : 6 étapes sur 7"
    assert partial["notes"] == "Sans exécution : Generation."
    assert partial["say"] == ""  # no answer to point at


@needs_node
def test_a_load_and_a_loop_are_said_from_the_events_and_the_replay_is_not_the_state(tmp_path):
    running = a_run(BEFORE | {"rerank": "running"})
    loading = a_run(BEFORE | {"rerank": "running"}, rerank={"loading": "Jina v2"})
    again = a_run(
        BEFORE | {"rerank": "running"},
        rerank={"parts": {"retry": {"kind": "vector_search", "status": "running"}}},
    )
    view = {"index": 2, "frame": "embed_passages", "live": False, "landing": -1}
    plain, slow, redo, replay = shown(
        tmp_path,
        [{"run": running}, {"run": loading}, {"run": again}, {"run": running, "view": view}],
    )
    assert plain["notes"] == ""  # nothing guessed
    assert slow["notes"] == (
        "Étape plus longue : le modèle « Jina v2 » doit d'abord être chargé en mémoire."
    )
    assert redo["line"] == plain["line"] and len(redo["bar"]) == 10
    assert redo["notes"] == (
        "La chaîne refait « <vector_search> » : le compte reste sur l'étape en cours."
    )
    assert replay["line"] == plain["line"]
    assert replay["notes"] == (
        "Vous relisez l'étape 3 sur 10 (Embedding) ; la ligne ci-dessus dit l'état réel."
    )


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_every_possible_step_has_its_sentence_in_each_language(lang):
    content = rag_lab.load_lab_content(lang)
    assert set(content.steps) == set(rag_lab.STEPS)
    sentences = [content.steps[key].now_text for key in rag_lab.STEPS]
    assert all(s.strip().endswith(".") for s in sentences)
    if lang != "fr":
        french = rag_lab.load_lab_content("fr").steps
        assert all(content.steps[k].now_text != french[k].now_text for k in rag_lab.STEPS)
        assert content.progress.running_text != rag_lab.load_lab_content("fr").progress.running_text


def test_a_run_says_each_model_it_loads_before_the_stage_ends(tmp_path):
    index = tmp_path / "rag_index.sqlite"
    build(index)
    session, _ = ready(index)
    events = run(session)
    loads = [e for e in events if e.kind == "rag_lab_model_loading"]
    # The brick is off: the embedding model and the reranker are loaded for the run, once each.
    assert [e.payload["kind"] for e in loads] == ["embedding", "rerank"]
    assert set(e.payload["kind"] for e in loads) <= set(KINDS)
    for load in loads:
        kind, label = load.payload["kind"], load.payload["model_label"]
        assert label and set(load.payload) >= {"run_id", "stage_id", "option"}
        bounds = [
            e.seq
            for e in events
            if e.kind in ("rag_lab_stage_started", "rag_lab_stage_ended")
            and e.payload["kind"] == kind
        ]
        loaded = [
            e.seq
            for e in events
            if e.kind == "rag_lab_model_loaded"
            and (e.payload["kind"], e.payload["model_label"]) == (kind, label)
        ]
        assert len(loaded) == 1  # the wait is over before the step's own work
        assert bounds[0] < load.seq < loaded[0] < bounds[1]


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_every_event_of_the_catalog_has_its_label_in_the_log(lang):
    ui = yaml.safe_load(config.content_file("ui.yaml", lang).read_text(encoding="utf-8"))
    assert set(PAYLOAD_MODELS) <= set(ui["main"]["log"]["kinds"])
