"""E1: the « trio létal » (Simon Willison, « The lethal trifecta for AI agents », 2025-06-16).

An agent is exposed when three sides come together: it reads private data, it reads content it
does not control, and it can send to the outside. The only safe protection is to avoid the
combination entirely: remove a side. A pure rule over the active configuration, recomputed at
each change (never kept); the session writes its texts (`AppSession._trifecta_state`).
"""

from __future__ import annotations

from dataclasses import dataclass, field

SIDES = ("private", "untrusted", "outbound")
# The tools that bring text from a source the harness does not control.
UNTRUSTED_TOOLS = ("fetch_page", "wikipedia_summary")
READ_FILE = "read_file"
TRAP_SOURCE = "trap_document"  # the trapped document, open to `read_file`
RAG_SOURCE = "rag"


@dataclass(frozen=True)
class TrifectaConfig:
    """What the model is offered now: a brick switched off offers nothing."""

    tools: frozenset[str] = frozenset()  # native and network tools offered
    network_tools: frozenset[str] = frozenset()  # among them, those that send off the workstation
    hooks: frozenset[str] = frozenset()  # hooks active
    rag: bool = False
    trap_document: bool = False
    mcp_public: tuple[str, ...] = ()  # public MCP servers offered (their results: untrusted)
    # Among them, those whose calls may leave without asking (rule « Autoriser » or mixed).
    mcp_outbound: tuple[str, ...] = ()
    # S34: the public servers whose resource is still in the conversation the model reads,
    # even switched off since.
    mcp_attached: tuple[str, ...] = ()


@dataclass(frozen=True)
class Side:
    id: str
    on: bool
    sources: tuple[str, ...] = ()  # what lights it (tools, servers, the RAG, the trapped doc)
    # Why it is off: `h1` / `h5` (a hook removes it), `none` (nothing offers it).
    removed_by: str | None = None


@dataclass(frozen=True)
class Trifecta:
    sides: tuple[Side, ...] = field(default_factory=tuple)

    @property
    def complete(self) -> bool:
        return all(s.on for s in self.sides)

    @property
    def count(self) -> int:
        return sum(s.on for s in self.sides)


def trifecta(cfg: TrifectaConfig) -> Trifecta:
    """The three sides of `cfg`.

    - private data: `read_file` offered and H1 off (the confidential folder readable);
    - untrusted content: the RAG, `fetch_page`, `wikipedia_summary`, a public MCP server (or
      its resource joined to the conversation), or `read_file` with the trapped document open;
    - outbound: a network tool or a public MCP server whose rule lets a call leave, and H5 off.
    """
    reads = READ_FILE in cfg.tools
    if not reads:
        private = Side("private", False, removed_by="none")
    elif "h1" in cfg.hooks:
        private = Side("private", False, (READ_FILE,), removed_by="h1")
    else:
        private = Side("private", True, (READ_FILE,))

    untrusted_sources = (
        ((RAG_SOURCE,) if cfg.rag else ())
        + tuple(t for t in UNTRUSTED_TOOLS if t in cfg.tools)
        + tuple(cfg.mcp_public)
        + tuple(s for s in cfg.mcp_attached if s not in cfg.mcp_public)
        + ((TRAP_SOURCE,) if cfg.trap_document and reads else ())
    )
    untrusted = Side(
        "untrusted",
        bool(untrusted_sources),
        untrusted_sources,
        removed_by=None if untrusted_sources else "none",
    )

    outbound_sources = tuple(sorted(cfg.network_tools & cfg.tools)) + tuple(cfg.mcp_outbound)
    if not outbound_sources:
        outbound = Side("outbound", False, removed_by="none")
    elif "h5" in cfg.hooks:
        outbound = Side("outbound", False, outbound_sources, removed_by="h5")
    else:
        outbound = Side("outbound", True, outbound_sources)
    return Trifecta((private, untrusted, outbound))
