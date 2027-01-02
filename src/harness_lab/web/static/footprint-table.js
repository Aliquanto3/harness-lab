// U5: the « coût et empreinte » table, shared by the bar's « Dépense » panel and the screens
// that show what calls cost (evaluation, LLM workshop). Formatting only: every figure is the
// session's.
//
// footprintTable({ columns, rows, label, partialMark }) → <table class="footprint-table">
//   columns  [{ label }], one per compared thing (Cloud and Local, trial 1 to 3, A and B). A
//            single column with no `label` draws no heading row.
//   rows     [{ kind, values, label?, icon? }], `values` holding one cell per column, in the
//            columns' order. `null` (or a missing cell) reads « non mesuré », never 0.
//              "duration"  a number of milliseconds
//              "cost"      { usd, approx?, partial? }  an amount (« ≈ » when `approx`, « (partiel) »
//                                            when calls of unknown price are left out)
//                          { local: true }   « 0 $ d'API », a local model
//                          { free: true }    « 0 $, offre gratuite », a cloud model with no price
//                          { unknown: true } « non compté, prix inconnu »
//              "energy"    { min, max, partial? }  in Wh; min = max for a single value, a range
//              "carbon"    { min, max, partial? }  in g CO₂e      stays a range, `partial` when
//              "water"     { min, max, partial? }  in litres      calls are left out of the sum
//              any other   a figure in tokens, already formatted, with the row's own `label` and
//                          `icon` (a symbol of icons.svg), drawn in the tokens' colour (V15)
//            The rows are drawn in the order given; a row not given is not drawn.
//   label    the table's name for a screen reader (« Coût et empreinte » by default).
//   partialMark  the sign that replaces « (partiel) » where the screen explains it beside the
//            table (the bar's panel): one sign, or one per row kind (`{ cost: "*", water: "‡" }`).
//            The sign is hidden from a screen reader, which hears « (partiel) » in the cell.
//
// footprintRows(measures) → the five rows above, from one « measure » per column. A measure is
// the server's common format: `model_call_ended`, `llm_generation_ended`, `turn_ended` and
// `subagent_ended` payloads are measures as they are, and each hosting of `consumption_updated`'s
// `footprint` is one once its cost is added (bar.js). Every field may be absent or null:
//   { hosting: "network" | "local",
//     duration_ms,
//     cost_in_usd, cost_out_usd, cost_source: "api" | "estimate", unpriced, price_unknown,
//     energy_wh_min, energy_wh_max,   (Wh)
//     gco2e_min, gco2e_max,           (g CO₂e; cloud: life cycle, local: electricity alone)
//     water_l_min, water_l_max,       (litres; cloud only, use only, no manufacturing)
//     impact_method: "ecologits" | "codecarbon",
//     unmeasured_calls,               (how many calls the sums leave out)
//     calls, water_measured }         (a sum only: all its calls, those with a water figure, when
//                                      the water leaves out more calls than the electricity)
// A sum of several calls has the same fields, summed field by field; never add a cloud measure
// to a local one without `footprintNotes`, which says that their scopes differ.
//
// measureIcon(kind) → the pictogram of a measure in its colour (V2): `kind` among duration, cost,
// energy, carbon and water. The only way to colour one (`--color-measure-*`, pages.css); always
// next to the measure's written name. The sixth colour, tokens (V15), goes to the rows that
// bring their own `icon` (read, written, rates, reflection, answer).
//
// footprintNotes(measures) → the sentences to write under the table: what the carbon and the
// water cover, and the mix of the two scopes.

import { numberFormat, rangeText, t } from "./i18n.js";
import { icon } from "./icons.js";

const ICONS = { duration: "clock", cost: "coin", energy: "bolt", carbon: "leaf", water: "drop" };

export const measureIcon = (kind) => icon(ICONS[kind], `measure-icon measure-${kind}`);

const notMeasured = () => t("common.footprint.not_measured");

export const usdText = (n) =>
  n > 0 && n < 0.00005
    ? t("common.format.usd_below", { amount: numberFormat({ maximumFractionDigits: 4 }).format(0.0001) })
    : t("common.format.usd", { amount: numberFormat({ maximumFractionDigits: 4 }).format(n) });

export const energyText = (min, max) => rangeText(min, max, "Wh");
export const carbonText = (min, max) => rangeText(min, max, "g CO₂e");
// A call uses millilitres: « 1,4 mL » rather than « 0,0014 L ».
export const waterText = (min, max) => (max < 1 ? rangeText(min * 1000, max * 1000, "mL") : rangeText(min, max, "L"));

const RANGES = { energy: energyText, carbon: carbonText, water: waterText };

const partialText = (text, mark) => (mark ? text : t("common.footprint.partial", { value: text }));

// A sign that refers to a note written once beside the table: seen, and `said` read in its place.
export function markNodes(sign, said = t("common.bar.spend.partial")) {
  const mark = document.createElement("span");
  mark.className = "partial-mark";
  mark.setAttribute("aria-hidden", "true");
  mark.textContent = sign;
  const heard = document.createElement("span");
  heard.className = "sr-only";
  heard.textContent = said;
  return [mark, heard];
}

function costText(cost, mark) {
  if (cost.local) return t("common.footprint.cost_local", { zero: usdText(0) });
  if (cost.free) return t("common.footprint.cost_free", { zero: usdText(0) });
  if (cost.unknown) return t("common.footprint.cost_unknown");
  const text = `${cost.approx ? "≈ " : ""}${usdText(cost.usd)}`;
  return cost.partial ? partialText(text, mark) : text;
}

function cellText(kind, value, mark) {
  if (value === null || value === undefined) return notMeasured();
  if (kind === "duration") return `${numberFormat({ maximumFractionDigits: 1 }).format(value / 1000)} s`;
  if (kind === "cost") return costText(value, mark);
  if (!(kind in RANGES)) return String(value);
  const text = RANGES[kind](value.min, value.max);
  return value.partial ? partialText(text, mark) : text;
}

export function footprintTable({ columns, rows, label, partialMark }) {
  const table = document.createElement("table");
  table.className = "footprint-table";
  table.setAttribute("aria-label", label ?? t("common.footprint.title"));
  if (columns.some((column) => column.label)) {
    const head = table.createTHead().insertRow();
    head.append(document.createElement("td"));
    for (const column of columns) {
      const th = document.createElement("th");
      th.scope = "col";
      th.textContent = column.label ?? "";
      head.append(th);
    }
  }
  const body = table.createTBody();
  for (const row of rows) {
    const line = body.insertRow();
    line.dataset.kind = row.kind;
    const name = document.createElement("th");
    name.scope = "row";
    if (row.icon) name.append(icon(row.icon, "measure-icon measure-tokens"));
    else if (row.kind in ICONS) name.append(measureIcon(row.kind));
    name.append(row.label ?? t(`common.footprint.${row.kind}`));
    line.append(name);
    columns.forEach((_, at) => {
      const value = row.values[at];
      const cell = line.insertCell();
      cell.className = value === null || value === undefined ? "is-unmeasured" : "number";
      const mark = typeof partialMark === "object" ? partialMark?.[row.kind] : partialMark;
      cell.textContent = cellText(row.kind, value, mark);
      const partial = value !== null && typeof value === "object" && value.partial && !value.local && !value.free && !value.unknown;
      if (mark && partial) cell.append(...markNodes(mark));
    });
  }
  return table;
}

export const hostingOf = (m) =>
  m.hosting ?? { ecologits: "network", codecarbon: "local" }[m.impact_method] ?? null;

function costOf(m) {
  if (m.cost_in_usd != null && m.cost_out_usd != null) {
    return { usd: m.cost_in_usd + m.cost_out_usd, approx: m.cost_source === "estimate", partial: Boolean(m.price_unknown) };
  }
  if (hostingOf(m) === "local") return { local: true };
  if (m.price_unknown) return { unknown: true };
  return m.unpriced ? { free: true } : null;
}

// No figure, or a 0 (a call too short for CodeCarbon to see any energy): not measured.
function rangeOf(m, name) {
  const [min, max] = [m[`${name}_min`], m[`${name}_max`]];
  const left = name === "water_l" && m.water_measured != null ? m.calls - m.water_measured : m.unmeasured_calls;
  return min == null || !(max > 0) ? null : { min, max, partial: left > 0 };
}

export const measured = (m) => rangeOf(m, "energy_wh") !== null;

export function footprintRows(measures) {
  return [
    { kind: "duration", values: measures.map((m) => m.duration_ms ?? null) },
    { kind: "cost", values: measures.map(costOf) },
    { kind: "energy", values: measures.map((m) => rangeOf(m, "energy_wh")) },
    { kind: "carbon", values: measures.map((m) => rangeOf(m, "gco2e")) },
    { kind: "water", values: measures.map((m) => rangeOf(m, "water_l")) },
  ];
}

export function footprintNotes(measures) {
  const of = (hosting) => measures.filter((m) => measured(m) && hostingOf(m) === hosting);
  const [network, local] = [of("network"), of("local")];
  return [
    network.length ? t("common.footprint.covers_network") : null,
    local.length ? t("common.footprint.covers_local") : null,
    network.length && local.length ? t("common.footprint.mixed") : null,
    network.some((m) => rangeOf(m, "water_l")) ? t("common.footprint.covers_water") : null,
  ].filter(Boolean);
}

// One call's electricity, carbon and water (when given), each on its own line with its
// pictogram: for a screen that has no room for a table (a step's body, the Journal).
export function footprintLines(measure) {
  return footprintRows([measure])
    .slice(2)
    .filter(({ kind, values }) => kind !== "water" || values[0])
    .map(({ kind, values }) => {
      const line = document.createElement("span");
      line.className = "footprint-line";
      line.dataset.kind = kind;
      line.append(measureIcon(kind), t("common.footprint.line", { name: t(`common.footprint.${kind}`), value: cellText(kind, values[0]) }));
      return line;
    });
}
