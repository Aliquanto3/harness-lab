"""S34 (AD-27): the resources and the prompts of the MCP brick's servers, kept out of
`app_session.py` (`AppSession` inherits them).

The model chooses the tools; only the user joins a resource to a message or asks for a prompt.
A resource is a third party's text: its address must be one the server listed, nothing leaves
towards a public server while the trapped document is open, it is bounded like a tool's result,
a binary one is refused, and the guardrails read exactly what enters the context. It stays apart
from the message everywhere (turn, replay, history, resend): the RAG searches with the message
alone. A prompt is a text handed to the page: the session sends nothing.

The mixin reads the session's own state (`_lock`, `_mcp_conns`, `_cancel`, `_t`...): it is only
ever used through `AppSession`.
"""

from __future__ import annotations

import re
import time
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

from harness_lab.context.render import visible_text
from harness_lab.mcp.connection import (
    MAX_NAME,
    McpConnection,
    OperationStopped,
    PrimitiveLists,
    describe_error,
)
from harness_lab.mcp.lab import error_kind
from harness_lab.messages import Message
from harness_lab.models.engine import CancelToken
from harness_lab.session.refused import SendRefused
from harness_lab.trace.scope import current, scoped

RESOURCE, PROMPT = "mcp_resource", "mcp_prompt"  # their sources in the security journal
_NOT_LISTED = {
    "resources": ("session.mcp_lab.no_resources", "session.mcp_lab.unknown_resource", "uri"),
    "prompts": ("session.mcp_lab.no_prompts", "session.mcp_lab.unknown_prompt", "prompt"),
}
_IDENTIFIER = {"resources": "uri", "prompts": "name"}
_USERINFO = re.compile(r"^([^:/?#]+://)[^/]*@")
# Control characters, and those that reverse or break a displayed line.
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\u202a-\u202e\u2066-\u2069]")


@dataclass(frozen=True)
class AttachmentRef:
    """What the page asks for: a resource, by its server and its address."""

    server: str
    uri: str


@dataclass(frozen=True)
class Attachment:
    """A resource joined to a message. `text` is `None` until it is read; then its header and
    its bounded content, before any guardrail masked it (a replay checks it again)."""

    server: str
    uri: str
    label_text: str
    network: bool
    mime_type: str | None = None
    tokens: int = 0
    estimated: bool = False
    truncated: dict[str, Any] | None = None
    text: str | None = None

    def named(self) -> dict[str, str]:
        return {"server": self.server, "uri": self.uri, "label_text": self.label_text}


@dataclass(frozen=True)
class ExchangeAttachment:
    """A resource as the history keeps it: the text the model read, guardrails applied."""

    server: str
    uri: str
    network: bool
    text: str


class PrimitiveRefused(SendRefused):
    """A resource or a prompt refused. `entry`, when it is a security decision: its line of
    the security journal (`source, name, decision, reason`), written once `_lock` is free."""

    def __init__(self, reason: str, entry: tuple[str, str, str, str] | None = None) -> None:
        super().__init__(reason)
        self.entry = entry


class PromptFailed(Exception):
    """The server did not give the prompt (delay, connection lost, an error answered)."""

    def __init__(self, reason_text: str) -> None:
        super().__init__(reason_text)
        self.reason_text = reason_text


def journal_address(uri: str) -> str:
    """`uri` for the security journal: no credentials, query nor fragment, which may hold a
    secret, and a `data:` address without its content."""
    uri = _CONTROL.sub("", uri)
    if uri[:5].lower() == "data:":
        return "data:…"
    uri = _USERINFO.sub(r"\1", uri)
    head, found, rest = uri.partition("://")
    if not found:
        head, found, rest = uri.partition(":")
    if re.search(r":.*@", rest):  # a password whose identifier holds a `/`, or no `//`
        return f"{head}{found}…"
    clean = re.split(r"[?#]", uri, maxsplit=1)[0]
    scheme, found, rest = clean.partition("://")
    port = rest.split("/", 1)[0].rpartition("]")[2].partition(":")[2]
    if found and port and not port.isdigit():  # a password cut at its own `?` or `#`
        return f"{scheme}://…"
    return clean


class McpPrimitives:
    # ---------- the lists, on the brick's card ----------

    def _mcp_held(self, server: Any) -> bool:
        """With the trapped document open, nothing leaves towards a public server (the rule of
        `_hold_network`): the demonstration holds the request, no protection blocks it."""
        return server.network and self._trap_document

    def _mcp_lists_changed(self, conn: McpConnection) -> None:
        """On the loop: a server's lists changed; the card follows, from the worker."""

        def show() -> None:
            with self._lock:
                current = self._mcp_conns.get(conn.server.id) is conn
            if current:  # else closed meanwhile: its lists went with it
                self._emit_bricks()

        try:
            self._executor.submit(show)
        except RuntimeError:  # the session is closing
            pass

    def _resume_mcp_lists(self) -> None:
        """The configuration changed: the lists the trapped document held are asked for."""
        with self._lock:
            held = self._trap_document
            conns = list(self._mcp_conns.values())
        if not held:
            for conn in conns:
                if conn.lists.state is not None:  # `None`: its tools are not applied yet
                    conn.request_lists()

    def _primitives_option(self, server: Any) -> dict[str, Any]:
        """The four fields of a server's option (`BrickOption`), read on its connection only."""
        with self._lock:
            conn = self._mcp_conns.get(server.id)
            ready = self._mcp_state.get(server.id, ("",))[0] == "available"
            held = self._mcp_held(server)
        connected = conn is not None and ready
        lists = conn.lists if connected else PrimitiveLists()
        state, text = lists.state, None
        if connected and held:  # the lists already received stay shown
            state = "held"
        elif connected and state in (None, "held"):  # about to be asked for
            state = "listing"
        if state == "held":
            text = Message("session.mcp.trap_held", server=self._mcp_label(server.id))
        elif state == "listing":
            text = Message("session.mcp.listing", server=self._mcp_label(server.id))
        elif state == "error":
            text = " ".join(
                self._list_failed(server.id, kind, cause).render(self._language)
                for kind, cause in lists.errors.items()
            )
        return {
            "primitives_state": state,
            "primitives_text": text,
            "resources": None if lists.resources is None else list(lists.resources),
            "prompts": None if lists.prompts is None else list(lists.prompts),
        }

    def _list_failed(self, server_id: str, kind: str, cause: Message) -> Message:
        return Message(
            f"session.mcp.list_failed.{kind}", server=self._mcp_label(server_id), cause=cause
        )

    # ---------- the checks, in their order ----------

    def _mcp_known(self, server_id: str) -> None:
        """`KeyError` for a server the brick does not have (GitHub is the workshop's only)."""
        if server_id not in self._mcp_servers or server_id == "github":
            raise KeyError(server_id)

    def _mcp_listed(
        self, effective: frozenset[str], server_id: str, kind: str, wanted: str
    ) -> tuple[McpConnection, dict[str, Any]]:
        """Under `_lock`: the connection and the listed row of a resource or a prompt, or
        `PrimitiveRefused`: the network held, then the brick, the server and its lists, then
        the identifier, strictly one the server listed."""
        self._mcp_known(server_id)
        server, label = self._mcp_servers[server_id], self._mcp_label(server_id)
        if self._mcp_held(server):
            raise PrimitiveRefused(Message("session.mcp.trap_held", server=label))
        if "mcp" not in effective:
            raise PrimitiveRefused(Message("session.mcp.brick_off"))
        conn = self._mcp_conns.get(server_id)
        state = self._mcp_state.get(server_id, ("",))[0]
        if server_id not in self._mcp_enabled or conn is None or state != "available":
            raise PrimitiveRefused(Message("session.mcp.server_off", server=label))
        lists = conn.lists
        if lists.state not in ("ok", "error"):
            raise PrimitiveRefused(Message("session.mcp.listing", server=label))
        nothing, unknown, variable = _NOT_LISTED[kind]
        if kind not in lists.announced:
            raise PrimitiveRefused(Message(nothing, server=label))
        if kind in lists.errors:
            raise PrimitiveRefused(self._list_failed(server_id, kind, lists.errors[kind]))
        for row in getattr(lists, kind) or ():
            if row[_IDENTIFIER[kind]] == wanted:
                return conn, row
        source = RESOURCE if kind == "resources" else PROMPT
        shown = journal_address(wanted) if source == RESOURCE else _CONTROL.sub("", wanted)
        reason = self._t(unknown, server=label, **{variable: shown})
        raise PrimitiveRefused(
            Message(unknown, server=label, **{variable: wanted}),
            (source, f"{server_id}__{shown}", "deny", reason),
        )

    def _checked_attachments(
        self, effective: frozenset[str], asked: Sequence[AttachmentRef | Attachment]
    ) -> tuple[Attachment, ...]:
        """Under `_lock`: what the turn joins. A resource already read keeps its text: it is
        never read again, whatever its server became."""
        joined = []
        for item in asked:
            if isinstance(item, Attachment) and item.text is not None:
                joined.append(item)
                continue
            _, row = self._mcp_listed(effective, item.server, "resources", item.uri)
            joined.append(
                Attachment(
                    item.server,
                    item.uri,
                    row["title"] or row["name"] or item.uri,
                    self._mcp_servers[item.server].network,
                )
            )
        return tuple(joined)

    def _journal_refusal(self, refused: PrimitiveRefused) -> None:
        """Never under `_lock` (`_record_security`)."""
        if refused.entry is not None:
            self._record_security(*refused.entry, in_scenario=True)

    # ---------- the turn: a resource read, then checked ----------

    def _join_attachments(
        self,
        turn_id: str,
        step: int,
        attachments: tuple[Attachment, ...],
        effective: frozenset[str],
        cancel: CancelToken,
    ) -> tuple[str | None, int, tuple[str, ...]]:
        """The turn's resources read, then passed to the guardrails, before the RAG and any
        call. Returns the status that ends the turn (`error`, `cancelled`, `blocked`) or
        `None`, the steps numbered and the texts for the context. A failure ends the turn: the
        message never leaves without its resource."""
        joined = list(attachments)
        for i, item in enumerate(attachments):
            step += 1
            status, joined[i] = self._read_attachment(f"{turn_id}.main.s{step}", item, cancel)
            if status != "ok":
                return status, step, ()
            with self._lock:  # what a replay or a resend joins again, unread
                if self._last is not None and self._last.turn_id == turn_id:
                    self._last = self._last._replace(attachments=tuple(joined))
        texts = [item.text or "" for item in joined]
        if "guardrails" in effective:
            for i, text in enumerate(texts):
                texts[i], blocked = self._guardrail_check(turn_id, "resource", text, long=True)
                if blocked:
                    return "blocked", step, ()
        self._turn_attachments = tuple(
            ExchangeAttachment(item.server, item.uri, item.network, text)
            for item, text in zip(joined, texts, strict=True)
        )
        return None, step, tuple(texts)

    def _read_attachment(
        self, step_id: str, item: Attachment, cancel: CancelToken
    ) -> tuple[str, Attachment]:
        """One resource, as a step with its pair of events: `resources/read`, or the text
        already read (`reused`). Returns `ok`, `error` or `cancelled`."""
        journal = self._journal()
        component = f"mcp.{item.server}"
        started = time.monotonic()
        reused = item.text is not None
        status, error_text, lost = "ok", None, None
        with scoped(step_id=step_id, brick="mcp", component=component, trigger="user"):
            journal.emit("mcp_resource_started", item.named())
            try:
                if not reused:
                    item = self._read_resource(item, cancel)
            except OperationStopped:
                status, error_text = "cancelled", Message("session.mcp_lab.stopped")
                stopped = Message("security.primitives.stopped")
                self._record_primitive(RESOURCE, item.server, item.uri, "cancelled", stopped)
            except PrimitiveRefused as refused:  # the server changed since the message left
                status, error_text = "error", refused.reason_text
                self._journal_refusal(refused)
            except Exception as exc:  # noqa: BLE001 - AD-16: the turn ends, said
                status = "error"
                error_text, lost = self._primitive_failure(exc)
                # The journal never quotes the server: its error may name what was asked.
                failed = Message("security.primitives.failed")
                self._record_primitive(RESOURCE, item.server, item.uri, "error", failed)
            else:
                if not reused:
                    done = Message("security.primitives.resource_read")
                    self._record_primitive(RESOURCE, item.server, item.uri, "allow", done)
            read = status == "ok"
            journal.emit(
                "mcp_resource_ended",
                item.named()
                | {
                    "status": status,
                    "error_text": error_text,
                    "mime_type": item.mime_type,
                    "tokens": item.tokens if read else None,
                    "estimated": item.estimated,
                    "truncated": item.truncated,
                    "reused": reused,
                    "duration_ms": max(0, round((time.monotonic() - started) * 1000)),
                },
            )
            if status == "error":
                self._error(
                    Message("session.mcp.resource_failed", label=item.label_text),
                    error_text or "",
                    Message("session.mcp.resource_effect"),
                )
        if lost is not None:
            self._mcp_lost(lost, error_text)
        return status, item

    def _read_resource(self, item: Attachment, cancel: CancelToken) -> Attachment:
        """The checks again (a server is switched off or reconnected at any time), then the
        read. The text is cleaned and bounded before the guardrails: they read what enters the
        context, and what exceeds the bound never enters it."""
        effective = self._effective()
        with self._lock:
            conn, _ = self._mcp_listed(effective, item.server, "resources", item.uri)
        result = self._mcp_operation(conn, cancel, "read_resource", item.uri)
        texts, mime_type = [], None
        for content in result.contents:
            mime = (getattr(content, "mime_type", None) or "")[:MAX_NAME] or None
            mime_type = mime_type or mime
            text = getattr(content, "text", None)
            if not isinstance(text, str):
                size = len(getattr(content, "blob", "") or "") * 3 // 4
                reason = Message("session.mcp.resource_binary", mime=mime or "?", size=size)
                raise PrimitiveRefused(
                    reason, self._primitive_entry(RESOURCE, item.server, item.uri, "deny", reason)
                )
            texts.append(text)
        text = visible_text("\n\n".join(texts))
        if not text:
            raise _Unusable(Message("session.mcp.resource_empty"))
        bounded, truncated = self._bound_result(text)
        header = Message(
            "session.mcp.resource_header", uri=item.uri, server=self._mcp_label(item.server)
        )
        full = visible_text(f"{header.render(self._language)}\n{bounded}")
        tokens, estimated = self._count_tokens(full)
        return replace(
            item,
            mime_type=mime_type,
            tokens=tokens,
            estimated=estimated,
            truncated=truncated,
            text=full,
        )

    def _mcp_operation(
        self, conn: McpConnection, cancel: CancelToken, operation: str, *arguments: Any
    ) -> Any:
        """The answer of the server; « Arrêter » abandons it at once (`OperationStopped`)."""
        scope = replace(current(), origin="brick")
        try:
            result = conn.operation(
                operation, *arguments, scope=scope, stopped=lambda: cancel.cancelled
            )
        except OperationStopped:
            raise
        except Exception as exc:  # noqa: BLE001 - AD-16: said, with the connection if it is gone
            gone = error_kind(exc) in ("lost", "unreachable", "guard_blocked")
            raise _Unusable(
                describe_error(exc, self.cfg.mcp_call_timeout_s), conn if gone else None
            ) from exc
        if cancel.cancelled:
            raise OperationStopped
        return result

    def _primitive_failure(self, exc: Exception) -> tuple[Message, McpConnection | None]:
        """Why the server gave nothing, and its connection when it is gone (a delay or an
        error it answered leaves it available)."""
        if isinstance(exc, _Unusable):
            return exc.reason, exc.lost
        return describe_error(exc, self.cfg.mcp_call_timeout_s), None

    def _mcp_lost(self, conn: McpConnection, reason_text: str | None) -> None:
        self._mcp_failed(conn.server.id, reason_text, conn)
        self._emit_architecture()
        self._emit_bricks()

    def _primitive_entry(
        self, source: str, server_id: str, name: str, decision: str, reason: str
    ) -> tuple[str, str, str, str]:
        shown = journal_address(name) if source == RESOURCE else _CONTROL.sub("", name)
        return source, f"{server_id}__{shown}", decision, str(self._text(reason))

    def _record_primitive(
        self, source: str, server_id: str, name: str, decision: str, reason: str
    ) -> None:
        self._record_security(
            *self._primitive_entry(source, server_id, name, decision, reason), in_scenario=True
        )

    def _primitive_label_text(self, source: str, name: str) -> str:
        """The security journal's label of a resource or a prompt."""
        server_id, _, rest = name.partition("__")
        key = "security.resource_name" if source == RESOURCE else "security.prompt_name"
        return self._t(key, name=rest, server=self._mcp_label(server_id))

    # ---------- the trifecta ----------

    def _attached_servers(self) -> tuple[str, ...]:
        """The public servers whose resource the model still reads: in the history, the short
        memory on. Switching the server off changes nothing; clearing the conversation does."""
        with self._lock:
            if "short_memory" not in self._wanted:
                return ()
            return tuple(
                sorted({a.server for ex in self._history for a in ex.attachments if a.network})
            )

    def _emit_attached(self) -> None:
        """After the history changed: the cards again, only when that set did. Never under
        `_lock`."""
        if self._attached_servers() != self._attached_shown:
            self._emit_bricks()

    # ---------- a prompt, for the page ----------

    def mcp_prompt(self, server_id: str, prompt: str, arguments: dict[str, str]) -> dict[str, Any]:
        """Class (b), accepted in `idle` only: the text of a prompt its server fills, for the
        input. Nothing goes to the model nor to the history. The session is in `turn`
        meanwhile: no send, scenario nor second prompt slips between the checks and the answer.
        `KeyError` for an unknown server, `SendRefused`, or `PromptFailed` when the server
        gives nothing."""
        self._mcp_known(server_id)
        self._wait_mcp_connections()
        effective = self._effective()
        try:
            with self._memory_lock, self._lock:
                if self._engine is None or self.state != "idle" or self.reason_text:
                    raise SendRefused(self._refusal_reason())
                self._mcp_filled(effective, server_id, prompt, arguments)
                cancel = self._cancel = CancelToken()
                self.state = "turn"
                self.reason_text = Message(
                    "session.mcp.prompt_running",
                    prompt=prompt,
                    server=self._mcp_label(server_id),
                )
            self._emit_state()
            self._abandon_prefill()  # it holds the worker the prompt runs on
            # On the worker: the only thread that loads the guardrails' models.
            work = self._executor.submit(
                self._run_mcp_prompt, server_id, prompt, dict(arguments), cancel
            )
            return work.result()
        except PrimitiveRefused as refused:
            self._journal_refusal(refused)
            raise

    def _mcp_filled(
        self, effective: frozenset[str], server_id: str, prompt: str, arguments: dict[str, str]
    ) -> tuple[McpConnection, dict[str, str]]:
        """Under `_lock`: the connection and the arguments the server gets: those the prompt
        announces, never another."""
        conn, row = self._mcp_listed(effective, server_id, "prompts", prompt)
        for argument in row["arguments"]:
            if argument["required"] and not arguments.get(argument["name"], "").strip():
                raise PrimitiveRefused(
                    Message(
                        "session.mcp_lab.missing_argument",
                        prompt=prompt,
                        argument=argument["name"],
                    )
                )
        names = [a["name"] for a in row["arguments"]]
        return conn, {name: arguments[name] for name in names if name in arguments}

    def _run_mcp_prompt(
        self, server_id: str, prompt: str, arguments: dict[str, str], cancel: CancelToken
    ) -> dict[str, Any]:
        reason, lost = None, None
        try:
            with scoped(brick="mcp", component=f"mcp.{server_id}", trigger="user"):
                try:
                    return self._fetch_prompt(server_id, prompt, arguments, cancel)
                except SendRefused:
                    raise
                except OperationStopped:
                    reason = Message("session.mcp.prompt_cancelled", prompt=prompt)
                    stopped = Message("security.primitives.stopped")
                    raise PrimitiveRefused(
                        reason,
                        self._primitive_entry(PROMPT, server_id, prompt, "cancelled", stopped),
                    ) from None
                except Exception as exc:  # noqa: BLE001 - the server's failure, a 502
                    reason, lost = self._primitive_failure(exc)
                    failed = Message("security.primitives.failed")
                    self._record_primitive(PROMPT, server_id, prompt, "error", failed)
                    raise PromptFailed(reason) from None
        finally:
            with self._lock:
                self._cancel = None
            self._set_state(*self._rest_state())
            if lost is not None:
                self._mcp_lost(lost, reason)

    def _fetch_prompt(
        self, server_id: str, prompt: str, arguments: dict[str, str], cancel: CancelToken
    ) -> dict[str, Any]:
        effective = self._effective()
        with self._lock:  # the checks again: the server may have left meanwhile
            conn, filled = self._mcp_filled(effective, server_id, prompt, arguments)
        result = self._mcp_operation(conn, cancel, "get_prompt", prompt, filled)
        texts = [getattr(m.content, "text", None) for m in result.messages]
        not_text = Message("session.mcp.prompt_not_text", prompt=prompt)
        if any(not isinstance(text, str) for text in texts):
            raise PrimitiveRefused(
                not_text, self._primitive_entry(PROMPT, server_id, prompt, "deny", not_text)
            )
        text = visible_text("\n\n".join(texts))
        if not text:
            raise PrimitiveRefused(
                not_text, self._primitive_entry(PROMPT, server_id, prompt, "error", not_text)
            )
        text, truncated = self._bound_result(text)
        self._record_primitive(
            PROMPT, server_id, prompt, "allow", Message("security.primitives.prompt_read")
        )
        warnings: list[str] = []
        if "guardrails" in effective:
            # Whole, now: once in the input, it leaves as a message, read in part only.
            text, blocked = self._guardrail_check(None, "prompt", text, long=True, said=warnings)
            if blocked:
                raise PrimitiveRefused(Message("session.mcp.prompt_blocked", prompt=prompt))
        if cancel.cancelled:
            raise PrimitiveRefused(Message("session.mcp.prompt_cancelled", prompt=prompt))
        tokens, estimated = self._count_tokens(text)
        return {
            "server": server_id,
            "prompt": prompt,
            "text": text,
            "tokens": tokens,
            "estimated": estimated,
            "truncated": truncated,
            "warning_text": " ".join(warnings) or None,
        }


class _Unusable(Exception):
    """The server gave nothing to join. `lost`: its connection, when it is gone."""

    def __init__(self, reason: Message, lost: McpConnection | None = None) -> None:
        super().__init__(reason)
        self.reason, self.lost = reason, lost
