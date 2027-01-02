"""Q1: the child process that reads an untrusted document (`rag/doc_reader.py` starts it).

Run by its path under `python -I -S`: the standard library only, nothing of HarnessLab, no
site-packages, no environment. It reads one header line of JSON then the document on stdin,
and writes one line of JSON on stdout: `{text, tables, peak_rss_mb}`, or `{error}` with a code.
It writes no file, and never follows a relationship, an image, a macro nor an external part.
"""

from __future__ import annotations

import codecs
import io
import json
import posixpath
import re
import sys
import zipfile
from collections.abc import Callable, Iterator
from typing import Any
from xml.parsers import expat

MAX_ENTRIES = 2000  # files in the archive; a Word file has a few dozen
MAX_XML_BYTES = 50 * 1024 * 1024  # decompressed, all the parts read together
BLOCK = 64 * 1024
CENTRAL_ENTRY = b"PK\x01\x02"  # one per file in the archive's directory

_W = (
    "http://schemas.openxmlformats.org/wordprocessingml/2006/main ",
    "http://purl.oclc.org/ooxml/wordprocessingml/main ",  # « Strict Open XML »
)
_FALLBACK = "http://schemas.openxmlformats.org/markup-compatibility/2006 Fallback"
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\ufeff]")
_BINARY = re.compile(rb"[\x00-\x08\x0e-\x1f]")


class Refused(Exception):
    """The document cannot be read: `code` names the reason (`user_docs.*` in the parent)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def clean(text: str) -> str:
    """One kind of line end, no control character (tab and line feed kept)."""
    return _CONTROL.sub("", text.replace("\r\n", "\n").replace("\r", "\n")).strip()


def decode(data: bytes) -> str:
    """UTF-8, UTF-16 with its mark, else Windows-1252 (the old Notepad's)."""
    try:
        if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
            return data.decode("utf-16")
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    if _BINARY.search(data):  # neither UTF-8 nor a text of the single-byte era
        raise Refused("mismatch")
    try:
        return data.decode("cp1252")
    except UnicodeDecodeError:
        raise Refused("encoding") from None


class Parts:
    """The parts of a Word archive, their decompressed size counted while they are read."""

    def __init__(self, data: bytes) -> None:
        if data.count(CENTRAL_ENTRY) > MAX_ENTRIES:  # before `zipfile` builds its list
            raise Refused("too_heavy")
        self.zip = zipfile.ZipFile(io.BytesIO(data))
        self.read = 0

    def has(self, name: str) -> bool:
        return name in self.zip.NameToInfo

    def blocks(self, name: str) -> Iterator[bytes]:
        info = self.zip.getinfo(name)
        if info.flag_bits & 0x1 or info.compress_type not in (
            zipfile.ZIP_STORED,
            zipfile.ZIP_DEFLATED,
        ):
            raise Refused("damaged")
        # The announced size is not believed: `zipfile` would stop there, whatever follows.
        # Beyond our own bound, it reads to the real end, and the checksum is the whole part's.
        info.file_size = MAX_XML_BYTES + BLOCK
        with self.zip.open(info) as part:
            while block := part.read(BLOCK):
                self.read += len(block)
                if self.read > MAX_XML_BYTES:
                    raise Refused("too_heavy")
                yield block

    def parse(self, name: str, **handlers: Callable[..., None]) -> None:
        parser = expat.ParserCreate(namespace_separator=" ")

        def refuse(*_: Any) -> None:
            raise Refused("dtd")

        parser.StartDoctypeDeclHandler = refuse
        parser.EntityDeclHandler = refuse
        parser.ExternalEntityRefHandler = refuse
        for handler, function in handlers.items():
            setattr(parser, handler, function)
        for block in self.blocks(name):
            parser.Parse(block, False)
        parser.Parse(b"", True)


def main_part(parts: Parts) -> str:
    """The part that holds the text, as the archive's own relationships name it."""
    found = ["word/document.xml"]

    def start(name: str, attributes: dict[str, str]) -> None:
        if (
            name.endswith(" Relationship")
            and attributes.get("Type", "").endswith("/officeDocument")
            and attributes.get("TargetMode") != "External"
        ):
            target = attributes.get("Target", "").lstrip("/")
            found.insert(0, posixpath.normpath(target))

    if parts.has("_rels/.rels"):
        parts.parse("_rels/.rels", StartElementHandler=start)
    for name in found:
        if name.startswith("word/") and parts.has(name):
            return name
    raise Refused("mismatch")  # an archive, not a Word document


class WordText:
    """The text of a WordprocessingML part: paragraphs apart by an empty line, a table row
    per line, its cells apart by a tab. Left out: field codes and deleted text (their own
    elements), text moved elsewhere, and the second copy of a text box (`Fallback`)."""

    def __init__(self, max_chars: int) -> None:
        self.max_chars = max_chars
        self.pieces: list[str] = []
        self.chars = 0
        self.tables = 0
        self.cells = 0  # depth of table cells
        self.skipped = 0  # depth inside an element left out
        self.runs = 0
        self.in_text = False

    @staticmethod
    def _local(name: str) -> str | None:
        return next((name[len(ns) :] for ns in _W if name.startswith(ns)), None)

    def start(self, name: str, _: dict[str, str]) -> None:
        tag = self._local(name)
        if self.skipped or name == _FALLBACK or tag == "moveFrom":
            self.skipped += 1
            return
        if tag == "r":
            self.runs += 1
        elif tag == "t":
            self.in_text = True
        elif tag == "tbl":
            self.tables += 1
        elif tag == "tc":
            self.cells += 1
        elif self.runs and tag == "tab":  # outside a run, the definition of a tab stop
            self.pieces.append("\t")
        elif self.runs and tag in ("br", "cr"):
            self.pieces.append("\n")
        elif tag == "noBreakHyphen":
            self.pieces.append("-")

    def end(self, name: str) -> None:
        if self.skipped:
            self.skipped -= 1
            return
        tag = self._local(name)
        if tag == "r":
            self.runs -= 1
        elif tag == "t":
            self.in_text = False
        elif tag == "p":
            self.pieces.append(" " if self.cells else "\n\n")
        elif tag == "tc":
            self.cells -= 1
            self.pieces.append("\t")
        elif tag == "tr":
            self.pieces.append("\n")
        elif tag == "tbl":
            self.pieces.append("\n")

    def data(self, text: str) -> None:
        if self.in_text and not self.skipped:
            self.chars += len(text)
            if self.chars > self.max_chars:
                raise Refused("too_long")
            self.pieces.append(text)

    def text(self) -> str:
        # Tried once per run of blanks: without the look-behind, a long run takes minutes.
        joined = re.sub(r"(?<![ \t])[ \t]+\n", "\n", "".join(self.pieces))
        return re.sub(r"\n{3,}", "\n\n", joined)


def read_docx(data: bytes, max_chars: int) -> tuple[str, int]:
    parts = Parts(data)
    found = WordText(max_chars)
    parts.parse(
        main_part(parts),
        StartElementHandler=found.start,
        EndElementHandler=found.end,
        CharacterDataHandler=found.data,
    )
    return found.text(), found.tables


def extract(data: bytes, kind: str, max_chars: int) -> dict[str, Any]:
    try:
        raw, tables = read_docx(data, max_chars) if kind == "docx" else (decode(data), 0)
        text = clean(raw)
        if not text:
            raise Refused("no_text")
        if len(text) > max_chars:
            raise Refused("too_long")
    except Refused as refused:
        return {"error": refused.code}
    except MemoryError:
        return {"error": "memory"}
    except expat.ExpatError as exc:  # expat says itself that it has no memory left
        no_memory = exc.code == expat.errors.codes[expat.errors.XML_ERROR_NO_MEMORY]
        return {"error": "memory" if no_memory else "damaged"}
    except Exception:  # noqa: BLE001 - whatever a damaged file breaks; its text goes nowhere
        return {"error": "damaged"}
    return {"text": text, "tables": tables}


def limit_self(memory_mb: int, cpu_s: int) -> None:
    """Linux, macOS: the limits a process sets on itself. Windows: the parent's job object."""
    try:
        import resource
    except ImportError:
        return
    limits = (
        (resource.RLIMIT_AS, memory_mb * 1024 * 1024),
        (resource.RLIMIT_CPU, cpu_s),
        (resource.RLIMIT_FSIZE, 0),  # no file can be written
    )
    for name, value in limits:
        try:
            resource.setrlimit(name, (value, value))
        except (OSError, ValueError):
            pass  # macOS refuses some of them: the parent watches the memory and the time


def peak_rss_mb() -> float:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                *((f"unused{i}", ctypes.c_size_t) for i in range(7)),
            ]

        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        query = kernel.K32GetProcessMemoryInfo
        query.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD)
        counters = Counters(cb=ctypes.sizeof(Counters))
        query(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb)
        peak = counters.PeakWorkingSetSize
    elif sys.platform == "linux":
        # Not `ru_maxrss`: across `exec` it keeps the peak of the process that started this
        # one. `VmHWM` belongs to this program's own memory.
        with open("/proc/self/status", encoding="ascii", errors="replace") as status:
            peak = next(int(x.split()[1]) * 1024 for x in status if x.startswith("VmHWM:"))
    else:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss  # bytes on macOS
    return round(peak / 1024 / 1024, 1)


def main() -> int:
    header = json.loads(sys.stdin.buffer.readline())
    limit_self(header["memory_mb"], header["cpu_s"])
    try:
        data = sys.stdin.buffer.read()
        answer = extract(data, header["kind"], header["max_chars"])
        answer["peak_rss_mb"] = peak_rss_mb()
        line = json.dumps(answer)
    except MemoryError:
        line = '{"error": "memory"}'
    sys.stdout.buffer.write(line.encode("ascii"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
