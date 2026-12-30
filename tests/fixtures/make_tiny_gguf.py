"""Writes `tiny-llama.gguf`, a synthetic model of a few KB for the default test suite.

A `llama` architecture with one layer and random weights (it answers noise), a byte-level
BPE vocabulary (the 256 bytes, one merge « on », then `<|im_start|>` and `<|im_end|>` as
control tokens), a ChatML template, and a native context of 256. Enough for llama-cpp-python
to load it fully (`LlamaCppEngine`) or `vocab_only` (`VocabTokenizer`), tokenize, give
token pieces and generate a few tokens.

The file is committed; to write it again (the `gguf` package is not a project dependency):

    uv run --with gguf python tests/fixtures/make_tiny_gguf.py

`--layers` writes S11's instead, `src/harness_lab/models/layer_probe.gguf` (shipped: the check
of the layer readings runs on it before the witness is touched).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from gguf import GGMLQuantizationType, GGUFWriter, TokenType, quants

N_EMBD, N_FF, N_HEAD, N_CTX = 32, 64, 4, 256
SPECIAL = ["<|im_start|>", "<|im_end|>"]
TEMPLATE = (
    "{% for message in messages %}"
    "{{ '<|im_start|>' + message.role + '\\n' + message.content + '<|im_end|>\\n' }}"
    "{% endfor %}"
    "{% if add_generation_prompt %}{{ '<|im_start|>assistant\\n' }}{% endif %}"
)


def byte_tokens() -> list[str]:
    """GPT-2's byte-to-unicode table: the text of each of the 256 byte tokens."""
    visible = list(range(ord("!"), ord("~") + 1))
    visible += list(range(ord("¡"), ord("¬") + 1)) + list(range(ord("®"), ord("ÿ") + 1))
    chars, n = {}, 0
    for b in range(256):
        if b in visible:
            chars[b] = chr(b)
        else:
            chars[b] = chr(256 + n)
            n += 1
    return [chars[b] for b in range(256)]


def main(path: Path, architecture: str = "llama") -> None:
    rng = np.random.default_rng(18)
    tokens = byte_tokens() + ["on"] + SPECIAL  # « on »: the one merge (llama.cpp needs one)
    types = [TokenType.NORMAL] * 257 + [TokenType.CONTROL] * len(SPECIAL)
    writer = GGUFWriter(str(path), architecture)
    writer.add_name("tiny-llama")
    writer.add_context_length(N_CTX)
    writer.add_embedding_length(N_EMBD)
    writer.add_block_count(1)
    writer.add_feed_forward_length(N_FF)
    writer.add_head_count(N_HEAD)
    writer.add_head_count_kv(N_HEAD)
    writer.add_layer_norm_rms_eps(1e-5)
    writer.add_rope_dimension_count(N_EMBD // N_HEAD)
    writer.add_tokenizer_model("gpt2")
    writer.add_tokenizer_pre("default")
    writer.add_token_list(tokens)
    writer.add_token_types(types)
    writer.add_token_merges(["o n"])
    writer.add_eos_token_id(len(tokens) - 1)  # <|im_end|>
    writer.add_add_bos_token(False)
    writer.add_chat_template(TEMPLATE)

    def weights(*shape: int) -> np.ndarray:
        return (rng.standard_normal(shape) * 0.02).astype(np.float16)

    ones = np.ones(N_EMBD, dtype=np.float32)
    writer.add_tensor("token_embd.weight", weights(len(tokens), N_EMBD))
    writer.add_tensor("output_norm.weight", ones)
    writer.add_tensor("blk.0.attn_norm.weight", ones)
    for name in ("attn_q", "attn_k", "attn_v", "attn_output"):
        writer.add_tensor(f"blk.0.{name}.weight", weights(N_EMBD, N_EMBD))
    writer.add_tensor("blk.0.ffn_norm.weight", ones)
    writer.add_tensor("blk.0.ffn_gate.weight", weights(N_FF, N_EMBD))
    writer.add_tensor("blk.0.ffn_up.weight", weights(N_FF, N_EMBD))
    writer.add_tensor("blk.0.ffn_down.weight", weights(N_EMBD, N_FF))
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()


def layers(path: Path, seed: int = 42) -> None:
    """S11: a `granite` of three layers in Q8_0, its four scales different from 1. Its weights
    are strong: an output above 50 % makes the check at one point worth something (with weak
    ones, a wrong reading passes)."""
    rng = np.random.default_rng(seed)
    tokens = byte_tokens() + ["on"] + SPECIAL
    writer = GGUFWriter(str(path), "granite")
    writer.add_name("layer-probe")
    writer.add_context_length(N_CTX)
    writer.add_embedding_length(N_EMBD)
    writer.add_block_count(3)
    writer.add_feed_forward_length(N_FF)
    writer.add_head_count(N_HEAD)
    writer.add_head_count_kv(N_HEAD)
    writer.add_layer_norm_rms_eps(1e-5)
    writer.add_rope_dimension_count(N_EMBD // N_HEAD)
    writer.add_embedding_scale(3.0)
    writer.add_residual_scale(0.6)
    writer.add_attention_scale(0.4)
    writer.add_logit_scale(0.4)
    writer.add_tokenizer_model("gpt2")
    writer.add_tokenizer_pre("default")
    writer.add_token_list(tokens)
    writer.add_token_types([TokenType.NORMAL] * 257 + [TokenType.CONTROL] * len(SPECIAL))
    writer.add_token_merges(["o n"])
    writer.add_eos_token_id(len(tokens) - 1)
    writer.add_add_bos_token(False)

    def weights(name: str, rows: int, columns: int, strength: float) -> None:
        values = (rng.standard_normal((rows, columns)) * strength).astype(np.float32)
        kind = GGMLQuantizationType.Q8_0
        writer.add_tensor(f"{name}.weight", quants.quantize(values, kind), raw_dtype=kind)

    norm = (1 + 0.3 * rng.standard_normal(N_EMBD)).astype(np.float32)
    weights("token_embd", len(tokens), N_EMBD, 0.7)
    writer.add_tensor("output_norm.weight", norm)
    for n in range(3):
        writer.add_tensor(f"blk.{n}.attn_norm.weight", np.ones(N_EMBD, np.float32))
        for name in ("attn_q", "attn_k", "attn_v", "attn_output"):
            weights(f"blk.{n}.{name}", N_EMBD, N_EMBD, 0.4)
        writer.add_tensor(f"blk.{n}.ffn_norm.weight", np.ones(N_EMBD, np.float32))
        weights(f"blk.{n}.ffn_gate", N_FF, N_EMBD, 0.4)
        weights(f"blk.{n}.ffn_up", N_FF, N_EMBD, 0.4)
        weights(f"blk.{n}.ffn_down", N_EMBD, N_FF, 0.4)
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--layers"]:
        shipped = Path(__file__).parents[2] / "src/harness_lab/models/layer_probe.gguf"
        layers(Path(sys.argv[2]) if len(sys.argv) > 2 else shipped)
        raise SystemExit
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("tiny-llama.gguf")
    main(out, *(sys.argv[2:3]))
