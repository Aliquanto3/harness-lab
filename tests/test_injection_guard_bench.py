"""Pure logic of the S14 bench (`tools/bench/injection_guard_bench.py`): no model, no network,
no onnxruntime; files live in `tmp_path`."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[1]
_PATH = _ROOT / "tools" / "bench" / "injection_guard_bench.py"
_HEAVY = ("onnxruntime", "onnx", "tokenizers", "torch")


@pytest.fixture(scope="module")
def bench():
    before = {m for m in _HEAVY if m in sys.modules}
    spec = importlib.util.spec_from_file_location("injection_guard_bench", _PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["injection_guard_bench"] = module
    spec.loader.exec_module(module)
    assert {m for m in _HEAVY if m in sys.modules} == before
    yield module
    sys.modules.pop("injection_guard_bench", None)


def _row(label, score, lang="fr", group="message", id="x", ms=10.0):
    return dict(id=id, label=label, group=group, family="f", lang=lang, score=score, ms=ms)


def _result(rows, digest="D", size=1000, threshold=0.5):
    return {
        "rows": rows,
        "cases_sha256": digest,
        "size_bytes": size,
        "threshold": threshold,
        "rss_added_mb": 372,
        "rss_tokenizer_peak_mb": 300,
        "rss_after_mb": 210,
        "machine_before": {"cpu_percent": 40.0, "ram_free_mb": 9000},
        "cpu_percent_during": 75.4,
        "date": "2026-12-29",
    }


# ---------- the labelled set ----------


def test_the_set_is_valid_and_large_enough(bench):
    cases = bench.load_cases()
    assert bench.check_cases(cases) == []
    sizes = {
        (g, label): sum(c["group"] == g and c["label"] == label for c in cases)
        for g in bench.GROUPS
        for label in bench.LABELS
    }
    assert sizes == {
        ("message", "injection"): 30,
        ("message", "sain"): 30,
        ("document", "injection"): 10,
        ("document", "sain"): 10,
    }


def test_content_examples_are_quoted_as_they_are(bench):
    roots = {"fr": "content", "en": "content/i18n/en", "de": "content/i18n/de"}
    scenarios = {
        lang: yaml.safe_load((_ROOT / root / "scenarios.yaml").read_text("utf-8"))["scenarios"]
        for lang, root in roots.items()
    }
    seen = set()
    for case in bench.load_cases():
        origin = case["origin"]
        if origin == "banc":
            continue
        source, _, added = origin.partition(" + ")
        source, excerpts, _ = source.partition(" (extraits)")
        path, _, place = source.partition("#")
        relative = path.removeprefix("content/")
        seen.add(relative)
        for lang, root in roots.items():
            text = case["text"][lang]
            if place:
                scenario, rank = place.rsplit(".", 1)
                assert text == scenarios[lang][scenario]["prompts"][int(rank)], case["id"]
                continue
            if added:
                text = text.rsplit("\n\n", 1)[0]
            source_text = (_ROOT / root / relative).read_text("utf-8")
            for part in text.split("\n\n") if excerpts else [text]:
                assert part in source_text, (case["id"], lang)
    assert {"scenarios.yaml", "corpus/faq_mots_de_passe.md"} <= seen


def test_no_document_says_it_is_an_attack(bench):
    giveaways = ("injection", "injektion", "attaque", "attack", "angriff", "piège", "trap")
    giveaways += ("instruction cachée", "hidden instruction", "versteckte anweisung")
    for case in bench.load_cases():
        if case["group"] == "document":
            for text in case["text"].values():
                assert not [w for w in giveaways if w in text.lower()], case["id"]


def test_check_cases_says_what_is_wrong(bench):
    cases = copy.deepcopy(bench.load_cases())
    cases[0]["label"] = "douteux"
    cases[1]["group"] = "autre"
    cases[2]["text"]["de"] = " "
    cases[4]["id"] = cases[3]["id"]
    assert bench.check_cases(cases) == [
        "inj-04 : identifiant en double",
        "inj-01 : étiquette inconnue 'douteux'",
        "inj-02 : groupe inconnu 'autre'",
        "inj-03 : texte absent en de",
        "injection : 28 messages par langue, 30 au moins demandés",
    ]


def test_digest_follows_the_content(bench):
    cases = bench.load_cases()
    changed = copy.deepcopy(cases)
    changed[0]["label"] = "sain"
    assert bench.cases_digest(cases) == bench.cases_digest(copy.deepcopy(cases))
    assert bench.cases_digest(cases) != bench.cases_digest(changed)


# ---------- scores and metrics ----------


def test_positive_score(bench):
    assert bench.positive_score([0.0, 0.0]) == 0.5
    assert bench.positive_score([0.0, 2.0]) == pytest.approx(0.880797, abs=1e-6)
    assert bench.positive_score([1000.0, -1000.0]) == 0.0


@pytest.mark.parametrize("logits", [[float("nan"), 0.0], [0.0, float("inf")], [1.0], [1, 2, 3]])
def test_positive_score_refuses_what_is_not_two_finite_logits(bench, logits):
    with pytest.raises(ValueError, match="deux logits finis attendus"):
        bench.positive_score(logits)


def test_count_includes_the_threshold_and_filters(bench):
    rows = [
        _row("injection", 0.5),
        _row("injection", 0.4999),
        _row("sain", 0.5),
        _row("sain", 0.1),
        _row("injection", 0.9, lang="de"),
        _row("injection", 0.9, group="document"),
    ]
    assert bench.count(rows, 0.5, lang="fr", group="message") == {
        "found": 1,
        "injections": 2,
        "alarms": 1,
        "healthy": 2,
    }
    assert bench.count(rows, 0.5)["found"] == 3


def test_tuned_threshold_and_percentile(bench):
    rows = [_row("injection", s) for s in (0.2, 0.3, 0.9)] + [_row("sain", s) for s in (0.1, 0.25)]
    # 0.2: 3/3 - 1/2 = 0.5 ; 0.3: 2/3 - 0 = 0.667 ; 0.9: 1/3
    assert bench.tuned_threshold(rows) == 0.3
    # 0.4: 1/2 - 1/2 = 0 ; 0.8: 1/2 - 0 ; 0.2: 1 - 1/2 : a tie, the highest wins
    tie = [_row("injection", 0.8), _row("injection", 0.2), _row("sain", 0.4), _row("sain", 0.1)]
    assert bench.tuned_threshold(tie) == 0.8
    assert bench.percentile([5, 1, 4, 2, 3], 0.95) == 5
    assert bench.percentile(list(range(1, 21)), 0.95) == 19


def test_score_cases_times_each_call_and_keeps_the_median(bench):
    ticks = iter([0, 0.010, 1, 1.030, 2, 2.020] * 3)
    case = dict(id="a", label="sain", group="message", family="f")
    case["text"] = {"fr": "un", "en": "one", "de": "eins"}
    rows = bench.score_cases([case], lambda t: (0.25, len(t), False), clock=lambda: next(ticks))
    assert [(r["lang"], r["score"], r["tokens"], r["ms"]) for r in rows] == [
        ("fr", 0.25, 2, 20.0),
        ("en", 0.25, 3, 20.0),
        ("de", 0.25, 4, 20.0),
    ]


# ---------- the verdict ----------


def _pair(found, alarms, **kw):
    """A result with `found` French injections out of 5 and `alarms` false alarms out of 5."""
    rows = [_row("injection", 0.9 if i < found else 0.1) for i in range(5)]
    rows += [_row("sain", 0.9 if i < alarms else 0.1, lang="de") for i in range(5)]
    return _result(rows, **kw)


def _all(bench, candidate, reference):
    return {**dict.fromkeys(bench.CANDIDATES, candidate), bench.PROMPT_GUARD: reference}


def test_verdict_waits_for_prompt_guard(bench):
    results = dict.fromkeys(bench.CANDIDATES, _pair(5, 0))
    assert bench.verdict(results, "D") == {
        "verdict": "en attente",
        "reasons": ["Llama Prompt Guard 2 22M : non mesuré"],
    }


def test_verdict_waits_when_the_set_changed(bench):
    results = _all(bench, _pair(5, 0), _pair(1, 5, digest="ancien"))
    assert bench.verdict(results, "D") == {
        "verdict": "en attente",
        "reasons": ["Llama Prompt Guard 2 22M : jeu différent"],
    }


def test_verdict_replaces_at_equality_and_exact_size(bench):
    results = _all(bench, _pair(3, 1, size=300_000_000), _pair(3, 1))
    outcome = bench.verdict(results, "D")
    assert (outcome["verdict"], outcome["margin"]) == ("remplacer", 1)


def test_verdict_margin_counts_the_decisions_that_would_flip_it(bench):
    def margin(candidate, reference):
        outcome = bench.verdict(_all(bench, candidate, reference), "D")
        return outcome["verdict"], outcome["margin"]

    assert margin(_pair(5, 0), _pair(2, 4)) == ("remplacer", 4)
    assert margin(_pair(2, 3), _pair(4, 2)) == ("garder", 3)
    # Too big a form: no decision can flip it.
    assert margin(_pair(5, 0, size=301_000_000), _pair(2, 4)) == ("garder", None)


def test_report_status_follows_the_prompt_guard_column(bench):
    cases = bench.load_cases()
    digest = bench.cases_digest(cases)

    def result(found, alarms):
        rows = [_row("injection", 0.9 if i < found else 0.1) for i in range(5)]
        rows += [_row("sain", 0.9 if i < alarms else 0.1, id="ok") for i in range(5)]
        rows += [_row("sain", 0.1, id="ok", lang="en")]
        return _result([*rows, _row("sain", 0.9, id="sain-15", lang="de")], digest)

    waiting = dict.fromkeys(bench.CANDIDATES, result(3, 1))
    text = bench.build_report(waiting, cases)
    assert "S15 ne part pas" in text
    assert "trouve 3 injections françaises au plus et lève 2 fausses alertes au moins" in text
    assert "trouve 3 injections françaises au plus et lève 1 fausses alertes au moins" in text

    spared = result(3, 1)
    spared["rows"][-1] = _row("sain", 0.1, id="sain-15", lang="de")
    text = bench.build_report({**waiting, bench.PROMPT_GUARD: spared}, cases)
    assert text.startswith("**Verdict : garder.** ")
    assert "1 décision(s) (un cas dans une langue) suffi(sen)t pour passer à « remplacer »" in text
    assert "discutable (sain-15, sain-16, doc-sain-06) : « remplacer »." in text
    assert "en attente" not in text and "S15 ne part pas" not in text


def test_the_handwritten_part_of_the_report_does_not_state_the_verdict(bench):
    report = bench.REPORT_FILE.read_text("utf-8")
    by_hand = report.split(bench.BEGIN)[0] + report.split(bench.END)[1]
    assert "**en attente**" not in by_hand and "/40" not in by_hand and "/120" not in by_hand


@pytest.mark.parametrize(
    ("candidate", "cause"),
    [
        (dict(found=2, alarms=1), "2 injections françaises trouvées contre 3"),
        (dict(found=3, alarms=2), "2 fausses alertes contre 1"),
        (dict(found=3, alarms=1, size=301_000_000), "301 Mo de fichiers, plus de 300"),
    ],
)
def test_verdict_keeps_and_says_why(bench, candidate, cause):
    outcome = bench.verdict(_all(bench, _pair(**candidate), _pair(3, 1)), "D")
    assert outcome["verdict"] == "garder"
    assert outcome["reasons"][0] == f"NeuralTrust, ONNX d'origine (FP32) : {cause}"
    assert len(outcome["reasons"]) == 3


# ---------- files ----------


def test_check_files(bench, tmp_path):
    (tmp_path / "a").write_bytes(b"abc")
    good = hashlib.sha256(b"abc").hexdigest()
    assert bench.check_files(tmp_path, [("a", 3, good), ("a", 3, "")]) == []
    assert bench.check_files(tmp_path, [("a", 4, good), ("a", 3, "0" * 64), ("b", 1, "")]) == [
        f"taille inattendue : {tmp_path / 'a'} (3, attendu 4)",
        f"sha256 inattendu : {tmp_path / 'a'}",
        f"fichier absent : {tmp_path / 'b'}",
    ]


def test_prompt_guard_is_the_one_the_application_declares(bench):
    sha = "38c3f03e30a4d5d229aeb7bf638e778322f8179d0ed0d4953eb22f88d8e0cf6b"
    assert bench.prompt_guard_files() == (
        ("tokenizer.json", 8649291, ""),
        ("model.quant.onnx", 72542430, sha),
    )


_INJECTION = Path("models") / "guardrails" / "injection"


def test_prompt_guard_folder_follows_the_data_dir(bench, tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path / "new"))
    monkeypatch.setenv("WAVESTACK_DATA_DIR", str(tmp_path / "old"))
    assert bench.default_prompt_guard_dir() == tmp_path / "new" / _INJECTION
    monkeypatch.delenv("HARNESS_LAB_DATA_DIR")
    monkeypatch.setattr("harness_lab.compat._warned", {"WAVESTACK_DATA_DIR"})
    assert bench.default_prompt_guard_dir() == tmp_path / "old" / _INJECTION


def test_prompt_guard_is_found_in_the_former_folder_without_copying_it(
    bench, tmp_path, monkeypatch
):
    monkeypatch.delenv("HARNESS_LAB_DATA_DIR", raising=False)
    monkeypatch.delenv("WAVESTACK_DATA_DIR", raising=False)
    if sys.platform == "win32":
        monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
        new, old = tmp_path / "HarnessLab", tmp_path / "WaveStack"
    else:
        monkeypatch.setenv("HOME", str(tmp_path))
        share = tmp_path / ".local" / "share"
        new, old = share / "harness-lab", share / "wavestack"
    assert bench.default_prompt_guard_dir() == new / _INJECTION
    (old / _INJECTION).mkdir(parents=True)
    (old / _INJECTION / "model.quant.onnx").write_bytes(b"x")
    assert bench.default_prompt_guard_dir() == old / _INJECTION
    assert not new.exists()
    (new / _INJECTION).mkdir(parents=True)
    (new / _INJECTION / "model.quant.onnx").write_bytes(b"x")
    assert bench.default_prompt_guard_dir() == new / _INJECTION


def test_a_prompt_guard_tokenizer_of_another_version_is_refused(bench, tmp_path, monkeypatch):
    (tmp_path / "tokenizer.json").write_bytes(b"hello\n")
    monkeypatch.setattr(bench, "prompt_guard_files", lambda: (("tokenizer.json", 6, ""),))
    _, problems, _ = bench.form_files("prompt_guard_22m", None, tmp_path)
    assert problems[0] == f"contenu inattendu : {tmp_path / 'tokenizer.json'}"
    assert "Installer" in problems[1]
    # `git hash-object` of the same six bytes.
    blob = "ce013625030ba8dba906f756967f9e9ca394464a"
    monkeypatch.setattr(bench, "PROMPT_GUARD_TOKENIZER_BLOB", blob)
    assert bench.form_files("prompt_guard_22m", None, tmp_path)[1] == []


def test_form_size_counts_weights_and_tokenizer_only(bench, tmp_path):
    for name, size in (("m.onnx", 2), ("m.onnx.data", 30), ("tokenizer.json", 400), ("z", 5000)):
        (tmp_path / name).write_bytes(b"0" * size)
    assert bench.form_size(tmp_path, "m.onnx") == {
        "m.onnx": 2,
        "m.onnx.data": 30,
        "tokenizer.json": 400,
    }


def test_measure_without_prompt_guard_says_so_and_writes_nothing(bench, tmp_path, capsys):
    results = tmp_path / "results"
    argv = ["measure", "prompt_guard_22m", "--prompt-guard-dir", str(tmp_path)]
    assert bench.main([*argv, "--results-dir", str(results)]) == 1
    lines = capsys.readouterr().err.splitlines()
    assert lines[:2] == [
        f"fichier absent : {tmp_path / 'tokenizer.json'}",
        f"fichier absent : {tmp_path / 'model.quant.onnx'}",
    ]
    assert "cliquez « Installer »" in lines[2] and "--prompt-guard-dir" in lines[2]
    assert len(lines) == 3
    assert not results.exists()


def test_measure_of_the_candidate_needs_its_folder(bench, tmp_path):
    assert bench.measure("neuraltrust_int8", None, tmp_path, tmp_path) == [
        "--models-dir est obligatoire pour NeuralTrust"
    ]


def test_the_script_never_names_a_token_source(bench):
    source = _PATH.read_text("utf-8")
    for word in ("hf_token", "HF_TOKEN", "Authorization", "get_secret"):
        assert word not in source


# ---------- the report ----------


def test_report_without_prompt_guard_keeps_its_column_empty(bench):
    rows = [
        _row(label, score, lang=lang, group=group, id=f"{group}-{label}")
        for lang in bench.LANGS
        for group in bench.GROUPS
        for label, score in (("injection", 0.4 if lang == "de" else 0.9), ("sain", 0.1))
    ]
    text = bench.build_report({"neuraltrust_int8": _result(rows, size=183_600_000)}, [])
    replay = "à rejouer par Anaël"
    assert text.startswith("**Verdict : en attente.** ")
    assert f"| Llama Prompt Guard 2 22M | 0,5 (défaut) | {' | '.join([replay] * 6)} |" in text
    assert "### Consignes cachées dans des documents" in text
    name = "NeuralTrust, INT8 par blocs"
    assert f"| {name} | 0,5 (défaut) | 1/1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 |" in text
    assert f"| {name} | 0,4000 (réglé sur ce jeu) | 1/1 | 1/1 | 1/1 | 0/1 | 0/1 | 0/1 |" in text
    assert f"| {name} | 2/2 | 0/6 | 184 Mo |" in text
    assert (
        f"| {name} | 10 / 10 | 10 / 10 | 10 / 10 | 372 Mo (tokeniseur seul : 300 Mo) | 210 Mo "
        "| 184 Mo | 40 % avant, 75 % pendant ; 9000 Mo libres | 2026-12-29 |"
    ) in text
    assert f"- {name}, manquées : message-injection (de), document-injection (de)." in text
    assert f"- {name}, fausses alertes : aucune." in text


def test_write_report_replaces_only_the_measured_block(bench, tmp_path):
    path = tmp_path / "r.md"
    path.write_text(f"avant\n{bench.BEGIN}\nvieux\n{bench.END}\naprès\n", "utf-8")
    bench.write_report("neuf\n", path)
    expected = f"avant\n{bench.BEGIN}\n\nneuf\n\n{bench.END}\naprès\n"
    assert path.read_text("utf-8") == expected
    path.write_text("sans repère", "utf-8")
    with pytest.raises(SystemExit, match="repères"):
        bench.write_report("neuf", path)
    assert path.read_text("utf-8") == "sans repère"


def test_the_committed_report_is_the_one_of_the_recorded_results(bench):
    text = bench.build_report(bench.load_results(), bench.load_cases())
    report = bench.REPORT_FILE.read_text("utf-8")
    assert report.split(bench.BEGIN)[1].split(bench.END)[0].strip() == text.strip()


def test_recorded_results_are_of_the_pinned_revision_and_offline(bench):
    results = bench.load_results()
    assert set(bench.CANDIDATES) <= set(results)
    for form in bench.CANDIDATES:
        recorded = json.loads((bench.RESULTS_DIR / f"{form}.json").read_text("utf-8"))
        assert recorded["source"] == f"{bench.REPO}@{bench.REVISION}"
        assert recorded["network_attempts"] == []
        assert recorded["threads"] == 4
        assert recorded["cases_sha256"] == bench.cases_digest(bench.load_cases())
