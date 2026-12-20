"""F6 (R-07): the RAG workshop shows no local or temporary path to the learner."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from test_bricks import HEADERS  # noqa: F401  (the fixtures of the RAG tests)
from test_rag import build
from test_rag_lab import _client, ready, run

PATH = re.compile(
    r"(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\|/tmp/|/var/|/home/|/Users/|/private/|AppData|pytest-of-",
    re.IGNORECASE,
)


@pytest.fixture
def index(tmp_path: Path) -> Path:
    path = tmp_path / "rag_index.sqlite"
    build(path)
    return path


def leaks(value: object) -> list[str]:
    return PATH.findall(json.dumps(value, ensure_ascii=False))


def test_a_run_and_the_state_show_no_local_path(index):
    session, _ = ready(index)
    events = run(session)
    seen = [e.payload for e in events]
    assert any(e.kind == "rag_lab_stage_ended" for e in events)
    assert leaks(seen) == []
    assert leaks(_client(session).get("/api/rag_lab").json()) == []


@pytest.mark.parametrize(
    "url",
    [
        "/api/rag_lab",
        "/api/rag_lab/otel",
        "/api/rag_lab/diagnosis",
        "/api/rag_lab/evaluation",
        "/api/rag_lab/attack",
        "/api/rag_lab/erasure",
        "/api/rag_lab/access",
        "/api/rag_lab/sheets",
        "/api/rag_lab/mcp",
    ],
)
def test_each_view_of_the_workshop_shows_no_local_path(index, url):
    session, _ = ready(index)
    run(session)
    response = _client(session).get(url)
    assert response.status_code == 200, url
    assert leaks(response.json()) == [], url


def test_a_local_judge_found_by_its_path_is_listed_under_an_opaque_key(index):
    from types import SimpleNamespace

    from harness_lab.rag import evaluation

    ref = "C:\\Users\\x\\AppData\\models\\judge.gguf"
    found = SimpleNamespace(
        status="found", ref=ref, path=None, name="judge.gguf", architecture=None,
        publisher_hint=None, engine=None, size_bytes=1,
    )  # fmt: skip
    session, _ = ready(index)
    session._rag_judge_discover = lambda: [found]
    panel = _client(session).get("/api/rag_lab/evaluation").json()["panel"]
    assert [o["id"] for o in panel["local"]] == [evaluation.judge_key(ref)]
    assert panel["local"][0]["label"] == "judge.gguf"
    assert leaks(panel) == []


def test_the_path_detector_sees_a_windows_and_a_posix_path():
    assert leaks({"a": "C:\\Users\\x\\AppData"}) and leaks("/tmp/pytest-of-x/a")
    assert leaks("https://example.org/a") == []


def test_the_vector_store_facts_name_the_file_not_its_folder(index):
    session, _ = ready(index)
    stage = next(
        e.payload
        for e in run(session)
        if e.kind == "rag_lab_stage_ended" and e.payload["kind"] == "vector_store"
    )
    assert stage["facts"][0]["value_text"] == index.name


# ---------- F6: « Chargement… » and the GraphRAG summary (the pages' own sources) ----------

STATIC = Path(__file__).resolve().parent.parent / "src" / "harness_lab" / "web" / "static"


@pytest.mark.parametrize(
    ("lang", "loading"), [("fr", "Chargement…"), ("en", "Loading…"), ("de", "Wird geladen…")]
)
def test_the_loading_and_graph_intro_texts_exist_in_each_language(lang, loading):
    import yaml

    from harness_lab import config

    rag = yaml.safe_load(config.content_file("ui.yaml", lang).read_text(encoding="utf-8"))["rag"]
    assert rag["f6_loading"] == loading
    assert "GraphRAG" in rag["f6_graph_intro"] and len(rag["f6_graph_intro"]) > 80


def test_the_graph_card_gives_its_gist_before_the_tables():
    js = (STATIC / "rag-graph.js").read_text(encoding="utf-8")
    card = js[js.index("function graphCard") :]
    assert card.index("rag.f6_graph_intro") < card.index("table(")


@pytest.mark.parametrize(
    "name",
    [
        "rag-attack.js",
        "rag-attack-access.js",
        "rag-attack-erasure.js",
        "rag-evaluate.js",
        "rag-sheets.js",
        "rag-diagnosis.js",
    ],
)
def test_each_slow_view_says_loading_while_it_waits(name):
    js = (STATIC / name).read_text(encoding="utf-8")
    assert 'from "./rag-loading.js"' in js and ("whileLoading(" in js or "showLoading(" in js)
    helper = (STATIC / "rag-loading.js").read_text(encoding="utf-8")
    assert 'aria-busy", "true"' in helper and 'role", "status"' in helper
