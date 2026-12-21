"""The LLM Wiki exported as an Open Knowledge Format bundle (Q13, OKF v0.3).

OKF (github.com/open-knowledge-format/open-knowledge-format, SPEC.md) is a directory of Markdown
files with a YAML header, no tool required. `export_bundle` turns the wiki into such a directory,
zipped in memory: each page is a concept (`source/<slug>.md`, `concept/<slug>.md`, `type:
wiki_source` or `wiki_concept`), a root `index.md` carries `okf_version` and lists the pages, a
`log.md` carries the date of the export. The wiki's `[[page]]` links are not OKF links (§ 6.1):
each one is rewritten as a Markdown link, relative to the page that holds it; a link with no
target page is kept as a link to the file it would have (OKF accepts broken links). OKF has no
notion of audience: the profile is HarnessLab's own (`no_hr`, the default, leaves out the pages
fed by a document of `hr` audience; `all` exports every page).

Pure: the wiki in, the bytes of a zip out. No file read or written, no network. The clock is a
parameter (`built_at`), the bundle is the same for the same input.
"""

from __future__ import annotations

import io
import posixpath
import re
import unicodedata
import zipfile
from datetime import datetime
from typing import Any, Literal
from urllib.parse import quote

import yaml

from harness_lab import __version__
from harness_lab.messages import msg
from harness_lab.rag import wiki as rag_wiki

OKF_VERSION = "0.3"
SHIPPED_LICENSE = "Apache-2.0"  # the shipped corpus is the repository's own text
RESERVED = frozenset({"index", "log"})  # OKF § 3.1: never a concept's file name
# A file Windows cannot create, whatever its extension: the zip must unpack there too.
WINDOWS_RESERVED = frozenset(
    {"con", "prn", "aux", "nul"} | {f"{d}{n}" for d in ("com", "lpt") for n in range(10)}
)
TYPES = {"source": "wiki_source", "concept": "wiki_concept"}
FOLDERS = {"source": "source", "concept": "concept"}
Profile = Literal["no_hr", "all"]
PROFILES: tuple[str, ...] = ("no_hr", "all")
_NOT_SLUG = re.compile(r"[^a-z0-9]+")
_ZIP_MIN_YEAR = 1980


def slug(text: str) -> str:
    """ASCII, lower case, words joined by `-`: no space, no accent, no `/`, no `.`. Never empty,
    never `index` or `log`, never a name Windows reserves (`con`, `nul`, `com1`...)."""
    folded = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode("ascii")
    out = _NOT_SLUG.sub("-", folded).strip("-") or "page"
    return f"{out}-page" if out in RESERVED | WINDOWS_RESERVED else out


def _folder_and_name(page_id: str) -> tuple[str, str]:
    for kind, prefix in (("source", rag_wiki.SOURCE_PREFIX), ("concept", rag_wiki.CONCEPT_PREFIX)):
        if page_id.startswith(prefix):
            return FOLDERS[kind], page_id[len(prefix) :]
    return "", page_id


def _paths(pages: list[rag_wiki.Page]) -> dict[str, str]:
    """The bundle path of each page (`source/<slug>.md`), two ids never on one path (a number
    after the slug, whatever the case)."""
    taken: set[str] = set()
    out: dict[str, str] = {}
    for page in pages:
        folder, name = _folder_and_name(page.id)
        base = slug(name)
        candidate, n = base, 1
        while posixpath.join(folder, f"{candidate}.md").lower() in taken:
            n += 1
            candidate = f"{base}-{n}"
        path = posixpath.join(folder, f"{candidate}.md")
        taken.add(path.lower())
        out[page.id] = path
    return out


def _safe_name(name: str) -> str:
    parts = name.split("/")
    if not name or name.startswith("/") or "\\" in name or ".." in parts or "" in parts:
        raise ValueError(f"unsafe path in the bundle: {name!r}")
    return name


def _href(target: str, source: str) -> str:
    return quote(posixpath.relpath(target, posixpath.dirname(source) or "."), safe="/.-_~")


def _label(text: str) -> str:
    return " ".join(text.split()).replace("[", "(").replace("]", ")")


def _line(text: str) -> str:
    return " ".join(text.split())


def _front(data: dict[str, Any]) -> str:
    body = yaml.safe_dump(
        data, allow_unicode=True, sort_keys=False, width=1_000_000, default_flow_style=False
    )
    return f"---\n{body}---\n"


def _actor(wiki: rag_wiki.Wiki, page: rag_wiki.Page) -> str:
    """Who wrote the page's synthesis (an OKF actor, § 7): the rule, `harness-lab/<version>`;
    a recompilation, its model as the wiki file names it. A name `<provider>/<model>` (a cloud
    catalog's) is kept; any other (a local model's label, several models) has no provider to
    say, and becomes the opaque actor `model:<name>`, a non-human scheme OKF accepts."""
    if page.source == "rebuilt" and wiki.rebuilt is not None:
        names = [m.strip() for m in wiki.rebuilt.model.split(" + ") if m.strip()]
        if len(names) == 1 and re.fullmatch(r"[^\s/:]+/[^\s]+", names[0]):
            return names[0]
        return "model:" + "+".join(n.replace(" ", "_") for n in names)
    return f"harness-lab/{__version__}"


def _document_path(doc_id: str) -> str:
    return f"corpus/{quote(doc_id, safe='')}.md"


def export_bundle(
    wiki: rag_wiki.Wiki,
    lang: str,
    profile: Profile = "no_hr",
    *,
    built_at: datetime | None = None,
    license: str | None = None,
) -> bytes:
    """The zip (bytes) of the wiki as an OKF v0.3 bundle. `profile`: `no_hr` leaves out the
    pages of `hr` audience (a link to one becomes its plain text: every link left resolves),
    `all` exports every page. `built_at`: the
    export's time (a naive time is taken as local); `license`: an SPDX expression for the root
    header, left out when `None` (the learner's own documents carry none). Raises `ValueError`
    for a wiki with no page, an unknown profile or a path that would leave the bundle."""
    if profile not in PROFILES:
        raise ValueError(f"unknown profile: {profile!r}")
    when = built_at or datetime.now()
    if when.tzinfo is None:
        when = when.astimezone()  # a naive time is the local one: say its offset
    pages = [p for p in wiki.listed() if profile == "all" or p.audience != "hr"]
    if not pages:
        raise ValueError("the wiki has no page to export")
    paths = _paths(pages)
    titles = {p.id: p.title_text for p in wiki.pages.values()}

    def rewrite(page: rag_wiki.Page) -> str:
        def one(found: re.Match[str]) -> str:
            target = found.group(1).strip()
            if target in paths:
                path = paths[target]
                text = titles.get(target) or target
            elif target in titles:  # a page the profile leaves out: its name, no link
                return _label(titles[target] or target)
            else:
                folder, name = _folder_and_name(target)
                path = posixpath.join(folder, f"{slug(name)}.md")
                text = target
            return f"[{_label(text)}]({_href(path, paths[page.id])})"

        return rag_wiki.LINK.sub(one, page.text)

    files: dict[str, str] = {}
    for page in pages:
        header: dict[str, Any] = {
            "type": TYPES.get(page.kind, f"wiki_{page.kind}"),
            "title": _line(page.title_text),
        }
        if page.synthesis_text.strip():
            header["description"] = _line(page.synthesis_text)
        header["tags"] = ["llm-wiki", page.kind, *(["hr"] if page.audience == "hr" else [])]
        header["generated"] = {"by": _actor(wiki, page), "at": when.isoformat(timespec="seconds")}
        header["sources"] = [
            {
                "resource": _document_path(doc_id),
                "title": _line(titles.get(rag_wiki.source_id(doc_id)) or doc_id),
            }
            for doc_id in page.sources
        ]
        files[paths[page.id]] = f"{_front(header)}\n{rewrite(page)}\n"

    root: dict[str, Any] = {
        "okf_version": OKF_VERSION,
        "title": msg("rag_lab.wiki.index_title", lang),
        "description": msg("rag_lab.okf.description", lang, pages=len(pages)),
    }
    if license:
        root["license"] = license
    sections = []
    for kind, heading in (("source", "heading_sources"), ("concept", "heading_concept_pages")):
        lines = [
            f"* [{_label(p.title_text)}]({_href(paths[p.id], 'index.md')})"
            + (f" - {_line(p.synthesis_text)}" if p.synthesis_text.strip() else "")
            for p in pages
            if p.kind == kind
        ]
        if lines:
            sections.append(f"# {msg(f'rag_lab.wiki.{heading}', lang)}\n\n" + "\n".join(lines))
    files["index.md"] = f"{_front(root)}\n" + "\n\n".join(sections) + "\n"
    entry = msg("rag_lab.okf.log_entry", lang, pages=len(pages), version=__version__)
    files["log.md"] = (
        f"# {msg('rag_lab.okf.log_title', lang)}\n\n## {when.date().isoformat()}\n"
        f"* **Creation**: {entry}\n"
    )

    stamp = (
        max(when.year, _ZIP_MIN_YEAR),
        when.month,
        when.day,
        when.hour,
        when.minute,
        when.second,
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(_safe_name(name), stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, files[name].encode("utf-8"))
    return buffer.getvalue()


__all__ = ["OKF_VERSION", "PROFILES", "SHIPPED_LICENSE", "export_bundle", "slug"]
