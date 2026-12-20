# ruff: noqa: E501
"""Logic of the N0 trial (`tools/bench/v2n0_served_chat_trial.py`) on a fake httpx transport.

No server, no model, no network: the only double is the in-process `httpx.MockTransport`.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

import httpx
import pytest

_PATH = Path(__file__).resolve().parents[1] / "tools" / "bench" / "v2n0_served_chat_trial.py"


@pytest.fixture(scope="module")
def bench():
    spec = importlib.util.spec_from_file_location("v2n0_trial", _PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["v2n0_trial"] = module
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop("v2n0_trial", None)


def _client(bench, **kw):
    return httpx.Client(transport=bench.fake_server(**kw), base_url="http://fake")


def test_parse_sse_folds_reasoning_tool_call_and_usage(bench):
    lines = [
        'data: {"choices":[{"delta":{"reasoning_content":"r"}}]}',
        'data: {"choices":[{"delta":{"content":"a"}}]}',
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"name":"get_weather","arguments":"{\\"c"}}]}}]}',
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"\\"}"}}]}}]}',
        "not data",
        "data: {broken",
        'data: {"usage":{"prompt_tokens":3,"completion_tokens":4}}',
        "data: [DONE]",
        'data: {"choices":[{"delta":{"content":"ignored"}}]}',
    ]
    out = bench.parse_sse(lines)
    assert out["content"] == "a"
    assert out["reasoning"] == "r"
    assert out["tool_calls"] == [{"name": "get_weather", "arguments": '{"c"}'}]
    assert out["usage"] == {"prompt_tokens": 3, "completion_tokens": 4}


def test_throughput_bounds(bench):
    assert bench.throughput(10, 2.0) == 5.0
    assert bench.throughput(0, 2.0) is None
    assert bench.throughput(None, 2.0) is None
    assert bench.throughput(10, 0) is None


def test_chat_turn_reports_tool_call_reasoning_and_tokens(bench):
    with _client(bench) as c:
        turn = bench.chat_turn(
            c, "m", [{"role": "user", "content": "x"}], tools=[bench.WEATHER_TOOL]
        )
    assert turn["tool_call"] is True
    assert turn["tool_call_structured"] is True
    assert turn["reasoning_separated"] is True
    assert (turn["server_prompt_tokens"], turn["server_completion_tokens"]) == (20, 10)
    assert turn["tokens_per_s"] > 0


def test_raw_turn_recognises_tool_call_in_text(bench):
    with _client(bench) as c:
        turn = bench.raw_turn(c, "prompt")
    assert turn["tool_call"] is True
    assert turn["reasoning_separated"] is False
    assert (turn["server_prompt_tokens"], turn["server_completion_tokens"]) == (18, 9)


def test_apply_template_shown_and_equal_to_chatml(bench):
    msgs = [{"role": "user", "content": "salut"}]
    with _client(bench) as c:
        tpl = bench.apply_template(c, msgs)
    assert tpl == {"status": "gabarit montré", "prompt": bench.chatml(msgs)}


def test_apply_template_missing_is_classified_not_an_error(bench):
    with _client(bench, apply_template_ok=False) as c:
        tpl = bench.apply_template(c, [{"role": "user", "content": "x"}])
        trial = bench.run_trial(c, "x", None)
    assert tpl == {"status": "gabarit non montré", "reason": "HTTP 404"}
    assert trial["apply_template"] == {"status": "gabarit non montré", "reason": "HTTP 404"}
    assert trial["errors"] == []


def test_apply_template_connection_failure_is_classified(bench):
    def boom(request):
        raise httpx.ConnectError("refused")

    with httpx.Client(transport=httpx.MockTransport(boom), base_url="http://fake") as c:
        tpl = bench.apply_template(c, [])
    assert tpl["status"] == "gabarit non montré"
    assert "ConnectError" in tpl["reason"]


def test_apply_template_reply_without_prompt(bench):
    transport = httpx.MockTransport(lambda r: httpx.Response(200, json={"x": 1}))
    with httpx.Client(transport=transport, base_url="http://fake") as c:
        assert bench.apply_template(c, [])["reason"] == "réponse sans champ prompt"


def test_run_trial_full_shape_and_rss_steps(bench):
    calls = []

    def rss(pid):
        calls.append(pid)
        return 100.0 + len(calls)

    with _client(bench) as c:
        trial = bench.run_trial(c, "fake", 42, rss_reader=rss)
    assert trial["models"] == ["fake-model"]
    assert set(trial["voies"]) == {"chat", "raw"}
    assert trial["apply_template"]["equals_chatml_render"] is True
    assert (
        trial["voies"]["chat"]["harness_prompt_tokens"]
        == trial["voies"]["raw"]["harness_prompt_tokens"]
    )
    assert trial["rss_mb_after_requests"] == {"1": 101.0, "20": 102.0, "40": 103.0}
    assert calls == [42, 42, 42]
    assert trial["errors"] == []


def test_run_trial_server_down_records_errors_without_raising(bench):
    def boom(request):
        raise httpx.ConnectError("refused")

    with httpx.Client(transport=httpx.MockTransport(boom), base_url="http://fake") as c:
        trial = bench.run_trial(c, "down", None, rss_reader=lambda pid: None)
    assert trial["models"] == []
    assert trial["voies"] == {}
    assert any(e.startswith("/v1/models") for e in trial["errors"])
    assert trial["apply_template"]["status"] == "gabarit non montré"


def test_read_rss_unreadable_is_none(bench):
    assert bench.read_rss_mb(None) is None
    assert bench.read_rss_mb(2**22 + 12345) is None  # no such process


def test_compare_answers_three_verdicts(bench):
    rows = bench.compare_answers(["391", "Canberra", "ouvrir"], [" 391 ", "Canberra.", "xyz"])
    assert [r["verdict"] for r in rows] == ["identique", "proche", "différente"]


def _kv(answers, rss, tps):
    return {"answers": answers, "rss_mb": rss, "tokens_per_s": tps}


def test_kv_verdict_yes_when_same_answers_less_memory_same_speed(bench):
    a = list(bench.KV_QUESTIONS)
    v = bench.kv_verdict(_kv(a, 3000.0, 10.0), _kv(a, 2800.0, 9.5))
    assert v["q8_0_default"] == "oui"
    assert v["rss_saved_mb"] == 200.0
    assert v["quality_same"] is True


def test_kv_verdict_no_when_answer_differs_or_slow_or_no_saving(bench):
    a = ["aaaa"] * 5
    assert (
        bench.kv_verdict(_kv(a, 3000, 10), _kv(["aaaa"] * 4 + ["zzzz"], 2800, 10))["q8_0_default"]
        == "non"
    )
    assert bench.kv_verdict(_kv(a, 3000, 10), _kv(a, 2800, 7.9))["q8_0_default"] == "non"
    assert bench.kv_verdict(_kv(a, 3000, 10), _kv(a, 3000, 10))["q8_0_default"] == "non"


def test_kv_verdict_undetermined_without_rss(bench):
    a = ["aaaa"] * 5
    assert bench.kv_verdict(_kv(a, None, 10), _kv(a, 2800, 10))["q8_0_default"].startswith(
        "indéterminé"
    )


def test_run_kv_asks_the_five_questions(bench):
    with _client(bench) as c:
        res = bench.run_kv(c, "lbl", 1, rss_reader=lambda pid: 55.5)
    assert len(res["answers"]) == 5
    assert res["answers"][0] == "R:" + bench.KV_QUESTIONS[0][:12]
    assert res["rss_mb"] == 55.5


def test_run_direct_without_llama_cpp_says_refuse(bench, monkeypatch):
    monkeypatch.setitem(sys.modules, "llama_cpp", None)  # makes `import llama_cpp` fail
    out = bench.run_direct("x.gguf", 4096, "f16", "f16", False)
    assert out["status"] == "refuse"
    assert out["message"].startswith("llama_cpp absent")


def test_run_direct_refusal_keeps_exact_message(bench, monkeypatch):
    class Llama:
        def __init__(self, **kw):
            raise ValueError("unknown model architecture: 'lfm3'")

    fake = types.SimpleNamespace(Llama=Llama, __version__="0.3.38")
    monkeypatch.setitem(sys.modules, "llama_cpp", fake)
    out = bench.run_direct("x.gguf", 4096, "f16", "f16", False)
    assert out["status"] == "refuse"
    assert out["message"] == "ValueError: unknown model architecture: 'lfm3'"
    assert out["llama_cpp_version"] == "0.3.38"


def test_run_direct_load_reports_speed_tool_call_and_kv_types(bench, monkeypatch):
    seen = {}

    class Llama:
        def __init__(self, **kw):
            seen.update(kw)

        def create_chat_completion(self, **kw):
            return {
                "choices": [
                    {
                        "message": {
                            "content": None,
                            "tool_calls": [{"function": {"name": "get_weather"}}],
                        }
                    }
                ],
                "usage": {"completion_tokens": 12},
            }

    fake = types.SimpleNamespace(
        Llama=Llama, __version__="0.3.38", GGML_TYPE_F16=1, GGML_TYPE_Q8_0=8
    )
    monkeypatch.setitem(sys.modules, "llama_cpp", fake)
    out = bench.run_direct("x.gguf", 16384, "q8_0", "q8_0", True)
    assert out["status"] == "charge"
    assert out["tool_call"] is True
    assert out["tokens_per_s"] > 0
    assert (seen["type_k"], seen["type_v"], seen["flash_attn"], seen["n_ctx"]) == (
        8,
        8,
        True,
        16384,
    )


def test_cli_dry_run_writes_results_and_plan_prints(bench, tmp_path, capsys):
    assert bench.main(["trial", "--dry-run", "--label", "dry", "--out", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "trial-dry.json").read_text(encoding="utf-8"))
    assert data["voies"]["chat"]["tool_call"] is True
    assert bench.main(["kv-run", "--dry-run", "--label", "k", "--out", str(tmp_path)]) == 0
    assert len(json.loads((tmp_path / "kv-run-k.json").read_text(encoding="utf-8"))["answers"]) == 5
    capsys.readouterr()
    assert bench.main(["plan"]) == 0
    assert "--cache-type-k q8_0" in capsys.readouterr().out


def test_cli_kv_compare_prints_verdict(bench, tmp_path, capsys):
    a = {"answers": list(bench.KV_QUESTIONS), "rss_mb": 900.0, "tokens_per_s": 10.0}
    b = {**a, "rss_mb": 800.0}
    (tmp_path / "a.json").write_text(json.dumps(a), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps(b), encoding="utf-8")
    assert bench.main(["kv-compare", str(tmp_path / "a.json"), str(tmp_path / "b.json")]) == 0
    assert json.loads(capsys.readouterr().out)["q8_0_default"] == "oui"


def test_mention_of_the_tool_is_not_a_call(bench):
    assert bench.tool_call_in_text("Je vais utiliser get_weather pour Lyon.") is False
    assert bench.tool_call_in_text('<tool_call>\n{"name": "get_weather", "arguments": {}}') is True
    assert bench.tool_call_in_text("<tool_call>\n<function=get_weather>\n<parameter=city>") is True
    assert bench.tool_call_recognised("get_weather ?", []) is False


def test_chat_voie_counts_only_the_parsed_call(bench):
    def handler(request):
        sse = (
            'data: {"choices":[{"delta":{"content":"Appelons get_weather."}}]}\n\ndata: [DONE]\n\n'
        )
        return httpx.Response(200, content=sse.encode())

    with httpx.Client(transport=httpx.MockTransport(handler), base_url="http://fake") as c:
        turn = bench.chat_turn(
            c, "m", [{"role": "user", "content": "x"}], tools=[bench.WEATHER_TOOL]
        )
    assert (turn["tool_call"], turn["tool_call_in_text"]) == (False, False)


def test_chat_refusal_keeps_the_server_reason(bench):
    def handler(request):
        if request.url.path == "/v1/chat/completions" and json.loads(request.content).get("tools"):
            return httpx.Response(
                500, json={"error": {"message": "tools param requires --jinja flag"}}
            )
        return bench.fake_server().handler(request)

    with httpx.Client(transport=httpx.MockTransport(handler), base_url="http://fake") as c:
        trial = bench.run_trial(c, "x", None, rss_reader=lambda pid: None)
    assert any("--jinja" in e for e in trial["errors"] if e.startswith("chat:"))


def test_raw_voie_announces_the_tool(bench):
    seen = {}

    def handler(request):
        if request.url.path == "/completion":
            seen["prompt"] = json.loads(request.content)["prompt"]
        return bench.fake_server(apply_template_ok=False).handler(request)

    with httpx.Client(transport=httpx.MockTransport(handler), base_url="http://fake") as c:
        trial = bench.run_trial(c, "x", None, rss_reader=lambda pid: None)
    assert '"get_weather"' in seen["prompt"]
    assert trial["voies"]["raw"]["prompt_source"] == "ChatML avec outil"


def test_rss_steps_stop_at_the_first_failure(bench):
    count = {"n": 0}

    def handler(request):
        body = json.loads(request.content) if request.content else {}
        if request.url.path == "/v1/chat/completions" and not body.get("tools"):
            count["n"] += 1
            if count["n"] > 5:
                return httpx.Response(503)
        return bench.fake_server().handler(request)

    with httpx.Client(transport=httpx.MockTransport(handler), base_url="http://fake") as c:
        trial = bench.run_trial(c, "x", 1, rss_reader=lambda pid: 10.0)
    assert trial["rss_mb_after_requests"] == {"1": 10.0}
    assert trial["rss_requests_sent"] == 5
    assert len([e for e in trial["errors"] if e.startswith("rss loop")]) == 1


def test_non_json_models_and_kv_failure_do_not_crash(bench):
    def handler(request):
        if request.url.path == "/v1/models":
            return httpx.Response(200, content=b"<html>")
        return httpx.Response(500)

    with httpx.Client(transport=httpx.MockTransport(handler), base_url="http://fake") as c:
        res = bench.run_kv(c, "lbl", None, rss_reader=lambda pid: None)
    assert res["answers"] == [] and len(res["errors"]) == 2
    full = {"answers": list(bench.KV_QUESTIONS), "rss_mb": 900.0, "tokens_per_s": 10.0}
    assert bench.kv_verdict(full, {**res, "rss_mb": 800.0})["q8_0_default"].startswith(
        "indéterminé"
    )


def test_run_direct_native_library_failure_says_refuse(bench, monkeypatch):
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *a, **kw):
        if name == "llama_cpp":
            raise RuntimeError("Failed to load shared library 'llama.dll'")
        return real_import(name, *a, **kw)

    monkeypatch.delitem(sys.modules, "llama_cpp", raising=False)
    monkeypatch.setattr(builtins, "__import__", fake_import)
    out = bench.run_direct("x.gguf", 4096, "f16", "f16", False)
    assert out["status"] == "refuse"
    assert "RuntimeError: Failed to load shared library" in out["message"]


def test_direct_files_do_not_overwrite_each_other(bench, tmp_path, monkeypatch, capsys):
    class Llama:
        def __init__(self, **kw):
            pass

        def create_chat_completion(self, **kw):
            return {"choices": [{"message": {"content": "ok"}}], "usage": {"completion_tokens": 3}}

    monkeypatch.setitem(
        sys.modules, "llama_cpp", types.SimpleNamespace(Llama=Llama, __version__="0.3.38")
    )
    for model in ("lfm3.gguf", "qwen.gguf"):
        assert bench.main(["direct", "--model", model, "--out", str(tmp_path)]) == 0
    names = sorted(p.name for p in tmp_path.glob("direct-*.json"))
    assert names == ["direct-lfm3-0.3.38-f16-f16-4096.json", "direct-qwen-0.3.38-f16-f16-4096.json"]
    data = json.loads((tmp_path / names[0]).read_text(encoding="utf-8"))
    assert len(data["answers"]) == 5 and data["tokens_per_s"] > 0
