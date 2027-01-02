"""The structures a model rebuilt (contexts, PageIndex, graph, RAPTOR, wiki) on the shipped
corpus, set aside while the work copy changes it.

A structure rebuilt or updated on a changed work copy may quote the user's own text, and its
entries can still match the shipped corpus afterwards (an unchanged paragraph of a changed
document keeps its key). So the files rebuilt on the shipped corpus are kept in
`rag_lab_dir()/shipped_corpus/{lang}/` before the first change, and come back once the copy is
empty again: nothing written from the copy outlives it, and a cloud model, which only receives
the shipped corpus, can never be given it.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from harness_lab import config
from harness_lab.rag import contexts, graph, pageindex, raptor, wiki, workcopy

KINDS = {
    "contexts": contexts.rebuilt_path,
    "pageindex": pageindex.rebuilt_path,
    "graph": graph.rebuilt_path,
    "raptor": raptor.rebuilt_path,
    "wiki": wiki.rebuilt_path,
}


def folder_of(lang: str, folder: Path | None = None) -> Path:
    return (folder or config.rag_lab_dir()) / "shipped_corpus" / lang


def hold(lang: str, folder: Path | None = None) -> None:
    """Before the corpus changes: the rebuilt files copied aside, once (a later change finds
    them there). A copy already changed without them (an earlier version's) holds nothing:
    what its files were written from is unknown, they will not come back."""
    kept = folder_of(lang, folder)
    if kept.is_dir():
        return
    partial = kept.with_name(f"{lang}.tmp")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    if workcopy.load(lang, folder).empty:
        for kind, path_of in KINDS.items():
            live = path_of(lang, folder)
            if live.is_file():
                shutil.copy2(live, partial / f"{kind}.yaml")
    os.replace(partial, kept)


def settle(lang: str, folder: Path | None = None) -> None:
    """Once the copy is empty: the files set aside come back, those written from the copy are
    deleted. Nothing to do otherwise. Interrupted, it is done again at the next call."""
    kept = folder_of(lang, folder)
    if not kept.is_dir() or not workcopy.load(lang, folder).empty:
        return
    for kind, path_of in KINDS.items():
        live, aside = path_of(lang, folder), kept / f"{kind}.yaml"
        if aside.is_file():
            live.parent.mkdir(parents=True, exist_ok=True)
            tmp = live.with_name(live.name + ".tmp")
            shutil.copy2(aside, tmp)
            os.replace(tmp, live)
        else:
            live.unlink(missing_ok=True)
    # Renamed first: a folder half deleted would read as « nothing was rebuilt ».
    done = kept.with_name(f"{lang}.tmp")
    shutil.rmtree(done, ignore_errors=True)
    os.replace(kept, done)
    shutil.rmtree(done, ignore_errors=True)


def drop(kind: str, lang: str, folder: Path | None = None) -> None:
    """« Rétablir » of one structure: its file set aside does not come back either."""
    (folder_of(lang, folder) / f"{kind}.yaml").unlink(missing_ok=True)
