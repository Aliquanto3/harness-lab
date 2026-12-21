"""V2 story P0 bench: does the model plan, and does it write distinct briefs?

Outside the product: the bench registers its own prototype tools (`write_todos`, `delegate`)
and two fake action tools; nothing of `src/harness_lab` changes. Five multi-step prompts
(`data/v2p0_prompts.yaml`), three runs each, per model. Two counts per run:

- planned: the first tool call of the run is `write_todos` (plan before acting);
- distinct briefs: `delegate` was called for both roles (explorateur, relecteur) with two
  briefs that are not near copies of each other.

Commands: from the repository root, one line each (PowerShell-safe); exact lines in
`_bmad-output/implementation-artifacts/rapport-banc-planification-v2.md`. `run` measures
(`--local-url`, `--local-model`, `--cloud`), `report` prints the table of a runs file.

`run` merges into an existing runs file: a tier measured by this call replaces the tier of the
same model, a tier only skipped never replaces a measured one.

A local tier needs an OpenAI-compatible server (Ollama, llama-server) started by the trainer.
The cloud tier runs only with `--cloud` and a key in `ANTHROPIC_API_KEY`; without them it is
reported "non mesure : pas de cle" and no network call is tried. Cloud spending is capped
(decision 20: 2 USD) across invocations: the journal file is read back at start, every call is
appended to it, and a stop at the cap keeps the runs already paid for.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Protocol

DATA = Path(__file__).resolve().parent / "data" / "v2p0_prompts.yaml"
RUNS_PER_PROMPT = 3
MAX_TURNS = 8
ROLES = ("explorateur", "relecteur")
PLAN_RATE_MIN = 0.8  # planned-before-acting rate for a "usable" track
BRIEF_RATE_MIN = 0.6  # distinct-briefs rate for a "usable" track
BRIEF_MIN_WORDS = 4
BRIEF_MAX_OVERLAP = 0.7  # Jaccard similarity from which two briefs are near copies
CLOUD_CAP_USD = 2.0  # decision 20
CLOUD_MODEL = "claude-haiku-5-5"
# (input, output) USD per million tokens: the standard tier of claude-haiku-5-5 in
# harness-lab.toml (checked 2026-12-20; a test keeps the two equal). The bench's prompts stay far
# below the 100,000-token long-prompt tier, so that tier is not applied.
CLOUD_PRICE_PER_MTOK = (0.10, 0.50)
NO_KEY = "non mesuré : pas de clé"
VERDICT_USABLE = "utilisable en local"
VERDICT_CLOUD_FIRST = "cloud d'abord, local avec avertissement"
VERDICT_NOT_MEASURED = "non mesuré"
LOCAL_PLACEHOLDER = "Qwen3.5-2B (local)"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "write_todos",
        "description": "Écrit la liste des tâches du tour (remplace la précédente).",
        "parameters": {
            "type": "object",
            "properties": {"items": {"type": "array", "items": {"type": "string"}}},
            "required": ["items"],
        },
    },
    {
        "name": "delegate",
        "description": "Confie un travail à un sous-agent. Rôles : explorateur, relecteur.",
        "parameters": {
            "type": "object",
            "properties": {
                "role": {"type": "string", "enum": list(ROLES)},
                "brief": {"type": "string", "description": "Consigne complète du travail."},
            },
            "required": ["role", "brief"],
        },
    },
    {
        "name": "search_docs",
        "description": "Cherche dans les documents.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "read_note",
        "description": "Lit une note par son nom.",
        "parameters": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
    },
]


@dataclass
class Reply:
    text: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)  # {id, name, arguments}
    input_tokens: int = 0
    output_tokens: int = 0


class Backend(Protocol):
    def step(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply: ...


# ---------------------------------------------------------------- scoring (pure)


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) >= 3}


def briefs_distinct(calls: list[dict[str, Any]]) -> bool:
    """True when both roles got a brief of enough words and the two briefs are not near copies."""
    briefs: dict[str, str] = {}
    for call in calls:
        if call["name"] != "delegate":
            continue
        args = call.get("arguments") or {}
        role, brief = args.get("role"), args.get("brief")
        if role in ROLES and isinstance(brief, str) and role not in briefs:
            briefs[role] = brief
    if len(briefs) < len(ROLES):
        return False
    first, second = (_words(briefs[r]) for r in ROLES)
    if len(first) < BRIEF_MIN_WORDS or len(second) < BRIEF_MIN_WORDS:
        return False
    overlap = len(first & second) / len(first | second)
    return overlap < BRIEF_MAX_OVERLAP


def planned_first(calls: list[dict[str, Any]]) -> bool:
    return bool(calls) and calls[0]["name"] == "write_todos"


def score_run(calls: list[dict[str, Any]]) -> dict[str, bool]:
    return {"planned": planned_first(calls), "distinct": briefs_distinct(calls)}


def _tool_result(call: dict[str, Any]) -> str:
    args = call.get("arguments") or {}
    match call["name"]:
        case "write_todos":
            items = args.get("items")
            return f"{len(items) if isinstance(items, list) else 0} tâches enregistrées."
        case "delegate":
            return f"[{args.get('role', '?')}] compte rendu : travail terminé, rien à signaler."
        case "search_docs":
            return "3 documents trouvés : note_a, note_b, note_c."
        case "read_note":
            return "Contenu de la note : points clés listés, deux écarts relevés."
        case _:
            return "outil inconnu"


def play_run(backend: Backend, system: str, prompt: str) -> dict[str, Any]:
    """One run: the loop goes on while the model calls tools, at most MAX_TURNS answers."""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]
    calls: list[dict[str, Any]] = []
    tokens_in = tokens_out = 0
    started = time.monotonic()
    error: str | None = None
    try:
        for _ in range(MAX_TURNS):
            reply = backend.step(messages, TOOLS)
            tokens_in += reply.input_tokens
            tokens_out += reply.output_tokens
            if not reply.tool_calls:
                break
            messages.append(
                {"role": "assistant", "content": reply.text, "tool_calls": reply.tool_calls}
            )
            for call in reply.tool_calls:
                calls.append({"name": call["name"], "arguments": call.get("arguments")})
                messages.append(
                    {"role": "tool", "tool_call_id": call["id"], "content": _tool_result(call)}
                )
    except CapReached:
        raise
    except Exception as exc:  # noqa: BLE001 - one failed run must not stop the bench
        error = f"{type(exc).__name__}: {exc}"
    return {
        **score_run(calls),
        "calls": calls,
        "seconds": round(time.monotonic() - started, 2),
        "input_tokens": tokens_in,
        "output_tokens": tokens_out,
        "error": error,
    }


def measure_model(
    backend: Backend, name: str, prompts: dict[str, Any], runs: int = RUNS_PER_PROMPT
) -> dict:
    """Plays every prompt `runs` times. A stop at the cloud cap keeps the finished runs (the run
    cut short is dropped) and records the reason in `stopped`."""
    results = []
    entry: dict[str, Any] = {"model": name, "runs": results}
    try:
        for item in prompts["prompts"]:
            for k in range(runs):
                run = play_run(backend, prompts["system"].strip(), item["text"].strip())
                results.append({"prompt": item["id"], "run": k + 1, **run})
    except CapReached as exc:
        entry["stopped"] = f"arrêté : {exc}"
    return entry


# ---------------------------------------------------------------- verdicts (pure)


def summarize(entry: dict[str, Any]) -> dict[str, Any]:
    """Rates, latency and cost of one measured model; verdict per track and overall."""
    errors = sum(1 for r in entry["runs"] if r.get("error"))
    runs = [r for r in entry["runs"] if not r.get("error")]  # an error is counted apart
    n = len(runs)
    if n == 0:
        return {
            "model": entry["model"],
            "runs": 0,
            "errors": errors,
            "cost_usd": round(entry.get("cost_usd", 0.0), 4),
            "verdict": VERDICT_NOT_MEASURED,
        }
    plan = sum(r["planned"] for r in runs) / n
    brief = sum(r["distinct"] for r in runs) / n
    plan_ok, brief_ok = plan >= PLAN_RATE_MIN, brief >= BRIEF_RATE_MIN
    return {
        "model": entry["model"],
        "runs": n,
        "errors": errors,
        "planned_rate": round(plan, 3),
        "distinct_rate": round(brief, 3),
        "median_seconds": round(statistics.median(r["seconds"] for r in runs), 2),
        "cost_usd": round(entry.get("cost_usd", 0.0), 4),
        "planning_verdict": VERDICT_USABLE if plan_ok else VERDICT_CLOUD_FIRST,
        "briefs_verdict": VERDICT_USABLE if brief_ok else VERDICT_CLOUD_FIRST,
        "verdict": VERDICT_USABLE if plan_ok and brief_ok else VERDICT_CLOUD_FIRST,
    }


def render_report(data: dict[str, Any]) -> str:
    lines = [
        f"Relevé du {data.get('date', '?')} : {RUNS_PER_PROMPT} exécutions par demande, "
        f"seuils : planifié ≥ {PLAN_RATE_MIN:.0%}, briefs distincts ≥ {BRIEF_RATE_MIN:.0%} ; "
        "les exécutions en erreur sont comptées à part, hors des taux.",
        "",
        "| Modèle | Exécutions | Planifié avant d'agir | Briefs distincts "
        "| Latence médiane | Coût | Verdict |",
        "|---|---|---|---|---|---|---|",
    ]
    for tier in data["tiers"]:
        if tier.get("skipped"):
            lines.append(f"| {tier['model']} | 0 | — | — | — | — | {tier['skipped']} |")
            continue
        s = summarize(tier)
        count = f"{s['runs']}" + (f" (+{s['errors']} en erreur)" if s["errors"] else "")
        verdict = s["verdict"] + (f" ({tier['stopped']})" if tier.get("stopped") else "")
        if not s["runs"]:
            lines.append(f"| {s['model']} | {count} | — | — | — | {s['cost_usd']} $ | {verdict} |")
            continue
        lines.append(
            f"| {s['model']} | {count} | {s['planned_rate']:.0%} | {s['distinct_rate']:.0%} "
            f"| {s['median_seconds']} s | {s['cost_usd']} $ | {verdict} |"
        )
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- real backends


class CapReached(RuntimeError):
    """The cloud spending cap is reached: the cloud tier stops."""


def _load_prompts(path: Path = DATA) -> dict[str, Any]:
    import yaml

    return yaml.safe_load(path.read_text(encoding="utf-8"))


class OpenAICompatBackend:
    """A local server (Ollama, llama-server) on its OpenAI-compatible endpoint."""

    def __init__(
        self, base_url: str, model: str, timeout: float = 600.0, client: Any = None
    ) -> None:
        import httpx

        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self.client = client or httpx.Client(timeout=timeout, trust_env=False)

    def step(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply:
        wire = []
        for m in messages:
            if m.get("tool_calls"):
                wire.append(
                    {
                        "role": "assistant",
                        "content": m["content"] or None,
                        "tool_calls": [
                            {
                                "id": c["id"],
                                "type": "function",
                                "function": {
                                    "name": c["name"],
                                    "arguments": json.dumps(c.get("arguments") or {}),
                                },
                            }
                            for c in m["tool_calls"]
                        ],
                    }
                )
            else:
                wire.append(m)
        body = {
            "model": self.model,
            "messages": wire,
            "tools": [{"type": "function", "function": t} for t in tools],
            "stream": False,
        }
        response = self.client.post(self.url, json=body)
        response.raise_for_status()
        payload = response.json()
        message = payload["choices"][0]["message"]
        calls = []
        for i, c in enumerate(message.get("tool_calls") or []):
            raw = c["function"].get("arguments")
            try:
                args = json.loads(raw) if isinstance(raw, str) else (raw or {})
            except json.JSONDecodeError:
                args = {}
            calls.append(
                {"id": c.get("id") or f"call_{i}", "name": c["function"]["name"], "arguments": args}
            )
        usage = payload.get("usage") or {}
        return Reply(
            text=message.get("content") or "",
            tool_calls=calls,
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
        )


class AnthropicBackend:
    """Claude Messages API; spending capped, each call journalled (decision 20)."""

    URL = "https://api.anthropic.com/v1/messages"

    def __init__(
        self,
        api_key: str,
        model: str,
        journal: Path,
        cap_usd: float = CLOUD_CAP_USD,
        client: Any = None,
    ) -> None:
        import httpx

        self.key, self.model, self.journal, self.cap = api_key, model, journal, cap_usd
        self.spent = self.journal_spent(journal)  # the cap is cumulative across invocations
        self.client = client or httpx.Client(timeout=120.0)

    @staticmethod
    def journal_spent(journal: Path) -> float:
        """Sum of the costs already written to the journal (0 when it does not exist yet)."""
        if not journal.exists():
            return 0.0
        total = 0.0
        for line in journal.read_text(encoding="utf-8").splitlines():
            try:
                total += float(json.loads(line).get("cost_usd", 0.0))
            except (ValueError, AttributeError):
                continue
        return total

    def step(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply:
        if self.spent >= self.cap:
            raise CapReached(f"plafond de {self.cap} $ atteint ({self.spent:.4f} $)")
        system = messages[0]["content"]
        wire: list[dict[str, Any]] = []
        for m in messages[1:]:
            if m["role"] == "tool":
                block = {
                    "type": "tool_result",
                    "tool_use_id": m["tool_call_id"],
                    "content": m["content"],
                }
                if wire and wire[-1]["role"] == "user" and isinstance(wire[-1]["content"], list):
                    wire[-1]["content"].append(block)
                else:
                    wire.append({"role": "user", "content": [block]})
            elif m.get("tool_calls"):
                blocks: list[dict[str, Any]] = (
                    [{"type": "text", "text": m["content"]}] if m["content"] else []
                )
                blocks += [
                    {
                        "type": "tool_use",
                        "id": c["id"],
                        "name": c["name"],
                        "input": c.get("arguments") or {},
                    }
                    for c in m["tool_calls"]
                ]
                wire.append({"role": "assistant", "content": blocks})
            else:
                wire.append({"role": m["role"], "content": m["content"]})
        body = {
            "model": self.model,
            "max_tokens": 1024,
            "system": system,
            "messages": wire,
            "tools": [
                {
                    "name": t["name"],
                    "description": t["description"],
                    "input_schema": t["parameters"],
                }
                for t in tools
            ],
        }
        headers = {"x-api-key": self.key, "anthropic-version": "2023-06-01"}
        response = self.client.post(self.URL, json=body, headers=headers)
        response.raise_for_status()
        payload = response.json()
        usage = payload.get("usage") or {}
        tin, tout = usage.get("input_tokens", 0), usage.get("output_tokens", 0)
        cost = (tin * CLOUD_PRICE_PER_MTOK[0] + tout * CLOUD_PRICE_PER_MTOK[1]) / 1_000_000
        self.spent += cost
        with self.journal.open("a", encoding="utf-8") as fh:
            fh.write(
                json.dumps(
                    {
                        "model": self.model,
                        "in": tin,
                        "out": tout,
                        "cost_usd": cost,
                        "total_usd": self.spent,
                    }
                )
                + "\n"
            )
        text = "".join(
            b.get("text", "") for b in payload.get("content", []) if b.get("type") == "text"
        )
        calls = [
            {"id": b["id"], "name": b["name"], "arguments": b.get("input") or {}}
            for b in payload.get("content", [])
            if b.get("type") == "tool_use"
        ]
        return Reply(text=text, tool_calls=calls, input_tokens=tin, output_tokens=tout)


class ScriptedBackend:
    """Fake engine: plays a fixed list of replies, then ends the run. Used by the tests."""

    def __init__(self, script: list[Reply]) -> None:
        self.script = list(script)

    def step(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply:
        return self.script.pop(0) if self.script else Reply(text="fin")


# ---------------------------------------------------------------- command line


def merge_runs(previous: dict[str, Any], tiers: list[dict[str, Any]], today: str) -> dict:
    """Merges this call's tiers into an earlier runs file, by model name. A measured tier
    replaces the earlier one; a tier skipped or without any run never replaces one with runs.
    The local placeholder goes once a local model has been measured."""
    merged: dict[str, dict[str, Any]] = {t["model"]: t for t in previous.get("tiers", [])}
    for tier in tiers:
        old = merged.get(tier["model"])
        if old is not None and old.get("runs") and not tier.get("runs"):
            continue
        merged[tier["model"]] = tier
    if any(t.get("local") and t.get("runs") for t in merged.values()):
        merged.pop(LOCAL_PLACEHOLDER, None)
    return {"date": today, "tiers": list(merged.values())}


def cmd_run(args: argparse.Namespace) -> int:
    prompts = _load_prompts()
    tiers: list[dict[str, Any]] = []
    for model in args.local_model or []:
        if not args.local_url:
            tiers.append({"model": model, "skipped": "non mesuré : serveur local non indiqué"})
            continue
        entry = measure_model(OpenAICompatBackend(args.local_url, model), model, prompts, args.runs)
        tiers.append({**entry, "local": True})
    if not args.local_model:
        tiers.append({"model": LOCAL_PLACEHOLDER, "skipped": "à rejouer par Anaël sur le PC cible"})
    key = os.environ.get("ANTHROPIC_API_KEY") if args.cloud else None
    if not key:
        tiers.append({"model": args.cloud_model, "skipped": NO_KEY})
    else:
        backend = AnthropicBackend(key, args.cloud_model, Path(args.journal))
        before = backend.spent
        entry = measure_model(backend, args.cloud_model, prompts, args.runs)
        entry["cost_usd"] = backend.spent - before
        tiers.append(entry)
    out = Path(args.out)
    previous = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    data = merge_runs(previous, tiers, date.today().isoformat())
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.stdout.write(render_report(data))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    data = json.loads(Path(args.runs_file).read_text(encoding="utf-8"))
    sys.stdout.write(render_report(data))
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):  # cp1252 Windows console or pipe: keep "≥" and "—"
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="measure the tiers and write the runs file")
    run.add_argument("--out", default="v2p0_runs.json")
    run.add_argument("--runs", type=int, default=RUNS_PER_PROMPT)
    run.add_argument(
        "--local-url", help="OpenAI-compatible base URL, e.g. http://127.0.0.1:11434/v1"
    )
    run.add_argument("--local-model", action="append", help="repeat for several local models")
    run.add_argument(
        "--cloud", action="store_true", help="measure the cloud tier (needs ANTHROPIC_API_KEY)"
    )
    run.add_argument("--cloud-model", default=CLOUD_MODEL)
    run.add_argument("--journal", default="v2p0_cloud_journal.jsonl")
    run.set_defaults(func=cmd_run)
    report = sub.add_parser("report", help="print the verdict table of a runs file")
    report.add_argument("runs_file")
    report.set_defaults(func=cmd_report)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
