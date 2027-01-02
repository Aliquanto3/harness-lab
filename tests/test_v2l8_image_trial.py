"""L8: the image trial builds each API's native body, prices, caps and journals its calls,
without any key or network (httpx MockTransport stands for the providers)."""

from __future__ import annotations

import importlib.util
import json
import struct
import sys
import zlib
from pathlib import Path

import httpx
import pytest

PATH = Path(__file__).resolve().parent.parent / "tools" / "bench" / "v2l8_image_trial.py"
spec = importlib.util.spec_from_file_location("v2l8_trial", PATH)
trial = importlib.util.module_from_spec(spec)
sys.modules["v2l8_trial"] = trial
spec.loader.exec_module(trial)

KEYS = ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "MISTRAL_API_KEY", "OPENAI_API_KEY")


def _png(path: Path, width: int = 800, height: int = 600) -> Path:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    raw = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IEND", b"")
    path.write_bytes(raw)
    return path


def _reply(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    if url.endswith("/count_tokens"):
        return httpx.Response(200, json={"input_tokens": 650})
    if url.endswith("/messages"):
        return httpx.Response(
            200,
            json={
                "model": "claude-haiku-5-5",
                "content": [{"type": "text", "text": "Un schéma."}],
                "usage": {"input_tokens": 1_000_000, "output_tokens": 0},
            },
        )
    if url.endswith("/responses"):
        return httpx.Response(
            200,
            json={
                "model": "gpt-6-luna",
                "output": [
                    {"type": "message", "content": [{"type": "output_text", "text": "Un ticket."}]}
                ],
                "usage": {"input_tokens": 1_000_000, "output_tokens": 1_000_000},
            },
        )
    return httpx.Response(
        200,
        json={
            "model": "m",
            "choices": [{"message": {"content": "Une image."}}],
            "usage": {"prompt_tokens": 1_000_000, "completion_tokens": 0},
        },
    )


@pytest.fixture
def keys(monkeypatch):
    for name in KEYS:
        monkeypatch.setenv(name, f"secret-{name}")


def _lines(journal: Path) -> list[dict]:
    return [json.loads(x) for x in journal.read_text(encoding="utf-8").splitlines()]


def test_without_spend_no_key_is_read_and_nothing_is_sent(tmp_path, monkeypatch):
    read: list[str] = []

    class Watched(dict):
        def get(self, k, default=None):
            read.append(k)
            return super().get(k, default)

        def __getitem__(self, k):
            read.append(k)
            return super().__getitem__(k)

    monkeypatch.setattr(trial.os, "environ", Watched(trial.os.environ))

    def boom(*a, **k):
        raise AssertionError("network attempted")

    monkeypatch.setattr(httpx.Client, "send", boom)
    journal = tmp_path / "j.jsonl"
    image = _png(tmp_path / "demo.png")
    assert trial.main(["--image", str(image), "--journal", str(journal)]) == 0
    assert not [k for k in read if k.endswith("_KEY")]
    assert not journal.exists()


def test_native_image_forms_of_the_three_apis(tmp_path):
    png = _png(tmp_path / "d.png").read_bytes()
    url, body = trial.build_request(trial.load_entry("claude_haiku"), "turn", png)
    assert url == "https://api.anthropic.com/v1/messages"
    block = body["messages"][0]["content"][0]
    assert block["type"] == "image" and block["source"]["media_type"] == "image/png"
    url, body = trial.build_request(trial.load_entry("claude_haiku"), "count", png)
    assert url.endswith("/messages/count_tokens") and "max_tokens" not in body
    url, body = trial.build_request(trial.load_entry("openai_luna"), "turn", png)
    assert url == "https://api.openai.com/v1/responses" and body["store"] is False
    assert body["input"][0]["content"][1]["image_url"].startswith("data:image/png;base64,iVBOR")
    url, body = trial.build_request(trial.load_entry("gemma"), "turn", png)
    assert url == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert body["model"] == "gemma-4-26b-a4b-it"
    assert body["messages"][0]["content"][1]["image_url"]["url"].startswith("data:image/png")


def test_spend_prices_from_the_toml_and_journals_every_call(tmp_path, keys):
    journal = tmp_path / "j.jsonl"
    image = _png(tmp_path / "demo.png")
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        return _reply(request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert trial.main(["--image", str(image), "--journal", str(journal), "--spend"], client) == 0
    assert len(seen) == 6
    assert seen[0].headers["x-api-key"] == "secret-ANTHROPIC_API_KEY"
    assert seen[2].headers["authorization"] == "Bearer secret-GEMINI_API_KEY"
    raw = journal.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"secret-" not in raw
    lines = {x["check"]: x for x in _lines(journal)}
    # harness-lab.toml: Haiku 0.10 $/M in; Gemma free; Gemini 0.30; Mistral 0.15; Luna 0.10 + 0.50.
    assert lines["anthropic_count"]["cost_usd"] == 0.0
    assert lines["anthropic_count"]["input_tokens"] == 650
    assert lines["anthropic_turn"]["cost_usd"] == pytest.approx(0.10)
    assert lines["gemma"]["cost_usd"] == 0.0
    assert lines["gemini"]["cost_usd"] == pytest.approx(0.30)
    assert lines["mistral"]["cost_usd"] == pytest.approx(0.15)
    assert lines["openai"]["cost_usd"] == pytest.approx(0.60)
    assert lines["openai"]["answer"] == "Un ticket."
    assert lines["openai"]["image_px"] == "800x600"


def test_http_error_is_journalled_apart_at_zero_cost_and_the_next_check_runs(tmp_path, keys):
    journal = tmp_path / "j.jsonl"
    image = _png(tmp_path / "demo.png")

    def handler(request):
        if "mistral" in str(request.url):
            return httpx.Response(422, json={"message": "image_url invalide"})
        return _reply(request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    args = ["--image", str(image), "--journal", str(journal), "--spend"]
    assert trial.main([*args, "--check", "mistral", "--check", "openai"], client) == 0
    first, second = _lines(journal)
    assert first["error"] == 422 and first["cost_usd"] == 0.0 and "invalide" in first["detail"]
    assert "input_tokens" not in first
    assert second["check"] == "openai" and second["cost_usd"] == pytest.approx(0.60)


def test_cap_is_cumulative_across_invocations_and_journals(tmp_path, keys, capsys):
    journal = tmp_path / "j.jsonl"
    other = tmp_path / "p0.jsonl"
    journal.write_text(json.dumps({"cost_usd": 1.2}) + "\n", encoding="utf-8")
    other.write_text("\ufeff" + json.dumps({"cost_usd": 0.799}) + "\nnot json\n", encoding="utf-8")
    image = _png(tmp_path / "demo.png")
    sent: list[str] = []

    def handler(request):
        sent.append(str(request.url))
        return _reply(request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    args = ["--image", str(image), "--journal", str(journal), "--also-count", str(other), "--spend"]
    assert trial.main([*args, "--check", "anthropic_count", "--check", "gemini"], client) == 0
    # 1.999 $ spent: the free count goes, Gemini's worst case (about 0.002 $) would cross 2 $.
    assert sent == ["https://api.anthropic.com/v1/messages/count_tokens"]
    assert "gemini : non envoyé, plafond" in capsys.readouterr().out
    assert len(_lines(journal)) == 2


def test_missing_key_sends_nothing(tmp_path, monkeypatch):
    for name in KEYS:
        monkeypatch.delenv(name, raising=False)
    journal = tmp_path / "j.jsonl"
    image = _png(tmp_path / "demo.png")

    def boom(request):
        raise AssertionError("network attempted")

    client = httpx.Client(transport=httpx.MockTransport(boom))
    assert trial.main(["--image", str(image), "--journal", str(journal), "--spend"], client) == 0
    assert not journal.exists()


def test_only_a_png_is_accepted(tmp_path):
    jpeg = tmp_path / "x.jpg"
    jpeg.write_bytes(b"\xff\xd8\xff\xe0" + b"\0" * 40)
    assert trial.main(["--image", str(jpeg), "--spend"]) == 2
