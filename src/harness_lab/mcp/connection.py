"""One MCP connection, living on FastAPI's asyncio loop (AD-24).

A single long task enters `mcp.Client` (legacy `initialize` handshake, AD-15),
lists the tools, then serves a queue of operations (`call_tool`, `read_resource`,
`get_prompt`) until it is closed: anyio scopes are closed by the very task that opened
them. The worker thread reaches it through `call` or `operation`, i.e.
`run_coroutine_threadsafe(...).result(timeout)`.

S34 (AD-27): once the tools are published, `request_lists` lists the resources and the
prompts the server announces, beside the queue: a list that hangs or fails changes neither
the tools nor the server's state. The outcome lives here (`lists`), so it goes with the
connection.

HTTP requests leave from the transport's own writer task, which does not see
the caller's `TraceScope`: the connection holds the scope of the call in
progress (calls are serial), and the factory's hook reads it; a list, which may run at the
same time, is recognized by its JSON-RPC method (`_scope_of`), and the event stream the SDK
opens by itself, then opens again a second after a refusal, by its bare GET.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from collections.abc import Callable, Sequence
from contextlib import AsyncExitStack, suppress
from dataclasses import dataclass, field
from typing import Any, Literal

import anyio
import httpx2
from mcp import Client, StdioServerParameters
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError
from mcp_types import CallToolResult, TextContent, Tool
from mcp_types.jsonrpc import CONNECTION_CLOSED

from harness_lab.mcp.servers import McpServer
from harness_lab.messages import Message, msg
from harness_lab.net.factory import create_async_client
from harness_lab.net.guard import find_blocked
from harness_lab.tools.registry import ToolError, Unreachable
from harness_lab.trace.scope import TraceScope, current

CLOSE_TIMEOUT_S = 5.0  # the stdio transport itself waits 2 s, then kills the process tree
# S34: each of `resources/list` and `prompts/list`, apart from the connection's own delay.
LIST_TIMEOUT_S = 10.0
# S34: what the brick's card carries of a server's lists. An address or a name beyond its
# bound leaves its entry out (cut, it would name something else); a title or a description
# is cut.
MAX_ENTRIES, MAX_NAME, MAX_URI, MAX_DESCRIPTION, MAX_ARGUMENTS = 50, 200, 500, 500, 20
# The rows of a list, together: `bricks_changed` carries them each time a card changes.
MAX_LIST_CHARS = 40_000
STOP_POLL_S = 0.1  # how often an operation the user may stop looks at the stop

OPERATIONS = ("call_tool", "read_resource", "get_prompt")
PRIMITIVES = ("resources", "prompts")
_LIST_METHODS = frozenset({"resources/list", "prompts/list"})


class OperationStopped(Exception):
    """« Arrêter » while an operation waited for its answer: abandoned, the connection stays."""


@dataclass(frozen=True)
class PrimitiveLists:
    """S34: what is known of a server's resources and prompts. `state` is `None` before they
    are asked for. A list is `None` when the server does not announce it (`announced`) or
    when it failed (`errors`: its reason)."""

    state: Literal["listing", "ok", "error", "held"] | None = None
    announced: frozenset[str] = frozenset()
    resources: tuple[dict[str, Any], ...] | None = None
    prompts: tuple[dict[str, Any], ...] | None = None
    errors: dict[str, Message] = field(default_factory=dict)


def resource_rows(resources: Sequence[Any]) -> list[dict[str, Any]]:
    """The listed resources as the pages read them (the brick's card, the workshop)."""
    return [
        {
            "uri": str(r.uri),
            "name": r.name,
            "title": r.title,
            "mime_type": r.mime_type,
            "description": r.description,
        }
        for r in resources
    ]


def prompt_rows(prompts: Sequence[Any]) -> list[dict[str, Any]]:
    """The listed prompts as the pages read them (the brick's card, the workshop)."""
    return [
        {
            "name": p.name,
            "title": p.title,
            "description": p.description,
            "arguments": [
                {"name": a.name, "description": a.description, "required": bool(a.required)}
                for a in p.arguments or []
            ],
        }
        for p in prompts
    ]


def _cut(text: str | None, limit: int) -> str | None:
    return text if text is None or len(text) <= limit else text[: limit - 1] + "…"


def bounded_rows(rows: Sequence[dict[str, Any]]) -> tuple[dict[str, Any], ...]:
    """The first `MAX_ENTRIES` rows whose identifiers hold in their bounds, up to
    `MAX_LIST_CHARS` in all."""
    kept, size = [], 0
    for row in rows:
        arguments = row.get("arguments", [])
        if (
            not 0 < len(row.get("uri", "-")) <= MAX_URI
            or len(row["name"]) > MAX_NAME
            or len(arguments) > MAX_ARGUMENTS
            or any(len(a["name"]) > MAX_NAME for a in arguments)
        ):
            continue
        row = row | {
            "title": _cut(row["title"], MAX_NAME),
            "description": _cut(row["description"], MAX_DESCRIPTION),
        }
        if "mime_type" in row:
            row["mime_type"] = _cut(row["mime_type"], MAX_NAME)
        if "arguments" in row:
            row["arguments"] = [
                a | {"description": _cut(a["description"], MAX_DESCRIPTION)} for a in arguments
            ]
        size += len(json.dumps(row, ensure_ascii=False))
        if size > MAX_LIST_CHARS:
            break
        kept.append(row)
        if len(kept) == MAX_ENTRIES:
            break
    return tuple(kept)


def _leaf(exc: BaseException) -> BaseException:
    while isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        exc = exc.exceptions[0]
    return exc


def describe_error(exc: BaseException, timeout: float) -> Message:
    """AD-16: why a server could not be reached, a `Message` (French as a text), rendered
    in the session's language where it is shown or reinjected (languages 5/5)."""
    if (blocked := find_blocked(exc)) is not None:
        return Message("tools.network.blocked", cause=blocked)
    leaf = _leaf(exc)
    if isinstance(leaf, TimeoutError | httpx2.TimeoutException):
        return Message("mcp.error.timeout", timeout=f"{timeout:g}")
    if isinstance(leaf, httpx2.HTTPStatusError):
        return Message("mcp.error.http", status=leaf.response.status_code)
    if isinstance(leaf, httpx2.RequestError):
        return Message(
            "tools.network.unreachable", kind=type(leaf).__name__, host=leaf.request.url.host
        )
    if isinstance(leaf, MCPError):
        # The server's own words, kept on its card: bounded.
        return Message("mcp.error.refused_exchange", cause=_cut(str(leaf), MAX_DESCRIPTION))
    if isinstance(leaf, ConnectionError):  # raised here when the connection is gone
        return Message("mcp.error.closed")
    if isinstance(leaf, OSError):
        return Message("mcp.error.process", cause=leaf)
    # A list or a content the SDK refuses quotes each of its faults, the server's: bounded.
    cause = _cut(str(leaf), MAX_DESCRIPTION)
    return Message("mcp.error.failed", kind=type(leaf).__name__, cause=cause)


def result_text(result: CallToolResult, lang: str = "fr") -> str:
    """The text blocks' text; any other block is only named, in `lang` (the session's)."""
    parts = [
        block.text
        if isinstance(block, TextContent)
        else msg("mcp.block_not_shown", lang, type=block.type)
        for block in result.content
    ]
    return "\n".join(parts)


class McpConnection:
    def __init__(
        self,
        server: McpServer,
        loop: asyncio.AbstractEventLoop,
        *,
        connect_timeout: float,
        call_timeout: float,
        language: str = "fr",
        held: Callable[[], bool] | None = None,
        on_lists: Callable[[McpConnection], None] | None = None,
    ) -> None:
        """S34: `held()`, whether the demonstration keeps this server from being asked now,
        read just before each list; `on_lists(conn)`, on the loop, each time `lists` changes."""
        self.server = server
        self.language = language  # languages (1/5): the local server's, from the session
        self.loop = loop
        self.connect_timeout = connect_timeout
        self.call_timeout = call_timeout
        self.idle_scope = TraceScope(brick="mcp", component=server.component, origin="brick")
        self.scope = self.idle_scope  # read by the HTTP client's hook
        self._queue: asyncio.Queue[Any] = asyncio.Queue()
        self._ready: asyncio.Future[list[Tool]] | None = None
        self._task: asyncio.Task[None] | None = None
        self._calling = False  # a call is in progress: closing cancels it at once
        self._closed = False  # set on the loop by `aclose`: a closed one never opens
        self.lists = PrimitiveLists()  # S34: replaced whole, readable from any thread
        self._held = held or (lambda: False)
        self._on_lists = on_lists
        self._list_starter: asyncio.Task[None] | None = None  # kept: the loop holds it weakly
        self._client: Any = None
        self._list_tasks: Any = None  # the task group the lists run in, while connected

    # ---------- on the loop ----------

    def _transport(self, stack: AsyncExitStack) -> Any:
        if self.server.url is None:
            # Languages (1/5): the session's language, as the process's only argument.
            args = ["-m", "harness_lab.mcp.local_server", self.language]
            return StdioServerParameters(command=sys.executable, args=args)
        http = create_async_client(
            scope=lambda: self.scope,
            timeout=self.connect_timeout,
            headers=self.server.headers,
            auth=self.server.auth,
            scope_of=self._scope_of,
        )
        stack.push_async_callback(http.aclose)
        return streamable_http_client(self.server.url, http_client=http)

    def _scope_of(self, request: httpx2.Request) -> TraceScope | None:
        """S34: a list's request keeps the connection's own scope, whatever call is in
        progress; `None` for any other request (the call's scope applies). So does the event
        stream the SDK opens on its own: no call sent it. A GET with `Last-Event-ID` may be a
        call's answer resumed: it stays the call's."""
        if request.method == "GET" and "last-event-id" not in request.headers:
            return self.idle_scope
        if self.lists.state != "listing" or request.method != "POST":
            return None
        try:
            message = json.loads(request.content)
        except Exception:  # noqa: BLE001 - a stream not read, a body that is not JSON
            return None
        method = message.get("method") if isinstance(message, dict) else None
        return self.idle_scope if method in _LIST_METHODS else None

    async def _serve(self, ready: asyncio.Future[list[Tool]]) -> None:
        async with AsyncExitStack() as stack:
            transport = self._transport(stack)
            client = await stack.enter_async_context(Client(transport, mode="legacy", cache=None))
            listed = await client.list_tools()
            caps = client.server_capabilities
            self.lists = PrimitiveLists(
                announced=frozenset(p for p in PRIMITIVES if getattr(caps, p, None) is not None)
            )
            async with anyio.create_task_group() as tasks:
                self._client, self._list_tasks = client, tasks
                try:
                    ready.set_result(list(listed.tools))
                    await self._serve_queue(client)
                finally:
                    self._list_tasks = None
                    tasks.cancel_scope.cancel()  # a list under way never delays the closing

    async def _serve_queue(self, client: Any) -> None:
        """The operations, one at a time, until `None`. One whose caller gave up is abandoned
        (S34): the next does not wait for its delay."""
        while (item := await self._queue.get()) is not None:
            operation, arguments, scope, future = item
            if future.done():  # given up before its turn: never sent
                continue
            self.scope = scope
            self._calling = True
            abandon = anyio.CancelScope()

            def given_up(done: asyncio.Future[Any], scope: Any = abandon) -> None:
                if done.cancelled():
                    scope.cancel()

            future.add_done_callback(given_up)
            with abandon:
                try:
                    with anyio.fail_after(self.call_timeout):
                        result = await getattr(client, operation)(*arguments)
                except Exception as exc:  # noqa: BLE001 - handed to the caller
                    if not future.done():
                        future.set_exception(exc)
                except BaseException:  # cancelled while calling: the caller must not wait
                    if not future.done():
                        future.set_exception(ConnectionError("connexion fermée"))
                    raise
                else:
                    if not future.done():
                        future.set_result(result)
                finally:
                    self.scope = self.idle_scope
                    self._calling = False

    # ----- S34: the resources and the prompts, listed beside the queue -----

    def _set_lists(self, lists: PrimitiveLists) -> None:
        self.lists = lists
        if self._on_lists is not None:
            self._on_lists(self)

    def _start_lists(self) -> None:
        """On the loop: list what the server announces, unless it is done or under way."""
        if self._list_tasks is None or self.lists.state not in (None, "held"):
            return
        self._set_lists(PrimitiveLists("listing", self.lists.announced))
        self._list_starter = self.loop.create_task(self._spawn_lists())

    async def _spawn_lists(self) -> None:
        """From a task, never from the loop's callback: with `sniffio` installed (an optional
        extra brings it), anyio only knows its event loop inside a task."""
        if self._list_tasks is not None:  # else closed meanwhile
            self._list_tasks.start_soon(self._list_primitives)

    async def _list_primitives(self) -> None:
        announced = self.lists.announced
        found: dict[str, tuple[dict[str, Any], ...]] = {}
        errors: dict[str, Message] = {}
        for name, rows in (("resources", resource_rows), ("prompts", prompt_rows)):
            if name not in announced:
                continue
            if self._held():  # read again before each request: nothing leaves meanwhile
                self._set_lists(PrimitiveLists("held", announced))
                return
            try:
                with anyio.fail_after(LIST_TIMEOUT_S):
                    listed = await getattr(self._client, f"list_{name}")()  # the first page
                found[name] = bounded_rows(rows(getattr(listed, name)))
            except Exception as exc:  # noqa: BLE001 - said on the card, the rest goes on
                errors[name] = describe_error(exc, LIST_TIMEOUT_S)
        self._set_lists(
            PrimitiveLists("error" if errors else "ok", announced, **found, errors=errors)
        )

    async def _run(self, ready: asyncio.Future[list[Tool]]) -> None:
        error: BaseException = ConnectionError("connexion fermée")
        try:
            await self._serve(ready)
        except Exception as exc:  # noqa: BLE001 - becomes a state (AD-16)
            error = exc
        finally:
            if not ready.done():
                ready.set_exception(error)
            self._fail_queued(error)

    def _fail_queued(self, error: BaseException) -> None:
        """The calls left behind fail at once."""
        while not self._queue.empty():
            item = self._queue.get_nowait()
            if item is not None and not item[3].done():
                item[3].set_exception(error)

    async def start(self) -> list[Tool]:
        """Connect and list the tools, within `connect_timeout`. Raises on failure."""
        if self._closed:  # closed before this first step: nothing is launched
            raise ConnectionError("connexion fermée")
        ready = self._ready = self.loop.create_future()
        self._task = asyncio.create_task(self._run(ready))

        def ended(_: asyncio.Task[None]) -> None:
            """Closed before its first step, the task never enters `_run`, whose `finally`
            settles `ready`: without this, `start` would wait its whole delay for nothing.
            Nor does it empty the queue: a call already there would wait as long."""
            if not ready.done():
                ready.set_exception(ConnectionError("connexion fermée"))
            self._fail_queued(ConnectionError("connexion fermée"))

        self._task.add_done_callback(ended)
        try:
            return await asyncio.wait_for(asyncio.shield(self._ready), self.connect_timeout)
        except BaseException:
            await self.aclose()
            raise

    async def aclose(self) -> None:
        """Close the connection: a pending connection or call is cancelled, an idle one
        ends cleanly. Before `start`, it will not open."""
        self._closed = True
        task = self._task
        if task is None or task.done():
            return
        if self._calling or (self._ready is not None and not self._ready.done()):
            task.cancel()
        else:
            self._queue.put_nowait(None)
        try:
            await asyncio.wait_for(asyncio.shield(task), CLOSE_TIMEOUT_S)
        except (Exception, asyncio.CancelledError):
            task.cancel()
            with suppress(Exception, asyncio.CancelledError):
                await task

    async def _submit(self, operation: str, arguments: tuple[Any, ...], scope: TraceScope) -> Any:
        if self._task is None or self._task.done():
            raise ConnectionError("connexion fermée")
        future = self.loop.create_future()
        self._queue.put_nowait((operation, arguments, scope, future))
        return await future

    # ---------- from any other thread ----------

    def request_lists(self) -> None:
        """S34: list the resources and the prompts, or list them again after they were held.
        No effect while they are listed, once they are, nor on a closed connection."""
        with suppress(RuntimeError):  # the loop is shutting down
            self.loop.call_soon_threadsafe(self._start_lists)

    def operation(
        self,
        operation: str,
        *arguments: Any,
        scope: TraceScope | None = None,
        stopped: Callable[[], bool] | None = None,
    ) -> Any:
        """`call_tool(name, arguments)`, `read_resource(uri)` or `get_prompt(name, arguments)`,
        as the server answered it (an `isError` result included); raises what it raised
        (`MCPError` for a JSON-RPC error answer, `TimeoutError`, `ConnectionError`…). `scope`:
        what its requests are traced with (the connection's own by default). S34, `stopped()`:
        read while waiting; true, the operation is abandoned (`OperationStopped`), the
        connection stays open."""
        assert operation in OPERATIONS
        submitted = asyncio.run_coroutine_threadsafe(
            self._submit(operation, arguments, scope or self.idle_scope), self.loop
        )
        deadline = time.monotonic() + self.call_timeout + 1
        try:
            while stopped is not None and not submitted.done():
                if stopped():
                    raise OperationStopped
                if time.monotonic() >= deadline:
                    break
                with suppress(TimeoutError):
                    submitted.exception(STOP_POLL_S)
            return submitted.result(max(0.0, deadline - time.monotonic()))
        except BaseException:
            submitted.cancel()
            raise

    def call(self, name: str, arguments: dict[str, Any], lang: str = "fr") -> str:
        """Call `name` on the worker thread. `is_error` → `ToolError`; transport or delay →
        `Unreachable`, both keyed; `lang` (the session's) writes what the result adds."""
        try:
            result = self.operation("call_tool", name, arguments, scope=current())
        except MCPError as exc:
            if exc.code == CONNECTION_CLOSED:
                raise Unreachable(describe_error(exc, self.call_timeout)) from None
            # A JSON-RPC error answer (invalid arguments, unknown tool): the server is there.
            raise ToolError("mcp.error.call_refused", cause=exc.message) from None
        except Exception as exc:  # noqa: BLE001 - AD-16
            raise Unreachable(describe_error(exc, self.call_timeout)) from None
        if result.is_error:
            text = result_text(result, lang)
            raise ToolError(
                Message("common.verbatim", text=text) if text else Message("mcp.error.no_detail")
            )
        return result_text(result, lang)

    def close(self, wait: bool = True) -> None:
        """Close from another thread; `wait` bounds the wait (never on the loop's own thread)."""
        if self.loop.is_closed():
            return
        try:
            closing = asyncio.run_coroutine_threadsafe(self.aclose(), self.loop)
        except RuntimeError:  # the loop is shutting down
            return
        if not wait:
            return
        with suppress(Exception):
            closing.result(CLOSE_TIMEOUT_S + 1)
