"""S11: the reading of the layers on the real llama.cpp, with the small model shipped for the
check (`layer_probe.gguf`: three layers, a strong output). Only llama-cpp-python and ggml have
doubles, to stand for an interface that changed."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from harness_lab.models import layer_probe, layer_reader
from harness_lab.models.engine import CancelToken, LlamaCppEngine
from harness_lab.models.layer_reader import LayerReadError, Weights, load_library, read_layers

llama_cpp = pytest.importorskip("llama_cpp")

ROOT = Path(__file__).resolve().parent.parent
TINY = ROOT / "tests" / "fixtures" / "tiny-llama.gguf"  # one layer, weights in f16
sys.path.insert(0, str(ROOT / "scripts"))
import record_llm_transformation as rec  # noqa: E402

LIB = load_library(llama_cpp)
MISSING = object()


class Double:
    """The real library, some of its names replaced or gone."""

    def __init__(self, real, **names) -> None:  # noqa: ANN001, ANN003
        self._real, self._names = real, names

    def __getattr__(self, name: str):  # noqa: ANN204
        value = self._names.get(name, self)
        if value is MISSING:
            raise AttributeError(name)
        return getattr(self._real, name) if value is self else value


@pytest.fixture(scope="module")
def llm():
    model = llama_cpp.Llama(str(layer_probe.MODEL), n_ctx=256, verbose=False)
    yield model
    model.close()


@pytest.fixture
def weights() -> Weights:
    return Weights(layer_probe.MODEL, LIB)


def ids_of(llm, count: int) -> list[int]:  # noqa: ANN001
    ids = llm.tokenize(b"Harness" * 10, add_bos=False)[:count]
    assert len(ids) == count
    return ids


def read(llm, weights, count=7, cancel=None, api=llama_cpp, lib=LIB):  # noqa: ANN001, ANN201
    return read_layers(llm, weights, ids_of(llm, count), cancel or CancelToken(), api=api, lib=lib)


# ---------- the reading ----------


@pytest.mark.parametrize(
    ("options", "mode"),
    [
        ({}, llama_cpp.LLAMA_LOAD_MODE_MMAP),
        ({"use_mmap": False}, llama_cpp.LLAMA_LOAD_MODE_NONE),
    ],
)
def test_the_engine_maps_its_file_unless_told_otherwise(options, mode):
    """S24: the larger models are read without mapping; every other engine is unchanged."""
    engine = LlamaCppEngine(str(layer_probe.MODEL), n_ctx=128, **options)
    try:
        assert engine._llm.model_params.load_mode == mode
    finally:
        engine._llm.close()


def test_the_shipped_model_has_a_strong_output_and_every_layer_is_read(llm, weights):
    assert (weights.layers, weights.heads, weights.width, weights.vocabulary) == (3, 4, 32, 259)
    assert weights.logit_scale == pytest.approx(0.4)
    assert weights.embedding_scale == 3.0
    reading = read(llm, weights)
    assert reading.output[0][1] > 0.5  # else the check at one point would prove nothing
    assert reading.gap <= 0.01
    assert len(reading.frames) == len(reading.numbers) == 7
    assert [len(row) for row in reading.attention] == [7, 7, 7]
    assert all(sum(row) == pytest.approx(1, abs=1e-4) for row in reading.attention)
    last = reading.frames[-1]
    assert last.top[0][0] == reading.output[0][0]
    assert last.groups == pytest.approx([p for _, p in reading.output], abs=0.01)
    assert [p for _, p in reading.output] == sorted((p for _, p in reading.output), reverse=True)


def _matrix(weights: Weights, name: str) -> np.ndarray:
    handle = LIB.gguf_init_from_file(
        str(weights.path).encode(), layer_reader._InitParams(True, None)
    )
    index = LIB.gguf_find_tensor(handle, name.encode())
    offset = LIB.gguf_get_data_offset(handle) + LIB.gguf_get_tensor_offset(handle, index)
    size = LIB.gguf_get_tensor_size(handle, index)
    LIB.gguf_free(handle)
    # Q8_0: blocks of a half-precision scale and 32 signed bytes.
    block = np.dtype([("scale", "<f2"), ("values", "i1", 32)])
    data = np.frombuffer(weights.path.read_bytes()[offset : offset + size], block)
    return data["scale"].astype(np.float32)[:, None] * data["values"]


def test_each_sheet_after_the_look_gives_the_next_one_by_the_file_s_own_computation(llm, weights):
    """The check at one point only sees the last sheet. Here the « calculer » of each layer is
    done again from the file, without llama.cpp: a sheet of another layer, of another token or of
    the other move would not give the one read after."""
    tap, _ = layer_reader._decode(llm, weights, ids_of(llm, 7), CancelToken(), llama_cpp, LIB)
    for n in range(3):
        before, after = tap.sheets[f"ffn_inp-{n}"], tap.sheets[f"l_out-{n}"]
        x = before / np.sqrt((before**2).mean() + 1e-5)
        gate, up, down = (
            _matrix(weights, f"blk.{n}.ffn_{name}.weight").reshape(shape)
            for name, shape in (("gate", (64, 32)), ("up", (64, 32)), ("down", (32, 64)))
        )
        opened = gate @ x
        added = 0.6 * (down @ (opened / (1 + np.exp(-opened)) * (up @ x)))  # 0.6: residual scale
        assert np.abs(added).max() > 1  # else an unchanged sheet would pass
        error = np.abs(before + added - after).max() / np.abs(after - before).max()
        assert error < 0.05  # llama.cpp rounds what it multiplies to 8 bits


@pytest.mark.parametrize("count", [1, 2, 64])
def test_from_one_to_sixty_four_tokens(llm, weights, count):
    reading = read(llm, weights, count)
    assert [len(row) for row in reading.attention] == [count] * 3
    assert reading.gap <= 0.01


@pytest.mark.parametrize("count", [0, 65])
def test_outside_the_bounds_nothing_is_computed(llm, weights, count):
    with pytest.raises(ValueError, match="1 to 64 tokens"):
        read(llm, weights, count, api=Double(llama_cpp, llama_init_from_model=MISSING))


@pytest.mark.parametrize("rows", [1, 100, 258, 259, 4096])
def test_the_size_of_the_blocks_changes_nothing(llm, weights, monkeypatch, rows):
    whole = read(llm, weights)
    monkeypatch.setattr(layer_reader, "ROWS", rows)
    got = read(llm, weights)
    assert [f.top[0][0] for f in got.frames] == [f.top[0][0] for f in whole.frames]
    for a, b in zip(got.frames, whole.frames, strict=True):
        assert a.groups == pytest.approx(b.groups, abs=1e-4)


def test_a_folder_with_accents(llm, tmp_path):
    folder = tmp_path / "modèles été 日本"
    folder.mkdir()
    path = shutil.copy(layer_probe.MODEL, folder / "témoin.gguf")
    assert read(llm, Weights(Path(path), LIB)).gap <= 0.01


def test_the_witness_s_context_is_left_as_it_was(llm, weights):
    ids = ids_of(llm, 9)
    llm.reset()
    llm.eval(ids)
    before = llm.n_tokens
    logits = np.ctypeslib.as_array(llama_cpp.llama_get_logits_ith(llm.ctx, -1), (259,)).copy()
    read(llm, weights, 5)
    assert llm.n_tokens == before
    after = np.ctypeslib.as_array(llama_cpp.llama_get_logits_ith(llm.ctx, -1), (259,))
    assert (after == logits).all()


# ---------- stops and failures: the context is always freed ----------


class CountedStop(CancelToken):
    """Pressed after `after` looks at it."""

    def __init__(self, after: int) -> None:
        super().__init__()
        self.after = after

    @property
    def cancelled(self) -> bool:
        self.after -= 1
        return self.after < 0


def counted() -> tuple[Double, list[str]]:
    log: list[str] = []

    def opened(*args):  # noqa: ANN002, ANN202
        log.append("open")
        return llama_cpp.llama_init_from_model(*args)

    def freed(context) -> None:  # noqa: ANN001
        log.append("free")
        llama_cpp.llama_free(context)

    return Double(llama_cpp, llama_init_from_model=opened, llama_free=freed), log


@pytest.mark.parametrize("after", [0, 5])
def test_a_stop_during_the_computation_then_a_new_reading(llm, weights, after):
    api, log = counted()
    assert read(llm, weights, cancel=CountedStop(after), api=api) is None
    assert log == ["open", "free"]
    assert read(llm, weights).gap <= 0.01


def test_a_stop_between_two_blocks_of_the_table(llm, weights, monkeypatch):
    monkeypatch.setattr(layer_reader, "ROWS", 1)
    looks = CountedStop(10**9)
    assert read(llm, weights, cancel=looks) is not None
    used = 10**9 - looks.after
    assert used > 259  # looked at for each block, and by the callback
    assert read(llm, weights, cancel=CountedStop(used - 100)) is None


def test_an_exception_in_the_callback_is_raised_and_the_context_freed(llm, weights):
    def broken(_tensor):  # noqa: ANN001, ANN202
        raise OSError("lecture du tenseur")

    api, log = counted()
    with pytest.raises(OSError, match="lecture du tenseur"):
        read(llm, weights, api=api, lib=Double(LIB, ggml_nbytes=broken))
    assert log == ["open", "free"]
    assert read(llm, weights).gap <= 0.01


@pytest.mark.parametrize(
    ("former", "new", "missing"),
    [
        (b"kq_soft_max", b"attn_probs", "kq_soft_max-0"),
        (b"l_out", b"layer_out", "l_out-0"),
        (b"ffn_inp-2", b"ffn_in-2", "ffn_inp-2"),
    ],
)
def test_a_renamed_tensor_is_an_interface_that_changed(llm, weights, former, new, missing):
    lib = Double(LIB, ggml_get_name=lambda t: LIB.ggml_get_name(t).replace(former, new))
    with pytest.raises(LayerReadError) as caught:
        read(llm, weights, lib=lib)
    assert (caught.value.code, caught.value.detail) == ("interface", missing)


@pytest.mark.parametrize(
    "name",
    ["llama_init_from_model", "llama_context_default_params", "LLAMA_FLASH_ATTN_TYPE_DISABLED"],
)
def test_a_missing_symbol_is_named(llm, weights, name):
    with pytest.raises(LayerReadError) as caught:
        read(llm, weights, api=Double(llama_cpp, **{name: MISSING}))
    assert (caught.value.code, caught.value.detail) == ("interface", name)


@pytest.mark.parametrize("field", ["cb_eval", "flash_attn_type", "n_ubatch"])
def test_a_missing_field_is_named(llm, weights, field):
    params = Double(llama_cpp.llama_context_default_params(), **{field: MISSING})
    with pytest.raises(LayerReadError) as caught:
        read(llm, weights, api=Double(llama_cpp, llama_context_default_params=lambda: params))
    assert (caught.value.code, caught.value.detail) == ("interface", field)


def test_no_context_and_a_failed_decode_may_pass(llm, weights):
    with pytest.raises(LayerReadError) as caught:
        read(llm, weights, api=Double(llama_cpp, llama_init_from_model=lambda *_: None))
    assert caught.value.code == "context"
    with pytest.raises(LayerReadError) as caught:
        read(llm, weights, api=Double(llama_cpp, llama_decode=lambda *_: 1))
    assert (caught.value.code, caught.value.detail) == ("context", "llama_decode 1")


def test_a_code_zero_without_any_tensor_proves_nothing(llm, weights):
    with pytest.raises(LayerReadError) as caught:
        read(llm, weights, api=Double(llama_cpp, llama_decode=lambda *_: 0))
    assert (caught.value.code, caught.value.detail) == ("interface", "ffn_inp-0")


# ---------- the check at one point ----------


@pytest.mark.parametrize(("name", "value"), [("logit_scale", 1.0), ("norm", 1.0)])
def test_a_wrong_scale_fails_the_check(llm, weights, name, value):
    setattr(weights, name, value)
    with pytest.raises(LayerReadError) as caught:
        read(llm, weights)
    assert caught.value.code == "mismatch"


def test_the_layer_before_the_last_fails_the_check(llm, weights):
    weights.layers = 2
    with pytest.raises(LayerReadError) as caught:
        read(llm, weights)
    assert caught.value.code == "mismatch"


def test_the_table_of_another_file_fails_the_check(llm, weights, tmp_path):
    table = weights.output
    data = bytearray(layer_probe.MODEL.read_bytes())
    size = table.row_bytes * table.rows
    rows = data[table.offset : table.offset + size]
    data[table.offset : table.offset + size] = rows[table.row_bytes :] + rows[: table.row_bytes]
    other = tmp_path / "other.gguf"
    other.write_bytes(data)
    with pytest.raises(LayerReadError) as caught:
        read(llm, Weights(other, LIB))
    assert caught.value.code == "mismatch"


def test_the_first_scale_only_changes_the_start(llm, weights):
    """The sheet before any layer is not covered by the check at one point: the recorded
    sentences compare it (`test_the_real_witness_reads_the_recorded_sentences`)."""
    right = read(llm, weights)
    weights.embedding_scale = 1.0
    wrong = read(llm, weights)
    assert wrong.numbers[0] != right.numbers[0]
    assert wrong.numbers[1:] == right.numbers[1:]


# ---------- the library and the weights ----------


@pytest.mark.parametrize(
    "name",
    ["ggml-base.dll", "libggml-base.so", "libggml-base.dylib", "libggml-base.so.0"],
)
def test_ggml_base_on_each_system(tmp_path, name):
    with pytest.raises(LayerReadError) as caught:
        layer_reader.ggml_base(tmp_path)
    assert (caught.value.code, caught.value.detail) == ("interface", "ggml-base")
    (tmp_path / name).touch()
    (tmp_path / "libggml-cpu.so").touch()
    assert layer_reader.ggml_base(tmp_path) == tmp_path / name


def test_weights_whose_rounding_is_unknown_are_refused():
    with pytest.raises(LayerReadError) as caught:
        Weights(TINY, LIB)
    assert (caught.value.code, caught.value.detail) == ("weights", "f16")


@pytest.mark.parametrize(
    ("script", "engine"), [("BF16", "bf16"), ("Q8_0", "q8_0"), ("Q4_K", "q4_K"), ("Q6_K", "q6_K")]
)
def test_the_rounding_is_the_script_s(script, engine):
    values = np.random.default_rng(3).standard_normal(1024).astype(np.float32)
    values[:256] = 0  # an empty block
    expected = rec.as_engine_input(values, script)
    np.testing.assert_array_equal(layer_reader.as_engine_input(values, engine), expected)
    both = layer_reader.as_engine_input(np.stack([values, values * 2]), engine)
    np.testing.assert_array_equal(both[0], expected)
    assert (engine == "bf16") == bool((expected == values).all())


# ---------- the check in a child process ----------


def _child(*args: str, path: Path | None = None) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    if path is not None:
        env["PYTHONPATH"] = str(path)
    return subprocess.run(
        [sys.executable, "-m", "harness_lab.models.layer_probe", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        timeout=60,
    )


def test_the_child_reads_the_shipped_model_then_the_file():
    done = _child(str(layer_probe.MODEL))
    assert (done.returncode, json.loads(done.stdout)) == (0, {"ok": True}), done.stderr


def test_the_child_refuses_a_file_of_another_architecture():
    """S24: nothing was proved for it by the shipped model, `granite`."""
    done = _child(str(TINY))
    assert done.returncode == 1
    assert json.loads(done.stdout) == {"ok": False, "code": "architecture", "detail": "llama"}


def test_weights_this_reader_cannot_round_are_named():
    with pytest.raises(LayerReadError) as caught:
        layer_probe.read_file(TINY, lambda: Weights(TINY, LIB))
    assert (caught.value.code, caught.value.detail) == ("weights", "f16")


def test_a_file_ggml_refuses_to_open_is_unreadable(tmp_path):
    """S24: its header reads, but one table has a type ggml does not know."""
    data = bytearray(layer_probe.MODEL.read_bytes())
    name = b"token_embd.weight"
    kind = data.index(name) + len(name) + 4 + 2 * 8  # after the number of sizes, then two sizes
    assert data[kind : kind + 4] == (8).to_bytes(4, "little")  # q8_0
    data[kind : kind + 4] = (999).to_bytes(4, "little")
    path = tmp_path / "refused.gguf"
    path.write_bytes(data)
    assert layer_probe.probe(path) == {
        "ok": False, "code": "unreadable", "detail": "gguf_init_from_file",
    }  # fmt: skip


def test_the_child_reads_a_witness_under_a_folder_with_accents(tmp_path):
    folder = tmp_path / "modèles été 日本"
    folder.mkdir()
    done = _child(str(shutil.copy(layer_probe.MODEL, folder / "témoin.gguf")))
    assert (done.returncode, json.loads(done.stdout)) == (0, {"ok": True}), done.stderr


@pytest.mark.parametrize(
    ("size", "detail"),
    [(None, "FileNotFoundError"), (0, "GGUFError"), (9000, "short read")],
)
def test_a_file_that_cannot_be_read_is_not_an_interface_that_changed(tmp_path, size, detail):
    path = tmp_path / "cut.gguf"
    if size is not None:
        path.write_bytes(layer_probe.MODEL.read_bytes()[:size])
    assert layer_probe.probe(path) == {"ok": False, "code": "unreadable", "detail": detail}


def test_the_child_sees_a_llama_cpp_that_changed(tmp_path):
    """The real package under its name, one symbol gone: what a new version could be."""
    package = tmp_path / "llama_cpp"
    package.mkdir()
    real = str(Path(llama_cpp.__file__).parent)
    (package / "__init__.py").write_text(
        f"__path__ = [{real!r}]\n__file__ = {llama_cpp.__file__!r}\n"
        "from .llama_cpp import *\nfrom .llama import *\ndel llama_init_from_model\n",
        encoding="utf-8",
    )
    done = _child(path=tmp_path)
    assert json.loads(done.stdout) == {
        "ok": False,
        "code": "interface",
        "detail": "llama_init_from_model",
    }, done.stderr


def test_the_shipped_model_is_not_left_out_of_the_package():
    """`*.gguf` is ignored by git, and hatchling follows `.gitignore`."""
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    kept = "!" + layer_probe.MODEL.relative_to(ROOT).as_posix()
    assert lines.index(kept) > lines.index("*.gguf")
