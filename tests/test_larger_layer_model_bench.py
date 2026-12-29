"""S24: the bench of the larger models (`tools/bench/larger_layer_model_bench.py`), without any
downloaded model: its rules, its files, and its whole measure on S11's small shipped model."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import re
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "tools" / "bench" / "results" / "2026-12-29-s24-modeles"


@pytest.fixture(scope="module")
def bench():
    path = ROOT / "tools" / "bench" / "larger_layer_model_bench.py"
    spec = importlib.util.spec_from_file_location("larger_layer_model_bench", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["larger_layer_model_bench"] = module
    spec.loader.exec_module(module)
    return module


def _recorded(name: str) -> dict:
    return json.loads((RESULTS / f"{name}.json").read_text("utf-8"))


@pytest.mark.parametrize(
    ("top", "continuation", "right"),
    [
        (" Madrid", " Madrid.", True),
        (" Mad", " Madrid, une ville", True),
        (" Mad", " Mademoiselle", False),
        (" **", " **Madrid**", False),
        (" ", " Madrid", False),
        (" Madrid", " Madridejos", False),
    ],
)
def test_names_capital(bench, top, continuation, right):
    assert bench.names_capital(top, continuation, "Madrid") is right


def test_the_rules_accept_their_own_bounds_and_name_what_is_missed(bench):
    kept = _recorded("granite-4.0-1b")
    kept["rate"]["best"], kept["reading"]["max_gap"] = 8.0, 0.01
    assert bench.failures(kept) == []

    bad = copy.deepcopy(kept)
    bad["license"] = "llama3.2"
    bad["rate"]["best"], bad["reading"]["max_gap"] = 7.9, 0.0111
    bad["reading"]["layers_read"] = 6
    bad["reading"]["phrases"][1]["right"] = False
    assert bench.failures(bad) == [
        "licence llama3.2",
        "6 couches lues sur 40",
        "dernière lecture à 1.1 points de la sortie",
        "capitale manquée : Rome",
        "7.9 tokens/s",
    ]


def test_the_recorded_fates(bench):
    assert bench.failures(_recorded("granite-4.0-350m-q8_0")) == []
    assert bench.failures(_recorded("granite-4.0-1b")) == []
    assert bench.failures(_recorded("granite-4.2-3b")) == []
    assert bench.failures(_recorded("ministral-3-3b")) == [
        "aucune lecture (chargement refusé, vocabulary: invalid gguf type for "
        "tokenizer.ggml.scores)"
    ]
    # Every rule is met by the corrected copy, which is still no admission.
    assert bench.failures(_recorded("ministral-3-3b-diagnostic")) == [
        "diagnostic seulement (copie locale, type de tokenizer.ggml.scores corrigé)"
    ]


def test_the_records_are_those_of_the_pinned_files(bench):
    for candidate in bench.CANDIDATES:
        record = _recorded(candidate.id)
        assert (record["url"], record["size"], record["sha256"]) == (
            candidate.url,
            candidate.size,
            candidate.sha256,
        )


def test_granite_1b_is_the_installer_s(bench):
    candidate = next(c for c in bench.CANDIDATES if c.id == "granite-4.0-1b")
    installer = (ROOT / "install.ps1").read_text("utf-8-sig")
    row = re.search(r"@\{ Id = 'granite-4\.0-1b'.*?\}", installer, re.S)[0]
    assert f"Bytes = {candidate.size}" in row
    assert f"'{candidate.sha256}'" in row
    assert f"'{candidate.url}'" in row


def test_best_keeps_the_load_of_the_pass_it_keeps(bench):
    rows = [{"s": 2.0, "others_cpu": 0.5}, {"s": 1.0, "others_cpu": 0.1}]
    assert bench.best(rows, "s") == {
        "best": 1.0,
        "others_cpu_at_best": 0.1,
        "median": 1.5,
        "passes": rows,
    }
    assert bench.best(rows, "s", highest=True)["best"] == 2.0


def test_problem(bench, tmp_path):
    path = tmp_path / "x.gguf"
    digest = hashlib.sha256(b"abc").hexdigest()
    assert bench.problem(path, 3, digest) == f"fichier absent : {path}"
    path.write_bytes(b"abc")
    assert bench.problem(path, 3, digest) is None
    assert bench.problem(path, 4, digest) == f"taille inattendue : {path} (3, attendu 4)"
    assert bench.problem(path, 3, "0" * 64) == f"sha256 inattendu : {path}"


def _scores(kind: int, values: tuple[int, ...]) -> bytes:
    key = b"tokenizer.ggml.scores"
    head = b"GGUF" + struct.pack("<Q", len(key)) + key
    return head + struct.pack(f"<IIQ{len(values)}i", 9, kind, len(values), *values) + b"weights"


def test_float_scores_changes_one_type_and_nothing_else(bench, tmp_path):
    source, target = tmp_path / "a.gguf", tmp_path / "b.gguf"
    source.write_bytes(_scores(5, (0, 0, 0)))
    bench.float_scores(source, target)
    assert target.read_bytes() == _scores(6, (0, 0, 0))
    assert source.read_bytes() == _scores(5, (0, 0, 0))


@pytest.mark.parametrize("content", [_scores(6, (0, 0)), _scores(5, (0, 1))])
def test_float_scores_refuses_another_file(bench, tmp_path, content):
    source, target = tmp_path / "a.gguf", tmp_path / "b.gguf"
    source.write_bytes(content)
    with pytest.raises(ValueError, match="zeros in int32"):
        bench.float_scores(source, target)
    assert not target.exists()


def test_as_text_keeps_the_lists_on_one_line(bench):
    value = {"a": [1, 2], "b": [[" Paris", 0.5], [" [x],", 0.1]], "c": [{"d": 1}]}
    text = bench.as_text(value)
    assert json.loads(text) == value
    assert '"a": [1, 2]' in text


def test_the_whole_measure_on_the_shipped_model(bench):
    """The real engine and S11's reader; the small model knows no capital."""
    path = ROOT / "src" / "harness_lab" / "models" / "layer_probe.gguf"
    result = bench.measure(path, passes=2, rate_passes=1, floor=0)
    model, reading = result["model"], result["reading"]
    assert (model["architecture"], model["layers"], model["table_type"]) == ("granite", 3, "q8_0")
    assert (reading["layers_read"], reading["positions"]) == (3, 7)
    assert 0 <= reading["max_gap"] <= 0.01
    assert [p["tokens"] for p in reading["phrases"]] == [40, 39, 40]
    assert [len(p["leads"]) for p in reading["phrases"]] == [3, 3, 3]
    assert [len(reading["seconds"][n]["passes"]) for n in ("20", "64")] == [2, 2]
    assert result["rate"]["best"] > 0
    assert bench.failures(result | {"license": "apache-2.0"}) == [
        "capitale manquée : Paris, Rome, Madrid"
    ]


def test_a_file_llama_cpp_refuses_is_said(bench, tmp_path):
    path = tmp_path / "x.gguf"
    path.write_bytes(b"GGUF" + b"\0" * 64)
    assert bench.measure(path, floor=0)["error"].startswith("chargement refusé, ")
