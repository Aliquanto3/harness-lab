"""L4: Orchestration's sentence on what a sub-agent with its own model read here or sent out
(`static/subagent-where.js`), for each main agent, each sub-agent and each way to end."""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

from harness_lab.ui_texts import load_ui_texts
from harness_lab.web.app import STATIC_DIR

pytestmark = pytest.mark.skipif(
    not shutil.which("node") and not os.environ.get("CI"), reason="node indisponible sur ce poste"
)
SCRIPT = """
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
const { folder, texts, turn, sub } = JSON.parse(readFileSync(0, "utf8"));
globalThis.addEventListener = () => {};
globalThis.document = { documentElement: {}, querySelectorAll: () => [], addEventListener() {} };
globalThis.fetch = async () => ({ ok: true, json: async () => texts });
await (await import(pathToFileURL(`${folder}/i18n.js`))).ready;
const { subWhere } = await import(pathToFileURL(`${folder}/subagent-where.js`));
process.stdout.write(JSON.stringify(subWhere(turn, sub)));
"""
LOCAL = {"hosting": "local", "provider": None}
GROQ = {"hosting": "network", "provider": "Groq"}
MISTRAL = {"hosting": "network", "provider": "Mistral"}
ANSWERED = {"type": "call", "startedAt": 1, "ended": {"stop_reason": "stop", "text": ""}}
REFUSED = {"type": "call", "startedAt": 1, "ended": {"stop_reason": "error", "text": ""}}
CUT = {"type": "call", "startedAt": 1, "ended": {"stop_reason": "cancelled", "text": ""}}
CUT_LATE = {"type": "call", "startedAt": 1, "ended": {"stop_reason": "cancelled", "text": "Voi"}}
NOT_STARTED = {"type": "call", "startedAt": None, "ended": None}


def where(tmp_path, main, own, status="completed", steps=(ANSWERED,), lang="fr", **more):  # noqa: ANN001, ANN201
    folder = tmp_path / "static"
    folder.mkdir()
    (folder / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    for name in ("subagent-where.js", "i18n.js", "icons.js"):
        shutil.copy(STATIC_DIR / name, folder / name)
    script = tmp_path / "run.mjs"
    script.write_text(SCRIPT, encoding="utf-8")
    ended = {"status": status, "calls": len(steps), "kept_tokens": 1200, "result_tokens": 80}
    data = {
        "folder": str(folder),
        "texts": {"language": lang, "texts": load_ui_texts(lang)},
        "turn": {"model": main},
        "sub": {"started": {"model": own}, "ended": ended, "steps": list(steps)} | more,
    }
    done = subprocess.run(
        [shutil.which("node") or "node", str(script)],
        input=json.dumps(data),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    said = json.loads(done.stdout)
    return said and said.replace("\u202f", " ")


@pytest.mark.parametrize(
    ("main", "own", "said"),
    [
        (GROQ, None, None),  # the same model
        (LOCAL, None, None),
        (GROQ, LOCAL, "1 200 tokens lus sur ce poste ; 80 tokens envoyés à Groq."),
        (
            LOCAL,
            MISTRAL,
            "Tâche et 1 200 tokens d'outils envoyés à Mistral ; 80 tokens de résultat revenus "
            "sur ce poste.",
        ),
        (
            GROQ,
            MISTRAL,
            "Tâche et 1 200 tokens d'outils envoyés à Mistral ; 80 tokens de résultat envoyés "
            "à Groq.",
        ),
        (
            MISTRAL,
            MISTRAL,
            "Tâche et 1 200 tokens d'outils envoyés à Mistral ; 80 tokens de résultat envoyés "
            "à Mistral.",
        ),
    ],
)
def test_a_finished_delegation(tmp_path, main, own, said):
    assert where(tmp_path, main, own) == said


MAYBE = "Aucune réponse du modèle chez Mistral ; la tâche a pu partir quand même."
LEFT = "La tâche est partie vers Mistral ; ce que le sous-agent a lu a pu partir aussi."


@pytest.mark.parametrize(
    ("status", "steps", "more", "said"),
    [
        ("error", [REFUSED], {}, MAYBE),  # the network cut, or an HTTP refusal
        ("cancelled", [CUT], {}, MAYBE),
        ("cancelled", [CUT_LATE], {}, LEFT),
        ("error", [REFUSED], {"firstToken": True}, LEFT),
        ("error", [ANSWERED, REFUSED], {}, LEFT),
        # Counted in `calls`, refused before its start (key removed, spending cap).
        ("error", [NOT_STARTED], {}, "Aucun appel du sous-agent : il n'a rien envoyé à Mistral."),
        ("error", [], {}, "Aucun appel du sous-agent : il n'a rien envoyé à Mistral."),
    ],
)
def test_a_cloud_sub_agent_that_failed(tmp_path, status, steps, more, said):
    assert where(tmp_path, GROQ, MISTRAL, status, steps, **more) == said


def test_a_local_sub_agent_stopped_sent_nothing_it_read(tmp_path):
    assert where(tmp_path, GROQ, LOCAL, "cancelled", [CUT]) == (
        "1 200 tokens lus sur ce poste, non envoyés : la délégation a été arrêtée."
    )


@pytest.mark.parametrize(
    ("lang", "said"),
    [
        ("en", "No answer from the model at Mistral; the task may have been sent anyway."),
        (
            "de",
            "Keine Antwort des Modells bei Mistral; die Aufgabe wurde möglicherweise trotzdem "
            "gesendet.",
        ),
    ],
)
def test_the_other_languages(tmp_path, lang, said):
    assert where(tmp_path, GROQ, MISTRAL, "error", [REFUSED], lang=lang) == said
