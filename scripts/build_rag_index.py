"""Builds the RAG index (story 15, AD-22): the corpus of `content/`, chunked and embedded
offline with the model `[rag.embedding]` names, written into `[rag] index_path`. J6: the
brick's active embedding (`settings.json` `active_models.embedding`, else `[rag.embedding]`),
or the one `--model <id>` names; another model than `[rag.embedding]` writes its own index in
the data folder (`rag/rag_index.<id>[.<lang>].sqlite`), never the shipped one. The RAG
card of HarnessLab does the same (« Construire l'index »). Languages (4/5): `--lang` (`fr` by
default, never read from `settings.json`) picks the corpus and its titles
(`content/i18n/{lang}/`) and the index (`rag_index.{lang}.sqlite` outside French).
Languages (5/5): what it prints is always English (`content/messages.yaml`, section
`build_rag_index`, read in `en`), whatever `--lang` and `settings.json` say.

    uv run python scripts/build_rag_index.py [--lang fr|en|de] [--download] [--model ID|CHEMIN]

The network guard is installed first: loopback only, or, with `--download`, the hosts of
`[net] allowed_hosts` (huggingface.co, *.hf.co) to fetch the model's files beforehand.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from pathlib import Path

from harness_lab import config as _config
from harness_lab.net.guard import install as _install_guard

# AD-15: before any third-party import; the network only for `--download`.
_install_guard(_config.load_config().allowed_hosts if "--download" in sys.argv[1:] else [])

from pydantic import ValidationError  # noqa: E402

from harness_lab import config  # noqa: E402
from harness_lab.greenops import LocalMeter, Probe, StageCost  # noqa: E402
from harness_lab.messages import msg, render  # noqa: E402
from harness_lab.models import download  # noqa: E402
from harness_lab.models.embedding import LlamaCppEmbedder, model_path  # noqa: E402
from harness_lab.models.engine import CancelToken  # noqa: E402
from harness_lab.rag.corpus import chunk_corpus, load_rag_content  # noqa: E402
from harness_lab.rag.index import (  # noqa: E402
    IndexInUse,
    VecUnavailable,
    build_index,
    exception_text,
    file_sha256,
    passage_text,
)
from harness_lab.rag.lab import brick_costs_path, write_build_cost  # noqa: E402
from harness_lab.session import active_models  # noqa: E402

TERMINAL = "en"  # the terminal's language (languages 5/5), never `settings.json`'s


def _en(key: str, **kw: object) -> str:
    """`build_rag_index.{key}`, in English."""
    return msg(f"build_rag_index.{key}", TERMINAL, **kw)


BUILD_FROM_THE_CARD_FR = _en("from_the_card")  # the name kept; English since languages 5/5


def _fail(message: str, code: int = 2) -> int:
    print(message, file=sys.stderr)
    return code


def _mo(n: int) -> str:
    return f"{round(n / 1_000_000)}"


def main(
    argv: list[str] | None = None,
    embedder_factory=LlamaCppEmbedder,  # noqa: ANN001
    cfg: config.Config | None = None,
) -> int:
    """`cfg`: the configuration (tests); `harness-lab.toml` and `settings.json` by default."""
    parser = argparse.ArgumentParser(description=_en("description"))
    parser.add_argument("--model", help=_en("help_model"))
    parser.add_argument("--download", action="store_true", help=_en("help_download"))
    parser.add_argument(
        "--lang",
        choices=config.LANGUAGES,
        default=config.DEFAULT_LANGUAGE,
        help=_en("help_lang"),
    )
    args = parser.parse_args(argv)
    cfg = cfg or config.load_config()
    model, error_text = cfg.rag_embedding
    if model is None:
        return _fail(render(error_text, TERMINAL) if error_text else _en("embedding_invalid"))
    # J6: the brick's active embedding, or the declared one `--model` names by its id; any
    # other `--model` is the path of the active model's file, as before.
    choice = active_models.resolve_embedding(cfg)
    chosen = active_models.embedding_candidates(cfg).get(args.model or "")
    if chosen is not None:
        if Path(args.model).is_file():  # a file of the same name: the id wins, said
            print(_en("id_over_path", value=args.model))
        model, args.model = chosen, None
    else:
        model = choice.active or model
        if choice.blocked is not None:  # J9: the cloud embedding chosen was left out
            return _fail(render(choice.blocked, TERMINAL))
    if isinstance(model, config.CloudEmbedding):  # J9: confirmed on the page, never here
        return _fail(_en("cloud_from_card", model=model.label_text))
    try:
        content = load_rag_content(args.lang)
    except (OSError, ValueError, ValidationError) as exc:
        rel = config.content_file("rag.yaml", args.lang).relative_to(config.repo_root())
        return _fail(_en("content_invalid", path=rel.as_posix(), cause=exc))
    if args.download:
        missing = download.missing_files(model.files, config.models_dir())
        if missing:
            print(_en("downloading", count=len(missing), folder=config.models_dir()))
            try:
                download.download_files(missing, config.models_dir(), CancelToken(), _dots)
            except download.DownloadError as exc:
                reason = render(exc.reason_text, TERMINAL)
                return _fail("\n" + _en("download_failed", reason=reason))
            print()
    path = Path(args.model) if args.model else model_path(model)
    if not path.is_file():
        return _fail(_en("model_missing", path=path, url=model.load_file.url))
    declared = model.load_file
    size = path.stat().st_size
    if size != declared.size:
        return _fail(
            _en("wrong_size", path=path, size=size, expected=declared.size, model=model.id)
        )
    if declared.sha256 and file_sha256(path) != declared.sha256.lower():
        return _fail(_en("wrong_sha256", path=path))
    started = time.monotonic()
    print(_en("loading", model=model.label_text, path=path))
    try:
        embedder = embedder_factory(model, path)
    except (ValueError, OSError) as exc:
        return _fail(_en("model_unusable", cause=exception_text(exc, TERMINAL)))
    target = active_models.index_path(cfg, model.id, args.lang)
    # V1.2 story 3 (CAP-8): the build's cost, kept next to the index (`rag_index.cost.json`),
    # which the workshop shows, marked « mesuré à la construction », for this precomputed index.
    probe = Probe(lambda: LocalMeter(cfg.local_gco2e_per_kwh).start(machine=False))
    try:
        meta = build_index(
            content,
            embedder,
            target,
            cfg.rag_chunk_max_chars,
            on_progress=lambda i, n: print(
                "\r" + _en("progress", done=i, total=n), end="", flush=True
            ),
            model_file=path,
            lang=args.lang,
        )
    except IndexInUse as exc:  # held open (Windows): its message, then what to do
        return _fail(f"\n{exc.render(TERMINAL)} {BUILD_FROM_THE_CARD_FR}", 1)
    except (ValueError, OSError, sqlite3.Error, VecUnavailable) as exc:
        return _fail("\n" + _en("not_built", cause=exception_text(exc, TERMINAL)), 1)
    finally:
        embedder.close()
    duration_ms, impact = probe.stop()
    chunks = chunk_corpus(content, cfg.rag_chunk_max_chars, args.lang)
    tokens = sum(_config.estimate_tokens(passage_text(c), cfg.chars_per_token) for c in chunks)
    cost = StageCost("build", "embedding", tokens, duration_ms, 0.0, impact)
    write_build_cost(brick_costs_path(target), "embedding", cost)
    lines = [
        _en("written", path=target),
        _en("documents", count=len(content.documents)),
        _en("extracts", count=meta.chunks, max=meta.chunk_max_chars),
        _en(
            "model",
            model=meta.embedding_model_id,
            dims=meta.dims,
            size=_mo(meta.model_size),
            sha256=meta.model_sha256,
        ),
        _en("duration", seconds=f"{time.monotonic() - started:.1f}"),
    ]
    print("\n" + "\n".join(lines))
    return 0


def _dots(done: int, total: int) -> None:
    print("\r" + _en("download_progress", done=_mo(done), total=_mo(total)), end="", flush=True)


if __name__ == "__main__":
    sys.exit(main())
