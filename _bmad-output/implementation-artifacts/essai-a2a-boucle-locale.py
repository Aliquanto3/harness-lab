"""M0 trial: an A2A 1.0 server and client on the loopback, with the official SDK.

Not part of the product. Run from the repository root, in a throwaway overlay:

    uv run --frozen --no-sync --no-build --with "a2a-sdk[http-server]==1.4.1" python _bmad-output/implementation-artifacts/essai-a2a-boucle-locale.py

`--frozen --no-sync` leave the project's .venv and uv.lock untouched; the SDK lands in uv's cache only.
What it does, without any model, key or remote call:
1. starts a "reviewer" A2A agent (Starlette + uvicorn) on 127.0.0.1, free port;
2. fetches its agent card at /.well-known/agent-card.json;
3. sends the M0 relay template (hand-written JSON-RPC, no SDK on the client side);
4. sends a message through the SDK client, on an httpx.AsyncClient we own
   (trust_env=False: an office HTTP_PROXY must never receive 127.0.0.1);
5. sends one more through the SDK client on the project's own client,
   net/factory.create_async_client (an httpx2.AsyncClient, accepted by a2a-sdk 1.4.1);
6. prints every exchange as it went on the wire, plus import time and memory.
"""

from __future__ import annotations

import asyncio
import json
import socket
import sys
import threading
import time
import uuid

T0 = time.perf_counter()
import httpx  # noqa: E402
import uvicorn  # noqa: E402
from a2a.client import ClientConfig, create_client  # noqa: E402
from a2a.helpers import (  # noqa: E402
    get_message_text,
    new_task_from_user_message,
    new_text_part,
)
from a2a.server.agent_execution import AgentExecutor, RequestContext  # noqa: E402
from a2a.server.events import EventQueue  # noqa: E402
from a2a.server.request_handlers import DefaultRequestHandler  # noqa: E402
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes  # noqa: E402
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater  # noqa: E402
from a2a.types import (  # noqa: E402
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    Message,
    Part,
    Role,
    SendMessageRequest,
    TaskState,
)
from google.protobuf.json_format import MessageToDict  # noqa: E402
from starlette.applications import Starlette  # noqa: E402

IMPORT_S = time.perf_counter() - T0


class Reviewer(AgentExecutor):
    """A scripted reviewer: no model, a fixed answer that quotes what it received."""

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        task = context.current_task or new_task_from_user_message(context.message)
        if not context.current_task:
            await event_queue.enqueue_event(task)
        updater = TaskUpdater(event_queue=event_queue, task_id=task.id, context_id=task.context_id)
        received = get_message_text(context.message)
        await updater.add_artifact(
            parts=[new_text_part(text=f"Relu ({len(received)} caractères reçus) : deux remarques.", media_type="text/plain")],
            name="relecture",
        )
        await updater.update_status(state=TaskState.TASK_STATE_COMPLETED)

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def build_app(port: int) -> Starlette:
    card = AgentCard(
        name="Relecteur",
        description="Relit un texte et renvoie ses remarques.",
        version="0.1.0",
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        capabilities=AgentCapabilities(streaming=False),
        supported_interfaces=[AgentInterface(protocol_binding="JSONRPC", url=f"http://127.0.0.1:{port}/", protocol_version="1.0")],
        skills=[AgentSkill(id="review", name="Relecture", description="Relit un brouillon.", tags=["relecture"])],
    )
    handler = DefaultRequestHandler(agent_executor=Reviewer(), task_store=InMemoryTaskStore(), agent_card=card)
    return Starlette(routes=[*create_agent_card_routes(card), *create_jsonrpc_routes(handler, "/")])


WIRE: list[dict] = []


async def on_request(request: httpx.Request) -> None:
    body = request.content.decode() if request.content else ""
    WIRE.append({"dir": "->", "method": request.method, "url": str(request.url),
                 "a2a_version": request.headers.get("A2A-Version"), "body": json.loads(body) if body else None})


async def on_response(response: httpx.Response) -> None:
    await response.aread()
    WIRE.append({"dir": "<-", "status": response.status_code, "body": response.json()})


def relay_template(text: str, team_id: str, rnd: int, from_agent: str, to_agent: str) -> dict:
    """The M0 template (team_message.a2a), exactly as proposed in essai-a2a.md."""
    rid = f"{team_id}-r{rnd}-{from_agent}"
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "method": "SendMessage",
        "params": {
            "message": {
                "messageId": rid,
                "contextId": team_id,
                "role": "ROLE_USER",
                "parts": [{"text": text, "mediaType": "text/plain"}],
                "metadata": {"harnessLab": {"from": from_agent, "to": to_agent}},
            },
            "configuration": {"acceptedOutputModes": ["text/plain"]},
        },
    }


def relay_variant(text: str, context_id: str) -> dict:
    """A variant: UUIDs and richer metadata (numbers come back as floats)."""
    return {
        "jsonrpc": "2.0",
        "id": "r1-redacteur-relecteur",
        "method": "SendMessage",
        "params": {
            "message": {
                "messageId": str(uuid.uuid4()),
                "contextId": context_id,
                "role": "ROLE_USER",
                "parts": [{"text": text, "mediaType": "text/plain"}],
                "metadata": {"harnessLab": {"teamId": "t1", "round": 1, "fromAgent": "redacteur",
                                            "toAgent": "relecteur", "tokens": 12, "cut": False}},
            },
            "configuration": {"acceptedOutputModes": ["text/plain"]},
        },
    }


async def main() -> int:
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(build_app(port), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        await asyncio.sleep(0.05)
    base = f"http://127.0.0.1:{port}"
    ok = True
    async with httpx.AsyncClient(event_hooks={"request": [on_request], "response": [on_response]},
                                 headers={"A2A-Version": "1.0"}, trust_env=False) as client:
        card = (await client.get(f"{base}/.well-known/agent-card.json")).json()
        ok &= card.get("supportedInterfaces", [{}])[0].get("protocolVersion") == "1.0"

        draft = "Brouillon : le harnais ajoute des briques."
        raw = (await client.post(f"{base}/", json=relay_template(draft, "t1", 1, "redacteur", "relecteur"))).json()
        task = raw.get("result", {}).get("task", {})
        ok &= task.get("status", {}).get("state") == "TASK_STATE_COMPLETED" and task.get("contextId") == "t1"
        ok &= task.get("history", [{}])[0].get("messageId") == "t1-r1-redacteur"

        ctx = str(uuid.uuid4())
        raw = (await client.post(f"{base}/", json=relay_variant(draft, ctx))).json()
        task = raw.get("result", {}).get("task", {})
        ok &= task.get("status", {}).get("state") == "TASK_STATE_COMPLETED" and task.get("contextId") == ctx

        sdk = await create_client(agent=f"{base}", client_config=ClientConfig(streaming=False, httpx_client=client))
        msg = Message(message_id=str(uuid.uuid4()), role=Role.ROLE_USER, parts=[Part(text="Deuxième tour.")])
        async for chunk in sdk.send_message(SendMessageRequest(message=msg)):
            sdk_result = MessageToDict(chunk)
        ok &= "task" in sdk_result

    # The project's async client (AD-15 factory): httpx2, no trust_env, loopback reached
    # directly and never traced. Not loopback-only: M4 would add that hook.
    from harness_lab.net.factory import create_async_client
    from harness_lab.trace.scope import TraceScope

    async with create_async_client(lambda: TraceScope(), timeout=5.0) as factory_client:
        sdk = await create_client(agent=f"{base}", client_config=ClientConfig(streaming=False, httpx_client=factory_client))
        msg = Message(message_id=str(uuid.uuid4()), role=Role.ROLE_USER, parts=[Part(text="Par la fabrique.")])
        factory_result: dict = {}
        async for chunk in sdk.send_message(SendMessageRequest(message=msg)):
            factory_result = MessageToDict(chunk)
        ok &= factory_result.get("task", {}).get("status", {}).get("state") == "TASK_STATE_COMPLETED"
    server.should_exit = True
    thread.join(timeout=5)

    rss = None
    try:
        import psutil  # project dependency, present under `uv run`

        rss = round(psutil.Process().memory_info().rss / 2**20)
    except ImportError:
        pass
    sys.stdout.reconfigure(encoding="utf-8")  # the Windows console would mangle accents
    print(json.dumps({"ok": bool(ok), "factory_client": type(factory_client).__module__ + "." + type(factory_client).__name__, "import_s": round(IMPORT_S, 2), "rss_mib": rss,
                      "python": sys.version.split()[0], "wire": WIRE}, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
