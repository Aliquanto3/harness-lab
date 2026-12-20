"""G5 (E-02, I-13): the « LLM nu » screen's structured-output demonstration. The same request
is answered twice by the active local model: free, then bound to a GBNF grammar (the engine
masks every token that would leave the grammar, as the RAG judge's verdict is bound,
`rag.evaluation.GRAMMAR`). The schema and the grammar are code, shown by the page as they are;
the answer's validation is the session's (AD-1), never the page's."""

from __future__ import annotations

import json
from typing import Any

# The fields the answer must hold: name -> JSON type. English keys, shown as such.
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "age": {"type": "integer"},
        "color": {"type": "string"},
    },
    "required": ["name", "age", "color"],
}

# Output tokens asked of each of the two calls.
MAX_TOKENS = 160

_RULES = {
    "string": '"\\"" [^"\\\\\\n]{1,30} "\\""',
    "integer": "[0-9]{1,3}",
}


def grammar_for(schema: dict[str, Any] = SCHEMA) -> str:
    """The GBNF grammar of a flat object whose fields are strings or integers, in the
    schema's order: one JSON object, every field present, nothing else. Bounded lengths, so
    that the grammar always ends before `MAX_TOKENS`."""
    properties: dict[str, dict[str, str]] = schema["properties"]
    fields = []
    for name, spec in properties.items():
        rule = spec["type"]
        if rule not in _RULES:
            raise ValueError(f"unsupported type: {rule}")
        fields.append(f'"\\"{name}\\"" ws ":" ws {rule}')
    body = ' "," ws '.join(fields)
    lines = [f'root ::= "{{" ws {body} ws "}}"']
    lines += [
        f"{rule} ::= {_RULES[rule]}"
        for rule in dict.fromkeys(s["type"] for s in properties.values())
    ]
    lines.append("ws ::= [ \\n]?")
    return "\n".join(lines) + "\n"


GRAMMAR = grammar_for()


def validate(answer: str, schema: dict[str, Any] = SCHEMA) -> dict[str, Any]:
    """Reads `answer` against the schema: `parsed` (the text is one JSON object), `missing`
    (required fields absent), `wrong_type` (fields of another type), `valid` (all of it)."""
    python_types = {"string": str, "integer": int}
    try:
        value = json.loads(answer)
    except ValueError:
        return {"parsed": False, "missing": [], "wrong_type": [], "valid": False}
    if not isinstance(value, dict):
        return {"parsed": False, "missing": [], "wrong_type": [], "valid": False}
    missing = [name for name in schema["required"] if name not in value]
    wrong = [
        name
        for name, spec in schema["properties"].items()
        if name in value
        and (
            not isinstance(value[name], python_types[spec["type"]]) or isinstance(value[name], bool)
        )
    ]
    return {
        "parsed": True,
        "missing": missing,
        "wrong_type": wrong,
        "valid": not (missing or wrong),
    }
