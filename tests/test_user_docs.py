"""Q1: « Mes documents »: the import of an untrusted file, its bounded reading, its erasure.

The reading is the real child process; only the tests of its bounds give another program to
start (the system's side of the border).
"""

from __future__ import annotations

import base64
import io
import json
import logging
import os
import re
import struct
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

import psutil
import pytest
from fastapi.testclient import TestClient
from test_bricks import HEADERS

from harness_lab import config
from harness_lab.config import LOCAL_OWNER, UserDocsLimits, user_docs_dir
from harness_lab.messages import msg
from harness_lab.rag import doc_reader, user_docs
from harness_lab.rag._doc_extract import MAX_ENTRIES, MAX_XML_BYTES
from harness_lab.rag.corpus import DocText
from harness_lab.rag.doc_reader import DocRefused
from harness_lab.session.app_session import AppSession
from harness_lab.session.diagnostic import DiagnosticSession
from harness_lab.trace.journal import get_journal
from harness_lab.web.app import create_app

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MISMATCH = "Le contenu ne correspond pas à l'extension."
DAMAGED = "Le document n'a pas pu être lu : il est abîmé ou protégé."
TOO_HEAVY = "Le document est trop gros une fois décompressé : il n'a pas été lu."
DTD = "Le document contient des déclarations XML (DTD ou entités) qui ne sont pas acceptées."
PDF = (
    "La lecture des PDF n'est pas encore disponible : importez le texte, du Markdown ou un "
    "fichier Word."
)
SECRET = "phrase-tres-reconnaissable"


def limits(**changes) -> UserDocsLimits:
    values = {
        "formats": ("txt", "md", "docx"),
        "max_files": 20,
        "max_file_mb": 5,
        "max_total_chars": 300_000,
        "extract_timeout_s": 30.0,
    }
    return UserDocsLimits(**(values | changes))


def document(body: str, prolog: str = "") -> bytes:
    return f'{prolog}<w:document xmlns:w="{W}"><w:body>{body}</w:body></w:document>'.encode()


def paragraph(text: str) -> str:
    return f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"


def archive(parts: dict[str, bytes], method: int = zipfile.ZIP_DEFLATED) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", method) as zf:
        for name, data in parts.items():
            zf.writestr(name, data)
    return out.getvalue()


def docx(body: str = "", prolog: str = "", **parts: bytes) -> bytes:
    return archive({"word/document.xml": document(body or paragraph("Bonjour"), prolog), **parts})


def refusal(name: str, data: bytes, **changes) -> str:
    with pytest.raises(DocRefused) as caught:
        user_docs.import_doc(LOCAL_OWNER, name, data, limits(**changes))
    return str(caught.value.reason)


def files(owner: str = LOCAL_OWNER) -> list[str]:
    root = user_docs_dir(owner)
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*")) if root.exists() else []


def nothing_written() -> bool:
    return not (config.data_dir() / "user_docs").exists()


# ---------- the settings and the folder ----------


def test_the_shipped_bounds_and_the_owner_folder():
    assert config.load_config().user_docs == limits()
    assert config.Config().user_docs == limits()
    assert LOCAL_OWNER == "local"
    assert user_docs_dir() == config.data_dir() / "user_docs" / "local"


def test_the_bounds_stay_reasonable_whatever_the_settings():
    bad = {"formats": ["pdf", "exe"], "max_files": 0, "max_file_mb": 900, "max_total_chars": "x"}
    assert config.Config(values={"user_docs": bad}).user_docs == limits(max_files=1, max_file_mb=50)
    only = config.Config(values={"user_docs": {"formats": ["md", "pdf"]}}).user_docs
    assert only.formats == ("md",)


@pytest.mark.parametrize(
    "owner", ["", ".", "..", "../local", "a/b", "a\\b", "C:", "Local", "é", "a" * 65, "nul", "com1"]
)
def test_an_owner_that_is_not_a_plain_name_is_refused(owner):
    for call in (
        lambda: user_docs_dir(owner),
        lambda: user_docs.import_doc(owner, "a.txt", b"texte", limits()),
        lambda: user_docs.list_docs(owner),
        lambda: user_docs.erase_all(owner),
    ):
        with pytest.raises(ValueError, match="invalid owner id"):
            call()
    assert nothing_written()


# ---------- what is read ----------


def test_a_text_is_kept_without_its_original():
    raw = "\ufeffUn\r\ndeux\x07\rtrois\tquatre\x85\n".encode()
    doc = user_docs.import_doc(LOCAL_OWNER, "notes.TXT", raw, limits())
    assert (doc.title_text, doc.kind, doc.reader) == ("notes.TXT", "txt", "stdlib")
    text = "Un\ndeux\ntrois\tquatre"
    assert (doc.chars, doc.suspect_chunks) == (len(text), None)
    assert user_docs.DOC_ID.fullmatch(doc.doc_id)
    assert user_docs.list_docs(LOCAL_OWNER) == [doc]
    assert user_docs.read_texts(LOCAL_OWNER) == [DocText(doc.doc_id, "notes.TXT", text)]
    assert files() == [f"{doc.doc_id}.json"]  # the text alone, no temporary file


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16", "cp1252"])
def test_the_usual_encodings_of_a_text(encoding):
    user_docs.import_doc(LOCAL_OWNER, "été.md", "L’été à Zürich".encode(encoding), limits())
    [text] = user_docs.read_texts(LOCAL_OWNER)
    assert (text.title_text, text.text) == ("été.md", "L’été à Zürich")


def test_a_word_file_gives_its_text_and_nothing_else():
    body = (
        paragraph("Titre")
        + "<w:p><w:pPr><w:tabs><w:tab/></w:tabs></w:pPr><w:r><w:t>Un</w:t><w:tab/><w:t>deux</w:t>"
        "<w:br/><w:t>trois</w:t></w:r><w:r><w:instrText>CODE</w:instrText></w:r>"
        "<w:del><w:r><w:delText>retiré</w:delText></w:r></w:del>"
        "<w:moveFrom><w:r><w:t>déplacé</w:t></w:r></w:moveFrom></w:p>"
        "<w:tbl><w:tr>"
        f"<w:tc>{paragraph('A1')}</w:tc><w:tc>{paragraph('B1')}</w:tc></w:tr><w:tr>"
        f"<w:tc>{paragraph('A2')}</w:tc><w:tc>{paragraph('B2')}</w:tc></w:tr></w:tbl>"
        '<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
        f"<mc:Choice>{paragraph('Cadre')}</mc:Choice><mc:Fallback>{paragraph('Cadre')}</mc:Fallback>"
        "</mc:AlternateContent>"
    )
    read = doc_reader.read_document(docx(body), "docx")
    assert read.text == "Titre\n\nUn\tdeux\ntrois\n\nA1 \tB1\nA2 \tB2\n\nCadre"
    assert (read.tables, read.pages, read.reader) == (1, None, "stdlib")
    assert 1 < read.peak_rss_mb < doc_reader.CHILD_MEMORY_MB
    assert 0 < read.seconds < 30


def test_a_word_file_is_read_by_the_standard_library():
    """Acceptance 4, second half; the main part is the one the archive names."""
    rels = (
        b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        b'<Relationship Id="r1" Target="/word/document2.xml" Type="http://schemas.openxmlformats'
        b'.org/officeDocument/2006/relationships/officeDocument"/></Relationships>'
    )
    data = archive({"_rels/.rels": rels, "word/document2.xml": document(paragraph("Ici"))})
    doc = user_docs.import_doc(LOCAL_OWNER, "a.docx", data, limits())
    assert (doc.reader, doc.kind) == ("stdlib", "docx")
    assert user_docs.read_texts(LOCAL_OWNER)[0].text == "Ici"


def test_an_external_main_part_is_never_followed():
    rels = (
        b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        b'<Relationship Id="r1" TargetMode="External" Target="http://127.0.0.1:9/a.xml" '
        b'Type="http://x/officeDocument"/></Relationships>'
    )
    data = archive(
        {"_rels/.rels": rels, "word/media/image1.png": b"x", "word/vbaProject.bin": b"y"}
    )
    assert refusal("a.docx", data) == MISMATCH


# ---------- what is refused ----------


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("a.docx", b"Bonjour"),
        ("a.docx", b"%PDF-1.7 ..."),
        ("a.docx", archive({"autre.txt": b"x"})),  # an archive, not a Word file
        ("a.txt", docx()),
        ("a.md", b"%PDF-1.7 ..."),
        ("a.txt", b"MZ\x90\x00\x03"),
        ("a.txt", b"\x89PNG\r\n\x1a\n\xff"),
        ("a.pdf", b"Bonjour"),
    ],
)
def test_a_content_that_is_not_its_extensions_is_refused(name, data):
    assert refusal(name, data) == MISMATCH
    assert nothing_written()


def test_a_pdf_is_refused_with_its_reason():
    assert refusal("a.pdf", b"%PDF-1.7\n%\xe2\xe3\n") == PDF
    assert nothing_written()


@pytest.mark.parametrize("name", ["a.exe", "a.docm", "a", ".txt", "docx", "", "..", "a.txt/"])
def test_another_type_is_refused(name):
    if name == "a.txt/":  # a trailing separator: the name is the last part all the same
        assert user_docs.import_doc(LOCAL_OWNER, name, b"texte", limits()).title_text == "a.txt"
        return
    assert refusal(name, b"texte") == (
        "Ce type de fichier n'est pas accepté : importez un fichier .txt, .md, .docx."
    )
    assert nothing_written()


def test_an_empty_or_unreadable_text_is_refused():
    empty = "Ce document ne contient aucun texte."
    assert refusal("a.txt", b"") == empty
    assert refusal("a.txt", b" \r\n\t\x07 ") == empty
    assert refusal("a.docx", docx("<w:p/>")) == empty
    assert refusal("a.txt", b"caf\x81\xe9") == (
        "L'encodage du texte n'est pas reconnu : enregistrez le fichier en UTF-8."
    )
    assert nothing_written()


def test_the_size_of_a_file_is_bounded_to_the_byte():
    mib = 1024 * 1024
    kept = user_docs.import_doc(
        LOCAL_OWNER, "a.txt", b"a" + b" " * (mib - 1), limits(max_file_mb=1)
    )
    assert kept.chars == 1
    assert refusal("b.txt", b"a" + b" " * mib, max_file_mb=1) == (
        "Ce fichier est trop gros : 1 Mo au plus par fichier."
    )
    assert len(user_docs.list_docs(LOCAL_OWNER)) == 1


def test_the_21st_document_is_refused_and_the_20_stay():
    kept = [
        user_docs.import_doc(LOCAL_OWNER, f"{n}.txt", b"texte", limits()).doc_id for n in range(20)
    ]
    assert refusal("20.txt", b"texte") == (
        "Vous avez déjà 20 documents, le maximum : effacez-en un avant d'en importer un autre."
    )
    assert [d.doc_id for d in user_docs.list_docs(LOCAL_OWNER)] == kept
    assert len(files()) == 20


def test_the_characters_of_all_the_documents_are_bounded():
    user_docs.import_doc(LOCAL_OWNER, "a.txt", b"a" * 1500, limits(max_total_chars=2500))
    reason = (
        "Ce document est trop long : il reste 1\u202f000 caractères sur les 2\u202f500 permis pour "
        "tous vos documents. Effacez-en un ou importez un texte plus court."
    )
    assert refusal("b.txt", b"b" * 1001, max_total_chars=2500) == reason
    assert refusal("b.docx", docx(paragraph("b" * 1001)), max_total_chars=2500) == reason
    user_docs.import_doc(LOCAL_OWNER, "b.txt", b"b" * 1000, limits(max_total_chars=2500))
    assert "il reste 0 caractères" in refusal("c.txt", b"c", max_total_chars=2500)
    assert [d.chars for d in user_docs.list_docs(LOCAL_OWNER)] == [1500, 1000]


def lying_about_its_size(data: bytes, announced: int) -> bytes:
    """The archive with another decompressed size written in both of its headers."""
    out = bytearray(data)
    local, central = out.index(b"PK\x03\x04"), out.index(b"PK\x01\x02")
    struct.pack_into("<I", out, local + 22, announced)
    struct.pack_into("<I", out, central + 24, announced)
    return bytes(out)


def test_a_decompression_bomb_is_stopped_whatever_size_it_announces():
    bomb = docx(paragraph("x") + " " * (MAX_XML_BYTES + 1))
    assert len(bomb) < 100_000
    liar = lying_about_its_size(bomb, 120)
    with zipfile.ZipFile(io.BytesIO(liar)) as zf:
        assert zf.getinfo("word/document.xml").file_size == 120
    for data in (bomb, liar):
        assert refusal("a.docx", data) == TOO_HEAVY
    assert nothing_written()


def test_an_archive_of_too_many_files_is_refused():
    parts = {f"word/{n}.xml": b"" for n in range(MAX_ENTRIES - 1)}
    assert doc_reader.read_document(docx(**parts), "docx").text == "Bonjour"
    assert refusal("a.docx", docx(**parts, other=b"")) == TOO_HEAVY


def test_a_dtd_and_its_entities_are_refused():
    laughs = '<!DOCTYPE d [<!ENTITY a "ha"><!ENTITY b "&a;&a;&a;">]>'
    external = '<!DOCTYPE d [<!ENTITY a SYSTEM "file:///etc/passwd">]>'
    for prolog in (laughs, external, '<!DOCTYPE d SYSTEM "http://127.0.0.1:9/d.dtd">'):
        assert refusal("a.docx", docx(paragraph("&a;"), prolog)) == DTD
    in_rels = {"_rels/.rels": (laughs + "<d/>").encode()}
    assert refusal("a.docx", docx(**in_rels)) == DTD


def test_a_damaged_word_file_is_refused():
    good = docx(paragraph("Bonjour " * 200))
    assert refusal("a.docx", good[: len(good) // 2]) == DAMAGED
    assert refusal("a.docx", archive({"word/document.xml": b"<w:document>"})) == DAMAGED
    encrypted = bytearray(good)
    encrypted[encrypted.index(b"PK\x01\x02") + 8] |= 1
    assert refusal("a.docx", bytes(encrypted)) == DAMAGED
    lzma = archive({"word/document.xml": document(paragraph("x"))}, zipfile.ZIP_LZMA)
    assert refusal("a.docx", lzma) == DAMAGED
    assert nothing_written()


@pytest.mark.parametrize(
    ("given", "kept"),
    [
        ("C:\\Users\\moi\\secret\\note.txt", "note.txt"),
        ("/home/moi/../note.txt", "note.txt"),
        ("..\\..\\note.txt", "note.txt"),
        ("C:note.txt", "note.txt"),
        ("a\x00b\x1f\n\u202ec\u2028.txt", "abc.txt"),
        ("note.txt:flux.txt", "note.txt_flux.txt"),
        ('a<b>"c|d?e*.txt', "a_b__c_d_e_.txt"),
        ("CON.txt", "_CON.txt"),
        ("com1 .a.txt", "_com1 .a.txt"),
        ("LPT².txt", "_LPT².txt"),
        ("console.txt", "console.txt"),
        ("note.txt. . ", "note.txt"),
        ("é" * 300 + ".txt", "é" * 196 + ".txt"),
    ],
)
def test_a_name_loses_its_path_and_what_is_not_a_name(given, kept):
    assert user_docs.clean_name(given) == kept
    doc = user_docs.import_doc(LOCAL_OWNER, given, b"texte", limits())
    assert doc.title_text == kept
    assert files() == [f"{doc.doc_id}.json"]  # the name never makes the file's


# ---------- the child process and its bounds ----------


def child(monkeypatch, code: str) -> None:
    python = doc_reader._child_argv()[0]
    monkeypatch.setattr(doc_reader, "_child_argv", lambda: [python, "-I", "-S", "-c", code])


def test_a_reading_past_its_time_is_killed(monkeypatch, tmp_path):
    """The child never reads its input: on Windows, writing to it would block for ever."""
    pid = tmp_path / "pid"
    code = f"import os,time;open({str(pid)!r},'w').write(str(os.getpid()));time.sleep(60)"
    child(monkeypatch, code)
    started = time.monotonic()
    reason = refusal("a.txt", b"a" * 4_000_000, extract_timeout_s=1.5)
    assert reason == "La lecture du document a dépassé 1,5 s : elle a été arrêtée."
    assert time.monotonic() - started < 20
    assert not psutil.pid_exists(int(pid.read_text()))
    assert nothing_written()
    monkeypatch.undo()


HEAVY = docx(f"<w:p><w:r>{'<w:br/>' * 5_000_000}<w:t>x</w:t></w:r></w:p>")  # 10 s or more


def real_readers() -> list[psutil.Process]:
    found = []
    for process in psutil.Process().children(recursive=True):
        try:
            if str(doc_reader.CHILD) in process.cmdline():
                found.append(process)
        except psutil.Error:
            pass  # it ended meanwhile
    return found


def test_the_real_reader_is_killed_past_its_time():
    assert refusal("a.docx", HEAVY, extract_timeout_s=1.0) == (
        "La lecture du document a dépassé 1 s : elle a été arrêtée."
    )
    assert real_readers() == []
    assert nothing_written()


def test_the_real_reader_dying_halfway_gives_a_reason():
    reasons: list[str] = []
    thread = threading.Thread(target=lambda: reasons.append(refusal("a.docx", HEAVY)))
    thread.start()
    while thread.is_alive() and not (readers := real_readers()):
        time.sleep(0.01)
    readers[0].kill()
    thread.join()
    assert reasons == [DAMAGED]
    assert nothing_written()


def test_a_long_run_of_blanks_is_read_at_once():
    """300 000 blanks: a pattern tried again from each of them took more than 30 s."""
    blanks = " " * 290_000
    body = f'<w:p><w:r><w:t xml:space="preserve">a{blanks}b  </w:t></w:r></w:p>{paragraph("c")}'
    read = doc_reader.read_document(docx(body), "docx", timeout_s=15)
    assert read.text == f"a{blanks}b\n\nc"


def test_the_system_refuses_memory_beyond_the_bound(monkeypatch):
    """The job object on Windows, `RLIMIT_AS` on Linux: reserved, never touched, so that the
    parent's own watch sees nothing."""
    if sys.platform == "darwin":
        pytest.skip("macOS n'applique pas RLIMIT_AS : la surveillance du parent y suffit")
    code = (
        "import json,runpy,sys\n"
        f"m=runpy.run_path({str(doc_reader.CHILD)!r})\n"
        "h=json.loads(sys.stdin.buffer.readline());sys.stdin.buffer.read()\n"
        "m['limit_self'](h['memory_mb'],h['cpu_s'])\n"
        "try: b=bytearray(h['memory_mb']*2**20);print('{}')\n"
        'except MemoryError: print(\'{"error":"memory"}\')\n'
    )
    child(monkeypatch, code)
    assert refusal("a.txt", b"texte") == (
        "La lecture du document demandait trop de mémoire : elle a été arrêtée."
    )


def test_a_document_that_needs_too_much_memory_is_stopped_for_real():
    """The real child and a real document: seven million paragraphs, one inside the other,
    which the parser must all remember."""
    started = time.monotonic()
    assert refusal("a.docx", docx("<w:p>" * 7_000_000)) == (
        "La lecture du document demandait trop de mémoire : elle a été arrêtée."
    )
    assert time.monotonic() - started < 25
    assert nothing_written()


def test_the_peak_is_the_childs_own():
    """On Linux, `ru_maxrss` would give the peak of this process, kept across `exec`."""
    held = bytearray(b"x") * (300 * 2**20)
    peak = doc_reader.read_document(b"texte", "txt").peak_rss_mb
    assert len(held) == 300 * 2**20
    assert 1 < peak < 100


def test_without_the_systems_bound_the_parent_kills_the_child(monkeypatch):
    class NoJob:
        def __init__(self, *_):
            pass

        def close(self):
            pass

    monkeypatch.setattr(doc_reader, "_Job", NoJob)  # the system refuses the job object
    child(monkeypatch, "import time;b=bytearray(b'x')*(400*2**20);time.sleep(60)")
    started = time.monotonic()
    assert refusal("a.txt", b"texte") == (
        "La lecture du document demandait trop de mémoire : elle a été arrêtée."
    )
    assert time.monotonic() - started < 25


def test_the_child_inherits_no_key(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "cle-de-test")
    monkeypatch.setenv("HTTPS_PROXY", "http://moi:mdp@proxy")
    code = (
        "import json,os,sys;sys.stdin.buffer.read();"
        "print(json.dumps({'text':' '.join(sorted(os.environ)),'tables':0,'peak_rss_mb':1}))"
    )
    child(monkeypatch, code)
    names = set(doc_reader.read_document(b"texte", "txt").text.upper().split())
    # What the system itself adds to an empty environment (LC_CTYPE: Python, on Linux).
    assert names <= {"SYSTEMROOT", "LC_CTYPE", "__CF_USER_TEXT_ENCODING"}


def test_a_child_that_dies_or_talks_nonsense_gives_a_reason(monkeypatch):
    for code in ("raise SystemExit(3)", "print('bonjour')", 'print(\'{"error": "autre"}\')'):
        child(monkeypatch, code)
        assert refusal("a.txt", b"texte") == DAMAGED


def test_the_layout_mode_is_not_there_yet():
    with pytest.raises(ValueError, match="Q16"):
        doc_reader.read_document(b"texte", "txt", "layout")


def test_one_reading_at_a_time(monkeypatch, tmp_path):
    """Two imports together: their children never overlap."""
    log = tmp_path / "log"
    code = (
        "import sys,time;sys.stdin.buffer.read()\n"
        f"f=open({str(log)!r},'a');f.write('<');f.flush();time.sleep(.4);f.write('>');f.close()\n"
        'print(\'{"text":"a","tables":0,"peak_rss_mb":1}\')'
    )
    child(monkeypatch, code)
    threads = [
        threading.Thread(target=user_docs.import_doc, args=(LOCAL_OWNER, "a.txt", b"a", limits()))
        for _ in range(3)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert log.read_text() == "<><><>"


def test_a_reading_that_waits_too_long_says_so():
    with doc_reader._one_reader:
        assert refusal("a.txt", b"texte", extract_timeout_s=0.2) == (
            "Un autre document est en cours de lecture : réessayez dans quelques secondes."
        )


# ---------- the store ----------


@pytest.mark.parametrize("bound", ["files", "chars"])
def test_two_imports_at_once_on_the_last_place_keep_one(bound):
    user_docs.import_doc(LOCAL_OWNER, "a.txt", b"a" * 10, limits())
    last = limits(max_files=2) if bound == "files" else limits(max_total_chars=20)
    barrier, outcomes = threading.Barrier(2), []

    def run(name: str) -> None:
        barrier.wait()
        try:
            user_docs.import_doc(LOCAL_OWNER, name, b"b" * 10, last)
            outcomes.append("ok")
        except DocRefused as refused:
            outcomes.append(refused.reason.key)

    threads = [threading.Thread(target=run, args=(n,)) for n in ("b.txt", "c.txt")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    key = "user_docs.too_many" if bound == "files" else "user_docs.too_long"
    assert sorted(outcomes) == ["ok", key]
    assert len(user_docs.list_docs(LOCAL_OWNER)) == len(files()) == 2


def test_an_import_cut_while_writing_leaves_no_half_document():
    """The process dies between the temporary file and its final name."""
    code = (
        "import os\n"
        "from harness_lab.rag import user_docs\n"
        "user_docs.os.replace = lambda *a: os._exit(9)\n"
        "user_docs.import_doc('local', 'a.txt', b'texte')\n"
    )
    done = subprocess.run([sys.executable, "-c", code], timeout=120, env=dict(os.environ))
    assert done.returncode == 9
    [left] = files()
    assert re.fullmatch(r"doc_[0-9a-f]{16}\.tmp", left)
    text = (user_docs_dir() / left).read_bytes()
    assert user_docs.list_docs(LOCAL_OWNER) == []
    assert files() == []  # what was left is gone as soon as the list is shown
    (user_docs_dir() / left).write_bytes(text)
    doc = user_docs.import_doc(LOCAL_OWNER, "b.txt", b"texte", limits())
    assert files() == [f"{doc.doc_id}.json"]
    (user_docs_dir() / left).write_bytes(text)
    user_docs.erase_doc(LOCAL_OWNER, doc.doc_id)
    assert files() == []


def test_a_leftover_that_is_held_blocks_no_import(monkeypatch):
    first = user_docs.import_doc(LOCAL_OWNER, "a.txt", b"texte", limits())
    held = user_docs_dir() / "doc_0123456789abcdef.tmp"
    held.write_bytes(b"x")
    real = Path.unlink

    def unlink(self, *args, **kw):  # Windows, while an antivirus reads the file
        if self.name == held.name:
            raise PermissionError(13, "held", str(self))
        real(self, *args, **kw)

    monkeypatch.setattr(Path, "unlink", unlink)
    second = user_docs.import_doc(LOCAL_OWNER, "b.txt", b"texte", limits())
    assert user_docs.list_docs(LOCAL_OWNER) == [first, second]
    assert user_docs.erase_all(LOCAL_OWNER).remaining == [held.name]


def test_a_folder_that_cannot_be_listed_is_reported(monkeypatch):
    user_docs.import_doc(LOCAL_OWNER, "a.txt", b"texte", limits())
    kept = user_docs_dir() / "structures"
    kept.mkdir()
    (kept / "wiki.json").write_text("{}", encoding="utf-8")
    real = os.scandir

    def scandir(path="."):
        if Path(path) == kept:
            raise PermissionError(13, "denied", str(path))
        return real(path)

    monkeypatch.setattr(os, "scandir", scandir)
    assert user_docs.erase_all(LOCAL_OWNER).remaining == ["structures/"]


def test_a_disk_error_gives_a_reason_and_leaves_nothing(monkeypatch):
    def full(*_):
        raise OSError(28, "No space left", str(config.data_dir()))

    monkeypatch.setattr(user_docs.os, "fsync", full)
    assert refusal("a.txt", b"texte") == (
        "Le texte du document n'a pas pu être enregistré sur ce poste : vérifiez l'espace libre."
    )
    assert files() == []


def test_an_unreadable_file_is_left_out_without_quoting_it(caplog):
    doc = user_docs.import_doc(LOCAL_OWNER, "a.txt", b"texte", limits())
    broken = user_docs_dir() / "doc_0123456789abcdef.json"
    broken.write_text(json.dumps({"doc": SECRET, "text": SECRET}), encoding="utf-8")
    with caplog.at_level(logging.DEBUG):
        assert user_docs.list_docs(LOCAL_OWNER) == [doc]
    assert "doc_0123456789abcdef left out: ValidationError" in caplog.text
    assert SECRET not in caplog.text and str(config.data_dir()) not in caplog.text
    assert user_docs.erase_all(LOCAL_OWNER).files == sorted([broken.name, f"{doc.doc_id}.json"])


def test_erasing_everything_touches_one_owner_only():
    mine = [user_docs.import_doc(LOCAL_OWNER, n, b"abc", limits()) for n in ("1.txt", "2.md")]
    other = user_docs.import_doc("a", "3.txt", b"abcd", limits())
    later = user_docs_dir() / "structures" / "wiki.json"  # what a later story will put there
    later.parent.mkdir()
    later.write_text("{}", encoding="utf-8")
    report = user_docs.erase_all(LOCAL_OWNER)
    assert [(d.doc_id, d.title_text, d.chars) for d in report.documents] == [
        (mine[0].doc_id, "1.txt", 3),
        (mine[1].doc_id, "2.md", 3),
    ]
    assert sorted(report.files) == sorted(
        [*(f"{d.doc_id}.json" for d in mine), "structures/wiki.json"]
    )
    assert report.remaining == []
    assert not user_docs_dir().exists()
    assert user_docs.list_docs("a") == [other]
    assert user_docs.erase_all(LOCAL_OWNER) == user_docs.ErasureReport()  # twice: nothing


def test_erasing_one_document():
    first = user_docs.import_doc(LOCAL_OWNER, "1.txt", b"abc", limits())
    second = user_docs.import_doc(LOCAL_OWNER, "2.txt", b"abc", limits())
    report = user_docs.erase_doc(LOCAL_OWNER, first.doc_id)
    assert [d.doc_id for d in report.documents] == [first.doc_id]
    assert report.files == [f"{first.doc_id}.json"]
    assert user_docs.list_docs(LOCAL_OWNER) == [second]
    with pytest.raises(user_docs.UnknownDoc):
        user_docs.erase_doc(LOCAL_OWNER, first.doc_id)


def test_an_id_never_leaves_the_owners_folder():
    other = user_docs.import_doc("a", "1.txt", b"abc", limits())
    (config.data_dir() / "settings.json").write_text("{}", encoding="utf-8")
    for doc_id in (
        "../../settings",
        "..\\..\\settings",
        f"../a/{other.doc_id}",
        other.doc_id,  # another owner's
        f"{other.doc_id}\n",
        "doc_0123456789ABCDEF",
        "",
    ):
        with pytest.raises(user_docs.UnknownDoc):
            user_docs.erase_doc(LOCAL_OWNER, doc_id)
    assert (config.data_dir() / "settings.json").exists()
    assert user_docs.list_docs("a") == [other]


def test_a_file_that_cannot_be_deleted_is_reported(monkeypatch):
    doc = user_docs.import_doc(LOCAL_OWNER, "1.txt", b"abc", limits())
    real = Path.unlink

    def held(self, *args, **kw):
        if self.suffix == ".json":
            raise PermissionError(13, "held", str(self))
        real(self, *args, **kw)

    monkeypatch.setattr(Path, "unlink", held)
    report = user_docs.erase_all(LOCAL_OWNER)
    assert (report.documents, report.files) == ([], [])
    assert report.remaining == [f"{doc.doc_id}.json"]


def test_erasing_during_a_reading_leaves_nothing_behind(monkeypatch, tmp_path):
    reading = tmp_path / "reading"
    code = (
        f"import sys,time;sys.stdin.buffer.read();open({str(reading)!r},'w').close();"
        'time.sleep(1);print(\'{"text":"a","tables":0,"peak_rss_mb":1}\')'
    )
    child(monkeypatch, code)
    reasons: list[str] = []
    thread = threading.Thread(target=lambda: reasons.append(refusal("a.txt", b"a")))
    thread.start()
    while not reading.exists():
        time.sleep(0.01)
    user_docs.erase_all(LOCAL_OWNER)
    thread.join()
    assert reasons == [
        "Vos documents ont été effacés pendant cette lecture : celui-ci n'a pas été gardé. "
        "Importez-le à nouveau si vous en avez besoin."
    ]
    assert files() == []


# ---------- the session and the API ----------


@pytest.fixture
def served():
    session = AppSession(config.Config(values={"user_docs": {"max_file_mb": 1}}))
    app = create_app(
        DiagnosticSession(session.cfg, port=8421), port=8421, version="test", app_session=session
    )
    return session, TestClient(app, base_url="http://127.0.0.1:8421")


def sent(client: TestClient, name: str, data: bytes):
    body = {"name": name, "data_base64": base64.b64encode(data).decode()}
    return client.post("/api/user_docs", json=body, headers=HEADERS)


def docs_events(mark: int) -> list:
    return [e for e in get_journal().events_since(mark) if e.kind.startswith("user_doc")]


def test_the_api_imports_lists_and_erases(served, caplog):
    session, client = served
    assert session._owner_id == "local"
    mark = get_journal().last_seq()
    with caplog.at_level(logging.DEBUG):
        answer = sent(client, "C:\\Users\\moi\\note.txt", SECRET.encode())
        assert answer.status_code == 200
        doc = answer.json()["document"]
        assert set(doc) == {
            *("doc_id", "title_text", "kind", "chars"),
            *("sha256", "added_at", "suspect_chunks", "suspect_model", "reader"),
        }
        listed = client.get("/api/user_docs").json()
        scan = listed.pop("scan")  # Q5: no classifier here, and the panel says why
        assert scan["reason_text"] and scan["running"] is False
        line = doc | {"scan": "none", "model_text": None, "reason_text": None}
        assert listed == {
            "documents": [line],
            "chars": len(SECRET),
            "limits": {
                "formats": ["txt", "md", "docx"],
                "max_files": 20,
                "max_file_mb": 1,
                "max_total_chars": 300_000,
                "extract_timeout_s": 30.0,
            },
        }
        erased = client.delete("/api/user_docs")
    gone = {"doc_id": doc["doc_id"], "title_text": "note.txt", "chars": len(SECRET)}
    report = {"documents": [gone], "files": [f"{doc['doc_id']}.json"], "remaining": []}
    assert (erased.status_code, erased.json()) == (200, {"report": report})
    assert client.get("/api/user_docs").json()["documents"] == []
    added, removed = docs_events(mark)
    assert (added.kind, added.payload) == ("user_doc_added", gone | {"kind": "txt"})
    assert (removed.kind, removed.payload) == ("user_docs_erased", {"count": 1, "report": report})
    for event in (added, removed):
        assert (event.context_id, event.turn_id, event.step_id) == ("docs", None, None)
        assert (event.actor, event.trigger) == ("harness", "user")
    shown = json.dumps([listed, erased.json(), added.payload, removed.payload]) + caplog.text
    for private in (SECRET, str(config.data_dir()), "moi"):
        assert private not in shown


def test_a_refusal_is_told_and_traced(served):
    _, client = served
    mark = get_journal().last_seq()
    answer = sent(client, "C:\\Users\\moi\\a.docx", b"Bonjour")
    assert (answer.status_code, answer.json()) == (409, {"detail": MISMATCH})
    [event] = docs_events(mark)
    assert event.kind == "user_doc_refused"
    assert event.payload == {"name": "a.docx", "reason_text": MISMATCH}
    assert nothing_written()


def test_a_refusal_is_in_the_sessions_language(served):
    session, client = served
    session._language = "de"
    answer = sent(client, "a.pdf", b"%PDF-1.7")
    assert answer.json() == {"detail": msg("user_docs.pdf_unavailable", "de")}
    assert answer.json()["detail"].startswith("PDF-Dateien können noch nicht gelesen werden")


def test_the_request_is_bounded_before_it_is_decoded(served):
    _, client = served
    too_big = "Ce fichier est trop gros : 1 Mo au plus par fichier."
    mark = get_journal().last_seq()
    one_more = sent(client, "a.txt", b"a" * (1024 * 1024 + 1))  # within the body's own margin
    assert (one_more.status_code, one_more.json()) == (409, {"detail": too_big})
    far_more = sent(client, "b.txt", b"a" * (3 * 1024 * 1024))
    assert (far_more.status_code, far_more.json()) == (413, {"detail": too_big})
    assert [e.payload["name"] for e in docs_events(mark)] == ["a.txt", ""]


def test_an_invalid_request_never_echoes_what_was_sent(served):
    _, client = served
    bad = client.post(
        "/api/user_docs", json={"name": "a.txt", "data_base64": "é!" + SECRET}, headers=HEADERS
    )
    assert bad.status_code == 409
    assert bad.json() == {"detail": "Le fichier reçu est illisible (base64 invalide)."}
    for body in ({"name": "a.txt"}, {"name": "a.txt", "data_base64": "YQ==", SECRET: 1}, [SECRET]):
        answer = client.post("/api/user_docs", json=body, headers=HEADERS)
        assert answer.status_code == 422
    missing = client.post("/api/user_docs", json={"name": SECRET}, headers=HEADERS)
    assert missing.json()["errors"] == [{"loc": ["body", "data_base64"], "type": "missing"}]
    assert SECRET not in missing.text
    as_json = HEADERS | {"content-type": "application/json"}
    assert client.post("/api/user_docs", content=b"{", headers=as_json).status_code == 422
    assert client.post("/api/user_docs", json={}).status_code == 403  # no origin


def test_an_unknown_document_is_a_404(served):
    _, client = served
    mark = get_journal().last_seq()
    for doc_id in ("doc_0123456789abcdef", "..%2F..%2Fsettings", "settings"):
        answer = client.delete(f"/api/user_docs/{doc_id}")
        assert answer.status_code == 404
        assert "settings" not in answer.text
    assert docs_events(mark) == []


def test_an_empty_id_never_erases_everything(served):
    """`DELETE /api/user_docs/`: the trailing slash was redirected to « all »."""
    _, client = served
    doc = sent(client, "a.txt", b"texte").json()["document"]
    answer = client.delete("/api/user_docs/", headers=HEADERS)
    assert (answer.status_code, answer.json()) == (404, {"detail": "Document inconnu."})
    line = doc | {"scan": "none", "model_text": None, "reason_text": None}
    assert client.get("/api/user_docs").json()["documents"] == [line]


def test_a_reset_keeps_the_documents(served):
    session, client = served
    doc = sent(client, "a.txt", b"texte").json()["document"]
    session.state = "idle"
    session.reset()
    assert [d["doc_id"] for d in client.get("/api/user_docs").json()["documents"]] == [
        doc["doc_id"]
    ]
