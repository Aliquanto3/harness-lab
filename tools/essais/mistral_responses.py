"""Essai jetable (2026-11-03) : l'API Responses de Mistral avec l'adaptateur natif
`openai_responses`. Hors produit : ni préréglage ni adaptateur modifiés.

    uv run python tools/essais/mistral_responses.py [modèle]

La clé vient de `config.cloud_key` (entrée « mistral » d'api_keys.json) ; elle n'est jamais
affichée : toute sortie passe par `engine.mask`.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from typing import Any

import httpx

from wavestack import config
from wavestack.cloud import chat_fields
from wavestack.context.render import TRANSLATORS
from wavestack.models.cloud_base import ChatBody, ChatEnd, ProviderError
from wavestack.models.engine import CancelToken
from wavestack.models.openai_responses import OpenAIResponsesEngine
from wavestack.net.factory import _ssl_context

_ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
MODEL = _ARGS[0] if _ARGS else "mistral-large-4"

ENTRY = config.CloudModel.model_validate(
    {
        "id": "mistral",  # même id et même hôte que l'entrée enregistrée : la clé est lue
        "provider": "Mistral AI",
        "base_url": "https://api.mistral.ai/v1",
        "model": MODEL,
        "api": "openai_responses",
        "max_tokens_field": "max_output_tokens",
        "tools": True,
        "context": 131072,
        "hosting_text": "essai",
        "training": "opt_out",
        "reasoning": {
            "format": "reasoning_items",
            "on": {"reasoning": {"effort": "high", "summary": "auto"}},
            "off": {"reasoning": {"effort": "none"}},
            "resend": True,
        },
    }
)
KEY = config.cloud_key(ENTRY)
if KEY is None:
    sys.exit("Pas de clé Mistral pour api.mistral.ai")

# ~1 500 tokens de préfixe stable, pour que le cache du fournisseur ait de quoi lire.
PADDING = " ".join(
    f"Règle {n} : réponds en français, cite l'outil utilisé et reste bref." for n in range(120)
)
SYSTEM = "Tu es l'assistant de démonstration de WaveStack. " + PADDING
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_time",
            "description": "Donne l'heure actuelle dans une ville.",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string", "description": "La ville"}},
                "required": ["city"],
            },
        },
    }
]
USER = "Quelle heure est-il à Paris ? Utilise l'outil get_time, puis réponds en une phrase."


class Tee(httpx.HTTPTransport):
    """Garde les lignes SSE reçues, pour relever les types d'événements bruts."""

    def __init__(self) -> None:
        super().__init__(verify=_ssl_context())
        self.lines: list[str] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        response = super().handle_request(request)
        inner = response.stream
        lines = self.lines

        class Stream(httpx.SyncByteStream):
            def __iter__(self):  # noqa: ANN204
                buffer = b""
                for chunk in inner:
                    buffer += chunk
                    *done, rest = buffer.split(b"\n")
                    lines.extend(d.decode("utf-8", "replace").rstrip("\r") for d in done)
                    buffer = rest
                    yield chunk

            def close(self) -> None:
                inner.close()

        return httpx.Response(
            response.status_code,
            headers=response.headers,
            stream=Stream(),
            extensions=response.extensions,
        )


TEE = Tee()
ENGINE = OpenAIResponsesEngine(ENTRY, KEY, transport=TEE, read_timeout_s=120)
mask = ENGINE.mask


def out(*parts: Any) -> None:
    print(mask(" ".join(str(p) for p in parts)))


def body_for(messages: list[dict[str, Any]], drop: tuple[str, ...] = (), **patch: Any) -> dict:
    fields = chat_fields(ENTRY, 2048, reasoning=True)
    body = TRANSLATORS["openai_responses"]({"model": MODEL}, messages, TOOLS, fields)
    for key in drop:
        body.pop(key, None)
    return body | patch


def models() -> None:
    client = httpx.Client(verify=_ssl_context(), timeout=30)
    r = client.get(
        "https://api.mistral.ai/v1/models",
        headers={"Authorization": f"Bearer {KEY.get_secret_value()}"},
    )
    ids = sorted(m["id"] for m in r.json().get("data", [])) if r.status_code == 200 else []
    wanted = [i for i in ids if "large" in i or "magistral" in i or "small" in i]
    out("models:", r.status_code, wanted)


def probe(label: str, body: dict) -> int:
    """Un appel non streamé, court, pour la matrice des champs acceptés."""
    client = httpx.Client(verify=_ssl_context(), timeout=60)
    r = client.post(
        "https://api.mistral.ai/v1/responses",
        headers={"Authorization": f"Bearer {KEY.get_secret_value()}"},
        json=body | {"stream": False, "max_output_tokens": 256},
    )
    said = r.text[:400].replace("\n", " ")
    out(f"[probe {label}] {r.status_code}", said if r.status_code != 200 else "")
    if r.status_code == 200:
        data = r.json()
        kinds = [i.get("type") for i in data.get("output", [])]
        out(f"  output types: {kinds}")
        for item in data.get("output", []):
            if item.get("type") == "reasoning":
                shape = {k: (type(v).__name__, str(v)[:80]) for k, v in item.items()}
                out(f"  reasoning item: {json.dumps(shape, ensure_ascii=False)}")
        out(f"  usage: {json.dumps(data.get('usage'))}")
    return r.status_code


def turn(label: str, body: dict) -> ChatEnd | None:
    TEE.lines.clear()
    channels: Counter[str] = Counter()
    texts: dict[str, str] = {}
    end = None
    try:
        for piece in ENGINE.complete(ChatBody(json.dumps(body).encode()), CancelToken()):
            if isinstance(piece, ChatEnd):
                end = piece
            else:
                channel, text = piece
                channels[channel] += 1
                texts[channel] = texts.get(channel, "") + text
    except ProviderError as error:
        out(f"[{label}] ProviderError: {error.message_text} | cause={error.cause}")
    events = Counter(
        json.loads(line[5:]).get("type")
        for line in TEE.lines
        if line.startswith("data:") and line[5:].strip() not in ("", "[DONE]")
    )
    out(f"[{label}] events: {dict(events)}")
    out(f"[{label}] channels: {dict(channels)}")
    for channel, text in texts.items():
        out(f"  {channel}: {text[:300]!r}")
    if end is None:
        return None
    out(f"  stop={end.stop_reason} calls={end.tool_calls}")
    out(f"  usage(pivot)={end.usage}")
    shapes = [{k: str(v)[:60] for k, v in b.items()} for b in end.thinking_blocks]
    out(f"  thinking_blocks kept: {len(end.thinking_blocks)} {shapes}")
    for line in TEE.lines:
        if '"response.output_item.done"' in line and '"reasoning"' in line:
            item = json.loads(line[5:])["item"]
            out(
                f"  raw reasoning item keys: {sorted(item)}",
                f"content={str(item.get('content'))[:120]}",
            )
        if '"response.completed"' in line:
            out(f"  raw usage: {json.dumps(json.loads(line[5:])['response'].get('usage'))}")
    return end


def main() -> None:
    models()
    first = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": USER}]
    full = body_for(first)
    out(
        "body keys:",
        list(full),
        "reasoning:",
        full.get("reasoning"),
        "include:",
        full.get("include"),
    )
    variants = {
        "adaptateur tel quel": full,
        "sans include": body_for(first, drop=("include",)),
        "sans store": body_for(first, drop=("store",)),
        "sans summary": body_for(first, reasoning={"effort": "high"}),
    }
    if "--no-probe" in sys.argv:
        variants = {"adaptateur tel quel": full}
    accepted = {label: probe(label, body) for label, body in variants.items()}
    label = next((k for k, v in accepted.items() if v == 200), None)
    if label is None:
        out("Aucune variante acceptée : arrêt.")
        return
    drop = {
        "adaptateur tel quel": (),
        "sans include": ("include",),
        "sans store": ("store",),
        "sans summary": (),
    }[label]
    patch = {"reasoning": {"effort": "high"}} if label == "sans summary" else {}
    out(f"== scénario streamé avec la variante « {label} » ==")
    end = turn("tour 1", body_for(first, drop=drop, **patch))
    RAW_TURN1.extend(TEE.lines)
    if end is None or not end.tool_calls:
        out("Pas d'appel d'outil : arrêt.")
        return
    call = end.tool_calls[0]
    assistant = {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "id": call["provider_id"],
                "type": "function",
                "function": {"name": call["name"], "arguments": call["arguments"]},
            }
        ],
        "reasoning_items": end.thinking_blocks,
    }
    plain = [
        json.loads(line[5:])["item"] | {"_follows": "call:0"}
        for line in RAW_TURN1
        if '"response.output_item.done"' in line and '"reasoning"' in line
    ]
    tool = {
        "role": "tool",
        "tool_call_id": call["provider_id"],
        "content": "14 h 32 (Europe/Paris)",
    }
    second = [*first, assistant, tool]
    turn("tour 2 (adaptateur : aucun item reasoning gardé)", body_for(second, drop=drop, **patch))
    # Simulation d'un adaptateur qui garderait les items en clair (`content`, sans chiffré).
    resent = [*first, assistant | {"reasoning_items": plain}, tool]
    out(f"items reasoning en clair renvoyés : {len(plain)}")
    turn("tour 2 bis (items reasoning en clair renvoyés)", body_for(resent, drop=drop, **patch))


RAW_TURN1: list[str] = []


if __name__ == "__main__":
    main()
