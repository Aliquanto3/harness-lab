# ruff: noqa: E501
"""V2 story N0 trial: chat format of the local servers, LFM3 loaded directly, KV cache q8_0 vs f16.

Out-of-product bench. It never starts a server and never loads a model by itself, except the
`direct` command, which loads one GGUF in a child process (run it only on a machine with the RAM
for it). The HTTP commands talk to a server that the operator already started, so the trial can
be replayed by hand on the target PC. Standard library, `httpx` and `psutil` (both project
dependencies) only; `llama-cpp-python` is tried through `uv run --with`, never added to the
project.

    uv run python tools/bench/v2n0_served_chat_trial.py plan
    uv run python tools/bench/v2n0_served_chat_trial.py trial --dry-run
    uv run python tools/bench/v2n0_served_chat_trial.py trial --base-url http://127.0.0.1:8080 \\
        --label qwen3.5-2b --pid <PID of llama-server>
    uv run python tools/bench/v2n0_served_chat_trial.py kv-run --base-url http://127.0.0.1:8080 \\
        --label qwen3.5-2b-q8_0-4096 --pid <PID>
    uv run python tools/bench/v2n0_served_chat_trial.py kv-compare f16.json q8_0.json
    uv run --with llama-cpp-python==0.3.38 --index https://abetlen.github.io/llama-cpp-python/whl/cpu \\
        python tools/bench/v2n0_served_chat_trial.py direct --model <LFM3 GGUF>

Results go under `tools/bench/results/AAAA-MM-JJ-v2n0/`. The report is
`_bmad-output/specs/spec-harness-lab-v2-modeles-donnees/rapport-essai-n0.md`.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

import httpx

RESULTS_ROOT = Path(__file__).resolve().parent / "results"
REQUEST_STEPS = (1, 20, 40)  # RSS is read after these request counts
TIMEOUT_S = 300.0
MAX_TOKENS = 128
SIMILAR_RATIO = 0.8  # answers at least this close to the f16 ones count as "same"
TEMPLATE_NOT_SHOWN = "gabarit non montré"

WEATHER_TOOL = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Weather of a city.",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        },
    },
}
WEATHER_QUESTION = "Quel temps fait-il à Lyon ? Utilise l'outil get_weather."

# Five fixed questions of the KV quality check (same text for every configuration).
KV_QUESTIONS = (
    "Combien font 17 fois 23 ? Réponds par le nombre seul.",
    "Quelle est la capitale de l'Australie ? Réponds en un mot.",
    "Donne le contraire de « fermer » en un mot.",
    "Écris en une phrase ce qu'est un jeton (token) pour un modèle de langage.",
    "Complète : « Le chat dort sur le ... » avec un seul mot.",
)

PLAN = """Commandes à lancer par Anaël (PC cible, un seul serveur à la fois, RAM libre vérifiée) :

1. Banc HTTP, par serveur déjà lancé (llama-server avec --jinja, Ollama, LM Studio) :
   uv run python tools/bench/v2n0_served_chat_trial.py trial --base-url <URL> --label <nom> --pid <PID>
   (llama-server >= b11938 ; Ollama : http://127.0.0.1:11434, LM Studio : http://127.0.0.1:1234)
2. LFM3 en direct, sans toucher au projet :
   uv run --with llama-cpp-python==0.3.38 --index https://abetlen.github.io/llama-cpp-python/whl/cpu \\
       python tools/bench/v2n0_served_chat_trial.py direct --model <chemin du GGUF LFM3-1.7B-QAD-Q4_0>
3. Cache KV, pour chaque modèle (défaut, LFM3) et chaque contexte (4096, 16384) :
   llama-server -m <GGUF> --jinja -c <ctx> --cache-type-k f16 --cache-type-v f16
   uv run python tools/bench/v2n0_served_chat_trial.py kv-run --base-url <URL> --label <modele>-f16-<ctx> --pid <PID>
   (arrêter, puis relancer avec --cache-type-k q8_0 --cache-type-v q8_0 -fa on, label ...-q8_0-<ctx>)
   uv run python tools/bench/v2n0_served_chat_trial.py kv-compare <f16.json> <q8_0.json>
"""


# --------------------------------------------------------------------------
# Pure helpers
# --------------------------------------------------------------------------


def parse_sse(lines) -> dict:
    """Fold the lines of a chat completion stream into text, reasoning, tool calls and usage."""
    out = {"content": "", "reasoning": "", "tool_calls": {}, "usage": None, "timings": None}
    for line in lines:
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            break
        try:
            chunk = json.loads(payload)
        except json.JSONDecodeError:
            continue
        if chunk.get("usage"):
            out["usage"] = chunk["usage"]
        if chunk.get("timings"):
            out["timings"] = chunk["timings"]
        for choice in chunk.get("choices") or []:
            delta = choice.get("delta") or {}
            out["content"] += delta.get("content") or ""
            out["reasoning"] += delta.get("reasoning_content") or delta.get("reasoning") or ""
            for call in delta.get("tool_calls") or []:
                slot = out["tool_calls"].setdefault(
                    call.get("index", 0), {"name": "", "arguments": ""}
                )
                fn = call.get("function") or {}
                slot["name"] += fn.get("name") or ""
                slot["arguments"] += fn.get("arguments") or ""
    out["tool_calls"] = [out["tool_calls"][k] for k in sorted(out["tool_calls"])]
    return out


def tool_call_recognised(text: str, calls: list[dict]) -> bool:
    """True when a `get_weather` call is structured (API) or visible in the raw text."""
    if any(c["name"] == "get_weather" for c in calls):
        return True
    return bool(re.search(r"get_weather", text))


def throughput(tokens: int | None, seconds: float) -> float | None:
    if not tokens or seconds <= 0:
        return None
    return round(tokens / seconds, 2)


def chatml(messages: list[dict]) -> str:
    """Plain ChatML rendering, the stand-in for HarnessLab's raw prompt (see report, deviations)."""
    body = "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages)
    return body + "<|im_start|>assistant\n"


def compare_answers(reference: list[str], other: list[str]) -> list[dict]:
    """Per question: identical, close (ratio >= SIMILAR_RATIO) or different."""
    rows = []
    for ref, got in zip(reference, other, strict=False):
        ratio = round(difflib.SequenceMatcher(None, ref.strip(), got.strip()).ratio(), 3)
        verdict = (
            "identique"
            if ref.strip() == got.strip()
            else ("proche" if ratio >= SIMILAR_RATIO else "différente")
        )
        rows.append({"ratio": ratio, "verdict": verdict})
    return rows


def kv_verdict(f16: dict, q8: dict, rss_budget_mb: float = 300.0) -> dict:
    """Decision of the KV trial for one (model, context): is q8_0 safe as a default?"""
    rows = compare_answers(f16["answers"], q8["answers"])
    same = all(r["verdict"] != "différente" for r in rows) and len(rows) == len(KV_QUESTIONS)
    rss_a, rss_b = f16.get("rss_mb"), q8.get("rss_mb")
    saved = round(rss_a - rss_b, 1) if rss_a is not None and rss_b is not None else None
    tps_a, tps_b = f16.get("tokens_per_s"), q8.get("tokens_per_s")
    slower = tps_a is not None and tps_b is not None and tps_b < 0.8 * tps_a
    if saved is None:
        default = "indéterminé (RSS illisible)"
    elif same and not slower and saved > 0:
        default = "oui"
    else:
        default = "non"
    return {
        "questions": rows,
        "quality_same": same,
        "rss_saved_mb": saved,
        "slower_than_80_percent": slower,
        "q8_0_default": default,
        "rss_budget_mb": rss_budget_mb,
    }


# --------------------------------------------------------------------------
# HTTP steps (one function per endpoint, all take an httpx.Client)
# --------------------------------------------------------------------------


def list_models(client: httpx.Client) -> list[str]:
    r = client.get("/v1/models")
    r.raise_for_status()
    return [m["id"] for m in r.json().get("data", [])]


def chat_turn(client: httpx.Client, model: str, messages: list[dict], tools=None) -> dict:
    """One streamed `/v1/chat/completions` turn; wall-clock throughput from the usage."""
    body = {
        "model": model,
        "messages": messages,
        "stream": True,
        "stream_options": {"include_usage": True},
        "temperature": 0,
        "max_tokens": MAX_TOKENS,
    }
    if tools:
        body["tools"] = tools
    start = time.perf_counter()
    with client.stream("POST", "/v1/chat/completions", json=body) as r:
        r.raise_for_status()
        folded = parse_sse(r.iter_lines())
    seconds = time.perf_counter() - start
    usage = folded["usage"] or {}
    return {
        "content": folded["content"],
        "reasoning_separated": bool(folded["reasoning"]),
        "tool_call": tool_call_recognised(folded["content"], folded["tool_calls"]),
        "tool_call_structured": bool(folded["tool_calls"]),
        "server_prompt_tokens": usage.get("prompt_tokens"),
        "server_completion_tokens": usage.get("completion_tokens"),
        "tokens_per_s": throughput(usage.get("completion_tokens"), seconds),
    }


def raw_turn(client: httpx.Client, prompt: str) -> dict:
    """The raw voie: `/completion` with a text prompt (llama-server)."""
    start = time.perf_counter()
    r = client.post(
        "/completion", json={"prompt": prompt, "n_predict": MAX_TOKENS, "temperature": 0}
    )
    seconds = time.perf_counter() - start
    r.raise_for_status()
    data = r.json()
    text = data.get("content", "")
    return {
        "content": text,
        "reasoning_separated": False,
        "tool_call": tool_call_recognised(text, []),
        "server_prompt_tokens": data.get("tokens_evaluated"),
        "server_completion_tokens": data.get("tokens_predicted"),
        "tokens_per_s": throughput(data.get("tokens_predicted"), seconds),
    }


def apply_template(client: httpx.Client, messages: list[dict]) -> dict:
    """`/apply-template`; any refusal is the class "gabarit non montré", never an error."""
    try:
        r = client.post("/apply-template", json={"messages": messages})
    except httpx.HTTPError as exc:
        return {"status": TEMPLATE_NOT_SHOWN, "reason": f"{type(exc).__name__}: {exc}"}
    if r.status_code != 200:
        return {"status": TEMPLATE_NOT_SHOWN, "reason": f"HTTP {r.status_code}"}
    try:
        prompt = r.json().get("prompt")
    except ValueError:
        prompt = None
    if not isinstance(prompt, str):
        return {"status": TEMPLATE_NOT_SHOWN, "reason": "réponse sans champ prompt"}
    return {"status": "gabarit montré", "prompt": prompt}


def tokenize_count(client: httpx.Client, text: str) -> int | None:
    try:
        r = client.post(
            "/tokenize", json={"content": text, "add_special": False, "parse_special": True}
        )
        if r.status_code != 200:
            return None
        return len(r.json().get("tokens", []))
    except (httpx.HTTPError, ValueError):
        return None


def read_rss_mb(pid: int | None) -> float | None:
    """RSS of the process and its children, in MB; None when unreadable."""
    if pid is None:
        return None
    try:
        import psutil

        proc = psutil.Process(pid)
        total = proc.memory_info().rss + sum(
            c.memory_info().rss for c in proc.children(recursive=True)
        )
        return round(total / 1024 / 1024, 1)
    except Exception:  # noqa: BLE001 - gone process, denied access: "unknown", not a bench error
        return None


# --------------------------------------------------------------------------
# Trials
# --------------------------------------------------------------------------


def run_trial(
    client: httpx.Client, label: str, pid: int | None, rss_reader: Callable = read_rss_mb
) -> dict:
    result: dict = {"label": label, "models": [], "errors": []}
    try:
        result["models"] = list_models(client)
    except httpx.HTTPError as exc:
        result["errors"].append(f"/v1/models: {exc}")
    model = result["models"][0] if result["models"] else label
    messages = [{"role": "user", "content": WEATHER_QUESTION}]

    voies = {}
    try:
        voies["chat"] = chat_turn(client, model, messages, tools=[WEATHER_TOOL])
    except httpx.HTTPError as exc:
        result["errors"].append(f"chat: {exc}")
    tpl = apply_template(client, messages)
    result["apply_template"] = {k: v for k, v in tpl.items() if k != "prompt"}
    raw_prompt = chatml(messages)
    hl_tokens = tokenize_count(client, raw_prompt)
    if tpl["status"] == "gabarit montré":
        result["apply_template"]["equals_chatml_render"] = tpl["prompt"] == raw_prompt
        result["apply_template"]["server_template_tokens"] = tokenize_count(client, tpl["prompt"])
    try:
        voies["raw"] = raw_turn(client, raw_prompt)
    except httpx.HTTPError as exc:
        result["errors"].append(f"raw: {exc}")
    for voie in voies.values():
        voie["harness_prompt_tokens"] = hl_tokens
    result["voies"] = voies

    rss, sent = {}, 0
    for step in REQUEST_STEPS:
        while sent < step:
            try:
                chat_turn(client, model, [{"role": "user", "content": KV_QUESTIONS[sent % 5]}])
            except httpx.HTTPError as exc:
                result["errors"].append(f"rss loop: {exc}")
                break
            sent += 1
        rss[str(step)] = rss_reader(pid)
    result["rss_mb_after_requests"] = rss
    return result


def run_kv(
    client: httpx.Client, label: str, pid: int | None, rss_reader: Callable = read_rss_mb
) -> dict:
    model = (list_models(client) or [label])[0]
    answers, rates = [], []
    for question in KV_QUESTIONS:
        turn = chat_turn(client, model, [{"role": "user", "content": question}])
        answers.append(turn["content"])
        if turn["tokens_per_s"]:
            rates.append(turn["tokens_per_s"])
    return {
        "label": label,
        "answers": answers,
        "tokens_per_s": round(sum(rates) / len(rates), 2) if rates else None,
        "rss_mb": rss_reader(pid),
    }


def run_direct(model: str, n_ctx: int, type_k: str, type_v: str, flash_attn: bool) -> dict:
    """Load one GGUF with llama-cpp-python in this process; report "charge" or "refuse"."""
    out: dict = {"model": model, "n_ctx": n_ctx, "type_k": type_k, "type_v": type_v}
    try:
        import llama_cpp
    except ImportError as exc:
        return {**out, "status": "refuse", "message": f"llama_cpp absent: {exc}"}
    out["llama_cpp_version"] = getattr(llama_cpp, "__version__", "?")
    types = getattr(llama_cpp, "GGML_TYPE_F16", 1), getattr(llama_cpp, "GGML_TYPE_Q8_0", 8)
    type_ids = {"f16": types[0], "q8_0": types[1]}
    try:
        llm = llama_cpp.Llama(
            model_path=model,
            n_ctx=n_ctx,
            type_k=type_ids[type_k],
            type_v=type_ids[type_v],
            flash_attn=flash_attn,
            verbose=False,
        )
    except Exception as exc:  # noqa: BLE001 - the exact message is the deliverable
        return {**out, "status": "refuse", "message": f"{type(exc).__name__}: {exc}"}
    import os

    out["status"] = "charge"
    out["rss_mb_loaded"] = read_rss_mb(os.getpid())
    start = time.perf_counter()
    reply = llm.create_chat_completion(
        messages=[{"role": "user", "content": WEATHER_QUESTION}],
        tools=[WEATHER_TOOL],
        max_tokens=MAX_TOKENS,
        temperature=0,
    )
    seconds = time.perf_counter() - start
    message = reply["choices"][0]["message"]
    usage = reply.get("usage", {})
    out["tokens_per_s"] = throughput(usage.get("completion_tokens"), seconds)
    out["tool_call"] = tool_call_recognised(
        message.get("content") or "",
        [{"name": c["function"]["name"]} for c in message.get("tool_calls") or []],
    )
    out["rss_mb_after"] = read_rss_mb(os.getpid())
    return out


# --------------------------------------------------------------------------
# Fake server (dry-run and tests): no network, no model
# --------------------------------------------------------------------------


def fake_server(*, apply_template_ok: bool = True) -> httpx.MockTransport:
    def sse(*chunks) -> bytes:
        return ("".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n").encode()

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body = json.loads(request.content) if request.content else {}
        if path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "fake-model"}]})
        if path == "/v1/chat/completions":
            usage = {"usage": {"prompt_tokens": 20, "completion_tokens": 10}}
            if body.get("tools"):
                call = {
                    "tool_calls": [
                        {"index": 0, "function": {"name": "get_weather", "arguments": '{"city":'}}
                    ]
                }
                more = {"tool_calls": [{"index": 0, "function": {"arguments": ' "Lyon"}'}}]}
                return httpx.Response(
                    200,
                    content=sse(
                        {"choices": [{"delta": {"reasoning_content": "Il faut l'outil."}}]},
                        {"choices": [{"delta": call}]},
                        {"choices": [{"delta": more}]},
                        usage,
                    ),
                )
            question = body["messages"][-1]["content"]
            return httpx.Response(
                200, content=sse({"choices": [{"delta": {"content": f"R:{question[:12]}"}}]}, usage)
            )
        if path == "/completion":
            return httpx.Response(
                200,
                json={
                    "content": '<tool_call>{"name": "get_weather"}</tool_call>',
                    "tokens_evaluated": 18,
                    "tokens_predicted": 9,
                },
            )
        if path == "/apply-template":
            if not apply_template_ok:
                return httpx.Response(404, json={"error": "not found"})
            return httpx.Response(200, json={"prompt": chatml(body["messages"])})
        if path == "/tokenize":
            return httpx.Response(200, json={"tokens": list(range(len(body["content"].split())))})
        return httpx.Response(404)

    return httpx.MockTransport(handler)


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------


def _out_dir(arg: str | None) -> Path:
    path = Path(arg) if arg else RESULTS_ROOT / f"{date.today().isoformat()}-v2n0"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write(directory: Path, name: str, data: dict) -> Path:
    path = directory / f"{name}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _client(args) -> httpx.Client:
    if getattr(args, "dry_run", False):
        return httpx.Client(transport=fake_server(), base_url="http://fake")
    return httpx.Client(base_url=args.base_url, timeout=TIMEOUT_S)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan", help="print the commands to replay on the target PC")
    for name in ("trial", "kv-run"):
        p = sub.add_parser(name)
        p.add_argument("--base-url", default="http://127.0.0.1:8080")
        p.add_argument("--label", default="model")
        p.add_argument("--pid", type=int, default=None)
        p.add_argument("--out", default=None)
        p.add_argument("--dry-run", action="store_true", help="fake transport, no server")
    cmp_ = sub.add_parser("kv-compare")
    cmp_.add_argument("f16")
    cmp_.add_argument("q8_0")
    d = sub.add_parser("direct")
    d.add_argument("--model", required=True)
    d.add_argument("--n-ctx", type=int, default=4096)
    d.add_argument("--type-k", choices=("f16", "q8_0"), default="f16")
    d.add_argument("--type-v", choices=("f16", "q8_0"), default="f16")
    d.add_argument("--flash-attn", action="store_true")
    d.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if args.cmd == "plan":
        print(PLAN)
        return 0
    if args.cmd == "kv-compare":
        a = json.loads(Path(args.f16).read_text(encoding="utf-8"))
        b = json.loads(Path(args.q8_0).read_text(encoding="utf-8"))
        print(json.dumps(kv_verdict(a, b), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "direct":
        result = run_direct(args.model, args.n_ctx, args.type_k, args.type_v, args.flash_attn)
        print(_write(_out_dir(args.out), f"direct-{args.type_k}-{args.n_ctx}", result))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    with _client(args) as client:
        run = run_trial if args.cmd == "trial" else run_kv
        result = run(client, args.label, args.pid)
    print(_write(_out_dir(args.out), f"{args.cmd}-{args.label}", result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
