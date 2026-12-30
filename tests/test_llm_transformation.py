"""S2: the recorded measures of the « Transformation » step and the choice of the witness
model's file, without any model or network."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import re
import sys
import tomllib
from pathlib import Path

import numpy as np
import pytest

from harness_lab import config
from harness_lab.session import llm_transformation as shown

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "scripts" / "record_llm_transformation.py"
spec = importlib.util.spec_from_file_location("record_llm_transformation", PATH)
rec = importlib.util.module_from_spec(spec)
sys.modules["record_llm_transformation"] = rec
spec.loader.exec_module(rec)

TEXT = (ROOT / "content" / "llm_transformation.json").read_text(encoding="utf-8")
SHIPPED = json.loads(TEXT)
IDS = ["france", "italy", "spain"]
Q8_SHA = "9595dafb4ed15aa02512c8ea26188744192a6f09530eae0a2747bd3ada96cd36"


@pytest.fixture
def document() -> dict:
    return copy.deepcopy(SHIPPED)


def as_measure(document: dict) -> dict:
    """What a measuring process returns, rebuilt from the shipped document."""
    return copy.deepcopy(
        {
            "llama_cpp_python": "0.3.35",
            "model": {"layers": 28, "heads": 16, "width": 1024, "vocabulary": 100352},
            "phrases": [
                {
                    **{k: v for k, v in p.items() if k != "key_layers"},
                    "_lens_gap": 0.0001,
                    "_default_engine": p["output"],
                }
                for p in document["phrases"]
            ],
            "similarity": document["similarity"],
            "_cost": {"memory_mb": 467, "tokens_per_s": 60.0},
        }
    )


@pytest.fixture
def measures(document: dict) -> dict:
    return {q: as_measure(document) for q in ("BF16", "Q8_0", "Q4_K_M")}


def raise_first(measure: dict, index: int, by: float) -> None:
    measure["phrases"][index]["output"][0][1] += by


# ---------- The shipped document ----------


def test_shipped_header_is_complete_and_names_the_kept_file():
    assert SHIPPED["model"] == {
        "id": "granite-4.0-350m-q8_0",
        "name": "Granite 4.0 350M",
        "repository": "ibm-granite/granite-4.0-350m-GGUF",
        "revision": "b8208a86a58427e1739265318028eb5895b74bf2",
        "quantization": "Q8_0",
        "layers": 28,
        "heads": 16,
        "width": 1024,
        "vocabulary": 100352,
    }
    assert SHIPPED["file"] == "granite-4.0-350m-Q8_0.gguf"
    assert SHIPPED["sha256"] == Q8_SHA
    assert SHIPPED["llama_cpp_python"] == "0.3.35"
    assert SHIPPED["date"] == "2026-12-29"


def test_shipped_document_is_valid_and_written_by_the_script():
    rec.validate(SHIPPED)
    assert rec.dumps(SHIPPED) == TEXT
    assert [p["id"] for p in SHIPPED["phrases"]] == IDS
    for phrase in SHIPPED["phrases"]:
        assert len(phrase["layers"]) == 28
        assert len(phrase["hidden"]["country"]) == len(phrase["hidden"]["city"]) == 28
        assert len(phrase["film"]) == 57


@pytest.mark.parametrize(
    ("index", "country", "city", "answer"),
    [(0, [" France"], " ville", " Paris"), (1, ["'It", "alie"], " ville", " Rome")]
    + [(2, ["Esp", "agne"], " ville", " Madrid")],
)
def test_shipped_tokens_and_answer(index, country, city, answer):
    phrase = SHIPPED["phrases"][index]
    assert [phrase["tokens"][i] for i in phrase["country_tokens"]] == country
    assert [phrase["tokens"][i] for i in phrase["city_tokens"]] == [city]
    assert phrase["answer"] == phrase["output"][0][0] == answer
    assert phrase["answer_output"] == phrase["output"][0][1]


@pytest.mark.parametrize("phrase", SHIPPED["phrases"], ids=IDS)
def test_shipped_steps_follow_one_another(phrase):
    """The last layer's reading is the output (1 point), each layer starts from the sheet the
    previous one left, and the film shows the same readings as the layers."""
    last = dict(map(tuple, phrase["layers"][27]["after_compute"]))
    for text, p in phrase["output"]:
        assert last[text] == pytest.approx(p, abs=0.01)
    for before, layer in zip(phrase["layers"], phrase["layers"][1:], strict=False):
        assert layer["numbers"]["before_look"] == before["numbers"]["after_compute"]
    assert phrase["film"][0]["top"][0] == " de"
    for n, layer in enumerate(phrase["layers"], 1):
        assert phrase["film"][2 * n - 1]["top"] == layer["after_look"][0]
        assert phrase["film"][2 * n]["top"] == layer["after_compute"][0]


def test_shipped_effects_are_those_the_screens_explain():
    france, italy, spain = SHIPPED["phrases"]
    assert italy["layers"][26]["after_look"][0][0] == " Florence"
    assert italy["layers"][26]["after_compute"][0][0] == " Rome"
    for phrase in (france, italy, spain):
        assert phrase["key_layers"] == {"cities": 25, "decisive": 27}
        assert phrase["hidden"]["country"][26]["answer"] < phrase["answer_output"] / 2
        assert phrase["layers"][25]["after_compute"][0][0] == " London"


# ---------- validate ----------


def _set(path: str, value):
    def change(document: dict) -> None:
        *parents, last = [int(k) if k.isdigit() else k for k in path.split(".")]
        target = document
        for key in parents:
            target = target[key]
        target[last] = value

    return change


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (_set("sha256", ""), "header: sha256 is missing"),
        (_set("date", ""), "header: date is missing"),
        (_set("model.layers", 27), "model: 28 layers"),
        (lambda d: d["phrases"].pop(), "phrases: ids"),
        (_set("phrases.0.tokens.1", "x"), "france: tokens"),
        (_set("phrases.0.country_tokens", []), "france: country_tokens"),
        (_set("phrases.0.city_tokens", [9]), "france: city_tokens"),
        (lambda d: d["phrases"][1]["layers"].pop(), "italy: 28 layers"),
        (lambda d: d["phrases"][0]["layers"][2]["attention"].pop(), "layer 3: one attention"),
        (_set("phrases.0.layers.2.attention.0", 1.2), "layer 3: attention from 0 to 1"),
        (_set("phrases.0.layers.2.attention.0", 0.0), "layer 3: attention adds up to 1"),
        (_set("phrases.0.layers.0.after_look.0.1", 1.1), "after_look: probabilities between"),
        (_set("phrases.0.layers.27.after_compute.4.1", 0.9), "the most probable first"),
        (_set("phrases.0.layers.0.numbers.after_look", [0.0] * 5), "layer 1: 6 numbers"),
        (_set("phrases.0.layers.0.numbers.after_look.0", float("nan")), "layer 1: 6 numbers"),
        (lambda d: d["phrases"][2]["hidden"]["city"].pop(), "spain: hidden city"),
        (_set("phrases.2.hidden.country.4.answer", -0.1), "country hidden at 5: answer"),
        (lambda d: d["phrases"][0]["output"].pop(), "france, output: 5 candidates"),
        (lambda d: d["phrases"][0]["film"].pop(), "france: 57 positions"),
        (_set("phrases.0.film.3.others", 0.9), "film 3: values add up to 1"),
        (_set("phrases.0.key_layers.cities", 29), "france: keys"),
        (_set("similarity.dog.0.1", 1.5), "similarity dog: from -1 to 1"),
        (_set("similarity.dog.5.1", 0.9), "similarity dog: closest first"),
    ],
)
def test_validate_refuses(document, change, message):
    change(document)
    with pytest.raises(rec.RecordError, match=message):
        rec.validate(document)


# ---------- The rule ----------


def test_the_lightest_file_that_meets_the_rule_is_kept(measures):
    assert rec.choose(measures) == ("Q4_K_M", {"Q4_K_M": [], "Q8_0": []})


@pytest.mark.parametrize(("gap", "kept"), [(0.05, "Q4_K_M"), (0.0501, "Q8_0")])
@pytest.mark.parametrize("sign", [1, -1])
def test_five_points_from_the_reference_at_most(measures, gap, kept, sign):
    raise_first(measures["Q4_K_M"], 2, sign * gap)
    assert rec.choose(measures)[0] == kept


def test_another_first_token_is_refused(measures):
    measures["Q4_K_M"]["phrases"][0]["output"][0][0] = " Lyon"
    kept, failures = rec.choose(measures)
    assert kept == "Q8_0"
    assert failures["Q4_K_M"] == ["france: first token ' Lyon', ' Paris' in the reference"]


@pytest.mark.parametrize(("hidden", "kept"), [(0.3867, "Q4_K_M"), (0.3868, "Q8_0")])
def test_hiding_the_country_must_halve_the_answer(measures, hidden, kept):
    phrase = measures["Q4_K_M"]["phrases"][0]
    assert phrase["answer_output"] == 0.7736
    phrase["hidden"]["country"][26]["answer"] = hidden
    assert rec.choose(measures)[0] == kept


@pytest.mark.parametrize(
    ("step", "token"), [("after_look", " Rome"), ("after_compute", " Florence")]
)
def test_rome_must_take_the_lead_at_the_computation(measures, step, token):
    measures["Q4_K_M"]["phrases"][1]["layers"][26][step][0][0] = token
    kept, failures = rec.choose(measures)
    assert kept == "Q8_0"
    assert len(failures["Q4_K_M"]) == 1
    assert "' Rome' must take the lead there" in failures["Q4_K_M"][0]


# ---------- Writing, or not ----------


@pytest.fixture
def files(tmp_path):
    out, toml = tmp_path / "out.json", tmp_path / "harness-lab.toml"
    toml.write_text("[server]\nport = 8420\n", encoding="utf-8")
    return out, toml


def test_both_files_are_written(measures, files, capsys):
    raise_first(measures["Q4_K_M"], 0, 0.06)
    out, toml = files
    assert rec.conclude(measures, out, toml) == 0
    written = json.loads(out.read_text(encoding="utf-8"))
    assert written["file"] == "granite-4.0-350m-Q8_0.gguf"
    assert written["phrases"] == SHIPPED["phrases"]  # no private key left
    values = tomllib.loads(toml.read_text(encoding="utf-8"))
    assert values["server"] == {"port": 8420}
    assert values["llm_lab"]["witness"]["id"] == "granite-4.0-350m-q8_0"
    assert "Kept: Q8_0" in capsys.readouterr().out


def test_nothing_is_written_when_no_file_meets_the_rule(measures, files, capsys):
    raise_first(measures["Q4_K_M"], 0, 0.06)
    raise_first(measures["Q8_0"], 1, 0.06)
    out, toml = files
    assert rec.conclude(measures, out, toml) == 1
    assert "No file meets the rule: nothing written." in capsys.readouterr().err
    assert not out.exists()
    assert toml.read_text(encoding="utf-8") == "[server]\nport = 8420\n"


@pytest.mark.parametrize("quantization", ["BF16", "Q8_0", "Q4_K_M"])
def test_nothing_is_written_when_a_reading_is_not_the_output(measures, files, quantization):
    out, toml = files
    phrase = measures[quantization]["phrases"][2]
    phrase["_lens_gap"] = 0.01
    rec.check_lens(measures)
    phrase["_lens_gap"] = 0.0101
    with pytest.raises(rec.RecordError, match=f"{quantization}, spain: .* 0.0101 away"):
        rec.conclude(measures, out, toml)
    assert not out.exists()
    assert toml.read_text(encoding="utf-8") == "[server]\nport = 8420\n"


@pytest.mark.parametrize("former", [None, "{}\n"])
def test_a_failed_write_leaves_both_files_as_they_were(measures, files, monkeypatch, former):
    out, toml = files
    if former is not None:
        out.write_text(former, encoding="utf-8")
    replace = rec.os.replace

    def refuse_the_toml(source, target):
        if target == toml:
            raise PermissionError("in use")
        replace(source, target)

    monkeypatch.setattr(rec.os, "replace", refuse_the_toml)
    with pytest.raises(PermissionError, match="in use"):
        rec.conclude(measures, out, toml)
    assert (out.read_text(encoding="utf-8") if out.exists() else None) == former
    assert toml.read_text(encoding="utf-8") == "[server]\nport = 8420\n"
    assert not list(toml.parent.glob("*.tmp"))


def test_dry_run_writes_nothing(measures, files):
    out, toml = files
    assert rec.conclude(measures, out, toml, dry_run=True) == 0
    assert not out.exists()
    assert "llm_lab" not in toml.read_text(encoding="utf-8")


# ---------- The witness's declaration ----------


def test_shipped_declaration_is_the_measured_file():
    witness = config.load_config().get("llm_lab", "witness")
    assert set(witness) == {"id", "label_text", "license", "load_path", "files"}
    assert witness["id"] == SHIPPED["model"]["id"]
    assert witness["license"] == "Apache-2.0"
    assert witness["load_path"] == SHIPPED["file"]
    file = config.ModelFile(**witness["files"][0])
    assert len(witness["files"]) == 1
    assert (file.path, file.size, file.sha256) == (SHIPPED["file"], 378138016, Q8_SHA)
    assert file.url == (
        "https://huggingface.co/ibm-granite/granite-4.0-350m-GGUF/resolve/"
        "b8208a86a58427e1739265318028eb5895b74bf2/granite-4.0-350m-Q8_0.gguf"
    )


def test_declaration_is_replaced_in_place():
    first = rec.with_witness("[a]\nx = 1\n", "Q4_K_M") + "\n[b]\ny = 2\n"
    second = rec.with_witness(first, "Q8_0")
    values = tomllib.loads(second)
    assert values["llm_lab"]["witness"]["load_path"] == "granite-4.0-350m-Q8_0.gguf"
    assert (values["a"], values["b"]) == ({"x": 1}, {"y": 2})
    assert rec.with_witness(second, "Q8_0") == second
    # S24: the larger models, declared after the end mark, survive the script.
    shipped = (config.repo_root() / "harness-lab.toml").read_text(encoding="utf-8")
    assert "[[llm_lab.layer_models]]" in shipped
    assert rec.with_witness(shipped, "Q8_0") == shipped


def test_declaration_without_its_end_mark_is_refused():
    broken = rec.with_witness("", "Q8_0").replace(rec.WITNESS_END, "")
    with pytest.raises(rec.RecordError, match="end mark"):
        rec.with_witness(broken, "Q8_0")


# ---------- Reading and files ----------


def test_rounding_of_the_engine():
    values = np.zeros(256, np.float32)
    values[:4] = [127, 1.4, 1.6, -2.6]
    values[32:34] = [-254, 3.2]  # another block of 32, the same block of 256
    small = rec.as_engine_input(values, "Q8_0")
    assert small[:4].tolist() == [127, 1, 2, -3]
    assert small[32:34].tolist() == [-254, 4]
    assert not small[64:].any()  # blocks of zeros stay zeros
    large = rec.as_engine_input(values, "Q6_K")
    assert large[:4].tolist() == [128, 2, 2, -2]
    assert large[32:34].tolist() == [-254, 4]
    assert rec.as_engine_input(values, "BF16") is values
    with pytest.raises(rec.RecordError, match="Q4_0"):
        rec.as_engine_input(values, "Q4_0")


@pytest.mark.parametrize("name", ["ggml-base.dll", "libggml-base.so", "libggml-base.dylib"])
def test_ggml_base_on_each_system(tmp_path, name):
    with pytest.raises(rec.RecordError, match="ggml-base not found"):
        rec.ggml_base(tmp_path)
    (tmp_path / name).touch()
    assert rec.ggml_base(tmp_path) == tmp_path / name


def test_a_file_with_another_sha256_is_refused(tmp_path, monkeypatch):
    good = hashlib.sha256(b"good").hexdigest()
    monkeypatch.setattr(rec, "FILES", {"Q8_0": {"path": "a.gguf", "sha256": good}})
    (tmp_path / "a.gguf").write_bytes(b"good")
    rec.check_files(tmp_path)
    (tmp_path / "a.gguf").write_bytes(b"evil")
    with pytest.raises(rec.RecordError, match="a.gguf: unexpected sha256"):
        rec.check_files(tmp_path)


# ---------- S9: what the page draws from the measures ----------


def test_look_leaves_the_first_token_out_and_groups_the_country():
    # The country in tokens 2 and 3, the last token (5) looking at itself.
    found = shown.look([0.6, 0.04, 0.1, 0.06, 0.12, 0.08], [2, 3])
    assert found == {"arcs": [[1, 0.1], [3, 0.4], [4, 0.3]], "main": 3}


def test_look_names_another_word_when_it_takes_more():
    assert shown.look([0.5, 0.3, 0.1, 0.1], [2]) == {"arcs": [[1, 0.6], [2, 0.2]], "main": 1}


def test_look_refuses_a_layer_without_anything_else():
    with pytest.raises(ValueError, match="nothing but the first token"):
        shown.look([1.0, 0.0, 0.0], [1])


def _phrase(words: list[str], cities: int, decisive: int) -> dict:
    layers = [{"after_compute": [["x", 0.6], [word, 0.4]]} for word in words]
    return {"layers": layers, "key_layers": {"cities": cities, "decisive": decisive}}


@pytest.mark.parametrize(
    ("words", "cities", "decisive", "expected"),
    [
        (
            "d d c d L P P",
            5,
            6,
            [("start", 1, 2), ("words", 3, 4), ("cities", 5, 5), ("answer", 6, 7)],
        ),
        ("d d d L P", 4, 5, [("start", 1, 3), ("cities", 4, 4), ("answer", 5, 5)]),  # no word
        ("d d P c", 3, 3, [("start", 1, 2), ("answer", 3, 4)]),  # a word too late, no wait
        ("c L P", 2, 3, [("words", 1, 1), ("cities", 2, 2), ("answer", 3, 3)]),
    ],
)
def test_phases(words, cities, decisive, expected):
    found = shown.phases(_phrase(words.split(), cities, decisive), ["c"])
    assert [(p["key"], p["first"], p["last"]) for p in found] == expected


def test_the_page_receives_the_record_and_what_it_draws():
    found = shown.load_transformation()
    for phrase, recorded in zip(found["phrases"], SHIPPED["phrases"], strict=True):
        assert [(p["first"], p["last"]) for p in phrase["phases"]] == [
            (1, 16),
            (17, 24),
            (25, 26),
            (27, 28),
        ]
        looks = [layer["look"] for layer in phrase["layers"]]
        assert len(looks) == 28
        assert looks[26]["main"] == phrase["country_tokens"][-1]  # the thickest: the country
        bare = {k: v for k, v in phrase.items() if k != "phases"}
        bare["layers"] = [{k: v for k, v in x.items() if k != "look"} for x in phrase["layers"]]
        assert bare == recorded
    shares = [dict(map(tuple, p["layers"][26]["look"]["arcs"])) for p in found["phrases"]]
    assert [shares[0][5], shares[1][6], shares[2][7]] == [0.3811, 0.4153, 0.4135]


def test_a_corrected_file_is_read_again(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "content_dir", lambda: tmp_path)
    path = tmp_path / "llm_transformation.json"
    for number, date in enumerate(("2026-12-29", "2027-01-02")):
        path.write_text(json.dumps(SHIPPED | {"date": date}), encoding="utf-8")
        os.utime(path, ns=(number * 10**9, number * 10**9))
        assert shown.load_transformation()["date"] == date


# What the sentences of the screen say of the shipped measures, whatever the country.


def test_shipped_sheets_put_the_related_words_first():
    near = sorted(SHIPPED["similarity"]["Paris"], key=lambda pair: -pair[1])
    assert [word for word, _ in near[:2]] == ["France", "London"] and near[-1][0] == "dog"


@pytest.mark.parametrize("phrase", SHIPPED["phrases"], ids=IDS)
def test_shipped_measures_hold_what_the_steps_say(phrase):
    answer = phrase["answer"]
    layers = phrase["layers"]
    assert layers[25]["after_compute"][0][0] == " London"  # « the right one is not first yet »
    assert layers[26]["after_compute"][0][0] == phrase["output"][0][0] == answer
    hidden = [measure["answer"] for measure in phrase["hidden"]["country"]]
    assert hidden.index(min(hidden)) == 26  # the lowest bar
    others = [p for i, p in enumerate(hidden) if i != 26]
    assert hidden[26] < phrase["answer_output"] / 2 < min(others)
    # « No layer is decisive » for « ville », hidden, it changes far less than the country.
    city = min(m["answer"] for m in phrase["hidden"]["city"])
    assert city > phrase["answer_output"] * 0.8
    # « The reading mostly gives « de » back », then a word for « ville » or not, never a city.
    first = [layer["after_compute"][0][0] for layer in layers[:16]]
    assert first.count(" de") > 8 and not {" London", answer} & set(first)
    # The thickest line is the country's, the first token (left out) receives more.
    attention = layers[26]["attention"]
    assert attention[0] == max(attention)


def test_shipped_computation_changes_the_answer_for_italy_only():
    first = [p["layers"][26]["after_look"][0][0] == p["answer"] for p in SHIPPED["phrases"]]
    assert first == [True, False, True]


# ---------- S10: the film ----------


@pytest.mark.parametrize("phrase", SHIPPED["phrases"], ids=IDS)
def test_the_shipped_film_holds_what_its_texts_say(phrase):
    film, groups = phrase["film"], SHIPPED["film_groups"]
    cities, decisive = phrase["key_layers"]["cities"], phrase["key_layers"]["decisive"]
    assert (cities, decisive) == (25, 27)
    names = {
        token for key, tokens in groups.items() if key not in ("de", "city") for token in tokens
    }
    # « The name of a city takes the lead » there, for the first time, and not the right one.
    tops = [frame["top"][0] for frame in film]
    assert not names & set(tops[: 2 * cities])
    assert tops[2 * cities] in names and tops[2 * cities] != phrase["answer"]
    # The film ends on the word it adds to the sentence, at the probability of the real output.
    assert tops[-1] == phrase["output"][0][0] == phrase["answer"]
    assert film[-1]["top"][1] == pytest.approx(phrase["answer_output"], abs=0.005)
    # Every gesture has a line to draw.
    assert all(layer["look"]["arcs"] for layer in shown.complete(SHIPPED)["phrases"][0]["layers"])


def test_the_shipped_film_passes_through_words_outside_its_bars():
    """« All the other tokens, including … » is not an empty precaution: « Florence », for Italy,
    leads every bar after the decisive look."""
    known = {token for tokens in SHIPPED["film_groups"].values() for token in tokens}
    frame = SHIPPED["phrases"][1]["film"][53]
    assert frame["top"][0] == " Florence" and " Florence" not in known
    assert frame["top"][1] > max(frame["groups"].values())


def test_the_film_code_writes_no_count_of_layers():
    """S24 shows a model of 42 layers, S11 readings without `key_layers`."""
    path = ROOT / "src" / "harness_lab" / "web" / "static" / "llm-transfo.js"
    source = path.read_text(encoding="utf-8")
    code = re.sub(r"//.*", "", source)
    assert re.findall(r"\b(?:25|27|28|42|56|57|58)\b", code) == []
    assert "key_layers?.cities" in code and "key_layers?.decisive" in code


def test_what_the_steps_say_of_the_recorded_measures():
    """Z8: « the largest share goes to the first token, then the country » (step 2), « still
    first » (step 3) and the film's last computation, held against the recorded measures."""
    for phrase in SHIPPED["phrases"]:
        layer = phrase["layers"][phrase["key_layers"]["decisive"] - 1]
        first, *rest = layer["attention"]
        look = shown.look(layer["attention"], phrase["country_tokens"])
        share = dict(look["arcs"])[look["main"]]
        assert look["main"] in phrase["country_tokens"]
        assert first > max(rest) and first > share * sum(rest)
        assert phrase["output"][0][0] == phrase["answer"]
    before, after = (frame["top"] for frame in SHIPPED["phrases"][0]["film"][-2:])
    assert (before, after) == ([" Paris", 0.9959], [" Paris", 0.7737])
