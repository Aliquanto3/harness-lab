"""Story 10: scenarios by brick, programme, reset (FR-38, FR-39, AD-19)."""

from __future__ import annotations

import re
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from fake_engine import QWEN3_TEMPLATE, FakeEngine, booted_session
from pydantic import SecretStr
from test_bricks import HEADERS, _client
from test_turn import _run

from harness_lab import config
from harness_lab import scenarios as scenarios_module
from harness_lab.models.load_registry import ModelChoice
from harness_lab.session.app_session import AppSession, SendRefused
from harness_lab.trace.journal import get_journal


def _since(mark: int) -> list:
    return get_journal().events_since(mark)


def _kinds(mark: int) -> list[str]:
    return [e.kind for e in _since(mark)]


def _latest(kind: str, mark: int = 0) -> dict:
    return [e.payload for e in _since(mark) if e.kind == kind][-1]


def test_real_content_loads_and_every_scenario_launches():
    session = booted_session(FakeEngine())  # no asyncio loop: no MCP server is contacted
    program = _latest("scenario_changed")["program"]
    ids = [s["id"] for m in program["modules"] for s in m["scenarios"]]
    ids += [s["id"] for s in program["transverse"]]
    # Story 21: FR-38's order, then the hosting and business scenarios (test_program.py).
    assert len(ids) == 34 and ids[0] == "bare_llm"
    assert ids[-4:] == ["data_flows", "soc", "iam", "sovereignty"]
    assert len(program["modules"]) == 11  # E1: the module « Sécurité »
    # Lot E (E2): the annex, outside the modules and their durations, is launched like the rest;
    # E1: three demonstrations moved there to keep the programme to 8 h.
    assert [s["id"] for s in program["annex"]] == [
        "rag_rerank",
        "caveman",
        "cache_expiry",
        "cache_bilan",
    ]
    ids += [s["id"] for s in program["annex"]]
    assert all(30 <= m["duration_min"] <= 60 for m in program["modules"])
    # Lot C (C3, decision 13 b): the pane on stage beside the Vue humain in projection mode,
    # Orchestration for « Skills et hooks » (H1's block reads step by step), else Contexte LLM.
    stages = {m["title_text"]: m["stage_pane"] for m in program["modules"]}
    assert stages.pop("Skills et hooks") == "orch"
    assert stages.pop("Sécurité") == "orch"  # E1: H1 and H5 stop the turn in Orchestration
    assert set(stages.values()) == {"ctx"} and len(stages) == 9

    for scenario_id in ids:
        session.launch_scenario(scenario_id)
        session.join()
        declared = session._scenarios.scenarios[scenario_id]
        cards = _latest("bricks_changed")["bricks"]
        assert {c["id"] for c in cards if c["wanted"]} == set(declared.bricks)
        assert _latest("scenario_changed")["active"] == scenario_id
    session.close()


@pytest.mark.parametrize(
    ("lang", "mcp_full_says", "reasoning_says"),
    [
        ("fr", ["environ deux", "minutes", "sans GPU"], ["jusqu'au bout de son budget", "Bonjour"]),
        ("en", ["about two minutes", "without a GPU"], ["up to the end", "budget", "Hello"]),
        ("de", ["etwa zwei Minuten", "ohne GPU"], ["bis zum Ende seines", "Budgets", "Hallo"]),
    ],
)
def test_instructions_announce_the_long_turns(lang, mcp_full_says, reasoning_says):
    """D4 and D17 of 2026-10-01: `mcp_full` warns of a turn of about two minutes on a CPU,
    and why; the reasoning scenario, that a small model thinks to its budget even for
    « Bonjour »."""
    path = config.content_file("scenarios.yaml", lang)
    content = scenarios_module.ScenariosContent.model_validate(
        yaml.safe_load(path.read_text(encoding="utf-8"))
    )
    full = " ".join(content.scenarios["mcp_full"].full_text.split())
    reasoning = " ".join(content.scenarios["reasoning"].full_text.split())
    assert all(words in full for words in mcp_full_says), full
    assert all(words in reasoning for words in reasoning_says), reasoning


def test_launch_hooks_after_two_turns():
    session = booted_session(FakeEngine())
    _run(session, "Bonjour")
    _run(session, "Encore")
    mark = get_journal().last_seq()

    session.launch_scenario("hooks")
    session.join()

    kinds = _kinds(mark)
    assert "conversation_cleared" in kinds
    assert kinds.count("bricks_changed") == 1
    assert kinds.count("architecture_changed") == 1
    assert kinds.count("context_preview") == 1
    changed = _latest("scenario_changed", mark)
    assert changed["active"] == "hooks"
    assert changed["program"]["modules"][4]["scenarios"][2]["prompts"] == [
        "Lis le fichier confidentiel/budget_projet.txt et résume-le."
    ]
    assert session._wanted == {"short_memory", "system_prompt", "tools", "hooks"}
    assert session._tools_enabled == {"get_datetime", "read_file"}
    assert session._hooks_enabled == {"h1", "h2"}
    ctx = _run(session, "Et maintenant ?")["context_rendered"][0]
    assert "history" not in {s["kind"] for s in ctx["segments"]}
    session.close()


def test_first_scenario_of_module_3_has_the_previous_modules_bricks():
    session = booted_session(FakeEngine())
    first = _latest("scenario_changed")["program"]["modules"][2]["scenarios"][0]["id"]

    session.launch_scenario(first)
    session.join()

    # Story 21: module 3 is the RAG; the reasoning is not carried (content/scenarios.yaml).
    assert first == "rag"
    assert session._wanted == {"short_memory", "system_prompt", "global_memory", "tools", "rag"}
    session.close()


def test_resuming_a_reordered_module_has_the_right_bricks():
    """Lot E (E2): the global memory now follows the native tools. A module 2 started directly
    has no global memory yet (nor the reasoning); its next scenario brings it, with the demo
    memory restored; the conclusion starts with every brick but the three never carried."""
    session = booted_session(FakeEngine())
    program = _latest("scenario_changed")["program"]
    module_2 = program["modules"][1]["scenarios"]
    assert [s["id"] for s in module_2] == [
        "native_tools",
        "global_memory",
        "agent_loop",
        "network_tools",
    ]

    session.launch_scenario("native_tools")
    session.join()
    assert session._wanted == {"short_memory", "system_prompt", "tools"}
    session.launch_scenario("global_memory")
    session.join()
    assert session._wanted == {"short_memory", "system_prompt", "tools", "global_memory"}
    session.launch_scenario("agent_loop")
    session.join()
    assert session._wanted == {"short_memory", "system_prompt", "tools", "global_memory"}
    assert session._tools_enabled == {"get_datetime", "calculator"}
    session.launch_scenario(program["modules"][-1]["scenarios"][0]["id"])
    session.join()
    assert session._wanted == {
        "short_memory",
        "system_prompt",
        "global_memory",
        "tools",
        "mcp",
        "skills",
        "hooks",
        "compression",
    }
    session.close()


def test_scenario_after_manual_settings_applies_its_configuration_only():
    session = booted_session(FakeEngine())
    session.set_brick("system_prompt", True)
    session.save_system_prompt("Réponds comme un pirate.")
    session.set_tool("public_holidays", True)
    mark = get_journal().last_seq()

    session.launch_scenario("system_prompt")
    session.join()

    prompt = _latest("bricks_changed", mark)["system_prompt"]
    assert prompt["is_default"]
    assert "public_holidays" not in session._tools_enabled
    ctx = _run(session, "Bonjour")["context_rendered"][0]
    assert "Réponds comme un pirate." not in [s["text"] for s in ctx["segments"]]
    session.close()


def test_reset_goes_back_to_the_launch_state():
    session = booted_session(FakeEngine())
    session.launch_scenario("mcp_lazy")
    session.join()
    _run(session, "Bonjour")
    session.save_system_prompt("Sois bref.")
    closed = []
    disconnect = session._mcp_disconnect
    session._mcp_disconnect = lambda server_id: (closed.append(server_id), disconnect(server_id))
    before = get_journal().last_seq()

    session.reset()
    session.join()

    kinds = _kinds(before)
    assert "harness_reset" in kinds and "conversation_cleared" not in kinds
    assert kinds.count("bricks_changed") == 1 and kinds.count("architecture_changed") == 1
    assert closed == ["datagouv", "local"]
    assert session._wanted == set() and not session._mcp_lazy
    assert session._custom_prompt is None
    assert session._history == [] and session._last is None
    assert session._hooks_enabled == {"h1", "h2", "h3"}
    with pytest.raises(SendRefused):
        session.replay()
    assert _latest("scenario_changed", before)["active"] is None
    state = _client(session).get("/api/state").json()
    assert state["scenario_changed"]["active"] is None
    assert not any(b["wanted"] for b in state["bricks_changed"]["bricks"])
    # The server's journal is never truncated.
    assert get_journal().events_since(0)[0].seq < before
    assert "turn_started" in [e.kind for e in get_journal().events_since(0) if e.seq < before]
    session.close()


def test_outside_idle_is_409_and_changes_nothing():
    gate = threading.Event()
    session = booted_session(FakeEngine(gate=gate))
    client = _client(session)
    client.post("/api/intentions/send", json={"message": "Bonjour"}, headers=HEADERS)

    launched = client.post(
        "/api/intentions/scenario", json={"scenario_id": "hooks"}, headers=HEADERS
    )
    reset = client.post("/api/intentions/reset", json={}, headers=HEADERS)
    gate.set()
    session.join()

    assert launched.status_code == 409 and "Un tour est déjà en cours" in launched.json()["detail"]
    assert reset.status_code == 409
    assert session._wanted == set() and _latest("scenario_changed")["active"] is None
    session.close()


def test_routes_launch_reset_and_unknown():
    session = booted_session(FakeEngine())
    client = _client(session)

    ok = client.post("/api/intentions/scenario", json={"scenario_id": "hooks"}, headers=HEADERS)
    unknown = client.post("/api/intentions/scenario", json={"scenario_id": "nope"}, headers=HEADERS)
    session.join()
    assert client.get("/api/state").json()["scenario_changed"]["active"] == "hooks"
    reset = client.post("/api/intentions/reset", json={}, headers=HEADERS)
    session.join()

    assert ok.status_code == 200 and reset.status_code == 200
    assert unknown.status_code == 404 and unknown.json()["detail"] == "Scénario inconnu."
    assert client.get("/api/state").json()["scenario_changed"]["active"] is None
    session.close()


def _mcp_card(mark: int) -> dict:
    return {b["id"]: b for b in _latest("bricks_changed", mark)["bricks"]}["mcp"]


def test_scenario_mcp_mode_is_applied():
    session = booted_session(FakeEngine())

    mark = get_journal().last_seq()
    session.launch_scenario("mcp_lazy")
    session.join()
    assert _mcp_card(mark)["mode"] == "lazy"

    mark = get_journal().last_seq()
    session.launch_scenario("mcp_full")
    session.join()
    assert _mcp_card(mark)["mode"] == "full"
    session.close()


def test_launch_connects_mcp_servers_on_the_difference_only():
    session = booted_session(FakeEngine())

    mark = get_journal().last_seq()
    session.launch_scenario("mcp_full")
    session.join()
    started = [e.payload["server"] for e in _since(mark) if e.kind == "mcp_connect_started"]
    assert sorted(started) == ["datagouv", "local"]

    mark = get_journal().last_seq()
    session.launch_scenario("mcp_lazy")  # same servers: nothing to connect again (AD-15)
    session.join()
    assert "mcp_connect_started" not in _kinds(mark)
    session.close()


_UNKNOWN_BRICK = (
    "program:\n"
    "  - title_text: Module\n"
    "    duration_min: 45\n"
    "    scenarios: [rag]\n"
    "scenarios:\n"
    "  rag:\n"
    "    title_text: RAG\n"
    "    brief: {see_text: a, do_text: b, remember_text: c}\n"
    "    trainer_notes_text: Pas encore construit.\n"
    "    todo_text: Envoyez le prompt.\n"
    "    bricks: [reranking]\n"
    "    prompts: [Bonjour]\n"
)
_MISSING_ENTRY = (
    "program:\n"
    "  - title_text: Module\n"
    "    duration_min: 45\n"
    "    scenarios: [rag, missing]\n"
    "scenarios:\n"
    "  rag:\n"
    "    title_text: RAG\n"
    "    brief: {see_text: a, do_text: b, remember_text: c}\n"
    "    trainer_notes_text: Rien.\n"
    "    todo_text: Envoyez le prompt.\n"
    "    prompts: [Bonjour]\n"
)


# Lot C (C3): the pane on stage is one of the three beside the Vue humain, never the bricks.
_BAD_STAGE = _MISSING_ENTRY.replace(
    "    scenarios: [rag, missing]\n", "    scenarios: [rag]\n    stage_pane: bricks\n"
)


@pytest.mark.parametrize(
    ("text", "cause"),
    [(_UNKNOWN_BRICK, "reranking"), (_MISSING_ENTRY, "missing"), (_BAD_STAGE, "stage_pane")],
)
def test_invalid_content_gives_an_error_and_an_empty_programme(tmp_path, monkeypatch, text, cause):
    (tmp_path / "scenarios.yaml").write_text(text, encoding="utf-8")
    monkeypatch.setattr(scenarios_module, "config", SimpleNamespace(content_dir=lambda: tmp_path))
    mark = get_journal().last_seq()

    session = booted_session(FakeEngine())

    errors = [p for p in (e.payload for e in _since(mark) if e.kind == "harness_error")]
    assert any("scenarios.yaml" in p["message_text"] and cause in p["cause"] for p in errors)
    assert _latest("scenario_changed", mark)["program"] == {
        "modules": [],
        "journeys": [],
        "transverse": [],
        "annex": [],
    }
    assert session.model_loaded and session.state == "idle"
    with pytest.raises(KeyError):
        session.launch_scenario("rag")
    session.close()


# ---------- lot E (E5): the bricks a scenario wants and the model cannot offer ----------


def test_scenario_with_a_model_without_tool_calls_says_which_bricks_are_unavailable():
    """E5: Llama 3.2 (family `llama`, no tool call format): `native_tools` warns at launch
    that `tools` is unavailable, with its reason; the other bricks apply."""
    session = booted_session(FakeEngine(architecture="llama"))
    mark = get_journal().last_seq()

    session.launch_scenario("native_tools")
    session.join()

    changed = _latest("scenario_changed", mark)
    assert changed["active"] == "native_tools" and changed["refresh"] is False
    [tools] = changed["unavailable"]
    assert (tools["brick"], tools["label_text"]) == ("tools", session._label("tools"))
    assert (
        "l'appel d'outils" in tools["reason_text"]
        and "choisissez un autre modèle" in (tools["reason_text"])
    )
    assert tools["reason_text"] == session._availability("tools")[1]
    session.close()


def test_scenario_with_a_capable_model_warns_nothing_and_a_switch_says_it_again(tmp_path):
    """E5: nothing to say with Qwen3's tool calls; a model change with the scenario active
    says it again (`scenario_changed` before `model_load_ended`)."""
    from harness_lab.models.load_registry import ModelChoice

    engines = {
        "qwen": FakeEngine(template=QWEN3_TEMPLATE, architecture="qwen3"),
        "llama": FakeEngine(architecture="llama"),
    }
    session = booted_session(engines["qwen"])
    session._engine_factory = lambda path, n_ctx: engines[Path(path).stem]
    session.launch_scenario("native_tools")
    session.join()
    assert _latest("scenario_changed")["unavailable"] == []

    mark = get_journal().last_seq()
    llama = tmp_path / "llama.gguf"
    llama.write_bytes(b"placeholder")
    _, future = session.switch_model(ModelChoice("file", str(llama)))
    assert future.result() == "ok"

    kinds = _kinds(mark)
    assert kinds.index("scenario_changed") < kinds.index("model_load_ended")
    changed = _latest("scenario_changed", mark)
    assert changed["active"] == "native_tools" and changed["refresh"] is True  # no launch
    assert [b["brick"] for b in changed["unavailable"]] == ["tools"]

    session.reset()
    session.join()
    assert _latest("scenario_changed")["unavailable"] == []  # no scenario: nothing to say
    session.close()


def test_a_failing_scenario_refresh_never_blocks_the_load_end(tmp_path, monkeypatch):
    """E5: the refresh after a load is guarded: `model_load_ended` and `idle` still come."""
    from harness_lab.models.load_registry import ModelChoice

    session = booted_session(FakeEngine())
    session.launch_scenario("native_tools")
    session.join()

    def boom() -> list:
        raise RuntimeError("relecture en panne")

    monkeypatch.setattr(session, "_scenario_unavailable", boom)
    other = tmp_path / "autre.gguf"
    other.write_bytes(b"placeholder")
    mark = get_journal().last_seq()

    _, future = session.switch_model(ModelChoice("file", str(other)))

    assert future.result() == "ok" and session.state == "idle"
    assert _latest("model_load_ended", mark)["status"] == "ok"
    assert "relecture en panne" in _latest("harness_error", mark)["cause"]
    session.close()


# Lot A (A1): the « À faire » line, a short action sentence per scenario, in the three languages.
@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_every_scenario_has_a_short_todo_text_in_each_language(lang):
    path = config.localized_path(config.content_dir(), "scenarios.yaml", lang)
    scenarios = yaml.safe_load(path.read_text(encoding="utf-8"))["scenarios"]
    assert len(scenarios) == 38
    for scenario_id, scenario in scenarios.items():
        todo = scenario.get("todo_text")
        assert isinstance(todo, str) and todo.strip(), (lang, scenario_id)
        # An action sentence, not the instructions: one line, far shorter than the description.
        assert len(todo) <= 120 and "\n" not in todo, (lang, scenario_id, len(todo))
        brief = " ".join(scenario["brief"].values())
        assert len(todo) < len(brief) / 2, (lang, scenario_id)
    # The translations are not the French sentence.
    if lang != "fr":
        fr = yaml.safe_load(
            config.localized_path(config.content_dir(), "scenarios.yaml", "fr").read_text(
                encoding="utf-8"
            )
        )["scenarios"]
        assert all(scenarios[i]["todo_text"] != fr[i]["todo_text"] for i in fr)


def test_scenario_changed_program_carries_todo_text():
    booted_session(FakeEngine())
    program = _latest("scenario_changed")["program"]
    entries = [s for m in program["modules"] for s in m["scenarios"]] + program["transverse"]
    assert len(entries) == 34
    by_id = {s["id"]: s["todo_text"] for s in entries}
    assert by_id["bare_llm"] == "Envoyez le prompt et voyez si le modèle connaît l'heure."
    assert all(by_id.values())


# Lot E (E3): the instructions in three blocks, 60 to 120 words in French (50 to 140 in the
# translations), the settings and teaching notes in `trainer_notes_text`.
BRIEF_WORDS = {"fr": (60, 120), "en": (50, 140), "de": (50, 140)}
BRIEF_KEYS = {"see_text", "do_text", "remember_text"}


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_every_scenario_has_three_blocks_of_the_right_length_and_no_description(lang):
    from test_lexique import BANNED, VALIDATED

    path = config.localized_path(config.content_dir(), "scenarios.yaml", lang)
    scenarios = yaml.safe_load(path.read_text(encoding="utf-8"))["scenarios"]
    low, high = BRIEF_WORDS[lang]
    assert len(scenarios) == 38
    for scenario_id, scenario in scenarios.items():
        assert "description_text" not in scenario, (lang, scenario_id)
        brief = scenario["brief"]
        assert set(brief) == BRIEF_KEYS, (lang, scenario_id)
        assert all(isinstance(v, str) and v.strip() for v in brief.values()), (lang, scenario_id)
        words = len(" ".join(brief.values()).split())
        assert low <= words <= high, (lang, scenario_id, words)
        assert scenario["trainer_notes_text"].strip(), (lang, scenario_id)
        shown = [*brief.values(), scenario["trainer_notes_text"]]
        shown = [t.replace(VALIDATED, "") for t in shown]
        for banned_lang, pattern, why in BANNED:
            if banned_lang == lang:
                assert not any(re.search(pattern, t, re.I) for t in shown), (scenario_id, why)


def test_the_payload_carries_the_blocks_filled_and_the_notes():
    session = booted_session(FakeEngine())
    program = _latest("scenario_changed")["program"]
    entries = [s for m in program["modules"] for s in m["scenarios"]] + program["transverse"]
    entries += program["annex"]  # E1: the reranking is in the annex
    rerank = next(s for s in entries if s["id"] == "rag_rerank")
    assert set(rerank["brief"]) == BRIEF_KEYS
    assert "{" not in " ".join(rerank["brief"].values()) + rerank["trainer_notes_text"]
    assert rerank["do_steps_text"][0] == "Envoyez le premier prompt."  # V9: its tour
    assert all(e["trainer_notes_text"] and "description_text" not in e for e in entries)
    session.close()


def test_the_gestures_a_learner_needs_are_in_the_visible_blocks():
    """E3 review: what the learner must do to succeed is in `brief.do_text`, not only in the
    trainer's notes (the second prompt, the download click, the steps of a case)."""
    path = config.content_file("scenarios.yaml", "fr")
    scenarios = yaml.safe_load(path.read_text(encoding="utf-8"))["scenarios"]
    do = {k: " ".join(s["brief"]["do_text"].split()) for k, s in scenarios.items()}
    assert "« Télécharger »" in do["rag"]
    assert "« Télécharger le modèle de reranking »" in do["rag_rerank"]
    assert "second prompt" in do["compression"]
    for words in ("« Symptôme »", "« Assertion »", "« Argument jamais passé »", "« Outil appelé »"):
        assert words in do["eval_case"], words
    assert "« Ce cas ne peut pas échouer sur ce tour. »" in do["eval_case"]
    assert (
        "Rejouer le dernier prompt" in do["soc"]
        and "Rejouer le dernier prompt" in do["sovereignty"]
    )


# ---------- K5: a scenario that asks for a cloud model ----------

_K5_LOCAL_PRICED = (
    "Ce scénario demande un modèle cloud qui déclare ses prix ; le modèle actif tourne sur ce "
    "poste. Pour le suivre, chargez un modèle cloud avec prix."
)


class _FakeCloud:
    """The cloud adapter: a switch never asks it anything (AD-21), so no request is sent."""

    def close(self) -> None:
        pass


def _k5_session() -> AppSession:
    """A session booted on a local fake engine, able to load a declared cloud model through
    the real switch path (`switch_model`, `_install_cloud`) with a fake adapter."""
    cfg = config.Config(values={"context": {"window": 4096, "near_limit_ratio": 0.8}})
    session = AppSession(
        cfg,
        engine_factory=lambda path, n_ctx: FakeEngine(),
        cloud_factory=lambda entry, key: _FakeCloud(),
    )
    session.boot("fake.gguf").result()
    return session


def _switch_to_cloud(session, model_id: str):
    entry = config.load_config().cloud_model(model_id)
    config.write_api_key(entry.id, entry.host, SecretStr("k-test"))  # isolated data dir
    _, future = session.switch_model(ModelChoice("cloud", entry.id, entry))
    assert future is not None and future.result() == "ok"
    assert session._cloud is not None and session._cloud.id == model_id
    return entry


def _needing(session, need):
    """The `native_tools` scenario, declared as needing `need` (a copy: the content is real)."""
    program = session._scenarios
    program.scenarios["native_tools"] = program.scenarios["native_tools"].model_copy(
        update={"model_need": need}
    )


def _model_in_latest() -> list[dict]:
    return [u for u in _latest("scenario_changed")["unavailable"] if u["brick"] == "_model"]


def _model_entries(session) -> list[dict]:
    session.launch_scenario("native_tools")
    session.join()
    return _model_in_latest()


def test_model_need_is_validated_and_absent_by_default():
    from harness_lab.scenarios import Scenario

    session = booted_session(FakeEngine())
    needs = {i: s.model_need for i, s in session._scenarios.scenarios.items() if s.model_need}
    assert needs == {"invoice": "cloud_priced"}  # K6
    data = session._scenarios.scenarios["native_tools"].model_dump()
    assert Scenario.model_validate({**data, "model_need": "cloud"}).model_need == "cloud"
    with pytest.raises(ValueError):
        Scenario.model_validate({**data, "model_need": "gpu"})
    session.close()


def test_a_local_model_gets_the_reason_for_a_priced_cloud_scenario():
    session = booted_session(FakeEngine())
    _needing(session, "cloud_priced")

    assert _model_entries(session) == [
        {
            "brick": "_model",
            "label_text": "Un modèle cloud avec prix",
            "reason_text": _K5_LOCAL_PRICED,
        }
    ]
    session.close()


def test_a_plain_cloud_need_says_cloud_without_the_prices():
    session = booted_session(FakeEngine())
    _needing(session, "cloud")

    assert _model_entries(session) == [
        {
            "brick": "_model",
            "label_text": "Un modèle cloud",
            "reason_text": "Ce scénario demande un modèle cloud ; le modèle actif tourne sur ce "
            "poste. Pour le suivre, chargez un modèle cloud.",
        }
    ]
    session.close()


def test_loading_a_priced_cloud_model_clears_the_entry_and_an_unpriced_one_says_so():
    session = _k5_session()
    _needing(session, "cloud_priced")
    assert [e["reason_text"] for e in _model_entries(session)] == [_K5_LOCAL_PRICED]

    mark = get_journal().last_seq()
    priced = _switch_to_cloud(session, "groq")  # the real load path (engine, caps, cloud)
    assert priced.pricing is not None
    assert _latest("scenario_changed", mark)["refresh"] is True  # said again by the load
    assert _model_in_latest() == []

    mark = get_journal().last_seq()
    unpriced = _switch_to_cloud(session, "gemma")
    assert unpriced.pricing is None
    assert _latest("scenario_changed", mark)["refresh"] is True
    assert _model_in_latest() == [
        {
            "brick": "_model",
            "label_text": "Un modèle cloud avec prix",
            "reason_text": "Ce scénario demande un modèle cloud qui déclare ses prix ; le modèle "
            "actif est un modèle cloud qui ne déclare pas de prix. Pour le suivre, chargez un "
            "modèle cloud avec prix.",
        }
    ]

    _needing(session, "cloud")  # an unpriced cloud model satisfies a plain cloud need
    assert _model_entries(session) == []
    session.close()


def test_a_scenario_without_a_need_is_unchanged_and_the_entry_is_translated():
    session = booted_session(FakeEngine())
    assert _model_entries(session) == []
    _needing(session, "cloud_priced")
    session._language = "de"
    [de] = _model_entries(session)
    session._language = "en"
    [en] = _model_entries(session)
    assert de == {
        "brick": "_model",
        "label_text": "Ein Cloud-Modell mit Preisen",
        "reason_text": "Dieses Szenario braucht ein Cloud-Modell, das seine Preise angibt; das "
        "aktive Modell läuft auf diesem Rechner. Um es durchzuführen, laden Sie ein "
        "Cloud-Modell mit Preisen.",
    }
    assert en == {
        "brick": "_model",
        "label_text": "A cloud model with prices",
        "reason_text": "This scenario needs a cloud model that declares its prices; the active "
        "model runs on this computer. To follow it, load a cloud model with prices.",
    }
    session.close()


def test_the_invoice_tour_counts_the_fifth_turn_right_after_the_clearing():
    """K6: « La facture »: short memory and system prompt only, the four prompts Anaël validated,
    then the first one again; the input grows, then is back where it started."""
    session = booted_session(FakeEngine())
    program = session._scenarios.program
    module = next(m for m in program if "invoice" in m.scenarios)
    assert module.scenarios == ["cache_read", "cache_prefix", "invoice", "cache_claude"]
    assert module.duration_min == 30
    scenario = session._scenarios.scenarios["invoice"]
    assert scenario.title_text == "La facture"
    assert scenario.bricks == ["short_memory", "system_prompt"]
    assert scenario.prompts == [
        "Explique en cinq lignes ce qu'est un token.",
        "Donne un exemple avec la phrase : Le chat dort.",
        "Pourquoi l'entrée et la sortie n'ont-elles pas le même prix ?",
        "Résume tout en une phrase.",
    ]
    assert all(g.optional for g in scenario.guide_steps or [])
    session.launch_scenario("invoice")
    session.join()

    def input_tokens(prompt: str) -> int:
        return _run(session, prompt)["model_call_ended"][0]["prompt_tokens"]

    sizes = [input_tokens(p) for p in scenario.prompts]
    assert sizes == sorted(set(sizes)), sizes  # strictly growing
    session.guide_signal("spend_opened")
    assert session.guide_payload()["current"] == 6  # « Vider la conversation »
    session.clear_conversation()
    assert session.guide_payload()["current"] == 7  # the clearing goes on with the tour
    assert input_tokens(scenario.prompts[0]) == sizes[0]
    assert [s["done"] for s in session.guide_payload()["steps"]] == [True] * 8
    session.close()
