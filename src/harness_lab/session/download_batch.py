"""S20: « Tout télécharger » of the « Autres modèles » tab: which models it takes, which it
leaves out and why, and the texts it shows. Pure: the download itself is the session's
(`AppSession.download_all`), which reuses `download_model`'s."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from harness_lab.config import ModelFile
from harness_lab.messages import msg, number
from harness_lab.models.download import missing_files

_MB = 1_000_000  # decimal, like the cards' sizes
_GB_FROM = 100 * _MB  # under it, a total in Go would read « 0,0 Go »


@dataclass(frozen=True)
class Item:
    """One model of the queue: its card's key and its `download_model` target."""

    key: str
    target: str
    files: tuple[ModelFile, ...]
    extra: str | None = None  # U6: the extra to install first, which unlocks it


@dataclass
class Batch:
    """The queue of one « Tout télécharger », kept by the session until the next download."""

    keys: list[str]
    index: int = 0  # 1-based: the model being downloaded
    running: bool = True
    done: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    stopped: bool = False

    def progress(self) -> dict[str, Any] | None:
        """The `download_batch` of `session_state`, while the queue runs."""
        if not self.running or not self.index:
            return None
        return {"index": self.index, "count": len(self.keys), "key": self.keys[self.index - 1]}


def plan(
    models: Sequence[dict[str, Any]],
    dest: Path,
    *,
    resolve: Callable[[str], tuple[Sequence[ModelFile] | None, str | None]],
    licensed: Callable[[str], bool],
    lang: str,
    unlocked_by: Callable[[dict[str, Any]], str | None] | None = None,
) -> tuple[list[Item], list[dict[str, str]]]:
    """The models of the registry still to fetch, in its order, and those left out with their
    reason: a licence to accept (`licensed`), a missing extra (the card is `unavailable`),
    the decision role taken by the cloud (its key is saved), or the session's own refusal.
    `resolve`: a target's files (`None`: they cannot be read) and why the session refuses it.
    `unlocked_by` (U6): the extra about to be installed that a model waits for: it is taken."""
    cloud_decision = any(
        m["category"] == "decision" and m["hosting"] == "cloud" and m["state"] == "available"
        for m in models
    )
    items: list[Item] = []
    excluded: list[dict[str, str]] = []
    for model in models:
        target = model["download_target"]
        if not target:
            continue
        files, refusal = resolve(target)
        on_disk = (
            model["state"] in ("available", "active")
            if files is None
            else not missing_files(files, dest)
        )
        if on_disk:
            continue
        reason: str | None = None
        extra = unlocked_by(model) if unlocked_by is not None else None
        if licensed(target):
            reason = msg("other_models.batch.excluded_licence", lang)
        elif model["state"] == "unavailable" and extra is None:
            reason = model["reason_text"]
        elif cloud_decision and model["category"] == "decision":
            reason = msg("other_models.batch.excluded_cloud", lang)
        elif extra is None:
            reason = refusal
        if reason is None and files is not None:
            items.append(Item(model["key"], target, tuple(files), extra))
        else:
            excluded.append(
                {"key": model["key"], "name_text": model["name_text"], "reason_text": reason or ""}
            )
    return items, excluded


def total_bytes(items: Sequence[Item], dest: Path) -> int:
    """The bytes still to fetch for all of `items`, a file shared by two models counted once."""
    sizes = {f.path: f.size for item in items for f in missing_files(item.files, dest)}
    return sum(sizes.values())


def size_text(size: int, lang: str) -> str:
    if size >= _GB_FROM:
        return msg("other_models.batch.size_gb", lang, n=number(size / 1e9, lang, 1))
    return msg("other_models.batch.size_mb", lang, n=number(max(1, round(size / _MB)), lang))


def view(
    models: Sequence[dict[str, Any]],
    dest: Path,
    items: Sequence[Item],
    excluded: list[dict[str, str]],
    batch: Batch | None,
    lang: str,
) -> dict[str, Any]:
    """The `batch` of `GET /api/other_models`: the header before, the position during, the
    outcome after, and the models left out."""
    names = {m["key"]: m["name_text"] for m in models}
    header = None
    if items:
        form = "one" if len(items) == 1 else "other"
        header = msg(
            f"other_models.batch.header_{form}",
            lang,
            count=len(items),
            size=size_text(total_bytes(items, dest), lang),
        )
    progress = summary = None
    if batch is not None and batch.running:
        progress = batch.progress()
        if progress is not None:
            progress["position_text"] = msg(
                "other_models.batch.position",
                lang,
                index=progress["index"],
                count=progress["count"],
                name=names.get(progress["key"], progress["key"]),
            )
    elif batch is not None:
        parts = [msg("other_models.batch.done", lang, done=len(batch.done), count=len(batch.keys))]
        if batch.failed:
            failed = ", ".join(names.get(key, key) for key in batch.failed)
            parts.append(msg("other_models.batch.failed", lang, names=failed))
        if batch.stopped:
            parts.append(msg("other_models.batch.stopped", lang))
        summary = {"text": " ".join(parts), "failed_keys": list(batch.failed)}
    return {
        "count": len(items),
        "header_text": header,
        "excluded": excluded,
        "progress": progress,
        "summary": summary,
    }
