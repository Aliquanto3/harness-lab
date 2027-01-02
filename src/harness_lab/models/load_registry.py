"""The load registry (AD-8, NFR-2): every model load goes through it, one generative slot.

It holds what each loaded component was granted and refuses, in figures, a load that would
take HarnessLab past its memory budget: `HarnessLab without the slot's holder + cost of the
newcomer > budget`. Without an in-process holder, HarnessLab weighs `min(RSS, max(base,
RSS − its share))`, `base` being the RSS measured just before its engine was created (story
24); a served model's memory was never in the RSS. The check comes before any release, so a
refusal leaves the active model loaded (AD-3). Story 24: the budget is `Config.memory_budget`,
computed once at launch, and every refusal says how, in short. Story 15 adds the `embedding`
slot (the RAG's model), refused with its own message; story 16 adds the `reranker` slot,
refused the same way.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import psutil

from harness_lab.config import CloudModel, MemoryBudget
from harness_lab.config import mo_fr as _mo
from harness_lab.config import size_fr as _size
from harness_lab.messages import Lazy, Message, msg, number
from harness_lab.models import gpu, probe

GENERATIVE = "generative"
EMBEDDING = "embedding"  # story 15: the RAG brick's embedding model
RERANKER = "reranker"  # story 16: the RAG brick's reranking model (its sub-option)
COMPRESSOR = "compressor"  # story 20: Headroom, the compression brick's library
RAG_LAB_EMBEDDING = "rag_lab.embedding"  # story 30: the RAG workshop's fastembed model
# Lot 5c-2: a `[[rag_lab.rerankers]]` model, `rag_lab.reranker.<id>` (the brick's never touched).
RAG_LAB_RERANKER = "rag_lab.reranker"
# Story 30, increment 3: FAISS and LanceDB, counted from their first import, never released
# (a Python module does not unload).
RAG_LAB_FAISS = "rag_lab.faiss"
RAG_LAB_LANCEDB = "rag_lab.lancedb"
RAG_LAB_FASTEMBED = "rag_lab.fastembed"  # fastembed and onnxruntime, imported once
# V1.2 story 10: the CAG's prefix state, held by the session while the workshop keeps it.
RAG_LAB_CAG = "rag_lab.cag"
RAG_LAB_JUDGE = "rag_lab.judge"  # V1.2 story 15: the Evaluate tab's local judge, loaded per call
LLM_WITNESS = "llm_lab.witness"  # S3: the LLM workshop's witness model, beside the active one
LLM_LAYER_MODEL = "llm_lab.layer_model"  # S24: a larger one, `llm_lab.layer_model.<id>`
LLM_LAYERS = "llm_lab.layers"  # S11: a second context on the witness, the time of one reading
GREENOPS_CODECARBON = "greenops.codecarbon"  # GreenOps: CodeCarbon, imported at first use
_MIB = 1024**2


@dataclass(frozen=True)
class ModelChoice:
    """A model to load (AD-3): a GGUF file (`ref`: its path), a model an already-running
    local server serves (`ref`: `ollama/{name}` or `llama_server/{file}`, `server`: its
    discovery candidate, story 18) or a declared cloud model (`ref`: its `id`, `entry`: its
    declaration)."""

    kind: str  # file | server | cloud
    ref: str
    entry: CloudModel | None = None
    # The candidate's readable name (discovery): an Ollama `model:tag`, else the file name.
    name: str | None = field(default=None, compare=False)
    # `kind = server`: the `discovery.ModelCandidate` (engine, address, GGUF of `ollama_raw`).
    server: Any = field(default=None, compare=False)

    @classmethod
    def served(cls, candidate: Any) -> ModelChoice:
        """The choice of a served-model candidate (`discovery.ModelCandidate`, story 18)."""
        return cls("server", candidate.ref, name=candidate.name, server=candidate)

    @property
    def provider(self) -> str | None:
        """A served model's server: « Ollama » or « llama-server »."""
        return getattr(self.server, "provider", None) if self.server is not None else None

    @property
    def label(self) -> str:
        """The model's name everywhere (indicator, schema, messages): the cloud `model`, an
        Ollama `model:tag`, else the file name without `.gguf` (never a `sha256-…` blob)."""
        if self.entry is not None:
            return self.entry.model
        if self.name and not self.name.lower().endswith(".gguf"):
            return self.name
        return Path(self.ref).stem

    @property
    def file_name(self) -> str:
        """What « Chargement du modèle … » names: the candidate's name, else the file's."""
        return self.name or Path(self.ref).name

    def same_as(self, other: ModelChoice | None) -> bool:
        return other is not None and (self.kind, self.ref) == (other.kind, other.ref)


def process_rss() -> int:
    """HarnessLab's resident memory: this process and its children, recursively."""
    process = psutil.Process()
    total = process.memory_info().rss
    for child in process.children(recursive=True):
        try:
            total += child.memory_info().rss
        except psutil.Error:
            continue  # a child gone meanwhile
    return total


def _tokens_fr(n: int) -> str:
    """« 16 384 »: French thousands separator (narrow no-break space)."""
    return f"{n:,}".replace(",", " ")


def _tokens(n: int) -> Lazy:
    """A count of tokens in the language its message is rendered in (languages 5/5)."""
    return Lazy(lambda lang: _tokens_fr(n) if lang == "fr" else number(n, lang))


def _in(fmt: Callable[..., str], n: int) -> Lazy:
    """`fmt(n)` (a size) in the language its message is rendered in (languages 5/5)."""
    return Lazy(lambda lang: fmt(n) if lang == "fr" else fmt(n, lang))


def _mo_unit(n: int, lang: str = "fr") -> str:
    """« 4 096 Mo »: `_mo` and its unit, in `lang`."""
    return f"{_mo(n, lang)} {msg('common.units.mb', lang)}"


def _file_size(path: str) -> int:
    try:
        return Path(path).stat().st_size
    except OSError:
        return 0


@dataclass
class _Grant:
    label: str
    cost: int
    # Lot E (E3): the cost is in HarnessLab's RSS (a file loaded in-process), not a served
    # model's memory in another process nor a cloud model's nothing; `share`, what it
    # weighs there when measured (the probe's RSS), else its cost.
    in_process: bool = True
    share: int | None = None
    # Story 24: HarnessLab's RSS measured just before this holder's engine was created (after
    # the previous one's release): the floor of what HarnessLab weighs without it.
    base: int | None = None
    # S3, S24: the releasable models in memory when `base` was measured: it goes down when one
    # of them leaves.
    base_with: frozenset[str] = frozenset()
    # B3: a served model's part in video memory (never in any RSS), and whether it is an
    # estimate (F4: an Ollama model not loaded yet, accepted on the free video memory).
    vram: int = 0
    estimated_vram: bool = False


@dataclass(frozen=True)
class VramFit:
    """B3 (F4): an Ollama model not loaded yet against the video memory read now: `cost`,
    its whole estimated cost; `free`, the most free card's free memory (the maximum by card,
    never the sum: a model is not split between cards here), `None` when unreadable; `ram`,
    the part of `cost` that stays in RAM all the same (the margin, which covers the tokenizer
    HarnessLab opens `vocab_only`): weighed in RAM even when the card holds the model."""

    cost: int
    free: int | None
    ram: int = 0

    @property
    def fits(self) -> bool:
        return self.free is not None and self.cost <= self.free


class LoadRegistry:
    """AD-8: the loaded components and their granted cost, by slot."""

    def __init__(
        self,
        budget: int | MemoryBudget,
        margin_bytes: int,
        rss_fn: Callable[[], int] = process_rss,
    ) -> None:
        # Story 24: the budget computed at launch (`Config.memory_budget`), with how; plain
        # bytes (tests) give no calculation to show.
        self.budget = budget if isinstance(budget, MemoryBudget) else None
        self.budget_bytes = budget.bytes if isinstance(budget, MemoryBudget) else budget
        self.margin_bytes = margin_bytes
        self._rss = rss_fn
        self._slots: dict[str, _Grant] = {}
        # S3, S24: the LLM workshop's models, the only components freed for another one, by
        # slot, in the order they leave (the larger ones, then the witness). Each closes its
        # model and releases its slot; `False` when a calculation holds it.
        self.releasable: dict[str, Callable[[], bool]] = {}

    def file_cost(self, path: str, window: int) -> int:
        """A GGUF's estimated cost: the probe's measured RSS or the file's size, whichever is
        larger; plus its KV cache for the tokens of `window` beyond the probe's own context
        (0 when the probe did not read it; lot E: llama.cpp clears the whole KV buffer when
        it creates the context, so the probe's RSS holds the KV of `probe_window` tokens, and
        the compute buffers of a batch); plus the margin."""
        return self._file_cost(path, window, probe.probed_entry(path) or {})

    def _file_cost(self, path: str, window: int, entry: dict[str, Any]) -> int:
        # The probe's measure, but never less than the file: mmap'd weights may not all be
        # resident when the probe measures them.
        weights = max(int(entry.get("rss_bytes") or 0), _file_size(path))
        probed = int(entry.get("probe_window") or 0) if entry.get("rss_bytes") else 0
        kv = (entry.get("kv_bytes_per_token") or 0) * max(window - probed, 0)
        return int(weights) + int(kv) + self.margin_bytes

    def load_cost(self, path: str, window: int) -> int:
        """The estimate a GGUF's load is refused on (`AppSession._cost`, K3's weight marker):
        `file_cost`, plus, when the probe did not read its KV cache (never probed, or an old
        entry), that cache read in its header for the tokens beyond the probe's own window
        (story 26: the same rule for the check and the grant)."""
        entry = probe.probed_entry(path) or {}
        cost = self._file_cost(path, window, entry)
        if not entry.get("kv_bytes_per_token"):
            probed = int(entry.get("probe_window") or 0) if entry.get("rss_bytes") else 0
            kv = probe.gguf_kv_bytes_per_token(path) or 0
            cost += kv * max(window - probed, 0)
        return cost

    @staticmethod
    def file_share(path: str) -> int:
        """Lot E (E3): what a loaded GGUF weighs in HarnessLab's RSS: the probe's measure,
        else the file's size (never the estimate's margin nor its KV beyond the probe)."""
        entry = probe.probed_entry(path) or {}
        return int(entry.get("rss_bytes") or 0) or _file_size(path)

    @property
    def gpu_active(self) -> bool:
        """B3 (CA4): the graphics card is weighed unless `[memory] gpu = "off"`."""
        return self.budget is None or self.budget.gpu_mode != "off"

    def vram_fit(self, cost_bytes: int, *, ram: int = 0, fresh: bool = True) -> VramFit | None:
        """B3 (F4): `cost_bytes` against the free video memory, read again now (`fresh`: a
        load's or a reload's check), else the launch's figure (a preview, never a subprocess);
        `None` with `[memory] gpu = "off"` or without any card seen."""
        if not self.gpu_active:
            return None
        if fresh:
            free = gpu.free_vram_per_card()
        else:
            cards = self.budget.gpus if self.budget is not None else ()
            free = [c.free_bytes for c in cards if c.free_bytes is not None] if cards else None
        if free is None:
            return None
        return VramFit(cost_bytes, max(free) if free else None, max(min(ram, cost_bytes), 0))

    @staticmethod
    def _vram_note(vram: VramFit | None) -> Message | str:
        """B3: what a refusal adds when a card is seen: its free memory, short of the model."""
        if vram is None or vram.free is None or vram.fits:
            return ""
        return Message(
            "models.load_registry.vram_insufficient",
            free=_in(_mo_unit, vram.free),
            cost=_in(_mo_unit, vram.cost),
        )

    def check(
        self,
        label: str,
        cost_bytes: int,
        slot: str = GENERATIVE,
        *,
        vram: VramFit | None = None,
        rss: int | None = None,
    ) -> str | None:
        """The refusal (a `Message`, French as a text, its figures written in the language it
        is rendered in) when loading `label` into `slot` would exceed the budget, else
        `None`. A zero cost (a cloud model) is never refused: it only frees memory. B3 (F4):
        `vram`, an Ollama model not loaded yet that fits the most free card weighs only its
        RAM part (`vram.ram`, the margin); else its whole cost is weighed in RAM, as before.
        L3: `rss`, HarnessLab's memory already read, for a list of models."""
        if vram is not None and vram.fits:
            cost_bytes = vram.ram  # the card holds the model: only its RAM part is weighed
        if cost_bytes <= 0:
            return None
        held = self._slots.get(slot)
        without = self._without(held, releasable=False, rss=rss)
        if without + cost_bytes <= self.budget_bytes:
            return None
        stays = Message("models.load_registry.stays", label=held.label) if held else ""
        advice = Message(
            "models.load_registry.advice.model_ram"
            if self._ram_limited
            else "models.load_registry.advice.model"
        )
        return Message(
            "models.load_registry.refused",
            label=label,
            cost=_in(_size, cost_bytes),
            without=_in(_size, without),
            budget=self._budget(_size),
            stays=stays,
            vram=self._vram_note(vram),
            advice=advice,
        )

    def check_window(
        self,
        label: str,
        window: int,
        current: int,
        cost_bytes: int,
        *,
        vram: VramFit | None = None,
    ) -> str | None:
        """Story 26 (AD-8): the refusal (a `Message`), in figures, when reloading the active model
        `label` with a window of `window` tokens would exceed the budget, else `None`. The
        same check as `check`: the active model comes off (`_without`), and `cost_bytes` is
        the whole reload's cost, weights included. `current`: the window it keeps. B3:
        `vram`, the same rule as `check` for an Ollama model."""
        if vram is not None and vram.fits:
            cost_bytes = vram.ram  # the card holds the model: only its RAM part is weighed
        if cost_bytes <= 0:
            return None
        without = self._without(self._slots.get(GENERATIVE), releasable=False)
        if without + cost_bytes <= self.budget_bytes:
            return None
        advice = Message(
            "models.load_registry.advice.window_ram"
            if self._ram_limited
            else "models.load_registry.advice.window"
        )
        return Message(
            "models.load_registry.window_refused",
            window=_tokens(window),
            label=label,
            cost=_in(_size, cost_bytes),
            without=_in(_size, without),
            budget=self._budget(_size),
            current=_tokens(current),
            vram=self._vram_note(vram),
            advice=advice,
        )

    @property
    def _ram_limited(self) -> bool:
        return self.budget is not None and self.budget.ram_limited

    def _budget_fr(self, fmt: Callable[..., str], lang: str = "fr") -> str:
        """Story 24: the budget and, in short, how (« 4,0 Go (= plafond [memory]
        budget_mb) »), in the unit `fmt` of the rest of the sentence, in `lang` (`fmt` then
        takes `(n, lang)`); the full calculation is the diagnostic's."""
        if lang == "fr":
            calc = f" ({self.budget.short_fr(fmt)})" if self.budget is not None else ""
            return f"{fmt(self.budget_bytes)}{calc}"
        calc = f" ({self.budget.short_fr(fmt, lang=lang)})" if self.budget is not None else ""
        return f"{fmt(self.budget_bytes, lang)}{calc}"

    def _budget(self, fmt: Callable[..., str]) -> Lazy:
        """`_budget_fr` in the language its message is rendered in (languages 5/5)."""
        return Lazy(lambda lang: self._budget_fr(fmt, lang))

    def baseline(self) -> int:
        """Story 24: HarnessLab's RSS now, measured just before a model's engine is created
        (the previous one released): what it weighs without the model."""
        return self._rss()

    def _without(
        self, held: _Grant | None, *, releasable: bool = True, rss: int | None = None
    ) -> int:
        """HarnessLab's RSS without the slot's holder: its share comes off only when it is in
        this process (lot E, E3: a served model's memory was never in the RSS), and never
        below the RSS measured before its engine was created (story 24: mmap'd weights may
        be far less resident than the probe measured); above it, what loaded after the
        model (embedding, reranker, caches) still counts; never above the RSS now (memory
        freed since the base was measured). S3, S24, `releasable=False`: without the LLM
        workshop's models either, which leave before a load that lacks memory (`make_room`)."""
        rss = self._rss() if rss is None else rss
        shares = {
            slot: self._share(grant)
            # A copy: the routes read this while the worker loads and releases.
            for slot, grant in list(self._slots.items())
            if not releasable and slot in self.releasable and grant is not held
        }
        gone = sum(shares.values())
        if held is None or not held.in_process:
            return max(rss - gone, 0)
        floor = (held.base or 0) - sum(shares.get(slot, 0) for slot in held.base_with)
        return max(min(rss, max(floor, rss - self._share(held) - gone)), 0)

    @staticmethod
    def _share(held: _Grant) -> int:
        return held.share if held.share is not None else held.cost

    def make_room(self, cost_bytes: int, slot: str = GENERATIVE) -> bool:
        """S3, S24: the LLM workshop's models released, one after the other, while `cost_bytes`
        more in `slot` would exceed the budget with them. `True` when one was: the caller checks
        again, on the memory really freed. Never called under the session's lock (it waits for
        a calculation under way)."""
        if cost_bytes <= 0:
            return False
        return self.release_while(
            lambda: self._without(self._slots.get(slot)) + cost_bytes > self.budget_bytes
        )

    @property
    def has_releasable(self) -> bool:
        return any(slot in self._slots for slot in self.releasable)

    def release_while(self, lacking: Callable[[], bool]) -> bool:
        """S24: the LLM workshop's models released in their order while `lacking` (the memory is
        read again each time). `True` when one was."""
        released = False
        for slot, release in self.releasable.items():
            if slot not in self._slots:
                continue
            if not lacking():
                break
            released = release() or released
        return released

    def shortfall(self, cost_bytes: int, *, preview: bool = True) -> int:
        """S24: the bytes that lack to load one of the LLM workshop's larger models, 0 when it
        fits once the others of that workshop left. `preview=False`: they do leave, if that is
        enough, and what lacks is counted on the memory really freed."""
        lacks = self._without(None, releasable=False) + cost_bytes - self.budget_bytes
        if lacks <= 0 and not preview:
            # Nobody's place is taken: the active model stays, and counts.
            self.release_while(lambda: self._without(None) + cost_bytes > self.budget_bytes)
            lacks = self._without(None) + cost_bytes - self.budget_bytes
        return max(lacks, 0)

    @property
    def component_advice(self) -> Message:
        return Message(
            "models.load_registry.advice.component_ram"
            if self._ram_limited
            else "models.load_registry.advice.component"
        )

    def component_cost(self, measured_rss_mb: int | None, file_sizes: list[int]) -> int:
        """Stories 15 and 16 (embedding, reranker): the RSS story 12 measured when declared,
        else the files' size plus the margin."""
        if measured_rss_mb:
            return measured_rss_mb * _MIB
        return sum(file_sizes) + self.margin_bytes

    def check_component(
        self, label: Any, cost_bytes: int, slot: str, *, preview: bool = False
    ) -> str | None:
        """The refusal (a `Message`), in figures, when loading `label` (a brick's component)
        into `slot` would exceed the budget, else `None`. S3, S24: the LLM workshop's models
        are released first when the load fits without them; `preview`: nothing loads now, nothing
        is released."""
        held = self._slots.get(slot)
        without = self._without(held)
        if without + cost_bytes <= self.budget_bytes:
            return None
        if self._without(held, releasable=False) + cost_bytes <= self.budget_bytes:
            if preview:
                return None
            if self.make_room(cost_bytes, slot):
                without = self._without(held)
                if without + cost_bytes <= self.budget_bytes:
                    return None
        return Message(
            "models.load_registry.component_refused",
            label=label,
            without=_in(_mo_unit, without),
            cost=_in(_mo, cost_bytes),
            budget=self._budget(_mo_unit),
            advice=self.component_advice,
        )

    def grant(
        self,
        label: str,
        cost_bytes: int,
        slot: str = GENERATIVE,
        *,
        in_process: bool = True,
        share: int | None = None,
        base: int | None = None,
        vram: int = 0,
        estimated_vram: bool = False,
    ) -> None:
        """`label` is loaded in `slot`: one holder per slot (the generative one: AD-8).
        `in_process`: its cost is in HarnessLab's RSS; `share`: what it weighs there, when
        known (lot E, E3); `base`: the RSS measured before its engine (story 24). B3: `vram`,
        a served model's part in video memory, `estimated_vram` when it is an estimate (F4)."""
        self._slots[slot] = _Grant(
            label,
            cost_bytes,
            in_process,
            share,
            base,
            base_with=frozenset(self._slots.keys() & self.releasable.keys()),
            vram=max(vram, 0),
            estimated_vram=estimated_vram,
        )

    def granted(self, slot: str = GENERATIVE) -> _Grant | None:
        """B3: what `slot`'s holder was granted (RAM cost, video memory part), if any."""
        return self._slots.get(slot)

    def release(self, slot: str = GENERATIVE) -> None:
        gone = self._slots.pop(slot, None)
        if slot not in self.releasable or gone is None:
            return
        for grant in list(self._slots.values()):  # S3, S24: their base no longer holds it
            if slot in grant.base_with:
                if grant.base is not None:
                    grant.base = max(grant.base - self._share(gone), 0)
                grant.base_with -= {slot}

    def holder(self, slot: str = GENERATIVE) -> str | None:
        grant = self._slots.get(slot)
        return grant.label if grant else None
