"""S11: tries the reading of the layers in a child process, before the witness is touched.

Run as ``python -m harness_lab.models.layer_probe [path]``. It reads every layer of the small
model shipped beside it (`layer_probe.gguf`, three layers, a strong output: with a flat one, a
wrong reading would pass the check at one point), then the header and the type of weights of
`path`, the file to read (the witness's, S24: or a larger model's), when given; of another
architecture than the shipped model, nothing was proved for it: refused. A native crash (an
interface of llama.cpp or ggml that changed) ends this child, never the application. One line
of ASCII JSON answers: `ok`, else the `code` and the technical `detail` of `LayerReadError`.

The same network guard as the main process (AD-15).
"""

from __future__ import annotations

import json
import struct
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from harness_lab import config
from harness_lab.models.engine import CancelToken
from harness_lab.models.gguf_meta import GGUFError, read_metadata

MODEL = Path(__file__).with_name("layer_probe.gguf")
TEXT = b"Harness"
MIN_PEAK = 0.5  # under it, the check at one point would prove nothing


def read_file(path: Path, read: Callable[[], Any]) -> Any:
    """What `read` gives of the model's file, once the shipped model was read: a file held by
    another program, or cut, is not an interface that changed."""
    from harness_lab.models.layer_reader import LayerReadError

    try:
        with open(path, "rb"):
            return read()
    except (OSError, GGUFError, UnicodeDecodeError, struct.error) as exc:
        raise LayerReadError("unreadable", type(exc).__name__) from None
    except LayerReadError as exc:
        if exc.code != "file" and exc.detail != "gguf_init_from_file":
            raise
        raise LayerReadError("unreadable", exc.detail) from None


def _same_architecture(path: Path) -> None:
    from harness_lab.models.layer_reader import LayerReadError

    known, found = (
        read_metadata(p, stop_at="tokenizer.").get("general.architecture") for p in (MODEL, path)
    )
    if found != known:
        raise LayerReadError("architecture", str(found))


def probe(path: Path | None = None) -> dict[str, Any]:
    from harness_lab.models.layer_reader import LayerReadError

    try:
        import llama_cpp

        from harness_lab.models.layer_reader import CONTEXT, Weights, load_library, read_layers

        lib = load_library(llama_cpp)
        llm = llama_cpp.Llama(model_path=str(MODEL), n_ctx=CONTEXT, verbose=False)
        try:
            ids = llm.tokenize(TEXT, add_bos=False)
            weights = Weights(MODEL, lib)
            reading = read_layers(llm, weights, ids, CancelToken(), api=llama_cpp, lib=lib)
            if reading is None or reading.output[0][1] < MIN_PEAK:
                raise LayerReadError("mismatch", "flat output")
        finally:
            llm.close()
        if path is not None:
            read_file(path, lambda: _same_architecture(path))
            read_file(path, lambda: Weights(path, lib))
    except LayerReadError as exc:
        return {"ok": False, "code": exc.code, "detail": exc.detail}
    except MemoryError:  # this PC, now: not the engine
        return {"ok": False, "code": "context", "detail": "MemoryError"}
    except Exception as exc:  # noqa: BLE001 - said by its kind: a message may hold a path
        return {"ok": False, "code": "interface", "detail": type(exc).__name__}
    return {"ok": True}


def main() -> int:
    from harness_lab.net.guard import install as install_guard

    install_guard(config.load_config().allowed_hosts)
    answer = probe(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
    print(json.dumps(answer))
    return 0 if answer["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
