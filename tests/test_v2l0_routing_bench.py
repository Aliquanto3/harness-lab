"""L0 routing bench: verdicts computed on built JSON, no network, no model."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_PATH = Path(__file__).resolve().parents[1] / "tools" / "bench" / "v2l0_routing_bench.py"
_spec = importlib.util.spec_from_file_location("v2l0_routing_bench", _PATH)
b = importlib.util.module_from_spec(_spec)
sys.modules["v2l0_routing_bench"] = b
_spec.loader.exec_module(b)


def rows(labels, expected, ms=10, cost=None):
    out = []
    for i, (lab, exp) in enumerate(zip(labels, expected, strict=True)):
        r = {"prompt": f"p{i}", "label": lab, "expected": exp, "ms": ms}
        if cost is not None:
            r["cost_usd"] = cost
        out.append(r)
    return out


def test_prompts_file_is_consistent():
    prompts = b.load_prompts()
    assert len(prompts) == 20
    assert {p["label"] for p in prompts} == {"leger", "fort"}
    assert b.base_rate(prompts) == 0.5


def test_prompt_problems_detected():
    prompts = [{"id": "a", "label": "moyen", "why": ""}] * 3
    problems = b.prompt_problems(prompts)
    assert "20 prompts attendus, 3 trouvés" in problems
    assert "identifiants en double" in problems
    assert "a : étiquette inconnue 'moyen'" in problems
    assert "a : justification manquante" in problems


def test_rule_label_keyword_and_length():
    assert b.rule_label("Quelle est la capitale de la France ?") == "leger"
    assert b.rule_label("Compare ces deux options") == "fort"
    assert b.rule_label("a" * (b.RULE_LENGTH_CHARS + 1)) == "fort"
    assert b.rule_label("a" * b.RULE_LENGTH_CHARS) == "leger"


def test_measure_rule_runs_without_model_and_scores_the_set():
    result = b.measure_rule(b.load_prompts())
    assert result["status"] == "measured"
    assert result["ram_added_mb"] == 0
    assert len(result["rows"]) == 20
    s = b.summarize(result["rows"])
    assert s["errors"] == 0 and s["scored"] == 20
    assert s["agreement"] == s["hits"] / 20


def test_errors_leave_the_denominator():
    r = rows(
        ["leger", "fort", "erreur : boum", "erreur : boum"], ["leger", "fort", "leger", "fort"]
    )
    s = b.summarize(r)
    assert (s["decisions"], s["errors"], s["scored"], s["hits"]) == (4, 2, 2, 2)
    assert s["agreement"] == 1.0


def test_verdict_retained_watch_discarded():
    exp = ["leger", "fort"] * 5
    ok = {"status": "measured", "rows": rows(exp, exp)}
    assert b.verdict("rule", ok)["verdict"] == "retenu (poste de dev, à remesurer)"
    seven = exp[:7] + ["fort" if e == "leger" else "leger" for e in exp[7:]]
    mid = {"status": "measured", "rows": rows(seven, exp)}  # 70 %
    assert b.verdict("rule", mid)["verdict"].startswith("à surveiller")
    coin = {"status": "measured", "rows": rows(["leger"] * 10, exp)}  # 50 % = base rate
    v = b.verdict("rule", coin)
    assert v["verdict"].startswith("écarté") and "taux de base" in v["reason"]


def test_verdict_latency_blocks_a_classifier_but_not_a_judge():
    exp = ["leger", "fort"] * 5
    slow = {"status": "measured", "rows": rows(exp, exp, ms=1500)}
    v = b.verdict("deberta_xsmall", slow)
    assert v["verdict"].startswith("écarté") and "1500.0 ms" in v["reason"]
    assert b.verdict("slm_judge", slow)["verdict"].startswith("référence")


def test_verdict_not_measured_reasons():
    assert b.verdict("api", {"status": "non mesuré", "reason": "non mesuré : pas de clé"}) == {
        "verdict": "non mesuré",
        "reason": "non mesuré : pas de clé",
    }
    allbad = {"status": "measured", "rows": rows(["erreur : x"] * 3, ["leger"] * 3)}
    v = b.verdict("api", allbad)
    assert v["verdict"] == "non mesuré" and v["reason"] == "aucune décision sans erreur"


def test_target_pc_drops_the_dev_suffix():
    exp = ["leger", "fort"] * 5
    res = {"status": "measured", "target_pc": True, "rows": rows(exp, exp)}
    assert b.verdict("rule", res)["verdict"] == "retenu"


def test_recommend_default_when_nothing_retained():
    rec = b.recommend({"rule": {"verdict": "écarté", "reason": "x"}})
    assert (rec["tier"], rec["threshold"], rec["cascade"]) == ("rule", 0.5, False)
    assert "provisoire" in rec["basis"]


def test_recommend_best_retained_and_cascade():
    def v(label, agreement):
        return {"verdict": label, "summary": {"agreement": agreement}}

    rec = b.recommend(
        {
            "rule": v("retenu", 0.85),
            "deberta_xsmall": v("retenu", 0.9),
            "slm_judge": v("référence", 0.95),
            "api": {"verdict": "non mesuré", "reason": "pas de clé"},
        }
    )
    assert rec["tier"] == "deberta_xsmall"
    assert rec["cascade"] is True and "slm_judge" in rec["basis"]
    alone = b.recommend({"rule": v("retenu", 0.85), "api": v("à surveiller", 0.9)})
    assert alone["tier"] == "rule" and alone["cascade"] is False


def test_recommend_tie_prefers_cheaper_tier():
    def v(a):
        return {"verdict": "retenu", "summary": {"agreement": a}}

    assert b.recommend({"rule": v(0.9), "deberta_xsmall": v(0.9)})["tier"] == "rule"


def test_call_cost_and_parse_label():
    price = {"usd_per_mtok_in": 1.0, "usd_per_mtok_out": 5.0}
    assert b.call_cost({"prompt_tokens": 1000, "completion_tokens": 200}, price) == 0.002
    assert b.call_cost({}, price) == 0
    assert b.parse_label(" Léger.") == "leger"
    assert b.parse_label("FORT") == "fort"
    assert b.parse_label("") == "erreur : réponse inattendue"


def fake_post(calls, content="fort", tokens=(1_000_000, 0)):
    def post(model, messages):
        calls.append(model)
        return {
            "content": content,
            "usage": {"prompt_tokens": tokens[0], "completion_tokens": tokens[1]},
        }

    return post


def test_cloud_run_journals_each_call_and_stops_at_cumulative_ceiling(tmp_path):
    ledger = tmp_path / "l.jsonl"
    prompts = b.load_prompts()
    calls: list = []
    # judge_cloud: 1 $ per million input tokens -> 1 $ per call; ceiling 2.0 -> 2 calls
    out = b.run_cloud("judge_cloud", prompts, fake_post(calls), ledger=ledger, ceiling=2.0)
    assert len(calls) == 2 and len(out["rows"]) == 2
    assert out["stopped_at_ceiling"].startswith("plafond de 2.0 $ atteint")
    assert len(ledger.read_text("utf-8").splitlines()) == 2
    assert b.ledger_total(ledger) == 2.0
    # second invocation: the ledger is read again, nothing more is spent
    more: list = []
    again = b.run_cloud("judge_cloud", prompts, fake_post(more), ledger=ledger, ceiling=2.0)
    assert more == [] and again["rows"] == [] and again["status"] == "non mesuré"
    assert b.ledger_total(ledger) == 2.0


def test_cloud_error_row_is_kept_and_not_scored(tmp_path):
    def boom(model, messages):
        raise RuntimeError("503")

    out = b.run_cloud("api", b.load_prompts()[:2], boom, ledger=tmp_path / "l.jsonl")
    assert [r["label"][:8] for r in out["rows"]] == ["erreur :", "erreur :"]
    assert b.summarize(out["rows"])["scored"] == 0
    assert out["prices_verified"] is False


def test_local_preconditions(tmp_path):
    assert "RAM libre 1000 Mo" in b.local_preconditions("slm_judge", tmp_path, 1000)
    assert b.local_preconditions("slm_judge", tmp_path, None).startswith("RAM libre None")
    assert b.local_preconditions("deberta_xsmall", tmp_path, 8000) == "modèle absent du disque"
    snap = fake_deberta(tmp_path, files=b.DEBERTA_FILES[:1])  # partial download: still absent
    assert b.local_preconditions("deberta_xsmall", tmp_path, 8000) == "modèle absent du disque"
    fake_deberta(tmp_path)
    assert snap.is_dir() and b.local_preconditions("deberta_xsmall", tmp_path, 8000) is None


def fake_deberta(models_dir, files=None):
    snap = (
        models_dir / "hf" / "models--MoritzLaurer--deberta-v3-xsmall-zeroshot-v1.1-all-33"
        / "snapshots" / "abc"
    )  # fmt: skip
    for f in files or b.DEBERTA_FILES:
        (snap / f).parent.mkdir(parents=True, exist_ok=True)
        (snap / f).write_text("x", "utf-8")
    return snap


def test_measure_local_replay_message_without_model(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "free_ram_mb", lambda: 8000)
    res = b.measure_local("deberta_xsmall", tmp_path, None, download=False)
    assert res["status"] == "à rejouer"
    assert "modèle absent du disque" in res["reason"]
    assert "--download" in res["reason"] and "\\" not in res["reason"]
    assert res["repo_commit"] is None or len(res["repo_commit"]) == 40
    assert len(res["bench_sha256"]) == 64 and len(res["prompts_sha256"]) == 64


def child_stdout(prompts, label="fort", attempts=()):
    rows = [
        {"prompt": f"l0.{i}", "task": "cost", "label": label, "expected": p["label"], "ms": 12.0}
        for i, p in enumerate(prompts)
    ]
    raw = {
        "rows": rows,
        "rss_added_mb": 300,
        "rss_peak_mb": 2300,
        "versions": {"onnxruntime": "1.30.0"},
        "revisions": {"MoritzLaurer/deberta-v3-xsmall-zeroshot-v1.1-all-33": "abc"},
        "slm": "C:/Users/x/models/slm.gguf",
        "attempts": [list(a) for a in attempts],
    }
    return "log\n" + json.dumps(raw)


def test_measure_local_downloads_then_runs_child_without_any_key(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "free_ram_mb", lambda: 8000)
    monkeypatch.setenv(b.KEY_ENV, "sk-secret")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-other")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy:3128")
    prompts = b.load_prompts()
    fetched, seen = [], {}

    def downloader(tier, models_dir):
        fetched.append(tier)
        fake_deberta(models_dir)
        return {"revisions": {"r": "abc"}, "errors": {}}

    def runner(argv, env):
        seen.update(argv=argv, env=env)
        return 0, child_stdout(prompts, attempts=[("connect", "127.0.0.1")]), ""

    res = b.measure_local(
        "deberta_xsmall",
        tmp_path,
        None,
        download=True,
        resolver=lambda arg: (tmp_path / "slm.gguf", None),
        downloader=downloader,
        runner=runner,
    )
    assert fetched == ["deberta_xsmall"]
    env = seen["env"]
    assert b.KEY_ENV not in env and "ANTHROPIC_API_KEY" not in env
    assert "HTTPS_PROXY" not in env and env["HF_HUB_OFFLINE"] == "1"
    assert seen["argv"][-1] == str(tmp_path / "slm.gguf")
    assert res["status"] == "measured" and res["network_hosts"] == []
    assert [r["prompt"] for r in res["rows"]][:2] == ["p01", "p02"]
    assert res["slm_file"] == "slm.gguf" and res["revisions"]
    v = b.verdict("deberta_xsmall", res)
    assert v["verdict"].startswith("écarté") and "taux de base" in v["reason"]  # all "fort"


def test_measure_local_without_slm_says_how_to_pass_it(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "free_ram_mb", lambda: 8000)
    res = b.measure_local(
        "slm_judge",
        tmp_path,
        None,
        download=False,
        resolver=lambda arg: (None, "Aucun GGUF de SLM dans X"),
        runner=lambda argv, env: pytest.fail("child without SLM"),
    )
    assert res["status"] == "à rejouer" and "--slm" in res["reason"]


def test_measure_local_network_attempt_discards_the_tier(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "free_ram_mb", lambda: 8000)
    prompts = b.load_prompts()
    stdout = child_stdout(prompts, attempts=[("connect", "huggingface.co")])
    # the child answers the expected label everywhere: only the network attempt can discard it
    raw = json.loads(stdout.splitlines()[-1])
    for r, p in zip(raw["rows"], prompts, strict=True):
        r["label"] = p["label"]
    res = b.measure_local(
        "slm_judge",
        tmp_path,
        None,
        download=False,
        resolver=lambda arg: (tmp_path / "slm.gguf", None),
        runner=lambda argv, env: (0, json.dumps(raw), ""),
    )
    assert res["network_hosts"] == ["huggingface.co"]
    v = b.verdict("slm_judge", res)
    assert v["verdict"].startswith("écarté") and "hors ligne" in v["reason"]


def test_verdict_blocking_criteria():
    exp = ["leger", "fort"] * 5
    good = {"status": "measured", "rows": rows(exp, exp), "revisions": {"r": "abc"}}
    assert b.verdict("deberta_xsmall", good)["verdict"].startswith("retenu")
    spike = dict(good, rows=rows(exp, exp)[:-1] + [dict(rows(exp, exp)[-1], ms=3500)])
    v = b.verdict("deberta_xsmall", spike)
    assert v["verdict"].startswith("écarté") and "maximale" in v["reason"]
    heavy = dict(good, rss_peak_mb=4200)
    assert "RAM" in b.verdict("slm_judge", heavy)["reason"]
    unpinned = dict(good, revisions=None)
    assert b.verdict("deberta_xsmall", unpinned)["verdict"].startswith("à surveiller")
    cloud = {"status": "measured", "rows": rows(exp, exp, cost=0.001)}
    v = b.verdict("api", cloud)
    assert v["verdict"].startswith("à surveiller") and "fournisseur" in v["reason"]
    assert "optimiste" in b.verdict("rule", good)["reason"]


def test_files_never_overwritten_and_report_survives_bad_rows(tmp_path):
    exp = ["leger", "fort"] * 5
    p1 = b.write_result({"tier": "rule", "status": "measured", "rows": rows(exp, exp)}, tmp_path)
    p2 = b.write_result({"tier": "rule", "status": "measured", "rows": rows(exp, exp)}, tmp_path)
    assert p1 != p2 and p1.exists() and p2.exists()
    b.write_result(
        {
            "tier": "api",
            "status": "measured",
            "model": "m",
            "rows": rows(["erreur"] * 20, exp * 2, cost=0.1),
        },
        tmp_path,
    )
    (tmp_path / "broken.json").write_text("{", "utf-8")
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text("".join('{"cost_usd": 0.1}\n' for _ in range(25)), "utf-8")
    text = b.build_report(b.load_prompts(), b.latest_results(tmp_path), "2026-12-20", ledger=ledger)
    assert "## Ce qu'Anaël doit faire" in text
    assert text.index("Ce qu'Anaël") < text.index("## Verdicts")
    assert "20 appel(s) payant(s) réellement faits, 20 sans étiquette" in text
    assert "non mesuré : pas de clé" in text  # judge_cloud: no file, cloud
    assert "Journal : 25 appel(s) payant(s), 20 dans les relevés" in text
    assert "5 appel(s) sans relevé retenu" in text
    assert "illisibles, ignorés : broken.json" in text


def test_latest_results_keeps_a_measure_over_a_newer_failure(tmp_path):
    exp = ["leger", "fort"] * 5
    b.write_result({"tier": "rule", "status": "measured", "rows": rows(exp, exp)}, tmp_path)
    b.write_result({"tier": "rule", "status": "erreur", "reason": "x"}, tmp_path)
    b.write_result({"tier": "slm_judge", "status": "à rejouer", "reason": "y"}, tmp_path)
    found = b.latest_results(tmp_path)
    assert found["rule"]["status"] == "measured"
    assert found["rule"]["_newer_unmeasured"].startswith("rule-")
    assert found["slm_judge"]["status"] == "à rejouer"


def test_unreadable_ledger_line_blocks_spending(tmp_path):
    ledger = tmp_path / "l.jsonl"
    ledger.write_text('{"cost_usd": 0.5}\n{tronqué\n', "utf-8")
    assert b.ledger_read(ledger) == (0.5, 1, 1)
    calls: list = []
    out = b.run_cloud("api", b.load_prompts(), fake_post(calls), ledger=ledger)
    assert calls == [] and "illisible" in out["stopped_at_ceiling"]


def test_reported_cost_wins_over_configured_prices():
    price = {"usd_per_mtok_in": 1.0, "usd_per_mtok_out": 5.0}
    usage = {"prompt_tokens": 1000, "completion_tokens": 0, "cost": 4.75e-06}
    assert b.call_cost(usage, price) == 4.75e-06


def test_cloud_command_without_spend_flag_makes_no_call(tmp_path, monkeypatch):
    monkeypatch.setenv(b.KEY_ENV, "sk-fake")
    monkeypatch.setattr(
        b, "openrouter_post", lambda key: pytest.fail("network call without --spend")
    )
    assert b.main(["--out-dir", str(tmp_path), "cloud", "api"]) == 0
    data = json.loads(next(tmp_path.glob("api-*.json")).read_text("utf-8"))
    assert data["status"] == "non mesuré" and "--spend" in data["reason"]


def test_cloud_command_without_key_makes_no_call(tmp_path, monkeypatch):
    monkeypatch.delenv(b.KEY_ENV, raising=False)
    monkeypatch.setattr(b, "openrouter_post", lambda key: pytest.fail("network call"))
    assert b.main(["--out-dir", str(tmp_path), "cloud", "judge_cloud", "--spend"]) == 0
    data = json.loads(next(tmp_path.glob("judge_cloud-*.json")).read_text("utf-8"))
    assert data["reason"] == "non mesuré : pas de clé"


def test_replay_commands_are_single_line_powershell():
    for tier in ("deberta_xsmall", "slm_judge"):
        cmd = b.replay_command(tier)
        assert "\n" not in cmd and "\\" not in cmd and cmd.startswith("uv run")
