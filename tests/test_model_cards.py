"""Lot 3 of 2026-10-04: the cards of « Diagnostic et modèles » (`catalog.group_sources`), one
test per row of the spec's I/O matrix, the quantization read in a header, and the
publishers' logos shipped with the page.

Synthetic GGUF headers (`gguf_writer`) and candidates built by hand: no model loaded, no
network.
"""

from __future__ import annotations

import hashlib
import os
import re
import struct
import sys
from pathlib import Path

import pytest
import yaml
from fake_engine import CHATML
from gguf_writer import write_gguf

from harness_lab import config
from harness_lab.models import catalog
from harness_lab.models.discovery import ModelCandidate

GIB = 1024**3
STATIC = config.repo_root() / "src" / "harness_lab" / "web" / "static"
LOGOS = STATIC / "logos"


@pytest.fixture(autouse=True)
def _fresh_publishers():
    catalog.load_publishers.cache_clear()
    yield
    catalog.load_publishers.cache_clear()


def _gguf(path: Path, padding: int = 0, **meta) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = {k.replace("__", "."): v for k, v in meta.items()}
    fields.setdefault("tokenizer.chat_template", CHATML)
    if padding:
        fields["harness_lab.padding"] = "x" * padding  # other bytes, the same model
    return write_gguf(path, fields)


QWEN3 = {
    "general__architecture": "qwen3",
    "general__basename": "Qwen3",
    "general__finetune": "Instruct",
    "general__version": "2507",
    "general__size_label": "4B",
    "general__name": "Qwen3 4B Instruct 2507",
    "general__file_type": 15,  # Q4_K_M
}


def _file(path: Path, source: str = "hf_cache") -> ModelCandidate:
    return ModelCandidate(
        source=source,
        status="found",
        path=str(path),
        name=path.name,
        size_bytes=path.stat().st_size,
    )


def _ollama_served(blob: Path | None, quantization: str | None = "Q4_K_M") -> ModelCandidate:
    return ModelCandidate(
        source="server",
        status="server",
        server_url="http://127.0.0.1:11434",
        name="qwen3:4b",
        engine="ollama",
        ref="ollama/qwen3:4b",
        provider="Ollama",
        gguf_path=None if blob is None else str(blob),
        publisher_hint="qwen3",
        params_label="4B",
        size_bytes=None if blob is None else blob.stat().st_size,
        quantization=quantization,
    )


def _groups(candidates: list[ModelCandidate], cfg: config.Config | None = None) -> list[dict]:
    cfg = cfg or config.Config(values={"cloud": {"models": []}})
    return catalog.models_payload(candidates, cfg)["groups"]


def _cards(candidates: list[ModelCandidate]) -> list[dict]:
    return [card for group in _groups(candidates) for card in group["cards"]]


# ---------- the quantization ----------


@pytest.mark.parametrize(
    ("value", "text"),
    [(15, "Q4_K_M"), (7, "Q8_0"), (1, "F16"), (32, "BF16"), (38, "MXFP4"), (15 | 1024, "Q4_K_M")],
)
def test_file_type_names_the_quantization(value, text):
    assert catalog.file_type_text(value) == text


@pytest.mark.parametrize("value", [None, 4, 99, "15", True, 2.0])
def test_unknown_file_type_says_nothing(value):
    assert catalog.file_type_text(value) is None


def test_a_file_and_an_ollama_model_say_their_quantization(tmp_path):
    path = _gguf(tmp_path / "hf" / "Qwen3-4B-Q4_K_M.gguf", **QWEN3)
    blob = _gguf(tmp_path / "blobs" / "sha256-1", **{**QWEN3, "general__file_type": 7})
    entries = catalog.local_entries([_file(path), _ollama_served(blob)], config.load_config())
    # Ollama says its quantization (`details.quantization_level`), before the header's.
    assert [e.quantization_text for e in entries] == ["Q4_K_M", "Q4_K_M"]
    assert [e.gguf_path for e in entries] == [str(path), str(blob)]
    assert entries[0].origin_text == "Fichier GGUF · Hugging Face"
    assert entries[1].origin_text == "Ollama · serveur local déjà lancé"


# ---------- the matrix ----------


def test_rule_1_an_ollama_blob_and_the_model_ollama_serves_from_it(tmp_path):
    blob = _gguf(tmp_path / "blobs" / "sha256-1", general__architecture="qwen3")
    blob_file = ModelCandidate(
        source="ollama", status="found", path=str(blob), name="qwen3:4b", size_bytes=10
    )
    [card] = _cards([blob_file, _ollama_served(blob, quantization=None)])
    assert card["source_values"] == [f"file:{blob}", "server:ollama/qwen3:4b"]
    assert card["origin_text"] == "2 sources · dossier d'Ollama, Ollama"
    assert card["id"] == f"card:file:{blob}"  # its first source's


def test_rule_1_two_paths_to_one_file(tmp_path):
    path = _gguf(tmp_path / "models" / "a.gguf", general__architecture="qwen3")
    other = f"{path.parent}{os.sep}.{os.sep}{path.name}"  # another spelling, the same file
    candidates = [_file(path, "models_dir"), _file(Path(other), "explicit")]
    candidates[1].path = other
    [card] = _cards(candidates)
    assert len(card["source_values"]) == 2
    assert card["name"] == "a"  # no `general.name`: the file's name without « .gguf »


def test_an_identical_copy(tmp_path):
    first = _gguf(tmp_path / "hf" / "Qwen3-4B.gguf", **QWEN3)
    copy = _gguf(tmp_path / "lmstudio" / "Qwen3-4B.gguf", **QWEN3)
    [card] = _cards([_file(first), _file(copy, "lm_studio")])
    assert card["origin_text"] == "2 sources · Hugging Face, LM Studio"
    assert card["size_text"] == catalog.size_fr(None, first.stat().st_size)  # one size


def test_a_copy_needs_the_same_variant(tmp_path):
    """Same bytes, architecture, base name and size, another `general.finetune`: two cards."""
    meta = {k: v for k, v in QWEN3.items() if k != "general__version"}
    first = _gguf(tmp_path / "hf" / "Qwen3-4B.gguf", **meta)  # « Instruct »
    other = _gguf(
        tmp_path / "lmstudio" / "Qwen3-4B.gguf", **{**meta, "general__finetune": "Thinking"}
    )
    assert first.stat().st_size == other.stat().st_size
    assert len(_cards([_file(first), _file(other, "lm_studio")])) == 2


def test_a_copy_needs_the_same_size(tmp_path):
    meta = {k: v for k, v in QWEN3.items() if k != "general__version"}
    first = _gguf(tmp_path / "hf" / "Qwen3-4B.gguf", **meta)
    other = _gguf(tmp_path / "lmstudio" / "Qwen3-4B.gguf", padding=8, **meta)
    assert len(_cards([_file(first), _file(other, "lm_studio")])) == 2


def test_one_header_but_another_file_is_another_card(tmp_path):
    """S19: rule 3 of lot 3 is gone. Base name, variant, version, size and quantization alike,
    other bytes: maybe a fine-tune that kept its base's header, and « Choisir » is one button."""
    path = _gguf(tmp_path / "hf" / "Qwen3-4B-Instruct-2507-Q4_K_M.gguf", **QWEN3)
    blob = _gguf(tmp_path / "blobs" / "sha256-2", padding=64, **QWEN3)
    file, served = _cards([_file(path), _ollama_served(blob, quantization="q4_k_m")])
    assert file["source_values"] == [f"file:{path}"]
    assert file["name"] == "Qwen3 4B Instruct 2507"  # `general.name`
    assert file["quantization_text"] == "Q4_K_M" and file["params_text"] == "4\u00a0B"
    assert (served["name"], served["source_values"]) == ("qwen3:4b", ["server:ollama/qwen3:4b"])


def test_different_quantizations_are_two_cards_each_saying_its_own(tmp_path):
    q4 = _gguf(tmp_path / "hf" / "Qwen3-4B-Q4_K_M.gguf", **QWEN3)
    q8 = _gguf(tmp_path / "hf" / "Qwen3-4B-Q8_0.gguf", **{**QWEN3, "general__file_type": 7})
    cards = _cards([_file(q4), _file(q8)])
    assert [c["name"] for c in cards] == [
        "Qwen3 4B Instruct 2507 · Q4_K_M",
        "Qwen3 4B Instruct 2507 · Q8_0",
    ]


def test_never_a_local_and_a_cloud_model(tmp_path):
    from test_reasoning import _preset

    path = _gguf(tmp_path / "hf" / "mistral-small-latest.gguf", general__architecture="llama")
    cloud = _preset("mistral").model_dump(exclude_none=True, exclude={"provider_id"})
    cfg = config.Config(values={"cloud": {"models": [cloud]}})
    groups = _groups([_file(path)], cfg)
    cards = [(g["hosting"], c["source_values"]) for g in groups for c in g["cards"]]
    assert cards == [("local", [f"file:{path}"]), ("network", [f"cloud:{cloud['id']}"])]


def test_a_cards_sources_join_the_group_of_its_first_source(tmp_path):
    """The page and the picker group alike: the second source, Gemma by what Ollama says of a
    file whose header has no architecture, goes to the first one's publisher, Qwen."""
    path = _gguf(tmp_path / "blobs" / "Qwen3-4B.gguf", general__size_label="4B")
    served = _ollama_served(path)
    served.publisher_hint = "gemma3"
    [group] = _groups([_file(path), served])
    assert group["publisher_id"] == "qwen" and group["logo"] == "qwen.png"
    assert [m["value"] for m in group["models"]] == [f"file:{path}", "server:ollama/qwen3:4b"]
    assert {m["publisher_id"] for m in group["models"]} == {"qwen"}
    assert {m["card_id"] for m in group["models"]} == {f"card:file:{path}"}


def test_the_payload_of_a_card(tmp_path):
    path = _gguf(tmp_path / "hf" / "Qwen3-4B.gguf", **QWEN3)
    [group] = _groups([_file(path), _ollama_served(path)])
    [card] = group["cards"]
    assert set(card) >= {"id", "name", "size_bytes_min", "size_text", "source_values"}
    assert card["size_bytes_min"] == path.stat().st_size
    # One size, without « ≈ » (a file is among the sources).
    assert card["size_text"] == catalog.size_fr(None, path.stat().st_size) == "1 Mo"
    served = next(m for m in group["models"] if m["kind"] == "server")
    assert served["bytes_text"].startswith("≈ ")  # a served model's size, its server's
    assert group["publisher_text"] == "Qwen (Alibaba)"


def test_the_card_sizes():
    def entry(kind: str, size: int) -> catalog.ModelEntry:
        return catalog.ModelEntry.model_construct(kind=kind, size_bytes=size)

    assert catalog._card_size([entry("file", int(2.5 * GIB))], "fr")[1] == "2,5 Go"
    assert catalog._card_size([entry("server", int(2.7 * GIB))], "fr")[1] == "≈ 2,7 Go"
    both = [entry("file", int(2.4 * GIB)), entry("server", int(2.5 * GIB))]
    assert catalog._card_size(both, "fr") == (int(2.4 * GIB), "2,4 à 2,5 Go")
    assert catalog._card_size(both, "en")[1] == "2.4 to 2.5 GB"
    assert catalog._card_size([], "fr") == (None, None)


# ---------- S19: one file, one card, whatever its header says ----------

# What Ollama's own conversions write: no base name, a name of the conversion.
SOURCE = {
    "general__architecture": "qwen35",
    "general__size_label": "4.2B",
    "general__name": "Source",
    "general__file_type": 15,
}


def _ollama_file(blob: Path, name: str = "qwen3:4b") -> ModelCandidate:
    return ModelCandidate(
        source="ollama",
        status="found",
        path=str(blob),
        name=name,
        size_bytes=blob.stat().st_size,
    )


def test_a_copy_without_base_name_joins_the_card_of_the_ollama_blob(tmp_path):
    path = _gguf(tmp_path / "models" / "qwen.gguf", **SOURCE)
    blob = _gguf(tmp_path / "blobs" / "sha256-1", **SOURCE)
    [card] = _cards([_file(path, "models_dir"), _ollama_file(blob), _ollama_served(blob)])
    assert card["source_values"] == [f"file:{path}", f"file:{blob}", "server:ollama/qwen3:4b"]


@pytest.mark.parametrize("said", ["Q1_0", "unknown"])
def test_a_copy_whose_quantization_only_ollama_says(tmp_path, said):
    meta = {k: v for k, v in QWEN3.items() if k not in ("general__version", "general__file_type")}
    path = _gguf(tmp_path / "models" / "qwen.gguf", **meta)
    blob = _gguf(tmp_path / "blobs" / "sha256-1", **meta)
    [card] = _cards([_file(path), _ollama_served(blob, quantization=said)])
    assert len(card["source_values"]) == 2


def test_ollamas_unknown_quantization_gives_way_to_the_headers(tmp_path):
    blob = _gguf(tmp_path / "blobs" / "sha256-1", **QWEN3)
    [card] = _cards([_ollama_served(blob, quantization="unknown")])
    assert card["quantization_text"] == "Q4_K_M"


LARGE = 9 * 1024 * 1024  # over `_DIGEST_INLINE_BYTES`: hashed by `warm_headers` only


def _large(path: Path, changed_at: int | None = None) -> Path:
    """SOURCE's header, then the same LARGE weights, but one block of 4 KiB if `changed_at`."""
    _gguf(path, **SOURCE)
    weights = bytearray(bytes(range(256)) * (LARGE // 256))
    if changed_at is not None:
        weights[changed_at : changed_at + 4096] = b"\x07" * 4096
    with open(path, "ab") as f:
        f.write(weights)
    return path


def test_a_hard_link_is_the_same_file(tmp_path):
    path = _large(tmp_path / "models" / "qwen.gguf")  # not hashed: only the link can tell
    link = tmp_path / "blobs" / "sha256-1"
    link.parent.mkdir()
    try:
        os.link(path, link)
    except OSError:
        pytest.skip("pas de lien physique sur ce système de fichiers")
    [card] = _cards([_file(path), _ollama_served(link)])
    assert len(card["source_values"]) == 2


@pytest.mark.parametrize("meta", [SOURCE, QWEN3], ids=["bare header", "full header"])
def test_two_files_of_one_size_and_header_but_other_weights_stay_apart(tmp_path, meta):
    """A fine-tune published with its base's header: the bytes say it is another model."""
    path = _gguf(tmp_path / "models" / "qwen.gguf", **meta)
    blob = _gguf(tmp_path / "blobs" / "sha256-1", **meta)
    for file, weights in ((path, b"a"), (blob, b"b")):
        with open(file, "ab") as f:
            f.write(weights * 500_000)
    assert path.stat().st_size == blob.stat().st_size
    assert len(_cards([_file(path), _ollama_served(blob)])) == 2


def test_one_block_of_4_kib_is_enough_to_stay_apart(tmp_path):
    """Between two windows of the sample: only the whole file tells them apart."""
    path = _large(tmp_path / "models" / "qwen.gguf")
    other = _large(tmp_path / "lmstudio" / "qwen.gguf", changed_at=1_000_000)
    files = [_file(path), _file(other, "lm_studio")]
    samples = {catalog._read_sample(str(f), f.stat().st_size, 0) for f in (path, other)}
    assert len(samples) == 1  # the case is the one meant
    assert len(_cards(files)) == 2
    catalog.warm_headers(files).join(timeout=30)
    assert len(_cards(files)) == 2


def test_a_large_copy_joins_its_card_once_read_whole(tmp_path):
    path = _large(tmp_path / "models" / "qwen.gguf")
    copy = _large(tmp_path / "lmstudio" / "qwen.gguf")
    files = [_file(path), _file(copy, "lm_studio")]
    assert len(_cards(files)) == 2  # in doubt, two cards: the page does not wait for the read
    catalog.warm_headers(files).join(timeout=30)
    assert len(_cards(files)) == 1
    # Written again since: what was read no longer holds.
    _large(copy, changed_at=1_000_000)
    os.utime(copy, ns=(1, 1))
    assert len(_cards(files)) == 2


def test_a_large_ollama_blob_is_known_by_its_name(tmp_path):
    path = _large(tmp_path / "models" / "qwen.gguf")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    blob = _large(tmp_path / "blobs" / f"sha256-{digest}")
    candidates = [_file(path), _ollama_served(blob)]
    catalog.warm_headers(candidates).join(timeout=30)
    assert len(_cards(candidates)) == 1


@pytest.mark.skipif(sys.platform != "win32", reason="Windows seul refuse (WinError 32)")
def test_a_file_being_hashed_can_be_renamed_and_deleted(tmp_path, monkeypatch):
    """The user, LM Studio or Ollama, while gigabytes are read."""
    path = _gguf(tmp_path / "models" / "qwen.gguf", **SOURCE)
    moved = path.with_suffix(".old")
    real = hashlib.file_digest

    def meanwhile(f, name):  # noqa: ANN001, ANN202
        os.rename(path, moved)
        os.remove(moved)
        return real(f, name)

    monkeypatch.setattr(hashlib, "file_digest", meanwhile)
    stat = path.stat()
    assert catalog._hash_file(str(path), stat.st_size, stat.st_mtime_ns) is None
    assert not path.exists() and not moved.exists()


def test_a_file_gone_since_the_search_keeps_its_card(tmp_path):
    path = _gguf(tmp_path / "models" / "qwen.gguf", **SOURCE)
    gone = _gguf(tmp_path / "lmstudio" / "qwen.gguf", **SOURCE)
    files = [_file(path), _file(gone, "lm_studio")]
    gone.unlink()
    catalog.warm_headers(files).join(timeout=30)
    assert len(_cards(files)) == 2


# ---------- S19: the card's name ----------


def test_two_conversions_of_one_model_are_told_apart(tmp_path):
    """One name, one quantization, other bytes: where they were found, else their file, else a
    number tells them apart."""
    hub = _gguf(tmp_path / "hf" / "a.gguf", **QWEN3)
    studio = _gguf(tmp_path / "lm" / "a.gguf", padding=8, **QWEN3)
    names = [c["name"] for c in _cards([_file(hub), _file(studio, "lm_studio")])]
    name = "Qwen3 4B Instruct 2507 · Q4_K_M"
    assert sorted(names) == [f"{name} · Hugging Face", f"{name} · LM Studio"]
    other = _gguf(tmp_path / "hf" / "b.gguf", padding=16, **QWEN3)
    assert sorted(c["name"] for c in _cards([_file(hub), _file(other)])) == [
        f"{name} · a",
        f"{name} · b",
    ]
    same = _gguf(tmp_path / "hf2" / "a.gguf", padding=24, **QWEN3)
    assert sorted(c["name"] for c in _cards([_file(hub), _file(same)])) == [name, f"{name} (2)"]


@pytest.mark.parametrize(
    "internal",
    ["Source", "2B_dequant_qat_it_hf", "Ab00687315Bc1298E9D54E9C4B611Dde9867Ccc2", "Qwen3 4B"],
)
def test_an_ollama_model_bears_the_name_ollama_gives_it(tmp_path, internal):
    blob = _gguf(tmp_path / "blobs" / "sha256-1", **{**SOURCE, "general__name": internal})
    for candidates in ([_ollama_served(blob)], [_ollama_file(blob), _ollama_served(blob)]):
        [card] = _cards(candidates)
        assert card["name"] == "qwen3:4b"


def test_two_ollama_models_named_source_keep_their_own_names(tmp_path):
    a = _gguf(tmp_path / "blobs" / "sha256-1", **SOURCE)
    b = _gguf(tmp_path / "blobs" / "sha256-2", **{**SOURCE, "general__file_type": 7})
    names = [c["name"] for c in _cards([_ollama_file(a, "qwen:4b"), _ollama_file(b, "qwen:0.8b")])]
    assert sorted(names) == ["qwen:0.8b", "qwen:4b"]


@pytest.mark.parametrize(
    "internal", ["Source", "2B_dequant_qat_it_hf", "Ab00687315Bc1298E9D54E9C4B611Dde9867Ccc2"]
)
def test_a_file_never_shows_an_internal_name(tmp_path, internal):
    meta = {**SOURCE, "general__name": internal}
    path = _gguf(tmp_path / "models" / "Qwen3.5-4B-Q4_K_M.gguf", **meta)
    [card] = _cards([_file(path)])
    assert card["name"] == "Qwen3.5-4B-Q4_K_M"
    [card] = _cards([_file(path), _ollama_served(path)])  # Ollama knows it: its name
    assert card["name"] == "qwen3:4b"


def test_a_blob_given_by_its_path_is_not_named_by_its_digest(tmp_path):
    blob = _gguf(tmp_path / "blobs" / f"sha256-{'ab' * 32}", **SOURCE)
    [card] = _cards([_file(blob, "explicit")])
    assert card["name"] == "qwen35 4.2B"
    bare = _gguf(tmp_path / "blobs" / f"sha256-{'cd' * 32}", general__name="Source")
    [card] = _cards([_file(bare, "explicit")])  # nothing names it: where it was found
    assert card["name"] == "Fichier GGUF · chemin indiqué"


@pytest.mark.parametrize("name", ["Granite 4.0 350m", "Qwen3_4B", "Llama 3.2 3B Instruct", "tev1"])
def test_a_readable_header_name_is_kept(tmp_path, name):
    path = _gguf(tmp_path / "models" / "f.gguf", **{**SOURCE, "general__name": name})
    assert _cards([_file(path)])[0]["name"] == name


# ---------- S19: who runs the file ----------


def test_the_default_program_is_harnesslab_when_it_reads_the_file(tmp_path):
    blob = _gguf(tmp_path / "blobs" / "sha256-1", **SOURCE)
    [card] = _cards([_ollama_served(blob), _ollama_file(blob)])
    assert card["default_value"] == f"file:{blob}"
    assert card["default_reason_text"] == "Conseillé : HarnessLab sait lire ce fichier."


def test_the_default_program_is_ollama_when_harnesslab_cannot_read_the_file(tmp_path):
    blob = _gguf(tmp_path / "blobs" / "sha256-1", **SOURCE)
    file = _ollama_file(blob)
    file.status, file.reason = "incompatible", "Architecture trop récente."
    [card] = _cards([file, _ollama_served(blob)])
    assert card["default_value"] == "server:ollama/qwen3:4b"
    assert card["default_reason_text"] == (
        "Conseillé : Ollama, car HarnessLab ne peut pas exécuter ce fichier. "
        "Architecture trop récente."
    )


def test_a_card_nothing_can_run_has_no_default(tmp_path):
    blob = _gguf(tmp_path / "blobs" / "sha256-1", **SOURCE)
    file, served = _ollama_file(blob), _ollama_served(blob)
    file.status = served.status = "incompatible"
    [card] = _cards([file, served])
    assert (card["default_value"], card["default_reason_text"]) == (None, None)


def test_a_lone_source_is_the_default_without_a_reason(tmp_path):
    path = _gguf(tmp_path / "models" / "qwen.gguf", **SOURCE)
    [card] = _cards([_file(path)])
    assert (card["default_value"], card["default_reason_text"]) == (f"file:{path}", None)


@pytest.mark.parametrize("lang", ["en", "de"])
def test_the_program_reasons_exist_in_the_other_languages(lang):
    for key in ("harnesslab", "served"):
        text = catalog.msg(f"models.catalog.run.{key}", lang, provider="Ollama", reason="x.")
        assert text != catalog.msg(
            f"models.catalog.run.{key}", "fr", provider="Ollama", reason="x."
        )


# ---------- the logos (static/logos, publishers.yaml) ----------


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path.name
    return struct.unpack(">II", data[16:24])


@pytest.mark.parametrize("lang", ["fr", "en", "de"])
def test_every_logo_of_the_publishers_is_shipped(lang):
    path = config.content_dir() / (
        "models/publishers.yaml" if lang == "fr" else f"i18n/{lang}/models/publishers.yaml"
    )
    publishers = yaml.safe_load(path.read_text(encoding="utf-8"))["publishers"]
    logos = {p["id"]: p.get("logo") for p in publishers}
    assert {i for i, logo in logos.items() if not logo} == set()  # every publisher has one
    assert logos["lfm"] == "liquid.png" and logos["minicpm"] == "openbmb.png"  # 2026-12-18
    assert logos["granite"] == "ibm.png" and logos["llama"] == "meta.png"  # Anaël, 2026-10-04
    for logo in filter(None, logos.values()):
        assert (LOGOS / logo).is_file(), logo


def test_every_shipped_logo_is_referenced_small_and_traced():
    shipped = sorted(p.name for p in LOGOS.glob("*.png"))
    publishers = yaml.safe_load(catalog.publishers_path().read_text(encoding="utf-8"))
    # E1: the cloud providers' cards have theirs too (Groq, OpenRouter).
    from harness_lab.session.diagnostic import PROVIDER_LOGOS

    referenced = {p["logo"] for p in publishers["publishers"] if p.get("logo")}
    assert shipped == sorted(referenced | set(PROVIDER_LOGOS.values()))
    assert {"groq.png", "openrouter.png"} <= set(shipped)
    sources = (LOGOS / "SOURCES.md").read_text(encoding="utf-8")
    assert "formation interne, à vérifier avant usage client" in sources
    for name in shipped:
        assert 120 <= max(_png_size(LOGOS / name)) <= 128, name  # 126 for a square one
        assert f"`{name}`" in sources, name
    # Served from the page's own folder, never from the network.
    page = (STATIC / "diagnostic.html").read_text(encoding="utf-8")
    assert "`/static/logos/${group.logo}`" in page
    assert not re.search(r"https?://(?!127\.0\.0\.1)", page.split("<script", 1)[1])


def test_a_logo_outside_the_folder_makes_the_file_invalid(tmp_path, monkeypatch):
    text = catalog.publishers_path().read_text(encoding="utf-8")
    broken = tmp_path / "publishers.yaml"
    broken.write_text(text.replace("logo: qwen.png", "logo: ../app.js"), encoding="utf-8")
    monkeypatch.setattr(catalog, "publishers_path", lambda lang="fr": broken)
    content, error = catalog.load_publishers()
    assert content.publishers == [] and "logo" in error


def test_logos_reach_the_entries_and_the_groups(tmp_path):
    path = _gguf(tmp_path / "hf" / "a.gguf", **QWEN3)
    other = _gguf(tmp_path / "hf" / "b.gguf", general__architecture="lfm2", general__name="LFM2")
    groups = {g["publisher_id"]: g for g in _groups([_file(path), _file(other)])}
    assert groups["qwen"]["logo"] == "qwen.png"
    assert groups["qwen"]["models"][0]["logo"] == "qwen.png"
    assert groups["lfm"]["logo"] == "liquid.png"
