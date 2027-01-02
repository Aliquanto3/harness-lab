"""J14 (lot J, AM-12b): the « résumé » compressor. The active LLM (local or cloud) rewrites the
text shorter. The call itself is the session's (`rewrite`: rendering, gauge, trace, and the
cost a cloud call counts in the session); this class turns a failure into a raised error, so
the session keeps the original text and writes why (AD-16).
"""

from __future__ import annotations

from collections.abc import Callable

from harness_lab.compression.port import Compressed
from harness_lab.messages import KeyedError


class AbstractiveCompressor:
    """`Compressor` of the « résumé » variant. `rewrite(text)` returns the model's text and
    raises when the call failed."""

    uses_engine = True  # a local call takes the engine's context: saved and restored around

    def __init__(self, rewrite: Callable[[str], str], label_text: str) -> None:
        self._rewrite = rewrite
        self.label_text = label_text

    def compress(self, text: str) -> Compressed:
        out = (self._rewrite(text) or "").strip()
        if not out:
            raise KeyedError("compression.variants.empty_answer")
        return Compressed(out, ("abstractive",))

    def close(self) -> None:
        return None
