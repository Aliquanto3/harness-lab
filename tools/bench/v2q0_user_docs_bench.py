"""V2 story Q0 bench: reading, importing and indexing the learner's own documents.

Spec: `_bmad-output/specs/spec-harness-lab-v2-modeles-donnees/` (story Q0, decisions 30, 37, 39).
Modelled on `v12s2_system_one_bench.py` (same peak measure). It adds no dependency to the project:
docling-rs, pypdf, pypdfium2 and LiteParse come from `uv run --with <package>==<pinned version>`,
never from pyproject.toml. Only the standard library is imported at module level, so
`tests/test_v2q0_user_docs_bench.py` tests the pure logic without any of them.

Documents are generated from the fictitious Exemplia corpus, never real documents.

Commands (from the repository root; real runs need `--confirm-idle`, never run in CI):

    uv run python tools/bench/v2q0_user_docs_bench.py dry-run
    uv run python tools/bench/v2q0_user_docs_bench.py index --confirm-idle
    uv run python tools/bench/v2q0_user_docs_bench.py hostile --confirm-idle
    uv run python tools/bench/v2q0_user_docs_bench.py readers --confirm-idle
    uv run python tools/bench/v2q0_user_docs_bench.py models --confirm-idle
    uv run python tools/bench/v2q0_user_docs_bench.py readers --confirm-idle \\
        --ocria-nano --accept-ocria-license          # only Anael, after reading the licence
    uv run python tools/bench/v2q0_user_docs_bench.py report

OCRia-nano is never downloaded unless both `--ocria-nano` and `--accept-ocria-license` are given.
"""

# ruff: noqa: E501  (French report and licence texts, long single-line strings)
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
import zipfile
import zlib
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SCRIPT = "tools/bench/v2q0_user_docs_bench.py"
SPEC_DIR = ROOT / "_bmad-output" / "specs" / "spec-harness-lab-v2-modeles-donnees"
REPORT_PATH = SPEC_DIR / "rapport-banc-q0.md"
RESULTS_DIR = HERE / "results"

# Pinned versions (2026-12-20): installed only through `uv run --with`.
DOCLING_VERSION = "2.114.0"
PYPDF_VERSION = "7.4.2"
PYPDFIUM2_VERSION = "5.15.2"
LITEPARSE_VERSION = "2.26.0"
ONNXRUNTIME_PROJECT_VERSION = "1.23.2"
PINS = {
    "docling": f"docling-rs=={DOCLING_VERSION}",
    "pypdf": f"pypdf=={PYPDF_VERSION}",
    "pypdfium2": f"pypdfium2=={PYPDFIUM2_VERSION}",
    "liteparse": f"liteparse=={LITEPARSE_VERSION}",
}

# Sizes, bounds and thresholds of the story.
INDEX_SIZES = (50_000, 150_000, 300_000)
INDEX_FILES = 20
CHUNK_MAX_CHARS = 700  # [rag] chunk_max_chars of harness-lab.toml
RAM_BUDGET_MB = 4096
HOSTILE_PAGES = 500
DOCX_MAX_UNCOMPRESSED = 50 * 1024 * 1024
DOCX_BENCH_RSS_LIMIT_MB = 400  # the extraction must not grow the process beyond this
TEXT_MAX_MB = 300
TEXT_MAX_S_PER_PAGE = 1.0
LAYOUT_MAX_MB = 3072
LAYOUT_MAX_S_PER_PAGE = 15.0
SCAN_WORDS_MIN = 0.90
ANNOUNCED = {"layout_ocr_peak_mb": 2800, "text_peak_mb": 74, "docx_peak_mb": 41}
OCRIA_LICENCE = (
    "OCRia-nano Model License : recherche, enseignement non lucratif et évaluation gratuits ; "
    "usage commercial limité (au-delà de 2 M$ de chiffre d'affaires, licence payante). "
    "Jamais candidat à la voie par défaut."
)

PDF_PAGE_W, PDF_PAGE_H = 595, 842
REF_TABLE = [
    ["Reference", "Quantite", "Prix"],
    ["EX-100", "12", "340"],
    ["EX-205", "7", "89"],
    ["EX-318", "30", "1250"],
]


# --------------------------------------------------------------------------------------
# Measure helpers.
# --------------------------------------------------------------------------------------


def rss_mb() -> int | None:
    try:
        import psutil

        return psutil.Process().memory_info().rss >> 20
    except ImportError:
        return None


def peak_rss_mb() -> int | None:
    """The process's RSS high-water mark in MB (Windows `peak_wset`, Linux `VmHWM`)."""
    if sys.platform.startswith("linux"):
        try:
            for line in (
                Path("/proc/self/status").read_text(encoding="ascii", errors="replace").splitlines()
            ):
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) >> 10
        except (OSError, ValueError, IndexError):
            pass
    try:
        import psutil

        info = psutil.Process().memory_info()
        if hasattr(info, "peak_wset"):
            return info.peak_wset >> 20
    except ImportError:
        pass
    try:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return peak >> 20 if sys.platform == "darwin" else peak >> 10
    except (ImportError, AttributeError):
        return None


def free_ram_mb() -> int | None:
    try:
        import psutil

        return psutil.virtual_memory().available >> 20
    except ImportError:
        return None


def machine_info() -> dict:
    fonts = []
    for d in (Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", Path("/usr/share/fonts")):
        if d.is_dir():
            fonts.append({"dir": d.name, "count": sum(1 for _ in d.rglob("*") if _.is_file())})
    ram = None
    try:
        import psutil

        ram = psutil.virtual_memory().total >> 20
    except ImportError:
        pass
    return {
        "date": date.today().isoformat(),
        "platform": sys.platform,
        "python": sys.version.split()[0],
        "cpu_count": os.cpu_count(),
        "ram_total_mb": ram,
        "ram_free_mb": free_ram_mb(),
        "fonts": fonts,
    }


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


# --------------------------------------------------------------------------------------
# Text of the measure: the Exemplia corpus, repeated up to a number of characters.
# --------------------------------------------------------------------------------------


def exemplia_texts(lang: str = "fr") -> list[tuple[str, str]]:
    """(title, text) of the active Exemplia documents."""
    from harness_lab.rag.corpus import load_rag_content, read_documents

    return [(d.title_text, d.text) for d in read_documents(load_rag_content(lang), lang)]


def make_texts(
    n_chars: int, n_files: int, base: Sequence[tuple[str, str]]
) -> list[tuple[str, str]]:
    """`n_files` documents of about n_chars / n_files characters, cut from the base texts
    repeated; the total is exactly `n_chars` (the last file takes the remainder)."""
    if not base or n_files < 1 or n_chars < n_files:
        raise ValueError("base vide ou tailles incohérentes")
    pool = "\n\n".join(t for _, t in base)
    per = n_chars // n_files
    out = []
    for i in range(n_files):
        size = per + (n_chars - per * n_files if i == n_files - 1 else 0)
        start = (i * 997) % len(pool)
        text = (pool[start:] + "\n\n" + pool) * (size // len(pool) + 2)
        out.append((f"Document {i + 1:02d}", text[:size]))
    return out


# --------------------------------------------------------------------------------------
# Document generators (standard library only).
# --------------------------------------------------------------------------------------


def _pdf_escape(text: str) -> str:
    safe = text.encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_pdf(
    page_streams: Sequence[bytes], images: Sequence[tuple[int, int, bytes] | None] = ()
) -> bytes:
    """A PDF with one content stream per page (Helvetica); `images[i]` is an optional
    (width, height, gray bytes) drawn full page on page i, Flate-compressed."""
    objs: list[bytes] = [b"", b"", b""]  # 1 catalog, 2 pages, 3 font (filled below)
    kids = []
    for i, stream in enumerate(page_streams):
        img = images[i] if i < len(images) else None
        page_id = len(objs) + 1
        content_id = page_id + 1
        res = b"/Font << /F1 3 0 R >>"
        if img:
            res += b" /XObject << /Im0 %d 0 R >>" % (page_id + 2)
        objs.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Resources << %s >> "
            b"/Contents %d 0 R >>" % (PDF_PAGE_W, PDF_PAGE_H, res, content_id)
        )
        if img:
            stream = b"q %d 0 0 %d 0 0 cm /Im0 Do Q\n" % (PDF_PAGE_W, PDF_PAGE_H) + stream
        objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        if img:
            w, h, raw = img
            data = zlib.compress(raw)
            objs.append(
                b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceGray "
                b"/BitsPerComponent 8 /Filter /FlateDecode /Length %d >>\nstream\n"
                % (w, h, len(data))
                + data
                + b"\nendstream"
            )
        kids.append(page_id)
    objs[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(b"%d 0 R" % k for k in kids),
        len(kids),
    )
    objs[2] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for n, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % n + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return bytes(out)


def text_page_stream(lines: Sequence[str], size: int = 11, top: int = 800, lead: int = 14) -> bytes:
    ops = [b"BT /F1 %d Tf %d TL 50 %d Td" % (size, lead, top)]
    for line in lines:
        ops.append(b"(%s) Tj T*" % _pdf_escape(line).encode("latin-1"))
    ops.append(b"ET")
    return b"\n".join(ops)


def wrap_lines(text: str, width: int = 90) -> list[str]:
    lines: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        words = para.split()
        cur = ""
        for w in words:
            if cur and len(cur) + 1 + len(w) > width:
                lines.append(cur)
                cur = w
            else:
                cur = f"{cur} {w}".strip()
        if cur:
            lines.append(cur)
        lines.append("")
    return lines


def make_text_pdf(text: str, pages: int = 1, lines_per_page: int = 52) -> bytes:
    lines = wrap_lines(text)
    streams = []
    for p in range(pages):
        chunk = lines[p * lines_per_page : (p + 1) * lines_per_page] or [f"Page {p + 1}"]
        streams.append(text_page_stream(chunk))
    return build_pdf(streams)


def make_table_pdf(intro: str, table: Sequence[Sequence[str]] = REF_TABLE) -> bytes:
    """One page: a paragraph, then a ruled table (lines drawn, one text per cell)."""
    col_w, row_h, x0, y0 = 120, 24, 60, 600
    ops = [text_page_stream(wrap_lines(intro)[:14], top=800)]
    rows, cols = len(table), len(table[0])
    draw = []
    for r in range(rows + 1):
        y = y0 - r * row_h
        draw.append(b"%d %d m %d %d l S" % (x0, y, x0 + cols * col_w, y))
    for c in range(cols + 1):
        x = x0 + c * col_w
        draw.append(b"%d %d m %d %d l S" % (x, y0, x, y0 - rows * row_h))
    for r, row in enumerate(table):
        for c, cell in enumerate(row):
            draw.append(
                b"BT /F1 11 Tf %d %d Td (%s) Tj ET"
                % (x0 + c * col_w + 6, y0 - r * row_h - 16, _pdf_escape(cell).encode("latin-1"))
            )
    return build_pdf([b"\n".join([*ops, b"0.8 w", *draw])])


def make_blank_pdf(pages: int = 1) -> bytes:
    """A PDF without any text (the hostile 'PDF sans texte')."""
    return build_pdf([b"0.9 g 100 100 200 200 re f" for _ in range(pages)])


def make_many_pages_pdf(pages: int = HOSTILE_PAGES) -> bytes:
    return build_pdf(
        [text_page_stream([f"Page {p + 1} du banc, texte fictif Exemplia."]) for p in range(pages)]
    )


def docx_bytes(paragraphs: Sequence[str], table: Sequence[Sequence[str]] | None = None) -> bytes:
    from io import BytesIO
    from xml.sax.saxutils import escape

    body = "".join(f"<w:p><w:r><w:t>{escape(p)}</w:t></w:r></w:p>" for p in paragraphs)
    if table:
        body += (
            "<w:tbl>"
            + "".join(
                "<w:tr>"
                + "".join(f"<w:tc><w:p><w:r><w:t>{escape(c)}</w:t></w:r></w:p></w:tc>" for c in row)
                + "</w:tr>"
                for row in table
            )
            + "</w:tbl>"
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        z.writestr(
            "_rels/.rels",
            '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        )
        z.writestr("word/document.xml", xml)
    return buf.getvalue()


def docx_bomb_bytes(uncompressed: int) -> bytes:
    """A DOCX whose `word/document.xml` is `uncompressed` bytes once decompressed (a few KB
    on disk): the hostile 'archive décompressée au-delà de la borne'."""
    from io import BytesIO

    head = b'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
    unit = b"<w:p><w:r><w:t>aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa</w:t></w:r></w:p>"
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        with z.open("word/document.xml", "w", force_zip64=True) as f:
            f.write(head)
            written = len(head)
            block = unit * 1024
            while written < uncompressed:
                f.write(block[: uncompressed - written])
                written += min(len(block), uncompressed - written)
    return buf.getvalue()


def png_gray(width: int, height: int, raw: bytes) -> bytes:
    """A grayscale 8-bit PNG from `height` rows of `width` bytes (stdlib)."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return (
            struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
        )

    rows = b"".join(b"\x00" + raw[y * width : (y + 1) * width] for y in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


# --------------------------------------------------------------------------------------
# Readers written with the standard library (the fallback of the story and the dry run).
# --------------------------------------------------------------------------------------


class DocTooLarge(ValueError):
    """The decompressed archive went over the bound: the extraction stopped on it."""


def read_bounded(stream, limit: int) -> bytes:
    """Reads a binary stream block by block and stops with `DocTooLarge` as soon as more than
    `limit` bytes came out: the real guard, whatever the archive declares."""
    received = bytearray()
    while True:
        block = stream.read(1 << 20)
        if not block:
            return bytes(received)
        received += block
        if len(received) > limit:
            raise DocTooLarge(f"décompressé > {limit} octets")


def read_docx_bounded(data: bytes, max_uncompressed: int = DOCX_MAX_UNCOMPRESSED) -> str:
    """The text of a DOCX by the standard library. The declared sizes are not trusted: the
    stream is counted while it is read and stops on the bound (`DocTooLarge`)."""
    from io import BytesIO
    from xml.sax.saxutils import unescape

    with zipfile.ZipFile(BytesIO(data)) as z:
        info = z.getinfo("word/document.xml")
        if info.file_size > max_uncompressed:
            raise DocTooLarge(f"déclaré {info.file_size} octets > {max_uncompressed}")
        with z.open(info) as f:
            received = read_bounded(f, max_uncompressed)
    xml = received.decode("utf-8", errors="replace")
    xml = xml.replace("</w:p></w:tc>", "</w:tc>").replace("</w:tr>", "\n")
    xml = xml.replace("</w:tc>", " | ").replace("</w:p>", "\n")
    xml = re.sub(r"<[^>]+>", "", xml)
    return unescape(xml)


def naive_pdf_text(data: bytes) -> str:
    """Text of a PDF made by this bench (uncompressed `(text) Tj`): the dry-run reader. A real
    PDF is read by pypdf or docling-rs, never by this."""
    if not data.startswith(b"%PDF"):
        raise ValueError("le contenu ne correspond pas à l'extension")
    found = re.findall(rb"\((.*?)(?<!\\)\) Tj", data, flags=re.S)
    return "\n".join(f.decode("latin-1").replace("\\(", "(").replace("\\)", ")") for f in found)


def pdf_page_count(data: bytes) -> int:
    return len(re.findall(rb"/Type /Page\b(?!s)", data))


def sniff_kind(data: bytes) -> str:
    """The kind of a file by its first bytes: the 'fichier renommé' check."""
    if data.startswith(b"%PDF"):
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(b"PK\x03\x04"):
        return "zip"
    return "text"


def extension_matches(name: str, data: bytes) -> bool:
    ext = Path(name).suffix.lower().lstrip(".")
    kind = sniff_kind(data)
    return {
        "pdf": kind == "pdf",
        "png": kind == "png",
        "jpg": kind == "jpeg",
        "jpeg": kind == "jpeg",
        "docx": kind == "zip",
        "txt": kind == "text",
        "md": kind == "text",
    }.get(ext, False)


# --------------------------------------------------------------------------------------
# Quality metrics (pure).
# --------------------------------------------------------------------------------------

_WORD = re.compile(r"[\w'-]+", re.UNICODE)


def words(text: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(text)]


def words_found_rate(reference: str, read: str) -> float:
    """Share of the reference's distinct words found in the text read (1.0 if no reference)."""
    ref = set(words(reference))
    if not ref:
        return 1.0
    got = set(words(read))
    return len(ref & got) / len(ref)


def parse_md_tables(markdown: str) -> list[list[list[str]]]:
    """Markdown pipe tables of a text: each a list of rows of cells (separator rows dropped)."""
    tables: list[list[list[str]]] = []
    cur: list[list[str]] = []
    for line in markdown.splitlines() + [""]:
        s = line.strip()
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c) and any(cells):
                continue
            cur.append(cells)
        elif cur:
            tables.append(cur)
            cur = []
    return tables


def table_read(markdown: str, reference: Sequence[Sequence[str]] = REF_TABLE) -> bool:
    """True when a table of the text has the reference's rows, columns and cells."""
    ref = [[c.strip().lower() for c in row] for row in reference]
    return any([[c.lower() for c in row] for row in t] == ref for t in parse_md_tables(markdown))


# --------------------------------------------------------------------------------------
# Indexing (part 1).
# --------------------------------------------------------------------------------------


class FakeEmbedder:
    """Deterministic 8-dimension vectors from a hash: the dry run, no model."""

    model_id = "fake-hash-8"
    dims = 8

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        out = []
        for t in texts:
            d = hashlib.sha256(t.encode("utf-8")).digest()
            v = [b / 255 + 0.01 for b in d[: self.dims]]
            n = sum(x * x for x in v) ** 0.5
            out.append([x / n for x in v])
        return out

    def embed_queries(self, texts: Sequence[str]) -> list[list[float]]:
        return self.embed_passages(texts)


def open_index_embedder(kind: str):
    """'fake' (dry run), 'brique' (the [rag.embedding] model) or 'atelier' (fastembed)."""
    if kind == "fake":
        return FakeEmbedder()
    from harness_lab import config

    if kind == "brique":
        from harness_lab.models.embedding import open_embedder

        model, why = config.load_config().rag_embedding
        if model is None:
            raise RuntimeError(f"embedding de la brique indisponible : {why}")
        return open_embedder(model)
    if kind == "atelier":
        from harness_lab.models.embedding import FastembedEmbedder

        return FastembedEmbedder("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", 384)
    raise ValueError(kind)


def measure_index(n_chars: int, kind: str, base: Sequence[tuple[str, str]], work: Path) -> dict:
    """Chunk and index `n_chars` characters in INDEX_FILES files; duration, peak, index size."""
    from harness_lab.rag.corpus import DocText, chunk_documents
    from harness_lab.rag.index import VecUnavailable, passage_text, write_index

    texts = make_texts(n_chars, INDEX_FILES, base)
    docs = [DocText(f"u{i:02d}", title, text) for i, (title, text) in enumerate(texts)]
    t0 = time.perf_counter()
    embedder = open_index_embedder(kind)
    load_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    chunks = chunk_documents(docs, CHUNK_MAX_CHARS)
    chunk_s = time.perf_counter() - t1
    t2 = time.perf_counter()
    vectors = []
    for c in chunks:
        vectors += embedder.embed_passages([passage_text(c)])
    embed_s = time.perf_counter() - t2
    out = {
        "embedder": kind,
        "model_id": embedder.model_id,
        "chars": sum(len(t) for _, t in texts),
        "files": INDEX_FILES,
        "chunks": len(chunks),
        "load_s": round(load_s, 2),
        "chunk_s": round(chunk_s, 3),
        "embed_s": round(embed_s, 2),
        "peak_rss_mb": peak_rss_mb(),
    }
    path = work / f"index-{kind}-{n_chars}.sqlite"
    t3 = time.perf_counter()
    try:
        write_index(
            path,
            chunks,
            vectors,
            model_id=embedder.model_id,
            dims=embedder.dims,
            chunk_max_chars=CHUNK_MAX_CHARS,
        )
        out["write_s"] = round(time.perf_counter() - t3, 3)
        out["index_bytes"] = path.stat().st_size
    except VecUnavailable as exc:
        out["index_bytes"] = None
        out["index_note"] = f"sqlite-vec indisponible : {exc}"[:200]
    out["duration_s"] = round(load_s + chunk_s + embed_s + out.get("write_s", 0), 2)
    out["fits_budget"] = fits_budget(out["peak_rss_mb"])
    return out


def fits_budget(peak_mb: int | float | None, budget: int = RAM_BUDGET_MB) -> bool | None:
    return None if peak_mb is None else peak_mb <= budget


# --------------------------------------------------------------------------------------
# Hostile cases (part 1).
# --------------------------------------------------------------------------------------


def run_hostile(
    work: Path,
    *,
    pages: int = HOSTILE_PAGES,
    bound: int = DOCX_MAX_UNCOMPRESSED,
    bomb: int | None = None,
) -> dict:
    """Blank PDF, many-page PDF, DOCX over the bound, renamed file. Each case is a verdict,
    never an exception; the DOCX case also gives the RSS growth during the extraction."""
    out: dict = {}
    blank = make_blank_pdf()
    out["pdf_sans_texte"] = {
        "pages": pdf_page_count(blank),
        "text_chars": len(naive_pdf_text(blank).strip()),
        "refused_as_empty": not naive_pdf_text(blank).strip(),
    }
    t0 = time.perf_counter()
    many = make_many_pages_pdf(pages)
    text = naive_pdf_text(many)
    out["pdf_500_pages"] = {
        "pages": pdf_page_count(many),
        "bytes": len(many),
        "text_chars": len(text),
        "seconds_naive_read": round(time.perf_counter() - t0, 2),
    }
    big = docx_bomb_bytes(bomb if bomb is not None else bound * 2)
    before = rss_mb()
    try:
        read_docx_bounded(big, bound)
        stopped, why = False, ""
    except DocTooLarge as exc:
        stopped, why = True, str(exc)
    # the declared size is not trusted: the stream itself is counted and stops on the bound
    from io import BytesIO

    with zipfile.ZipFile(BytesIO(big)) as z, z.open("word/document.xml") as f:
        try:
            read_bounded(f, bound)
            stream_stopped = False
        except DocTooLarge:
            stream_stopped = True
    after_peak = peak_rss_mb()
    growth = None if before is None or after_peak is None else max(0, after_peak - before)
    out["docx_trop_gros"] = {
        "archive_bytes": len(big),
        "bound": bound,
        "stopped_on_bound": stopped,
        "stream_stopped_on_bound": stream_stopped,
        "reason": why,
        "rss_before_mb": before,
        "rss_peak_mb": after_peak,
        "rss_growth_mb": growth,
        "within_limit": growth is None or growth <= DOCX_BENCH_RSS_LIMIT_MB,
    }
    png = png_gray(2, 2, b"\x00\xff\xff\x00")
    (work / "page.pdf").write_bytes(png)
    out["fichier_renomme"] = {
        "name": "page.pdf",
        "sniffed": sniff_kind(png),
        "refused": not extension_matches("page.pdf", png),
    }
    return out


# --------------------------------------------------------------------------------------
# Reader children (part 2 and 3): run in their own process under `uv run --with`.
# --------------------------------------------------------------------------------------

READERS = {
    "docling_text": {"pkg": "docling", "label": "docling-rs, texte seul (text_layer_only)"},
    "docling_layout": {"pkg": "docling", "label": "docling-rs, mise en page et tableaux"},
    "docling_layout_ocr": {"pkg": "docling", "label": "docling-rs, mise en page, tableaux et OCR"},
    "pypdf": {"pkg": "pypdf", "label": "pypdf (repli, texte seul)"},
    "pypdfium2": {"pkg": "pypdfium2", "label": "pypdfium2 (repli, texte et rendu)"},
    "liteparse_ocria": {
        "pkg": "liteparse",
        "label": "LiteParse + OCRia-nano (évaluation)",
        "ocria": True,
    },
}


def _docling_converter(mode: str):  # pragma: no cover - needs docling-rs
    import docling_rs as d

    if mode == "docling_text":
        return d.DocumentConverter(text_layer_only=True)
    opts = d.PdfPipelineOptions(do_ocr=(mode == "docling_layout_ocr"), do_table_structure=True)
    try:
        opts.accelerator_options.num_threads = 1  # one processing thread: the memory of one page
    except Exception:  # noqa: BLE001 - option absent from this build, noted by the caller
        pass
    return d.DocumentConverter(
        format_options={d.InputFormat.PDF: d.PdfFormatOption(pipeline_options=opts)}
    )


def read_with(reader: str, path: Path) -> str:  # pragma: no cover - needs the packages
    """The text (Markdown when the reader gives it) of one file."""
    if reader.startswith("docling"):
        conv = _docling_converter(reader)
        return conv.convert(str(path)).document.export_to_markdown()
    if reader == "pypdf":
        from pypdf import PdfReader

        return "\n\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
    if reader == "pypdfium2":
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(str(path))
        try:
            return "\n\n".join(pdf[i].get_textpage().get_text_range() for i in range(len(pdf)))
        finally:
            pdf.close()
    if reader == "liteparse_ocria":
        from liteparse import LiteParse

        res = LiteParse(ocr_backend="ocria-nano", output_format="markdown").parse(str(path))
        return getattr(res, "text", None) or str(res)
    raise ValueError(reader)


def child_read(reader: str, path: Path, pages: int, reference: str) -> dict:  # pragma: no cover
    t0 = time.perf_counter()
    base = rss_mb()
    try:
        text = read_with(reader, path)
        err = None
    except Exception as exc:  # noqa: BLE001 - a failure is a finding
        text, err = "", f"{type(exc).__name__}: {exc}"[:300]
    elapsed = time.perf_counter() - t0
    return {
        "reader": reader,
        "file": path.name,
        "pages": pages,
        "error": err,
        "seconds": round(elapsed, 2),
        "seconds_per_page": round(elapsed / max(pages, 1), 3),
        "rss_before_mb": base,
        "peak_rss_mb": peak_rss_mb(),
        "words_found": round(words_found_rate(reference, text), 3),
        "table_read": table_read(text),
        "chars": len(text),
    }


def child_extras() -> dict:  # pragma: no cover - needs docling-rs (+ PIL from docling-core)
    """DOCX, PNG, JPEG reading and the render of a PDF page, by docling-rs."""
    import docling_rs as d

    out: dict = {}
    work = Path(tempfile.mkdtemp(prefix="q0extras-"))
    base = [("Titre", "Le coffre de mots de passe Exemplia garde les secrets de l'équipe.")]
    (work / "a.docx").write_bytes(docx_bytes([base[0][1]], REF_TABLE))
    png = png_gray(64, 64, bytes(range(256)) * 16)
    (work / "a.png").write_bytes(png)
    try:
        from PIL import Image

        Image.open(work / "a.png").convert("RGB").save(work / "a.jpg", "JPEG")
    except Exception as exc:  # noqa: BLE001
        out["jpeg_generation"] = f"{type(exc).__name__}: {exc}"[:200]
    for name in ("a.docx", "a.png", "a.jpg"):
        p = work / name
        if not p.exists():
            continue
        t0 = time.perf_counter()
        try:
            md = d.DocumentConverter(do_ocr=False).convert(str(p)).document.export_to_markdown()
            out[name] = {
                "ok": True,
                "chars": len(md),
                "table": table_read(md) if name.endswith("docx") else None,
                "seconds": round(time.perf_counter() - t0, 2),
                "peak_rss_mb": peak_rss_mb(),
            }
        except Exception as exc:  # noqa: BLE001
            out[name] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:300]}
    try:
        (work / "p.pdf").write_bytes(make_text_pdf("Page de rendu du banc.", 1))
        opts = d.PdfPipelineOptions(
            do_ocr=False, do_table_structure=False, generate_page_images=True
        )
        conv = d.DocumentConverter(
            format_options={d.InputFormat.PDF: d.PdfFormatOption(pipeline_options=opts)}
        )
        doc = conv.convert(str(work / "p.pdf")).document
        img = doc.pages[1].image.pil_image
        out["page_render"] = {"ok": True, "size": list(img.size)}
    except Exception as exc:  # noqa: BLE001
        out["page_render"] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:300]}
    return out


def child_models(dest: Path) -> dict:  # pragma: no cover - network, docling-rs
    """Download the PDF/image models into `dest` and list them with size, sha256 and the
    licence files written beside them."""
    import docling_rs as d

    t0 = time.perf_counter()
    root = Path(d.download_models(dest=dest, progress=False))
    files = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            h = hashlib.sha256()
            with p.open("rb") as f:
                for blk in iter(lambda: f.read(1 << 20), b""):
                    h.update(blk)
            files.append(
                {
                    "path": p.relative_to(root).as_posix(),
                    "bytes": p.stat().st_size,
                    "sha256": h.hexdigest(),
                }
            )
    licences = {}
    for p in root.rglob("*"):
        if (
            p.is_file()
            and re.search(r"licen[cs]e|notice|sources?|manifest|sha256sums", p.name, re.I)
            and p.stat().st_size < 65536
        ):
            licences[p.relative_to(root).as_posix()] = p.read_text(
                encoding="utf-8", errors="replace"
            )[:4000]
    return {
        "root": str(root),
        "seconds": round(time.perf_counter() - t0, 1),
        "files": files,
        "licences": licences,
        "total_bytes": sum(f["bytes"] for f in files),
    }


def child_scan(out_dir: Path, text: str) -> dict:  # pragma: no cover - needs pypdfium2
    """Fabricates the scanned PDF (image only) from the text PDF, rendered by pypdfium2."""
    import pypdfium2 as pdfium

    src = make_text_pdf(text, 1)
    pdf = pdfium.PdfDocument(src)
    bmp = pdf[0].render(scale=200 / 72, grayscale=True)
    w, h, stride = bmp.width, bmp.height, bmp.stride
    buf = bytes(bmp.buffer)
    raw = b"".join(buf[y * stride : y * stride + w] for y in range(h))
    pdf.close()
    (out_dir / "scanned.pdf").write_bytes(build_pdf([b""], [(w, h, raw)]))
    (out_dir / "scan.png").write_bytes(png_gray(w, h, raw))
    return {"width": w, "height": h}


# --------------------------------------------------------------------------------------
# Verdict (pure): each criterion of the story passes or not, and the route retained.
# --------------------------------------------------------------------------------------


def _get(results: dict, reader: str, doc: str) -> dict | None:
    return results.get("readers", {}).get(reader, {}).get(doc)


def verdict(results: dict) -> dict:
    """Criteria of the story. Each is True, False or None (not measured yet)."""
    c: dict[str, bool | None] = {}
    models = results.get("models") or {}
    c["install_sans_admin"] = results.get("install_ok")
    c["miroir_hors_ligne"] = (results.get("mirror") or {}).get("ok")
    lic = models.get("licences_commerciales_ok")
    c["licences_modeles"] = lic
    text = _get(results, "docling_text", "text.pdf")
    if text and not text.get("error"):
        c["texte_seul"] = (text["peak_rss_mb"] or 0) <= TEXT_MAX_MB and text[
            "seconds_per_page"
        ] <= TEXT_MAX_S_PER_PAGE
    else:
        c["texte_seul"] = None if text is None else False
    ocr = _get(results, "docling_layout_ocr", "scanned.pdf")
    tab = _get(results, "docling_layout_ocr", "tables.pdf")
    if ocr and not ocr.get("error"):
        peaks = [r["peak_rss_mb"] or 0 for r in (ocr, tab) if r]
        spp = [r["seconds_per_page"] for r in (ocr, tab) if r]
        c["mise_en_page_ocr"] = max(peaks) <= LAYOUT_MAX_MB and max(spp) <= LAYOUT_MAX_S_PER_PAGE
        c["scan_90_pct"] = ocr["words_found"] >= SCAN_WORDS_MIN
    else:
        c["mise_en_page_ocr"] = None if ocr is None else False
        c["scan_90_pct"] = None if ocr is None else False
    layout_tab = _get(results, "docling_layout", "tables.pdf") or tab
    c["table_lue"] = None if layout_tab is None else bool(layout_tab.get("table_read"))
    route = choose_route(c)
    return {"criteria": c, "route": route}


def choose_route(c: dict) -> str:
    """'a_mesurer' while a critical criterion is unmeasured; else the story's three routes."""
    core = ("install_sans_admin", "licences_modeles", "texte_seul")
    if any(c.get(k) is None for k in core):
        return "a_mesurer"
    if not all(c[k] for k in core):
        return "repli_pypdf_stdlib_pypdfium2"
    full = ("mise_en_page_ocr", "scan_90_pct", "table_lue")
    if any(c.get(k) is None for k in full):
        return "a_mesurer"
    if all(c[k] for k in full):
        return "docling_rs_complet"
    return "docling_rs_texte_seul"


ROUTE_TEXT = {
    "docling_rs_complet": "docling-rs complet (texte seul par défaut, mise en page et OCR sur demande)",
    "docling_rs_texte_seul": "docling-rs en texte seul ; pypdfium2 ou le rendu de docling-rs pour les images de pages",
    "repli_pypdf_stdlib_pypdfium2": "repli : pypdf pour les PDF à texte, bibliothèque standard pour Word, pypdfium2 pour rendre les scans (vision cloud seulement)",
    "a_mesurer": "à décider après le relevé complet sur le PC cible",
}
CRITERIA_TEXT = {
    "install_sans_admin": "installation et premier téléchargement sans droits administrateur",
    "miroir_hors_ligne": "miroir hors ligne fonctionnel",
    "licences_modeles": "aucune licence de modèle qui interdise un usage commercial",
    "texte_seul": f"texte seul : pic <= {TEXT_MAX_MB} Mo et <= {TEXT_MAX_S_PER_PAGE:g} s par page",
    "mise_en_page_ocr": f"mise en page et OCR : pic <= {LAYOUT_MAX_MB} Mo et <= {LAYOUT_MAX_S_PER_PAGE:g} s par page",
    "scan_90_pct": "au moins 90 % des mots de référence retrouvés sur le PDF scanné",
    "table_lue": "au moins une table de référence lue avec ses lignes et colonnes justes",
}


def _flag(v: bool | None) -> str:
    return "à mesurer" if v is None else ("passe" if v else "ne passe pas")


def _n(x: object) -> str:
    return "—" if x is None else str(x)


def render_report(results: dict) -> str:
    v = verdict(results)
    m = results.get("machine", {})
    L = [
        "# Rapport du banc Q0 : lire, importer et indexer les documents de l'apprenant",
        "",
        "Généré par `tools/bench/v2q0_user_docs_bench.py report` à partir des relevés. "
        "Chiffres du poste de développement partagé : « poste de dev, à remesurer » sur le PC cible.",
        "",
        "## À lancer et à décider (Anaël)",
        "",
        "À lancer, poste libre, dans l'ordre (chaque commande écrit son relevé sous `tools/bench/results/`) :",
        "",
        "1. `uv run python tools/bench/v2q0_user_docs_bench.py index --confirm-idle` "
        "(indexation de 50 000, 150 000 et 300 000 caractères, embedding de la brique puis fastembed).",
        "2. `uv run python tools/bench/v2q0_user_docs_bench.py hostile --confirm-idle` (cas hostiles).",
        "3. `uv run python tools/bench/v2q0_user_docs_bench.py models --confirm-idle` "
        "(modèles de docling-rs, sources et licences).",
        "4. `uv run python tools/bench/v2q0_user_docs_bench.py readers --confirm-idle` "
        "(docling-rs en trois modes, pypdf, pypdfium2).",
        "5. Facultatif, après avoir lu la licence d'OCRia-nano : "
        "`uv run python tools/bench/v2q0_user_docs_bench.py readers --confirm-idle --ocria-nano "
        "--accept-ocria-license`.",
        "6. `uv run python tools/bench/v2q0_user_docs_bench.py report` : réécrit ce rapport.",
        "",
        "À décider : (a) la voie de lecture parmi les trois du verdict ci-dessous, et la version figée à inscrire "
        f"dans l'extra `docs` de Q1 (essayée ici : docling-rs {DOCLING_VERSION}) ; (b) si l'écart de mémoire et de "
        "qualité de LiteParse avec OCRia-nano vaut une licence commerciale (décision 12).",
        "",
        "## Verdict",
        "",
        f"Voie : **{ROUTE_TEXT[v['route']]}**.",
        "",
        "| Critère | Verdict |",
        "|---|---|",
    ]
    for k, text in CRITERIA_TEXT.items():
        L.append(f"| {text} | {_flag(v['criteria'].get(k))} |")
    L += ["", "## Poste", ""]
    L.append(
        f"Date {m.get('date', '—')}, {m.get('platform', '—')}, Python {m.get('python', '—')}, "
        f"{m.get('cpu_count', '—')} coeurs, RAM {_n(m.get('ram_total_mb'))} Mo dont {_n(m.get('ram_free_mb'))} Mo "
        f"libres au lancement. Polices : {m.get('fonts') or '—'} (elles changent la mise en page lue). "
        f"Versions : docling-rs {DOCLING_VERSION}, pypdf {PYPDF_VERSION}, pypdfium2 {PYPDFIUM2_VERSION}, "
        f"LiteParse {LITEPARSE_VERSION} (code Apache-2.0)."
    )
    L += ["", "## 1. Indexation", ""]
    idx = results.get("index") or []
    if idx:
        L += [
            "| Embedding | Caractères | Fichiers | Extraits | Durée (s) | Pic RSS (Mo) | Index (octets) | Tient dans 4 096 Mo |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for r in idx:
            L.append(
                f"| {r['embedder']} ({r['model_id']}) | {r['chars']} | {r['files']} | {r['chunks']} | "
                f"{r['duration_s']} | {_n(r['peak_rss_mb'])} | {_n(r.get('index_bytes'))} | {_n(r['fits_budget'])} |"
            )
    else:
        L.append("À rejouer par Anaël sur le PC cible : commande 1 ci-dessus.")
    L += ["", "## 2. Cas hostiles", ""]
    h = results.get("hostile")
    if h:
        L += [
            f"- PDF sans texte : {h['pdf_sans_texte']['pages']} page, {h['pdf_sans_texte']['text_chars']} caractère lu, refus "
            f"comme vide : {h['pdf_sans_texte']['refused_as_empty']}.",
            f"- PDF de {h['pdf_500_pages']['pages']} pages : {h['pdf_500_pages']['bytes']} octets, {h['pdf_500_pages']['text_chars']} "
            "caractères lus par le lecteur naïf du banc.",
            f"- DOCX de {h['docx_trop_gros']['bound']} octets de borne : arrêt sur la borne {h['docx_trop_gros']['stopped_on_bound']}, "
            f"arrêt aussi sur le flux compté sans se fier à la taille déclarée : {h['docx_trop_gros']['stream_stopped_on_bound']}, "
            f"archive de {h['docx_trop_gros']['archive_bytes']} octets, croissance de RSS {_n(h['docx_trop_gros']['rss_growth_mb'])} Mo "
            f"(seuil du banc {DOCX_BENCH_RSS_LIMIT_MB} Mo), sous le seuil : {h['docx_trop_gros']['within_limit']}.",
            f"- Fichier renommé : {h['fichier_renomme']['name']} contient en réalité du {h['fichier_renomme']['sniffed']}, "
            f"refusé : {h['fichier_renomme']['refused']}.",
        ]
    else:
        L.append("À rejouer par Anaël : commande 2 ci-dessus.")
    L += ["", "## 3. Modèles de docling-rs (sources et licences)", ""]
    mod = results.get("models")
    if mod and mod.get("files"):
        L.append(
            f"{len(mod['files'])} fichiers, {mod['total_bytes'] >> 20} Mo, téléchargés en {mod['seconds']} s."
        )
        L.append("")
        L += [
            f"- `{f['path']}` : {f['bytes']} octets, sha256 `{f['sha256'][:16]}…`"
            for f in mod["files"]
        ]
        for name, body in mod.get("licences", {}).items():
            L += ["", f"Fichier `{name}` (extrait) :", "", "```", body[:1200], "```"]
        L.append("")
        L.append(f"Licences à confirmer par Anaël : {mod.get('licence_note', 'lecture à faire')}.")
    else:
        L.append("À rejouer par Anaël : commande 3 ci-dessus.")
    L += ["", "## 4. Lecture : mémoire, secondes par page, qualité", ""]
    rd = results.get("readers") or {}
    if rd:
        L += [
            "| Lecteur | Document | Pages | Pic RSS (Mo) | s/page | Mots retrouvés | Table lue | Erreur |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for reader, docs in rd.items():
            for doc, r in docs.items():
                L.append(
                    f"| {READERS[reader]['label']} | {doc} | {r['pages']} | {_n(r['peak_rss_mb'])} | {r['seconds_per_page']} | "
                    f"{r['words_found']:.0%} | {r['table_read']} | {r['error'] or ''} |"
                )
        a = ANNOUNCED
        L += [
            "",
            f"Chiffres annoncés par le projet : pic de {a['layout_ocr_peak_mb']} Mo en mise en page, tableaux et OCR, "
            f"{a['text_peak_mb']} Mo en texte seul, {a['docx_peak_mb']} Mo en Word.",
        ]
    else:
        L.append("À rejouer par Anaël : commande 4 ci-dessus.")
    L += ["", "### Word, images et rendu de page (docling-rs)", ""]
    ex = results.get("extras")
    L += (
        [f"- {k} : {json.dumps(val, ensure_ascii=False)}" for k, val in ex.items()]
        if ex
        else ["À rejouer : commande 4."]
    )
    L += ["", "### Installation hors ligne (DOCLING_RS_MODELS_URL)", ""]
    mi = results.get("mirror")
    L.append(
        json.dumps(mi, ensure_ascii=False)
        if mi
        else "Non essayé ici : à rejouer par Anaël en servant le dossier de modèles téléchargé par la commande 3 sur un miroir local, puis `DOCLING_RS_MODELS_URL=<miroir> uv run python tools/bench/v2q0_user_docs_bench.py models --confirm-idle --models-dir <autre dossier>` ; comparer les sha256."
    )
    L += [
        "",
        "## 5. Comparaison avec LiteParse et OCRia-nano (évaluation)",
        "",
        OCRIA_LICENCE,
        "",
        "Cet essai relève de l'évaluation, cas gratuit de la licence des poids. OCRia-nano n'est jamais candidat à la voie par défaut : "
        "sa licence échoue au critère « aucune licence de modèle non commerciale ».",
        "",
    ]
    lp = rd.get("liteparse_ocria")
    L.append(
        "Relevé ci-dessus (lecteur LiteParse)."
        if lp
        else "Non lancé (licence non acceptée par Anaël) : commande 5 ci-dessus. Le banc note aussi la version d'ONNX Runtime que "
        f"LiteParse installe, à comparer à celle du projet ({ONNXRUNTIME_PROJECT_VERSION})."
    )
    if results.get("notes"):
        L += ["", "## Notes du relevé", "", *[f"- {n}" for n in results["notes"]]]
    L += ["", "## 6. Bornes pour [user_docs] et temps d'attente à annoncer", ""]
    L.append(
        results.get("bounds_note")
        or "À proposer après le relevé complet : fichiers max 20 (décision), "
        f"DOCX décompressé max {DOCX_MAX_UNCOMPRESSED >> 20} Mo (borne testée ci-dessus), temps d'attente = secondes par page "
        "du mode retenu × pages max."
    )
    L.append("")
    return "\n".join(L)


# --------------------------------------------------------------------------------------
# Dry run: three small generated files, no docling-rs, no model.
# --------------------------------------------------------------------------------------


def dry_run(out_dir: Path) -> dict:
    """Generates a text PDF with a table, a blank PDF and a DOCX; reads them with the standard
    library, indexes a small text with the fake embedder, runs reduced hostile cases."""
    work = out_dir / "files"
    work.mkdir(parents=True, exist_ok=True)
    base = [
        (
            "Document",
            "Le coffre de mots de passe Exemplia exige douze caractères au moins.\n\n"
            "Un mot de passe se change tous les ans et jamais par courriel.",
        )
    ]
    intro = base[0][1]
    pdf = make_table_pdf(intro)
    (work / "tables.pdf").write_bytes(pdf)
    (work / "blank.pdf").write_bytes(make_blank_pdf())
    docx = docx_bytes([intro], REF_TABLE)
    (work / "text.docx").write_bytes(docx)
    results: dict = {
        "dry_run": True,
        "machine": machine_info(),
        "files": sorted(p.name for p in work.iterdir()),
    }
    pdf_text = naive_pdf_text(pdf)
    docx_text = read_docx_bounded(docx)
    results["reads"] = {
        "tables.pdf": {
            "pages": pdf_page_count(pdf),
            "words_found": round(words_found_rate(intro, pdf_text), 3),
        },
        "blank.pdf": {
            "pages": 1,
            "text_chars": len(naive_pdf_text((work / "blank.pdf").read_bytes()).strip()),
        },
        "text.docx": {
            "words_found": round(words_found_rate(intro, docx_text), 3),
            "cells_in_text": "EX-318" in docx_text,
        },
    }
    results["index"] = [measure_index(INDEX_SIZES[0] // 10, "fake", base, work)]
    results["hostile"] = run_hostile(work, pages=20, bound=1 << 20, bomb=3 << 20)
    results["verdict"] = verdict({"machine": results["machine"]})
    return results


# --------------------------------------------------------------------------------------
# Command line.
# --------------------------------------------------------------------------------------


def _need_idle(args: argparse.Namespace) -> None:
    if not args.confirm_idle:
        sys.exit("Lancement réel refusé : passez --confirm-idle quand aucun autre agent ne tourne.")


def _out_dir(args: argparse.Namespace) -> Path:
    return (
        Path(args.results_dir)
        if args.results_dir
        else RESULTS_DIR / f"{date.today().isoformat()}-v2q0"
    )


def _load_results(out: Path) -> dict:
    p = out / "results.json"
    return json.loads(p.read_text("utf-8")) if p.exists() else {}


def _save(out: Path, key: str, value: object) -> None:
    results = _load_results(out)
    results[key] = value
    results["machine"] = results.get("machine") or machine_info()
    write_json(out / "results.json", results)


def _last_json(stdout: str) -> dict:
    line = next((ln for ln in reversed(stdout.splitlines()) if ln.startswith("{")), None)
    if line is None:
        raise RuntimeError("aucune sortie JSON : " + stdout[-300:])
    return json.loads(line)


def uv_child(packages: Sequence[str], *args: str, timeout: int = 7200) -> dict:  # pragma: no cover
    cmd = ["uv", "run"]
    for p in packages:
        cmd += ["--with", p]
    cmd += ["python", "-u", str(HERE / Path(SCRIPT).name), *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=ROOT)
    try:
        return _last_json(proc.stdout)
    except RuntimeError as exc:
        return {"error": f"{exc} | {proc.stderr[-300:]}"}


def cmd_dry_run(args: argparse.Namespace) -> int:
    with tempfile.TemporaryDirectory(prefix="q0dry-") as tmp:
        out = Path(args.results_dir) if args.results_dir else Path(tmp)
        results = dry_run(out)
    print(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def cmd_index(args: argparse.Namespace) -> int:  # pragma: no cover - real run
    _need_idle(args)
    out = _out_dir(args)
    rows = []
    for kind in ("brique", "atelier"):
        for n in INDEX_SIZES:
            r = uv_child([], "child-index", kind, str(n))
            rows.append(r)
            print(json.dumps(r, ensure_ascii=False))
    _save(out, "index", rows)
    return 0


def cmd_hostile(args: argparse.Namespace) -> int:  # pragma: no cover - real run
    _need_idle(args)
    with tempfile.TemporaryDirectory(prefix="q0host-") as tmp:
        _save(_out_dir(args), "hostile", run_hostile(Path(tmp)))
    return 0


def cmd_models(args: argparse.Namespace) -> int:  # pragma: no cover - real run
    _need_idle(args)
    dest = Path(args.models_dir)
    res = uv_child([PINS["docling"]], "child-models", str(dest))
    _save(_out_dir(args), "models", res)
    _save(_out_dir(args), "install_ok", "error" not in res)
    print(json.dumps({k: v for k, v in res.items() if k != "files"}, ensure_ascii=False)[:2000])
    return 0


def selected_readers(only: Sequence[str] | None, ocria: bool, accepted: bool) -> list[str]:
    """The readers to run. OCRia-nano (licence not free beyond 2 M$ of revenue) needs both the
    explicit option and the licence acceptance; otherwise it is never run nor downloaded."""
    return [r for r in (only or READERS) if not READERS[r].get("ocria") or (ocria and accepted)]


def cmd_readers(args: argparse.Namespace) -> int:  # pragma: no cover - real run
    _need_idle(args)
    out = _out_dir(args)
    docs = out / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    base = exemplia_texts()
    text = make_texts(3000, 1, base)[0][1]
    (docs / "text.pdf").write_bytes(make_text_pdf(text, 3))
    (docs / "tables.pdf").write_bytes(make_table_pdf(text[:600]))
    scan = uv_child([PINS["pypdfium2"]], "child-scan", str(docs), text[:1800])
    refs = {
        "text.pdf": (text, 3),
        "tables.pdf": (text[:600] + " " + " ".join(c for r in REF_TABLE for c in r), 1),
        "scanned.pdf": (text[:1800], 1),
    }
    wanted = selected_readers(args.only, args.ocria_nano, args.accept_ocria_license)
    results: dict = {}
    for reader in wanted:
        for doc, (ref, pages) in refs.items():
            if doc == "scanned.pdf" and "error" in scan:
                continue
            pkgs = [PINS[READERS[reader]["pkg"]]]
            ref_file = docs / (doc + ".ref.txt")
            ref_file.write_text(ref, encoding="utf-8")
            r = uv_child(pkgs, "child-read", reader, str(docs / doc), str(pages), str(ref_file))
            results.setdefault(reader, {})[doc] = r
            print(reader, doc, json.dumps(r, ensure_ascii=False)[:300])
    _save(out, "readers", results)
    if any(r.startswith("docling") for r in wanted):
        _save(out, "extras", uv_child([PINS["docling"]], "child-extras"))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    REPORT_PATH.write_text(
        render_report(_load_results(_out_dir(args))), encoding="utf-8", newline="\n"
    )
    print(f"rapport écrit : {REPORT_PATH.relative_to(ROOT)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("dry-run", "index", "hostile", "models", "readers", "report"):
        s = sub.add_parser(name)
        s.add_argument("--confirm-idle", action="store_true")
        s.add_argument("--results-dir")
        s.add_argument(
            "--models-dir", default=str(Path.home() / ".cache" / "harness-lab-bench" / "docling-rs")
        )
        s.add_argument("--only", nargs="*", choices=sorted(READERS), help="readers to run")
        s.add_argument("--ocria-nano", action="store_true", help="include LiteParse + OCRia-nano")
        s.add_argument(
            "--accept-ocria-license",
            action="store_true",
            help="the OCRia-nano licence was read and accepted",
        )
    c = sub.add_parser("child-index")
    c.add_argument("kind")
    c.add_argument("chars", type=int)
    c = sub.add_parser("child-read")
    c.add_argument("reader")
    c.add_argument("path")
    c.add_argument("pages", type=int)
    c.add_argument("reference_file")
    sub.add_parser("child-extras")
    c = sub.add_parser("child-models")
    c.add_argument("dest")
    c = sub.add_parser("child-scan")
    c.add_argument("out_dir")
    c.add_argument("text")
    args = p.parse_args(argv)
    if args.cmd == "child-index":  # pragma: no cover
        with tempfile.TemporaryDirectory(prefix="q0idx-") as tmp:
            print(
                json.dumps(
                    measure_index(args.chars, args.kind, exemplia_texts(), Path(tmp)),
                    ensure_ascii=False,
                )
            )
        return 0
    if args.cmd == "child-read":  # pragma: no cover
        ref = Path(args.reference_file).read_text(encoding="utf-8")
        print(
            json.dumps(
                child_read(args.reader, Path(args.path), args.pages, ref), ensure_ascii=False
            )
        )
        return 0
    if args.cmd == "child-extras":  # pragma: no cover
        print(json.dumps(child_extras(), ensure_ascii=False))
        return 0
    if args.cmd == "child-models":  # pragma: no cover
        print(json.dumps(child_models(Path(args.dest)), ensure_ascii=False))
        return 0
    if args.cmd == "child-scan":  # pragma: no cover
        print(json.dumps(child_scan(Path(args.out_dir), args.text), ensure_ascii=False))
        return 0
    handlers: dict[str, Callable[[argparse.Namespace], int]] = {
        "dry-run": cmd_dry_run,
        "index": cmd_index,
        "hostile": cmd_hostile,
        "models": cmd_models,
        "readers": cmd_readers,
        "report": cmd_report,
    }
    return handlers[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
