"""V2 story L8 trial: does each declared cloud model read a demo image, and at what cost?

Outside the product. Six checks (`CHECKS`), one HTTP request each, with one PNG demo image
sent in base64 in the native form of the entry's API (anthropic_messages, openai_responses,
openai_chat). Model name, address, key variable and prices come from `harness-lab.toml`
(`[[cloud.models]]`, inheriting from `[[cloud.providers]]`), never from this file.

Without `--spend` the script only prints the plan: it reads no key and opens no connection.
With `--spend` (passed by Anaël only), each check reads its key from the environment variable
that `harness-lab.toml` names (`key_env`), never from a file, and never prints or writes it.
Spending is capped (decision 20 of `decisions-specs-2026-12-20.md`: 2 USD for the whole run)
across invocations: the journal, plus any `--also-count` journal of another bench, is read
back at start, and a check whose worst case would cross the cap is not sent. Every call,
answered or in error, is appended to the journal (JSON Lines, UTF-8 without BOM); an error
costs 0 and is written as such, and the next checks still run.

    uv run python tools/bench/v2l8_image_trial.py --image $env:TEMP\\demo.png
    uv run python tools/bench/v2l8_image_trial.py --image $env:TEMP\\demo.png --spend

The report is `_bmad-output/implementation-artifacts/essai-images-cloud.md`.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import struct
import sys
import tomllib
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "harness-lab.toml"
JOURNAL = ROOT / "_bmad-output" / "implementation-artifacts" / "essai-images-cloud-depenses.jsonl"
CAP_USD = 2.0  # decision 20
MAX_IMAGE_BYTES = 2_000_000  # a demo image, not a photo dump
MAX_OUTPUT_TOKENS = 200  # room for a reasoning model's hidden tokens, one sentence asked
WORST_INPUT_TOKENS = 5_000  # above every rule of the report for an image up to 1 540 px
QUESTION = "Que montre cette image ? Une phrase."
ANTHROPIC_VERSION = "2023-06-01"

# check id -> (`[[cloud.models]]` id, kind). "count" is Anthropic's token count (no answer).
CHECKS: dict[str, tuple[str, str]] = {
    "anthropic_count": ("claude_haiku", "count"),
    "anthropic_turn": ("claude_haiku", "turn"),
    "gemma": ("gemma", "turn"),
    "gemini": ("gemini", "turn"),
    "mistral": ("mistral", "turn"),
    "openai": ("openai_luna", "turn"),
}


class TrialError(Exception):
    """Bad input (image, config): nothing is sent."""


def load_entry(model_id: str, config: Path = CONFIG) -> dict[str, Any]:
    """The `[[cloud.models]]` entry, completed by the fields of its provider."""
    data = tomllib.loads(config.read_text(encoding="utf-8"))
    cloud = data.get("cloud", {})
    entry = next((m for m in cloud.get("models", []) if m.get("id") == model_id), None)
    if entry is None:
        raise TrialError(f"modèle {model_id!r} absent de {config.name}")
    provider = next(
        (p for p in cloud.get("providers", []) if p.get("id") == entry.get("provider_id")), {}
    )
    merged = {**provider, **entry}
    merged.setdefault("api", "openai_chat")
    return merged


def read_png(path: Path) -> tuple[bytes, int, int]:
    """The PNG bytes and their size in pixels; anything else is refused."""
    raw = path.read_bytes()
    if len(raw) > MAX_IMAGE_BYTES:
        raise TrialError(f"image trop lourde ({len(raw)} octets, {MAX_IMAGE_BYTES} au plus)")
    if raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
        raise TrialError("l'image doit être un PNG")
    width, height = struct.unpack(">II", raw[16:24])
    return raw, width, height


def build_request(entry: dict[str, Any], kind: str, png: bytes) -> tuple[str, dict[str, Any]]:
    """URL and JSON body, in the native form of the entry's API."""
    data = base64.b64encode(png).decode("ascii")
    base, model, api = entry["base_url"].rstrip("/"), entry["model"], entry["api"]
    if api == "anthropic_messages":
        content = [
            {
                "type": "image",
                "source": {"type": "base64", "media_type": "image/png", "data": data},
            },
            {"type": "text", "text": QUESTION},
        ]
        body: dict[str, Any] = {"model": model, "messages": [{"role": "user", "content": content}]}
        if kind == "count":
            return f"{base}/messages/count_tokens", body
        return f"{base}/messages", {**body, "max_tokens": MAX_OUTPUT_TOKENS}
    if api == "openai_responses":
        content = [
            {"type": "input_text", "text": QUESTION},
            {"type": "input_image", "detail": "high", "image_url": f"data:image/png;base64,{data}"},
        ]
        return f"{base}/responses", {
            "model": model,
            "store": False,
            "max_output_tokens": MAX_OUTPUT_TOKENS,
            "input": [{"role": "user", "content": content}],
        }
    content = [
        {"type": "text", "text": QUESTION},
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}},
    ]
    return f"{base}/chat/completions", {
        "model": model,
        "max_tokens": MAX_OUTPUT_TOKENS,
        "messages": [{"role": "user", "content": content}],
    }


def headers_for(entry: dict[str, Any], key: str) -> dict[str, str]:
    if entry["api"] == "anthropic_messages":
        return {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION}
    return {"Authorization": f"Bearer {key}"}


def usage_of(kind: str, payload: dict[str, Any]) -> tuple[int, int]:
    """(input, output) tokens of an answer, whatever the API's names."""
    if kind == "count":
        return int(payload.get("input_tokens", 0)), 0
    usage = payload.get("usage") or {}
    tin = usage.get("input_tokens", usage.get("prompt_tokens", 0))
    tout = usage.get("output_tokens", usage.get("completion_tokens", 0))
    return int(tin or 0), int(tout or 0)


def answer_of(payload: dict[str, Any]) -> str:
    if "choices" in payload:
        return str((payload["choices"][0].get("message") or {}).get("content") or "")
    if "output" in payload:
        parts = [
            c.get("text", "")
            for item in payload["output"]
            for c in item.get("content") or []
            if c.get("type") == "output_text"
        ]
        return "".join(parts)
    return "".join(b.get("text", "") for b in payload.get("content", []) if b.get("type") == "text")


def cost_usd(entry: dict[str, Any], kind: str, tin: int, tout: int) -> float:
    """Cost at the prices of `harness-lab.toml`; a free entry (no pricing) costs 0. The
    token count is free (Anthropic's page, to check)."""
    pricing = entry.get("pricing") or {}
    if kind == "count" or not pricing:
        return 0.0
    return (tin * pricing["input_usd_per_mtok"] + tout * pricing["output_usd_per_mtok"]) / 1e6


def worst_cost(entry: dict[str, Any], kind: str) -> float:
    return cost_usd(entry, kind, WORST_INPUT_TOKENS, MAX_OUTPUT_TOKENS)


def journal_spent(paths: list[Path]) -> float:
    """Sum of `cost_usd` in the journals (unreadable lines skipped, missing files count 0)."""
    total = 0.0
    for path in paths:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            try:
                total += float(json.loads(line).get("cost_usd", 0.0))
            except (ValueError, AttributeError, TypeError):
                continue
    return total


def append(journal: Path, record: dict[str, Any]) -> None:
    journal.parent.mkdir(parents=True, exist_ok=True)
    with journal.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_check(
    check: str,
    png: bytes,
    image_meta: dict[str, Any],
    journal: Path,
    spent: float,
    cap: float,
    client: Any,
    config: Path = CONFIG,
) -> tuple[str, float]:
    """Sends one check. Returns (line to print, cost). Nothing is sent without a key or when
    the worst case would cross the cap; an HTTP error is journalled with a cost of 0."""
    import httpx

    model_id, kind = CHECKS[check]
    entry = load_entry(model_id, config)
    if spent + worst_cost(entry, kind) > cap:
        return f"{check} : non envoyé, plafond de {cap} $ ({spent:.4f} $ déjà dépensés)", 0.0
    key = os.environ.get(entry.get("key_env", ""), "")
    if not key:
        return f"{check} : non envoyé, {entry.get('key_env')} n'est pas posée", 0.0
    url, body = build_request(entry, kind, png)
    record: dict[str, Any] = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "check": check,
        "entry": model_id,
        "model": entry["model"],
        "kind": kind,
        **image_meta,
    }
    try:
        response = client.post(url, json=body, headers=headers_for(entry, key))
        response.raise_for_status()
        payload = response.json()
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:300]
        append(
            journal,
            {**record, "error": exc.response.status_code, "detail": detail, "cost_usd": 0.0},
        )
        return f"{check} : erreur HTTP {exc.response.status_code} (journalisée, 0 $)", 0.0
    except (httpx.HTTPError, ValueError) as exc:
        append(journal, {**record, "error": type(exc).__name__, "cost_usd": 0.0})
        return f"{check} : erreur {type(exc).__name__} (journalisée, 0 $)", 0.0
    tin, tout = usage_of(kind, payload)
    cost = cost_usd(entry, kind, tin, tout)
    answer = "" if kind == "count" else answer_of(payload)
    append(
        journal,
        {
            **record,
            "model_answered": payload.get("model", entry["model"]),
            "input_tokens": tin,
            "output_tokens": tout,
            "cost_usd": cost,
            "total_usd": spent + cost,
            "answer": answer[:300],
        },
    )
    return f"{check} : {tin} tokens d'entrée, {tout} de sortie, {cost:.6f} $ — {answer[:120]}", cost


def main(argv: list[str] | None = None, client: Any = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):  # cp1252 Windows console: keep "—" and "€"
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--image", required=True, help="PNG de démonstration, 2 Mo au plus")
    parser.add_argument("--check", action="append", choices=list(CHECKS), help="répétable")
    parser.add_argument("--spend", action="store_true", help="envoie vraiment (payant)")
    parser.add_argument("--journal", default=str(JOURNAL))
    parser.add_argument("--also-count", action="append", default=[], help="autre journal du run")
    parser.add_argument("--cap", type=float, default=CAP_USD)
    args = parser.parse_args(argv)
    try:
        png, width, height = read_png(Path(args.image))
    except (OSError, TrialError) as exc:
        print(f"Image refusée : {exc}")
        return 2
    image_meta = {
        "image": Path(args.image).name,
        "image_sha256": hashlib.sha256(png).hexdigest(),
        "image_px": f"{width}x{height}",
    }
    checks = args.check or list(CHECKS)
    if not args.spend:
        print(f"Plan (aucun envoi sans --spend) : image {width} × {height} px, {len(png)} octets")
        for check in checks:
            entry = load_entry(CHECKS[check][0])
            print(f"- {check} : {entry['model']} ({entry['api']}), clé {entry.get('key_env')}")
        return 0
    journal = Path(args.journal)
    spent = journal_spent([journal, *map(Path, args.also_count)])
    print(f"Déjà dépensé : {spent:.4f} $ (plafond {args.cap} $)")
    if client is None:
        import httpx

        client = httpx.Client(timeout=60.0)
    for check in checks:
        line, cost = run_check(check, png, image_meta, journal, spent, args.cap, client)
        spent += cost
        print(line)
    print(f"Total : {spent:.4f} $, journal {journal}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
