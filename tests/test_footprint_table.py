"""U5: the « coût et empreinte » figures, from the session to the shared table.

The session's totals come from real calls (a fake Gemini through the real EcoLogits, the fake
local engine without CodeCarbon); the table is the page's own module (`footprint-table.js`), run
in node on a bare document with the shipped texts.
"""

# ruff: noqa: E501  (the lines of JavaScript run in node)
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from fake_engine import FakeEngine, booted_session
from test_cloud import GEMINI_TEXT, GeminiProvider, _cloud_session, _of, _turn

from harness_lab import config, greenops
from harness_lab.greenops import Impact
from harness_lab.messages import Message
from harness_lab.models.cloud_base import CallCost, record_spend, session_spend
from harness_lab.trace.catalog import (
    ConsumptionUpdatedPayload,
    ModelCallEndedPayload,
    TurnEndedPayload,
)
from harness_lab.ui_texts import load_ui_texts
from harness_lab.web.app import STATIC_DIR

needs_node = pytest.mark.skipif(
    not shutil.which("node") and not os.environ.get("CI"), reason="node indisponible sur ce poste"
)
PAGES = ("index", "llm", "rag", "mcp", "security", "evaluation", "diagnostic")
CLOUD = Impact("ecologits", None, 1.0, 3.0, 0.2, 0.6, 0.001, 0.002)
LOCAL = Impact("codecarbon", None, 0.5, 0.5, 0.02, 0.02)
MISSING = Impact("codecarbon", greenops.missing_fr())

# ---------- the session ----------


def test_the_water_of_a_cloud_call_is_ecologits_wcf_in_litres_and_leaves_manufacturing_out():
    entry = config.load_config().cloud_model("gemini")
    declared = entry.impacts
    result = greenops._llm_impacts()(declared.provider, declared.model, 1000, 5.0, None)

    impact = greenops.cloud_impacts(entry, 1000, 5.0)

    assert result.wcf.unit == "L"  # the unit the screen writes: EcoLogits' own
    assert result.usage.wcf == result.wcf and not hasattr(result.embodied, "wcf")
    assert (impact.water_l_min, impact.water_l_max) == (
        pytest.approx(result.wcf.value.min),
        pytest.approx(result.wcf.value.max),
    )
    assert 0 < impact.water_l_min < impact.water_l_max < 0.1


@pytest.mark.parametrize("wcf", [None, SimpleNamespace(unit="m3", value=1.0)])
def test_a_water_absent_or_in_another_unit_is_not_shown(monkeypatch, wcf):
    entry = config.load_config().cloud_model("gemini")
    result = SimpleNamespace(
        errors=[],
        warnings=[],
        energy=SimpleNamespace(value=0.001),
        gwp=SimpleNamespace(value=0.0002),
        wcf=wcf,
    )
    monkeypatch.setattr(greenops, "_llm_impacts", lambda: lambda *args: result)

    impact = greenops.cloud_impacts(entry, 1000, 5.0)

    assert impact.estimated and impact.water_l_min is None
    assert "water_l_min" not in impact.fields() and impact.fields()["energy_wh_max"] == 1.0


def test_cloud_and_local_are_summed_apart_and_an_unmeasured_call_is_never_a_zero():
    record_spend(None, 1.0, impact=CLOUD, hosting="network", duration_ms=1000)
    record_spend(None, 1.0, impact=CLOUD, hosting="network", duration_ms=500)
    record_spend(None, 1.0, impact=LOCAL, hosting="local", duration_ms=2000)
    spend = record_spend(None, 1.0, impact=MISSING, hosting="local", duration_ms=3000)

    ConsumptionUpdatedPayload.model_validate(spend)
    network, local = spend["footprint"]["network"], spend["footprint"]["local"]
    assert network == {
        "calls": 2,
        "measured": 2,
        "water_measured": 2,
        "duration_ms": 1500,
        "energy_wh_min": 2.0,
        "energy_wh_max": 6.0,
        "gco2e_min": pytest.approx(0.4),
        "gco2e_max": pytest.approx(1.2),
        "water_l_min": pytest.approx(0.002),
        "water_l_max": pytest.approx(0.004),
        "unmeasured_text": None,
        "unmeasured_install": None,
    }
    assert (local["calls"], local["measured"], local["duration_ms"]) == (2, 1, 5000)
    assert (local["energy_wh_min"], local["gco2e_max"]) == (0.5, 0.02)
    assert local["water_l_min"] is None and local["water_l_max"] is None
    assert local["unmeasured_text"] == (
        "Empreinte locale indisponible : CodeCarbon n'est pas installé sur ce poste."
    )
    assert local["unmeasured_install"] == "greenops"
    assert (
        "CodeCarbon is not installed"
        in (session_spend(1.0, "en")["footprint"]["local"]["unmeasured_text"])
    )


def test_a_zero_energy_counts_as_not_measured():
    zero = Impact("codecarbon", Message("greenops.local.zero"), 0.0, 0.0, 0.0, 0.0)

    spend = record_spend(None, 1.0, impact=zero, hosting="local", duration_ms=10)

    local = spend["footprint"]["local"]
    assert (local["calls"], local["measured"]) == (1, 0)
    assert local["energy_wh_min"] is None and local["gco2e_min"] is None
    assert "aucune énergie" in local["unmeasured_text"]


def test_a_spend_with_no_model_call_counts_nothing_in_the_footprint():
    spend = record_spend(None, 1.0, compression_saved_usd=0.001)
    assert [part["calls"] for part in spend["footprint"].values()] == [0, 0]
    assert spend["footprint"]["network"]["duration_ms"] is None


def test_a_cloud_turn_carries_its_water_its_hosting_and_the_session_the_same_figures():
    session = _cloud_session("gemini", GeminiProvider(GEMINI_TEXT))

    events = _turn(session, "Bonjour")

    (ended,) = (e.payload for e in _of(events, "model_call_ended"))
    ModelCallEndedPayload.model_validate(ended)
    assert ended["hosting"] == "network" and 0 < ended["water_l_min"] < ended["water_l_max"]
    (turn_ended,) = (e.payload for e in _of(events, "turn_ended"))
    TurnEndedPayload.model_validate(turn_ended)
    assert turn_ended["water_l_max"] == ended["water_l_max"]
    assert "unmeasured_calls" not in turn_ended
    network = session.consumption()["footprint"]["network"]
    assert (network["calls"], network["measured"]) == (1, 1)
    for key in ("duration_ms", "energy_wh_min", "gco2e_max", "water_l_max"):
        assert network[key] == pytest.approx(ended[key]), key
    assert session.consumption()["footprint"]["local"]["calls"] == 0


def test_a_local_turn_without_codecarbon_is_counted_unmeasured_with_the_offer():
    """The default of the tests (`conftest`): CodeCarbon absent."""
    session = booted_session(FakeEngine())

    events = _turn(session, "Bonjour")

    (ended,) = (e.payload for e in _of(events, "model_call_ended"))
    assert ended["hosting"] == "local" and "water_l_min" not in ended
    (turn_ended,) = (e.payload for e in _of(events, "turn_ended"))
    assert turn_ended["unmeasured_calls"] == 1 and "energy_wh_min" not in turn_ended
    local = session.consumption()["footprint"]["local"]
    assert (local["calls"], local["measured"], local["energy_wh_min"]) == (1, 0, None)
    assert local["unmeasured_install"] == "greenops"
    assert local["duration_ms"] == ended["duration_ms"]


def test_the_memo_gives_each_hosting_its_lines_and_the_calls_left_out():
    session = booted_session(FakeEngine())
    record_spend(None, 1.0, impact=CLOUD, hosting="network")
    record_spend(None, 1.0, impact=LOCAL, hosting="local")
    record_spend(None, 1.0, impact=MISSING, hosting="local")

    _, text = session.session_memo("fr")

    for line in (
        "- Électricité estimée, modèles cloud : 1–3 Wh (appels mesurés : 1).",
        "- Carbone estimé, modèles cloud, fabrication des serveurs comprise : 0,2–0,6 g CO₂e "
        "(appels mesurés : 1).",
        "- Eau estimée, modèles cloud, sans la fabrication des serveurs : 0,001–0,002 L "
        "(appels mesurés : 1).",
        "- Électricité estimée, modèles locaux : 0,5 Wh (appels mesurés : 1).",
        "- Carbone estimé, modèles locaux, électricité seule : 0,02 g CO₂e (appels mesurés : 1).",
        "- Appels sans mesure d'empreinte, hors de ces chiffres : 1.",
    ):
        assert line in text.splitlines()


def test_a_paid_call_ecologits_does_not_know_is_left_out_with_its_reason():
    why = Message("greenops.cloud.not_matched", model="juge")
    cost = CallCost(0.01, 0.0, "api")
    spend = record_spend(cost, 1.0, impact=Impact("ecologits", why), hosting="network")
    network = spend["footprint"]["network"]
    assert spend["calls"] == 1 and (network["calls"], network["measured"]) == (1, 0)
    assert "ne connaît pas le modèle « juge »" in network["unmeasured_text"]
    assert network["unmeasured_install"] is None


# ---------- the table (the page's module, in node) ----------

SCRIPT = """
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
class Node {
  constructor(tag) { this.tag = tag; this.children = []; this.attributes = {}; this.dataset = {}; this.className = ""; }
  get textContent() { return this.children.map((c) => (typeof c === "string" ? c : c.textContent)).join(""); }
  set textContent(value) { this.children = [String(value)]; }
  setAttribute(name, value) { this.attributes[name] = value; }
  append(...nodes) { this.children.push(...nodes); }
  appendChild(node) { this.children.push(node); return node; }
  add(tag) { return this.appendChild(new Node(tag)); }
  createTHead() { return this.add("thead"); }
  createTBody() { return this.add("tbody"); }
  insertRow() { return this.add("tr"); }
  insertCell() { return this.add("td"); }
}
const { texts, lang, folder, body } = JSON.parse(readFileSync(0, "utf8"));
globalThis.document = {
  documentElement: { lang }, createElement: (tag) => new Node(tag), createElementNS: (_, tag) => new Node(tag),
  readyState: "complete", querySelectorAll: () => [], querySelector: () => null, addEventListener: () => {}, getElementById: () => null,
};
globalThis.addEventListener = () => {};
globalThis.fetch = async () => ({ ok: true, json: async () => texts });
const i18n = await import(pathToFileURL(`${folder}/i18n.js`));
await i18n.ready;
const table = await import(pathToFileURL(`${folder}/footprint-table.js`));
const iconOf = (node) => node.children.find((c) => c.tag === "svg")?.children[0].attributes.href.split("#")[1] ?? null;
const read = (node) => ({
  head: node.children.find((c) => c.tag === "thead")?.children[0].children.map((c) => c.textContent) ?? null,
  rows: node.children.find((c) => c.tag === "tbody").children.map((tr) => [
    tr.dataset.kind, iconOf(tr.children[0]), ...tr.children.map((c) => c.textContent)]),
  label: node.attributes["aria-label"],
  classes: node.children.find((c) => c.tag === "tbody").children.map((tr) => tr.children.slice(1).map((c) => c.className)),
});
const out = await new Function("table", "read", "iconOf", `return (async () => { ${body} })()`)(table, read, iconOf);
process.stdout.write(JSON.stringify(out));
"""


def _js(tmp_path: Path, body: str, lang: str = "fr"):
    # The module and what it imports, as ES modules for node (the package has no package.json).
    folder = tmp_path / "static"
    folder.mkdir(exist_ok=True)
    (folder / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    for name in ("footprint-table.js", "i18n.js", "icons.js"):
        shutil.copy(STATIC_DIR / name, folder / name)
    script = tmp_path / "run.mjs"
    script.write_text(SCRIPT, encoding="utf-8")
    done = subprocess.run(
        [shutil.which("node") or "node", str(script)],
        input=json.dumps(
            {
                "texts": {"language": lang, "texts": load_ui_texts(lang)},
                "lang": lang,
                "folder": str(folder),
                "body": body,
            }
        ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


MIXED = """
const cloud = { hosting: "network", duration_ms: 1500, cost_in_usd: 0.01, cost_out_usd: 0.01, cost_source: "estimate",
  energy_wh_min: 2, energy_wh_max: 6, gco2e_min: 0.4, gco2e_max: 1.2, water_l_min: 0.002, water_l_max: 0.004 };
const local = { hosting: "local", duration_ms: 5000, energy_wh_min: 0.5, energy_wh_max: 0.5, gco2e_min: 0.02,
  gco2e_max: 0.02, unmeasured_calls: 1 };
return { ...read(table.footprintTable({ columns: [{ label: "Cloud" }, { label: "Local" }], rows: table.footprintRows([cloud, local]) })),
  notes: table.footprintNotes([cloud, local]) };
"""


@needs_node
def test_two_columns_keep_ranges_and_say_what_is_partial_or_not_measured(tmp_path):
    got = _js(tmp_path, MIXED)

    assert got["label"] == "Coût et empreinte" and got["head"] == ["", "Cloud", "Local"]
    assert got["rows"] == [
        ["duration", "i-clock", "Durée", "1,5 s", "5 s"],
        ["cost", "i-coin", "Coût", "≈ 0,02 $", "0 $ d'API"],
        ["energy", "i-bolt", "Électricité", "2–6 Wh", "0,5 Wh (partiel)"],
        ["carbon", "i-leaf", "Carbone", "0,4–1,2 g CO₂e", "0,02 g CO₂e (partiel)"],
        ["water", "i-drop", "Eau", "2–4 mL", "non mesuré"],
    ]
    assert got["classes"][4] == ["number", "is-unmeasured"]
    assert [note.split(" :")[0] for note in got["notes"]] == [
        "Carbone, cloud",
        "Carbone, local",
        "Cloud et local n'ont pas le même périmètre",
        "Eau, cloud",
    ]
    assert "sans la fabrication des serveurs" in got["notes"][3]


@needs_node
@pytest.mark.parametrize(
    ("lang", "cost", "local", "carbon", "missing"),
    [
        ("en", "≈ $0.02", "$0 of API", "0.4–1.2 g CO₂e", "not measured"),
        ("de", "≈ 0,02 $", "0 $ API-Kosten", "0,4–1,2 g CO₂e", "nicht gemessen"),
    ],
)
def test_the_figures_follow_the_language(tmp_path, lang, cost, local, carbon, missing):
    rows = _js(tmp_path, MIXED, lang)["rows"]
    assert rows[1][3:] == [cost, local] and rows[3][3] == carbon and rows[4][4] == missing


@needs_node
def test_nothing_measured_is_never_a_zero_and_one_column_has_no_heading(tmp_path):
    got = _js(
        tmp_path,
        """
const zero = { hosting: "local", energy_wh_min: 0, energy_wh_max: 0, gco2e_min: 0, gco2e_max: 0 };
const one = (m) => read(table.footprintTable({ columns: [{}], rows: table.footprintRows([m]) }));
return { zero: one(zero), empty: one({}), free: one({ hosting: "network", unpriced: true }),
  unknown: one({ hosting: "network", unpriced: true, price_unknown: true }), notes: table.footprintNotes([zero, {}]),
  icons: [...table.footprintTable({ columns: [{}], rows: [{ kind: "tokens", label: "Tokens", icon: "calculator", values: [1] },
      ...table.footprintRows([zero])] }).children[0].children.map((tr) => tr.children[0]),
    ...table.footprintLines({ ...zero, water_l_min: 1, water_l_max: 1 })]
    .map((n) => n.children.find((c) => c.tag === "svg").attributes.class),
  own: read(table.footprintTable({ columns: [{ label: "Sans" }, { label: "Avec" }], label: "Raisonnement",
    rows: [{ kind: "tokens", label: "Tokens", icon: "calculator", values: ["12"] }] })),
  lines: table.footprintLines({ ...zero, energy_wh_min: 0.0002, energy_wh_max: 0.2, gco2e_min: 1, gco2e_max: 1 })
    .map((n) => [n.textContent, iconOf(n)]) };
""",
    )
    assert got["zero"]["head"] is None and got["notes"] == []
    assert [r[3] for r in got["zero"]["rows"]] == ["non mesuré", "0 $ d'API"] + ["non mesuré"] * 3
    assert [r[3] for r in got["empty"]["rows"]] == ["non mesuré"] * 5
    assert got["free"]["rows"][1][3] == "0 $, offre gratuite"
    assert got["unknown"]["rows"][1][3] == "non compté, prix inconnu"
    assert got["own"]["label"] == "Raisonnement"
    assert got["own"]["rows"] == [["tokens", "i-calculator", "Tokens", "12", "non mesuré"]]
    assert got["lines"] == [
        ["Électricité : ≤ 0,2 Wh", "i-bolt"],
        ["Carbone : 1 g CO₂e", "i-leaf"],
    ]
    measure = "ico measure-icon measure-"
    kinds = ["duration", "cost", "energy", "carbon", "water"]
    assert (
        got["icons"]
        == [
            measure + "tokens",  # V15: a row with its own icon
            *(measure + kind for kind in kinds),
            *(measure + kind for kind in kinds[2:]),
        ]
    )


@needs_node
def test_measure_icon_gives_each_measure_its_symbol_and_class(tmp_path):
    """V2: `measureIcon(kind)`, the contract of the other screens."""
    got = _js(
        tmp_path,
        """
return ["duration", "cost", "energy", "carbon", "water"].map((kind) => {
  const svg = table.measureIcon(kind);
  return [svg.attributes.class, svg.attributes["aria-hidden"], svg.children[0].attributes.href];
});
""",
    )
    symbols = {
        "duration": "clock",
        "cost": "coin",
        "energy": "bolt",
        "carbon": "leaf",
        "water": "drop",
    }
    assert got == [
        [f"ico measure-icon measure-{kind}", "true", f"/static/icons.svg#i-{symbol}"]
        for kind, symbol in symbols.items()
    ]


def test_a_measure_is_coloured_by_measure_icon_only():
    """V2: one rule per measure in pages.css (every page loads it), the bolt's ground read by
    icons.svg, and no screen that draws a measure's symbol by its own name."""
    css = (STATIC_DIR / "pages.css").read_text(encoding="utf-8")
    for kind in ("duration", "cost", "energy", "carbon", "water", "tokens"):
        rule = re.search(rf"\.measure-icon\.measure-{kind} \{{(.*?)\}}", css, re.S).group(1)
        assert re.search(rf"(?<![\w-])color: var\(--color-measure-{kind}\);", rule), rule
        assert ("--measure-fill: var(--color-measure-energy-fill);" in rule) == (kind == "energy")
    sprite = (STATIC_DIR / "icons.svg").read_text(encoding="utf-8")
    assert sprite.count("var(--measure-fill, none)") == 1
    assert 'id="i-bolt"' in sprite.split("var(--measure-fill, none)")[0].rsplit("<symbol", 1)[1]
    for path in STATIC_DIR.glob("*"):
        if path.suffix in {".js", ".css", ".html"} and path.name != "tokens.css":
            text = path.read_text(encoding="utf-8")
            if path.suffix == ".js" and path.name != "footprint-table.js":
                assert not re.search(r"[\"'](?:coin|bolt|leaf|drop)[\"']", text), path.name
                assert not re.search(r"#i-(?:coin|bolt|leaf|drop)\b", text), path.name
            if path.name in {"llm.js", "rag.js"}:  # elsewhere, a clock is also a state or a tool
                assert not re.search(r"[\"']clock[\"']", text), path.name
            if path.name != "pages.css":
                assert "var(--color-measure-" not in text, path.name


@needs_node
def test_a_sum_that_leaves_calls_out_of_its_cost_or_water_says_so(tmp_path):
    """Review: a call of unknown price is not in the amount; the water has its own count."""
    rows = _js(
        tmp_path,
        """
const cloud = { hosting: "network", calls: 3, water_measured: 2, unmeasured_calls: 0, cost_in_usd: 0.01, cost_out_usd: 0.01,
  price_unknown: true, energy_wh_min: 1, energy_wh_max: 1, gco2e_min: 1, gco2e_max: 1, water_l_min: 0.002, water_l_max: 0.004 };
const whole = { ...cloud, price_unknown: false, water_measured: 3 };
return read(table.footprintTable({ columns: [{ label: "A" }, { label: "B" }], rows: table.footprintRows([cloud, whole]) })).rows;
""",
    )
    assert rows[1][3:] == ["0,02 $ (partiel)", "0,02 $"]
    assert rows[2][3:] == ["1 Wh", "1 Wh"]
    assert rows[4][3:] == ["2–4 mL (partiel)", "2–4 mL"]


@needs_node
def test_a_screen_that_explains_its_sign_writes_it_instead_of_partial(tmp_path):
    """V3: the bar's panel marks « * » and says why below; a whole sum has no mark."""
    rows = _js(
        tmp_path,
        """
const cloud = { hosting: "network", calls: 3, water_measured: 2, unmeasured_calls: 0, cost_in_usd: 0.01, cost_out_usd: 0.01,
  cost_source: "estimate", price_unknown: true, energy_wh_min: 1, energy_wh_max: 2, gco2e_min: 1, gco2e_max: 1, water_l_min: 0.002, water_l_max: 0.004 };
const local = { hosting: "local", unmeasured_calls: 1, energy_wh_min: 0.6, energy_wh_max: 0.6, gco2e_min: 0.025, gco2e_max: 0.025 };
return read(table.footprintTable({ columns: [{ label: "A" }, { label: "B" }], rows: table.footprintRows([cloud, local]), partialMark: "*" })).rows;
""",
    )
    assert [row[3:] for row in rows] == [
        ["non mesuré", "non mesuré"],
        ["≈ 0,02 $* (partiel)", "0 $ d'API"],
        ["1–2 Wh", "0,6 Wh* (partiel)"],
        ["1 g CO₂e", "0,025 g CO₂e* (partiel)"],
        ["2–4 mL* (partiel)", "non mesuré"],
    ]


@needs_node
def test_each_kind_of_row_can_carry_its_own_sign_hidden_from_a_screen_reader(tmp_path):
    """V16: one sign per note; the sign is not read, « (partiel) » is."""
    got = _js(
        tmp_path,
        """
const cloud = { hosting: "network", calls: 3, water_measured: 1, unmeasured_calls: 1, cost_in_usd: 0.01, cost_out_usd: 0.01,
  price_unknown: true, energy_wh_min: 1, energy_wh_max: 1, gco2e_min: 1, gco2e_max: 1, water_l_min: 0.002, water_l_max: 0.004 };
const node = table.footprintTable({ columns: [{ label: "A" }], rows: table.footprintRows([cloud]),
  partialMark: { cost: "*", energy: "†", carbon: "†", water: "‡" } });
const cells = node.children.find((c) => c.tag === "tbody").children.slice(1).map((tr) => tr.children[1]);
return cells.map((td) => td.children.map((c) => (typeof c === "string" ? c
  : [c.className, c.attributes["aria-hidden"] ?? null, c.textContent])));
""",
    )
    assert got == [
        [value, ["partial-mark", "true", sign], ["sr-only", None, " (partiel)"]]
        for value, sign in (("0,02 $", "*"), ("1 Wh", "†"), ("1 g CO₂e", "†"), ("2–4 mL", "‡"))
    ]


# ---------- the pages ----------


@pytest.mark.parametrize("page", PAGES)
def test_every_page_has_the_carbon_in_its_button_and_the_table_in_its_panel(page):
    html = (STATIC_DIR / f"{page}.html").read_text(encoding="utf-8")
    button = html[html.index('id="bar-spend-toggle"') : html.index('id="bar-log-toggle"')]
    assert button.index('id="bar-spend-amount"') < button.index('id="bar-spend-carbon"')
    assert 'id="bar-spend-partial" hidden' in button
    # V4: a figure per measure (`measureIcon` draws its pictogram); the economy is the bilan's.
    assert re.findall(r'class="bar-spend-figure" data-measure="(\w+)"', button) == [
        "cost",
        "carbon",
    ]
    assert "bar-spend-saved" not in html
    panel = html[html.index('id="bar-spend-panel"') : html.index('id="bar-log-panel"')]
    order = [
        "bar-spend-footprint",
        "bar-spend-missing",
        "bar-savings-bars",
        "bar-spend-summary",
        "bar-cache-bilan",
        "bar-spend-money",
        "bar-spend-method",
        "bar-spend-detail",
    ]
    places = [panel.index(f'id="{name}"') for name in order]
    assert places == sorted(places)
    # V3: the method and the split are folded; `bar.js` only redraws what they hold.
    assert re.findall(r'<details class="bar-spend-fold" id="([\w-]+)"( hidden)?>', panel) == [
        ("bar-spend-money", " hidden"),
        ("bar-spend-method", ""),
    ]
