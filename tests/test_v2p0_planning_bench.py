"""P0: the planning bench counts and gives verdicts correctly, without any model or network."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import httpx
import pytest

PATH = Path(__file__).resolve().parent.parent / "tools" / "bench" / "v2p0_planning_bench.py"
spec = importlib.util.spec_from_file_location("v2p0_bench", PATH)
bench = importlib.util.module_from_spec(spec)
sys.modules["v2p0_bench"] = bench
spec.loader.exec_module(bench)

Reply = bench.Reply


def call(name: str, i: int = 0, **arguments):
    return {"id": f"c{i}", "name": name, "arguments": arguments}


EXPLORE = "Cherche dans les documents du service client les retours d'expérience de l'an dernier"
REVIEW = "Relis la note finale, signale les chiffres douteux et les phrases ambiguës"


def test_planned_first_only_when_write_todos_is_the_first_call():
    assert bench.planned_first([call("write_todos"), call("search_docs")])
    assert not bench.planned_first([call("search_docs"), call("write_todos")])
    assert not bench.planned_first([])


def test_briefs_distinct_needs_both_roles_and_different_texts():
    good = [
        call("delegate", role="explorateur", brief=EXPLORE),
        call("delegate", role="relecteur", brief=REVIEW),
    ]
    assert bench.briefs_distinct(good)
    only_one = [call("delegate", role="explorateur", brief=EXPLORE)]
    assert not bench.briefs_distinct(only_one)
    same_role_twice = [
        call("delegate", role="explorateur", brief=EXPLORE),
        call("delegate", role="explorateur", brief=REVIEW),
    ]
    assert not bench.briefs_distinct(same_role_twice)
    copies = [
        call("delegate", role="explorateur", brief=EXPLORE),
        call("delegate", role="relecteur", brief=EXPLORE + " vite"),
    ]
    assert not bench.briefs_distinct(copies)
    too_short = [
        call("delegate", role="explorateur", brief="cherche"),
        call("delegate", role="relecteur", brief=REVIEW),
    ]
    assert not bench.briefs_distinct(too_short)
    malformed = [
        call("delegate", role="explorateur", brief=None),
        call("delegate", role="relecteur", brief=REVIEW),
    ]
    assert not bench.briefs_distinct(malformed)
    assert not bench.briefs_distinct([{"name": "delegate", "arguments": None}])


def test_scripted_engine_run_counts_plan_and_briefs():
    script = [
        Reply(tool_calls=[call("write_todos", items=["a", "b"])]),
        Reply(
            tool_calls=[
                call("delegate", 1, role="explorateur", brief=EXPLORE),
                call("delegate", 2, role="relecteur", brief=REVIEW),
            ]
        ),
        Reply(text="voilà"),
    ]
    run = bench.play_run(bench.ScriptedBackend(script), "sys", "demande")
    assert run["planned"] is True
    assert run["distinct"] is True
    assert [c["name"] for c in run["calls"]] == ["write_todos", "delegate", "delegate"]
    assert run["error"] is None


def test_scripted_engine_acting_first_is_not_planned():
    script = [
        Reply(tool_calls=[call("search_docs", query="x")]),
        Reply(tool_calls=[call("write_todos", items=["a"])]),
    ]
    run = bench.play_run(bench.ScriptedBackend(script), "sys", "demande")
    assert run["planned"] is False
    assert run["distinct"] is False


def test_run_stops_after_max_turns_and_records_errors():
    endless = bench.ScriptedBackend(
        [Reply(tool_calls=[call("search_docs", query="x")]) for _ in range(20)]
    )
    run = bench.play_run(endless, "s", "p")
    assert len(run["calls"]) == bench.MAX_TURNS

    class Broken:
        def step(self, messages, tools):
            raise TimeoutError("trop long")

    run = bench.play_run(Broken(), "s", "p")
    assert run["error"] == "TimeoutError: trop long"
    assert run["planned"] is False


def _runs(planned: list[bool], distinct: list[bool]):
    return [
        {"planned": p, "distinct": d, "seconds": 2.0 + i, "error": None}
        for i, (p, d) in enumerate(zip(planned, distinct, strict=True))
    ]


def test_summary_verdicts_on_constructed_json():
    good = bench.summarize(
        {"model": "m", "runs": _runs([True] * 15, [True] * 10 + [False] * 5), "cost_usd": 0.12345}
    )
    assert good["planned_rate"] == 1.0
    assert good["distinct_rate"] == pytest.approx(0.667, abs=0.001)
    assert good["verdict"] == bench.VERDICT_USABLE
    assert good["median_seconds"] == 9.0
    assert good["cost_usd"] == 0.1235

    no_plan = bench.summarize({"model": "m", "runs": _runs([True] * 11 + [False] * 4, [True] * 15)})
    assert no_plan["planned_rate"] == pytest.approx(0.733, abs=0.001)
    assert no_plan["planning_verdict"] == bench.VERDICT_CLOUD_FIRST
    assert no_plan["briefs_verdict"] == bench.VERDICT_USABLE
    assert no_plan["verdict"] == bench.VERDICT_CLOUD_FIRST

    # exact thresholds are inclusive: 12/15 = 0.8 and 9/15 = 0.6
    edge = bench.summarize(
        {"model": "m", "runs": _runs([True] * 12 + [False] * 3, [True] * 9 + [False] * 6)}
    )
    assert edge["verdict"] == bench.VERDICT_USABLE

    assert bench.summarize({"model": "m", "runs": []})["verdict"] == bench.VERDICT_NOT_MEASURED


def test_report_lists_skipped_tiers_without_measure():
    data = {
        "date": "2026-12-20",
        "tiers": [
            {"model": "Qwen3.5-2B (local)", "skipped": "à rejouer par Anaël sur le PC cible"},
            {"model": "claude-haiku-5-5", "skipped": bench.NO_KEY},
        ],
    }
    text = bench.render_report(data)
    assert (
        "| Qwen3.5-2B (local) | 0 | — | — | — | — | à rejouer par Anaël sur le PC cible |" in text
    )
    assert "non mesuré : pas de clé" in text


def test_cloud_tier_without_flag_makes_no_call_and_no_key_read(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-must-not-be-used")
    read: list[str] = []

    class Watched(dict):
        def get(self, k, default=None):
            read.append(k)
            return super().get(k, default)

        def __getitem__(self, k):
            read.append(k)
            return super().__getitem__(k)

    monkeypatch.setattr(bench.os, "environ", Watched(bench.os.environ))

    def boom(*a, **k):
        raise AssertionError("network attempted")

    monkeypatch.setattr(httpx.Client, "send", boom)
    out = tmp_path / "runs.json"
    assert bench.main(["run", "--out", str(out)]) == 0
    assert "ANTHROPIC_API_KEY" not in read
    tiers = json.loads(out.read_text(encoding="utf-8"))["tiers"]
    assert [t["skipped"] for t in tiers] == ["à rejouer par Anaël sur le PC cible", bench.NO_KEY]


def test_local_backend_parses_tool_calls_with_mock_transport():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        message = {
            "content": "",
            "tool_calls": [
                {"id": "x1", "function": {"name": "write_todos", "arguments": '{"items": ["a"]}'}},
                {"id": "x2", "function": {"name": "delegate", "arguments": "pas du json"}},
            ],
        }
        return httpx.Response(
            200,
            json={
                "choices": [{"message": message}],
                "usage": {"prompt_tokens": 7, "completion_tokens": 3},
            },
        )

    backend = bench.OpenAICompatBackend(
        "http://127.0.0.1:1/v1/", "m", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    reply = backend.step(
        [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}], bench.TOOLS
    )
    assert [c["name"] for c in reply.tool_calls] == ["write_todos", "delegate"]
    assert reply.tool_calls[0]["arguments"] == {"items": ["a"]}
    assert reply.tool_calls[1]["arguments"] == {}
    assert (reply.input_tokens, reply.output_tokens) == (7, 3)
    assert seen["body"]["tools"][0]["function"]["name"] == "write_todos"


def test_cloud_backend_cost_journal_and_cap(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-api-key"] == "k"
        content = [
            {"type": "tool_use", "id": "t1", "name": "write_todos", "input": {"items": ["a"]}}
        ]
        return httpx.Response(
            200,
            json={"content": content, "usage": {"input_tokens": 10_000_000, "output_tokens": 0}},
        )

    journal = tmp_path / "j.jsonl"
    backend = bench.AnthropicBackend(
        "k", "m", journal, cap_usd=1.5, client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
    first = backend.step(msgs, bench.TOOLS)
    assert first.tool_calls == [{"id": "t1", "name": "write_todos", "arguments": {"items": ["a"]}}]
    assert backend.spent == pytest.approx(1.0)
    backend.step(msgs, bench.TOOLS)  # 2.0 spent, above the 1.5 cap
    with pytest.raises(bench.CapReached):
        backend.step(msgs, bench.TOOLS)
    lines = [json.loads(x) for x in journal.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2
    assert lines[1]["total_usd"] == pytest.approx(2.0)


def test_prompts_file_has_five_prompts_with_unique_ids():
    data = bench._load_prompts()
    ids = [p["id"] for p in data["prompts"]]
    assert len(ids) == 5 and len(set(ids)) == 5
    assert all(p["text"].strip() for p in data["prompts"])
    assert bench.RUNS_PER_PROMPT * len(ids) == 15


def test_briefs_overlap_threshold_is_exclusive():
    # 7 shared words out of 10 distinct: Jaccard exactly 0.7, so a near copy
    a = "alpha bravo charlie delta echo foxtrot golf hotel"
    b = "alpha bravo charlie delta echo foxtrot golf india juliet"
    calls = [
        call("delegate", role="explorateur", brief=a),
        call("delegate", role="relecteur", brief=b),
    ]
    assert not bench.briefs_distinct(calls)
    calls[1]["arguments"]["brief"] = b + " kilo"  # 7/11 < 0.7
    assert bench.briefs_distinct(calls)


def test_errored_runs_are_counted_apart_not_in_the_rates():
    runs = _runs([True] * 12, [True] * 12)
    runs += [{"planned": False, "distinct": False, "seconds": 0.1, "error": "HTTPError"}] * 3
    s = bench.summarize({"model": "m", "runs": runs})
    assert (s["runs"], s["errors"]) == (12, 3)
    assert s["planned_rate"] == 1.0 and s["verdict"] == bench.VERDICT_USABLE
    all_errors = bench.summarize({"model": "m", "runs": runs[12:]})
    assert all_errors["verdict"] == bench.VERDICT_NOT_MEASURED
    text = bench.render_report({"tiers": [{"model": "m", "runs": runs[12:]}]})
    assert "| m | 0 (+3 en erreur) | — |" in text


def _cloud_reply(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "content": [{"type": "text", "text": "fini"}],
            "usage": {"input_tokens": 1_000_000, "output_tokens": 0},  # 0.10 USD a call
        },
    )


def test_cloud_cap_is_cumulative_and_keeps_paid_runs(tmp_path):
    journal = tmp_path / "j.jsonl"
    journal.write_text(json.dumps({"cost_usd": 0.25}) + "\nnot json\n", encoding="utf-8")
    client = httpx.Client(transport=httpx.MockTransport(_cloud_reply))
    backend = bench.AnthropicBackend("k", "m", journal, cap_usd=0.5, client=client)
    assert backend.spent == pytest.approx(0.25)  # read back from an earlier invocation
    prompts = {"system": "s", "prompts": [{"id": "a", "text": "t"}, {"id": "b", "text": "t"}]}
    entry = bench.measure_model(backend, "m", prompts, runs=3)
    # 0.25 + 3 x 0.10 = 0.55 >= 0.5: the fourth run is refused, the three paid runs stay
    assert len(entry["runs"]) == 3
    assert entry["stopped"].startswith("arrêté : plafond")
    again = bench.AnthropicBackend("k", "m", journal, cap_usd=0.5, client=client)
    assert again.spent == pytest.approx(0.55)


def test_run_merges_runs_file_and_cap_at_start_keeps_earlier_cloud_tier(tmp_path, monkeypatch):
    def local(self, request):
        assert "11434" in str(request.url), "only the local server may be called"
        body = {"choices": [{"message": {"content": "fini"}}], "usage": {}}
        return httpx.Response(200, json=body, request=request)

    monkeypatch.setattr(httpx.Client, "send", local)
    out = tmp_path / "runs.json"
    earlier_cloud = {"model": "claude-haiku-5-5", "runs": _runs([True], [True]), "cost_usd": 1.9}
    out.write_text(json.dumps({"date": "2026-12-19", "tiers": [earlier_cloud]}), encoding="utf-8")
    args = ["run", "--out", str(out), "--runs", "1"]
    local_args = ["--local-url", "http://127.0.0.1:11434/v1", "--local-model", "qwen3.5:2b"]
    assert bench.main(args + local_args) == 0
    tiers = {t["model"]: t for t in json.loads(out.read_text(encoding="utf-8"))["tiers"]}
    assert set(tiers) == {"claude-haiku-5-5", "qwen3.5:2b"}  # no key: the cloud tier stays
    assert len(tiers["qwen3.5:2b"]["runs"]) == 5
    assert tiers["claude-haiku-5-5"]["cost_usd"] == 1.9

    # cloud call with the cap already spent: no request, the earlier cloud tier is kept,
    # the measured local tier is not replaced by the placeholder
    journal = tmp_path / "j.jsonl"
    journal.write_text(json.dumps({"cost_usd": 2.0}) + "\n", encoding="utf-8")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    assert bench.main(args + ["--cloud", "--journal", str(journal)]) == 0
    tiers = {t["model"]: t for t in json.loads(out.read_text(encoding="utf-8"))["tiers"]}
    assert set(tiers) == {"claude-haiku-5-5", "qwen3.5:2b"}
    assert tiers["claude-haiku-5-5"]["cost_usd"] == 1.9
    assert len(tiers["qwen3.5:2b"]["runs"]) == 5


def test_cloud_price_equals_the_catalog_price_of_haiku():
    import tomllib

    toml = Path(__file__).resolve().parent.parent / "harness-lab.toml"
    models = tomllib.loads(toml.read_text(encoding="utf-8"))["cloud"]["models"]
    pricing = next(m for m in models if m["model"] == bench.CLOUD_MODEL)["pricing"]
    catalog = (pricing["input_usd_per_mtok"], pricing["output_usd_per_mtok"])
    assert bench.CLOUD_PRICE_PER_MTOK == catalog == (0.10, 0.50)
    assert bench.CLOUD_CAP_USD == 2.0
