"""L3: the sub-agent on another model (`session/subagent_model.py`, AD-8, AD-11, FR-43).

Local models are `FakeEngine`s behind a tracked factory, cloud engines the real adapters on an
`httpx.MockTransport`; HarnessLab's memory is the injected `rss_fn`.
"""

from __future__ import annotations

import json
import threading
from types import SimpleNamespace

import httpx
import pytest
import test_anthropic_messages as claude
from fake_engine import CHATML, FakeEngine
from pydantic import SecretStr
from test_agent_eval_runner import case
from test_bricks import HEADERS, _client
from test_cloud import SENTINEL, Provider, _journal_text, _no_sentinel
from test_cloud_providers import seed_catalog
from test_model_switch import GIB, Tracker, _files, _record_probe
from test_model_targets import Clouds, key_for, said, tool
from test_rag_lab_otel import Collector, attrs, decoded, otel_needed
from test_subagent import RESULT, TASK, delegation, of, run, status
from test_tools import QWEN, call

from harness_lab import config
from harness_lab.agent_eval import store
from harness_lab.models.anthropic_messages import AnthropicMessagesEngine
from harness_lab.models.load_registry import ModelChoice
from harness_lab.models.servers import UnsupportedArchitecture
from harness_lab.session.app_session import AppSession, SendRefused
from harness_lab.session.subagent_model import TargetRefused
from harness_lab.session.targets import ACTIVE
from harness_lab.trace.journal import get_journal

WHY = "session.targets.unavailable"
CLAUDE = "cloud:claude_haiku"
MISTRAL = "cloud:mistral"


def qwen(*outputs: str, **kw) -> FakeEngine:
    template = kw.pop("template", QWEN.decode("utf-8"))
    return FakeEngine(outputs=list(outputs), template=template, architecture="qwen35", **kw)


class ClaudeProvider(Provider):
    def factory(self, entry, key):  # noqa: ANN001, ANN201
        return AnthropicMessagesEngine(entry, key, transport=httpx.MockTransport(self))


class Bench:
    """A session with local files and scripted clouds, the sub-agent's bricks on."""

    def __init__(self, tmp_path, engines: dict[str, FakeEngine], clouds: Clouds, **kw) -> None:
        self.paths = _files(tmp_path, *engines)
        for path in self.paths.values():
            _record_probe(path)
        self.tracker, self.clouds = Tracker(engines, fail=kw.pop("fail", ())), clouds
        self.rss = kw.pop("rss", 0)
        self.cfg = kw.pop("cfg", None) or config.load_config()
        self.cfg.values["memory"] = {"budget_mb": 4096, "load_margin_mb": 0}
        self.session = AppSession(
            self.cfg,
            engine_factory=self.tracker.factory,
            cloud_factory=clouds.factory,
            rss_fn=lambda: self.rss,
        )
        self.session.local_candidates = lambda: [
            SimpleNamespace(status="found", path=p, name=f"{n}.gguf", ref=None)
            for n, p in self.paths.items()
        ]

    def boot(self, model: str) -> AppSession:
        if model.startswith("cloud:"):
            entry = self.cfg.cloud_model(model.removeprefix("cloud:"))
            self.session.boot_cloud(entry).result()
        else:
            self.session.boot(self.paths[model]).result()
        for brick in ("tools", "subagent"):
            self.session.set_brick(brick, True)
        self.session.join()
        return self.session

    def local(self, name: str) -> str:
        return f"local:{self.paths[name]}"

    def choose(self, target_id: str, confirmed: bool = False) -> str | None:
        _, future = self.session.set_subagent_model(target_id, confirmed)
        status = future.result() if future else None
        self.session.join()
        return status

    def switch(self, model: str) -> str:
        if model.startswith("cloud:"):
            entry = self.cfg.cloud_model(model.removeprefix("cloud:"))
            choice = ModelChoice("cloud", entry.id, entry)
        else:
            choice = ModelChoice("file", self.paths[model])
        _, future = self.session.switch_model(choice)
        status = future.result()
        self.session.join()
        return status


@pytest.fixture
def bench(tmp_path):
    made: list[Bench] = []

    def make(engines, clouds=None, **kw) -> Bench:
        made.append(Bench(tmp_path, engines, clouds or Clouds(), **kw))
        return made[-1]

    yield make
    for b in made:
        b.session.close()


def last(kind: str) -> dict:
    return [e.payload for e in get_journal().all_events() if e.kind == kind][-1]


def card() -> dict:
    return next(b for b in last("bricks_changed")["bricks"] if b["id"] == "subagent")


def row(target_id: str) -> dict:
    return next(t for t in card()["target_choices"] if t["target_id"] == target_id)


def node() -> dict:
    return next(n for n in last("architecture_changed")["nodes"] if n["id"] == "core.model_sub")


def crossing() -> bool:
    edge = {"from": "core.harness", "to": "core.model_sub", "crosses_boundary": True}
    return edge in last("architecture_changed")["edges"]


def saved() -> object:
    return config.read_settings().get("subagent")


def write_setting(target_id: str) -> None:
    config.save_setting("subagent", {"model": target_id})


# ---------- criterion 1: a cloud sub-agent, chosen by the intention ----------


def test_a_cloud_sub_agent_chosen_by_the_intention(bench):
    answer = claude.sse(claude.start(1000), *claude.text(0, RESULT), *claude.end("end_turn", 50))
    clouds = Clouds(claude_haiku=ClaudeProvider(answer))
    key_for("claude_haiku")
    b = bench({"A": qwen(delegation(), "Voilà.")}, clouds)
    session = b.boot("A")
    client = _client(session)

    done = client.post(
        "/api/intentions/subagent_model",
        json={"target_id": CLAUDE, "confirmed": True},
        headers=HEADERS,
    )

    assert done.status_code == 200
    assert done.json() == {
        "accepted": True,
        "switching": False,
        "message_text": "Le sous-agent utilisera « claude-haiku-5-5 » dès la prochaine délégation.",
    }
    assert saved() == {"model": CLAUDE}
    sub = node()
    assert (sub["hosting"], sub["model"], sub["provider"], sub["available"]) == (
        "network",
        "claude-haiku-5-5",
        "Anthropic",
        True,
    )
    assert crossing() and card()["target_id"] == CLAUDE and card()["note_text"] is None

    events = run(session, "Quelles décisions ?")

    (started,) = of(events, "subagent_started")
    model = started.payload["model"]
    assert (model["id"], model["hosting"]) == ("claude_haiku", "network")
    (ended,) = of(events, "subagent_ended")
    assert ended.payload["status"] == "completed" and ended.payload["result"] == RESULT
    assert ended.payload["cost_in_usd"] == pytest.approx(1000 * 0.10e-6)
    assert ended.payload["cost_out_usd"] == pytest.approx(50 * 0.50e-6)
    assert len(clouds.providers["claude_haiku"].requests) == 1 and status(events) == "completed"
    _no_sentinel(_journal_text())


def test_by_default_no_model_is_named(bench):
    b = bench({"A": qwen(delegation(), RESULT, "Voilà.")})
    session = b.boot("A")

    events = run(session, "Quelles décisions ?")

    assert of(events, "subagent_started")[0].payload["model"] is None
    assert node()["model"] == "A" and not crossing()
    assert card()["target_id"] == "active" and saved() is None


# ---------- criterion 2: confirmation ----------


def test_an_unconfirmed_cloud_model_is_refused_and_nothing_changes(bench):
    key_for("mistral")
    b = bench({"A": qwen("Voilà.")})
    client = _client(b.boot("A"))
    mark = get_journal().last_seq()

    refused = client.post(
        "/api/intentions/subagent_model", json={"target_id": MISTRAL}, headers=HEADERS
    )

    assert refused.status_code == 409
    assert refused.json() == {
        "detail": "« mistral-small-latest » est un modèle distant : lisez et confirmez d'abord "
        "son avertissement.",
        "reason": "unconfirmed",
    }
    assert b.session._subagent_target is ACTIVE and saved() is None
    assert get_journal().events_since(mark) == [] and b.clouds.opened == []


def test_a_confirmation_holds_for_the_session_and_for_its_model_only(bench):
    key_for("mistral", "claude_haiku")
    b = bench({"A": qwen("Voilà.")})
    b.boot("A")
    b.choose(MISTRAL, confirmed=True)
    b.choose("active")
    b.choose(MISTRAL)  # confirmed once in the session
    assert b.session._subagent_target.target_id == MISTRAL
    with pytest.raises(TargetRefused) as refused:
        b.choose(CLAUDE)
    assert refused.value.reason == "unconfirmed"
    assert b.session._subagent_target.target_id == MISTRAL and saved() == {"model": MISTRAL}


def test_the_warning_confirmed_for_the_main_agent_counts(bench):
    key_for("mistral")
    b = bench({"A": qwen("Voilà.")}, Clouds(mistral=Provider(said("Ok."))))
    client = _client(b.boot("A"))
    body = {"kind": "cloud", "ref": "mistral"}

    assert (
        client.post("/api/intentions/select_model", json=body, headers=HEADERS).status_code == 409
    )
    assert b.session._cloud_confirmed == set()
    client.post("/api/intentions/select_model", json=body | {"acknowledged": True}, headers=HEADERS)
    b.session.join()
    b.switch("A")

    b.choose(MISTRAL)
    assert b.session._subagent_target.target_id == MISTRAL


def test_a_saved_cloud_target_sends_nothing_before_its_confirmation(bench):
    write_setting(MISTRAL)
    key_for("mistral")
    clouds = Clouds(mistral=Provider(said(RESULT)))
    b = bench({"A": qwen(delegation(), "Sans.", delegation(), "Voilà.")}, clouds)
    session = b.boot("A")
    why = "« mistral-small-latest » est un modèle distant"
    assert card()["target_id"] == MISTRAL and card()["note_text"].startswith(why)
    assert row(MISTRAL)["available"] is True  # it can be chosen: its warning opens then
    assert node()["available"] is False and node()["reason_text"].startswith(why)

    events = run(session, "Quelles décisions ?")

    assert clouds.opened == [] and of(events, "outbound_request") == []
    assert of(events, "subagent_started")[0].payload["model"]["id"] == "mistral"
    assert of(events, "subagent_ended")[0].payload["status"] == "error"
    assert why in of(events, "tool_ended", "main")[0].payload["error_text"]
    assert status(events) == "completed"

    b.choose(MISTRAL, confirmed=True)
    assert card()["note_text"] is None and node()["available"] is True
    assert of(run(session, "Encore ?"), "subagent_ended")[0].payload["status"] == "completed"


def test_the_active_cloud_model_needs_no_second_confirmation(bench):
    write_setting(MISTRAL)
    key_for("mistral")
    clouds = Clouds(mistral=Provider(tool("delegate", "p1", task=TASK), said(RESULT), said("Ok.")))
    session = bench({"A": qwen("x")}, clouds).boot(MISTRAL)

    events = run(session, "Quelles décisions ?")

    assert of(events, "subagent_ended")[0].payload["status"] == "completed"
    assert len(clouds.opened) == 1  # one engine for both


# ---------- criterion 3: a local sub-agent under a cloud model ----------


def under_cloud(bench, *outputs: str, **kw) -> Bench:
    key_for("mistral", "groq")
    clouds = Clouds(
        mistral=Provider(tool("delegate", "p1", task=TASK), said("Voilà.")),
        groq=Provider(said("Bonjour.")),
    )
    engines = {"A": qwen(*outputs or (RESULT,)), "B": qwen("B.")} | kw.pop("engines", {})
    b = bench(engines, clouds, **kw)
    b.boot(MISTRAL)
    return b


def test_a_local_sub_agent_reads_on_this_workstation(bench):
    b = under_cloud(bench, call("read_file", path="notes_reunion.txt"), RESULT)
    session, mark = b.session, get_journal().last_seq()

    assert b.choose(b.local("A")) == "ok"

    events = get_journal().events_since(mark)
    loads = [e for e in events if e.kind.startswith("model_load_")]
    assert [e.kind for e in loads] == ["model_load_started", "model_load_ended"]
    assert {e.brick for e in loads} == {"subagent"}
    assert loads[1].payload["status"] == "ok" and loads[1].payload["model"]["label"] == "A"
    states = [e.payload["state"] for e in of(events, "session_state")]
    assert states[0] == "model_load" and states[-1] == "idle"
    assert session.active_model()["id"] == "mistral"  # the main agent's stays
    assert session._load_registry.holder() == "A" and saved() == {"model": b.local("A")}
    assert (node()["hosting"], node()["model"]) == ("local", "A") and not crossing()

    events = run(session, "Quelles décisions ?")

    bodies = b.clouds.bodies("mistral")
    notes = (config.content_dir() / "demo_files" / "notes_reunion.txt").read_text("utf-8")
    sent = json.dumps(bodies, ensure_ascii=False)
    assert len(bodies) == 2 and RESULT in sent  # the main agent's calls, the result alone...
    assert notes.strip().splitlines()[0] not in sent  # ...never the file read
    engine = b.tracker.engines["A"]
    assert len(engine.calls) == 2
    started = of(events, "subagent_started")[0].payload["model"]
    assert (started["label"], started["hosting"]) == ("A", "local")
    rendered = of(events, "context_rendered", "sub1")[0].payload
    assert rendered["window"] == session._local_target.window and rendered.get("body") is None
    assert of(events, "model_call_started", "sub1")[0].payload["sampling"]["source"] == "harness"
    (ended,) = of(events, "subagent_ended")
    assert ended.payload["status"] == "completed" and ended.payload["calls"] == 2
    assert ended.payload.get("cost_in_usd") is None and ended.payload["kept_tokens"] > 0
    assert of(events, "prefix_not_reused") == [] and status(events) == "completed"


def test_the_budget_refusal_is_in_figures_and_changes_nothing(bench):
    b = under_cloud(bench)
    b.rss = round(3.5 * GIB)
    _record_probe(b.paths["A"], rss_bytes=GIB)
    mark = get_journal().last_seq()
    client = _client(b.session)
    b.session.local_candidates = lambda: [
        SimpleNamespace(status="found", path=b.paths["A"], name="A.gguf", ref=None)
    ]

    refused = client.post(
        "/api/intentions/subagent_model", json={"target_id": b.local("A")}, headers=HEADERS
    )

    assert refused.status_code == 409 and refused.json()["reason"] == "memory"
    detail = refused.json()["detail"]
    assert detail.startswith("Changement refusé : A demande environ 1,0 Go ; HarnessLab occupe")
    assert "3,5 Go" in detail and "budget de 4,0 Go" in detail
    assert b.session.state == "idle" and b.session._subagent_target is ACTIVE
    assert of(get_journal().events_since(mark), "model_load_started") == []
    assert b.tracker.open == set() and saved() is None
    b.session.set_brick("rag", False)
    b.session._emit_bricks()
    assert row(b.local("A"))["available"] is False  # greyed, with the same figures
    assert "1,0 Go" in row(b.local("A"))["reason_text"]


def test_the_main_agent_back_to_a_local_model_takes_the_sub_agent_back(bench):
    b = under_cloud(bench)
    b.choose(b.local("A"))

    assert b.switch("B") == "ok"

    assert b.tracker.log == ["open A", "close A", "open B"] and not b.tracker.overlap
    assert b.session._subagent_target is ACTIVE and b.session._local_target is None
    assert b.session._load_registry.holder() == "B"
    assert card()["target_id"] == "active"
    assert card()["note_text"] == (
        "Le sous-agent est revenu au même modèle que l'agent principal : l'agent principal est "
        "maintenant local, et ce poste ne garde qu'un modèle local à la fois. Votre choix "
        "« A » est mis de côté : il reviendra quand l'agent principal repassera sur un modèle "
        "cloud, sauf si vous faites un autre choix d'ici là."
    )
    b.choose("active")
    assert card()["note_text"] is None


def test_from_one_cloud_model_to_another_the_local_one_is_loaded_again(bench):
    b = under_cloud(bench)
    b.choose(b.local("A"))

    assert b.switch("cloud:groq") == "ok"

    assert b.tracker.log == ["open A", "close A", "open A"] and b.tracker.open == {"A"}
    assert b.session._subagent_target.target_id == b.local("A") and b.session.state == "idle"
    assert b.session._load_registry.holder() == "A" and card()["note_text"] is None


def test_leaving_the_local_model_frees_it(bench):
    b = under_cloud(bench)
    b.choose(b.local("A"))
    assert b.choose(b.local("B")) == "ok"
    assert b.tracker.open == {"B"} and not b.tracker.overlap

    b.choose("active")

    assert b.tracker.open == set() and b.session._local_target is None
    assert b.session._load_registry.holder() == "mistral-small-latest"
    assert b.session._load_registry.granted().cost == 0 and saved() == {"model": "same"}


def test_a_load_that_fails_keeps_the_choice_and_the_main_agent(bench):
    b = under_cloud(bench, fail=("A",))

    assert b.choose(b.local("A")) == "error"

    assert b.session._subagent_target is ACTIVE and saved() is None
    assert b.session.state == "idle" and b.session.active_model()["id"] == "mistral"
    assert last("model_load_ended")["status"] == "error"
    error = last("harness_error")
    assert error["message_text"] == "Chargement de « A » impossible pour le sous-agent."
    assert error["effect_text"] == "Le modèle de l'agent principal ne change pas."
    assert b.session._load_registry.holder() == "mistral-small-latest"


def test_a_second_local_model_that_fails_leaves_the_first_one_loaded(bench):
    b = under_cloud(bench, fail=("B",))
    b.choose(b.local("A"))

    assert b.choose(b.local("B")) == "restored"

    assert b.tracker.open == {"A"} and not b.tracker.overlap and b.session.state == "idle"
    assert b.session._load_registry.holder() == "A" and saved() == {"model": b.local("A")}
    assert card()["target_id"] == b.local("A") and card()["note_text"] is None
    ended = last("model_load_ended")
    assert (ended["model"]["label"], ended["status"]) == ("B", "restored")
    assert ended["reason_text"].startswith("« B » n'a pas pu être chargé pour le sous-agent. ")
    assert ended["reason_text"].endswith(" Le sous-agent garde « A ».")
    events = run(b.session, "Quelles décisions ?")
    assert of(events, "subagent_ended")[0].payload["status"] == "completed"
    assert len(b.tracker.engines["A"].calls) == 1


def test_a_second_local_model_stopped_leaves_the_first_one_loaded(bench):
    b = under_cloud(bench)
    b.choose(b.local("A"))
    fresh = b.paths["B"] = b.paths["B"].replace("B.gguf", "D.gguf")
    with open(fresh, "wb") as file:
        file.write(b"placeholder")
    b.session.probe_local = lambda path, cancel: None if b.session.stop() else "pas arrêté"

    assert b.choose(f"local:{fresh}") == "cancelled"

    assert b.tracker.open == {"A"} and card()["target_id"] == b.local("A")
    assert card()["note_text"] is None and b.session.state == "idle"
    assert last("model_load_ended")["reason_text"] == (
        "Chargement arrêté : le sous-agent garde « A »."
    )


def refused_delegation(b: Bench, cloud: str) -> None:
    """A turn whose delegation fails: nothing of the sub-agent's leaves for a cloud model."""
    for brick in ("tools", "subagent"):  # a reset turned them off
        b.session.set_brick(brick, True)
    events = run(b.session, "Quelles décisions ?")
    (ended,) = of(events, "subagent_ended")
    assert (ended.payload["status"], ended.payload["calls"]) == ("error", 0)
    why = "Le modèle local « A » n'est pas chargé pour le sous-agent"
    assert why in of(events, "tool_ended", "main")[0].payload["error_text"]
    assert of(events, "model_call_started", "sub1") == []
    assert of(events, "outbound_request", "sub1") == []
    bodies = b.clouds.bodies(cloud)
    assert len(bodies) == 2 and status(events) == "completed"  # the main agent's calls only
    assert all(body["messages"][-1]["content"] != TASK for body in bodies)


def test_neither_local_model_loads_the_choice_stays_and_nothing_leaves(bench):
    b = under_cloud(bench, fail=("B",))
    b.choose(b.local("A"))
    b.tracker.fail = ("A", "B")  # its file left meanwhile

    assert b.choose(b.local("B")) == "error"

    assert b.tracker.open == set() and b.session.state == "idle"
    assert card()["target_id"] == b.local("A") and saved() == {"model": b.local("A")}
    why = card()["note_text"]
    assert why.startswith("« A » n'a pas pu être rechargé pour le sous-agent. ")
    assert why.endswith(
        " Le sous-agent garde ce choix et n'envoie rien à un modèle cloud : la délégation échoue "
        "tant que vous n'avez pas choisi de nouveau un modèle dans la brique Sous-agent."
    )
    assert last("model_load_ended")["reason_text"] == why
    assert b.session._load_registry.holder() == "mistral-small-latest"
    assert (node()["hosting"], node()["available"]) == ("local", False) and not crossing()
    refused_delegation(b, "mistral")

    b.tracker.fail = ()
    assert b.choose(b.local("A")) == "ok"  # chosen again: loaded, the reason gone
    assert b.tracker.open == {"A"} and card()["note_text"] is None


def test_a_stopped_second_model_and_a_former_one_gone_send_nothing(bench):
    b = under_cloud(bench)
    b.choose(b.local("A"))
    fresh = b.paths["B"] = b.paths["B"].replace("B.gguf", "D.gguf")
    with open(fresh, "wb") as file:
        file.write(b"placeholder")
    b.session.probe_local = lambda path, cancel: None if b.session.stop() else "pas arrêté"
    b.tracker.fail = ("A",)

    assert b.choose(f"local:{fresh}") == "cancelled"

    assert b.tracker.open == set() and card()["target_id"] == b.local("A")
    assert card()["note_text"].startswith("« A » n'a pas pu être rechargé pour le sous-agent. ")
    refused_delegation(b, "mistral")


def test_from_one_cloud_model_to_another_a_local_one_gone_sends_nothing(bench):
    b = under_cloud(bench)
    b.clouds.providers["groq"] = Provider(tool("delegate", "p1", task=TASK), said("Voilà."))
    b.choose(b.local("A"))
    b.tracker.fail = ("A",)

    assert b.switch("cloud:groq") == "ok"

    assert b.tracker.open == set() and card()["target_id"] == b.local("A")
    assert card()["note_text"].startswith("Le modèle local « A » n'est pas chargé")
    refused_delegation(b, "groq")


def test_the_local_choice_comes_back_with_a_cloud_main_agent(bench):
    """Set aside beside a local main agent, never lost: a cloud one again would read for it."""
    b = under_cloud(bench)
    b.choose(b.local("A"))
    b.switch("B")
    assert b.session._subagent_target is ACTIVE

    assert b.switch(MISTRAL) == "ok"

    assert b.tracker.open == {"A"} and not b.tracker.overlap
    assert card()["target_id"] == b.local("A") and card()["note_text"] is None

    b.switch("B")
    b.tracker.fail = ("A",)
    b.switch(MISTRAL)
    assert b.tracker.open == set() and card()["target_id"] == b.local("A")
    refused_delegation(b, "mistral")


def test_the_way_back_to_the_cloud_model_sends_nothing_of_the_sub_agents(bench):
    """E119: the session goes back to the cloud model by itself, without any choice."""
    b = under_cloud(bench)
    b.choose(b.local("A"))
    b.switch("B")
    b.tracker.fail = ("A",)

    def refuse(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        raise UnsupportedArchitecture("http://127.0.0.1:1", "qwen35", "détail")
        yield

    b.tracker.engines["B"].complete = refuse
    run(b.session, "Bonjour")
    b.session.join()

    assert b.session.active_model()["id"] == "mistral" and b.clouds.bodies("mistral") == []
    assert card()["target_id"] == b.local("A")
    refused_delegation(b, "mistral")


def test_a_choice_made_beside_a_local_main_agent_replaces_the_one_set_aside(bench):
    b = under_cloud(bench)
    b.choose(b.local("A"))
    b.switch("B")
    b.choose("active")

    b.switch(MISTRAL)

    assert b.session._subagent_target is ACTIVE and b.tracker.open == set()


def test_the_main_agents_local_model_chosen_by_its_name_stays_a_local_choice(bench):
    """Named, not « même modèle »: under a cloud main agent, it reads on this workstation."""
    b = under_cloud(bench)
    b.switch("A")

    b.choose(b.local("A"))

    assert card()["target_id"] == "active" and b.tracker.open == {"A"}
    assert card()["note_text"].startswith("Le sous-agent est revenu au même modèle")
    assert saved() == {"model": b.local("A")}
    b.session.reset()
    b.session.join()
    b.tracker.fail = ("A",)
    b.switch(MISTRAL)
    assert card()["target_id"] == b.local("A")
    refused_delegation(b, "mistral")


def test_an_undone_reset_gives_back_the_choice_set_aside(bench):
    b = under_cloud(bench)
    b.choose(b.local("A"))
    b.session._subagent_setting = "active"  # as if the choice had not been saved
    b.switch("B")

    assert b.session.reset() is True
    assert card()["note_text"] is None
    b.session.undo_erase()
    assert card()["note_text"].startswith("Le sous-agent est revenu au même modèle")
    b.switch(MISTRAL)

    assert b.tracker.open == {"A"} and card()["target_id"] == b.local("A")


def test_the_former_local_model_over_the_budget_is_not_loaded_again(bench):
    b = under_cloud(bench)
    for name in "AB":
        _record_probe(b.paths[name], rss_bytes=GIB)
    b.choose(b.local("A"))
    opening = b.tracker.factory

    def heavy(path, n_ctx):  # noqa: ANN001, ANN202
        if path == b.paths["B"]:
            b.rss = 4 * GIB  # another program's share of HarnessLab's memory, kept
            raise ValueError("mémoire")
        return opening(path, n_ctx=n_ctx)

    b.session._engine_factory = heavy
    assert b.choose(b.local("B")) == "error"

    assert b.tracker.open == set() and card()["target_id"] == b.local("A")
    assert "1,0 Go" in card()["note_text"] and "budget de 4,0 Go" in card()["note_text"]


def test_a_local_model_without_tool_calls_is_refused_once_read(bench):
    b = under_cloud(bench, engines={"C": qwen("x", template=CHATML)})

    assert b.choose(b.local("C")) == "error"

    assert last("model_load_ended")["reason_text"] == "« C » ne déclare pas l'appel d'outils."
    assert b.tracker.open == set() and b.session._subagent_target is ACTIVE
    assert b.session.load_errors() == []  # the model loads: no failure on the Models page


def test_a_served_model_gone_keeps_its_whole_name(bench):
    b = under_cloud(bench)
    b.session._subagent_target = b.session._read_target("local:ollama/qwen2.5:3b")

    b.session._emit_bricks()

    assert row("local:ollama/qwen2.5:3b")["label_text"] == "qwen2.5:3b"


def test_a_model_never_measured_is_probed_and_stop_ends_the_load(bench):
    b = under_cloud(bench)
    fresh = b.paths["B"] = b.paths["B"].replace("B.gguf", "D.gguf")
    with open(fresh, "wb") as file:
        file.write(b"placeholder")
    b.tracker.engines["D"] = qwen("D.")
    asked = []

    def probe(path, cancel):  # noqa: ANN001, ANN202
        asked.append(path)
        assert b.session.stop() is True
        return None

    b.session.probe_local = probe
    assert b.choose(f"local:{fresh}") == "cancelled"
    assert asked == [fresh] and b.tracker.open == set() and b.session.state == "idle"
    assert last("model_load_ended")["reason_text"] == (
        "Chargement arrêté : « D » n'est pas chargé pour le sous-agent."
    )

    b.session.probe_local = lambda path, cancel: "Fichier illisible."
    assert b.choose(f"local:{fresh}") == "error"
    assert last("model_load_ended")["reason_text"] == "Fichier illisible."


def test_a_failed_local_sub_agent_never_reloads_the_main_model(bench):
    b = under_cloud(bench)
    b.choose(b.local("A"))

    def refuse(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        raise UnsupportedArchitecture("http://127.0.0.1:1", "qwen35", "détail")
        yield

    b.tracker.engines["A"].complete = refuse
    events = run(b.session, "Quelles décisions ?")

    (error,) = of(events, "harness_error")
    assert error.context_id == "sub1"
    assert error.payload["effect_text"] == "La délégation échoue ; le tour principal continue."
    assert of(events, "subagent_ended")[0].payload["status"] == "error"
    assert of(events, "model_load_started") == [] and status(events) == "completed"
    assert b.session._unsupported is None


def test_the_session_closes_the_local_model(bench):
    b = under_cloud(bench)
    b.choose(b.local("A"))
    b.session.close()
    assert b.tracker.open == set()


def test_the_llm_page_keeps_the_main_models_load(bench):
    b = under_cloud(bench)
    b.choose(b.local("A"))
    steps = b.session._last_load(get_journal().last_seq())
    assert {e["payload"]["model"]["id"] for e in steps} == {"mistral"}


# ---------- criterion 4: the choices the server computes ----------


def test_the_choices_of_a_local_main_agent(bench):
    key_for("mistral")
    b = bench({"A": qwen("x"), "B": qwen("x")})
    client = _client(b.boot("A"))
    b.session.local_candidates = lambda: [
        SimpleNamespace(status="found", path=p, name=f"{n}.gguf", ref=None)
        for n, p in b.paths.items()
    ]

    state = client.get("/api/state").json()

    bricks = {c["id"]: c for c in state["bricks_changed"]["bricks"]}
    assert bricks["tools"].get("target_choices") is None
    rows = {t["target_id"]: t for t in bricks["subagent"]["target_choices"]}
    assert rows["active"] == {
        "target_id": "active",
        "label_text": "Même modèle que l'agent principal",
        "hosting": "local",
        "available": True,
        "reason_text": None,
        "price_text": None,
    }
    assert rows[MISTRAL] == {
        "target_id": MISTRAL,
        "label_text": "mistral-small-latest (Mistral AI)",
        "hosting": "network",
        "available": True,
        "reason_text": None,
        "price_text": "0,15 $ / 0,60 $",
    }
    assert rows[CLAUDE]["available"] is False
    assert rows[CLAUDE]["reason_text"].startswith("Clé manquante pour Anthropic")
    assert b.local("A") not in rows  # the active model: « même modèle »
    assert (rows[b.local("B")]["available"], rows[b.local("B")]["reason_text"]) == (
        False,
        "Ce poste ne garde qu'un modèle local à la fois. Choisissez un modèle cloud pour le "
        "sous-agent, ou le même modèle.",
    )
    with pytest.raises(TargetRefused) as refused:
        b.choose(b.local("B"))
    assert refused.value.reason == "two_local"
    b.choose(b.local("A"))  # the active model by its own name
    assert b.session._subagent_target is ACTIVE


def test_a_key_typed_during_the_session_opens_the_choice(bench):
    b = bench({"A": qwen("x")})
    client = _client(b.boot("A"))
    assert row(MISTRAL)["available"] is False
    with pytest.raises(TargetRefused) as refused:
        b.choose(MISTRAL, confirmed=True)
    assert refused.value.reason == "no_key"
    mark = get_journal().last_seq()
    client.get("/api/state")
    assert get_journal().last_seq() == mark  # nothing changed: nothing sent

    key_for("mistral")
    client.get("/api/state")

    assert row(MISTRAL)["available"] is True


def test_the_starter_model_comes_first(bench):
    b = under_cloud(bench)
    b.cfg.values["models"] = {"starter": "b"}
    b.session._emit_bricks()
    rows = [t["target_id"] for t in card()["target_choices"] if t["hosting"] == "local"]
    assert rows == [b.local("B"), b.local("A")]


def test_a_cloud_model_without_tools_is_refused_while_the_sub_agent_has_some(bench):
    seed_catalog("mistral", [{"id": "sans-outils", "tools": False}])
    model_id = config.catalog_model_id("mistral", "sans-outils")
    entry = config.load_config().cloud_model(model_id)
    config.write_api_key(entry.id, entry.host, SecretStr(SENTINEL))
    b = bench({"A": qwen("x")})
    b.boot("A")

    with pytest.raises(TargetRefused) as refused:
        b.choose(f"cloud:{model_id}", confirmed=True)
    assert refused.value.reason == "no_tools"

    b.cfg.values["subagent"] = {"tools": []}  # a sub-agent without tools needs none
    b.choose(f"cloud:{model_id}", confirmed=True)
    assert b.session._subagent_target.target_id == f"cloud:{model_id}"


def test_unknown_targets_and_a_busy_session(bench):
    key_for("mistral")
    gate = threading.Event()
    b = bench({"A": qwen("Lent.", gate=gate)})
    client = _client(b.boot("A"))
    for target_id in ("cloud:inconnu", "local:C:/absent.gguf", "autre", ""):
        answer = client.post(
            "/api/intentions/subagent_model", json={"target_id": target_id}, headers=HEADERS
        )
        assert (answer.status_code, answer.json()["detail"]) == (
            404,
            "Modèle inconnu pour le sous-agent.",
        )
    b.session.send("Bonjour")
    try:
        with pytest.raises(SendRefused) as refused:
            b.session.set_subagent_model(MISTRAL, True)
        assert "Un tour est déjà en cours" in refused.value.reason_text
        answer = client.post(
            "/api/intentions/subagent_model",
            json={"target_id": MISTRAL, "confirmed": True},
            headers=HEADERS,
        )
        assert answer.status_code == 409 and answer.json()["reason"] == "busy"
        assert "Un tour est déjà en cours" in answer.json()["detail"]
        assert b.session._cloud_confirmed == set()
    finally:
        gate.set()
    b.session.join()


# ---------- settings, reset, a provider's list ----------


def test_the_setting_read_at_launch():
    assert config.load_config().subagent_model == "active"
    for written, read in (("same", "active"), ("  ", "active"), (MISTRAL, MISTRAL), (3, "3")):
        assert config.Config(values={"subagent": {"model": written}}).subagent_model == read
    write_setting(MISTRAL)
    cfg = config.load_config()
    assert cfg.subagent_model == MISTRAL and cfg.subagent_max_calls == 4


def unsaved(b: Bench, target_id: str, confirmed: bool = False) -> str:
    """The choice made while settings.json cannot be read, then the file as it was."""
    path = config.settings_path()
    kept = path.read_bytes()
    path.write_text("[", encoding="utf-8")
    message, _ = b.session.set_subagent_model(target_id, confirmed)
    path.write_bytes(kept)
    return message


def test_a_reset_asks_again_for_the_cloud_model_it_brings_back(bench):
    """The main agent's rule: a cloud model in use stays after a reset without a new warning;
    one that replaces another is confirmed."""
    key_for("mistral")
    clouds = Clouds(mistral=Provider(said(RESULT)))
    b = bench({"A": qwen(delegation(), "Sans.", delegation(), "Voilà.")}, clouds)
    session = b.boot("A")
    b.choose(MISTRAL, confirmed=True)

    session.reset()
    assert card()["target_id"] == MISTRAL and card()["note_text"] is None

    unsaved(b, "active")
    session.reset()
    assert card()["target_id"] == MISTRAL
    assert card()["note_text"].startswith("« mistral-small-latest » est un modèle distant")
    for brick in ("tools", "subagent"):
        session.set_brick(brick, True)
    events = run(session, "Quelles décisions ?")
    assert of(events, "subagent_ended")[0].payload["status"] == "error"
    assert clouds.opened == [] and of(events, "outbound_request") == []


def test_a_reset_goes_back_to_the_setting_and_undo_to_the_choice(bench):
    write_setting(CLAUDE)
    key_for("mistral", "claude_haiku")
    b = bench({"A": qwen("x")})
    session = b.boot("A")
    # settings.json refuses the write: the choice holds, unsaved
    assert unsaved(b, MISTRAL, confirmed=True) == (
        "Modèle du sous-agent appliqué ; choix non mémorisé pour les prochains lancements."
    )
    assert session._subagent_target.target_id == MISTRAL

    assert session.reset() is True
    assert session._subagent_target.target_id == CLAUDE
    session.undo_erase()
    assert session._subagent_target.target_id == MISTRAL

    b.choose(MISTRAL)  # saved this time: a reset keeps it
    session.reset()
    assert session._subagent_target.target_id == MISTRAL


def test_a_reset_and_its_undo_settle_the_local_model(bench):
    b = under_cloud(bench)
    b.choose(b.local("A"))
    b.session._subagent_setting = "active"  # as if the choice had not been saved

    b.session.reset()
    b.session.join()
    assert b.tracker.open == set() and b.session._subagent_target is ACTIVE

    b.session.undo_erase()
    b.session.join()
    assert b.tracker.open == {"A"} and b.session._subagent_target.target_id == b.local("A")


def test_a_saved_local_target_is_loaded_at_launch_or_says_why(bench, tmp_path):
    write_setting(f"local:{tmp_path / 'A.gguf'}")
    b = under_cloud(bench)
    assert b.session._subagent_setting == b.local("A")
    assert b.tracker.open == {"A"} and card()["target_id"] == b.local("A")
    b.switch("B")
    assert b.session._subagent_target is ACTIVE
    b.session.reset()  # the setting names a local model, the main agent is local
    assert b.session._subagent_target is ACTIVE
    assert card()["note_text"].startswith("Le sous-agent est revenu au même modèle")


def test_a_saved_local_model_that_left_fails_the_delegation(bench, tmp_path):
    write_setting(f"local:{tmp_path / 'parti.gguf'}")
    b = under_cloud(bench, fail=("parti",))
    why = (
        "Le modèle local « parti » n'est pas chargé pour le sous-agent : choisissez-le de nouveau "
        "dans la brique Sous-agent."
    )
    assert card()["note_text"] == why

    events = run(b.session, "Quelles décisions ?")

    assert of(events, "subagent_ended")[0].payload["status"] == "error"
    assert why in of(events, "tool_ended", "main")[0].payload["error_text"]
    assert len(b.clouds.bodies("mistral")) == 2  # the main agent's calls only


@pytest.mark.parametrize("target_id", ["cloud:disparu", "n'importe quoi"])
def test_an_invalid_setting_gives_its_reason_and_sends_nothing(bench, target_id):
    write_setting(target_id)
    b = bench({"A": qwen(delegation(), "Sans.")})
    session = b.boot("A")
    why = f"« {target_id} » ne désigne plus un modèle connu de HarnessLab"
    assert card()["target_id"] == target_id and card()["note_text"].startswith(why)
    assert row(target_id)["available"] is False and node()["hosting"] == "network"

    events = run(session, "Quelles décisions ?")

    assert of(events, "subagent_ended")[0].payload["calls"] == 0
    assert why in of(events, "tool_ended", "main")[0].payload["error_text"]
    assert b.clouds.opened == [] and len(b.tracker.engines["A"].calls) == 2


def test_the_target_follows_its_providers_list(bench):
    listed = {"id": "du-catalogue", "tools": True, "context": 32000}
    seed_catalog("mistral", [listed | {"input_usd_per_mtok": 1.0, "output_usd_per_mtok": 2.0}])
    model_id = config.catalog_model_id("mistral", "du-catalogue")
    entry = config.load_config().cloud_model(model_id)
    config.write_api_key(entry.id, entry.host, SecretStr(SENTINEL))
    b = bench({"A": qwen("x")})
    b.boot("A")
    b.choose(f"cloud:{model_id}", confirmed=True)
    assert b.session._subagent_now().entry.pricing.input_usd_per_mtok == 1.0

    later = "2026-12-31T00:00:00+00:00"
    priced = listed | {"input_usd_per_mtok": 3.0, "output_usd_per_mtok": 4.0}
    seed_catalog("mistral", [priced], later)
    assert b.session._subagent_now().entry.pricing.input_usd_per_mtok == 3.0

    seed_catalog("mistral", [{"id": "autre"}], "2027-01-01T00:00:00+00:00")
    b.session.targets_changed()
    assert b.session._subagent_now().entry is None
    assert row(f"cloud:{model_id}")["available"] is False
    assert card()["note_text"].startswith(f"« cloud:{model_id} » ne désigne plus un modèle")


def test_the_sub_agent_never_receives_a_meta_tool(bench):
    """P1's `write_todos` stays the main agent's, even named in `[subagent] tools`."""
    key_for("mistral")
    clouds = Clouds(mistral=Provider(said(RESULT)))
    cfg = config.load_config()
    cfg.values["subagent"] = {"tools": ["read_file", "write_todos"]}
    b = bench({"A": qwen(delegation(), "Voilà.")}, clouds, cfg=cfg)
    session = b.boot("A")
    session.set_tool("todos", True)
    b.choose(MISTRAL, confirmed=True)

    events = run(session, "Quelles décisions ?")

    assert "write_todos" in session.build_turn_state().tools
    assert session._subagent_known_tools() == ("read_file",)
    assert of(events, "subagent_started")[0].payload["tools"] == ["read_file"]
    (sent,) = clouds.bodies("mistral")
    assert [t["function"]["name"] for t in sent["tools"]] == ["read_file"]


# ---------- the trace export and the agent cases ----------


@pytest.mark.parametrize("capture", [False, True])
def test_the_export_names_the_sub_agents_model(capture):
    otel_needed()
    key_for("mistral")
    clouds = Clouds(mistral=Provider(said(RESULT)))
    with Collector() as collector:
        cfg = config.load_config()
        cfg.values["otel"] = {"endpoint": collector.url, "capture_content": capture}
        session = AppSession(
            cfg,
            engine_factory=lambda path, n_ctx: qwen_engine,
            cloud_factory=clouds.factory,
        )
        qwen_engine = qwen(delegation(), "Voilà.")
        session.boot("fake.gguf").result()
        for brick in ("tools", "subagent"):
            session.set_brick(brick, True)
        session.set_subagent_model(MISTRAL, True)
        events = run(session, "Quelles décisions ?")
        session.export_turn_otel(of(events, "turn_started")[0].turn_id)
        spans = decoded(collector.requests[0][2])
        session.close()
    chats = [s for s in spans if s.name.startswith("chat ")]
    assert sorted((s.name, attrs(s)["gen_ai.provider.name"], s.kind) for s in chats) == [
        ("chat fake", "llama_cpp", 1),
        ("chat fake", "llama_cpp", 1),
        ("chat mistral-small-latest", "Mistral AI", 3),  # SPAN_KIND_CLIENT
    ]
    (sub,) = [s for s in spans if s.name == "invoke_agent sub-agent"]
    (turn,) = [s for s in spans if s.name == "invoke_agent harness-lab"]
    assert attrs(sub)["gen_ai.request.model"] == "mistral-small-latest"
    assert sub.parent_span_id == turn.span_id and attrs(turn)["gen_ai.request.model"] == "fake"
    parents = {attrs(s)["gen_ai.request.model"]: s.parent_span_id for s in chats}
    assert parents == {"fake": turn.span_id, "mistral-small-latest": sub.span_id}
    # Tokens on the calls only: an agent's span that summed them would count them twice.
    assert all("gen_ai.usage.input_tokens" in attrs(s) for s in chats)
    assert not any(k.startswith("gen_ai.usage") for s in (turn, sub) for k in attrs(s))
    if not capture:  # no text without the opt-in
        assert RESULT not in str(spans) and TASK not in str(spans)
        return
    (own,) = [s for s in chats if s.parent_span_id == sub.span_id]
    assert RESULT in attrs(own)["gen_ai.output.messages"]
    assert "Voilà." in attrs(turn)["gen_ai.output.messages"]  # the main agent's answer
    assert RESULT not in attrs(turn)["gen_ai.output.messages"]


def test_an_agent_cases_run_keeps_the_target_and_records_it(bench):
    key_for("mistral")
    clouds = Clouds(mistral=Provider(said(RESULT)))
    b = bench({"A": qwen(delegation(), "Voilà.")}, clouds)
    session = b.boot("A")
    store.write_session_cases(
        [
            case(
                "u1",
                bricks=["tools", "subagent"],
                tools=["read_file"],
                checks=[{"kind": "subagent_called"}],
            )
        ]
    )
    b.choose(MISTRAL, confirmed=True)

    run_id = session.agent_eval.start(["u1"], 1, check_window=False)
    done = session.agent_eval.wait(run_id, timeout=30)

    assert done.model.label == "A" and done.subagent_model.id == "mistral"
    assert done.cases[0].status == "passed" and len(clouds.bodies("mistral")) == 1
    assert session._subagent_target.target_id == MISTRAL

    b.choose("active")
    again = session.agent_eval.start(["u1"], 1, check_window=False)
    assert session.agent_eval.wait(again, timeout=30).subagent_model is None
