"""Q1: « Mes documents », the learner's own documents.

Only the extracted text is kept, never the original file: one JSON file per document,
`config.user_docs_dir(owner)/{doc_id}.json`, not encrypted, written whole or not at all
(temporary file then `os.replace`). It stays until « Effacer mes documents »; « Réinitialiser »
does not touch it. No path ever leaves this module, and no content goes to the logs.

Each function takes its `owner`: nothing here knows a session (the shared server, lot I).
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import secrets
import threading
import unicodedata
from datetime import UTC, datetime
from pathlib import Path, PureWindowsPath
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict

from harness_lab import config
from harness_lab.config import UserDocsLimits
from harness_lab.messages import Lazy, Message, number
from harness_lab.rag.corpus import DocText
from harness_lab.rag.doc_reader import (
    DocKind,
    DocReaderName,
    DocRefused,
    check_content,
    read_document,
)

DOC_ID = re.compile(r"doc_[0-9a-f]{16}")
TITLE_MAX = 200

# Windows' device names, with any extension: a title may become a file name (an export).
_RESERVED = frozenset(
    ["CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"]
    + [f"{port}{n}" for port in ("COM", "LPT") for n in "0123456789¹²³"]
)
_HIDDEN = frozenset({"Cc", "Cf", "Cs", "Zl", "Zp"})  # control, bidi marks, line separators
_NOT_IN_A_NAME = re.compile(r'[<>:"|?*/\\]')

logger = logging.getLogger(__name__)
_store = threading.RLock()  # the files of every owner: short holds, never during a reading
_erasures: dict[str, int] = {}  # owner -> times everything was erased
_removals: dict[str, int] = {}  # Q2: owner -> times something was, one document or all
LAB_FOLDER = "rag_lab"  # Q2: the workshop's vectors and indexes of these documents


class UserDoc(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str
    title_text: str  # the file's name, without its path
    kind: DocKind
    chars: int
    sha256: str  # of the extracted text: nothing is kept of the original file
    added_at: datetime
    suspect_chunks: int | None = None  # None: not looked for (Q5)
    suspect_model: str | None = None  # Q5: the id of the classifier that counted
    reader: DocReaderName


class _Stored(BaseModel):
    doc: UserDoc
    text: str
    suspect_spans: list[tuple[int, int]] = []  # Q5: positions in `text`, never its words


class ErasedDoc(BaseModel):
    doc_id: str
    title_text: str
    chars: int


class ErasureReport(BaseModel):
    """What was deleted: the texts, the files that held them (names within the owner's
    folder), and the files that could not be."""

    documents: list[ErasedDoc] = []
    files: list[str] = []
    remaining: list[str] = []


class UnknownDoc(LookupError):
    """No document of this owner has this id (or it is not one)."""


def clean_name(name: str) -> str:
    """The file's name alone, safe to show and to reuse as a file name: no folder nor drive,
    no control nor invisible character, no Windows device name. May be empty."""
    name = unicodedata.normalize("NFC", "".join(c for c in name if not _hidden(c)))
    name = _NOT_IN_A_NAME.sub("_", PureWindowsPath(name).name).strip().rstrip(". ")
    if name.split(".")[0].rstrip().upper() in _RESERVED:
        name = f"_{name}"
    if len(name) > TITLE_MAX:
        suffix = PureWindowsPath(name).suffix[:16]
        name = name[: TITLE_MAX - len(suffix)] + suffix
    return name


def _hidden(char: str) -> bool:
    return unicodedata.category(char) in _HIDDEN


def _count(n: int) -> Lazy:
    return Lazy(lambda lang: number(n, lang))


def _refused(key: str, **kw: object) -> DocRefused:
    return DocRefused(Message(f"user_docs.{key}", **kw))


def base64_size(size: int) -> int:
    """The characters `size` bytes take in base64, its padding included."""
    return 4 * ((size + 2) // 3)


def too_big(limits: UserDocsLimits) -> DocRefused:
    return _refused("too_big", max=_count(limits.max_file_mb))


def _path(owner: str, doc_id: str) -> Path:
    if not DOC_ID.fullmatch(doc_id):
        raise UnknownDoc
    return config.user_docs_dir(owner) / f"{doc_id}.json"


def _load(owner: str) -> list[_Stored]:
    """Under `_store`: the readable documents, the oldest first."""
    found = []
    folder = config.user_docs_dir(owner)
    for path in folder.glob("doc_*.json") if folder.is_dir() else ():
        if not DOC_ID.fullmatch(path.stem):
            continue
        try:
            stored = _Stored.model_validate_json(path.read_bytes())
        except (OSError, ValueError) as exc:  # never `exc` itself: pydantic quotes the text
            logger.warning("user document %s left out: %s", path.stem, type(exc).__name__)
            continue
        if stored.doc.doc_id == path.stem:
            found.append(stored)
    return sorted(found, key=lambda s: (s.doc.added_at, s.doc.doc_id))


def _check_room(stored: list[_Stored], limits: UserDocsLimits, adding: int = 1) -> int:
    """The characters left, or `DocRefused` when `adding` more characters do not fit."""
    if len(stored) >= limits.max_files:
        raise _refused("too_many", max=_count(limits.max_files))
    left = limits.max_total_chars - sum(s.doc.chars for s in stored)
    if adding > left:
        raise _refused("too_long", left=_count(max(0, left)), max=_count(limits.max_total_chars))
    return left


def _sweep(folder: Path) -> None:
    """Under `_store`, so that no write is going on: the text an interrupted write left is
    removed. A file still held (an antivirus) waits for the next time and blocks nothing."""
    for leftover in folder.glob("doc_*.tmp") if folder.is_dir() else ():
        try:
            leftover.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("unfinished document file not deleted: %s", type(exc).__name__)


def _write(owner: str, stored: _Stored) -> None:
    """Under `_store`: whole, or nothing."""
    target = _path(owner, stored.doc.doc_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    _sweep(target.parent)
    tmp = target.with_suffix(".tmp")
    try:
        with tmp.open("wb") as file:
            file.write(stored.model_dump_json().encode("utf-8"))
            file.flush()
            os.fsync(file.fileno())
        os.replace(tmp, target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def import_doc(owner: str, name: str, data: bytes, limits: UserDocsLimits | None = None) -> UserDoc:
    """`data` read, its text kept; `DocRefused` with its reason otherwise, nothing written."""
    limits = limits or config.load_config().user_docs
    config.user_docs_dir(owner)  # a bad owner is refused before anything is read
    title = clean_name(name)
    suffix = PureWindowsPath(title).suffix.lower().lstrip(".")
    if suffix != "pdf" and suffix not in limits.formats:
        raise _refused("format", formats=", ".join(f".{f}" for f in limits.formats))
    kind: DocKind = suffix  # type: ignore[assignment]
    if len(data) > limits.max_file_bytes:
        raise too_big(limits)
    if not data:
        raise _refused("no_text")
    check_content(data, kind)
    with _store:
        erasures = _erasures.get(owner, 0)
        left = _check_room(_load(owner), limits)
    try:
        read = read_document(data, kind, timeout_s=limits.extract_timeout_s, max_chars=left)
    except DocRefused as refused:
        if refused.reason.key != "user_docs.too_long":
            raise
        raise _refused("too_long", left=_count(left), max=_count(limits.max_total_chars)) from None
    with _store:
        if _erasures.get(owner, 0) != erasures:
            raise _refused("erased_meanwhile")  # « Effacer » leaves nothing behind it
        stored = _load(owner)
        _check_room(stored, limits, len(read.text))  # another import may have ended first
        doc = UserDoc(
            doc_id=f"doc_{secrets.token_hex(8)}",
            title_text=title,
            kind=kind,
            chars=len(read.text),
            sha256=hashlib.sha256(read.text.encode("utf-8")).hexdigest(),
            added_at=datetime.now(UTC),
            reader=read.reader,
        )
        try:
            _write(owner, _Stored(doc=doc, text=read.text))
        except OSError as exc:
            logger.warning("user document not written: %s", type(exc).__name__)
            raise _refused("not_written") from None
    return doc


def list_docs(owner: str) -> list[UserDoc]:
    """The owner's documents, the oldest first."""
    with _store:
        _sweep(config.user_docs_dir(owner))  # the text of a document that is not in the list
        return [s.doc for s in _load(owner)]


def read_texts(owner: str) -> list[DocText]:
    """The owner's documents as the RAG reads a corpus, the oldest first."""
    with _store:
        return [DocText(s.doc.doc_id, s.doc.title_text, s.text) for s in _load(owner)]


class ReadDoc(NamedTuple):
    """Q5: a document, its text and where its suspect passages are."""

    doc: UserDoc
    text: str
    suspect_spans: list[tuple[int, int]]


def read_docs(owner: str) -> list[ReadDoc]:
    """The owner's documents with their text, the oldest first."""
    with _store:
        return [ReadDoc(s.doc, s.text, s.suspect_spans) for s in _load(owner)]


def read_doc(owner: str, doc_id: str) -> ReadDoc | None:
    """One document with its text, `None` once it is gone."""
    return next((d for d in read_docs(owner) if d.doc.doc_id == doc_id), None)


def record_suspects(owner: str, doc_id: str, spans: list[tuple[int, int]], model_id: str) -> bool:
    """Q5: what the classifier found, written with the document. `False`, nothing written,
    when the document is gone: an erasure leaves nothing behind it."""
    with _store:
        stored = next((s for s in _load(owner) if s.doc.doc_id == doc_id), None)
        if stored is None:
            return False
        doc = stored.doc.model_copy(
            update={"suspect_chunks": len(spans), "suspect_model": model_id}
        )
        _write(owner, _Stored(doc=doc, text=stored.text, suspect_spans=spans))
    return True


def lab_dir(owner: str) -> Path:
    """Q2: where the RAG workshop keeps what it computes from these documents (their chunks
    are in it): with them, never in the workshop's shared folder."""
    return config.user_docs_dir(owner) / LAB_FOLDER


def removals(owner: str) -> int:
    """Q2: grows at each erasure: what was computed from documents read at another value may
    hold one that is gone."""
    with _store:
        return _removals.get(owner, 0)


def purge_lab(owner: str) -> ErasureReport:
    """Q2: what the workshop computed from the documents, deleted."""
    report = ErasureReport()
    with _store:
        _erase_tree(lab_dir(owner), config.user_docs_dir(owner), report)
    return report


def _erased(stored: list[_Stored], files: list[str]) -> list[ErasedDoc]:
    return [
        ErasedDoc(doc_id=s.doc.doc_id, title_text=s.doc.title_text, chars=s.doc.chars)
        for s in stored
        if f"{s.doc.doc_id}.json" in files
    ]


def _delete(path: Path, shown: str, report: ErasureReport) -> None:
    try:
        path.unlink()
    except OSError as exc:
        logger.warning("user document file %s not deleted: %s", shown, type(exc).__name__)
        report.remaining.append(shown)
    else:
        report.files.append(shown)


def erase_doc(owner: str, doc_id: str) -> ErasureReport:
    """One document deleted, and the workshop's indexes, which may hold its text; `UnknownDoc`
    when there is none (or `doc_id` is not an id)."""
    path = _path(owner, doc_id)
    report = ErasureReport()
    with _store:
        if not path.is_file():
            raise UnknownDoc
        _removals[owner] = _removals.get(owner, 0) + 1
        _sweep(path.parent)
        stored = _load(owner)
        _delete(path, path.name, report)
        _erase_tree(lab_dir(owner), path.parent, report)
        report.documents = _erased(stored, report.files)
    return report


def erase_all(owner: str) -> ErasureReport:
    """Everything under the owner's folder deleted, whatever a later story puts there (an
    index, structures, pages); a link is removed, never followed. An import being read then
    is refused at its end."""
    root = config.user_docs_dir(owner)
    report = ErasureReport()
    with _store:
        _erasures[owner] = _erasures.get(owner, 0) + 1
        _removals[owner] = _removals.get(owner, 0) + 1
        stored = _load(owner)
        _erase_tree(root, root, report)
        report.documents = _erased(stored, report.files)
    return report


def _erase_tree(top: Path, root: Path, report: ErasureReport) -> None:
    """Under `_store`: every file below `top` deleted, then the emptied folders; the names in
    the report are those within `root`, the owner's folder."""

    def unread(exc: OSError) -> None:
        """A folder that cannot be listed: what it holds is still there, and it is said."""
        if not isinstance(exc, FileNotFoundError):
            report.remaining.append(f"{Path(exc.filename).relative_to(root).as_posix()}/")

    for folder, folders, files in os.walk(top, topdown=False, onerror=unread):
        here = Path(folder)
        for name in sorted(files):
            path = here / name
            _delete(path, path.relative_to(root).as_posix(), report)
        for name in folders:
            _remove_folder(here / name)
    if top.is_dir():
        _remove_folder(top)


def _remove_folder(path: Path) -> None:
    """An emptied folder, or the link to one; one that still holds a file stays (the file is
    in `remaining`)."""
    try:
        if path.is_symlink() and os.name != "nt":
            path.unlink()
        else:
            path.rmdir()
    except OSError as exc:
        logger.warning("user document folder not deleted: %s", type(exc).__name__)
