from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness_lab import config
from harness_lab.models import discovery, probe


def test_reason_message_recognises_the_architecture_named_after_a_round_trip_as_a_plain_str():
    """Story LFM3: `reason` crosses the probe's child process and settings.json as plain
    French text (`str(...)`, as after JSON); `reason_message` must still find the
    parametric `incompatible_architecture` back and render it in the session's language."""
    reason = str(probe.incompatible_fr("lfm3"))  # a plain str, not a `Message`
    message = discovery.reason_message(reason)
    rendered = message.render("en")
    assert "lfm3" in rendered
    assert "cannot load this file of architecture" in rendered


def test_explicit_missing_path_is_incompatible(tmp_path):
    missing = tmp_path / "nope.gguf"
    candidates = discovery.discover(explicit_path=missing)
    explicit = [c for c in candidates if c.source == "explicit"]
    assert explicit and explicit[0].status == "incompatible"


def test_explicit_existing_path_is_found(tmp_path):
    model_file = tmp_path / "model.gguf"
    model_file.write_bytes(b"not a real gguf")
    candidates = discovery.discover(explicit_path=model_file)
    explicit = [c for c in candidates if c.source == "explicit"]
    assert explicit and explicit[0].status == "found"
    assert explicit[0].path == str(model_file)


def test_models_dir_candidate_is_found(monkeypatch, tmp_path):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    models_dir = config.models_dir()
    models_dir.mkdir(parents=True)
    (models_dir / "local.gguf").write_bytes(b"fake")

    candidates = discovery.discover()

    matches = [c for c in candidates if c.source == "models_dir"]
    assert len(matches) == 1
    assert matches[0].status == "found"


def test_the_larger_layer_models_only_the_installers_one_is_a_chat_model(monkeypatch, tmp_path):
    """S24: the 1B stays the installer's chat model; the 3B, under `llm_lab/`, never is one."""
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    models = config.load_config().llm_layer_models[0]
    for model in models:
        path = config.models_dir() / model.load_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fake")

    found = [Path(c.path).name for c in discovery.discover() if c.source == "models_dir"]

    assert [m.load_path for m in models] == [
        "granite-4.0-1b-Q4_K_M.gguf",
        "llm_lab/granite-4.2-3b-Q4_K_M.gguf",
    ]
    assert found == ["granite-4.0-1b-Q4_K_M.gguf"]


def test_file_candidates_carry_their_size(monkeypatch, tmp_path):
    """Story 25: the model table sorts by the file's bytes when no size label says it."""
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    config.models_dir().mkdir(parents=True)
    (config.models_dir() / "local.gguf").write_bytes(b"12345")

    [candidate] = [c for c in discovery.discover() if c.source == "models_dir"]

    assert candidate.size_bytes == 5
    dumped = candidate.model_dump()
    assert dumped["size_bytes"] == 5 and "server_template" not in dumped


def test_launch_skips_hf_cache_and_lm_studio(monkeypatch, tmp_path):
    """CAP-4: at launch (no `extended`), the Hugging Face cache and LM Studio's folders are
    never read, so a testing machine with many GGUF files elsewhere is not scanned."""
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    hf_cache = tmp_path / "hf-cache"
    hf_cache.mkdir()
    (hf_cache / "other.gguf").write_bytes(b"fake")
    lm_studio = tmp_path / "lmstudio"
    lm_studio.mkdir()
    (lm_studio / "other.gguf").write_bytes(b"fake")
    monkeypatch.setenv("HF_HUB_CACHE", str(hf_cache))
    monkeypatch.setattr(discovery, "_lm_studio_dirs", lambda: [lm_studio])
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path / "ollama-empty"))
    monkeypatch.setattr(discovery, "_server_candidates", lambda cfg: [])

    candidates = discovery.discover()

    assert not [c for c in candidates if c.source in ("hf_cache", "lm_studio")]


def test_extended_search_reads_hf_cache_and_lm_studio(monkeypatch, tmp_path):
    """CAP-4: `extended=True` (the « Ajouter d'autres modèles » button) reads them."""
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    hf_cache = tmp_path / "hf-cache"
    hf_cache.mkdir()
    (hf_cache / "other.gguf").write_bytes(b"fake")
    lm_studio = tmp_path / "lmstudio"
    lm_studio.mkdir()
    (lm_studio / "other.gguf").write_bytes(b"fake")
    monkeypatch.setenv("HF_HUB_CACHE", str(hf_cache))
    monkeypatch.setattr(discovery, "_lm_studio_dirs", lambda: [lm_studio])
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path / "ollama-empty"))
    monkeypatch.setattr(discovery, "_server_candidates", lambda cfg: [])

    candidates = discovery.discover(extended=True)

    assert {c.source for c in candidates if c.status == "found"} == {"hf_cache", "lm_studio"}


def test_no_candidates_when_nothing_present(monkeypatch, tmp_path):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hf-empty"))
    monkeypatch.setenv("OLLAMA_MODELS", str(tmp_path / "ollama-empty"))
    monkeypatch.setattr(discovery, "_lm_studio_dirs", lambda: [tmp_path / "lmstudio-empty"])
    monkeypatch.setattr(discovery, "_server_candidates", lambda cfg: [])

    assert discovery.discover() == []


def test_ollama_manifest_layers_classified(monkeypatch, tmp_path):
    ollama_root = tmp_path / "ollama"
    manifests_dir = ollama_root / "manifests" / "registry.ollama.ai" / "library" / "demo"
    manifests_dir.mkdir(parents=True)
    blobs_dir = ollama_root / "blobs"
    blobs_dir.mkdir(parents=True)

    model_digest = "sha256:aaaa"
    (blobs_dir / "sha256-aaaa").write_bytes(b"fake gguf bytes")

    manifest = {
        "layers": [
            {"mediaType": "application/vnd.ollama.image.model", "digest": model_digest},
            {"mediaType": "application/vnd.ollama.image.tensor", "digest": "sha256:bbbb"},
        ]
    }
    (manifests_dir / "latest").write_text(json.dumps(manifest), encoding="utf-8")

    monkeypatch.setenv("OLLAMA_MODELS", str(ollama_root))
    candidates = discovery._ollama_candidates()

    found = [c for c in candidates if c.status == "found"]
    incompatible = [c for c in candidates if c.status == "incompatible"]
    assert len(found) == 1
    assert found[0].path == str(blobs_dir / "sha256-aaaa")
    assert len(incompatible) == 1
    assert incompatible[0].reason


@pytest.mark.parametrize(
    ("relative", "expected"),
    [
        ("registry.ollama.ai/library/qwen3.5/9b", "qwen3.5:9b"),
        ("registry.ollama.ai/user/model/tag", "user/model:tag"),
        ("hf.co/org/repo/tag", "hf.co/org/repo:tag"),
    ],
)
def test_ollama_name_matches_ollama_list(relative, expected):
    manifests = Path("manifests")
    assert discovery._ollama_name(manifests / relative, manifests) == expected


# ---------- E1: Ollama's `manifests-v2` ----------


def _manifest(root: Path, folder: str, relative: str, digest: str, blob: bool) -> Path:
    path = root / folder / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    layer = {"mediaType": "application/vnd.ollama.image.model", "digest": f"sha256:{digest}"}
    path.write_text(json.dumps({"layers": [layer]}), encoding="utf-8")
    blob_path = root / "blobs" / f"sha256-{digest}"
    if blob:
        blob_path.parent.mkdir(parents=True, exist_ok=True)
        blob_path.write_bytes(b"GGUF")
    return blob_path


@pytest.mark.parametrize(
    ("relative", "expected"),
    [
        ("ollama.com/library/qwen35-temoin/latest", "qwen35-temoin:latest"),
        ("ollama.com/library/qwen4-ud/35b-a3b-iq1_s", "qwen4-ud:35b-a3b-iq1_s"),
        ("ollama.com/LiquidAI/lfm2.5-2.6b/latest", "LiquidAI/lfm2.5-2.6b:latest"),
        (
            "hf.co/unsloth/NVIDIA-Nemotron-3.5-Bolt-E4B-GGUF/UD-Q4_K_XL",
            "hf.co/unsloth/NVIDIA-Nemotron-3.5-Bolt-E4B-GGUF:UD-Q4_K_XL",
        ),
    ],
)
def test_ollama_name_of_manifests_v2(relative, expected):
    manifests = Path("manifests-v2")
    assert discovery._ollama_name(manifests / relative, manifests) == expected


def test_both_manifest_folders_are_read(monkeypatch, tmp_path):
    root = tmp_path / "ollama"
    monkeypatch.setenv("OLLAMA_MODELS", str(root))
    new = _manifest(root, "manifests-v2", "ollama.com/library/x/latest", "aa", blob=True)
    hf = _manifest(root, "manifests-v2", "hf.co/u/r/Q4_K_M", "bb", blob=True)
    old = _manifest(root, "manifests", "registry.ollama.ai/library/y/1b", "cc", blob=True)

    found = {c.name: (c.status, c.path) for c in discovery._ollama_candidates()}

    assert found == {
        "x:latest": ("found", str(new)),
        "hf.co/u/r:Q4_K_M": ("found", str(hf)),
        "y:1b": ("found", str(old)),
    }


@pytest.mark.parametrize("readable", ["manifests-v2", "manifests"])
def test_a_name_in_both_folders_keeps_the_readable_blob(monkeypatch, tmp_path, readable):
    root = tmp_path / "ollama"
    monkeypatch.setenv("OLLAMA_MODELS", str(root))
    paths = {
        "manifests-v2": _manifest(
            root,
            "manifests-v2",
            "ollama.com/library/x/latest",
            "new",
            blob=readable == "manifests-v2",
        ),
        "manifests": _manifest(
            root,
            "manifests",
            "registry.ollama.ai/library/x/latest",
            "old",
            blob=readable == "manifests",
        ),
    }

    candidates = [c for c in discovery._ollama_candidates() if c.name == "x:latest"]

    assert [(c.status, c.path) for c in candidates] == [("found", str(paths[readable]))]


def test_a_name_in_both_folders_with_both_blobs_keeps_manifests_v2(monkeypatch, tmp_path):
    root = tmp_path / "ollama"
    monkeypatch.setenv("OLLAMA_MODELS", str(root))
    new = _manifest(root, "manifests-v2", "ollama.com/library/x/latest", "new", blob=True)
    _manifest(root, "manifests", "registry.ollama.ai/library/x/latest", "old", blob=True)

    assert [c.path for c in discovery._ollama_candidates()] == [str(new)]


def test_blob_missing_says_both_folders(monkeypatch, tmp_path):
    root = tmp_path / "ollama"
    monkeypatch.setenv("OLLAMA_MODELS", str(root))

    text = str(discovery._blob_missing())

    assert f"{root / 'manifests-v2'}, {root / 'manifests'}" in text
    assert f"ses fichiers dans {root / 'blobs'}" in text
    assert "OLLAMA_MODELS" in text


def test_one_name_under_two_hosts_of_one_folder_is_one_model(monkeypatch, tmp_path):
    """E1 (revue): `ollama.com/library/x` and `registry.ollama.ai/library/x` are both `x`."""
    root = tmp_path / "ollama"
    monkeypatch.setenv("OLLAMA_MODELS", str(root))
    kept = _manifest(root, "manifests-v2", "ollama.com/library/x/latest", "aa", blob=True)
    _manifest(root, "manifests-v2", "registry.ollama.ai/library/x/latest", "bb", blob=True)

    candidates = [c for c in discovery._ollama_candidates() if c.name == "x:latest"]

    assert [(c.status, c.path) for c in candidates] == [("found", str(kept))]


@pytest.mark.parametrize("digest", ["sha256:../../secret", "../outside", "..", ""])
def test_a_digest_never_leaves_the_blobs_folder(monkeypatch, tmp_path, digest):
    """E1 (revue): a manifest's digest names a file of `blobs/`, nothing above it."""
    root = tmp_path / "ollama"
    monkeypatch.setenv("OLLAMA_MODELS", str(root))
    (root / "blobs").mkdir(parents=True)
    (tmp_path / "secret").write_bytes(b"GGUF")
    (root / "outside").write_bytes(b"GGUF")
    path = root / "manifests-v2" / "ollama.com" / "library" / "x" / "latest"
    path.parent.mkdir(parents=True)
    layer = {"mediaType": "application/vnd.ollama.image.model", "digest": digest}
    path.write_text(json.dumps({"layers": [layer, "not a layer"]}), encoding="utf-8")

    assert [c for c in discovery._ollama_candidates() if c.status == "found"] == []
