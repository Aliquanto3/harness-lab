"""I15: Anaël's trial of the Scaleway preset, against the real API (marker `cloud`).

Excluded by default (`addopts`), and skipped without `SCW_SECRET_KEY`. Run it with:

    $env:SCW_SECRET_KEY = "<clé>"; uv run pytest -m cloud -s -q tests/test_cloud_scaleway_live.py

For each declared Scaleway model: a streamed call with `usage`, then a call with one tool;
the result is printed (`-s`) and nothing is asserted about the model's wits, only about the
shape of what Scaleway answers. A model that fails the tool call leaves the preset.
"""

from __future__ import annotations

import json
import os

import httpx
import pytest

from harness_lab import config

pytestmark = pytest.mark.cloud

SCALEWAY_IDS = ("scaleway_mistral_small", "scaleway_gpt_oss", "scaleway_gemma", "scaleway_qwen")
TOOL = {
    "type": "function",
    "function": {
        "name": "get_datetime",
        "description": "Donne la date et l'heure courantes.",
        "parameters": {"type": "object", "properties": {}},
    },
}


@pytest.fixture
def key() -> str:
    value = os.environ.get("SCW_SECRET_KEY", "").strip()
    if not value:
        pytest.skip("SCW_SECRET_KEY n'est pas posée : essai Scaleway (I15) non joué")
    return value


def _post(entry: config.CloudModel, key: str, body: dict) -> httpx.Response:
    return httpx.post(
        f"{entry.base_url}/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={"model": entry.model, "max_tokens": 1536, **body},
        timeout=120,
    )


@pytest.mark.parametrize("model_id", SCALEWAY_IDS)
def test_scaleway_model_streams_with_usage_and_calls_a_tool(model_id: str, key: str):
    entry = config.load_config().cloud_model(model_id)
    report: dict = {"model": entry.model, "declared_tools": entry.tools}

    with httpx.stream(
        "POST",
        f"{entry.base_url}/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": entry.model,
            "max_tokens": 1536,
            "stream": True,
            "stream_options": {"include_usage": True},
            "messages": [{"role": "user", "content": "Réponds seulement : bonjour."}],
        },
        timeout=120,
    ) as response:
        assert response.status_code == 200, response.read()[:300]
        chunks = [
            json.loads(line[6:])
            for line in response.iter_lines()
            if line.startswith("data: ") and line != "data: [DONE]"
        ]
    usage = next((c["usage"] for c in reversed(chunks) if c.get("usage")), None)
    deltas = [d for c in chunks for ch in c.get("choices", []) for d in [ch.get("delta", {})]]
    text = "".join(d.get("content") or "" for d in deltas)
    report["stream"] = {
        "chunks": len(chunks),
        "usage": usage,
        "text": text[:80],
        "think_in_text": "<think>" in text,  # Qwen3: reasoning in content, not in a field
        "reasoning_fields": sorted({k for d in deltas for k in d if "reason" in k}),
    }

    answer = _post(
        entry,
        key,
        {
            "messages": [{"role": "user", "content": "Quelle heure est-il ? Utilise l'outil."}],
            "tools": [TOOL],
        },
    )
    first = answer.json()["choices"][0]["message"] if answer.status_code == 200 else {}
    calls = first.get("tool_calls")
    report["tool_call"] = {
        "status": answer.status_code,
        "called": [c["function"]["name"] for c in calls or []],
    }
    # Round trip: give the tool result back (no reasoning resent, like resend = false).
    if calls:
        question = {"role": "user", "content": "Quelle heure est-il ? Utilise l'outil."}
        assistant = {
            "role": "assistant",
            "content": first.get("content") or "",
            "tool_calls": calls,
        }
        result = {"role": "tool", "tool_call_id": calls[0]["id"], "content": "2026-12-20 10:00"}
        final = _post(entry, key, {"messages": [question, assistant, result], "tools": [TOOL]})
        final_text = (
            (final.json()["choices"][0]["message"].get("content") or "")
            if final.status_code == 200
            else final.text[:300]
        )
        report["tool_round_trip"] = {"status": final.status_code, "text": final_text[:80]}
    print("\nSCALEWAY I15 " + json.dumps(report, ensure_ascii=False))

    assert usage and usage.get("prompt_tokens") and usage.get("completion_tokens"), report
    if entry.tools:
        assert report["tool_call"]["called"] == ["get_datetime"], report
        round_trip = report["tool_round_trip"]
        assert round_trip["status"] == 200 and round_trip["text"].strip(), report
