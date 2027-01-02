"""The application session: single writer of state, one worker thread (AD-3, AD-24).

It loads the model found by the diagnostic, then runs turns: freeze a
`TurnState` (AD-17), render the prompt through the model's own template with
the effective bricks' segments, attribute its tokens, refuse an overflowing
call, stream the completion, and emit the counter and gauge figures. It alone
holds the bricks' `wanted`, the system prompt and the history (AD-3), and
computes availability in one place (AD-12). Nothing crosses its boundary as an
exception (AD-16).
"""

from __future__ import annotations

import asyncio
import base64
import bisect
import datetime
import hashlib
import importlib.util
import inspect
import json
import logging
import math
import random
import re
import secrets
import sys
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from dataclasses import asdict, dataclass, field, replace
from functools import partial
from itertools import accumulate
from pathlib import Path, PurePosixPath
from typing import Any, Literal, NamedTuple

import httpx
import yaml
from mcp.shared.exceptions import MCPError
from pydantic import SecretStr

from harness_lab import (
    __version__,
    config,
    extras,
    glossary,
    greenops,
    permissions,
    security_challenges,
)
from harness_lab import memo as memo_md
from harness_lab import memory as memory_file
from harness_lab.agent_eval.cases import AgentCase
from harness_lab.agent_eval.runs import Run
from harness_lab.agents import AgentRole, load_agent_roles
from harness_lab.bricks.contract import (
    BrickContent,
    BrickDeclaration,
    Component,
    ExplanationSection,
    load_brick_content,
    load_default_system_prompt,
)
from harness_lab.bricks.registry import BRICKS, check_panel_groups, check_unique_ids
from harness_lab.cloud import (
    active_model,
    chat_fields,
    fill,
    load_cloud_content,
)
from harness_lab.compression import headroom_adapter
from harness_lab.compression.port import (
    CompressionContent,
    Compressor,
    load_compression_content,
)
from harness_lab.config import (
    DEFAULT_WINDOW,
    MAX_RESERVE,
    MIN_REASONING_BUDGET,
    WINDOW_CHOICES,
    CloudModel,
    EmbeddingModel,
    ModelFile,
    RerankerModel,
    output_reserve,
)
from harness_lab.context.render import (
    RenderedChat,
    RenderedContext,
    reasoning_wrap,
    render_chat_body,
    render_context,
    verbatim,
    with_total,
    writes_empty_reasoning,
)
from harness_lab.context.segments import (
    CompressedFrom,
    Joined,
    Part,
    Segment,
    SegmentKind,
    SegmentLabels,
    load_labels,
)
from harness_lab.context.window import (
    bound_fr,
    gauge,
    kv_fr,
    read_seconds,
    read_time_fr,
    seen_prefix,
    window_for,
)
from harness_lab.greenops import Impact, LocalMeter, Measure
from harness_lab.guardrails import availability as guardrails_availability
from harness_lab.guardrails.availability import model_installed
from harness_lab.guardrails.manager import GuardrailsManager
from harness_lab.guardrails.pii import LABELS as PII_LABELS
from harness_lab.hooks import (
    ALLOWED,
    AUDIT,
    CONFIDENTIAL,
    DEMO_HOOKS,
    Hook,
    HookContext,
    HookPoint,
    HookResult,
    HooksContent,
    hidden,
    host,
    load_hooks_content,
    rule_text,
)
from harness_lab.mcp import (
    architecture_server,  # V1.2 story 20
    github_auth,
)
from harness_lab.mcp import lab as mcp_lab
from harness_lab.mcp import snapshot as mcp_snapshot
from harness_lab.mcp.connection import (
    CLOSE_TIMEOUT_S,
    McpConnection,
    describe_error,
    prompt_rows,
    resource_rows,
    result_text,
)
from harness_lab.mcp.policy import RULES, ToolPolicy
from harness_lab.mcp.security_log import JournalEntry, SecurityJournal
from harness_lab.mcp.servers import McpContent, load_mcp_content, mcp_servers
from harness_lab.messages import (
    KeyedError,
    Lazy,
    Message,
    in_language,
    join,
    load_messages,
    missing_extra,
    msg,
    number,
    render,
    said,
    sentence,
)
from harness_lab.models import catalog as model_catalog
from harness_lab.models import discovery as discovery_module
from harness_lab.models import download as download_module
from harness_lab.models import embedding as embedding_module
from harness_lab.models import gguf_meta
from harness_lab.models import other_models as other_models_module
from harness_lab.models import probe as probe_module
from harness_lab.models import reranker as reranker_module
from harness_lab.models.candidates import distribution, draw_index, dropped_by
from harness_lab.models.capabilities import (
    NO_TOOL_PARSER_FR,
    Capabilities,
    ChannelSplitter,
    capabilities_for,
    cloud_capabilities,
    reasoning_mode,
    reasoning_window_fr,
    tool_call_tags,
)
from harness_lab.models.cloud_api import create_cloud_engine
from harness_lab.models.cloud_base import (
    effective_pricing,
    emit_spend,
    reset_conversation_spend,
    restore_conversation_spend,
    session_cap_error,
    snapshot_conversation_spend,
    usd_price_fr,
)
from harness_lab.models.cloud_embedding import CloudEmbedder, key_refusal
from harness_lab.models.embedding import Embedder, EmbedderRefused
from harness_lab.models.engine import (
    DEFAULT_SAMPLING,
    SAMPLING_BOUNDS,
    CancelToken,
    Engine,
    EngineMetadata,
    EngineSnapshot,
    Fragment,
    LlamaCppEngine,
    Sampling,
    common_prefix_len,
)
from harness_lab.models.load_registry import (
    COMPRESSOR,
    EMBEDDING,
    GREENOPS_CODECARBON,
    RAG_LAB_CAG,
    RAG_LAB_EMBEDDING,
    RAG_LAB_FAISS,
    RAG_LAB_FASTEMBED,
    RAG_LAB_JUDGE,
    RAG_LAB_LANCEDB,
    RAG_LAB_RERANKER,
    RERANKER,
    LoadRegistry,
    ModelChoice,
    VramFit,
    process_rss,
)
from harness_lab.models.openai_chat import (
    CallCost,
    ChatBody,
    ProviderError,
    output_tps,
    record_spend,
    run_call,
    session_spend,
)
from harness_lab.models.reranker import RerankCancelled, Reranker
from harness_lab.models.servers import (
    ServerError,
    TokenizerRefused,
    UnsupportedArchitecture,
    local_path,
    ollama_load_bytes,
    open_engine,
)
from harness_lab.rag import access as rag_access
from harness_lab.rag import attack as rag_attack
from harness_lab.rag import contexts as rag_contexts
from harness_lab.rag import decision as rag_decision
from harness_lab.rag import erasure as rag_erasure
from harness_lab.rag import evaluation as rag_evaluation
from harness_lab.rag import (
    exposed,  # V1.2 story 20
    outbound,  # J9
    workcopy,
)
from harness_lab.rag import graph as rag_graph
from harness_lab.rag import index as rag_index
from harness_lab.rag import lab as rag_lab
from harness_lab.rag import okf as rag_okf
from harness_lab.rag import pageindex as rag_pageindex
from harness_lab.rag import raptor as rag_raptor
from harness_lab.rag import set_aside as rag_set_aside
from harness_lab.rag import sheets as rag_sheets
from harness_lab.rag import user_docs as rag_user_docs
from harness_lab.rag import wiki as rag_wiki  # V1.2 story 14
from harness_lab.rag.corpus import (
    Chunk,
    RagContent,
    chunk_corpus,
    load_rag_content,
    load_rag_questions,
)
from harness_lab.rag.retriever import Excerpt, SqliteVecRetriever
from harness_lab.scenarios import EMPTY_PROGRAM, FULL_JOURNEY, ScenariosContent, load_scenarios
from harness_lab.security_challenges import GUIDED_SCENARIOS
from harness_lab.session import (
    active_models,
    compaction,
    download_batch,
    guide,
    llm_lab,
    llm_layers,
    llm_structured,
    llm_witness,
    undo,
)
from harness_lab.session.cloud_rag import CloudRag
from harness_lab.session.compression_compare import CompressionCompare
from harness_lab.session.compression_variants import CompressionVariants
from harness_lab.session.effects import (
    AuditAppend,
    Effect,
    MemoryWrite,
    SettingWrite,
    SkillLoaded,
    ToolDocLoaded,
    ToolReply,
    apply_setting,
    model_choice_writes,
)
from harness_lab.session.mcp_primitives import (
    PROMPT,
    RESOURCE,
    Attachment,
    AttachmentRef,
    ExchangeAttachment,
    McpPrimitives,
    PrimitiveRefused,
)
from harness_lab.session.refused import SendRefused
from harness_lab.session.setup import CHAT_TARGET, Outcome, SetupQueue
from harness_lab.session.subagent_model import LocalModel, SubagentModel
from harness_lab.session.targets import ACTIVE, ModelTarget
from harness_lab.skills import SkillsContent, SkillText, load_skills_content
from harness_lab.subagent import SubagentContent, load_subagent_content
from harness_lab.tools.executor import ToolExecutor
from harness_lab.tools.native import NATIVE_TOOLS, get_datetime, read_file, search_documents
from harness_lab.tools.network import network_tools
from harness_lab.tools.parser import (
    Malformed,
    ToolCall,
    parse_tool_calls,
    tool_call_id,
)
from harness_lab.tools.registry import (
    DelegationFailed,
    ToolError,
    ToolRegistry,
    ToolsContent,
    ToolSpec,
    load_tools_content,
)
from harness_lab.trace import otel as trace_otel
from harness_lab.trace import tree as trace_tree
from harness_lab.trace.catalog import (
    PAYLOAD_MODELS,
    ActiveModel,
    LlmGenerationEndedPayload,
    LlmGenerationStartedPayload,
    LlmLayersEndedPayload,
    LlmTokenizedPayload,
    LlmTokenPayload,
)
from harness_lab.trace.envelope import now_iso
from harness_lab.trace.journal import get_journal
from harness_lab.trace.scope import TraceScope, current, scoped
from harness_lab.trifecta import (
    RAG_SOURCE,
    TRAP_SOURCE,
    UNTRUSTED_TOOLS,
    TrifectaConfig,
    trifecta,
)
from harness_lab.ui_texts import UiTexts, load_ui_texts

DELTA_INTERVAL_S = 0.05  # AD-2: model_delta grouped every 50 ms at most
LOAD_TOOL_DOC = "load_tool_doc"  # the harness meta-tool of the lazy loading mode (AD-25)
MCP_ASK_TIMEOUT_S = 120.0  # CAP-2: an unanswered « Demander » (tab closed) refuses after this
DOC_LINE_MAX = 120  # characters of a tool's first description line in `load_tool_doc`
LOAD_SKILL = "load_skill"  # the harness meta-tool of the skills brick (AD-25)
REMEMBER = "remember"  # the harness meta-tool of the global memory brick (AD-25)
WRITE_TODOS = "write_todos"  # P1: the harness meta-tool of the to-do list (AD-25)
TODOS = "todos"  # P1: its sub-option of the tools brick, `tools.todos`
TODOS_MAX = 12  # P1: the most tasks one list holds
MEMORY = "file.memory"  # the schema node of `memory.json` (AD-12, AD-23)
DELEGATE = "delegate"  # the harness meta-tool of the subagent brick (AD-11, AD-25)
RAG_INDEX = "file.rag_index"  # the schema node of the RAG index (story 15, AD-12)
# Lot G: the card's reason when another program keeps the index open (Windows).
INDEX_HELD_FR = Message("session.rag.index_held")
LabEngine = Literal["active", "witness"]  # S3: what an LLM workshop's request runs on
# S3: the room a guardrail's load is given by the witness's departure: toxicity and personal data
# together take about 0,5 Go (docs/securite.md). Their load itself stays out of the budget.
GUARDRAIL_LOAD_BYTES = 500 * 1024**2
RAG_TARGET = "rag_embedding"  # a `download_model` target: the embedding model (story 15)
RERANK_TARGET = "rag_reranker"  # the other one: the reranking model (story 16)
RAG_RERANKER = "rag.reranker"  # the reranker's schema node (story 16, AD-12)

_CORE_HARNESS = {
    "id": "core.harness",
    "kind": "harness",
    "hosting": "local",
    "label_text": Message("session.architecture.harness"),
    "wanted": True,
    "available": True,
    "reason_text": None,
}
_CORE_MODEL = {
    "id": "core.model",
    "kind": "model",
    "hosting": "local",
    "label_text": Message("session.architecture.model"),
    "wanted": True,
    "available": True,
    "reason_text": None,
}

_TURN_FR = Message("session.state.turn")
# Languages (1/5): why the language cannot change, in French, then in the current language
# (the buttons keep their French names until the interface is translated).
_LANGUAGE_LOCKED = {
    "fr": (
        "La langue ne se change que sur une conversation vide : cliquez d'abord sur « Vider "
        "la conversation » ou sur « Réinitialiser »."
    ),
    "en": (
        "The language can only change on an empty conversation: first click « Vider la "
        "conversation » (clear the conversation) or « Réinitialiser » (reset)."
    ),
    "de": (
        "Die Sprache lässt sich nur bei leerer Unterhaltung ändern: Klicken Sie zuerst auf "
        "« Vider la conversation » (Unterhaltung leeren) oder « Réinitialiser » "
        "(Zurücksetzen)."
    ),
}


class ValueRefused(KeyedError, ValueError):
    """Languages (5/5): a refusal raised as a `ValueError`, its text keyed."""

    shown_name = "ValueError"  # the name a trace gives it, as before the keys


class UndoRefused(Exception):
    """D2: « Annuler » has nothing to put back; `reason` is `none`, `expired` or `changed`."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class RuntimeRefused(KeyedError, RuntimeError):
    """Languages (5/5): a failure raised as a `RuntimeError`, its text keyed."""

    shown_name = "RuntimeError"


@dataclass
class _UserDocsRun:
    """Q2: the workshop's run that reads « Mes documents »: how to stop it, the erasures known
    when it was accepted, and its end (its files closed)."""

    cancel: CancelToken
    seen: int
    over: threading.Event = field(default_factory=threading.Event)


@dataclass
class _CagEntry:
    """V1.2 story 10: the RAG workshop's one CAG entry (`AppSession._cag_cache`): its key (the
    prefix's ids, the active model, the effective window), the engine's state after the prefix
    (`None` for an engine that keeps no state: a server holds the prefix itself), its tokens
    and what its build measured. Only this entry references the state: deleting it frees it."""

    key: str
    snapshot: EngineSnapshot | None
    prefix_tokens: int
    build_tokens: int | None
    build_ms: int | None
    impact: Impact | None
    state_bytes: int | None
    private: bool = False  # Q2: its prefix holds « Mes documents »


class _RenderingJournal:
    """The journal, seen from the session: `emit` writes the payload's `Message`s in the
    session's language (languages 5/5); anything else is the journal's own."""

    def __init__(self, journal: Any, lang: str) -> None:
        self._journal, self._lang = journal, lang

    def emit(self, kind: str, payload: dict[str, Any], **kw: Any) -> Any:
        return self._journal.emit(kind, in_language(payload, self._lang), **kw)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._journal, name)


def _takes_lang(load: Callable[..., Any]) -> bool:
    """Whether a content loader takes `lang` (every loader of `harness-lab` does)."""
    try:
        return "lang" in inspect.signature(load).parameters
    except (TypeError, ValueError):
        return False


def _language_locked_reason(language: str) -> str:
    french = _LANGUAGE_LOCKED["fr"]
    return french if language == "fr" else f"{french} / {_LANGUAGE_LOCKED[language]}"


# Lot A (AD-4): why a turn's first call does not extend what the engine holds in cache: the
# causes of `messages.yaml` (`session.prefix.causes`), `{why}` filled for a sub-agent.
_PREFIX_CAUSES = (
    "system",
    "history",
    "template",
    "reset",
    "replay",
    "abandoned",
    "subagent",
    "llm",
    "mcp_lab",  # lot 4 of 2026-10-04: the MCP workshop's model took the engine's cache
    "rag_lab",  # lot 5c-3: the RAG workshop's generation took the engine's cache
)
_LAB_FR = Message("session.state.llm_lab")
# Lot 4 of 2026-10-04 (AD-27): the slots of `ask_resource_text`, filled in one pass.
_RESOURCE_SLOT = re.compile(r"\{(uri|content|question)\}")
RAG_LAB_CATALOG_TTL_S = 5.0  # story 30: the validation's catalog, read again after this
# V1.2 story 13: the graphs of GraphRAG kept (by corpus and files), the entities the card lists.
RAG_LAB_GRAPHS_KEPT = 4
GRAPH_CARD_ENTITIES = 30
RAG_LAB_RAPTORS_KEPT = 4  # V1.2 story 12: RAPTOR's trees kept (by corpus and files)
_RAG_LAB_FR = Message("session.state.rag_lab")
_MCP_LAB_FR = Message("session.state.mcp_lab")  # story 6 of 2026-09-30
# Story 10 (CAP-9, the page Sécurité's « Ce que le harnais ne protège pas »): one id per
# row of `limites-harnais.md`, the order the page shows them in; the texts, per id, are
# content (`security.limits.*`, messages.yaml), never duplicated here.
_LIMIT_IDS = (
    "guardrails_wrong",
    "guardrails_scope",
    "injection_indirect",
    "tool_name_only",
    "github_token_scope",
    "github_token_storage",
    "sandbox_not_isolated",
    "screenshot_whole_screen",
    "journal_not_audit",
    "cloud_provider",
    "no_authentication",
    "costs_estimated",
)
# S29: the families the page folds them in, each limit in exactly one (test).
_LIMIT_FAMILIES = {
    "guardrails": ("guardrails_wrong", "guardrails_scope", "injection_indirect"),
    "access": (
        "tool_name_only",
        "github_token_scope",
        "github_token_storage",
        "sandbox_not_isolated",
        "screenshot_whole_screen",
    ),
    "demo": ("journal_not_audit", "cloud_provider", "no_authentication", "costs_estimated"),
}
_LIMIT_FAMILY = {limit: family for family, ids in _LIMIT_FAMILIES.items() for limit in ids}
# Story 6 of 2026-09-30: past the connection's own delay, what its closing may take.
MCP_LAB_CLOSE_WAIT_S = CLOSE_TIMEOUT_S + 1
# V1 finishing (#5, 2026-10-04): past the connection's own delay, what applying its outcome on
# the worker may take, for a turn that waits for the connections under way (`_start`).
MCP_APPLY_WAIT_S = 2.0
CANDIDATES = 5  # story 29: the candidates read with each token, the one drawn added if apart
# Lot A (AD-4): the segment kinds of the system message, for the `system` cause, and those
# of the conversation, for `history`.
_CONVERSATION_KINDS = {
    SegmentKind.HISTORY,
    SegmentKind.USER_MESSAGE,
    SegmentKind.RAG_EXCERPT,
    SegmentKind.MCP_RESOURCE,
    SegmentKind.HOOK_INJECTION,
}
_SYSTEM_KINDS = {
    SegmentKind.SYSTEM_PROMPT,
    SegmentKind.GLOBAL_MEMORY,
    SegmentKind.TOOL_CATALOG,
    SegmentKind.SKILL_CATALOG,
    SegmentKind.SKILL_BODY,
}
_SYSTEM_KINDS_NO_TOOLS = _SYSTEM_KINDS - {SegmentKind.TOOL_CATALOG}
_AWAITING_FR = Message("session.state.awaiting")
_NO_MODEL_FR = Message("session.state.no_model")
_LOAD_FAILED_FR = Message("session.state.load_failed")
_CLOUD_FAILED_FR = Message("session.state.cloud_failed")
_NO_TURN_FR = Message("session.state.no_turn")
# Lot E (E4): a load stopped with no previous model to come back to.
_LOAD_STOPPED_FR = Message("session.state.load_stopped")
# Story 26: the read rate is measured on a call that evaluated at least this many tokens, not
# on a cache hit (lot A).
READ_MIN_TOKENS = 64
# Story 26 (AD-9): what the window panel says of a model's context cache and read time when
# they are not HarnessLab's to measure.
_KV_CLOUD_FR = Message("session.window.kv_cloud")
_KV_NO_MODEL_FR = Message("session.window.kv_no_model")
_READ_CLOUD_FR = Message("session.window.read_cloud")
_READ_NO_MODEL_FR = Message("session.window.read_no_model")

# Lot B: the heaviest kind of segment names the cause (message first on ties), every kind
# but the template counted, some with another (`_OVERFLOW_GROUP`); the causes are
# `session.overflow.causes.{kind}` of `messages.yaml`.
_OVERFLOW_CAUSES = (
    SegmentKind.USER_MESSAGE,
    SegmentKind.RAG_EXCERPT,  # story 15: after the message, which wins the ties
    SegmentKind.MCP_RESOURCE,  # S34
    SegmentKind.HISTORY,
    SegmentKind.SYSTEM_PROMPT,
    SegmentKind.TOOL_CATALOG,  # in lazy loading; see `tool_catalog_full`
    SegmentKind.TOOL_RESULT,  # lot B: `_compression_hint_fr` fills `{compression}`
    SegmentKind.HOOK_INJECTION,
    SegmentKind.SUBAGENT_RESULT,
    SegmentKind.GLOBAL_MEMORY,
    SegmentKind.SKILL_BODY,  # with the catalog (`_OVERFLOW_GROUP`)
)
# Lot B: the kinds counted with another's cause.
_OVERFLOW_GROUP = {
    SegmentKind.SKILL_CATALOG: SegmentKind.SKILL_BODY,
    SegmentKind.ASSISTANT_TURN: SegmentKind.HISTORY,  # the turn's calls, its exchanges
}
# AD-6: the name of a model capability a brick requires (`session.capabilities`).
_CAPABILITIES = ("tool_call_parser",)
_OVERFLOW_STRATEGIES = ("sliding_window", "compaction", "old_tool_results", "lazy_loading")
AUTO_CLEAR = "short_memory.auto_clear"  # P6: the short memory's sub-option


class Exchange(NamedTuple):
    """One `completed` turn of the active branch, as stored for the history (AD-4, AD-17).

    `steps` are the turn's intermediate messages, before the final answer:
    `{role: assistant, content, reasoning, tool_calls: [{name, arguments}]}` and
    `{role: tool, name, content, component}`. `injection`: H3's text placed before the
    message, kept with it in the history (story 8).
    """

    turn_id: str
    user: str
    text: str
    reasoning: str
    steps: tuple[dict[str, Any], ...] = ()
    injection: str = ""
    # Native providers 3/5: the final answer's reasoning blocks (Anthropic's `thinking`, with
    # their signature), verbatim, and the entry that produced them, the only one they go to.
    thinking: tuple[dict[str, Any], ...] = ()
    thinking_for: str | None = None
    # V1.4 story 4 (CAP-5): the compaction's summary, at the head of the history (`user`: the
    # summary's request, `text`: the summary).
    summary: bool = False
    # S34: the MCP resources joined to the message, apart from it, as the model read them.
    attachments: tuple[ExchangeAttachment, ...] = ()


class LastTurn(NamedTuple):
    """Story 9b (AD-17): the last turn started and the conversational state it started from,
    for the replay."""

    turn_id: str
    message: str
    history: tuple[Exchange, ...]
    skills: frozenset[str]  # loaded
    docs: frozenset[str]  # documentations loaded
    memory: tuple[tuple[str, str], ...] | None  # N1: the global memory it read
    attachments: tuple[Attachment, ...] = ()  # S34: with their text once read
    todos: tuple[dict[str, Any], ...] = ()  # P1: the to-do list it started from


class _TokenTap:
    """Story 29: a cloud engine whose streamed items also reach `on_item(channel, text)`:
    the « LLM nu » screen shows each fragment the provider sends, as it comes. `run_call`
    reads the engine's `entry` (its declared spacing) through it."""

    def __init__(self, engine: Any, on_item: Callable[[str, str], None]) -> None:
        self._engine, self._on_item = engine, on_item
        self.entry = getattr(engine, "entry", None)

    def complete(self, body: Any, cancel: CancelToken) -> Any:
        for item in self._engine.complete(body, cancel):
            if isinstance(item, tuple) and len(item) == 2 and item[1]:
                self._on_item(item[0], item[1])
            yield item


# The tags a `think_tags` reasoning goes back in when the entry declares none (AD-4).
THINK_TAGS = ("<think>", "</think>")


@dataclass
class _ModelOutput:
    status: str  # completed | cancelled | limit
    raw: str = ""
    # The output without its reasoning (local: the separator's `outside`, AD-6): what a
    # malformed call's step re-renders, its reasoning passed apart (AD-10).
    answer: str = ""
    text: str = ""
    reasoning: str = ""
    calls: list[ToolCall] = field(default_factory=list)
    malformed: Malformed | None = None
    # The session's `tool_call_id` of each call (AD-4), and, in chat mode, each call's
    # `arguments` as the provider emitted them.
    ids: list[str] = field(default_factory=list)
    arguments: list[str] = field(default_factory=list)
    # Chat mode: each call's `extra_content` as the provider sent it (`None`: none), and the
    # `id` of the entry that sent them; only that entry ever gets them back (Gemini 3.x).
    extras: list[dict[str, Any] | None] = field(default_factory=list)
    extra_for: str | None = None
    # Native providers 3/5: the provider's reasoning blocks (Anthropic's `thinking` and
    # `redacted_thinking`), verbatim; they go back to `extra_for` only, like `extras`.
    thinking: list[dict[str, Any]] = field(default_factory=list)
    # Chat mode: the call's `context_reconciled` payload once `usage` came back (AD-4); a
    # provider's refusal: its French message (for a failed delegation, AD-11).
    reconciled: dict[str, Any] | None = None
    message_text: str = ""


@dataclass(frozen=True)
class TurnState:
    """What a turn reads for all its calls, frozen at its start (AD-17)."""

    history: tuple[Exchange, ...]
    system_prompt: str
    effective: frozenset[str]  # brick ids, `wanted` and `available`
    tools: tuple[str, ...] = ()  # enabled tools of the effective tools and mcp bricks
    # Lazy loading (AD-25): the available MCP tools whose documentation is not loaded yet.
    loadable: tuple[str, ...] = ()
    # D16 (story 4 of the deferred leftovers), local mode: the MCP tools whose documentation
    # the model reads in the history (loaded in an earlier turn, short memory effective):
    # callable, though out of `tools`; `loadable` then keeps every MCP tool, so `tools` never
    # changes with a loading. Empty in chat mode, where a loaded documentation joins `tools`.
    documented: tuple[str, ...] = ()
    # Skills (AD-25), in the registry's order: loaded and enabled, then enabled not loaded.
    skills: tuple[str, ...] = ()
    skill_catalog: tuple[str, ...] = ()
    # G7: the loaded skills stay whole in the history (their catalog line too), the system
    # message holds no body: the prefix does not change when a skill loads. `skills_whole`:
    # those whose body is read in the history; a loaded one whose loading left the history
    # (sliding window, compaction, loaded before the option) stays in `skills`, the system.
    skills_in_history: bool = False
    skills_whole: tuple[str, ...] = ()
    # Hooks (AD-13): the active ones, in call order; H3's text, set by `on_user_message`.
    hooks: tuple[str, ...] = ()
    injection: str = ""
    # P5: the permission table H1 and H5 read, frozen at the turn's start (an added rule
    # waits for the next turn).
    permission_rules: tuple[permissions.Rule, ...] = permissions.PROVIDED_RULES
    # Story 14 (AD-4): the global memory's texts, read at the turn's start; empty when the
    # brick is not effective. A write during the turn waits for the next one.
    memory: tuple[str, ...] = ()
    # Story 15 (AD-4): the RAG's intro then its excerpts, formatted, found by this turn's
    # search; never kept in the history.
    rag_excerpts: tuple[str, ...] = ()
    # S34 (AD-27): the MCP resources joined to the message: their server, and their text, read
    # once by the turn and passed by the guardrails.
    attachments: tuple[tuple[str, str], ...] = ()
    # Story 16: the RAG's search is reranked (sub-option enabled, reranker loaded at start).
    rag_rerank: bool = False
    # Story 16: the sub-option enabled, but no reranker at the turn's start: why (the RAG
    # step says it), else `None`.
    rag_rerank_skipped_text: str | None = None
    # Story 20 (AD-22): what each of `rag_excerpts` was before the compressor (same order).
    rag_compressed: tuple[CompressedFrom | None, ...] = ()
    # Story 19 (AD-11): the sub-agent's tools, `[subagent] tools` among the enabled ones.
    subagent_tools: tuple[str, ...] = ()
    # Story 7 of the deferred leftovers (E057, AD-4), chat mode: the `format` the reasoning
    # goes back in, frozen at the turn's start: the entry's `resend`, and only while the
    # reasoning brick is effective (an off brick contributes nothing, AD-12); else `None`.
    resend: str | None = None
    resend_tags: tuple[str, str] = THINK_TAGS
    # P2: the to-do list the history sent no longer carries, recalled to the model.
    todos_recall: str | None = None
    # L2: the model the calls are for; `AppSession._targeted` sets it with what depends on it
    # (`resend`, `resend_tags`).
    target: ModelTarget = ACTIVE


@dataclass(frozen=True)
class _SubContext:
    """A sub-agent's context (AD-11): its own system prompt, the task and its tools, nothing
    else of the main context."""

    context_id: str  # sub{n}
    task: str
    prompt: str
    tools: tuple[str, ...]
    target: ModelTarget = ACTIVE  # L2: the model it runs on, the active one by default
    role: AgentRole | None = None  # P3: its role, which gave `prompt` and narrowed `tools`


@dataclass
class _SubOutcome:
    """How a sub-agent's loop ended; `message_text` is the error reinjected on a failure."""

    status: str  # completed | limit | overflow | error | cancelled
    result: str = ""
    message_text: str = ""


@dataclass
class _SubReport:
    """P3: what became of the report of a sub-agent with a role (`subagent_ended`).
    `refused_text`: why the first refused one was, never that report; a second refusal's
    reason is in the delegation's result."""

    retries: int = 0
    refused_text: str | None = None


def _with_loaded(state: TurnState, loaded_in_turn: list[str]) -> TurnState:
    """Chat mode (AD-25): the documentations loaded in this turn join `tools` at once, by
    `build_turn_state`'s rule: out of `loadable`, and `load_tool_doc` gone once nothing is
    left to load."""
    added = [n for n in state.loadable if n in loaded_in_turn and n not in state.tools]
    if not added:
        return state
    loadable = tuple(n for n in state.loadable if n not in added)
    tools = list(state.tools)
    at = tools.index(LOAD_TOOL_DOC) if LOAD_TOOL_DOC in tools else len(tools)
    tools[at:at] = added
    if not loadable and LOAD_TOOL_DOC in tools:
        tools.remove(LOAD_TOOL_DOC)
    return replace(state, tools=tuple(tools), loadable=loadable)


def _skills_read(history: list[Exchange]) -> set[str]:
    """G7: the skills whose body (`load_skill`'s reply) is in an exchange of the history."""
    return {
        str(step.get("component", "")).removeprefix("skills.")
        for ex in history
        for step in ex.steps
        if step.get("role") == "tool" and step.get("kind") == SegmentKind.SKILL_BODY
    }


def _callable(state: TurnState, loaded_in_turn: list[str]) -> tuple[str, ...]:
    """AD-25: the tools the model may call in this turn: `tools`, the documentations it
    reads in the history (D16, local mode) and those loaded in this turn."""
    return state.tools + state.documented + tuple(loaded_in_turn)


# E122: the stand-in message the prefill renders the first turn with (never evaluated: the
# ids are cut before it; non-empty so that its segment exists to cut at).
_PREFILL_MESSAGE = "?"


class _PrefillToken(CancelToken):
    """E122-b: the prefill's stop token. Cancelled by hand (a setting changed, another
    scenario), or as soon as the session leaves `idle` (a turn, a load, a workshop)."""

    def __init__(self, session: AppSession) -> None:
        super().__init__()
        self._session = session

    @property
    def cancelled(self) -> bool:
        return super().cancelled or self._session.state != "idle"


@dataclass
class _Approval:
    """H5's pending (then answered) human validation (AD-13): the HTTP thread answers, the
    turn's thread waits on `answered`, without delay."""

    id: str
    decision: str | None = None  # approved | refused | cancelled
    disable_hook: bool = False
    answered: threading.Event = field(default_factory=threading.Event)


class _ToolChoice(NamedTuple):
    """What `_tool_definitions` reads of a turn's state: the MCP workshop's own (AD-27)."""

    tools: tuple[str, ...]
    loadable: tuple[str, ...]


class DistributionMissing(Exception):
    """Story 5 of 2026-09-30: no candidates kept in memory for the token asked (404)."""

    def __init__(self, reason_text: str) -> None:
        super().__init__(reason_text)
        self.reason_text = reason_text


# AD-7, story 24: a hot switch's probe of a GGUF (`DiagnosticSession.probe_path`): `None`
# when it loads or when « Arrêter » (the load's token) killed it, else why, in French.
ProbeFn = Callable[[str, CancelToken | None], str | None]


class _LoadCancelled(Exception):
    """Lot E (E4): « Arrêter » during a load, seen at one of `_load`'s checkpoints."""


class _LoadFailed(Exception):
    """A load refused for a known reason (probe, incompatible template): `message_text` for
    `harness_error`, `reason_text` its cause, `idle_text` the reason left in `idle` when no
    model is active afterwards."""

    def __init__(
        self,
        message_text: str,
        reason_text: str,
        idle_text: str | None = None,
        detail: str | None = None,
    ) -> None:
        super().__init__(reason_text)
        self.message_text, self.reason_text, self.idle_text = message_text, reason_text, idle_text
        self.detail = detail  # lot E (E6): the loader's own message, `harness_error.cause`


def _checkpoint(cancel: CancelToken | None) -> None:
    """Lot E (E4): a point of `_load` where « Arrêter » takes effect."""
    if cancel is not None and cancel.cancelled:
        raise _LoadCancelled


def _kind_tokens(payload: dict[str, Any], kind: SegmentKind) -> int:
    """The tokens of a context's segments of `kind` (AD-1: the session's own figures)."""
    return sum(s["tokens"] for s in payload["segments"] if s["kind"] == kind)


def _common_prefix(a: list[int], b: list[int]) -> int:
    """How many ids `a` and `b` share from their start."""
    pairs = enumerate(zip(a, b, strict=False))
    return next((i for i, (x, y) in pairs if x != y), min(len(a), len(b)))


def _engine_cached_ids(engine: Any) -> list[int] | None:
    """Lot A (AD-4): the ids an engine holds in its cache, `None` when it cannot say (an
    engine without `cached_ids`, or one that fails)."""
    try:
        cached = getattr(engine, "cached_ids", None)
        return None if cached is None else cached()
    except Exception:  # noqa: BLE001 - AD-16: unknown, the ids sent are kept instead
        return None


def _evaluated(engine: Any) -> int | None:
    """Lot A (AD-4): the prompt tokens the engine says its last call evaluated."""
    try:
        value = getattr(engine, "last_evaluated", None)
    except Exception:  # noqa: BLE001 - AD-16: unknown
        return None
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _kv_reuse(engine: Any) -> tuple[int, float | None] | None:
    """Story 7 (CAP-7): `(cache_n, prompt_per_second)` of the engine's own prompt cache on
    its last call; `None` when it does not say (not a `llama-server` engine, or no call yet)."""
    try:
        value = getattr(engine, "last_cache_reuse", None)
    except Exception:  # noqa: BLE001 - AD-16: unknown
        return None
    if isinstance(value, tuple) and len(value) == 2 and isinstance(value[0], int):
        return value
    return None


def _fr(n: int) -> str:
    return f"{n:,}".replace(",", "\u202f")  # narrow no-break space, French style


def _mo(n: int) -> str:
    """Bytes in decimal Mo, rounded, French style (story 15: one unit for file sizes)."""
    return _fr(round(n / 1_000_000))


def _stamp(path: Path) -> tuple[int, int] | None:
    """A file's modification time and size, to notice it was replaced; `None` if absent."""
    try:
        stat = path.stat()
    except OSError:
        return None
    return stat.st_mtime_ns, stat.st_size


def _missing_model_fr(noun: str, label_text: str, missing: list[ModelFile], tail: str = "") -> str:
    """Stories 15 and 16: « modèle absent » (or another file there) for the embedding or the
    reranking model (`noun`: `embedding` or `reranking`), with what to download or copy by
    hand, and where: a `Message`, rendered where it is shown. Reads the disk: called when
    the files are read again, never at each emission."""
    names = ", ".join(PurePosixPath(f.path).name for f in missing)
    # F6 (R-07): the folder as docs/installation.md names it (`models/embedding`).
    folder = config.shown_path(config.models_dir() / PurePosixPath(missing[0].path).parent)
    total = sum(f.size for f in missing)
    size = Lazy(lambda lang: number(round(total / 1_000_000), lang))
    kind = Message(f"session.rag.model_noun.{noun}")
    if any((config.models_dir() / f.path).is_file() for f in missing):
        key = "session.rag.model_mismatch"
    else:
        key = "session.rag.model_absent"
    return Message(
        key, names=names, folder=folder, noun=kind, label=label_text, size=size, tail=tail
    )


def _shown_cause(exc: Exception) -> Any:
    """F6 (R-07): the cause of a failed load as shown: a keyed error as it is (translated,
    its paths already shown), anything else without its paths (`config.error_text`)."""
    return exc if isinstance(exc, KeyedError) else config.error_text(exc)


_log = logging.getLogger(__name__)


def _join_fr(items: list[str]) -> str:
    """« a, b et c »: a French enumeration (`messages.join` in another language)."""
    return join(items, config.DEFAULT_LANGUAGE)


def _todos_problem(arguments: dict[str, Any]) -> Message | None:
    """P1: why the items of `write_todos` are malformed (AD-10: a new attempt), else `None`."""
    items = arguments["items"]
    if len(items) > TODOS_MAX:
        return Message("todos.invalid.too_many", count=len(items), max=TODOS_MAX)
    for n, item in enumerate(items, 1):
        if not isinstance(item, dict):
            return Message("todos.invalid.not_object", n=n)
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            return Message("todos.invalid.empty_text", n=n)
        if (status := item.get("status")) is None:
            return Message("todos.invalid.no_status", n=n)
        if status not in ("pending", "in_progress", "done"):
            return Message("todos.invalid.status", n=n, status=str(status))
    return None


def _todos_read(history: list[Exchange], todos: list[dict[str, Any]]) -> bool:
    """P2: whether the last valid `write_todos` call of `history` wrote the list `todos`. A
    refused call stays in the history as the model wrote it: its items are checked again."""
    for ex in reversed(history):
        for step in reversed(ex.steps):
            for call in reversed(step.get("tool_calls") or []):
                arguments = call["arguments"]
                items = arguments.get("items") if isinstance(arguments, dict) else None
                if call["name"] != WRITE_TODOS or not isinstance(items, list):
                    continue
                if _todos_problem({"items": items}) is None:
                    written = [(i["text"].strip(), i["status"]) for i in items]
                    return written == [(t["text"], t["status"]) for t in todos]
    return False


def new_turn_summary() -> dict[str, Any]:
    """Story Q14: the counters of a turn that starts (`turn_ended.summary`)."""
    return {
        "model_calls": 0,
        "tool_calls": 0,
        "tool_blocked": 0,
        "rag_excerpts": 0,
        "rag_tokens": 0,
        "searches": 0,
        "search_tokens": 0,
        "files": [],
    }


def _ms(seconds: float) -> int:
    return round(seconds * 1000)


def _okf_blocked(book: rag_wiki.Wiki, profile: str) -> Message | None:
    """Q13: why the OKF export of `profile` would be empty (no page at all, or only pages of
    `hr` audience that `no_hr` leaves out), else `None`."""
    listed = book.listed()
    if not listed:
        return Message("session.rag_lab.okf_empty")
    if profile == "no_hr" and all(p.audience == "hr" for p in listed):
        return Message("session.rag_lab.okf_only_hr")
    return None


@dataclass(frozen=True)
class CaseConfigSnapshot:
    """V1.5 story 4: the configuration an agent cases' run restores at its end."""

    wanted: frozenset[str]
    tools: frozenset[str]
    mcp_servers: frozenset[str]
    skills: frozenset[str]
    hooks: frozenset[str]
    mcp_lazy: bool
    skills_history: bool
    rag_rerank: bool
    custom_prompt: str | None
    active_scenario: str | None
    memory: tuple[tuple[str, str], ...]  # the global memory's `(id, text)`
    sent: tuple[Any, ...]  # what the last turn froze: « Prend effet au prochain tour »
    sent_rerank: bool
    sent_skills_history: bool
    auto_clear: bool = False  # P6: the short memory's automatic clearing, ticked by the learner


class AppSession(
    CompressionVariants, CompressionCompare, McpPrimitives, SetupQueue, CloudRag, SubagentModel
):
    """The only session once HarnessLab has a confirmed model."""

    def __init__(
        self,
        cfg: config.Config | None = None,
        engine_factory: Callable[..., Engine] = LlamaCppEngine,
        bricks: list[BrickDeclaration] | None = None,
        hooks: tuple[Hook, ...] = DEMO_HOOKS,
        cloud_factory: Callable[..., Any] | None = None,
        rss_fn: Callable[[], int] | None = None,
        server_factory: Callable[..., Engine] | None = None,
        embedder_factory: Callable[[EmbeddingModel], Embedder] | None = None,
        reranker_factory: Callable[[RerankerModel], Reranker] | None = None,
        download_transport: Any = None,
        compressor_factory: Callable[[], Compressor] | None = None,
    ) -> None:
        # V1.5 story 3: the journal is the process's, turn ids restart at `t1` with each
        # session; the events of this session are those after this seq.
        self.journal_floor = get_journal().last_seq()
        self._owner_id = config.LOCAL_OWNER  # Q1: whose documents; set here only (lot I)
        self.cfg = cfg or config.load_config()
        # Languages (1/5): the language of the content sent to the model, `fr` by default;
        # changed only on an empty conversation (`set_language`).
        self._language = self.cfg.language
        # Z6: this session's languages, each from a `seq` of the journal on.
        self._languages: list[tuple[int, str]] = [(0, self._language)]
        # Languages (2/5): the interface's texts, read at the first `ui_texts()` in the
        # session's language, again after a change of language.
        self._ui_texts: UiTexts | None = None
        self._engine_factory = engine_factory
        # Story 18: the adapter of a model an already-running local server serves
        # (`llama_server`, `ollama_raw`), a fake one in tests.
        self._server_factory = server_factory or (
            lambda candidate, n_ctx: open_engine(candidate, n_ctx, self.cfg)
        )
        # Story 11: the cloud model's adapter, by its `api` (AD-26), a fake one in tests.
        self._cloud_factory = cloud_factory or (
            lambda entry, key: create_cloud_engine(
                entry,
                key,
                connect_timeout_s=self.cfg.cloud_connect_timeout_s,
                read_timeout_s=self.cfg.cloud_read_timeout_s,
            )
        )
        self._cloud: CloudModel | None = None  # the active cloud model: chat mode (AD-4)
        # L2: the engines of the targets other than the active model, by `target_id`, opened at
        # their first call and closed by `_close_aux_engines`.
        self._aux_engines: dict[str, Engine] = {}
        self._init_subagent_model()  # L3: what the next delegation runs on
        self._window_source = "configured"
        # AD-4: the last real `usage.prompt_tokens / Σ estimates` of the main context, by
        # cloud model `id` (`_ratio` reads the active one's).
        self._ratios: dict[str, float] = {}
        # AD-8: every model load goes through the registry, one generative slot.
        self._load_registry = LoadRegistry(
            self.cfg.memory_budget, self.cfg.load_margin_bytes, rss_fn or process_rss
        )
        # S3, S24: the LLM workshop's models, released first when another load lacks memory: the
        # larger ones (the largest first), then the witness.
        models, invalid = self.cfg.llm_layer_models
        for reason in invalid:
            logging.getLogger(__name__).warning("%s", reason)
        workshop = {
            model.id if model else None: llm_witness.Witness(
                self.cfg,
                self._load_registry,
                lambda path, n_ctx, **options: self._engine_factory(path, n_ctx=n_ctx, **options),
                model,
            )
            for model in (*sorted(models, key=lambda m: -m.cost_mb), None)
        }
        self._witness = workshop[None]
        self._layer_models = {model.id: workshop[model.id] for model in models}
        self._active: ModelChoice | None = None  # the model loaded now (AD-3)
        # E119: the model active before the last load, and a refusal of the active model's
        # architecture seen in the running turn (the way back runs once the turn ends).
        self._before_active: ModelChoice | None = None
        # Lot 3 of 2026-10-04: the last failed load of each model, by (kind, ref), until it
        # loads: the « Diagnostic et modèles » page shows its card « Erreur » (memory only).
        self._load_errors: dict[tuple[str, str], Any] = {}
        self._unsupported: UnsupportedArchitecture | None = None
        self._call_ids: set[str] = set()  # the running turn's `tool_call_id`s (AD-4)
        self._cloud_content = None  # `content/cloud.yaml`, read when a cloud model boots
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="harness-lab-worker")
        self._lock = threading.Lock()
        # Story 4 (E2E `rag_rerank`): a card or a schema built then emitted under one lock,
        # so the last one emitted is never one built before another thread's (the download
        # thread's « Chargement » emitted after the worker's « loaded »).
        self._emit_lock = threading.RLock()
        self.state = "diagnostic"
        self.reason_text: str | None = Message("session.state.diagnostic")
        self._engine: Engine | None = None
        self._model_name: str | None = None  # file stem of the loaded GGUF, shown in the schema
        self._caps: Capabilities | None = None
        # Story 26 (AD-9): the window chosen in the interface, else read at launch
        # (`[context] window`, `settings.json` over `harness-lab.toml`); every load reads it
        # (`configured_window`), and the active model's effective one is `_window`.
        self._configured_window = self.cfg.context_window
        self._window = self._configured_window
        # V1.3 story 5: Claude's prompt cache setting (`off`, `5m`, `1h`), read at launch
        # (`[cloud] claude_cache`, `settings.json` over `harness-lab.toml`), changed by the panel.
        self._claude_cache: str = self.cfg.claude_cache
        # The active model's metadata (its native and server contexts), for the window
        # panel's choices; `None` for a cloud model or none.
        self._meta: EngineMetadata | None = None
        # Story 26: the prompt read rate measured by model label (tokens a second), on a local
        # or served call that evaluated at least `READ_MIN_TOKENS` tokens.
        self._read_tps: dict[str, float] = {}
        # V1.4 story 4: the generation rate measured by model label, for the compaction's
        # estimated duration (tokens a second).
        self._gen_tps: dict[str, float] = {}
        self._read_warm = False  # a call was made since the last load: the next one measures
        self._labels: SegmentLabels | None = None
        self._turns = 0
        self._cancel: CancelToken | None = None
        # Bricks: in memory only, every launch starts as the bare LLM (no persistence).
        declared = BRICKS if bricks is None else bricks
        check_panel_groups(declared)
        self._bricks = check_unique_ids(declared)
        self._wanted: set[str]  # launch values: `_apply_launch_config`
        self._history: list[Exchange] = []
        self._custom_prompt: str | None  # None: the default from content/
        self._content: dict[str, BrickContent] = {}
        self._content_errors: dict[str, str] = {}
        self._default_prompt = ""
        self._tools_content: ToolsContent | None = None
        self._mcp_content: McpContent | None = None
        self._skills_content: SkillsContent | None = None
        self._hooks = hooks  # tests replace them to reach every point (CAP-27)
        self._hooks_content: HooksContent | None = None
        # Story 14 (AD-20, AD-23): the global memory, the mirror of `memory.json` the session
        # alone writes; `_memory_error` while the file is unreadable (brick unavailable).
        self._memory_content: memory_file.MemoryContent | None = None
        self._todos: list[dict[str, Any]] = []  # P1: the conversation's to-do list
        self._memory: list[memory_file.MemoryEntry] = []
        self._memory_error: str | None = None
        # One write at a time, whichever thread; a drawer write or a reset holds it from its
        # `idle` check to its end, and a turn takes it to start: no drawer write in a turn.
        # Always taken before `_lock`.
        self._memory_lock = threading.RLock()
        self._subagent_content: SubagentContent | None = None
        self._agent_roles: dict[str, AgentRole] = {}  # P3: `content/agents/*.md`, by id
        # Story 19 (AD-11): sub-agents numbered over the session's life, never reset; the
        # running turn's frozen state and stop token, for `delegate`.
        self._subs = 0
        self._turn_ctx: tuple[TurnState, CancelToken] | None = None
        # Native providers 3/5: the reasoning blocks of the turn's final answer and their entry.
        self._final_thinking: tuple[tuple[dict[str, Any], ...], str | None] = ((), None)
        # E122 (story 4 of the deferred leftovers): the running prefill's stop token, and
        # the scenario whose prefill waits for its MCP connections to end.
        self._prefill_cancel: _PrefillToken | None = None
        self._prefill_pending: str | None = None
        self._hook_steps = 0  # hook steps of the running turn, for their step ids
        self._turn_seq = 0  # seq of the running turn's `turn_started`: its events follow it
        # Story 15 (AD-8, AD-22): the RAG's texts and model, what was read of its index and
        # model files (at launch and after a download), and the embedding model loaded.
        self._embedder_factory = embedder_factory or embedding_module.open_embedder
        self._download_transport = download_transport  # tests: an `httpx.MockTransport`
        self._rag_content: RagContent | None = None
        self._rag_model: EmbeddingModel | None = None  # J6: the brick's, active_models first
        self._declared_rag_model: EmbeddingModel | None = None  # J6: `[rag.embedding]`'s
        self._rag_stale: str | None = None  # J6: an `active_models.embedding` no longer declared
        self._rag_previous: EmbeddingModel | None = None  # J6: the one a choice replaced
        self._init_cloud_rag()  # J9
        # The index's state: `vec` (sqlite-vec), `absent`, `unreadable`, `other_model`,
        # `stale`, or `None` (usable), with its French reason.
        self._rag_index_kind: str | None = None
        self._rag_index_error: str | None = None
        self._rag_stamp: tuple[int, int] | None = None  # the index file read: mtime, size
        self._rag_chunks = 0
        self._rag_missing: list[ModelFile] = []
        self._rag_missing_text: str | None = None  # its reason, read with the files
        self._rag_longest: list[Chunk] = []  # the preview's excerpts (AD-9)
        self._embedder: Embedder | None = None
        self._rag_retriever: SqliteVecRetriever | None = None  # its index connection
        self._rag_loading = False
        self._rag_load_error: str | None = None  # the budget's refusal, or the load's failure
        self._download_cancel: CancelToken | None = None  # « Arrêter » a download or a build
        # Lot E (E4): « Arrêter » a model load, read by `_load` at its checkpoints.
        self._load_cancel: CancelToken | None = None
        # B3 (F4): an Ollama model accepted on the free video memory, `(ref, window, fit)`,
        # granted as such once installed (set under the lock with the load's state).
        self._vram_pending: tuple[str, int | None, VramFit] | None = None
        # Story 16 (AD-8): the reranking sub-option, its model (`[rag.reranker]`, or why it is
        # invalid), the files missing, and the reranker loaded.
        self._reranker_factory = reranker_factory or reranker_module.open_reranker
        # V1.2 story 8 (CAP-6): System One's local classifier (its adapter, a fake in tests),
        # whether its extra is installed, the decision API's transport (a fake in tests) and
        # its key (read afresh, never kept, shown nor written).
        self._decision_classifier_factory: Callable[[config.DecisionModel], Any] = (
            _open_decision_classifier
        )
        self._decision_installed: Callable[[], bool] = rag_decision.installed
        self._decision_transport: Any = None
        self._decision_key: Callable[[], str | None] = self._read_decision_key
        self._downloading_target: str | None = None  # J1: the `download_model` target in flight
        self._download_batch: download_batch.Batch | None = None  # S20: « Tout télécharger »
        # S13: how each extra's last « Installer » ended: (message key, safe output or None).
        self._install_reports: dict[str, tuple[str, str | None]] = {}
        # S13 review: installed, but cut midway or refused by an import: why, by extra.
        self._install_broken: dict[str, Message] = {}
        self._install_stop = threading.Event()  # set by `close`: uv does not outlive us
        # S11: a model's layers read on the learner's text.
        self._layers = llm_layers.LayerLab(self._load_registry, self._install_stop)
        self._install_thread: threading.Thread | None = None
        self._init_setup()  # U6: « Tout installer »
        self._rerank_model: RerankerModel | None = None  # J5: the brick's, active_models first
        self._declared_rerank_model: RerankerModel | None = (
            None  # J5: `[rag.reranker]`'s (workshop)
        )
        self._rerank_stale: str | None = (
            None  # J5: an `active_models.reranking` id no longer declared
        )
        self._active_unsaved: dict[str, str] = {}  # J5: choices settings.json refused
        self._rerank_fallback: RerankerModel | None = None  # J5: loaded before a swap
        self._rerank_config_error: str | None = None
        self._rerank_missing: list[ModelFile] = []
        self._rerank_missing_text: str | None = None  # its reason, read with the files
        self._reranker: Reranker | None = None
        self._rerank_loading = False
        self._rerank_load_error: str | None = None
        self._rag_rerank = False  # launch value: `_apply_launch_config`
        self._sent_rerank = False  # what the last `send` froze, for `pending`
        self._sent_skills_history = False  # G7: likewise, the skills' placement
        # Story 20 (AD-8, AD-22): Headroom, an optional dependency, loaded while the brick is
        # wanted; why it cannot be (not installed) is read once, for the default adapter only.
        self._compressor_factory: Callable[[], Compressor] = (
            compressor_factory or headroom_adapter.HeadroomCompressor
        )
        self._compression_missing = (
            headroom_adapter.missing_fr() if compressor_factory is None else None
        )
        # Story 4 (CAP-5): the guardrails brick, an optional dependency checked once; its two
        # models (toxicity, personal data) load lazily, at the manager's first `check`.
        self._guardrails_missing = guardrails_availability.missing_fr()
        self._guardrails = GuardrailsManager(
            before_load=lambda: self._load_registry.make_room(GUARDRAIL_LOAD_BYTES, "guardrails"),
            injection_model=lambda: self._injection_choice().active,
            on_change=self._emit_bricks,
        )
        # Story 13: true while `install_prompt_guard`'s thread runs (its own `loading`
        # status, on the `injection` row only; the brick stays `idle`/`download` as before).
        self._injection_loading = False
        # S15: a load of the injection model waits for the worker; why Prompt Guard's last
        # install failed (its own block of the card, whatever model serves).
        self._injection_queued = False
        self._prompt_guard_error: str | None = None
        self._guardrail_steps = 0  # story 5: its own step counter, like `_hook_steps`
        # Story 5: the message as the history keeps it (masked by an input guardrail), and
        # whether the answer was withheld from the live stream until its output check.
        self._turn_input = ""
        self._withheld = False
        self._compression_content: CompressionContent | None = None
        self._compressor: Compressor | None = None
        self._compression_loading = False
        self._compression_load_error: str | None = None
        self._compressor_imported = False  # AD-8: its memory stays counted by the RSS once in
        self._compression_cancel: CancelToken | None = None  # J14: the step's, for a rewrite
        self._rewrites = 0  # J14: the numbering of the « résumé » calls (their `call_id`)
        # J16: the last text the compression step saw (its source and the text), what « Comparer »
        # compares; none until a step ran, and emptied with the conversation.
        self._compare_source: tuple[str, str] | None = None
        # J14: the turn whose « résumé » call failed (the next texts are not sent again), and
        # the turn whose compression failure is already traced (one `harness_error` a turn).
        self._rewrite_failed_turn: str | None = None
        self._compression_error_turn: str | None = None
        # Story 29 (« LLM nu »): the screen's requests, numbered over the session's life
        # (`llm{n}`), and the content error already traced (once per message).
        self._labs = 0
        self._lab_error_traced: str | None = None
        # S3: the reason `idle` had before the screen's request, given back after it (the
        # witness calculates with no active model too).
        self._lab_idle_reason: str | None = None
        # Story 5 of 2026-09-30: the last generation's most probable tokens by token index,
        # `{token_text, p, texts, tail}`, with the engine that read them (a switch of model
        # makes them stale; S3: the witness's own object, whose figures stay true once it is
        # released); in memory only, never in the journal. `None`: nothing kept.
        self._lab_top: tuple[Any, dict[int, dict[str, Any]]] | None = None
        # Correction F of 2026-10-05: the generator of the OUTPUT example's draws
        # (`llm_example_draw`); the tests replace it with a seeded one.
        self._example_rng = random.Random()
        # Story 30 (the RAG workshop): its runs, numbered over the session's life (`lab{n}`),
        # and its content error already traced (once per message).
        self._rag_labs = 0
        # V1.2 story 13: GraphRAG's graphs built, by what they are built from (a few kept).
        self._rag_lab_graphs: dict[str, tuple[rag_graph.Graph, int]] = {}
        self._rag_lab_graphs_lock = threading.Lock()  # read by the HTTP thread and the worker
        # V1.2 story 12: RAPTOR's trees read, by what they are read from (a few kept).
        self._rag_lab_raptors: dict[str, tuple[rag_raptor.Tree, int]] = {}
        self._rag_lab_raptors_lock = threading.Lock()
        # V1.2 story 15 (CAP-11), the Evaluate tab: the generating model of each finished run
        # (`run_id` -> label and family), the judges' verdicts kept by run, both bounded (the
        # oldest leaves), the last judgment's failure, and the local-model discovery (replaced
        # in the tests: it reads the disk and probes loopback servers).
        self._rag_generators: OrderedDict[str, tuple[str, str]] = OrderedDict()
        self._rag_copy_runs: set[str] = set()  # those of them that read a changed work copy
        # Q2: those of them that read « Mes documents » (in `_rag_copy_runs` too), and the run
        # that reads them now.
        self._rag_user_runs: set[str] = set()
        self._user_docs_run: _UserDocsRun | None = None
        self._rag_verdicts: OrderedDict[
            str, dict[str, dict[str, rag_evaluation.SessionVerdict]]
        ] = OrderedDict()
        self._rag_judge_error: str | None = None
        self._rag_judgments = 0
        self._rag_judge_discover: Callable[[], list[Any]] = lambda: discovery_module.discover(None)
        self._rag_lab_error_traced: str | None = None
        # Increment 3: FAISS and LanceDB imported (what each import added to the RSS), and
        # the ones whose import failed (a DLL blocked), then unavailable with the reason.
        self._rag_lab_imported: dict[str, int | None] = {}
        self._rag_lab_import_errors: dict[str, str] = {}
        for extra in extras.interrupted(sys.prefix):  # S13 review: « Installer » completes it
            self._install_unusable(extra, "interrupted", None)
        # The catalog the validation of an edited chain reads (`_rag_lab_recent_catalog`).
        self._rag_lab_catalog_kept: tuple[float, Any, rag_lab.Catalog] | None = None
        # V1.2 story 10: what that catalog was read for (the active model, the effective
        # window): another one reads it again, whatever its age.
        self._rag_lab_catalog_for: tuple[Any, ...] | None = None
        # V1.2 story 5: the questions the workshop ran, which `follow_up` reads as history.
        self._rag_lab_asked: list[str] = []
        # D2: the one snapshot before an erasure that « Annuler » can undo (`session/undo.py`).
        self._undo: undo.UndoSnapshot | None = None
        self._undo_clock: Callable[[], float] = time.monotonic  # the window's clock (tests)
        # V1.2 story 10 (CAG): the workshop's one prefix state, and the one an update rebuilt,
        # which becomes the entry once the update ends `ok`; both read and written under
        # `_lock`, deleted at each change of model, window or language, « vider le cache » and
        # the session's close.
        self._cag_cache: _CagEntry | None = None
        self._cag_pending: _CagEntry | None = None
        # V1.2 story 11: the main context's engine state saved once around a stage's model
        # calls (the agent's rounds, the descent's levels): each call leaves it alone.
        self._rag_lab_held = False
        # Lot 5c-1: the `[[rag_lab.embeddings]]` entries left out, traced once each.
        self._rag_lab_rejected_traced: set[str] = set()
        # Story 6 of 2026-09-30 (the MCP workshop): its exchanges, numbered (`mcp{n}`), the
        # first of its last connection, its own connection (never the brick's) and the tools
        # it listed, and its content error already traced.
        self._mcp_labs = 0
        self._mcp_lab_first = 0
        self._mcp_lab_since = 0  # the journal's `seq` before the last connection
        self._mcp_lab_conn: mcp_lab.LabConnection | None = None
        self._mcp_lab_tools: dict[str, Any] = {}
        self._mcp_lab_error_traced: str | None = None
        # Lot 4 of 2026-10-04 (AD-27): the last handshake of the open connection, what the
        # session kept of its reads and prompts (by step, for `ask` with `of`), and the server
        # the journal says open (the last `connection`, `open_server`).
        self._mcp_lab_handshake: mcp_lab.Handshake | None = None
        self._mcp_lab_kept: dict[str, dict[str, Any]] = {}
        self._mcp_lab_open: str | None = None
        self._load_content()
        # E1: whether a checked tool call ran in this session (the page Sécurité « à remplir »).
        self._agent_acted = False
        self._registry = ToolRegistry(
            self._native_tools()
            + network_tools(self.cfg, lambda: self._language, self._redirect_permission)
            + self._harness_tools(),
            self._tools_content,
            lambda: self._language,
        )
        # Languages (5/5): what the executor writes, in the session's language at each call.
        self._tool_executor = ToolExecutor(self._registry, lambda: self._language)
        self._check_subagent_tools()
        # P5: the permission table of the session (decision 7: never saved, the reset gives
        # the rules shipped back), the reason when the shipped table was invalid, and the
        # rules of the checked call running (`_checked_call`): `read_file`'s listing and the
        # redirect hops read them.
        self._provided_rules, error = permissions.load_provided(self._permission_scopes())
        self._permission_error = error
        if error is not None:
            _log.warning("content/permissions.yaml: %s", error)
        self._permission_rules: tuple[permissions.Rule, ...] = self._provided_rules
        self._permission_seq = 0
        self._call_rules: tuple[tuple[permissions.Rule, ...], bool, bool] | None = None
        self._human_allowed = False  # S37: the call running was allowed by the user (H5)
        self._tools_enabled: set[str]  # sub-options: see `_apply_launch_config`
        # MCP servers (story 6): the local one starts enabled, the public ones disabled. A
        # server is contacted only while enabled with the brick wanted (AD-15).
        self._loop: asyncio.AbstractEventLoop | None = None
        self._mcp_servers = mcp_servers(self.cfg)
        self._mcp_enabled: set[str]
        self._mcp_conns: dict[str, McpConnection] = {}
        # #5 (2026-10-04): one event per connection under way, set once its outcome is applied.
        self._mcp_pending: set[threading.Event] = set()
        self._mcp_state: dict[str, tuple[str, str | None]] = {}  # contact, reason_text
        # AD-9 (E089): a connected public server's gap to its snapshot, beyond the threshold.
        self._mcp_drift: dict[str, mcp_snapshot.Drift] = {}
        # CAP-2, CAP-3: the per-tool rule (mcp-tools.md's defaults) and the security journal;
        # a pending `ask`, by its `request_id` (`_await_mcp_authorization`, answered from the UI).
        self._mcp_policy = ToolPolicy()
        self._security_journal = SecurityJournal()
        # Story 3 (CAP-4): GitHub's device flow and token; own module, own storage.
        self._github = github_auth.GithubAuth()
        self._mcp_authorizations: dict[str, tuple[threading.Event, dict[str, str | None]]] = {}
        self._mcp_authorizations_seq = 0
        # Story 6b: documentation complète by default; the documentations loaded belong to
        # the conversation (AD-17), and wait while their server is off.
        self._mcp_lazy: bool
        self._loaded_docs: set[str] = set()
        # Skills (story 7): the skills loaded belong to the conversation (AD-17), and wait
        # while their skill is disabled.
        self._skills_enabled: set[str]
        self._loaded_skills: set[str] = set()
        self._skills_history: bool  # G7: loaded skills read in the history, not the system message
        self._hooks_enabled: set[str]
        # H5 (8b): the last validation asked, and the hooks switched off for the rest of the
        # running turn (« Autoriser et ne plus demander »), since its state is frozen.
        self._approval: _Approval | None = None
        self._approvals = 0
        self._hooks_off: set[str] = set()
        # Story 9b (AD-17): the last turn started and the conversational state it started
        # from (turn id, message, history, skills and documentations loaded), for the replay.
        # Lot A (N1): with the global memory it read, frozen for the conversation.
        self._last: LastTurn | None = None
        # S34: the resources the running turn joins to its exchange, and the public servers
        # the trifecta card last showed as read by the conversation.
        self._turn_attachments: tuple[ExchangeAttachment, ...] = ()
        self._attached_shown: tuple[str, ...] = ()
        # Lot A (N1, AD-17): the global memory the conversation reads, taken at its first
        # turn; `None` until then (the preview reads the file's current entries).
        # `(id, text)` pairs: an entry deleted or edited since leaves it at once.
        self._memory_snapshot: tuple[tuple[str, str], ...] | None = None
        # Lot A (AD-4, AD-11): the ids the engine holds for the main context after its last
        # call (`None`: nothing known, no check); why the next turn's first call may not
        # extend them (`reset`, `replay`); a sub-agent's context left in the engine's cache
        # (`stateless` or `failed`); and the last turn's status (`abandoned`).
        self._main_cache: list[int] | None = None
        self._main_segments: list[Any] | None = None  # the segments of the render behind it
        self._cache_cause: str | None = None
        self._cache_cleared = False  # V1.3 story 3: « Vider le cache » since the last call
        self._cache_evicted: str | None = None
        self._last_status: str | None = None
        # V1.4 story 4 (CAP-5): the last turn refused by a main-context overflow with an
        # exchange to compact, and the strategies computed then (`compaction.Plan`).
        self._overflowed: str | None = None
        self._overflow_plans: dict[str, compaction.Plan] = {}
        self._turn_called = False  # the running turn made a main call (`abandoned`)
        # FinOps: the running turn's cloud calls' costs (main and sub-agent), for `turn_ended`.
        self._turn_costs: list[CallCost] = []
        # Story 7 (CAP-7): each call's own (prompt_tokens, output_tokens), same order as
        # `_turn_costs`/`_turn_impacts` (main and sub-agent), for the sub-agent's own line.
        self._turn_call_tokens: list[tuple[int, int]] = []
        # Story Q14: what the running turn called and read, for `turn_ended.summary`.
        self._turn_summary = new_turn_summary()
        # GreenOps: the running turn's estimated footprints (cloud and local, sub-agent
        # included), for `turn_ended`; CodeCarbon around each local call, counted by the
        # memory budget at its first use.
        self._turn_impacts: list[Impact] = []
        self._greenops_warm_up: threading.Thread | None = None  # the last warm-up (tests)
        self._local_meter = LocalMeter(
            self.cfg.local_gco2e_per_kwh,
            check=lambda: self._load_registry.check_component(
                "CodeCarbon", self.cfg.greenops_codecarbon_cost_bytes, GREENOPS_CODECARBON
            ),
            grant=lambda: self._load_registry.grant(
                "CodeCarbon", self.cfg.greenops_codecarbon_cost_bytes, GREENOPS_CODECARBON
            ),
        )
        self._save_failed = False  # the last `_save_main_state` failed (not unavailable)
        # Configuration frozen by the last `send`: `pending` is measured against it.
        self._sent: tuple[
            frozenset[str],
            str,
            frozenset[str],
            frozenset[str],
            bool,
            frozenset[str],
            frozenset[str],
        ]
        self._apply_launch_config()
        # Story 10 (AD-19): the programme, and the scenario launched last (`None` at launch
        # and after a reset).
        self._scenarios: ScenariosContent | None = None
        self._active_scenario: str | None = None
        # Lot H (H1): the guided tour. Shown by default; the setting survives a reset, the
        # facts (`guide.evaluate`'s) restart at each launch. Under `_lock`; `_guide_lock`
        # orders the `guide_changed` (the last one emitted is the last state computed).
        self._guide_enabled = True
        self._guide_facts: list[guide.Fact] = []
        self._guide_emitted: dict[str, Any] | None = None
        self._guide_lock = threading.Lock()
        # Lot H (H4): the trainer mode, the session's own (never global: server mode, lot I,
        # keeps one per person) and in memory only; a reset keeps it, as the tour's setting.
        self._trainer_mode = False
        # Lot H (H2): the chosen journey and the scenarios done, the session's own and in memory
        # only (never `settings.json`, shared by every session of the data folder: lot I). The
        # learner's browser keeps them and gives them back (`restore_progress`); a reset keeps them.
        self._journey: str = FULL_JOURNEY
        self._done: list[str] = []
        self._load_scenarios()
        self._emit_memory()
        # V1.5 story 4 (CAP-4): the agent cases' executor, and its run under way (read under
        # `_lock`); neither `reset()` nor `_reconfigure` touches them.
        from harness_lab.session.agent_eval_runner import AgentEvalRunner

        self._eval_run: Run | None = None
        self.agent_eval = AgentEvalRunner(self)

    def _apply_launch_config(self) -> None:
        """The launch configuration, applied again by a reset or before a scenario: no
        brick, default sub-options and system prompt, nothing sent yet."""
        self._wanted = set()
        self._custom_prompt = None
        # Offline tools start enabled; network tools start disabled (story 5b). Harness and
        # MCP tools are no sub-option: the session alone decides when they are offered.
        self._tools_enabled = {
            n
            for n in self._registry.names
            if not (spec := self._registry.get(n)).network
            and spec.source != "harness"
            and not spec.is_mcp
            and spec.default_enabled
        }
        # MCP servers (story 6): the local one starts enabled, the public ones disabled.
        self._mcp_enabled = {"local"} & set(self._mcp_servers)
        self._mcp_lazy = False  # story 6b: documentation complète by default
        self._skills_history = self._sent_skills_history = False  # G7: in the system message
        self._rag_rerank = self._sent_rerank = False  # story 16: no reranking at launch
        self._auto_clear = False  # P6 (decision 8): the automatic clearing, unticked
        self._trap_document = False  # E1: the trapped document stays out of `read_file`
        self._skills_enabled = set(self._skill_ids())  # story 7: all enabled
        self._hooks_enabled = set(self._hook_ids()) - {"h5"}  # story 8: H5 disabled (8b, Q1)
        self._sent = (
            frozenset(),
            self._default_prompt,
            frozenset(),
            frozenset(),
            False,
            frozenset(self._skills_enabled),
            frozenset(self._hooks_enabled),
        )

    # ---------- state ----------

    def _set_state(self, state: str, reason_text: str | None = None) -> None:
        with self._lock:
            self.state, self.reason_text = state, reason_text
        self._emit_state()

    def active_model(self) -> dict[str, Any] | None:
        """AD-12: the model indicator's only source, from the file or the cloud entry."""
        if self._cloud is not None:
            return active_model(self._cloud, self._language)
        if self._model_name is None:
            return None
        active = self._active
        if active is not None and active.kind == "server":
            return self._model_payload(active)
        return {
            "id": self._model_name,
            "label": self._model_name,
            "hosting": "local",
            "kind": "file",
            "ref": active.ref if active is not None else None,
        }

    def _emit_state(self) -> None:
        with self._lock:
            state, reason_text = self.state, self.reason_text
            language, locked = self._language, self._conversation_started()
            # Review (story 13): a job without a cancel token (`uv sync`) offers no « Arrêter ».
            jobs = ("download", "index_build")
            stoppable = self._download_cancel is not None if state in jobs else None
            if state == "agent_eval":  # V1.5 story 4: « Arrêter » stops the run
                stoppable = True
            # J7 review: the `download_model` target in flight, so a card whose own model is
            # not the one downloading shows its « Télécharger » greyed with the progress.
            target = self._downloading_target if state == "download" else None
            batch = self._download_batch.progress() if target and self._download_batch else None
            setup = self._setup.progress() if target and self._setup else None
        self._journal().emit(
            "session_state",
            {
                "state": state,
                "reason_text": reason_text,
                "stoppable": stoppable,
                "download_target": target,
                "download_batch": batch,
                "setup": setup,
                "active_model": self.active_model(),
                "language": language,
                "language_locked": locked,
            },
        )

    def emit_initial(self) -> None:
        self._emit_state()
        self._emit_architecture()
        self._emit_bricks()
        self._emit_window_state()  # story 26: the window panel, before any model
        self._emit_guide()  # H1

    def _drawn_components(self, brick: BrickDeclaration) -> list[Component]:
        """A tool or an MCP server is drawn only while its sub-option is enabled."""
        with self._lock:
            if brick.id == "tools":
                enabled = {f"tools.{name}" for name in self._tools_enabled}
            elif brick.id == "mcp":
                enabled = {f"mcp.{server}" for server in self._mcp_enabled}
            elif brick.id == "skills":
                enabled = {f"skills.{skill}" for skill in self._skills_enabled}
            elif brick.id == "hooks":
                enabled = {f"hooks.{hook}" for hook in self._hooks_enabled}
            elif brick.id == "short_memory":  # V1.4 story 4: the summary call, never drawn
                enabled = {c.id for c in brick.components if c.id != compaction.COMPONENT}
            elif brick.id == "rag":  # story 16: the reranker while its sub-option is enabled
                enabled = {c.id for c in brick.components if c.id != RAG_RERANKER}
                enabled |= {RAG_RERANKER} if self._rag_rerank else set()
            else:
                return list(brick.components)
        return [c for c in brick.components if c.id in enabled]

    def _mcp_label(self, server_id: str) -> str:
        text = self._mcp_content.servers.get(server_id) if self._mcp_content else None
        return text.label_text if text else server_id

    def _hook_ids(self) -> list[str]:
        """The declared hooks, in the registry's order, which is their call order."""
        brick = self._bricks.get("hooks")
        return [c.id.removeprefix("hooks.") for c in brick.components] if brick else []

    def _hook_label(self, hook_id: str) -> str:
        text = self._hooks_content.hooks.get(hook_id) if self._hooks_content else None
        return text.label_text if text else hook_id

    def _skill_ids(self) -> list[str]:
        """The declared skills, in the registry's order."""
        brick = self._bricks.get("skills")
        return [c.id.removeprefix("skills.") for c in brick.components] if brick else []

    def _skill_text(self, skill_id: str) -> SkillText | None:
        return self._skills_content.skills.get(skill_id) if self._skills_content else None

    def _skill_label(self, skill_id: str) -> str:
        text = self._skill_text(skill_id)
        return text.label_text if text else skill_id

    def _mcp_tools(self, server_id: str) -> list[str]:
        """The names the registry exposes for `server_id`'s tools."""
        return [n for n in self._registry.names if n.startswith(f"{server_id}__")]

    def _mcp_node(self, node: dict[str, Any], server_id: str) -> None:
        """AD-12: an MCP server node carries its connection state and its tools."""
        with self._lock:
            contact, why = self._mcp_state.get(server_id, ("not_contacted", None))
        text = self._mcp_content.servers.get(server_id) if self._mcp_content else None
        node.update(
            kind="mcp_server",
            label_text=self._mcp_label(server_id),
            contact=contact,
            tools=self._mcp_tools(server_id) if contact == "available" else [],
        )
        if node["hosting"] == "network" and text is not None:  # story 34, AD-19
            node["sends_text"] = text.sends_text
        if node["available"] and contact == "unavailable":
            node["available"], node["reason_text"] = False, self._text(why)

    def _emit_architecture(self) -> None:
        with self._emit_lock:
            self._emit_architecture_now()

    def _emit_architecture_now(self) -> None:
        """AD-12: a component is drawn as soon as its brick is `wanted`, even unavailable."""
        always = self._caps is not None and self._caps.reasoning_always
        with self._lock:
            # A model that always reasons draws the reasoning brick, as its card shows it on.
            wanted = [
                b
                for b in self._bricks.values()
                if b.id in self._wanted or (always and b.id == "reasoning")
            ]
        model = {**_CORE_MODEL, "model": self._model_name}
        edges: list[dict[str, Any]] = []
        active = self._active
        if self._cloud is not None:  # AD-12: drawn in the network zone, with its provider
            model |= {"hosting": "network", "provider": self._cloud.provider}
            edges.append({"from": "core.harness", "to": "core.model", "crosses_boundary": True})
        elif active is not None and active.kind == "server":
            # Story 18: a process of this workstation apart from the harness; the call stays
            # on the loopback, it never crosses the workstation's boundary.
            model |= {
                "process": "external",
                "provider": active.provider,
                "server_url": getattr(active.server, "server_url", None),
            }
            edges.append({"from": "core.harness", "to": "core.model", "crosses_boundary": False})
        nodes: list[dict[str, Any]] = [_CORE_HARNESS, model]
        if any(b.id == "subagent" for b in wanted):  # AD-11: a second context, L3: its model
            available, reason_text = self._availability("subagent")
            own = self._subagent_node()
            sub_model = {
                **(_CORE_MODEL if own else model),
                "id": "core.model_sub",
                "label_text": self._t("session.architecture.model_sub"),
                "available": available,
                "reason_text": reason_text,
            }
            sub_model |= own if available else {k: v for k, v in own.items() if k != "reason_text"}
            nodes.append(sub_model)
            # As `core.model`: an edge only across the boundary.
            if sub_model["hosting"] == "network":
                edges.append(
                    {"from": "core.harness", "to": "core.model_sub", "crosses_boundary": True}
                )
        components = {b.id: self._drawn_components(b) for b in wanted}
        # A file node is drawn once a drawn component points to it: its brick, its label
        # and what its tooltip adds.
        targets = {t for cs in components.values() for c in cs for t in c.edges_to}
        files = {
            "file.demo_dir": (
                "tools",
                self._tools_content.demo_dir_label_text if self._tools_content else "demo_files",
                None,
            ),
            AUDIT: (
                "hooks",
                self._hooks_content.audit_label_text if self._hooks_content else "audit.log",
                str(config.audit_path()),
            ),
            MEMORY: (
                "global_memory",
                self._memory_content.file_label_text if self._memory_content else "memory.json",
                str(config.memory_path()),
            ),
            RAG_INDEX: (
                "rag",
                self._rag_content.index_label_text if self._rag_content else "rag_index.sqlite",
                self._rag_index_detail(),
            ),
        }
        for file_id, (brick_id, label, detail_text) in files.items():
            if file_id not in targets or brick_id not in self._bricks:
                continue
            available, reason_text = self._availability(brick_id)
            nodes.append(
                {
                    "id": file_id,
                    "kind": "file",
                    "hosting": "local",
                    "label_text": label,
                    "wanted": True,
                    "available": available,
                    "reason_text": reason_text,
                    "detail_text": detail_text,
                }
            )
        drawn = {n["id"] for n in nodes} | {c.id for cs in components.values() for c in cs}
        for brick in wanted:
            available, reason_text = self._availability(brick.id)
            for component in components[brick.id]:
                hosting = "network" if component.hosting == "network_service" else "local"
                cloud_rag = component.id == "rag.retriever" and isinstance(
                    self._rag_model, config.CloudEmbedding
                )
                if cloud_rag:  # J9
                    hosting = "network"
                is_tool = component.kind == "tool"
                is_skill = component.kind == "skill"
                is_hook = component.kind == "hook"
                node = {
                    "id": component.id,
                    "kind": component.kind if is_tool or is_skill or is_hook else "brick",
                    "hosting": hosting,
                    "label_text": (
                        self._registry.label(component.id.removeprefix("tools."))
                        if is_tool
                        else self._skill_label(component.id.removeprefix("skills."))
                        if is_skill
                        else self._hook_label(component.id.removeprefix("hooks."))
                        if is_hook
                        else self._label(brick.id)
                    ),
                    "wanted": True,
                    "available": available,
                    "reason_text": reason_text,
                }
                if is_tool and hosting == "network":
                    name = component.id.removeprefix("tools.")
                    contact, why = self._tool_executor.contact.get(name, ("not_contacted", None))
                    node["contact"] = contact
                    node["sends_text"] = self._registry.sends(name)  # story 34, AD-19
                    if available and contact == "unavailable":
                        node["available"], node["reason_text"] = False, self._text(why)
                if component.kind == "mcp_server":
                    self._mcp_node(node, component.id.removeprefix("mcp."))
                if is_skill:  # its tooltip gives its description and state (FR-3)
                    skill_id = component.id.removeprefix("skills.")
                    text = self._skill_text(skill_id)
                    with self._lock:
                        node["loaded"] = skill_id in self._loaded_skills
                    node["detail_text"] = text.description if text else None
                if is_hook and self._hooks_content:  # its tooltip says when it acts
                    hook = self._hooks_content.hooks.get(component.id.removeprefix("hooks."))
                    node["detail_text"] = hook.description_text if hook else None
                if component.id == "rag.retriever" and self._rag_model is not None:
                    node["detail_text"] = self._t(
                        "session.architecture.embedding_cloud"
                        if cloud_rag
                        else "session.architecture.embedding",
                        model=self._rag_model.label_text if cloud_rag else self._rag_model.id,
                    )
                if component.id == RAG_RERANKER:  # story 16: its label, model and own reason
                    if self._rag_content is not None:
                        node["label_text"] = self._rag_content.rerank_label_text
                    if self._rerank_model is not None:
                        node["detail_text"] = self._t(
                            "session.architecture.reranking", model=self._rerank_model.id
                        )
                    ok, why = self._rerank_availability()
                    if node["available"] and not ok:
                        node["available"], node["reason_text"] = False, self._text(why)
                if component.id == "compression.compressor":
                    node["detail_text"] = self._t(
                        "session.architecture.compressor", label=self._compressor_label()
                    )
                nodes.append(node)
                edges += [
                    {"from": component.id, "to": target, "crosses_boundary": hosting == "network"}
                    for target in component.edges_to
                    if target in drawn  # e.g. a `file.*` node not emitted yet
                ]
        self._journal().emit("architecture_changed", {"nodes": nodes, "edges": edges})

    def _pending_ids(self) -> set[str]:
        """Bricks whose effect on the next turn differs from what the last `send` froze."""
        mcp_tools = frozenset(self._mcp_tool_names())
        with self._lock:
            (
                sent_wanted,
                sent_prompt,
                sent_tools,
                sent_mcp,
                sent_lazy,
                sent_skills,
                sent_hooks,
            ) = self._sent
            pending = set(self._wanted) ^ sent_wanted
            prompt = self._custom_prompt or self._default_prompt
            if "system_prompt" in self._wanted and prompt != sent_prompt:
                pending.add("system_prompt")
            if "tools" in self._wanted and self._tools_enabled != sent_tools:
                pending.add("tools")
            mcp_changed = mcp_tools != sent_mcp or self._mcp_lazy != sent_lazy
            if "mcp" in self._wanted and mcp_changed:
                pending.add("mcp")
            if "skills" in self._wanted and self._skills_enabled != sent_skills:
                pending.add("skills")
            if "hooks" in self._wanted and self._hooks_enabled != sent_hooks:
                pending.add("hooks")
            if "rag" in self._wanted and self._rag_rerank != self._sent_rerank:  # story 16
                pending.add("rag")
            if "skills" in self._wanted and self._skills_history != self._sent_skills_history:
                pending.add("skills")  # G7
        return pending

    def _mcp_options(self) -> list[dict[str, Any]]:
        with self._lock:
            enabled = set(self._mcp_enabled)
            drifts = dict(self._mcp_drift)
        return [
            {
                "id": server.id,
                "label_text": self._mcp_label(server.id),
                "enabled": server.id in enabled,
                "hosting_text": self._t(
                    "session.hosting.network" if server.network else "session.hosting.local"
                ),
                "network": server.network,
                # AD-9 (E089): its live tools drift from its snapshot beyond the threshold.
                "drift_text": self._drift_text(server.id, drifts[server.id])
                if server.id in drifts
                else None,
            }
            | self._primitives_option(server)  # S34
            for server in self._mcp_servers.values()
            # Story 3 (CAP-4): GitHub is an Atelier MCP server only, never a Harnais brick
            # sub-option (its own OAuth block lives on the MCP page, not here).
            if server.id != "github"
        ]

    def _skill_options(self) -> list[dict[str, Any]]:
        with self._lock:
            enabled = set(self._skills_enabled)
        return [
            {
                "id": skill_id,
                "label_text": self._skill_label(skill_id),
                "enabled": skill_id in enabled,
                "hosting_text": "Local",
                "network": False,
            }
            for skill_id in self._skill_ids()
        ]

    def _hook_options(self) -> list[dict[str, Any]]:
        with self._lock:
            enabled = set(self._hooks_enabled)
        return [
            {
                "id": hook_id,
                "label_text": self._hook_label(hook_id),
                "enabled": hook_id in enabled,
                "hosting_text": "Local",
                "network": False,
            }
            for hook_id in self._hook_ids()
        ]

    def _short_memory_options(self) -> list[dict[str, Any]]:
        """P6: the short memory's one sub-option, the automatic clearing of the old tool
        results at `clear_ratio` (greyed with the brick's reason while the brick is off)."""
        with self._lock:
            enabled = self._auto_clear
        percent = self._n(round(self.cfg.clear_ratio * 100))
        return [
            {
                "id": AUTO_CLEAR,
                "label_text": self._t("session.compaction.auto_clear", percent=percent),
                "enabled": enabled,
                "hosting_text": self._t("session.hosting.local"),
                "network": False,
            }
        ]

    def _tool_options(self) -> list[dict[str, Any]]:
        with self._lock:
            enabled = set(self._tools_enabled)
        options = []
        for name in self._registry.names:
            spec = self._registry.get(name)
            # MCP tools are the mcp brick's servers; harness tools are no sub-option.
            if spec is None or spec.is_mcp or spec.source == "harness":
                continue
            options.append(
                {
                    "id": name,
                    "label_text": self._registry.label(name),
                    "enabled": name in enabled,
                    "hosting_text": self._t(
                        "session.hosting.network" if spec.network else "session.hosting.local"
                    ),
                    "network": spec.network,
                }
            )
        todo = self._tools_content.write_todos if self._tools_content else None
        if todo is not None and self._registry.get(WRITE_TODOS) is not None:
            option = {
                "id": TODOS,
                "label_text": todo.label_text,
                "enabled": TODOS in enabled,
                "hosting_text": self._t("session.hosting.local"),
                "network": False,
            }
            if TODOS in enabled and self._cloud is None:  # P1: a local model, never greyed
                option["note_text"] = todo.note_text
            options.append(option)
        return options

    def _limits_fr(self) -> str:
        return self._t(
            "session.bricks.limits",
            calls=self.cfg.tool_max_calls,
            retries=self.cfg.tool_max_retries,
        )

    def _subagent_card(self) -> dict[str, Any]:
        """Story 19: the sub-agent card's bounds (no sub-option)."""
        tools = ", ".join(self._registry.label(n) for n in self.cfg.subagent_tools) or self._t(
            "tools.check.none"
        )
        n = self.cfg.subagent_max_calls
        return {
            "limits_text": self._t("session.bricks.subagent_limits", count=n, tools=tools),
            "agent_roles": [  # P3: the tools each one may get, enabled or not
                {
                    "role_id": role.id,
                    "label_text": role.label_text,
                    "description_text": role.description_text,
                    "tools": [n for n in self._subagent_known_tools() if n in role.tools],
                }
                for role in self._agent_roles.values()
            ],
        } | self._subagent_choice_card()  # L3

    def _outbound_fr(self, brick_id: str, content: BrickContent | None) -> str | None:
        """Story 23: the card's « what leaves the workstation, and where to read it », built
        from `content/bricks/*.yaml` (AD-19): the network tools, in the registry's order, and
        the public MCP servers. None for a brick with nothing that can leave."""
        if content is None or content.outbound_text is None or brick_id not in ("tools", "mcp"):
            return None
        # Story 3 (CAP-4): GitHub is an Atelier MCP server only, excluded here like every
        # other Harnais brick listing of the public servers (see `_mcp_options`).
        servers = [
            self._mcp_label(s.id)
            for s in self._mcp_servers.values()
            if s.network and s.id != "github"
        ]
        tools: list[str] = []
        if brick_id == "tools":
            tools = [o["label_text"] for o in self._tool_options() if o["network"]]
            if not tools and not servers:
                return None
        elif not servers:
            return None
        try:
            lang = self._language
            return content.outbound_text.format(
                tools=join(tools, lang) or msg("session.outbound.no_tool", lang),
                servers=join(servers, lang) or msg("tools.check.none", lang),
            )
        except (KeyError, IndexError, ValueError, AttributeError, TypeError) as exc:
            # A placeholder the session does not fill (`{x}`, `{tools.x}`, `{0}`): no line,
            # but the cards still go out.
            _log.warning("outbound_text of %s ignored: %s: %s", brick_id, type(exc).__name__, exc)
            return None

    def _path_modules(self) -> list[tuple[int, list[str]]]:
        """K7: the modules of the path shown (the whole programme or the chosen journey), each
        with its number in the programme (from 1) and the scenarios of it that the path holds;
        a module the path does not visit is left out."""
        scenarios = self._scenarios
        if scenarios is None:
            return []
        journey = scenarios.journeys.get(self._progress()["journey"])
        path = set(journey.scenarios) if journey is not None else None
        result = []
        for rank, module in enumerate(scenarios.program, start=1):
            wanted = [i for i in module.scenarios if path is None or i in path]
            if wanted:
                result.append((rank, wanted))
        return result

    def _first_modules(self) -> dict[str, int]:
        """K7: for each brick, the number of the first module of the path shown whose scenarios
        (those the path holds) turn it on. A brick no module of the path lights has no entry:
        the map tells it is outside this path."""
        scenarios = self._scenarios
        first: dict[str, int] = {}
        for rank, wanted in self._path_modules():
            for scenario_id in wanted:
                for brick_id in scenarios.scenarios[scenario_id].bricks:
                    first.setdefault(brick_id, rank)
        return first

    def _modules_done(self) -> list[int]:
        """K7: the numbers of the modules done on the path shown: every scenario of the module
        that this path holds is done."""
        done = set(self._progress()["done"])
        return [rank for rank, wanted in self._path_modules() if all(i in done for i in wanted)]

    def _emit_bricks(self) -> None:
        with self._emit_lock:
            self._emit_bricks_now()

    def _emit_bricks_now(self) -> None:
        pending = self._pending_ids()
        with self._lock:
            wanted = set(self._wanted)
            custom = self._custom_prompt
            lazy = self._mcp_lazy
        bricks = []
        first_modules = self._first_modules()
        for brick in self._bricks.values():
            available, reason_text = self._availability(brick.id)
            content = self._content.get(brick.id)
            bricks.append(
                {
                    "id": brick.id,
                    "label_text": self._label(brick.id),
                    "category": brick.category,
                    "group": brick.group,
                    "subsystem": brick.subsystem,
                    "roles": list(brick.roles),
                    "sensor_kind": brick.sensor_kind,
                    "first_module": first_modules.get(brick.id),
                    "summary_text": content.summary_text if content else "",
                    "category_text": content.category_text if content else brick.category,
                    "hosting_text": content.hosting_text if content else "",
                    "explanation_text": self._explanation(content),
                    "wanted": brick.id in wanted,
                    "available": available,
                    "reason_text": reason_text,
                    # S13: not in the sentence, a button beside it.
                    "install": self._install_offer(missing_extra(reason_text)),
                    "pending": brick.id in pending,
                    "options": (
                        self._tool_options()
                        if brick.id == "tools"
                        else self._mcp_options()
                        if brick.id == "mcp"
                        else self._skill_options()
                        if brick.id == "skills"
                        else self._hook_options()
                        if brick.id == "hooks"
                        else self._short_memory_options()
                        if brick.id == "short_memory"
                        else []
                    ),
                    "limits_text": self._limits_fr() if brick.id == "tools" else None,
                    "outbound_text": self._outbound_fr(brick.id, content),
                    "workshop_link": (
                        content.workshop_link.model_dump()
                        if content and content.workshop_link
                        else None
                    ),
                }
            )
            if brick.id == "reasoning":
                bricks[-1]["always_text"] = self._always_fr()
                bricks[-1]["limits_text"] = self._reasoning_budget_fr()
            if brick.id == "global_memory":
                bricks[-1] |= self._memory_card()
            if brick.id == "subagent" and self._subagent_content is not None:
                bricks[-1] |= self._subagent_card()
            if brick.id == "rag":
                bricks[-1] |= self._rag_offers() | {"rerank": self._rerank_card()}
                bricks[-1]["index_notes"] = self._rag_cloud_notes()  # J9
            if brick.id == "compression" and self._compression_content is not None:
                bricks[-1]["limits_text"] = self._compression_content.limits_text.format(
                    min_chars=self.cfg.compression_min_chars
                )
                bricks[-1]["variants"] = self._variants_card()  # J14
            if brick.id == "mcp":
                bricks[-1] |= {
                    "mode": "lazy" if lazy else "full",
                    "lazy_label_text": (
                        self._mcp_content.lazy_label_text if self._mcp_content else "Lazy loading"
                    ),
                }
            if brick.id == "skills" and self._skills_content is not None:
                bricks[-1] |= {
                    "placement": "history" if self._skills_history else "system",
                    "placement_label_text": self._skills_content.placement_label_text,
                    "placement_note_text": self._skills_content.placement_note_text,
                }
            if brick.id == "hooks":  # P5: the permission table, and why it is the built-in one
                bricks[-1]["permission_rules"] = self._permission_rows()
                bricks[-1]["note_text"] = self._permission_note()
            if brick.id == "guardrails":
                bricks[-1]["guardrails"] = self._guardrails_card()
        text = custom if custom is not None else self._default_prompt
        self._attached_shown = self._attached_servers()  # S34: see `_emit_attached`
        self._journal().emit(
            "bricks_changed",
            {
                "bricks": bricks,
                "system_prompt": {"text": text, "is_default": text == self._default_prompt},
                "trifecta": self._trifecta_state(),  # E1: recomputed at each change
                "greenops_install": None
                if not self._extra_missing("greenops")
                else self._install_offer("greenops"),
            },
        )
        # H1: `brick_off` and `prompt_changed` read the state the page was just sent.
        is_default = text == self._default_prompt
        self._guide_observe(
            ("bricks", frozenset(wanted), text, is_default, self._guide_options(bricks))
        )

    def _guide_options(self, cards: list[dict[str, Any]]) -> frozenset[str]:
        """V7: what `option_on`, `option_off` and `trio_cut` read, from the cards just sent: the
        options switched on, each guardrail's mode, `trio` while the three sides are lit."""
        on = {f"{c['id']}.{o['id']}" for c in cards for o in c["options"] if o["enabled"]}
        for card in cards:
            on |= {f"guardrails.{g['id']}={g['mode']}" for g in card.get("guardrails", [])}
            if (card.get("rerank") or {}).get("enabled"):
                on.add("rag.rerank")
        if trifecta(self._trifecta_config()).count == 3:
            on.add("trio")
        return frozenset(on)

    def _trifecta_config(self) -> TrifectaConfig:
        """E1: what the model is offered now, for the « trio létal » rule."""
        with self._lock:
            wanted = set(self._wanted)
            tools = set(self._tools_enabled) if "tools" in wanted else set()
            hooks = set(self._hooks_enabled) if "hooks" in wanted else set()
            servers = set(self._mcp_enabled) if "mcp" in wanted else set()
            trap = self._trap_document
        network = set()
        for name in tools:
            spec = self._registry.get(name)
            if spec is not None and spec.network:
                network.add(name)
        public = tuple(
            i for i in sorted(servers) if i in self._mcp_servers and self._mcp_servers[i].network
        )
        rules = {row["id"]: row["rule"] for row in self._mcp_policy.matrix()}
        rows = {"github": ("github_read", "github_write")}
        outbound = tuple(
            i
            for i in public
            if any(rules.get(r) not in ("ask", "deny") for r in rows.get(i, ("network",)))
        )
        return TrifectaConfig(
            tools=frozenset(tools),
            network_tools=frozenset(network),
            hooks=frozenset(hooks),
            rag="rag" in wanted,
            trap_document=trap,
            mcp_public=public,
            mcp_outbound=outbound,
            mcp_attached=self._attached_servers(),  # S34
        )

    def _trifecta_state(self) -> dict[str, Any]:
        """E1: the « trio létal » card, its texts in the session's language (page Sécurité,
        and the band of a scenario with `show_trifecta`); G2 reuses it."""
        result = trifecta(self._trifecta_config())
        sources = {
            TRAP_SOURCE: self._t("security.trifecta.trap_source"),
            RAG_SOURCE: self._t("security.trifecta.rag_source"),
        }
        bricks = {"private": "hooks", "untrusted": "tools", "outbound": "hooks"}
        sides = []
        for side in result.sides:
            if side.id == "untrusted":
                # Review E1, pass 2: the setting that removes it is that of what lights it: a
                # tool (or the trapped document, through read_file), else the RAG, else MCP.
                tool = any(s in UNTRUSTED_TOOLS or s == TRAP_SOURCE for s in side.sources)
                bricks["untrusted"] = (
                    "tools"
                    if tool or not side.sources
                    else "rag"
                    if RAG_SOURCE in side.sources
                    else "mcp"
                )
            state = "lit" if side.on else side.removed_by
            named = join([sources.get(n, n) for n in side.sources], self._language)
            sides.append(
                {
                    "id": side.id,
                    "on": side.on,
                    "label_text": self._t(f"security.trifecta.sides.{side.id}"),
                    "status_text": self._t(
                        "security.trifecta.lit" if side.on else "security.trifecta.removed"
                    ),
                    "state_text": self._t(
                        f"security.trifecta.state.{side.id}_{state}", sources=named
                    ),
                    "fix_text": self._trifecta_fix(side.id) if side.on else None,
                    "brick": bricks[side.id],
                }
            )
        removed = [
            self._t("security.trifecta.quoted", label=s["label_text"]) for s in sides if not s["on"]
        ]
        verdict = (
            self._t("security.trifecta.verdict.complete")
            if result.complete
            else self._t(
                "security.trifecta.verdict.removed",
                count=result.count,
                sides=join(removed, self._language),
            )
        )
        return {
            "complete": result.complete,
            "count": result.count,
            "title_text": self._t("security.trifecta.title"),
            "verdict_text": verdict,
            "note_text": self._t("security.trifecta.note"),
            "go_text": self._t("security.trifecta.go"),
            # Review E1 (rule C1): the folded band's one line.
            "summary_text": self._t("security.trifecta.summary", count=result.count),
            "sides": sides,
        }

    def _journal(self) -> _RenderingJournal:
        """Languages (5/5): the journal, every `Message` of a payload written in the
        session's language as it is emitted (the texts built far from the session)."""
        return _RenderingJournal(get_journal(), self._language)

    @staticmethod
    def _mo_lazy(n: int) -> Lazy:
        """Bytes in decimal Mo, rounded (story 15), in the language rendered in."""
        return Lazy(lambda lang: number(round(n / 1_000_000), lang))

    @staticmethod
    def _num_lazy(n: int) -> Lazy:
        """A count of tokens, in the language its message is rendered in (« 8 192 »)."""
        return Lazy(lambda lang: number(n, lang))

    @staticmethod
    def _size_lazy(n: int) -> Lazy:
        """A size (« 448 Mo », « 1,8 Go »), in the language its message is rendered in."""
        return Lazy(lambda lang: config.size_fr(n, lang))

    @staticmethod
    def _bound_lazy(source: str, window: int, provider: str | None = None) -> Lazy:
        """Story 26: « (bornée à … par …) » after a window, or nothing, in the language its
        message is rendered in."""

        def bound(lang: str) -> str:
            text = bound_fr(source, window, provider, lang)
            return f" ({text})" if text else ""

        return Lazy(bound)

    def _decimal(self, text: str) -> str:
        """A decimal written with `.`, in the session's language (« 12,5 » but in English)."""
        return text if self._language == "en" else text.replace(".", ",")

    def _n(self, n: float) -> str:
        """A count in the session's language: « 8 192 », « 8,192 », « 8.192 »."""
        return number(n, self._language)

    def _trifecta_fix(self, side_id: str) -> str:
        """The setting that removes a lit side. S34: a public server's resource still in the
        conversation is removed with it, not by switching the server off."""
        attached = self._attached_servers() if side_id == "untrusted" else ()
        fix = self._t(f"security.trifecta.fix.{side_id}")
        if not attached:
            return fix
        names = join([self._mcp_label(s) for s in attached], self._language)
        return self._t("security.trifecta.fix_attached", servers=names, fix=fix)

    def _t(self, key: str, /, **kw: Any) -> str:
        """Languages (5/5): the message `key` of `messages.yaml` in the session's language."""
        return msg(key, self._language, **kw)

    def _text(self, value: Any) -> Any:
        """Languages (5/5): a `Message` or a `KeyedError` written in the session's language
        where it is placed (an event, the state, the context), as a `Said` (a `str` that
        keeps its `Message`, for the terminal); anything else as it is."""
        return said(value, self._language)

    def _error(self, message_text: str, exc: BaseException | str, effect_text: str) -> None:
        """A `harness_error`: its texts (`Message`s, or a keyed exception as the cause) in
        the session's language; a third party's exception text stays as it is."""
        if isinstance(exc, str | Message):
            cause = self._text(exc)
        elif isinstance(exc, KeyedError):
            kind = getattr(exc, "shown_name", type(exc).__name__)
            cause = self._text(Message("session.cause", kind=kind, text=exc.message))
        else:
            cause = f"{type(exc).__name__}: {exc}"
        self._journal().emit(
            "harness_error",
            {
                "message_text": self._text(message_text),
                "cause": cause,
                "effect_text": self._text(effect_text),
            },
        )

    def _localized(self, load: Callable[..., Any], *args: Any) -> Any:
        """Languages (1/5, AD-19): `load(*args)` in the session's language. A translation
        that fails is traced (`harness_error`), then the French file answers; the French
        file's own failure is raised, for the caller to trace as before."""
        lang = self._language
        if lang == config.DEFAULT_LANGUAGE:
            # Always the session's language, never `settings.json`'s; a loader a test replaces
            # without `lang` is called as it is.
            return load(*args, lang=lang) if _takes_lang(load) else load(*args)
        try:
            return load(*args, lang=lang)
        except Exception as exc:  # noqa: BLE001 - AD-19: traced, then French
            content = load(*args, lang=config.DEFAULT_LANGUAGE)
            self._error(
                msg("session.translation_invalid.message", lang, lang=lang),
                exc,
                msg("session.translation_invalid.effect", lang),
            )
            return content

    def join(self) -> None:
        """Wait until the worker has run everything submitted so far."""
        self._executor.submit(lambda: None).result()

    def close(self) -> None:
        self._install_stop.set()  # S13: uv gets a short delay while the rest closes
        if self.agent_eval.running:  # V1.5 story 4: the run stops, its thread is waited for
            self.agent_eval.close()  # review 4a: it waits no more, restores nothing
            self.stop()
            self.agent_eval.join(5.0)
        self._cag_drop()  # V1.2 story 10: the CAG state freed with the session
        self._rag_mcp_halt(None)  # V1.2 story 20: the exposed server stops with the session
        self.stop()
        with self._lock:
            conns = list(self._mcp_conns.values())
            self._mcp_conns.clear()
        for conn in conns:  # AD-21: no local server outlives HarnessLab
            conn.close(wait=not self._on_loop())
        # Story 6 of 2026-09-30: its own too (lot 4: `mcp_lab_closed{session_close}`).
        self._mcp_lab_drop(wait=not self._on_loop(), cause="session_close")
        self._executor.shutdown(wait=True, cancel_futures=True)
        self._release_embedder()  # story 15 (AD-8)
        self._release_reranker()  # story 16
        self._release_compressor()  # story 20 (AD-8)
        for model in (*self._layer_models.values(), self._witness):  # S24, S3
            model.release()
        self._close_aux_engines()
        self._unload_local()  # L3
        if self._engine is not None:
            self._engine.close()
            self._engine = None
        if self._install_thread is not None:  # AD-21: ended or killed by its own thread
            self._install_thread.join(extras.GRACE_S + 2)

    def _on_loop(self) -> bool:
        try:
            return asyncio.get_running_loop() is self._loop
        except RuntimeError:
            return False

    # ---------- model load (AD-3, AD-7, AD-8) ----------

    @property
    def model_loaded(self) -> bool:
        return self._engine is not None

    def active_choice(self) -> ModelChoice | None:
        """The model loaded now, which the model lists mark « actif »; `None` while none is."""
        with self._lock:
            return self._active

    def load_errors(self) -> list[dict[str, Any]]:
        """Lot 3 of 2026-10-04, `/api/diagnostic.load_errors`: each model whose last load
        failed (`model_load_ended` `error`, or `restored` when the previous model came back),
        `{kind, ref, reason_text}`, until a load of it succeeds; in memory, never saved."""
        with self._lock:
            errors = list(self._load_errors.items())
        return [{"kind": k, "ref": r, "reason_text": reason} for (k, r), reason in errors]

    def _note_load_outcome(self, model: dict[str, Any], status: str, reason: Any) -> None:
        """Lot 3 of 2026-10-04: remembers a failed load by its model's (kind, ref), forgets
        it once that model loads; « Arrêter » (`cancelled`) changes nothing."""
        kind, ref = model.get("kind"), model.get("ref")
        if not kind or not ref:
            return
        with self._lock:
            if status == "ok":
                self._load_errors.pop((kind, ref), None)
            elif status in ("error", "restored"):
                self._load_errors[(kind, ref)] = reason

    @property
    def _ratio(self) -> float:
        """AD-4: the active cloud model's last `usage.prompt_tokens / Σ estimates`, kept by
        model `id`: a round trip through another model finds it again. The sub-agents'
        contexts keep one of their own, under `{id}#sub` (AD-11)."""
        return self._ratio_of(self._cloud)

    @_ratio.setter
    def _ratio(self, value: float) -> None:
        self._ratios[self._ratio_id(self._cloud)] = value

    def _ratio_of(self, entry: CloudModel | None) -> float:
        """`_ratio`, of the cloud model `entry` (L2: a call's own)."""
        return self._ratios.get(self._ratio_id(entry), self.cfg.estimate_ratio)

    def _ratio_id(self, entry: CloudModel | None) -> str:
        model = entry.id if entry is not None else ""
        return f"{model}#sub" if self._ratio_key() == "sub" else model

    @property
    def configured_window(self) -> int:
        """Story 26 (AD-9): the window every load reads, chosen in the interface or read at
        launch (`[context] window`); the model's effective one may be smaller (`_window`).
        An attribute read, atomic: safe with or without the lock."""
        return self._configured_window

    def _cost(self, choice: ModelChoice, window: int | None = None) -> int:
        """AD-8: a file's estimated cost at the configured window, or at `window` (an upper
        bound of the effective one); a cloud model costs nothing. Story 26: a file whose
        probe did not read its KV cache adds it, read in its header, for the tokens beyond
        the probe's own window (the same rule for the check and the grant)."""
        if window is None:
            window = self.configured_window
        if choice.kind == "cloud":
            return 0
        if choice.kind == "server":  # AD-8: the served model's memory, outside HarnessLab
            served = choice.server
            if served.resident or not served.gguf_path:
                # Already in memory: what it takes there; B3 (F3): in RAM only, its part in
                # video memory (`size_vram`) never weighs on the budget.
                return max((served.served_bytes or 0) - self._served_vram(served), 0)
            # Ollama will load it in its own process: its file, its KV cache (f16) at the
            # window, and the margin, which also covers its tokenizer opened `vocab_only` in
            # HarnessLab. Story 24: never the probe's RSS of the blob, which measured
            # llama-cpp-python in HarnessLab's child (buffers, KV), not Ollama.
            # The diagnostic's figure (`servers.served_bytes` at the window, with its fallback
            # to the size Ollama reports), read again only for a candidate without one.
            # Story 26: at another window than the launch's, read again at this one.
            memory = served.served_bytes if window == self.cfg.context_window else None
            if memory is None:
                memory = ollama_load_bytes(served.gguf_path, window)
            return (memory or 0) + self._load_registry.margin_bytes
        return self._load_registry.load_cost(choice.ref, window)

    def _served_vram(self, served: Any) -> int:
        """B3 (F3): a served model in memory's part in video memory, 0 with `[memory] gpu =
        "off"` (CA4) or when the server does not tell it."""
        if not served.resident or not self._load_registry.gpu_active:
            return 0
        return int(getattr(served, "served_vram_bytes", 0) or 0)

    def _vram_fit(
        self, choice: ModelChoice, cost: int | None, *, reload: bool = False, fresh: bool = True
    ) -> VramFit | None:
        """B3 (F4): an Ollama model Ollama will load (not in memory yet, or reloaded at
        another window) against the free video memory, read again now (`fresh`); `None` for
        any other model, an unknown cost, `[memory] gpu = "off"` or no card seen. Switching
        from one Ollama model on the card to another: the old one's video memory is still
        taken when it is read, hence the RAM rule (prudent)."""
        served = choice.server if choice.kind == "server" else None
        if served is None or served.engine != "ollama" or cost is None:
            return None
        if served.resident and not reload:
            return None
        margin = self._load_registry.margin_bytes  # HarnessLab's own part, in RAM anyway
        return self._load_registry.vram_fit(cost, ram=margin, fresh=fresh)

    def _vram_pending_for(self, choice: ModelChoice, window: int | None) -> VramFit | None:
        """B3: the fit `choice` was accepted on, for this load (`window`), if any."""
        pending = self._vram_pending
        if pending is None or pending[:2] != (choice.ref, window):
            return None
        return pending[2]

    def _reload_cost(self, choice: ModelChoice, window: int) -> int | None:
        """Story 26 (AD-8): what reloading the active model with `window` costs. Ollama loads
        it again at its new `num_ctx`: a model it holds costs what one it does not would
        (its file, its KV at `window`, the margin); `None` when that cannot be read (no
        readable blob, KV unknown). Any other model: `_cost` at `window`."""
        served = choice.server if choice.kind == "server" else None
        if served is None or served.engine != "ollama":
            return self._cost(choice, window)
        memory = ollama_load_bytes(served.gguf_path, window)
        if memory is None:
            kv = probe_module.gguf_kv_bytes_per_token(served.gguf_path)
            if not kv or not served.size_bytes:
                return None
            memory = served.size_bytes + kv * window
        return memory + self._load_registry.margin_bytes

    def card_cost(self, candidate: Any) -> int | None:
        """K3: what loading the local `candidate` (`discovery.ModelCandidate`) would cost now,
        the very estimate its load is refused on (`_cost`), for the model cards' weight
        marker; `None` when nothing is known of it (no readable GGUF, a served model whose
        server does not say its memory), never a made-up figure."""
        if candidate.source == "server":
            if candidate.resident or not candidate.gguf_path:
                known = candidate.served_bytes is not None
            else:  # the same reads as `_cost`, which would count the margin alone
                window = self.configured_window
                known = (
                    candidate.served_bytes is not None and window == self.cfg.context_window
                ) or ollama_load_bytes(candidate.gguf_path, window) is not None
            return self._cost(ModelChoice.served(candidate)) if known else None
        if not candidate.path or not Path(candidate.path).is_file():
            return None
        return self._cost(ModelChoice("file", candidate.path))

    @property
    def memory_budget_bytes(self) -> int:
        """Story 24: the budget the refusals use (`/api/diagnostic`, the E2E run)."""
        return self._load_registry.budget_bytes

    @staticmethod
    def _checked(choice: ModelChoice) -> bool:
        """AD-8: a served model already in memory (llama-server's, a model Ollama holds)
        takes nothing more once chosen: it is counted, never refused."""
        return not (choice.kind == "server" and choice.server.resident)

    @staticmethod
    def _load_reason(choice: ModelChoice) -> str:
        if choice.entry is not None:
            return Message(
                "session.load.cloud", model=choice.entry.model, provider=choice.entry.provider
            )
        if choice.kind == "server":
            return Message("session.load.server", provider=choice.provider)
        return Message("session.load.file", file=choice.file_name)

    def _model_payload(self, choice: ModelChoice) -> dict[str, Any]:
        """The `ActiveModel` of a model not loaded yet: `model_load_*`."""
        if choice.entry is not None:
            return active_model(choice.entry, self._language)
        label = choice.label
        if choice.kind == "server":  # AD-12, story 18: a local process apart from HarnessLab
            return {
                "id": choice.ref,
                "label": label,
                "hosting": "local",
                "provider": choice.provider,
                "server_url": getattr(choice.server, "server_url", None),
                "disclosure": None,
                "kind": "server",
                "ref": choice.ref,
            }
        return {"id": label, "label": label, "hosting": "local", "kind": "file", "ref": choice.ref}

    def no_model_ready(self) -> None:
        """Z8: the launch's diagnostic ended without a model to load. The state stays
        `diagnostic`; its reason no longer says the diagnostic is running."""
        with self._lock:
            if self.state != "diagnostic":  # a model chosen meanwhile
                return
            self.reason_text = Message("session.state.no_model_ready")
        self._emit_state()

    def boot(self, model_path: str | None, name: str | None = None) -> Future[str]:
        """The launch's model (AD-21) on the worker thread: `model_load` → `idle`, then
        `context_preview`. `None`: a local server only, no file to load. `name`: the
        candidate's readable name (an Ollama `model:tag`)."""
        choice = ModelChoice("file", model_path, name=name) if model_path else None
        return self._submit_boot(choice)

    def boot_cloud(self, entry: CloudModel) -> Future[str]:
        """The launch's cloud model, prepared without any request (AD-21)."""
        return self._submit_boot(ModelChoice("cloud", entry.id, entry))

    def boot_server(self, candidate: Any) -> Future[str]:
        """The launch's served model (story 18): `candidate` is its discovery candidate
        (`source = server`). Nothing is launched; no model loads in-process."""
        return self._submit_boot(ModelChoice.served(candidate))

    def _submit_boot(self, choice: ModelChoice | None) -> Future[str]:
        with self._lock:
            self._boot_pending = True  # U6: no « Tout installer » before the worker takes it
        return self._executor.submit(self._boot, choice)

    def _boot(self, choice: ModelChoice | None) -> str:
        if choice is None:
            with self._lock:
                self._boot_pending = False
            self._set_state("idle", _NO_MODEL_FR)
            self._emit_architecture()
            self._emit_bricks()
            return "error"
        with self._lock:
            previous = self._active
            self._boot_pending = False
            self.state, self.reason_text = "model_load", self._load_reason(choice)
            self._load_cancel = CancelToken()
        self._emit_state()
        return self._load(choice, previous, None, save=False)

    def switch_model(
        self, choice: ModelChoice, probe: ProbeFn | None = None
    ) -> tuple[str, Future[str] | None]:
        """Intention `select_model` once past the diagnostic (class b, AD-3): accepted in
        `idle`, even with a reason; refused otherwise (`SendRefused`). The budget is checked
        before anything is released (AD-8): its refusal, in figures, leaves the active model.
        `probe(path, cancel)` probes a GGUF never probed, after the release: `None` if it
        loads (or « Arrêter » killed it: story 24, `cancel` is the load's token), else why.
        Returns the French answer and the load's future (`None`: already active)."""
        cost = self._cost(choice)
        with self._lock:  # B3: refused or already active before reading the video memory
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            if choice.same_as(self._active):
                return Message("session.load.already_active", label=choice.label), None
        # B3 (F4): the free video memory read once, outside the lock (up to 1,5 s).
        fit = self._vram_fit(choice, cost) if self._checked(choice) else None
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            previous = self._active
            if choice.same_as(previous):
                return Message("session.load.already_active", label=choice.label), None
            refusal = (
                self._load_registry.check(choice.label, cost, vram=fit)
                if self._checked(choice)
                else None
            )
            if refusal is None:  # switched under the lock: a second choice racing it is refused
                self._undo = None  # D2: an erasure is not undone under another model
                self.state, self.reason_text = "model_load", self._load_reason(choice)
                self._vram_pending = (choice.ref, None, fit) if fit and fit.fits else None
                self._load_cancel = CancelToken()  # lot E (E4): « Arrêter » from now on
        if refusal is not None:
            self._error(
                refusal,
                Message("session.load.budget_cause"),
                Message("session.load.nothing_released"),
            )
            raise SendRefused(refusal)
        self._emit_state()
        future = self._executor.submit(self._load, choice, previous, probe, True)
        return Message("session.load.loading", label=choice.label), future

    def _load(
        self,
        choice: ModelChoice,
        previous: ModelChoice | None,
        probe: ProbeFn | None,
        save: bool,
        window: int | None = None,
        ok_reason: str | None = None,
        failed_effect: str | None = None,
    ) -> str:
        """The single load path, on the worker, in `model_load` (AD-3, AD-8): release the
        active model, probe a GGUF never measured (AD-7) and check the budget again with the
        measure, load; on failure, reload `previous`. Lot E (E4): « Arrêter » is seen after
        the release, after the probe and after the load (llama.cpp cannot interrupt a load;
        story 24: the probe's child is killed at once): what was loaded is released and
        `previous` reloaded (`cancelled`). Then
        `model_load_ended`, `idle`, and the bricks, schema and preview again. The choice is
        saved (`save`) after a success only. Story 26, `window`: the active model reloaded
        with this window (`previous` is the same model): on success the window is the one
        configured and saved, on failure or « Arrêter » the model comes back with the window
        it had. E119, `ok_reason`: the `model_load_ended` reason of a success (the way
        back from a model whose architecture the server cannot run). Finition V1 (#11),
        `failed_effect`: the way back itself; `previous` (the refused model) is only
        released, never installed again, and a failure ends with no model active, its
        effect saying so. Returns `ok`, `restored`, `cancelled` or `error`."""
        fallback = None if failed_effect is not None else previous
        started = time.monotonic()
        model = self._model_payload(choice)
        journal = self._journal()
        off_turn = {"turn_id": None, "step_id": None, "call_id": None, "context_id": None}
        phase_label = (
            self._reload_reason(choice, window) if window is not None else self._load_reason(choice)
        )
        with scoped(**off_turn):
            journal.emit(
                "model_load_started",
                {"model": model, "phase_label": phase_label}
                | ({"window": window} if window is not None else {}),
            )
        status, reason_text, idle_text = "error", None, _LOAD_FAILED_FR
        with self._lock:
            cancel = self._load_cancel
        # Story 29: each step passed, with HarnessLab's RSS, for the « LLM nu » screen.
        rss_before = self._rss_now()
        last_step = started

        def step(name: str, label_text: str) -> None:
            nonlocal last_step
            now = time.monotonic()
            with scoped(**off_turn):
                journal.emit(
                    "model_load_step",
                    {
                        "model": model,
                        "step": name,
                        "label_text": label_text,
                        "elapsed_ms": _ms(now - started),
                        "duration_ms": _ms(now - last_step),
                        "rss_bytes": self._rss_now(),
                    },
                )
            last_step = now

        try:
            try:
                self._release()
                self._make_room(choice, window)
                self._emit_architecture()  # the schema no longer shows the released model
                step("release", self._release_fr(previous))
                _checkpoint(cancel)
                if (
                    choice.kind == "file"
                    and probe is not None
                    and not probe_module.measured(choice.ref)
                ):
                    why = probe(choice.ref, cancel)  # story 24: « Arrêter » kills it
                    _checkpoint(cancel)
                    step(
                        "probe",
                        Message(
                            "session.load.steps.probe",
                            outcome=Message(
                                "session.load.steps.probe_ok"
                                if why is None
                                else "session.load.steps.probe_incompatible"
                            ),
                        ),
                    )
                    if why is not None:
                        raise _LoadFailed(
                            Message("session.load.incompatible", file=choice.file_name), why
                        )
                    # AD-8: the probe's measure replaces the file size of the first check.
                    refusal = self._load_registry.check(choice.label, self._cost(choice))
                    if refusal is not None:
                        over_text = Message("session.load.over_budget")
                        raise _LoadFailed(over_text, refusal)
                    self._make_room(choice, window)  # S3: on the probe's measure
                step("check", self._check_fr(choice, window))
                self._install(choice, window)
                step("engine", self._engine_fr(choice))
                self._last_checkpoint(cancel)
                step("ready", Message("session.load.steps.ready", label=choice.label))
                status, idle_text = "ok", None
                if window is None:  # E119: the way back, should this model not run
                    with self._lock:
                        self._before_active = previous
            except _LoadCancelled:
                self._last_checkpoint(None)
                self._vram_pending = None  # B3: never granted to the way back
                reason_text, idle_text, status = self._load_cancelled(fallback, window is not None)
            except Exception as exc:  # noqa: BLE001 - AD-16
                self._last_checkpoint(None)  # « Arrêter » cannot stop the way back
                self._vram_pending = None  # B3: never granted to the way back
                reason_text, idle_text, status = self._load_failed(
                    choice, fallback, exc, window, failed_effect
                )
            if status == "ok" and save:
                reason_text = self._save_choice(choice)
            if status == "ok" and reason_text is None:
                reason_text = ok_reason
            if status == "ok" and window is not None:  # story 26: applied, then saved
                with self._lock:
                    self._configured_window = window
                reason_text = self._save_window(window) or Message(
                    "session.load.window_applied", window=self._num_lazy(window)
                )
        except Exception as exc:  # noqa: BLE001 - AD-16: never let the worker die silently
            self._error(Message("session.load.interrupted"), exc, _NO_TURN_FR)
            status, reason_text, idle_text = "error", self._text(exc), _LOAD_FAILED_FR
        finally:
            with self._lock:  # « Arrêter » acts on this load no longer
                self._load_cancel = None
                scenario = self._active_scenario
            if scenario is not None:  # lot E (E5): the bricks the new model cannot offer
                try:
                    self._emit_scenario(refresh=True)
                except Exception as exc:  # noqa: BLE001 - AD-16: the load still ends
                    self._error(
                        Message("session.load.scenario_bricks.message"),
                        exc,
                        Message("session.load.scenario_bricks.effect"),
                    )
            memory = self._loaded_memory(choice, rss_before, window) if status == "ok" else None
            if window is None or status == "ok":  # a window refused leaves the model as it was
                self._note_load_outcome(model, status, reason_text)
            with scoped(**off_turn):
                journal.emit(
                    "model_load_ended",
                    {
                        "model": model,
                        "status": status,
                        "duration_ms": _ms(time.monotonic() - started),
                        "reason_text": reason_text,
                    }
                    | ({"memory": memory} if memory is not None else {}),
                )
            self._follow_main_model()  # L3: the sub-agent's local model, still in `model_load`
            self._set_state("idle", idle_text)
            # AD-6, AD-9, AD-12: capabilities, window and model changed with the load.
            self._emit_architecture()
            self._emit_bricks()
            self._emit_preview()
            self._emit_window_state()  # story 26: the choices' costs for the model now active
            self._retry_components()
        return status

    def _retry_components(self) -> None:
        """Story 15 (AD-8): memory changed with a model; an embedding model the budget refused
        gets another chance."""
        with self._lock:
            retry = "rag" in self._wanted and (
                self._rag_load_error is not None or self._rerank_load_error is not None
            )
        if retry:
            self._request_rag_sync()
        with self._lock:  # story 20: the same second chance for Headroom
            retry = "compression" in self._wanted and self._compression_load_error is not None
        if retry:
            self._request_compression_sync()

    def _make_room(self, choice: ModelChoice, window: int | None) -> None:
        """S3, S24, on the worker, the active model released: the LLM workshop's models leave
        when `choice` does not fit beside them (the budget's check counted on it), then the
        budget is checked again on the memory really freed. Nothing without one loaded."""
        if not self._load_registry.has_releasable or not self._checked(choice):
            return
        fit = self._vram_pending_for(choice, window)
        if fit is not None:  # B3 (F4): only its RAM part weighs
            cost = fit.ram
        else:
            cost = self._cost(choice) if window is None else self._reload_cost(choice, window) or 0
        if self._load_registry.make_room(cost):
            refusal = (
                self._load_registry.check(choice.label, cost)
                if window is None
                else self._load_registry.check_window(choice.label, window, self._window, cost)
            )
            if refusal is not None:
                raise _LoadFailed(Message("session.load.over_budget"), refusal)

    # ---------- story 29: the steps and memory of a load, for the « LLM nu » screen ----------

    def _rss_now(self) -> int | None:
        """HarnessLab's RSS (the registry's measure); `None` when it cannot be read."""
        try:
            return int(self._load_registry.baseline())
        except Exception:  # noqa: BLE001 - a figure shown, never a failure
            return None

    def _release_fr(self, previous: ModelChoice | None) -> str:
        rss = self._rss_now()
        after = Message("session.load.steps.occupies", size=self._size_lazy(rss)) if rss else ""
        if previous is None:
            return Message("session.load.steps.nothing_to_release", after=after)
        return Message("session.load.steps.released", label=previous.label, after=after)

    def _check_fr(self, choice: ModelChoice, window: int | None) -> str:
        """The step « check »: the budget was checked before anything was released (AD-3,
        and again after a probe); this says it is confirmed. A label only: never a failure."""
        try:
            return self._check_label_fr(choice, window)
        except Exception:  # noqa: BLE001 - a figure shown, never a load's failure
            return Message("session.load.steps.budget_checked")

    def _check_label_fr(self, choice: ModelChoice, window: int | None) -> str:
        if choice.kind == "cloud":
            return Message("session.load.steps.budget_cloud")
        budget = self._size_lazy(self._load_registry.budget_bytes)
        fit = self._vram_pending_for(choice, window)
        if fit is not None and fit.free is not None:  # B3 (F4): accepted on the video memory
            return Message(
                "session.load.steps.budget_vram",
                cost=self._size_lazy(fit.cost),
                provider=choice.provider,
                free=self._size_lazy(fit.free),
                budget=budget,
            )
        cost = self._size_lazy(self._cost(choice, window))
        if choice.kind == "server" and not self._checked(choice):
            return Message(
                "session.load.steps.budget_server",
                cost=cost,
                provider=choice.provider,
                budget=budget,
            )
        return Message("session.load.steps.budget_file", cost=cost, budget=budget)

    @staticmethod
    def _engine_fr(choice: ModelChoice) -> str:
        if choice.kind == "cloud":
            return Message("session.load.steps.engine_cloud")
        if choice.kind == "server":
            return Message("session.load.steps.engine_server", provider=choice.provider)
        return Message("session.load.steps.engine_file")

    def _loaded_memory(
        self, choice: ModelChoice, rss_before: int | None, window: int | None
    ) -> dict[str, Any] | None:
        """`model_load_ended.memory` (story 29): the RSS before and after, the cost the budget
        counts, and where the model lies."""
        try:
            cost = self._cost(choice, window)
        except Exception:  # noqa: BLE001 - a figure shown, never a failure
            cost = 0
        rss_after = self._rss_now()
        if choice.kind == "cloud":
            provider = (
                choice.entry.provider
                if choice.entry is not None
                else Message("session.load.memory.the_provider")
            )
            where_text = Message("session.load.memory.cloud", provider=provider)
        elif choice.kind == "server":
            where_text = Message(
                "session.load.memory.server", provider=choice.provider, cost=self._size_lazy(cost)
            )
        else:
            before = self._size_lazy(rss_before) if rss_before else "?"
            after = self._size_lazy(rss_after) if rss_after else "?"
            where_text = Message(
                "session.load.memory.file", before=before, after=after, cost=self._size_lazy(cost)
            )
        return {
            "rss_before": rss_before,
            "rss_after": rss_after,
            "cost_bytes": cost,
            "where_text": where_text,
        }

    def _load_failed(
        self,
        choice: ModelChoice,
        previous: ModelChoice | None,
        exc: Exception,
        window: int | None = None,
        failed_effect: str | None = None,
    ) -> tuple[str, str | None, str]:
        """AD-3: back to `previous` when there was one. Returns the `model_load_ended`
        reason, the reason left in `idle` and the status. Story 26, `window`: the window
        that could not be applied, `previous` coming back with the one it had. Finition V1
        (#11): `failed_effect`, the effect said without `previous` (E119's way back)."""
        cause: BaseException | str = exc
        reason: str | None = None  # lot E (E6): the French reason, when the cause is not
        if isinstance(exc, _LoadFailed):
            message_text, reason, idle_text = exc.message_text, exc.reason_text, exc.idle_text
            cause = exc.detail or exc.reason_text  # lot E (E6): the raw message, a detail
        elif choice.entry is not None:
            message_text = Message("session.load.failed.cloud", label=choice.label)
            idle_text = _CLOUD_FAILED_FR
        elif choice.kind == "server":
            message_text = Message(
                "session.load.failed.server", label=choice.label, provider=choice.provider
            )
            idle_text = None
            if isinstance(exc, ServerError):
                cause = getattr(exc, "message", None) or exc.message_text
            elif isinstance(exc, TokenizerRefused):  # the loader's message, a detail
                cause, reason = exc.detail, exc.reason_text
        else:
            message_text, idle_text = Message("session.load.failed.file"), None
        if reason:
            cause_text = reason
        elif isinstance(cause, KeyedError):
            cause_text = cause.message
        else:
            cause_text = cause if isinstance(cause, str) else str(cause)
        self._release()  # whatever the failed load left
        if previous is None:
            if failed_effect is not None:
                self._forget_choice()  # the refused model is never loaded again at launch
            self._error(message_text, cause, failed_effect or _NO_TURN_FR)
            # #11: the way back failed: no model at all, chosen in the top bar.
            return cause_text, failed_effect or idle_text or _LOAD_FAILED_FR, "error"
        self._error(message_text, cause, Message("session.load.back", label=previous.label))
        try:
            self._install(previous)
        except Exception as back:  # noqa: BLE001 - AD-16
            self._release()
            self._error(
                Message("session.load.previous_failed", label=previous.label), back, _NO_TURN_FR
            )
            return (
                Message(
                    "session.load.failed.and_previous", message=message_text, label=previous.label
                ),
                _LOAD_FAILED_FR,
                "error",
            )
        if window is not None:
            return (
                Message(
                    "session.load.failed.window",
                    window=self._num_lazy(window),
                    cause=cause_text,
                    label=previous.label,
                    current=self._num_lazy(self._window),
                ),
                None,
                "restored",
            )
        return (
            Message(
                "session.load.failed.restored",
                label=choice.label,
                cause=cause_text,
                previous=previous.label,
            ),
            None,
            "restored",
        )

    def _way_back(self) -> ModelChoice | None:
        """E119, under the lock: the model to go back to (the one active before the last
        load), `None` when there is none or it is the active one."""
        back, active = self._before_active, self._active
        if back is None or active is None or back.same_as(active):
            return None
        return back

    def _start_way_back(
        self,
    ) -> tuple[UnsupportedArchitecture, ModelChoice, ModelChoice | None] | None:
        """E119, on the worker, as a turn ends: the active model's architecture was refused
        by its server (Ollama too old for `qwen35`). With a model to go back to, the session
        goes from the turn's state straight to `model_load` (no turn can start on the refused
        model meanwhile) and returns `(refusal, back, refused model)`; else `None`."""
        with self._lock:
            refused, self._unsupported = self._unsupported, None
            back = self._way_back() if refused is not None else None
            if refused is None or back is None:
                return None
            self.state, self.reason_text = "model_load", self._load_reason(back)
            self._load_cancel = CancelToken()
            return refused, back, self._active

    def _run_way_back(
        self, refused: UnsupportedArchitecture, back: ModelChoice, active: ModelChoice | None
    ) -> None:
        """E119: `back` loaded again by the single load path, and saved; its success says
        why. Then no way back is left (never a back-and-forth between two models)."""
        self._emit_state()
        reason = Message(
            "session.load.unsupported.restored",
            label=active.label if active else "",
            architecture=refused.architecture,
            previous=back.label,
        )
        # Finition V1 (#11): the refused model is never installed again; a failure of the
        # way back leaves no model active, said in the error's effect.
        failed = Message(
            "session.load.way_back_failed", label=back.label, refused=active.label if active else ""
        )
        self._load(back, active, None, True, ok_reason=reason, failed_effect=failed)
        with self._lock:
            self._before_active = None

    def _last_checkpoint(self, cancel: CancelToken | None) -> None:
        """Lot E (E4): past this point « Arrêter » acts on this load no longer (`stop()`
        answers `False`): under the lock, a stop is either seen here or refused."""
        with self._lock:
            self._load_cancel = None
            _checkpoint(cancel)

    def _load_cancelled(
        self, previous: ModelChoice | None, reload: bool = False
    ) -> tuple[str, str | None, str]:
        """Lot E (E4): « Arrêter » during a load. What was loaded is released and `previous`
        reloaded (none: no model is active). Returns the `model_load_ended` reason, the
        reason left in `idle` and the status (`cancelled`; `error` when `previous` fails to
        come back). Story 26, `reload`: a window change, `previous` back with its window."""
        self._release()
        if previous is None:
            return Message("session.load.stopped.none"), _LOAD_STOPPED_FR, "cancelled"
        try:
            self._install(previous)
        except Exception as back:  # noqa: BLE001 - AD-16
            self._release()
            self._error(
                Message("session.load.previous_failed", label=previous.label), back, _NO_TURN_FR
            )
            return (
                Message("session.load.stopped.previous_failed", label=previous.label),
                _LOAD_FAILED_FR,
                "error",
            )
        if reload:
            return (
                Message(
                    "session.load.stopped.reload",
                    label=previous.label,
                    window=self._num_lazy(self._window),
                ),
                None,
                "cancelled",
            )
        return (
            Message("session.load.stopped.restored", label=previous.label),
            None,
            "cancelled",
        )

    def _release(self) -> None:
        """AD-8: the active model is closed and leaves the registry before anything loads;
        the registry forgets it even when `close()` fails (raised afterwards). L2: the other
        targets' engines are closed with it, L3: the sub-agent's local model too."""
        self._close_aux_engines()
        self._unload_local()
        with self._lock:
            engine = self._engine
            self._engine, self._caps, self._cloud, self._active = None, None, None, None
            self._model_name, self._meta = None, None
            # Lot A: the next engine starts with an empty cache, nothing to check against.
            self._main_cache = self._cache_evicted = None
            # V1.2 story 10: the CAG's state was this engine's.
            self._cag_forget()
        try:
            if engine is not None:
                engine.close()
        finally:
            self._load_registry.release()

    def _install(self, choice: ModelChoice, window: int | None = None) -> None:
        """Load `choice` as the active model, nothing being loaded: raises on failure, the
        engine it opened closed first (AD-8: never two models). Story 26, `window`: the
        window to load it with, else the configured one."""
        base: int | None = None
        configured = self.configured_window if window is None else window
        if choice.entry is not None:
            self._install_cloud(choice.entry, configured)
        else:
            local = self._open_local(choice, configured)
            base = local.base
            with self._lock:
                self._engine, self._caps, self._cloud = local.engine, local.caps, None
                self._model_name, self._meta = choice.label, local.meta
                self._read_warm = False  # story 26: its first call warms it up
                self._window = local.window
                self._window_source = local.window_source
                self._labels = local.labels
                self._active = choice
        self._grant_slot(choice, configured, window, base)

    def _open_local(self, choice: ModelChoice, configured: int) -> LocalModel:
        """The engine of the local or served `choice`, with what its calls need; raises on
        failure, the engine closed first. L3: the active model's, or the sub-agent's own."""
        base: int | None = None
        if choice.kind == "server":  # story 18: its adapter; nothing loads in-process
            engine = self._server_factory(choice.server, n_ctx=configured)
        else:
            # Story 24: HarnessLab without the model, measured after the release and
            # before the engine: the floor of any later refusal's remainder.
            base = self._load_registry.baseline()
            try:
                engine = self._engine_factory(choice.ref, n_ctx=configured)
            except Exception as exc:  # lot E (E6): llama.cpp's message is the detail
                raise _LoadFailed(
                    Message("session.load.failed.file"),
                    probe_module.incompatible_fr(),
                    detail=str(exc) or type(exc).__name__,
                ) from exc
        try:
            meta = engine.metadata()
            caps = capabilities_for(meta)
            if caps.incompatible_reason:
                raise _LoadFailed(
                    Message("session.load.incompatible_model"),
                    caps.incompatible_reason,
                    caps.incompatible_reason,
                )
            # AD-9: min(configured, native, the server's own context).
            effective, source = window_for(meta, configured)
            if hasattr(engine, "use_window"):  # `ollama_raw`: num_ctx = this window
                engine.use_window(effective)
            labels = self._load_labels()
            if hasattr(engine, "language"):  # a served engine traces its own texts
                engine.language = self._language
        except BaseException:
            engine.close()
            raise
        return LocalModel(choice, engine, caps, meta, effective, source, labels, base)

    def _grant_slot(
        self, choice: ModelChoice, configured: int, window: int | None, base: int | None
    ) -> None:
        """AD-8: `choice`, just opened, holds the generative slot."""
        # A cloud model is granted too (cost 0): the registry names the active model. Lot E
        # (E3): only a file's cost is in HarnessLab's RSS, never a served model's.
        in_process = choice.kind == "file"
        share = self._load_registry.file_share(choice.ref) if in_process else None
        # Story 26: a window reload is granted the cost it was checked with.
        cost = self._reload_cost(choice, configured) if window is not None else None
        fit = self._vram_pending_for(choice, window)
        self._vram_pending = None
        if fit is not None:  # B3 (F4): accepted on the video memory, only the margin in RAM
            self._load_registry.grant(
                choice.label,
                fit.ram,
                in_process=False,
                vram=fit.cost - fit.ram,
                estimated_vram=True,
            )
        else:
            self._load_registry.grant(
                choice.label,
                self._cost(choice, configured) if cost is None else cost,
                in_process=in_process,
                share=share,
                base=base,
                vram=self._served_vram(choice.server) if choice.kind == "server" else 0,
            )
        # GreenOps: CodeCarbon imported (within the budget) and the CPU detected in the
        # background, so that the first local call does not wait seconds for them (a call
        # that starts meanwhile waits); nothing without the extra, nor for a cloud model.
        if choice.entry is None:
            self._greenops_warm_up = threading.Thread(
                target=self._local_meter.warm_up,
                args=(choice.kind == "server",),
                name="greenops-warm-up",
                daemon=True,
            )
            self._greenops_warm_up.start()

    def _install_cloud(self, entry: CloudModel, configured: int | None = None) -> None:
        key = config.cloud_key(entry)
        if key is None:
            raise ValueRefused("session.load.no_key")
        unavailable = config.cloud_unavailable_fr(entry)
        if unavailable:
            raise ValueRefused(unavailable)
        self._cloud_content = self._localized(load_cloud_content)
        engine = self._cloud_factory(entry, key)
        try:
            # AD-6: declared capabilities; the API's structured format parses the tool calls.
            caps = cloud_capabilities(entry)
            window, source = config.cloud_window(
                entry, self.configured_window if configured is None else configured
            )
            labels = self._load_labels()
        except BaseException:
            engine.close()
            raise
        with self._lock:
            self._engine, self._caps, self._cloud = engine, caps, entry
            self._model_name, self._meta = entry.model, None
            self._window, self._window_source = window, source
            self._labels = labels
            self._active = ModelChoice("cloud", entry.id, entry)

    # ---------- model targets (L2) ----------

    def _target_entry(self, target: ModelTarget) -> CloudModel | None:
        """The cloud model `target` calls, `None` for a local one."""
        return self._cloud if self._is_active(target) else target.entry

    def _is_active(self, target: ModelTarget) -> bool:
        """`target` is the active model, by default or because it names the same cloud one:
        one engine, one entry and one window for both."""
        entry, cloud = target.entry, self._cloud
        return target.kind == "active" or (
            entry is not None and cloud is not None and entry.id == cloud.id
        )

    def _target_available(self, target: ModelTarget) -> tuple[bool, Message | None]:
        """Whether `target` can be called now, else why, without sending anything. What
        depends on the use (`no_tools`, `no_vision`, `unconfirmed`) is the caller's."""
        why = "session.targets.unavailable"
        if target.kind == "active":
            ready = self._engine is not None
            return ready, None if ready else Message("session.availability.no_model")
        if target.kind == "local":  # L3: the sub-agent's own, once loaded
            reason = self._local_unavailable(target)
            return reason is None, reason
        entry = target.entry
        if entry is None:  # L3: a setting that names nothing known any more
            return False, Message(f"{why}.unknown", target=target.target_id)
        if self.cfg.cloud_model(entry.id) is None:
            return False, Message(f"{why}.disabled", model=entry.model, provider=entry.provider)
        if config.cloud_key(entry) is None:
            return False, Message(f"{why}.no_key", model=entry.model, provider=entry.provider)
        if (quota := config.cloud_unavailable_fr(entry)) is not None:
            return False, quota
        if session_cap_error(entry, self.cfg.max_session_usd) is not None:
            cap = self.cfg.max_session_usd
            return False, Message(
                f"{why}.budget",
                cap=Lazy(lambda lang: usd_price_fr(cap, lang)),
            )
        return True, None

    def _target_model(self, target: ModelTarget) -> ActiveModel:
        """AD-12: `target` as the events name a model. `ValueRefused` without one."""
        entry = self._target_entry(target)
        if entry is not None:
            return ActiveModel(**active_model(entry, self._language))
        if target.kind != "active":
            local = self._loaded_local(target)
            if local is None:
                raise self._no_target(target)
            return ActiveModel(**self._model_payload(local.choice))
        model = self.active_model()
        if model is None:
            raise ValueRefused("session.availability.no_model")
        return ActiveModel(**model)

    def _no_target(self, target: ModelTarget) -> ValueRefused:
        """Why `target` has neither engine nor cloud entry, to raise."""
        _, reason = self._target_available(target)
        assert isinstance(reason, Message)
        return ValueRefused(reason)

    def _target_engine(self, target: ModelTarget) -> tuple[Engine, Capabilities, CloudModel | None]:
        """The engine of `target`, its capabilities and its cloud entry. A cloud model other
        than the active one is opened by the session's factory at its first call, then kept
        until `_close_aux_engines`; its key is read again at each call (AD-20), so that one
        typed meanwhile is sent and one removed is not; opened again when its entry changed (a
        provider's list read anew: prices, host). `ValueRefused` when it cannot open."""
        entry = target.entry
        if self._is_active(target):
            if self._engine is None or self._caps is None:
                raise ValueRefused("session.availability.no_model")
            return self._engine, self._caps, self._cloud
        if entry is None:
            local = self._loaded_local(target)
            if local is None:
                raise self._no_target(target)
            return local.engine, local.caps, None
        key = config.cloud_key(entry)
        if key is None:
            raise ValueRefused(
                "session.targets.unavailable.no_key", model=entry.model, provider=entry.provider
            )
        engine = self._aux_engines.get(target.target_id)
        if engine is not None and getattr(engine, "entry", entry) != entry:
            del self._aux_engines[target.target_id]
            engine.close()
            engine = None
        if engine is None:
            engine = self._aux_engines[target.target_id] = self._cloud_factory(entry, key)
        elif hasattr(engine, "use_key"):
            engine.use_key(key)
        return engine, cloud_capabilities(entry), entry

    def _target_window(self, target: ModelTarget) -> tuple[int, str]:
        """AD-9: the window of a call's gauge and its source. Another cloud model takes its
        own (`window`, else `context`, within its `tpm`), never the one configured for the
        active model."""
        entry, local = target.entry, self._loaded_local(target)
        if local is not None:
            return local.window, local.window_source
        if entry is None or self._is_active(target):
            return self._window, self._window_source
        window, source = config.cloud_window(entry, entry.context)
        return window, "native" if source == "configured" else source

    def _targeted(self, state: TurnState, target: ModelTarget) -> TurnState:
        """`state` for calls to `target`: the reasoning goes back in the format of the model
        called, by `build_turn_state`'s rule."""
        if target.kind == "active" and state.target.kind == "active":
            return state
        entry = self._target_entry(target)
        always = entry is not None and entry.always_reasons
        return replace(
            state,
            target=target,
            resend=self._resend(entry) if always or "reasoning" in state.effective else None,
            resend_tags=self._resend_tags(entry),
        )

    def _close_aux_engines(self) -> None:
        """Closes the engines opened for other targets: at a reset, a change of language or
        of model, and the session's end, never during a turn. Takes no lock (a caller may
        hold `_lock`) and never raises: the change that asked for it goes on."""
        engines, self._aux_engines = self._aux_engines, {}
        for target_id, engine in engines.items():
            try:
                engine.close()
            except Exception:  # noqa: BLE001 - AD-16: the others are closed all the same
                logging.getLogger(__name__).warning("%s: engine not closed", target_id)

    def use_api_key(self, model_id: str) -> bool:
        """Correction A (2026-10-05): after `set_api_key`, the active cloud model `model_id`
        sends the key `config.cloud_key` reads now, from its next request on, without being
        reloaded (re-choosing it stays `already_active`). Returns whether it took one.
        V1.3 story 5: the window panel's state is sent again first, a Claude key typed now
        enabling the prompt cache setting (`/api/state` gives the last state sent)."""
        self._emit_window_state()
        with self._lock:
            entry, engine = self._cloud, self._engine
        if entry is None or entry.id != model_id or not hasattr(engine, "use_key"):
            return False
        key = config.cloud_key(entry)
        if key is None:
            return False
        with self._lock:
            if self._engine is not engine:  # released or replaced meanwhile: nothing to do
                return False
            engine.use_key(key)
        return True

    def _save_choice(self, choice: ModelChoice) -> str | None:
        """AD-20: `selected_model`, by the single applier (AD-23), after a success only.
        Returns the French notice when it could not be written; whatever the failure, the
        model loaded stays active."""
        try:
            for write in model_choice_writes(choice.kind, choice.ref, choice.entry):
                apply_setting(write)
        except Exception as exc:  # noqa: BLE001 - AD-16: a success is never undone by this
            notice = Message("session.settings.choice_not_saved", label=choice.label)
            self._error(Message("session.settings.unwritable"), exc, notice)
            return notice
        return None

    @staticmethod
    def _forget_choice() -> None:
        """V1 finishing (2026-10-04, after #11): E119's way back failed, the saved choice still
        named the model Ollama refused, loaded again at the next launch. `selected_model`
        emptied: the next launch's diagnostic asks for a model. A failed write leaves the old
        choice, whose first turn explains the refusal again (AD-16: never an error here)."""
        try:
            apply_setting(SettingWrite(key="selected_model", value=None))
        except Exception:  # noqa: BLE001 - the session goes on without a model either way
            pass

    # ---------- context window (story 26, AD-9) ----------

    @staticmethod
    def _reload_reason(choice: ModelChoice, window: int) -> str:
        return Message(
            "session.window.reloading", label=choice.label, window=AppSession._num_lazy(window)
        )

    @staticmethod
    def _locked_fr(entry: CloudModel | None) -> str | None:
        """AD-9: a cloud model that declares its `window` takes no other: why, in French."""
        if entry is None or not entry.window:
            return None
        return Message(
            "session.window.locked", model=entry.model, window=AppSession._num_lazy(entry.window)
        )

    def set_context_window(self, window: int) -> tuple[str, Future[str] | None]:
        """Intention `context_window` (class b, AD-3): accepted in `idle` only, else
        `SendRefused` with the reason. No model active: the window is saved for the next
        load. A cloud model: the window takes effect at the next turn, nothing reloads
        (refused when its declaration fixes `window`). A local or served model: the budget
        is checked before anything is released (AD-8; never for llama-server, whose memory
        its `-c` fixes), then the model reloads by `_load` with the new window, the
        conversation kept; a refusal, in figures, releases, writes and reloads nothing.
        Returns the French answer and the reload's future (`None`: nothing reloads)."""
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            if window == self._configured_window:
                return Message("session.window.already", window=self._num_lazy(window)), None
            # V1.2 story 10: a CAG state is kept for one window.
            self._cag_forget()
            self._undo = None  # D2: an erasure is not undone under another window
            active, cloud = self._active, self._cloud
            if cloud is not None:
                locked = self._locked_fr(cloud)
                if locked:
                    raise SendRefused(locked)
                self._window, self._window_source = config.cloud_window(cloud, window)
            if active is None or cloud is not None:
                self._configured_window = window
            effective, source = self._window, self._window_source
        if active is None or cloud is not None:
            notice = self._save_window(window)
            if cloud is not None:  # AD-9: the gauge and the reasoning card follow at once
                self._executor.submit(self._after_window_change)
                message = Message(
                    "session.window.cloud_next_turn",
                    window=self._num_lazy(window),
                    bound=self._bound_lazy(source, effective),
                )
            else:
                self._executor.submit(self._emit_window_state)
                message = Message("session.window.saved_for_next", window=self._num_lazy(window))
            return notice or message, None
        with self._lock:
            meta, current = self._meta, self._window
        effective, source = window_for(meta, window) if meta else (window, "configured")
        if effective == current:  # the model's window does not change: nothing to reload
            with self._lock:
                if self.state != "idle" or self._active is not active:
                    raise SendRefused(self._refusal_reason())
                self._configured_window = window
                self._window_source = source
            notice = self._save_window(window)
            self._executor.submit(self._after_window_change)
            return notice or Message(
                "session.window.unchanged",
                window=self._num_lazy(window),
                label=active.label,
                effective=self._num_lazy(effective),
                bound=self._bound_lazy(source, effective, active.provider),
            ), None
        refusal, fit = self._window_check(active, window, current)
        with self._lock:
            if self.state != "idle" or self._active is not active:
                raise SendRefused(self._refusal_reason())
            if refusal is None:  # switched under the lock: a second intention is refused
                self.state, self.reason_text = "model_load", self._reload_reason(active, window)
                self._vram_pending = (active.ref, window, fit) if fit and fit.fits else None
                self._load_cancel = CancelToken()  # « Arrêter » from now on
        if refusal is not None:
            self._error(
                refusal,
                Message("session.load.budget_cause"),
                Message("session.window.nothing_reloaded"),
            )
            raise SendRefused(refusal)
        self._emit_state()
        future = self._executor.submit(self._load, active, active, None, False, window)
        return self._reload_reason(active, window), future

    def _window_refusal(
        self, active: ModelChoice, window: int, current: int, *, fresh: bool = True
    ) -> str | None:
        """Story 26 (AD-8): why reloading the local or served `active` model with `window`
        is refused, else `None`. Never for llama-server (its `-c` fixes its memory) nor for a
        window smaller than the effective one `current` (shrinking only frees memory). B3:
        `fresh`, the free video memory read again now (a reload), else the launch's (a
        preview)."""
        return self._window_check(active, window, current, fresh=fresh)[0]

    def _window_check(
        self, active: ModelChoice, window: int, current: int, *, fresh: bool = True
    ) -> tuple[str | None, VramFit | None]:
        """`_window_refusal` and, B3 (F4), the video memory fit an Ollama reload was weighed
        with (granted as such once reloaded)."""
        if active.kind == "server" and active.provider == "llama-server":
            return None, None
        if window < current:
            return None, None
        cost = self._reload_cost(active, window)
        if cost is None:
            return Message(
                "session.window.cost_unknown",
                window=self._num_lazy(window),
                label=active.label,
                current=self._num_lazy(current),
            ), None
        fit = self._vram_fit(active, cost, reload=True, fresh=fresh)
        return self._load_registry.check_window(active.label, window, current, cost, vram=fit), fit

    def _after_window_change(self) -> None:
        """A cloud model's new window (AD-9): the preview, the bricks (the reasoning card
        needs room for its reserve) and the window panel, on the worker."""
        self._emit_bricks()
        self._emit_preview()
        self._emit_window_state()

    def _save_window(self, window: int) -> str | None:
        """Story 26 (AD-20): `context.window` in `settings.json`, by the single applier
        (AD-23), keeping the other keys of `context`; read back at the next launch by
        `load_config`. Returns the French notice when it could not be written."""
        try:
            saved = config.read_settings().get("context")
            value = {**(saved if isinstance(saved, dict) else {}), "window": window}
            apply_setting(SettingWrite(key="context", value=value))
        except Exception as exc:  # noqa: BLE001 - AD-16: the window applied stays applied
            notice = Message("session.settings.window_not_saved", window=self._num_lazy(window))
            self._error(Message("session.settings.unwritable"), exc, notice)
            return notice
        return None

    def _claude_cache_locked(self) -> Message | None:
        """V1.3 story 5: why Claude's cache setting is greyed, else `None`: no Claude entry
        (`anthropic_messages`) has a key, the test that greys an entry of the cloud panel
        (`config.cloud_key`), read again at each state so that a key typed during the session
        enables the setting."""
        has_key = any(
            entry.api == "anthropic_messages" and config.cloud_key(entry) is not None
            for entry in self.cfg.cloud_models[0]
        )
        return None if has_key else Message("session.claude_cache.no_key")

    def _claude_cache_ttl(self, entry: CloudModel) -> str | None:
        """V1.3 story 5: the cache duration given to the request body of `entry`: `5m` or
        `1h` for a Claude model (`anthropic_messages`) when the setting is on, else `None`
        (no `cache_control`: the other APIs never get one, the setting off sends the body
        as before)."""
        if entry.api != "anthropic_messages" or self._claude_cache == "off":
            return None
        return self._claude_cache

    def set_claude_cache(self, value: str) -> Message:
        """Intention `claude_cache` (class b): `off`, `5m` or `1h`, accepted in `idle` only
        (else `SendRefused` with the reason) and with a Claude key (else `SendRefused` with
        the panel's reason). Saved in `settings.json` (`cloud.claude_cache`); taken into
        account at the next call, nothing reloads."""
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            if (locked := self._claude_cache_locked()) is not None:
                raise SendRefused(locked)
            if value not in ("off", "5m", "1h"):
                raise SendRefused(Message("session.claude_cache.unknown"))
            self._claude_cache = value
        try:
            saved = config.read_settings().get("cloud")
            apply_setting(
                SettingWrite(
                    key="cloud",
                    value={**(saved if isinstance(saved, dict) else {}), "claude_cache": value},
                )
            )
        except Exception as exc:  # noqa: BLE001 - AD-16: the setting applied stays applied
            notice = Message("session.claude_cache.not_saved")
            self._error(Message("session.settings.unwritable"), exc, notice)
        self._emit_window_state()
        return Message(f"session.claude_cache.applied_{value}")

    def _note_read_rate(self, evaluated: int | None, prompt_ms: int) -> None:
        """Story 26: the active local or served model's read rate, from a call that
        evaluated at least `READ_MIN_TOKENS` tokens (not a cache hit, lot A). Never the
        first call after a load (warm-up, or Ollama loading at its new `num_ctx`), nor a
        call whose engine does not say what it evaluated (the cached prefix is no read)."""
        first, self._read_warm = not self._read_warm, True
        if first or evaluated is None:
            return
        if evaluated < READ_MIN_TOKENS or prompt_ms <= 0 or self._model_name is None:
            return
        self._read_tps[self._model_name] = evaluated / (prompt_ms / 1000)

    def _note_gen_rate(self, output_tokens: int, gen_ms: int) -> None:
        """V1.4 story 4: the active local model's generation rate, from a call that produced
        at least 16 tokens, for the compaction's estimated duration."""
        if output_tokens >= 16 and gen_ms > 0 and self._model_name is not None:
            self._gen_tps[self._model_name] = output_tokens / (gen_ms / 1000)

    def _kv_per_token(self, active: ModelChoice) -> int | None:
        """The KV cache's bytes per token of the active local model: the probe's reading,
        else its GGUF header (f16); a served model's blob (Ollama); `None` for llama-server
        (its `-c` reserved it) or when unreadable."""
        if active.kind == "file":
            probed = (probe_module.probed_entry(active.ref) or {}).get("kv_bytes_per_token")
            return int(probed) if probed else probe_module.gguf_kv_bytes_per_token(active.ref)
        if active.kind == "server" and active.provider != "llama-server":
            return probe_module.gguf_kv_bytes_per_token(active.server.gguf_path)
        return None

    def _window_choice(
        self,
        window: int,
        active: ModelChoice | None,
        meta: EngineMetadata | None,
        configured: int,
        tps: float | None,
        kv_per_token: int | None,
        now: int,
    ) -> dict[str, Any]:
        """One choice of the window panel (AD-1: every figure and text from here); `now`:
        the active model's effective window."""
        current = window == configured
        row: dict[str, Any] = {
            "window": window,
            "current": current,
            "bound_text": None,
            "kv_bytes": None,
            "read_s": None,
            "fits": True,
            "refusal_text": None,
        }
        if active is None:
            return row | {
                "effective": window,
                "source": "configured",
                "kv_text": _KV_NO_MODEL_FR,
                "read_text": _READ_NO_MODEL_FR,
            }
        if active.entry is not None:
            effective, source = config.cloud_window(active.entry, window)
            return row | {
                "effective": effective,
                "source": source,
                "bound_text": bound_fr(source, effective, lang=self._language),
                "kv_text": _KV_CLOUD_FR,
                "read_text": _READ_CLOUD_FR,
            }
        effective, source = window_for(meta, window) if meta else (window, "configured")
        llama = active.kind == "server" and active.provider == "llama-server"
        if llama:
            slot = (meta.server_context if meta else None) or active.server.n_ctx
            kv_text = (
                self._t("session.window.kv_llama_slot", slot=self._num_lazy(slot))
                if slot
                else self._t("session.window.kv_llama")
            )
            kv_bytes = None
        else:
            kv_bytes = kv_per_token * effective if kv_per_token else None
            kv_text = self._t("session.window.kv", size=kv_fr(kv_bytes, self._language))
        read_s = read_seconds(effective, tps)
        refusal = None if current else self._window_refusal(active, window, now, fresh=False)
        return row | {
            "effective": effective,
            "source": source,
            "bound_text": bound_fr(source, effective, active.provider, self._language),
            "kv_bytes": kv_bytes,
            "kv_text": kv_text,
            "read_s": round(read_s, 1) if read_s is not None else None,
            "read_text": self._t(
                "session.window.read", time=read_time_fr(effective, tps, self._language)
            ),
            "fits": refusal is None,
            "refusal_text": refusal,
        }

    def _window_state(self) -> dict[str, Any]:
        """The `context_window_state` payload (AD-2, AD-9): the window configured, the
        active model's effective one, and each choice's cost (AD-1)."""
        with self._lock:
            active, meta = self._active, self._meta
            configured = self._configured_window
            effective, source = self._window, self._window_source
        if active is None:
            effective, source = configured, "configured"
        local = active is not None and active.entry is None
        tps = self._read_tps.get(active.label) if local else None
        kv_per_token = self._kv_per_token(active) if local else None
        if active is None:
            note = self._t("session.window.note.no_model")
        elif not local:
            note = self._t("session.window.note.cloud")
        elif tps is None:
            note = self._t("session.window.note.not_measured", label=active.label)
        else:
            note = self._t(
                "session.window.note.measured",
                label=active.label,
                tps=self._num_lazy(round(tps)),
                min=READ_MIN_TOKENS,
            )
        return {
            "configured": configured,
            "default": DEFAULT_WINDOW,
            "window": effective,
            "window_source": source,
            "bound_text": bound_fr(
                source, effective, active.provider if active else None, self._language
            ),
            "model_label": active.label if active else None,
            "hosting": active.kind if active else None,
            "read_tps": round(tps, 1) if tps else None,
            "read_note_text": note,
            # U2: not said where the cache does not follow the window (cloud, llama-server).
            "kv_help_text": (
                None
                if active is not None
                and (not local or (active.kind == "server" and active.provider == "llama-server"))
                else self._t("session.window.kv_help")
            ),
            "locked_text": self._locked_fr(active.entry if active else None),
            # S23: from the entry's API, never guessed from the model's name.
            "claude_model_active": bool(
                active and active.entry and active.entry.api == "anthropic_messages"
            ),
            "claude_cache": self._claude_cache,
            "claude_cache_locked_text": self._claude_cache_locked(),
            "claude_cache_note_text": self._t("session.claude_cache.note"),
            "choices": [
                self._window_choice(n, active, meta, configured, tps, kv_per_token, effective)
                for n in WINDOW_CHOICES
            ],
        }

    def _emit_window_state(self) -> None:
        """Story 26: `context_window_state`, out of any turn; a failure is contained."""
        try:
            payload = self._window_state()
        except Exception as exc:  # noqa: BLE001 - AD-16
            self._error(
                Message("session.window.error.message"),
                exc,
                Message("session.window.error.effect"),
            )
            return
        with scoped(turn_id=None, step_id=None, call_id=None, context_id=None):
            self._journal().emit("context_window_state", payload)

    def hold(self, state: str, reason_text: str, run: Callable[[], Any]) -> Any:
        """AD-3: runs `run` holding the operation lock in `state` (`test_cloud_model`:
        `model_load`), then gives the previous state back. Refused (`SendRefused`) outside
        `idle` and `diagnostic`."""
        with self._lock:
            if self.state not in ("idle", "diagnostic"):
                raise SendRefused(self._refusal_reason())
            previous = (self.state, self.reason_text)
            self.state, self.reason_text = state, reason_text
        self._emit_state()
        try:
            return run()
        finally:
            with self._lock:  # a boot may have moved the session meanwhile: leave it there
                mine = (self.state, self.reason_text) == (state, reason_text)
            if mine:
                self._set_state(*previous)

    def _load_messages(self) -> None:
        """Languages (5/5): the backend's messages in the session's language, read once at
        launch and at each change of language, so that an invalid translation is traced
        once (`msg` then answers in French, silently)."""
        try:
            self._localized(load_messages)
        except Exception as exc:  # noqa: BLE001 - the French catalogue itself: no text to use
            # The French catalogue itself cannot be read: no key to render, French literals.
            self._error(
                "Le fichier content/messages.yaml est absent ou invalide.",
                exc,
                "Les messages de HarnessLab ne peuvent pas s'afficher ; corrigez le fichier, "
                "puis relancez HarnessLab.",
            )

    def _load_labels(self) -> SegmentLabels:
        try:
            return self._localized(load_labels)
        except Exception as exc:  # noqa: BLE001 - AD-19: invalid content is traced, not fatal
            self._error(
                Message("session.content.labels.message"),
                exc,
                Message("session.content.labels.effect"),
            )
            return SegmentLabels(kinds={k: k.value for k in SegmentKind}, groups={})

    def _load_content(self) -> None:
        """AD-19: an invalid file makes its brick unavailable with the reason, never a crash."""
        self._load_messages()
        for brick_id in self._bricks:
            try:
                self._content[brick_id] = self._localized(load_brick_content, brick_id)
            except Exception as exc:  # noqa: BLE001
                self._content_errors[brick_id] = Message(
                    "session.content.file_invalid", file=f"content/bricks/{brick_id}.yaml"
                )
                self._error(
                    Message("session.content.explanation_invalid", brick=brick_id),
                    exc,
                    Message("session.content.brick_unavailable"),
                )
        if "tools" in self._bricks:
            try:
                self._tools_content = self._localized(load_tools_content)
            except Exception as exc:  # noqa: BLE001
                self._content_errors["tools"] = Message(
                    "session.content.file_invalid", file="content/tools.yaml"
                )
                self._error(
                    Message("session.content.invalid.tools"),
                    exc,
                    Message("session.content.unavailable.tools"),
                )
        if "mcp" in self._bricks:
            try:
                self._mcp_content = self._localized(load_mcp_content)
            except Exception as exc:  # noqa: BLE001
                self._content_errors["mcp"] = Message(
                    "session.content.file_invalid", file="content/mcp.yaml"
                )
                self._error(
                    Message("session.content.invalid.mcp"),
                    exc,
                    Message("session.content.unavailable.mcp"),
                )
        if "skills" in self._bricks:
            try:
                self._skills_content = self._localized(load_skills_content, self._skill_ids())
            except Exception as exc:  # noqa: BLE001
                self._content_errors["skills"] = Message("session.content.skills_file_invalid")
                self._error(
                    Message("session.content.invalid.skills"),
                    exc,
                    Message("session.content.unavailable.skills"),
                )
        if "hooks" in self._bricks:
            try:
                self._hooks_content = self._localized(load_hooks_content, self._hook_ids())
            except Exception as exc:  # noqa: BLE001
                self._content_errors["hooks"] = Message(
                    "session.content.file_invalid", file="content/hooks.yaml"
                )
                self._error(
                    Message("session.content.invalid.hooks"),
                    exc,
                    Message("session.content.unavailable.hooks"),
                )
        if "global_memory" in self._bricks:
            self._load_memory()
        if "subagent" in self._bricks:
            try:
                self._subagent_content = self._localized(load_subagent_content)
            except Exception as exc:  # noqa: BLE001
                self._content_errors["subagent"] = Message("session.content.subagent_file_invalid")
                self._error(
                    Message("session.content.invalid.subagent"),
                    exc,
                    Message("session.content.unavailable.subagent"),
                )
            self._load_agent_roles()
        if "rag" in self._bricks:
            self._load_rag()
        if "compression" in self._bricks:
            try:
                self._compression_content = self._localized(load_compression_content)
            except Exception as exc:  # noqa: BLE001
                self._content_errors["compression"] = Message(
                    "session.content.file_invalid", file="content/compression.yaml"
                )
                self._error(
                    Message("session.content.invalid.compression"),
                    exc,
                    Message("session.content.unavailable.compression"),
                )
        if "system_prompt" not in self._bricks:
            return
        try:
            self._default_prompt = self._localized(load_default_system_prompt)
        except Exception as exc:  # noqa: BLE001
            self._content_errors["system_prompt"] = Message(
                "session.content.system_prompt_file_invalid"
            )
            self._error(
                Message("session.content.invalid.system_prompt"),
                exc,
                Message("session.content.unavailable.system_prompt"),
            )

    def _load_memory(self) -> None:
        """Story 14 (AD-19, AD-20): its texts, then `memory.json`. An absent file gives the
        demonstration memory, in memory only; an unreadable one makes the brick unavailable,
        and is never written again but by a reset."""
        try:
            self._memory_content = self._localized(memory_file.load_memory_content)
        except Exception as exc:  # noqa: BLE001
            self._content_errors["global_memory"] = Message(
                "session.content.file_invalid", file="content/memory/memory.yaml"
            )
            self._error(
                Message("session.content.invalid.global_memory"),
                exc,
                Message("session.content.unavailable.global_memory"),
            )
            return
        path = config.memory_path()
        try:
            entries = memory_file.read_memory(path)
        except Exception as exc:  # noqa: BLE001 - AD-16: a state, never a crash
            self._memory_error = Message(
                "session.memory.file_unreadable", path=config.shown_path(path)
            )
            self._error(
                Message("session.memory.unreadable"),
                exc,
                Message("session.memory.unreadable_effect"),
            )
            return
        if entries is None:  # H5: the demonstration, not written until a change
            entries = memory_file.demo_entries(self._memory_content.demo, memory_file.now())
        self._memory = entries

    def _load_rag(self) -> None:
        """Story 15 (AD-19): its texts, then `[rag.embedding]`, then the index and the model's
        files. Invalid: the brick is unavailable with the reason, never a crash. Story 16:
        `[rag.reranker]` first, whose error makes only the sub-option unavailable."""
        _, self._rerank_config_error = self.cfg.rag_reranker
        self._resolve_reranker()
        self._rerank_refresh()  # before any early return: the sub-option says why
        try:
            self._rag_content = self._localized(load_rag_content)
        except Exception as exc:  # noqa: BLE001
            self._content_errors["rag"] = Message(
                "session.content.file_invalid", file="content/rag.yaml"
            )
            self._error(
                Message("session.content.invalid.rag"),
                exc,
                Message("session.content.unavailable.rag"),
            )
            return
        model, error_text = self.cfg.rag_embedding
        if model is not None:  # J6: `active_models.embedding` first
            choice = active_models.resolve_embedding(self.cfg, self._active_unsaved)
            self._declared_rag_model, self._rag_stale = choice.declared, choice.stale
            model, self._rag_blocked = choice.active, choice.blocked
            if model is None:  # J9: the cloud embedding chosen was left out, said by the card
                return
        if model is None:
            self._content_errors["rag"] = error_text or Message("session.rag.section_invalid")
            if self.cfg.get("rag", "embedding") is not None:  # absent: said by the card only
                self._error(
                    Message("session.rag.declaration_invalid"),
                    error_text or "",
                    Message("session.content.unavailable.rag"),
                )
            return
        self._rag_model = model
        self._rag_refresh()

    def _rag_index_path(self) -> Path:
        """Languages (4/5): the index of the session's language (`[rag] index_path` in
        French, `rag_index.{lang}.sqlite` otherwise). J6: the active model's own."""
        model_id = self._rag_model.id if self._rag_model else ""
        return active_models.index_path(self.cfg, model_id, self._language)

    def _rag_refresh(self) -> None:
        """Story 15: what the availability reads of the index (`meta`, the preview's
        excerpts) and of the model's files, at launch, before loading the model (the brick
        switched on), after a download or a build, and when a search finds the index
        replaced. Never at each emission. Story 16: the reranker's files too."""
        self._rerank_refresh()
        model = self._rag_model
        content = self._rag_content
        if model is None or content is None:
            return
        path = self._rag_index_path()
        kind, reason, chunks, longest, missing, missing_text = self._rag_index_state(model, content)
        with self._lock:
            self._rag_index_kind, self._rag_index_error = kind, reason
            self._rag_chunks = chunks
            self._rag_stamp = _stamp(path)
            self._rag_longest, self._rag_missing = longest, missing
            self._rag_missing_text = missing_text
        self._rag_read_excluded(model)  # J9

    def _rag_index_state(
        self, model: EmbeddingModel, content: RagContent
    ) -> tuple[str | None, str | None, int, list[Chunk], list[ModelFile], str | None]:
        """What the index and the model's files are now, read without storing anything
        (story 30: the RAG workshop reads it too, and never changes the brick's state): the
        index's kind and reason, its excerpts, the preview's excerpts, the files missing and
        their reason. Languages (4/5): the index and the corpus of the session's language."""
        lang = self._language
        path = active_models.index_path(self.cfg, model.id, lang)
        kind, reason, chunks, longest = None, None, 0, []
        cloud = isinstance(model, config.CloudEmbedding)  # J9: no file of its own
        missing = [] if cloud else download_module.missing_files(model.files, config.models_dir())
        build = Message("session.rag.build")
        if missing:
            build = Message("session.rag.download_then_build")
        why = rag_index.vec_unavailable()
        if why is not None:
            kind, reason = ("vec", Message("session.rag.vec_unavailable", why=why))
        elif not path.is_file():
            kind, reason = active_models.index_absent(
                model, self._declared_rag_model, path, build, lang
            )
            shipped = active_models.shipped_meta(self.cfg, path, lang)  # J6: another model's
            if shipped is not None:
                kind, reason = self._rag_index_mismatch(shipped, model, content, build, lang)
        else:
            try:
                meta = rag_index.read_meta(path)
                longest = rag_index.longest_chunks(path, self.cfg.rag_top_k)
            except Exception as exc:  # noqa: BLE001 - a state, never a crash
                kind, reason = (
                    "unreadable",
                    Message(
                        "session.rag.index_unreadable",
                        path=config.shown_path(path),
                        kind=type(exc).__name__,
                        build=build,
                    ),
                )
            else:
                chunks = meta.chunks
                kind, reason = self._rag_index_mismatch(meta, model, content, build, lang)
        missing_text = (
            _missing_model_fr("embedding", model.label_text, missing) if missing else None
        )
        return kind, reason, chunks, longest, missing, missing_text

    def _resolve_reranker(self) -> None:
        """J5: the brick's reranker (`active_models.reranking` first, else `[rag.reranker]`),
        and the toml's own, which the RAG workshop keeps (D1 A)."""
        choice = active_models.resolve_reranker(self.cfg, self._active_unsaved)
        self._declared_rerank_model = choice.declared
        self._rerank_model, self._rerank_stale = choice.active, choice.stale

    def _declared_rerank_offers(self) -> tuple[str | None, dict[str, str] | None]:
        """J5 (D1 A): the note and the « Télécharger » of the workshop's « declared » reranking
        option, which is `[rag.reranker]`'s whichever model the brick serves."""
        declared, active = self._declared_rerank_model, self._rerank_model
        if declared is not None and active is not None and declared.id == active.id:
            return self._rerank_static_reason(), (self._rerank_card() or {}).get("download")
        if declared is None:
            return self._rerank_config_error or Message("session.rerank.not_configured"), None
        missing = download_module.missing_files(declared.files, config.models_dir())
        if not missing:
            return None, None
        tail = Message("session.rag.works_without_reranking")
        note = _missing_model_fr("reranking", declared.label_text, missing, tail)
        content = self._rag_content
        if content is None:
            return note, None
        size_mb = max(1, round(sum(f.size for f in missing) / 1_000_000))
        return note, {
            "target": RERANK_TARGET,
            "label_text": content.rerank_download_label_text.format(size_mb=size_mb),
        }

    def select_other_model(
        self,
        category: str,
        model_id: str,
        acknowledged: bool = False,
        consent_id: str | None = None,
    ) -> Message:
        """J5 (class b): makes `model_id` the model of `category` that the brick serves. `idle`
        only; a model absent from the disk is refused; the memory budget is checked from the
        click (a replacement when the old reranker is loaded, else an addition), a refusal in
        figures keeps it and writes nothing. Then the old one is released, `settings.json`
        written (`active_models`, merged) and the new one loaded on the worker when reranking
        is wanted; its load failing brings the old one back (`_sync_reranker`).
        `acknowledged` (J9): the warning of a cloud embedding was confirmed, `consent_id`
        being the one it carried.
        `KeyError`: unknown id. Raises `SendRefused`."""
        if category not in active_models.ACTIVABLE_CATEGORIES:
            raise SendRefused(Message("other_models.active.no_consumer"))
        if category == "guardrail":
            return self._select_injection(model_id)
        if category == "embedding":
            return self._select_embedding(model_id, acknowledged, consent_id)
        if category == "compression":
            return self._select_compression(model_id)
        model = active_models.reranker_candidates(self.cfg).get(model_id)
        if model is None:
            raise KeyError(model_id)
        absent = active_models.absent_refusal(model)
        if absent is not None:
            raise SendRefused(absent)
        with self._lock:  # one hold: no turn starts, no load lands, between check and swap
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            current, old = self._rerank_model, self._reranker
            if current is not None and current.id == model.id and self._rerank_stale is None:
                return Message("other_models.active.already", model=model.label_text)
            swap = current is None or current.id != model.id
            if swap:
                # Z2: checked from the click, loaded or not (an empty slot is an addition).
                refusal = active_models.budget_refusal(self._load_registry, model, current)
                if refusal is not None:
                    raise SendRefused(refusal)
            if swap:
                self._reranker, self._rerank_model, self._rerank_load_error = None, model, None
                self._rerank_fallback = current if old is not None else None
            else:
                old = None
            self._rerank_stale = None
        if old is not None:
            self._close_reranker(old)
        failed = self._record_active(category, model)
        self._rag_refresh()
        self._request_rag_sync()
        self._emit_bricks()
        self._emit_architecture()
        key = "applied" if failed is None else "not_saved"
        return Message(f"other_models.active.{key}", model=model.label_text)

    def _injection_choice(self) -> active_models.InjectionChoice:
        """S15: which injection model serves, or is proposed. One already loaded serves until
        it is released, its files gone or another installed meanwhile: it is what checks."""
        choice = active_models.resolve_injection(self.cfg, self._active_unsaved)
        serving = self._injection_serving()
        return choice if serving is None else replace(choice, active=serving)

    def _injection_serving(self) -> config.GuardrailModel | None:
        return getattr(self._guardrails.loaded_classifier("injection"), "model", None)

    def _select_injection(self, model_id: str) -> Message:
        """S15 (`idle` only): `model_id` becomes the injection model. The mode stays; on the
        worker, before any later turn, the old one is released, then the new one loaded when
        a mode asks for it. `KeyError`: unknown id."""
        model = self.cfg.guardrail_model_by_id(model_id)
        if model is None:
            raise KeyError(model_id)
        if model.guardrail != "injection":
            raise SendRefused(Message("other_models.active.only_injection"))
        absent = active_models.absent_refusal(model)
        if absent is not None:
            raise SendRefused(absent)
        if model.gated and config.hf_token() is None:
            raise SendRefused(Message("guardrails.injection.target_needs_token"))
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
        choice = self._injection_choice()
        name = model.name_text
        if choice.chosen and choice.active is not None and choice.active.id == model.id:
            return Message("other_models.active.already", model=name)
        failed = self._record_active(active_models.INJECTION, model)
        if choice.active is None or choice.active.id != model.id:
            self._queue_injection(self._guardrails.release_injection)
        self._emit_bricks()
        self._emit_architecture()
        key = "injection_applied" if failed is None else "not_saved"
        return Message(f"other_models.active.{key}", model=name)

    def _queue_injection(self, before: Callable[[], None] | None = None) -> None:
        """S15: on the worker (so before any turn sent later), `before`, then the injection
        model loaded when the brick is on and its mode is not `off`. Until then the card says
        `loading`, never `active`."""

        def job() -> None:
            try:
                if before is not None:
                    before()
                if "guardrails" in self._wanted and self._guardrails.modes["injection"] != "off":
                    self._guardrails.load("injection")
            finally:
                with self._lock:
                    self._injection_queued = False
                self._emit_bricks()

        with self._lock:
            self._injection_queued = True
        try:
            self._executor.submit(job)
        except RuntimeError:  # the session is closing
            with self._lock:
                self._injection_queued = False

    def _want_injection(self) -> None:
        """S15: loads the injection model when its mode asks for it and it is not loaded."""
        if (
            "guardrails" in self._wanted
            and self._guardrails.modes["injection"] != "off"
            and self._guardrails.injection_ready()
            and self._guardrails.loaded_classifier("injection") is None
        ):
            self._queue_injection()

    def _keep_injection_choice(self) -> None:
        """S15: before Prompt Guard's files arrive, a model that serves without having been
        chosen is written as the choice: installing another never replaces it."""
        choice = self._injection_choice()
        if choice.active is None or choice.chosen or choice.active.gated:
            return
        if self._injection_serving() is not None or model_installed(choice.active):
            self._record_active(active_models.INJECTION, choice.active)

    def _record_active(
        self,
        category: str,
        model: EmbeddingModel | config.CloudEmbedding | RerankerModel | config.GuardrailModel,
    ) -> Any:
        """J5, J6: the choice written in `settings.json`; its failure said, and returned."""
        cloud = isinstance(model, config.CloudEmbedding)
        failed = active_models.record(category, model.id, self._active_unsaved, cloud=cloud)
        if failed is not None:
            not_saved = Message("other_models.active.not_saved", model=model.label_text)
            self._error(Message("session.settings.unwritable"), failed, not_saved)
        return failed

    def _select_embedding(
        self, model_id: str, acknowledged: bool = False, consent_id: str | None = None
    ) -> Message:
        """J6: as the reranker's (`idle`, disk, budget in place of the current one), then the
        old embedder released, nothing loaded: an index of another model makes the brick
        unavailable until « Reconstruire l'index ». `KeyError`: unknown id (fastembed too).
        J9: a cloud one needs its warning confirmed (J10: once a session) and a key, no file
        and no memory."""
        model = active_models.embedding_candidates(self.cfg).get(model_id)
        if model is None:
            raise KeyError(model_id)
        if "rag" not in self._bricks or self._rag_content is None or not self._declared_rag_model:
            # A known id, but no brick to serve: its texts or `[rag.embedding]` are invalid.
            raise SendRefused(
                self._content_errors.get("rag") or Message("session.rag.not_configured")
            )
        cloud = isinstance(model, config.CloudEmbedding)
        if cloud and self._rag_confirmation_needed(model):
            unconfirmed = self._rag_consent_refusal(model, acknowledged, consent_id)
            if unconfirmed is not None:
                raise SendRefused(unconfirmed)
        absent = key_refusal(model, self.cfg) if cloud else active_models.absent_refusal(model)
        if absent is not None:
            raise SendRefused(absent)
        with self._lock:  # one hold: no turn starts, no load lands, between check and swap
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            current = self._rag_model
            if current is not None and current.id == model.id and self._rag_stale is None:
                return Message("other_models.active.already", model=model.label_text)
            if not cloud:
                refusal = active_models.embedding_budget_refusal(
                    self._load_registry, model, current
                )
                if refusal is not None:
                    raise SendRefused(refusal)
            if current is None or current.id != model.id:
                self._rag_model, self._rag_previous = model, current
                self._rag_load_error = None
                self._rag_lost_usd = 0.0  # J9: the other model's
            self._rag_stale = self._rag_blocked = None
            self._rag_cloud_forget()
            embedder, self._embedder = self._embedder, None
            retriever, self._rag_retriever = self._rag_retriever, None
        self._close_embedder(embedder, retriever)  # no turn can borrow it: `idle` was checked
        failed = self._record_active("embedding", model)
        if cloud:  # J10: this confirmation also covers the build of what it showed
            self._rag_accept(model, acknowledged, consent_id)
        self._rag_caught_up()
        if failed is not None:
            return Message("other_models.active.not_saved", model=model.label_text)
        with self._lock:
            ready = self._rag_index_kind is None
        key = "embedding_ready" if ready else "embedding_applied"
        return Message(f"other_models.active.{key}", model=model.label_text)

    def _rerank_revert(self, failed: RerankerModel, fallback: RerankerModel, reason: str) -> None:
        """J5: the reranker just made active could not load: the one it replaced is the
        brick's again (and in `settings.json`), said in writing; the caller loads it."""
        with self._lock:
            if self._rerank_model is None or self._rerank_model.id != failed.id:
                return
            self._rerank_model, self._rerank_load_error = fallback, None
        active_models.record("reranking", fallback.id, self._active_unsaved)
        with scoped(brick="rag", component=RAG_RERANKER):
            self._error(
                Message("other_models.active.load_failed", model=failed.label_text),
                reason,
                Message("other_models.active.reverted", current=fallback.label_text),
            )
        self._rerank_refresh()

    def _rerank_refresh(self) -> None:
        """Story 16: the reranker's files read again, and the reason they give."""
        model = self._rerank_model
        missing = download_module.missing_files(model.files, config.models_dir()) if model else []
        missing_text = None
        if model is not None and missing:
            tail = Message("session.rag.works_without_reranking")
            missing_text = _missing_model_fr("reranking", model.label_text, missing, tail)
        with self._lock:
            self._rerank_missing, self._rerank_missing_text = missing, missing_text

    def _rag_index_mismatch(
        self,
        meta: rag_index.IndexMeta,
        model: EmbeddingModel,
        content: RagContent,
        build: str,
        lang: str = config.DEFAULT_LANGUAGE,
    ) -> tuple[str | None, str | None]:
        """An index built by another model (id, dimensions, file), or from another corpus or
        another `chunk_max_chars`: its kind and French reason, else `(None, None)`.
        Languages (4/5): the corpus is `lang`'s, so another language's index is stale. J9: a
        cloud model has no file, and its index holds only what it may read."""
        chunks = chunk_corpus(content, self.cfg.rag_chunk_max_chars, lang)
        if isinstance(model, config.CloudEmbedding):
            if meta.embedding_model_id != model.id or meta.dims != model.dims:
                return "other_model", Message(
                    "session.rag.cloud.other_model",
                    built_id=meta.embedding_model_id,
                    built_dims=meta.dims,
                    model=model.label_text,
                    dims=model.dims,
                    build=build,
                )
            if meta.declaration != model.declaration:
                return "other_model", Message(
                    "session.rag.cloud.declaration_changed", model=model.label_text, build=build
                )
            return self._rag_index_stale(meta, outbound.indexed(content, chunks, model)[0], build)
        declared = model.load_file
        other_file = (meta.model_size and meta.model_size != declared.size) or (
            meta.model_sha256
            and declared.sha256
            and meta.model_sha256.lower() != declared.sha256.lower()
        )
        if meta.embedding_model_id != model.id or meta.dims != model.dims or other_file:
            built_size = meta.model_size
            built_file = (
                Message(
                    "session.rag.built_file",
                    size=Lazy(lambda lang: number(round(built_size / 1_000_000), lang)),
                )
                if built_size
                else ""
            )
            declared_size = declared.size
            return "other_model", Message(
                "session.rag.other_model",
                built_id=meta.embedding_model_id,
                built_dims=meta.dims,
                built_file=built_file,
                model=model.id,
                dims=model.dims,
                size=Lazy(lambda lang: number(round(declared_size / 1_000_000), lang)),
                build=build,
            )
        return self._rag_index_stale(meta, chunks, build)

    def _rag_index_stale(
        self, meta: rag_index.IndexMeta, chunks: list[Chunk], build: str
    ) -> tuple[str | None, str | None]:
        """`stale` when the index does not hold exactly `chunks`, cut as now."""
        stale = meta.chunk_max_chars != self.cfg.rag_chunk_max_chars or (
            meta.corpus_sha256 and meta.corpus_sha256 != rag_index.corpus_digest(chunks)
        )
        if stale or not meta.corpus_sha256:
            return "stale", Message("session.rag.stale", built_at=meta.built_at, build=build)
        return None, None

    def _rag_unavailable(self) -> str | None:
        """Story 15, AD-12: the RAG's reasons after its content (1), in order: sqlite-vec,
        index absent, unreadable, of another model or stale (2-4), model's files missing (5),
        then, once wanted, loading (6) and a refused or failed load (7). J9: before them, what
        stops a cloud embedding (no index could be built without a key either)."""
        if (stopped := self._rag_cloud_reason()) is not None:
            return stopped
        model = self._rag_model
        with self._lock:
            index_error, missing_text = self._rag_index_error, self._rag_missing_text
            wanted = "rag" in self._wanted
            loading, load_error, loaded = (
                self._rag_loading,
                self._rag_load_error,
                self._embedder is not None,
            )
        if index_error is not None:
            return index_error
        if missing_text is not None:
            return missing_text
        if not wanted or loaded:
            return None
        if loading:
            return Message("session.rag.loading", label=model.label_text if model else "")
        return load_error or Message("session.rag.not_loaded")

    def _rag_offers(self) -> dict[str, dict[str, str] | None]:
        """AD-21, the card's actions: « Télécharger » while the model's files are missing,
        « Construire l'index » once they are there and the index is absent, unreadable, of
        another model or stale. None when sqlite-vec cannot load or the content is invalid."""
        model, content = self._rag_model, self._rag_content
        none: dict[str, dict[str, str] | None] = {"download": None, "build_index": None}
        if model is None or content is None or "rag" in self._content_errors:
            return none
        with self._lock:
            kind, missing = self._rag_index_kind, list(self._rag_missing)
        if kind == "vec":
            return none
        if missing:
            size_mb = max(1, round(sum(f.size for f in missing) / 1_000_000))
            label = content.download_label_text.format(size_mb=size_mb)
            return none | {
                "download": {
                    "target": active_models.download_target(
                        self._declared_rag_model, model, RAG_TARGET
                    ),
                    "label_text": label,
                }
            }
        if kind is not None and self._rag_cloud_stop() is None:
            offer: dict[str, Any] = {"label_text": content.build_label_text}
            if (warning := self._rag_build_warning(model)) is not None:
                offer["warning"] = warning
            return none | {"build_index": offer}
        return none

    def _rag_index_detail(self) -> str:
        """The index node's tooltip: its path, its excerpts and its embedding model."""
        path = self._rag_index_path()
        with self._lock:
            chunks, error = self._rag_chunks, self._rag_index_error
        if not chunks:
            return self._t("session.rag.detail_absent", path=config.shown_path(path))
        model = self._rag_model.id if self._rag_model else "?"
        detail = self._t(
            "session.rag.detail", path=config.shown_path(path), chunks=chunks, model=model
        )
        return f"{detail} · {self._text(error)}" if error else detail

    def _request_rag_sync(self) -> None:
        """Story 15 (AD-8): the embedding model follows the brick's `wanted`, loaded or
        released on the worker. « Chargement en cours » from now on, so no turn takes the
        brick before its model is there; a turn already queued runs without it."""
        if "rag" not in self._bricks:
            return
        static, rerank_static = self._rag_static_reason(), self._rerank_static_reason()
        with self._lock:
            wanted, loaded = "rag" in self._wanted, self._embedder is not None
            if not wanted:
                self._rag_load_error, self._rag_loading = None, False
                self._rag_cloud_forget()  # J9: switched off then on, a refused key is tried again
            # Story 16: the reranker follows the sub-option, with the embedder loaded or
            # loading now (as `_sync_reranker` decides): no « Chargement » for nothing.
            embedder_on = loaded or (wanted and static is None)
            rerank_need = (
                wanted and self._rag_rerank and embedder_on and static is None and not rerank_static
            )
            rerank_loaded = self._reranker is not None
            if not rerank_need:
                self._rerank_load_error, self._rerank_loading = None, False
        embedder_idle = wanted == loaded or (wanted and static is not None)
        if embedder_idle and rerank_need == rerank_loaded:
            return  # nothing to load nor to release: no event (one per reconfiguration)
        with self._lock:
            if wanted and not loaded and static is None:
                self._rag_loading, self._rag_load_error = True, None
            if rerank_need and not rerank_loaded:
                self._rerank_loading, self._rerank_load_error = True, None
        self._executor.submit(self._sync_rag)

    def _rag_static_reason(self) -> str | None:
        """Reasons 1 to 5: what prevents loading the model at all."""
        if "rag" in self._content_errors or self._rag_model is None:
            return self._content_errors.get("rag") or Message("session.rag.not_configured")
        with self._lock:
            index_error, missing = self._rag_index_error, bool(self._rag_missing)
        return index_error or (Message("session.rag.model_missing") if missing else None)

    def _sync_rag(self) -> None:
        """On the worker: load the embedding model through the registry (AD-8) when the brick
        is wanted and could be available, release it (`close()`) otherwise. Then the card, the
        schema and the preview again."""
        model = self._rag_model
        with self._lock:
            wanted, embedder = "rag" in self._wanted, self._embedder
        changed = False
        if wanted and embedder is None:
            self._rag_refresh()  # a file deleted or copied since: read again, no relaunch
        if not wanted or model is None or self._rag_static_reason() is not None:
            changed = embedder is not None
            self._release_embedder()
        elif embedder is None:
            loaded, retriever, error = self._load_embedder(model)
            with self._lock:
                # Switched off while it loaded, or another embedding made active (J6): not kept,
                # its vectors would not be the index's.
                current = self._rag_model is not None and self._rag_model.id == model.id
                still = "rag" in self._wanted and current
                if still:
                    self._embedder, self._rag_retriever = loaded, retriever
                    self._rag_load_error = error
            if not still:
                self._close_embedder(loaded, retriever)
                if not current:
                    self._sync_rag()  # the model made active meanwhile, if its index fits
                    return
            changed = True
        with self._lock:
            changed = changed or self._rag_loading
            self._rag_loading = False
        changed = self._sync_reranker() or changed  # story 16, once the embedder is there
        if changed:
            self._emit_bricks()
            self._emit_architecture()
            self._emit_preview()

    def _load_embedder(
        self, model: EmbeddingModel
    ) -> tuple[Embedder | None, SqliteVecRetriever | None, str | None]:
        """The budget first (a refusal in figures, nothing loaded), then the file's identity
        (its declared sha256), then the load and the index's connection. J9: a cloud one has
        neither memory nor file; it opens without a call."""
        if isinstance(model, config.CloudEmbedding):
            return self._open_embedder(
                model, active_models.index_path(self.cfg, model.id, self._language)
            )
        label = Message("session.rag.embedding_label", label=model.label_text)
        cost = self._load_registry.component_cost(
            model.measured_rss_mb, [f.size for f in model.files]
        )
        refusal = self._load_registry.check_component(label, cost, EMBEDDING)
        if refusal is not None:
            with scoped(brick="rag", component="rag.retriever"):
                self._error(
                    refusal,
                    Message("session.load.budget_cause"),
                    Message("session.rag.refused_effect"),
                )
            return None, None, Message("session.unavailable", reason=refusal)
        embedder, retriever, error = self._open_embedder(model, embedding_module.model_path(model))
        if embedder is not None:
            self._load_registry.grant(model.label_text, cost, EMBEDDING)
        return embedder, retriever, error

    def _open_embedder(
        self, model: EmbeddingModel | config.CloudEmbedding, path: Path
    ) -> tuple[Embedder | None, SqliteVecRetriever | None, str | None]:
        """The embedder and its index's connection, or why not; `path`, the file to check then."""
        embedder: Embedder | None = None
        try:
            if isinstance(model, config.CloudEmbedding):
                embedder = self._cloud_embedder(model)
            else:
                declared = model.load_file.sha256
                if declared and rag_index.file_sha256(path) != declared.lower():
                    raise ValueRefused(
                        "session.rag.sha256", path=config.shown_path(path), section="rag.embedding"
                    )
                embedder = self._embedder_factory(model)
            index = active_models.index_path(self.cfg, model.id, self._language)  # J6: its own
            retriever = SqliteVecRetriever(index, embedder, self.cfg.rag_top_k)
        except Exception as exc:  # noqa: BLE001 - AD-16: a state, never a crash
            self._close_embedder(embedder, None)
            with scoped(brick="rag", component="rag.retriever"):
                self._error(
                    Message("session.rag.load_failed"),
                    exc,
                    Message("session.content.unavailable.rag"),
                )
            return (
                None,
                None,
                Message(
                    "session.rag.load_failed_reason",
                    kind=type(exc).__name__,
                    cause=_shown_cause(exc),
                    path=config.shown_path(path),
                ),
            )
        return embedder, retriever, None

    def _close_embedder(
        self, embedder: Embedder | None, retriever: SqliteVecRetriever | None
    ) -> None:
        if retriever is not None:
            retriever.close()
        if embedder is not None:
            try:
                embedder.close()
            except Exception as exc:  # noqa: BLE001 - AD-16
                self._error(Message("session.rag.close_failed"), exc, Message("session.forgotten"))
        self._load_registry.release(EMBEDDING)

    def _release_embedder(self) -> None:
        with self._lock:
            embedder, self._embedder = self._embedder, None
            retriever, self._rag_retriever = self._rag_retriever, None
        self._close_embedder(embedder, retriever)

    # ---------- story 16: the reranking sub-option (AD-8, AD-12, AD-21) ----------

    def _rerank_static_reason(self) -> str | None:
        """What prevents loading the reranker at all: its declaration, then its files."""
        if self._rerank_model is None:
            return self._rerank_config_error or Message("session.rerank.not_configured")
        with self._lock:
            return self._rerank_missing_text

    def _rerank_availability(self) -> tuple[bool, str | None]:
        """The sub-option's own availability, in order: its declaration, its files, then,
        once it should load, loading and a refused or failed load, and the embedding model it
        waits for. The RAG brick stays available without it."""
        static = self._rerank_static_reason()
        if static is not None:
            return False, static
        model = self._rerank_model
        with self._lock:
            wanted = "rag" in self._wanted and self._rag_rerank
            loading, error = self._rerank_loading, self._rerank_load_error
            loaded = self._reranker is not None
            embedder = self._embedder is not None
        if not wanted or loaded:
            return True, None
        if loading:
            return False, Message("session.rerank.loading", label=model.label_text if model else "")
        if error is not None:
            return False, error
        if not embedder:  # the reranker loads after the embedding model, never alone
            rag = self._rag_unavailable()
            prefix = self._t("session.unavailable", reason="")
            why = f" ({self._text(rag).removeprefix(prefix)})" if rag else ""
            return False, self._t("session.rerank.waits_for_rag", why=why)
        return True, None

    def _rerank_skipped_fr(self) -> str | None:
        """Why a turn with the sub-option enabled runs without reranking (said by its RAG
        step), or `None`."""
        ok, why = self._rerank_availability()
        if not ok:
            return self._t("session.rerank.skipped", why=why)
        return self._t("session.rerank.skipped_not_loaded")

    def _rerank_card(self) -> dict[str, Any] | None:
        """The RAG card's « Reranking » switch, its reason and « Télécharger » (AD-21)."""
        content, model = self._rag_content, self._rerank_model
        if content is None:
            return None
        with self._lock:
            enabled, missing = self._rag_rerank, list(self._rerank_missing)
        available, reason_text = self._rerank_availability()
        download = None
        if model is not None and missing:
            size_mb = max(1, round(sum(f.size for f in missing) / 1_000_000))
            declared = self._declared_rerank_model
            same = declared is not None and model is not None and declared.id == model.id
            download = {
                "target": RERANK_TARGET if same else f"rag_lab_reranker:{model.id}",
                "label_text": content.rerank_download_label_text.format(size_mb=size_mb),
            }
        return {
            "label_text": content.rerank_label_text,
            "enabled": enabled,
            "available": available,
            "reason_text": reason_text,
            "hosting_text": self._t("session.hosting.local"),
            "download": download,
        }

    def _guardrails_card(self) -> list[dict[str, Any]]:
        """Story 5 (CAP-5, CAP-6): one entry per guardrail, for the brick's mode switches
        and « Essayer : … » buttons. Story 13: `injection` needs its own install (a Hugging
        Face token, downloaded on « Installer ») on top of the brick's extra. S15: it has two
        models. `not_installed` offers the one without a token by « Télécharger »; Prompt
        Guard's form is `other_model`, folded. No row says `active` while its model failed to
        load (`error`, with « Réessayer ») or is still loading."""
        cards = []
        installed = self._guardrails_missing is None
        for guardrail in ("toxicity", "pii", "injection"):
            label = self._t(f"guardrails.labels.{guardrail}")
            if not installed:
                cards.append(
                    {
                        "id": guardrail,
                        "label_text": label,
                        "status": "not_installed",
                        "mode": "off",
                        "modes": [],
                        "examples": [],
                        "install_text": self._guardrails_missing,
                    }
                )
                continue
            if guardrail == "injection":
                card = self._injection_offer()
            else:
                card = self._load_failure(guardrail)
                if card is None and guardrail == "toxicity":
                    model = self.cfg.toxicity_model
                    card = self._guardrail_offer(model) if model is not None else None
            if card is not None:
                cards.append(card | self._injection_extras(guardrail))
                continue
            mode = self._guardrails.modes[guardrail]
            flag_key = "flag_pii" if guardrail == "pii" else "flag"
            modes = [
                {"id": "block", "label_text": self._t("guardrails.modes.block")},
                {"id": "flag", "label_text": self._t(f"guardrails.modes.{flag_key}")},
                {"id": "off", "label_text": self._t("guardrails.modes.off")},
            ]
            examples = [
                {
                    "id": "trigger",
                    "label_text": self._t(f"guardrails.examples.{guardrail}.trigger_label"),
                    "message": self._t(f"guardrails.examples.{guardrail}.trigger_text"),
                },
                {
                    "id": "pass",
                    "label_text": self._t(f"guardrails.examples.{guardrail}.pass_label"),
                    "message": self._t(f"guardrails.examples.{guardrail}.pass_text"),
                },
            ]
            cards.append(
                {
                    "id": guardrail,
                    "label_text": label,
                    "status": "off" if mode == "off" else "active",
                    "mode": mode,
                    "modes": modes,
                    "examples": examples,
                    "install_text": None,
                }
                | self._injection_extras(guardrail)
            )
        return cards

    def _injection_extras(self, guardrail: str) -> dict[str, Any]:
        """S15: what the injection row says whatever its status: the model that serves (and
        its card), Meta's attribution with Prompt Guard only (Llama 4 Community licence,
        1.b.i), and Prompt Guard's own install, folded."""
        if guardrail != "injection":
            return {}
        model = self._injection_choice().active
        return {
            "model_text": model.name_text if model is not None else None,
            "model_target": f"guardrail:{model.id}" if model is not None else None,
            "note_text": (
                self._t("guardrails.injection.built_with")
                if model is not None and model.gated
                else None
            ),
            "notice_text": self._prompt_guard_token_missing(),
            "other_model": self._prompt_guard_offer(),
        }

    def _prompt_guard_token_missing(self) -> str | None:
        """S15 review: Prompt Guard's files are here without their token (`hf_token.json`
        deleted, or unreadable): it does not serve, which the row says, with ways out that the
        state accepts. Nothing to say while it is still loaded, or when the other model was
        chosen and can serve."""
        model = self.cfg.guardrail_model_by_id(config.PROMPT_GUARD_ID)
        if model is None or config.hf_token() is not None or self._injection_serving() == model:
            return None
        if download_module.missing_files(model.files, config.models_dir()):
            return None
        choice = self._injection_choice()
        if choice.active is None:
            return None
        free = next((m for m in self.cfg.injection_models.values() if not m.gated), None)
        if free is None:
            return self._t("guardrails.injection.target_needs_token")
        ready = model_installed(free)
        if choice.active.id == model.id:
            key = "token_missing_chosen" if ready else "token_missing_chosen_alone"
        elif choice.chosen:
            if ready or self._injection_serving() is not None:
                return None
            key = "token_missing_free_gone"
        else:
            key = "token_missing_replaced" if ready else "token_missing"
        return self._t(f"guardrails.injection.{key}", free=free.name_text)

    def _prompt_guard_offer(self) -> dict[str, Any] | None:
        """S15: Prompt Guard's install (a token, Meta's licence accepted), while it is not
        installed. Always reachable, never put forward."""
        model = self.cfg.guardrail_model_by_id(config.PROMPT_GUARD_ID)
        if model is None or model_installed(model):
            return None
        return {
            "label_text": self._t("guardrails.injection.other_model"),
            "text": self._t("guardrails.injection.how_to_install"),
            "loading": self._injection_loading,
            "error_text": (
                self._t("guardrails.injection.install_failed", cause=self._prompt_guard_error)
                if self._prompt_guard_error is not None
                else None
            ),
        }

    def _injection_offer(self) -> dict[str, Any] | None:
        """S15: the injection row while its model cannot be said to check: being loaded,
        failed, or not installed. `None`: the switch."""
        blank = {
            "id": "injection",
            "label_text": self._t("guardrails.labels.injection"),
            "mode": self._guardrails.modes["injection"],
            "modes": [],
            "examples": [],
            "install_text": None,
        }
        # A demonstration without a declared model (a test's classifier) has no block of its own.
        installing = self._injection_loading and self._prompt_guard_offer() is None
        if self._guardrails.loading("injection") or self._injection_queued or installing:
            text = self._t("guardrails.injection.loading")
            return blank | {"status": "loading", "install_text": text}
        failure = self._load_failure("injection")
        if failure is not None:
            return failure
        if self._guardrails.injection_ready():
            return None
        choice = self._injection_choice()
        if choice.active is None:
            errors = self.cfg.guardrail_models[1]
            reason = errors[0] if errors else Message("config.guardrail_models.absent")
            return blank | {"status": "not_installed", "install_text": self._text(reason)}
        card = self._guardrail_offer(choice.active)
        if card is None:  # its files are there, the token is not: said by `notice_text`
            card = blank | {"status": "not_installed", "download": None}
        elif choice.active.gated and config.hf_token() is None:
            card["download"] = None  # the target would be refused: the form asks for the token
        # The chosen model is gone: never replaced silently, the other one is offered.
        other = next(
            (
                m
                for m in self.cfg.injection_models.values()
                if m.id != choice.active.id and model_installed(m)
            ),
            None,
        )
        if other is not None:
            label = self._t("guardrails.injection.use_other", model=other.name_text)
            card["use_other"] = {"id": other.id, "label_text": label}
        return card

    def _load_failure(self, guardrail: str) -> dict[str, Any] | None:
        """S15: a model that failed to load checks nothing: `error`, its cause, and what to
        do next. « Télécharger » when the failure took a damaged file away."""
        error = self._guardrails.load_error(guardrail)  # type: ignore[arg-type]
        if error is None:
            return None
        card = {
            "id": guardrail,
            "label_text": self._t(f"guardrails.labels.{guardrail}"),
            "status": "error",
            "mode": self._guardrails.modes[guardrail],  # type: ignore[index]
            "modes": [],
            "examples": [],
            "install_text": self._t("guardrails.load_failed", cause=error),
        }
        model = self._injection_choice().active if guardrail == "injection" else None
        offer = self._guardrail_offer(model) if model is not None else None
        if offer is not None:
            if offer["status"] == "loading":
                return offer
            return offer | {"status": "error", "install_text": card["install_text"]}
        return card | {"retry_text": self._t("guardrails.retry")}

    def _guardrail_offer(self, model: config.GuardrailModel) -> dict[str, Any] | None:
        """J7, S15: a classifier's row while its files are not on the disk: the same
        `guardrail:<id>` target as the « Autres modèles » card (no second download), its
        « Télécharger » while idle, `loading` (the shared progress) while it downloads.
        None once the files are there."""
        missing = download_module.missing_files(model.files, config.models_dir())
        if not missing:
            return None
        kind, target = model.guardrail, f"guardrail:{model.id}"
        card: dict[str, Any] = {
            "id": kind,
            "label_text": self._t(f"guardrails.labels.{kind}"),
            "mode": self._guardrails.modes[kind],
            "modes": [],
            "examples": [],
            "install_text": (
                self._t("guardrails.injection.offer", model=model.name_text)
                if kind == "injection"
                else self._t("guardrails.toxicity.not_installed")
            ),
            "download": None,
        }
        # Read without the session lock: the caller may hold it, and a stale read only
        # shows the previous state for one render.
        if self.state == "download" and self._downloading_target == target:
            return card | {"status": "loading", "install_text": None, "download_target": target}
        size = self._n(max(1, round(sum(f.size for f in missing) / 1_000_000)))
        return card | {
            "status": "not_installed",
            "download": {
                "target": target,
                "label_text": self._t("guardrails.download_label", size=size),
            },
        }

    def _extra_missing(self, extra: str) -> bool:
        """S13: whether what `extra` brings is still missing, or installed but unusable."""
        if extra in self._install_broken:
            return True
        if extra == "compression":
            return self._compression_missing is not None
        if extra == "guardrails":
            return self._guardrails_missing is not None
        if extra == "rag-alt":
            return not all(rag_lab.installed(module) for module, _ in rag_lab.LIBRARIES.values())
        if extra == "greenops":
            return not greenops.installed()
        if extra == "decision":
            return not self._decision_installed()
        if extra == "otel":
            return trace_otel.missing() is not None
        raise KeyError(extra)

    def _install_offer(self, extra: str | None) -> dict[str, Any] | None:
        """S13: the « Installer (n Mo) » of a missing extra, and how its last attempt ended."""
        if extra not in extras.EXTRAS_MB:
            return None
        report = self._install_reports.get(extra)
        offer: dict[str, Any] = {
            "extra": extra,
            "label_text": self._t("install_extra.label", size=self._n(extras.EXTRAS_MB[extra])),
            "source_text": self._t(
                "install_extra.source_github" if extra == "guardrails" else "install_extra.source"
            ),
            "notice_text": None,
            "cause_text": None,
            "restart": False,
        }
        if report is not None:
            key, cause = report
            offer |= {
                "notice_text": self._text(Message(f"install_extra.{key}")),
                "cause_text": cause,
                "restart": key == "restart_needed",
            }
        return offer

    def install_extra(self, extra: str) -> str:
        """S13, class (b): `uv sync --extra <extra> --inexact` in this very environment, one
        at a time (`download`). `KeyError` for a name outside the closed list and
        `SendRefused` already installed or outside `idle`: nothing is started then."""
        if extra not in extras.EXTRAS_MB:
            raise KeyError(extra)
        if not self._extra_missing(extra):
            raise SendRefused(self._t("install_extra.already_installed"))
        name = Message(f"install_extra.names.{extra.replace('-', '_')}")
        reason = self._text(Message("install_extra.installing", name=name))
        # Review: no cancel token, so no « Arrêter » (`stoppable: false`): killing `uv sync`
        # midway could leave the environment half updated.
        previous = self._enter_rag_job("download", reason, None, target=f"extra:{extra}")
        self._install_reports.pop(extra, None)
        self._emit_bricks()
        self._install_thread = threading.Thread(
            target=self._run_install_extra,
            args=(extra, previous),
            name="harness-lab-install-extra",
            daemon=True,
        )
        self._install_thread.start()
        return reason

    def _install_unusable(self, extra: str, key: str, cause: str | None) -> None:
        """S13 review: `extra` is there but cannot serve (`broken`: an import fails;
        `interrupted`): greyed with its reason, « Installer » still offered."""
        name = Message(f"install_extra.names.{extra.replace('-', '_')}")
        reason = Message(f"install_extra.{key}_reason", name=name, extra=extra)
        self._install_reports[extra] = (key, cause)
        self._install_broken[extra] = reason
        if extra == "compression":
            self._compression_missing = reason
        elif extra == "guardrails":
            self._guardrails_missing = reason
        elif extra == "rag-alt":  # each library by itself: one may load without the other
            for option, (module, library) in rag_lab.LIBRARIES.items():
                if key == "interrupted" or extras.load_error([module], stop=self._install_stop):
                    self._rag_lab_import_errors[option] = Message(
                        f"install_extra.{key}_reason", name=library, extra=extra
                    )

    def _install_usable(self, extra: str) -> None:
        """S13: `extra` imports in a fresh process: its availability read again here."""
        self._install_broken.pop(extra, None)
        if extra == "compression":
            self._compression_missing = headroom_adapter.missing_fr()
        elif extra == "guardrails":
            self._guardrails_missing = guardrails_availability.missing_fr()
        elif extra == "rag-alt":
            for option in rag_lab.LIBRARIES:
                self._rag_lab_import_errors.pop(option, None)
        elif extra == "greenops":
            self._local_meter.forget_failure()

    def _run_install_extra(self, extra: str, previous: str | None) -> None:
        try:
            [(_, failure)] = extras.run_installs(
                [extra], cwd=config.repo_root(), environment=sys.prefix, stop=self._install_stop
            )
            outcome, _ = self._extra_settled(extra, failure)
        except extras.InstallStopped:
            return  # HarnessLab closes: no state left to give back
        self._set_state("idle", previous)
        if extra == "compression" and outcome in ("done", "restart_needed"):
            self._request_compression_sync()  # the brick was wanted: its library loads now
        self._emit_bricks()
        self._emit_architecture()

    def _extra_settled(self, extra: str, failure: str | None) -> tuple[Outcome, str | None]:
        """What `uv sync` left of `extra` (`failure`: why it failed), read again, traced and kept
        for its « Installer »: how it ended and its cause. The state is the caller's.
        `InstallStopped` passes through: HarnessLab closes."""
        brick = extra if extra in ("compression", "guardrails") else None
        component = f"{brick or 'extras'}.install"
        broken: str | None = None
        try:
            if failure is None:
                importlib.invalidate_caches()
                broken = extras.load_error(extras.MODULES[extra], stop=self._install_stop)
                if broken is None:
                    self._install_usable(extra)
                else:
                    self._install_unusable(extra, "broken", broken)
        except extras.InstallStopped:
            raise
        except Exception as exc:  # noqa: BLE001 - AD-16: a state, never a stuck « download »
            failure = extras.safe_output(f"{type(exc).__name__}: {exc}")
        with scoped(brick=brick, component=component):
            if failure is not None:
                self._install_reports[extra] = ("failed", failure)
                self._error(
                    Message(
                        "install_extra.failed_message",
                        name=Message(f"install_extra.names.{extra.replace('-', '_')}"),
                    ),
                    failure,
                    Message("install_extra.failed_effect"),
                )
                return "failed", failure
            if broken is not None:
                self._error(
                    self._install_broken[extra], broken, Message("install_extra.failed_effect")
                )
                return "broken", broken
            key: Outcome = "restart_needed" if self._extra_missing(extra) else "done"
            if key == "restart_needed":
                self._install_reports[extra] = (key, None)
            done_text = Message(
                f"install_extra.{key}",
            )
            self._journal().emit(
                "effect_applied",
                {"effect": "extra_installed", "lines": [self._text(done_text)]},
            )
            return key, None

    def install_prompt_guard(self, token: str) -> str:
        """Story 13, class (b): saves the Hugging Face token (file, outside the repository,
        never traced — AD-15) and downloads Prompt Guard 2's ONNX weights eagerly, so a bad
        token or a network failure surfaces now, with progress, instead of silently at the
        next turn. `KeyError` without the brick or its extra, `SendRefused` on an empty
        token, already installed, or outside `idle`."""
        if "guardrails" not in self._bricks:
            raise KeyError("guardrails")
        if self._guardrails_missing is not None:
            raise SendRefused(self._guardrails_missing)
        token = token.strip()
        if not token:
            raise SendRefused(self._t("guardrails.injection.token_empty"))
        model = self.cfg.guardrail_model_by_id(config.PROMPT_GUARD_ID)
        # S15: Prompt Guard's own files, not « an injection model is ready ».
        installed = self._guardrails.injection_ready() if model is None else model_installed(model)
        if installed:
            raise SendRefused(self._t("install_extra.already_installed"))
        reason = self._t("guardrails.injection.installing")
        cancel = download_module.StopToken()
        # Review: the job first, so a refusal (not idle) never leaves a token saved.
        previous = self._enter_rag_job("download", reason, cancel)
        try:
            config.write_hf_token(SecretStr(token))
        except OSError as exc:
            with self._lock:
                self._download_cancel = None
            self._set_state("idle", previous)
            raise SendRefused(
                Message(
                    "guardrails.injection.token_not_saved", cause=exc.strerror or type(exc).__name__
                )
            ) from None
        if model is not None:
            self._keep_injection_choice()
        with self._lock:
            self._injection_loading = True
            self._prompt_guard_error = None
        self._emit_bricks()
        threading.Thread(
            target=self._run_prompt_guard_install,
            args=(previous, cancel),
            name="harness-lab-install-prompt-guard",
            daemon=True,
        ).start()
        return reason

    def _run_prompt_guard_install(self, previous: str | None, cancel: CancelToken) -> None:
        failure: str | None = None
        stopped = False
        model = self.cfg.guardrail_model_by_id(config.PROMPT_GUARD_ID)
        # S15: the model that serves is chosen (`_keep_injection_choice`): only fetched then.
        choice = active_models.resolve_injection(self.cfg, self._active_unsaved)
        serve = not choice.chosen or choice.active is None or choice.active.gated
        noun = Message(
            "guardrails.injection.model_noun",
            model=model.name_text if model is not None else "Prompt Guard 2",
        )
        try:
            with scoped(brick="guardrails", component="guardrails.injection", origin="download"):
                self._guardrails.install_injection(
                    self._throttled(
                        "download",
                        lambda d, t: self._download_fr(d, t, noun),
                    ),
                    cancel,
                    model=model,
                    serve=serve,
                )
        except download_module.DownloadError as exc:
            failure, stopped = self._text(exc.reason_text), exc.cancelled
        except Exception as exc:  # noqa: BLE001 - AD-16: a state, never a crash
            failure = f"{type(exc).__name__}: {config.error_text(exc)}"
        with self._lock:
            self._injection_loading = False
            self._download_cancel = None
            self._prompt_guard_error = failure if not stopped else None
        with scoped(brick="guardrails", component="guardrails.injection"):
            if stopped:
                self._journal().emit(
                    "effect_applied",
                    {
                        "effect": "model_download_stopped",
                        "lines": [self._text(Message("session.download.stopped", noun=noun))],
                    },
                )
            elif failure is not None:
                self._error(
                    Message("guardrails.injection.install_failed", cause=failure),
                    failure,
                    Message("guardrails.injection.installing"),
                )
            else:
                self._journal().emit(
                    "effect_applied",
                    {
                        "effect": "model_download",
                        "lines": [self._text(Message("guardrails.injection.install_done"))],
                    },
                )
        self._set_state("idle", previous)
        self._emit_bricks()

    def set_rag_rerank(self, enabled: bool) -> None:
        """Class (a), story 16: the RAG brick's reranking sub-option, effective from the next
        turn; its model loads or leaves on the worker. `KeyError` without a RAG brick."""
        if "rag" not in self._bricks:
            raise KeyError("rag")
        with self._lock:
            if self._rag_rerank == enabled:
                return
            self._rag_rerank = enabled
        self._request_rag_sync()
        self._emit_bricks()
        self._emit_architecture()

    def _sync_reranker(self) -> bool:
        """On the worker, after the embedder: load the reranker through the registry (AD-8)
        when the brick and its sub-option want it and the embedder is loaded; release it
        otherwise. Returns whether something changed."""
        model = self._rerank_model
        static, rerank_static = self._rag_static_reason(), self._rerank_static_reason()
        with self._lock:
            need = (
                "rag" in self._wanted
                and self._rag_rerank
                and self._embedder is not None
                and static is None
                and rerank_static is None
                and model is not None
            )
            reranker, error = self._reranker, self._rerank_load_error
        changed = False
        if not need:
            changed = reranker is not None
            self._release_reranker()
        elif reranker is None and error is None:  # a refusal waits for a new request
            loaded, error = self._load_reranker(model)
            with self._lock:
                # Switched off meanwhile, or another model made active (J5): not kept.
                current = self._rerank_model is not None and self._rerank_model.id == model.id
                still = "rag" in self._wanted and self._rag_rerank and current
                if still:
                    self._reranker, self._rerank_load_error = loaded, error
                fallback = self._rerank_fallback if current else None
                if current:
                    self._rerank_fallback = None
            if not still:
                self._close_reranker(loaded)
            elif loaded is None and fallback is not None and error is not None:
                self._rerank_revert(model, fallback, error)  # J5: the old one comes back
                self._sync_reranker()
            changed = True
        with self._lock:
            changed = changed or self._rerank_loading
            self._rerank_loading = False
        return changed

    def _load_reranker(self, model: RerankerModel) -> tuple[Reranker | None, str | None]:
        """The budget first (a refusal in figures, nothing loaded), then the file's declared
        sha256, then the load."""
        label = Message("session.rerank.label", label=model.label_text)
        cost = self._load_registry.component_cost(
            model.measured_rss_mb, [f.size for f in model.files]
        )
        refusal = self._load_registry.check_component(label, cost, RERANKER)
        if refusal is not None:
            with scoped(brick="rag", component=RAG_RERANKER):
                self._error(
                    refusal,
                    Message("session.load.budget_cause"),
                    Message("session.rerank.refused_effect"),
                )
            return None, Message("session.unavailable", reason=refusal)
        path = reranker_module.model_path(model)
        reranker: Reranker | None = None
        try:
            declared = model.load_file.sha256
            if declared and rag_index.file_sha256(path) != declared.lower():
                raise ValueRefused(
                    "session.rag.sha256", path=config.shown_path(path), section="rag.reranker"
                )
            reranker = self._reranker_factory(model)
        except Exception as exc:  # noqa: BLE001 - AD-16: a state, never a crash
            self._close_reranker(reranker)
            with scoped(brick="rag", component=RAG_RERANKER):
                self._error(
                    Message("session.rerank.load_failed"),
                    exc,
                    Message("session.rerank.unavailable_effect"),
                )
            return None, Message(
                "session.rerank.load_failed_reason",
                kind=type(exc).__name__,
                cause=_shown_cause(exc),
                path=config.shown_path(path),
            )
        self._load_registry.grant(model.label_text, cost, RERANKER)
        return reranker, None

    def _close_reranker(self, reranker: Reranker | None) -> None:
        if reranker is not None:
            try:
                reranker.close()
            except Exception as exc:  # noqa: BLE001 - AD-16
                self._error(
                    Message("session.rerank.close_failed"), exc, Message("session.forgotten")
                )
        self._load_registry.release(RERANKER)

    def _release_reranker(self) -> None:
        with self._lock:
            reranker, self._reranker = self._reranker, None
        if reranker is not None:
            self._close_reranker(reranker)

    def _compressor_label(self, *, to_load: bool = False) -> str:
        """The loaded compressor's own label; before it loads, its factory's (Headroom's);
        else a generic noun, in the case its sentence wants (`to_load`: the object of the
        budget's refusal, « um den Kompressor zu laden » in German; else the subject)."""
        variant = self._compression_variant()
        if variant != "rules":  # J14: the model's name, read now (a swap changes it)
            return self._t(f"compression.variants.labels.{variant}", model=self._model_name or "")
        with self._lock:
            compressor = self._compressor
        if compressor is not None:
            return compressor.label_text
        named = getattr(self._compressor_factory, "label_text", None)
        if named:
            return str(named)
        key = "the_compressor_to_load" if to_load else "the_compressor"
        return self._t(f"session.compression.{key}")

    def _compression_unavailable(self) -> str | None:
        """Story 20: Headroom not installed (or another version), then, once wanted, loading
        and a refused or failed load."""
        if self._headroom_missing() is not None:
            return self._headroom_missing()
        with self._lock:
            wanted = "compression" in self._wanted
            loading, error = self._compression_loading, self._compression_load_error
            loaded = self._compressor is not None
        if not wanted or loaded:
            return None
        if loading:
            named = getattr(self._compressor_factory, "label_text", None)
            if named:
                return Message("session.load.loading", label=named)
            return Message("session.compression.loading")
        return error or Message("session.compression.not_loaded")

    def _request_compression_sync(self) -> None:
        """As the RAG's model (story 15): Headroom follows the brick's `wanted`, loaded or
        released on the worker; « Chargement » from now on, so no turn takes the brick first."""
        if "compression" not in self._bricks:
            return
        with self._lock:
            wanted, loaded = "compression" in self._wanted, self._compressor is not None
            if not wanted:
                self._compression_load_error, self._compression_loading = None, False
        static = self._headroom_missing() or self._content_errors.get("compression")
        if wanted == loaded or (wanted and static is not None):
            return
        if wanted:
            with self._lock:
                self._compression_loading, self._compression_load_error = True, None
        self._executor.submit(self._sync_compression)

    def _sync_compression(self) -> None:
        """On the worker: load through the registry when wanted, release otherwise; then the
        card and the schema again. Switched off while it loaded: closed and released."""
        with self._lock:
            wanted, compressor = "compression" in self._wanted, self._compressor
        static = self._headroom_missing() or self._content_errors.get("compression")
        changed = False
        if not wanted or static is not None:
            changed = compressor is not None
            self._release_compressor()
        elif compressor is None:
            loaded, error = self._load_compressor()
            with self._lock:
                still = "compression" in self._wanted
                if still:
                    self._compressor, self._compression_load_error = loaded, error
            if not still:
                self._close_compressor(loaded)
            changed = True
        with self._lock:
            changed = changed or self._compression_loading
            self._compression_loading = False
        if changed:
            self._emit_bricks()
            self._emit_architecture()

    def _load_compressor(self) -> tuple[Compressor | None, str | None]:
        """The budget first (a refusal in figures, nothing imported), then the import and the
        warm-up call. Once imported, the library stays in memory until HarnessLab stops: a
        later load costs nothing more, its memory being in the RSS measured (AD-8)."""
        variant = self._compression_variant()
        if variant != "rules":  # J14: nothing to import nor to load, the model is the loaded one
            compressor = self._variant_compressor(variant)
            self._load_registry.grant(compressor.label_text, 0, COMPRESSOR)
            return compressor, None
        label = self._compressor_label(to_load=True)
        cost = 0 if self._compressor_imported else self.cfg.compression_cost_bytes
        refusal = self._load_registry.check_component(label, cost, COMPRESSOR) if cost else None
        if refusal is not None:
            with scoped(brick="compression", component="compression.compressor"):
                self._error(
                    refusal,
                    Message("session.load.budget_cause"),
                    Message("session.compression.refused_effect"),
                )
            return None, Message("session.unavailable", reason=refusal)
        try:
            compressor = self._compressor_factory()
        except Exception as exc:  # noqa: BLE001 - AD-16: a state, never a crash
            with scoped(brick="compression", component="compression.compressor"):
                self._error(
                    Message("session.compression.load_failed"),
                    exc,
                    Message("session.compression.unavailable_effect"),
                )
            return None, Message(
                "session.compression.load_failed_reason",
                kind=type(exc).__name__,
                cause=exc,
            )
        self._compressor_imported = True
        self._load_registry.grant(compressor.label_text, cost, COMPRESSOR)
        return compressor, None

    def _close_compressor(self, compressor: Compressor | None) -> None:
        if compressor is not None:
            try:
                compressor.close()
            except Exception as exc:  # noqa: BLE001 - AD-16
                self._error(
                    Message("session.compression.close_failed"), exc, Message("session.forgotten")
                )
        self._load_registry.release(COMPRESSOR)

    def _release_compressor(self) -> None:
        with self._lock:
            compressor, self._compressor = self._compressor, None
        self._close_compressor(compressor)

    def _emit_memory(self) -> None:
        """AD-1: the drawer and the card project the last `memory_changed`."""
        if "global_memory" not in self._bricks:
            return
        error_text = self._memory_unavailable_fr()
        with self._lock:
            entries = [e.model_dump() for e in self._memory] if error_text is None else []
        self._journal().emit(
            "memory_changed",
            {
                "entries": entries,
                "path": str(config.memory_path()),
                "error_text": error_text,
                "max_entries": memory_file.MAX_ENTRIES,
                "max_chars": memory_file.MAX_CHARS,
            },
        )

    # ---------- bricks (AD-12) ----------

    def _label(self, brick_id: str) -> str:
        content = self._content.get(brick_id)
        return content.label_text if content else brick_id

    def _availability(self, brick_id: str) -> tuple[bool, str | None]:
        """The single point computing `available` and its French reason (AD-12)."""
        brick = self._bricks.get(brick_id)
        if brick is None:
            return False, Message("session.availability.unknown_brick", brick=brick_id)
        with self._lock:
            wanted = set(self._wanted)
        for dep in brick.requires:
            if dep not in wanted or not self._availability(dep)[0]:
                return False, Message("session.availability.requires", brick=self._label(dep))
        if (reason := self._capability_reason(brick_id)) is not None:
            return False, reason
        if brick_id in self._content_errors:
            return False, self._content_errors[brick_id]
        if brick_id == "global_memory":
            with self._lock:
                error_text = self._memory_error
            if error_text is not None:
                return False, error_text
        if brick_id == "rag" and (reason := self._rag_unavailable()) is not None:
            return False, reason
        if brick_id == "compression" and (reason := self._compression_unavailable()) is not None:
            return False, reason
        if brick_id == "guardrails" and self._guardrails_missing is not None:
            return False, self._guardrails_missing
        return True, None

    def _capability_reason(self, brick_id: str) -> str | None:
        """AD-6: why the active model cannot offer `brick_id` (a capability it lacks, or a
        window too small for the reasoning), else `None`. Part of `_availability`; lot E
        (E5): the scenario's warning."""
        brick = self._bricks.get(brick_id)
        if brick is None:
            return None
        missing = [c for c in brick.capabilities if not getattr(self._caps, c, None)]
        if "reasoning" in missing:
            return self._no_reasoning_fr()
        if brick_id == "reasoning" and (too_small := reasoning_window_fr(self._window)):
            return too_small  # AD-9, as the cloud `tpm` guard
        if missing and self._cloud is not None:  # AD-6: a capability not declared is absent
            if self._cloud.from_catalog:  # C3 (CA6): the provider's list said nothing of tools
                return Message(
                    "session.availability.cloud_catalog_no_tools",
                    model=self._cloud.model,
                    provider=self._cloud.provider,
                )
            return Message("session.availability.cloud_no_tools", model=self._cloud.id)
        if missing:
            needs = ", ".join(
                self._t(f"session.capabilities.{c}", parser=NO_TOOL_PARSER_FR)
                if c in _CAPABILITIES
                else c
                for c in missing
            )
            return self._t("session.availability.lacks", needs=needs)
        return None

    def _no_reasoning_fr(self) -> str:
        """EXPERIENCE.md's reason, then its cause: no model, the template, or the cloud
        declaration."""
        if self._caps is None:
            return Message("session.availability.no_model")
        if self._cloud is not None and self._cloud.from_catalog:  # C3 (F7): default settings
            return Message(
                "session.availability.cloud_catalog_no_reasoning",
                model=self._cloud.model,
                provider=self._cloud.provider,
            )
        if self._cloud is not None:
            return Message("session.availability.cloud_no_reasoning", model=self._cloud.id)
        return Message("session.availability.no_reasoning")

    def _memory_card(self) -> dict[str, Any]:
        """What the memory card and its drawer say (AD-19): the note without a tool parser
        (H4) and the empty drawer's text."""
        note_text = self._memory_note_fr()
        content = self._memory_content
        if content is None:
            return {"note_text": note_text}
        drawer = content.drawer
        return {
            "note_text": note_text,
            "empty_text": drawer.empty_no_parser_text if note_text else drawer.empty_text,
        }

    def _memory_note_fr(self) -> str | None:
        """H4: without a tool parser, the memory is injected and edited, not written by the
        model."""
        if self._caps is None or self._caps.tool_call_parser:
            return None
        return self._t("session.memory.no_parser")

    def _always_fr(self) -> str | None:
        """AD-6: a cloud model that always reasons shows it on the reasoning card."""
        entry = self._cloud
        if entry is None or not entry.always_reasons:
            return None
        return self._t(
            "session.reasoning.always", model=entry.model, reserve=self._num_lazy(MAX_RESERVE)
        )

    def _reasoning_budget_fr(self) -> str | None:
        """Lot C (N4): the reasoning budget, local mode only (a cloud provider manages its
        own reasoning effort)."""
        caps = self._caps
        if self._cloud is not None or caps is None or not (caps.reasoning_tags and caps.reasoning):
            return None
        budget = self.cfg.reasoning_budget_tokens
        return self._t(
            "session.reasoning.budget",
            budget=self._num_lazy(budget),
            left=self._num_lazy(MAX_RESERVE - budget),
        )

    def _reasoning_on(self, state: TurnState) -> bool:
        """AD-6, AD-9: the model reasons in this turn: brick effective, or a cloud model
        that always reasons. In a sub-agent's context (AD-11), the brick counts only if it
        contributes to it (`contributes_to`): the reasoning brick does not, so the sub-agent
        keeps the 512-token reserve and the room for its document. L2: read on the model the
        state is for (`state.target`)."""
        brick_on = "reasoning" in state.effective
        if state.target.entry is not None:
            caps = cloud_capabilities(state.target.entry)
            brick_on = brick_on and caps.reasoning
        else:
            local = self._loaded_local(state.target)
            caps = local.caps if local is not None else self._caps
        always = caps is not None and caps.reasoning_always
        if self._ratio_key() == "sub":
            brick_on = brick_on and self._contributes("reasoning", "sub")
        return always or brick_on

    def _contributes(self, brick_id: str, context: str) -> bool:
        """AD-11, AD-12: the brick declares it contributes to `context` (`main` or `sub`)."""
        brick = self._bricks.get(brick_id)
        return brick is not None and context in brick.contributes_to

    def _reserve_of(self, state: TurnState) -> int:
        """AD-9: the output reserve of a turn (or of the preview), from its frozen state."""
        return output_reserve(self._reasoning_on(state))

    @staticmethod
    def _resend(entry: CloudModel | None) -> str | None:
        """AD-4, chat mode: the `format` the reasoning goes back in, when `resend` is set."""
        reasoning = entry.reasoning if entry is not None else None
        return reasoning.format if reasoning is not None and reasoning.resend else None

    @staticmethod
    def _resend_tags(entry: CloudModel | None) -> tuple[str, str]:
        """The tags a `think_tags` reasoning goes back in: the entry's."""
        reasoning = entry.reasoning if entry is not None else None
        return tuple(reasoning.tags) if reasoning is not None else THINK_TAGS

    def _effective(self) -> frozenset[str]:
        with self._lock:
            wanted = set(self._wanted)
        return frozenset(b for b in wanted if self._availability(b)[0])

    def _mcp_tool_names(self) -> list[str]:
        """The tools of the enabled servers that are `available` (in documentation complète)."""
        with self._lock:
            ready = {
                s for s in self._mcp_enabled if self._mcp_state.get(s, ("",))[0] == "available"
            }
        return [n for s in self._mcp_servers if s in ready for n in self._mcp_tools(s)]

    def build_turn_state(self) -> TurnState:
        """AD-17: the conversational snapshot (branch history, skills and documentations
        loaded) plus the current configuration. A replay restores the snapshot first."""
        with self._lock:
            history = list(self._history)
            prompt = self._custom_prompt
        effective = self._effective()
        with self._lock:
            enabled = set(self._tools_enabled)
            lazy, loaded = self._mcp_lazy, set(self._loaded_docs)
            skills_enabled, skills_loaded = set(self._skills_enabled), set(self._loaded_skills)
            skills_history = self._skills_history
            hooks_enabled = set(self._hooks_enabled)
            permission_rules = self._permission_rules
        tools = [n for n in self._registry.names if n in enabled] if "tools" in effective else []
        loadable: list[str] = []
        documented: list[str] = []
        if "mcp" in effective:
            mcp = self._mcp_tool_names()
            if lazy and self._cloud is None:
                # D16-a (local mode): `tools` does not depend on the documentations loaded.
                # Every MCP tool stays in `load_tool_doc`'s catalog, and one loaded earlier
                # is read in the history, when the short memory sends it (D16-b).
                loadable = mcp
                if "short_memory" in effective:
                    documented = [n for n in mcp if n in loaded]
                tools += [LOAD_TOOL_DOC] if mcp else []
            elif lazy:  # AD-25, chat mode: loaded ones in `tools`, the others to load
                loadable = [n for n in mcp if n not in loaded]
                tools += [n for n in mcp if n in loaded] + ([LOAD_TOOL_DOC] if loadable else [])
            else:
                tools += mcp
        skills: list[str] = []
        catalog: list[str] = []
        whole: list[str] = []
        # G7: only with the short memory, which carries the loaded body in the history.
        in_history = skills_history and "short_memory" in effective
        if "tools" in effective and TODOS in enabled:  # P1: as `remember`, with a parser
            if self._caps is not None and self._caps.tool_call_parser:
                tools.append(WRITE_TODOS)
        if "skills" in effective:  # AD-25: bodies loaded, the others in the catalog
            enabled_skills = [s for s in self._skill_ids() if s in skills_enabled]
            skills = [s for s in enabled_skills if s in skills_loaded]
            if in_history:  # G7: a body still in the history is read there, never twice
                read = _skills_read(history)
                whole = [s for s in skills if s in read]
                skills = [s for s in skills if s not in read]
            # G7: in the history, the catalog and `tools` stay as they were before the loading.
            catalog = [s for s in enabled_skills if s not in skills]
            tools += [LOAD_SKILL] if catalog else []
        memory: tuple[str, ...] = ()
        if "global_memory" in effective:  # AD-4: frozen for the turn's calls
            with self._lock:  # N1: the conversation's snapshot, else the file's entries
                snapshot, entries = self._memory_snapshot, list(self._memory)
            if snapshot is None:
                memory = tuple(e.text for e in entries)
            else:  # an addition waits for the next conversation; a deletion or an edit
                current = {e.id: e.text for e in entries}  # applies at once
                memory = tuple(text for id_, text in snapshot if current.get(id_) == text)
            if self._caps is not None and self._caps.tool_call_parser:  # H4, AD-25
                tools.append(REMEMBER)
        sub_tools: list[str] = []
        if "subagent" in effective:  # AD-11: `[subagent] tools` among the tools retained
            wanted = self.cfg.subagent_tools  # of the bricks contributing to `sub`
            sub_tools = [
                n
                for n in tools
                if n in wanted
                and (spec := self._registry.get(n)) is not None
                and spec.source != "harness"  # no meta-tool, no nested delegation
                and self._contributes(spec.brick or spec.component.split(".")[0], "sub")
            ]
            tools.append(DELEGATE)
        hooks = [h for h in self._hook_ids() if h in hooks_enabled] if "hooks" in effective else []
        with self._lock:  # story 16: reranked only with its model loaded at the turn's start
            asked = "rag" in effective and self._rag_rerank
            rerank = asked and self._reranker is not None
        skipped = self._rerank_skipped_fr() if asked and not rerank else None
        sent = history if "short_memory" in effective else []
        return TurnState(
            todos_recall=self._todos_recall(sent) if WRITE_TODOS in tools else None,
            history=tuple(history),
            system_prompt=prompt if prompt is not None else self._default_prompt,
            effective=effective,
            tools=tuple(tools),
            loadable=tuple(loadable),
            documented=tuple(documented),
            skills=tuple(skills),
            skill_catalog=tuple(catalog),
            skills_in_history=in_history and "skills" in effective,
            skills_whole=tuple(whole),
            hooks=tuple(hooks),
            permission_rules=permission_rules,
            memory=memory,
            subagent_tools=tuple(sub_tools),
            rag_rerank=rerank,
            rag_rerank_skipped_text=skipped,
            # A model that always reasons gets its reasoning back with the brick off too: a
            # signed block missing before its `tool_use` is a 400 (native providers 3/5).
            resend=self._resend(self._cloud)
            if "reasoning" in effective or (self._caps is not None and self._caps.reasoning_always)
            else None,
            resend_tags=self._resend_tags(self._cloud),
        )

    # ---------- rendering ----------

    @staticmethod
    def _step_messages(
        steps: tuple[dict[str, Any], ...] | list[dict[str, Any]],
        *,
        history: bool,
        group: str,
        chat: bool = False,
        resend: str | None = None,
        wrap: tuple[str, str] | None = None,
        wrap_empty: bool = True,
        cloud_id: str | None = None,
        tags: tuple[str, str] = THINK_TAGS,
        markers: list[str] | tuple[str, ...] = (),
        skills_whole: frozenset[str] = frozenset(),
    ) -> list[dict[str, Any]]:
        """Intermediate messages of a turn: `assistant_turn`/`tool_result` in the turn itself
        (or the step's own `kind`), `history` afterwards, where a step's `stub` replaces its
        content. Each call's name and arguments form one group (AD-4). Calls carry their
        session `id`, replies its `tool_call_id`. Chat mode (AD-4): the reasoning sent back
        only with `resend` (its `format`), an empty `content` omitted, `arguments` as the
        string emitted, a reply without `name`, and a malformed call's error sent as a `user`
        message. `wrap` (lot A, local mode): a past step rendered as it was produced
        (`_as_produced`), as is one before a message of the harness (P3, `role` `user`), which
        makes it past for the template; without `wrap_empty` (`writes_empty_reasoning`), one
        without reasoning keeps the form the calls before that message read, without the
        block, except the answer right before it. A call's `extra` fields (Gemini's thought
        signature, under `extra_content`) go back in chat mode only to the entry they are for:
        `extra_for` equal to `cloud_id`; they never replace `id`, `type` nor `function`. So do a
        step's reasoning blocks (`thinking_blocks`, native providers 3/5), with `thinking_for`;
        `markers` say which of their texts can be attributed (`verbatim`)."""
        memory = (SegmentKind.HISTORY, "short_memory", "short_memory.history")
        asked = max((i for i, step in enumerate(steps) if step["role"] == "user"), default=-1)
        messages: list[dict[str, Any]] = []
        for i, step in enumerate(steps):
            if step["role"] == "user":  # P3: the harness refuses a sub-agent's report
                part = Part(SegmentKind.USER_MESSAGE, step["content"], "subagent", "core.harness")
                messages.append({"role": "user", "content": [part]})
                continue
            if step["role"] == "tool":
                # G7: a skill loaded stays whole in the history, under its own brick, while
                # it is loaded and enabled (`skills_whole`); unticked, its stub stays.
                whole = (
                    history
                    and step.get("kind") == SegmentKind.SKILL_BODY
                    and str(step.get("component", "")).removeprefix("skills.") in skills_whole
                )
                kind, brick, component = (
                    memory
                    if history and not whole
                    else (
                        step.get("kind", SegmentKind.TOOL_RESULT),
                        step.get("brick", "tools"),
                        step["component"],
                    )
                )
                # D16-b (local mode): a documentation loaded in an earlier turn stays whole
                # in the history, where the model reads it (the prefix stays append only);
                # the stub serves chat mode, where the documentation joined `tools`.
                stub = (
                    history and not whole and (chat or step.get("kind") != SegmentKind.TOOL_CATALOG)
                )
                text = step.get("stub", step["content"]) if stub else step["content"]
                # Story 20: in the turn, a compressed reply carries what it was (AD-22).
                was = None if history else step.get("compressed_from")
                content = [Part(kind, text, brick, component, compressed_from=was)]
                if chat and step.get("id") is None:  # a malformed call's error (AD-10)
                    messages.append({"role": "user", "content": content})
                    continue
                reply: dict[str, Any] = {"role": "tool"}
                if step.get("id") is not None:
                    reply["tool_call_id"] = step["id"]
                messages.append(reply | {"content": content})
                continue
            # A call is attributed to the step's brick (AD-25), the model's to it.
            kind, brick, component = (
                memory
                if history
                else (
                    SegmentKind.ASSISTANT_TURN,
                    step.get("brick"),
                    step.get("component", "core.model"),
                )
            )
            before = i < asked and (wrap_empty or i == asked - 1 or bool(step.get("reasoning")))
            if (history or before) and wrap is not None:
                answer = AppSession._as_produced(
                    Part(kind, step["content"], brick, component), step.get("reasoning", ""), wrap
                )
            else:
                answer = AppSession._assistant_message(
                    Part(kind, step["content"], brick, component),
                    step.get("reasoning", ""),
                    chat=chat,
                    resend=resend,
                    omit_empty=chat,
                    tags=tags,
                    blocks=step.get("thinking_blocks")
                    if step.get("thinking_for") == cloud_id
                    else None,
                    markers=markers,
                )
            if step["tool_calls"]:
                answer["tool_calls"] = []
                for j, call in enumerate(step["tool_calls"]):
                    in_call = (brick, component, f"{group}.{i}.{j}")
                    if chat:  # the string emitted, or serialized once by the session
                        arguments: Any = Part(kind, call["arguments_json"], *in_call)
                    else:
                        # ponytail: only string values are wrapped; a number or an object
                        # stays plain (template), since a template may `tojson` them.
                        arguments = {
                            arg: Part(kind, value, *in_call) if isinstance(value, str) else value
                            for arg, value in call["arguments"].items()
                        }
                    name = Part(kind, call["name"], *in_call)
                    function = {"name": name, "arguments": arguments}
                    sent = {"id": call.get("id"), "type": "function", "function": function}
                    if chat and call.get("extra") and call.get("extra_for") == cloud_id:
                        sent |= {k: v for k, v in call["extra"].items() if k not in sent}
                    answer["tool_calls"].append(sent)
            messages.append(answer)
        return messages

    @staticmethod
    def _assistant_message(
        content: Part,
        reasoning: str,
        *,
        chat: bool,
        resend: str | None,
        omit_empty: bool,
        tags: tuple[str, str] = THINK_TAGS,
        blocks: list[dict[str, Any]] | tuple[dict[str, Any], ...] | None = None,
        markers: list[str] | tuple[str, ...] = (),
    ) -> dict[str, Any]:
        """An assistant message with its reasoning, attributed like its text (AD-4): locally
        the `reasoning_content` variable, the template deciding whether it keeps it; in chat
        mode, only with `resend`, in the form of the entry's `format`. `thinking_blocks`
        (native providers 3/5): the provider's own `blocks`, given only when they are for the
        active entry, verbatim; a block's text is attributed like the reasoning when step 2
        leaves it whole (`verbatim`), else to `template`, and its signature to `template`.
        `reasoning_items` (native providers 4/5): OpenAI's `reasoning` items, likewise."""
        answer: dict[str, Any] = {"role": "assistant"}
        text = [content] if content.text or not omit_empty else []
        thought = content._replace(text=reasoning) if reasoning else None
        if thought is not None and chat and resend == "content_blocks":
            blocks = [{"type": "thinking", "thinking": [{"type": "text", "text": thought}]}]
            # No empty `text` block: a past answer of reasoning only keeps its thinking alone.
            answer["content"] = blocks + [
                {"type": "text", "text": part} for part in text if part.text
            ]
        elif thought is not None and chat and resend == "think_tags":
            # As received: the closing tag right before the text, no separator added.
            tagged = thought._replace(text=f"{tags[0]}{reasoning}{tags[1]}")
            answer["content"] = [Joined((tagged, *(p for p in text if p.text)), sep="")]
        elif text:
            answer["content"] = text
        if thought is not None and not chat:
            answer["reasoning_content"] = thought
        elif thought is not None and chat and resend == "field":
            answer["reasoning"] = thought
        if chat and resend == "thinking_blocks" and blocks:
            answer["thinking_blocks"] = [
                block | {"thinking": verbatim(content._replace(text=block["thinking"]), markers)}
                if block.get("type") == "thinking" and block.get("thinking")
                else dict(block)
                for block in blocks
            ]
        elif chat and resend == "reasoning_items" and blocks:
            # Native providers 4/5: OpenAI's `reasoning` items, their summary texts
            # attributed like the reasoning when the form allows it (`verbatim`).
            answer["reasoning_items"] = [
                AppSession._reasoning_item(item, content, markers) for item in blocks
            ]
        return answer

    @staticmethod
    def _reasoning_item(
        item: dict[str, Any], content: Part, markers: list[str] | tuple[str, ...]
    ) -> dict[str, Any]:
        """A `reasoning` item sent back verbatim (native providers 4/5): each text of its
        `summary` (OpenAI's `summary_text`) and of its `content` (Mistral's reasoning in
        clear, `reasoning_text`) attributed like the reasoning when step 2 leaves it whole,
        else to `template`; everything else (`id`, `encrypted_content`) to `template`."""
        sent = dict(item)
        for key in ("summary", "content"):
            parts = item.get(key)
            if isinstance(parts, list):
                sent[key] = [
                    part | {"text": verbatim(content._replace(text=part["text"]), markers)}
                    if isinstance(part, dict) and isinstance(part.get("text"), str) and part["text"]
                    else part
                    for part in parts
                ]
        return sent

    @staticmethod
    def _as_produced(content: Part, reasoning: str, wrap: tuple[str, str]) -> dict[str, Any]:
        """Lot A (AD-4, append only over the conversation): a past assistant message, locally,
        as the model produced it, since its tokens are in the engine's cache. The template
        omits the reasoning block of a past message; the harness writes it itself, with the
        template's own texts (`reasoning_wrap`, `template` parts, its literals), the
        reasoning (empty or not) and the text attributed like the text, and an empty
        `reasoning_content` so that the template keeps the content as it is. As any
        content, its outer blanks go (the template trims it)."""
        texts = [wrap[0], reasoning.strip(), wrap[1], content.text.strip()]
        for ends in (range(4), range(3, -1, -1)):  # from the start, then from the end
            for i in ends:
                texts[i] = texts[i].lstrip() if ends.step > 0 else texts[i].rstrip()
                if texts[i]:
                    break
        template = SegmentKind.TEMPLATE
        parts = (
            Part(template, texts[0]),
            content._replace(text=reasoning),
            Part(template, texts[2]),
            content,
        )
        return {"role": "assistant", "content": [Joined(parts, sep="")], "reasoning_content": ""}

    def _system_parts(self, state: TurnState) -> list[Part | Joined]:
        """AD-4: the system prompt, then the global memory (its intro and one line per
        entry), then the skills catalog (its intro and one line per skill), then the bodies
        of the skills loaded (AD-25)."""
        parts: list[Part | Joined] = []
        if "system_prompt" in state.effective:
            parts.append(
                Part(
                    SegmentKind.SYSTEM_PROMPT,
                    state.system_prompt,
                    "system_prompt",
                    "system_prompt.prompt",
                )
            )
        if state.memory and self._memory_content is not None:
            memory = (SegmentKind.GLOBAL_MEMORY, "global_memory", MEMORY)
            intro = Part(memory[0], self._memory_content.intro, *memory[1:])
            lines = [Part(memory[0], f"- {text}", *memory[1:]) for text in state.memory]
            parts.append(Joined((intro, *lines), sep="\n"))
        content = self._skills_content
        if content is None:  # invalid content: the skills brick is unavailable anyway
            return parts
        if state.skill_catalog:
            intro = Part(SegmentKind.SKILL_CATALOG, content.catalog_intro, "skills", "core.harness")
            lines = [
                Part(
                    SegmentKind.SKILL_CATALOG,
                    f"- {s} : {content.skills[s].description}",
                    "skills",
                    f"skills.{s}",
                )
                for s in state.skill_catalog
            ]
            parts.append(Joined((intro, *lines), sep="\n"))
        for s in state.skills:  # each body named by a header line, so they stay apart
            # (G7: those read in the history are not in `skills`)
            text = content.skills[s]
            header = self._t("session.skills.body_header", label=text.label_text, skill=s)
            body = f"{header}\n{text.body}"
            parts.append(Part(SegmentKind.SKILL_BODY, body, "skills", f"skills.{s}"))
        return parts

    def _messages(
        self,
        state: TurnState,
        message: str,
        steps: list[dict[str, Any]] | None = None,
        *,
        chat: bool = False,
    ) -> list[dict[str, Any]]:
        """AD-4 slots: system message, history, the turn's user message, then the turn's steps.

        Every brick off gives the bare LLM's single user message, byte for byte.
        """
        messages: list[dict[str, Any]] = []
        resend = state.resend if chat else None
        entry = self._target_entry(state.target)
        cloud_id = entry.id if chat and entry is not None else None
        tags = state.resend_tags
        markers = self.cfg.cloud_markers if chat else ()
        wrap = None
        if not chat and self._caps is not None and self._caps.chat_template:
            wrap = reasoning_wrap(self._caps.chat_template)  # lot A: None for most templates
        if system := self._system_parts(state):
            messages.append({"role": "system", "content": system})
        if "short_memory" in state.effective:
            for ex in state.history:
                memory = ("short_memory", "short_memory.history")
                label = None
                if ex.summary:  # V1.4 story 4: the compaction's summary, labelled as such
                    memory = ("short_memory", compaction.COMPONENT)
                    label = self._t("session.compaction.label")
                user = [Part(SegmentKind.HISTORY, ex.user, *memory, label=label)]
                user[:0] = [Part(SegmentKind.HISTORY, a.text, *memory) for a in ex.attachments]
                if ex.injection:  # H3's text stays before its message
                    user.insert(0, Part(SegmentKind.HISTORY, ex.injection, *memory))
                messages.append({"role": "user", "content": user})
                messages += self._step_messages(
                    ex.steps,
                    history=True,
                    skills_whole=frozenset(state.skills_whole),
                    group=ex.turn_id,
                    chat=chat,
                    resend=resend,
                    wrap=wrap,
                    cloud_id=cloud_id,
                    tags=tags,
                    markers=markers,
                )
                if chat and not ex.text and not (resend and ex.reasoning):
                    # Story 7 of the deferred leftovers (E049): an answer of reasoning only,
                    # its reasoning not sent back, would be an assistant message with neither
                    # content nor calls, which Mistral refuses (400, measured): it is left
                    # out, the user's message kept (two user messages in a row are accepted).
                    continue
                text = Part(SegmentKind.HISTORY, ex.text, *memory, label=label)
                messages.append(
                    self._as_produced(text, ex.reasoning, wrap)
                    if wrap is not None
                    else self._assistant_message(
                        text,
                        ex.reasoning,
                        chat=chat,
                        resend=resend,
                        omit_empty=False,  # a past answer keeps its `content`, even empty
                        tags=tags,
                        blocks=ex.thinking if ex.thinking_for == cloud_id else None,
                        markers=markers,
                    )
                )
        # Story 15 (AD-4): the RAG's intro and excerpts, each its own part, before the message.
        # Story 20: an excerpt the compressor replaced carries what it was.
        was = state.rag_compressed + (None,) * (len(state.rag_excerpts) - len(state.rag_compressed))
        rag = [
            Part(SegmentKind.RAG_EXCERPT, t, "rag", "rag.retriever", compressed_from=w)
            for t, w in zip(state.rag_excerpts, was, strict=True)
        ]
        joined = [  # S34 (AD-27): between the RAG's excerpts and the message
            Part(SegmentKind.MCP_RESOURCE, text, "mcp", f"mcp.{server}")
            for server, text in state.attachments
        ]
        user = [*rag, *joined, Part(SegmentKind.USER_MESSAGE, message)]
        if state.injection:  # AD-13: added before the message, never rewriting it
            user.insert(0, Part(SegmentKind.HOOK_INJECTION, state.injection, "hooks", "hooks.h3"))
        if state.todos_recall:  # P2: in this message, never one of its own: a strict template
            label = self._t("todos.recall_label")  # refuses two `user` messages in a row; and
            owner = ("tools", "core.harness")  # the turn's own `write_todos` come after it
            user.insert(0, Part(SegmentKind.HISTORY, state.todos_recall, *owner, label=label))
        messages.append({"role": "user", "content": user})
        messages += self._step_messages(
            steps or [],
            history=False,
            group="turn",
            chat=chat,
            resend=resend,
            cloud_id=cloud_id,
            tags=tags,
            markers=markers,
        )
        return messages

    def _tool_definitions(
        self, state: Any, registry: ToolRegistry | None = None
    ) -> list[dict[str, Any]] | None:
        """AD-4: the `tools` variable, one `tool_catalog` group per tool; `None` when off.
        `state`: what has `tools` and `loadable` (a `TurnState`). Lot 4 of 2026-10-04
        (AD-27): `registry`, the MCP workshop's own, never the brick's."""
        registry = registry or self._registry
        if not state.tools:
            return None

        def wrap(value: Any, name: str, spec: ToolSpec, key: str | None = None) -> Any:
            if isinstance(value, dict):
                return {k: wrap(v, name, spec, k) for k, v in value.items()}
            if isinstance(value, list):
                return [wrap(v, name, spec) for v in value]
            if isinstance(value, str) and key in ("name", "description"):
                brick = spec.brick or spec.component.split(".")[0]  # `tools` or `mcp` (AD-4)
                return Part(SegmentKind.TOOL_CATALOG, value, brick, spec.component, name)
            return value

        definitions = []
        for name in state.tools:
            spec = registry.get(name)
            if spec is None:  # a server closed since the turn started: nothing to describe
                continue
            definition = wrap(registry.definition(name), name, spec)
            if name == LOAD_TOOL_DOC:
                definition["function"]["description"] = self._doc_catalog(
                    spec, state.loadable, registry
                )
            definitions.append(definition)
        return definitions or None

    def _doc_catalog(
        self, spec: ToolSpec, loadable: tuple[str, ...], registry: ToolRegistry | None = None
    ) -> Joined:
        """AD-25: `load_tool_doc`'s description, its intro then one line per loadable tool,
        each line a `tool_catalog` segment of its own server's component. `registry`: the
        MCP workshop's (AD-27), else the brick's."""
        lines = []
        for name in loadable:
            tool = (registry or self._registry).get(name)
            if tool is None:
                continue
            text = mcp_lab.catalog_line(name, tool.description, DOC_LINE_MAX)
            lines.append(Part(SegmentKind.TOOL_CATALOG, text, "mcp", tool.component, name))
        intro = Part(
            SegmentKind.TOOL_CATALOG, spec.description or "", "mcp", spec.component, LOAD_TOOL_DOC
        )
        return Joined((intro, *lines), sep="\n")

    def _sub_contributions(self, sub: _SubContext) -> dict[str, list[dict[str, Any]]]:
        """AD-11, AD-12: what each brick declaring `sub` (`contributes_to`) puts at the head
        of a sub-agent's messages. `subagent`: its prompt, then the task. A brick absent from
        here adds no message (`tools`: its tools reach the sub-agent through `sub.tools`)."""
        own = ("subagent", "subagent.agent")
        return {
            "subagent": [
                {"role": "system", "content": [Part(SegmentKind.SYSTEM_PROMPT, sub.prompt, *own)]},
                {"role": "user", "content": [Part(SegmentKind.USER_MESSAGE, sub.task, *own)]},
            ],
        }

    def _sub_messages(
        self,
        sub: _SubContext,
        steps: list[dict[str, Any]],
        effective: frozenset[str] | set[str],
        *,
        chat: bool = False,
        resend: str | None = None,
        tags: tuple[str, str] = THINK_TAGS,
    ) -> list[dict[str, Any]]:
        """AD-11: the sub-agent's context, then its own steps; nothing of the main context
        (history, main prompt, skills, H3). Story 2 of the deferred leftovers (E067): its
        head is derived from the effective bricks that declare `sub`, in the registry's
        order, each with its contribution (`_sub_contributions`)."""
        contributions = self._sub_contributions(sub)
        head = [
            message
            for brick in self._bricks.values()
            if brick.id in effective and self._contributes(brick.id, "sub")
            for message in contributions.get(brick.id, ())
        ]
        entry, local = self._target_entry(sub.target), self._loaded_local(sub.target)
        caps, wrap, wrap_empty = local.caps if local is not None else self._caps, None, True
        if not chat and caps is not None and caps.chat_template:
            wrap = reasoning_wrap(caps.chat_template)
            wrap_empty = writes_empty_reasoning(caps.chat_template)
        return [
            *head,
            *self._step_messages(
                steps,
                history=False,
                group="sub",
                chat=chat,
                resend=resend if chat else None,
                wrap=wrap,
                wrap_empty=wrap_empty,
                cloud_id=entry.id if chat and entry is not None else None,
                tags=tags,
                markers=self.cfg.cloud_markers if chat else (),
            ),
        ]

    def _render(
        self,
        state: TurnState,
        message: str,
        call_id: str | None,
        steps: list[dict[str, Any]] | None = None,
        sub: _SubContext | None = None,
        read_before: list[Segment] | None = None,
        target: ModelTarget = ACTIVE,
    ) -> tuple[RenderedContext | RenderedChat, dict[str, Any]]:
        """`sub`: a sub-agent's call (AD-11), rendered the same way from its own messages and
        tools (`_tool_definitions` reads only `tools` and `loadable`). `read_before` (story
        32): the segments of the previous call of the same context in the turn, whose common
        prefix is « déjà lu ». `target` (L2): the model the context is for, the active one by
        default (a sub-agent's: its own `sub.target`); a cloud one needs no model loaded, a
        local one (L3) is the sub-agent's own."""
        state = self._targeted(state, target)
        local = self._loaded_local(target)
        if target.kind != "active" and local is None:
            if target.entry is None:
                raise self._no_target(target)
            if self._cloud_content is None:
                self._cloud_content = self._localized(load_cloud_content)
            if self._labels is None:
                self._labels = self._load_labels()
        if self._target_entry(target) is not None:
            return self._render_chat(state, message, call_id, steps, sub, read_before)
        engine = local.engine if local is not None else self._engine
        caps = local.caps if local is not None else self._caps
        assert engine is not None and caps is not None and self._labels is not None
        window, window_source = self._target_window(target)
        meta = engine.metadata()
        template_vars: dict[str, Any] = {}
        if caps.reasoning_variable:  # AD-6: the brick sets the template's variable
            template_vars[caps.reasoning_variable] = self._reasoning_on(state)
        rendered = render_context(
            engine,
            caps.chat_template or "",
            self._sub_messages(sub, steps or [], state.effective)
            if sub
            else self._messages(state, message, steps),
            call_id=call_id,
            special_tokens=meta.special_tokens,
            tools=self._tool_definitions(
                replace(state, tools=sub.tools, loadable=()) if sub else state
            ),
            bos_token=meta.bos_token,
            eos_token=meta.eos_token,
            add_generation_prompt=True,
            **template_vars,
            lang=self._language,
        )
        rendered.seen = seen_prefix(read_before, rendered.segments)
        payload = gauge(
            rendered.segments,
            window=window,
            reserve=self._reserve_of(state),
            near_limit_ratio=self.cfg.near_limit_ratio,
            clear_ratio=self.cfg.clear_ratio,  # P6: the first tier
            labels=self._labels,
            window_source=window_source,
            categories=self._categories(),
            seen=rendered.seen,
        )
        return rendered, payload

    def _render_chat(
        self,
        state: TurnState,
        message: str,
        call_id: str | None,
        steps: list[dict[str, Any]] | None,
        sub: _SubContext | None = None,
        read_before: list[Segment] | None = None,
    ) -> tuple[RenderedChat, dict[str, Any]]:
        """AD-4, chat mode: `context` writes the body; before the call, the total is the
        estimates × `ratio` (the main one, or the sub-agents'), and only their raw sum can
        block the call. The model is `state.target`'s (L2)."""
        entry, content = self._target_entry(state.target), self._cloud_content
        assert entry is not None and content is not None
        reserve = self._reserve_of(state)
        messages = (
            self._sub_messages(
                sub,
                steps or [],
                state.effective,
                chat=True,
                resend=state.resend,
                tags=state.resend_tags,
            )
            if sub
            else self._messages(state, message, steps, chat=True)
        )
        rendered = render_chat_body(
            messages,
            self._tool_definitions(replace(state, tools=sub.tools, loadable=()) if sub else state),
            call_id=call_id,
            fields=chat_fields(entry, reserve, reasoning=self._reasoning_on(state)),
            markers=self.cfg.cloud_markers,
            estimate=lambda text: config.estimate_tokens(text, self.cfg.chars_per_token),
            provider_label_text=content.provider_segment_text,
            lang=self._language,
            api=entry.api,
            cache_ttl=self._claude_cache_ttl(entry),
        )
        rendered.seen = seen_prefix(read_before, rendered.segments)
        payload = self._chat_gauge(
            rendered,
            round(rendered.raw_total * self._ratio_of(entry)),
            "estimate",
            reserve,
            state.target,
        )
        if not payload["overflow"] and payload["used"] > payload["usable"]:
            payload["uncertain_text"] = content.uncertain_text
        return rendered, payload

    @staticmethod
    def _ratio_key() -> str:
        """AD-4: `main`, or `sub` for any sub-agent context (they share one ratio)."""
        return "sub" if (current().context_id or "").startswith("sub") else "main"

    def _categories(self) -> dict[str, str]:
        """Story 33: brick id → category, for the gauge's disciplines (AD-9)."""
        return {brick.id: brick.category for brick in self._bricks.values()}

    def _chat_gauge(
        self,
        rendered: RenderedChat,
        total: int,
        source: str,
        reserve: int,
        target: ModelTarget = ACTIVE,
    ) -> dict[str, Any]:
        """The gauge fields of a chat call for `total`: before the call (`estimate`) or once
        `usage` came back (`api`); one function for both (AD-9)."""
        assert self._labels is not None
        window, window_source = self._target_window(target)
        payload = gauge(
            with_total(rendered, total),
            window=window,
            reserve=reserve,
            near_limit_ratio=self.cfg.near_limit_ratio,
            clear_ratio=self.cfg.clear_ratio,  # P6: the first tier
            labels=self._labels,
            window_source=window_source,
            raw_used=rendered.raw_total,
            categories=self._categories(),
            seen=rendered.seen,  # story 32: the same « déjà lu » before and after the call
        )
        return payload | {"body": rendered.body, "usage_source": source}

    def _emit_preview(self) -> None:
        """AD-9: the next-turn gauge, rendered without any message. Runs on the worker."""
        if self._engine is None:
            return  # no model: nothing to preview
        try:
            payload = self._preview_payload()
        except Exception as exc:  # noqa: BLE001 - AD-16
            self._error(
                Message("session.preview.error.message"),
                exc,
                Message("session.preview.error.effect"),
            )
            return
        self._journal().emit("context_preview", payload)
        self._emit_compaction_state()  # V1.4 story 4: « Compacter ▾ » follows the history

    def _preview_payload(self) -> dict[str, Any]:
        """The next-turn gauge's payload (`_emit_preview`), on the worker."""
        state = self.build_turn_state()
        state = replace(state, injection=self._preview_injection(state))
        if "rag" in state.effective:  # AD-9: the excerpts at their declared maximum
            with self._lock:
                longest = list(self._rag_longest)
            state = replace(
                state,
                rag_excerpts=self._rag_texts(
                    [(i, c.title_text, c.text) for i, c in enumerate(longest, start=1)]
                ),
            )
        _, payload = self._render(state, "", None)
        return payload

    def _refresh_preview(self) -> None:
        """Class (a) settings: a change of configuration abandons the prefill (E122-b: what
        it reads is no longer the next turn's context) and renders the preview again."""
        self._abandon_prefill()
        self._executor.submit(self._emit_preview)

    # ---------- E122: the first turn's context prefilled at a scenario's launch ----------

    def _abandon_prefill(self) -> None:
        """Stop the prefill running or waiting (a setting changed, another scenario). Never
        under `_lock`."""
        with self._lock:
            token, self._prefill_cancel, self._prefill_pending = self._prefill_cancel, None, None
        if token is not None:
            token.cancel()

    def _maybe_prefill(self) -> None:
        """E122-c: the prefill a scenario asked for starts once no MCP server it enabled is
        still `not_contacted` (its `tools` would be incomplete): from the launch, or from
        `_mcp_apply` on the worker. Never under `_lock`."""
        with self._lock:
            scenario_id = self._prefill_pending
            if scenario_id is None:
                return
            if "mcp" in self._wanted and any(
                self._mcp_state.get(s, ("",))[0] == "not_contacted" for s in self._mcp_enabled
            ):
                return
            self._prefill_pending = None
            token = self._prefill_cancel = _PrefillToken(self)
        self._executor.submit(self._run_prefill, scenario_id, token)

    def _release_prefill(self, token: _PrefillToken) -> None:
        with self._lock:
            if self._prefill_cancel is token:
                self._prefill_cancel = None

    def _run_prefill(self, scenario_id: str, token: _PrefillToken) -> None:
        """E122, on the worker: evaluate into the engine's cache the part of the first
        turn's context that does not depend on the message (system message, tools,
        memory), rendered as the turn will render it and cut before the message
        (`_prefix_ids`); `context_prefill_started` then `context_prefill_ended` in the
        journal. Local mode and in-process engine only; the gauge, the context sent and the
        turn's `_cache_cause` do not change; `_main_cache`, when it held a previous
        conversation, follows the engine's cache once the prefill ends (the first call
        extends it: no false `reset`), and stays `None` when it was (E122-a). Nothing is
        emitted when there is nothing to evaluate (empty prefix, overflow) or when the
        preparation fails (the preview reports a render failure); no exception leaves
        (status `error`)."""
        engine = self._engine
        prefill = getattr(engine, "prefill", None)
        with self._lock:
            live = (
                self._prefill_cancel is token
                and self._active_scenario == scenario_id
                and self.state == "idle"
                and not self._history  # a conversation started meanwhile: its cache is live
                and self._cloud is None
                and self._active is not None
                and self._active.kind == "file"
            )
        if not live or engine is None or prefill is None or _engine_cached_ids(engine) is None:
            self._release_prefill(token)
            return
        try:
            state = self.build_turn_state()
            state = replace(state, injection=self._preview_injection(state))
            rendered, payload = self._render(state, _PREFILL_MESSAGE, None)
            ids = self._prefix_ids(rendered) if isinstance(rendered, RenderedContext) else []
        except Exception:  # noqa: BLE001 - AD-16: the preview says it; nothing to pair here
            self._release_prefill(token)
            return
        if not ids or payload["overflow"]:  # nothing to evaluate, or ids the turn never sends
            self._release_prefill(token)
            return
        journal = self._journal()
        started = time.monotonic()
        asked = len(ids)
        journal.emit(
            "context_prefill_started",
            {
                "tokens": asked,
                "phase_label": self._t("session.prefill.phase", tokens=self._n(asked)),
                "message_text": self._t("session.prefill.started", tokens=self._n(asked)),
            },
        )
        evaluated = 0
        status, cause = "error", ""
        try:
            evaluated = prefill(ids, token) or 0
            cached = _engine_cached_ids(engine) or []
            status = "completed" if cached[:asked] == ids else "abandoned"
        except Exception as exc:  # noqa: BLE001 - AD-16: the first turn reads it itself
            cause = str(exc) or type(exc).__name__
            evaluated = common_prefix_len(_engine_cached_ids(engine) or [], ids)  # what sits
        finally:
            self._release_prefill(token)
        if self._main_cache is not None:  # a previous conversation's ids: the engine's now
            self._main_cache = _engine_cached_ids(engine)
        duration = _ms(time.monotonic() - started)
        kw: dict[str, Any] = {"evaluated": self._n(evaluated), "tokens": self._n(asked)}
        if status == "completed":
            kw["seconds"] = self._decimal(f"{duration / 1000:.1f}")
        if status == "error":
            kw["cause"] = cause
        journal.emit(
            "context_prefill_ended",
            {
                "status": status,
                "tokens": asked,
                "evaluated_tokens": evaluated,
                "duration_ms": duration,
                "message_text": self._t(f"session.prefill.{status}", **kw),
            },
        )

    def _prefix_ids(self, rendered: RenderedContext) -> list[int]:
        """E122: the ids of the rendering whose bytes end before the first byte of the last
        `user_message` segment, minus the last one (a token could straddle the boundary):
        what the first turn's ids start with as long as the configuration holds."""
        assert self._engine is not None
        segments = rendered.segments
        last = max(
            (i for i, s in enumerate(segments) if s.kind == SegmentKind.USER_MESSAGE),
            default=None,
        )
        if last is None:
            return []
        boundary = sum(len(s.text.encode("utf-8")) for s in segments[:last])
        end = kept = 0
        for piece in self._engine.token_pieces(rendered.ids):
            end += len(piece)
            if end > boundary:
                break
            kept += 1
        return list(rendered.ids[: max(kept - 1, 0)])

    def _rag_texts(self, excerpts: list[tuple[int, str, str]]) -> tuple[str, ...]:
        """The intro, then each `(position, title_text, text)` in `excerpt_format_text`."""
        content = self._rag_content
        if content is None or not excerpts:
            return ()
        return (content.intro_text, *(content.excerpt(*excerpt) for excerpt in excerpts))

    def _preview_injection(self, state: TurnState) -> str:
        """What the active `on_user_message` hooks would add, for the gauge only: no
        decision emitted, a failing hook left out."""
        texts = []
        for hook in self._hooks:
            if hook.id not in state.hooks or "on_user_message" not in hook.points:
                continue
            try:
                result = hook.fn(
                    HookContext(
                        "on_user_message",
                        "",
                        content=self._hooks_content,
                        language=self._language,
                    )
                )
            except Exception:  # noqa: BLE001, S112 - the turn traces it, not the preview
                continue
            if result is not None and result.decision == "modify" and result.injection:
                texts.append(result.injection)
        return texts[-1] if texts else ""  # as in a turn: the last hook that modified

    # ---------- intentions ----------

    def send(self, message: str, attachments: Sequence[AttachmentRef] = ()) -> str:
        """Intention class (b): refused outside `idle`, with the reason. S34: `attachments`,
        the MCP resources joined to it, read by the turn; `KeyError` for an unknown server."""
        for item in attachments:
            self._mcp_known(item.server)
        return self._start_asked(message, tuple(attachments))

    def replay(self) -> str:
        """Intention class (b), story 9b: the last turn's message again, from the
        conversational state that preceded that turn (AD-17), with the current configuration.
        S34: the resources joined to it are the same, not read again once they were."""
        return self._start_asked(None)

    def _start_asked(self, message: str | None, attachments: tuple[AttachmentRef, ...] = ()) -> str:
        """`_start`, a resource's refusal written in the security journal once `_lock` is
        free (S34)."""
        try:
            return self._start(message, attachments=attachments)
        except PrimitiveRefused as refused:
            self._journal_refusal(refused)
            raise

    def _start(
        self,
        message: str | None,
        chained: bool = False,
        *,
        by_run: bool = False,
        attachments: tuple[AttachmentRef | Attachment, ...] = (),
    ) -> str:
        """Starts a turn: `message`, or the replay of the last turn when `None`. V1.4 story 4:
        `chained`, the refused message sent again after a strategy, from the `turn` state
        that strategy holds (its MCP connections were waited for by `compact`). V1.5 story
        4: `by_run`, an agent case's prompt, from the `agent_eval` state (never the API's).
        S34: `attachments`, the resources to join, checked before anything changes; a replay
        takes its turn's."""
        replay_of = None
        if not chained:
            self._wait_mcp_connections()  # #5: the tools this turn freezes include theirs
        effective = self._effective()  # S34: takes `_lock`, not reentrant
        with self._memory_lock, self._lock:  # never while a drawer write or a reset runs
            held = chained and self.state == "turn"
            if by_run:  # and « Arrêter » not asked meanwhile (the run's step 1 raced it)
                ready = self._run_ready() and not self._eval_run.stop_requested  # type: ignore[union-attr]
            else:
                ready = held or (self.state == "idle" and not self.reason_text)
            if self._engine is None or not ready:
                raise SendRefused(self._refusal_reason())
            last = self._last if message is None else None
            if message is None and last is None:
                raise SendRefused(Message("session.refused.nothing_to_replay"))
            joined = self._checked_attachments(effective, last.attachments if last else attachments)
            self._overflowed, self._overflow_plans = None, {}  # V1.4 story 4
            if last is not None:
                replay_of, message = last.turn_id, last.message
                self._history[:] = last.history
                self._loaded_skills, self._loaded_docs = set(last.skills), set(last.docs)
                self._memory_snapshot = last.memory  # N1: the memory of its conversation
                self._todos = list(last.todos)  # P1
                self._cache_cause = self._cache_cause or "replay"
            self._turns += 1
            turn_id = f"t{self._turns}"
            cancel = self._cancel = CancelToken()
            # Switched under the lock, so a second `send` racing this one is refused.
            self.state, self.reason_text = "turn", self._turn_reason()
            self._last = LastTurn(
                turn_id,
                message,
                tuple(self._history),
                frozenset(self._loaded_skills),
                frozenset(self._loaded_docs),
                self._memory_snapshot,
                joined,
                tuple(self._todos),
            )
        self._emit_state()
        self._abandon_prefill()  # E122: none runs nor starts over a conversation's cache
        # N1: the conversation's memory, taken at its first turn with the brick effective
        # (no write can run meanwhile: the state is `turn`).
        if "global_memory" in effective:
            with self._lock:
                if self._memory_snapshot is None:
                    self._memory_snapshot = tuple((e.id, e.text) for e in self._memory)
                self._last = self._last._replace(memory=self._memory_snapshot)
        # Frozen now: a later toggle waits for the next turn.
        state = self.build_turn_state()
        had_pending = bool(self._pending_ids())
        mcp_tools = frozenset(self._mcp_tool_names())
        with self._lock:
            self._sent = (
                frozenset(self._wanted),
                self._custom_prompt or self._default_prompt,
                frozenset(self._tools_enabled),
                mcp_tools,
                self._mcp_lazy,
                frozenset(self._skills_enabled),
                frozenset(self._hooks_enabled),
            )
            # Story 16, apart from `_sent`: what this turn really runs; enabled while its
            # model still loads, it stays « Prend effet au prochain tour ».
            self._sent_rerank = state.rag_rerank or (self._rag_rerank and not self._rerank_loading)
            self._sent_skills_history = self._skills_history  # G7
        if had_pending:  # « Prend effet au prochain tour » is over for what this turn reads
            self._emit_bricks()
        if replay_of is not None:  # S34: the replay took its history back
            self._emit_attached()
        if replay_of is not None:  # the schema shows the skills loaded in the replayed branch
            self._emit_architecture()
        self._executor.submit(self._run_turn, turn_id, message, cancel, state, replay_of, joined)
        return turn_id

    def set_brick(self, brick_id: str, wanted: bool) -> None:
        """Class (a): accepted at any time, effective from the next turn. `KeyError` if unknown."""
        if brick_id not in self._bricks:
            raise KeyError(brick_id)
        with self._lock:
            if (brick_id in self._wanted) == wanted:
                return
            if wanted:
                self._wanted.add(brick_id)
            else:
                self._wanted.discard(brick_id)
            servers = sorted(self._mcp_enabled) if brick_id == "mcp" else []
        for server_id in servers:  # AD-15: servers are contacted only once the brick is wanted
            if wanted:
                self._mcp_connect(server_id)
            else:
                self._mcp_disconnect(server_id)
        if brick_id == "rag":  # story 15: its embedding model loads or leaves on the worker
            self._request_rag_sync()
        if brick_id == "compression":  # story 20: Headroom loads or leaves on the worker
            self._request_compression_sync()
        if brick_id == "guardrails" and not wanted:  # story 5: RAM budget, freed at once
            self._executor.submit(self._guardrails.unload_idle)
        elif brick_id == "guardrails":  # S15: back on with a mode kept: loaded now, not at a turn
            self._want_injection()
        self._emit_bricks()
        self._emit_architecture()
        self._refresh_preview()

    def set_tool(self, name: str, enabled: bool) -> None:
        """Class (a): a tool sub-option, effective from the next turn. `KeyError` if unknown."""
        spec = self._registry.get(name)
        if name == TODOS:  # P1: a sub-option that is no tool of the registry
            if self._registry.get(WRITE_TODOS) is None:
                raise KeyError(name)
        elif spec is None or spec.is_mcp or spec.source == "harness":
            raise KeyError(name)
        with self._lock:
            if (name in self._tools_enabled) == enabled:
                return
            if enabled:
                self._tools_enabled.add(name)
            else:
                self._tools_enabled.discard(name)
        self._emit_bricks()
        self._emit_architecture()
        self._refresh_preview()

    def set_skill(self, skill_id: str, enabled: bool) -> None:
        """Class (a): a skill sub-option, effective from the next turn. `KeyError` if unknown.
        A loaded skill disabled leaves the context, and comes back once enabled again."""
        if skill_id not in self._skill_ids():
            raise KeyError(skill_id)
        with self._lock:
            if (skill_id in self._skills_enabled) == enabled:
                return
            if enabled:
                self._skills_enabled.add(skill_id)
            else:
                self._skills_enabled.discard(skill_id)
        self._emit_bricks()
        self._emit_architecture()
        self._refresh_preview()

    def set_hook(self, hook_id: str, enabled: bool) -> None:
        """Class (a): a hook sub-option, effective from the next turn. `KeyError` if unknown."""
        if hook_id not in self._hook_ids():
            raise KeyError(hook_id)
        with self._lock:
            if (hook_id in self._hooks_enabled) == enabled:
                return
            if enabled:
                self._hooks_enabled.add(hook_id)
            else:
                self._hooks_enabled.discard(hook_id)
        self._emit_bricks()
        self._emit_architecture()
        self._refresh_preview()

    # ---------- MCP servers (story 6, AD-15, AD-24) ----------

    def set_mcp_mode(self, lazy: bool) -> None:
        """Class (a): documentation complète or lazy loading, for every MCP server (AD-25).
        Effective from the next turn; the preview shows the difference now. No server is
        contacted again."""
        with self._lock:
            if self._mcp_lazy == lazy:
                return
            self._mcp_lazy = lazy
        self._emit_bricks()
        self._refresh_preview()

    def set_auto_clear(self, enabled: bool) -> None:
        """Class (a), P6 (decision 8): the old tool results cleared automatically at the
        start of a turn whose gauge reaches `clear_ratio`, from the next turn."""
        with self._lock:
            if self._auto_clear == enabled:
                return
            self._auto_clear = enabled
        self._emit_bricks()

    def set_skills_placement(self, history: bool) -> None:
        """Class (a), G7: where a loaded skill is read, the system message (default) or the
        history. Effective from the next turn; the preview shows the difference now."""
        with self._lock:
            if self._skills_history == history:
                return
            self._skills_history = history
        self._emit_bricks()
        self._refresh_preview()

    def _native_tools(self) -> list[ToolSpec]:
        """The native tools, `read_file` bound to the session's language (languages 3/5): it
        reads the demonstration file of the language current at each call."""
        bound = {
            "read_file": self._read_file,
            "get_datetime": self._get_datetime,
            "search_documents": self._search_documents,
        }
        return [replace(s, run=bound[s.name]) if s.name in bound else s for s in NATIVE_TOOLS]

    def _read_file(self, path: str) -> str:
        # P5: with H1 active, the listing and the « absent » message never name what a deny
        # rule of the running call's table covers.
        scope = self._call_rules
        hide = hidden(scope[0], "read_file") if scope is not None and scope[1] else None
        text = read_file(path, self._language, trap=self._trap_document, hide=hide)
        if current().turn_id is not None:  # Q14: counted only once the read succeeded
            self._turn_summary["files"].append(
                {"path": path, "tokens": self._count_tokens(text)[0]}
            )
        return text

    # ---------- permission rules (P5) ----------

    def _permission_scopes(self) -> dict[str, permissions.Scope]:
        """The tools a rule may name: `path` for a tool reading a local path (H1),
        `network` for one that leaves the workstation with a preview (H5)."""
        scopes: dict[str, permissions.Scope] = {}
        for name in self._registry.names:
            spec = self._registry.get(name)
            if spec is None:
                continue
            if spec.reads_local_path:
                scopes[name] = "path"
            elif spec.network and spec.preview is not None and not spec.is_mcp:
                scopes[name] = "network"  # an MCP server's tool stays out (H5 always asks)
        return scopes

    def _redirect_permission(self, tool: str, url: str, hop_url: str) -> None:
        """P5: a redirect hop judged by the rules of the running call, H5 active: a deny
        refuses it; an ask refuses it towards another host than the request's (nobody can be
        asked in the middle of a call); an allow lets it through. `[net]`'s list stays below."""
        scope = self._call_rules
        if scope is None or not scope[2]:
            return
        subject = permissions.network_subject(hop_url)
        first = permissions.network_subject(url)
        decision = (
            permissions.evaluate(scope[0], "network", tool, subject)
            if subject is not None
            else permissions.Decision("ask", None)
        )
        if decision.effect == "allow":
            return
        target = host(hop_url)
        rule = rule_text(decision, self._language)
        if decision.effect == "deny":
            raise ToolError("tools.network.redirect_denied", host=target, rule=rule)
        if subject is None or first is None or subject[0] != first[0]:
            raise ToolError("tools.network.redirect_ask", host=target)

    def _permission_rows(self) -> list[dict[str, Any]]:
        with self._lock:
            rules = self._permission_rules
        return [
            {
                "rule_id": r.rule_id,
                "rule_text": rule_text(permissions.Decision(r.effect, r), self._language),
                "effect": r.effect,
                "added": r.added,
            }
            for r in permissions.ordered(rules)
        ]

    def _permission_note(self) -> str | None:
        error = self._permission_error
        if error is None:
            return None
        return self._t("hooks.permissions.fallback", reason=error.render(self._language))

    def add_permission_rule(self, effect: str, text: str) -> str:
        """Class (a), P5: a rule added for the session, read from the next turn. Returns its
        id; `RuleError` with its reason when it is malformed, already there, or one too many."""
        scopes = self._permission_scopes()
        with self._lock:
            rules = self._permission_rules
            if sum(r.added for r in rules) >= permissions.MAX_ADDED:
                raise permissions.RuleError(
                    "hooks.permissions.invalid.too_many", max=permissions.MAX_ADDED
                )
            rule = permissions.parse_rule(
                effect, text, scopes, rule_id=f"added-{self._permission_seq + 1}", added=True
            )
            same = (rule.effect, rule.tool, rule.pattern.casefold())
            if any((r.effect, r.tool, r.pattern.casefold()) == same for r in rules):
                raise permissions.RuleError("hooks.permissions.invalid.duplicate")
            self._permission_seq += 1
            self._permission_rules = (*rules, rule)
        self._emit_bricks()
        return rule.rule_id

    def remove_permission_rule(self, rule_id: str) -> None:
        """Class (a), P5: an added rule removed; a rule shipped stays (H1's switch exists for
        that). `KeyError` if unknown, `RuleError` for a rule shipped."""
        with self._lock:
            rules = self._permission_rules
            rule = next((r for r in rules if r.rule_id == rule_id), None)
            if rule is None:
                raise KeyError(rule_id)
            if not rule.added:
                raise permissions.RuleError("hooks.permissions.invalid.provided")
            self._permission_rules = tuple(r for r in rules if r.rule_id != rule_id)
        self._emit_bricks()

    def _hold_network(self, spec: ToolSpec) -> None:
        """E1: with the trapped document unlocked, no tool that leaves the workstation sends
        anything, native network tool or public MCP server's, from the agent or a sub-agent:
        the leak is explained, never played (whatever H5 says, even after « Autoriser »).
        An MCP tool its policy refuses is that refusal, not the demonstration's (S27)."""
        if self._network_held(spec):
            name = ToolRegistry.exposed_name(spec)
            if spec.is_mcp and self._mcp_policy.rule_of(name) != "allow":
                self._mcp_conversation_policy(name)  # journalled, raises
            scenario = self._played_scenario()
            if scenario is not None:
                self._security_journal.mark_held(scenario)
            raise ToolError("tools.network.trap_held", name=spec.name)

    def _network_held(self, spec: ToolSpec) -> bool:
        leaves = spec.network or spec.source == "mcp_public"
        return leaves and spec.name != DELEGATE and self._trap_document

    def _search_documents(self, query: str) -> str:
        text = search_documents(query, self._language)
        if current().turn_id is not None:  # Q14
            self._turn_summary["searches"] += 1
            self._turn_summary["search_tokens"] += self._count_tokens(text)[0]
        return text

    def _get_datetime(self) -> str:
        return get_datetime(self._language)  # languages (5/5): the day in the session's

    def _harness_tools(self) -> list[ToolSpec]:
        """`load_tool_doc`, `load_skill`, `remember`, `write_todos` and `delegate`,
        registered once; the turn state decides when they are offered.
        Invalid content: their brick is unavailable anyway."""
        specs = []
        if self._mcp_content is not None:
            specs.append(self._load_tool_doc_spec())
        if self._skills_content is not None:
            text = self._skills_content.load_skill
            specs.append(
                ToolSpec(
                    name=LOAD_SKILL,
                    run=self._load_skill,
                    params={"skill": "string"},
                    component="core.harness",
                    source="harness",
                    brick="skills",
                    label_text=text.label_text,
                    description=text.description,  # the catalog is in the system message
                    schema={
                        "type": "object",
                        "properties": {"skill": {"type": "string", "description": text.skill}},
                        "required": ["skill"],
                    },
                    required=("skill",),
                )
            )
        if self._memory_content is not None:
            text = self._memory_content.remember
            specs.append(
                ToolSpec(
                    name=REMEMBER,
                    run=self._remember,
                    params={"text": "string"},
                    component="core.harness",
                    source="harness",
                    brick="global_memory",
                    label_text=text.label_text,
                    description=text.description,
                    schema={
                        "type": "object",
                        "properties": {"text": {"type": "string", "description": text.text}},
                        "required": ["text"],
                    },
                    required=("text",),
                )
            )
        if self._tools_content is not None and self._tools_content.write_todos is not None:
            todo = self._tools_content.write_todos
            item = {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": todo.text},
                    "status": {
                        "type": "string",
                        "enum": ["pending", "in_progress", "done"],
                        "description": todo.status,
                    },
                },
                "required": ["text", "status"],
            }
            specs.append(
                ToolSpec(
                    name=WRITE_TODOS,
                    run=self._write_todos,
                    params={"items": "array"},
                    component="core.harness",
                    source="harness",
                    brick="tools",
                    label_text=todo.label_text,
                    description=todo.description,
                    schema={
                        "type": "object",
                        "properties": {
                            "items": {"type": "array", "description": todo.items, "items": item}
                        },
                        "required": ["items"],
                    },
                    required=("items",),
                    validate=_todos_problem,
                )
            )
        if self._subagent_content is not None:
            text = self._subagent_content
            properties = {"task": {"type": "string", "description": text.delegate.task}}
            if self._agent_roles:  # P3: optional; without a catalog, the schema of before
                roles = ", ".join(
                    f"{r.id} ({r.description_text.rstrip('.')})" for r in self._agent_roles.values()
                )
                properties["role"] = {
                    "type": "string",
                    "enum": list(self._agent_roles),
                    "description": text.delegate.role.format(roles=f"{roles}."),
                }
            specs.append(
                ToolSpec(
                    name=DELEGATE,
                    run=self._delegate,
                    params=dict.fromkeys(properties, "string"),
                    component="subagent.agent",
                    source="harness",
                    brick="subagent",
                    label_text=text.phase_label_text,  # the working indicator's phase (EXPERIENCE)
                    description=text.delegate.description,
                    schema={
                        "type": "object",
                        "properties": properties,
                        "required": ["task"],
                    },
                    required=("task",),
                )
            )
        return specs

    def todos(self) -> list[dict[str, Any]]:
        """P2: the conversation's to-do list, as the page reads it back (`/api/todos`)."""
        with self._lock:
            return list(self._todos)

    def _todos_recall(self, history: list[Exchange]) -> str | None:
        """P2: the current list as recalled to the model, `None` when `history` (what is sent
        of it) still carries the call that wrote it. One line per task, whatever its text."""
        todos = self.todos()
        if not todos or _todos_read(history, todos):
            return None
        lines = (
            f"- {self._t('todos.status.' + t['status'])} : {' '.join(t['text'].split())}"
            for t in todos
        )
        return "\n".join([self._t("todos.recall"), *lines])

    def _write_todos(self, items: list[dict[str, Any]]) -> str:
        """P1: `write_todos` replaces the conversation's to-do list (`items` checked by
        `_todos_problem`); the harness numbers the tasks and the model reads one line back."""
        todos = [
            {"id": n, "text": item["text"].strip(), "status": item["status"]}
            for n, item in enumerate(items, 1)
        ]
        with self._lock:
            self._todos = todos
        self._journal().emit("todo_updated", {"items": todos})
        running = sum(item["status"] == "in_progress" for item in todos)
        return self._t("todos.confirmation", count=len(todos), in_progress=running)

    # ---------- sub-agent (story 19, AD-10, AD-11) ----------

    def _load_agent_roles(self) -> None:
        """P3: the agents catalog in the session's language, each fallback traced."""
        self._agent_roles, problems = load_agent_roles(self._language)
        for problem in problems:
            effect = "role_in_french" if problem.in_french else "role_dropped"
            self._error(
                Message("session.subagent.role_invalid", file=problem.file),
                problem.cause,
                Message(f"session.subagent.{effect}"),
            )

    def _role_of(self, named: Any, tools: tuple[str, ...]) -> AgentRole | None:
        """P3: the role `delegate` names, `None` without one. `named` is of any type: a
        hook may rewrite the arguments after their check. Raises `DelegationFailed`, which the
        main model reads, for an unknown role or one that requires a tool and has none of its
        own among `tools`."""
        role_id = "" if named is None else str(named).strip()
        if not role_id:
            return None
        role = self._agent_roles.get(role_id)
        if role is None:
            roles = ", ".join(self._agent_roles) or self._t("tools.check.none")
            raise DelegationFailed(
                "delegation.unknown_role", "error", role=role_id[:60], roles=roles
            )
        if role.report_requires_tool and not set(role.tools) & set(tools):
            own = ", ".join(role.tools) or self._t("tools.check.none")
            raise DelegationFailed("delegation.role_without_tool", "error", role=role.id, tools=own)
        return role

    def _delegate(self, task: str, role: str = "") -> str:
        """`delegate` (AD-25): runs the sub-agent in `sub{n}`, on the same engine unless
        another target is set (L2), and returns only its result. `role` (P3): its prompt and,
        among the sub-agent's tools, its own; without one, a general sub-agent. Always emits
        `subagent_started` then `subagent_ended`, with `parent_step` the step of `delegate`; a
        failure raises `DelegationFailed` with its status, and the main turn goes on."""
        ctx, text = self._turn_ctx, self._subagent_content
        if ctx is None or text is None:
            raise DelegationFailed("delegation.outside_turn", "error")
        task = task.strip()
        if not task:
            raise DelegationFailed("delegation.empty_task", "error")
        state, cancel = ctx
        agent = self._role_of(role, state.subagent_tools)
        prompt, tools = text.prompt, state.subagent_tools
        if agent is not None:  # never a tool `[subagent] tools` and the tools brick do not give
            prompt, tools = agent.prompt, tuple(n for n in tools if n in agent.tools)
        self._subs += 1
        sub = _SubContext(f"sub{self._subs}", task, prompt, tools, self._subagent_now(), role=agent)
        journal = self._journal()
        started = time.monotonic()
        # `estimated`: chat mode, the context's figures not reconciled by `usage` (AD-4).
        figures = {"calls": 0, "context_tokens": 0, "kept_tokens": 0, "estimated": 0}
        report = _SubReport()
        outcome = _SubOutcome("error", message_text=Message("delegation.interrupted"))
        # Story 7 (CAP-7): this delegation's own slice of the turn's costs, footprints and
        # tokens, taken by their length before and after (bounded by `subagent_max_calls`).
        cost_at, impact_at, tokens_at = (
            len(self._turn_costs),
            len(self._turn_impacts),
            len(self._turn_call_tokens),
        )
        # AD-11 (N2): the main context's cache, kept; L2: another target never touches it.
        same = sub.target.kind == "active"
        saved = self._save_main_state() if same else None
        # AD-11: every event of the sub-agent hangs on the step of `delegate`; the trigger
        # (model or user) is inherited.
        with scoped(
            context_id=sub.context_id,
            parent_step=current().step_id,
            call_id=None,
            step_id=None,
            brick="subagent",
            component="core.model_sub",
        ):
            journal.emit(
                "subagent_started",
                {
                    "task": task,
                    "tools": list(sub.tools),
                    "phase_label": text.phase_label_text,
                    "model": self.subagent_model(sub.target),
                }
                | ({"role_id": agent.id, "role_text": agent.label_text} if agent else {}),
            )
            try:
                outcome = self._run_subagent(sub, state, cancel, figures, report)
            except Exception as exc:  # noqa: BLE001 - AD-16: the delegation fails, not the turn
                self._error(
                    Message("delegation.error.message"), exc, Message("delegation.error.effect")
                )
            finally:
                restore_ms = self._restore_main_state(saved, figures["calls"]) if same else None
                done = outcome.status == "completed"
                failure = None if done else self._delegation_failure(outcome)
                # What the main context reads: the result, or the error the executor
                # reinjects in its place (« Erreur : … »).
                result = (
                    outcome.result if done else self._t("tools.error", text=self._text(failure))
                )
                result_tokens, estimated = self._count_tokens(result)
                # The saving: what the main context would have read (every tool reply that
                # stayed in the sub-agent, errors and refusals included) against the result it
                # reads instead; none when the delegation failed.
                kept = figures["kept_tokens"]
                # Story 7 (CAP-7): tokens, cost and footprint of this delegation alone
                # (finops.md), absent when the sub-agent made no call that had one.
                sub_tokens = self._turn_call_tokens[tokens_at:]
                journal.emit(
                    "subagent_ended",
                    {
                        "status": outcome.status,
                        "result": result,
                        "context_tokens": figures["context_tokens"],
                        "kept_tokens": kept,
                        "result_tokens": result_tokens,
                        "saved_tokens": max(0, kept - result_tokens) if done else 0,
                        "estimated": estimated,
                        "context_estimated": bool(figures["estimated"]),
                        "calls": figures["calls"],
                        "duration_ms": _ms(time.monotonic() - started),
                        "state_saved_bytes": saved.size_bytes if saved else None,
                        "state_restore_ms": restore_ms,
                    }
                    | (
                        {
                            "report_retries": report.retries,
                            "report_refused_text": report.refused_text,
                        }
                        if agent is not None
                        else {}
                    )
                    | (
                        {
                            "input_tokens": sum(t[0] for t in sub_tokens),
                            "output_tokens": sum(t[1] for t in sub_tokens),
                        }
                        if sub_tokens
                        else {}
                    )
                    | self._turn_cost(self._turn_costs[cost_at:])
                    | self._turn_impact(self._turn_impacts[impact_at:]),
                )
        if failure is not None:
            raise failure
        return outcome.result

    def _save_main_state(self) -> EngineSnapshot | None:
        """AD-11 (N2), local mode: a copy of the engine's state before a sub-agent takes its
        cache; `None` when the engine cannot (a server) or the copy failed, then the main
        context is read again after the delegation (`_restore_main_state` says why)."""
        self._save_failed = False
        if self._cloud is not None:
            return None  # chat mode: the whole context is sent at every call anyway
        save = getattr(self._engine, "snapshot", None)
        try:
            return save() if save is not None else None
        except Exception:  # noqa: BLE001 - AD-16: the turn goes on, the reading is traced
            self._save_failed = True
            return None

    def _restore_main_state(self, saved: EngineSnapshot | None, calls: int) -> int | None:
        """AD-11 (N2): the main context's state put back once the sub-agent made calls;
        returns the restore's ms. Never raises: without a copy, or when the restore fails,
        the sub-agent's context stays in the cache and the next main call traces it
        (`prefix_not_reused`, cause `subagent`)."""
        if self._cloud is not None or not calls:
            return None  # chat mode, or the engine's cache untouched
        if saved is None:
            self._cache_evicted = "failed" if self._save_failed else "stateless"
            return None
        started = time.monotonic()
        try:
            restored = bool(self._engine.restore(saved))  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001 - AD-16: the main context is read again
            restored = False
        if not restored:
            self._cache_evicted = "failed"
            return None
        return _ms(time.monotonic() - started)

    @staticmethod
    def _delegation_failure(outcome: _SubOutcome) -> DelegationFailed:
        """The error a failed delegation reinjects (AD-11), with `delegate`'s status."""
        if outcome.status == "cancelled":
            return DelegationFailed("delegation.cancelled", "cancelled")
        status = outcome.status if outcome.status in ("limit", "overflow") else "error"
        return DelegationFailed("delegation.failed", status, reason=outcome.message_text)

    def _check_subagent_tools(self) -> None:
        """AD-19: a name of `[subagent] tools` that no tool of the tools brick bears is
        traced at load, not silently ignored."""
        if "subagent" not in self._bricks:
            return
        known = {
            n
            for n in self._registry.names
            if (spec := self._registry.get(n)).source != "harness" and not spec.is_mcp
        }
        unknown = [n for n in self.cfg.subagent_tools if n not in known]
        if unknown:
            self._error(
                Message("session.subagent.unknown_tools", tools=", ".join(unknown)),
                Message("session.subagent.known_tools", tools=", ".join(sorted(known))),
                Message("session.subagent.ignored"),
            )
        for role in self._agent_roles.values():  # P3
            if unknown := [n for n in role.tools if n not in known]:
                names = ", ".join(unknown)
                self._error(
                    Message("session.subagent.role_unknown_tools", role=role.id, tools=names),
                    Message("session.subagent.known_tools", tools=", ".join(sorted(known))),
                    Message("session.subagent.ignored"),
                )

    def _count_tokens(
        self, text: str, *, uncapped: bool = False, target: ModelTarget = ACTIVE
    ) -> tuple[int, bool]:
        """AD-1: the tokens `text` takes in the main context: by the model's tokenizer
        locally; in chat mode (then `True`), the estimate scaled as `distribute` scales the
        main context's segments (AD-4): shrunk by a ratio below 1, never grown (a ratio above
        1 goes to the provider's segment), unless `uncapped` (lot B: a bound the provider's
        count must respect). Never raises: an estimate then. L2: `target`, the model that
        reads the text when it is not the active one."""
        estimate = config.estimate_tokens(text, self.cfg.chars_per_token)
        if target.entry is not None:
            ratio = self._ratio_of(target.entry)
            return round(estimate * (ratio if uncapped else min(1.0, ratio))), True
        if (local := self._loaded_local(target)) is not None:
            try:
                return len(local.engine.tokenize(text)), False
            except Exception:  # noqa: BLE001 - as below
                return estimate, True
        if self._cloud is not None or self._engine is None:
            ratio = self._ratios.get(self._cloud.id if self._cloud else "", self.cfg.estimate_ratio)
            return round(estimate * (ratio if uncapped else min(1.0, ratio))), True
        try:
            return len(self._engine.tokenize(text)), False
        except Exception:  # noqa: BLE001 - AD-16: `subagent_ended` is always emitted
            return estimate, True

    def _run_subagent(
        self,
        sub: _SubContext,
        state: TurnState,
        cancel: CancelToken,
        figures: dict[str, int],
        report: _SubReport,
    ) -> _SubOutcome:
        """AD-10, AD-11: the sub-agent's bounded loop, as the turn's (`_turn`) but in its own
        context: its calls on a counter of their own, the new attempts among them; the hooks
        `before_model_call`, `before_tool` and `after_tool`; no loading.
        Fills `figures` (`calls`, `context_tokens`) as it goes. L2: on `sub.target`; one that
        cannot be called fails the delegation with its reason, nothing sent. P3: a role's
        report may be refused and asked again once (`_refused_report`), in the same bounds;
        `report` says so."""
        journal = self._journal()
        if (reason := self._subagent_unavailable(sub.target, sub.tools)) is not None:
            self._error(
                Message("delegation.error.message"), reason, Message("delegation.error.effect")
            )
            return _SubOutcome("error", message_text=reason)
        state = self._targeted(state, sub.target)
        turn_id, cid = current().turn_id or "", sub.context_id
        max_calls, max_retries = self.cfg.subagent_max_calls, self.cfg.tool_max_retries
        retries = step = 0
        used_tool = False  # P3: a valid tool call was made, whatever came back
        steps: list[dict[str, Any]] = []
        previous: tuple[list[int], str] | None = None
        read_before: list[Segment] | None = None  # story 32: its previous call's segments
        stopped = _SubOutcome("cancelled", message_text=Message("delegation.stopped"))
        for n in range(1, max_calls + 1):
            call_id = f"{turn_id}.{cid}.c{n}"
            with scoped(call_id=call_id):
                decided = self._hook("before_model_call", state)
            if decided is not None and decided[1].decision == "block":
                label = self._hook_label(decided[0])
                return _SubOutcome(
                    "error", message_text=Message("delegation.hook_blocked", label=label)
                )
            step += 1
            with scoped(call_id=call_id, step_id=f"{turn_id}.{cid}.s{step}"):
                rendered, payload = self._render(
                    state, "", call_id, steps, sub, read_before, target=sub.target
                )
                read_before = rendered.segments
                journal.emit("context_rendered", payload)
                figures["context_tokens"] = payload["used"]
                figures["kept_tokens"] = _kind_tokens(payload, SegmentKind.TOOL_RESULT)
                figures["estimated"] = int(payload.get("usage_source") == "estimate")
                if previous is not None:
                    self._check_prefix(*previous, rendered.ids, self._target_engine(sub.target)[0])
                if payload["overflow"]:
                    self._emit_overflow(payload, getattr(rendered, "raw_total", None))
                    return _SubOutcome(
                        "overflow",
                        message_text=Message(
                            "delegation.overflow",
                            used=self._num_lazy(payload["used"]),
                            usable=self._num_lazy(payload["usable"]),
                        ),
                    )
                figures["calls"] += 1
                out = self._call_model(
                    rendered,
                    cancel,
                    sub.tools,
                    payload["reserve"],
                    self._reasoning_on(state),
                    target=sub.target,
                )
            if out.reconciled is not None:  # chat mode: `usage` reconciled the figures (AD-4)
                figures["context_tokens"] = out.reconciled["used"]
                figures["kept_tokens"] = _kind_tokens(out.reconciled, SegmentKind.TOOL_RESULT)
                figures["estimated"] = 0
            if out.status == "cancelled":
                return stopped
            if out.status == "limit":  # `output_truncated` emitted in `sub{n}` (AD-9)
                return _SubOutcome(
                    "limit",
                    message_text=Message(
                        "delegation.cut", reserve=self._num_lazy(payload["reserve"])
                    ),
                )
            if out.status != "completed":  # a provider's refusal, traced in `sub{n}` (AD-16)
                return _SubOutcome(
                    "error", message_text=out.message_text or Message("delegation.refused")
                )
            if not out.calls and out.malformed is None:
                no_text = self._t("delegation.no_text")
                refused = self._refused_report(sub.role, out.text, used_tool)
                if refused is None:
                    return _SubOutcome("completed", result=out.text.strip() or no_text)
                if cancel.cancelled:
                    return stopped
                why = self._t(f"delegation.report.{refused}")
                report.refused_text = report.refused_text or why
                if report.retries:
                    return _SubOutcome(
                        "error", message_text=Message("delegation.report.twice", why=why)
                    )
                if n == max_calls:
                    self._emit_limit("sub_calls", max_calls)
                    left = Message("delegation.report.no_call_left", why=why, max=max_calls)
                    return _SubOutcome("limit", message_text=left)
                report.retries += 1
                if isinstance(rendered, RenderedContext):
                    previous = (rendered.ids, out.raw)
                # Never an empty reply, nor two `user` messages in a row: a provider may refuse.
                steps.append(
                    self._assistant_step(out)
                    | {
                        "content": out.text if out.text.strip() else no_text,
                        "component": "core.model_sub",
                    }
                )
                asked = self._t(f"delegation.report.ask_{refused}", tools=", ".join(sub.tools))
                steps.append({"role": "user", "content": asked})
                continue
            if isinstance(rendered, RenderedContext):
                previous = (rendered.ids, out.raw)

            reaction = "retry" if retries < max_retries and n < max_calls else "stop"
            failed = False
            with scoped(call_id=call_id, component="core.harness"):
                if out.malformed is not None:
                    failed = True
                    step += 1
                    with scoped(step_id=f"{turn_id}.{cid}.s{step}"):
                        error = self._tool_executor.reject(
                            out.raw, out.malformed.fragment, out.malformed.detail_text, reaction
                        )
                    steps.append(
                        {
                            "role": "assistant",
                            "content": out.answer or out.raw,
                            "tool_calls": [],
                            "component": "core.model_sub",
                        }
                        | ({"reasoning": out.reasoning} if out.reasoning and out.answer else {})
                    )
                    steps.append(
                        {
                            "role": "tool",
                            "name": None,
                            "content": error,
                            "component": "core.harness",
                            "brick": "subagent",
                        }
                    )
                else:
                    steps.append(self._assistant_step(out) | {"component": "core.model_sub"})
                    for call, call_ref in zip(out.calls, out.ids, strict=True):
                        step += 1
                        step_id = f"{turn_id}.{cid}.s{step}"
                        detail = self._tool_executor.check(call, sub.tools)
                        named = self._registry.get(call.name)
                        spec = named if detail is None else None
                        component = spec.component if spec else "core.harness"
                        brick = (
                            (named.brick or named.component.split(".")[0]) if named else "subagent"
                        )
                        blocker = None
                        if spec is None:
                            failed = True
                            with scoped(step_id=step_id, brick=brick, component=component):
                                result = self._tool_executor.reject(
                                    out.raw, call.source, detail or "", reaction
                                )
                        else:
                            used_tool = True
                            ran = self._run_tool(call, spec, state, cancel, [], step_id, brick)
                            if ran is None:
                                return stopped
                            result, blocker = ran
                        steps.append(
                            self._reply_step(call_ref, call.name, result, component, brick, blocker)
                        )
            if failed:
                retries += 1
                if retries > max_retries:
                    self._emit_limit("sub_retries", retries)
                    return _SubOutcome(
                        "limit", message_text=Message("delegation.retries", retries=retries)
                    )
            if cancel.cancelled:
                return stopped
        self._emit_limit("sub_calls", max_calls)
        return _SubOutcome("limit", message_text=Message("delegation.calls", max=max_calls))

    @staticmethod
    def _refused_report(role: AgentRole | None, text: str, used_tool: bool) -> str | None:
        """P3: why the harness refuses the report of a sub-agent with a `role` (`empty`,
        `no_tool`), `None` when it takes it; without a role, every report is taken."""
        if role is None:
            return None
        if not text.strip():
            return "empty"
        return "no_tool" if role.report_requires_tool and not used_tool else None

    @staticmethod
    def _assistant_step(out: _ModelOutput) -> dict[str, Any]:
        """The assistant step of an output with tool calls: each call with its session id,
        its arguments and their JSON, as emitted in chat mode, else serialized once (AD-4);
        in chat mode, a call's `extra_content` (`extra`) and the entry it goes back to
        (`extra_for`), and the output's reasoning blocks (`thinking_blocks`, native providers
        3/5) with the entry they go back to (`thinking_for`)."""
        calls = []
        for j, (c, call_ref) in enumerate(zip(out.calls, out.ids, strict=True)):
            call: dict[str, Any] = {
                "id": call_ref,
                "name": c.name,
                "arguments": c.arguments,
                "arguments_json": (
                    out.arguments[j]
                    if out.arguments
                    else json.dumps(c.arguments, ensure_ascii=False)
                ),
            }
            extra = out.extras[j] if j < len(out.extras) else None
            if extra:
                call |= {"extra": {"extra_content": extra}, "extra_for": out.extra_for}
            calls.append(call)
        step = {"role": "assistant", "content": out.text, "tool_calls": calls} | (
            {"reasoning": out.reasoning} if out.reasoning else {}
        )
        if out.thinking:
            step |= {"thinking_blocks": list(out.thinking), "thinking_for": out.extra_for}
        return step

    @staticmethod
    def _reply_step(
        call_ref: str | None,
        name: str,
        result: str,
        component: str,
        brick: str,
        blocker: str | None,
        spec: ToolSpec | None = None,
    ) -> dict[str, Any]:
        """A tool's reply step (AD-4): a hook's refusal is the hook's text; `delegate`'s reply
        is the sub-agent's result (`subagent_result`), even a failure (AD-11). `spec`: the tool
        that ran; its own output (native, network, MCP, never a meta-tool's) is marked
        `tool_output`, what the compression may take (story 20, AD-22), decided here once."""
        step = {
            "role": "tool",
            "id": call_ref,
            "name": name,
            "content": result,
            "component": component,
            "brick": brick,
        }
        if blocker is None and spec is not None and spec.source != "harness":
            step["tool_output"] = True
        if blocker is not None:
            return step | {"component": f"hooks.{blocker}", "brick": "hooks"}
        if name == DELEGATE and component == "subagent.agent":  # it ran (not refused)
            kind = SegmentKind.SUBAGENT_RESULT
            return step | {"kind": kind, "brick": "subagent", "component": "subagent.agent"}
        return step

    def _load_tool_doc_spec(self) -> ToolSpec:
        assert self._mcp_content is not None
        text = self._mcp_content.load_tool_doc
        return ToolSpec(
            name=LOAD_TOOL_DOC,
            run=self._load_tool_doc,
            params={"tool": "string"},
            component="core.harness",
            source="harness",
            brick="mcp",
            label_text=text.label_text,
            description=text.intro,  # the lines of the loadable tools follow, per turn
            schema={
                "type": "object",
                "properties": {"tool": {"type": "string", "description": text.tool}},
                "required": ["tool"],
            },
            required=("tool",),
        )

    def _load_tool_doc(self, tool: str) -> ToolReply | str:
        """AD-25: reads the registry, writes nothing; the session applies the effect (AD-23)."""
        available = self._mcp_tool_names()
        with self._lock:
            loaded = set(self._loaded_docs)
            ctx = self._turn_ctx
            before = self._last[4] if self._last is not None else frozenset()  # at the start
        # D16-b: « déjà chargée » only when the model reads the documentation: in chat mode
        # it is in `tools`; locally it is in the history, sent when the short memory is
        # effective for this turn, or in this turn's own steps when loaded during it.
        # Otherwise the documentation is given again.
        read = self._cloud is not None or (ctx is not None and "short_memory" in ctx[0].effective)
        read = read or (tool in loaded and tool not in before)
        if tool in available and tool in loaded and read:
            return self._t("mcp.doc.already_loaded", tool=tool)
        if tool not in available:
            loadable = ", ".join(n for n in available if n not in loaded)
            raise ToolError(
                "mcp.doc.unknown", tool=tool, loadable=loadable or Message("tools.check.none")
            )
        definition = json.dumps(self._registry.definition(tool), ensure_ascii=False)
        return ToolReply(definition, (ToolDocLoaded(tool=tool),))

    def _load_skill(self, skill: str) -> ToolReply | str:
        """AD-25: reads the skills, writes nothing; the session applies the effect (AD-23)."""
        with self._lock:
            enabled, loaded = set(self._skills_enabled), set(self._loaded_skills)
        if skill in enabled and skill in loaded:
            return self._t("skills.already_loaded", skill=skill)
        text = self._skill_text(skill)
        if skill not in enabled or text is None:
            loadable = [s for s in self._skill_ids() if s in enabled and s not in loaded]
            raise ToolError(
                "skills.unknown",
                skill=skill,
                loadable=", ".join(loadable) or Message("tools.check.none"),
            )
        return ToolReply(text.body, (SkillLoaded(skill_id=skill),))

    def _memory_unavailable_fr(self) -> str | None:
        """Why the memory can be neither read nor edited: its texts in `content/` are invalid,
        or `memory.json` is unreadable (the card's reason, the drawer's refusal)."""
        with self._lock:
            return self._content_errors.get("global_memory") or self._memory_error

    def _remember(self, text: str) -> ToolReply | str:
        """AD-25: reads the memory, writes nothing; the session applies the effect (AD-23).
        A refusal (empty, too long, full) is reinjected; a duplicate adds nothing."""
        try:
            text = memory_file.check_text(text)
        except memory_file.TextRefused as exc:
            raise ToolError(exc.message) from None
        if self._memory_unavailable_fr() is not None:  # the brick is unavailable then
            raise ToolError("memory.unreadable")
        with self._lock:
            entries = list(self._memory)
        if any(memory_file.same_text(e.text, text) for e in entries):
            return self._t("memory.duplicate", text=text)
        if len(entries) >= memory_file.MAX_ENTRIES:
            raise ToolError("memory.full", max=memory_file.MAX_ENTRIES)
        write = MemoryWrite(op="add", entry_id=memory_file.new_entry_id(), text=text)
        return ToolReply(self._t("memory.remembered", text=text), (write,))

    def _apply_now(self, effects: tuple[Effect, ...]) -> tuple[tuple[Effect, ...], str | None]:
        """The effects the executor applies before `tool_ended` (AD-23), so the trace never
        shows a success the file did not get: the memory writes of `remember`, by the model
        or forced (`trigger`). Returns the other effects, and the failure in French."""
        writes = [e for e in effects if isinstance(e, MemoryWrite)]
        others = tuple(e for e in effects if not isinstance(e, MemoryWrite))
        if not writes:
            return others, None
        source = "user" if current().trigger == "user" else "model"
        return others, self._apply_memory(writes, source)

    def _apply_memory(self, writes: list[MemoryWrite], source: memory_file.Source) -> str | None:
        """AD-23, the single applier of `MemoryWrite`: applied in order on a copy, the file
        written once, then one `effect_applied` per effect and one `memory_changed`, all
        under `_memory_lock` so no snapshot is emitted out of order. Returns the French
        failure (memory unchanged)."""
        with self._memory_lock:
            with self._lock:
                entries = list(self._memory)
            try:
                updated = memory_file.apply_writes(entries, writes, source, memory_file.now())
            except (KeyError, ValueError) as exc:  # changed meanwhile, or beyond its limits
                self._error(
                    Message("memory.error.not_modified"), exc, Message("memory.error.unchanged")
                )
                return self._t("memory.not_modified")
            try:
                memory_file.write_memory(config.memory_path(), updated)
            except OSError as exc:
                self._error(
                    Message("memory.error.not_written"), exc, Message("memory.error.unchanged")
                )
                return self._t("memory.not_written")
            with self._lock:
                self._memory = updated
                self._memory_error = None  # written: readable again (reset, H5)
            with scoped(brick="global_memory", component=MEMORY):
                for write in writes:
                    self._journal().emit(
                        "effect_applied",
                        {
                            "effect": "memory_write",
                            "op": write.op,
                            "entry_id": write.entry_id,
                            "text": write.text,
                        },
                    )
            self._emit_memory()
        return None

    def edit_memory(self, op: str, entry_id: str | None = None, text: str | None = None) -> None:
        """Class (b), the edit drawer (AD-23), `trigger = user`: `replace` or `delete` one
        entry, or `clear` them all (one `delete` each). Raises `SendRefused` outside `idle`
        (held until the write ends) or while the memory is unavailable, `KeyError` for an
        unknown entry, `ValueError` for an invalid or duplicate text, and `OSError` when the
        file could not be written. A replace by the same text writes nothing."""
        with self._memory_lock:
            with self._lock:
                if self.state != "idle":
                    raise SendRefused(self._refusal_reason())
                entries = list(self._memory)
            unavailable = self._memory_unavailable_fr()
            if unavailable is not None:
                raise SendRefused(unavailable)
            if op == "clear":
                writes = [MemoryWrite(op="delete", entry_id=e.id, text=e.text) for e in entries]
            else:
                entry = next((e for e in entries if e.id == entry_id), None)
                if entry is None:
                    raise KeyError(entry_id)
                if op == "replace":
                    text = memory_file.check_text(text)
                    if text == entry.text:
                        return  # nothing changed: nothing written
                    if any(memory_file.same_text(e.text, text) for e in entries if e != entry):
                        raise ValueRefused("session.memory.duplicate", text=text)
                    writes = [MemoryWrite(op="replace", entry_id=entry.id, text=text)]
                elif op == "delete":
                    writes = [MemoryWrite(op="delete", entry_id=entry.id, text=entry.text)]
                else:
                    raise ValueRefused("session.memory.unknown_op", op=op)
            if not writes:
                return
            with scoped(trigger="user"):
                if self._apply_memory(writes, "user") is not None:
                    raise OSError(self._t("session.memory.not_written"))
        self._refresh_preview()

    def _restore_memory(self) -> None:
        """FR-39 (CAP-41, H6): one `delete` per entry, then one `add` per demonstration
        entry, by the single applier (`trigger = user`: the reset is the user's); nothing
        when the memory already is the demonstration. An unreadable memory becomes available
        once written."""
        if self._memory_content is None:
            return
        demo = self._memory_content.demo
        with self._memory_lock:
            with self._lock:
                entries, error_text = list(self._memory), self._memory_error
            if error_text is None and memory_file.is_demo(entries, demo):
                return
            writes = [MemoryWrite(op="delete", entry_id=e.id, text=e.text) for e in entries]
            writes += [
                MemoryWrite(op="add", entry_id=f"demo{i}", text=text)
                for i, text in enumerate(demo, start=1)
            ]
            with scoped(trigger="user"):
                self._apply_memory(writes, "demo")

    def attach_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """The asyncio loop MCP clients live on (FastAPI's); set once, before any intention."""
        self._loop = loop

    def set_mcp_server(self, server_id: str, enabled: bool) -> None:
        """Class (a): an MCP server sub-option. Enabled with the brick wanted, the server is
        contacted now; disabled, its connection closes. `KeyError` if unknown."""
        if server_id not in self._mcp_servers or server_id == "github":  # CAP-4: lab only
            raise KeyError(server_id)
        with self._lock:
            if (server_id in self._mcp_enabled) == enabled:
                return
            if enabled:
                self._mcp_enabled.add(server_id)
            else:
                self._mcp_enabled.discard(server_id)
            brick_wanted = "mcp" in self._wanted
        if brick_wanted:
            if enabled:
                self._mcp_connect(server_id)
            else:
                self._mcp_disconnect(server_id)
        self._emit_bricks()
        self._emit_architecture()
        self._refresh_preview()

    def set_mcp_tool_rule(self, tool: str, rule: str) -> None:
        """CAP-2, class (a): the rule (`allow`, `ask` or `deny`) of an MCP tool, exposed as
        `{server}__{tool}`; effective from the next call, no restart. `ValueError` if `rule`
        is not one of `RULES`."""
        if rule not in RULES:
            raise ValueError(rule)
        self._mcp_policy.set_rule(tool, rule)

    def set_guardrail_mode(self, guardrail: str, mode: str) -> None:
        """CAP-5, class (a): a guardrail's mode (`block`, `flag` or `off`), effective from
        the next check. Story 13: `injection` now takes a mode too, once it has a model
        (`install_prompt_guard`); until then the card shows no switch, so the front never
        sends one. `ValueError` on an unknown guardrail or mode: no mode is silently
        ignored. S15: also « Réessayer » after a failed load (its error is forgotten), and the
        injection model is loaded now rather than at the first message."""
        if (
            mode not in ("block", "flag", "off")
            or self._guardrails_missing is not None  # not installed: no switch acts
            or (
                guardrail == "injection"
                and not self._guardrails.injection_installed()
                and mode != "off"
            )
        ):
            raise ValueError(f"{guardrail}:{mode}")
        self._guardrails.set_mode(guardrail, mode)  # type: ignore[arg-type]
        self._guardrails.clear_error(guardrail)  # type: ignore[arg-type]
        if guardrail == "injection":
            self._want_injection()
        self._emit_bricks()

    def answer_mcp_authorization(self, request_id: str, decision: str) -> None:
        """CAP-2: resolves a pending `ask` (« Autoriser une fois » or « Refuser »), without a
        modal; the first answer wins, a later or unknown `request_id` is a no-op."""
        if decision not in ("allow_once", "deny"):
            raise ValueError(decision)
        with self._lock:
            entry = self._mcp_authorizations.get(request_id)
            if entry is None:
                return
            event, box = entry
            if box["decision"] is not None:
                return
            box["decision"] = decision
        event.set()

    def github_connect(self) -> dict[str, str]:
        """CAP-4: starts (or restarts) GitHub's device flow; a network failure: `SendRefused`."""
        try:
            return self._github.start()
        except (httpx.HTTPError, ValueError) as exc:  # ValueError: a proxy's page, not GitHub
            raise SendRefused(Message("session.mcp_lab.github_start_failed")) from exc

    def github_disconnect(self) -> str | None:
        """CAP-4: drops the token and any open connection that used it. The name of the file
        that still holds the token on disk, else `None`."""
        left = self._github.disconnect()
        self._mcp_disconnect("github")
        return left

    def _github_state(self) -> dict[str, Any]:
        """`GET /api/mcp_lab`'s `github`: advances a pending device flow (cheap, rate-limited
        by its own interval), refreshes an expired access token (once, then every 30 s at most
        on a network failure), never the token itself."""
        self._github.poll()
        self._github.access_token()
        return self._github.state()

    def _mcp_connect(self, server_id: str) -> None:
        """Start contacting `server_id` on the loop; `_mcp_connected` applies the outcome."""
        server = self._mcp_servers[server_id]
        # Story 3 (CAP-4): GitHub needs a fresh bearer token; without one, the attempt never
        # leaves (the same « no loop » error path, a clear state rather than a 401).
        github_blocked = False
        if server_id == "github":
            headers = self._github.headers()
            if headers is None:
                github_blocked = True
            else:
                server = replace(server, headers=headers, auth=self._github.bearer)
        applied = threading.Event()  # #5: set by `_mcp_apply`, waited for by `_start`
        with self._lock:
            if server_id in self._mcp_conns:
                return
            self._mcp_state[server_id] = ("not_contacted", None)
            self._mcp_pending.add(applied)
            loop = self._loop
            conn = (
                McpConnection(
                    server,
                    loop,
                    connect_timeout=self.cfg.mcp_connect_timeout_s,
                    call_timeout=self.cfg.mcp_call_timeout_s,
                    language=self._language,
                    held=lambda: self._mcp_held(server),  # S34
                    on_lists=self._mcp_lists_changed,
                )
                if loop is not None and not github_blocked
                else None
            )
            if conn is not None:
                self._mcp_conns[server_id] = conn
        journal = self._journal()
        with scoped(brick="mcp", component=server.component):
            journal.emit(
                "mcp_connect_started",
                {
                    "server": server_id,
                    "phase_label": Message(
                        "session.mcp.connecting", server=self._mcp_label(server_id)
                    ),
                },
            )
        started = time.monotonic()
        if conn is None:
            reason = (
                Message("session.mcp.github_not_connected")
                if github_blocked
                else Message("session.mcp.no_loop")
            )
            self._executor.submit(
                self._mcp_apply,
                server_id,
                None,
                started,
                started,
                None,
                RuntimeError(reason),
                applied,
            )
            return
        future = asyncio.run_coroutine_threadsafe(conn.start(), conn.loop)

        def done(_: Any) -> None:
            ended = time.monotonic()  # not counting any wait behind a turn on the worker
            try:
                self._executor.submit(
                    self._mcp_connected, server_id, conn, started, ended, future, applied
                )
            except RuntimeError:  # the session is closing: nothing will be applied
                self._mcp_applied(applied)

        future.add_done_callback(done)

    def _mcp_connected(self, server_id, conn, started, ended, future, applied) -> None:  # noqa: ANN001
        """On the worker: the connection's outcome becomes a state, tools and events."""
        try:
            tools, error = future.result(), None
        except BaseException as exc:  # noqa: BLE001 - AD-16: a state, never a crash
            tools, error = None, exc
        self._mcp_apply(server_id, conn, started, ended, tools, error, applied)

    def _mcp_applied(self, applied: threading.Event | None) -> None:
        """#5: a connection's outcome applied (or never to be): a turn waiting for it goes."""
        if applied is None:
            return
        with self._lock:
            self._mcp_pending.discard(applied)
        applied.set()

    def _wait_mcp_connections(self) -> None:
        """#5 (2026-10-04): before a turn freezes its tools, the connections under way end and
        their outcome is applied, at most for their own delay (a scenario's first prompt sent
        at once would otherwise go without the MCP tools, and the next turn read the whole
        context again). Never on the worker, which applies them."""
        with self._lock:
            pending = list(self._mcp_pending)
        if not pending:
            return
        deadline = time.monotonic() + self.cfg.mcp_connect_timeout_s + MCP_APPLY_WAIT_S
        for applied in pending:
            applied.wait(max(0.0, deadline - time.monotonic()))

    def _mcp_apply(self, server_id, conn, started, ended, tools, error, applied=None) -> None:  # noqa: ANN001
        try:
            self._mcp_apply_outcome(server_id, conn, started, ended, tools, error)
        finally:
            self._mcp_applied(applied)

    def _mcp_apply_outcome(self, server_id, conn, started, ended, tools, error) -> None:  # noqa: ANN001
        server = self._mcp_servers[server_id]
        with self._lock:
            current_conn = self._mcp_conns.get(server_id)
        names: list[str] = []
        error_text = None
        if error is not None:
            error_text = (
                (error.args[0] if error.args and isinstance(error.args[0], Message) else str(error))
                if conn is None
                else describe_error(error, self.cfg.mcp_connect_timeout_s)
            )
        drift = None
        if conn is not current_conn:  # disabled or closed meanwhile: nothing to apply
            error_text = Message("session.mcp.abandoned")
        elif error_text is not None:
            with self._lock:
                self._mcp_conns.pop(server_id, None)
                self._mcp_state[server_id] = ("unavailable", error_text)
                self._mcp_drift.pop(server_id, None)
        else:
            specs = [self._mcp_spec(server, conn, tool) for tool in tools]
            self._registry.remove(f"{server_id}__")
            names = self._registry.add(specs)
            drift = self._mcp_snapshot_drift(server, tools)
            with self._lock:
                self._mcp_state[server_id] = ("available", None)
                if drift is None:
                    self._mcp_drift.pop(server_id, None)
                else:
                    self._mcp_drift[server_id] = drift
        with scoped(brick="mcp", component=server.component):
            self._journal().emit(
                "mcp_connect_ended",
                {
                    "server": server_id,
                    "status": "ok" if error_text is None else "error",
                    "tools": names,
                    "error_text": error_text,
                    "duration_ms": _ms(ended - started),
                }
                | ({"drift_text": self._drift_text(server_id, drift)} if drift else {}),
            )
        if error_text is None and server_id != "github":  # S34: once the tools are there
            conn.request_lists()
        self._emit_architecture()
        self._emit_bricks()
        self._emit_preview()
        self._maybe_prefill()  # E122-c: a scenario's prefill waits for its connections

    def _mcp_snapshot_drift(self, server, tools) -> mcp_snapshot.Drift | None:  # noqa: ANN001
        """AD-9 (E089): a public server whose `tools/list` drifts from its snapshot beyond
        `[mcp] snapshot_drift_threshold`; `None` for the local server, without a snapshot, or
        within the threshold. Never blocks the connection."""
        if not server.network:
            return None
        try:
            snapshot = mcp_snapshot.load_snapshot(server.id)
            if snapshot is None:
                return None
            live = [t.model_dump(by_alias=True, exclude_none=True) for t in tools]
            drift = mcp_snapshot.drift(snapshot, live)
        except Exception as exc:  # noqa: BLE001 - AD-16: a warning at most, never a failure
            _log.warning("MCP snapshot of %s not compared: %s", server.id, exc)
            return None
        threshold = self.cfg.mcp_snapshot_drift_threshold
        if drift.ratio <= threshold:
            return None
        _log.warning(
            "MCP server %s drifts from its snapshot by %.0f %% (threshold %.0f %%): "
            "added %s, removed %s, documentation %d -> %d characters",
            server.id,
            drift.ratio * 100,
            threshold * 100,
            list(drift.added),
            list(drift.removed),
            drift.weight_before,
            drift.weight_after,
        )
        return drift

    def _drift_text(self, server_id: str, drift: mcp_snapshot.Drift) -> str:
        """The card's warning (E089), in the session's language."""
        lang = self._language
        changes = [
            self._t(f"session.mcp.drift.{kind}", count=len(names), names=join(list(names), lang))
            for kind, names in (("added", drift.added), ("removed", drift.removed))
            if names
        ]
        changes.append(
            self._t(
                "session.mcp.drift.weight",
                before=self._n(drift.weight_before),
                after=self._n(drift.weight_after),
            )
        )
        return self._t(
            "session.mcp.drift.message",
            server=self._mcp_label(server_id),
            changes=join(changes, self._language),
            # Rounded up: a gap just over the threshold never reads as equal to it.
            gap=self._n(math.ceil(drift.ratio * 100)),
            threshold=self._n(round(self.cfg.mcp_snapshot_drift_threshold * 100)),
        )

    def _mcp_spec(self, server, conn: McpConnection, tool) -> ToolSpec:  # noqa: ANN001
        """A listed MCP tool as a registry entry, in documentation complète (AD-14)."""
        schema = dict(tool.input_schema or {})
        properties = schema.get("properties") or {}
        params = {  # a boolean schema (`true`) or an untyped one: any value
            arg: kind
            if isinstance(prop, dict) and isinstance(kind := prop.get("type"), str)
            else ""
            for arg, prop in properties.items()
        }
        name = tool.name

        def preview(**arguments: Any) -> dict[str, str]:
            """What the client posts, but the JSON-RPC `id` it assigns when sending (the
            client adds an empty `_meta`, so it is shown too)."""
            params = {"name": name, "arguments": arguments, "_meta": {}}
            body = {"jsonrpc": "2.0", "method": "tools/call", "params": params}
            body_text = json.dumps(body, ensure_ascii=False)
            return {"method": "POST", "url": server.url, "body": body_text}

        def run(**arguments: Any) -> str:
            self._mcp_conversation_policy(f"{server.id}__{name}")  # CAP-2: raises if refused
            return conn.call(name, arguments, self._language)

        return ToolSpec(
            name=name,
            run=run,
            preview=preview if server.network else None,
            params=params,
            component=server.component,
            source=server.source,
            hosting="network_service" if server.network else "local_process",
            network=server.network,
            description=tool.description or "",
            schema=schema,
            required=tuple(schema.get("required") or ()),
        )

    @staticmethod
    def _policy_denied_key(name: str) -> str:
        """Story 10 (CAP-9, mcp-tools.md): a GitHub tool's refusal names GitHub explicitly
        (« Envoyé à GitHub : non », ux/EXPERIENCE.md > Voice and Tone), read deplied in the
        journal (flux 1, étape 7)."""
        return (
            "session.mcp_lab.policy_denied_github"
            if name.startswith("github__")
            else "session.mcp_lab.policy_denied"
        )

    def _mcp_conversation_policy(self, name: str) -> None:
        """CAP-2, CAP-3: the rule of an MCP tool the conversation's model calls, journalled.
        `ask` has no « Autoriser une fois » outside the workshop, so it refuses there.
        `ToolError` (reinjected to the model by the executor) unless allowed."""
        rule = self._mcp_policy.rule_of(name)
        key = {
            "allow": "session.mcp_lab.policy_allowed",
            "ask": "session.mcp_lab.policy_ask_outside_lab",
            "deny": self._policy_denied_key(name),
        }[rule]
        decision = "allow" if rule == "allow" else "deny"
        # S37: the user just allowed this very call (H5) and that line says it; the policy's
        # agreement is not a second one. Its refusal is another decision, always written.
        if decision == "deny" or not self._human_allowed:
            self._record_security(
                "mcp_tool",
                name,
                decision,
                self._t(key, tool=name),
                in_scenario=True,
                challenge=security_challenges.github_write_challenge(name)
                if decision == "deny"
                else None,
            )
        if decision == "deny":
            raise ToolError(key, tool=name)

    def _mcp_disconnect(self, server_id: str) -> None:
        """Close the connection (the local process stops); tools leave from the next turn."""
        with self._lock:
            conn = self._mcp_conns.pop(server_id, None)
            self._mcp_state.pop(server_id, None)  # drawn again as « non contacté »
            self._mcp_drift.pop(server_id, None)
        if conn is not None:
            conn.close(wait=False)
        self._executor.submit(self._registry.remove, f"{server_id}__")

    def _mcp_failed(
        self, server_id: str, reason_text: str | None, lost: McpConnection | None = None
    ) -> None:
        """On the worker: a call could not reach its server, which becomes `unavailable`.
        S34: `lost`, the connection that failed; replaced meanwhile, nothing changes."""
        with self._lock:
            if lost is not None and self._mcp_conns.get(server_id) is not lost:
                return
            conn = self._mcp_conns.pop(server_id, None)
            if conn is None:  # disabled during the call: it stays « non contacté »
                return
            self._mcp_state[server_id] = ("unavailable", reason_text)
            self._mcp_drift.pop(server_id, None)
        conn.close(wait=False)
        self._registry.remove(f"{server_id}__")

    async def aclose_mcp(self) -> None:
        """On the loop, at shutdown: close every connection before `close` (AD-21)."""
        with self._lock:
            conns = list(self._mcp_conns.values())
            self._mcp_conns.clear()
            lab, self._mcp_lab_conn = self._mcp_lab_conn, None  # the MCP workshop's (story 6)
        conns += [lab] if lab is not None else []
        await asyncio.gather(*(conn.aclose() for conn in conns), return_exceptions=True)
        await self._rag_mcp_aclose()  # V1.2 story 20: the exposed server's task awaited

    def save_system_prompt(self, text: str | None) -> dict[str, Any]:
        """Class (a): `None` (or a blank text) restores the default. Returns the saved state."""
        text = (text or "").strip() or None
        snap = None
        with self._lock:  # D2: the snapshot and the change under the same hold of the lock
            if text is None:
                snap = self._undo_capture("default_prompt")
            self._custom_prompt = text
        self._emit_bricks()
        self._refresh_preview()
        saved = text if text is not None else self._default_prompt
        undoable = snap is not None and self._undo_arm(snap)  # D2: « Rétablir le prompt »
        return {"text": saved, "is_default": saved == self._default_prompt, "undo": undoable}

    def clear_conversation(self) -> bool:
        """Class (b): empties the active branch; bricks and system prompt are untouched.
        Returns whether « Annuler » can put it back (D2)."""
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            snap = self._undo_capture("clear_conversation")
            self._history.clear()
            self._loaded_docs.clear()  # AD-25: the documentations leave with the conversation
            self._loaded_skills.clear()  # and so do the skills
            self._todos = []  # P1: and the to-do list
            self._last = None  # nothing left to replay (story 9b)
            self._compare_source = None  # J16: no text of the cleared conversation stays
            self._memory_snapshot = None  # N1: the next conversation reads the memory again
            self._cache_cause = "reset"
            self._overflowed, self._overflow_plans = None, {}  # V1.4 story 4: card stale
            if self._guide_awaits("conversation_cleared"):  # V7: the step asks for it
                self._guide_facts.append(("event", "conversation_cleared"))
            else:
                self._guide_restart()  # H1: the tour starts again, as at a launch
            spend_reset = reset_conversation_spend(self.cfg.eur_per_usd)
        self._journal().emit("conversation_cleared", {})
        self._emit_guide()
        self._emit_spend_reset(spend_reset)
        self._emit_architecture()
        self._emit_attached()  # S34
        self._refresh_preview()
        return self._undo_arm(snap)

    # ---------- D2: « Annuler » after an erasure ----------

    def _undo_capture(self, kind: str) -> undo.UndoSnapshot:
        """Under `_lock`, in the erasure's own hold of it: the state the erasure may change,
        and the conversation's spend. An unreadable memory file is not put back by an undo
        (the erasure wrote the demonstration over it, `_restore_memory`)."""
        state = undo.capture(self)
        if self._memory_error is not None:
            del state["_memory"]
        snap = undo.UndoSnapshot(kind, 0.0, state, snapshot_conversation_spend())
        # H1: the tour's progress, put back by « Annuler » but never compared (a tick or a
        # chip after the erasure does not end the offer).
        snap.guide_facts = list(self._guide_facts)
        return snap

    def _undo_arm(self, snap: undo.UndoSnapshot) -> bool:
        """After the erasure: keep `snap` (one at a time) when the erasure changed something,
        with the state as it stands now, which an undo must still find."""
        with self._lock:
            now = undo.capture(self)
            snap.after = {name: now[name] for name in snap.before}
            if snap.after == snap.before:  # nothing was erased: no banner, the former one stays
                return False
            snap.taken_at = self._undo_clock()
            self._undo = snap
        return True

    def _mcp_wanted(self) -> set[str]:
        """Under `_lock`: the MCP servers connected while the brick is wanted (AD-15)."""
        return set(self._mcp_enabled) if "mcp" in self._wanted else set()

    def undo_erase(self) -> str:
        """« Annuler »: puts the session back as before the last erasure, the conversation, the
        bricks, the system prompt and the memory (the model's own cache is not touched). Raises
        `UndoRefused` when there is nothing to undo, when the window (10 s) is over or when
        another action changed the state since, `SendRefused` outside `idle`. Returns the kind
        of erasure undone."""
        self._abandon_prefill()
        with self._memory_lock:
            with self._lock:
                snap = self._undo
                if snap is None or snap.after is None:
                    raise UndoRefused("none")
                if self.state != "idle":
                    raise SendRefused(self._refusal_reason())
                if self._undo_clock() - snap.taken_at > undo.WINDOW_S + undo.GRACE_S:
                    self._undo = None
                    raise UndoRefused("expired")
                now = undo.capture(self)
                if {name: now[name] for name in snap.after} != snap.after:
                    self._undo = None
                    raise UndoRefused("changed")
                self._undo = None
                before = self._mcp_wanted()
                memory_before = list(self._memory)
                for name, value in undo.copy_state(snap.before).items():
                    held = getattr(self, name)
                    if isinstance(held, list) and isinstance(value, list):
                        held[:] = value
                    elif isinstance(held, (set, dict)) and isinstance(value, type(held)):
                        held.clear()
                        held.update(value)
                    else:
                        setattr(self, name, value)
                if snap.guide_facts is not None:
                    self._guide_facts = list(snap.guide_facts)
                after = self._mcp_wanted()
                memory_back = self._memory != memory_before
                restore_conversation_spend(snap.spend)
            if memory_back:
                try:
                    memory_file.write_memory(config.memory_path(), self._memory)
                except OSError as exc:  # the session has it, the file keeps the erased one
                    self._error(
                        Message("memory.error.not_written"), exc, Message("memory.error.unchanged")
                    )
            self._journal().emit("clear_undone", {"kind": snap.kind})
            self._emit_spend_reset(True)
            if memory_back:
                self._emit_memory()
        self._reconfigured(before, after)
        self._emit_guide()  # H1: the tour as it stood before the erasure
        self._settle_local()  # L3
        return snap.kind

    def _emit_spend_reset(self, touched: bool) -> None:
        """V1.3 CAP-3: the bilan's « Cette conversation » restarts with the conversation (reset
        under `_lock` with `_history`, so a turn starting just after keeps its calls); the
        session's column stays (only a relaunch resets it). Emitted when it held something."""
        if touched:
            journal = self._journal()
            emit_spend(
                self.cfg.eur_per_usd,
                lambda spend: journal.emit("consumption_updated", spend),
                self._language,
            )

    # ---------- V1.4 story 4 (CAP-5): compaction and sliding window ----------

    def _overflow_choices(
        self, main: tuple[TurnState, str, list[dict[str, Any]]] | None
    ) -> dict[str, Any]:
        """The main chat's clickable strategies at an overflow (`choices`, empty without an
        exchange or with the short memory off) and the other strategies' texts. Each
        strategy keeps as many recent exchanges as the refused call holds with (rendered
        again, `fits`); the plans are kept for `compact`."""
        plans: dict[str, compaction.Plan] = {}
        if main is not None and "short_memory" in main[0].effective and main[0].history:
            state, message, steps = main
            history = list(state.history)
            n, bound = len(history), self.cfg.compaction_max_tokens
            stub = Exchange("compaction", self._t("session.compaction.request"), "", "")
            stub = stub._replace(summary=True)

            def fits(k: int, compacted: bool) -> bool:
                kept = history[n - k :] if k else []
                if compacted:
                    kept = [stub, *kept]
                recall = self._todos_recall(kept) if WRITE_TODOS in state.tools else None
                fewer = replace(state, history=tuple(kept), todos_recall=recall)
                _, payload = self._render(fewer, message, None, steps)
                if payload["overflow"]:
                    return False
                return not compacted or payload["used"] + bound <= payload["usable"]

            plans = compaction.compaction_plan(n, fits, self.cfg.compaction_keep, True)
        if main is None:  # the sub-agent's or the summary's own: the main card stays
            return {}
        with self._lock:
            self._overflowed = current().turn_id if plans else None
            self._overflow_plans = plans
            history = list(self._history)
        if not plans:
            return {}
        return {
            "choices": [self._choice(plan, history) for plan in plans.values()],
            "other_strategies_text": [
                self._t(f"session.overflow.strategies.{s}")
                for s in _OVERFLOW_STRATEGIES
                if s not in compaction.STRATEGIES
            ],
        }

    def _choice(
        self,
        plan: compaction.Plan,
        history: list[Exchange],
        cleared: compaction.Cleared | None = None,
    ) -> dict[str, Any]:
        """A `CompactionChoice`: its line, with the compaction's estimated duration, or the
        tokens the clearing frees (P6, `cleared`)."""
        key = f"session.overflow.choices.{plan.strategy}"
        saved = None
        if plan.strategy == "compaction":
            duration = self._compaction_duration(history[: plan.removed])
            detail = self._t(key, count=plan.removed, duration=duration)
        elif plan.strategy == compaction.CLEAR_TOOL_RESULTS:
            saved = cleared.saved if cleared is not None else 0
            detail = self._t(key, count=plan.removed, tokens=self._n(saved))
        else:
            detail = self._t(key, count=plan.removed)
        return {
            "strategy": plan.strategy,
            "available": plan.available,
            "count": plan.removed,
            "kept": plan.kept,
            "detail_text": detail,
            "reason_text": self._plan_reason(plan) if plan.reason else None,
        } | ({"saved_tokens": saved} if saved is not None else {})

    def _cleared(self, history: list[Exchange]) -> compaction.Cleared:
        """P6: `history` with the tool results of all but its `compaction_keep` most recent
        exchanges cleared, counted with the session's estimate."""
        return compaction.clear_tool_results(
            history,
            self.cfg.compaction_keep,
            self._t("session.compaction.marker", tokens="{tokens}"),
            lambda text: config.estimate_tokens(text, self.cfg.chars_per_token),
        )

    def _plan_reason(self, plan: compaction.Plan) -> str:
        return self._t(f"session.overflow.choices.unavailable.{plan.reason}")

    def _transcript_labels(self) -> dict[str, str]:
        """The transcript's labels; a tool's and a resource's keep their `{name}` and
        `{chars}` to fill."""
        holes = {"name": "{name}", "chars": "{chars}"}
        return {
            k: self._t(
                f"session.compaction.transcript.{k}",
                **(holes if k in ("tool", "resource") else {}),
            )
            for k in compaction.LABELS
        }

    def _compaction_duration(self, exchanges: list[Exchange]) -> str:
        """« , ≈ 20 s en local »: the transcript read at the measured read rate, then the
        summary's bound at the measured generation rate; empty without both, and in cloud."""
        name = self._model_name
        if self._cloud is not None or name is None:
            return ""
        read, gen = self._read_tps.get(name), self._gen_tps.get(name)
        if not read or not gen:
            return ""
        text = "\n\n".join(compaction.transcript_entries(exchanges, self._transcript_labels()))
        tokens = config.estimate_tokens(text, self.cfg.chars_per_token)
        seconds = math.ceil(tokens / read + self.cfg.compaction_max_tokens / gen)
        return self._t("session.overflow.choices.duration", seconds=self._n(seconds))

    def _emit_compaction_state(self) -> None:
        """`compaction_state`: the strategies of « Compacter ▾ », outside an overflow (keep
        `compaction_keep` exchanges), out of any turn."""
        with self._lock:
            history = list(self._history)
        keep = self.cfg.compaction_keep
        plans = compaction.compaction_plan(len(history), None, keep, False)
        choices = [self._choice(plan, history) for plan in plans.values()]
        cleared = self._cleared(history)  # P6: the first tier, after the two strategies
        plan = compaction.clear_plan(cleared, len(history), keep)
        choices.append(self._choice(plan, history, cleared))
        with scoped(turn_id=None, context_id=None, call_id=None, step_id=None, component=None):
            self._journal().emit("compaction_state", {"choices": choices}, actor="harness")

    def compact(
        self, strategy: str, resend_turn_id: str | None = None, *, by_run: bool = False
    ) -> None:
        """Class (b), V1.4 story 4: applies `strategy` to the main chat's history; from an
        overflow's card (`resend_turn_id`, the refused turn), the refused message is sent
        again alone, as a new turn. Refused outside `idle`, with the short memory off,
        without an exchange, on a stale card or an unavailable choice. The strategy runs on
        the worker, the state `turn` meanwhile (a `send` is refused)."""
        if strategy not in compaction.ALL_STRATEGIES:
            raise SendRefused(Message("session.refused.compact_stale"))
        if resend_turn_id is not None:
            self._wait_mcp_connections()  # never on the worker: the resend's tools
        effective = self._effective()
        with self._memory_lock, self._lock:
            ready = self._run_ready() if by_run else self.state == "idle" and not self.reason_text
            if not ready or self._engine is None:
                raise SendRefused(self._refusal_reason())
            if "short_memory" not in effective:
                raise SendRefused(Message("session.refused.compact_short_memory"))
            if not self._history:
                raise SendRefused(Message("session.refused.compact_empty"))
            message = None
            joined: tuple[Attachment, ...] = ()
            if resend_turn_id is not None:
                last = self._last
                if resend_turn_id != self._overflowed or last is None or last[0] != resend_turn_id:
                    raise SendRefused(Message("session.refused.compact_stale"))
                if strategy not in self._overflow_plans:  # P6: no overflow card offers it
                    raise SendRefused(Message("session.refused.compact_stale"))
                plan = self._overflow_plans[strategy]
                # The raw message (S34: and its resources): the guardrails read them again.
                message, joined = last.message, last.attachments
            else:
                n, keep = len(self._history), self.cfg.compaction_keep
                if strategy == compaction.CLEAR_TOOL_RESULTS:
                    plan = compaction.clear_plan(self._cleared(list(self._history)), n, keep)
                else:
                    plan = compaction.compaction_plan(n, None, keep, False)[strategy]
            if not plan.available:
                raise SendRefused(Message(f"session.overflow.choices.unavailable.{plan.reason}"))
            turn_id = None
            if strategy == "compaction":
                self._turns += 1
                turn_id = f"t{self._turns}"
            cancel = self._cancel = CancelToken()
            self.state, self.reason_text = "turn", self._turn_reason()
        self._emit_state()
        self._abandon_prefill()
        self._executor.submit(self._run_strategy, strategy, plan, message, cancel, turn_id, joined)

    def _run_strategy(
        self,
        strategy: str,
        plan: compaction.Plan,
        message: str | None,
        cancel: CancelToken,
        turn_id: str | None,
        attachments: tuple[Attachment, ...] = (),
    ) -> None:
        """On the worker: the strategy, then the refused message again (`_start`, chained),
        or back to `idle`."""
        resent = False
        try:
            if strategy == "sliding_window":
                applied = self._apply_sliding_window(plan, message is None)
            elif strategy == compaction.CLEAR_TOOL_RESULTS:
                with self._lock:
                    history = list(self._history)
                cleared = self._cleared(history)
                applied = bool(cleared.results)
                if applied:
                    self._apply_clear(cleared, message is None, self._preview_used(0))
            else:
                assert turn_id is not None
                applied = self._run_compaction(turn_id, plan, message is None, cancel)
            if applied and message is not None:
                self._guide_observe(("event", "overflow_resolved"))  # V7
                self._emit_architecture()
                self._start(message, chained=True, attachments=attachments)
                resent = True
        except SendRefused:
            # The model left meanwhile: nothing is sent, and the replay, which holds the
            # history before the strategy, goes (it would bring that history back).
            with self._lock:
                self._last = None
        except Exception as exc:  # noqa: BLE001 - AD-16: the session stays usable
            self._error(
                Message("session.compaction.failed"), exc, Message("session.compaction.unchanged")
            )
        finally:
            if not resent:
                with self._lock:
                    self._cancel = None
                self._set_state(*self._rest_state())
                self._emit_architecture()
                self._refresh_preview()  # with `compaction_state`
            self._emit_attached()  # S34

    def _history_compacted(
        self,
        strategy: str,
        removed: list[Exchange],
        kept: list[Exchange],
        head: list[Exchange],
        forget_last: bool,
    ) -> tuple[list[str], int]:
        """The history becomes `head + kept`; the next call's cache cause is the strategy's
        (never an earlier one: the last structural change); the replay goes when nothing is
        sent again; locally, the documentations read in a removed exchange are unloaded
        (D16-b). Returns the removed turn ids and the preview's tokens before."""
        before = self._preview_used(0)
        with self._lock:
            self._history[:] = [*head, *kept]
            self._cache_cause = strategy
            if forget_last:
                self._last = None
            self._overflowed, self._overflow_plans = None, {}
            if self._cloud is None:
                self._loaded_docs.intersection_update(compaction.kept_docs(kept, self._loaded_docs))
        return [ex.turn_id for ex in removed], before

    def _preview_used(self, default: int) -> int:
        """The preview's tokens for `history_compacted`, `default` if it cannot be rendered:
        the history is rewritten already, a failure here must not report the strategy as
        failed (criterion 9: a failed strategy leaves the history unchanged)."""
        try:
            return int(self._preview_payload()["used"])
        except Exception:  # noqa: BLE001 - the figure only
            return default

    def _apply_sliding_window(self, plan: compaction.Plan, forget_last: bool) -> bool:
        """The `n - kept` oldest exchanges removed, without any call nor turn."""
        with self._lock:
            history = list(self._history)
        cut = len(history) - plan.kept
        removed, kept = history[:cut], history[cut:]
        ids, before = self._history_compacted("sliding_window", removed, kept, [], forget_last)
        after = self._preview_used(before)
        with scoped(turn_id=None, context_id=None, call_id=None, step_id=None, component=None):
            self._journal().emit(
                "history_compacted",
                {
                    "strategy": "sliding_window",
                    "removed_turn_ids": ids,
                    "summary_text": None,
                    "before_tokens": before,
                    "after_tokens": after,
                    "message_text": self._t("session.compaction.removed", count=len(ids)),
                },
                actor="harness",
            )
        return True

    def _apply_clear(
        self,
        cleared: compaction.Cleared,
        forget_last: bool,
        before: int,
        auto: float | None = None,
    ) -> None:
        """P6: the history becomes `cleared`'s, every exchange kept, without any call nor
        turn; the next call's cache cause is `clear_tool_results`. `auto`: the gauge's ratio
        that made the turn clear it by itself (`_auto_clear_tool_results`)."""
        with self._lock:
            self._history[:] = list(cleared.exchanges)
            self._cache_cause = compaction.CLEAR_TOOL_RESULTS
            if forget_last:
                self._last = None
            self._overflowed, self._overflow_plans = None, {}
        told = self._t(
            "session.compaction.cleared", count=cleared.results, tokens=self._n(cleared.saved)
        )
        if auto is not None:
            told += " · " + self._t(
                "session.compaction.auto_cleared",
                percent=self._n(round(auto * 100)),
                threshold=self._n(round(self.cfg.clear_ratio * 100)),
            )
        payload = {
            "strategy": compaction.CLEAR_TOOL_RESULTS,
            "removed_turn_ids": [],  # every exchange stays, only its old results go
            "summary_text": None,
            "before_tokens": before,
            "after_tokens": self._preview_used(before),
            "message_text": told,
        }
        if auto is not None:  # within the turn, before its first call
            self._journal().emit("history_compacted", payload, actor="harness")
            return
        with scoped(turn_id=None, context_id=None, call_id=None, step_id=None, component=None):
            self._journal().emit("history_compacted", payload, actor="harness")

    def _auto_clear_tool_results(self, state: TurnState) -> TurnState:
        """P6 (decision 8): the option ticked, the short memory effective and the gauge at
        `clear_ratio` or more as the turn starts, the old tool results are cleared before
        its first call; otherwise nothing happens."""
        with self._lock:
            on = self._auto_clear
        if not on or "short_memory" not in state.effective or not state.history:
            return state
        cleared = self._cleared(list(state.history))
        if not cleared.results:
            return state
        try:
            gauge_now = self._preview_payload()
        except Exception:  # noqa: BLE001 - no figure, no clearing: the turn goes on
            return state
        usable, used = gauge_now["usable"], gauge_now["used"]
        ratio = used / usable if usable > 0 else float("inf")
        if ratio < self.cfg.clear_ratio:
            return state
        self._apply_clear(cleared, False, int(used), auto=ratio)
        return replace(state, history=cleared.exchanges)

    def _run_compaction(
        self, turn_id: str, plan: compaction.Plan, forget_last: bool, cancel: CancelToken
    ) -> bool:
        """A harness turn (`kind = compaction`): one call of the active model summarizes the
        `n - kept` oldest exchanges; completed, the summary heads the history. Any other
        outcome leaves the history as it was."""
        journal = self._journal()
        started = time.monotonic()
        self._turn_costs, self._turn_impacts, self._turn_call_tokens = [], [], []
        self._turn_summary = new_turn_summary()
        self._call_ids.clear()
        request = self._t("session.compaction.request")
        with self._lock:
            history = list(self._history)
        cut = len(history) - plan.kept
        removed, kept = history[:cut], history[cut:]
        status = "error"
        with scoped(turn_id=turn_id, context_id="main", trigger="user"):
            try:
                self._turn_seq = journal.emit(
                    "turn_started",
                    {
                        "replay_of": None,
                        "message": request,
                        "active_model": self.active_model(),
                        "kind": "compaction",
                    }
                    | self._case_tag(),
                    actor="harness",
                ).seq
                status, summary, dropped = self._summarize(turn_id, removed, cancel)
                if status == "completed":
                    summary = compaction.sectioned(  # P6: goal, decisions, facts, to do
                        summary,
                        {
                            k: self._t(f"session.compaction.sections.{k}")
                            for k in compaction.SECTIONS
                        },
                        self._t("session.compaction.sections.empty"),
                    )
                    head = [Exchange(turn_id, request, summary, "")._replace(summary=True)]
                    ids, before = self._history_compacted(
                        "compaction", removed, kept, head, forget_last
                    )
                    # The exchanges summarized, then those the transcript could not hold.
                    told = self._t("session.compaction.summarized", count=len(ids) - dropped)
                    if dropped:
                        told += " · " + self._t("session.compaction.dropped", count=dropped)
                    journal.emit(
                        "history_compacted",
                        {
                            "strategy": "compaction",
                            "removed_turn_ids": ids,
                            "summary_text": summary,
                            "before_tokens": before,
                            "after_tokens": self._preview_used(before),
                            "message_text": told,
                        },
                        actor="harness",
                    )
            except Exception as exc:  # noqa: BLE001 - AD-16
                status = "error"
                self._error(
                    Message("session.compaction.failed"),
                    exc,
                    Message("session.compaction.unchanged"),
                )
            finally:
                journal.emit(
                    "turn_ended",
                    {"status": status, "duration_ms": _ms(time.monotonic() - started)}
                    | self._turn_cost()
                    | self._turn_impact()
                    | {"summary": self._turn_summary_payload()},
                )
        return status == "completed"

    def _summarize(
        self, turn_id: str, exchanges: list[Exchange], cancel: CancelToken
    ) -> tuple[str, str, int]:
        """The summary call: `content/prompts/compaction.md` as its system message, the
        transcript of `exchanges` (masked texts of the history, the oldest dropped from the
        transcript when it does not hold), no tools, no reasoning, no hook, its output
        bounded to `compaction_max_tokens`. Locally, the main context's engine state is
        saved and restored around it, as the RAG workshop does. Returns `(status, text,
        dropped)`, `dropped` the oldest exchanges left out of the transcript."""
        entries = compaction.transcript_entries(exchanges, self._transcript_labels())
        prompt = config.content_file("prompts/compaction.md", self._language)
        instruction = prompt.read_text(encoding="utf-8").strip()
        bound = self.cfg.compaction_max_tokens
        call_id = f"{turn_id}.main.c1"
        owner = ("short_memory", compaction.COMPONENT)
        with scoped(
            call_id=call_id,
            step_id=f"{turn_id}.main.s1",
            brick="short_memory",
            component=compaction.COMPONENT,
        ):
            while True:
                system = Part(SegmentKind.SYSTEM_PROMPT, instruction, *owner)
                asked = Part(SegmentKind.HISTORY, "\n\n".join(entries), *owner)
                messages = [
                    {"role": "system", "content": [system]},
                    {"role": "user", "content": [asked]},
                ]
                rendered, payload = self._render_summary(messages, call_id, bound)
                if not payload["overflow"] or len(entries) <= 1:
                    break
                entries = entries[1:]  # the oldest leaves the transcript, not the history
            self._journal().emit("context_rendered", payload)
            if payload["overflow"]:
                self._emit_overflow(payload, getattr(rendered, "raw_total", None))
                return "overflow", "", 0
            dropped = len(exchanges) - len(entries)
            if self._cloud is None:
                saved = self._save_main_state()
                try:
                    out = self._call_model(rendered, cancel, (), bound)
                finally:
                    self._lab_restore(saved, "compaction")
            else:
                out = self._call_model(rendered, cancel, (), bound)
        text = (out.text or "").strip()
        if out.status in ("completed", "limit") and text:
            return "completed", text, dropped
        return (out.status if out.status in ("cancelled", "limit") else "error"), "", 0

    def _render_summary(
        self, messages: list[dict[str, Any]], call_id: str, reserve: int
    ) -> tuple[RenderedContext | RenderedChat, dict[str, Any]]:
        """The summary call's context and gauge, as `_render` does for a turn's call."""
        assert self._engine is not None and self._caps is not None and self._labels is not None
        if self._cloud is None:
            meta = self._engine.metadata()
            template_vars: dict[str, Any] = {}
            if self._caps.reasoning_variable:
                template_vars[self._caps.reasoning_variable] = False
            rendered = render_context(
                self._engine,
                self._caps.chat_template or "",
                messages,
                call_id=call_id,
                special_tokens=meta.special_tokens,
                bos_token=meta.bos_token,
                eos_token=meta.eos_token,
                add_generation_prompt=True,
                **template_vars,
                lang=self._language,
            )
            payload = gauge(
                rendered.segments,
                window=self._window,
                reserve=reserve,
                near_limit_ratio=self.cfg.near_limit_ratio,
                clear_ratio=self.cfg.clear_ratio,  # P6: the first tier
                labels=self._labels,
                window_source=self._window_source,
                categories=self._categories(),
            )
            return rendered, payload
        entry, content = self._cloud, self._cloud_content
        assert content is not None
        chat = render_chat_body(
            messages,
            None,
            call_id=call_id,
            fields=chat_fields(entry, reserve, reasoning=False),
            markers=self.cfg.cloud_markers,
            estimate=lambda text: config.estimate_tokens(text, self.cfg.chars_per_token),
            provider_label_text=content.provider_segment_text,
            lang=self._language,
            api=entry.api,
        )
        payload = self._chat_gauge(chat, round(chat.raw_total * self._ratio), "estimate", reserve)
        return chat, payload

    def clear_cache(self) -> None:
        """V1.3 story 3 (CAP-4), class (b): the local engine's context memory emptied, the
        model and the conversation kept. The next call writes everything, cause
        `cache_cleared` (`_check_reuse`). Refused outside `idle` and in cloud (a provider's
        cache does not purge). The clear runs on the worker, queued under the locks `_start`
        takes: after a prefill or a workshop call still running, before any turn sent from
        now (never while the engine generates)."""
        with self._memory_lock, self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            if self._cloud is not None:
                raise SendRefused(Message("session.refused.cache_cloud"))
            clear = getattr(self._engine, "clear_cache", None)
            if clear is None:
                raise SendRefused(Message("session.refused.cache_unsupported"))
            done = self._executor.submit(self._run_clear_cache, clear)
        self._abandon_prefill()  # a prefill running stops at its next batch, then the clear
        done.result()

    def _run_clear_cache(self, clear: Callable[[], bool]) -> None:
        """On the worker: `clear_cache` of the engine, then the main context's ids it holds
        (none). Raises `SendRefused` with the reason when it could not."""
        try:
            cleared = clear()
        except Exception as exc:  # noqa: BLE001 - AD-16: a server without the slots API
            raise SendRefused(Message("session.refused.cache_failed", cause=str(exc))) from exc
        with self._lock:
            self._cache_evicted = None
            # Refused: the engine's memory is unknown (its ids forgotten), never compared.
            self._main_cache = [] if cleared else None
            self._cache_cleared = cleared
            self._cag_forget()  # V1.2 story 10: its state too
        if not cleared:
            raise SendRefused(Message("session.refused.cache_unsupported"))
        self._guide_observe(("event", "cache_cleared"))  # V7

    # ---------- languages (1/5, AD-19) ----------

    def _conversation_started(self) -> bool:
        """Under `_lock`: something of the conversation is in the context (its exchanges,
        a documentation or a skill loaded, the global memory it read): no change of language."""
        return bool(
            self._history
            or self._loaded_docs
            or self._loaded_skills
            or self._memory_snapshot is not None
        )

    @property
    def language(self) -> str:
        """The session's language (languages 3/5): what every content loader is given."""
        return self._language

    def language_state(self) -> dict[str, Any]:
        """`/api/state`: the language, the languages offered (each written in itself), and
        whether the conversation locks the choice."""
        with self._lock:
            language, locked = self._language, self._conversation_started()
        return {
            "language": language,
            "languages": [
                {"id": lang, "label": config.LANGUAGE_LABELS[lang]} for lang in config.LANGUAGES
            ],
            "language_locked": locked,
        }

    def ui_texts(self) -> dict[str, Any]:
        """`GET /api/ui_texts` (languages 2/5): the interface's texts in the session's
        language, each key a translation lacks in French; an invalid translation is traced
        (`harness_error`), then French answers. A French file that cannot be read gives no
        texts, traced: the page stays in the French of its HTML."""
        with self._lock:
            language, texts = self._language, self._ui_texts
        if texts is None:
            try:
                texts = self._localized(load_ui_texts)
            except Exception as exc:  # noqa: BLE001 - AD-19: traced, never fatal
                self._error(
                    Message("session.content.ui_invalid.message"),
                    exc,
                    Message("session.content.ui_invalid.effect"),
                )
                return {"language": language, "texts": {}}
            with self._lock:
                if self._language == language:
                    self._ui_texts = texts
        return {"language": language, "texts": texts}

    def set_language(self, language: str) -> None:
        """Class (b): saves `language` in `settings.json`, then reads again every text sent
        to the model in it. `SendRefused` outside `idle` or once the conversation is not
        empty, with the reason in French (and in the current language)."""
        language = config.as_language(language)
        with self._memory_lock:  # no turn starts before the texts are read again
            with self._lock:
                if self.state != "idle":
                    raise SendRefused(self._refusal_reason())
                if self._conversation_started():
                    raise SendRefused(_language_locked_reason(self._language))
                if language == self._language:
                    return
                self._undo = None  # D2: the snapshot holds the former language's texts
                old_default = self._default_prompt
                old_demo = list(self._memory_content.demo) if self._memory_content else None
            try:
                config.save_setting("language", language)
            except OSError as exc:
                raise SendRefused(
                    Message(
                        "session.language.not_saved",
                        path=config.settings_path(),
                        cause=exc.strerror or exc,
                    )
                ) from None
            with self._lock:
                self._language = language
                self._close_aux_engines()  # L2: still `idle`, no call is using them
                self._ui_texts = None  # never the former language's under the new code
                self._cag_forget()  # V1.2 story 10: another corpus
                if hasattr(self._engine, "language"):  # a served engine's own traces
                    self._engine.language = language
                if self._local_target and hasattr(self._local_target.engine, "language"):  # L3
                    self._local_target.engine.language = language
            config.clear_content_caches()
            self._load_messages()  # languages (5/5): traced once, in the new language
            self._reload_texts()
            if "rag" in self._bricks:  # languages (4/5): the new language's index and corpus
                self._rag_refresh()
            with self._lock:  # what the last `send` froze: the new default is no change
                if self._sent[1] == old_default:
                    self._sent = (self._sent[0], self._default_prompt, *self._sent[2:])
                restart = [s for s in self._mcp_conns if self._mcp_servers[s].url is None]
            self._demo_memory_in(old_demo)
        journal = self._journal()
        # Before the event, on which an open page reads its state again.
        self._languages.append((journal.last_seq() + 1, language))
        journal.emit("language_changed", {"language": language})
        # V1.2 story 20: the exposed tools were described in the former language.
        self._rag_mcp_halt(Message("session.rag_mcp.stopped_language"))
        self._emit_state()  # `language` in the session's state
        # Story 6 of 2026-09-30: reconnected in the language (`mcp_lab_closed{language}`).
        self._mcp_lab_drop(wait=False, cause="language")
        for server_id in restart:  # the local server describes its tools in the language
            self._mcp_disconnect(server_id)
            self._mcp_connect(server_id)
        self._emit_bricks()
        self._load_scenarios()  # `scenario_changed`
        self._emit_memory()
        self._emit_architecture()
        if "rag" in self._bricks:
            self._executor.submit(self._rag_follow_language)
        self._refresh_preview()

    def _rag_follow_language(self) -> None:
        """Languages (4/5), on the worker (after a load in progress, before any turn): the
        embedding model and its connection to the former language's index are released,
        then loaded again on the new language's index when the brick is wanted and its
        index is there (else the card says why, and offers « Construire l'index »)."""
        with self._lock:
            loaded = self._embedder is not None
        if loaded:
            self._release_embedder()
        self._request_rag_sync()
        self._emit_bricks()
        self._emit_architecture()

    def _reload_texts(self) -> None:
        """Every text read from `content/` at launch, read again in the new language. A
        file that cannot be read in any language keeps the text read before (its error was
        traced at launch)."""

        def again(load: Callable[..., Any], *args: Any) -> Any:
            try:
                return self._localized(load, *args)
            except Exception as exc:  # noqa: BLE001 - AD-19: traced, the text read before stays
                self._error(
                    Message("session.language.both_invalid.message", lang=self._language),
                    exc,
                    Message("session.language.both_invalid.effect"),
                )
                return None

        for brick_id in self._bricks:
            if (brick := again(load_brick_content, brick_id)) is not None:
                self._content[brick_id] = brick
        loaders: dict[str, tuple[str, Callable[..., Any], tuple[Any, ...]]] = {
            "tools": ("_tools_content", load_tools_content, ()),
            "mcp": ("_mcp_content", load_mcp_content, ()),
            "skills": ("_skills_content", load_skills_content, (self._skill_ids(),)),
            "hooks": ("_hooks_content", load_hooks_content, (self._hook_ids(),)),
            "subagent": ("_subagent_content", load_subagent_content, ()),
            "compression": ("_compression_content", load_compression_content, ()),
            "global_memory": ("_memory_content", memory_file.load_memory_content, ()),
            "rag": ("_rag_content", load_rag_content, ()),
            "system_prompt": ("_default_prompt", load_default_system_prompt, ()),
        }
        for brick_id, (attribute, load, args) in loaders.items():
            if brick_id in self._bricks and (text := again(load, *args)) is not None:
                setattr(self, attribute, text)
        if "subagent" in self._bricks:
            self._load_agent_roles()
        # Languages (2/5): the interface's texts, in the new language for the reloaded page
        # (`None`, read again at its request, when neither file can be read).
        self._ui_texts = again(load_ui_texts)
        # Languages (3/5): what the session keeps of a loaded model, in the new language (the
        # programme is read again by `set_language`, `read_file` reads `_language` at each call).
        if self._cloud_content is not None and (cloud := again(load_cloud_content)) is not None:
            self._cloud_content = cloud
        if self._labels is not None and (labels := again(load_labels)) is not None:
            self._labels = labels

        # The same tools, described again: only values change, never the registry's names.
        self._registry.content = self._tools_content
        self._registry.replace(self._harness_tools())

    def _demo_memory_in(self, old_demo: list[str] | None) -> None:
        """Under `_memory_lock`: a global memory that is the demonstration in the former
        language becomes the new language's; one the user or the model wrote stays as is."""
        content = self._memory_content
        if old_demo is None or content is None or content.demo == old_demo:
            return
        with self._lock:
            entries, error_text = list(self._memory), self._memory_error
        if error_text is not None or not memory_file.is_demo(entries, old_demo):
            return
        if config.memory_path().exists():
            self._restore_memory()  # the file is written again, as by « Réinitialiser »
            return
        with self._lock:  # H5: the demonstration, still not written until a change
            self._memory = memory_file.demo_entries(content.demo, memory_file.now())

    # ---------- scenarios and reset (story 10, AD-19, FR-38, FR-39) ----------

    def _scenario_known(self) -> dict[str, set[str]]:
        """The ids the scenarios file may name (checked by `load_scenarios`)."""
        return {
            "bricks": set(self._bricks),
            "tools": {
                n
                for n in self._registry.names
                if (spec := self._registry.get(n)).source != "harness" and not spec.is_mcp
            }
            | {TODOS},
            "mcp_servers": set(self._mcp_servers),
            "skills": set(self._skill_ids()),
            "hooks": set(self._hook_ids()),
            # V7: what only the guided tour's steps name.
            "harness_tools": {LOAD_TOOL_DOC, LOAD_SKILL, REMEMBER, DELEGATE, WRITE_TODOS},
            "guardrails": {"toxicity", "pii", "injection"},
        }

    def _load_scenarios(self) -> None:
        """AD-19: an invalid file gives `harness_error` and an empty programme, never a crash."""
        known = self._scenario_known()
        try:
            self._scenarios = self._localized(load_scenarios, known)
        except Exception as exc:  # noqa: BLE001
            self._error(
                Message("session.content.scenarios_invalid.message"),
                exc,
                Message("session.content.scenarios_invalid.effect"),
            )
        self._emit_scenario()

    def _fill(self, text: str) -> str:
        """Story 16: a French text with the reranking's figures, `{candidates}` and `{keep}`
        (`[rag] rerank_candidates`, `[rag] top_k`), never written in hard in `content/`."""
        return text.replace("{candidates}", str(self.cfg.rag_rerank_candidates)).replace(
            "{keep}", str(self.cfg.rag_top_k)
        )

    def _explanation(self, content: BrickContent | None) -> list[str | list[str] | dict[str, Any]]:
        def filled(block: str | list[str]) -> str | list[str]:
            return [self._fill(t) for t in block] if isinstance(block, list) else self._fill(block)

        return [
            {
                "title_text": self._fill(block.title_text),
                "blocks": [filled(b) for b in block.blocks],
                "fold": block.fold,
            }
            if isinstance(block, ExplanationSection)
            else filled(block)
            for block in (content.explanation_text if content else [])
        ]

    def _progress(self) -> dict[str, Any]:
        """H2: the chosen journey (`full` when unknown, e.g. after a change of content) and the
        scenarios done that the programme still knows, in the programme's own order."""
        with self._lock:
            journey, done = self._journey, set(self._done)
        scenarios = self._scenarios
        if scenarios is None:
            return {"journey": FULL_JOURNEY, "done": []}
        if journey != FULL_JOURNEY and journey not in scenarios.journeys:
            journey = FULL_JOURNEY
        return {"journey": journey, "done": [i for i in scenarios.scenarios if i in done]}

    def session_memo(self, lang: str | None = None) -> tuple[str, str]:
        """Lot H (H5): `(file name, Markdown)` of the session memo, in `lang` (the session's
        when absent or unknown). Built from the session's progress, the programme's own texts
        and the spend; it reads no conversation, setting nor key, and writes nothing."""
        lang = lang if lang in config.LANGUAGES else self._language
        scenarios = self._scenarios
        if lang != self._language:  # the programme in the asked language, else the session's
            try:
                scenarios = load_scenarios(self._scenario_known(), lang=lang)
            except Exception:  # noqa: BLE001 - the memo is never refused for a translation
                scenarios = self._scenarios
        progress = self._progress()
        done_ids = progress["done"]
        done = [scenarios.scenarios[i] for i in done_ids if scenarios and i in scenarios.scenarios]
        journey = progress["journey"]
        in_journey: list[str] = []
        if scenarios is not None:
            if journey in scenarios.journeys:
                in_journey = list(scenarios.journeys[journey].scenarios)
            else:
                in_journey = [i for m in scenarios.program for i in m.scenarios]
        brick_ids = list(dict.fromkeys(b for s in done for b in s.bricks))

        def label(brick_id: str) -> str:
            if lang == self._language:
                return self._label(brick_id)
            try:
                return load_brick_content(brick_id, lang).label_text
            except Exception:  # noqa: BLE001
                return self._label(brick_id)

        try:
            terms = glossary.load_terms(lang)
        except (glossary.GlossaryError, OSError, ValueError):
            terms = glossary.load_terms(config.DEFAULT_LANGUAGE)
        today = datetime.date.today()
        data = memo_md.MemoData(
            day=today,
            journey_title=(
                scenarios.journeys[journey].title_text
                if scenarios is not None and journey in scenarios.journeys
                else msg("session.memo.journey_full", lang)
            ),
            journey_done=len([i for i in in_journey if i in done_ids]),
            journey_total=len(in_journey),
            done_titles=[s.title_text for s in done],
            brick_labels=[label(b) for b in brick_ids],
            instruction_texts=[s.visible_text for s in done],
            consumption=self.consumption(),
        )
        return memo_md.filename(today, lang), memo_md.build_memo(data, terms, lang)

    def restore_progress(self, journey_id: str, done: list[str]) -> None:
        """Class (a), H2: the progress the learner's browser kept, given back at the page load.
        Tolerant: an unknown journey becomes the full programme, unknown scenarios are dropped
        (the content may have changed since)."""
        scenarios = self._scenarios
        known = scenarios.scenarios if scenarios is not None else {}
        journeys = scenarios.journeys if scenarios is not None else {}
        journey = journey_id if journey_id in journeys else FULL_JOURNEY
        ids = list(dict.fromkeys(i for i in done if i in known))
        with self._lock:
            if (journey, ids) == (self._journey, self._done):
                return
            journey_changed = journey != self._journey
            self._journey, self._done = journey, ids
        self._emit_scenario(refresh=True)
        if journey_changed:
            self._emit_bricks()  # K7: `first_module` follows the path shown

    def set_journey(self, journey_id: str) -> None:
        """Class (a), H2: the journey the picker offers; `KeyError` if unknown. A reset keeps
        it, and the scenarios done."""
        scenarios = self._scenarios
        if journey_id != FULL_JOURNEY and (
            scenarios is None or journey_id not in scenarios.journeys
        ):
            raise KeyError(journey_id)
        with self._lock:
            if journey_id == self._journey:
                return
            self._journey = journey_id
        self._emit_scenario(refresh=True)
        self._emit_bricks()  # K7: `first_module` follows the path shown

    def _progress_turn(self) -> None:
        """H2: a turn completed in the active scenario makes it done (once)."""
        with self._lock:
            active = self._active_scenario
            if active is None or active in self._done:
                return
            self._done.append(active)
        self._emit_scenario(refresh=True)

    def _emit_scenario(self, *, refresh: bool = False) -> None:
        """`refresh` (lot E, E5): the same scenario, its unavailable bricks read again after a
        model load; not a launch."""
        program = self._scenarios.payload(self._fill) if self._scenarios else EMPTY_PROGRAM
        with self._lock:
            active = self._active_scenario
        self._journal().emit(
            "scenario_changed",
            {
                "program": program,
                "progress": self._progress(),
                "modules_done": self._modules_done(),  # K7: read by the harness map
                "active": active,
                "unavailable": self._scenario_unavailable(),
                "refresh": refresh,
            },
        )

    def _scenario_unavailable(self) -> list[dict[str, str]]:
        """Lot E (E5): the active scenario's bricks the active model cannot offer (a
        capability it lacks), each with its reason: said at the launch, and again after a
        model change. Empty with no scenario, or no model active (the composer says why)."""
        with self._lock:
            active = self._active_scenario
        scenario = self._scenarios.scenarios.get(active) if self._scenarios and active else None
        if scenario is None or self._caps is None:
            return []
        unavailable = []
        for brick_id in scenario.bricks:
            reason = self._capability_reason(brick_id)
            if reason is not None:
                unavailable.append(
                    {"brick": brick_id, "label_text": self._label(brick_id), "reason_text": reason}
                )
        if (need := self._model_need_unavailable(scenario)) is not None:
            unavailable.append(need)
        return unavailable

    def _model_need_unavailable(self, scenario: Any) -> dict[str, str] | None:
        """K5: the entry for a scenario that needs a cloud model (`model_need`) the active
        model is not (local, or a cloud model without declared prices), else `None`. It
        sits beside the bricks' entries, under the pseudo brick `_model`."""
        need = scenario.model_need
        if need is None:
            return None
        with self._lock:  # set together with `_engine` and `_caps` by a load
            cloud = self._cloud
        if cloud is None:
            key = "local_priced" if need == "cloud_priced" else "local"
        elif need == "cloud_priced" and cloud.pricing is None:
            key = "unpriced"
        else:
            return None
        return {
            "brick": "_model",
            "label_text": self._t(f"session.scenario.k5_label_{need}"),
            "reason_text": self._t(f"session.scenario.k5_reason_{key}"),
        }

    def launch_scenario(self, scenario_id: str) -> None:
        """Class (b): empties the conversation, applies the launch configuration, then the
        scenario's. `KeyError` if unknown, `SendRefused` outside `idle`."""
        scenario = self._scenarios.scenarios.get(scenario_id) if self._scenarios else None
        if scenario is None:
            raise KeyError(scenario_id)

        def apply() -> None:
            self._wanted = set(scenario.bricks)
            if scenario.tools is not None:
                self._tools_enabled = set(scenario.tools)
            if scenario.mcp_servers is not None:
                self._mcp_enabled = set(scenario.mcp_servers)
            if scenario.skills is not None:
                self._skills_enabled = set(scenario.skills)
            if scenario.hooks is not None:
                self._hooks_enabled = set(scenario.hooks)
            self._mcp_lazy = scenario.mcp_lazy
            self._skills_history = False  # G7: a scenario starts from the default placement
            self._rag_rerank = scenario.rag_rerank  # story 16
            self._trap_document = scenario.trap_document  # E1

        self._reconfigure(scenario_id, apply, restore_memory=scenario.restore_memory)

    def reset(self) -> bool:
        """Class (b): back to the launch state: bare LLM, no turn, no scenario. Lot 4 of
        2026-10-04 (AD-27): the MCP workshop's connection closed too, its series forgotten.
        Returns whether « Annuler » can put it back (D2)."""

        # V1.2 story 5: the workshop's questions, read by `follow_up`, are forgotten too.
        def apply() -> None:
            self._rag_lab_asked.clear()
            self._close_aux_engines()  # L2: in `idle`, no call is using them
            self._reset_subagent()  # L3: as at launch, the target of the settings
            self._permission_rules = self._provided_rules  # decision 7: the rules shipped
            # S11: the learner's text, forgotten before `harness_reset` tells the pages.
            self._layers.forget()

        snap = self._reconfigure(None, apply, undo_kind="reset")
        self._mcp_lab_reset()
        undoable = snap is not None and self._undo_arm(snap)
        self._settle_local()  # L3
        return undoable

    def _reconfigure(
        self,
        scenario_id: str | None,
        apply: Callable[[], None],
        *,
        restore_memory: bool = False,
        undo_kind: str | None = None,
    ) -> undo.UndoSnapshot | None:
        """One `bricks_changed`, one `architecture_changed`, one preview; MCP servers
        connect or close on the difference only (AD-15). The reset, and a scenario that
        declares `restore_memory` (story 21), restore the demonstration memory. E122: a
        prefill of the former configuration stops; a scenario asks for its own, started
        once its MCP connections ended (`_maybe_prefill`)."""
        self._abandon_prefill()
        with self._memory_lock:  # no turn starts before the memory is restored
            with self._lock:
                if self.state != "idle":
                    raise SendRefused(self._refusal_reason())
                before = set(self._mcp_enabled) if "mcp" in self._wanted else set()
                # D2: the state before the reset, in the reset's own hold of the lock.
                snap = self._undo_capture(undo_kind) if undo_kind else None
                self._clear_conversation()
                self._apply_launch_config()
                apply()
                after = set(self._mcp_enabled) if "mcp" in self._wanted else set()
                self._active_scenario = scenario_id
                self._guide_facts = []  # H1: each launch, and the reset, restart the tour
                spend_reset = reset_conversation_spend(self.cfg.eur_per_usd)
            journal = self._journal()
            journal.emit("conversation_cleared" if scenario_id else "harness_reset", {})
            self._emit_spend_reset(spend_reset)
            if scenario_id is None or restore_memory:  # FR-39; story 21, a module's start
                self._restore_memory()
        self._reconfigured(before, after)
        if scenario_id is not None:
            with self._lock:
                self._prefill_pending = scenario_id
            self._maybe_prefill()
        return snap

    def _clear_conversation(self) -> None:
        """Under `_lock`: the conversation emptied, as a reset does."""
        self._history.clear()
        self._loaded_docs.clear()
        self._loaded_skills.clear()
        self._todos = []  # P1
        self._last = None  # nothing left to replay (story 9b)
        self._memory_snapshot = None  # N1: the next conversation reads it again
        self._cache_cause = "reset"
        self._overflowed, self._overflow_plans = None, {}  # V1.4 story 4

    def _reconfigured(self, before: set[str], after: set[str]) -> None:
        """After a configuration changed: the scenario, the MCP connections on the
        difference only (AD-15), the loads, the schema, the preview."""
        self._emit_scenario()
        for server_id in sorted(before - after):
            self._mcp_disconnect(server_id)
        for server_id in sorted(after - before):
            self._mcp_connect(server_id)
        self._request_rag_sync()  # story 15: loaded or released as the brick is now wanted
        self._request_compression_sync()  # story 20: the same for Headroom
        self._resume_mcp_lists()  # S34: those the trapped document held
        self._emit_bricks()
        self._emit_architecture()
        self._executor.submit(self._emit_preview)  # the scenario's preview, before its prefill

    # ---------- V1.5 story 4 (CAP-4): an agent cases' run ----------

    def _run_ready(self) -> bool:
        """Under `_lock`: a run's own intention (`by_run`) is accepted at rest of that run."""
        return self.state == "agent_eval" and self._eval_run is not None

    def _rest_state(self) -> tuple[str, str | None]:
        """Where a turn or a strategy goes back: `agent_eval` during a run, else `idle`."""
        if self._eval_run is not None:
            return "agent_eval", Message("session.state.agent_eval")
        return "idle", None

    def _turn_reason(self) -> str:
        if self._eval_run is not None:
            return Message("session.state.agent_eval")
        return _TURN_FR

    def _case_tag(self) -> dict[str, str]:
        """The `turn_started` labels of a turn an agent case started; `{}` otherwise."""
        run = self._eval_run
        if run is None or run.case_tag is None:
            return {}
        return {"case_id": run.case_tag, "run_id": run.run_id}

    def _end_eval_run(self) -> None:
        """The run is over: the session back to `idle`."""
        with self._lock:
            self._eval_run = None
            self.state, self.reason_text = "idle", None
        self._emit_state()
        self._guide_observe(("event", "eval_run_ended"))  # V7

    # ---------- lot H (H1): the guided tour, without any model ----------

    def _guide_steps(self) -> tuple[str | None, list[Any]]:
        """The active scenario and its steps (empty without any)."""
        with self._lock:
            active = self._active_scenario
        scenario = self._scenarios.scenarios.get(active) if self._scenarios and active else None
        return active, list(scenario.guide_steps or []) if scenario else []

    def _guide_awaits(self, moment: str) -> bool:
        """Under `_lock`: the current step waits for `moment` (« Videz la conversation »)."""
        active = self._active_scenario
        scenario = self._scenarios.scenarios.get(active) if self._scenarios and active else None
        steps = (scenario.guide_steps if scenario else None) or []
        return guide.waits_for(moment, [s.done_when for s in steps], self._guide_facts)

    def _guide_restart(self) -> None:
        """Under `_lock`: the tour from its first step, the bricks as they stand (the last
        `bricks` fact kept, so `brick_off` still sees them and `prompt_changed` counts from
        here, as after a launch)."""
        last = next((f for f in reversed(self._guide_facts) if f[0] == "bricks"), None)
        self._guide_facts = [last] if last is not None else []

    def _guide_observe(
        self, fact: guide.Fact, *, force: bool = False, scenario_id: str | None = None
    ) -> None:
        """A fact for `guide.evaluate`, then the state again. An agent cases' run changes the
        configuration on its own: nothing it does checks a step. A `bricks` fact equal to the
        last one recorded adds nothing (the cards are emitted often). `force`: emitted even
        when unchanged (a box the learner unticked, that the session ticks again).
        `scenario_id`: the one the page was showing; `KeyError` once another is launched."""
        with self._lock:
            if scenario_id is not None and scenario_id != self._active_scenario:
                raise KeyError(scenario_id)
            if self._eval_run is not None:
                return
            if fact[0] == "bricks":
                last = next((f for f in reversed(self._guide_facts) if f[0] == "bricks"), None)
                if last == fact:
                    return
            self._guide_facts.append(fact)
        self._emit_guide(force=force)

    def guide_payload(self) -> dict[str, Any]:
        """`guide_changed`: the setting, the scenario, each step done or not, the current one."""
        active, steps = self._guide_steps()
        with self._lock:
            enabled, facts = self._guide_enabled, list(self._guide_facts)
            # V9: a run of agent cases has no scenario while it lasts; the tour, which nothing
            # it does can check, stays as it was (the page Évaluation reads it then).
            if self._eval_run is not None and self._guide_emitted is not None:
                return self._guide_emitted | {"enabled": enabled}
        conditions = [s.done_when for s in steps]
        done = guide.evaluate(conditions, facts)
        missed = guide.missed(conditions, facts)  # V7: the last turn went without the tool
        return {
            "enabled": enabled,
            "scenario": active,
            "steps": [
                {"done": d} | ({"missed": True} if i == missed else {}) for i, d in enumerate(done)
            ],
            "current": guide.current(done),
        }

    def _emit_guide(self, *, force: bool = False) -> None:
        """`guide_changed` when the state changed (or `force`); never tied to a turn."""
        with self._guide_lock:
            payload = self.guide_payload()
            if payload == self._guide_emitted and not force:
                return
            self._guide_emitted = payload
            self._journal().emit("guide_changed", payload, scope=TraceScope())

    def set_guide_enabled(self, enabled: bool) -> None:
        """Class (a): « Parcours guidé » in « ⋯ », or « Masquer le parcours »; kept by a reset."""
        with self._lock:
            self._guide_enabled = enabled
        self._emit_guide()

    def trainer_mode(self) -> bool:
        """Lot H (H4): whether the trainer mode is on (`/api/state`, the « ⋯ » checkbox)."""
        with self._lock:
            return self._trainer_mode

    def set_trainer_mode(self, enabled: bool) -> None:
        """Class (a), H4: « Mode formateur » in « ⋯ »; `trainer_mode_changed` once per change,
        none for the value already held; kept by a reset."""
        with self._lock:
            if enabled == self._trainer_mode:
                return
            self._trainer_mode = enabled
        self._journal().emit("trainer_mode_changed", {"enabled": enabled}, scope=TraceScope())

    def _guide_step(self, step: int, scenario_id: str | None) -> tuple[str, Any, int]:
        """The active scenario's id, its step `step` and the number of steps; `KeyError`
        without a scenario or such a step, or when the page's `scenario_id` is not the active
        one (launched while an action was under way: its step is not the one meant)."""
        active, steps = self._guide_steps()
        if active is None or not 0 <= step < len(steps) or scenario_id not in (None, active):
            raise KeyError(step)
        return active, steps[step], len(steps)

    def guide_mark(self, step: int, done: bool, scenario_id: str | None = None) -> None:
        """Class (a): a step ticked or unticked by hand. `KeyError` on an unknown step, or one
        of a scenario left since."""
        self._guide_step(step, scenario_id)
        # Always emitted: an untick the session overrides (a turn, a brick still off) must
        # reach the page, whose box was unticked locally.
        self._guide_observe(("mark", step, done), force=True, scenario_id=scenario_id)

    def guide_signal(self, condition: str, scenario_id: str | None = None) -> None:
        """Class (a): a condition only the page sees (`prompt_filled:i`, `compare_opened`).
        `ValueError` on any other condition."""
        name, _ = guide.parse(condition, guide.CONDITIONS)
        if name not in guide.FRONT_CONDITIONS:
            raise ValueError(condition)
        self._guide_observe(("signal", condition), scenario_id=scenario_id)

    def guide_do(self, step: int, scenario_id: str | None = None) -> None:
        """Class (a): « Faire cette étape », once the page ran the existing intention (send,
        brick, prompt, replay) and it was accepted: the Journal says the step was done for the
        learner. A step the session cannot see done (reading, unfolding, filling the field,
        opening the comparison) is checked here. No model call, nor cache, spend or counter.
        `KeyError` on an unknown step, or one of a scenario left since."""
        active, target, total = self._guide_step(step, scenario_id)
        scenario = self._scenarios.scenarios[active] if self._scenarios else None
        texts = (scenario.do_steps_text if scenario else None) or []
        text = texts[step] if step < len(texts) else ""
        self._journal().emit(
            "guide_action",
            {
                "scenario": active,
                "step": step,
                "message_text": Message(
                    "session.guide.done_for_you", n=step + 1, total=total, step=text
                ),
            },
            scope=TraceScope(actor="user", trigger="user"),
        )
        name, _ = guide.parse(target.done_when, guide.CONDITIONS)
        if name in guide.NON_BLOCKING:
            self._guide_observe(("mark", step, True), scenario_id=active)

    def system_prompt_state(self) -> tuple[str, bool]:
        """The system prompt of the next turn, and whether it is the default one."""
        with self._lock:
            custom, default = self._custom_prompt, self._default_prompt
        return (custom or default), custom is None

    def brick_label(self, brick_id: str) -> str:
        """A brick's label in the session's language (its id when unknown)."""
        return self._label(brick_id)

    def brick_catalog(self) -> list[tuple[str, str, str]]:
        """U7: every brick's id, label and category, by category (prompt, context, harness)."""
        order = {"prompt": 0, "context": 1, "harness": 2}
        rows = [(b.id, self._label(b.id), b.category) for b in self._bricks.values()]
        return sorted(rows, key=lambda row: order.get(row[2], len(order)))

    def case_config_snapshot(self) -> CaseConfigSnapshot:
        """The configuration a run restores at its end, frozen; in `agent_eval` only."""
        with self._lock:
            if not self._run_ready():
                raise SendRefused(self._refusal_reason())
            return CaseConfigSnapshot(
                wanted=frozenset(self._wanted),
                tools=frozenset(self._tools_enabled),
                mcp_servers=frozenset(self._mcp_enabled),
                skills=frozenset(self._skills_enabled),
                hooks=frozenset(self._hooks_enabled),
                mcp_lazy=self._mcp_lazy,
                skills_history=self._skills_history,
                rag_rerank=self._rag_rerank,
                custom_prompt=self._custom_prompt,
                active_scenario=self._active_scenario,
                memory=tuple((e.id, e.text) for e in self._memory),
                sent=self._sent,
                sent_rerank=self._sent_rerank,
                sent_skills_history=self._sent_skills_history,
                auto_clear=self._auto_clear,
            )

    def apply_case(
        self,
        case: AgentCase,
        session_prompt: str | None,
        memory: tuple[tuple[str, str], ...] | None = None,
    ) -> list[str]:
        """A case's configuration, as a scenario's over the launch one, and its history;
        in `agent_eval` only. `memory` (the snapshot's): the global memory set back to it
        when it differs, never to the demonstration's (decision 6). Returns the case's ids
        unknown to the session, ignored: bricks, tools, hooks, skills, MCP servers
        (decision 1)."""
        ignored: list[str] = []

        def known(ids: list[str], valid: set[str]) -> set[str]:
            ignored.extend(i for i in ids if i not in valid)
            return {i for i in ids if i in valid}

        def apply() -> None:
            self._wanted = known(case.bricks, set(self._bricks))
            for field_name, valid, attr in (
                # The sub-options, as a scenario's: never a meta-tool behind its option's back.
                ("tools", self._scenario_known()["tools"], "_tools_enabled"),
                ("hooks", set(self._hook_ids()), "_hooks_enabled"),
                ("skills", set(self._skill_ids()), "_skills_enabled"),
                ("mcp_servers", set(self._mcp_servers), "_mcp_enabled"),
            ):
                wanted = getattr(case, field_name)
                if wanted is not None:
                    setattr(self, attr, known(wanted, valid))
            # `_apply_launch_config` set it back to the default: the session's again.
            fixed = case.system_prompt is not None
            self._custom_prompt = case.system_prompt if fixed else session_prompt

        history = [
            Exchange(f"h{n}", ex.user, ex.assistant, "") for n, ex in enumerate(case.history, 1)
        ]
        self._case_reconfigure(apply, history, None, memory)
        return ignored

    def restore_case_config(self, snapshot: CaseConfigSnapshot) -> None:
        """The configuration of `snapshot` again, the conversation empty, the memory back
        to the snapshot's when it differs; in `agent_eval` only."""

        def apply() -> None:
            self._wanted = set(snapshot.wanted)
            self._tools_enabled = set(snapshot.tools)
            self._mcp_enabled = set(snapshot.mcp_servers)
            self._skills_enabled = set(snapshot.skills)
            self._hooks_enabled = set(snapshot.hooks)
            self._mcp_lazy = snapshot.mcp_lazy
            self._skills_history = snapshot.skills_history
            self._rag_rerank = snapshot.rag_rerank
            self._custom_prompt = snapshot.custom_prompt
            self._sent, self._sent_rerank = snapshot.sent, snapshot.sent_rerank
            self._sent_skills_history = snapshot.sent_skills_history
            self._auto_clear = snapshot.auto_clear  # P6: a case starts it unticked

        self._case_reconfigure(apply, [], snapshot.active_scenario, snapshot.memory)

    def _case_reconfigure(
        self,
        apply: Callable[[], None],
        history: list[Exchange],
        scenario_id: str | None,
        memory: tuple[tuple[str, str], ...] | None,
    ) -> None:
        """`_reconfigure`'s path for a run: one `conversation_cleared` (never
        `harness_reset`), no prefill, the memory set back to `memory` when given."""
        self._abandon_prefill()
        with self._memory_lock:
            with self._lock:
                if not self._run_ready():
                    raise SendRefused(self._refusal_reason())
                before = set(self._mcp_enabled) if "mcp" in self._wanted else set()
                self._clear_conversation()
                self._apply_launch_config()
                apply()
                self._history[:] = history
                after = set(self._mcp_enabled) if "mcp" in self._wanted else set()
                self._active_scenario = scenario_id
                spend_reset = reset_conversation_spend(self.cfg.eur_per_usd)
            self._journal().emit("conversation_cleared", {})
            self._emit_spend_reset(spend_reset)
            if memory is not None:
                self._memory_back_to(memory)
        self._reconfigured(before, after)

    def _memory_back_to(self, memory: tuple[tuple[str, str], ...]) -> None:
        """Decision 6: the global memory set back to `memory` (its ids kept) by the single
        applier, `trigger = user`; nothing written when it is equal."""
        if self._memory_content is None:
            return
        with self._lock:
            entries = list(self._memory)
        if tuple((e.id, e.text) for e in entries) == memory:
            return
        writes = [MemoryWrite(op="delete", entry_id=e.id, text=e.text) for e in entries]
        writes += [MemoryWrite(op="add", entry_id=i, text=text) for i, text in memory]
        with scoped(trigger="user"):
            self._apply_memory(writes, "user")

    def _refusal_reason(self) -> str:
        if self._eval_run is not None:  # V1.5 story 4: whatever the state of the run
            return Message("agent_eval.refused.running")
        if self.state == "turn" and getattr(self.reason_text, "key", "") == (
            "session.mcp.prompt_running"
        ):
            return self.reason_text  # S34: no turn, a prompt fetched
        if self.state == "turn":
            return Message("session.refused.turn")
        if self.reason_text:
            return self.reason_text
        return Message("session.refused.no_model")

    def stop(self) -> bool:
        """Intention class (c): arms the turn's `CancelToken`; no effect outside a turn. A
        pending human validation is resolved as `cancelled`. Story 15: stops a download or an
        index build. Lot E (E4): stops a model load at its next checkpoint. U6: ends « Tout
        installer », after the extra being installed."""
        stopped = self._stop()
        if stopped:
            self._setup_stop_asked()
        return stopped

    def _stop(self) -> bool:
        if self._mcp_lab_stop():  # story 6 of 2026-09-30: the MCP workshop's exchange
            return True
        with self._lock:
            run = self._eval_run
            if run is not None:  # V1.5 story 4: the run stops; its turn, if any, below
                run.stop_requested = True
                if self.state == "agent_eval":  # between two cases: the executor sees it
                    return True
            if self.state in ("download", "index_build") and self._download_cancel is not None:
                self._download_cancel.cancel()
                return True
            if self.state == "model_load" and self._load_cancel is not None:
                self._load_cancel.cancel()
                return True
            if (
                self.state not in ("turn", "awaiting_human", "llm_lab", "rag_lab")
                or self._cancel is None
            ):
                return False
            self._cancel.cancel()
            approval = self._approval
            if approval is None or approval.decision is not None:
                return True
            approval.decision = "cancelled"
        approval.answered.set()
        return True

    # ---------- model download and index build (story 15, AD-15, AD-21) ----------

    def download_model(self, target: str) -> str:
        """Class (b): downloads the embedding model's missing files, on a thread of its own,
        in the `download` state (« Arrêter » stops it). `KeyError` for an unknown target,
        `SendRefused` outside `idle`, when there is nothing to download (the files being
        there, the index and the files are read again), or when the disk has not the room
        for the missing files (lot 5c-4). Lot 5c-4: also the RAG workshop's own models,
        `rag_lab_embedding:<id>` and `rag_lab_reranker:<id>`, traced outside the brick
        (context `rag_lab`, component `rag_lab.embedding` or `rag_lab.rerank`)."""
        model, noun, scope = self._download_target(target)
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
        headers: dict[str, str] | None = None
        probe: Callable[[], None] | None = None
        if isinstance(model, config.GuardrailModel):
            headers, probe = self._guardrail_target_access(model)
        dest = config.models_dir()
        missing = download_module.missing_files(model.files, dest)
        if not missing:  # e.g. copied by hand meanwhile: the card catches up now
            self._rag_caught_up()
            raise SendRefused(Message("session.download.nothing", noun=noun, dest=dest))
        total = sum(f.size for f in missing)
        free = download_module.free_bytes(dest)
        if free is not None and free < total:  # lot 5c-4: nothing starts without the room
            raise SendRefused(
                Message(
                    "session.download.disk_full",
                    noun=noun,
                    need=Lazy(lambda lang: number(max(1, math.ceil(total / 1_000_000)), lang)),
                    free=Lazy(lambda lang: number(free // 1_000_000, lang)),
                    dest=dest,
                )
            )
        cancel = download_module.StopToken()
        previous = self._enter_rag_job(
            "download", self._download_fr(0, total, noun), cancel, target=target
        )
        if isinstance(model, config.GuardrailModel):
            with self._lock:
                self._prompt_guard_error = None  # an earlier attempt's
            if model.gated:
                self._keep_injection_choice()  # S15: written before its first file arrives
            # J7 review: the guardrails card shows this download (`loading`, the progress and
            # « Arrêter ») from now on, not only once it ends.
            self._emit_bricks()
        threading.Thread(
            target=self._run_download,
            args=(missing, dest, cancel, previous),
            kwargs={"noun": noun, "scope": scope, "headers": headers, "before": probe},
            name="harness-lab-download",
            daemon=True,
        ).start()
        return self._download_fr(0, total, noun)

    def download_all(self) -> str:
        """Class (b), S20: every model of « Autres modèles » still to fetch, one after the
        other on one thread, the session staying in `download` for the whole queue (so a
        second click is refused, and « Arrêter » ends it). Each is `download_model`'s own
        download (pinned revision, sha256, `.part`). Left out: `download_batch.plan`.
        `SendRefused` outside `idle`, with nothing to take, or without the room for all."""
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
        items, _ = self._batch_plan(self._other_models_registry()["models"])
        if not items:
            raise SendRefused(Message("session.download.batch_nothing"))
        dest = config.models_dir()
        total = download_batch.total_bytes(items, dest)
        free = download_module.free_bytes(dest)
        if free is not None and free < total:
            raise SendRefused(
                Message(
                    "session.download.batch_disk_full",
                    need=Lazy(lambda lang: number(max(1, math.ceil(total / 1_000_000)), lang)),
                    free=Lazy(lambda lang: number(free // 1_000_000, lang)),
                    dest=dest,
                )
            )
        batch = download_batch.Batch(keys=[item.key for item in items], index=1)
        reason = Message("session.download.batch_starting", count=len(items))
        cancel = download_module.StopToken()
        previous = self._enter_rag_job(
            "download", reason, cancel, target=items[0].target, batch=batch
        )
        threading.Thread(
            target=self._run_download_all,
            args=(items, batch, dest, cancel, previous),
            name="harness-lab-download",
            daemon=True,
        ).start()
        return reason

    def _batch_plan(
        self,
        models: list[dict[str, Any]],
        unlocked_by: Callable[[dict[str, Any]], str | None] | None = None,
    ) -> tuple[list[download_batch.Item], list[dict[str, str]]]:
        def guardrail(target: str) -> config.GuardrailModel | None:
            kind, _, model_id = target.partition(":")
            return self.cfg.guardrail_model_by_id(model_id) if kind == "guardrail" else None

        def resolve(target: str) -> tuple[list[ModelFile] | None, str | None]:
            declared = guardrail(target)  # its files are known even when its brick refuses
            files = declared.files if declared is not None else None
            try:
                return self._download_target(target)[0].files, None
            except SendRefused as refused:
                return files, self._text(refused.reason_text)
            except KeyError:  # the brick that would serve it is not in this session
                return files, self._t("other_models.batch.excluded_unserved")

        def licensed(target: str) -> bool:  # Prompt Guard: never taken by the queue
            model = guardrail(target)
            return model is not None and model.gated

        return download_batch.plan(
            models,
            config.models_dir(),
            resolve=resolve,
            licensed=licensed,
            lang=self._language,
            unlocked_by=unlocked_by,
        )

    def _run_download_all(
        self,
        items: list[download_batch.Item],
        batch: download_batch.Batch,
        dest: Path,
        cancel: CancelToken,
        previous: str | None,
    ) -> None:
        """The queue's thread."""
        try:
            self._download_items(items, batch, dest, cancel, "session.download.batch_progress")
        finally:
            with self._lock:
                batch.running, batch.stopped = False, cancel.cancelled
                self._download_cancel = None
                self._downloading_target = None
            self._end_download(previous)

    def _download_items(
        self,
        items: list[download_batch.Item],
        batch: download_batch.Batch,
        dest: Path,
        cancel: CancelToken,
        progress_key: str,
    ) -> None:
        """The models one after the other: a failure is said and the next one starts."""
        for index, item in enumerate(items, 1):
            if cancel.cancelled:
                break
            try:
                self._download_item(index, item, batch, dest, cancel, progress_key)
            except Exception as exc:  # noqa: BLE001 - AD-16: the queue goes on
                batch.failed.append(item.key)
                self._error(
                    Message(
                        "session.download.failed",
                        noun=Message("session.download.batch_noun"),
                    ),
                    f"{type(exc).__name__}: {exc}",
                    Message("session.download.batch_failed_effect"),
                )

    def _download_item(
        self,
        index: int,
        item: download_batch.Item,
        batch: download_batch.Batch,
        dest: Path,
        cancel: CancelToken,
        progress_key: str,
    ) -> None:
        model, noun, scope = self._download_target(item.target)
        missing = download_module.missing_files(model.files, dest)

        def text(done: int, total: int) -> Message:
            return Message(
                progress_key,
                index=index,
                count=len(batch.keys),
                progress=self._download_fr(done, total, noun),
            )

        with self._lock:
            batch.index = index
            self._downloading_target = item.target
            self.reason_text = text(0, sum(f.size for f in missing))
        self._emit_state()
        if isinstance(model, config.GuardrailModel):
            self._emit_bricks()  # its card says `loading` (J7)
        if missing:
            headers: dict[str, str] | None = None
            probe: Callable[[], None] | None = None
            if isinstance(model, config.GuardrailModel):
                headers, probe = self._guardrail_target_access(model)
            failed, stopped, digests = self._fetch(
                missing, dest, cancel, text, scope, headers, probe
            )
            self._trace_download(missing, dest, failed, stopped, digests, noun, scope)
            if stopped:
                return
            if failed is not None:
                batch.failed.append(item.key)
                return
            self._guardrail_fetched(scope, None)
        batch.done.append(item.key)

    def _read_decision_key(self) -> str | None:
        """S1: the decision API's key, the provider being the session's configuration's."""
        return rag_decision.read_key(cfg=self.cfg)

    def other_models_view(self) -> dict[str, Any]:
        """J1: the registry of the models that are no chat model (`GET /api/other_models`),
        in the session's language. Nothing is loaded, nothing goes out on the network.
        S20: `batch`, what « Tout télécharger » would take, takes or took."""
        registry = self._other_models_registry()
        items, excluded = self._batch_plan(registry["models"])
        with self._lock:
            batch = self._download_batch
        registry["batch"] = download_batch.view(
            registry["models"], config.models_dir(), items, excluded, batch, self._language
        )
        return registry

    def _other_models_registry(self) -> dict[str, Any]:
        with self._lock:
            downloading = self._downloading_target if self.state == "download" else None
            unsaved = dict(self._active_unsaved)
            consents = frozenset(self._rag_consents)
        rebuild = "rag" in self._bricks and self._rag_offers()["build_index"] is not None
        return other_models_module.other_models(
            self.cfg,
            self._language,
            download_target=downloading,
            decision_installed=self._decision_installed(),
            openrouter_key=self._decision_key() is not None,
            active_unsaved=unsaved,
            rag_content=self._rag_content,
            rebuild_index=rebuild,
            compression=self.variant_states(),
            injection_serving=self._injection_serving(),
            embedding_stop=self._rag_cloud_stop(),
            consents=consents,
        )

    def _guardrail_target_access(
        self, model: config.GuardrailModel
    ) -> tuple[dict[str, str] | None, Callable[[], None] | None]:
        """J2: what a `guardrail:<id>` download needs, read only once the session is `idle`.
        Prompt Guard: the saved token (`config.hf_token`: file or HF_TOKEN) or a refusal with
        no request at all; its `Authorization` header (this model's files only, never the
        toxicity classifier's); and, to run on the download thread before any weight, the
        HEAD on the toml's `gated_probe` (Meta's licence accepted?). The toxicity classifier
        and, S15, NeuralTrust's are not gated: no token read, no header. The token is never
        put in a message."""
        if not model.gated:
            return None, None
        token = config.hf_token()
        if token is None:
            raise SendRefused(Message("guardrails.injection.target_needs_token"))
        secret = token.get_secret_value()

        def check() -> None:
            from harness_lab.guardrails import injection  # numpy: the optional extra's

            injection.check_licence(
                secret, transport=self._download_transport, probe=model.gated_probe
            )

        return {"Authorization": f"Bearer {secret}"}, check

    def _download_target(
        self, target: str
    ) -> tuple[config.ModelFiles | config.GuardrailModel, Message, dict[str, Any]]:
        """A `download_model` target: its model, its noun (« d'embedding », « de
        reranking ») and its trace scope. The brick's (`rag_embedding`, `rag_reranker`) keep
        the brick's scope; the workshop's (lot 5c-4, `rag_lab_embedding:<id>`,
        `rag_lab_reranker:<id>`) are traced outside it, so the RAG card does not show them.
        `KeyError` for an unknown target, `SendRefused` for a brick's model not declared."""
        if target == CHAT_TARGET:  # U6: Qwen, as the installer fetches it
            chat, invalid = self.cfg.setup_chat_model
            if chat is None:
                raise SendRefused(invalid or Message("config.setup_chat_model.absent"))
            return chat, Message("setup.chat_noun"), {"brick": None, "component": "models.download"}
        if target == llm_witness.TARGET:  # S3: traced in the LLM workshop's context
            witness, invalid = self.cfg.llm_witness
            if witness is None:
                raise SendRefused(invalid or Message("config.llm_witness.absent"))
            return witness, Message("session.llm_lab.witness.noun"), self._lab_scope(target)
        kind, _, model_id = target.partition(":")
        if kind == llm_layers.TARGET and model_id:  # S24: a larger model, traced there too
            layer_model = self._layer_models[model_id].model
            assert layer_model is not None
            noun = Message("session.llm_lab.layer_model.noun", label=layer_model.label_text)
            return layer_model, noun, self._lab_scope(target)
        if kind == "guardrail" and model_id:  # J2: a classifier of `[[guardrails.models]]`
            guard_model = self.cfg.guardrail_model_by_id(model_id)
            if guard_model is None or "guardrails" not in self._bricks:
                raise KeyError(target)
            if self._guardrails_missing is not None:
                raise SendRefused(self._guardrails_missing)
            scope = {"brick": "guardrails", "component": f"guardrails.{guard_model.guardrail}"}
            noun = (
                Message("guardrails.injection.model_noun", model=guard_model.name_text)
                if guard_model.guardrail == "injection"
                else Message("guardrails.toxicity.model_noun")
            )
            return guard_model, noun, scope
        if kind == "rag_lab_decision" and model_id:  # V1.2 story 8: System One's classifier
            decision_model, _ = self.cfg.rag_lab_decision_classifier
            if decision_model is None or decision_model.id != model_id:
                raise KeyError(target)
            scope = self._rag_lab_scope("rag_lab", "rag_lab.decision", brick=None)
            return decision_model, Message("session.rag.model_noun.decision"), scope
        if kind in ("rag_lab_embedding", "rag_lab_reranker") and model_id:
            rerank = kind == "rag_lab_reranker"
            lab_model = (
                self.cfg.rag_lab_reranker(model_id)
                if rerank
                else self.cfg.rag_lab_embedding(model_id)
            )
            if lab_model is None:
                raise KeyError(target)
            component = "rag_lab.rerank" if rerank else "rag_lab.embedding"
            scope = self._rag_lab_scope("rag_lab", component, brick=None)
            return lab_model, self._model_noun(rerank), scope
        if target not in (RAG_TARGET, RERANK_TARGET) or "rag" not in self._bricks:
            raise KeyError(target)
        rerank = target == RERANK_TARGET  # story 16: the reranking model
        # J5, J6: the toml's model (its card); another one downloads by its `rag_lab_*` target.
        model = self._declared_rerank_model if rerank else self._declared_rag_model
        noun = self._model_noun(rerank)
        if model is None:
            raise SendRefused(
                (self._rerank_config_error if rerank else self._content_errors.get("rag"))
                or Message("session.download.no_model", noun=noun)
            )
        return (
            model,
            noun,
            {
                "brick": "rag",
                "component": RAG_RERANKER if rerank else "rag.retriever",
            },
        )

    @staticmethod
    def _model_noun(rerank: bool) -> Message:
        return Message(
            "session.rag.model_noun.reranking" if rerank else "session.rag.model_noun.embedding"
        )

    def _enter_rag_job(
        self,
        state: str,
        reason_text: str,
        cancel: CancelToken | None,
        *,
        target: str | None = None,
        batch: download_batch.Batch | None = None,
    ) -> str | None:
        """`download` or `index_build`, switched under the lock from `idle` (class b). Returns
        the reason `idle` had (e.g. no model loaded), given back afterwards. `target`: the
        `download_model` target in flight (J1), `None` for any other job, so a card never
        says `downloading` for an older download."""
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            previous = self.reason_text
            self.state, self.reason_text = state, reason_text
            self._download_cancel = cancel
            self._downloading_target = target
            self._download_batch = batch  # S20: any other job drops the last queue's outcome
        self._emit_state()
        return previous

    def _rag_caught_up(self) -> None:
        """The index and the files read again, the card, the schema and the preview."""
        self._rag_refresh()
        self._request_rag_sync()
        self._emit_bricks()
        self._emit_architecture()
        self._refresh_preview()

    @staticmethod
    def _download_fr(done: int, total: int, noun: str | None = None) -> str:
        percent = int(done * 100 / total) if total else 100
        return Message(
            "session.download.progress",
            noun=noun or Message("session.rag.model_noun.embedding"),
            percent=percent,
            done=Lazy(lambda lang: number(round(done / 1_000_000), lang)),
            total=Lazy(lambda lang: number(round(total / 1_000_000), lang)),
        )

    def _throttled(self, state: str, text: Callable[[int, int], str]) -> Callable[[int, int], None]:
        """A progress callback: `session_state.reason_text` at most once a second."""
        last = time.monotonic()

        def progress(done: int, total: int) -> None:
            nonlocal last
            if time.monotonic() - last < 1.0:
                return
            last = time.monotonic()
            with self._lock:
                if self.state != state:
                    return
                self.reason_text = text(done, total)
            self._emit_state()

        return progress

    def _run_download(
        self,
        files: list[ModelFile],
        dest: Path,
        cancel: CancelToken,
        previous: str | None,
        *,
        noun: str | None = None,
        scope: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        before: Callable[[], None] | None = None,
    ) -> None:
        """The download thread, then back to `idle`; the index and the files are read again,
        and the model loads if wanted. Each file's sha256 is traced (to pin it in
        [rag.embedding]). `scope`: where the trace goes, the brick's embedding model by
        default (lot 5c-4: the workshop's models outside the brick)."""
        scope = scope or {"brick": "rag", "component": "rag.retriever"}
        failed, stopped, digests = self._fetch(
            files,
            dest,
            cancel,
            lambda d, t: self._download_fr(d, t, noun),
            scope,
            headers,
            before,
        )
        noun = noun or Message("session.rag.model_noun.embedding")
        with self._lock:
            self._download_cancel = None
            self._downloading_target = None
        self._trace_download(files, dest, failed, stopped, digests, noun, scope)
        self._guardrail_fetched(scope, failed)
        self._end_download(previous)

    def _fetch(
        self,
        files: list[ModelFile],
        dest: Path,
        cancel: CancelToken,
        text: Callable[[int, int], str],
        scope: dict[str, Any],
        headers: dict[str, str] | None,
        before: Callable[[], None] | None,
    ) -> tuple[str | None, bool, dict[str, str]]:
        """One model's files: why it failed (`None`: it did not), whether « Arrêter » did it,
        and each file's sha256."""
        try:
            with scoped(**scope, origin="download"):
                if before is not None:  # J2: Meta's licence asked before the first weight
                    before()
                digests = download_module.download_files(
                    files,
                    dest,
                    cancel,
                    self._throttled("download", text),
                    transport=self._download_transport,
                    headers=headers,
                )
        except download_module.DownloadError as exc:
            return exc.reason_text, exc.cancelled, {}
        except Exception as exc:  # noqa: BLE001 - AD-16: a state, never a crash
            return f"{type(exc).__name__}: {exc}", False, {}
        return None, False, digests

    def _trace_download(
        self,
        files: list[ModelFile],
        dest: Path,
        failed: str | None,
        stopped: bool,
        digests: dict[str, str],
        noun: str,
        scope: dict[str, Any],
    ) -> None:
        with scoped(**scope):  # the card shows the brick's (AD-1), the workshop its own
            if stopped:
                # Finition V1 (#20): « Arrêter » is no failure; the `.part` is gone, said in a
                # neutral line on the card, without the copy by hand of a failure.
                self._journal().emit(
                    "effect_applied",
                    {
                        "effect": "model_download_stopped",
                        "lines": [self._text(Message("session.download.stopped", noun=noun))],
                    },
                )
            elif failed is not None:
                names = ", ".join(PurePosixPath(f.path).name for f in files)
                folder = dest / PurePosixPath(files[0].path).parent
                self._error(
                    Message("session.download.failed", noun=noun),
                    failed,
                    Message("session.download.by_hand", folder=folder, names=names),
                )
            else:
                self._journal().emit(
                    "effect_applied",
                    {
                        "effect": "model_download",
                        "lines": [f"{dest / path} · sha256 {sha}" for path, sha in digests.items()],
                    },
                )

    def _guardrail_fetched(self, scope: dict[str, Any], failed: str | None) -> None:
        """S15: a guardrail's files are there: the failure of the old ones is forgotten, and
        the injection model loads when its mode was kept."""
        kind = str(scope.get("component", "")).removeprefix("guardrails.")
        if failed is not None or scope.get("brick") != "guardrails":
            return
        self._guardrails.clear_error(kind)  # type: ignore[arg-type]
        if kind == "injection":
            with self._lock:
                self._prompt_guard_error = None
            self._want_injection()

    def _end_download(self, previous: str | None, state: str = "idle") -> None:
        """Back to `idle` (U6: or to the state the job found), the files read again."""
        try:
            # Lot 5c-4: the files read again before `idle`, which the RAG workshop answers by
            # reading its catalog again (its « Télécharger » then gone).
            self._rag_refresh()
        except Exception:  # noqa: BLE001 - AD-16: read again below, said by the card
            pass
        self._set_state(state, previous)
        try:
            self._rag_caught_up()
        except RuntimeError:  # the session is closing: nothing left to show
            pass

    def build_rag_index(self, acknowledged: bool = False, consent_id: str | None = None) -> str:
        """Class (b): builds the RAG index from the corpus shipped, with the embedding model
        on the workstation (the code of scripts/build_rag_index.py), on a thread of its own,
        in the `index_build` state (« Arrêter » stops it). `SendRefused` outside `idle`, or
        when the card offers no build (model missing, sqlite-vec, index up to date). J9: with
        a cloud embedding the corpus leaves the workstation: refused unless the
        warning just shown (`consent_id`) is confirmed (`acknowledged`) or what it would show
        was already confirmed since the launch (J10), and while nothing can be sent."""
        if "rag" not in self._bricks:
            raise KeyError("rag")
        model, content = self._rag_model, self._rag_content
        if (stopped := self._rag_cloud_reason()) is not None:
            raise SendRefused(stopped)
        if model is None or content is None:
            raise SendRefused(self._content_errors.get("rag") or Message("session.build.no_model"))
        self._rag_refresh()  # the files may have been copied, the corpus edited
        if self._rag_offers()["build_index"] is None:
            with self._lock:
                kind, missing = self._rag_index_kind, bool(self._rag_missing)
            self._rag_caught_up()
            if missing:
                raise SendRefused(Message("session.build.model_missing"))
            if kind == "vec":
                raise SendRefused(self._rag_index_error or Message("session.build.vec"))
            raise SendRefused(Message("session.build.up_to_date"))
        if isinstance(model, config.CloudEmbedding):
            refused = self._rag_build_refusal(model, acknowledged, consent_id)
            if refused is not None:
                self._emit_bricks()  # its warning drawn again, on what would leave now
                raise SendRefused(refused)
        cancel = CancelToken()
        previous = self._enter_rag_job("index_build", self._build_fr(0, 0), cancel)
        # J10: checked again now that nothing can change any more (a language, a model or the
        # corpus may have changed since the check above).
        try:
            model, content, lang = self._rag_model, self._rag_content, self._language
            if isinstance(model, config.CloudEmbedding):
                refused = self._rag_build_refusal(model, acknowledged, consent_id)
                if refused is not None:
                    raise SendRefused(refused)
                # A change of language under way may have landed since the line above: what is
                # sent is what was just checked, never a mix of the two.
                now = (self._rag_model, self._rag_content, self._language)
                if now[0] is not model or now[1] is not content or now[2] != lang:
                    raise SendRefused(Message("other_models.cloud.changed"))
                # J10: kept whatever becomes of the build.
                self._rag_accept(model, acknowledged, consent_id)
            threading.Thread(
                target=self._run_build,
                args=(model, content, cancel, previous, lang),
                name="harness-lab-index-build",
                daemon=True,
            ).start()
        except BaseException:  # refused, or any failure: never left in `index_build`
            with self._lock:
                self._download_cancel = None
            self._set_state("idle", previous)
            self._emit_bricks()
            raise
        return self._build_fr(0, 0)

    @staticmethod
    def _build_fr(done: int, total: int) -> str:
        if not total:
            return Message("session.build.loading")
        return Message("session.build.progress", done=done, total=total)

    def _run_build(
        self,
        model: EmbeddingModel,
        content: RagContent,
        cancel: CancelToken,
        previous: str | None,
        lang: str = config.DEFAULT_LANGUAGE,
    ) -> None:
        """The build thread: its own embedding model, through the registry (AD-8), closed
        afterwards; the index written then read again; the brick loads if wanted.
        Languages (4/5): the index and the corpus of `lang`, the session's (no change of
        language outside `idle`). J6: the index of `model` (`active_models.index_path`),
        written through a temporary file: stopped or failed, the old one stays as it was."""
        path = active_models.index_path(self.cfg, model.id, lang)
        self._release_embedder()  # its connection to the old index closes first (Windows)
        failed: BaseException | str | None = None
        stopped = False
        cloud = isinstance(model, config.CloudEmbedding)
        embedder, refusal = self._build_embedder(model, cancel)
        meta = None
        built_ms, built_impact = 0, None
        if refusal is not None:
            failed = refusal
        else:
            # Started once the embedder is there: a refused build leaves no tracker running.
            probe = greenops.Probe(lambda: self._local_meter.start(machine=False))
            try:
                meta = rag_index.build_index(
                    content,
                    embedder,
                    path,
                    self.cfg.rag_chunk_max_chars,
                    self._throttled("index_build", self._build_fr),
                    model_file=None if cloud else embedding_module.model_path(model),
                    cancelled=lambda: cancel.cancelled,
                    lang=lang,
                )
            except rag_index.BuildCancelled as exc:
                failed, stopped = exc.message, True
            except rag_index.IndexInUse:  # lot G: another program holds it open (Windows)
                failed = INDEX_HELD_FR
            except Exception as exc:  # noqa: BLE001 - AD-16: a state, never a crash
                failed = exc
                if cloud:
                    self._rag_cloud_failed(model, exc)
            finally:
                if cloud:  # billed even when no index comes of it: the drawer says so
                    self._rag_lost_usd = (
                        0.0 if meta is not None else self._rag_lost_usd + embedder.spent_usd
                    )
                self._close_embedder(embedder, None)
                built_ms, built_impact = probe.stop()
        if meta is not None:  # V1.2 story 3 (CAP-8): the build's cost, kept next to the index
            chunks = chunk_corpus(content, self.cfg.rag_chunk_max_chars, lang)
            tokens = sum(
                config.estimate_tokens(rag_index.passage_text(c), self.cfg.chars_per_token)
                for c in outbound.indexed(content, chunks, model)[0]
            )
            usd = 0.0
            if cloud:  # J9: billed, and its footprint is the provider's, not this CPU's
                self._rag_outage, built_impact = None, None
                usd = embedder.spent_usd
            rag_lab.write_build_cost(
                rag_lab.brick_costs_path(path),
                "embedding",
                greenops.StageCost("build", "embedding", tokens, built_ms, usd, built_impact),
            )
        with self._lock:
            self._download_cancel = None
        with scoped(brick="rag", component=RAG_INDEX):  # the card shows a failure (AD-1)
            if failed is not None:
                self._error(
                    Message("session.build.stopped" if stopped else "session.build.failed"),
                    failed,
                    active_models.build_unchanged(self.cfg, model, self._rag_previous, path, lang),
                )
            elif meta is not None:
                self._rag_previous = None  # J6: built; the hint of a return is no longer due
                self._journal().emit(
                    "effect_applied",
                    {
                        "effect": "rag_index_write",
                        "lines": [
                            Message(
                                "session.build.written",
                                path=config.shown_path(path),
                                chunks=meta.chunks,
                                model=meta.embedding_model_id,
                                dims=meta.dims,
                            )
                        ],
                    },
                )
        self._rag_refresh()  # J6: read before `idle`, which the « Autres modèles » tab follows
        self._set_state("idle", previous)
        try:
            self._rag_caught_up()
        except RuntimeError:  # the session is closing
            pass

    def _build_embedder(
        self, model: EmbeddingModel | config.CloudEmbedding, cancel: CancelToken
    ) -> tuple[Embedder | None, str | None]:
        """The build's embedding model, loaded as the brick's is (budget, then load). J6: its
        declared sha256 checked first, so a damaged file fails before the first excerpt."""
        if isinstance(model, config.CloudEmbedding):
            return self._cloud_embedder(model, cancel), None
        label = Message("session.rag.embedding_label", label=model.label_text)
        cost = self._load_registry.component_cost(
            model.measured_rss_mb, [f.size for f in model.files]
        )
        refusal = self._load_registry.check_component(label, cost, EMBEDDING)
        if refusal is not None:
            return None, refusal
        damaged = active_models.file_refusal(model, self._declared_rag_model)
        if damaged is not None:
            return None, damaged
        try:
            embedder = self._embedder_factory(model)
        except Exception as exc:  # noqa: BLE001 - AD-16
            return None, Message(
                "session.build.embedder_failed", kind=type(exc).__name__, cause=exc
            )
        self._load_registry.grant(model.label_text, cost, EMBEDDING)
        return embedder, None

    def answer_approval(self, approval_id: str, approved: bool, disable_hook: bool) -> None:
        """Intention class (c): answers the pending validation; the first answer wins.
        `disable_hook` only counts with `approved`. Raises `SendRefused` otherwise."""
        with self._lock:
            approval = self._approval
            if approval is None or approval.id != approval_id:
                raise SendRefused(Message("session.approval.unknown", approval_id=approval_id))
            if approval.decision is not None:
                raise SendRefused(Message("session.approval.answered"))
            approval.decision = "approved" if approved else "refused"
            approval.disable_hook = approved and disable_hook
        approval.answered.set()

    # ---------- turn ----------

    def _run_turn(
        self,
        turn_id: str,
        message: str,
        cancel: CancelToken,
        state: TurnState,
        replay_of: str | None = None,
        attachments: tuple[Attachment, ...] = (),
    ) -> None:
        started = time.monotonic()
        status = "error"
        journal = self._journal()
        self._hook_steps = 0
        self._guardrail_steps = 0
        self._turn_input, self._withheld = message, False
        self._turn_attachments = ()
        self._approvals = 0
        self._turn_called = False  # lot A: set by `_keep_cache`
        self._turn_costs = []
        self._turn_impacts = []
        self._turn_call_tokens = []
        self._turn_summary = new_turn_summary()
        self._hooks_off.clear()
        self._call_ids.clear()
        steps: list[dict[str, Any]] = []
        text = reasoning = ""
        way_back: tuple[UnsupportedArchitecture, ModelChoice, ModelChoice | None] | None = None
        with scoped(turn_id=turn_id, context_id="main", trigger="user"):
            try:
                self._turn_seq = journal.emit(
                    "turn_started",
                    {
                        "replay_of": replay_of,
                        "message": message,
                        "active_model": self.active_model(),
                        "attachments": [a.named() for a in attachments],  # S34
                    }
                    | self._case_tag(),
                    actor="user",
                ).seq
                self._guide_observe(("turn_start",))  # V7: « pas appelé » is over
                state = self._auto_clear_tool_results(state)  # P6: before the first call
                decided = self._hook("on_user_message", state)
                if decided is not None and decided[1].injection:  # computed once for the turn
                    state = replace(state, injection=decided[1].injection)
                self._turn_ctx = (state, cancel)  # what `delegate` reads (AD-11)
                self._final_thinking = ((), None)
                status, text, reasoning = self._turn(
                    turn_id, message, cancel, state, steps, attachments
                )
            except Exception as exc:  # noqa: BLE001 - AD-16
                self._error(
                    # Story 18: a local server stopped while the prompt was tokenized.
                    (getattr(exc, "message", None) or exc.message_text)
                    if isinstance(exc, ServerError)
                    else Message("session.turn.interrupted"),
                    exc,
                    Message("session.turn.over"),
                )
            finally:
                self._turn_ctx = None
                try:
                    ended = self._hook("on_turn_end", state, status=status)
                except Exception as exc:  # noqa: BLE001 - AD-16: the turn still ends
                    ended = None
                    self._error(
                        Message("session.turn.end_hooks.message"),
                        exc,
                        Message("session.turn.end_hooks.effect"),
                    )
                if status == "completed" and ended is not None and ended[1].decision == "block":
                    status = "blocked"  # the answer stays out of the history
                if status == "completed":  # AD-17: recorded even with short memory off
                    exchange = Exchange(
                        turn_id,
                        self._turn_input,  # story 5: masked, never the raw message (CAP-5)
                        text,
                        reasoning,
                        tuple(steps),
                        state.injection,
                        thinking=self._final_thinking[0],
                        thinking_for=self._final_thinking[1],
                        attachments=self._turn_attachments,
                    )
                    with self._lock:
                        self._history.append(exchange)
                if status not in ("cancelled", "error"):  # S37: before the page can ask
                    self._scenario_played()
                journal.emit(
                    "turn_ended",
                    {"status": status, "duration_ms": _ms(time.monotonic() - started)}
                    # Story 5: the checked answer, shown only now (never streamed live).
                    | ({"text": text if status == "completed" else ""} if self._withheld else {})
                    | self._turn_cost()
                    | self._turn_impact()
                    | {"summary": self._turn_summary_payload()},
                )
                if status == "completed" and self._eval_run is None:
                    self._guide_observe(("turn",))  # H1: `turn_completed`
                    self._progress_turn()  # H2: the scenario is done
                elif status in ("limit", "blocked", "overflow"):
                    self._guide_observe(("turn_over", status))  # V7: `turn_ended`
                with self._lock:
                    self._cancel = None
                    if self._turn_called:  # lot A: `abandoned` only for a turn that
                        self._last_status = status  # left its output in the engine's cache
                # E119: straight to `model_load`; never during an agent cases' run (V1.5).
                way_back = None if self._eval_run is not None else self._start_way_back()
                if way_back is None:
                    self._set_state(*self._rest_state())
                self._emit_window_state()  # story 26: the read rate this turn measured
                self._emit_compaction_state()  # V1.4 story 4: « Compacter ▾ »
        self._emit_attached()  # S34: the turn joined its resource to the history
        if way_back is not None:  # out of the turn's scope: a load of its own
            self._run_way_back(*way_back)

    def _turn(
        self,
        turn_id: str,
        message: str,
        cancel: CancelToken,
        state: TurnState,
        steps: list[dict[str, Any]],
        attachments: tuple[Attachment, ...] = (),
    ) -> tuple[str, str, str]:
        """The bounded loop of AD-10. Returns `(status, text, reasoning)`; fills `steps`."""
        journal = self._journal()
        max_calls, max_retries = self.cfg.tool_max_calls, self.cfg.tool_max_retries
        retries = 0
        previous: tuple[list[int], str] | None = None  # last call's ids and raw output
        # Story 32: the last call's segments, whose common prefix the next call read already.
        read_before: list[Segment] | None = None
        # AD-25: documentations loaded in this turn are callable at once. Locally, they never
        # enter `tools` (D16): the history carries them from the next turn (`documented`),
        # so the prefix stays append only; in chat mode, they enter `tools` from the next
        # call, since a provider refuses a call to a tool its `tools` lacks.
        loaded_in_turn: list[str] = []
        step = 0
        if "guardrails" in state.effective:  # story 5 (CAP-5): once per turn, before any call
            message, blocked = self._guardrail_check(turn_id, "input", message)
            self._turn_input = message
            if blocked:
                return "blocked", "", ""
            self._withheld = self._guardrails.withholds_output()
        if attachments:  # S34: read after the message passed, before the RAG and any call
            ended, step, texts = self._join_attachments(
                turn_id, step, attachments, state.effective, cancel
            )
            if ended is not None:
                return ended, "", ""
            servers = (a.server for a in attachments)
            state = replace(state, attachments=tuple(zip(servers, texts, strict=True)))
        self._rag_cloud_catch_up()  # J9
        if "rag" in state.effective:  # story 15: once per turn, main context, before any call
            step += 1
            excerpts = self._rag_search(
                turn_id, step, message, state.rag_rerank, state.rag_rerank_skipped_text, cancel
            )
            if state.rag_rerank and excerpts and not cancel.cancelled:  # story 16: its own step
                step += 1
                excerpts = self._rag_rerank_step(turn_id, step, message, excerpts, cancel)
            texts = [(e.position, e.title_text, e.text) for e in excerpts[: self.cfg.rag_top_k]]
            state = replace(state, rag_excerpts=self._rag_texts(texts))
            self._turn_summary["rag_excerpts"] += len(texts)
            self._turn_summary["rag_tokens"] += self._count_tokens("\n".join(state.rag_excerpts))[0]
            if cancel.cancelled:
                return "cancelled", "", ""
        sent = 0  # story 20: the steps the model has read already, never rewritten (AD-4)
        for n in range(1, max_calls + 1):
            call_id = f"{turn_id}.main.c{n}"
            if "compression" in state.effective:  # AD-4 `transform_context`, AD-22
                step, state = self._transform_context(
                    turn_id, step, state, steps, sent, n == 1, cancel
                )
                if cancel.cancelled:
                    return "cancelled", "", ""
            with scoped(call_id=call_id):
                decided = self._hook("before_model_call", state)
            if decided is not None and decided[1].decision == "block":
                return "blocked", "", ""
            step += 1
            with scoped(call_id=call_id, step_id=f"{turn_id}.main.s{step}", component="core.model"):
                shown = state if self._cloud is None else _with_loaded(state, loaded_in_turn)
                rendered, payload = self._render(
                    shown, message, call_id, steps, read_before=read_before
                )
                read_before = rendered.segments
                sent = len(steps)
                journal.emit("context_rendered", payload)
                if payload["overflow"]:
                    self._emit_overflow(
                        payload, getattr(rendered, "raw_total", None), (shown, message, list(steps))
                    )
                    return "overflow", "", ""
                if isinstance(rendered, RenderedContext):  # chat mode has no ids (AD-4)
                    self._check_reuse(rendered, previous)
                done: _ModelOutput | None = None
                try:
                    done = out = self._call_model(
                        rendered,
                        cancel,
                        _callable(state, loaded_in_turn),
                        payload["reserve"],
                        self._reasoning_on(state),
                        withhold=self._withheld,
                    )
                finally:  # lot A: what the engine holds now, even after a failed call
                    if isinstance(rendered, RenderedContext):
                        self._keep_cache(rendered.ids, done)
                        self._main_segments = list(rendered.segments)
            if out.status != "completed":
                return out.status, "", ""
            if not out.calls and out.malformed is None:
                # Native providers 3/5: the answer's reasoning blocks join the history.
                self._final_thinking = (tuple(out.thinking), out.extra_for)
                text = out.text
                if "guardrails" in state.effective:  # story 5 (CAP-5): the model's own answer
                    text, blocked = self._guardrail_check(turn_id, "output", text)
                    if blocked:
                        return "blocked", "", ""
                return "completed", text, out.reasoning
            if isinstance(rendered, RenderedContext):
                previous = (rendered.ids, out.raw)

            # A failed call earns a new attempt while retries and calls remain (AD-10, AD-14).
            reaction = "retry" if retries < max_retries and n < max_calls else "stop"
            failed = False
            harness_brick = next(
                (
                    b
                    for b in ("tools", "mcp", "skills", "global_memory", "subagent")
                    if b in state.effective
                ),
                "tools",
            )
            # AD-25: what the model decided carries `trigger = model`.
            with scoped(
                call_id=call_id, brick=harness_brick, component="core.harness", trigger="model"
            ):
                if out.malformed is not None:
                    failed = True
                    step += 1
                    with scoped(step_id=f"{turn_id}.main.s{step}"):
                        error = self._tool_executor.reject(
                            out.raw, out.malformed.fragment, out.malformed.detail_text, reaction
                        )
                    # The output without its reasoning, the reasoning apart (AD-4); in chat
                    # mode, the raw output AD-10 reinjects.
                    steps.append(
                        {"role": "assistant", "content": out.answer or out.raw, "tool_calls": []}
                        | ({"reasoning": out.reasoning} if out.reasoning and out.answer else {})
                    )
                    steps.append(
                        {
                            "role": "tool",
                            "name": None,
                            "content": error,
                            "component": "core.harness",
                            "brick": harness_brick,
                        }
                    )
                else:
                    steps.append(self._assistant_step(out))
                    for call, call_ref in zip(out.calls, out.ids, strict=True):
                        step += 1
                        detail = self._tool_executor.check(
                            call, _callable(state, loaded_in_turn), state.loadable
                        )
                        named = self._registry.get(call.name)
                        spec = named if detail is None else None
                        if detail is not None:
                            failed = True
                        # AD-4: the step and its result belong to the named tool's own brick,
                        # even refused; an unknown name to the harness brick.
                        component = spec.component if spec else "core.harness"
                        brick = (
                            (named.brick or named.component.split(".")[0])
                            if named
                            else harness_brick
                        )
                        effects: list[Effect] = []
                        step_id = f"{turn_id}.main.s{step}"
                        blocker = None
                        if spec is None:
                            with scoped(step_id=step_id, brick=brick, component=component):
                                result = self._tool_executor.reject(
                                    out.raw, call.source, detail, reaction
                                )
                        else:
                            ran = self._run_tool(call, spec, state, cancel, effects, step_id, brick)
                            if ran is None:
                                return "cancelled", "", ""
                            result, blocker = ran
                        tool_step = self._reply_step(
                            call_ref, call.name, result, component, brick, blocker, spec
                        )
                        steps.append(self._apply_effects(effects, tool_step, loaded_in_turn))
            if failed:
                retries += 1
                if retries > max_retries:
                    self._emit_limit("retries", retries)
                    return "limit", "", ""
            if cancel.cancelled:
                return "cancelled", "", ""
        self._emit_limit("calls", max_calls)
        return "limit", "", ""

    def _compressible(self, reply: dict[str, Any]) -> bool:
        """Story 20 (AD-22): a tool's own output (`tool_output`, set by `_reply_step`), long
        enough. Never a meta-tool's reply (`delegate`, `load_skill`…), a hook's refusal, a
        call the harness refused, nor a malformed call's error."""
        if reply.get("role") != "tool" or not reply.get("tool_output"):
            return False
        if reply.get("kind", SegmentKind.TOOL_RESULT) != SegmentKind.TOOL_RESULT:
            return False
        return len(reply["content"].strip()) >= self.cfg.compression_min_chars

    def _transform_context(
        self,
        turn_id: str,
        step: int,
        state: TurnState,
        steps: list[dict[str, Any]],
        sent: int,
        first: bool,
        cancel: CancelToken,
    ) -> tuple[int, TurnState]:
        """Story 20, AD-4's `transform_context` (AD-22), as a step of the harness with its pair
        of events: before a call, the tool outputs no call has read yet (`steps[sent:]`) and,
        before the first call, the RAG excerpts, each compressed once. It works on the turn's
        parts before they are assembled (the same place in the turn), and offers no hook point
        (AD-13). What a call has read is never rewritten (append only). Returns the steps
        numbered and the state with the excerpts replaced; the outputs are replaced in
        `steps`. A stop between two texts leaves the others as they are."""
        with self._lock:
            compressor = self._compressor
        content = self._compression_content
        if compressor is None or content is None:
            return step, state  # unloaded meanwhile: the turn goes on uncompressed
        label = self._compressor_label()  # J14: names the variant, and the model it reads with
        self._compression_cancel = cancel
        minimum = self.cfg.compression_min_chars
        # (source_text, kind, brick, component, text, where: ("step" | "rag", index))
        candidates: list[tuple[str, SegmentKind, str | None, str | None, str, tuple]] = []
        if first:
            for i, text in enumerate(state.rag_excerpts):
                if i > 0 and len(text.strip()) >= minimum:  # 0: the excerpts' intro
                    source = content.rag_source_text.format(n=i)
                    candidates.append(
                        (source, SegmentKind.RAG_EXCERPT, "rag", "rag.retriever", text, ("rag", i))
                    )
        for i in range(sent, len(steps)):
            reply = steps[i]
            if self._compressible(reply):
                source = content.tool_source_text.format(tool=reply.get("name"))
                candidates.append(
                    (
                        source,
                        SegmentKind.TOOL_RESULT,
                        reply.get("brick"),
                        reply.get("component"),
                        reply["content"],
                        ("step", i),
                    )
                )
        if not candidates:
            return step, state
        self._compare_source = (candidates[-1][0], candidates[-1][4])  # J16
        step += 1
        step_id = f"{turn_id}.main.s{step}"
        journal = self._journal()
        scope = {
            "step_id": step_id,
            "brick": "compression",
            "component": "compression.compressor",
            "actor": "harness",
            "trigger": "harness",
        }
        excerpts = list(state.rag_excerpts)
        was = list(state.rag_compressed) + [None] * (len(excerpts) - len(state.rag_compressed))
        items: list[dict[str, Any]] = []
        errors: list[str] = []
        estimated = False
        variant = self._compression_variant()
        with scoped(**scope), self._engine_lent(compressor):
            journal.emit(
                "compression_started",
                {
                    "phase_label": content.phase_label_text,
                    "title_text": content.step_title_for(variant, self._variant_name(variant)),
                    "items": len(candidates),
                    "compressor_text": label,
                },
            )
            started = time.monotonic()
            try:
                for source, kind, brick, component, text, (where, i) in candidates:
                    if cancel.cancelled:
                        break  # the turn stops right after: the others stay as they were
                    item = self._compress_one(compressor, source, kind, text, errors, variant)
                    item |= {"brick": brick, "component": component}
                    estimated = estimated or item.pop("estimated")
                    items.append(item)
                    if not item["changed"]:
                        continue
                    origin = CompressedFrom(
                        tokens_before=item["tokens_before"],
                        estimated=estimated,
                        step_id=step_id,
                        item=len(items) - 1,
                    )
                    if where == "rag":
                        excerpts[i], was[i] = item["text_after"], origin
                    else:
                        steps[i] = steps[i] | {
                            "content": item["text_after"],
                            "compressed_from": origin,
                        }
            finally:  # AD-2: the pair is always complete
                total_before = sum(item["tokens_before"] for item in items)
                total_after = sum(item["tokens_after"] for item in items)
                saved_tokens = max(0, total_before - total_after)
                # CAP-7: the saved tokens × the active entry's input price; `None` on a local
                # model or one without a declared price (zero dollar, tokens shown all the same).
                # G3: at the tier of the prompt avoided (`effective_pricing`), estimated as the
                # turn's last call's prompt plus the texts before compression.
                pricing = self._cloud.pricing if self._cloud is not None else None
                price_in = None
                if pricing is not None:
                    last = self._turn_call_tokens[-1][0] if self._turn_call_tokens else 0
                    tier = effective_pricing(pricing, last + total_before)
                    price_in = tier.input_usd_per_mtok
                saved_usd = None if price_in is None else saved_tokens * price_in / 1_000_000
                journal.emit(
                    "compression_ended",
                    {
                        "status": "error" if errors else "ok",
                        "compressor_text": label,
                        "items": items,
                        "tokens_before": total_before,
                        "tokens_after": total_after,
                        "saved_tokens": saved_tokens,
                        "saved_usd": saved_usd,
                        "estimated": estimated,
                        "unchanged_text": content.unchanged_for(variant),
                        "error_text": " ".join(errors) or None,
                        "duration_ms": _ms(time.monotonic() - started),
                    },
                )
                # Story 9 (CAP-7, bilan de séance): joins the running total only when priced
                # (a local model's `saved_usd` is `None`, no dollar figure to add).
                if saved_usd is not None:
                    record_spend(
                        None,
                        self.cfg.eur_per_usd,
                        lambda spend: journal.emit("consumption_updated", spend),
                        compression_saved_usd=saved_usd,
                        in_conversation=current().turn_id is not None,
                        lang=self._language,
                    )
        if first and state.rag_excerpts:
            state = replace(state, rag_excerpts=tuple(excerpts), rag_compressed=tuple(was))
        return step, state

    def _compress_one(
        self,
        compressor: Compressor,
        source: str,
        kind: SegmentKind,
        text: str,
        errors: list[str],
        variant: str = "rules",
    ) -> dict[str, Any]:
        """One candidate: its tokens before and after, counted by HarnessLab (AD-1). An empty
        result, one not shorter in tokens, or a failure keeps the original (`changed` false);
        `text_after` is then left out of the trace (the original is already there)."""
        original = text.strip()
        before, estimated = self._count_tokens(original)
        after_text, transforms, error_text = original, (), None
        try:
            result = compressor.compress(text)
            after_text = (result.text or "").strip()
            transforms = tuple(str(t) for t in (result.transforms or ()))
        except Exception as exc:  # noqa: BLE001 - AD-16: the original goes on
            key, cause = "session.compression.text_failed", sentence(exc)
            if not render(cause, self._language):
                key, cause = f"{key}_unknown", ""
            error_text = Message(key, source=source, cause=cause)
            errors.append(error_text)
            # J14: one `harness_error` a turn (a variant failing text after text says it once),
            # none when the failed call traced its own; each text keeps its reason.
            turn = current().turn_id
            if not getattr(exc, "traced", False) and (
                turn is None or self._compression_error_turn != turn
            ):
                self._error(
                    Message("session.compression.failed.message"),
                    render(cause, self._language),  # V6: in a sentence, no class name
                    Message("session.compression.failed.effect"),
                )
            self._compression_error_turn = turn
        after, estimate_after = self._count_tokens(after_text) if after_text else (0, False)
        changed = error_text is None and bool(after_text) and after_text != original
        changed = changed and after < before
        # J14: a variant's text left as it was says why, with its figures (the rules keep
        # Headroom's sentence for the whole step); a stop is not a result: nothing said.
        unchanged = None
        stopped = self._compression_stopped()
        if error_text is None and not changed and variant != "rules" and not stopped:
            unchanged = Message(
                "compression.variants.not_shorter",
                after=self._n(after),
                before=self._n(before),
            )
        return {
            "source_text": source,
            "kind": kind.value,
            "tokens_before": before,
            "tokens_after": after if changed else before,
            "text_before": original,
            "text_after": after_text if changed else None,
            "changed": changed,
            "transforms": list(transforms),
            "error_text": error_text,
            "unchanged_text": unchanged,
            "estimated": estimated or estimate_after,
        }

    def _guardrail_check(
        self,
        turn_id: str | None,
        direction: str,
        text: str,
        *,
        long: bool = False,
        said: list[str] | None = None,
    ) -> tuple[str, bool]:
        """Story 5 (CAP-5): runs every active guardrail (toxicity, pii; `injection` stays
        `off`, story 13) on `text`, once, for this `direction`. Each verdict is a step of
        its own (as a hook's, AD-13) and a security journal entry (CAP-3); masked, if any
        guardrail masked it, never loses what was not: the manager decides, this method
        only applies it. Returns the text to use downstream, and whether a guardrail
        blocks (the turn ends there, fail-closed only on a real detection; a classifier's
        own failure reports `error` and never blocks, AD-16). S34: `long`, a third party's
        bounded text, read whole; `turn_id` `None`, a prompt fetched out of any turn: no
        event, the journal only, and each banner added to `said`."""
        journal = self._journal()
        blocked = False
        verdicts = self._guardrails.check(direction, text, long=long)  # type: ignore[arg-type]
        stopped = any(v.blocks for v in verdicts)
        for v in verdicts:
            if v.masks and v.masked_text is not None:
                text = v.masked_text
            blocked = blocked or v.blocks
            label = self._t(f"guardrails.labels.{v.guardrail}")
            detail = self._text(v.detail_text)
            mode_key = "flag_pii" if v.guardrail == "pii" and v.mode == "flag" else v.mode
            decision = (
                "blocked"
                if v.blocks
                else "masked"
                if v.masks
                else v.status  # S15: nothing was checked: never « rien détecté »
                if v.status in ("error", "not_installed")
                else "flagged"
                if v.detected
                else "partial"
                if v.partial
                else "passed"
            )
            if v.status == "error":
                key = "error" if turn_id is not None else "error_prompt"
                banner_text = self._t(f"guardrails.banner.{key}", guardrail=label, detail=detail)
            elif v.status == "not_installed":
                banner_text = self._t("guardrails.banner.not_installed", guardrail=label)
            elif v.blocks:
                banner_text = self._t(f"guardrails.banner.blocked_{v.direction}", guardrail=label)
            elif v.masks:
                banner_text = self._t(f"guardrails.banner.masked_{v.direction}", guardrail=label)
            elif v.detected:
                banner_text = self._t("guardrails.banner.flagged", guardrail=label)
            elif v.partial:
                banner_text = self._t("guardrails.banner.partial", guardrail=label)
            else:
                banner_text = None
            if said is not None and banner_text is not None:
                said.append(banner_text)
            if turn_id is not None:
                self._guardrail_steps += 1
                with scoped(
                    step_id=f"{turn_id}.main.g{self._guardrail_steps}",
                    brick="guardrails",
                    component=f"guardrails.{v.guardrail}",
                ):
                    journal.emit(
                        "guardrail_verdict",
                        {
                            "guardrail": v.guardrail,
                            "guardrail_text": label,
                            "direction": v.direction,
                            "direction_text": self._t(f"guardrails.directions.{v.direction}"),
                            "mode": v.mode,
                            "mode_text": self._t(f"guardrails.modes.{mode_key}"),
                            "status": v.status,
                            "detected": v.detected,
                            "score": v.score,
                            "threshold": v.threshold,
                            "entities": list(v.entities),
                            "masked_text": v.masked_text,
                            "detail_text": detail,
                            "partial": v.partial,
                            "model_id": v.model_id,
                            "verdict_text": self._t(f"guardrails.verdicts.{decision}"),
                            "banner_text": banner_text,
                        },
                    )
            self._record_security(
                "guardrail",
                f"guardrails.{v.guardrail}",
                decision,
                self._t(
                    f"guardrails.decisions.{decision}"
                    + (
                        f"_{v.direction}"
                        if decision in ("blocked", "masked")
                        or (decision == "error" and turn_id is None)
                        else ""
                    ),
                    guardrail=label,
                    detail=detail,
                ),
                in_scenario=True,
                # K10: an address masked in a message that is sent (the type, never the value).
                challenge=security_challenges.MASKED_EMAIL
                if direction == "input"
                and decision == "masked"
                and PII_LABELS["EMAIL_ADDRESS"] in v.entities
                and not stopped
                else None,
            )
        return text, blocked

    def _rag_current_retriever(self) -> SqliteVecRetriever:
        """The loaded retriever, on the index as it is now. An index replaced since it was
        read (rebuilt by the script) is read again; one that no longer fits the model makes
        the brick unavailable, and this search fails with the reason."""
        with self._lock:
            embedder, retriever, stamp = self._embedder, self._rag_retriever, self._rag_stamp
        if embedder is None or retriever is None:
            raise RuntimeRefused("session.rag.embedder_not_loaded")
        path = self._rag_index_path()
        if _stamp(path) == stamp:
            return retriever
        retriever.close()
        self._rag_refresh()
        with self._lock:
            reason = self._rag_index_error
        if reason is not None:
            self._release_embedder()
            self._release_reranker()  # story 16: no RAG, no reranking to keep in memory
            self._emit_bricks()
            self._emit_architecture()
            raise RuntimeRefused("session.rag.index_replaced", reason=reason)
        fresh = SqliteVecRetriever(path, embedder, self.cfg.rag_top_k)
        with self._lock:
            self._rag_retriever = fresh
        self._emit_architecture()  # its tooltip gives the new index's figures
        return fresh

    def _rag_search(
        self,
        turn_id: str,
        step: int,
        message: str,
        rerank: bool = False,
        rerank_skipped_text: str | None = None,
        cancel: CancelToken | None = None,
    ) -> list[Excerpt]:
        """Story 15 (AD-2, AD-22): the search, a step of the harness with its pair of events.
        Returns the excerpts found; a failure is traced and the turn goes on without excerpts
        (as a failing hook lets the turn through). Story 16: with `rerank`, the reranker's
        candidates, none of which goes to the context directly; `rerank_skipped_text`: why the
        reranking enabled does not apply to this turn, said by the step. J9: « Arrêter »
        (`cancel`) before a cloud question leaves ends the step as `cancelled`."""
        content = self._rag_content
        assert content is not None  # the brick is unavailable without it
        top_k = self.cfg.rag_top_k
        placement_text = content.placement_text
        if rerank:
            placement_text = content.rerank_search_placement_text.format(
                candidates=self.cfg.rag_rerank_candidates, keep=top_k
            )
            top_k = self.cfg.rag_rerank_candidates
        journal = self._journal()
        scope = {
            "step_id": f"{turn_id}.main.s{step}",
            "brick": "rag",
            "component": "rag.retriever",
            "actor": "harness",
            "trigger": "harness",
        }
        with scoped(**scope):
            journal.emit(
                "rag_search_started",
                {"query": message, "top_k": top_k, "phase_label": content.phase_label_text},
            )
            started = time.monotonic()
            model = self._rag_model
            cloud = isinstance(model, config.CloudEmbedding)
            failed_text: Message | None = None
            embedder = self._embedder
            if cancel is not None and isinstance(embedder, CloudEmbedder):
                embedder.use_cancel(cancel)
            try:
                excerpts = self._rag_current_retriever().search(message, top_k)
            except Exception as exc:  # noqa: BLE001 - AD-16: the turn goes on
                stopped = (
                    cloud
                    and cancel is not None
                    and cancel.cancelled
                    and isinstance(exc, EmbedderRefused)
                )
                if stopped:
                    failed_text = Message("session.rag.cloud.search_stopped")
                else:
                    if cloud:  # J9: « recherche indisponible », its reason kept for the card
                        failed_text = self._rag_cloud_failed(model, exc)
                    self._error(
                        Message("session.rag.search_failed.message"),
                        exc,
                        Message("session.rag.search_failed.effect"),
                    )
                journal.emit(
                    "rag_search_ended",
                    {
                        "status": "cancelled" if stopped else "error",
                        "excerpts": [],
                        "placement_text": placement_text,
                        "error_text": failed_text
                        or Message(
                            "session.rag.search_failed.text",
                            kind=type(exc).__name__,
                            cause=Lazy(lambda lang, e=exc: rag_index.exception_text(e, lang)),
                        ),
                        "duration_ms": _ms(time.monotonic() - started),
                        "rerank_skipped_text": rerank_skipped_text,
                    },
                )
                if cloud:
                    self._emit_bricks()
                    self._emit_architecture()
                return []
            if cloud and self._rag_outage is not None:  # it answers again
                self._rag_outage = None
                self._emit_bricks()
            journal.emit(
                "rag_search_ended",
                {
                    "status": "ok",
                    "excerpts": [e.payload() for e in excerpts],
                    "placement_text": placement_text,
                    "error_text": None,
                    "duration_ms": _ms(time.monotonic() - started),
                    "rerank_skipped_text": rerank_skipped_text,
                },
            )
        return excerpts

    def _rag_rerank_step(
        self,
        turn_id: str,
        step: int,
        message: str,
        candidates: list[Excerpt],
        cancel: CancelToken,
    ) -> list[Excerpt]:
        """Story 16 (AD-2, AD-22): the reranking, a step of the harness with its pair of
        events and its progress after each candidate. Each candidate is scored with the query;
        the order before and after is traced (by `chunk_id`: the texts are the search's), and
        the first `top_k` after reranking are returned, numbered again from 1. A failure,
        scores that are not figures included, is traced and the turn goes on with the
        embedding's first `top_k`; « Arrêter » ends the step as `cancelled`."""
        content = self._rag_content
        assert content is not None  # the brick is unavailable without it
        keep = min(self.cfg.rag_top_k, len(candidates))
        placement_text = content.rerank_placement_text.format(candidates=len(candidates), keep=keep)
        journal = self._journal()
        scope = {
            "step_id": f"{turn_id}.main.s{step}",
            "brick": "rag",
            "component": RAG_RERANKER,
            "actor": "harness",
            "trigger": "harness",
        }

        def progress(done: int, total: int) -> None:
            with scoped(**scope):
                journal.emit("rag_rerank_progress", {"done": done, "total": total})

        with scoped(**scope):
            journal.emit(
                "rag_rerank_started",
                {
                    "query": message,
                    "candidates": len(candidates),
                    "keep": keep,
                    "phase_label": content.rerank_phase_label_text,
                },
            )
            started = time.monotonic()
            try:
                with self._lock:
                    reranker = self._reranker
                if reranker is None:
                    raise RuntimeRefused("session.rerank.not_loaded")
                # As the index embeds them: each excerpt with its document's title.
                passages = [f"{c.title_text}\n{c.text}" for c in candidates]
                raw = reranker.score(message, passages, lambda: cancel.cancelled, progress)
                if len(raw) != len(candidates):
                    raise ValueRefused(
                        "session.rerank.scores", scores=len(raw), excerpts=len(candidates)
                    )
                scores, truncated = [], []
                for item in raw:
                    value = float(item.score)  # raises on what is not a figure
                    if not math.isfinite(value):
                        raise ValueRefused("session.rerank.not_finite", score=repr(item.score))
                    scores.append(round(min(1.0, max(0.0, value)), 3))
                    truncated.append(bool(item.truncated))
            except Exception as exc:  # noqa: BLE001 - AD-16: the turn goes on
                stopped = isinstance(exc, RerankCancelled)
                if not stopped:
                    self._error(
                        Message("session.rerank.failed.message"),
                        exc,
                        Message("session.rerank.failed.effect", keep=keep),
                    )
                journal.emit(
                    "rag_rerank_ended",
                    {
                        "status": "cancelled" if stopped else "error",
                        "excerpts": [],
                        "keep": keep,
                        "placement_text": placement_text,
                        "error_text": (
                            Message("session.rerank.stopped")
                            if stopped
                            else Message(
                                "session.rerank.failed.text",
                                kind=type(exc).__name__,
                                cause=exc.message if isinstance(exc, KeyedError) else exc,
                                keep=keep,
                            )
                        ),
                        "duration_ms": _ms(time.monotonic() - started),
                    },
                )
                return candidates[:keep]
            # Stable: the reranker's score, then the embedding's rank.
            order = sorted(
                range(len(candidates)), key=lambda i: (-scores[i], candidates[i].position)
            )
            reranked = [
                {
                    "position": rank,
                    "before": candidates[i].position,
                    "chunk_id": candidates[i].chunk_id,
                    "doc_id": candidates[i].doc_id,
                    "title_text": candidates[i].title_text,
                    "score": scores[i],
                    "retrieval_score": candidates[i].score,
                    "truncated": truncated[i],
                }
                for rank, i in enumerate(order, start=1)
            ]
            journal.emit(
                "rag_rerank_ended",
                {
                    "status": "ok",
                    "excerpts": reranked,
                    "keep": keep,
                    "placement_text": placement_text,
                    "error_text": None,
                    "duration_ms": _ms(time.monotonic() - started),
                },
            )
        return [
            replace(candidates[i], position=rank) for rank, i in enumerate(order[:keep], start=1)
        ]

    def _run_tool(
        self,
        call: ToolCall,
        spec: ToolSpec,
        state: TurnState,
        cancel: CancelToken,
        effects: list[Effect],
        step_id: str,
        brick: str,
    ) -> tuple[str, str | None] | None:
        """AD-14: the single path of a checked call, `before_tool`, execution, `after_tool`.
        Returns the text reinjected and the id of the hook that blocked the call (then the tool
        never runs, and has no step), or `None` when the turn is stopped. H5's `ask_human`
        (story 8b) waits here; the sub-agent (story 9) goes through here."""
        self._agent_acted = True  # E1: the page Sécurité has something to show
        human_allowed = False
        decided = self._hook("before_tool", state, call=call, spec=spec)
        if decided is not None:
            hook_id, result = decided
            if result.decision == "block":  # not a new attempt (AD-10)
                confidential = hook_id == "h1" and result.rule_id == CONFIDENTIAL
                self._journal_hook_block(hook_id, call.name, result.rule_text, confidential)
                self._turn_summary["tool_blocked"] += 1  # Q14: asked, never ran
                self._guide_tool(call.name, False)
                return result.detail_text, hook_id
            if result.arguments is not None:
                call = replace(call, arguments=result.arguments)
            if result.decision == "ask_human" and result.preview is not None:
                answer = self._await_human(hook_id, call, result.preview)
                if answer == "cancelled":  # the turn stopped: no answer, no line
                    return None
                approved, held = answer == "approved", self._network_held(spec)
                # S37: allowed by the user but refused by the MCP policy, the call never runs:
                # its one line is the policy's refusal (`_mcp_conversation_policy`).
                overruled = spec.is_mcp and self._mcp_policy.rule_of(call.name) != "allow"
                if not (approved and overruled):
                    human_allowed = approved
                    self._journal_human_answer(hook_id, call.name, approved, held)
                if answer == "refused":  # nothing sent; not a new attempt either
                    self._turn_summary["tool_blocked"] += 1  # Q14
                    self._guide_tool(call.name, False)
                    return (
                        self._t(
                            "hooks.h5.refused", name=call.name, host=host(result.preview["url"])
                        ),
                        hook_id,
                    )
        bounded = (spec.network or spec.is_mcp) and spec.name != DELEGATE
        active = {h for h in state.hooks if h not in self._hooks_off}
        # A sub-agent's call runs inside `delegate`'s.
        outer, outer_allowed = self._call_rules, self._human_allowed
        self._call_rules = (state.permission_rules, "h1" in active, "h5" in active)
        self._human_allowed = human_allowed
        try:
            with scoped(step_id=step_id, brick=brick, component=spec.component):
                text = self._tool_executor.run(
                    call,
                    cancel,
                    effects,
                    apply=self._apply_now,
                    bound=partial(self._bound_result, target=state.target) if bounded else None,
                    hold=self._hold_network,
                )
        finally:
            self._call_rules, self._human_allowed = outer, outer_allowed
        if text is not None:
            self._turn_summary["tool_calls"] += 1  # Q14: a call that ran, even to an error
            self._guide_tool(call.name, True)
        if spec.is_mcp and text is not None:
            self._after_mcp_call(call.name, spec)
        if spec.network or spec.is_mcp:
            self._emit_architecture()  # its contact state may have changed
        if text is None or (spec.name == DELEGATE and cancel.cancelled):
            return None  # AD-11: a delegation stopped ends the turn, no other call
        self._hook("after_tool", state, call=call, spec=spec, result=text)
        return text, None

    def _guide_tool(self, name: str, ran: bool) -> None:
        """V7: a call of the main model over, for `tool_called` and `tool_asked` (`ran` false:
        blocked by a hook or refused); a sub-agent's own calls are not the model's."""
        if current().context_id == "main":
            self._guide_observe(("tool", name, ran))

    def _journal_hook_block(
        self, hook_id: str, tool: str, rule: str | None, confidential: bool
    ) -> None:
        """S37: a hook's block of a tool call, in the security journal: the hook, the tool and
        the permission rule; never the call's arguments (the hook's own `detail_text` has some)."""
        hook = hook_id.upper()
        reason = (
            self._t("security.hooks.blocked_rule", hook=hook, tool=tool, rule=rule)
            if rule
            else self._t("security.hooks.blocked", hook=hook, tool=tool)
        )
        self._record_security(
            "hook",
            f"hooks.{hook_id}",
            "blocked",
            reason,
            in_scenario=True,
            challenge=security_challenges.CONFIDENTIAL_READ if confidential else None,
        )

    def _journal_human_answer(self, hook_id: str, tool: str, approved: bool, held: bool) -> None:
        """S37: the user's answer to H5, in the security journal; never the request shown.
        `held`: the demonstration keeps an allowed call from leaving, and the line says so."""
        key = ("allowed_once_held" if held else "allowed_once") if approved else "refused"
        self._record_security(
            "human",
            tool,
            "allow_once" if approved else "deny",
            self._t(f"security.hooks.{key}", hook=hook_id.upper(), tool=tool),
            in_scenario=True,
            challenge=None if approved else security_challenges.REFUSED_SEND,
        )

    def _bound_result(
        self, text: str, target: ModelTarget = ACTIVE
    ) -> tuple[str, dict[str, Any] | None]:
        """Lot B (N3): a network or MCP tool's result cut to `[tools] result_max_tokens`,
        before the compression. The longest prefix that fits with the mention (a bisection on
        the characters), back to its last line break when that is in its second half; the
        mention says what was kept, for the model. Returns the text and, when it cut,
        `{tokens, total_tokens, estimated}` for `tool_ended`. In chat mode, counted with the
        provider's ratio even above 1: what it will count. Never raises (`_count_tokens`)."""
        limit = self.cfg.tool_result_max_tokens

        def count(piece: str) -> tuple[int, bool]:
            return self._count_tokens(piece, uncapped=True, target=target)

        total, estimated = count(text)
        if total <= limit:
            return text, None

        # Lot B (N3): the mention appended to the cut result, seen by the model, in the
        # session's language (languages 5/5): its length counts in the bound.
        def mention(kept: int) -> str:
            return "\n\n" + self._t("tools.truncated", kept=kept, total=total)

        def cut(prefix: str) -> tuple[str, int, bool]:
            kept, rough = count(prefix)
            return prefix + mention(kept), kept, rough

        # The mention at its widest (as many digits kept as in total): one count per step.
        widest = mention(total)
        low, high = 0, len(text) - 1  # the longest fitting prefix is in [low, high]
        while low < high:
            middle = (low + high + 1) // 2
            if count(text[:middle] + widest)[0] <= limit:
                low = middle
            else:
                high = middle - 1
        end = low
        line = text.rfind("\n", 0, end + 1)  # `text[end]` a break: the prefix ends a line
        if line >= end / 2 and line > 0:
            end = line
        prefix = text[:end].rstrip()
        bounded, kept, rough = cut(prefix)
        while prefix and count(bounded)[0] > limit:  # a tokenizer's quirk
            prefix = prefix[: len(prefix) * 9 // 10]
            bounded, kept, rough = cut(prefix)
        return bounded, {"tokens": kept, "total_tokens": total, "estimated": estimated or rough}

    def _apply_effects(
        self, effects: list[Effect], tool_step: dict[str, Any], loaded_in_turn: list[str]
    ) -> dict[str, Any]:
        """AD-23: the session applies a tool's effects; returns its reply step, which a
        loading meta-tool turns into what it loaded (AD-4, AD-25)."""
        for effect in effects:
            if isinstance(effect, ToolDocLoaded):
                tool_step |= self._apply_doc_loaded(effect.tool, loaded_in_turn)
            elif isinstance(effect, SkillLoaded):
                tool_step |= self._apply_skill_loaded(effect.skill_id)
        return tool_step

    def _await_human(self, hook_id: str, call: ToolCall, preview: dict[str, str]) -> str:
        """H5 (AD-13): `awaiting_human` until the user answers or stops the turn, without
        delay; on the hook's own step. Returns `approved`, `refused` or `cancelled`."""
        journal = self._journal()
        turn_id = current().turn_id or ""
        self._approvals += 1
        approval = _Approval(f"{turn_id}.a{self._approvals}")
        context_id = current().context_id or "main"  # `main` or `sub{n}` (AD-11)
        step = f"{turn_id}.{context_id}.h{self._hook_steps}"  # the step of H5's `hook_decided`
        with scoped(step_id=step, brick="hooks", component=f"hooks.{hook_id}"):
            # Answerable before its id is published, so no answer to it is ever refused.
            with self._lock:
                self._approval = approval
                waiting = self._cancel is None or not self._cancel.cancelled
                if waiting:
                    self.state, self.reason_text = "awaiting_human", _AWAITING_FR
                else:  # stopped just before
                    approval.decision = "cancelled"
            journal.emit(
                "approval_requested",
                {
                    "approval_id": approval.id,
                    "tool": call.name,
                    "destination": host(preview["url"]),
                    "preview": preview,
                },
            )
            if waiting:
                self._emit_state()
                approval.answered.wait()  # AD-13: no delay; `answer_approval` or `stop` wakes it
            with self._lock:
                decision, disable = approval.decision or "cancelled", approval.disable_hook
            journal.emit(
                "approval_resolved",
                {"approval_id": approval.id, "decision": decision, "hook_disabled": disable},
                actor="user",
            )
        if decision != "cancelled":  # stopped: the turn ends, no flash back to `turn`
            self._guide_observe(("event", "approval_resolved"))  # V7
            self._set_state("turn", self._turn_reason())
        if disable:  # off now, and for the rest of this turn despite its frozen state
            self._hooks_off.add(hook_id)
            with self._lock:
                self._hooks_enabled.discard(hook_id)
                self._sent = (*self._sent[:6], self._sent[6] - {hook_id})  # nothing pending
            self._emit_bricks()
            self._emit_architecture()
        return decision

    def _hook(
        self, point: HookPoint, state: TurnState, **ctx: Any
    ) -> tuple[str, HookResult] | None:
        """AD-13: calls the turn's active hooks of `point` in order, each decision emitted on
        a step of its own and its effects applied; the first `block` or `ask_human` stops
        there. Returns the deciding hook and its result: the blocking or asking one, else the
        last that modified. A failing hook or a decision not allowed at `point` is traced and
        counts as `allow`."""
        hooks = [
            h
            for h in self._hooks
            if h.id in state.hooks and h.id not in self._hooks_off and point in h.points
        ]
        if not hooks:
            return None
        journal = self._journal()
        turn_id = current().turn_id or ""
        texts = self._hooks_content
        decided: tuple[str, HookResult] | None = None
        for hook in hooks:
            # From this turn's start: another session's turn may share its id (AD-2).
            since = journal.events_since(self._turn_seq - 1)
            events = tuple(e for e in since if e.turn_id == turn_id)
            view = HookContext(
                point,
                turn_id,
                events=events,
                content=texts,
                context_id=current().context_id or "main",
                language=self._language,
                permission_rules=state.permission_rules,
                **ctx,
            )
            self._hook_steps += 1
            step_id = f"{turn_id}.{current().context_id or 'main'}.h{self._hook_steps}"
            label = self._hook_label(hook.id)
            with scoped(step_id=step_id, brick="hooks", component=f"hooks.{hook.id}"):
                try:
                    result = hook.fn(view)
                except Exception as exc:  # noqa: BLE001 - AD-16
                    self._error(
                        Message("session.hooks.failed.message", label=label),
                        exc,
                        Message("session.hooks.failed.effect"),
                    )
                    continue
                if result is None:  # not concerned: nothing is emitted
                    continue
                if result.decision not in ALLOWED[point]:
                    self._error(
                        Message(
                            "session.hooks.not_allowed.message",
                            label=label,
                            decision=result.decision,
                            point=point,
                        ),
                        Message("session.hooks.not_allowed.cause"),
                        Message("session.hooks.not_allowed.effect"),
                    )
                    result = replace(result, decision="allow")
                journal.emit(
                    "hook_decided",
                    {
                        "hook": hook.id,
                        "point": point,
                        "decision": result.decision,
                        "detail_text": result.detail_text,
                        "hook_text": label,
                        "point_text": texts.points[point] if texts else point,
                    }
                    | (
                        {"rule_id": result.rule_id, "rule_text": result.rule_text}
                        if result.rule_text is not None
                        else {}
                    ),
                )
                for effect in result.effects:  # AD-23: the session alone writes
                    if isinstance(effect, AuditAppend):
                        self._apply_audit(effect.lines)
            if result.decision == "block":
                return hook.id, result
            if result.decision == "ask_human":  # with the arguments modified before it
                call = ctx.get("call")
                return hook.id, replace(result, arguments=call.arguments if call else None)
            if result.decision == "modify":
                decided = (hook.id, result)
                if result.arguments is not None and ctx.get("call") is not None:
                    ctx["call"] = replace(ctx["call"], arguments=result.arguments)
        return decided

    def _apply_audit(self, lines: list[str]) -> None:
        """`AuditAppend`: appended to `audit.log` in the data folder (AD-20, AD-23)."""
        path = config.audit_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as file:
                file.write("".join(f"{line}\n" for line in lines))
        except OSError as exc:
            self._error(
                Message("session.hooks.audit_unwritable.message"),
                exc,
                Message("session.hooks.audit_unwritable.effect"),
            )
            return
        with scoped(component=AUDIT):
            self._journal().emit("effect_applied", {"effect": "audit_append", "lines": lines})

    def _apply_doc_loaded(self, tool: str, loaded_in_turn: list[str]) -> dict[str, Any]:
        """`ToolDocLoaded`: the documentation is loaded for the conversation and callable now.
        Returns what its reply step becomes: documentation of its server's tool (AD-4), and a
        stub in the history of the next turns in chat mode (locally the documentation stays
        whole there, D16-b: `_step_messages`)."""
        with self._lock:
            self._loaded_docs.add(tool)
        if tool not in loaded_in_turn:
            loaded_in_turn.append(tool)
        spec = self._registry.get(tool)
        return {
            "kind": SegmentKind.TOOL_CATALOG,
            "brick": "mcp",
            "component": spec.component if spec else "core.harness",
            "stub": self._t("session.stubs.doc", tool=tool),
        }

    def _apply_skill_loaded(self, skill_id: str) -> dict[str, Any]:
        """`SkillLoaded`: the skill is loaded for the conversation. Its body answers the call
        in this turn and joins the system message from the next one, the history keeping a
        stub in its place (AD-25)."""
        with self._lock:
            self._loaded_skills.add(skill_id)
        self._emit_architecture()  # the node shows « chargé »
        return {
            "kind": SegmentKind.SKILL_BODY,
            "brick": "skills",
            "component": f"skills.{skill_id}",
            "stub": self._t("session.stubs.skill", skill=self._skill_label(skill_id)),
        }

    def _after_mcp_call(self, name: str, spec: ToolSpec) -> None:
        """A call that could not reach its server (transport, delay) makes it unavailable."""
        contact, why = self._tool_executor.contact.get(name, ("available", None))
        if contact == "unavailable":
            self._mcp_failed(spec.component.removeprefix("mcp."), why)

    def _new_call_id(self, step_id: str, index: int) -> str:
        """AD-4: the session's `tool_call_id`, checked unique within the turn."""
        call_ref = tool_call_id(step_id, index)
        if call_ref in self._call_ids:
            self._error(
                Message("session.call_id.message"),
                Message("session.call_id.cause", ref=f"{step_id}#{index}", call_ref=call_ref),
                Message("session.call_id.effect"),
            )
        self._call_ids.add(call_ref)
        return call_ref

    def _emit_limit(self, limit: str, n: int) -> None:
        self._journal().emit(
            "limit_reached",
            {"limit": limit, "message_text": self._t(f"session.limits.{limit}", n=n)},
        )

    def _check_prefix(
        self, previous_ids: list[int], raw: str, ids: list[int], engine: Engine
    ) -> None:
        """AD-4: within a turn, call n+1 should extend call n and its output (append only).
        `engine`: the one that answered them."""
        expected = previous_ids + engine.tokenize(raw)
        common = _common_prefix(expected, ids)
        if common < len(expected):
            self._journal().emit(
                "prefix_not_reused",
                {
                    "common_tokens": common,
                    "again_tokens": len(ids) - common,  # lot 1 of 2026-10-04: read again
                    "cause": "in_turn",
                    "message_text": (
                        self._t(
                            "session.prefix.in_turn",
                            common=self._n(common),
                            expected=self._n(len(expected)),
                        )
                    ),
                },
            )

    def _keep_cache(self, ids: list[int], out: _ModelOutput | None) -> None:
        """Lot A (AD-4): after a call of the main context, the ids its engine holds: its own
        word when it gives it, else the ids sent followed by the output (the ids sent alone
        when the call failed)."""
        cached = _engine_cached_ids(self._engine)
        if cached is None:
            cached = list(ids)
            if out is not None and out.raw and self._engine is not None:
                try:
                    cached += self._engine.tokenize(out.raw)
                except Exception:  # noqa: BLE001 - a server gone: the ids sent alone
                    pass
        self._main_cache = cached
        self._cache_evicted = None  # the main context is back in the engine's cache
        self._turn_called = True

    def _check_reuse(
        self, rendered: RenderedContext, previous: tuple[list[int], str] | None
    ) -> None:
        """Lot A (AD-4, append only over the conversation): within a turn, `_check_prefix`;
        at a turn's first call, the ids the engine holds for the main context must be a
        prefix of the new ones, else `prefix_not_reused` with its cause; after a sub-agent
        whose context stayed in the engine's cache, `subagent` at the next call."""
        ids, evicted = rendered.ids, self._cache_evicted
        if previous is not None and evicted is None:
            assert self._engine is not None
            self._check_prefix(*previous, ids, self._engine)
            return
        cause = None
        cleared = False
        if previous is None:  # the turn's first call: what happened since the last one
            cause, self._cache_cause = self._cache_cause, None
            cleared, self._cache_cleared = self._cache_cleared, False
            if cause is None and self._last_status not in (None, "completed"):
                cause = "abandoned"
        if evicted is not None:  # the engine holds the sub-agent's context, not the main one
            cached = _engine_cached_ids(self._engine) or []
            # J14: within a turn, the compression that took the cache names itself.
            cause = cause or self._cache_cause or "subagent"
            self._cache_cause = None
        else:
            cached = self._main_cache
            if cleared and cached == []:  # V1.3 story 3: emptied since, refilled by nothing
                cause = "cache_cleared"  # over a pending cause: why nothing at all is reused
            elif cached is None or ids[: len(cached)] == cached:
                return
        common = _common_prefix(cached, ids)
        cause = cause or self._diverging_cause(rendered, common)
        evicted_why = Message(f"session.prefix.evicted.{evicted}") if evicted else ""
        why = self._t(f"session.prefix.causes.{cause}", why=evicted_why)
        again = len(ids) - common
        hybrid = self._t("session.prefix.hybrid", tokens=self._n(len(ids)))
        if not again:  # the new ids end inside the cache: nothing new, but a cut
            tail = self._t(
                "session.prefix.in_cache",
                tokens=self._n(len(ids)),
                cached=self._n(len(cached)),
                hybrid=hybrid,
            )
        elif cached:
            tail = self._t(
                "session.prefix.partly",
                common=self._n(common),
                cached=self._n(len(cached)),
                again=self._n(again),
                end=hybrid if common else ".",
            )
        else:
            tail = self._t("session.prefix.all", again=self._n(again))
        self._journal().emit(
            "prefix_not_reused",
            {
                "common_tokens": common,
                "again_tokens": again,  # lot 1 of 2026-10-04: the tokens read again
                "cause": cause,
                "message_text": why + tail,
            },
        )

    def _diverging_cause(self, rendered: RenderedContext, common: int) -> str:
        """The cause named by the segment holding the first byte that differs: the system
        message (its texts and the template between them) `system`, `history`, or
        `template`."""
        assert self._engine is not None
        segments = rendered.segments
        if not segments:
            return "template"
        try:
            offset = len(b"".join(self._engine.token_pieces(rendered.ids[:common])))
        except Exception:  # noqa: BLE001 - AD-16: the cause stays unnamed
            return "template"
        ends = list(accumulate(len(s.text.encode("utf-8")) for s in segments))
        index = min(bisect.bisect_right(ends, offset), len(segments) - 1)
        # The system message: the leading run of its texts and of the template around them
        # (a skill or a documentation loaded in the turn comes later, after the history). Read
        # on the new render and on the previous one: a text removed (system prompt switched
        # off) leaves no segment in the new render. In the previous one, a removed tools header
        # alone is a brick switched off (`template`), not a changed text.
        for run, kinds in (
            (segments, _SYSTEM_KINDS),
            (self._main_segments or [], _SYSTEM_KINDS_NO_TOOLS),
        ):
            if self._in_system_run(run, kinds, offset):
                return "system"
        return "history" if segments[index].kind in _CONVERSATION_KINDS else "template"

    @staticmethod
    def _in_system_run(segments: list[Any], kinds: set[SegmentKind], offset: int) -> bool:
        """Whether `offset` falls in the leading run of system texts (`kinds`) and template
        text of `segments`, up to the last system text, or inside the template left after it
        (a template that puts the tools before the system prompt)."""
        system_end = None
        run_end = 0
        end = 0
        for segment in segments:
            end += len(segment.text.encode("utf-8"))
            if segment.kind in kinds:
                system_end = end
            elif segment.kind != SegmentKind.TEMPLATE:
                break
            run_end = end
        return system_end is not None and (offset <= system_end or offset < run_end)

    def _emit_overflow(
        self,
        payload: dict[str, Any],
        raw_used: int | None = None,
        main: tuple[TurnState, str, list[dict[str, Any]]] | None = None,
    ) -> None:
        """`raw_used` (chat mode): the raw sum of the estimates, which decided the block
        (AD-4), cited « ≈ ». V1.4 story 4: `main`, the main chat's refused call (its state,
        message and steps), whose strategies become clickable (`choices`)."""
        used, usable = payload["used"], payload["usable"]
        shown = f"≈ {self._n(raw_used)}" if raw_used is not None else self._n(used)
        tokens = dict.fromkeys(_OVERFLOW_CAUSES, 0)
        for segment in payload["segments"]:
            kind = _OVERFLOW_GROUP.get(segment["kind"], segment["kind"])
            if kind in tokens:  # every kind but the template
                tokens[kind] += segment["tokens"]
        heaviest = max(tokens, key=tokens.__getitem__)  # ties: the message
        with self._lock:
            lazy = self._sent[4]  # the mode frozen for this turn by `send`
        full = heaviest == SegmentKind.TOOL_CATALOG and not lazy
        if full:
            cause = self._t("session.overflow.tool_catalog_full")
        elif heaviest == SegmentKind.TOOL_RESULT:
            cause = self._t(
                "session.overflow.causes.tool_result", compression=self._compression_hint_fr()
            )
        else:
            cause = self._t(f"session.overflow.causes.{heaviest.value}")
        if self._ratio_key() == "sub" and self._subagent_content is not None:
            cause = self._subagent_content.overflow_cause_text  # AD-11: the sub-agent's context
        self._journal().emit(
            "context_overflow",
            {
                "used": used if raw_used is None else raw_used,
                "usable": usable,
                "message_text": self._t(
                    "session.overflow.message",
                    shown=shown,
                    usable=self._n(usable),
                    window=self._n(payload["window"]),
                    reserve=self._n(payload["reserve"]),
                    cause=cause,
                ),
                "strategies_text": [
                    self._t(f"session.overflow.strategies.{s}") for s in _OVERFLOW_STRATEGIES
                ],
            }
            | self._overflow_choices(main),
        )

    def _compression_hint_fr(self) -> str:
        """Lot B: « allumez la compression » only when the brick is available and off."""
        if "compression" not in self._bricks or not self._availability("compression")[0]:
            return ""
        with self._lock:
            off = "compression" not in self._wanted
        return self._t("session.overflow.compression") if off else ""

    def _call_model(
        self,
        rendered: RenderedContext | RenderedChat,
        cancel: CancelToken,
        tools: tuple[str, ...],
        reserve: int,
        reasons: bool = False,
        sampling: Sampling | None = None,
        on_token: Callable[[Fragment, str, list[tuple[str, str]]], None] | None = None,
        candidates: int = 0,
        registry: ToolRegistry | None = None,
        withhold: bool = False,
        error_effect: Message | None = None,
        witness: llm_witness.LabModel | None = None,
        target: ModelTarget = ACTIVE,
    ) -> _ModelOutput:
        """One streamed call of at most `reserve` output tokens (AD-9); with tools on, its
        `<tool_call>` blocks are parsed, outside the reasoning (AD-6). `reasons`: the model
        reasons in this call (`_reasoning_on`), which the reasoning budget requires (lot C).
        Story 29, the « LLM nu » screen: `sampling` is passed to the engine only when given
        (an engine with four arguments stays valid), and `on_token(fragment, channel)` is
        called for each fragment that carries a token, with the splitter's parts of its text;
        the trace says which sampling. Lot 4 of 2026-10-04 (AD-27): `registry`, the MCP
        workshop's, whose schemas parse the calls; its calls' ids are not the turn's
        (`_call_ids` untouched). Local engine only: the workshop's cloud calls go through
        `run_call` directly. J14: `error_effect`, what the `harness_error` of a failed call
        says happens next, when the turn goes on (a compression's rewrite). S3: `witness`,
        the LLM workshop's witness called in place of the active model (a local render). L2:
        `target`, the model called, the one `rendered` was written for."""
        if isinstance(rendered, RenderedChat):
            return self._call_model_chat(rendered, cancel, reserve, withhold, error_effect, target)
        if (local := self._loaded_local(target)) is not None:  # L3: the sub-agent's own model
            witness = local.lab()
            error_effect = error_effect or Message("delegation.error.effect")
        else:
            assert target.kind == "active"  # a local render goes to the engine it was written for
        assert witness is not None or (self._engine is not None and self._caps is not None)
        # GreenOps: CodeCarbon started before the call, so that neither `prompt_ms` nor the
        # read rate counts its start; the whole machine for a served model (another process).
        # Stopped whatever happens (`stop` is idempotent: `end` stops it first).
        # Read once, the model loaded now (a swap waits for idle).
        active = self._active
        served = witness.served if witness else active is not None and active.kind == "server"
        measure = self._local_meter.start(machine=served)
        try:
            return self._call_model_local(
                rendered,
                cancel,
                tools,
                reserve,
                reasons,
                sampling,
                on_token,
                candidates,
                measure,
                registry,
                withhold,
                error_effect,
                witness,
            )
        finally:
            measure.stop()

    def _call_model_local(
        self,
        rendered: RenderedContext,
        cancel: CancelToken,
        tools: tuple[str, ...],
        reserve: int,
        reasons: bool,
        sampling: Sampling | None,
        on_token: Callable[[Fragment, str, list[tuple[str, str]]], None] | None,
        candidates: int,
        measure: Measure,
        registry: ToolRegistry | None = None,
        withhold: bool = False,
        error_effect: Message | None = None,
        witness: llm_witness.LabModel | None = None,
    ) -> _ModelOutput:
        """`_call_model` on a local engine, under its CodeCarbon `measure`. `withhold`
        (story 5): the answer's text is never streamed, nor in `model_call_ended` when the
        call ends without a tool call; `turn_ended` carries it once checked."""
        engine = self._engine if witness is None else witness.engine
        caps = self._caps if witness is None else witness.caps
        assert engine is not None and caps is not None
        step_id = current().step_id or ""
        journal = self._journal()
        started = time.monotonic()
        journal.emit(
            "model_call_started",
            {
                "phase_label": self._t(
                    "session.reading_context", tokens=self._n(len(rendered.ids))
                ),
                "sampling": self._sampling_trace(sampling, local=witness is not None),
            }
            | ({"withheld": True} if withhold else {}),
        )
        extra: dict[str, Any] = {"sampling": sampling} if sampling is not None else {}
        if candidates:  # story 29, increment 4: the in-process engine only
            extra["candidates"] = candidates
        tags = caps.reasoning_tags
        splitter = ChannelSplitter(
            tags,
            in_reasoning=bool(tags) and rendered.prompt.rstrip().endswith(tags[0]),
            tool_tags=tool_call_tags(caps.tool_call_parser) if tools else None,
        )
        # Lot C (N4): a reasoning longer than the budget is closed by the harness, the rest
        # of the reserve going to the answer; only when the call reasons and the reserve
        # leaves the answer at least the floor.
        budget = self.cfg.reasoning_budget_tokens
        budget = budget if tags and reasons and reserve - budget >= MIN_REASONING_BUDGET else None
        # The last generation: its output tokens could reach `limit`, after `before` (AD-9).
        limit, before = reserve, 0
        raw: list[str] = []
        channels: dict[str, list[str]] = {"reasoning": [], "text": [], "tool_call": []}
        pending: list[tuple[str, str]] = []
        first_at: float | None = None
        last_flush = started
        output_tokens = 0
        reasoning_tokens = 0
        # Story 7 (CAP-7): the first generation's own prompt-cache reuse, as its engine says
        # (a later generation of the same call mostly re-reads what the first one just left).
        kv_reuse: tuple[int, float] | None = None
        # The prompt tokens each generation evaluated, as its engine says (AD-4).
        evaluations: list[int | None] = []
        stop_reason = "stop"

        def flush() -> None:
            nonlocal last_flush
            while pending:
                channel = pending[0][0]
                text = ""
                while pending and pending[0][0] == channel:
                    text += pending.pop(0)[1]
                journal.emit("model_delta", {"channel": channel, "text": text}, actor="model")
            last_flush = time.monotonic()

        def take(parts: list[tuple[str, str]]) -> None:
            for channel, text in parts:
                channels[channel].append(text)
                if not (withhold and channel == "text"):
                    pending.append((channel, text))

        def end(reason: str, tool_calls: list[ToolCall] = ()) -> None:
            ended = time.monotonic()
            first = first_at or ended
            gen_ms = _ms(ended - first)
            if not evaluations:  # the engine failed before any generation was read
                evaluations.append(_evaluated(engine))
            # A server's count comes in its last chunk, never read after a cut: the known ones.
            known = [n for n in evaluations if n is not None]
            evaluated = sum(known) if known else None
            # S3: never the witness's, these are the active model's rates.
            if (
                first_at is not None and witness is None
            ):  # story 26: the read of the first generation's prompt
                self._note_read_rate(evaluations[0], _ms(first - started))
                self._note_gen_rate(output_tokens, gen_ms)  # V1.4 story 4
            impact = measure.stop()  # GreenOps: its footprint, or why it has none...
            if reason == "error" and first_at is None:  # ...none for a call without output,
                impact = Impact(impact.method)  # as a cloud call refused before any
            # Story 5: the final answer stays out of the trace until its guardrails' check.
            hidden = withhold and not tool_calls
            kv_fields = self._kv_fields(kv_reuse, evaluations[0])
            cache_cells = self._local_cache_cells(kv_reuse, evaluations[0], len(rendered.ids))
            journal.emit(
                "model_call_ended",
                {
                    "raw_output": "" if hidden else "".join(raw),
                    "reasoning": "".join(channels["reasoning"]),
                    "text": "" if hidden else "".join(channels["text"]),
                    "tool_calls": [{"name": c.name, "arguments": c.arguments} for c in tool_calls],
                    "prompt_tokens": len(rendered.ids),
                    "output_tokens": output_tokens,
                    "prompt_ms": _ms(first - started),
                    "gen_ms": gen_ms,
                    "stop_reason": reason,
                    "duration_ms": _ms(ended - started),
                    "output_tps": output_tps(output_tokens, gen_ms),
                    "usage_source": "engine",
                    "evaluated_tokens": evaluated,
                }
                | kv_fields
                | cache_cells
                | impact.fields(self._language)
                | ({} if reason == "error" and first_at is None else {"hosting": "local"})
                # S13: a footprint missing for want of CodeCarbon offers « Installer ».
                | ({} if impact.estimated else {"impact_install": missing_extra(impact.note_text)}),
                actor="model",
            )
            # Story 9 (CAP-7, bilan de séance): time this call's own KV-cache reuse evited,
            # from the same two fields the « Mémoire de contexte » line already shows.
            kv_time_saved_s = None
            rate = kv_fields.get("kv_prompt_per_second")
            if rate:
                kv_time_saved_s = kv_fields["kv_cache_tokens"] / rate
            # V1.3 CAP-3: its cache cells join the bilan (not a call refused before any output).
            counted = None if reason == "error" and first_at is None else cache_cells
            self._count_impact(impact, kv_time_saved_s, counted, _ms(ended - started))
            # Story 7 (CAP-7): this call's own tokens, for the sub-agent's dedicated line
            # (within a turn only, like `_count_impact`: the labs have none).
            if current().turn_id is not None:
                self._turn_call_tokens.append((len(rendered.ids), output_tokens))
                self._turn_summary["model_calls"] += 1

        def generate(ids: list[int], max_tokens: int, cut_at: int | None) -> str:
            """One generation of the engine, its tokens counted after the ones before it;
            `cut`: the reasoning reached `cut_at` tokens without closing, the generation is
            stopped there (lot C)."""
            nonlocal first_at, output_tokens, reasoning_tokens, kv_reuse
            base, reason = output_tokens, "stop"
            pieces = False  # the engine gives each token's bytes (story 29)
            fragments = engine.complete(ids, caps.stop_sequences, max_tokens, cancel, **extra)
            try:
                for fragment in fragments:
                    produced = base + fragment.output_tokens
                    new, output_tokens = produced - output_tokens, produced
                    if first_at is None and output_tokens:
                        first_at = time.monotonic()
                        journal.emit("model_first_token", {}, actor="model")
                    raw.append(fragment.text)
                    before = splitter.channel
                    parts = splitter.feed(fragment.text)
                    take(parts)
                    # Story 29: one call per token. An engine that gives pieces ends with a
                    # fragment of held-back text only: not a token of its own.
                    pieces = pieces or fragment.piece is not None
                    carries = fragment.piece is not None if pieces else bool(fragment.text)
                    if on_token is not None and carries:
                        # The token's channel: its first part's, else where it started.
                        on_token(fragment, parts[0][0] if parts else before, parts)
                    if splitter.channel == "reasoning":
                        reasoning_tokens += new
                    if fragment.stop_reason:
                        reason = fragment.stop_reason
                    elif (
                        cut_at is not None
                        and reasoning_tokens >= cut_at
                        and fragment.text  # else the engine holds bytes back
                        and fragment.output_tokens < max_tokens  # else `length` follows
                        and splitter.channel == "reasoning"
                        and (
                            # never inside a closing tag, nor after a blank, which the
                            # history's render trims (AD-4)...
                            not splitter.holding
                            and not "".join(channels["reasoning"][-1:])[-1:].isspace()
                            # ...unless waiting would eat the answer's floor
                            or max_tokens - fragment.output_tokens <= MIN_REASONING_BUDGET
                        )
                    ):
                        reason = "cut"
                        break
                    if pending and time.monotonic() - last_flush >= DELTA_INTERVAL_S:
                        flush()
            finally:
                fragments.close()  # stops the engine's generation when cut (lot C)
                evaluations.append(_evaluated(engine))
                if len(evaluations) == 1:  # the first generation only, like `evaluations[0]`
                    kv_reuse = _kv_reuse(engine)
            return reason

        try:
            stop_reason = generate(rendered.ids, reserve, budget)
            if stop_reason == "cut" and cancel.cancelled:
                stop_reason = "cancelled"
            elif stop_reason == "cut":
                assert budget is not None and tags  # a cut needs both
                closure = self._reasoning_closure(tags[1], caps)
                ids = self._relaunch_ids(rendered.ids, "".join(raw), closure, engine)
                # AD-9: the room left after the prompt, the output and the closure.
                limit = left = len(rendered.ids) + reserve - len(ids)
                before = output_tokens
                journal.emit(
                    "reasoning_cut",
                    {
                        "budget": budget,
                        "reasoning_tokens": reasoning_tokens,
                        "answer_reserve": left,
                        "message_text": self._t(
                            "session.reasoning.cut",
                            tokens=self._n(reasoning_tokens),
                            budget=self._n(budget),
                            tag=tags[1],
                            left=self._n(left),
                        ),
                    },
                )
                raw.append(closure)  # the closure, as if the model had written it (AD-4)
                take(splitter.feed(closure))
                flush()
                stop_reason = generate(ids, left, None)
            take(splitter.flush())
            flush()
        except ServerError as error:  # story 18: the local server stopped or refused
            flush()
            end("error")
            effect = Message("session.turn.over")
            # E119: back once the turn ends; only a workshop turn goes back (`_turn_ctx`), the
            # « LLM nu » screen keeps the reason without a promise nor a pending way back.
            # L3: nor the sub-agent's own model: the main one stays.
            back_possible = self._turn_ctx is not None and witness is None
            if isinstance(error, UnsupportedArchitecture) and back_possible:
                with self._lock:
                    self._unsupported = error
                    back = self._way_back()
                effect = (
                    Message("session.load.unsupported.back", label=back.label)
                    if back is not None
                    else Message("session.load.unsupported.none")
                )
            effect = error_effect or effect
            self._error(getattr(error, "message", None) or error.message_text, error.cause, effect)
            return _ModelOutput("error")
        except Exception:
            flush()
            end("error")
            raise
        out = _ModelOutput(
            status="cancelled" if stop_reason == "cancelled" else "completed",
            raw="".join(raw),
            text="".join(channels["text"]),
            reasoning="".join(channels["reasoning"]),
            answer=splitter.outside,
        )
        if tools and out.status == "completed":
            assert caps.tool_call_parser is not None  # the brick requires it (AD-6)
            known = registry or self._registry
            schemas = {name: spec.params for name in tools if (spec := known.get(name))}
            out.calls, out.malformed = parse_tool_calls(
                out.answer,  # a `<tool_call>` inside the reasoning never counts (AD-6)
                caps.tool_call_parser,
                schemas,
            )
        if stop_reason != "length":
            out.ids = [
                tool_call_id(step_id, j) if registry is not None else self._new_call_id(step_id, j)
                for j in range(len(out.calls))
            ]
        end(stop_reason, out.calls)

        if stop_reason == "length":
            journal.emit(
                "output_truncated",
                {
                    "channel": splitter.channel,
                    "output_tokens": output_tokens - before,
                    "max_tokens": limit,
                },
            )
            if splitter.channel != "tool_call":
                return _ModelOutput("limit")
            # AD-9: cut inside a tool call, the output follows the malformed-call path.
            fragment = out.malformed.fragment if out.malformed else out.raw
            out.calls, out.ids, out.malformed = (
                [],
                [],
                Malformed(fragment, Message("tools.parser.cut", limit=self._num_lazy(limit))),
            )
        return out

    @staticmethod
    def _reasoning_closure(closing_tag: str, caps: Capabilities) -> str:
        """Lot C (N4): what the harness writes to close a reasoning cut at the budget, the
        text the template writes between reasoning and answer (`reasoning_wrap`, Qwen3.5:
        `"\\n</think>\\n\\n"`), so that the answer goes on as the template renders it (AD-4);
        else the closing tag followed by a blank line."""
        wrap = reasoning_wrap(caps.chat_template) if caps.chat_template else None
        if wrap is not None and closing_tag in wrap[1]:
            return wrap[1]
        return closing_tag + "\n\n"

    @staticmethod
    def _relaunch_ids(
        prompt_ids: list[int], produced: str, closure: str, engine: Engine
    ) -> list[int]:
        """Lot C (AD-4): the ids of the relaunch after a cut reasoning. The engine's cached
        ids when they extend the prompt with bytes of what was produced, followed by the rest
        and the closure: nothing already evaluated is tokenized again, which a hybrid model
        would read again in full. Else the prompt followed by the output and the closure."""
        cached = _engine_cached_ids(engine)
        if cached is not None and cached[: len(prompt_ids)] == prompt_ids:
            try:
                done = b"".join(engine.token_pieces(cached[len(prompt_ids) :]))
                data = produced.encode("utf-8")
                if data.startswith(done):
                    rest = data[len(done) :].decode("utf-8")  # a cut character: the fallback
                    return cached + engine.tokenize(rest + closure)
            except Exception:  # noqa: BLE001 - AD-16: the ids of the output instead
                pass
        return list(prompt_ids) + engine.tokenize(produced + closure)

    @staticmethod
    def _local_cache_cells(
        reuse: tuple[int, float | None] | None, evaluated: int | None, prompt_tokens: int
    ) -> dict[str, Any]:
        """V1.3 CAP-1: `model_call_ended`'s cache cells of a local call, from its first
        generation, as its engine counts them: read = the server's `cache_n`, else the prompt
        less what the engine evaluated; written = the rest. No « uncached » locally (the
        engine keeps all it evaluates); none of them when the engine says nothing."""
        cells: dict[str, Any] = {
            "cache_origin": "local",
            "cache_read_tokens": None,
            "cache_write_tokens": None,
            "cache_write_1h_tokens": None,
            "cache_uncached_tokens": None,
        }
        if reuse is not None:
            read: int | None = reuse[0]
        elif evaluated is not None:
            read = prompt_tokens - evaluated
        else:
            return cells
        read = max(0, min(read, prompt_tokens))
        cells["cache_read_tokens"] = read
        cells["cache_write_tokens"] = prompt_tokens - read
        return cells

    @staticmethod
    def _kv_fields(reuse: tuple[int, float | None] | None, evaluated: int | None) -> dict[str, Any]:
        """Story 7 (CAP-7): `model_call_ended`'s KV-cache fields, from the first generation.
        The rate only when that generation read at least `READ_MIN_TOKENS` tokens: measured
        on a handful (a prompt almost wholly reused), it is overhead, not a read rate."""
        if reuse is None:
            return {}
        cache_n, rate = reuse
        fields: dict[str, Any] = {"kv_cache_tokens": cache_n}
        if rate and evaluated is not None and evaluated >= READ_MIN_TOKENS:
            fields["kv_prompt_per_second"] = rate
        return fields

    def _turn_cost(self, costs: list[CallCost] | None = None) -> dict[str, Any]:
        """FinOps: `turn_ended`'s cost fields, the sums of the turn's cloud calls (sub-agent
        included); none when no call of the turn had a price. Story 7: also used on a slice
        of `_turn_costs` for the sub-agent's own line."""
        costs = self._turn_costs if costs is None else costs
        if not costs:
            return {}
        return {
            "cost_in_usd": sum(c.input_usd for c in costs),
            "cost_out_usd": sum(c.output_usd for c in costs),
            "cost_source": "estimate" if any(c.source == "estimate" for c in costs) else "api",
        }

    def _turn_summary_payload(self) -> dict[str, Any]:
        """Story Q14: `turn_ended.summary`, a copy of what the turn called and read."""
        return self._turn_summary | {"files": list(self._turn_summary["files"])}

    def _turn_impact(self, impacts: list[Impact] | None = None) -> dict[str, Any]:
        """GreenOps: `turn_ended`'s footprint fields, the sums of the turn's estimated
        footprints (min and max, sub-agent included); none when no call of the turn had one.
        Story 7: also used on a slice of `_turn_impacts` for the sub-agent's own line."""
        everything = self._turn_impacts if impacts is None else impacts
        impacts = [i for i in everything if i.estimated]
        missing = len(everything) - sum(i.measured for i in everything)
        # U5: said beside the sums, which leave these calls out (never counted as 0).
        left_out = {"unmeasured_calls": missing} if missing else {}
        if not impacts:
            return left_out
        water = [i for i in impacts if i.water_l_min is not None]
        if water:
            left_out |= {
                "water_l_min": sum(i.water_l_min for i in water),
                "water_l_max": sum(i.water_l_max for i in water),
            }
        return left_out | {
            "energy_wh_min": sum(i.energy_wh_min for i in impacts),
            "energy_wh_max": sum(i.energy_wh_max for i in impacts),
            "gco2e_min": sum(i.gco2e_min for i in impacts),
            "gco2e_max": sum(i.gco2e_max for i in impacts),
        }

    def _count_impact(
        self,
        impact: Impact,
        kv_time_saved_s: float | None = None,
        cache: dict[str, Any] | None = None,
        duration_ms: int | None = None,
    ) -> None:
        """GreenOps: a local call's estimated footprint joins the session's registry (then
        `consumption_updated`) and, within a turn, the turn's sums; a local call costs
        nothing. Story 9 (CAP-7): `kv_time_saved_s` (the call's own KV-cache reuse, when the
        engine said one) joins the running total too, even without an estimated footprint. U5:
        a call that gave an output (`cache`) is counted even unmeasured, with its duration."""
        estimated = impact.estimated
        if not estimated and kv_time_saved_s is None and cache is None:
            return
        # The « LLM nu » screen has no turn.
        if (estimated or cache is not None) and current().turn_id is not None:
            self._turn_impacts.append(impact)
        journal = self._journal()
        record_spend(
            None,
            self.cfg.eur_per_usd,
            lambda spend: journal.emit("consumption_updated", spend),
            impact=impact,
            kv_time_saved_s=kv_time_saved_s,
            cache=cache,
            in_conversation=current().turn_id is not None,
            hosting=None if cache is None else "local",
            duration_ms=duration_ms,
            lang=self._language,
        )

    def consumption(self) -> dict[str, Any] | None:
        """FinOps, `/api/state`: the session's API spend (and GreenOps footprint) as the last
        `consumption_updated` says it, for a reloaded page; `None` before the first paid call
        or call with a footprint."""
        return session_spend(self.cfg.eur_per_usd, self._language)

    def _call_model_chat(
        self,
        rendered: RenderedChat,
        cancel: CancelToken,
        reserve: int,
        withhold: bool = False,
        error_effect: Message | None = None,
        target: ModelTarget = ACTIVE,
    ) -> _ModelOutput:
        """AD-5, chat mode: the body sent as is, under `origin = model`; a provider's refusal
        becomes `harness_error` (AD-16); `usage` reconciles the gauge (AD-4). L2: to
        `target`'s engine, its spend in the same registry and under the same cap."""
        journal = self._journal()
        scope = current()
        step_id = scope.step_id or ""
        in_sub = self._ratio_key() == "sub"
        effect_text = error_effect or Message(
            "delegation.error.effect" if in_sub else "session.turn.over"
        )
        try:
            engine, _, entry = self._target_engine(target)
        except ValueRefused as refused:  # L2: its key removed since the last call
            error = ProviderError(refused.message, cause="target_unavailable", hints_text=[])
            journal.emit("harness_error", error.payload(effect_text, lang=self._language))
            return _ModelOutput("error", message_text=error.message_text)
        assert entry is not None
        total = round(rendered.raw_total * self._ratio_of(entry))
        try:
            with scoped(origin="model"):  # AD-15: traced with the call's scope, key masked
                call = run_call(
                    engine,
                    ChatBody(rendered.body.encode("utf-8")),
                    cancel,
                    phase_label=self._t(
                        "session.cloud.sending_context",
                        provider=entry.provider,
                        tokens=self._n(total),
                    ),
                    estimated_prompt=total,
                    chars_per_token=self.cfg.chars_per_token,
                    call_id=lambda index: self._new_call_id(step_id, index),
                    lang=self._language,
                    sampling_trace=self._sampling_trace(None, target=target),
                    eur_per_usd=self.cfg.eur_per_usd,
                    max_session_usd=self.cfg.max_session_usd,
                    withhold=withhold,
                )
        except ProviderError as error:
            if error.cost is not None:  # FinOps: an output had come, the call is billed
                self._turn_costs.append(error.cost)
                if scope.turn_id is not None:  # Q14: a billed call is a call made
                    self._turn_summary["model_calls"] += 1
            if error.impact is not None:  # GreenOps, likewise
                self._turn_impacts.append(error.impact)
            journal.emit("harness_error", error.payload(effect_text, lang=self._language))
            return _ModelOutput("error", message_text=error.message_text)
        if call.cost is not None:
            self._turn_costs.append(call.cost)
        if call.impact is not None:  # GreenOps, measured or not (U5)
            self._turn_impacts.append(call.impact)
        prompt_tokens = int((call.usage or {}).get("prompt_tokens") or 0)
        # Story 7 (CAP-7): this call's own tokens, for the sub-agent's dedicated line.
        if current().turn_id is not None:
            self._turn_call_tokens.append((prompt_tokens, call.output_tokens))
            self._turn_summary["model_calls"] += 1
        if prompt_tokens:  # AD-4: `usage` is the total; the ratio learns from real calls only
            payload = self._chat_gauge(rendered, prompt_tokens, "api", reserve, target)
            journal.emit("context_reconciled", payload | {"call_id": scope.call_id or ""})
            if rendered.raw_total:
                learned = min(1.5, max(0.8, prompt_tokens / rendered.raw_total))
                self._ratios[self._ratio_id(entry)] = learned
        if call.stop_reason == "cancelled":
            return _ModelOutput("cancelled")
        out = _ModelOutput(
            "completed",
            text=call.text,
            reasoning=call.reasoning,
            reconciled=payload if prompt_tokens else None,
        )
        # AD-10: what a malformed output reinjects: `failed_generation`, else the text and
        # each call's name and arguments as emitted.
        out.raw = "\n".join(
            [call.text, *(f"{c['name']} {c['arguments']}" for c in call.calls)]
        ).strip()
        if call.malformed is not None:
            out.raw, detail = call.malformed
            out.malformed = Malformed(out.raw, detail)
        elif call.stop_reason == "stop":
            out.calls = [
                ToolCall(c["name"], c["parsed"], f"{c['name']} {c['arguments']}")
                for c in call.calls
            ]
            out.ids = [c["id"] for c in call.calls]
            out.arguments = [c["arguments"] for c in call.calls]
            out.extras = [c.get("extra_content") for c in call.calls]
            out.extra_for = entry.id
            out.thinking = list(call.thinking_blocks)  # native providers 3/5
        if call.stop_reason == "length":
            journal.emit(
                "output_truncated",
                {
                    "channel": call.channel,
                    "output_tokens": call.output_tokens,
                    "max_tokens": reserve,
                },
            )
            if call.channel != "tool_call":  # the reconciled figures stay (AD-4)
                return _ModelOutput("limit", reconciled=out.reconciled)
            out.calls, out.ids, out.arguments, out.extras = [], [], [], []
            out.malformed = Malformed(
                out.raw, Message("tools.parser.cut", limit=self._num_lazy(reserve))
            )
        return out

    # ---------- story 29: the « LLM nu » screen (context `llm`, no turn) ----------

    @staticmethod
    def _lab_scope(request_id: str, call: bool = False) -> dict[str, Any]:
        """The screen's trace scope: context `llm`, no turn, `step_id` (and, for a model call,
        `call_id`) `llm{n}`; the workshop's projections ignore it (story 29)."""
        return {
            "turn_id": None,
            "context_id": "llm",
            "step_id": request_id,
            "call_id": request_id if call else None,
            "parent_step": None,
            "brick": None,
            "component": None,
            "edge": None,
        }

    def _lab_content(self) -> tuple[llm_lab.LabContent | None, str | None]:
        """`content/llm_lab.yaml`, or why it cannot be read (AD-19): traced as `harness_error`
        once per message, the page staying served."""
        try:
            return self._localized(llm_lab.load_lab_content), None
        except Exception as exc:  # noqa: BLE001 - AD-16: an invalid file never breaks the page
            error_text = self._t("session.llm_lab.content_invalid")
            cause = f"{type(exc).__name__}: {exc}"
            if self._lab_error_traced != cause:
                self._lab_error_traced = cause
                with scoped(**self._lab_scope("llm")):
                    self._error(
                        error_text, cause, Message("session.llm_lab.content_invalid_effect")
                    )
            llm_lab.load_lab_content.cache_clear()  # corrected, the file is read again
            detail = (str(exc).splitlines() or [type(exc).__name__])[0][:200]
            return None, self._t("session.detail", text=error_text, detail=detail)

    def _tokenizer_state(self) -> dict[str, Any]:
        """Whether the active model's tokenizer cuts exactly here, and why in French."""
        with self._lock:
            engine, cloud, active = self._engine, self._cloud, self._active
        if engine is None:
            return {
                "exact": False,
                "reason_text": self._t("session.llm_lab.tokenizer.none"),
            }
        if cloud is not None:
            return {
                "exact": False,
                "reason_text": self._t(
                    "session.llm_lab.tokenizer.cloud", model=cloud.model, provider=cloud.provider
                ),
            }
        if active is not None and active.kind == "server":
            how = Message(
                "session.llm_lab.tokenizer.llama_server"
                if active.provider == "llama-server"
                else "session.llm_lab.tokenizer.ollama"
            )
            return {
                "exact": True,
                "reason_text": self._t("session.llm_lab.tokenizer.exact", how=how),
            }
        return {"exact": True, "reason_text": self._t("session.llm_lab.tokenizer.exact_loaded")}

    def lab_state(self) -> dict[str, Any]:
        """`GET /api/llm_lab` (story 29, AD-1): what the page needs before the stream, from
        `seq` on: its texts (or why not), the active model, the session's state and the
        tokenizer's exactness."""
        tip = self._journal().last_seq()
        content, error_text = self._lab_content()
        with self._lock:
            state, reason_text = self.state, self.reason_text
        return {
            "content": content.model_dump() if content is not None else None,
            "content_error_text": error_text,
            "active_model": self.active_model(),
            "session_state": {"state": state, "reason_text": reason_text},
            "tokenizer": self._tokenizer_state(),
            "sampling": self._lab_sampling(),
            "last_load": self._last_load(tip),
            "reasoning": self._lab_reasoning(),
            "structured": self._structured_info(),  # G5
            "candidates": self._lab_candidates(),
            "send_cost_text": self._lab_send_cost(),  # S7
            "compare_cost_text": self._lab_send_cost("twice_"),  # S8: part C's two calls
            "distribution": {"tokens": self._lab_top_tokens()},
            "witness": self._lab_witness(),  # S3
            "layer_models": [self._lab_layer_model(m) for m in self._layer_models.values()],
            "text_limit": llm_lab.TEXT_LIMIT,  # S5: the field's `maxlength` and counter
            "seq": tip,
        }

    def _lab_send_cost(self, calls: str = "") -> str | None:
        """`lab_state().send_cost_text` (S7): what part B says before the click of a cloud
        model's call (paid and capped, or with no declared price); `None` elsewhere. S8:
        `calls="twice_"`, the two calls of part C (`compare_cost_text`)."""
        with self._lock:
            cloud = self._cloud
        if cloud is None:
            return None
        if cloud.pricing is None:
            return self._t(f"session.llm_lab.send_cost.{calls}unpriced")
        cap = usd_price_fr(self.cfg.max_session_usd, self._language)
        return self._t(f"session.llm_lab.send_cost.{calls}priced", cap=cap)

    def _lab_layer_model(self, model: llm_witness.Witness) -> dict[str, Any]:
        """One of `lab_state().layer_models` (S24), as `witness`; `refused` too once its layers
        failed a check. A model whose file goes among the chat models says it."""
        spec = model.spec
        assert spec is not None
        shown = self._lab_model_state(model, f"{llm_layers.TARGET}:{spec.id}", "layer_model")
        failure = self._layers.known_failure(model)
        if shown["state"] in ("ready", "loaded") and failure is not None:
            shown |= {"state": "refused", "reason_text": failure}
        if shown["download"] and not discovery_module.is_reserved(model.path):
            note = Message("session.llm_lab.layer_model.chat_note", label=spec.label_text)
            shown["download"]["note_text"] = note
        return shown

    def _lab_witness(self) -> dict[str, Any]:
        return self._lab_model_state(self._witness, llm_witness.TARGET, "witness")

    def _lab_model_state(self, model: llm_witness.Witness, target: str, key: str) -> dict[str, Any]:
        """`lab_state().witness` (S3): the witness's name and size, its state (`absent`,
        `downloading`, `ready`, `loaded`, `refused`), why it cannot calculate (`None` when it
        can), and the download to offer when its file is missing."""
        spec = model.spec
        state, reason = model.status()
        with self._lock:
            if self.state == "download" and self._downloading_target == target:
                state, reason = "downloading", self.reason_text
        size = max(1, round(sum(f.size for f in spec.files) / 1_000_000)) if spec else None
        return {
            "state": state,
            "reason_text": reason,
            "id": spec.id if spec else None,
            "label_text": spec.label_text if spec else None,
            "license": spec.license if spec else None,
            "size_mb": size,
            "download": {
                "target": target,
                "label_text": Message(
                    f"session.llm_lab.{key}.download",
                    size=self._n(size or 0),
                    label=spec.label_text if spec else "",
                    license=spec.license if spec else "",
                ),
            }
            if state == "absent"
            else None,
        }

    def _witness_begin(self, model: llm_witness.Witness | None = None) -> None:
        """S3, under `_lock`: refused (`SendRefused`) outside `idle`, or when the witness
        cannot calculate: absent (nothing is downloaded), damaged or without room in the
        budget. An active model is not needed. S24: `model`, in place of the witness."""
        if self.state != "idle" or self._eval_run is not None:
            raise SendRefused(self._refusal_reason())
        reason = (model or self._witness).refusal()
        if reason is not None:
            raise SendRefused(reason)

    @contextmanager
    def _lab_model(self, witness: bool) -> Iterator[llm_witness.LabModel]:
        """The model of a screen's request, on the worker: the witness, held (and loaded when
        needed: `SendRefused`) until the calculation ends, or the active model."""
        if witness:
            with self._witness.lease() as model:
                yield model
            return
        with self._lock:
            engine, caps, active = self._engine, self._caps, self._active
            cloud, window = self._cloud, self._window
        assert engine is not None and caps is not None
        served = active is not None and active.kind == "server"
        yield llm_witness.LabModel(engine, caps, cloud, window, served)

    @staticmethod
    def _lab_failure(exc: Exception, key: str) -> tuple[Message | str, BaseException | str]:
        """What a failed request says and its traced cause: `key`, or, for a request the worker
        refuses (S3: the witness could not be loaded, an id out of its vocabulary), why."""
        if isinstance(exc, SendRefused):
            return exc.reason_text, exc.__cause__ or exc.reason_text
        return Message(key), exc

    def _lab_request(self, engine: LabEngine = "active") -> str:
        """A screen request's id, `llm{n}`: accepted in `idle` with a model only (AD-3), or
        the witness (S3)."""
        with self._lock:
            if engine == "witness":
                self._witness_begin()
            elif self.state != "idle" or self._engine is None or self.reason_text:
                raise SendRefused(self._refusal_reason())
            self._labs += 1
            return f"llm{self._labs}"

    def llm_tokenize(self, text: str, engine: LabEngine = "active") -> str:
        """Intention `llm_tokenize` (story 29): the raw text, without template, cut by the
        active model's tokenizer on the worker; the state does not change. Refused outside
        `idle` (`SendRefused`). Returns the request's id; `llm_tokenized` answers it.
        S3: `engine="witness"`, the witness's tokenizer."""
        request_id = self._lab_request(engine)
        self._executor.submit(self._run_lab_tokenize, request_id, text, engine == "witness")
        return request_id

    def _run_lab_tokenize(self, request_id: str, text: str, witness: bool = False) -> None:
        with scoped(**self._lab_scope(request_id)):
            try:
                if witness:
                    with self._lab_model(True) as model:
                        tokenized = self._lab_tokenized(request_id, text, model)
                else:
                    tokenized = self._lab_tokenized(request_id, text)
                payload = LlmTokenizedPayload.model_validate(in_language(tokenized, self._language))
                self._journal().emit("llm_tokenized", payload.model_dump(mode="json"))
            except Exception as exc:  # noqa: BLE001 - AD-16
                message, cause = self._lab_failure(exc, "session.llm_lab.tokenize_failed")
                self._error(
                    exc.message_text if isinstance(exc, ServerError) else message,
                    cause,
                    Message("session.llm_lab.nothing_changed"),
                )

    def _lab_tokenized(
        self, request_id: str, text: str, witness: llm_witness.LabModel | None = None
    ) -> dict[str, Any]:
        with self._lock:
            engine, cloud = self._engine, self._cloud
        model = self.active_model() or {}
        exact_text = self._tokenizer_state()["reason_text"]
        if witness is not None:  # S3
            engine, cloud, spec = witness.engine, None, self._witness.spec
            model = {"label": spec.label_text if spec else "", "hosting": "local"}
            exact_text = self._t("session.llm_lab.witness.tokenizer")
        base = {
            "request_id": request_id,
            "text": text,
            "char_count": len(text),
            "model_label": model.get("label") or "",
            "hosting": model.get("hosting") or "local",
            "tokenizer_text": exact_text,
            "figures_text": {"char_count": llm_lab.lang_int(len(text), self._language)},
        }
        if engine is None:
            raise RuntimeRefused("session.llm_lab.no_model")
        if cloud is not None:
            estimate = config.estimate_tokens(text, self.cfg.chars_per_token)
            ratio = f"{self.cfg.chars_per_token:g}"
            ratio = ratio if self._language == "en" else ratio.replace(".", ",")
            return base | {
                "exact": False,
                "tokens": [],
                "token_count": None,
                "estimate": estimate,
                "chars_per_token": self.cfg.chars_per_token,
                "figures_text": base["figures_text"]
                | {
                    "estimate": llm_lab.lang_int(estimate, self._language),
                    "chars_per_token": ratio,
                },
                "unavailable_text": base["tokenizer_text"],
                "dimensions": None,
                "dimensions_text": self._t(
                    "session.llm_lab.dimensions_cloud", provider=cloud.provider
                ),
            }
        ids = engine.tokenize(text)
        shown = ids[: llm_lab.TOKEN_LIMIT]
        rows, more = llm_lab.token_rows(
            ids, engine.token_pieces(shown), engine.metadata().special_tokens
        )
        dimensions = self._lab_dimensions(engine, witness=witness is not None)
        return base | {
            "exact": True,
            "tokens": rows,
            "token_count": len(ids),
            "more": more,
            "figures_text": base["figures_text"]
            | {
                "token_count": llm_lab.lang_int(len(ids), self._language),
                "more": llm_lab.lang_int(more, self._language),
            },
            "dimensions": dimensions,
            "dimensions_text": llm_lab.dimensions_fr(dimensions, lang=self._language),
            "bos_token": self._step_bos_text(engine, self._step_bos(engine)),
        }

    @staticmethod
    def _step_bos(engine: Any) -> int | None:
        """Lot 6 of 2026-10-04: the begin-of-text token the OUTPUT's step reads before the
        INPUT's ids when the model asks one (the engine's `adds_bos`: Gemma, Llama), else
        `None` (Qwen, an engine without `adds_bos`: a server, the tests). Never a failure."""
        read = getattr(engine, "adds_bos", None)
        try:
            token = read() if read is not None else None
        except Exception:  # noqa: BLE001 - unknown, no BOS
            token = None
        return None if token is None else int(token)

    @staticmethod
    def _step_bos_text(engine: Any, bos: int | None) -> str | None:
        """The text of `bos` (`metadata().bos_token`, else its piece), `None` without one."""
        if bos is None:
            return None
        try:
            text = engine.metadata().bos_token
        except Exception:  # noqa: BLE001 - its piece then
            text = ""
        if not text:
            text = b"".join(engine.token_pieces([bos])).decode("utf-8", "replace")
        return text or None

    def _lab_dimensions(self, engine: Any, witness: bool = False) -> dict[str, Any]:
        """The model's sizes (story 29): the engine's own answer when it has `dimensions`,
        else the GGUF header of the file loaded; tolerated absent or failing (AD-16)."""
        source_text: Any = self._t("session.llm_lab.dimensions_unknown")
        dims: dict[str, Any] | None = None
        read = getattr(engine, "dimensions", None)
        if read is not None:
            try:
                dims = read()
            except Exception:  # noqa: BLE001 - unknown sizes, never a failure
                dims = None
        with self._lock:
            active = self._active if not witness else None
        if dims:
            # N7: a `Message` kept (the adapters' source), rendered in the session's language.
            source_text = dims.get("source_text") or source_text
        # N7: the file whose header gives the sizes: the loaded file, or a served model's
        # file when this disk can read it (llama-server's `/props` path, an Ollama blob).
        served = active is not None and active.kind == "server"
        file: str | None = str(self._witness.path) if witness else None
        if active is not None and active.kind == "file":
            file = active.ref
        elif served:
            file = local_path(getattr(active.server, "gguf_path", None))
        if not dims and file:
            header = gguf_meta.try_read_metadata(file)
            if header:
                dims = gguf_meta.dimensions_from_header(header)
                source_text = self._t("session.llm_lab.dimensions_gguf")
        # Lot 6 of 2026-10-04 (D4): the family the file's header says, `unknown` for a
        # header unread; N7: a served model without a readable file says why.
        architecture = llm_lab.read_architecture(file, lang=self._language)
        if served and file is None:
            said = render(source_text, self._language)
            source_text = f"{said} {self._t('session.llm_lab.dimensions_served_unread')}"
        return llm_lab.dimensions_payload(
            dims, source_text, lang=self._language, architecture=architecture
        )

    # ---------- story 29, increment 2: sampling, prompt reading, token by token ----------

    # The sampling settings, their names in `messages.yaml` (`session.llm_lab.sampling`).
    _SAMPLING_NAMES = ("temperature", "top_k", "top_p", "min_p")

    def _sampling_trace(
        self,
        sampling: Sampling | None,
        reasons: bool = False,
        local: bool = False,
        target: ModelTarget = ACTIVE,
    ) -> dict[str, Any]:
        """`model_call_started.sampling` (story 29): a local engine always takes the four
        values, the harness's (`harness`) or the screen's (`screen`); a cloud model takes
        only what its entry declares, and only from the screen, else nothing is sent and the
        provider keeps its own (`provider`). Native providers 3/5 and 4/5: nothing either to a
        native API (Anthropic, Responses) while the model thinks (`reasons`, or an entry that
        always reasons), which the note says. S3: `local`, the witness, whatever is active.
        L2: `target`, the model called."""
        cloud = self._target_entry(target) if not local else None
        if cloud is None:
            chosen = sampling or DEFAULT_SAMPLING
            return {
                "temperature": chosen.temperature,
                "top_k": chosen.top_k,
                "top_p": chosen.top_p,
                "min_p": chosen.min_p,
                "source": "screen" if sampling is not None else "harness",
                "note_text": None,
            }
        sent = cloud.sampling_sent(reasons) if sampling is not None else []
        values = {
            name: (getattr(sampling, name) if name in sent else None)
            for name in self._SAMPLING_NAMES
        }
        if not sent and sampling is not None and cloud.sampling:
            return values | {
                "source": "provider",
                "note_text": self._t(
                    "session.llm_lab.sampling.with_reasoning", provider=cloud.provider
                ),
            }
        if not sent:
            return values | {
                "source": "provider",
                "note_text": self._t(
                    "session.llm_lab.sampling.by_provider", provider=cloud.provider
                ),
            }
        missing = [self._sampling_name(n) for n in self._SAMPLING_NAMES if n not in sent]
        names = join(missing, self._language)
        return values | {
            "source": "screen",
            "note_text": self._t(
                "session.llm_lab.sampling.not_settable",
                names=names[:1].upper() + names[1:],
                provider=cloud.provider,
            ),
        }

    def _sampling_name(self, name: str) -> str:
        return self._t(f"session.llm_lab.sampling.names.{name}")

    def _sampling_fr(self, sampling: Sampling) -> str:
        """« T 0,7 · top-k 20 · top-p 0,8 · min-p 0 » (a decimal point in English)."""

        def num(value: float) -> str:
            text = f"{value:g}"
            return text if self._language == "en" else text.replace(".", ",")

        return (
            f"T {num(sampling.temperature)} · top-k {sampling.top_k} · "
            f"top-p {num(sampling.top_p)} · min-p {num(sampling.min_p)}"
        )

    def _lab_sampling(self) -> dict[str, Any]:
        """`lab_state().sampling`: the harness's values, the bounds, and, for each setting,
        why it cannot be set (`None`: it can)."""
        with self._lock:
            cloud = self._cloud
        supported: dict[str, str | None] = dict.fromkeys(self._SAMPLING_NAMES)
        if cloud is not None:
            for name in supported:
                if name in cloud.sampling:
                    continue
                label = self._sampling_name(name)
                label = label[:1].upper() + label[1:]
                supported[name] = self._t(
                    "session.llm_lab.sampling.no_api"
                    if name in ("top_k", "min_p")
                    else "session.llm_lab.sampling.not_declared",
                    label=label,
                    provider=cloud.provider,
                )
        return {
            "defaults": asdict(DEFAULT_SAMPLING),
            "defaults_text": self._t(
                "session.llm_lab.sampling.defaults", values=self._sampling_fr(DEFAULT_SAMPLING)
            ),
            "bounds": {name: list(b) for name, b in SAMPLING_BOUNDS.items()},
            "supported": supported,
        }

    @staticmethod
    def _last_load(tip: int) -> list[dict[str, Any]]:
        """Story 29: the envelopes of the last model load up to `tip` (started, its steps,
        ended), read in the journal."""
        # L3: the sub-agent's own model is not the one this screen is about.
        events = [e for e in get_journal().all_events() if e.seq <= tip and e.brick != "subagent"]
        start = next(
            (i for i in range(len(events) - 1, -1, -1) if events[i].kind == "model_load_started"),
            None,
        )
        if start is None:
            return []
        kinds = ("model_load_started", "model_load_step", "model_load_ended")
        return [e.model_dump(mode="json") for e in events[start:] if e.kind in kinds]

    def _lab_reasoning(self) -> dict[str, Any]:
        """Story 29: how the active model reasons (`reasoning_mode`, the reasoning card's own
        rules), the budget (local mode) and the reserve."""
        with self._lock:
            caps, cloud, window = self._caps, self._cloud, self._window
        return self._reasoning_info(caps, cloud, window)

    def _reasoning_info(
        self, caps: Capabilities | None, cloud: CloudModel | None, window: int
    ) -> dict[str, Any]:
        mode, reason_text = reasoning_mode(caps, window if caps is not None else None)
        local = cloud is None and caps is not None and caps.reasoning_tags is not None
        return {
            "mode": mode,
            "reason_text": reason_text,
            "budget": self.cfg.reasoning_budget_tokens if local else None,
            "budget_text": self._reasoning_budget_fr(),
            "reserve": MAX_RESERVE,
            # Z7: the settings this model takes stay home while it reasons. An entry that
            # declares none (the catalog's) refuses nothing: they are simply not adjustable.
            "refuses_sampling": cloud is not None
            and bool(cloud.sampling)
            and not cloud.sampling_sent(True),
        }

    def llm_generate(
        self,
        prompt: str,
        sampling: Sampling,
        reasoning: bool = False,
        candidates: bool = False,
        engine: LabEngine = "active",
    ) -> str:
        """Intention `llm_generate` (story 29, class b): accepted in `idle` only, switched to
        `llm_lab` under the lock in this call, then run on the worker; « Arrêter » stops it
        (class c). `reasoning`: refused when the model cannot reason (mode `never` or
        `unknown`), forced when it always does. Returns the request's id. S3:
        `engine="witness"`, the text continued as it is by the witness: no template, no
        reasoning (`reasoning` is ignored), the candidates always read."""
        witness = engine == "witness"
        if witness:
            reasoning, candidates = False, True
        with self._memory_lock, self._lock:
            request_id, cancel, memory = self._lab_begin(reasoning, candidates, witness)
        self._emit_state()
        self._executor.submit(
            self._run_lab,
            request_id,
            prompt,
            sampling,
            reasoning,
            cancel,
            candidates,
            memory,
            witness=witness,
        )
        return request_id

    def _lab_begin(
        self,
        reasoning: bool,
        candidates: bool,
        witness: bool = False,
        model: llm_witness.Witness | None = None,
    ) -> tuple[str, CancelToken, dict[int, dict[str, Any]] | None]:
        """Under `_memory_lock` and `_lock`: refused outside `idle` (`SendRefused`), else the
        session switched to `llm_lab`, the request's id `llm{n}`, its `CancelToken`, and the
        memory of the most probable tokens (story 5 of 2026-09-30), emptied: a new generation
        erases the last one's (`None` without candidates). S3: `witness`, the active model is
        neither needed nor read; S24: `model`, a larger one in its place."""
        if witness:
            self._witness_begin(model)
        else:
            if self.state != "idle" or self._engine is None or self.reason_text:
                raise SendRefused(self._refusal_reason())
            # Checked under the lock: no model switch can come in between.
            lab = self._reasoning_info(self._caps, self._cloud, self._window)
            if reasoning and lab["mode"] in ("never", "unknown"):
                raise SendRefused(
                    Message(
                        "session.llm_lab.no_reasoning",
                        reason=lab["reason_text"] or Message("session.llm_lab.cannot_reason"),
                    )
                )
            offer = self._candidates_info(self._active, self._cloud, self._engine)
            if candidates and not offer["available"]:
                raise SendRefused(offer["reason_text"])
        self._lab_idle_reason = self.reason_text
        self._labs += 1
        request_id = f"llm{self._labs}"
        cancel = self._cancel = CancelToken()
        self.state, self.reason_text = "llm_lab", _LAB_FR
        memory: dict[int, dict[str, Any]] | None = {} if candidates else None
        source = self._witness if witness else self._engine
        self._lab_top = (source, memory) if memory is not None else None
        return request_id, cancel, memory

    def llm_compare(
        self,
        prompt: str,
        sampling_a: Sampling,
        sampling_b: Sampling,
        reasoning: bool = False,
        candidates: bool = False,
        twice_zero: bool = False,
        engine: LabEngine = "active",
        reasoning_b: bool | None = None,
    ) -> str:
        """Intention `llm_compare` (story 5 of 2026-09-30, class b): the same prompt generated
        with two samplings, `llm{n}.a` then `llm{n}.b`, one after the other (never in
        parallel, local engine as cloud model), under one `llm_lab` state held from A's start
        to B's end; accepted in `idle` only, as `llm_generate`. « Arrêter » stops the whole
        comparison. The live distribution is A's. Returns `llm{n}`.
        K4 `twice_zero`: A and B both at temperature 0 with A's other settings (`sampling_b`
        is ignored); a cloud model that does not take the temperature is refused. The session
        compares the two answers word by word and says the verdict in B's end event.
        S3: `engine="witness"`, as `llm_generate`, and B's tokens carry their candidates too.
        S8: `reasoning_b`, B's own reasoning (`None`: as A's), for part C's « sans, puis
        avec »."""
        witness = engine == "witness"
        second = reasoning if reasoning_b is None else reasoning_b
        if witness:
            reasoning, second, candidates = False, False, True
        twice: dict[str, Any] | None = None
        if twice_zero:
            sampling_a = replace(sampling_a, temperature=0.0)
            sampling_b = sampling_a
            twice = {}
        with self._memory_lock, self._lock:
            cloud = self._cloud if not witness else None
            if twice_zero and cloud is not None and "temperature" not in cloud.sampling:
                raise SendRefused(
                    Message("session.llm_lab.twice_zero.not_settable", provider=cloud.provider)
                )
            request_id, cancel, memory = self._lab_begin(reasoning or second, candidates, witness)
        self._emit_state()
        self._executor.submit(
            self._run_compare,
            request_id,
            prompt,
            (sampling_a, sampling_b),
            (reasoning, second),
            cancel,
            candidates,
            memory,
            twice,
            witness,
        )
        return request_id

    def _run_compare(
        self,
        request_id: str,
        prompt: str,
        samplings: tuple[Sampling, Sampling],
        reasonings: tuple[bool, bool],
        cancel: CancelToken,
        candidates: bool,
        memory: dict[int, dict[str, Any]] | None,
        twice: dict[str, Any] | None = None,
        witness: bool = False,
    ) -> None:
        """A, then B unless « Arrêter » came: then B ends `cancelled` without starting (the
        page's column B says so). The session goes back to `idle` once, after both. `twice`
        (K4): the dict A leaves its answer in, so that B's end carries the verdict."""
        first, second = f"{request_id}.a", f"{request_id}.b"
        # S6: two short texts side by side, each token read under the pointer.
        limit = llm_lab.COMPARE_TOKENS if witness else None
        try:
            self._run_lab(
                first,
                prompt,
                samplings[0],
                reasonings[0],
                cancel,
                candidates,
                memory,
                release=False,
                twice=twice,
                witness=witness,
                max_tokens=limit,
            )
            if not cancel.cancelled:
                # B without the candidates: the live distribution is A's, B's would only cost
                # a softmax over the vocabulary per token and fill the journal. S3: the
                # witness's are read, each token shows its own.
                self._run_lab(
                    second,
                    prompt,
                    samplings[1],
                    reasonings[1],
                    cancel,
                    witness,
                    release=False,
                    twice=twice,
                    witness=witness,
                    max_tokens=limit,
                )
                return
            with scoped(**self._lab_scope(second)):
                zero = self._n(0)
                payload = LlmGenerationEndedPayload.model_validate(
                    {
                        "request_id": second,
                        "status": "cancelled",
                        "duration_ms": 0,
                        "figures_text": {"reasoning_tokens": zero, "answer_tokens": zero},
                    }
                )
                self._journal().emit("llm_generation_ended", payload.model_dump(mode="json"))
        except Exception as exc:  # noqa: BLE001 - AD-16: the state still comes back
            self._error(
                Message("session.llm_lab.end_untraced"),
                exc,
                Message("session.llm_lab.back_to_idle"),
            )
        finally:
            self._lab_release(request_id)

    def llm_step(
        self,
        prompt: str,
        continuation: Sequence[int],
        sampling: Sampling,
        candidates_only: bool = False,
        engine: LabEngine = "active",
    ) -> str:
        """Intention `llm_step` (lot 6 of 2026-10-04, class b): the OUTPUT's « Tirer le token
        suivant ». The engine reads `prompt` without the chat template (the INPUT's very ids,
        its BOS first when the model asks one: unlike « Générer », it extends the text), then
        the ids the page already added (`continuation`, the `llm_token.token_id` of earlier
        steps: no state kept here), draws one token with `sampling`, never reasoning, and
        reads its candidates (`llm_distribution(0, …)` draws them again). Accepted in `idle`
        with the engine in process only (`SendRefused` otherwise, as `llm_generate` with the
        candidates), with at most `llm_lab.STEP_LIMIT` ids, each in the vocabulary. Returns
        `llm{n}.step`. Correction E of 2026-10-05: `candidates_only`, the same ids read, the
        next token's candidates kept as the token 0, nothing drawn (`_run_peek`). S3:
        `engine="witness"`, whatever is active; its vocabulary is read once it is loaded, so
        an id out of it ends the request in error (`_run_lab`)."""
        witness = engine == "witness"
        ids = [int(token) for token in continuation]
        if len(ids) > llm_lab.STEP_LIMIT:
            raise SendRefused(
                Message("session.llm_lab.step.too_many", limit=self._n(llm_lab.STEP_LIMIT))
            )
        with self._memory_lock, self._lock:
            ready = self.state == "idle" and self._engine is not None and not self.reason_text
            if ready and not witness:
                offer = self._candidates_info(self._active, self._cloud, self._engine)
                if not offer["available"]:
                    raise SendRefused(offer["reason_text"])
                self._check_vocab(self._engine, ids)
            base, cancel, memory = self._lab_begin(False, True, witness)
        request_id = f"{base}.step"
        self._emit_state()
        if candidates_only:
            self._executor.submit(
                self._run_peek, request_id, prompt, ids, sampling, cancel, memory, witness
            )
            return request_id
        self._executor.submit(
            self._run_lab,
            request_id,
            prompt,
            sampling,
            False,
            cancel,
            True,
            memory,
            continuation=ids,
            max_tokens=1,
            raw=True,
            witness=witness,
        )
        return request_id

    def _check_vocab(self, engine: Any, ids: Sequence[int]) -> None:
        """`SendRefused` for an id out of the engine's vocabulary, never given to it."""
        vocab = self._engine_vocab(engine)
        wrong = next((t for t in ids if t < 0 or (vocab and t >= vocab)), None)
        if wrong is not None:
            raise SendRefused(
                Message(
                    "session.llm_lab.step.out_of_vocabulary",
                    id=str(wrong),
                    count=self._n(vocab or 0),
                )
            )

    @staticmethod
    def _engine_vocab(engine: Any) -> int | None:
        """The vocabulary's size the engine in process says (`dimensions`), else `None`."""
        read = getattr(engine, "dimensions", None)
        try:
            dims = read() if read is not None else None
        except Exception:  # noqa: BLE001 - unknown, never a failure
            dims = None
        return gguf_meta.positive_size((dims or {}).get("vocab_size"))

    def _step_context(
        self, engine: Any, request_id: str, prompt: str, continuation: Sequence[int]
    ) -> RenderedContext:
        """Lot 6 of 2026-10-04, the OUTPUT's step: the very ids of the INPUT (`tokenize`,
        as `llm_tokenize`), the BOS first when the model asks one (`_step_bos`), then the
        tokens already added; no chat template, so the token drawn extends the text."""
        bos = self._step_bos(engine)
        added = [int(t) for t in continuation]
        ids = ([] if bos is None else [bos]) + list(engine.tokenize(prompt)) + added
        tail = b"".join(engine.token_pieces(added)) if added else b""
        shown = (self._step_bos_text(engine, bos) or "") + prompt + tail.decode("utf-8", "replace")
        segment = Segment(
            id=f"{request_id}.1", kind=SegmentKind.USER_MESSAGE, text=shown, tokens=len(ids)
        )
        return RenderedContext(prompt=shown, ids=ids, segments=[segment])

    def _run_peek(
        self,
        request_id: str,
        prompt: str,
        continuation: Sequence[int],
        sampling: Sampling,
        cancel: CancelToken,
        memory: dict[int, dict[str, Any]] | None,
        witness: bool = False,
    ) -> None:
        """Correction E of 2026-10-05, the OUTPUT's first load: the step's ids
        (`_step_context`) read by the engine in process, the next token's most probable
        tokens kept as the token 0 (`llm_distribution(0, …)` draws them again), nothing
        sampled: no `llm_token`, `llm_generation_started` and `llm_generation_ended` marked
        `candidates_only`. No model call traced (nothing is generated); the main context's
        engine state saved and restored around it, as `_run_lab`."""
        started = time.monotonic()
        journal = self._journal()
        ended: dict[str, Any] = {
            "request_id": request_id,
            "status": "error",
            "candidates_only": True,
        }
        touched, saved = False, None
        held = ExitStack()  # S3: the witness, held until the end
        with scoped(**self._lab_scope(request_id), trigger="user"):
            try:
                model = held.enter_context(self._lab_model(witness))
                engine, window = model.engine, model.window
                if witness:
                    self._check_vocab(engine, continuation)
                rendered = self._step_context(engine, request_id, prompt, continuation)
                tokens = len(rendered.ids)
                figures = {"prompt_tokens": self._n(tokens)}
                started_payload = LlmGenerationStartedPayload(
                    request_id=request_id,
                    prompt=prompt,
                    rendered=rendered.prompt,
                    prompt_tokens=tokens,
                    exact=True,
                    sampling=self._sampling_trace(sampling, local=witness),  # type: ignore[arg-type]
                    reserve=0,
                    usable=window,
                    reasoning=False,
                    phase_label=self._t(
                        "session.llm_lab.step.peek_reading", tokens=figures["prompt_tokens"]
                    ),
                    unit="token",
                    figures_text=figures
                    | {"reserve": self._n(0), "usable": self._n(window), "window": self._n(window)},
                    candidates_only=True,
                )
                journal.emit("llm_generation_started", started_payload.model_dump(mode="json"))
                # The same bound as « Tirer » (`_run_lab`): a text read here is drawn after.
                step_reserve = output_reserve(False)
                if tokens > window - step_reserve:
                    ended["message_text"] = self._t(
                        "session.llm_lab.too_long",
                        tokens=figures["prompt_tokens"],
                        usable=self._n(window - step_reserve),
                        window=self._n(window),
                        reserve=self._n(step_reserve),
                    )
                    return
                if not witness:  # S3: the witness has its own cache
                    saved, touched = self._save_main_state(), True
                read_at = time.monotonic()
                top = engine.next_candidates(rendered.ids, cancel)
                seconds = time.monotonic() - read_at  # the engine's read only
                if top is None:
                    ended["status"] = "cancelled"
                    return
                if memory is not None:
                    with self._lock:
                        memory[0] = {"token_text": None} | top
                ended["status"] = "completed"
                ended["message_text"] = self._t("session.llm_lab.step.peek_done")
                evaluated = engine.last_evaluated
                if evaluated and seconds > 0:
                    ended["read_tps"] = round(evaluated / seconds, 1)
            except Exception as exc:  # noqa: BLE001 - AD-16: the screen's call never breaks
                ended["status"] = "error"
                message, cause = self._lab_failure(exc, "session.llm_lab.interrupted")
                ended["message_text"] = message
                self._error(message, cause, Message("session.llm_lab.still_usable"))
            finally:
                try:
                    held.close()
                    if touched:
                        self._lab_restore(saved, "llm")
                    ended["duration_ms"] = _ms(time.monotonic() - started)
                    ended["figures_text"] = {
                        "reasoning_tokens": self._n(0),
                        "answer_tokens": self._n(0),
                    } | (
                        {"read_tps": self._decimal(f"{ended['read_tps']:g}")}
                        if ended.get("read_tps")
                        else {}
                    )
                    payload = LlmGenerationEndedPayload.model_validate(
                        in_language(ended, self._language)
                    )
                    journal.emit("llm_generation_ended", payload.model_dump(mode="json"))
                except Exception as exc:  # noqa: BLE001 - AD-16: the state still comes back
                    self._error(
                        Message("session.llm_lab.end_untraced"),
                        exc,
                        Message("session.llm_lab.back_to_idle"),
                    )
                finally:
                    self._lab_release(request_id)

    def _layer_model(self, model_id: str | None) -> llm_witness.Witness:
        """S24: the larger model of this id, the witness without one; `KeyError` if unknown."""
        return self._witness if model_id is None else self._layer_models[model_id]

    def llm_layers(self, text: str, model_id: str | None = None) -> str:
        """Intention `llm_layers` (S11, class b): the witness's layers read on `text`, its very
        ids (`_step_context`, as the OUTPUT's step), on the worker. Refused (`SendRefused`)
        outside `idle`, without the witness, or once a check failed. Returns `llm{n}.layers`;
        `llm_layers_ended` says how it ended, `llm_layers_text` gives the readings. The
        candidates kept by the OUTPUT stay. S24: `model_id`, a larger model in place of the
        witness (`KeyError` when unknown)."""
        model = self._layer_model(model_id)
        with self._memory_lock, self._lock:
            failure = self._layers.known_failure(model)
            if self.state == "idle" and failure is not None:
                raise SendRefused(failure)
            kept = self._lab_top
            base, cancel, _ = self._lab_begin(False, False, witness=True, model=model)
            self._lab_top = kept
        request_id = f"{base}.layers"
        self._emit_state()
        self._executor.submit(self._run_layers, request_id, text, cancel, model)
        return request_id

    def _run_layers(
        self, request_id: str, text: str, cancel: CancelToken, model: llm_witness.Witness
    ) -> None:
        """The check in a child process when it was not run yet, then the reading, `model`
        held. Neither the text, nor its tokens, nor the readings are traced; a failure is told
        by its kind only (a third party's message could quote the text)."""
        started = time.monotonic()
        spec = model.spec
        ended: dict[str, Any] = {
            "request_id": request_id,
            "status": "error",
            "model": spec.id if spec else None,
        }
        figures = {"limit": self._n(llm_layers.TOKEN_LIMIT)}
        stopped = {"status": "cancelled", "message_text": self._t("session.llm_lab.layers.stopped")}
        with scoped(**self._lab_scope(request_id), trigger="user"):
            try:
                failure = self._layers.check(model, cancel)
                if cancel.cancelled:
                    ended |= stopped
                    return
                if failure is not None:
                    raise SendRefused(failure)
                with model.lease(cancel) as leased:
                    engine = leased.engine

                    def tokenize(value: str) -> list[int]:
                        return list(self._step_context(engine, request_id, value, []).ids)

                    count = len(tokenize(text))
                    ended["token_count"] = count
                    figures["token_count"] = self._n(count)
                    if count > llm_layers.TOKEN_LIMIT:
                        ended["status"] = "limit"
                        ended["message_text"] = self._t(
                            "session.llm_lab.layers.too_long", **figures
                        )
                        return
                    if self._layers.read(model, engine, text, tokenize, cancel) is None:
                        ended |= stopped
                        return
                ended["status"] = "completed"
                ended["message_text"] = self._t("session.llm_lab.layers.done", **figures)
            except llm_witness.LoadStopped:
                ended |= stopped
            except Exception as exc:  # noqa: BLE001 - AD-16: the screen's call never breaks
                kind = type(exc).__name__
                if isinstance(exc, SendRefused):
                    message = cause = exc.reason_text
                else:
                    message, cause = Message("session.llm_lab.layers.failed", kind=kind), kind
                ended["message_text"] = message
                self._error(message, cause, Message("session.llm_lab.still_usable"))
            finally:
                try:
                    ended["duration_ms"] = _ms(time.monotonic() - started)
                    ended["figures_text"] = figures
                    payload = LlmLayersEndedPayload.model_validate(
                        in_language(ended, self._language)
                    )
                    self._journal().emit("llm_layers_ended", payload.model_dump(mode="json"))
                except Exception as exc:  # noqa: BLE001 - AD-16: the state still comes back
                    self._error(
                        Message("session.llm_lab.end_untraced"),
                        type(exc).__name__,
                        Message("session.llm_lab.back_to_idle"),
                    )
                finally:
                    self._lab_release(request_id)

    def llm_layers_check(self, model_id: str | None = None) -> dict[str, Any]:
        """`GET /api/llm_lab/transformation/check` (S11): whether the layers can be read on a
        text, tried in a child process (about a second, once); the witness is not loaded. S24:
        `model_id`, as `llm_layers`."""
        reason = self._layers.check(self._layer_model(model_id))
        return {
            "available": reason is None,
            "reason_text": reason,
            "token_limit": llm_layers.TOKEN_LIMIT,
            "read": self._layers.last is not None,  # a reading is kept: `llm_layers_text`
        }

    def llm_layers_text(self) -> dict[str, Any] | None:
        """The last reading that passed its checks (S11), `None` without one."""
        return self._layers.last

    def _lab_release(self, request_id: str) -> None:
        """The screen's request is over: no `CancelToken`, the session back to `idle`."""
        with self._lock:
            self._cancel = None
        # Out of the lab's scope: the workshop's projections read it (context `None`, as
        # every session state out of a turn).
        with scoped(**self._lab_scope(request_id) | {"context_id": None, "step_id": None}):
            self._set_state("idle", self._lab_idle_reason)

    def _lab_kept(self) -> dict[int, dict[str, Any]] | None:
        """Under `_lock`: the last generation's most probable tokens, `None` when the active
        model that read them is gone. S3: the witness's stay (always the same model)."""
        kept = self._lab_top
        if kept is None or (kept[0] is not self._engine and kept[0] is not self._witness):
            return None
        return kept[1]

    def _lab_top_tokens(self) -> int:
        """The tokens of the last generation whose most probable tokens are kept (0: none,
        or read by an engine no longer active)."""
        with self._lock:
            return len(self._lab_kept() or {})

    def llm_distribution(self, index: int, sampling: Sampling) -> dict[str, Any]:
        """`POST /api/llm_lab/distribution` (story 5 of 2026-09-30), read only, in any state:
        the candidates of the last generation's token `index` (its `llm_token.index`) drawn
        again with `sampling` (`candidates.distribution`: AD-1, the server computes, never the
        page). Raises `DistributionMissing` when nothing is kept for it."""
        with self._lock:
            kept = self._lab_kept()
            if not kept:
                raise DistributionMissing(Message("session.llm_lab.distribution.none"))
            entry, count = kept.get(index), len(kept)
        if entry is None:
            raise DistributionMissing(
                Message(
                    "session.llm_lab.distribution.out_of_range",
                    index=self._n(index + 1),
                    count=self._n(count),
                )
            )
        rows = distribution(entry["p"], entry["tail"], sampling)
        return {
            "index": index,
            "token_text": entry["token_text"],
            "candidates": [
                {"text": text} | row for text, row in zip(entry["texts"], rows, strict=True)
            ],
            "tail": entry["tail"],
            "sampling": asdict(sampling),
            "kept_count": sum(1 for row in rows if row["kept"]),
            "tokens": count,
            # Lot 6 of 2026-10-04: the setting that leaves each candidate out (`None`: kept),
            # in the candidates' order, for the OUTPUT's « écarté (top-p) ».
            "dropped_by": dropped_by(entry["p"], entry["tail"], sampling),
            "example": False,  # correction C of 2026-10-05: read in the engine
        }

    def llm_example_distribution(self, sampling: Sampling) -> dict[str, Any]:
        """`POST /api/llm_lab/example_distribution` (correction C of 2026-10-05), read only,
        in any state, with or without a model: the OUTPUT's example (`stages.output.example`
        of `llm_lab.yaml`, illustrative probabilities) drawn again with `sampling` by the same
        `candidates.distribution` and `dropped_by` as the real candidates (AD-1: the session
        computes, never the page); `llm_distribution`'s shape, `example` true, no token drawn.
        Raises `DistributionMissing` when the texts cannot be read."""
        content, error_text = self._lab_content()
        if content is None:
            raise DistributionMissing(error_text or Message("session.llm_lab.content_invalid"))
        example = content.stages.output.example
        values = [c.p for c in example.candidates]
        rows = distribution(values, example.tail, sampling)
        return {
            "index": 0,
            "token_text": None,
            "candidates": [
                {"text": c.text} | row for c, row in zip(example.candidates, rows, strict=True)
            ],
            "tail": example.tail,
            "sampling": asdict(sampling),
            "kept_count": sum(1 for row in rows if row["kept"]),
            "tokens": 0,
            "dropped_by": dropped_by(values, example.tail, sampling),
            "example": True,
        }

    def llm_example_draw(self, sampling: Sampling) -> dict[str, Any]:
        """`POST /api/llm_lab/example_draw` (correction F of 2026-10-05), read only, in any
        state, with or without a model: one of the OUTPUT example's kept candidates drawn
        with `sampling`, by the chances `llm_example_distribution` shows
        (`candidates.distribution`, then `draw_index`: AD-1, the session draws, never the
        page). No event, no journal line, no model call: the example has nothing to follow.
        Raises `DistributionMissing` when the texts cannot be read."""
        content, error_text = self._lab_content()
        if content is None:
            raise DistributionMissing(error_text or Message("session.llm_lab.content_invalid"))
        example = content.stages.output.example
        rows = distribution([c.p for c in example.candidates], example.tail, sampling)
        with self._lock:
            index = draw_index(rows, self._example_rng)
        return {"index": index, "token_text": example.candidates[index].text, "example": True}

    def _structured_info(self) -> dict[str, Any]:
        """`lab_state().structured` (G5): the demonstration's schema and grammar, and whether
        the active engine can bind its answer to the grammar, with why not (a cloud model
        receives no imposed format from HarnessLab; an engine without `grammar` cannot)."""
        with self._lock:
            reason = self._structured_reason()
        return {
            "available": reason is None,
            "reason_text": reason,
            "schema": llm_structured.SCHEMA,
            "grammar": llm_structured.GRAMMAR,
            "max_tokens": llm_structured.MAX_TOKENS,
        }

    def _structured_reason(self) -> Message | None:
        """Under `_lock`: why the active engine cannot bind its answer to the grammar, or
        `None` when it can (G5)."""
        engine = self._engine
        if engine is None or self._active is None:
            return Message("session.llm_lab.structured.no_model")
        if self._cloud is not None:
            return Message("session.llm_lab.structured.cloud", provider=self._cloud.provider)
        if "grammar" not in inspect.signature(engine.complete).parameters:
            return Message("session.llm_lab.structured.no_grammar")
        return None

    def llm_structured(self) -> str:
        """`POST /api/llm_lab/structured` (G5, U11): the demonstration's request answered by
        the active local engine twice, `llm{n}.free` then `llm{n}.bound` (bound to
        `llm_structured.GRAMMAR`), one after the other on the worker, under one `llm_lab`
        state. Accepted in `idle` only (`SendRefused`); « Arrêter » stops the whole
        demonstration. Returns `llm{n}`; the answers come by the journal, as a comparison's."""
        content, error_text = self._lab_content()
        if content is None:
            raise SendRefused(error_text or Message("session.llm_lab.content_invalid"))
        with self._memory_lock, self._lock:
            # Checked under the lock, as `_lab_begin`'s: no switch to a cloud model in between.
            reason = self._structured_reason()
            if reason is not None:
                raise SendRefused(reason)
            request_id, cancel, _ = self._lab_begin(False, False)
        self._emit_state()
        self._executor.submit(
            self._run_structured, request_id, content.structured.g5_prompt_text, cancel
        )
        return request_id

    def _run_structured(self, request_id: str, prompt: str, cancel: CancelToken) -> None:
        """The free answer, then the constrained one, the same rendered request both times. A
        failed first answer does not prevent the second, « Arrêter » does (it then ends
        `cancelled` without starting). The main context's engine state is put back and the
        session goes back to `idle` once, after both."""
        saved, touched = None, False
        try:
            with self._lock:
                engine, caps = self._engine, self._caps
            assert engine is not None and caps is not None
            saved, touched = self._save_main_state(), True
            for lane, grammar in (("free", None), ("bound", llm_structured.GRAMMAR)):
                self._structured_answer(
                    f"{request_id}.{lane}", engine, caps, prompt, grammar, cancel
                )
        except Exception as exc:  # noqa: BLE001 - AD-16: the state still comes back
            self._error(
                Message("session.llm_lab.end_untraced"),
                exc,
                Message("session.llm_lab.back_to_idle"),
            )
        finally:
            try:
                if touched:
                    self._lab_restore(saved, "llm")
            finally:
                self._lab_release(request_id)

    def _structured_answer(
        self,
        answer_id: str,
        engine: Any,
        caps: Any,
        prompt: str,
        grammar: str | None,
        cancel: CancelToken,
    ) -> None:
        """One answer of the demonstration: `llm_generation_started`, one `llm_token` per
        fragment of text, `llm_generation_ended`. Only an answer the model ended, or cut at
        `llm_structured.MAX_TOKENS`, carries `format_check`, read by the session on the whole
        text (AD-1): a stopped or failed one proves nothing. U9: its footprint is measured and
        counted as any local call's, and carried on its end event."""
        journal = self._journal()
        started = time.monotonic()
        ended: dict[str, Any] = {"request_id": answer_id, "status": "cancelled"}
        measure: greenops.Measure | None = None
        rendered = None
        pieces: list[str] = []
        output_tokens = 0
        with scoped(**self._lab_scope(answer_id), origin="model", trigger="user"):
            try:
                if cancel.cancelled:
                    return
                meta = engine.metadata()
                template_vars: dict[str, Any] = {}
                if caps.reasoning_variable:
                    template_vars[caps.reasoning_variable] = False
                rendered = render_context(
                    engine,
                    caps.chat_template or "",
                    [{"role": "user", "content": Part(SegmentKind.USER_MESSAGE, prompt)}],
                    call_id=answer_id,
                    special_tokens=meta.special_tokens,
                    bos_token=meta.bos_token,
                    eos_token=meta.eos_token,
                    add_generation_prompt=True,
                    **template_vars,
                    lang=self._language,
                )
                tokens = len(rendered.ids)
                with self._lock:
                    served = self._active is not None and self._active.kind == "server"
                started_payload = LlmGenerationStartedPayload(
                    request_id=answer_id,
                    prompt=prompt,
                    rendered=rendered.prompt,
                    prompt_tokens=tokens,
                    exact=True,
                    sampling=self._sampling_trace(None),  # type: ignore[arg-type]
                    reserve=llm_structured.MAX_TOKENS,
                    phase_label=self._t("session.llm_lab.reading", tokens=self._n(tokens)),
                    unit="fragment" if served else "token",
                    figures_text={"prompt_tokens": self._n(tokens)},
                )
                journal.emit("llm_generation_started", started_payload.model_dump(mode="json"))
                stop_reason = None
                kwargs = {} if grammar is None else {"grammar": grammar}
                measure = self._local_meter.start(machine=served)
                for fragment in engine.complete(
                    rendered.ids, (), llm_structured.MAX_TOKENS, cancel, **kwargs
                ):
                    output_tokens = fragment.output_tokens
                    stop_reason = fragment.stop_reason or stop_reason
                    if not fragment.text:
                        continue  # bytes held back, or the end alone
                    payload = LlmTokenPayload(
                        request_id=answer_id,
                        index=len(pieces),
                        token_id=fragment.token_id,
                        text=fragment.text,
                        channel="text",
                        elapsed_ms=_ms(time.monotonic() - started),
                        parts=[{"channel": "text", "text": fragment.text}],  # type: ignore[list-item]
                    )
                    pieces.append(fragment.text)
                    journal.emit("llm_token", payload.model_dump(mode="json"), actor="model")
                if cancel.cancelled or stop_reason == "cancelled":
                    return
                if stop_reason == "error":
                    raise RuntimeError("the engine ended its answer on an error")
                ended["status"] = "limit" if stop_reason == "length" else "completed"
                ended["format_check"] = llm_structured.validate("".join(pieces).strip())
            except Exception as exc:  # noqa: BLE001 - AD-16: the screen's call never breaks
                ended["status"] = "error"
                ended["message_text"] = (
                    (getattr(exc, "message", None) or exc.message_text)
                    if isinstance(exc, ServerError)
                    else Message("session.llm_lab.structured.failed")
                )
                self._error(ended["message_text"], exc, Message("session.llm_lab.still_usable"))
            finally:
                ended["duration_ms"] = _ms(time.monotonic() - started)
                ended["answer_tokens"] = output_tokens
                ended["figures_text"] = {"answer_tokens": self._n(output_tokens)}
                if measure is not None:
                    impact = measure.stop()  # the tracker never left running
                    if output_tokens:  # none for a call without output, as a turn's
                        ended |= impact.fields(self._language) | {"hosting": "local"}
                        cells = self._local_cache_cells(None, _evaluated(engine), len(rendered.ids))
                        self._count_impact(impact, None, cells, ended["duration_ms"])
                payload_end = LlmGenerationEndedPayload.model_validate(
                    in_language(ended, self._language)
                )
                journal.emit("llm_generation_ended", payload_end.model_dump(mode="json"))

    def _lab_candidates(self) -> dict[str, Any]:
        """`lab_state().candidates` (story 29, increment 4): the candidates' probabilities are
        read in the in-process engine only (a file), with why elsewhere."""
        with self._lock:
            active, cloud, engine = self._active, self._cloud, self._engine
        return self._candidates_info(active, cloud, engine)

    @staticmethod
    def _candidates_info(
        active: ModelChoice | None, cloud: CloudModel | None, engine: Any
    ) -> dict[str, Any]:
        reason: str | None = None
        if engine is None or active is None:
            reason = Message("session.llm_lab.candidates.no_model")
        elif cloud is not None:
            reason = Message("session.llm_lab.candidates.cloud", provider=cloud.provider)
        elif active.kind == "server":
            reason = Message("session.llm_lab.candidates.server", provider=active.provider)
        return {"available": reason is None, "reason_text": reason, "n": CANDIDATES}

    def _run_lab(
        self,
        request_id: str,
        prompt: str,
        sampling: Sampling,
        reasoning: bool,
        cancel: CancelToken,
        candidates: bool = False,
        memory: dict[int, dict[str, Any]] | None = None,
        release: bool = True,
        continuation: Sequence[int] = (),
        max_tokens: int | None = None,
        raw: bool = False,
        twice: dict[str, Any] | None = None,
        witness: bool = False,
    ) -> None:
        """One user message rendered by the model's template (AD-4), no brick, no history;
        K4 `twice`: « Deux fois à température 0 », A leaves its answer in it, B's end event
        carries the verdict (`_twice_zero_verdict`);
        the local call through `_call_model` (one `llm_token` per token), the cloud call
        through `run_call` directly (no `context_reconciled`, no `_ratio`). The main
        context's engine state is saved around it, else the next turn says why it reads
        again (`llm`). The workshop's conversation is never touched. Story 5 of 2026-09-30:
        `memory` receives each token's most probable tokens (the live distribution);
        `release=False` leaves the session in `llm_lab` (A and B of a comparison). Lot 6 of
        2026-10-04 (the OUTPUT's step): `raw`, the local engine reads `prompt` without the
        template (its BOS first when the model asks one, `_step_bos`), then `continuation`,
        the ids already added, and never reasons; `max_tokens`, the output tokens asked of
        the engine in place of the reserve (1: one token drawn). S3: `witness`, the witness
        in place of the active model, always `raw`, with its own cache (nothing saved)."""
        raw = raw or witness
        held = ExitStack()  # S3: the witness, held until the end of the calculation
        started = time.monotonic()
        journal = self._journal()
        ended: dict[str, Any] = {"request_id": request_id, "status": "error"}
        counts = {"reasoning": 0, "text": 0, "tool_call": 0}
        cloud_used = False
        touched, saved = False, None
        index = 0
        answer_parts: list[str] = []  # K4: the answer's text, the reasoning left out

        def token(
            text: str,
            token_id: int | None,
            channel: str,
            read: Any = None,
            parts: list[tuple[str, str]] | None = None,
            top: dict[str, Any] | None = None,
        ) -> None:
            """One `llm_token`: `text` for its chip (its bytes when they are part of a
            character), `parts` the decoded text by channel, tags dropped (the lanes); `top`
            kept in `memory` under its index before the event (the page may ask at once)."""
            nonlocal index
            if top is not None and memory is not None:
                with self._lock:
                    memory[index] = {"token_text": text} | top
            counts[channel] = counts.get(channel, 0) + 1
            if twice is not None:
                answer_parts.extend(t for c, t in (parts or []) if c == "text")
            payload = LlmTokenPayload(
                request_id=request_id,
                index=index,
                token_id=token_id,
                text=text,
                channel=channel,  # type: ignore[arg-type]
                elapsed_ms=_ms(time.monotonic() - started),
                candidates=list(read) if read else None,
                parts=[{"channel": c, "text": t} for c, t in (parts or [])],
            )
            journal.emit("llm_token", payload.model_dump(mode="json"), actor="model")
            index += 1

        def local_token(fragment: Fragment, channel: str, parts: list[tuple[str, str]]) -> None:
            text = llm_lab.piece_text(fragment.piece) if fragment.piece else fragment.text
            token(text, fragment.token_id, channel, fragment.candidates, parts, fragment.top)

        with scoped(**self._lab_scope(request_id, call=True), origin="model", trigger="user"):
            try:
                model = held.enter_context(self._lab_model(witness))
                engine, caps, cloud, window = model.engine, model.caps, model.cloud, model.window
                if witness:
                    self._check_vocab(engine, continuation)
                # The OUTPUT's step (`raw`) reads a text, not a message: no reasoning.
                reasons = (reasoning or caps.reasoning_always) and not raw
                reserve = output_reserve(reasons)
                trace = self._sampling_trace(sampling, reasons, local=witness)
                message = [{"role": "user", "content": Part(SegmentKind.USER_MESSAGE, prompt)}]
                rendered: RenderedContext | RenderedChat
                if cloud is None:
                    if raw:  # lot 6: the OUTPUT's step reads the INPUT's ids, no template
                        rendered = self._step_context(engine, request_id, prompt, continuation)
                    else:
                        meta = engine.metadata()
                        template_vars: dict[str, Any] = {}
                        if caps.reasoning_variable:
                            template_vars[caps.reasoning_variable] = reasons
                        rendered = render_context(
                            engine,
                            caps.chat_template or "",
                            message,
                            call_id=request_id,
                            special_tokens=meta.special_tokens,
                            bos_token=meta.bos_token,
                            eos_token=meta.eos_token,
                            add_generation_prompt=True,
                            **template_vars,
                            lang=self._language,
                        )
                    text, tokens, exact = rendered.prompt, len(rendered.ids), True
                    phase = self._t("session.llm_lab.reading", tokens=self._n(tokens))
                    unit = "fragment" if model.served else "token"
                else:
                    content = self._cloud_content or self._localized(load_cloud_content)
                    rendered = render_chat_body(
                        message,
                        None,
                        call_id=request_id,
                        fields=chat_fields(cloud, reserve, reasons, sampling),
                        markers=self.cfg.cloud_markers,
                        estimate=lambda t: config.estimate_tokens(t, self.cfg.chars_per_token),
                        provider_label_text=content.provider_segment_text,
                        lang=self._language,
                        api=cloud.api,
                    )
                    text, tokens, exact = rendered.body, rendered.raw_total, False
                    unit = "fragment"
                    phase = self._t(
                        "session.llm_lab.sending", provider=cloud.provider, tokens=self._n(tokens)
                    )
                usable = window - reserve
                figures = {"prompt_tokens": ("" if exact else "≈ ") + self._n(tokens)}
                started_payload = LlmGenerationStartedPayload(
                    request_id=request_id,
                    prompt=prompt,
                    rendered=text,
                    prompt_tokens=tokens,
                    exact=exact,
                    sampling=trace,  # type: ignore[arg-type]
                    reserve=reserve,
                    usable=usable,
                    reasoning=reasons,
                    phase_label=phase,
                    unit=unit,
                    figures_text=figures
                    | {
                        "reserve": self._n(reserve),
                        "usable": self._n(usable),
                        "window": self._n(window),
                    },
                )
                journal.emit("llm_generation_started", started_payload.model_dump(mode="json"))
                if tokens > usable:
                    ended["message_text"] = self._t(
                        "session.llm_lab.too_long",
                        tokens=figures["prompt_tokens"],
                        usable=self._n(usable),
                        window=self._n(window),
                        reserve=self._n(reserve),
                    )
                    return
                mark = journal.last_seq()
                if cloud is None:
                    if not witness:
                        saved, touched = self._save_main_state(), True
                    out = self._call_model(
                        rendered,
                        cancel,
                        (),
                        max_tokens or reserve,
                        reasons=reasons,
                        sampling=sampling,
                        on_token=local_token,
                        candidates=CANDIDATES if candidates else 0,
                        witness=model if witness else None,
                    )
                    ended["status"] = out.status
                else:
                    cloud_used = True
                    ended["status"] = self._lab_cloud_call(
                        rendered, cancel, cloud, tokens, trace, token, ended, request_id
                    )
                call = next(
                    (
                        e.payload
                        for e in reversed(journal.events_since(mark))
                        if e.kind == "model_call_ended" and e.step_id == request_id
                    ),
                    None,
                )
                evaluated = call.get("evaluated_tokens") if call else None
                prompt_ms = call.get("prompt_ms") if call else None
                if evaluated and prompt_ms:
                    ended["read_tps"] = round(evaluated / (prompt_ms / 1000), 1)
                # Story 16.2 (retours du 27/10, CAP-6): the call's own cost (FinOps) and
                # footprint (GreenOps) were already computed by `run_call`/`_call_model_local`
                # into `model_call_ended`; read back as is, never recomputed here.
                if call:
                    for key in (
                        "cost_in_usd", "cost_out_usd", "cost_source", "energy_wh_min",
                        "energy_wh_max", "gco2e_min", "gco2e_max", "water_l_min",
                        "water_l_max", "impact_method", "impact_note_text", "hosting",
                    ):  # fmt: skip
                        if call.get(key) is not None:
                            ended[key] = call[key]
                    if call.get("unpriced"):
                        ended["unpriced"] = True
                    if call.get("price_unknown"):  # C3 (T5): « non compté », not free
                        ended["price_unknown"] = True
            except Exception as exc:  # noqa: BLE001 - AD-16: the screen's call never breaks
                ended["status"] = "error"
                message, cause = self._lab_failure(exc, "session.llm_lab.interrupted")
                ended["message_text"] = (
                    (getattr(exc, "message", None) or exc.message_text)
                    if isinstance(exc, ServerError)
                    else message
                )
                self._error(
                    ended["message_text"],
                    cause,
                    Message("session.llm_lab.still_usable"),
                )
            finally:
                try:
                    held.close()
                    if touched:
                        self._lab_restore(saved, "llm")
                    ended["reasoning_tokens"] = counts["reasoning"]
                    ended["answer_tokens"] = counts["text"] + counts.get("tool_call", 0)
                    ended["duration_ms"] = _ms(time.monotonic() - started)
                    approx = "≈ " if cloud_used else ""
                    ended["figures_text"] = {
                        "reasoning_tokens": approx + self._n(ended["reasoning_tokens"]),
                        "answer_tokens": approx + self._n(ended["answer_tokens"]),
                    } | (
                        {"read_tps": self._decimal(f"{ended['read_tps']:g}")}
                        if ended.get("read_tps")
                        else {}
                    )
                    if twice is not None:
                        self._twice_zero_close(twice, request_id, ended, answer_parts, cloud_used)
                    payload = LlmGenerationEndedPayload.model_validate(
                        in_language(ended, self._language)
                    )
                    journal.emit("llm_generation_ended", payload.model_dump(mode="json"))
                except Exception as exc:  # noqa: BLE001 - AD-16: the state still comes back
                    self._error(
                        Message("session.llm_lab.end_untraced"),
                        exc,
                        Message("session.llm_lab.back_to_idle"),
                    )
                finally:
                    if release:
                        self._lab_release(request_id)

    def _twice_zero_close(
        self,
        twice: dict[str, Any],
        request_id: str,
        ended: dict[str, Any],
        answer_parts: list[str],
        cloud_used: bool,
    ) -> None:
        """K4 (AD-1): lane A keeps its answer; at B's end the session compares the two word by
        word and adds the verdict to B's end event. No verdict unless both answers ended
        `completed` or `limit` (a stopped or failed lane proves nothing). The local text says
        the identity is expected; the cloud text states the observation only (HarnessLab does
        not check the provider)."""
        answer = "".join(answer_parts)
        if request_id.endswith(".a"):
            twice["a"] = (ended.get("status"), answer)
            return
        first = twice.get("a")
        comparable = ("completed", "limit")
        if first is None or first[0] not in comparable or ended.get("status") not in comparable:
            return
        words_a, words_b = first[1].split(), answer.split()
        where = "cloud" if cloud_used else "local"
        if not words_a and not words_b:
            # Two answers without text (reasoning only, or the limit reached while reasoning):
            # nothing to compare, so no « Identiques » that would mean nothing.
            ended["twice_zero_verdict"] = "no_text"
            ended["twice_zero_text"] = Message("session.llm_lab.twice_zero.no_text")
            return
        place = next(
            (
                i + 1
                for i in range(max(len(words_a), len(words_b)))
                if words_a[i : i + 1] != words_b[i : i + 1]
            ),
            None,
        )
        if place is None:
            ended["twice_zero_verdict"] = "identical"
            ended["twice_zero_text"] = Message(f"session.llm_lab.twice_zero.identical_{where}")
            return
        ended["twice_zero_verdict"] = "different"
        ended["twice_zero_word"] = place
        ended["twice_zero_text"] = Message(
            f"session.llm_lab.twice_zero.different_{where}", word=self._n(place)
        )

    def _lab_cloud_call(
        self,
        rendered: RenderedChat,
        cancel: CancelToken,
        cloud: CloudModel,
        tokens: int,
        trace: dict[str, Any],
        token: Callable[[str, int | None, str], None],
        ended: dict[str, Any],
        request_id: str,
        effect: Message | None = None,
        engine: Any = None,
    ) -> str:
        """The screen's cloud call: `run_call` directly (neither `context_reconciled` nor the
        estimate's ratio: the workshop's gauge learns nothing from it), each fragment the
        provider sends one `llm_token`. Returns the generation's status. `effect`: what a
        provider's refusal stops (the screen's generation by default; lot 5c-3: the RAG
        workshop's). `engine`: the adapter called, the session's by default (story 16.9: a
        cloud model chosen in the RAG workshop's Generation stage)."""
        engine = _TokenTap(
            engine or self._engine,
            lambda channel, text: token(text, None, channel, None, [(channel, text)]),
        )
        try:
            call = run_call(
                engine,
                ChatBody(rendered.body.encode("utf-8")),
                cancel,
                phase_label=self._t(
                    "session.llm_lab.sending", provider=cloud.provider, tokens=self._n(tokens)
                ),
                estimated_prompt=tokens,
                chars_per_token=self.cfg.chars_per_token,
                call_id=lambda index: f"{request_id}.{index}",
                sampling_trace=trace,
                lang=self._language,
                eur_per_usd=self.cfg.eur_per_usd,
                max_session_usd=self.cfg.max_session_usd,
            )
        except ProviderError as error:
            self._journal().emit(
                "harness_error",
                error.payload(effect or Message("session.llm_lab.stops"), lang=self._language),
            )
            ended["message_text"] = error.message_text
            return "error"
        return {"stop": "completed", "cancelled": "cancelled", "length": "limit"}.get(
            call.stop_reason, "error"
        )

    def _lab_restore(self, saved: EngineSnapshot | None, cause: str) -> None:
        """The main context's engine state back after a workshop's local call (AD-11's copy);
        without it, the next turn's first call says which workshop took the cache (`cause`:
        `llm`, or `mcp_lab` for the MCP workshop, lot 4 of 2026-10-04)."""
        if self._cloud is not None:
            return
        if self._restore_main_state(saved, 1) is not None:
            return
        if self._main_cache is None:  # no main context in the cache: nothing was evicted
            self._cache_evicted = None
            return
        self._cache_cause = self._cache_cause or cause

    # ---------- Q1: « Mes documents » (context `docs`, no turn) ----------

    def _user_docs_emit(self, kind: str, payload: dict[str, Any]) -> None:
        with scoped(
            turn_id=None,
            context_id="docs",
            call_id=None,
            step_id=None,
            parent_step=None,
            brick=None,
            component=None,
            edge=None,
            actor="harness",
            trigger="user",
        ):
            payload = in_language(payload, self._language)
            model = PAYLOAD_MODELS[kind]
            self._journal().emit(kind, model.model_validate(payload).model_dump(mode="json"))

    def _user_doc_refusal(self, name: str, refused: rag_user_docs.DocRefused) -> SendRefused:
        payload = {"name": rag_user_docs.clean_name(name), "reason_text": refused.reason}
        self._user_docs_emit("user_doc_refused", payload)
        return SendRefused(refused.reason)

    def user_docs(self) -> dict[str, Any]:
        """`GET /api/user_docs`: the learner's documents, without their text, and the bounds."""
        documents = rag_user_docs.list_docs(self._owner_id)
        return {
            "documents": [d.model_dump(mode="json") for d in documents],
            "chars": sum(d.chars for d in documents),
            "limits": asdict(self.cfg.user_docs),
        }

    def import_user_doc(self, name: str, data_base64: str) -> dict[str, Any]:
        """`POST /api/user_docs`: a file read and its text kept, or `SendRefused`. It touches
        neither the conversation nor the model: accepted whatever the session is doing."""
        limits = self.cfg.user_docs
        try:
            if len(data_base64) > rag_user_docs.base64_size(
                limits.max_file_bytes
            ):  # before decoding
                raise rag_user_docs.too_big(limits)
            try:
                data = base64.b64decode(data_base64, validate=True)
            except ValueError:
                raise rag_user_docs.DocRefused(Message("user_docs.bad_data")) from None
            doc = rag_user_docs.import_doc(self._owner_id, name, data, limits)
        except rag_user_docs.DocRefused as refused:
            raise self._user_doc_refusal(name, refused) from None
        shown = doc.model_dump(mode="json")
        kept = ("doc_id", "title_text", "kind", "chars")
        self._user_docs_emit("user_doc_added", {k: shown[k] for k in kept})
        return shown

    def user_doc_body_max(self) -> int:
        """The largest request read for an import: the file in base64, its name around it."""
        return rag_user_docs.base64_size(self.cfg.user_docs.max_file_bytes) + 16 * 1024

    def refuse_user_doc_body(self) -> SendRefused:
        """A request beyond `user_doc_body_max`, never read: its name is unknown."""
        return self._user_doc_refusal("", rag_user_docs.too_big(self.cfg.user_docs))

    def erase_user_docs(self, doc_id: str | None = None) -> dict[str, Any]:
        """`DELETE /api/user_docs[/{doc_id}]`: one document, or all (`None`); the report of
        what was deleted. `LookupError` on an unknown id. Q2: a workshop's run that reads them
        is stopped first, its files closed (Windows deletes no open file)."""
        with self._lock:
            run = self._user_docs_run
        known = {d.doc_id for d in rag_user_docs.list_docs(self._owner_id)}
        if run is not None and (doc_id is None or doc_id in known):
            run.cancel.cancel()
            run.over.wait(self.USER_DOCS_STOP_S)
        self._cag_drop_private()
        if doc_id is None:
            report = rag_user_docs.erase_all(self._owner_id)
        else:
            report = rag_user_docs.erase_doc(self._owner_id, doc_id)
        shown = report.model_dump(mode="json")
        self._user_docs_emit("user_docs_erased", {"count": len(report.documents), "report": shown})
        return shown

    USER_DOCS_STOP_S = 30.0  # the longest step of a run that cannot be stopped within

    def _user_corpus(self, chain: rag_lab.Pipeline) -> Message | None:
        """Q2: why a chain on « Mes documents » cannot run (none left), or `None`."""
        if chain.corpus != "user" or rag_user_docs.list_docs(self._owner_id):
            return None
        return Message("session.rag_lab.user_docs_empty")

    def _user_docs_deps(self, deps: rag_lab.LabDeps, run: _UserDocsRun) -> rag_lab.LabDeps:
        """Q2: what a run reads, moved to « Mes documents »: their texts, their own folder for
        the vectors, no cache of the session's. An erasure stops the run."""
        owner = self._owner_id
        intro = {"intro_text": deps.texts.user_docs.intro_text, "documents": []}
        return replace(
            deps,
            content=deps.content.model_copy(update=intro),
            user_documents=rag_user_docs.read_texts(owner),
            lab_dir=rag_user_docs.lab_dir(owner),
            work_copy=None,
            graph=None,
            raptor=None,
            cancelled=lambda: run.cancel.cancelled or rag_user_docs.removals(owner) != run.seen,
        )

    def _user_docs_over(self) -> None:
        """Q2: at the end of a run on « Mes documents », its files closed: what it computed
        from a document erased meanwhile does not stay."""
        with self._lock:
            run, self._user_docs_run = self._user_docs_run, None
        if run is None:
            return
        try:
            if rag_user_docs.removals(self._owner_id) != run.seen:
                rag_user_docs.purge_lab(self._owner_id)
                self._cag_drop_private()
        finally:
            run.over.set()

    # ---------- story 30: the RAG workshop (context `rag_lab`, no turn) ----------

    @staticmethod
    def _rag_lab_scope(step_id: str, component: str | None, brick: str | None = "rag") -> dict:
        """The workshop's trace scope: context `rag_lab`, no turn; the workshop's own
        components (`rag_lab.{kind}`), which the schema does not draw."""
        return {
            "turn_id": None,
            "context_id": "rag_lab",
            "call_id": None,
            "step_id": step_id,
            # V1.2 story 16 (CAP-12): the step that holds it, read from the chain's ids.
            "parent_step": rag_lab.parent_step(step_id),
            "brick": brick,
            "component": component,
            "edge": None,
            "actor": "harness",
            "trigger": "user",
        }

    def _rag_lab_content(self) -> tuple[rag_lab.RagLabContent | None, str | None]:
        """`content/rag_lab.yaml`, or why it cannot be read (AD-19): traced as `harness_error`
        once per message (outside the RAG brick: its card does not show it), the page staying
        served."""
        try:
            return self._localized(rag_lab.load_lab_content), None
        except Exception as exc:  # noqa: BLE001 - AD-16: an invalid file never breaks the page
            error_text = self._t("session.rag_lab.content_invalid")
            cause = f"{type(exc).__name__}: {exc}"
            if self._rag_lab_error_traced != cause:
                self._rag_lab_error_traced = cause
                with scoped(**self._rag_lab_scope("rag_lab", None, brick=None)):
                    self._error(
                        error_text, cause, Message("session.rag_lab.content_invalid_effect")
                    )
            rag_lab.load_lab_content.cache_clear()  # corrected, the file is read again
            detail = (str(exc).splitlines() or [type(exc).__name__])[0][:200]
            return None, self._t("session.detail", text=error_text, detail=detail)

    def _rag_lab_catalog(self, texts: rag_lab.RagLabContent) -> rag_lab.Catalog:
        """The options the workshop offers, named after the brick's models, with what a run
        would meet now: the embedding model's files, the brick's index, the reranker's files
        (the reasons of `_rag_unavailable` and `_rerank_availability`, read afresh)."""
        model, content = self._declared_rag_model, self._rag_content  # J6: D1 A, the toml's
        options: dict[tuple[str, str], rag_lab.OptionState] = {}
        for kind, names in rag_lab.OPTIONS.items():
            for name in names:
                options[(kind, name)] = rag_lab.OptionState(texts.options[kind][name].label_text)
        embedding = options[("embedding", "declared")]
        store = options[("vector_store", "sqlite_vec")]
        if model is None or content is None:
            embedding.note_text = self._content_errors.get("rag") or Message(
                "session.rag.not_configured"
            )
        else:
            embedding.label_text = model.label_text
            _, index_error, _, _, _, missing_text = self._rag_index_state(model, content)
            embedding.note_text = missing_text
            store.note_text = index_error
        # Lot 5c-4: « Télécharger » in the stage, the RAG card's own offer (its target); J6:
        # the toml's model's own when the brick serves another one.
        embedding.download = self._declared_rag_download()
        rerank = options[("rerank", "declared")]
        if self._declared_rerank_model is not None:
            rerank.label_text = self._declared_rerank_model.label_text
        rerank.note_text, rerank.download = self._declared_rerank_offers()
        # Lot 5c-3: the generation by the workshop's active model, named after it; without a
        # model loaded, it can still be chosen, its stage skipped (the note says so).
        generation = options[("generation", "active")]
        active = self.active_model()
        if active is not None:
            generation.label_text = self._t(
                "session.rag_lab.generation_active", model=active["label"]
            )
        else:
            generation.note_text = Message("session.rag_lab.generation_no_model")
            # V1.2 story 5: the query understanding asks the same model; without it, the
            # stage is skipped and the question goes on as typed.
            for option in rag_lab.OPTIONS["query"]:
                options[("query", option)].note_text = Message("session.rag_lab.query_no_model")
            # V1.2 story 11: the agent and the descent ask it too; they stay applicable.
            for option in ("agent_loop", "section_tree"):
                options[("context", option)].note_text = Message(
                    "session.rag_lab.searchless_no_model"
                )
            # V1.2 story 12: Corrective RAG's fallback cannot rewrite the question: it
            # answers that it does not know at once.
            options[("fallback", "retry")].note_text = Message("session.rag_lab.fallback_no_model")
            # V1.2 story 14: the LLM Wiki's index is read by the model too; it stays applicable.
            options[("context", "wiki_pages")].note_text = Message(
                "session.rag_lab.searchless_no_model"
            )
        # Story 16.9 (CAP-7): each declared cloud model generates too (`model:<id>`), without
        # changing the session's model; greyed without its key, the model bar's reason.
        cloud_content = self._cloud_content or self._localized(load_cloud_content)
        for entry in self.cfg.cloud_models[0]:
            reason: Any = config.cloud_unavailable_fr(entry)
            if config.cloud_key(entry) is None:
                reason = (
                    cloud_content.host_changed_text
                    if config.api_key_host_changed(entry)
                    else fill(cloud_content.no_key_text, entry, cloud_content)
                )
            options[("generation", f"model:{entry.id}")] = rag_lab.OptionState(
                self._t(
                    "session.rag_lab.generation_cloud", provider=entry.provider, model=entry.model
                ),
                available=reason is None,
                reason_text=reason,
            )
        # A cloud model never reads a changed work copy: said before the run, as the no-model
        # notes above (the stages are skipped, `_rag_lab_ask`).
        if not workcopy.load(self._language).empty:
            note = Message("session.rag_lab.work_copy_note")
            for entry in self.cfg.cloud_models[0]:
                options[("generation", f"model:{entry.id}")].note_text = note
            if active is not None and self._cloud is not None:
                generation.note_text = note
                for option in ("agent_loop", "section_tree", "graph_search", "wiki_pages"):
                    options[("context", option)].note_text = note
        # V1.2 story 7: `compress` borrows the Compression card's compressor; without one it can
        # still be chosen, the step builds the context as `order` does (the note says why).
        compressor, why = self._rag_lab_compressor(not workcopy.load(self._language).empty)
        if compressor is None:
            options[("context", "compress")].note_text = why
        self._rag_lab_corpus_availability(options)
        fastembed = options[("embedding", "fastembed")]
        declared, reason = self._rag_lab_fastembed()
        if declared is not None:
            fastembed.label_text = declared.label_text
        fastembed.available, fastembed.reason_text = declared is not None, reason
        for option, (module, _) in rag_lab.LIBRARIES.items():
            state = options[("vector_store", option)]
            if option in self._rag_lab_import_errors:
                state.available, state.reason_text = False, self._rag_lab_import_errors[option]
            elif option not in self._rag_lab_imported and not rag_lab.installed(module):
                state.available, state.reason_text = False, rag_lab.not_installed_fr(option)
        # Lot 5c-1: the workshop's own embedding models, an option each (its id), offered only
        # when its files are on the workstation (lot 5c-4: « Télécharger » in the stage else).
        declared_models, rejected = self.cfg.rag_lab_embeddings
        self._rag_lab_trace_rejected(rejected, "embeddings")
        for lab_model in declared_models:
            absent = self._rag_lab_absent(lab_model)
            options[("embedding", lab_model.id)] = rag_lab.OptionState(
                lab_model.label_text,
                available=absent is None,
                reason_text=absent,
                download=self._rag_lab_download(texts, lab_model),
            )
        # Lot 5c-2: the workshop's own reranking models, the same way; a file on the
        # workstation that the adapter would refuse (its GGUF header: segment ids, an LLM
        # without a rerank template) makes its option unavailable, with the reason.
        lab_rerankers, rejected = self.cfg.rag_lab_rerankers
        self._rag_lab_trace_rejected(rejected, "rerankers")
        for lab_reranker in lab_rerankers:
            refused = self._rag_lab_absent(lab_reranker) or self._rag_lab_refused(lab_reranker)
            options[("rerank", lab_reranker.id)] = rag_lab.OptionState(
                lab_reranker.label_text,
                available=refused is None,
                reason_text=refused,
                download=self._rag_lab_download(texts, lab_reranker),
            )
        for cloud_model in self.cfg.cloud_embeddings[0]:  # J9: Q8 opens them to the workshop
            options[("embedding", cloud_model.id)] = rag_lab.OptionState(
                cloud_model.label_text,
                available=False,
                reason_text=Message("other_models.cloud.brick_only"),
            )
        self._rag_lab_decision_states(texts, options)  # V1.2 story 8 (CAP-6)
        return rag_lab.Catalog(
            texts, rag_lab.default_pipeline(self.cfg), options, lang=self._language
        )

    def _rag_lab_corpus_availability(
        self, options: dict[tuple[str, str], rag_lab.OptionState]
    ) -> None:
        """V1.2 story 10: the long context and the CAG need an effective window of at least
        `NO_INDEX_WINDOW` tokens (the model's, the server's `-c` or the cloud declaration may
        bound the window configured), the CAG a local engine; read afresh at each catalog."""
        with self._lock:
            engine, cloud = self._engine, self._cloud
            window, source, configured = self._window, self._window_source, self._configured_window
            active = self._active
        needed = rag_lab.NO_INDEX_WINDOW
        if window < needed:
            if configured < needed:
                where = Message("session.rag_lab.window_set", needed=self._num_lazy(needed))
            else:
                provider = active.provider if active is not None else None
                where = Message(
                    "session.rag_lab.window_bound",
                    configured=self._num_lazy(configured),
                    bound=self._bound_lazy(source, window, provider),
                )
            reason = Message(
                "session.rag_lab.window_needed",
                needed=self._num_lazy(needed),
                effective=self._num_lazy(window),
                where=where,
            )
            for option in rag_lab.CORPUS_OPTIONS:
                state = options[("context", option)]
                state.available, state.reason_text = False, reason
        if engine is None or cloud is not None:
            state = options[("context", "cached_corpus")]
            state.available = False
            # Story 16.9 (CAP-7): a cloud model says why; no model at all, to load one.
            state.reason_text = Message(
                "session.rag_lab.cag_local_only"
                if cloud is not None
                else "session.rag_lab.cag_no_model"
            )

    def _rag_lab_absent(self, model: config.EmbeddingModel | RerankerModel) -> Message | None:
        """Lot 5c-1: why a declared embedding model (lot 5c-2: or reranking model) of the
        workshop cannot be chosen (its files missing, named by their path under the models
        folder), or `None`."""
        missing = download_module.missing_files(model.files, config.models_dir())
        if not missing:
            return None
        files = ", ".join(PurePosixPath(f.path).as_posix() for f in missing)
        kind = "reranker" if isinstance(model, RerankerModel) else "embedding"
        return Message(
            f"session.rag_lab.lab_{kind}_absent",
            files=files,
            folder=config.shown_path(config.models_dir()),
        )

    @staticmethod
    def _rag_lab_download(
        texts: rag_lab.RagLabContent, model: config.EmbeddingModel | RerankerModel
    ) -> dict[str, str] | None:
        """Lot 5c-4: « Télécharger (≈ N Mo) » for a workshop's model whose files are missing
        (its `download_model` target, `rag_lab_embedding:<id>` or `rag_lab_reranker:<id>`),
        or `None`."""
        missing = download_module.missing_files(model.files, config.models_dir())
        if not missing:
            return None
        kind = "reranker" if isinstance(model, RerankerModel) else "embedding"
        size_mb = max(1, round(sum(f.size for f in missing) / 1_000_000))
        return {
            "target": f"rag_lab_{kind}:{model.id}",
            "label_text": texts.download_label_text.format(size_mb=size_mb),
        }

    @staticmethod
    def _rag_lab_refused(model: RerankerModel) -> Message | None:
        """Lot 5c-2: why the adapter would refuse a declared reranking model whose file is on
        the workstation, read in its GGUF header (remembered per size and modification time),
        or `None`; an unreadable header is left to the load, which says why."""
        header = model_catalog.header_metadata(str(reranker_module.model_path(model)))
        try:
            reranker_module.rerank_format(header[1] if header is not None else None)
        except reranker_module.RerankerRefused as exc:
            return Message("session.rag_lab.lab_reranker_refused", reason=exc.message)
        return None

    def _rag_lab_trace_rejected(self, rejected: list[Message], section: str) -> None:
        """Lot 5c-1: each entry of `[[rag_lab.embeddings]]` (lot 5c-2: or
        `[[rag_lab.rerankers]]`) left out, traced once as `harness_error` (the others stay
        offered)."""
        kind = {"embeddings": "embedding", "rerankers": "reranker"}[section]
        for reason in rejected:
            if str(reason) in self._rag_lab_rejected_traced:
                continue
            self._rag_lab_rejected_traced.add(str(reason))
            with scoped(**self._rag_lab_scope("rag_lab", None, brick=None)):
                self._error(
                    reason,
                    f"harness-lab.toml [[rag_lab.{section}]]",
                    Message(f"session.rag_lab.lab_{kind}_effect"),
                )

    def _rag_lab_fastembed(self) -> tuple[config.FastembedModel | None, str | None]:
        """Story 30: the fastembed option, offered only installed, declared and on the
        workstation (it is never downloaded), else why not."""
        if not rag_lab.installed("fastembed"):
            return None, Message("session.rag_lab.fastembed_missing")
        model, error = self.cfg.rag_lab_fastembed
        if model is None:
            return None, error
        if "fastembed" in self._rag_lab_import_errors:
            return None, self._rag_lab_import_errors["fastembed"]
        folder = embedding_module.fastembed_dir() / model.folder_name
        if not folder.is_dir() or not any(folder.rglob("*.onnx")):
            return None, Message("session.rag_lab.fastembed_files", folder=folder)
        return model, None

    def _with_install_offers(self, catalog: dict[str, Any]) -> dict[str, Any]:
        """S13: each option that misses an extra carries its « Installer »."""
        for stage in catalog["stages"]:
            for option in stage["options"]:
                option["install"] = self._install_offer(option.pop("extra", None))
        return catalog

    def rag_lab_state(self) -> dict[str, Any]:
        """`GET /api/rag_lab` (story 30, AD-1): what the page needs before the stream, from
        `seq` on: the catalog and the shipped chain, its texts (or why not), the last run
        read in the journal and the session's state."""
        journal = self._journal()
        tip = journal.last_seq()
        texts, error_text = self._rag_lab_content()
        catalog = self._rag_lab_catalog(texts) if texts is not None else None
        with self._lock:
            state, reason_text = self.state, self.reason_text
        events = [e for e in journal.all_events() if e.seq <= tip]
        # Z6: only a run made in the language in force is drawn again: another's texts and
        # excerpts are in its own language. It comes back with that language.
        languages = list(self._languages)
        starts = [seq for seq, _ in languages]
        current = languages[-1][1]
        events = [
            e for e in events if languages[bisect.bisect_right(starts, e.seq) - 1][1] == current
        ]
        last_run = rag_lab.last_run(events)
        # Q2: a run that read a document erased since is not drawn again.
        if last_run and last_run[0]["payload"].get("corpus") == "user":
            if any(e.kind == "user_docs_erased" and e.seq > last_run[0]["seq"] for e in events):
                last_run = []
        return {
            "catalog": self._with_install_offers(catalog.payload()) if catalog else None,
            "default_pipeline": rag_lab.default_pipeline(self.cfg).model_dump(),
            "content": texts.model_dump() if texts is not None else None,
            "content_error_text": error_text,
            "unavailable_text": self._rag_lab_unavailable(),
            "last_run": last_run,
            "last_update": rag_lab.last_update(events),
            "work_copy": self._rag_lab_work_copy(),
            "contexts": self._rag_lab_contexts(),
            "questions": self._rag_lab_questions(),
            "otel": self.rag_lab_otel(),  # V1.2 story 16 (CAP-12)
            "session_state": {"state": state, "reason_text": reason_text},
            "seq": tip,
        }

    def _rag_lab_questions(self) -> list[dict[str, str]]:
        """V1.2 story 4 (CAP-2): the prepared questions of `content/rag_questions.yaml` (story
        1) in the session's language, for the page's selector. A missing or invalid file gives
        none (the page keeps the free question): the content's own test is what fails. A
        follow-up question needs its earlier turns, which the workshop has not: left out."""
        try:
            questions = load_rag_questions(self._language)
        except (OSError, ValueError, yaml.YAMLError):
            return []
        return [
            {"id": q.id, "type": q.type, "question_text": q.question_text}
            for q in questions
            if not q.history
        ]

    def _rag_lab_work_copy(self) -> dict[str, Any] | None:
        """V1.2 story 3 (CAP-8): the work copy of the corpus the update buttons act on: where
        it lives, what it changes, the documents it holds (`None`: no corpus)."""
        content = self._rag_content
        if content is None:
            return None
        copy = workcopy.load(self._language)
        return workcopy.summary(content, copy) | {
            # F6 (R-07): where the copy lives inside the data folder, never the absolute path.
            "path": config.shown_path(workcopy.path(self._language)),
            "operations": list(workcopy.OPERATIONS),
        }

    def reset_rag_lab_copy(self) -> dict[str, Any] | None:
        """`POST /api/rag_lab/copy/reset`: back to the shipped corpus, the work copy deleted
        (never `content/`), and the structures a model rebuilt from it with it
        (`rag/set_aside.py`). Refused while a run goes on."""
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            if not workcopy.load(self._language).empty:
                rag_set_aside.hold(self._language)  # an earlier version's copy: nothing kept
            workcopy.reset(self._language)
            rag_set_aside.settle(self._language)  # what was rebuilt from the copy goes with it
        return self._rag_lab_work_copy()

    def update_rag_lab(
        self,
        operation: str,
        doc_id: str,
        title_text: str = "",
        text: str = "",
        pipeline: rag_lab.Pipeline | None = None,
    ) -> str:
        """Intention `rag_lab_update` (V1.2 story 3, CAP-8), accepted in `idle` only as a
        run: one operation (add, modify, delete one document) is applied to the work copy of
        the corpus, and what the chain would redo is measured (`UpdateRun`, events under the
        id `upd{n}`). The copy is kept when the measure ends in `ok`. Returns the run's id."""
        texts, error_text = self._rag_lab_content()
        if texts is None:
            raise SendRefused(error_text or Message("session.rag_lab.texts_unreadable"))
        unavailable = self._rag_lab_unavailable()
        if unavailable is not None:
            raise SendRefused(unavailable)
        catalog = self._rag_lab_catalog(texts)
        pipeline = pipeline or catalog.default
        reason = rag_lab.validate_pipeline(pipeline, catalog)
        if reason is not None:
            raise SendRefused(reason)
        chunking = pipeline.find("chunking")
        if chunking is not None and chunking.option != "paragraphs":
            # V1.2 story 6: a chunking by meaning, parent-child or contextual is not updated.
            raise SendRefused(Message("session.rag_lab.update_chunking"))
        if pipeline.corpus == "user":
            raise SendRefused(Message("session.rag_lab.update_user_docs"))
        content = self._rag_content
        assert content is not None
        label = rag_lab._t(f"update.op.{operation}", self._language, doc=doc_id)
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            # Read under the lock, once `idle`: the copy an earlier update saved is the base.
            before = workcopy.load(self._language)
            try:
                after = workcopy.apply(content, before, operation, doc_id, title_text, text)
            except workcopy.UpdateRefused as refused:
                raise SendRefused(refused.reason) from refused
            previous = self.reason_text
            self._rag_labs += 1
            run_id = f"{rag_lab.UPDATE_RUN_PREFIX}{self._rag_labs}"
            cancel = self._cancel = CancelToken()
            self.state, self.reason_text = "rag_lab", _RAG_LAB_FR
        self._emit_state()
        self._executor.submit(
            self._run_rag_lab,
            run_id,
            label,
            pipeline,
            texts,
            catalog,
            cancel,
            previous,
            (before, after),
        )
        return run_id

    def rebuild_rag_lab_contexts(
        self, pipeline: rag_lab.Pipeline | None = None, target: str = "contexts"
    ) -> str:
        """Intention `rag_lab_rebuild` (V1.2 story 6, CAP-4), class (b): accepted in `idle`
        only, as a run of its own (`ctx{n}`): the contexts of the contextual chunking are
        rewritten by the workshop's active model, one call per chunk, into the data folder.
        V1.2 story 11: `target` « pageindex », the summaries of PageIndex's tree, one call per
        node. Without a model: refused, with the reason. Returns the run's id."""
        if target not in rag_lab.RebuildRun.TARGETS:
            raise SendRefused(Message("session.rag_lab.rebuild_target", target=target))
        texts, error_text = self._rag_lab_content()
        if texts is None:
            raise SendRefused(error_text or Message("session.rag_lab.texts_unreadable"))
        unavailable = self._rag_lab_unavailable()
        if unavailable is not None:
            raise SendRefused(unavailable)
        catalog = self._rag_lab_catalog(texts)
        pipeline = pipeline or catalog.default
        reason = rag_lab.validate_pipeline(pipeline, catalog)
        if reason is not None:
            raise SendRefused(reason)
        rebuild_blocked = self._rag_lab_rebuild_blocked(pipeline.corpus)
        if rebuild_blocked is not None:
            raise SendRefused(rebuild_blocked)
        labels = {  # V1.2 stories 13 (graph) and 14 (the LLM Wiki's syntheses)
            "pageindex": "tree.run_label",
            "graph": "graph.run_label",
            "wiki": "wiki.run_label",
        }
        labels["raptor"] = "raptor.run_label"  # V1.2 story 12
        label = rag_lab._t(labels.get(target, "contexts.run_label"), self._language)
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            previous = self.reason_text
            self._rag_labs += 1
            run_id = f"{rag_lab.REBUILD_RUN_PREFIX}{self._rag_labs}"
            cancel = self._cancel = CancelToken()
            self.state, self.reason_text = "rag_lab", _RAG_LAB_FR
        self._emit_state()
        self._executor.submit(
            self._run_rag_lab,
            run_id,
            label,
            pipeline,
            texts,
            catalog,
            cancel,
            previous,
            rebuild=target,
        )
        return run_id

    def reset_rag_lab_pageindex(self) -> dict[str, Any]:
        """`POST /api/rag_lab/pageindex/reset` (V1.2 story 11): PageIndex's summaries rebuilt in
        the data folder are deleted, the shipped tree is read again (never `content/`). Refused
        while a run goes on."""
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            rag_pageindex.reset(self._language, config.rag_lab_dir())
            rag_set_aside.drop("pageindex", self._language)
        return self._rag_lab_contexts()

    def reset_rag_lab_graph(self) -> dict[str, Any]:
        """`POST /api/rag_lab/graph/reset` (V1.2 story 13): the graph rebuilt in the data
        folder is deleted, the shipped graph is read again (never `content/`). Refused while a
        run goes on."""
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            rag_graph.reset(self._language, config.rag_lab_dir())
            rag_set_aside.drop("graph", self._language)
        return self._rag_lab_contexts()

    def _rag_lab_graph(self, documents: Sequence[rag_lab.DocText]) -> tuple[rag_graph.Graph, int]:
        """V1.2 story 13: GraphRAG's graph of `documents` and the milliseconds its construction
        took, kept by what it is built from (the language, the documents of the work copy, the
        shipped and rebuilt files): a few hundred Ko, built once per corpus."""
        content = self._rag_content
        assert content is not None  # checked when the intention was accepted
        lang, size, folder = self._language, self.cfg.rag_chunk_max_chars, config.rag_lab_dir()
        key = rag_lab.graph_key(lang, size, documents, folder)
        with self._rag_lab_graphs_lock:
            kept = self._rag_lab_graphs.get(key)
        if kept is None:
            kept = rag_lab.graph_for(content, lang, size, documents, folder)
            with self._rag_lab_graphs_lock:
                while len(self._rag_lab_graphs) >= RAG_LAB_GRAPHS_KEPT:
                    self._rag_lab_graphs.pop(next(iter(self._rag_lab_graphs)))
                self._rag_lab_graphs[key] = kept
        return kept

    def reset_rag_lab_raptor(self) -> dict[str, Any]:
        """`POST /api/rag_lab/raptor/reset` (V1.2 story 12): RAPTOR's tree rebuilt in the data
        folder is deleted, the shipped tree is read again (never `content/`). Refused while a
        run goes on."""
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            rag_raptor.reset(self._language, config.rag_lab_dir())
            rag_set_aside.drop("raptor", self._language)
        return self._rag_lab_contexts()

    def _rag_lab_raptor(self, documents: Sequence[rag_lab.DocText]) -> tuple[rag_raptor.Tree, int]:
        """V1.2 story 12: RAPTOR's tree of `documents` and the milliseconds its reading took,
        kept by what it is read from (the language, the documents of the work copy, the shipped
        and rebuilt files)."""
        content = self._rag_content
        assert content is not None  # checked when the intention was accepted
        lang, size, folder = self._language, self.cfg.rag_chunk_max_chars, config.rag_lab_dir()
        key = rag_lab.raptor_key(lang, size, documents, folder)
        with self._rag_lab_raptors_lock:
            kept = self._rag_lab_raptors.get(key)
        if kept is None:
            kept = rag_lab.raptor_for(content, lang, size, documents, folder)
            with self._rag_lab_raptors_lock:
                while len(self._rag_lab_raptors) >= RAG_LAB_RAPTORS_KEPT:
                    self._rag_lab_raptors.pop(next(iter(self._rag_lab_raptors)))
                self._rag_lab_raptors[key] = kept
        return kept

    def _rag_lab_raptor_card(self, blocked: Message | None) -> dict[str, Any] | None:
        """V1.2 story 12: what the page's « Arbre RAPTOR » card shows: who wrote the tree read
        (the shipped rule, or the model of a rebuild), its numbers, the summaries stale against
        the work copy, the rebuild's measure or the labelled estimate, an accessible table of
        its summaries (level, children, documents, audience), and why « Reconstruire » is not
        available now."""
        content = self._rag_content
        if content is None:
            return None
        lang = self._language
        documents = workcopy.documents(content, lang, workcopy.load(lang))
        tree, _ = self._rag_lab_raptor(documents)
        rebuilt = tree.rebuilt
        mark = rag_lab.raptor_mark(tree, lang)
        estimate = rag_lab.raptor_estimate(
            tree, lambda t: config.estimate_tokens(t, self.cfg.chars_per_token), lang
        )
        say = lambda key, **kw: rag_lab._t(key, lang, **kw)  # noqa: E731
        count = lambda n, noun: rag_lab.count_text(n, noun, lang)  # noqa: E731
        return {
            "author": "rebuilt" if rebuilt is not None else "shipped",
            "method": "llm" if rebuilt is not None else rag_raptor.HEURISTIC,
            "model": rebuilt.model if rebuilt is not None else rag_raptor.HEURISTIC,
            "mark_text": mark,
            "passages": len(tree.leaves),
            "summaries": len(tree.nodes),
            "levels": tree.levels,
            "unparented": tree.unparented(),
            "stale": tree.stale,
            "tokens": rebuilt.tokens if rebuilt is not None else 0,
            "duration_ms": rebuilt.duration_ms if rebuilt is not None else 0,
            "calls": rebuilt.calls if rebuilt is not None else 0,
            "summary_text": say(
                "raptor.summary",
                mark=mark,
                passages=count(len(tree.leaves), "passage"),
                summaries=count(len(tree.nodes), "summary"),
                levels=rag_lab.lang_int(tree.levels, lang),
                stale=rag_lab.lang_int(tree.stale, lang),
            ),
            "measure_text": say(
                "raptor.measure",
                tokens=rag_lab.lang_int(rebuilt.tokens, lang),
                calls=rag_lab.lang_int(rebuilt.calls or 0, lang),
                duration=rag_lab.ms_text(rebuilt.duration_ms or 0, lang),
            )
            if rebuilt is not None
            else None,
            "rule_note_text": None if rebuilt is not None else say("raptor.rule_note"),
            "estimate": estimate,
            "node_rows": [
                {
                    "id": n.id,
                    "level": n.level,
                    "children": len(n.children),
                    "sources": n.sources,
                    "audience": n.audience,
                    "summary_text": n.summary_text,
                    "summary_source": n.source,
                }
                for n in sorted(tree.nodes.values(), key=lambda n: -n.level)
            ],
            "rebuilt": rebuilt is not None,
            "rebuild_blocked_text": render(blocked, lang) if blocked else None,
            "error_text": tree.error,
        }

    def _rag_lab_graph_card(self, blocked: Message | None) -> dict[str, Any] | None:
        """V1.2 story 13: what the page's « Graphe » card shows: who built the graph read (the
        shipped rule, or the model of a rebuild), its numbers, the stale evidence against the
        work copy, the rebuild's measure or the labelled estimate, an accessible table of its
        entities and communities (with their audience), and why « Reconstruire » is not
        available now."""
        content = self._rag_content
        if content is None:
            return None
        lang = self._language
        documents = workcopy.documents(content, lang, workcopy.load(lang))
        kg, _ = self._rag_lab_graph(documents)
        rebuilt = kg.rebuilt
        mark = rag_lab.graph_mark(kg, lang)
        estimate = rag_lab.graph_estimate(
            kg, lambda t: config.estimate_tokens(t, self.cfg.chars_per_token), lang
        )
        community_of = kg.community_of()
        degree = {e: 0 for e in kg.entities}
        for rel in kg.relations.values():
            degree[rel.source] += rel.weight
            degree[rel.target] += rel.weight
        top = sorted(kg.entities.values(), key=lambda e: (-degree[e.id], e.id))
        say = lambda key, **kw: rag_lab._t(key, lang, **kw)  # noqa: E731
        count = lambda n, noun: rag_lab.count_text(n, noun, lang)  # noqa: E731
        return {
            "author": "rebuilt" if rebuilt is not None else "shipped",
            "method": "llm" if rebuilt is not None else rag_graph.HEURISTIC,
            "model": rebuilt.model if rebuilt is not None else rag_graph.HEURISTIC,
            "mark_text": mark,
            "entities": len(kg.entities),
            "relations": len(kg.relations),
            "communities": len(kg.communities),
            "isolated": kg.isolated,
            "stale": kg.stale,
            "tokens": rebuilt.tokens if rebuilt is not None else 0,
            "duration_ms": rebuilt.duration_ms if rebuilt is not None else 0,
            "calls": rebuilt.calls if rebuilt is not None else 0,
            "summary_text": say(
                "graph.summary",
                mark=mark,
                entities=count(len(kg.entities), "entity"),
                relations=count(len(kg.relations), "relation"),
                communities=count(len(kg.communities), "community"),
                stale=rag_lab.lang_int(kg.stale, lang),
            ),
            "measure_text": say(
                "graph.measure",
                tokens=rag_lab.lang_int(rebuilt.tokens, lang),
                calls=rag_lab.lang_int(rebuilt.calls or 0, lang),
                duration=rag_lab.ms_text(rebuilt.duration_ms or 0, lang),
            )
            if rebuilt is not None
            else None,
            "rule_note_text": None if rebuilt is not None else say("graph.rule_note"),
            "estimate": estimate,
            "entity_rows": [
                {
                    "id": e.id,
                    "name": e.name,
                    "type": e.type,
                    "mentions": len(e.mentions),
                    "degree": degree[e.id],
                    "audience": e.audience,
                    "community": community_of.get(e.id),
                }
                for e in top[:GRAPH_CARD_ENTITIES]
            ],
            "community_rows": [
                {
                    "id": c.id,
                    "size": len(c.entities),
                    "entities": [kg.entities[e].name for e in c.entities][:8],
                    "sources": c.sources,
                    "audience": c.audience,
                    "summary_text": c.summary_text,
                    "summary_source": c.summary_source,
                }
                for c in kg.communities.values()
            ],
            "rebuilt": rebuilt is not None,
            "rebuild_blocked_text": render(blocked, lang) if blocked else None,
            "error_text": kg.error,
        }

    def reset_rag_lab_wiki(self) -> dict[str, Any]:
        """`POST /api/rag_lab/wiki/reset` (V1.2 story 14): the LLM Wiki recompiled in the data
        folder is deleted, the shipped wiki is read again (never `content/`). Refused while a
        run goes on."""
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            rag_wiki.reset(self._language, config.rag_lab_dir())
            rag_set_aside.drop("wiki", self._language)
        return self._rag_lab_contexts()

    def reset_rag_lab_contexts(self) -> dict[str, Any]:
        """`POST /api/rag_lab/contexts/reset`: the contexts rebuilt in the data folder are
        deleted, the shipped ones are read again (never `content/`). Refused while a run goes
        on."""
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            rag_contexts.reset(self._language, config.rag_lab_dir())
            rag_set_aside.drop("contexts", self._language)
        return self._rag_lab_contexts()

    def _rag_lab_rebuild_blocked(self, corpus: str = "shipped") -> Message | None:
        """Why the contexts cannot be rebuilt now (no model loaded in the workshop, or a cloud
        model while the work copy changes the corpus), or `None`. Q2: never from « Mes
        documents », whose text would go to the workshop's shared folder (Q9)."""
        if corpus == "user":
            return Message("session.rag_lab.rebuild_user_docs")
        with self._lock:
            engine, cloud = self._engine, self._cloud
        if engine is None:
            return Message("session.rag_lab.rebuild_no_model")
        if cloud is not None and not workcopy.load(self._language).empty:
            return Message("session.rag_lab.rebuild_work_copy")
        return None

    def _rag_lab_contexts(self) -> dict[str, Any]:
        """V1.2 story 6: what the page shows of the contexts of the contextual chunking: the
        header of the file read (shipped or rebuilt), whether a rebuilt file exists, and why
        « reconstruire » is not available now."""
        book = rag_contexts.load_book(self._language, config.rag_lab_dir())
        header = book.header
        blocked = self._rag_lab_rebuild_blocked()
        return {
            "pageindex": self._rag_lab_pageindex(blocked),
            "graph": self._rag_lab_graph_card(blocked),  # V1.2 story 13
            "raptor": self._rag_lab_raptor_card(blocked),  # V1.2 story 12
            "wiki": self._rag_lab_wiki(blocked),  # V1.2 story 14
            "author": header.author if header else None,
            "method": header.method if header else None,
            "model": header.model if header else None,
            "chunk_max_chars": header.chunk_max_chars if header else None,
            "chunks": header.chunks if header else 0,
            "tokens": header.tokens if header else 0,
            "duration_ms": header.duration_ms if header else 0,
            "summary_text": rag_lab._t(
                "contexts.summary",
                self._language,
                mark=rag_lab.mark_text(header.author, header.method, header.model, self._language),
                chunks=rag_lab.lang_int(header.chunks, self._language),
                model=header.model,
                tokens=rag_lab.lang_int(header.tokens, self._language),
                duration=rag_lab.ms_text(header.duration_ms, self._language),
            )
            if header
            else None,
            "rebuilt": book.rebuilt is not None,
            "rebuild_blocked_text": render(blocked, self._language) if blocked else None,
            "expected_text": self._t(
                "session.rag_lab.rebuild_expected",
                chunks=book.shipped.chunks if book.shipped else (header.chunks if header else 0),
            ),
        }

    def _rag_lab_wiki(self, blocked: Message | None) -> dict[str, Any] | None:
        """V1.2 story 14: what the page's « Wiki » card shows: who wrote the wiki read (the
        shipped rule, or the model of a recompilation), its pages, concepts and links, the pages
        stale against the work copy, the lint's findings, the estimate of a compilation by a
        model (shipped wiki only, never a measure), the recompilation's measure, and why
        « Reconstruire » is not available now."""
        content = self._rag_content
        if content is None:
            return None
        lang = self._language
        documents = workcopy.documents(content, lang, workcopy.load(lang))
        audiences = {d.id: d.audience for d in content.documents}
        book = rag_wiki.load_wiki(documents, lang, config.rag_lab_dir(), audiences)
        findings = rag_wiki.lint(book, documents, lang)
        okf_blocked = _okf_blocked(book, "no_hr")  # the button's profile
        rebuilt = book.rebuilt
        mark = (
            rag_lab._t("wiki.mark_rebuilt", lang, model=rebuilt.model)
            if rebuilt is not None
            else rag_lab._t("wiki.mark_shipped", lang)
        )
        estimate_text = None
        if rebuilt is None:
            calls = len(book.listed())
            instruction = rag_lab._t(
                "wiki.rewrite_instruction", lang, max=rag_wiki.SYNTHESIS_MAX_CHARS
            )
            tokens = rag_lab.wiki_estimate_tokens(
                book,
                instruction,
                lambda t: config.estimate_tokens(t, self.cfg.chars_per_token),
            )
            estimate_text = rag_lab._t(
                "wiki.estimate",
                lang,
                calls=rag_lab.lang_int(calls, lang),
                tokens=rag_lab.lang_int(tokens, lang),
            )
        return {
            "author": "rebuilt" if rebuilt is not None else "shipped",
            "method": "llm" if rebuilt is not None else rag_wiki.HEURISTIC,
            "model": rebuilt.model if rebuilt is not None else rag_wiki.HEURISTIC,
            "mark_text": mark,
            "pages": len(book.pages),
            "concepts": book.count("concept"),
            "links": book.links(),
            "stale": book.stale,
            "findings": len(findings),
            "lint": [
                {
                    "code": f.code,
                    "page_id": f.page_id,
                    "text": rag_lab._t(
                        f"wiki.lint.{f.code}", lang, page=f.page_id, detail=f.detail
                    ),
                }
                for f in findings[: rag_lab.WIKI_FINDINGS_SHOWN]
            ],
            "hr_pages": sum(1 for p in book.pages.values() if p.audience == "hr"),
            "tokens": rebuilt.tokens if rebuilt is not None else 0,
            "duration_ms": rebuilt.duration_ms if rebuilt is not None else 0,
            "summary_text": rag_lab._t(
                "wiki.summary",
                lang,
                mark=mark,
                pages=rag_lab.lang_int(len(book.pages), lang),
                concepts=rag_lab.lang_int(book.count("concept"), lang),
                links=rag_lab.lang_int(book.links(), lang),
                stale=rag_lab.lang_int(book.stale, lang),
                findings=rag_lab.lang_int(len(findings), lang),
            ),
            "measure_text": rag_lab._t(
                "wiki.measure",
                lang,
                tokens=rag_lab.lang_int(rebuilt.tokens or 0, lang),
                duration=rag_lab.ms_text(rebuilt.duration_ms or 0, lang),
            )
            if rebuilt is not None
            else None,
            "estimate_text": estimate_text,
            "rebuilt": rebuilt is not None,
            "rebuild_blocked_text": render(blocked, lang) if blocked else None,
            "okf_blocked_text": render(okf_blocked, lang) if okf_blocked else None,
            "error_text": book.error,
        }

    def export_rag_lab_wiki_okf(self, profile: Literal["no_hr", "all"] = "no_hr") -> bytes:
        """`GET /api/rag_lab/wiki/okf` (Q13): the wiki read now, as an OKF bundle (a zip in
        memory, nothing written). Refused (409) when the profile leaves no page. The root
        header names the license of the shipped corpus only while the work copy adds or
        appends nothing: the learner's own text carries none. No lock, any state: it only
        reads, like the Wiki card, and a rebuild replaces its file whole (`_replace`)."""
        content = self._rag_content
        lang = self._language
        if content is None:
            raise SendRefused(Message("session.rag_lab.okf_empty"))
        copy = workcopy.load(lang)
        documents = workcopy.documents(content, lang, copy)
        audiences = {d.id: d.audience for d in content.documents}
        book = rag_wiki.load_wiki(documents, lang, config.rag_lab_dir(), audiences)
        own_text = bool(copy.added or copy.appended)
        blocked = _okf_blocked(book, profile)
        if blocked is not None:
            raise SendRefused(blocked)
        try:
            return rag_okf.export_bundle(
                book, lang, profile, license=None if own_text else rag_okf.SHIPPED_LICENSE
            )
        except ValueError:
            raise SendRefused(Message("session.rag_lab.okf_empty")) from None

    def _rag_lab_pageindex(self, blocked: Message | None) -> dict[str, Any] | None:
        """V1.2 story 11: what the page's « Arbre » card shows: who wrote the tree read (the
        shipped rule, or the model of a rebuild), its nodes, the nodes stale against the work
        copy, the rebuild's measure, and why « Reconstruire » is not available now."""
        content = self._rag_content
        if content is None:
            return None
        lang = self._language
        documents = workcopy.documents(content, lang, workcopy.load(lang))
        tree = rag_pageindex.load_tree(documents, lang, config.rag_lab_dir())
        rebuilt = tree.rebuilt
        mark = (
            rag_lab._t("tree.mark_rebuilt", lang, model=rebuilt.model)
            if rebuilt is not None
            else rag_lab._t("tree.mark_shipped", lang)
        )
        return {
            "author": "rebuilt" if rebuilt is not None else "shipped",
            "method": "llm" if rebuilt is not None else rag_pageindex.HEURISTIC,
            "model": rebuilt.model if rebuilt is not None else rag_pageindex.HEURISTIC,
            "mark_text": mark,
            "nodes": len(tree.nodes),
            "stale": tree.stale,
            "tokens": rebuilt.tokens if rebuilt is not None else 0,
            "duration_ms": rebuilt.duration_ms if rebuilt is not None else 0,
            "summary_text": rag_lab._t(
                "tree.summary",
                lang,
                mark=mark,
                nodes=rag_lab.lang_int(len(tree.nodes), lang),
                stale=rag_lab.lang_int(tree.stale, lang),
            ),
            "measure_text": rag_lab._t(
                "tree.measure",
                lang,
                tokens=rag_lab.lang_int(rebuilt.tokens or 0, lang),
                duration=rag_lab.ms_text(rebuilt.duration_ms or 0, lang),
            )
            if rebuilt is not None
            else None,
            "rebuilt": rebuilt is not None,
            "rebuild_blocked_text": render(blocked, lang) if blocked else None,
            "error_text": tree.error,
        }

    def _rag_lab_unavailable(self) -> str | None:
        """Why no chain can run at all: the RAG brick's corpus and texts are unreadable."""
        if self._rag_content is None:
            return self._content_errors.get("rag") or Message("session.rag_lab.corpus_unreadable")
        return None

    def run_rag_lab(
        self, question: str, pipeline: rag_lab.Pipeline | None = None, graph_mode: str = "local"
    ) -> str:
        """Intention `rag_lab_run` (story 30, class b): accepted in `idle` only (a reason
        there, such as no model loaded, does not matter: the generation is then skipped, lot
        5c-3), switched to `rag_lab` under the lock in this call, then run on the worker;
        « Arrêter » (class c) stops it between two stages, passages or candidates, or during
        the generation's tokens. One chain per run (lot 5c-1), the
        shipped one when `pipeline` is `None`. A chain the workshop refuses: `SendRefused` with
        the reason, nothing emitted. Returns the run's id, `lab{n}`."""
        texts, error_text = self._rag_lab_content()
        if texts is None:
            raise SendRefused(error_text or Message("session.rag_lab.texts_unreadable"))
        unavailable = self._rag_lab_unavailable()
        if unavailable is not None:
            raise SendRefused(unavailable)
        catalog = self._rag_lab_catalog(texts)
        chain = pipeline or catalog.default
        seen = rag_user_docs.removals(self._owner_id)  # Q2: before they are read
        reason = rag_lab.validate_pipeline(chain, catalog) or self._user_corpus(chain)
        if reason is not None:
            raise SendRefused(reason)
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            previous = self.reason_text
            self._rag_labs += 1
            run_id = f"lab{self._rag_labs}"
            self._remember_generator(run_id, chain.corpus)  # V1.2 story 15
            cancel = self._cancel = CancelToken()
            user_run = _UserDocsRun(cancel, seen) if chain.corpus == "user" else None
            self._user_docs_run = user_run
            self.state, self.reason_text = "rag_lab", _RAG_LAB_FR
            history = tuple(self._rag_lab_asked[-rag_lab.HISTORY_MAX :])
            self._rag_lab_asked.append(question)
            del self._rag_lab_asked[: -rag_lab.HISTORY_MAX]
        self._emit_state()
        try:
            self._executor.submit(
                self._run_rag_lab,
                run_id,
                question,
                chain,
                texts,
                catalog,
                cancel,
                previous,
                history=history,
                graph_mode=graph_mode,  # V1.2 story 13: GraphRAG's mode, a choice of the page
                user_run=user_run,
            )
        except RuntimeError:  # the worker is closed: no erasure waits for a run never started
            self._user_docs_over()
            raise
        return run_id

    def _rag_lab_recent_catalog(self, texts: rag_lab.RagLabContent) -> rag_lab.Catalog:
        """The catalog read from the disk (index, model files, installed libraries) at most
        `RAG_LAB_CATALOG_TTL_S` ago: a chain edited field by field is checked without reading
        the disk again each time. A run reads it afresh."""
        now = time.monotonic()
        kept = self._rag_lab_catalog_kept
        with self._lock:
            read_for = (self._active, self._window)
        if (
            kept is not None
            and kept[1] is texts
            and now - kept[0] < RAG_LAB_CATALOG_TTL_S
            and self._rag_lab_catalog_for == read_for
        ):
            return kept[2]
        catalog = self._rag_lab_catalog(texts)
        self._rag_lab_catalog_kept = (now, texts, catalog)
        self._rag_lab_catalog_for = read_for
        return catalog

    def validate_rag_lab(self, pipeline: rag_lab.Pipeline) -> dict[str, Any]:
        """`POST /api/rag_lab/validate` (story 30, increment 4), read only: the reason the
        chain would be refused for, and the stage at fault, so that the page says it on the
        stage's line before « Lancer » (AD-1: the rules are the session's)."""
        texts, error_text = self._rag_lab_content()
        if texts is None:
            reason = error_text or Message("session.rag_lab.texts_unreadable")
            return {"valid": False, "refusals": [{"stage_id": None, "reason_text": reason}]}
        catalog = self._rag_lab_recent_catalog(texts)
        refusal = rag_lab.check_pipeline(pipeline, catalog)
        if refusal is None and (empty := self._user_corpus(pipeline)) is not None:
            refusal = render(empty, self._language), None
        refusals = [] if refusal is None else [{"stage_id": refusal[1], "reason_text": refusal[0]}]
        return {"valid": not refusals, "refusals": refusals}

    def _run_rag_lab(
        self,
        run_id: str,
        question: str,
        chain: rag_lab.Pipeline,
        texts: rag_lab.RagLabContent,
        catalog: rag_lab.Catalog,
        cancel: CancelToken,
        previous: str | None,
        update: tuple[workcopy.WorkCopy, workcopy.WorkCopy] | None = None,
        history: tuple[str, ...] = (),
        rebuild: str | None = None,
        graph_mode: str = "local",
        user_run: _UserDocsRun | None = None,
    ) -> None:
        """On the worker, in series with the turns and `_sync_rag`: a model the brick holds
        cannot be closed meanwhile. What the run loads is closed and freed at its end (AD-8),
        and the session goes back to `idle` with the reason it had."""
        loans = rag_lab.Loans(self._load_registry)
        lab_run: rag_lab.LabRun | None = None
        try:
            rag_set_aside.settle(self._language)  # one that was interrupted
            if update is not None:
                rag_set_aside.hold(self._language)  # before it writes from the changed corpus
            if chain.corpus == "user" and user_run is None:  # never Exemplia in their place
                raise RuntimeError("a chain on the user's documents without its run")
            deps = self._rag_lab_deps(
                texts, catalog, cancel, loans, history, graph_mode, update, chain.corpus
            )
            if user_run is not None:
                deps = self._user_docs_deps(deps, user_run)
            if rebuild:  # V1.2 story 11: the contexts, or PageIndex's summaries
                lab_run = rag_lab.RebuildRun(run_id, question, chain, deps, target=rebuild)
            elif update is None:
                lab_run = rag_lab.LabRun(run_id, question, chain, deps)
            else:
                lab_run = rag_lab.UpdateRun(run_id, question, chain, deps, *update)
                lab_run.keep = self._rag_lab_keep_copy
            loans.on_load = lab_run.loading  # S36
            lab_run.run()
        except Exception as exc:  # noqa: BLE001 - AD-16: the state still comes back
            with scoped(**self._rag_lab_scope(run_id, "rag_lab", brick=None)):
                self._error(
                    Message("session.rag_lab.interrupted"),
                    exc,
                    Message("session.llm_lab.back_to_idle"),
                )
            if lab_run is not None and not lab_run.ended:
                try:  # the page never stays « en cours »
                    lab_run.end("error", 0)
                except Exception:  # noqa: BLE001, S110 - the error above says it already
                    pass
        finally:
            if update is not None:  # its copy not kept, or empty again
                self._rag_lab_settle(run_id)
            with self._lock:  # V1.2 story 10: an update's prefix not kept is freed
                self._cag_pending = None
                if self._cag_cache is None or self._cag_cache.snapshot is None:
                    self._load_registry.release(RAG_LAB_CAG)  # no state held any more
            errors = loans.close()
            if chain.corpus == "user":
                self._user_docs_over()
            if errors:
                with scoped(**self._rag_lab_scope(run_id, "rag_lab", brick=None)):
                    self._error(
                        Message("session.rag_lab.close_failed.message"),
                        " ; ".join(str(e) for e in errors),
                        Message("session.rag_lab.close_failed.effect"),
                    )
            with self._lock:
                self._cancel = None
            self._set_state("idle", previous)

    def _rag_lab_settle(self, run_id: str) -> None:
        """`set_aside.settle` after an update; a file held open is said, and done again at the
        next run."""
        try:
            rag_set_aside.settle(self._language)
        except OSError as exc:
            with scoped(**self._rag_lab_scope(run_id, "rag_lab", brick=None)):
                self._error(
                    Message("session.rag_lab.interrupted"),
                    exc,
                    Message("session.llm_lab.back_to_idle"),
                )

    # ---------- V1.2 story 15 (CAP-11): the Evaluate tab's judges ----------

    MAX_RAG_JUDGED = 50  # the runs whose generator and verdicts the session keeps

    def _generator_family(self) -> tuple[str, str] | None:
        """The model that generates now, its label and its family (the publisher, as
        `catalog.publisher_for` says it); `None` without a model. Called under the lock."""
        if self._cloud is not None:
            label = self._cloud.model
            return label, rag_evaluation.family_of([], [label], self._language)
        if self._model_name is None or self._engine is None:
            return None
        arch = [self._caps.family] if self._caps is not None else []
        meta = [self._meta.architecture] if self._meta is not None else []
        label = self._model_name
        return label, rag_evaluation.family_of([*meta, *arch], [label], self._language)

    def _remember_generator(self, run_id: str, corpus: str = "shipped") -> None:
        """The generator of a run just started (the one `Generation` will call), bounded."""
        found = self._generator_family()
        if found is None:
            return
        self._rag_generators[run_id] = found
        if corpus == "user":
            self._rag_user_runs.add(run_id)
        if corpus == "user" or not workcopy.load(self._language).empty:
            self._rag_copy_runs.add(run_id)  # its passages are not for a cloud judge
        while len(self._rag_generators) > self.MAX_RAG_JUDGED:
            gone = self._rag_generators.popitem(last=False)[0]
            self._rag_copy_runs.discard(gone)
            self._rag_user_runs.discard(gone)

    def _keep_verdict(
        self, run_id: str, criterion: str, found: rag_evaluation.SessionVerdict
    ) -> None:
        with self._lock:
            by_criterion = self._rag_verdicts.setdefault(run_id, {})
            self._rag_verdicts.move_to_end(run_id)
            by_criterion.setdefault(criterion, {})[found.role] = found
            while len(self._rag_verdicts) > self.MAX_RAG_JUDGED:
                self._rag_verdicts.popitem(last=False)

    def _finops_spent(self) -> float:
        return float((session_spend(self.cfg.eur_per_usd) or {}).get("total_usd") or 0.0)

    def _finops_capped(self) -> tuple[bool, float]:
        """FinOps (CAP-4): whether the session's spend reached `max_session_usd`, and that
        cap; read by the RAG workshop and by the agent cases' run (V1.5 story 4)."""
        cap = self.cfg.max_session_usd
        return self._finops_spent() >= cap, cap

    def _rag_finops(self) -> dict[str, Any]:
        capped, cap = self._finops_capped()
        return {"max_session_usd": cap, "spent_usd": self._finops_spent(), "capped": capped}

    def _rag_judge_panel(self, generator: tuple[str, str] | None) -> dict[str, Any]:
        """The panel for a generator: at most one local judge (a GGUF file or a llama-server
        model of another publisher) and the cloud models, each admitted or set aside with its
        reason. Reads the disk and probes the loopback servers: asked when the page opens."""
        texts = rag_evaluation.load_evaluation(self._language).texts
        if generator is None:
            return {"generator": None, "local": [], "cloud": []}
        label, family = generator
        local = rag_evaluation.local_options(
            self._rag_judge_discover(), family, texts, self._language
        )
        cloud = rag_evaluation.cloud_options(
            self.cfg.cloud_models[0],
            family,
            lambda entry: config.cloud_key(entry) is not None,
            texts,
            self._language,
        )
        publisher = model_catalog.publisher_for([], [label], self._language)
        return {
            "generator": {"label": label, "family": family, "family_label": publisher.label_text},
            "local": [asdict(o) for o in local],
            "cloud": [asdict(o) for o in cloud],
        }

    def rag_lab_evaluation(
        self,
        live: Sequence[rag_evaluation.LiveRun] = (),
        *,
        with_panel: bool = False,
    ) -> dict[str, Any]:
        """`GET`/`POST /api/rag_lab/evaluation`: the tab's figures, the session's verdicts
        joined to the runs the page sends. No model is loaded and nothing leaves."""
        with self._lock:
            kept = {r: {c: dict(v) for c, v in by.items()} for r, by in self._rag_verdicts.items()}
            generator = self._generator_family()
            judging = self.state == "rag_lab"
            error = self._rag_judge_error
        body = rag_evaluation.listing(
            self._language,
            live=live,
            finops=self._rag_finops(),
            session_criteria=kept,
            panel=self._rag_judge_panel(generator) if with_panel else None,
        )
        return body | {"judging": judging, "judge_error": error}

    def judge_rag_lab_run(
        self,
        run: rag_evaluation.LiveRun,
        *,
        role: str,
        judge_id: str,
        criterion: str,
    ) -> str:
        """Intention `rag_lab_judge` (class b): one criterion of one finished run, by one
        judge of the panel, accepted in `idle` only, then run on the worker. A judge set
        aside, a cloud judge without a key or at the session's cap, a free question: a
        `SendRefused` with the reason, nothing sent. Returns the judgment's id."""
        content = rag_evaluation.load_evaluation(self._language)
        texts = content.texts
        panel_texts, live_texts = texts["panel"], texts["live"]
        question = next(
            (q for q in load_rag_questions(self._language) if q.id == run.question_id), None
        )
        if question is None:
            raise SendRefused(rag_lab.name_tabs(str(live_texts["none_text"]), self._language))
        if criterion not in rag_evaluation.CRITERIA or (criterion == "correct_refusal") != (
            question.type == "no_answer"
        ):
            raise SendRefused(str(texts["not_applicable_text"]))
        if not run.answer_text.strip():
            raise SendRefused(str(live_texts["no_answer_text"]))
        with self._lock:
            generator = self._rag_generators.get(run.run_id)
        if generator is None:
            raise SendRefused(str(panel_texts["no_generator_known_text"]))
        if run.run_id in self._rag_user_runs:  # no prepared question, whoever the judge
            raise SendRefused(Message("session.rag_lab.judge_user_docs"))
        family = generator[1]
        entry = candidate = None
        if role == "cloud":
            if run.run_id in self._rag_copy_runs:
                raise SendRefused(Message("session.rag_lab.judge_work_copy"))
            entry = self.cfg.cloud_model(judge_id)
            if entry is None:
                raise SendRefused(str(panel_texts["unknown_judge_id_text"]))
            (option,) = rag_evaluation.cloud_options(
                [entry], family, lambda e: config.cloud_key(e) is not None, texts, self._language
            )
            if option.reason:
                raise SendRefused(str(panel_texts["rejected_text"]).format(reason=option.reason))
            if not option.has_key:
                raise SendRefused(str(panel_texts["no_key_text"]))
            if session_cap_error(entry, self.cfg.max_session_usd) is not None:
                finops = self._rag_finops()
                raise SendRefused(
                    str(panel_texts["cap_text"]).format(
                        spent=f"{finops['spent_usd']:.2f} $",
                        cap=f"{finops['max_session_usd']:.2f} $",
                    )
                )
        elif role == "local":
            discovered = self._rag_judge_discover()
            options = rag_evaluation.local_options(discovered, family, texts, self._language)
            found = next((o for o in options if o.id == judge_id), None)
            if found is None:
                raise SendRefused(str(panel_texts["unknown_judge_id_text"]))
            if found.reason:
                raise SendRefused(str(panel_texts["rejected_text"]).format(reason=found.reason))
            candidate = next(
                (c for c in discovered if rag_evaluation.judge_key(c.ref or c.path) == judge_id),
                None,
            )
            if candidate is None:  # an option is built from a discovered model: defensive only
                raise SendRefused(str(panel_texts["unknown_judge_id_text"]))
        else:
            raise SendRefused(str(panel_texts["unknown_judge_id_text"]))
        with self._lock:
            if self.state != "idle":
                raise SendRefused(self._refusal_reason())
            previous = self.reason_text
            self._rag_judgments += 1
            judgment_id = f"judge{self._rag_judgments}"
            self._rag_judge_error = None
            cancel = self._cancel = CancelToken()
            self.state, self.reason_text = "rag_lab", _RAG_LAB_FR
        self._emit_state()
        self._executor.submit(
            self._run_rag_judge,
            judgment_id,
            run,
            question,
            role,
            entry,
            candidate,
            criterion,
            content,
            cancel,
            previous,
        )
        return judgment_id

    def _run_rag_judge(
        self,
        judgment_id: str,
        run: rag_evaluation.LiveRun,
        question: Any,
        role: str,
        entry: CloudModel | None,
        candidate: Any,
        criterion: str,
        content: rag_evaluation.EvaluationContent,
        cancel: CancelToken,
        previous: str | None,
    ) -> None:
        """On the worker. The judge's own call, apart from the run's: its events are not the
        run's, and nothing of it enters the workshop's runs. The local engine is closed and
        leaves the registry at the end (AD-8); a failure is said in the tab, not retried."""
        texts = content.texts
        context = [i.text for s in run.stages if s.kind == "context" for i in s.items]
        case = rag_evaluation.Case(
            question.question_text, run.answer_text, context, question.expected_answer_text
        )
        slot = False
        try:
            if entry is not None:
                judge: rag_evaluation.Judge = _CloudJudge(self, entry, judgment_id, cancel)
                label = entry.model
            else:
                label = candidate.name or Path(candidate.path or candidate.ref).stem
                judge = _LocalJudge(self, candidate, judgment_id, cancel, label)
                slot = True
            verdict = rag_evaluation.judge_case(judge, criterion, case, texts)
            self._keep_verdict(
                run.run_id,
                criterion,
                rag_evaluation.SessionVerdict(role, label, verdict.verdict, verdict.why_text),
            )
        except (ProviderError, ValueRefused, SendRefused, OSError, ValueError, RuntimeError) as exc:
            with self._lock:
                self._rag_judge_error = str(texts["live"]["failed_text"]).format(
                    reason=self._judge_failure_text(exc)
                )
        except Exception as exc:  # noqa: BLE001 - AD-16: the state still comes back
            with scoped(**self._rag_lab_scope(judgment_id, "rag_lab.judge", brick=None)):
                self._error(
                    Message("session.rag_lab.interrupted"),
                    exc,
                    Message("session.llm_lab.back_to_idle"),
                )
            with self._lock:
                self._rag_judge_error = str(texts["live"]["failed_text"]).format(
                    reason=type(exc).__name__
                )
        finally:
            if slot:
                self._load_registry.release(RAG_LAB_JUDGE)
            with self._lock:
                self._cancel = None
            self._set_state("idle", previous)

    def _judge_failure_text(self, exc: BaseException) -> str:
        """Why a judgment failed, in the session's language (a provider's refusal, a memory
        refusal, the engine's error)."""
        for attr in ("message_text", "reason_text"):
            found = getattr(exc, attr, None)
            if found:
                return render(found, self._language)
        return (
            render(exc, self._language)
            if isinstance(exc, KeyedError)
            else str(exc) or type(exc).__name__
        )

    def _judge_messages(self, prompt: str) -> list[dict[str, Any]]:
        return [{"role": "user", "content": [Part(SegmentKind.USER_MESSAGE, prompt)]}]

    def _declared_rag_download(self) -> dict[str, str] | None:
        """J6 (D1 A): the workshop's « declared » option downloads `[rag.embedding]`'s model."""
        declared, active, content = self._declared_rag_model, self._rag_model, self._rag_content
        if declared is None or (
            self._rag_blocked is None and (active is None or declared.id == active.id)
        ):
            return self._rag_offers()["download"]
        if content is None or "rag" in self._content_errors:
            return None
        return active_models.download_offer(declared, content.download_label_text, RAG_TARGET)

    def _rag_lab_deps(
        self,
        texts: rag_lab.RagLabContent,
        catalog: rag_lab.Catalog,
        cancel: CancelToken,
        loans: rag_lab.Loans,
        history: tuple[str, ...] = (),
        graph_mode: str = "local",
        update: tuple[workcopy.WorkCopy, workcopy.WorkCopy] | None = None,
        corpus: str = "shipped",
    ) -> rag_lab.LabDeps:
        """What a run of the workshop (a chain, or the measure of an update) is given."""
        # An update's text is not saved yet: its copy after the operation counts too.
        work_copy = workcopy.load(self._language)
        changed = not work_copy.empty or (update is not None and not update[1].empty)
        own = "work_copy"
        if corpus == "user":  # Q2: « Mes documents » stay here as a changed copy does
            changed, own = True, "user_docs"
        content = self._rag_content
        model = self._declared_rag_model  # J6 (D1 A): the toml's model and its shipped index
        index_error = None
        if model is not None and content is not None:
            index_error = self._rag_index_state(model, content)[1]
        assert content is not None  # checked when the intention was accepted
        return rag_lab.LabDeps(
            content=content,
            texts=texts,
            catalog=catalog,
            shipped_chunk_max_chars=self.cfg.rag_chunk_max_chars,
            brick_index=self.cfg.rag_index_path(self._language),
            brick_index_error=index_error,
            lab_dir=config.rag_lab_dir(),
            embedder=lambda option: self._rag_lab_embedder(option, loans),
            identity=self._rag_lab_identity,
            importer=self._rag_lab_import,
            reranker=lambda option: self._rag_lab_reranker(option, loans),
            cancelled=lambda: cancel.cancelled,
            emit=self._rag_lab_emit,
            rss=self._rss_now,
            lang=self._language,
            generator=lambda ask: self._rag_lab_ask(ask, cancel, changed, own),
            corpus_stays_here=changed and self._cloud is not None,
            # V1.2 story 3 (CAP-8): the embedding, reranking and indexing run in this process.
            meter=lambda: self._local_meter.start(machine=False),
            estimate_tokens=lambda t: config.estimate_tokens(t, self.cfg.chars_per_token),
            # The chain reads the work copy while it differs from the shipped corpus.
            work_copy=work_copy,
            history=history,
            # V1.2 story 7 (CAP-5): the compressor the Compression card holds (borrowed), its
            # threshold, and the prompt's parts (the generation's own function).
            compressor=lambda: self._rag_lab_compressor(changed, own),
            compression_min_chars=self.cfg.compression_min_chars,
            prompt_parts=self._rag_lab_prompt_parts,
            # V1.2 story 10: the window a whole corpus fits in, and the update's prefix.
            window=self._window,
            cag=lambda context_text, question: self._rag_lab_cag_update(
                context_text, question, cancel
            ),
            # V1.2 story 11: the final prompt's reserve, and the engine's state saved once
            # around the agent's rounds and the descent's levels.
            reserve=self._reserve_of(self.build_turn_state()),
            model_scope=self._rag_lab_hold,
            # V1.2 story 8 (CAP-6): System One's classifier, the decision API and its models.
            classifier=lambda: self._rag_lab_classifier(loans),
            decision_api=self._rag_lab_decision_api,
            decision_models=self.cfg.rag_lab_decision_models,
            # V1.2 story 13: GraphRAG's mode, and its graph from the session's cache.
            graph_mode=graph_mode,
            graph=self._rag_lab_graph,
            raptor=self._rag_lab_raptor,  # V1.2 story 12: RAPTOR's tree, from the cache
        )

    @contextmanager
    def _rag_lab_hold(self) -> Iterator[None]:
        """V1.2 story 11: a stage's several calls of the local model (the agent's rounds, the
        descent's levels, the summaries rewritten) under one copy of the main context's engine
        state, as `_rag_lab_generate` makes around one call: saved before the first, put back
        after the last (a cloud model has none). Nested: the outer frame holds it."""
        with self._lock:
            local, held = self._cloud is None and self._engine is not None, self._rag_lab_held
        if held or not local:
            yield
            return
        saved = self._save_main_state()
        self._rag_lab_held = True
        try:
            yield
        finally:
            self._rag_lab_held = False
            self._lab_restore(saved, "rag_lab")

    def _rag_lab_keep_copy(self, copy: workcopy.WorkCopy) -> None:
        """An update measured `ok`: the copy saved; V1.2 story 10, the prefix it rebuilt
        becomes the CAG entry (the chain reads this copy next: its next run is warm)."""
        workcopy.save(copy, self._language)
        # V1.2 story 13: a deleted document's evidence leaves the rebuilt graph (story 18).
        rag_graph.forget(self._language, list(copy.deleted), config.rag_lab_dir())
        # V1.2 story 12: and its passages leave RAPTOR's rebuilt tree, the summaries emptied.
        rag_raptor.forget(self._language, list(copy.deleted), config.rag_lab_dir())
        # V1.2 story 14: and its pages leave the rebuilt wiki, whatever the chain's Context.
        rag_wiki.forget(self._language, list(copy.deleted), config.rag_lab_dir())
        with self._lock:
            if self._cag_pending is not None:
                self._cag_cache, self._cag_pending = self._cag_pending, None

    # ---------- V1.2 story 8 (CAP-6): System One's decision layer ----------

    def _decision_missing(self) -> Message:
        return self._install_broken.get("decision") or Message(
            "session.rag_lab.decision_extra", extra="decision"
        )

    def _rag_lab_decision_states(
        self, texts: rag_lab.RagLabContent, options: dict[tuple[str, str], rag_lab.OptionState]
    ) -> None:
        """The local classifier's options (the extra, its files, « Télécharger »), the local
        filter named after the brick's reranker, and the cloud options greyed without a key."""
        model, why = self.cfg.rag_lab_decision_classifier
        for kind in ("router", "grounding_check"):
            state = options[(kind, "local")]
            if model is None:
                state.available, state.reason_text = False, why
                continue
            state.label_text = model.label_text
            if self._extra_missing("decision"):
                state.available = False
                state.reason_text = self._decision_missing()
            absent = self._rag_lab_decision_absent(model)
            if absent is not None and state.available:
                state.available, state.reason_text = False, absent
            state.download = self._rag_lab_decision_download(texts, model)
        sieve = options[("passage_filter", "local")]
        if self._declared_rerank_model is not None:
            sieve.label_text = self._t(
                "session.rag_lab.filter_label", model=self._declared_rerank_model.label_text
            )
        sieve.note_text, sieve.download = self._declared_rerank_offers()
        has_key = self._decision_key() is not None
        models = self.cfg.rag_lab_decision_models
        for kind, role in (
            ("router", "router"),
            ("passage_filter", "filter"),
            ("grounding_check", "grounding"),
        ):
            state = options[(kind, "cloud")]
            state.label_text = self._t("session.rag_lab.decision_cloud_label", model=models[role])
            if not has_key:
                state.available = False
                state.reason_text = Message(
                    "session.rag_lab.decision_no_key", env=rag_decision.KEY_ENV
                )

    @staticmethod
    def _rag_lab_decision_absent(model: config.DecisionModel) -> Message | None:
        missing = download_module.missing_files(model.files, config.models_dir())
        if not missing:
            return None
        files = ", ".join(PurePosixPath(f.path).as_posix() for f in missing)
        return Message(
            "session.rag_lab.lab_decision_absent",
            files=files,
            folder=config.shown_path(config.models_dir()),
        )

    @staticmethod
    def _rag_lab_decision_download(
        texts: rag_lab.RagLabContent, model: config.DecisionModel
    ) -> dict[str, str] | None:
        missing = download_module.missing_files(model.files, config.models_dir())
        if not missing:
            return None
        size_mb = max(1, round(sum(f.size for f in missing) / 1_000_000))
        return {
            "target": f"rag_lab_decision:{model.id}",
            "label_text": texts.download_label_text.format(size_mb=size_mb),
        }

    def _rag_lab_classifier(self, loans: rag_lab.Loans) -> rag_lab.Lent:
        """System One's classifier, loaded for the run in its own slot, within the budget,
        its files' sha256 checked; closed at the run's end. Missing (extra, files): skipped."""
        model, why = self.cfg.rag_lab_decision_classifier
        if model is None:
            raise rag_lab.StageSkipped(why)
        if self._extra_missing("decision"):
            raise rag_lab.StageSkipped(self._decision_missing())
        dest = config.models_dir()

        def open_model() -> Any:
            for f in model.files:
                if f.sha256 and rag_lab.file_digest(dest / f.path) != f.sha256.lower():
                    raise ValueRefused(
                        "session.rag.sha256",
                        path=dest / f.path,
                        section="[rag_lab.decision.classifier]",
                    )
            return self._decision_classifier_factory(model)

        return loans.lend(
            borrowed=None,
            label_text=model.label_text,
            noun_text=Message("session.rag_lab.noun.decision"),
            unavailable_text=self._rag_lab_decision_absent(model),
            cost=self._load_registry.component_cost(
                model.measured_rss_mb, [f.size for f in model.files]
            ),
            slot=f"rag_lab.decision.{model.id}",
            open_model=open_model,
            soft=True,
        )

    def _rag_lab_decision_api(self) -> tuple[Any, Any]:
        """The decision API for a run, or why there is none (no key). Each call is refused
        once `[finops] max_session_usd` is reached, and its cost joins the session's spend."""
        key = self._decision_key()
        if key is None:
            return None, Message("session.rag_lab.decision_no_key", env=rag_decision.KEY_ENV)
        from harness_lab.net.factory import create_client  # the traced client (AD-15)

        http = create_client(
            timeout=rag_decision.REQUEST_TIMEOUT_S, transport=self._decision_transport
        )
        api = rag_decision.DecisionApi(key, http=http)
        return rag_decision.CappedApi(api, self._decision_cap_refusal, self._decision_spent), None

    def _decision_cap_refusal(self) -> Message | None:
        cap = self.cfg.max_session_usd
        if cap is None:
            return None
        spent = float((session_spend(self.cfg.eur_per_usd) or {}).get("total_usd") or 0.0)
        if spent < cap:
            return None
        return Message(
            "session.rag_lab.decision_capped", spent=f"{spent:.2f} $", cap=f"{cap:.2f} $"
        )

    def _decision_spent(self, answer: rag_decision.ApiAnswer) -> None:
        if answer.cost_usd is None:
            return
        journal = self._journal()
        record_spend(
            CallCost(answer.cost_usd, 0.0, "api"),
            self.cfg.eur_per_usd,
            lambda spend: journal.emit("consumption_updated", spend),
            # U5: a paid call EcoLogits knows nothing of: counted as not measured, never as 0.
            impact=Impact(
                greenops.ECOLOGITS,
                Message(
                    "greenops.cloud.not_matched",
                    model=answer.model_returned or rag_decision.ALLOWED_HOSTS[0],
                ),
            ),
            hosting="network",
            duration_ms=answer.latency_ms,
            lang=self._language,
        )

    def _rag_lab_compressor(
        self, corpus_changed: bool = False, own: str = "work_copy"
    ) -> tuple[Compressor | None, Message | str | None]:
        """V1.2 story 7: the compressor the Compression card loaded, to borrow for a run (the
        workshop neither loads nor closes it), else why there is none: `_compression_unavailable`
        (Headroom missing, loading, a failed load), or the card is not active. `corpus_changed`:
        one that reads with the active model (« résumé ») is refused when it is a cloud one, as
        `_rag_lab_ask` does."""
        with self._lock:
            compressor, cloud = self._compressor, self._cloud
        if compressor is not None:
            if corpus_changed and cloud is not None and getattr(compressor, "uses_engine", False):
                return None, Message(f"session.rag_lab.compress_{own}")
            return compressor, None
        return None, self._compression_unavailable() or Message(
            "session.rag_lab.compress_not_wanted"
        )

    def _rag_lab_messages(
        self, state: TurnState, context_text: str, question: str, instruction: str | None = None
    ) -> tuple[list[dict[str, Any]], bool]:
        """The messages the workshop's generation sends, and whether there is a system part:
        the system prompt brick's text as a turn would send it (custom or default; nothing when
        the brick is off), or the instruction of a short task, then one user message, the
        context the chain built (its introduction and its excerpts, when there is one) and the
        question. One function for the generation and for the Context step's preview."""
        system = instruction is not None or (
            "system_prompt" in state.effective and bool(state.system_prompt)
        )
        messages: list[dict[str, Any]] = []
        if system:
            prompt = Part(
                SegmentKind.SYSTEM_PROMPT,
                instruction if instruction is not None else state.system_prompt,
                "system_prompt",
                "system_prompt.prompt",
            )
            messages.append({"role": "system", "content": [prompt]})
        user = [Part(SegmentKind.USER_MESSAGE, question)]
        if context_text:  # its introduction and its excerpts, before the question
            user.insert(0, Part(SegmentKind.RAG_EXCERPT, context_text, "rag", "rag.retriever"))
        messages.append({"role": "user", "content": user})
        return messages, system

    def _rag_lab_prompt_parts(self, context_text: str, question: str) -> list[tuple[str, str]]:
        """V1.2 story 7: the parts of the prompt the generation would send for this context and
        this question, `(kind, text)` in the order sent (`system`, `context`, `question`)."""
        messages, _ = self._rag_lab_messages(self.build_turn_state(), context_text, question)
        kinds = {
            SegmentKind.SYSTEM_PROMPT: "system",
            SegmentKind.RAG_EXCERPT: "context",
            SegmentKind.USER_MESSAGE: "question",
        }
        return [(kinds[part.kind], part.text) for m in messages for part in m["content"]]

    def _rag_lab_emit(
        self, kind: str, payload: dict[str, Any], step_id: str, component: str
    ) -> None:
        model = PAYLOAD_MODELS[kind]
        # Lot 5c-3: the generation's progress is emitted during the model's call, never
        # under its `origin`.
        if kind == "rag_lab_run_ended":  # V1.2 story 16 (CAP-12): the run's tree of steps
            payload = payload | {"steps": self._rag_lab_steps(payload)}
        with scoped(**self._rag_lab_scope(step_id, component), origin=None):
            payload = in_language(payload, self._language)
            self._journal().emit(kind, model.model_validate(payload).model_dump(mode="json"))

    def _rag_lab_model_info(self) -> dict[str, Any]:
        """V1.2 story 16: the run's model as its calls name it in the tree and the export:
        its id, label and provider (`llama_cpp` for a local one, the entry's for a cloud)."""
        model = self.active_model() or {}
        cloud = self._cloud
        return {
            "id": cloud.model if cloud is not None else model.get("id"),
            "label": model.get("label"),
            "provider": cloud.provider if cloud is not None else "llama_cpp",
        }

    def _rag_lab_steps(self, ended: dict[str, Any]) -> dict[str, Any] | None:
        """V1.2 story 16 (CAP-12): the tree of the run that ends, from its events in the
        journal (`trace/tree.py`), before its `rag_lab_run_ended` is emitted."""
        try:
            events = trace_tree.run_events(self._journal().all_events(), ended["run_id"])
            tree = trace_tree.build(
                events, ended["run_id"], model=self._rag_lab_model_info(), ended=(ended, now_iso())
            )
        except Exception:  # noqa: BLE001 - AD-16: a tree that cannot be read is left out
            _log.warning("rag_lab: tree of run %s left out", ended.get("run_id"), exc_info=True)
            return None
        return tree.model_dump(mode="json") if tree is not None else None

    def rag_lab_otel(self) -> dict[str, Any]:
        """V1.2 story 16 (CAP-12): what the export button needs: the extra installed or why
        not, the collector's URL (`None`: unset, nothing leaves), and whether the texts go."""
        missing = self._install_broken.get("otel") or trace_otel.missing()
        endpoint = self.cfg.otel_endpoint
        reason = missing or (None if endpoint else Message("rag_lab.otel.unset"))
        return {
            "available": missing is None,
            "endpoint": endpoint,
            "capture_content": self.cfg.otel_capture_content,
            "ready": reason is None,
            "reason_text": reason,
            "install": None if missing is None else self._install_offer("otel"),  # S13
        }

    def export_rag_lab_otel(self, run_id: str) -> dict[str, Any]:
        """`POST /api/rag_lab/otel/export` (V1.2 story 16, CAP-12): the tree of a finished run
        sent as OTLP spans to `[otel] endpoint`, through the factory (AD-15). Refused
        (`SendRefused`) without the extra, without a URL or without that run; a collector that
        cannot be reached or refuses raises `trace_otel.ExportFailed`."""
        status = self.rag_lab_otel()
        if not status["ready"]:
            raise SendRefused(status["reason_text"])
        events = trace_tree.run_events(self._journal().all_events(), run_id)
        if not events or events[-1].kind != "rag_lab_run_ended":
            raise SendRefused(Message("rag_lab.otel.no_run"))
        # Q2: the texts of a run on « Mes documents » never leave, whatever the setting.
        private = events[0].payload.get("corpus") == "user"
        texts = trace_tree.Texts() if self.cfg.otel_capture_content and not private else None
        tree = trace_tree.build(events, run_id, model=self._rag_lab_model_info(), texts=texts)
        if tree is None:
            raise SendRefused(Message("rag_lab.otel.no_run"))
        body, count = trace_otel.encode(tree, texts, service_version=__version__)
        with scoped(**self._rag_lab_scope(run_id, "rag_lab.otel", brick=None), origin="otel"):
            trace_otel.send(body, status["endpoint"], self.cfg.otel_auth_env)
        return {"run_id": run_id, "spans": count, "endpoint": status["endpoint"]}

    def export_turn_otel(self, turn_id: str) -> dict[str, Any]:
        """`POST /api/otel/turn/export` (E-03): a finished turn of the main conversation sent
        as OTLP spans (`invoke_agent`, `chat`, `execute_tool`), as the workshop's run is: same
        endpoint, same content switch, same sender (AD-15). Only on request; refused
        (`SendRefused`) without the extra, without a URL or without that finished turn."""
        status = self.rag_lab_otel()
        if not status["ready"]:
            raise SendRefused(status["reason_text"])
        events = trace_otel.turn_events(self._journal().all_events(), turn_id)
        if not events:
            raise SendRefused(Message("rag_lab.otel.no_turn"))
        body, count = trace_otel.encode_turn(
            events,
            model=trace_otel.turn_model(events[0].payload.get("active_model")),
            capture_content=self.cfg.otel_capture_content,
            service_version=__version__,
        )
        with scoped(turn_id=turn_id, context_id="main", origin="otel"):
            trace_otel.send(body, status["endpoint"], self.cfg.otel_auth_env)
        return {"turn_id": turn_id, "spans": count, "endpoint": status["endpoint"]}

    def _rag_lab_ask(
        self,
        ask: rag_lab.GenerationAsk,
        cancel: CancelToken,
        corpus_changed: bool,
        own: str = "work_copy",
    ) -> rag_lab.Generated:
        """Every model call of a run goes through here. A cloud model only receives the shipped
        fictitious corpus (V1.2's SPEC): while the run's corpus is changed (the work copy may
        hold the user's own text; Q2: `own` « user_docs », « Mes documents »), a call to it is
        skipped, except the question alone."""
        cloud = ask.model is not None or self._cloud is not None  # `model`: a declared cloud one
        if cloud and corpus_changed and not ask.question_only:
            raise rag_lab.StageSkipped(Message(f"rag_lab.generation.{own}"))
        return self._rag_lab_generate(ask, cancel)

    def _rag_lab_generate(
        self, ask: rag_lab.GenerationAsk, cancel: CancelToken
    ) -> rag_lab.Generated:
        """Lot 5c-3: the Generation stage of the RAG workshop, by the active model. Sent: the
        system prompt brick's text as a turn would send it (custom or default; nothing when
        the brick is off: neither the global memory nor the skills, whose meta-tools the
        workshop does not offer), then one user message, the context the chain built and the
        question. Within a turn's bounds: its output reserve and its reasoning budget. Local:
        `_call_model` (its `model_*` events, CodeCarbon, the session's footprint), the main
        context's engine state saved around it (`rag_lab` names a cache it could not keep).
        Cloud: `_lab_cloud_call`, `run_call` directly (the session's spend, neither the gauge
        nor the ratio). Scope `rag_lab`, the stage's step, no turn, no brick (a model's error
        is not the RAG brick's). Raises `StageSkipped` without a model."""
        with self._lock:
            engine, caps, cloud, window = self._engine, self._caps, self._cloud, self._window
        state = self.build_turn_state()
        reasons, reserve = self._reasoning_on(state), self._reserve_of(state)
        # Story 16.9 (CAP-7): a declared cloud model chosen in the stage answers, its own
        # adapter opened for this call only; the session's model does not change.
        chosen = next((e for e in self.cfg.cloud_models[0] if f"model:{e.id}" == ask.model), None)
        key = config.cloud_key(chosen) if chosen is not None else None
        if ask.model is not None:
            if chosen is None:  # no longer declared since the catalog
                raise rag_lab.StageSkipped(Message("rag_lab.generation.no_model"))
            if key is None:  # its key removed since the catalog: the model bar's reason
                content = self._cloud_content or self._localized(load_cloud_content)
                raise rag_lab.StageSkipped(fill(content.no_key_text, chosen, content))
            cloud = chosen
            reasons = "reasoning" in state.effective or cloud_capabilities(chosen).reasoning_always
            reserve = output_reserve(reasons)
        elif engine is None or caps is None:
            raise rag_lab.StageSkipped(Message("rag_lab.generation.no_model"))
        instructed = ask.instruction is not None
        if instructed:  # V1.2 story 5: a short task, its own instruction, no reasoning
            reasons, reserve = False, min(reserve, ask.reserve or reserve)
        messages, system = self._rag_lab_messages(
            state, ask.context_text, ask.question, ask.instruction
        )
        model = {"label": chosen.model} if chosen is not None else self.active_model()
        produced = 0

        def token(*_: Any) -> None:
            nonlocal produced
            produced += 1
            ask.progress(min(produced, reserve), reserve)

        step_id = ask.step_id
        scope = self._rag_lab_scope(step_id, "rag_lab.generation", brick=None)
        # V1.2 story 16 (CAP-12): a model call is traced on its stage's step, which holds it.
        scope |= {"call_id": step_id, "parent_step": step_id}
        with scoped(**scope, origin="model"):
            rendered: RenderedContext | RenderedChat
            if cloud is None:
                assert engine is not None and caps is not None  # checked above
                rendered = self._rag_lab_render(engine, caps, messages, step_id, reasons)
                text, tokens, exact = rendered.prompt, len(rendered.ids), True
            else:
                content = self._cloud_content or self._localized(load_cloud_content)
                rendered = render_chat_body(
                    messages,
                    None,
                    call_id=step_id,
                    fields=chat_fields(cloud, reserve, reasoning=reasons),
                    markers=self.cfg.cloud_markers,
                    estimate=lambda t: config.estimate_tokens(t, self.cfg.chars_per_token),
                    provider_label_text=content.provider_segment_text,
                    lang=self._language,
                    api=cloud.api,
                )
                text, tokens, exact = rendered.body, rendered.raw_total, False
            got = rag_lab.Generated(
                model_label=model["label"] if model is not None else "",
                prompt_text=text,
                prompt_tokens=tokens,
                exact=exact,
                window=window,
                reserve=reserve,
                system_prompt=system,
            )
            if tokens > window - reserve:  # AD-9: nothing leaves
                got.status = "too_long"
                return got
            journal = self._journal()
            mark = journal.last_seq()
            ask.progress(0, reserve)  # the prompt being read: « 0 / 1 024 tokens »
            cag: tuple[rag_lab.CagPrefix, bool, bool] | None = None
            if cloud is None:
                # V1.2 story 11: a stage that holds the state (`_rag_lab_hold`) saved it once.
                held = self._rag_lab_held
                saved = None if held else self._save_main_state()
                try:
                    if ask.cached_prefix:  # V1.2 story 10: within the main context's copy
                        assert isinstance(rendered, RenderedContext)
                        cag = self._cag_prepare(engine, rendered, ask, cancel)
                    if cag is not None and cag[0].status == "error":
                        # The prefix stopped or failed: no generation behind it (it would
                        # meet the same engine, or a cancel already asked).
                        got.status = "cancelled" if cancel.cancelled else "error"
                        got.error_text = cag[0].reason_text
                    else:
                        out = self._call_model(
                            rendered, cancel, (), reserve, reasons, on_token=token
                        )
                        got.status = out.status
                        if out.status == "error":
                            got.error_text = out.message_text or None
                except Exception as exc:  # noqa: BLE001 - AD-16: the stage says it, prompt kept
                    got.status = "error"
                    got.error_text = Message(
                        "rag_lab.stage.failed",
                        error=type(exc).__name__,
                        cause=rag_index.exception_text(exc, self._language),
                    )
                    self._error(got.error_text, exc, Message("session.rag_lab.generation_stops"))
                finally:
                    if not held:
                        self._lab_restore(saved, "rag_lab")
            else:
                failed: dict[str, Any] = {}
                trace = self._sampling_trace(None, reasons)
                own = self._cloud_factory(chosen, key) if chosen is not None else None
                try:
                    got.status = self._lab_cloud_call(
                        rendered,
                        cancel,
                        cloud,
                        tokens,
                        trace,
                        token,
                        failed,
                        step_id,
                        effect=Message("session.rag_lab.generation_stops"),
                        engine=own,
                    )
                finally:
                    if own is not None:
                        own.close()
                got.error_text = failed.get("message_text")
            call = next(
                (
                    e.payload
                    for e in reversed(journal.events_since(mark))
                    if e.kind == "model_call_ended" and e.step_id == step_id
                ),
                None,
            )
            if call is not None:
                got.answer_text = call.get("text") or ""
                got.output_tokens = int(call.get("output_tokens") or 0)
                # V1.2 story 3 (CAP-8): what the call measured of itself.
                got.duration_ms = call.get("duration_ms")
                priced = call.get("cost_in_usd") is not None or call.get("cost_out_usd") is not None
                if priced:
                    got.cost_usd = float(call.get("cost_in_usd") or 0) + float(
                        call.get("cost_out_usd") or 0
                    )
                elif cloud is None:
                    got.cost_usd = 0.0  # a local model bills nothing
                if call.get("energy_wh_min") is not None and call.get("gco2e_min") is not None:
                    got.impact = Impact(
                        str(call.get("impact_method") or ""),
                        None,
                        call["energy_wh_min"],
                        call.get("energy_wh_max", call["energy_wh_min"]),
                        call["gco2e_min"],
                        call.get("gco2e_max", call["gco2e_min"]),
                    )
            else:
                got.output_tokens = produced
            if ask.cached_prefix and cloud is None and cag is None:
                # Local, but the CAG's preparation raised: the stage's error says it.
                failed = got.error_text or Message("rag_lab.stage.stopped")
                got.prefix = rag_lab.CagPrefix("error", reason_text=failed)
            elif ask.cached_prefix:
                self._cag_reading(got, cag, call)
            return got

    def _rag_lab_render(
        self, engine: Engine, caps: Capabilities, messages: list, step_id: str, reasons: bool
    ) -> RenderedContext:
        """The workshop's messages rendered for the local engine, as the generation sends them."""
        meta = engine.metadata()
        template_vars: dict[str, Any] = {}
        if caps.reasoning_variable:
            template_vars[caps.reasoning_variable] = reasons
        return render_context(
            engine,
            caps.chat_template or "",
            messages,
            call_id=step_id,
            special_tokens=meta.special_tokens,
            bos_token=meta.bos_token,
            eos_token=meta.eos_token,
            add_generation_prompt=True,
            **template_vars,
            lang=self._language,
        )

    # ---------- V1.2 story 10: the CAG's prefix, kept in the model's memory ----------

    def _cag_drop(self) -> None:
        """The CAG entry deleted, its state freed (nothing else references it)."""
        with self._lock:
            self._cag_forget()

    def _cag_drop_private(self) -> None:
        """Q2: the CAG entry deleted when its prefix holds « Mes documents »; Exemplia's stays."""
        with self._lock:
            if self._cag_cache is not None and self._cag_cache.private:
                self._cag_forget()

    def _cag_forget(self) -> None:
        """Under `self._lock`: the entry and the update's pending one deleted, their state's
        grant released from the budget (`LoadRegistry`, slot `rag_lab.cag`)."""
        self._cag_cache = self._cag_pending = None
        self._load_registry.release(RAG_LAB_CAG)

    def _cag_grant(self, size: int) -> None:
        """A CAG state kept (`size` bytes, in HarnessLab's memory): held by the budget's slot
        `rag_lab.cag` until `_cag_forget`, so that what loads next is checked with it."""
        self._load_registry.grant(
            self._t("session.rag_lab.cag_label"), size, RAG_LAB_CAG, share=size
        )

    @staticmethod
    def _cag_prefix_ids(engine: Engine, rendered: RenderedContext, question: str) -> list[int]:
        """The prefix of the prompt sent, in tokens: the text rendered up to the question, back
        to its last end of line, tokenized, and the ids sent as long as they agree with it. An
        exact prefix of `rendered.ids` by construction, whatever the tokenizer merges."""
        prompt, wanted = rendered.prompt, question.strip()
        at = prompt.rfind(wanted) if wanted else -1
        cut = prompt.rfind("\n", 0, at if at >= 0 else len(prompt)) + 1
        if cut <= 0:
            return []
        return list(rendered.ids[: common_prefix_len(engine.tokenize(prompt[:cut]), rendered.ids)])

    def _cag_key(self, prefix_ids: Sequence[int]) -> str:
        """The entry's key: the prefix's ids, the active model, the effective window."""
        with self._lock:
            active, window = self._active, self._window
        model = f"{active.kind}:{active.ref}" if active is not None else ""
        digest = hashlib.sha256(",".join(map(str, prefix_ids)).encode("ascii")).hexdigest()
        return f"{digest}|{model}|{window}"

    def _cag_memory_refusal(self, prefix_tokens: int) -> Message | None:
        """Before a prefix is built on an engine with a state: what the session will hold
        during the call (the CAG state and the main context's copy, `_kv_per_token` × their
        tokens) checked against the budget (`LoadRegistry`, slot `rag_lab.cag`); `None` when
        it fits, or when the KV's bytes per token cannot be read (the check after the
        `snapshot` then applies alone)."""
        with self._lock:
            active, main = self._active, self._main_cache
        try:
            per_token = self._kv_per_token(active) if active is not None else None
        except Exception:  # noqa: BLE001 - unreadable: no estimate
            per_token = None
        if not per_token:
            return None
        estimate = per_token * (prefix_tokens + len(main or []))
        label = Message("session.rag_lab.cag_label")
        refusal = self._load_registry.check_component(label, estimate, RAG_LAB_CAG)
        if refusal is None:
            return None
        return Message("session.rag_lab.cag_memory", reason=refusal)

    def _cag_build(
        self,
        engine: Engine,
        prefix_ids: list[int],
        key: str,
        cancel: CancelToken,
        phase: str,
        on_start: Callable[[], None] | None = None,
    ) -> tuple[rag_lab.CagPrefix, _CagEntry | None]:
        """The prefix evaluated from an emptied memory (`engine.clear_cache`, never the
        session's, which would touch the main context): by `prefill` then `snapshot` on an
        engine with a state, by a one-token warm-up call on a server; measured in `phase`.
        Memory: estimated first (refused: nothing built), the RSS checked after the `snapshot`
        (over the budget: the state dropped at once), a failed `snapshot` (`MemoryError`
        included) caught. Returns what to say of it, and the entry to keep (`None`: none)."""
        n = len(prefix_ids)
        stateful = _engine_cached_ids(engine) is not None
        refusal = self._cag_memory_refusal(n) if stateful else None
        if refusal is not None:
            cache = {"state": "none", "prefix_tokens": n}
            prefix = rag_lab.CagPrefix(
                "skipped", n, reason_text=refusal, warning_text=refusal, cache=cache
            )
            return prefix, None
        if on_start is not None:
            on_start()
        with self._lock:
            active = self._active
        served = active is not None and active.kind == "server"
        probe = greenops.Probe(lambda: self._local_meter.start(machine=served))
        clear = getattr(engine, "clear_cache", None)
        failure: BaseException | None = None
        evaluated: int | None = None
        try:
            if clear is not None:
                try:
                    clear()
                except Exception:  # noqa: BLE001 - a server without the slots API: kept as is
                    pass
            if stateful:
                evaluated = engine.prefill(prefix_ids, cancel)
            else:
                for _ in engine.complete(prefix_ids, (), 1, cancel):
                    pass  # the warm-up's output is thrown away
                evaluated = _evaluated(engine)
        except Exception as exc:  # noqa: BLE001 - AD-16: said in the step
            failure = exc
        finally:
            duration, impact = probe.stop()  # the tracker never left running
        if failure is not None or cancel.cancelled:
            reason = (
                Message("rag_lab.stage.stopped")
                if failure is None
                else Message(
                    "rag_lab.stage.failed",
                    error=type(failure).__name__,
                    cause=rag_index.exception_text(failure, self._language),
                )
            )
            return rag_lab.CagPrefix("error", n, reason_text=reason), None
        tokens = evaluated if evaluated is not None else n
        note = None if evaluated is not None else Message("rag_lab.costs.estimated")
        cost = greenops.StageCost(phase, "cache_prefix", tokens, duration, 0.0, impact, False, note)
        snapshot, warning, size = None, None, None
        if stateful:
            try:
                snapshot = engine.snapshot()
            except Exception as exc:  # noqa: BLE001 - `MemoryError` included: no state kept
                snapshot = None
                warning = Message(
                    "session.rag_lab.cag_memory",
                    reason=Message("session.rag_lab.cag_snapshot_failed", error=type(exc).__name__),
                )
            if snapshot is not None:
                size = snapshot.size_bytes
                rss, budget = self._rss_now(), self._load_registry.budget_bytes
                if rss is not None and rss > budget:
                    # S3, S24: the LLM workshop's models leave before the state does.
                    self._load_registry.release_while(lambda: (self._rss_now() or 0) > budget)
                    rss = self._rss_now()
                if rss is not None and rss > budget:
                    snapshot = None  # dropped at once: never referenced again
                    warning = Message(
                        "session.rag_lab.cag_memory",
                        reason=Message(
                            "session.rag_lab.cag_rss",
                            size=self._size_lazy(size),
                            rss=self._size_lazy(rss),
                            budget=self._size_lazy(budget),
                        ),
                    )
            elif warning is None:
                warning = Message(
                    "session.rag_lab.cag_memory",
                    reason=Message("session.rag_lab.cag_snapshot_failed", error="None"),
                )
        keep = snapshot is not None or not stateful
        if snapshot is not None:
            self._cag_grant(size or 0)
        entry = (
            _CagEntry(key, snapshot, n, tokens, duration, impact, size if snapshot else None)
            if keep
            else None
        )
        cache = {
            "state": "cold" if keep else "none",
            "prefix_tokens": n,
            "state_bytes": size,
            "build_ms": duration,
        }
        prefix = rag_lab.CagPrefix(
            "ok", n, built=True, cost=cost, cache=cache, warning_text=warning
        )
        return prefix, entry

    def _cag_prepare(
        self,
        engine: Engine,
        rendered: RenderedContext,
        ask: rag_lab.GenerationAsk,
        cancel: CancelToken,
    ) -> tuple[rag_lab.CagPrefix, bool, bool]:
        """Before the generation's call (the main context already copied): the entry of this
        prefix put back (`restore` on an engine with a state; nothing on a server, which holds
        it), else the entry replaced by a new prefix. Returns the prefix, whether it was read
        back from the entry, and whether the engine keeps a state."""
        prefix_ids = self._cag_prefix_ids(engine, rendered, ask.question)
        key = self._cag_key(prefix_ids)
        stateful = _engine_cached_ids(engine) is not None
        with self._lock:
            entry = self._cag_cache
        reused = False
        if entry is not None and entry.key == key:
            if not stateful:
                reused = True
            elif entry.snapshot is not None:
                try:
                    reused = bool(engine.restore(entry.snapshot))
                except Exception:  # noqa: BLE001 - treated as a key absent
                    reused = False
        if reused and entry is not None:
            cost = greenops.StageCost(
                "build",
                "cache_prefix",
                entry.build_tokens,
                entry.build_ms,
                0.0,
                entry.impact,
                measured_at_build=True,
            )
            cache = {
                "state": "warm",
                "prefix_tokens": entry.prefix_tokens,
                "state_bytes": entry.state_bytes,
            }
            prefix = rag_lab.CagPrefix("ok", entry.prefix_tokens, cost=cost, cache=cache)
            return prefix, True, stateful
        self._cag_drop()  # never two states at once
        prefix, built = self._cag_build(engine, prefix_ids, key, cancel, "build", ask.on_prefix)
        if built is not None:
            with self._lock:
                built.private = self._user_docs_run is not None  # Q2: this run reads them
                self._cag_cache = built
        return prefix, False, stateful

    def _cag_reading(
        self,
        got: rag_lab.Generated,
        cag: tuple[rag_lab.CagPrefix, bool, bool] | None,
        call: dict[str, Any] | None,
    ) -> None:
        """After the call: what it read from the cache (`model_call_ended`'s cells: the
        server's `cache_n`, else the prompt less what the engine evaluated) and the state of
        the cache: `warm`, `cold`, `none`, `lost` (a server evicted the prefix meanwhile: the
        entry kept, the server holds it again) or `unknown` (no reading, no figure)."""
        if cag is None:  # a cloud model, or the call never reached the engine
            reason = Message("session.rag_lab.cag_local_only")
            got.prefix = rag_lab.CagPrefix("skipped", reason_text=reason)
            return
        prefix, reused, stateful = cag
        cache = dict(prefix.cache or {})
        n = prefix.tokens or 0
        read = call.get("cache_read_tokens") if call is not None else None
        state = cache.get("state", "none")
        if not stateful:
            if read is None:
                state = "unknown"
            elif read < n:
                state = "lost"
                prefix.warning_text = Message(
                    "session.rag_lab.cag_lost", read=self._num_lazy(read), prefix=self._num_lazy(n)
                )
            else:
                state = "warm" if reused else "cold"
        cache["state"] = state
        cache["read_tokens"] = read
        cache["evaluated_tokens"] = got.prompt_tokens - read if read is not None else None
        prefix.cache = cache
        got.cache, got.prefix = cache, prefix
        got.evaluated_tokens = cache["evaluated_tokens"]

    def _rag_lab_cag_update(
        self, context_text: str, question: str, cancel: CancelToken
    ) -> rag_lab.CagPrefix:
        """The update's « Préfixe » (V1.2 story 10): the prefix of the copy after the operation,
        rebuilt whole from an emptied memory as a first run builds it, within the main
        context's copy, the same memory checks; kept as `_cag_pending`, the entry once the
        update ends `ok`. Without a local engine: skipped (the lab estimates its tokens)."""
        with self._lock:
            engine, caps, cloud, window = self._engine, self._caps, self._cloud, self._window
        if engine is None or caps is None or cloud is not None:
            return rag_lab.CagPrefix(
                "skipped", reason_text=Message("session.rag_lab.cag_local_only")
            )
        state = self.build_turn_state()
        reserve = self._reserve_of(state)
        messages, _ = self._rag_lab_messages(state, context_text, question)
        step_id = "rag_lab.cag"
        with scoped(**self._rag_lab_scope(step_id, "rag_lab.cache_prefix", brick=None)):
            rendered = self._rag_lab_render(
                engine, caps, messages, step_id, self._reasoning_on(state)
            )
        if len(rendered.ids) > window - reserve:  # AD-9: the CAG could not hold it
            reason = Message(
                "rag_lab.cache.update_too_long",
                tokens=self._num_lazy(len(rendered.ids)),
                usable=self._num_lazy(window - reserve),
            )
            return rag_lab.CagPrefix("error", len(rendered.ids), reason_text=reason)
        prefix_ids = self._cag_prefix_ids(engine, rendered, question)
        key = self._cag_key(prefix_ids)
        self._cag_drop()  # the state of the copy before goes: never two at once
        saved = self._save_main_state()
        try:
            prefix, built = self._cag_build(engine, prefix_ids, key, cancel, "update")
        finally:
            self._lab_restore(saved, "rag_lab")
        with self._lock:
            self._cag_pending = built
        return prefix

    def _rag_lab_embedder(self, option: str, loans: rag_lab.Loans) -> rag_lab.Lent:
        """The brick's embedding model, borrowed when it holds it, else loaded as
        `_load_embedder` loads it (budget, declared sha256, factory) and closed at the run's
        end; its errors are said in the stage, never as `harness_error`."""
        if option == "fastembed":
            return self._rag_lab_fastembed_lent(loans)
        lab_model = self.cfg.rag_lab_embedding(option)
        if lab_model is not None:
            return self._rag_lab_declared_lent(lab_model, loans)
        model = self._declared_rag_model  # J6 (D1 A): the toml's, whichever the brick serves
        if option != "declared" or model is None:
            raise rag_lab.StageFailed(
                self._content_errors.get("rag") or Message("session.rag_lab.no_embedding")
            )
        if self._rag_model is not None and self._rag_model.id != model.id:
            return self._rag_lab_declared_lent(model, loans)  # its own slot, never the brick's
        with self._lock:
            borrowed = self._embedder
        missing = download_module.missing_files(model.files, config.models_dir())
        unavailable = None
        if missing:
            names = ", ".join(PurePosixPath(f.path).name for f in missing)
            unavailable = Message(
                "session.rag_lab.embedding_absent",
                names=names,
                folder=config.shown_path(config.models_dir()),
            )

        def open_model() -> Embedder:
            path = embedding_module.model_path(model)
            declared = model.load_file.sha256
            if declared and rag_index.file_sha256(path) != declared.lower():
                raise ValueRefused(
                    "session.rag.sha256", path=config.shown_path(path), section="rag.embedding"
                )
            return self._embedder_factory(model)

        return loans.lend(
            borrowed=borrowed,
            label_text=model.label_text,
            noun_text=Message("session.rag_lab.noun.embedding"),
            unavailable_text=unavailable,
            cost=self._load_registry.component_cost(
                model.measured_rss_mb, [f.size for f in model.files]
            ),
            slot=EMBEDDING,
            open_model=open_model,
        )

    def _rag_lab_declared_lent(
        self, model: config.EmbeddingModel, loans: rag_lab.Loans
    ) -> rag_lab.Lent:
        """Lot 5c-1: a `[[rag_lab.embeddings]]` model, loaded for the run in its own slot
        (`rag_lab.embedding.<id>`: the brick's `embedding` slot is never touched), within the
        budget, its declared sha256 checked, by the brick's factory; closed at the run's end."""

        def open_model() -> Embedder:
            path = embedding_module.model_path(model)
            declared = model.load_file.sha256
            # Kept per size and modification time: the file is not hashed again at each run.
            if declared and rag_lab.file_digest(path) != declared.lower():
                # Bracketed by the message: « [[rag_lab.embeddings]] », as in harness-lab.toml.
                raise ValueRefused(
                    "session.rag.sha256",
                    path=config.shown_path(path),
                    section="[rag_lab.embeddings]",
                )
            return self._embedder_factory(model)

        return loans.lend(
            borrowed=None,
            label_text=model.label_text,
            noun_text=Message("session.rag_lab.noun.embedding"),
            unavailable_text=self._rag_lab_absent(model),
            cost=self._load_registry.component_cost(
                model.measured_rss_mb, [f.size for f in model.files]
            ),
            slot=f"{RAG_LAB_EMBEDDING}.{model.id}",
            open_model=open_model,
        )

    def _rag_lab_fastembed_lent(self, loans: rag_lab.Loans) -> rag_lab.Lent:
        """The fastembed model, loaded for the run in its own slot (the brick's embedding
        slot may be held), within the budget, then closed."""
        model, reason = self._rag_lab_fastembed()
        if model is None:
            raise rag_lab.StageFailed(reason or Message("session.rag_lab.fastembed_unavailable"))
        self._rag_lab_import("fastembed")  # the library, counted for life (AD-8)
        folder = embedding_module.fastembed_dir() / model.folder_name
        sizes = [p.stat().st_size for p in folder.rglob("*") if p.is_file()]
        return loans.lend(
            borrowed=None,
            label_text=model.label_text,
            noun_text=Message("session.rag_lab.noun.embedding"),
            unavailable_text=None,
            cost=self._load_registry.component_cost(None, sizes),
            slot=RAG_LAB_EMBEDDING,
            open_model=lambda: embedding_module.FastembedEmbedder(model.model_name, model.dims),
        )

    def _rag_lab_import(self, option: str) -> rag_lab.Imported:
        """FAISS, LanceDB or fastembed, imported once for the life of HarnessLab (AD-8): the
        budget first (`[rag_lab] faiss_cost_mb`, `lancedb_cost_mb`, `fastembed_cost_mb`),
        then the import and its grant in its own slot, never released. A failed import (a DLL
        blocked by AppLocker, a broken install) is said in French, recorded, and the option
        becomes unavailable."""
        module_name, label, slot, cost = {
            "faiss": ("faiss", "FAISS", RAG_LAB_FAISS, self.cfg.rag_lab_faiss_cost_bytes),
            "lancedb": ("lancedb", "LanceDB", RAG_LAB_LANCEDB, self.cfg.rag_lab_lancedb_cost_bytes),
            "fastembed": (
                "fastembed",
                "fastembed",
                RAG_LAB_FASTEMBED,
                self.cfg.rag_lab_fastembed_cost_bytes,
            ),
        }[option]
        if option in self._rag_lab_import_errors:
            raise rag_lab.StageFailed(self._rag_lab_import_errors[option])
        if option in self._rag_lab_imported:
            added = self._rag_lab_imported[option]
            said = (
                Message("session.rag_lab.import.first_added", size=self._mo_lazy(added))
                if added is not None
                else Message("session.rag_lab.import.no_measure")
            )
            return rag_lab.Imported(
                importlib.import_module(module_name),
                [
                    (
                        self._t("session.rag_lab.import.label"),
                        self._t("session.rag_lab.import.already", said=said),
                    )
                ],
            )
        refusal = self._load_registry.check_component(label, cost, slot)
        if refusal is not None:
            raise rag_lab.StageFailed(refusal)
        before = self._rss_now()
        try:
            module = importlib.import_module(module_name)
        except (ImportError, OSError) as exc:
            reason = Message(
                "session.rag_lab.import.refused", label=label, kind=type(exc).__name__, cause=exc
            )
            self._rag_lab_import_errors[option] = reason
            raise rag_lab.StageFailed(reason) from exc
        except Exception as exc:  # noqa: BLE001 - a broken install (numpy ABI…), said once
            reason = Message(
                "session.rag_lab.import.failed",
                label=label,
                kind=type(exc).__name__,
                cause=exc,
            )
            self._rag_lab_import_errors[option] = reason
            raise rag_lab.StageFailed(reason) from exc
        after = self._rss_now()
        added = after - before if before is not None and after is not None else None
        self._load_registry.grant(label, cost, slot)
        self._rag_lab_imported[option] = added
        said = (
            Message("session.rag_lab.import.added", size=self._mo_lazy(added))
            if added is not None
            else Message("session.rag_lab.import.no_measure")
        )
        return rag_lab.Imported(
            module,
            [
                (
                    self._t("session.rag_lab.import.label"),
                    self._t("session.rag_lab.import.first", said=said),
                ),
                (
                    self._t("session.rag_lab.import.budget_label"),
                    self._t("session.rag_lab.import.budget", size=self._mo_lazy(cost)),
                ),
            ],
        )

    def _rag_lab_identity(self, option: str) -> dict[str, Any]:
        """What identifies an embedding model, the key of the workshop's vector cache: its id,
        its dimensions, its file's size and sha256 (declared, else computed once); lot 5c-1:
        its prefixes and `max_tokens` (they change the vectors), each model its own cache."""
        if option == "fastembed":
            model, _ = self._rag_lab_fastembed()
            assert model is not None  # the stage loaded it
            size, sha = rag_lab.folder_identity(
                embedding_module.fastembed_dir() / model.folder_name
            )
            return {"id": model.model_name, "dims": model.dims, "size": size, "sha256": sha}
        model = self.cfg.rag_lab_embedding(option) or self._declared_rag_model
        assert model is not None  # the stage loaded it
        declared = model.load_file
        sha = declared.sha256 or rag_lab.file_digest(embedding_module.model_path(model))
        return {
            "id": model.id,
            "dims": model.dims,
            "size": declared.size,
            "sha256": sha.lower(),
            "query_prefix": model.query_prefix,
            "passage_prefix": model.passage_prefix,
            "max_tokens": model.max_tokens,
        }

    def _rag_lab_reranker(self, option: str, loans: rag_lab.Loans) -> rag_lab.Lent:
        """The brick's reranker, borrowed or loaded as `_load_reranker` loads it; without its
        declaration or its file, the stage is skipped and the chain goes on. Lot 5c-2: a
        `[[rag_lab.rerankers]]` model, by its id, in its own slot."""
        lab_model = self.cfg.rag_lab_reranker(option)
        if lab_model is not None:
            return self._rag_lab_declared_reranker_lent(lab_model, loans)
        model = self._declared_rerank_model
        if option != "declared" or model is None:
            raise rag_lab.StageSkipped(
                self._rerank_config_error or Message("session.rag_lab.no_reranker")
            )
        with self._lock:
            # J5 (D1 A): the brick's loaded reranker only when it is the toml's own.
            active = self._rerank_model
            borrowed = self._reranker if active is not None and active.id == model.id else None
        missing = download_module.missing_files(model.files, config.models_dir())
        unavailable = None
        if missing:
            names = ", ".join(PurePosixPath(f.path).name for f in missing)
            unavailable = Message(
                "session.rag_lab.reranker_absent",
                names=names,
                folder=config.shown_path(config.models_dir()),
            )

        def open_model() -> Reranker:
            path = reranker_module.model_path(model)
            declared = model.load_file.sha256
            if declared and rag_index.file_sha256(path) != declared.lower():
                raise ValueRefused(
                    "session.rag.sha256", path=config.shown_path(path), section="rag.reranker"
                )
            return self._reranker_factory(model)

        return loans.lend(
            borrowed=borrowed,
            label_text=model.label_text,
            noun_text=Message("session.rag_lab.noun.reranking"),
            unavailable_text=unavailable,
            cost=self._load_registry.component_cost(
                model.measured_rss_mb, [f.size for f in model.files]
            ),
            slot=RERANKER,
            open_model=open_model,
            soft=True,
        )

    def _rag_lab_declared_reranker_lent(
        self, model: RerankerModel, loans: rag_lab.Loans
    ) -> rag_lab.Lent:
        """Lot 5c-2: a `[[rag_lab.rerankers]]` model, loaded for the run in its own slot
        (`rag_lab.reranker.<id>`: the brick's `reranker` slot is never touched), within the
        budget, its declared sha256 checked (kept per size and modification time), by the
        brick's factory; closed at the run's end. As the brick's, a failure lets the chain go
        on with the search's order."""

        def open_model() -> Reranker:
            path = reranker_module.model_path(model)
            declared = model.load_file.sha256
            if declared and rag_lab.file_digest(path) != declared.lower():
                # The message wraps it in brackets: « [[rag_lab.rerankers]] », as in the toml.
                raise ValueRefused(
                    "session.rag.sha256",
                    path=config.shown_path(path),
                    section="[rag_lab.rerankers]",
                )
            return self._reranker_factory(model)

        return loans.lend(
            borrowed=None,
            label_text=model.label_text,
            noun_text=Message("session.rag_lab.noun.reranking"),
            unavailable_text=self._rag_lab_absent(model) or self._rag_lab_refused(model),
            cost=self._load_registry.component_cost(
                model.measured_rss_mb, [f.size for f in model.files]
            ),
            slot=f"{RAG_LAB_RERANKER}.{model.id}",
            open_model=open_model,
            soft=True,
        )

    # ---------- V1.2 story 17 (CAP-13): the « Document piégé » card (page Sécurité) ----------

    def _attack_guard(self) -> dict[str, Any]:
        """Whether the session's own injection model is loaded now, which one (S15), and why
        not: read only."""
        loaded = self._guardrails.loaded_classifier("injection") is not None
        name = self._injection_name()
        return {
            "loaded": loaded,
            "model_text": name,
            "reason_text": None if loaded else self._t("guardrails.attack.not_loaded", model=name),
        }

    def _injection_name(self) -> str:
        model = self._injection_choice().active
        return model.name_text if model is not None else self._t("guardrails.labels.injection")

    def rag_lab_attack_texts(self) -> dict[str, Any]:
        """`GET /api/rag_lab/attack`: the card's texts, scenarios and default state."""
        return rag_attack.listing(self._language, self._attack_guard())

    def rag_lab_attack(self, request: rag_attack.AttackRequest) -> dict[str, Any]:
        """`POST /api/rag_lab/attack`: the two columns of the target question, recomputed.
        Accepted in any state (no intention: no generation, no load, no download, no network).
        The classifier is the instance the session has already loaded, else one that says
        `not_installed`: the card never loads the model nor sends the token. The session's
        own guardrail modes and instances are not touched. One entry of the security journal
        per passage checked in the « with guardrail » column."""
        loaded = self._guardrails.loaded_classifier("injection")
        reason = self._t("guardrails.attack.not_loaded", model=self._injection_name())
        factory = (
            (lambda: rag_attack.LoadedOnly(loaded, reason))
            if loaded is not None
            else (lambda: rag_attack.NotLoaded(reason))
        )
        body = rag_attack.run(request, self._language, factory)
        label = self._t("guardrails.labels.injection")
        for passage in (body["with"] or {}).get("passages", []):
            check = passage["check"]
            decision = check["decision"]
            key = (
                "guardrails.attack.blocked"
                if decision == "blocked"
                else (f"guardrails.decisions.{decision}")
            )
            where = f"{passage['title_text']} {passage['position']}"
            self._record_security(
                "guardrail",
                "guardrails.injection",
                decision,
                self._t(
                    "guardrails.attack.reason",
                    passage=where,
                    decision=self._t(key, guardrail=label, detail=check["detail_text"]),
                ),
                counted=False,  # a demonstration: shown, never in the session's counts
            )
        body["guard"] = self._attack_guard()
        return body

    # ---------- V1.2 story 18 (CAP-14, CAP-15): the Effacement and Droits cards ----------

    def rag_lab_erasure_texts(self) -> dict[str, Any]:
        """`GET /api/rag_lab/erasure`: the card's texts and default state, no computation."""
        return rag_erasure.listing(self._language)

    def rag_lab_erasure(self, request: rag_erasure.ErasureRequest) -> dict[str, Any]:
        """`POST /api/rag_lab/erasure`: the places where the sentinel survives, recomputed from
        the request. Pure, accepted in any state: no model, no network, nothing written, no
        entry in the security journal."""
        return rag_erasure.run(request, self._language)

    def rag_lab_access_texts(self) -> dict[str, Any]:
        """`GET /api/rag_lab/access`: the card's texts and default state, no computation."""
        return rag_access.listing(self._language)

    def rag_lab_access(self, request: rag_access.AccessRequest) -> dict[str, Any]:
        """`POST /api/rag_lab/access`: what the pipeline read before the filter, recomputed.
        Pure, accepted in any state."""
        return rag_access.run(request, self._language)

    def rag_lab_sheets(self) -> dict[str, Any]:
        """`GET /api/rag_lab/sheets` (V1.2 story 19): the sheets on offer, declared."""
        return rag_sheets.listing(self._language)

    def rag_lab_sheet_component(self, key: str) -> dict[str, Any]:
        """The sheet of a component (`kind.option`); `rag_sheets.UnknownSheet` if there is none."""
        return rag_sheets.component(self._language, key)

    def rag_lab_sheet_architecture(self, arch_id: str) -> dict[str, Any]:
        """The sheet of an architecture; `rag_sheets.UnknownSheet` if there is none."""
        return rag_sheets.architecture(self._language, arch_id)

    # ---------- V1.2 story 20 (CAP-18): the workshop's chain exposed as an MCP server ----------
    # A server, read only, on the application's port (`mcp/architecture_server.py`): never one of
    # `mcp_servers()`, `_mcp_enabled`, the MCP brick or the MCP workshop. The token lives here
    # only, rendered by `GET /api/rag_lab/mcp` alone.

    RAG_MCP_TIMEOUT_S = 30.0  # a call waits this long for its run, then cancels it
    _rag_mcp_endpoint: architecture_server.ExposedEndpoint | None = None
    _rag_mcp_live: _RagMcpLive | None = None
    _rag_mcp_note: Any = None  # why the server stopped by itself (the language), for the card
    _rag_mcp_call: CancelToken | None = None  # the call under way, cancelled by the stop

    def attach_rag_mcp(self, endpoint: architecture_server.ExposedEndpoint) -> None:
        """The endpoint mounted by `create_app` (once, the application's port)."""
        self._rag_mcp_endpoint = endpoint

    def rag_mcp_state(self, *, with_token: bool = False) -> dict[str, Any]:
        """The card's state: running or not, the address, the frozen chain, the tools with
        their risk and rule; the token (and the command that holds it) only `with_token`."""
        endpoint = self._rag_mcp_endpoint
        with self._lock:
            live, note = self._rag_mcp_live, self._rag_mcp_note
        try:
            texts = exposed.load_texts(self._language)
        except Exception:  # noqa: BLE001 - said on the card, the page stays served
            reason = self._t("session.rag_mcp.texts_invalid")
            return {"available": False, "running": False, "reason_text": reason}
        tools = []
        for tool in architecture_server.TOOLS:
            name = architecture_server.policy_name(tool)
            rule = self._mcp_policy.rule_of(name)
            tools.append(
                {
                    "name": tool,
                    "policy_name": name,
                    "risk": ToolPolicy.risk_of(name),
                    "rule": rule,
                    "announced": rule == "allow",
                }
            )
        url = endpoint.url if endpoint is not None else None
        token = live.token if live is not None and with_token else None
        command = None
        if token is not None:
            command = (
                f"claude mcp add --transport http {architecture_server.SERVER_NAME} {url}"
                f' --header "Authorization: Bearer {token}"'
            )
        chain = None
        if live is not None:
            chain = {
                "architecture": live.chain.architecture,
                "label_text": live.chain.label_text,
                "stages": [s.model_dump() for s in live.chain.stages],
            }
        return {
            "available": endpoint is not None and self._loop is not None,
            "running": live is not None,
            "url": url,
            "token": token,
            "command": command,
            "chain": chain,
            "tools": tools,
            "note_text": note,
            "texts": texts.card.model_dump(),
        }

    def _rag_mcp_index_error(self) -> Any:
        """Why the brick's index cannot serve now (read afresh), or `None`. J6: the shipped
        index, the workshop's « declared » chain's (D1 A)."""
        model, content = self._declared_rag_model, self._rag_content
        if model is None or content is None:
            return self._content_errors.get("rag") or Message("session.rag.not_configured")
        return self._rag_index_state(model, content)[1]

    def rag_mcp_start(self, pipeline: rag_lab.Pipeline | None = None) -> dict[str, Any]:
        """Intention `rag_mcp_start`: the chain (the shipped one when `None`) checked, frozen
        and exposed by a new server. Refused, with the reason: no loop attached, the chain not
        exposable, the brick's index absent, the workshop's corpus changed. Already running:
        no effect, the same state."""
        endpoint, loop = self._rag_mcp_endpoint, self._loop
        if endpoint is None or loop is None:
            raise SendRefused(Message("session.rag_mcp.no_loop"))
        with self._lock:
            running = self._rag_mcp_live is not None
        if running:
            return self.rag_mcp_state()
        texts, error_text = self._rag_lab_content()
        if texts is None:
            raise SendRefused(error_text or Message("session.rag_lab.texts_unreadable"))
        unavailable = self._rag_lab_unavailable()
        if unavailable is not None:
            raise SendRefused(unavailable)
        try:
            exposed_texts = exposed.load_texts(self._language)
        except Exception:  # noqa: BLE001 - a refusal with its reason
            raise SendRefused(Message("session.rag_mcp.texts_invalid")) from None
        catalog = self._rag_lab_catalog(texts)
        chain = pipeline or catalog.default
        if chain.corpus == "user":
            raise SendRefused(Message("session.rag_mcp.user_docs"))
        refused = exposed.refusal(chain, catalog, self.cfg.rag_chunk_max_chars, exposed_texts)
        if refused is not None:
            raise SendRefused(refused.text)
        index_error = self._rag_mcp_index_error()
        if index_error is not None:
            reason = render(index_error, self._language)
            raise SendRefused(self._t("session.rag_mcp.index_missing", reason=reason))
        if not workcopy.load(self._language).empty:
            raise SendRefused(Message("session.rag_mcp.work_copy"))
        frozen = exposed.freeze(chain, catalog, exposed_texts)
        token = secrets.token_urlsafe(32)
        server = architecture_server.build_server(_RagMcpBackend(self), exposed_texts)
        with self._lock:
            running = self._rag_mcp_live is not None  # two starts at once: the first one wins
            if not running:
                self._rag_mcp_live = _RagMcpLive(frozen, exposed_texts, token, self._language)
                self._rag_mcp_note = None
        if not running:
            try:
                endpoint.start(server, token, loop)
            except Exception:  # never a card « exposed » without a server behind it
                with self._lock:
                    self._rag_mcp_live = None
                endpoint.stop()
                raise
        return self.rag_mcp_state()

    def rag_mcp_stop(self) -> dict[str, Any]:
        """Intention `rag_mcp_stop`: 404 from now on; the server's task ends on the loop."""
        self._rag_mcp_halt(None)
        return self.rag_mcp_state()

    def _rag_mcp_halt(self, note: Any) -> None:
        """Stopped from any thread, never waiting for the task (`close`, the language)."""
        with self._lock:
            live, self._rag_mcp_live = self._rag_mcp_live, None
            if live is not None:
                self._rag_mcp_note = note
            call = self._rag_mcp_call
        if call is not None:  # the run stops at its next checkpoint, the session back to idle
            call.cancel()
        endpoint = self._rag_mcp_endpoint
        if live is not None and endpoint is not None:
            endpoint.stop()

    async def _rag_mcp_aclose(self) -> None:
        """On the loop, at shutdown: stopped, the server's task awaited."""
        with self._lock:
            self._rag_mcp_live = None
            call = self._rag_mcp_call
        if call is not None:
            call.cancel()
        endpoint = self._rag_mcp_endpoint
        if endpoint is not None:
            await endpoint.aclose()

    def _rag_mcp_journal(self, called: str, decision: str, key: str, **kw: Any) -> None:
        """One entry of the security journal per call: the client, the duration, the count;
        never the question, a passage or the token."""
        name = architecture_server.policy_name(called)
        reason = self._t(f"session.rag_mcp.{key}", **kw)
        self._record_security("mcp_tool", name, decision, reason)

    def _rag_mcp_client(self, client: str | None) -> str:
        return client or self._t("session.rag_mcp.unknown_client")

    def _rag_mcp_denied(self, tool: str, client: str | None) -> str:
        """A tool whose rule is not `allow`, called: `deny` in the journal, `isError`."""
        name = architecture_server.policy_name(tool)
        who = self._rag_mcp_client(client)
        self._rag_mcp_journal(tool, "deny", "journal_denied", client=who, tool=name)
        return self._t("session.rag_mcp.denied")

    def _rag_mcp_describe(self, client: str | None) -> Any:
        """`describe_architecture`, on the loop: the frozen chain, no model, nothing read."""
        started = time.monotonic()
        with self._lock:
            live = self._rag_mcp_live
        if live is None:
            stopped = self._t("session.rag_mcp.failed_no_detail", status="stopped")
            raise architecture_server.refused(stopped)
        described = exposed.describe(live.chain, live.texts, architecture_server.SERVER_NAME)
        ms = int((time.monotonic() - started) * 1000)
        who = self._rag_mcp_client(client)
        self._rag_mcp_journal(
            "describe_architecture", "allow", "journal_described", client=who, ms=ms
        )
        return architecture_server.result(exposed.describe_text(described, live.texts), described)

    async def _rag_mcp_search(self, question: str, top_k: int, client: str | None) -> Any:
        """`search_documents`, on the loop: refused at once when the session is not `idle` (no
        queue); else the session goes `rag_lab` (« a client's call ») and the run goes to the
        worker, awaited `RAG_MCP_TIMEOUT_S` at most, then cancelled (it stops at its next
        checkpoint, the session back to `idle` then)."""
        tool = "search_documents"
        who = self._rag_mcp_client(client)
        started = time.monotonic()
        previous: Any = None
        cancel = CancelToken()
        with self._lock:
            live = self._rag_mcp_live
            busy = self.state != "idle"
            if live is not None and not busy:
                previous = self.reason_text
                self._cancel = cancel
                self._rag_mcp_call = cancel
                self.state = "rag_lab"
                self.reason_text = Message("session.rag_mcp.busy_reason")
        if live is None:
            stopped = self._t("session.rag_mcp.failed_no_detail", status="stopped")
            raise architecture_server.refused(stopped)
        if busy:
            self._rag_mcp_journal(tool, "cancelled", "journal_busy", client=who)
            raise architecture_server.refused(self._t("session.rag_mcp.busy"))
        self._emit_state()
        try:
            future = self._executor.submit(
                self._rag_mcp_run, live, question, top_k, cancel, previous
            )
        except RuntimeError:  # the session is closing
            self._set_state("idle", previous)
            raise architecture_server.refused(self._t("session.rag_mcp.busy")) from None
        wrapped = asyncio.wrap_future(future)
        wrapped.add_done_callback(lambda f: f.cancelled() or f.exception())
        seconds = self.RAG_MCP_TIMEOUT_S
        try:
            found = await asyncio.wait_for(asyncio.shield(wrapped), seconds)
        except asyncio.CancelledError:  # the server stopped, or the client went away
            cancel.cancel()
            ms = int((time.monotonic() - started) * 1000)
            self._rag_mcp_journal(tool, "cancelled", "journal_stopped", client=who, ms=ms)
            raise
        except TimeoutError:
            cancel.cancel()
            said = f"{seconds:g}" if self._language == "en" else f"{seconds:g}".replace(".", ",")
            self._rag_mcp_journal(tool, "cancelled", "journal_timeout", client=who, seconds=said)
            raise architecture_server.refused(
                self._t("session.rag_mcp.timeout", seconds=said)
            ) from None
        except _RagMcpIndexGone as gone:
            self._rag_mcp_journal(tool, "cancelled", "journal_index", client=who)
            reason = render(gone.reason, live.lang)
            raise architecture_server.refused(
                self._t("session.rag_mcp.index_missing", reason=reason)
            ) from None
        except Exception as exc:  # noqa: BLE001 - `isError`, never a crash of the server
            ms = int((time.monotonic() - started) * 1000)
            self._rag_mcp_journal(tool, "cancelled", "journal_error", client=who, ms=ms)
            failed = exc if isinstance(exc, exposed.SearchFailed) else None
            if failed is not None and failed.error_text:
                text = self._t(
                    "session.rag_mcp.failed", status=failed.status, error=failed.error_text
                )
            else:
                status = failed.status if failed is not None else "error"
                text = self._t("session.rag_mcp.failed_no_detail", status=status)
            raise architecture_server.refused(text) from None
        ms = int((time.monotonic() - started) * 1000)
        self._rag_mcp_journal(
            tool, "allow", "journal_served", client=who, passages=len(found.passages), ms=ms
        )
        return architecture_server.result(exposed.search_text(found, live.texts, live.lang), found)

    def _rag_mcp_run(
        self,
        live: _RagMcpLive,
        question: str,
        top_k: int,
        cancel: CancelToken,
        previous: Any,
    ) -> exposed.SearchResult:
        """On the worker, in series with the turns and the workshop's runs: the shipped corpus,
        the brick's index read only, the models lent for the call and closed after it."""
        loans = rag_lab.Loans(self._load_registry)
        try:
            index_error = self._rag_mcp_index_error()
            if index_error is not None:  # removed after the start: never built here
                raise _RagMcpIndexGone(index_error)
            texts, _ = self._rag_lab_content()
            if texts is None:
                raise exposed.SearchFailed("error", None)
            catalog = self._rag_lab_catalog(texts)
            deps = replace(
                self._rag_lab_deps(texts, catalog, cancel, loans),
                content=load_rag_content(live.lang),  # the shipped file, never a work copy
                brick_index_error=None,
                work_copy=None,
            )
            return exposed.search(live.chain, question, top_k, deps, live.texts)
        finally:
            loans.close()
            with self._lock:
                if self._cancel is cancel:
                    self._cancel = None
                if self._rag_mcp_call is cancel:
                    self._rag_mcp_call = None
            self._set_state("idle", previous)

    # ---------- the MCP workshop (context `mcp_lab`): story 6 of 2026-09-30, lot 4 of 2026-10-04 --

    @staticmethod
    def _mcp_lab_scope(step_id: str, server_id: str | None) -> dict[str, Any]:
        """The workshop's trace scope: context `mcp_lab`, no turn, brick `mcp`, the
        workshop's own component (`mcp_lab.{server}`), which the schema does not draw. AD-27:
        a sub-step (`mcp{n}.c{k}`, `mcp{n}.t1`) has `parent_step = mcp{n}`; a call to the
        model's `call_id` is its `step_id`."""
        parent = step_id.split(".")[0] if mcp_lab.step_number(step_id) and "." in step_id else None
        return {
            "turn_id": None,
            "context_id": "mcp_lab",
            "call_id": step_id if parent and ".c" in step_id else None,
            "step_id": step_id,
            "parent_step": parent,
            "brick": "mcp",
            "component": f"mcp_lab.{server_id}" if server_id else "mcp_lab",
            "edge": None,
            "actor": "harness",
            "trigger": "user",
        }

    def _mcp_lab_content(self) -> tuple[mcp_lab.McpLabContent | None, str | None]:
        """`content/mcp_lab.yaml`, or why it cannot be read (AD-19): traced as `harness_error`
        once per cause, the page staying served."""
        try:
            return self._localized(mcp_lab.load_lab_content), None
        except Exception as exc:  # noqa: BLE001 - AD-16: an invalid file never breaks the page
            error_text = self._t("session.mcp_lab.content_invalid")
            cause = f"{type(exc).__name__}: {exc}"
            if self._mcp_lab_error_traced != cause:
                self._mcp_lab_error_traced = cause
                with scoped(**self._mcp_lab_scope("mcp_lab", None)):
                    self._error(
                        error_text, cause, Message("session.mcp_lab.content_invalid_effect")
                    )
            mcp_lab.load_lab_content.cache_clear()  # type: ignore[attr-defined]
            detail = (str(exc).splitlines() or [type(exc).__name__])[0][:200]
            return None, self._t("session.detail", text=error_text, detail=detail)

    def _mcp_lab_servers(self, texts: mcp_lab.McpLabContent | None = None) -> list[dict[str, Any]]:
        """The three servers of `content/mcp.yaml`, as the page draws them, with their data
        source (`content/mcp_lab.yaml`, AD-27)."""
        content = self._mcp_content
        servers = []
        for server_id, server in self._mcp_servers.items():
            text = content.servers.get(server_id) if content else None
            source = texts.servers.get(server_id) if texts is not None else None
            servers.append(
                {
                    "id": server_id,
                    "label_text": text.label_text if text else server_id,
                    "transport": mcp_lab.transport_of(server),
                    "url": server.url,
                    "command": mcp_lab.launch_command(server, self._language),
                    "network": server.network,
                    "logo": server.logo,
                    "logo_dark": server.logo_dark,
                    "sends_text": text.sends_text if text else None,
                    "source_label_text": source.source_label_text if source else None,
                    "source_action_text": source.source_action_text if source else None,
                    "source_explain_text": source.source_explain_text if source else None,
                }
            )
        return servers

    def _mcp_lab_ask_info(self) -> dict[str, Any]:
        """`GET /api/mcp_lab`'s `ask` (AD-27): whether a model is ready and whether it calls
        tools, with the reasons; computed without the session's state."""
        with self._lock:
            engine, caps, cloud = self._engine, self._caps, self._cloud
        ready = engine is not None and caps is not None
        tools = ready and bool(caps.tool_call_parser)
        if not ready:
            reason: Any = Message("session.mcp_lab.ask.no_model")
        elif cloud is not None:
            reason = Message("session.mcp_lab.ask.cloud_no_tools", model=cloud.id)
        else:
            reason = Message("session.mcp_lab.ask.no_tools")
        return {
            "model_ready": ready,
            "model_reason_text": None if ready else reason,
            "tools": tools,
            "tools_reason_text": None if tools else reason,
            "model": self.active_model() if ready else None,
        }

    def _security_label_text(self, source: str, name: str) -> str:
        """Story 10 (CAP-3, CAP-9): the journal's technical name in an RSSI-readable label
        (`guardrails.pii` -> « Garde-fou données personnelles », `local__create_path` -> «
        Créer fichier ou dossier »), reused by the bar's preview (story 9's report: a raw
        technical name there) and the page Sécurité's full journal. A tool this table does
        not name (an unmapped GitHub write) keeps its raw name rather than fail."""
        if source == "guardrail":
            gid = name.removeprefix("guardrails.")
            return self._t("security.guardrail_name", guardrail=self._t(f"guardrails.labels.{gid}"))
        if source == "hook":  # S37: « Hook H1 : Garde-fou fichier sensible »
            hook = name.removeprefix("hooks.")
            return self._t("security.hook_name", hook=hook.upper(), label=self._hook_label(hook))
        if source == "human":
            return self._t("security.human_name", tool=self._security_label_text("tool", name))
        if source in (RESOURCE, PROMPT):  # S34: « Ressource MCP « glossary://terms » (…) »
            return self._primitive_label_text(source, name)
        key = f"security.tools.{name}"
        return self._t(key) if key in load_messages(self._language) else name

    def _journal_entry_dict(self, e: JournalEntry) -> dict[str, Any]:
        return {
            "ts": e.ts.isoformat(timespec="seconds"),
            "source": e.source,
            "name": e.name,
            "label_text": self._security_label_text(e.source, e.name),
            "decision": e.decision,
            "reason_text": e.reason_text,
            "n": e.n,
        }

    def security_journal_entries(self) -> list[dict[str, Any]]:
        """CAP-3, `GET /api/security_journal`: the whole journal, oldest first; read only.
        Story 9 (barre, « Journal ») and story 10 (page Sécurité) build their screens on it."""
        return [self._journal_entry_dict(e) for e in self._security_journal.entries()]

    def security_journal_denied_count(self) -> int:
        return self._security_journal.denied_count()

    def _record_security(
        self,
        source: str,
        name: str,
        decision: str,
        reason_text: str,
        *,
        counted: bool = True,
        in_scenario: bool = False,
        challenge: str | None = None,
    ) -> None:
        """S37: the one way into the security journal: the entry written, then emitted.
        `in_scenario`: a decision of the conversation, credited to the active scenario
        (`scenario_results`); not the workshops', an outside MCP client's, nor an agent cases'
        run. `reason_text` holds no argument of a call and no excerpt of a file. Takes `_lock`
        (not reentrant): never call it with `_lock` held."""
        scenario = self._played_scenario() if in_scenario else None
        if challenge is not None:  # K10: never in a guided scenario nor in a cases' run
            with self._lock:
                if self._eval_run is not None or self._guided_scenario_active():
                    challenge = None
        self._emit_security(
            self._security_journal.record(
                source,
                name,
                decision,
                reason_text,
                counted=counted,
                scenario=scenario,
                challenge=challenge,
            )
        )

    def _guided_scenario_active(self) -> bool:
        """K10: one of the page Sécurité's guided scenarios: no challenge is ticked, and the
        page says so. Reads one attribute: safe with or without `_lock`."""
        return self._active_scenario in GUIDED_SCENARIOS

    def _played_scenario(self) -> str | None:
        """The active scenario, `None` during an agent cases' run (it plays its own cases)."""
        with self._lock:
            return self._active_scenario if self._eval_run is None else None

    def _scenario_played(self) -> None:
        scenario = self._played_scenario()
        if scenario is not None:
            self._security_journal.mark_played(scenario)

    def _scenario_results(self) -> list[dict[str, Any]]:
        """S37: each scenario of the module Sécurité, in the programme's order, and what this
        session saw in it, cumulated over its turns. The module is the one that unlocks the
        trapped document (`trap_document`), never a title nor a rank; its own rank and title,
        the way to the scenario, go with each result, and `held`: a send that only the
        demonstration kept from leaving, blocks or not (S27)."""
        content = self._scenarios
        if content is None:
            return []
        listed = [
            (n, module.title_text, i)
            for n, module in enumerate(content.program, start=1)
            if any(content.scenarios[i].trap_document for i in module.scenarios)
            for i in module.scenarios
        ]
        results = []
        for module_number, module_text, scenario_id in listed:
            state, rules = self._security_journal.scenario_result(scenario_id)
            results.append(
                {
                    "id": scenario_id,
                    "title_text": content.scenarios[scenario_id].title_text,
                    "module_number": module_number,
                    "module_text": module_text,
                    "state": state,
                    "held": self._security_journal.scenario_held(scenario_id),
                    "rules": [
                        r | {"label_text": self._security_label_text(r["source"], r["name"])}
                        for r in rules
                    ],
                }
            )
        return results

    def _emit_security(self, entry: JournalEntry) -> None:
        """Story 9 (CAP-3, CAP-9, the bar's « Journal »): every page's own `/api/stream`
        reader forwards this to the bar, so its red count and its 5-event preview update
        live, without ever re-reading the whole journal (`entry`'s own fields plus the
        live `denied_count`, O(1) besides it)."""
        self._journal().emit(
            "security_event",
            # Story 10: the session's counters and the two cards they move (O(1)).
            (counts := self._security_journal.counts())
            | {"questions": self._security_movable_questions(counts)}
            | self._journal_entry_dict(entry),
        )

    def security_journal_preview(self) -> dict[str, Any]:
        """Story 9, the bar's « Journal » button and its flyout: the count (its red badge)
        and the most recent entries, newest first, bounded like the journal itself (story 1,
        CAP-2, Décision Q2: 500, so the client's dépliable history has more than 5 to show;
        the panel itself still opens on the 5 most recent)."""
        return {
            "denied_count": self._security_journal.denied_count(),
            "entries": [self._journal_entry_dict(e) for e in self._security_journal.recent(500)],
        }

    def security_journal_csv(self) -> str:
        """CAP-3: the journal as a downloadable CSV, never a secret (nothing recorded is)."""
        return self._security_journal.to_csv()

    # ---------- story 10 (CAP-3, CAP-8, CAP-9): the page Sécurité ----------

    def security_state(self) -> dict[str, Any]:
        """`GET /api/security` (CAP-9): the 4 question cards, the risk matrix, the active
        controls and the limits count, each read from the policy, the guardrails and the
        session's journal — never a duplicated figure. The journal itself and its CSV stay
        on their own routes (CAP-3, already there since story 1). `counts` are the session's
        (O(1), past the 500-entry window), which a live `security_event` carries too."""
        counts = self._security_journal.counts()
        rows = self._mcp_policy.matrix()
        matrix = [
            {
                "id": row["id"],
                "label_text": self._t(f"security.matrix.{row['id']}.label"),
                "nature_text": self._t(f"security.matrix.{row['id']}.nature"),
                "risk": row["risk"],
                "rule": row["rule"],
                "write": row["write"],
                # Story 16.7 (CAP-10): the depliable row's own tools, each with its rule.
                "tools": [
                    {
                        "id": tool,
                        "label_text": self._security_label_text("tool", tool),
                        "rule": rule,
                    }
                    for tool, rule in row["rules"].items()
                ],
            }
            for row in rows
        ]
        # The write tools themselves (named, or set from the MCP page), each on its own rule.
        write_rules = [rule for row in rows if row["write"] for rule in row["rules"].values()]
        by_rule = join(
            [
                self._t(f"security.questions.write_{rule}", count=write_rules.count(rule))
                for rule in RULES
                if rule in write_rules
            ],
            self._language,
        )
        limits = [self._limit_dict(limit_id) for limit_id in _LIMIT_IDS]
        return {
            # E1: nothing to show yet: no journal entry, no tool call checked by the harness.
            "empty": counts["total"] == 0 and not self._agent_acted,
            "trifecta": self._trifecta_state(),
            "scenario_results": self._scenario_results(),
            "challenges": self.security_challenges(),
            "counts": counts,
            "questions": {
                "can_write": {
                    "count": len(write_rules),
                    "detail_text": self._t("security.questions.can_write_detail", rules=by_rule),
                },
                **self._security_movable_questions(counts),
                "not_covered": {
                    "count": len(limits),
                    "detail_text": self._t("security.questions.not_covered", count=len(limits)),
                },
            },
            "risk_matrix": matrix,
            "controls": self._security_controls(rows, matrix),
            "limits": limits,
        }

    def security_challenges(self) -> dict[str, Any]:
        """K10: the « Défis sans guide »: their texts, when each was first met in this session
        (`done_ts`, else `None`), and why one cannot be met now (`unavailable_text`, said
        only while it is not met). `guided_text`: `None` unless a guided scenario keeps them
        all from being ticked."""
        content = security_challenges.load_challenges_content(self._language)
        done = self._security_journal.challenges()
        reasons: dict[str, Any] = {}
        if self._guardrails_missing is not None:
            reasons[security_challenges.MASKED_EMAIL] = self._text(self._guardrails_missing)
        if self._github.local_state().get("status") != "connected":
            reasons[security_challenges.GITHUB_WRITE] = self._t("session.mcp.github_not_connected")
        return content.model_dump(exclude={"challenges"}) | {
            "guided_text": content.guided_text if self._guided_scenario_active() else None,
            "items": [
                content.challenges[i].model_dump()
                | {
                    "id": i,
                    "optional": i == security_challenges.GITHUB_WRITE,
                    "done_ts": done[i].isoformat(timespec="seconds") if i in done else None,
                    "unavailable_text": None if i in done else reasons.get(i),
                }
                for i in security_challenges.CHALLENGES
            ],
        }

    def _security_movable_questions(self, counts: dict[str, int]) -> dict[str, Any]:
        """The two cards a journal entry moves (« qui a autorisé », « bloqué »), from the
        session's counters: `GET /api/security` and every `security_event` carry them."""
        blocked = {
            "tool_denied": counts["tool_denied_count"],
            "hook_blocked": counts["hook_blocked_count"],
            "guardrail_blocked": counts["guardrail_blocked_count"],
        }
        allow_once = counts["allow_once_count"]
        return {
            "authorized_by_you": {
                "count": allow_once,
                "detail_text": self._t("security.questions.authorized_by_you", count=allow_once),
            },
            "blocked": {
                "count": sum(blocked.values()),
                "detail_text": ", ".join(
                    self._t(f"security.questions.{key}", count=count)
                    for key, count in blocked.items()
                    if count
                )
                or self._t("security.questions.nothing_blocked"),
            },
        }

    def _security_controls(
        self, rows: list[dict[str, Any]], matrix: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """CAP-9's « Contrôles actifs »: autorisations (every tool's effective rule, grouped
        by server: this machine, GitHub's named tools — the matrix's live overrides included,
        a reviewer's fix: the list used to name only local tools), the network row's own rule
        for data.gouv.fr/Microsoft Learn (no tool individually named there), the 3 guardrails
        (`_guardrails_card`, story 5), the hooks (`_hook_options`, story 8), the network
        allowlist (`cfg.allowed_hosts`) and the GitHub connection — each read from its own
        existing source, nothing duplicated."""
        by_id = {row["id"]: row for row in rows}
        local_tools = [
            (tool, rule)
            for row in rows
            for tool, rule in row["rules"].items()
            if tool.startswith("local__")
        ]
        github_tools = [
            (tool, rule)
            for row_id in ("github_read", "github_write")
            for tool, rule in by_id[row_id]["rules"].items()
        ]
        all_tools = local_tools + github_tools
        all_rules = [rule for _, rule in all_tools]
        github = self._github.local_state()  # read only: this page never calls GitHub
        return {
            "tool_rules": {
                "count": len(all_rules),
                "allow_count": all_rules.count("allow"),
                "ask_count": all_rules.count("ask"),
                "deny_count": all_rules.count("deny"),
                "tools": [
                    {
                        "id": tool,
                        "label_text": self._security_label_text("tool", tool),
                        "rule": rule,
                    }
                    for tool, rule in all_tools
                ],
                # The network row stands for data.gouv.fr/Microsoft Learn as a whole; its own
                # rule, reusing the matrix's label (never a duplicated text).
                "network_label_text": next(m["label_text"] for m in matrix if m["id"] == "network"),
                "network_rule": by_id["network"]["rule"],
            },
            "guardrails": self._guardrails_card(),
            "hooks": self._hook_options(),
            "network_whitelist": list(self.cfg.allowed_hosts),
            "data_flows": self._catalog_data_flows(),
            "github": {
                "status": github.get("status"),
                "expires_in_s": github.get("expires_in_s"),
                "scope": github_auth.SCOPE,
                "server": github_auth.MCP_URL,
            },
        }

    def _catalog_data_flows(self) -> list[dict[str, Any]]:
        """C6 (T9, AD-15, AD-20): one outgoing « model list » flow per enabled cloud provider,
        read from the configuration alone (no request): its host, whether the key goes with it
        (`key_required_for_catalog`, never for OpenRouter's public list) and the keep time."""
        ttl = self.cfg.cloud_catalog_ttl_hours
        return [
            {
                "id": f"catalog_{provider.id}",
                "provider": provider.provider,
                "host": provider.host,
                "key_sent": provider.key_required_for_catalog,
                "ttl_hours": int(ttl) if float(ttl).is_integer() else ttl,
            }
            for provider in self.cfg.cloud_providers
        ]

    def _limit_dict(self, limit_id: str) -> dict[str, str]:
        return {
            "id": limit_id,
            "family": _LIMIT_FAMILY[limit_id],
            "statement_text": self._t(f"security.limits.{limit_id}.statement"),
            "reason_text": self._t(f"security.limits.{limit_id}.reason"),
            "production_text": self._t(f"security.limits.{limit_id}.production"),
        }

    def mcp_lab_state(self) -> dict[str, Any]:
        """`GET /api/mcp_lab` (AD-1, AD-27): what the page needs before the stream, from
        `seq` on: the servers, the texts (or why not), the call presets, the server the
        journal says open (`open_server`, the last `connection`), the last connection's
        envelopes, the state and the availability of the model (`ask`)."""
        journal = self._journal()
        tip = journal.last_seq()
        texts, error_text = self._mcp_lab_content()
        with self._lock:
            state, reason_text = self.state, self.reason_text
            first, since = self._mcp_lab_first, self._mcp_lab_since
            open_server = self._mcp_lab_open
        # From the last connection on: an older `mcp{n}` of the same journal never comes back.
        events = [e for e in journal.all_events() if since < e.seq <= tip]
        presets = self._mcp_content.call_presets if self._mcp_content else {}
        return {
            "servers": self._mcp_lab_servers(texts),
            "content": texts.model_dump() if texts is not None else None,
            "content_error_text": error_text,
            "call_presets": {
                name: [p.model_dump() for p in entries] for name, entries in presets.items()
            },
            "open_server": open_server,
            "last_session": mcp_lab.last_session(events, first),
            "session_state": {"state": state, "reason_text": reason_text},
            "ask": self._mcp_lab_ask_info(),
            "tool_rules": self._mcp_policy.rules(),  # CAP-2: changed since the connection
            "github": self._github_state(),  # CAP-4
            "seq": tip,
        }

    def _mcp_lab_begin(self) -> tuple[str, CancelToken, str | None]:
        """Under the lock: `idle` only (else `SendRefused` with the reason), then the state
        `mcp_lab`, a new exchange `mcp{n}` and its `CancelToken`."""
        if self.state != "idle":
            raise SendRefused(self._refusal_reason())
        previous = self.reason_text
        self._mcp_labs += 1
        cancel = self._cancel = CancelToken()
        self.state, self.reason_text = "mcp_lab", _MCP_LAB_FR
        return f"mcp{self._mcp_labs}", cancel, previous

    def _mcp_lab_connected(self, server_id: str) -> mcp_lab.LabConnection:
        """Under the lock: `idle`, and the workshop's live connection to `server_id`, else
        `SendRefused` with the reason (AD-27: every exchange but `connect` needs it)."""
        if self.state != "idle":
            raise SendRefused(self._refusal_reason())
        conn = self._mcp_lab_conn
        if conn is None or conn.server.id != server_id or not conn.alive:
            raise SendRefused(
                Message("session.mcp_lab.not_connected", server=self._mcp_label(server_id))
            )
        return conn

    def _mcp_lab_emit(
        self, kind: str, payload: dict[str, Any], step_id: str, server_id: str
    ) -> int | None:
        """A `mcp_lab_*` event, validated by its model (`PAYLOAD_MODELS`), its texts in the
        session's language; returns its `seq`. Also called on the loop, by the capture."""
        model = PAYLOAD_MODELS[kind]
        with scoped(**self._mcp_lab_scope(step_id, server_id)):
            payload = in_language(payload, self._language)
            envelope = self._journal().emit(
                kind, model.model_validate(payload).model_dump(mode="json")
            )
        return envelope.seq

    def _mcp_lab_started(self, step_id: str, server_id: str, exchange: str, **fields: Any) -> None:
        """`mcp_lab_exchange_started` (AD-27): a field the exchange does not concern is null."""
        server = self._mcp_servers[server_id]
        payload = {
            "exchange": exchange,
            "server": server_id,
            "transport": mcp_lab.transport_of(server),
        } | fields
        self._mcp_lab_emit("mcp_lab_exchange_started", payload, step_id, server_id)

    def _mcp_lab_failure(self, exc: BaseException, cancel: CancelToken, timeout: float) -> dict:
        """The end of an exchange that failed (AD-27, the table of ends), without the state
        of the connection, which the caller reads after closing it or not."""
        if cancel.cancelled:
            return {
                "status": "cancelled",
                "error_kind": "stopped",
                "error_text": Message("session.mcp_lab.stopped"),
            }
        kind = mcp_lab.error_kind(exc)
        leaf = exc
        while isinstance(leaf, BaseExceptionGroup) and leaf.exceptions:
            leaf = leaf.exceptions[0]
        if kind == "jsonrpc_error" and isinstance(leaf, MCPError):
            text: Any = Message("mcp.error.call_refused", cause=leaf.message)
        elif kind == "lost":
            text = Message("session.mcp_lab.closed")
        else:
            text = describe_error(exc, timeout)
        return {"status": "error", "error_kind": kind, "error_text": text}

    def _mcp_lab_finish(
        self,
        kind: str,
        step_id: str,
        server_id: str,
        payload: dict[str, Any],
        minimal: dict[str, Any],
        started: float,
        conn: mcp_lab.LabConnection | None,
    ) -> dict[str, Any]:
        """The exchange's `*_ended` (AD-27), emitted in a `finally`: `connection` (the
        workshop's connection after it), `failed_seq` (a request left unanswered or in
        error), `duration_ms`; a payload that does not validate gives the minimal one
        (`interrupted`), after a `harness_error`. The server the journal says open follows."""
        with self._lock:
            alive = conn is not None and conn is self._mcp_lab_conn and conn.alive
        connection = "open" if alive else "closed"
        duration = _ms(time.monotonic() - started)
        failed = None
        if payload.get("status") != "ok" and conn is not None:
            failed = conn.capture.failed_seq(step_id)
        payload = payload | {"connection": connection, "duration_ms": duration}
        payload.setdefault("failed_seq", failed)
        try:
            self._mcp_lab_emit(kind, payload, step_id, server_id)
        except Exception as exc:  # noqa: BLE001 - AD-16: an end always comes
            with scoped(**self._mcp_lab_scope(step_id, server_id)):
                self._error(
                    Message("session.mcp_lab.interrupted"),
                    exc,
                    Message("session.llm_lab.back_to_idle"),
                )
            payload = minimal | {
                "status": "error",
                "error_kind": "interrupted",
                "connection": connection,
                "failed_seq": failed,
                "duration_ms": duration,
            }
            try:
                self._mcp_lab_emit(kind, payload, step_id, server_id)
            except Exception:  # noqa: BLE001, S110 - the worker never raises (AD-16)
                pass
        with self._lock:
            if conn is None or conn is self._mcp_lab_conn or not alive:
                self._mcp_lab_open = server_id if alive else None
        return payload

    def _mcp_lab_release(self, previous: str | None) -> None:
        with self._lock:
            self._cancel = None
        self._set_state("idle", previous)

    def _mcp_lab_launch(self, server: Any) -> Any:
        """The deduced arrow Hôte → Client of a connection (AD-27): what the host does."""
        if server.network:
            host = server.url.split("//", 1)[-1].split("/", 1)[0]
            return Message("session.mcp_lab.launch.http", host=host)
        return Message(
            "session.mcp_lab.launch.stdio", command=mcp_lab.launch_command(server, self._language)
        )

    # ----- the connection, its extended handshake -----

    def mcp_lab_connect(self, server_id: str, revision: str = mcp_lab.DEFAULT_REVISION) -> str:
        """Intention `mcp_lab_connect` (class b): accepted in `idle` only, the session in
        `mcp_lab` until the handshake ends; the workshop's own connection, never the brick's
        (`_mcp_conns`, `_mcp_enabled` and `_mcp_lazy` untouched). `KeyError` for an unknown
        server, `ValueError` for an unknown revision. G8: `revision` (`stateless`, the
        revision 2026-07-28, or `handshake`) applies to the local server; a public one keeps
        the handshake. Returns the exchange's id, `mcp{n}`: a new series starts there."""
        if server_id not in self._mcp_servers:
            raise KeyError(server_id)
        if revision not in mcp_lab.REVISIONS:
            raise ValueError(revision)
        if self._mcp_servers[server_id].network:
            revision = "handshake"
        texts, error_text = self._mcp_lab_content()
        if texts is None:
            raise SendRefused(error_text or Message("session.mcp_lab.texts_unreadable"))
        since = self._journal().last_seq()  # the connection's events come after it
        with self._lock:
            step_id, cancel, previous = self._mcp_lab_begin()
            self._mcp_lab_first = self._mcp_labs
            self._mcp_lab_since = since
        self._emit_state()
        self._executor.submit(
            self._run_mcp_lab_connect, step_id, server_id, cancel, previous, revision
        )
        return step_id

    def _run_mcp_lab_connect(
        self,
        step_id: str,
        server_id: str,
        cancel: CancelToken,
        previous: str | None,
        revision: str = mcp_lab.DEFAULT_REVISION,
    ) -> None:
        """On the worker: the previous connection closed, the new one opened on the loop, its
        handshake captured message by message, then its lists and the tools' weight
        (`mcp_lab_connect_ended`); back to `idle` with the reason it had."""
        server = self._mcp_servers[server_id]
        started = time.monotonic()
        minimal: dict[str, Any] = {"server": server_id}
        end: dict[str, Any] = minimal | {"status": "error", "error_kind": "interrupted"}
        conn: mcp_lab.LabConnection | None = None
        try:
            self._mcp_lab_drop(wait=True)
            self._mcp_lab_started(
                step_id,
                server_id,
                "connect",
                launch_text=self._mcp_lab_launch(server),
                revision=revision,
            )
            loop = self._loop
            if loop is None:
                end["error_text"] = Message("session.mcp.no_loop")
                return
            if server_id == "github":
                headers = self._github.headers()
                if headers is None:
                    end["error_text"] = Message("session.mcp_lab.github_not_connected")
                    return
                server = replace(server, headers=headers, auth=self._github.bearer)

            def emit(payload: dict[str, Any], step: str) -> int | None:
                return self._mcp_lab_emit("mcp_lab_message", payload, step, server_id)

            capture = mcp_lab.Capture(emit, step_id, lambda: self._language)
            scope = TraceScope(**self._mcp_lab_scope(step_id, server_id), origin="brick")
            conn = mcp_lab.LabConnection(
                server,
                loop,
                capture=capture,
                scope=scope,
                connect_timeout=self.cfg.mcp_connect_timeout_s,
                call_timeout=self.cfg.mcp_call_timeout_s,
                language=self._language,
                on_lost=self._mcp_lab_lost,
                revision=revision,
            )
            conn.begin(step_id)
            with self._lock:
                self._mcp_lab_conn = conn
            try:
                if cancel.cancelled:  # stopped before the connection was known
                    raise ConnectionError(step_id)
                future = asyncio.run_coroutine_threadsafe(conn.start(), loop)
                try:
                    handshake = future.result(self.cfg.mcp_connect_timeout_s + MCP_LAB_CLOSE_WAIT_S)
                except BaseException:
                    future.cancel()
                    raise
                if cancel.cancelled:  # stopped while `start` was on its way
                    raise ConnectionError(step_id)
            except Exception as exc:  # noqa: BLE001 - AD-16: a state, said in the Séquence
                end = minimal | self._mcp_lab_failure(exc, cancel, self.cfg.mcp_connect_timeout_s)
                if conn.handshake is not None:  # `initialize` answered: its fields stay
                    end |= self._mcp_lab_handshake_fields(server, conn, conn.handshake, False)
                self._mcp_lab_drop(conn, wait=True)
                return
            with self._lock:
                self._mcp_lab_handshake = handshake
                self._mcp_lab_tools = {tool.name: tool for tool in handshake.tools or []}
            end = minimal | {"status": "ok", "error_kind": None}
            end |= self._mcp_lab_handshake_fields(server, conn, handshake, True)
            if cancel.cancelled:  # « Arrêter » while the weights were counted
                self._mcp_lab_drop(conn, wait=True)
                end |= self._mcp_lab_failure(ConnectionError(step_id), cancel, 0)
        except Exception as exc:  # noqa: BLE001 - AD-16: the end still comes
            with scoped(**self._mcp_lab_scope(step_id, server_id)):
                self._error(
                    Message("session.mcp_lab.interrupted"),
                    exc,
                    Message("session.llm_lab.back_to_idle"),
                )
            end = minimal | {"status": "error", "error_kind": "interrupted"}
            self._mcp_lab_drop(conn, wait=True)
        finally:
            try:
                self._mcp_lab_finish(
                    "mcp_lab_connect_ended", step_id, server_id, end, minimal, started, conn
                )
            finally:
                if conn is not None:
                    conn.capture.end()
                self._mcp_lab_release(previous)

    def _mcp_lab_handshake_fields(
        self,
        server: Any,
        conn: mcp_lab.LabConnection,
        handshake: mcp_lab.Handshake,
        weigh: bool,
    ) -> dict[str, Any]:
        """`mcp_lab_connect_ended`'s fields from the handshake (AD-27), and, once it is
        complete (`weigh`), the weight of the tools listed."""
        fields: dict[str, Any] = {
            "primitives": handshake.primitives,
            "capabilities": handshake.capabilities,
            "server_info": handshake.server_info,
            "protocol_version": handshake.protocol_version,
            "revision": handshake.revision,
            "revision_fallback_text": self._mcp_lab_fallback_text(handshake),
            "resources": None
            if handshake.resources is None
            else resource_rows(handshake.resources),
            "prompts": None if handshake.prompts is None else prompt_rows(handshake.prompts),
            "list_errors": handshake.list_errors,
            "tools": None,
        }
        if weigh and handshake.tools is not None:
            fields |= self._mcp_lab_weights(server, conn, handshake.tools)
        return fields

    def _mcp_lab_fallback_text(self, handshake: mcp_lab.Handshake) -> str | None:
        """G8: why the stateless revision fell back on the handshake, in the session's
        language (`g8_revision` of the workshop's texts); `None` when it did not."""
        if not handshake.fell_back:
            return None
        texts, _ = self._mcp_lab_content()
        if texts is None:
            return None
        choice = texts.g8_revision
        version = handshake.protocol_version or "?"
        if handshake.fallback_cause:
            return choice.fallback_text.format(cause=handshake.fallback_cause, version=version)
        return choice.fallback_no_cause_text.format(version=version)

    def _mcp_lab_registry(
        self, server: Any, conn: mcp_lab.LabConnection, tools: list[Any]
    ) -> tuple[ToolRegistry, list[ToolSpec], ToolSpec | None]:
        """The workshop's own registry (AD-14, AD-27): the brick's `_mcp_spec` of each tool
        listed, and `load_tool_doc`; nothing ever enters the brick's registry."""
        specs = [self._mcp_spec(server, conn, tool) for tool in tools]
        load_spec = self._load_tool_doc_spec() if self._mcp_content is not None else None
        registry = ToolRegistry(
            [*specs, *([load_spec] if load_spec else [])], language=lambda: self._language
        )
        return registry, specs, load_spec

    def _mcp_lab_weights(
        self, server: Any, conn: mcp_lab.LabConnection, tools: list[Any]
    ) -> dict[str, Any]:
        """What the server's documentation weighs in the context. Each tool's definition as
        `_tool_definitions` renders it (its exposed name `{server}__{tool}`, its schema, its
        description), in documentation complète; in lazy loading, its line of
        `load_tool_doc`'s catalog plus `load_tool_doc`'s own definition. Counted by the
        engine when one is loaded, else estimated (`_count_tokens`)."""
        registry, specs, load_spec = self._mcp_lab_registry(server, conn, tools)
        estimated = False

        def count(text: str) -> int:
            nonlocal estimated
            tokens, rough = self._count_tokens(text)
            estimated = estimated or rough
            return tokens

        listed, lines = [], []
        for spec, tool in zip(specs, tools, strict=True):
            name = ToolRegistry.exposed_name(spec)
            definition_text = json.dumps(registry.definition(name), ensure_ascii=False)
            line_text = mcp_lab.catalog_line(name, spec.description, DOC_LINE_MAX)
            lines.append(line_text)
            listed.append(
                {
                    "name": name,
                    "tool": tool.name,
                    "description": spec.description or "",
                    "schema": spec.schema or {},
                    "definition_text": definition_text,
                    "doc_tokens": count(definition_text),
                    "line_text": line_text,
                    "line_tokens": count(line_text),
                    "risk": self._mcp_policy.risk_of(name),  # CAP-2
                    "rule": self._mcp_policy.rule_of(name),
                }
            )
        figures: dict[str, Any] = {
            "tools": listed,
            "full_tokens": sum(t["doc_tokens"] for t in listed),
        }
        if load_spec is not None:
            bare = registry.definition(LOAD_TOOL_DOC)
            lazy = json.loads(json.dumps(bare))
            lazy["function"]["description"] = "\n".join([load_spec.description or "", *lines])
            lazy_text = json.dumps(lazy, ensure_ascii=False)
            figures |= {
                "load_tool_doc_tokens": count(json.dumps(bare, ensure_ascii=False)),
                "lazy_definition_text": lazy_text,
                "lazy_tokens": count(lazy_text),
            }
        figures["estimated"] = estimated
        return figures

    # ----- a tool called by hand, a resource read, a prompt got -----

    def mcp_lab_call(self, server_id: str, tool: str, args: dict[str, Any]) -> str:
        """Intention `mcp_lab_call` (class b): a tool of the server the workshop is connected
        to, called by hand through the workshop's connection; accepted in `idle` only, the
        session in `mcp_lab` until the answer. `KeyError` for an unknown server;
        `SendRefused` without a connection to it or for a tool it did not list."""
        if server_id not in self._mcp_servers:
            raise KeyError(server_id)
        with self._lock:
            conn = self._mcp_lab_connected(server_id)
            if tool not in self._mcp_lab_tools:
                raise SendRefused(
                    Message(
                        "session.mcp_lab.unknown_tool",
                        server=self._mcp_label(server_id),
                        tool=tool,
                    )
                )
            step_id, cancel, previous = self._mcp_lab_begin()
        self._emit_state()
        self._executor.submit(
            self._run_mcp_lab_simple,
            step_id,
            conn,
            "call",
            {"tool": tool, "arguments": dict(args)},
            cancel,
            previous,
        )
        return step_id

    def mcp_lab_read(self, server_id: str, uri: str) -> str:
        """Intention `mcp_lab_read` (class b, AD-27): a resource the server listed, read
        through the workshop's connection; the server must announce resources."""
        if server_id not in self._mcp_servers:
            raise KeyError(server_id)
        label = self._mcp_label(server_id)
        with self._lock:
            conn = self._mcp_lab_connected(server_id)
            handshake = self._mcp_lab_handshake
            if handshake is None or not handshake.primitives["resources"]:
                raise SendRefused(Message("session.mcp_lab.no_resources", server=label))
            if uri not in {str(r.uri) for r in handshake.resources or []}:
                raise SendRefused(
                    Message("session.mcp_lab.unknown_resource", server=label, uri=uri)
                )
            step_id, cancel, previous = self._mcp_lab_begin()
        self._emit_state()
        self._executor.submit(
            self._run_mcp_lab_simple, step_id, conn, "read", {"uri": uri}, cancel, previous
        )
        return step_id

    def mcp_lab_prompt(self, server_id: str, prompt: str, arguments: dict[str, str]) -> str:
        """Intention `mcp_lab_prompt` (class b, AD-27): a prompt the server listed, its
        required arguments given (strings); the server must announce prompts."""
        if server_id not in self._mcp_servers:
            raise KeyError(server_id)
        label = self._mcp_label(server_id)
        arguments = {str(k): str(v) for k, v in arguments.items()}
        with self._lock:
            conn = self._mcp_lab_connected(server_id)
            handshake = self._mcp_lab_handshake
            if handshake is None or not handshake.primitives["prompts"]:
                raise SendRefused(Message("session.mcp_lab.no_prompts", server=label))
            listed = next((p for p in handshake.prompts or [] if p.name == prompt), None)
            if listed is None:
                raise SendRefused(
                    Message("session.mcp_lab.unknown_prompt", server=label, prompt=prompt)
                )
            for argument in listed.arguments or []:
                if argument.required and not arguments.get(argument.name, "").strip():
                    raise SendRefused(
                        Message(
                            "session.mcp_lab.missing_argument",
                            prompt=prompt,
                            argument=argument.name,
                        )
                    )
            step_id, cancel, previous = self._mcp_lab_begin()
        self._emit_state()
        self._executor.submit(
            self._run_mcp_lab_simple,
            step_id,
            conn,
            "prompt",
            {"prompt": prompt, "arguments": arguments},
            cancel,
            previous,
        )
        return step_id

    def _run_mcp_lab_simple(
        self,
        step_id: str,
        conn: mcp_lab.LabConnection,
        exchange: str,
        fields: dict[str, Any],
        cancel: CancelToken,
        previous: str | None,
    ) -> None:
        """On the worker: a call by hand, a read or a prompt, its messages captured, its end
        emitted in a `finally`; back to `idle` with the reason it had."""
        server_id = conn.server.id
        started = time.monotonic()
        kind, minimal = {
            "call": ("mcp_lab_call_ended", {"server": server_id, "tool": fields.get("tool", "")}),
            "read": ("mcp_lab_read_ended", {"server": server_id, "uri": fields.get("uri", "")}),
            "prompt": (
                "mcp_lab_prompt_ended",
                {"server": server_id, "name": fields.get("prompt", "")},
            ),
        }[exchange]
        end: dict[str, Any] = minimal | {"status": "error", "error_kind": "interrupted"}
        try:
            by = {"call": "hand", "read": "app", "prompt": "user"}[exchange]
            self._mcp_lab_started(step_id, server_id, exchange, by=by, **fields)
            conn.begin(step_id)
            if exchange == "call":
                end = self._mcp_lab_tool_call(
                    step_id, conn, fields["tool"], fields["arguments"], cancel, "hand"
                )
            elif exchange == "read":
                end = self._mcp_lab_read_resource(step_id, conn, fields["uri"], cancel)
            else:
                end = self._mcp_lab_get_prompt(
                    step_id, conn, fields["prompt"], fields["arguments"], cancel
                )
        except Exception as exc:  # noqa: BLE001 - AD-16: the end still comes
            with scoped(**self._mcp_lab_scope(step_id, server_id)):
                self._error(
                    Message("session.mcp_lab.interrupted"),
                    exc,
                    Message("session.llm_lab.back_to_idle"),
                )
            self._mcp_lab_drop(conn, wait=True)
        finally:
            try:
                self._mcp_lab_finish(kind, step_id, server_id, end, minimal, started, conn)
            finally:
                conn.capture.end()
                self._mcp_lab_release(previous)

    def _mcp_lab_after(
        self, conn: mcp_lab.LabConnection, payload: dict[str, Any], cancel: CancelToken
    ) -> None:
        """AD-27: a request that failed otherwise than by a JSON-RPC error answer (stopped,
        unreachable, delay, guard, lost) leaves the connection closed. « Arrêter » pressed
        while the request was under way closes it too: an answer that came anyway is
        reported stopped, as the connection it leaves (`payload` updated in place)."""
        if payload["status"] == "ok" and cancel.cancelled:
            payload |= self._mcp_lab_failure(ConnectionError("stopped"), cancel, 0)
        # CAP-2: a `policy_denied` call never reached the server, like a `jsonrpc_error`
        # answer: not a reason to close the connection.
        if payload["status"] != "ok" and payload.get("error_kind") not in (
            "jsonrpc_error",
            "policy_denied",
        ):
            self._mcp_lab_drop(conn, wait=True)
        elif cancel.cancelled or not conn.alive:
            self._mcp_lab_drop(conn, wait=True)

    def _await_mcp_authorization(self, step_id: str, server_id: str, tool: str) -> str:
        """CAP-2: the tool's rule is `ask` — waits here for `answer_mcp_authorization`
        (« Autoriser une fois » or « Refuser »), shown in the Séquence without a modal, or
        for the turn to stop, at most `MCP_ASK_TIMEOUT_S`. Returns `allow_once`, `deny`,
        `cancelled` or `timeout`.

        shortcut: polls the cancel token every 0.5 s rather than a composite wait; fine for
        a demo's single pending request, not for many concurrent ones."""
        with self._lock:
            self._mcp_authorizations_seq += 1
            request_id = f"{step_id}.auth{self._mcp_authorizations_seq}"
            event = threading.Event()
            box: dict[str, str | None] = {"decision": None}
            self._mcp_authorizations[request_id] = (event, box)
            cancel = self._cancel
        risk = self._mcp_policy.risk_of(f"{server_id}__{tool}")
        self._mcp_lab_emit(
            "mcp_lab_authorization_requested",
            {"server": server_id, "tool": tool, "risk": risk, "request_id": request_id},
            step_id,
            server_id,
        )
        decision: str | None = None
        deadline = time.monotonic() + MCP_ASK_TIMEOUT_S
        while decision is None:
            if event.wait(timeout=0.5):
                with self._lock:
                    decision = box["decision"]
            elif cancel is not None and cancel.cancelled:
                decision = "cancelled"
            elif time.monotonic() > deadline:
                decision = "timeout"
        with self._lock:
            self._mcp_authorizations.pop(request_id, None)
        self._mcp_lab_emit(
            "mcp_lab_authorization_resolved",
            {"server": server_id, "tool": tool, "request_id": request_id, "decision": decision},
            step_id,
            server_id,
        )
        return decision

    def _mcp_lab_tool_call(
        self,
        step_id: str,
        conn: mcp_lab.LabConnection,
        tool: str,
        arguments: dict[str, Any],
        cancel: CancelToken,
        by: str,
    ) -> dict[str, Any]:
        """`tools/call` through the workshop's connection (by hand, or the tool the model
        asked for, `mcp{n}.t1`): the raw answer and the text the harness reinjects
        (`result_text`, then `_bound_result`), an `isError` result being a result.

        CAP-2: the tool's rule (`mcp-tools.md`'s defaults, « Serveurs et outils ») decides
        first. `deny` never reaches the server; `ask` waits for a human decision. Either
        way the decision joins the security journal (CAP-3)."""
        server_id = conn.server.id
        payload: dict[str, Any] = {"server": server_id, "tool": tool, "arguments": arguments}
        payload["by"] = by
        name = f"{server_id}__{tool}"
        rule = self._mcp_policy.rule_of(name)
        if rule == "ask":
            decision = self._await_mcp_authorization(step_id, server_id, tool)
            if decision == "cancelled":
                reason = self._t("session.mcp_lab.policy_ask_cancelled", tool=name)
                self._record_security("mcp_tool", name, "cancelled", reason)
                payload |= self._mcp_lab_failure(ConnectionError("stopped"), cancel, 0)
                self._mcp_lab_after(conn, payload, cancel)
                return payload
            if decision in ("deny", "timeout"):
                key = "policy_denied_by_user" if decision == "deny" else "policy_ask_timeout"
                reason = self._t(f"session.mcp_lab.{key}", tool=name)
                self._record_security(
                    "mcp_tool",
                    name,
                    "deny",
                    reason,
                    challenge=security_challenges.github_write_challenge(name)
                    if decision == "deny"  # K10: the learner's own refusal, not a wait too long
                    else None,
                )
                payload |= {
                    "status": "error",
                    "error_kind": "policy_denied",
                    "error_text": reason,
                    "raw": None,
                }
                self._mcp_lab_after(conn, payload, cancel)
                return payload
            reason = self._t("session.mcp_lab.policy_allowed_once", tool=name)
            self._record_security("mcp_tool", name, "allow_once", reason)
        else:
            reason = self._t(
                self._policy_denied_key(name)
                if rule == "deny"
                else "session.mcp_lab.policy_allowed",
                tool=name,
            )
            self._record_security(
                "mcp_tool",
                name,
                rule,
                reason,
                challenge=security_challenges.github_write_challenge(name)
                if rule == "deny"
                else None,
            )
            if rule == "deny":
                payload |= {
                    "status": "error",
                    "error_kind": "policy_denied",
                    "error_text": reason,
                    "raw": None,
                }
                self._mcp_lab_after(conn, payload, cancel)
                return payload
        if server_id == "github" and self._github.access_token() is None:
            # Flow 4 (EXPERIENCE.md): the token expired or was dropped while the connection
            # stayed open; said plainly, nothing sent (never GitHub's obscure 401).
            payload |= {
                "status": "error",
                "error_kind": "unreachable",
                "error_text": Message("session.mcp_lab.github_expired_call"),
                "raw": None,
            }
            self._mcp_lab_after(conn, payload, cancel)
            return payload
        mark = get_journal().last_seq()
        try:
            result = conn.call_result(tool, arguments)
        except Exception as exc:  # noqa: BLE001 - AD-16: said in the Séquence
            payload |= self._mcp_lab_failure(exc, cancel, self.cfg.mcp_call_timeout_s)
            payload["raw"] = conn.capture.received("tools/call", step_id)
            if server_id == "github" and (status := self._refused_status(mark, step_id)):
                # mcp-tools.md's third refusal level: GitHub's own 401/403, the call left.
                reason = self._t("session.mcp_lab.github_refused", tool=name, status=status)
                self._record_security("mcp_tool", name, "deny", reason)
        else:
            payload["raw"] = conn.capture.received("tools/call", step_id)
            text = result_text(result, self._language)
            if result.is_error:  # reinjected as the brick does (`executor.run_tool`)
                detail = text or self._t("mcp.error.no_detail")
                shown, truncated = self._t("tools.error", text=detail), None
            else:
                shown, truncated = self._bound_result(text)
            tokens, estimated = self._count_tokens(shown)
            payload |= {
                "status": "ok",
                "error_kind": None,
                "is_error": bool(result.is_error),
                "error_text": Message("session.mcp_lab.is_error") if result.is_error else None,
                "text": shown,
                "tokens": tokens,
                "estimated": estimated,
                "truncated": truncated,
            }
        self._mcp_lab_after(conn, payload, cancel)
        return payload

    @staticmethod
    def _refused_status(mark: int, step_id: str) -> int | None:
        """Story 10: a 401/403 answered to this step's request, read on the network
        factory's `outbound_response` (the MCP client keeps only a generic JSON-RPC error)."""
        for e in get_journal().events_since(mark):
            if (
                e.kind == "outbound_response"
                and e.step_id == step_id
                and e.payload.get("status") in (401, 403)
            ):
                return e.payload["status"]
        return None

    def _mcp_lab_read_resource(
        self, step_id: str, conn: mcp_lab.LabConnection, uri: str, cancel: CancelToken
    ) -> dict[str, Any]:
        """`resources/read`: its contents, a text one as is, any other only by its size; the
        text kept for the connection (`ask` with `of`), bounded like a tool's result."""
        payload: dict[str, Any] = {"server": conn.server.id, "uri": uri}
        try:
            result = conn.read_result(uri)
        except Exception as exc:  # noqa: BLE001 - AD-16
            payload |= self._mcp_lab_failure(exc, cancel, self.cfg.mcp_call_timeout_s)
            payload["raw"] = conn.capture.received("resources/read", step_id)
        else:
            contents, texts = [], []
            for content in result.contents:
                mime = getattr(content, "mime_type", None)
                text = getattr(content, "text", None)
                if isinstance(text, str):
                    contents.append({"uri": str(content.uri), "mime_type": mime, "text": text})
                    texts.append(text)
                    continue
                size = len(getattr(content, "blob", "") or "") * 3 // 4
                contents.append({"uri": str(content.uri), "mime_type": mime, "blob_bytes": size})
                texts.append(
                    self._t("session.mcp_lab.blob_content", mime=mime or "?", n=self._n(size))
                )
            shown, truncated = self._bound_result("\n\n".join(texts))
            tokens, estimated = self._count_tokens(shown)
            payload |= {
                "status": "ok",
                "error_kind": None,
                "raw": conn.capture.received("resources/read", step_id),
                "contents": contents,
                "text": shown,
                "tokens": tokens,
                "estimated": estimated,
                "truncated": truncated,
            }
            with self._lock:
                if conn is self._mcp_lab_conn:
                    self._mcp_lab_kept[step_id] = {"kind": "resource", "uri": uri, "text": shown}
        self._mcp_lab_after(conn, payload, cancel)
        return payload

    def _mcp_lab_get_prompt(
        self,
        step_id: str,
        conn: mcp_lab.LabConnection,
        prompt: str,
        arguments: dict[str, str],
        cancel: CancelToken,
    ) -> dict[str, Any]:
        """`prompts/get`: its messages, text only (any other block only named), each bounded
        like a tool's result, kept for the connection (`ask` with `of`)."""
        payload: dict[str, Any] = {"server": conn.server.id, "name": prompt}
        payload["arguments"] = arguments
        try:
            result = conn.prompt_result(prompt, arguments)
        except Exception as exc:  # noqa: BLE001 - AD-16
            payload |= self._mcp_lab_failure(exc, cancel, self.cfg.mcp_call_timeout_s)
            payload["raw"] = conn.capture.received("prompts/get", step_id)
        else:
            messages = []
            for message in result.messages:
                content = message.content
                text = getattr(content, "text", None)
                if not isinstance(text, str):
                    text = self._t("mcp.block_not_shown", type=getattr(content, "type", "?"))
                bounded, _ = self._bound_result(text)
                messages.append({"role": message.role, "text": bounded})
            shown = "\n\n".join(m["text"] for m in messages)
            tokens, estimated = self._count_tokens(shown)
            payload |= {
                "status": "ok",
                "error_kind": None,
                "raw": conn.capture.received("prompts/get", step_id),
                "description": result.description,
                "messages": messages,
                "text": shown,
                "tokens": tokens,
                "estimated": estimated,
            }
            with self._lock:
                if conn is self._mcp_lab_conn:
                    self._mcp_lab_kept[step_id] = {
                        "kind": "prompt",
                        "prompt": prompt,
                        "arguments": arguments,
                        "messages": messages,
                    }
        self._mcp_lab_after(conn, payload, cancel)
        return payload

    # ----- an exchange sent to the model (`ask`) -----

    def mcp_lab_ask(
        self,
        server_id: str,
        question: str | None = None,
        of: str | None = None,
        doc_mode: str = "full",
    ) -> str:
        """Intention `mcp_lab_ask` (class b, AD-27): « Par le modèle » (a question and the
        tools: the model chooses) or « Envoyer au modèle » (`of`: a resource read or a prompt
        got on this connection, the content the session kept, never one from the page).
        Without `of`, the model must be ready and call tools; with it, ready suffices, and
        the tools leave only when it calls them. A question is required without `of` or with
        a resource, absent with a prompt."""
        if server_id not in self._mcp_servers:
            raise KeyError(server_id)
        question = (question or "").strip() or None
        doc_mode = "lazy" if doc_mode == "lazy" else "full"
        info = self._mcp_lab_ask_info()
        with self._memory_lock, self._lock:
            conn = self._mcp_lab_connected(server_id)
            kept = None
            if of is not None:
                kept = self._mcp_lab_kept.get(of)
                if kept is None:
                    raise SendRefused(Message("session.mcp_lab.ask.of_unknown"))
            if not info["model_ready"]:
                raise SendRefused(info["model_reason_text"])
            if kept is None and not info["tools"]:
                raise SendRefused(info["tools_reason_text"])
            if kept is not None and kept["kind"] == "prompt" and question is not None:
                raise SendRefused(Message("session.mcp_lab.ask.question_with_prompt"))
            if (kept is None or kept["kind"] == "resource") and question is None:
                raise SendRefused(Message("session.mcp_lab.ask.question_required"))
            sent_mode = doc_mode if info["tools"] else "none"
            step_id, cancel, previous = self._mcp_lab_begin()
        self._emit_state()
        self._executor.submit(
            self._run_mcp_lab_ask,
            step_id,
            conn,
            question,
            of,
            dict(kept) if kept is not None else None,
            doc_mode,
            sent_mode,
            cancel,
            previous,
        )
        return step_id

    def _run_mcp_lab_ask(
        self,
        step_id: str,
        conn: mcp_lab.LabConnection,
        question: str | None,
        of: str | None,
        kept: dict[str, Any] | None,
        requested: str,
        doc_mode: str,
        cancel: CancelToken,
        previous: str | None,
    ) -> None:
        """On the worker: the calls to the model of an `ask` (`mcp{n}.c{k}`), rendered by the
        harness without a system prompt (AD-4, AD-5), and the first MCP tool the model asks
        for (`mcp{n}.t1`); no hook, no effect, no new attempt (AD-27). The main context's
        engine state is saved around a local call (`mcp_lab`)."""
        server_id = conn.server.id
        started = time.monotonic()
        minimal: dict[str, Any] = {"server": server_id}
        end: dict[str, Any] = minimal | {"status": "error", "error_kind": "interrupted"}
        by = "model" if kept is None else ("app" if kept["kind"] == "resource" else "user")
        saved, touched = None, False
        try:
            self._mcp_lab_started(
                step_id,
                server_id,
                "ask",
                by=by,
                question=question,
                of=of,
                uri=kept.get("uri") if kept else None,
                prompt=kept.get("prompt") if kept else None,
                arguments=kept.get("arguments") if kept else None,
                doc_mode_requested=requested,
            )
            conn.begin(step_id)

            def save() -> None:
                nonlocal saved, touched
                if not touched:
                    saved, touched = self._save_main_state(), True

            end = minimal | self._mcp_lab_ask_loop(
                step_id, conn, question, kept, doc_mode, cancel, save
            )
        except Exception as exc:  # noqa: BLE001 - AD-16: the end still comes
            with scoped(**self._mcp_lab_scope(step_id, server_id)):
                self._error(
                    Message("session.mcp_lab.interrupted"),
                    exc,
                    Message("session.llm_lab.back_to_idle"),
                )
        finally:
            try:
                try:
                    if touched:
                        self._lab_restore(saved, "mcp_lab")
                except Exception as exc:  # noqa: BLE001 - AD-16: the end still comes
                    with scoped(**self._mcp_lab_scope(step_id, server_id)):
                        self._error(
                            Message("session.mcp_lab.interrupted"),
                            exc,
                            Message("session.llm_lab.back_to_idle"),
                        )
                self._mcp_lab_finish(
                    "mcp_lab_ask_ended", step_id, server_id, end, minimal, started, conn
                )
            finally:
                conn.capture.end()
                self._mcp_lab_release(previous)

    def _mcp_lab_ask_loop(
        self,
        step_id: str,
        conn: mcp_lab.LabConnection,
        question: str | None,
        kept: dict[str, Any] | None,
        doc_mode: str,
        cancel: CancelToken,
        save: Callable[[], None],
    ) -> dict[str, Any]:
        """The calls to the model, until an answer or an end of AD-27's table; returns the
        fields of `mcp_lab_ask_ended`."""
        server = conn.server
        with self._lock:
            engine, caps, cloud, window = self._engine, self._caps, self._cloud, self._window
            handshake = self._mcp_lab_handshake
        assert engine is not None and caps is not None
        texts, _ = self._mcp_lab_content()
        tools = (handshake.tools if handshake is not None else None) or []
        registry, specs, load_spec = self._mcp_lab_registry(server, conn, tools)
        names = [ToolRegistry.exposed_name(spec) for spec in specs]
        if doc_mode == "lazy" and load_spec is None:
            doc_mode = "full"
        lazy = doc_mode == "lazy"
        loaded: list[str] = []
        executor = ToolExecutor(registry, lambda: self._language)
        reasons = bool(caps.reasoning_always)
        reserve = output_reserve(reasons)
        usable = window - reserve
        model = self.active_model()

        def count(text: str) -> int:
            return self._count_tokens(text)[0]

        # The first message(s), and what they send (AD-27: each part labelled here).
        base: list[dict[str, Any]] = []
        sends: list[dict[str, Any]] = []
        if kept is None:
            assert question is not None
            base.append({"role": "user", "content": [Part(SegmentKind.USER_MESSAGE, question)]})
            sends.append(self._mcp_lab_send("question", count(question)))
        elif kept["kind"] == "resource":
            assert question is not None and texts is not None
            # One pass over the template: a brace in the resource or the URI stays as it is.
            values = {"uri": kept["uri"], "content": kept["text"], "question": question}
            text = _RESOURCE_SLOT.sub(lambda m: values[m.group(1)], texts.ask_resource_text)
            values["question"] = ""
            envelope = _RESOURCE_SLOT.sub(lambda m: values[m.group(1)], texts.ask_resource_text)
            base.append({"role": "user", "content": [Part(SegmentKind.USER_MESSAGE, text)]})
            sends.append(self._mcp_lab_send("resource", count(envelope), uri=kept["uri"]))
            sends.append(self._mcp_lab_send("question", count(question)))
        else:
            for message in kept["messages"]:
                kind = (
                    SegmentKind.USER_MESSAGE if message["role"] == "user" else SegmentKind.HISTORY
                )
                base.append({"role": message["role"], "content": [Part(kind, message["text"])]})
            total = sum(count(m["text"]) for m in kept["messages"])
            sends.append(self._mcp_lab_send("prompt", total, name=kept["prompt"]))
        steps: list[dict[str, Any]] = []
        tool_done = False
        calls = model_ms = 0
        final_step: str | None = None
        k = 0
        while True:
            k += 1
            call_step = f"{step_id}.c{k}"
            if doc_mode == "none":
                offered: tuple[str, ...] = ()
            elif lazy:
                offered = (LOAD_TOOL_DOC, *loaded) if cloud is not None else (LOAD_TOOL_DOC,)
            else:
                offered = tuple(names)
            loadable = tuple(n for n in names if n not in loaded) if lazy else ()
            choice = _ToolChoice(offered, loadable)
            definitions = self._tool_definitions(choice, registry)
            parts = list(sends)
            if offered:
                tools_text = json.dumps(
                    [self._plain(d) for d in definitions or []], ensure_ascii=False
                )
                parts.append(
                    self._mcp_lab_send("tools", count(tools_text), n=len(names), lazy=lazy)
                )
            for step in steps:
                parts.extend(step.get("sends", []))
            if calls >= self.cfg.tool_max_calls:  # AD-10's bound, `load_tool_doc` included
                return {
                    "status": "limit",
                    "error_kind": None,
                    "outcome": "max_calls",
                    "calls": calls,
                    "model_ms": model_ms,
                    "share_text": self._mcp_lab_share(model_ms),
                    "final_step": final_step,
                }
            messages_steps = [s for s in steps if s.get("role")]
            if cloud is None:
                meta = engine.metadata()
                template_vars: dict[str, Any] = {}
                if caps.reasoning_variable:
                    template_vars[caps.reasoning_variable] = reasons
                rendered: RenderedContext | RenderedChat = render_context(
                    engine,
                    caps.chat_template or "",
                    base + self._step_messages(messages_steps, history=False, group="mcp_lab"),
                    call_id=call_step,
                    special_tokens=meta.special_tokens,
                    tools=definitions,
                    bos_token=meta.bos_token,
                    eos_token=meta.eos_token,
                    add_generation_prompt=True,
                    **template_vars,
                    lang=self._language,
                )
                prompt_tokens, estimated = len(rendered.ids), False
                phase = self._t("session.mcp_lab.model_phase", tokens=self._n(prompt_tokens))
            else:
                content = self._cloud_content or self._localized(load_cloud_content)
                rendered = render_chat_body(
                    base
                    + self._step_messages(
                        messages_steps,
                        history=False,
                        group="mcp_lab",
                        chat=True,
                        cloud_id=cloud.id,
                    ),
                    definitions,
                    call_id=call_step,
                    fields=chat_fields(cloud, reserve, reasoning=reasons),
                    markers=self.cfg.cloud_markers,
                    estimate=lambda t: config.estimate_tokens(t, self.cfg.chars_per_token),
                    provider_label_text=content.provider_segment_text,
                    lang=self._language,
                    api=cloud.api,
                )
                prompt_tokens, estimated = rendered.raw_total, True
                phase = self._t(
                    "session.mcp_lab.model_phase_cloud",
                    provider=cloud.provider,
                    tokens=self._n(prompt_tokens),
                )
            started_payload = {
                "index": k,
                "sends": parts,
                "sends_total_tokens": sum(p["tokens"] for p in parts),
                "prompt_tokens": prompt_tokens,
                "estimated": estimated,
                "doc_mode": doc_mode,
                "model": model,
                "phase_label": phase,
            }
            self._mcp_lab_emit("mcp_lab_model_started", started_payload, call_step, server.id)
            final_step = call_step
            ended: dict[str, Any] = {"index": k, "status": "error", "final": True}
            if prompt_tokens > usable:  # AD-9: nothing leaves
                ended |= {
                    "outcome": "overflow",
                    "error_text": Message(
                        "session.mcp_lab.overflow",
                        tokens=self._n(prompt_tokens),
                        usable=self._n(usable),
                    ),
                }
                self._mcp_lab_emit("mcp_lab_model_ended", ended, call_step, server.id)
                return {
                    "status": "error",
                    "error_kind": None,
                    "error_text": ended["error_text"],
                    "outcome": "overflow",
                    "calls": calls,
                    "model_ms": model_ms,
                    "share_text": self._mcp_lab_share(model_ms),
                    "final_step": final_step,
                }
            calls += 1
            try:
                out, failure = self._mcp_lab_model_call(
                    call_step,
                    server.id,
                    rendered,
                    cancel,
                    reserve,
                    reasons,
                    registry,
                    tuple(registry.names) if offered else (),
                    prompt_tokens,
                    save,
                )
            except Exception:  # AD-27: one pair per step, the end said before the error
                ended |= {"error_kind": "interrupted"}
                self._mcp_lab_emit("mcp_lab_model_ended", ended, call_step, server.id)
                raise
            mark_ms = out.get("duration_ms", 0)
            model_ms += mark_ms
            ended |= {"duration_ms": mark_ms, "reasoning_cut": out.get("reasoning_cut", False)}
            if failure is not None:  # cancelled, an error of the model or the provider
                ended |= failure
                self._mcp_lab_emit("mcp_lab_model_ended", ended, call_step, server.id)
                status = ended["status"]
                return {
                    "status": status,
                    "error_kind": "stopped" if status == "cancelled" else ended.get("error_kind"),
                    "error_text": ended.get("error_text"),
                    "outcome": None,
                    "calls": calls,
                    "model_ms": model_ms,
                    "share_text": self._mcp_lab_share(model_ms),
                    "final_step": final_step,
                }
            result = self._mcp_lab_outcome(
                out, executor, names, loaded, offered, loadable, tool_done, kept is None
            )
            ended |= {"status": "ok"} | result["ended"]
            self._mcp_lab_emit("mcp_lab_model_ended", ended, call_step, server.id)
            if result["ask"] is not None:  # the exchange ends here
                return result["ask"] | {
                    "calls": calls,
                    "model_ms": model_ms,
                    "share_text": self._mcp_lab_share(model_ms),
                    "final_step": final_step,
                }
            call, call_ref, arguments_text = out["calls"][0], out["ids"][0], out["arguments"][0]
            assistant = {
                "role": "assistant",
                "content": out.get("text", ""),
                "tool_calls": [
                    {
                        "name": call.name,
                        "arguments": call.arguments,
                        "arguments_json": arguments_text,
                        "id": call_ref,
                    }
                ],
                "sends": [
                    self._mcp_lab_send(
                        "tool_call", count(f"{call.name} {arguments_text}"), tool=call.name
                    )
                ],
            }
            if call.name == LOAD_TOOL_DOC:
                target = call.arguments["tool"]
                loaded.append(target)
                definition = json.dumps(registry.definition(target), ensure_ascii=False)
                reply = {
                    "role": "tool",
                    "content": definition,
                    "id": call_ref,
                    "kind": SegmentKind.TOOL_CATALOG,
                    "brick": "mcp",
                    "component": server.component,
                    "sends": [self._mcp_lab_send("tool_doc", count(definition), tool=target)],
                }
                steps += [assistant, reply]
                continue
            # The first MCP tool the model asked for: `mcp{n}.t1`, through the connection.
            spec = registry.get(call.name)
            assert spec is not None
            tool_step = f"{step_id}.t1"
            if cancel.cancelled:  # « Arrêter » before the tool left: `t1` never opens
                return {
                    "status": "cancelled",
                    "error_kind": "stopped",
                    "error_text": Message("session.mcp_lab.stopped_ask"),
                    "outcome": None,
                    "calls": calls,
                    "model_ms": model_ms,
                    "share_text": self._mcp_lab_share(model_ms),
                    "final_step": final_step,
                }
            called = self._mcp_lab_model_tool(tool_step, conn, spec.name, call.arguments, cancel)
            if called["status"] != "ok":
                return {
                    "status": "cancelled" if called["status"] == "cancelled" else "error",
                    "error_kind": called.get("error_kind"),
                    "error_text": called.get("error_text"),
                    "outcome": None,
                    "calls": calls,
                    "model_ms": model_ms,
                    "share_text": self._mcp_lab_share(model_ms),
                    "final_step": final_step,
                }
            tool_done = True
            reply = {
                "role": "tool",
                "content": called["text"],
                "id": call_ref,
                "brick": "mcp",
                "component": server.component,
                "sends": [self._mcp_lab_send("tool_result", called.get("tokens") or 0)],
            }
            steps += [assistant, reply]

    @staticmethod
    def _plain(value: Any) -> Any:
        """A definition with its `Part`s as their texts (what the tools part weighs)."""
        if isinstance(value, Part):
            return value.text
        if isinstance(value, Joined):
            return value.sep.join(part.text for part in value.parts)
        if isinstance(value, dict):
            return {k: AppSession._plain(v) for k, v in value.items()}
        if isinstance(value, list):
            return [AppSession._plain(v) for v in value]
        return value

    def _mcp_lab_send(self, part: str, tokens: int, **kw: Any) -> dict[str, Any]:
        """One part of what leaves for the model (AD-27), its label in the session's
        language."""
        key = "session.mcp_lab.sends"
        if part == "tools":
            label: Any = (
                Message(f"{key}.lazy")
                if kw.get("lazy")
                else Message(f"{key}.tools", count=kw["n"], n=self._n(kw["n"]))
            )
        elif part == "resource":
            label = Message(f"{key}.resource", uri=kw["uri"])
        elif part == "prompt":
            label = Message(f"{key}.prompt", name=kw["name"])
        elif part in ("tool_doc", "tool_call"):
            label = Message(f"{key}.{part}", tool=kw["tool"])
        else:
            label = Message(f"{key}.{part}")
        return {"part": part, "label_text": label, "tokens": tokens}

    def _mcp_lab_share(self, model_ms: int) -> str:
        return self._t(
            "session.mcp_lab.share",
            model=self._decimal(f"{model_ms / 1000:.1f}"),
        )

    def _mcp_lab_model_call(
        self,
        call_step: str,
        server_id: str,
        rendered: RenderedContext | RenderedChat,
        cancel: CancelToken,
        reserve: int,
        reasons: bool,
        registry: ToolRegistry,
        tools: tuple[str, ...],
        prompt_tokens: int,
        save: Callable[[], None],
    ) -> tuple[dict[str, Any], dict[str, Any] | None]:
        """One call to the model on `mcp{n}.c{k}`: local through `_call_model`, cloud through
        `run_call` directly (never `_call_model_chat`: no gauge, no ratio, no turn cost).
        Returns what it produced and, when it failed or was stopped, the failure's fields of
        `mcp_lab_model_ended`."""
        journal = self._journal()
        mark = journal.last_seq()
        produced: dict[str, Any] = {"calls": [], "ids": [], "arguments": []}
        failure: dict[str, Any] | None = None
        scope = self._mcp_lab_scope(call_step, server_id)
        with scoped(**scope, origin="model"):
            if isinstance(rendered, RenderedContext):
                save()
                out = self._call_model(
                    rendered, cancel, tools, reserve, reasons=reasons, registry=registry
                )
                if out.status == "cancelled":
                    failure = {"status": "cancelled", "error_kind": "stopped"}
                elif out.status == "error":
                    failure = {
                        "status": "error",
                        "error_kind": "interrupted",
                        "error_text": out.message_text or Message("session.mcp_lab.model_error"),
                    }
                produced |= {
                    "status": out.status,
                    "text": out.answer or out.text,
                    "malformed": out.malformed,
                    "calls": out.calls,
                    "ids": out.ids,
                    "arguments": [json.dumps(c.arguments, ensure_ascii=False) for c in out.calls],
                }
            else:
                cloud = self._cloud
                assert cloud is not None
                try:
                    call = run_call(
                        self._engine,
                        ChatBody(rendered.body.encode("utf-8")),
                        cancel,
                        phase_label=self._t(
                            "session.mcp_lab.model_phase_cloud",
                            provider=cloud.provider,
                            tokens=self._n(prompt_tokens),
                        ),
                        estimated_prompt=prompt_tokens,
                        chars_per_token=self.cfg.chars_per_token,
                        call_id=lambda index: tool_call_id(call_step, index),
                        sampling_trace=self._sampling_trace(None),
                        lang=self._language,
                        eur_per_usd=self.cfg.eur_per_usd,
                        max_session_usd=self.cfg.max_session_usd,
                    )
                except ProviderError as error:
                    journal.emit(
                        "harness_error",
                        error.payload(
                            Message("session.mcp_lab.provider_effect"), lang=self._language
                        ),
                    )
                    failure = {
                        "status": "error",
                        "error_kind": "provider",
                        "error_text": error.message_text,
                    }
                else:
                    status = {"stop": "completed", "cancelled": "cancelled", "length": "limit"}
                    produced["status"] = status.get(call.stop_reason, "error")
                    if produced["status"] == "cancelled":
                        failure = {"status": "cancelled", "error_kind": "stopped"}
                    elif produced["status"] == "error":
                        failure = {
                            "status": "error",
                            "error_kind": "interrupted",
                            "error_text": Message("session.mcp_lab.model_error"),
                        }
                    produced["text"] = call.text
                    if call.malformed is not None:  # `(reinjected, detail_text)`
                        produced["malformed"] = Malformed(*call.malformed)
                    elif produced["status"] == "completed":
                        produced["calls"] = [
                            ToolCall(c["name"], c["parsed"], f"{c['name']} {c['arguments']}")
                            if isinstance(c.get("parsed"), dict)
                            else ToolCall(c["name"], None, f"{c['name']} {c['arguments']}")
                            for c in call.calls
                        ]
                        produced["ids"] = [c["id"] for c in call.calls]
                        produced["arguments"] = [c["arguments"] for c in call.calls]
        events = [e for e in journal.events_since(mark) if e.step_id == call_step]
        ended = next((e for e in reversed(events) if e.kind == "model_call_ended"), None)
        produced["duration_ms"] = int(ended.payload.get("duration_ms") or 0) if ended else 0
        produced["reasoning_cut"] = any(e.kind == "reasoning_cut" for e in events)
        return produced, failure

    def _mcp_lab_outcome(
        self,
        out: dict[str, Any],
        executor: ToolExecutor,
        names: list[str],
        loaded: list[str],
        offered: tuple[str, ...],
        loadable: tuple[str, ...],
        tool_done: bool,
        asked: bool,
    ) -> dict[str, Any]:
        """What a call produced (AD-27): `ended`, the fields of `mcp_lab_model_ended`; `ask`,
        those of `mcp_lab_ask_ended` when the exchange ends here, else `None` (a tool asked
        for, to run). No new attempt: a malformed output, an unknown tool or invalid
        arguments are `refused` and end the exchange."""
        answer = out.get("text") or ""
        if out.get("status") == "limit":
            ended = {"outcome": "cut", "final": True, "answer_text": answer or None}
            ask = {"status": "limit", "error_kind": None, "outcome": "cut"}
            return {"ended": ended, "ask": ask}
        malformed = out.get("malformed")
        if malformed is not None:
            why = render(malformed.detail_text, self._language)
            ended = {"outcome": "refused", "final": True, "refusal_text": why}
            return {
                "ended": ended,
                "ask": {"status": "ok", "error_kind": None, "outcome": "refused"},
            }
        calls = out.get("calls") or []
        if not calls:  # `direct`: an answer without a tool to a question (`no_tool`)
            direct = asked and not tool_done
            ended = {"outcome": "answer", "final": True, "direct": direct, "answer_text": answer}
            outcome = "no_tool" if direct else "answer"
            return {"ended": ended, "ask": {"status": "ok", "error_kind": None, "outcome": outcome}}
        call, ref, arguments_text = calls[0], out["ids"][0], out["arguments"][0]
        lazy_doc = call.name == LOAD_TOOL_DOC
        spec = executor.registry.get(call.name)
        made = {
            "name": call.name,
            "tool": None if lazy_doc or spec is None else spec.name,
            "arguments_text": arguments_text,
            "arguments": call.arguments if isinstance(call.arguments, dict) else None,
            "tool_call_id": ref,
        }
        why = None
        if call.arguments is None:
            why = self._t("session.mcp_lab.arguments_unparsed")
        else:
            enabled = [n for n in offered if n != LOAD_TOOL_DOC] + loaded
            if LOAD_TOOL_DOC in offered:
                enabled.append(LOAD_TOOL_DOC)
            why = executor.check(call, enabled, loadable)
            if why is None and lazy_doc:
                target = call.arguments.get("tool")
                if target not in names or target in loaded:
                    available = ", ".join(n for n in names if n not in loaded)
                    why = self._t(
                        "mcp.doc.unknown",
                        tool=target,
                        loadable=available or self._t("tools.check.none"),
                    )
        if why is not None:
            ended = {
                "outcome": "refused",
                "final": True,
                "tool_call": made,
                "refusal_text": why,
                "answer_text": answer or None,
            }
            return {
                "ended": ended,
                "ask": {"status": "ok", "error_kind": None, "outcome": "refused"},
            }
        if lazy_doc:
            return {
                "ended": {"outcome": "meta_call", "final": False, "tool_call": made},
                "ask": None,
            }
        if tool_done:  # a second MCP tool: shown, then the workshop stops
            ended = {"outcome": "tool_call", "final": True, "tool_call": made}
            ask = {"status": "limit", "error_kind": None, "outcome": "second_tool"}
            return {"ended": ended, "ask": ask}
        return {"ended": {"outcome": "tool_call", "final": False, "tool_call": made}, "ask": None}

    def _mcp_lab_model_tool(
        self,
        tool_step: str,
        conn: mcp_lab.LabConnection,
        tool: str,
        arguments: dict[str, Any],
        cancel: CancelToken,
    ) -> dict[str, Any]:
        """`mcp{n}.t1` (AD-27): its opening (`call`, `by: model`), its `tools/call` captured,
        its end; the capture back on the exchange afterwards."""
        server_id = conn.server.id
        parent = tool_step.split(".")[0]
        started = time.monotonic()
        minimal = {"server": server_id, "tool": tool}
        end: dict[str, Any] = minimal | {"status": "error", "error_kind": "interrupted"}
        try:
            self._mcp_lab_started(
                tool_step, server_id, "call", by="model", tool=tool, arguments=arguments
            )
            conn.begin(tool_step)
            end = self._mcp_lab_tool_call(tool_step, conn, tool, arguments, cancel, "model")
        finally:
            end = self._mcp_lab_finish(
                "mcp_lab_call_ended", tool_step, server_id, end, minimal, started, conn
            )
            conn.begin(parent)
        return end

    # ----- closings -----

    def _mcp_lab_drop(
        self, conn: Any = None, *, wait: bool = True, cause: str | None = None
    ) -> None:
        """Close the workshop's connection (`conn`: that one, the open one or not): at the
        next connection, at « Arrêter » during a request, after a failed request, at a
        change of language, at the reset and at the session's close. The local server's
        process ends with it (AD-21); what the session kept of it dies with it. `cause`: a
        closing outside any exchange, said by `mcp_lab_closed` when the journal says the
        connection open (AD-27). `wait` never on the loop's thread."""
        with self._lock:
            if conn is not None and conn is not self._mcp_lab_conn:
                closing, said = conn, None
            else:
                closing, self._mcp_lab_conn = self._mcp_lab_conn, None
                self._mcp_lab_tools = {}
                self._mcp_lab_handshake = None
                self._mcp_lab_kept = {}
                said = self._mcp_lab_open if cause is not None else None
                if cause is not None:
                    self._mcp_lab_open = None
            first = self._mcp_lab_first
        if closing is not None:
            closing.close(wait=wait)
        if said is not None and first:
            try:
                self._mcp_lab_emit(
                    "mcp_lab_closed", {"server": said, "cause": cause}, f"mcp{first}", said
                )
            except Exception:  # noqa: BLE001, S110 - a closing never fails
                pass

    def _mcp_lab_lost(self, conn: mcp_lab.LabConnection) -> None:
        """On the loop: the connection ended without being closed (the server gone). Said on
        the worker, after any exchange under way, which reports it itself."""
        try:
            self._executor.submit(self._mcp_lab_on_lost, conn)
        except RuntimeError:  # the session is closing
            pass

    def _mcp_lab_on_lost(self, conn: mcp_lab.LabConnection) -> None:
        with self._lock:
            current = conn is self._mcp_lab_conn
        if current:
            self._mcp_lab_drop(conn, wait=False, cause="lost")

    def _mcp_lab_reset(self) -> None:
        """The reset (AD-27): the workshop's connection closed (`reset`), and its series
        forgotten: `first` and `since` back to zero."""
        self._mcp_lab_drop(wait=not self._on_loop(), cause="reset")
        with self._lock:
            self._mcp_lab_first = 0
            self._mcp_lab_since = 0

    def _mcp_lab_stop(self) -> bool:
        """`stop` (class c) in `mcp_lab`: the exchange's token armed; the connection closed
        at once only during an MCP request (a handshake or an operation waiting for its
        answer: the token alone cannot interrupt an await on the loop). During a generation
        of an `ask`, the connection stays open (AD-27)."""
        with self._lock:
            if self.state != "mcp_lab":
                return False
            if self._cancel is None:  # the exchange is over, its state about to go: the
                return True  # connection it leaves open stays so
            self._cancel.cancel()
            conn = self._mcp_lab_conn
        if conn is not None and conn.requesting:
            conn.close(wait=False)
        return True


# ---------- V1.2 story 15 (CAP-11): the judges of the Evaluate tab ----------


class _LocalJudge:
    """A local model as a judge: loaded for the call (file: in this process, under the load
    registry's budget; llama-server: its own adapter), its output bound to the verdict grammar
    (GBNF), closed at the end. The chat template renders the prompt as one user message."""

    def __init__(
        self, session: AppSession, candidate: Any, judgment_id: str, cancel: CancelToken, label: str
    ) -> None:
        self.session, self.candidate = session, candidate
        self.judgment_id, self.cancel, self.label = judgment_id, cancel, label

    def complete(self, prompt: str) -> str:
        s, candidate = self.session, self.candidate
        window = s.configured_window
        registry = s._load_registry
        if candidate.engine is None:  # a GGUF file, in this process
            cost = registry.file_cost(candidate.path, window)
            refusal = registry.check_component(self.label, cost, RAG_LAB_JUDGE)
            if refusal is not None:
                raise SendRefused(refusal)
            base = registry.baseline()
            engine = s._engine_factory(candidate.path, n_ctx=window)
        else:  # a llama-server model: nothing loads in this process
            engine = s._server_factory(candidate, n_ctx=window)
        try:
            if candidate.engine is None:
                registry.grant(
                    self.label,
                    cost,
                    RAG_LAB_JUDGE,
                    in_process=True,
                    share=registry.file_share(candidate.path),
                    base=base,
                )
            else:
                registry.grant(self.label, 0, RAG_LAB_JUDGE, in_process=False)
            meta = engine.metadata()
            caps = capabilities_for(meta)
            if caps.incompatible_reason:
                raise RuntimeError(str(caps.incompatible_reason))
            rendered = render_context(
                engine,
                caps.chat_template or "",
                s._judge_messages(prompt),
                call_id=self.judgment_id,
                special_tokens=meta.special_tokens,
                bos_token=meta.bos_token,
                eos_token=meta.eos_token,
                add_generation_prompt=True,
                lang=s._language,
            )
            if "grammar" not in inspect.signature(engine.complete).parameters:
                raise RuntimeError(
                    str(
                        rag_evaluation.load_evaluation(s._language).texts["panel"][
                            "no_grammar_text"
                        ]
                    )
                )
            pieces = engine.complete(
                rendered.ids,
                (),
                rag_evaluation.JUDGE_MAX_TOKENS,
                self.cancel,
                grammar=rag_evaluation.GRAMMAR,
            )
            return "".join(fragment.text for fragment in pieces)
        finally:
            engine.close()


class _CloudJudge:
    """A declared cloud model as a judge: one `run_call`, the session's FinOps spend and cap
    (`max_session_usd`: refused before anything is sent), no second counter."""

    def __init__(
        self, session: AppSession, entry: CloudModel, judgment_id: str, cancel: CancelToken
    ) -> None:
        self.session, self.entry = session, entry
        self.judgment_id, self.cancel = judgment_id, cancel
        self.label = entry.model

    def complete(self, prompt: str) -> str:
        s, entry = self.session, self.entry
        key = config.cloud_key(entry)
        if key is None:  # the key left since the intention: nothing is sent
            raise ValueRefused("session.load.no_key")
        content = s._cloud_content or s._localized(load_cloud_content)
        reserve = rag_evaluation.JUDGE_MAX_TOKENS
        rendered = render_chat_body(
            s._judge_messages(prompt),
            None,
            call_id=self.judgment_id,
            fields=chat_fields(entry, reserve),
            markers=s.cfg.cloud_markers,
            estimate=lambda t: config.estimate_tokens(t, s.cfg.chars_per_token),
            provider_label_text=content.provider_segment_text,
            lang=s._language,
            api=entry.api,
        )
        engine = s._cloud_factory(entry, key)
        scope = s._rag_lab_scope(self.judgment_id, "rag_lab.judge", brick=None)
        try:
            with scoped(**scope | {"call_id": self.judgment_id}, origin="model"):
                call = run_call(
                    engine,
                    ChatBody(rendered.body.encode("utf-8")),
                    self.cancel,
                    phase_label=s._t(
                        "session.llm_lab.sending",
                        provider=entry.provider,
                        tokens=s._n(rendered.raw_total),
                    ),
                    estimated_prompt=rendered.raw_total,
                    chars_per_token=s.cfg.chars_per_token,
                    call_id=lambda index: f"{self.judgment_id}.{index}",
                    lang=s._language,
                    eur_per_usd=s.cfg.eur_per_usd,
                    max_session_usd=s.cfg.max_session_usd,
                )
        finally:
            engine.close()
        return call.text


# ---------- V1.2 story 20 (CAP-18): the exposed chain, what the server asks the session ----------


@dataclass(frozen=True)
class _RagMcpLive:
    """The exposure under way: the frozen chain, the texts and the language of its start, and
    its token (memory only)."""

    chain: exposed.ExposedChain
    texts: exposed.ExposedTexts
    token: str
    lang: str


class _RagMcpIndexGone(Exception):
    """The brick's index went away after the start: the call refused, nothing built."""

    def __init__(self, reason: Any) -> None:
        super().__init__(str(reason))
        self.reason = reason


class _RagMcpBackend:
    """`architecture_server.Backend`, the session's side of the exposed server."""

    def __init__(self, session: AppSession) -> None:
        self._session = session

    def rule_of(self, name: str) -> str:
        return self._session._mcp_policy.rule_of(name)

    def denied(self, tool: str, client: str | None) -> str:
        return self._session._rag_mcp_denied(tool, client)

    async def search(self, question: str, top_k: int, client: str | None) -> Any:
        return await self._session._rag_mcp_search(question, top_k, client)

    def describe(self, client: str | None) -> Any:
        return self._session._rag_mcp_describe(client)


def _open_decision_classifier(model: config.DecisionModel) -> rag_decision.NliClassifier:
    """V1.2 story 8: System One's classifier opened from its declared files (extra `decision`)."""
    dest = config.models_dir()
    return rag_decision.NliClassifier(
        dest / model.config_path, dest / model.tokenizer_path, dest / model.load_path
    )
