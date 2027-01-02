"""Q1: the text of an untrusted document, read in a child process bounded in time and memory.

`read_document` is the one door: Q18 (PDF) and Q16 (scanned pages) plug in behind it. The
document goes to the child (`_doc_extract.py`) through its standard input, so that it is never
written to a disk, not even as a temporary file. One child at a time in the whole process.

The memory bound: on Windows a job object, set by the parent before the child receives a byte
of the document; elsewhere `RLIMIT_AS`, set by the child on itself. On both, the parent also
measures the child every `POLL_S` and kills it beyond the bound: what is left where the system
refuses the other two.
"""

from __future__ import annotations

import ctypes
import json
import logging
import math
import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import psutil

from harness_lab.messages import Lazy, Message, number

ReadMode = Literal["text", "layout"]
DocKind = Literal["txt", "md", "docx", "pdf"]
DocReaderName = Literal["docling_rs_text", "docling_rs_layout", "pypdf", "stdlib"]

CHILD = Path(__file__).with_name("_doc_extract.py")
CHILD_MEMORY_MB = 256  # a 5 MB Word file stays under 60 MB; provisional, as [user_docs]
POLL_S = 0.05

# The codes of the child, and the message of each (`user_docs.*` in `content/messages.yaml`).
_CHILD_ERRORS = frozenset(
    {"mismatch", "encoding", "damaged", "dtd", "too_heavy", "no_text", "memory"}
)

logger = logging.getLogger(__name__)
_one_reader = threading.Lock()


class DocRefused(Exception):
    """A document that is not taken: `reason` is a `Message`, without any path nor content."""

    def __init__(self, reason: Message) -> None:
        super().__init__(reason.key)
        self.reason = reason


@dataclass(frozen=True)
class ExtractedDoc:
    text: str
    pages: int | None  # None: the format does not say (text, Markdown, Word)
    tables: int
    reader: DocReaderName
    seconds: float
    peak_rss_mb: float


def check_content(data: bytes, kind: DocKind) -> None:
    """The first bytes against the extension, then what no reader takes yet (the PDF)."""
    if kind == "pdf":
        agrees = b"%PDF-" in data[:1024]  # the format allows a few bytes before
    elif kind == "docx":
        agrees = data.startswith(b"PK\x03\x04")
    else:
        utf16 = data.startswith((b"\xff\xfe", b"\xfe\xff"))
        agrees = not data.startswith((b"PK\x03\x04", b"%PDF-")) and (utf16 or b"\0" not in data)
    if not agrees:
        raise DocRefused(Message("user_docs.mismatch"))
    if kind == "pdf":
        raise DocRefused(Message("user_docs.pdf_unavailable"))


def _child_argv() -> list[str]:
    """The seam the tests replace. The base interpreter, not the venv's: on Windows the
    latter is a launcher whose own child would escape the bounds; the standard library is
    enough. `-I -S`: no environment, no current folder, no site-packages."""
    python = getattr(sys, "_base_executable", None) or sys.executable
    return [python, "-I", "-S", "-X", "utf8", str(CHILD)]


def _child_env() -> dict[str, str]:
    """Nothing of ours (keys, proxy, folders): only what Windows needs to start Python."""
    return {k: os.environ[k] for k in ("SYSTEMROOT",) if k in os.environ}


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimits),
        ("IoInfo", ctypes.c_uint64 * 6),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


_EXTENDED_LIMIT_INFORMATION = 9
# One process, its memory bounded, no error box, ended with the job (so with HarnessLab).
_JOB_FLAGS = 0x0008 | 0x0100 | 0x0400 | 0x2000


class _Job:
    """Windows: the job object that bounds the child; elsewhere, nothing."""

    def __init__(self, proc: subprocess.Popen[bytes], memory_bytes: int) -> None:
        self.handle: int | None = None
        if sys.platform != "win32":
            return
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateJobObjectW.argtypes = (ctypes.c_void_p, ctypes.c_wchar_p)
        kernel.CreateJobObjectW.restype = ctypes.c_void_p
        kernel.SetInformationJobObject.argtypes = (
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_uint32,
        )
        kernel.AssignProcessToJobObject.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
        kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
        self.close_handle = kernel.CloseHandle
        limits = _ExtendedLimits(ProcessMemoryLimit=memory_bytes)
        limits.BasicLimitInformation.LimitFlags = _JOB_FLAGS
        limits.BasicLimitInformation.ActiveProcessLimit = 1
        job = kernel.CreateJobObjectW(None, None)
        if (
            job
            and kernel.SetInformationJobObject(
                job, _EXTENDED_LIMIT_INFORMATION, ctypes.byref(limits), ctypes.sizeof(limits)
            )
            and kernel.AssignProcessToJobObject(job, int(proc._handle))  # type: ignore[attr-defined]
        ):
            self.handle = job
            return
        logger.warning(
            "document reader: no job object (error %s), memory watched only",
            ctypes.get_last_error(),
        )
        if job:
            self.close_handle(job)

    def close(self) -> None:
        if self.handle is not None:
            self.close_handle(self.handle)
            self.handle = None


def _watch(
    proc: subprocess.Popen[bytes], deadline: float, memory_bytes: int, killed: list[str]
) -> None:
    """Kills the child past the time or the memory. In its own thread: `communicate` blocks
    on Windows while it writes to a child that does not read."""
    try:
        seen = psutil.Process(proc.pid)
    except psutil.Error:
        seen = None
    while proc.poll() is None:
        if time.monotonic() >= deadline:
            killed.append("timeout")
        else:
            try:
                if seen is not None and seen.memory_info().rss > memory_bytes:
                    killed.append("memory")
            except psutil.Error:
                pass  # it ended meanwhile
        if killed:
            proc.kill()
            return
        time.sleep(POLL_S)


def _run_child(payload: bytes, timeout_s: float) -> tuple[bytes, str | None]:
    """What the child wrote, and why it was killed (`timeout`, `memory`) if it was."""
    memory_bytes = CHILD_MEMORY_MB * 1024 * 1024
    kw: dict[str, Any] = {}
    if sys.platform == "win32":
        kw["creationflags"] = subprocess.DETACHED_PROCESS
    proc = subprocess.Popen(
        _child_argv(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,  # a traceback could quote the document
        env=_child_env(),
        **kw,
    )
    killed: list[str] = []
    job = None
    try:
        job = _Job(proc, memory_bytes)
        watcher = threading.Thread(
            target=_watch,
            args=(proc, time.monotonic() + timeout_s, memory_bytes, killed),
            daemon=True,
        )
        watcher.start()
        out, _ = proc.communicate(payload)
        watcher.join()
    finally:
        if proc.poll() is None:  # an unexpected error here: no child left behind
            proc.kill()
            proc.wait()
        if job is not None:
            job.close()
    return out, killed[0] if killed else None


def read_document(
    data: bytes,
    kind: DocKind,
    mode: ReadMode = "text",
    *,
    timeout_s: float = 30.0,
    max_chars: int = 300_000,
) -> ExtractedDoc:
    """The text of `data`, or `DocRefused`. Waits `timeout_s` at most for the document being
    read before it, then as much for its own."""
    if mode != "text":
        raise ValueError("the layout mode comes with Q16")
    check_content(data, kind)
    header = {
        "kind": kind,
        "max_chars": max_chars,
        "memory_mb": CHILD_MEMORY_MB,
        "cpu_s": math.ceil(timeout_s) + 1,
    }
    payload = json.dumps(header).encode("ascii") + b"\n" + data
    if not _one_reader.acquire(timeout=timeout_s):
        raise DocRefused(Message("user_docs.busy"))
    try:
        started = time.monotonic()
        out, killed = _run_child(payload, timeout_s)
        seconds = time.monotonic() - started
    except OSError as exc:
        logger.warning("document reader: cannot start (%s)", type(exc).__name__)
        raise DocRefused(Message("user_docs.reader_failed")) from None
    finally:
        _one_reader.release()
    if killed == "timeout":
        shown = Lazy(lambda lang: number(timeout_s, lang, 0 if timeout_s == int(timeout_s) else 1))
        raise DocRefused(Message("user_docs.timeout", seconds=shown))
    if killed == "memory":
        raise DocRefused(Message("user_docs.memory"))
    try:
        answer = json.loads(out)
        code = answer.get("error")
        if code is None:
            return ExtractedDoc(
                text=answer["text"],
                pages=None,
                tables=answer["tables"],
                reader="stdlib",
                seconds=round(seconds, 3),
                peak_rss_mb=answer["peak_rss_mb"],
            )
    except (ValueError, KeyError, AttributeError):
        code = "damaged"  # the child died without an answer
    if code == "too_long":  # `import_doc` says it against what the other documents take
        bound = Lazy(lambda lang: number(max_chars, lang))
        raise DocRefused(Message("user_docs.too_long", left=bound, max=bound))
    raise DocRefused(Message(f"user_docs.{code if code in _CHILD_ERRORS else 'damaged'}"))
