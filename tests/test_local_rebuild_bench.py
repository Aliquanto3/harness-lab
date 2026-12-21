"""Q10 bench (`tools/bench/local_rebuild_bench.py`): the pure logic and the workshop's `RebuildRun`
driven by a fake generator. No model, no network; the work folders are real temporary folders."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

_PATH = Path(__file__).resolve().parents[1] / "tools" / "bench" / "local_rebuild_bench.py"
WHEN = datetime(2026, 12, 21, 9, 30, 0)


@pytest.fixture(scope="module")
def bench():
    spec = importlib.util.spec_from_file_location("local_rebuild_bench", _PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def make_run(bench, structure, size, seconds, *, calls=4, status="ok", **kw):
    return bench.Run(
        structure=structure,
        size=size,
        status=status,
        seconds=seconds,
        calls=calls,
        call_seconds=seconds,
        **kw,
    )


def runs_with(bench, slowest_by_size, status_for=None):
    """Four structures per size; `wiki` takes `slowest_by_size[size]`, the others half."""
    out = []
    for size, seconds in slowest_by_size.items():
        for structure in bench.STRUCTURES:
            value = seconds if structure == "wiki" else seconds / 2
            status = (status_for or {}).get((structure, size), "ok")
            out.append(make_run(bench, structure, size, value, status=status))
    return out


# ---------- the bound ----------


def test_bound_is_the_largest_size_whose_slowest_structure_fits(bench):
    v = bench.verdict(runs_with(bench, {2000: 30.0, 5000: 110.0, 10000: 400.0}), 120.0)
    assert v.max_chars == 5000
    assert v.slowest == {2000: 30.0, 5000: 110.0, 10000: 400.0}


def test_the_objective_is_inclusive_and_parametrable(bench):
    runs = runs_with(bench, {2000: 60.0, 5000: 120.0})
    assert bench.verdict(runs, 120.0).max_chars == 5000
    assert bench.verdict(runs, 119.9).max_chars == 2000


def test_a_slow_structure_other_than_wiki_decides(bench):
    runs = runs_with(bench, {2000: 10.0, 5000: 10.0})
    runs.append(make_run(bench, "graph", 5000, 300.0))  # graph is slower than wiki at 5000
    assert bench.verdict(runs, 120.0).max_chars == 2000


def test_no_size_fits_means_the_live_build_is_unavailable(bench):
    runs = runs_with(bench, {2000: 200.0, 5000: 500.0, 10000: 900.0})
    v = bench.verdict(runs, 120.0)
    assert v.max_chars is None
    report = bench.render_report(
        runs,
        v,
        measured=True,
        when=WHEN,
        model="m",
        sizes=(2000, 5000, 10000),
        commands=["cmd"],
        json_name="x.json",
    )
    assert "construction locale « en direct » est indisponible" in report
    assert "aucune taille ne tient dans 120 s" in report
    assert "live_rebuild_max_chars = 0" in report
    assert "`live_rebuild_max_chars` =" not in report


def test_a_size_with_an_errored_structure_is_not_judged(bench):
    runs = runs_with(bench, {2000: 10.0, 5000: 20.0}, {("graph", 5000): "error"})
    v = bench.verdict(runs, 120.0)
    assert v.incomplete == {5000: ["graph"]}
    assert v.max_chars == 2000  # 5000 is not claimed from three structures out of four


def test_everything_in_error_gives_no_bound_and_no_unavailable_claim(bench):
    runs = runs_with(bench, {2000: 10.0}, {(s, 2000): "error" for s in bench.STRUCTURES})
    v = bench.verdict(runs, 120.0)
    assert v.max_chars is None and v.slowest == {}
    report = bench.render_report(
        runs, v, measured=True, when=WHEN, model="m", sizes=(2000,), commands=[], json_name="j"
    )
    assert "pas de borne" in report and "indisponible" not in report
    assert "live_rebuild_max_chars =" not in report


# ---------- the durations per call, the errors out of the denominators ----------


def test_seconds_per_call_by_target_ignore_errored_runs(bench):
    runs = [
        make_run(bench, "wiki", 2000, 10.0, calls=5),  # 2 s per call
        make_run(bench, "wiki", 5000, 30.0, calls=10),  # 3 s per call
        make_run(bench, "wiki", 5000, 999.0, calls=1, status="error"),
    ]
    v = bench.verdict(runs, 120.0)
    assert v.s_per_call == {"wiki": pytest.approx(40.0 / 15)}
    assert "graph" not in v.s_per_call


def test_the_unreadable_share_leaves_errored_runs_out_of_the_denominator(bench):
    ok = make_run(bench, "graph", 2000, 5.0, unreadable=1, readable_checked=4)
    other = make_run(bench, "graph", 2000, 5.0, unreadable=1, readable_checked=4)
    broken = make_run(bench, "graph", 2000, 5.0, status="error", unreadable=4, readable_checked=4)
    cell = bench.group([ok, other, broken])[("graph", 2000)]
    assert cell.unreadable_share == pytest.approx(2 / 8)
    assert (cell.errors, len(cell.runs)) == (1, 3)
    assert bench.group([broken])[("graph", 2000)].unreadable_share is None


def test_sample_text_cuts_between_paragraphs_under_the_size(bench):
    text = bench.sample_text(["aaaa\n\nbbbb\n\ncccc", "dddd"], 12)
    assert text == "aaaa\n\nbbbb"
    assert bench.sample_text(["x" * 50], 20) == "x" * 20


# ---------- RebuildRun with a fake generator ----------


@pytest.fixture
def texts(bench):
    return bench.exemplia_texts()


def test_run_cell_counts_calls_tokens_and_unreadable_answers(bench, texts, tmp_path):
    clock = bench.FakeClock()
    fake = bench.FakeGenerator(clock, seconds=2.0, unreadable_every=2)
    text = bench.sample_text(texts, 5000)
    run, label = bench.run_cell("graph", text, fake, clock=clock, work_dir=tmp_path / "g")
    assert label == "faux-generateur"
    assert run.size == len(text) <= 5000
    assert run.calls == fake.n >= 4
    assert run.call_seconds == pytest.approx(2.0 * run.calls)
    assert run.seconds == pytest.approx(2.0 * run.calls)
    assert run.input_tokens > 0 and run.output_tokens > 0
    # only the extraction calls are checked by `parse_extraction`; every second answer is empty
    assert 0 < run.readable_checked < run.calls
    assert 0 < run.unreadable <= run.readable_checked
    assert run.status == "ok"
    assert list((tmp_path / "g").iterdir())  # written to the work folder, nowhere else


@pytest.mark.parametrize("structure", ["wiki", "pageindex", "graph", "raptor"])
def test_every_structure_builds_on_the_work_copy(bench, texts, tmp_path, structure):
    clock = bench.FakeClock()
    run, _ = bench.run_cell(
        structure,
        bench.sample_text(texts, 2000),
        bench.FakeGenerator(clock),
        clock=clock,
        work_dir=tmp_path / structure,
    )
    assert run.status == "ok", run.error
    assert run.calls >= 1 and run.s_per_call == pytest.approx(1.0)
    assert run.unreadable == 0


def test_a_failing_engine_call_makes_an_errored_run(bench, texts, tmp_path):
    clock = bench.FakeClock()
    fake = bench.FakeGenerator(clock, fail_on={1})
    run, _ = bench.run_cell(
        "pageindex", bench.sample_text(texts, 2000), fake, clock=clock, work_dir=tmp_path / "e"
    )
    assert run.status == "error"
    assert "en erreur" in run.error


def test_the_default_lab_folder_is_never_written(bench, texts, tmp_path, monkeypatch):
    from harness_lab import config

    lab = tmp_path / "lab"
    monkeypatch.setattr(config, "rag_lab_dir", lambda: lab)
    clock = bench.FakeClock()
    bench.run_cell(
        "wiki",
        bench.sample_text(texts, 2000),
        bench.FakeGenerator(clock),
        clock=clock,
        work_dir=tmp_path / "w",
    )
    assert not lab.exists()


# ---------- the report and the files ----------


def report_for(bench, runs, measured=True):
    v = bench.verdict(runs, 120.0)
    return bench.render_report(
        runs,
        v,
        measured=measured,
        when=WHEN,
        model="Qwen3.5-2B (test)",
        sizes=(2000, 5000, 10000),
        commands=["uv run python tools/bench/x.py run"],
        json_name="banc.json",
    )


def test_the_report_has_a_row_per_structure_and_size_with_every_column(bench):
    runs = runs_with(bench, {2000: 30.0, 5000: 110.0, 10000: 400.0})
    runs[0].peak_rss_mb = 1500
    runs[0].input_tokens, runs[0].output_tokens = 1234, 56
    text = report_for(bench, runs)
    assert "Statut : **mesuré**" in text and "2026-12-21 09:30" in text
    assert "Modèle : Qwen3.5-2B (test)" in text
    header = next(line for line in text.splitlines() if line.startswith("| Structure"))
    for column in (
        "s / appel",
        "Tokens entrée",
        "Tokens sortie",
        "Pic RSS",
        "Illisibles",
        "erreur",
    ):
        assert column in header
    rows = [
        line
        for line in text.splitlines()
        if line.startswith(("| LLM Wiki", "| Arbre", "| Graphe", "| RAPTOR"))
    ]
    assert len(rows) == 12
    wiki_2000 = next(r for r in rows if r.startswith("| LLM Wiki | 2000"))
    assert "| 1234 | 56 | 1500 |" in wiki_2000 and "0 / 1" in wiki_2000
    assert "`live_rebuild_max_chars` = 5000" in text
    assert "```toml\n[user_docs]\nlive_rebuild_max_chars = 5000\n" in text
    assert "[user_docs.local_rebuild_s_per_call]\nwiki = 45.0\n" in text
    assert "n'écrit pas `harness-lab.toml`" in text


def test_the_replay_commands_come_first_and_run_in_powershell(bench):
    from harness_lab import config

    commands = bench.commands_for(120.0, 8192)
    assert commands, "at least one command to replay"
    for command in commands:
        assert "\\\n" not in command and "\n" not in command  # one line, no continuation
        # a new temporary data folder per launch, never the user's
        assert "$env:HARNESS_LAB_DATA_DIR = Join-Path $env:TEMP (" in command
        assert "Remove-Item Env:OPENROUTER_API_KEY" in command
        assert "uv run python tools/bench/local_rebuild_bench.py" in command
    run = commands[0]
    assert f"\\HarnessLab\\models\\{config.DEFAULT_MODEL_FILE}" in run  # the default local model
    assert "--window 8192 --objective-s 120" in run
    text = report_for(bench, runs_with(bench, {2000: 1.0}))
    assert text.index("## À rejouer par Anaël") < text.index("## Structure × taille")


def test_a_template_report_is_marked_and_decides_nothing(bench):
    runs = runs_with(bench, {2000: 1.0, 5000: 2.0, 10000: 3.0})
    text = report_for(bench, runs, measured=False)
    assert bench.TEMPLATE_MARK in text
    assert "Statut : **mesuré**" not in text
    assert "aucune valeur à coller" in text
    assert "live_rebuild_max_chars =" not in text


def test_the_raw_results_never_overwrite_an_earlier_file(bench, tmp_path):
    first = bench.write_json(tmp_path, WHEN, {"n": 1})
    second = bench.write_json(tmp_path, WHEN, {"n": 2})  # same second
    assert first != second
    assert json.loads(first.read_text(encoding="utf-8")) == {"n": 1}
    assert json.loads(second.read_text(encoding="utf-8")) == {"n": 2}
    assert first.name == "banc-structures-locales-20261221T093000.json"


def test_a_measured_report_is_archived_and_never_replaced_by_a_template(bench, tmp_path):
    path = tmp_path / "banc.md"
    bench.write_report(path, "mesuré A", measured=True, when=WHEN)
    # a template does not replace a measured report: it goes beside it
    beside = bench.write_report(path, bench.TEMPLATE_MARK, measured=False, when=WHEN)
    assert path.read_text(encoding="utf-8") == "mesuré A" and beside.name == "banc.gabarit.md"
    # a new measured report archives the old one under its date
    bench.write_report(path, "mesuré B", measured=True, when=WHEN)
    assert path.read_text(encoding="utf-8") == "mesuré B"
    archived = [p for p in tmp_path.glob("banc.*.md") if p.name != "banc.gabarit.md"]
    assert [p.read_text(encoding="utf-8") for p in archived] == ["mesuré A"]
    # a template over a template is replaced
    template = tmp_path / "t.md"
    bench.write_report(template, bench.TEMPLATE_MARK + " 1", measured=False, when=WHEN)
    bench.write_report(template, bench.TEMPLATE_MARK + " 2", measured=False, when=WHEN)
    assert template.read_text(encoding="utf-8").endswith(" 2")


def test_the_script_never_writes_harness_lab_toml(bench):
    source = _PATH.read_text(encoding="utf-8")
    assert 'harness-lab.toml"' not in source.replace("`harness-lab.toml`", "")


# ---------- the command line, the data folder, one process per structure ----------


def test_answers_cut_at_the_reserve_are_counted_apart(bench, texts, tmp_path):
    from dataclasses import replace

    clock = bench.FakeClock()
    fake = bench.FakeGenerator(clock)
    run, _ = bench.run_cell(
        "pageindex",
        bench.sample_text(texts, 2000),
        lambda ask: replace(fake(ask), status="limit"),
        clock=clock,
        work_dir=tmp_path / "cut",
    )
    assert run.status == "ok" and run.truncated == run.calls >= 1
    cell = bench.group([run])[("pageindex", run.size)]
    assert cell.truncated_share == pytest.approx(1.0)
    text = report_for(bench, [run])
    row = next(line for line in text.splitlines() if line.startswith("| Arbre PageIndex"))
    assert "| 100 % | 0 / 1 |" in row
    assert "Coupées" in next(line for line in text.splitlines() if line.startswith("| Structure"))


def test_fake_mode_creates_the_missing_data_folder_and_writes_a_template(
    bench, tmp_path, monkeypatch
):
    data = tmp_path / "absent" / "data"  # nobody created it: the replayed command's case
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(data))
    monkeypatch.setenv("OPENROUTER_API_KEY", "must-not-be-read")
    results, report = tmp_path / "campagne", tmp_path / "banc.md"
    code = bench.main(
        ["fake", "--sizes", "2000", "--results-dir", str(results), "--report", str(report)]
    )
    assert code == 0 and data.is_dir()
    assert "OPENROUTER_API_KEY" not in os.environ
    [raw] = list(results.glob("banc-structures-locales-*.json"))
    payload = json.loads(raw.read_text(encoding="utf-8"))
    assert payload["measured"] is False
    assert payload["live_rebuild_max_chars"] is None and payload["s_per_call"] is None
    assert payload["window"] == 4096  # `[context] window` of harness-lab.toml
    assert len(payload["runs"]) == 4
    text = report.read_text(encoding="utf-8")
    assert bench.TEMPLATE_MARK in text and "Fenêtre de contexte : 4096 tokens" in text


def test_the_window_option_reaches_the_report(bench, tmp_path, monkeypatch):
    monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(tmp_path / "data"))
    report = tmp_path / "banc.md"
    args = ["fake", "--structures", "wiki", "--sizes", "2000", "--window", "8192"]
    args += ["--results-dir", str(tmp_path / "r"), "--report", str(report)]
    assert bench.main(args) == 0
    text = report.read_text(encoding="utf-8")
    assert "Fenêtre de contexte : 8192 tokens" in text and "--window 8192" in text
    assert bench.main(["fake", "--window", "512", "--report", str(report)]) == 2


def test_the_user_real_data_folder_is_refused(bench, tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    real = bench._user_data_dirs()[0]
    for folder in (real, real / "sous-dossier"):
        monkeypatch.setenv("HARNESS_LAB_DATA_DIR", str(folder))
        with pytest.raises(ValueError, match="dossier de données réel"):
            bench._ensure_temp_data_dir()
        assert bench.main(["fake", "--report", str(tmp_path / "r.md")]) == 2
    assert not real.exists()


def _fake_child(bench, *, crash_after=None):
    """Stands in for the child process (the `subprocess` frontier): writes to `--json-out` the
    runs a child would write, or only the first `crash_after` ones and exits with code 1."""
    calls = []

    def runner(command, check):
        calls.append(command)
        structure = command[command.index("--structures") + 1]
        out = Path(command[command.index("--json-out") + 1])
        sizes = command[command.index("--sizes") + 1 : command.index("--repeats")]
        texts = bench.exemplia_texts()
        runs = [
            bench.Run(
                structure,
                len(bench.sample_text(texts, int(s))),
                "ok",
                seconds=2.0,
                calls=2,
                call_seconds=2.0,
                peak_rss_mb=1500,
            )
            for s in sizes
        ]
        if crash_after is not None:
            runs = runs[:crash_after]
        payload = {"model": "m.gguf (1.28 Go)", "runs": [bench._record(r) for r in runs]}
        out.write_text(json.dumps(payload), encoding="utf-8")
        return subprocess.CompletedProcess(command, 0 if crash_after is None else 1)

    return runner, calls


def test_each_structure_runs_in_its_own_process(bench, tmp_path):
    runner, calls = _fake_child(bench)
    runs, model = bench.measure_per_process(
        Path("m.gguf"),
        ("wiki", "graph"),
        (2000, 5000),
        repeats=1,
        window=4096,
        results_dir=tmp_path / "campagne",
        when=WHEN,
        runner=runner,
    )
    assert [c[c.index("--structures") + 1] for c in calls] == ["wiki", "graph"]
    assert all(c[c.index("--window") + 1] == "4096" for c in calls)
    assert model == "m.gguf (1.28 Go)"
    assert [(r.structure, r.status) for r in runs] == [("wiki", "ok")] * 2 + [("graph", "ok")] * 2
    names = sorted(p.name for p in (tmp_path / "campagne").iterdir())
    assert names == [
        "banc-structures-locales-20261221T093000-graph.json",
        "banc-structures-locales-20261221T093000-wiki.json",
    ]


def test_a_crashed_structure_process_keeps_its_runs_and_errs_the_rest(bench, tmp_path):
    runner, _ = _fake_child(bench, crash_after=1)
    runs, _ = bench.measure_per_process(
        Path("m.gguf"),
        ("raptor",),
        (2000, 10000),
        repeats=1,
        window=4096,
        results_dir=tmp_path / "c",
        when=WHEN,
        runner=runner,
    )
    assert [r.status for r in runs] == ["ok", "error"]
    assert "code 1" in runs[1].error
    assert runs[0].size <= 2000 < runs[1].size <= 10000  # the real size, same cell as the others
    assert bench.verdict(runs, 120.0, ("raptor",)).incomplete == {runs[1].size: ["raptor"]}


class _FakeLlama:
    """Stands in for `llama_cpp.Llama` (the external engine): the GGUF's metadata and the
    completions asked, answered as a reply cut at the reserve."""

    template = (Path(__file__).parent / "fixtures" / "qwen3_5_chat_template.jinja").read_text(
        encoding="utf-8"
    )

    def __init__(self, model_path, n_ctx, verbose):
        self.n_ctx = n_ctx
        self.metadata = {"tokenizer.chat_template": self.template}
        self.prompts = []

    def create_completion(self, prompt, max_tokens, temperature):
        self.prompts.append(prompt)
        return {
            "choices": [{"text": "Résumé.", "finish_reason": "length"}],
            "usage": {"prompt_tokens": 120, "completion_tokens": max_tokens},
        }


def test_the_local_model_is_asked_without_reasoning_as_the_workshop_asks(
    bench, tmp_path, monkeypatch
):
    from harness_lab.context.render import render_template
    from harness_lab.rag.lab import GenerationAsk

    fake = type(sys)("llama_cpp")
    fake.Llama = _FakeLlama
    monkeypatch.setitem(sys.modules, "llama_cpp", fake)
    gguf = tmp_path / "m.gguf"
    gguf.write_bytes(b"x")
    generator = bench.LocalGenerator(gguf, 8192)
    assert generator.llm.n_ctx == 8192
    ask = GenerationAsk(
        "Texte.", "Résume.", "s1", lambda *_: None, lambda: False, instruction="Résume le texte."
    )
    got = generator(ask)
    [prompt] = generator.llm.prompts
    messages = [
        {"role": "system", "content": "Résume le texte."},
        {"role": "user", "content": "Texte.\n\nRésume."},
    ]
    # the workshop's rendering of a short task, its reasoning block left empty
    assert prompt.endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n")
    assert prompt == render_template(
        _FakeLlama.template, messages, add_generation_prompt=True, enable_thinking=False
    )
    assert (got.status, got.answer_text, got.window, got.prompt_tokens) == (
        "limit",
        "Résumé.",
        8192,
        120,
    )
