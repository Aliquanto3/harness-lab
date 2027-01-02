"""Pure logic of the J13 bench (`tools/bench/compression_variants.py`): no model, no network."""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

_PATH = Path(__file__).resolve().parents[1] / "tools" / "bench" / "compression_variants.py"


@pytest.fixture(scope="module")
def bench():
    spec = importlib.util.spec_from_file_location("compression_variants_bench", _PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_ten_texts_five_and_five_with_facts_present_in_the_original(bench):
    texts = bench.load_texts()
    assert [t["kind"] for t in texts].count("tool") == 5
    assert [t["kind"] for t in texts].count("rag") == 5
    assert len({t["id"] for t in texts}) == 10
    for t in texts:
        found, expected = bench.facts_kept(t["text"], t["key_facts"])
        assert found == expected >= 2, t["id"]
    assert any(len(t["text"]) >= bench.SPEC_CHARS for t in texts)


def test_facts_kept_is_normalised_and_counts_partial(bench):
    assert bench.facts_kept("Le  DISQUE\nplein", ["disque plein", "autre"]) == (1, 2)


def test_log_softmax_matches_hand_computation(bench):
    assert bench.log_softmax_at([0.0, 0.0], 0) == pytest.approx(math.log(0.5))
    assert bench.log_softmax_at([1000.0, 0.0], 0) == pytest.approx(0.0)


def test_keep_mask_drops_the_most_predictable_and_keeps_inf(bench):
    sur = [math.inf, 0.1, 5.0, 0.2, 3.0, 0.3]
    mask = bench.keep_mask(sur, 0.5)
    assert mask == [True, False, True, False, True, False]
    assert bench.keep_mask([1.0, 1.0, 1.0, 1.0], 0.5) == [True, True, False, False]  # ties: earlier
    assert bench.keep_mask([2.0, 1.0], 0.0) == [True, False]  # at least one
    assert bench.keep_mask([], 0.5) == []


def test_windows_cover_every_token_in_order(bench):
    ids = list(range(450))
    parts = bench.windows(ids, 192)
    assert [len(p) for p in parts] == [192, 192, 66]
    assert sum(parts, []) == ids


def test_summarize_counts_errors_apart(bench):
    rows = [
        {"seconds": 2.0, "ratio": 0.5, "facts_found": 2, "facts_expected": 2},
        {"seconds": 4.0, "ratio": 0.3, "facts_found": 1, "facts_expected": 2},
        {"error": "boom"},
    ]
    s = bench.summarize(rows)
    assert s == {
        "n_ok": 2,
        "n_error": 1,
        "median_s": 3.0,
        "max_s": 4.0,
        "mean_ratio": 0.4,
        "facts": "3/4",
        "degenerate": [],
    }
    assert bench.summarize([{"error": "x"}])["facts"] is None


def test_a_degenerate_output_is_named_in_the_table(bench):
    rows = [
        {"id": "court", "seconds": 1.0, "ratio": 0.03, "facts_found": 1, "facts_expected": 2},
        {"id": "normal", "seconds": 1.0, "ratio": 0.5, "facts_found": 2, "facts_expected": 2},
    ]
    assert bench.summarize(rows)["degenerate"] == ["court"]
    table = bench.render_table([{"variant": "abstractive", "label": "q", "rows": rows}])
    assert "| court |" in table


def test_result_path_never_overwrites(bench, tmp_path):
    now = datetime(2026, 12, 20, 1, 2, 3, tzinfo=UTC)
    first = bench.result_path(tmp_path, "surprisal", "Qwen 2B", now)
    assert first.name == "surprisal__Qwen-2B__20261220T010203Z.json"
    first.write_text("{}")
    second = bench.result_path(tmp_path, "surprisal", "Qwen 2B", now)
    assert second != first and not second.exists()


def test_report_survives_an_error_run_and_a_broken_file(bench, tmp_path, capsys):
    good = {
        "variant": "rules",
        "label": "h",
        "file_mb": None,
        "ram_added_mb": 50,
        "rows": [
            {
                "id": "a",
                "seconds": 1.0,
                "ratio": 0.9,
                "facts_found": 2,
                "facts_expected": 2,
                "chars": 2500,
            }
        ],
    }
    (tmp_path / "a.json").write_text(json.dumps(good))
    (tmp_path / "b.json").write_text(
        json.dumps({"variant": "surprisal", "label": "x", "error": "modèle introuvable"})
    )
    (tmp_path / "c.json").write_text("{not json")
    out = tmp_path / "rapport.md"
    args = type("A", (), {"out": tmp_path, "write": str(out)})()
    assert bench.run_report(args) == 0
    text = out.read_text(encoding="utf-8")
    assert "| rules | h |" in text
    assert "Exécution en erreur, hors tableau : surprisal x : modèle introuvable" in text
    assert "illisible, ignoré : c.json" in text
    assert "`rules` : sous 10 s (1.0 s)" in text
    assert "`abstractive` : non mesuré" in text


def test_spec_verdict_flags_a_slow_long_text(bench):
    res = [{"variant": "surprisal", "rows": [{"chars": 2100, "seconds": 12.0}]}]
    assert bench.spec_verdict(res, "surprisal").startswith("AU-DESSUS DE 10 s")


def test_probe_is_loopback_only_and_reads_prompt_logprobs(bench):
    assert bench.is_loopback("http://127.0.0.1:8080")
    assert bench.is_loopback("http://localhost:11434/v1")
    assert not bench.is_loopback("https://api.openai.com")
    assert not bench.is_loopback("http://127.0.0.1.evil.com")
    with pytest.raises(SystemExit):
        bench.probe_server("https://example.com", "m", "ollama")
    echo = {"choices": [{"logprobs": {"token_logprobs": [None] + [-1.0] * 15}}]}
    assert bench.has_prompt_probabilities(echo, 16)
    assert not bench.has_prompt_probabilities(
        {"choices": [{"logprobs": {"token_logprobs": [-1.0]}}]}, 16
    )
    assert not bench.has_prompt_probabilities({"choices": [{"text": "x"}]}, 16)


def test_commands_are_single_line_powershell(bench):
    lines = [x for x in bench.commands_text().splitlines() if not x.startswith("#")]
    assert lines and all("\\\n" not in x and not x.endswith("\\") for x in lines)


def test_child_output_is_decoded_as_utf8_whatever_the_code_page(bench):
    # The real child process (`texts` needs no model): "caractères" must not come back as
    # "caractÃ¨res", which the locale code page (cp1252) produced in the first results.
    proc = bench.run_child([sys.executable, "-I", str(_PATH), "texts"], timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert "14 caractères" in proc.stdout and "Ã" not in proc.stdout


def test_probe_reaches_a_loopback_server_and_ignores_proxies(bench, monkeypatch, tmp_path):
    import http.server
    import threading

    class Echo(http.server.BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps(
                {"choices": [{"logprobs": {"token_logprobs": [None] + [-1.0] * 30}}]}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Echo)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # A proxy that does not exist: honoured, it would make the call fail.
    for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    try:
        res = bench.probe_server(f"http://127.0.0.1:{server.server_port}", "m", "llama-server")
    finally:
        server.shutdown()
    assert "error" not in res, res
    assert res["prompt_probabilities"] is True
