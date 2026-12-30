"""H7 (lot H, audit externe 2026-12): answers taken from the repo's contents, without any model.

The learner types a question; HarnessLab gives back at most three passages copied word for
word from the user guide, the glossary and the bricks' sheets, each with its source. The
search is the RAG workshop's BM25 (`rag.lab.bm25_terms`, `lexical_index`, `bm25_scores`):
lower case, accents folded, short stop words, no stemming.

What is searched is an allow list written here (`SOURCES`), never an exclusion list: the
fictitious company's corpus (and the trapped document of the Sécurité module), the demo
files, the workshops' data, prompts, skills and the internal documents are never read.

The index of a language is built at its first question and kept in the process
(`index_for`, read only, shared by every session); a question touches no session, journal,
cache, spend or counter."""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from harness_lab import config, glossary
from harness_lab.rag.lab import bm25_scores, bm25_terms, fold, lexical_index

# The allow list (repo-relative, posix): nothing else is read. Glossary and bricks also read
# their translations under `content/i18n/{lang}/` through `config.content_file`.
GUIDE = "docs/guide.md"
GLOSSARY = "glossary.yaml"
BRICKS = "bricks"
SOURCES: tuple[str, ...] = (GUIDE, f"content/{GLOSSARY}", f"content/{BRICKS}/*.yaml")

PASSAGE_MAX_WORDS = 120  # the guide's paragraphs grouped up to this, never across a heading
EXCERPT_WORDS = 60  # the window shown around the words found
RESULTS_MAX = 3
RELATIVE_FLOOR = 0.30  # a passage is shown from 30 % of the best score
QUESTION_MAX_CHARS = 200
# The words of a question that say nothing of its subject (« à quoi sert », « how do I »),
# accents folded, left out of the query only, on top of the workshop's stop words: without
# them, « à quoi sert le reranking » ranked first a passage that says « quoi » twice. The
# guide is French in every language, so the list is the same for all.
QUESTION_WORDS = frozenset(
    "comment pourquoi quoi quel quelle quels quelles sert servent faire fait peut peux puis je "
    "dois doit veut dire how why which please warum welche welcher welches welchen".split()
)

_FENCE = re.compile(r"^\s*(```|~~~)")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
# HTML tags by name only: `<son dossier>` in a code span is a word of the text, not a tag.
_HTML = re.compile(
    r"</?(?:a|br|details|summary|div|span|img|p|kbd|sup|sub|table|thead|tbody|tr|td|th|em|"
    r"strong|code|pre|ul|ol|li|hr)\b[^>]*>",
    re.IGNORECASE,
)
_TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")
_EMPHASIS = re.compile(r"(\*\*|__|`)")
_QUOTE = re.compile(r"^\s*>\s?")
# T4: `**bold**` in a brick's text, shown bold by static/structured-text.js (same pattern there).
BOLD = re.compile(r"\*\*(\S(?:.*?\S)?)\*\*")


@dataclass(frozen=True)
class Passage:
    """One searchable passage: its kind (`guide`, `glossary`, `brick`), what names its place
    (the guide's headings, the glossary's key and term, the brick's id and label), the
    language its text is written in, the file it comes from (repo-relative) and the text."""

    kind: str
    ref: tuple[str, ...]
    language: str
    file: str
    text: str


def _relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(config.repo_root().resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _text_language(path: Path, lang: str) -> str:
    """The language of a file `content_file` resolved: `lang` when it is a translation."""
    return lang if f"/i18n/{lang}/" in path.as_posix() else config.DEFAULT_LANGUAGE


def _clean_line(line: str) -> str:
    line = _QUOTE.sub("", line)
    line = _IMAGE.sub("", line)
    line = _LINK.sub(r"\1", line)
    line = _HTML.sub("", line)
    return _EMPHASIS.sub("", line).strip()


def _words(text: str) -> int:
    return len(text.split())


def markdown_passages(text: str) -> list[tuple[tuple[str, ...], str]]:
    """`(headings, text)` of a Markdown page: cut at each `##` and `###`, paragraphs grouped
    up to `PASSAGE_MAX_WORDS` words without crossing a heading (a longer paragraph stays
    whole); code blocks left out (each one ends the passage), images and HTML tags left out,
    links kept as their text, table rows kept (their rule lines dropped). The page's `#`
    title names no section."""
    out: list[tuple[tuple[str, ...], str]] = []
    path: tuple[str, ...] = ()
    group: list[str] = []
    paragraph: list[str] = []
    in_code = False

    def end_paragraph() -> None:
        if not paragraph:
            return
        para = " ".join(" ".join(paragraph).split())
        paragraph.clear()
        if not para:
            return
        if group and _words(" ".join(group)) + _words(para) > PASSAGE_MAX_WORDS:
            end_group()
        group.append(para)

    def end_group() -> None:
        if group:
            out.append((path, " ".join(group)))
            group.clear()

    for raw in text.splitlines():
        if _FENCE.match(raw):
            # A code block left out ends the passage: the text before it (« comme suit : »)
            # and the text after it are never shown as one sentence.
            in_code = not in_code
            end_paragraph()
            end_group()
            continue
        if in_code:
            continue
        heading = _HEADING.match(raw)
        if heading:
            end_paragraph()
            end_group()
            level, title = len(heading.group(1)), _clean_line(heading.group(2))
            if level == 2:
                path = (title,)
            elif level >= 3:
                path = (path[0] if path else "", title) if path else (title,)
            continue
        if not raw.strip() or _TABLE_RULE.match(raw):
            end_paragraph()
            continue
        line = _clean_line(raw)
        if line:
            paragraph.append(line)
    end_paragraph()
    end_group()
    return out


def guide_passages(path: Path | None = None) -> list[Passage]:
    """The user guide's passages (French only, whatever the session's language)."""
    path = path or config.repo_root() / GUIDE
    text = path.read_text(encoding="utf-8")
    return [
        Passage("guide", headings, config.DEFAULT_LANGUAGE, _relative(path), body)
        for headings, body in markdown_passages(text)
    ]


def _terms(lang: str) -> tuple[str, dict[str, dict[str, str]]]:
    """The glossary in `lang`, French when the translation is broken: `(language, terms)`."""
    try:
        return lang, glossary.load_terms(lang)
    except (glossary.GlossaryError, OSError, ValueError):
        if lang == config.DEFAULT_LANGUAGE:
            raise
        return config.DEFAULT_LANGUAGE, glossary.load_terms(config.DEFAULT_LANGUAGE)


def render_citations(text: str, terms: dict[str, dict[str, str]]) -> str:
    """`[[g:key]]` as the term's name, `[[g:key|shown]]` as its shown text."""

    def one(match: re.Match[str]) -> str:
        shown = (match.group(2) or "").strip()
        return shown or terms.get(match.group(1), {}).get("term", match.group(1))

    return glossary.DOC_CITATION.sub(lambda m: m.group(2), glossary.CITATION.sub(one, text))


def _term_separator(language: str) -> str:
    return " : " if language == config.DEFAULT_LANGUAGE else ": "


def glossary_passages(lang: str) -> list[Passage]:
    """One passage per term, « Terme : définition », in `lang` (French when untranslated)."""
    language, terms = _terms(lang)
    path = config.content_file(GLOSSARY, language)
    file = _relative(path)
    sep = _term_separator(language)
    return [
        Passage(
            "glossary",
            (key, entry["term"]),
            language,
            file,
            render_citations(f"{entry['term']}{sep}{entry['definition']}", terms),
        )
        for key, entry in terms.items()
    ]


def _paragraphs(items: Any) -> list[str]:
    """`explanation_text`'s paragraphs and bullets, one string each, those of the titled
    sections included, folded or not (T4)."""
    if isinstance(items, str):
        return [items]
    if isinstance(items, dict):
        return _paragraphs(items.get("blocks"))
    out: list[str] = []
    for item in items if isinstance(items, list) else []:
        out.extend(_paragraphs(item))
    return out


def brick_passages(lang: str) -> list[Passage]:
    """One passage per paragraph or bullet of each brick's `explanation_text`."""
    _, terms = _terms(lang)
    out: list[Passage] = []
    for french in sorted((config.content_dir() / BRICKS).glob("*.yaml")):
        brick = french.stem
        path = config.content_file(f"{BRICKS}/{french.name}", lang)
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            continue
        label = str(data.get("label_text") or brick)
        language = _text_language(path, lang)
        for para in _paragraphs(data.get("explanation_text")):
            # S18: a link to the documentation is not a passage.
            plain = BOLD.sub(r"\1", glossary.DOC_CITATION.sub("", para))
            text = " ".join(render_citations(plain, terms).split())
            if text:
                out.append(Passage("brick", (brick, label), language, _relative(path), text))
    return out


def collect_passages(lang: str) -> list[Passage]:
    """Every passage of the allow list for a session in `lang`: guide, glossary, bricks."""
    lang = config.as_language(lang)
    return [*guide_passages(), *glossary_passages(lang), *brick_passages(lang)]


def _names(term: str) -> list[str]:
    """The folded names a term answers to: whole, and « LLM (grand modèle) » as both parts."""
    names = [term]
    inner = re.fullmatch(r"\s*(.+?)\s*\((.+)\)\s*", term)
    if inner:
        names += [inner.group(1), inner.group(2)]
    folded = [" ".join(fold(n).split()) for n in names]
    return [n for n in dict.fromkeys(folded) if len(n) >= 2]


@dataclass(frozen=True)
class GuideIndex:
    """A language's passages, their BM25 index and the glossary's names (read only)."""

    lang: str
    passages: tuple[Passage, ...]
    lexical: Any
    names: tuple[tuple[str, int], ...]  # (folded name, passage index), longest first


def indexed_text(passage: Passage) -> str:
    """What BM25 reads of a passage: its text after the names of its place (the guide's
    headings, the brick's label), so that « mémoire courte » finds that brick's sheet. The
    glossary's passage already starts with its term. Only the text is ever shown."""
    if passage.kind == "guide":
        return " ".join([*passage.ref, passage.text])
    if passage.kind == "brick":
        return f"{passage.ref[1]} {passage.text}"
    return passage.text


def build_index(passages: list[Passage], lang: str) -> GuideIndex:
    lang = config.as_language(lang)
    names = [
        (name, i)
        for i, p in enumerate(passages)
        if p.kind == "glossary"
        for name in _names(p.ref[1])
    ]
    names.sort(key=lambda item: (-len(item[0]), item[1]))
    return GuideIndex(
        lang=lang,
        passages=tuple(passages),
        lexical=lexical_index([indexed_text(p) for p in passages], lang),
        names=tuple(names),
    )


def index_for(lang: str) -> GuideIndex:
    """The index of `lang` (French for an unknown one), built at its first question, then
    kept by the process."""
    lang = config.as_language(lang)
    index = _INDEXES.get(lang)
    if index is None:
        with _INDEXES_LOCK:  # two first questions at once build the index once
            index = _INDEXES.get(lang)
            if index is None:
                index = _INDEXES[lang] = build_index(collect_passages(lang), lang)
    return index


_INDEXES: dict[str, GuideIndex] = {}
_INDEXES_LOCK = threading.Lock()


def clear_indexes() -> None:
    """Forget the indexes built (tests: the next question reads the files again)."""
    with _INDEXES_LOCK:
        _INDEXES.clear()


def exact_terms(index: GuideIndex, query: str) -> list[int]:
    """The glossary passages whose term the question names exactly (whole words, accents and
    case folded), longest name first."""
    folded = " ".join(fold(query).split())
    found: list[int] = []
    for name, i in index.names:
        if i not in found and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", folded):
            found.append(i)
    return found


def segments(words: list[str], hits: list[bool]) -> list[dict[str, Any]]:
    """Words as `{text, hit}` runs: each word found is its own run, the words around it and
    the spaces between them are joined into runs that are not marked."""
    out: list[dict[str, Any]] = []

    def plain(text: str) -> None:
        if out and not out[-1]["hit"]:
            out[-1]["text"] += text
        else:
            out.append({"text": text, "hit": False})

    for n, (word, hit) in enumerate(zip(words, hits, strict=True)):
        if n:
            plain(" ")
        if hit:
            out.append({"text": word, "hit": True})
        else:
            plain(word)
    return out


def excerpt(text: str, terms: set[str], lang: str) -> dict[str, Any]:
    """The `EXCERPT_WORDS` words window holding the most words found (the earliest of equals),
    and the whole passage, both as `{text, hit}` runs; `cut_before`/`cut_after` say whether
    the window leaves words out. The window is then centred on the words found it holds."""
    words = text.split()
    hits = [bool(terms.intersection(bm25_terms(w, lang))) for w in words]
    start = 0
    if len(words) > EXCERPT_WORDS:
        best = -1
        for s in range(len(words) - EXCERPT_WORDS + 1):
            count = sum(hits[s : s + EXCERPT_WORDS])
            if count > best:
                best, start = count, s
        found = [i for i in range(start, start + EXCERPT_WORDS) if hits[i]]
        if found:
            middle = (found[0] + found[-1]) // 2
            start = max(0, min(middle - EXCERPT_WORDS // 2, len(words) - EXCERPT_WORDS))
    end = min(len(words), start + EXCERPT_WORDS)
    return {
        "excerpt": segments(words[start:end], hits[start:end]),
        "cut_before": start > 0,
        "cut_after": end < len(words),
        "passage": segments(words, hits),
    }


def source(passage: Passage) -> dict[str, Any]:
    """What the page needs to name the source (it writes the words in its language)."""
    if passage.kind == "guide":
        return {"kind": "guide", "headings": list(passage.ref)}
    if passage.kind == "glossary":
        return {"kind": "glossary", "key": passage.ref[0], "term": passage.ref[1]}
    return {"kind": "brick", "brick": passage.ref[0], "label": passage.ref[1]}


def search(index: GuideIndex, query: str, limit: int = RESULTS_MAX) -> list[dict[str, Any]]:
    """At most `limit` passages: the glossary's terms the question names, first, then BM25's
    best (a score above 0 and at least `RELATIVE_FLOOR` of the best one)."""
    lang = index.lang
    words = [w for w in dict.fromkeys(bm25_terms(query, lang)) if w not in QUESTION_WORDS]
    terms = set(words)
    scores = (
        bm25_scores(index.lexical, " ".join(words), lang) if words else [0.0] * len(index.passages)
    )
    chosen = exact_terms(index, query)
    best = max(scores, default=0.0)
    if best > 0:
        ranked = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
        chosen += [i for i in ranked if scores[i] >= RELATIVE_FLOOR * best and i not in chosen]
    results = []
    for i in chosen[:limit]:
        passage = index.passages[i]
        results.append(
            {
                "source": source(passage),
                "language": passage.language,
                "score": round(scores[i], 4),
                **excerpt(passage.text, terms, lang),
            }
        )
    return results
