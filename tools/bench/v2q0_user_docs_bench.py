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
    uv run python tools/bench/v2q0_user_docs_bench.py models --confirm-idle
    uv run python tools/bench/v2q0_user_docs_bench.py licences --decision ok   # or ko, by Anael
    uv run python tools/bench/v2q0_user_docs_bench.py mirror --confirm-idle
    uv run python tools/bench/v2q0_user_docs_bench.py hostile --confirm-idle
    uv run python tools/bench/v2q0_user_docs_bench.py readers --confirm-idle
    uv run python tools/bench/v2q0_user_docs_bench.py readers --confirm-idle --only liteparse_ocria \\
        --ocria-nano --accept-ocria-license          # only Anael, after reading the licence
    uv run python tools/bench/v2q0_user_docs_bench.py report

Every step adds its measures to `tools/bench/results/v2q0/results.json` (or `--results-dir`);
docling-rs reads its models from `--models-dir`, the folder `models` filled.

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
FASTEMBED_VERSION = "0.9.1"  # the RAG workshop's embedding, absent from pyproject.toml
ONNXRUNTIME_PROJECT_VERSION = "1.23.2"
PINS = {
    "docling": f"docling-rs=={DOCLING_VERSION}",
    "pypdf": f"pypdf=={PYPDF_VERSION}",
    "pypdfium2": f"pypdfium2=={PYPDFIUM2_VERSION}",
    "liteparse": f"liteparse=={LITEPARSE_VERSION}",
    "fastembed": f"fastembed=={FASTEMBED_VERSION}",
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


def is_admin() -> bool | None:
    """Whether this process runs with administrator rights (None when unreadable)."""
    try:
        if sys.platform == "win32":
            import ctypes

            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        return os.geteuid() == 0
    except (AttributeError, OSError):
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
    (work / "blank.pdf").write_bytes(blank)  # also read by the real readers (`cmd_hostile`)
    out["pdf_sans_texte"] = {
        "pages": pdf_page_count(blank),
        "text_chars": len(naive_pdf_text(blank).strip()),
        "refused_as_empty": not naive_pdf_text(blank).strip(),
    }
    t0 = time.perf_counter()
    many = make_many_pages_pdf(pages)
    (work / "many_pages.pdf").write_bytes(many)
    text = naive_pdf_text(many)
    out["pdf_500_pages"] = {
        "pages": pdf_page_count(many),
        "bytes": len(many),
        "text_chars": len(text),
        "seconds_naive_read": round(time.perf_counter() - t0, 2),
    }
    big = docx_bomb_bytes(bomb if bomb is not None else bound * 2)
    (work / "docx_trop_gros.docx").write_bytes(big)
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

        # LITEPARSE_MODEL_DIR (the disposable folder of `child-ocria-pull`) is set by the parent.
        res = LiteParse(ocr_backend="ocria-nano", output_format="markdown", num_workers=1).parse(
            str(path)
        )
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


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def list_files(root: Path) -> list[dict]:
    """Every file under `root`: relative path, size and sha256."""
    return [
        {
            "path": p.relative_to(root).as_posix(),
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
        }
        for p in sorted(root.rglob("*"))
        if p.is_file()
    ]


def licence_ids(manifest: object) -> list[str]:
    """The licence identifiers a JSON manifest names (any key with « licen » or « spdx »),
    sorted and without duplicates: what Anael reads before `licences --decision`."""
    found: set[str] = set()

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if re.search(r"licen[cs]e|spdx", str(k), re.I) and isinstance(v, str):
                    found.add(v.strip())
                else:
                    walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(manifest)
    return sorted(x for x in found if x)


def child_models(dest: Path) -> dict:  # pragma: no cover - network, docling-rs
    """Download the PDF/image models into `dest` (without the CodeFormula enrichment, ~740 MB,
    which the learner's documents never use) and list them with size, sha256, the licence
    files written beside them and the licence identifiers of `models.json`."""
    import docling_rs as d

    t0 = time.perf_counter()
    root = Path(d.download_models(dest=dest, progress=False, enrichment=False))
    files = list_files(root)
    manifest = root / "models" / "models.json"
    ids: list[str] = []
    if manifest.is_file():
        try:
            ids = licence_ids(json.loads(manifest.read_text(encoding="utf-8")))
        except ValueError:
            ids = []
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
        "licence_ids": ids,
        "total_bytes": sum(f["bytes"] for f in files),
    }


def mirror_layout(files: Sequence[str], asset_to_rel: dict[str, str]) -> list[tuple[str, str]]:
    """(release asset name, cached relative path) of the cached files a mirror serves: the
    release names its assets flat (`encoder.onnx`), the cache files them under `models/...`."""
    rel_to_asset = {rel: name for name, rel in asset_to_rel.items()}
    return sorted((rel_to_asset[f], f) for f in files if f in rel_to_asset)


def child_mirror(source: Path, dest: Path) -> dict:  # pragma: no cover - docling-rs
    """The offline install: the models already in `source` are served on 127.0.0.1 under their
    release names (with a SHA256SUMS of their verified bytes), and `download_models` fills
    `dest` from that mirror through DOCLING_RS_MODELS_URL; the sha256 are then compared."""
    import importlib
    import shutil
    import threading
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    import docling_rs.models as m

    mapping = {**m._RECORDS, **m._REQUIRED, **m._OPTIONAL}
    src_files = {f["path"]: f["sha256"] for f in list_files(source)}
    layout = mirror_layout(list(src_files), mapping)
    if not layout:
        return {"ok": False, "error": f"aucun modèle dans {source} : lancer d'abord `models`"}
    served = Path(tempfile.mkdtemp(prefix="q0mirror-"))
    try:
        for name, rel in layout:
            shutil.copyfile(source / rel, served / name)
        (served / "SHA256SUMS").write_text(
            "".join(f"{src_files[rel]}  {name}\n" for name, rel in layout), encoding="utf-8"
        )

        class Quiet(SimpleHTTPRequestHandler):
            def log_message(self, *args: object) -> None:
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(served)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_address[1]}"
        os.environ["DOCLING_RS_MODELS_URL"] = url
        m = importlib.reload(m)  # BASE_URL is read when the module is imported
        t0 = time.perf_counter()
        try:
            m.download_models(dest=dest, progress=False, enrichment=False)
            error = None
        except Exception as exc:  # noqa: BLE001 - a failure is a finding
            error = f"{type(exc).__name__}: {exc}"[:300]
        finally:
            server.shutdown()
        got = {f["path"]: f["sha256"] for f in list_files(dest)} if dest.exists() else {}
        mismatched = [rel for _, rel in layout if got.get(rel) != src_files[rel]]
        return {
            "ok": error is None and not mismatched,
            "url": url,
            "served_files": len(layout),
            "mismatched": mismatched,
            "seconds": round(time.perf_counter() - t0, 1),
            "error": error,
            "note": "les fichiers que la release n'héberge pas (hôtes de repli Hugging Face, RapidOCR) restent hors du miroir",
        }
    finally:
        shutil.rmtree(served, ignore_errors=True)


def child_ocria_pull() -> dict:  # pragma: no cover - network, liteparse
    """`models.pull("ocria-nano")` into LITEPARSE_MODEL_DIR (a disposable folder set by the
    parent), then the files LiteParse wrote there (weights, its own ONNX Runtime) with their
    sha256, the licence and manifest files read, and where its ONNX Runtime library lies."""
    from liteparse import models

    base = Path(os.environ["LITEPARSE_MODEL_DIR"])
    t0 = time.perf_counter()
    installed = models.pull("ocria-nano", quiet=True)
    out: dict = {"installed": str(installed), "seconds": round(time.perf_counter() - t0, 1)}
    roots = [base]
    default = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "liteparse"
    if default.is_dir() and default.resolve() != base.resolve():
        roots.append(default)  # written outside the disposable folder: noted, never removed
    out["files"] = {str(r): list_files(r) for r in roots}
    texts = {}
    for r in roots:
        for p in r.rglob("*"):
            if (
                p.is_file()
                and re.search(r"licen[cs]e|notice|manifest|readme", p.name, re.I)
                and p.stat().st_size < 65536
            ):
                texts[p.relative_to(r).as_posix()] = p.read_text(
                    encoding="utf-8", errors="replace"
                )[:4000]
    out["licence_texts"] = texts
    out["onnxruntime_libs"] = [
        f["path"]
        for files in out["files"].values()
        for f in files
        if "onnxruntime" in f["path"].lower()
    ]
    out["ort_dylib_path"] = os.environ.get("ORT_DYLIB_PATH")
    return out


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


def find_starter_gguf(models_root: Path, starter: str) -> Path | None:
    """The first GGUF under `models_root` whose name contains `[models] starter` (compared as
    `config.starter_key` does), projector files apart."""
    from harness_lab.config import starter_key

    wanted = starter_key(starter)
    if not wanted or not models_root.is_dir():
        return None
    for p in sorted(models_root.rglob("*.gguf")):
        key = starter_key(p.stem)
        if wanted in key and "mmproj" not in key:
            return p
    return None


def registry_check(
    reader_peak_mb: int,
    *,
    budget,
    margin_bytes: int,
    harness_base_mb: int,
    model_cost_bytes: int,
    model_share_bytes: int,
    model_label: str,
) -> dict:
    """AD-8 with the default model loaded: HarnessLab's own `LoadRegistry`, the model granted
    in the generative slot, and the reader's child (its measured peak; a child process counts
    in HarnessLab's RSS) checked as a component. `passes` is True when the registry accepts."""
    from harness_lab.models.load_registry import LoadRegistry

    rss = (harness_base_mb << 20) + model_share_bytes
    reg = LoadRegistry(budget, margin_bytes, rss_fn=lambda: rss)
    reg.grant(model_label, model_cost_bytes, share=model_share_bytes, base=harness_base_mb << 20)
    refusal = reg.check_component("docling-rs", reader_peak_mb << 20, "user_docs")
    return {
        "passes": refusal is None,
        "budget_mb": reg.budget_bytes >> 20,
        "harness_base_mb": harness_base_mb,
        "model": model_label,
        "model_cost_mb": model_cost_bytes >> 20,
        "reader_peak_mb": reader_peak_mb,
        "refusal": None if refusal is None else str(refusal)[:400],
    }


def measure_registry(
    reader_peak_mb: int, gguf: Path | None = None
) -> dict:  # pragma: no cover - reads the models folder
    """`registry_check` on this PC: the budget `config.memory_budget` computes now, the model
    `[models] starter` names, found under `models_dir()`, and HarnessLab's base taken as the RSS
    of this process once the harness is imported (a lower bound: the server is not running)."""
    from harness_lab import config
    from harness_lab.models.load_registry import LoadRegistry, process_rss

    cfg = config.load_config()
    gguf = gguf or find_starter_gguf(config.models_dir(), cfg.starter_model)
    if gguf is None:
        return {
            "passes": None,
            "note": f"modèle « {cfg.starter_model} » introuvable sous {config.shown_path(config.models_dir())}",
        }
    probe_reg = LoadRegistry(cfg.memory_budget, cfg.load_margin_bytes)
    out = registry_check(
        reader_peak_mb,
        budget=cfg.memory_budget,
        margin_bytes=cfg.load_margin_bytes,
        harness_base_mb=process_rss() >> 20,
        model_cost_bytes=probe_reg.file_cost(str(gguf), cfg.context_window),
        model_share_bytes=LoadRegistry.file_share(str(gguf)),
        model_label=gguf.name,
    )
    out["note"] = "base de HarnessLab = RSS du banc, harnais importé (minorant : serveur non lancé)"
    return out


# --------------------------------------------------------------------------------------
# Verdict (pure): each criterion of the story passes or not, and the route retained.
# --------------------------------------------------------------------------------------


def _get(results: dict, reader: str, doc: str) -> dict | None:
    return results.get("readers", {}).get(reader, {}).get(doc)


def verdict(results: dict) -> dict:
    """Criteria of the story. Each is True, False or None (not measured yet)."""
    c: dict[str, bool | None] = {}
    install = results.get("install_ok")
    # installed as an administrator, the run proves nothing about « sans droits administrateur »
    c["install_sans_admin"] = (
        False
        if install is False
        else (None if results.get("install_as_admin") is not False else install)
    )
    c["miroir_hors_ligne"] = (results.get("mirror") or {}).get("ok")
    # Anael's reading of the listed licences (`licences --decision`), never guessed
    c["licences_modeles"] = results.get("licences_commerciales_ok")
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
    c["registre_ocr"] = (results.get("registry") or {}).get("passes")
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
    full = ("mise_en_page_ocr", "registre_ocr", "scan_90_pct", "table_lue")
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
    "registre_ocr": "mise en page et OCR : le contrôle du LoadRegistry passe avec le modèle par défaut chargé",
    "scan_90_pct": "au moins 90 % des mots de référence retrouvés sur le PDF scanné",
    "table_lue": "au moins une table de référence lue avec ses lignes et colonnes justes",
}


def _flag(v: bool | None) -> str:
    return "à mesurer" if v is None else ("passe" if v else "ne passe pas")


def _n(x: object) -> str:
    return "—" if x is None else str(x)


def _cell(r: dict, key: str, fmt: str = "{}") -> str:
    v = r.get(key)
    return "—" if v is None else fmt.format(v)


def render_report(results: dict, source: str = "tools/bench/results/v2q0") -> str:
    v = verdict(results)
    m = results.get("machine", {})
    cmd = f"uv run python {SCRIPT}"
    L = [
        "# Rapport du banc Q0 : lire, importer et indexer les documents de l'apprenant",
        "",
        f"Généré par `{SCRIPT} report` à partir de `{source}/results.json`.",
        "",
        "## À lancer et à décider (Anaël)",
        "",
        "À lancer, poste libre, dans l'ordre, depuis la racine du dépôt (chaque commande ajoute son relevé "
        "à `tools/bench/results/v2q0/results.json`) :",
        "",
        f"1. `{cmd} index --confirm-idle` (indexation de 50 000, 150 000 et 300 000 caractères en 20 fichiers, "
        f"embedding de la brique puis fastembed {FASTEMBED_VERSION} de l'atelier).",
        f"2. `{cmd} models --confirm-idle` (installation de docling-rs {DOCLING_VERSION} par uv, compte courant, "
        "et téléchargement de ses modèles, environ 700 Mo, dans `--models-dir`).",
        f"3. Lire la liste des licences de la section 3, puis `{cmd} licences --decision ok` "
        "(aucune n'interdit l'usage commercial) ou `--decision ko`.",
        f"4. `{cmd} mirror --confirm-idle` (installation hors ligne : les modèles de l'étape 2 servis sur "
        "127.0.0.1 par DOCLING_RS_MODELS_URL, puis comparés par sha256).",
        f"5. `{cmd} hostile --confirm-idle` (cas hostiles, lus aussi par pypdf, pypdfium2 et docling-rs en texte seul).",
        f"6. `{cmd} readers --confirm-idle` (docling-rs en trois modes, pypdf, pypdfium2 ; "
        "puis contrôle du LoadRegistry avec le modèle par défaut). Relancer un seul lecteur : `--only docling_text`.",
        "7. Facultatif, après avoir lu la licence d'OCRia-nano : "
        f"`{cmd} readers --confirm-idle --only liteparse_ocria --ocria-nano --accept-ocria-license`.",
        f"8. `{cmd} report` : réécrit ce rapport.",
        "",
        "À décider : (a) la voie de lecture parmi les trois du verdict ci-dessous, et la version figée à inscrire "
        f"dans l'extra `docs` de Q1 (version essayée par le banc : docling-rs {DOCLING_VERSION}) ; (b) si l'écart de "
        "mémoire et de qualité de LiteParse avec OCRia-nano vaut une licence commerciale (décision 12).",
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
        f"LiteParse {LITEPARSE_VERSION}."
    )
    L += ["", "## 1. Indexation", ""]
    idx = results.get("index") or []
    if idx:
        L += [
            "| Embedding | Caractères | Fichiers | Extraits | Durée (s) | Pic RSS (Mo) | Index (octets) | Tient dans 4 096 Mo | Erreur |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for r in idx:
            name = r.get("embedder", "—")
            if r.get("model_id"):
                name += f" ({r['model_id']})"
            L.append(
                f"| {name} | {_cell(r, 'chars')} | {_cell(r, 'files')} | {_cell(r, 'chunks')} | "
                f"{_cell(r, 'duration_s')} | {_cell(r, 'peak_rss_mb')} | {_cell(r, 'index_bytes')} | "
                f"{_cell(r, 'fits_budget')} | {r.get('error') or r.get('index_note') or ''} |"
            )
        L += [
            "",
            "Le pic est celui du processus d'indexation seul ; le budget de 4 096 Mo avec le modèle par défaut "
            "chargé se lit avec le contrôle du LoadRegistry de la section 4.",
        ]
    else:
        L.append("À rejouer par Anaël sur le PC cible : commande 1 ci-dessus.")
    L += ["", "## 2. Cas hostiles", ""]
    h = results.get("hostile")
    if h:
        bl, many, dx, rn = (
            h["pdf_sans_texte"],
            h["pdf_500_pages"],
            h["docx_trop_gros"],
            h["fichier_renomme"],
        )
        L += [
            f"- PDF sans texte ({bl['pages']} page) et PDF de {many['pages']} pages ({many['bytes']} octets) : fabriqués "
            "par le banc ; leur lecture par les vrais lecteurs est dans le tableau ci-dessous.",
            f"- DOCX à {dx['archive_bytes']} octets d'archive, au-delà de la borne de {dx['bound']} octets une fois "
            f"décompressé (lecture bornée du banc, bibliothèque standard, celle du repli Word) : arrêt sur la borne "
            f"{dx['stopped_on_bound']}, arrêt aussi sur le flux compté sans se fier à la taille déclarée "
            f"{dx['stream_stopped_on_bound']}, croissance de RSS {_n(dx['rss_growth_mb'])} Mo (seuil du banc "
            f"{DOCX_BENCH_RSS_LIMIT_MB} Mo), sous le seuil : {dx['within_limit']}.",
            f"- Fichier renommé : {rn['name']} contient en réalité du {rn['sniffed']} ; reconnu par la signature "
            f"des premiers octets (contrôle du banc) : refusé {rn['refused']}.",
        ]
        hr = h.get("readers") or {}
        if hr:
            L += [
                "",
                "| Lecteur | Document | Pages | Caractères lus | s/page | Pic RSS (Mo) | Erreur |",
                "|---|---|---|---|---|---|---|",
            ]
            for reader, docs in hr.items():
                for doc, r in docs.items():
                    L.append(
                        f"| {READERS.get(reader, {}).get('label', reader)} | {doc} | {_cell(r, 'pages')} | "
                        f"{_cell(r, 'chars')} | {_cell(r, 'seconds_per_page')} | {_cell(r, 'peak_rss_mb')} | "
                        f"{r.get('error') or ''} |"
                    )
            L += [
                "",
                "Un PDF sans texte est vide (0 caractère) pour un lecteur sans OCR : Q1 le signale comme tel.",
            ]
        else:
            L.append("- Lecture par pypdf, pypdfium2 et docling-rs : à rejouer, commande 5.")
    else:
        L.append("À rejouer par Anaël : commande 5 ci-dessus.")
    L += ["", "## 3. Modèles de docling-rs (sources et licences)", ""]
    mod = results.get("models")
    if mod and mod.get("files"):
        L.append(
            f"{len(mod['files'])} fichiers, {mod['total_bytes'] >> 20} Mo, téléchargés en {mod['seconds']} s "
            f"dans `{mod.get('root', '—')}`. Installé avec les droits administrateur : "
            f"{_n(results.get('install_as_admin'))}."
        )
        L.append("")
        L.append(
            "Licences nommées par `models.json` : "
            + (
                ", ".join(mod.get("licence_ids") or [])
                or "aucune lue (fichier absent ou sans licence)"
            )
            + ". Décision d'Anaël : "
            + _flag(results.get("licences_commerciales_ok"))
            + "."
        )
        L.append("")
        L += [
            f"- `{f['path']}` : {f['bytes']} octets, sha256 `{f['sha256'][:16]}…`"
            for f in mod["files"]
        ]
        for name, body in mod.get("licences", {}).items():
            L += ["", f"Fichier `{name}` (extrait) :", "", "```", body[:1200], "```"]
    elif mod:
        L.append(f"Échec : {mod.get('error', '—')}")
    else:
        L.append("À rejouer par Anaël : commande 2 ci-dessus.")
    L += ["", "### Installation hors ligne (DOCLING_RS_MODELS_URL)", ""]
    mi = results.get("mirror")
    L.append(
        json.dumps(mi, ensure_ascii=False) if mi else "À rejouer par Anaël : commande 4 ci-dessus."
    )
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
                    f"| {READERS.get(reader, {}).get('label', reader)} | {doc} | {_cell(r, 'pages')} | "
                    f"{_cell(r, 'peak_rss_mb')} | {_cell(r, 'seconds_per_page')} | "
                    f"{_cell(r, 'words_found', '{:.0%}')} | {_cell(r, 'table_read')} | {r.get('error') or ''} |"
                )
        a = ANNOUNCED
        L += [
            "",
            "Le pic est celui du processus enfant (un fil de traitement des pages) ; les secondes par page comptent "
            "le démarrage de l'interpréteur et l'import (majorant).",
            "",
            f"Chiffres annoncés par le projet : pic de {a['layout_ocr_peak_mb']} Mo en mise en page, tableaux et OCR, "
            f"{a['text_peak_mb']} Mo en texte seul, {a['docx_peak_mb']} Mo en Word.",
        ]
    else:
        L.append("À rejouer par Anaël : commande 6 ci-dessus.")
    L += ["", "### Contrôle du LoadRegistry avec le modèle par défaut chargé", ""]
    reg = results.get("registry")
    L.append(
        json.dumps(reg, ensure_ascii=False)
        if reg
        else "À rejouer : commande 6 (après une lecture de docling-rs en mise en page et OCR). "
        f"Si le modèle par défaut n'est pas trouvé sous le dossier des modèles : `uv run python {SCRIPT} registry "
        "--starter-gguf <chemin du GGUF>`."
    )
    L += ["", "### Word, images et rendu de page (docling-rs)", ""]
    ex = results.get("extras")
    L += (
        [f"- {k} : {json.dumps(val, ensure_ascii=False)}" for k, val in ex.items()]
        if ex
        else ["À rejouer : commande 6."]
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
    pull = results.get("ocria_pull")
    if lp or pull:
        L.append("Lecture : lignes LiteParse du tableau de la section 4.")
        if pull:
            L += [
                "",
                f'Poids tirés par `models.pull("ocria-nano")` dans un dossier jetable : {json.dumps({k: pull.get(k) for k in ("installed", "seconds", "error")}, ensure_ascii=False)}.',
                f"Bibliothèques ONNX Runtime de LiteParse : {pull.get('onnxruntime_libs') or '—'} ; "
                f"onnxruntime du projet avant et après : {results.get('project_onnxruntime') or '—'} "
                f"(attendu {ONNXRUNTIME_PROJECT_VERSION} ou absent, inchangé).",
            ]
            for root, files in (pull.get("files") or {}).items():
                L += ["", f"Fichiers sous `{root}` :", ""]
                L += [
                    f"- `{f['path']}` : {f['bytes']} octets, sha256 `{f['sha256']}`" for f in files
                ]
            for name, body in (pull.get("licence_texts") or {}).items():
                L += ["", f"Fichier `{name}` (extrait) :", "", "```", body[:1200], "```"]
    else:
        L.append(
            "Non lancé (licence non acceptée par Anaël) : commande 7 ci-dessus. Elle note aussi la version, les sha256 "
            f"et la licence de l'ONNX Runtime que LiteParse télécharge, à comparer à celui du projet ({ONNXRUNTIME_PROJECT_VERSION})."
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
    """One stable folder for every step, whatever the day each one runs on."""
    return Path(args.results_dir) if args.results_dir else RESULTS_DIR / "v2q0"


def _load_results(out: Path) -> dict:
    p = out / "results.json"
    return json.loads(p.read_text("utf-8")) if p.exists() else {}


def _save(out: Path, key: str, value: object) -> None:
    results = _load_results(out)
    results[key] = value
    results["machine"] = results.get("machine") or machine_info()
    write_json(out / "results.json", results)


def _save_reader_row(out: Path, key: str, reader: str, doc: str, row: dict) -> None:
    """Adds one reader's row under `key` and saves at once: a partial run (`--only`, a crash,
    a timeout) keeps the rows measured before it."""
    results = _load_results(out)
    results.setdefault(key, {}).setdefault(reader, {})[doc] = row
    results["machine"] = results.get("machine") or machine_info()
    write_json(out / "results.json", results)


def _last_json(stdout: str) -> dict:
    line = next((ln for ln in reversed(stdout.splitlines()) if ln.startswith("{")), None)
    if line is None:
        raise RuntimeError("aucune sortie JSON : " + stdout[-300:])
    return json.loads(line)


def uv_child(
    packages: Sequence[str], *args: str, timeout: int = 7200, env: dict[str, str] | None = None
) -> dict:  # pragma: no cover
    cmd = ["uv", "run"]
    for p in packages:
        cmd += ["--with", p]
    cmd += ["python", "-u", str(HERE / Path(SCRIPT).name), *args]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            cwd=ROOT,
            env={**os.environ, "PYTHONIOENCODING": "utf-8", **(env or {})},
        )
    except subprocess.TimeoutExpired:
        return {"error": f"délai de {timeout} s dépassé"}
    try:
        return _last_json(proc.stdout)
    except (RuntimeError, ValueError) as exc:
        return {"error": f"{exc} | {proc.stderr[-300:]}"}


def docling_env(args: argparse.Namespace) -> dict[str, str]:
    """docling-rs reads its models from `--models-dir` (the folder `models` filled), never
    from its default cache, and treats the pages with one thread."""
    return {"DOCLING_RS_CACHE_DIR": str(Path(args.models_dir)), "DOCLING_RS_PDF_THREADS": "1"}


def project_onnxruntime() -> str:
    from importlib import metadata

    try:
        return metadata.version("onnxruntime")
    except metadata.PackageNotFoundError:
        return "absent"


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
    for kind, pkgs in (("brique", []), ("atelier", [PINS["fastembed"]])):
        for n in INDEX_SIZES:
            r = uv_child(pkgs, "child-index", kind, str(n))
            r.setdefault("embedder", kind)
            r.setdefault("chars", n)
            rows.append(r)
            _save(out, "index", rows)
            print(json.dumps(r, ensure_ascii=False))
    return 0


HOSTILE_READS = {
    "pypdf": ("blank.pdf", "many_pages.pdf"),
    "pypdfium2": ("blank.pdf", "many_pages.pdf"),
    "docling_text": ("blank.pdf", "many_pages.pdf", "docx_trop_gros.docx"),
}


def cmd_hostile(args: argparse.Namespace) -> int:  # pragma: no cover - real run
    _need_idle(args)
    out = _out_dir(args)
    with tempfile.TemporaryDirectory(prefix="q0host-") as tmp:
        work = Path(tmp)
        _save(out, "hostile", run_hostile(work))
        empty = work / "empty.ref.txt"
        empty.write_text("", encoding="utf-8")
        pages = {"blank.pdf": 1, "many_pages.pdf": HOSTILE_PAGES, "docx_trop_gros.docx": 1}
        for reader, docs in HOSTILE_READS.items():
            env = docling_env(args) if reader.startswith("docling") else None
            for doc in docs:
                r = uv_child(
                    [PINS[READERS[reader]["pkg"]]],
                    "child-read",
                    reader,
                    str(work / doc),
                    str(pages[doc]),
                    str(empty),
                    timeout=1800,
                    env=env,
                )
                results = _load_results(out)
                results["hostile"].setdefault("readers", {}).setdefault(reader, {})[doc] = r
                write_json(out / "results.json", results)
                print(reader, doc, json.dumps(r, ensure_ascii=False)[:300])
    return 0


def cmd_models(args: argparse.Namespace) -> int:  # pragma: no cover - real run
    _need_idle(args)
    out = _out_dir(args)
    dest = Path(args.models_dir)
    res = uv_child([PINS["docling"]], "child-models", str(dest))
    _save(out, "models", res)
    _save(out, "install_ok", "error" not in res)
    _save(out, "install_as_admin", is_admin())
    print(json.dumps({k: v for k, v in res.items() if k != "files"}, ensure_ascii=False)[:2000])
    return 0


def cmd_licences(args: argparse.Namespace) -> int:
    """Anael's reading of the licences listed by `models`: `ok` when none forbids a commercial use."""
    if args.decision not in ("ok", "ko"):
        sys.exit(
            "Passez --decision ok (aucune licence n'interdit l'usage commercial) ou --decision ko."
        )
    _save(_out_dir(args), "licences_commerciales_ok", args.decision == "ok")
    print(f"licences : {args.decision}")
    return 0


def cmd_mirror(args: argparse.Namespace) -> int:  # pragma: no cover - real run
    _need_idle(args)
    with tempfile.TemporaryDirectory(prefix="q0mirror-dest-") as tmp:
        res = uv_child([PINS["docling"]], "child-mirror", str(Path(args.models_dir)), tmp)
    _save(_out_dir(args), "mirror", res)
    print(json.dumps(res, ensure_ascii=False)[:2000])
    return 0


def selected_readers(only: Sequence[str] | None, ocria: bool, accepted: bool) -> list[str]:
    """The readers to run. OCRia-nano (licence not free beyond 2 M$ of revenue) needs both the
    explicit option and the licence acceptance; otherwise it is never run nor downloaded."""
    return [r for r in (only or READERS) if not READERS[r].get("ocria") or (ocria and accepted)]


def cmd_readers(args: argparse.Namespace) -> int:  # pragma: no cover - real run
    import shutil

    _need_idle(args)
    out = _out_dir(args)
    docs = out / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    base = exemplia_texts()
    text = make_texts(3000, 1, base)[0][1]
    (docs / "text.pdf").write_bytes(make_text_pdf(text, 3))
    (docs / "tables.pdf").write_bytes(make_table_pdf(text[:600]))
    scan = uv_child([PINS["pypdfium2"]], "child-scan", str(docs), text[:1800])
    if "error" in scan:
        _save(out, "scan_error", scan["error"])
    refs = {
        "text.pdf": (text, 3),
        "tables.pdf": (text[:600] + " " + " ".join(c for r in REF_TABLE for c in r), 1),
        "scanned.pdf": (text[:1800], 1),
    }
    wanted = selected_readers(args.only, args.ocria_nano, args.accept_ocria_license)
    ocria_dir = None
    try:
        for reader in wanted:
            env = docling_env(args) if reader.startswith("docling") else {}
            if READERS[reader].get("ocria"):
                ocria_dir = Path(tempfile.mkdtemp(prefix="q0ocria-"))  # disposable, removed below
                env = {"LITEPARSE_MODEL_DIR": str(ocria_dir), "ORT_INTRA_OP_NUM_THREADS": "1"}
                before = project_onnxruntime()
                pull = uv_child([PINS["liteparse"]], "child-ocria-pull", env=env)
                _save(out, "ocria_pull", pull)
                _save(out, "project_onnxruntime", f"{before} puis {project_onnxruntime()}")
                if "error" in pull:
                    print(reader, "pull", pull["error"][:300])
                    continue
            for doc, (ref, pages) in refs.items():
                if doc == "scanned.pdf" and "error" in scan:
                    continue
                ref_file = docs / (doc + ".ref.txt")
                ref_file.write_text(ref, encoding="utf-8")
                r = uv_child(
                    [PINS[READERS[reader]["pkg"]]],
                    "child-read",
                    reader,
                    str(docs / doc),
                    str(pages),
                    str(ref_file),
                    env=env,
                )
                _save_reader_row(out, "readers", reader, doc, r)
                print(reader, doc, json.dumps(r, ensure_ascii=False)[:300])
    finally:
        if ocria_dir is not None:
            shutil.rmtree(ocria_dir, ignore_errors=True)
    if any(r.startswith("docling") for r in wanted):
        _save(out, "extras", uv_child([PINS["docling"]], "child-extras", env=docling_env(args)))
    _registry(args, out)
    return 0


def _registry(args: argparse.Namespace, out: Path) -> None:  # pragma: no cover - real run
    ocr = [
        r
        for r in (_load_results(out).get("readers", {}).get("docling_layout_ocr") or {}).values()
        if not r.get("error") and r.get("peak_rss_mb")
    ]
    if ocr:
        gguf = Path(args.starter_gguf) if args.starter_gguf else None
        res = measure_registry(max(r["peak_rss_mb"] for r in ocr), gguf)
        _save(out, "registry", res)
        print("registry", json.dumps(res, ensure_ascii=False))
    else:
        print("registry : aucune lecture de docling-rs en mise en page et OCR sans erreur")


def cmd_registry(args: argparse.Namespace) -> int:  # pragma: no cover - reads the models folder
    _registry(args, _out_dir(args))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    out = _out_dir(args)
    try:
        source = out.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        source = out.name
    REPORT_PATH.write_text(
        render_report(_load_results(out), source), encoding="utf-8", newline="\n"
    )
    print(f"rapport écrit : {REPORT_PATH.relative_to(ROOT)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in (
        "dry-run",
        "index",
        "hostile",
        "models",
        "licences",
        "mirror",
        "registry",
        "readers",
        "report",
    ):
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
        s.add_argument("--decision", choices=("ok", "ko"), help="licences: Anael's reading")
        s.add_argument("--starter-gguf", help="registry: the default model's GGUF, if not found")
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
    c = sub.add_parser("child-mirror")
    c.add_argument("source")
    c.add_argument("dest")
    sub.add_parser("child-ocria-pull")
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
    if args.cmd == "child-mirror":  # pragma: no cover
        print(json.dumps(child_mirror(Path(args.source), Path(args.dest)), ensure_ascii=False))
        return 0
    if args.cmd == "child-ocria-pull":  # pragma: no cover
        print(json.dumps(child_ocria_pull(), ensure_ascii=False))
        return 0
    if args.cmd == "child-scan":  # pragma: no cover
        print(json.dumps(child_scan(Path(args.out_dir), args.text), ensure_ascii=False))
        return 0
    handlers: dict[str, Callable[[argparse.Namespace], int]] = {
        "dry-run": cmd_dry_run,
        "index": cmd_index,
        "hostile": cmd_hostile,
        "models": cmd_models,
        "licences": cmd_licences,
        "mirror": cmd_mirror,
        "registry": cmd_registry,
        "readers": cmd_readers,
        "report": cmd_report,
    }
    return handlers[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
