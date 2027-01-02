// Story 9 (CAP-7, CAP-9): the barre commune's two buttons and their flyouts, the same static
// HTML in each of the five pages, one implementation (`bar.js`, loaded after site-nav.js,
// like it): « Dépense » (the session's spend and its economies, "Bilan de la séance") and
// « Journal » (the session's refusals and blocks, a 5-event preview).
//
// - Non modal, one open at a time (ux/EXPERIENCE.md bar-flyout): a click toggles its own
//   panel and closes the other; Escape closes the open one and returns the focus to its
//   button; a click outside both closes them too (a page change closes them for free, a
//   full navigation).
// - Its state: `GET /api/state` at load, and again each time a panel opens. Every page's own
//   `/api/stream` reader (app.js, llm.js, rag.js, mcp.js, the diagnostic's) hands each
//   envelope to `feedBar`, which keeps `consumption_updated`, `security_event` and
//   `model_call_ended`, in O(1), never a walk of the journal (a structure that only grows
//   during a session). `seq` orders the sources: a snapshot older than the last event fed is
//   ignored.
// - Story 1 (CAP-2, 2026-10-27): the Journal also lists every model call, of every onglet
//   (contrat figé, `story-1.md`), derived client-side from the envelopes as they are
//   (Décision Q1): the onglet from `context_id`, the model from the last `active_model` the
//   stream gave (`session_state`, `turn_started`), so a replay labels each call as it was.
//   These entries never carry a prompt nor an answer. Bounded in memory to 500, like
//   `SecurityJournal`, kept in the tab's `sessionStorage` across its pages; a filter keeps
//   only the security decisions.
// - It replaces the main screen's former « Dépense estimée » gauge (ux/EXPERIENCE.md): the
//   panel carries what the gauge said (the euros, the cap, the footprint, the reset).

import { announceFloating, closeWhenOtherOpens } from "./floating.js";
import { carbonText, energyText, footprintLines, footprintNotes, footprintRows, footprintTable, markNodes, measureIcon, usdText as shortUsd } from "./footprint-table.js"; // U5
import { dateTimeFormat, has, numberFormat, ready, t } from "./i18n.js";
import { installParts } from "./install-hint.js"; // S13

const $ = (id) => document.getElementById(id);

let consumption = null; // the `consumption_updated` shape, or null before any paid/impactful call
let deniedCount = 0; // the session's refusals and blocks (the red badge), security only
let logEntries = []; // newest first, kind "security" or "model_call", bounded to LOG_KEPT
let securityOnly = false; // the « Sécurité seulement » filter
let logExpanded = false; // the dépliable history, past the 5-line preview
let maxSessionUsd = null; // finition V1 (#27): `[finops] max_session_usd`, from `/api/state`
let seq = 0; // the newest journal `seq` the figures above reflect
// Story 1 (CAP-2): the model calls have their own mark, never the snapshot's `seq` (an
// `/api/state` tip would drop a call emitted but not yet streamed: the server keeps no copy).
let modelSeq = 0; // the newest `model_call_ended` fed
let model = null; // `{label, hosting}` the stream last named, in `seq` order
let modelAt = 0; // the `seq` of the envelope that named it (0: none yet)
let saved = null; // the previous page's calls, merged once `/api/state` confirms its process
let instanceId = null; // the journal's process, `/api/state`'s
// U5: « Installer » CodeCarbon from the panel: the session's offer (`undefined`: not known yet,
// null: nothing to install) and its state, both as of `installSeq`; a refused click's reason.
let installOffer;
let sessionState = null;
let installSeq = 0;
let installError = null;

const LOG_KEPT = 500; // the same order of magnitude as `SecurityJournal` (`_KEPT`)
const LOG_PREVIEW = 5;
const STORAGE_KEY = "harness_lab.bar.log"; // this browser tab only, across its page loads
// The onglet, from the envelope's own `context_id`: `main`, a sub-agent's or none is the
// conversation.
const TAB_OF = { llm: "tab_llm", rag_lab: "tab_rag", mcp_lab: "tab_mcp", diag: "tab_models" };
// What a page that listens by name (EventSource) adds for the Journal's model calls.
export const BAR_MODEL_KINDS = ["model_call_ended", "session_state", "turn_started", "bricks_changed"];

const modelOf = (active) => (active ? { label: active.label, hosting: active.hosting } : null);

export function feedBar(envelope) {
  const kind = envelope.kind;
  const payload = envelope.payload;
  if ((kind === "session_state" || kind === "bricks_changed") && envelope.seq > installSeq) {
    installSeq = envelope.seq;
    if (kind === "session_state") sessionState = payload;
    else installOffer = payload.greenops_install ?? null;
    renderMissing();
  }
  if (kind === "bricks_changed") return;
  if (kind === "session_state" || kind === "turn_started") {
    // AD-12: the model of the calls that follow, as the stream said it then.
    if (payload.active_model !== undefined && envelope.seq > modelAt) {
      model = modelOf(payload.active_model);
      modelAt = envelope.seq;
    }
    return;
  }
  if (kind === "model_call_ended") {
    if (envelope.seq <= modelSeq) return;
    modelSeq = envelope.seq;
    // The diagnostic tests each cloud entry, not the session's model: no label to give.
    pushLogEntry(modelCallEntry(envelope, payload, envelope.context_id === "diag" ? null : model));
    return;
  }
  if ((kind !== "consumption_updated" && kind !== "security_event") || envelope.seq <= seq) return;
  seq = envelope.seq;
  if (kind === "consumption_updated") {
    consumption = payload;
    renderSpend();
    return;
  }
  deniedCount = payload.denied_count;
  pushLogEntry({
    kind: "security",
    ts: payload.ts,
    source: payload.source,
    name: payload.name,
    label_text: payload.label_text,
    decision: payload.decision,
    reason_text: payload.reason_text,
  });
}

// Contrat figé (story 1, `story-1.md`) : jamais `text`, `raw_output`, `reasoning` ni
// `tool_calls` — aucune entrée ne porte le prompt ni la réponse. `seq` : interne, pour ne
// pas doubler les appels qu'une page rejoue et que la page précédente avait gardés.
function modelCallEntry(envelope, payload, modele) {
  return {
    kind: "model_call",
    seq: envelope.seq,
    ts: envelope.ts,
    onglet: t(`common.bar.log.${TAB_OF[envelope.context_id] ?? "tab_conversation"}`),
    modele,
    tokens_in: payload.prompt_tokens,
    tokens_out: payload.output_tokens,
    cout_usd: payload.cost_in_usd != null && payload.cost_out_usd != null ? payload.cost_in_usd + payload.cost_out_usd : null,
    mesure: {
      hosting: payload.hosting,
      energy_wh_min: payload.energy_wh_min,
      energy_wh_max: payload.energy_wh_max,
      gco2e_min: payload.gco2e_min,
      gco2e_max: payload.gco2e_max,
      water_l_min: payload.water_l_min,
      water_l_max: payload.water_l_max,
    },
    duree_ms: payload.duration_ms,
  };
}

// The badge, and one row prepended when the panel is open (its other rows, one unfolded or
// focused, stay as they are); a closed panel is drawn when it opens. Never the whole list.
function pushLogEntry(entry) {
  logEntries.unshift(entry);
  if (logEntries.length > LOG_KEPT) logEntries.pop();
  renderLogBadge();
  const list = $("bar-log-list");
  if (!list || $("bar-log-panel")?.hidden !== false) return;
  if (securityOnly && entry.kind !== "security") return;
  if (list.querySelector(".bar-flyout-empty")) return renderLogPanel();
  list.prepend(logRow(entry));
  while (list.children.length > (logExpanded ? LOG_KEPT : LOG_PREVIEW)) list.lastElementChild.remove();
  renderLogMore(filteredLog().length);
}

// The server keeps no Journal of the model calls (Décision Q1): this tab's `sessionStorage`
// carries them from one page to the next, gone with the tab.
// shortcut: a call ended while no page of the tab streams (between two loads) is missed;
// a server-side Journal would close that gap.
function restoreModelCalls() {
  try {
    saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? "null");
  } catch {
    saved = null; // a storage refused or unreadable: the Journal starts with this page
  }
}

function saveModelCalls() {
  try {
    const entries = logEntries.filter((e) => e.kind === "model_call");
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ instanceId, modelSeq, model, modelAt, entries }));
  } catch {
    // Same: nothing more to keep.
  }
}

// Once `/api/state` names the process: the previous page's calls join this page's (a replay
// from 0 may have fed some of them again: `seq` dedups), another process's are dropped.
function mergeSaved() {
  const from = saved;
  saved = null;
  if (!from || from.instanceId !== instanceId || !Array.isArray(from.entries)) return;
  const fed = new Set(logEntries.map((e) => e.seq));
  logEntries.push(...from.entries.filter((e) => !fed.has(e.seq)));
  // Once per page: a replay may have fed newer calls than some kept ones, or older.
  logEntries.sort((a, b) => new Date(b.ts) - new Date(a.ts));
  logEntries.length = Math.min(logEntries.length, LOG_KEPT);
  modelSeq = Math.max(modelSeq, from.modelSeq ?? 0);
  if ((from.modelAt ?? 0) > modelAt) ({ model, modelAt } = from);
}

async function refresh() {
  try {
    const body = await (await fetch("/api/state")).json();
    maxSessionUsd = body.max_session_usd ?? null;
    instanceId = body.instance_id ?? instanceId;
    mergeSaved();
    // A page streaming from the tip has no `session_state` yet: the current model meanwhile.
    if (modelAt === 0) model = modelOf(body.active_model);
    // An answer older than an event already fed would put stale figures back.
    if ((body.seq ?? 0) >= seq) {
      seq = body.seq ?? 0;
      consumption = body.consumption_updated ?? null;
      const preview = body.security_journal_preview ?? { denied_count: 0, entries: [] };
      deniedCount = preview.denied_count;
      mergeSecurityEntries(preview.entries);
    }
    if ((body.seq ?? 0) >= installSeq) {
      installSeq = body.seq ?? 0;
      sessionState = body.session_state ?? sessionState;
      if (body.bricks_changed) installOffer = body.bricks_changed.greenops_install ?? null;
    }
  } catch {
    // Kept as it was: a page briefly unreachable shows the last known state, not a blank one.
  }
  renderSpend();
  renderLog();
}

// The server only knows the security entries (bounded to the journal's own 500); the model
// calls, client-side (Décision Q1), are kept as they are. Sorted on open only, never per event.
function mergeSecurityEntries(entries) {
  const modelCalls = logEntries.filter((e) => e.kind === "model_call");
  const security = entries.map((e) => ({ kind: "security", ...e }));
  logEntries = [...security, ...modelCalls].sort((a, b) => new Date(b.ts) - new Date(a.ts)).slice(0, LOG_KEPT);
}

// ---------- formatting (figures are the session's; this only shapes them) ----------

const usd = (n) => t("common.format.usd", { amount: numberFormat({ maximumSignificantDigits: 4 }).format(n) });
// AD-4: « ≈ » on every amount of a session whose spend is (partly) estimated.
const guess = () => (consumption?.approx ? "≈ " : "");
const money = (n) => `${guess()}${shortUsd(n)}`;
const kvSeconds = (s) => numberFormat({ maximumFractionDigits: 1 }).format(s);

// ---------- « Dépense » ----------

// U5: the hostings the session called, each as a measure of footprint-table.js: the cloud's
// (EcoLogits) and the local one (CodeCarbon) are never one sum in the table.
function footprintColumns(c) {
  const network = c.footprint?.network;
  const local = c.footprint?.local;
  const columns = [];
  if (network?.calls > 0) {
    columns.push({
      ...network,
      hosting: "network",
      unmeasured_calls: network.calls - network.measured,
      cost_in_usd: c.calls > 0 ? c.total_in_usd : null,
      cost_out_usd: c.calls > 0 ? c.total_out_usd : null,
      cost_source: c.approx ? "estimate" : "api",
      price_unknown: (c.unknown_price_calls ?? 0) > 0,
      unpriced: freeCalls(c) > 0,
    });
  }
  if (local?.calls > 0) {
    columns.push({ ...local, hosting: "local", unmeasured_calls: local.calls - local.measured });
  }
  return columns;
}

// What the button and its sentence say: the measured calls of both, and how many are left out.
function footprintTotal(c) {
  const columns = footprintColumns(c);
  const known = columns.filter((m) => m.measured > 0);
  const sum = (field) => known.reduce((total, m) => total + m[field], 0);
  return {
    measured: sum("measured"),
    missing: columns.reduce((total, m) => total + m.unmeasured_calls, 0),
    mixed: known.length > 1,
    energy: energyText(sum("energy_wh_min"), sum("energy_wh_max")),
    carbon: carbonText(sum("gco2e_min"), sum("gco2e_max")),
  };
}

// The session's net economy, signed (a cache write may cost more than its reads saved), or
// null when nothing priced was measured (never a fabricated « économisé 0 $ »).
function economy(c) {
  if (!c.saved_calls) return null;
  return (c.cache_saved_usd ?? 0) + (c.compression_saved_usd ?? 0);
}

// V16: one sign per note of the bilan, the same on the figure and before the sentence that
// explains it. The cache's partial counts have their own, numbered (`renderCacheBilan`).
const SIGN = { price: "*", unmeasured: "†", water: "‡", mixed: "§" };
// The bar's total has room for one sign: with calls left out it carries « † », and the sentence on
// the two scopes, which names that total, goes without: no note's sign is missing from the figures.
const mixedSign = (total) => (total.missing > 0 ? "" : `${SIGN.mixed} `);
const CACHE_SIGNS = "¹²³⁴⁵⁶⁷⁸⁹";

// A sentence holding amounts that carry « * »: the sign seen, « (partiel) » heard.
const withMarks = (text) =>
  text.split(SIGN.price).flatMap((part, at) => (at ? [...markNodes(SIGN.price), part] : [part]));

function renderSpend() {
  const toggle = $("bar-spend-toggle");
  if (!toggle) return;
  toggle.hidden = !consumption;
  if (!consumption) return;
  const c = consumption;
  const paid = c.calls > 0;
  const unknown = c.unknown_price_calls ?? 0;
  for (const figure of toggle.querySelectorAll(".bar-spend-figure")) {
    if (!figure.querySelector(".ico")) figure.prepend(measureIcon(figure.dataset.measure));
  }
  // Story 1 (CAP-1): a montant toujours affiché, jamais `c.calls > 0` seul : un modèle sans
  // `pricing` (Gemma) a `calls === 0` mais `unpriced_calls > 0` : 0 $, l'offre gratuite dans le
  // nom, l'infobulle et le bilan. V4 : jamais « 0 $ » quand aucun prix n'est connu.
  const cost = paid ? money(c.total_usd) : unknown > 0 ? t("common.bar.spend.price_unknown") : shortUsd(0);
  $("bar-spend-amount").textContent = `${cost}${paid && unknown > 0 ? SIGN.price : ""}`;
  const total = footprintTotal(c);
  const carbon = $("bar-spend-carbon");
  // A sign at every width: the total leaves calls out, or adds two scopes up; each sentence, in
  // the tooltip and the panel (never folded there), starts with its own sign.
  // One sign only, the bar has no room for two (German at 840 px): what is left out first.
  const marked = !total.measured ? "" : total.missing > 0 ? SIGN.unmeasured : total.mixed ? SIGN.mixed : "";
  const grams = total.measured ? total.carbon : t("common.bar.spend.carbon_unmeasured");
  carbon.textContent = `${grams}${marked}`;
  const partial = $("bar-spend-partial");
  partial.textContent = total.measured && total.missing ? t("common.bar.spend.partial") : "";
  partial.hidden = !partial.textContent;
  const saved = economyText(c);
  toggle.setAttribute(
    "aria-label",
    [
      `${t("common.bar.spend.label")} ${cost}`,
      `${grams}${partial.textContent}`,
      total.mixed ? t("common.bar.spend.mixed") : "",
      saved,
    ]
      .filter(Boolean)
      .join(" · "),
  );
  toggle.title = [saved, detailSentence(c)].filter(Boolean).join("\n");
  renderSpendPanel();
}

// V4: the session's economy in a few words, in the button's name and tooltip; the bar itself no
// longer writes it, the bilan gives it in full.
function economyText(c) {
  const net = economy(c);
  const said = [];
  if (c.calls > 0 && net !== null) {
    said.push(t(net >= 0 ? "common.bar.spend.saved" : "common.bar.spend.overcost", { amount: money(Math.abs(net)) }));
  } else if (!(c.calls > 0) && freeCalls(c) > 0) {
    said.push(t("common.bar.spend.free_tier"));
  } else if (c.kv_time_saved_s > 0) {
    // A local session costs nothing: the time the KV-cache saved is its one economy.
    said.push(t("common.bar.spend.time_saved", { seconds: kvSeconds(c.kv_time_saved_s) }));
  }
  // C3 (T5) : un modèle de catalogue à prix inconnu n'est pas une offre gratuite : « non compté ».
  if ((c.unknown_price_calls ?? 0) > 0) {
    said.push(t("common.bar.spend.not_counted", { calls: t("common.count.call", { count: c.unknown_price_calls }) }));
  }
  return said.join(" · ");
}

// C3 (T5) : les appels sans prix déclaré d'un modèle recommandé (offre gratuite), hors ceux
// d'un modèle de catalogue au prix inconnu (« non comptés »).
function freeCalls(c) {
  return Math.max(0, c.unpriced_calls - (c.unknown_price_calls ?? 0));
}

// The former gauge's sentence: the spend in dollars, the cap, the footprint, and what resets
// them. Story 17.1: dollars only, like the button (`usd` here, `shortUsd` there); no currency
// conversion.
function detailSentence(c) {
  const paid = c.calls > 0;
  const total = footprintTotal(c);
  const green = total.measured > 0;
  const missing = t("main.consumption.unmeasured_calls", { count: total.missing });
  const sentences = [];
  if (paid) {
    sentences.push(
      t("main.consumption.spend_sentence", {
        input: `${guess()}${usd(c.total_in_usd)}`,
        output: `${guess()}${usd(c.total_out_usd)}`,
        total: `${guess()}${usd(c.total_usd)}`,
        calls: t("main.consumption.paid_calls", { count: c.calls }),
      }),
    );
    if (maxSessionUsd != null) {
      sentences.push(t("main.consumption.cap_sentence", { total: `${guess()}${usd(c.total_usd)}`, cap: usd(maxSessionUsd) }));
    }
  } else if (freeCalls(c) > 0) {
    sentences.push(t("main.consumption.free_sentence", { calls: t("common.count.call", { count: freeCalls(c) }) }));
  }
  if ((c.unknown_price_calls ?? 0) > 0) {
    const said = t("main.consumption.not_counted_sentence", { calls: t("common.count.call", { count: c.unknown_price_calls }) });
    sentences.push(paid ? `${SIGN.price} ${said}` : said);
  }
  if (green) {
    sentences.push(
      t("main.consumption.footprint_sentence", {
        energy: total.energy,
        grams: total.carbon,
        calls: t("common.count.call", { count: total.measured }),
      }),
    );
    if (total.mixed) sentences.push(`${mixedSign(total)}${t("main.consumption.mixed_sentence")}`);
    if (total.missing) sentences.push(`${SIGN.unmeasured} ${t("main.consumption.left_out_sentence", { calls: missing })}`);
  } else if (total.missing) {
    sentences.push(t("main.consumption.no_footprint_sentence", { calls: missing }));
  }
  sentences.push(paid && green ? t("main.consumption.reset_totals") : t("main.consumption.reset_total"));
  return sentences.join(" ");
}

function note(text, className = "bar-flyout-note") {
  const line = document.createElement("p");
  line.className = className;
  line.textContent = text;
  return line;
}

// V3: the results first (the table, the calls left out, the economies, the cache), then the
// method, folded. Each figure is written once; the whole sentence stays in the button's tooltip.
// The two <details> are in the pages' HTML and only their content is redrawn: what is unfolded
// stays so, and the focus with it, while a turn goes on.
function renderSpendPanel() {
  if (!$("bar-spend-method-body") || !consumption) return;
  const c = consumption;
  renderFootprint(c);
  const shown = renderSavings(c);
  renderCacheBilan(c, shown);
  const split = renderMoney(c);
  renderMethod(c, split);
  const foot = [];
  if (c.calls > 0 && maxSessionUsd != null) foot.push(t("common.bar.spend.cap_note", { cap: usd(maxSessionUsd) }));
  const green = footprintTotal(c).measured > 0;
  foot.push(c.calls > 0 && green ? t("main.consumption.reset_totals") : t("main.consumption.reset_total"));
  $("bar-spend-detail").textContent = foot.join(" ");
}

// The two bars and their result, or one sentence. Returns the amounts now on screen, which the
// cache's block does not write again.
function renderSavings(c) {
  const bars = $("bar-savings-bars");
  const result = $("bar-spend-summary");
  const real = c.total_usd;
  const net = c.calls > 0 ? (economy(c) ?? 0) : 0;
  bars.hidden = Math.abs(net) < 1e-12;
  if (bars.hidden) {
    bars.replaceChildren();
    result.textContent = t(c.kv_time_saved_s > 0 ? "common.bar.spend.savings_local" : "common.bar.spend.summary_none");
    return new Set([money(real)]);
  }
  // Exact arithmetic: what the session would have cost with no cache nor compression; above
  // the real cost when they saved, below it when the cache's writes cost more.
  const without = real + net;
  // A call of unknown price is in none of these amounts: the table's « * », explained under it.
  const sum = (n) => `${money(n)}${c.unknown_price_calls > 0 ? SIGN.price : ""}`;
  const scale = Math.max(without, real) || 1;
  bars.replaceChildren(
    savingsBar(t("common.bar.spend.without_optimization"), sum(without), without / scale),
    savingsBar(t("common.bar.spend.real_cost"), sum(real), real / scale),
  );
  const cache = c.cache_saved_usd ?? 0;
  const compression = c.compression_saved_usd ?? 0;
  if (net < 0) {
    const said = [t("common.bar.spend.summary_overcost", { amount: sum(-cache) })];
    if (compression > 0) said.push(t("common.bar.spend.overcost_compression", { amount: sum(compression) }));
    result.replaceChildren(...withMarks(said.join(" ")));
  } else {
    const percent = Math.round((100 * net) / without);
    const strong = document.createElement("strong");
    strong.textContent = t("common.bar.spend.savings_percent", { percent: percent < 1 ? "< 1" : String(percent) });
    const cause = cache < 0 ? "savings_less" : !(compression > 0) ? "savings_cache" : cache > 0 ? "savings_both" : "savings_compression";
    const amounts = { amount: sum(net), cache: sum(Math.abs(cache)), compression: sum(compression) };
    result.replaceChildren(strong, ...withMarks(t(`common.bar.spend.${cause}`, amounts)));
  }
  return new Set([money(real), money(without)]);
}

// The folded method: what the cost and the footprint cover, and what they leave out.
function renderMethod(c, split) {
  const total = footprintTotal(c);
  const lines = [];
  if (c.calls > 0) {
    lines.push(t("common.bar.spend.method_cost", { calls: t("main.consumption.paid_calls", { count: c.calls }) }));
  } else if (c.unknown_price_calls > 0) {
    lines.push(unknownPrice(c)); // with an amount it is the « * » of the table, never folded
  }
  // Where the split is drawn, it counts them, column by column.
  if (!split && freeCalls(c) > 0) {
    lines.push(t("common.bar.spend.method_free", { calls: t("common.count.call", { count: freeCalls(c) }) }));
  }
  if (total.measured) {
    lines.push(t("common.bar.spend.method_footprint", { calls: t("common.count.call", { count: total.measured }) }));
  }
  lines.push(...footprintNotes(footprintColumns(c)), t("common.spend_help.not_counted_text"));
  $("bar-spend-method-body").replaceChildren(...lines.map((text) => note(text)));
}

const unknownPrice = (c) =>
  t("main.consumption.not_counted_sentence", { calls: t("common.count.call", { count: c.unknown_price_calls }) });

// U5: the session's cost, electricity, carbon and water, cloud and local side by side, then what
// each sign means, the button's too. « Installer » below is a separate block, redrawn only when
// it changes.
function renderFootprint(c) {
  const host = $("bar-spend-footprint");
  if (!host) return;
  const measures = footprintColumns(c);
  host.hidden = !measures.length;
  if (measures.length) {
    const columns = measures.map((m) => ({ label: t(`common.footprint.${m.hosting}`) }));
    const notes = [];
    if (c.calls > 0 && c.unknown_price_calls > 0) notes.push([SIGN.price, unknownPrice(c)]);
    const network = measures.find((m) => m.hosting === "network");
    const dry = network?.water_measured > 0 ? network.calls - network.water_measured : 0;
    let water = SIGN.unmeasured; // its own sign when it leaves out more calls than the energy
    if (dry > network?.unmeasured_calls) {
      water = SIGN.water;
      notes.push([water, t("common.bar.spend.water_left_out", { calls: t("common.count.call", { count: dry }) })]);
    }
    const total = footprintTotal(c);
    if (total.mixed) notes.push([mixedSign(total), t("common.bar.spend.mixed_note")]);
    const partialMark = { cost: SIGN.price, energy: SIGN.unmeasured, carbon: SIGN.unmeasured, water };
    host.replaceChildren(
      footprintTable({ columns, rows: footprintRows(measures), partialMark }),
      ...notes.map(([sign, text]) => note(`${sign.trim()} ${text}`.trim())),
    );
  } else {
    host.replaceChildren();
  }
  renderMissing();
}

// The calls with no measure: how many, why, and CodeCarbon's « Installer » when that is what the
// local ones lack. Nothing is downloaded before the click.
function renderMissing() {
  const host = $("bar-spend-missing");
  if (!host) return;
  const missing = (consumption ? footprintColumns(consumption) : []).filter((m) => m.unmeasured_calls > 0);
  // The sign of the totals that leave these calls out; no total, no sign.
  const mark = consumption && footprintTotal(consumption).measured > 0 ? `${SIGN.unmeasured} ` : "";
  const lacking = missing.some((m) => m.hosting === "local" && m.unmeasured_install === "greenops");
  const offer = lacking ? installOffer : null;
  const sig = JSON.stringify([missing, mark, offer, sessionState?.state, sessionState?.reason_text, sessionState?.download_target, installError]);
  if (host.dataset.sig === sig) return;
  host.dataset.sig = sig;
  const focused = host.contains(document.activeElement);
  const lines = missing.map((m) => {
    const installed = m.unmeasured_install === "greenops" && installOffer === null;
    const why = installed ? t("common.footprint.installed_since") : m.unmeasured_text;
    const left = t("common.footprint.missing", {
      hosting: t(`common.footprint.${m.hosting}`),
      calls: t("main.consumption.unmeasured_calls", { count: m.unmeasured_calls }),
    });
    return [`${mark}${left}`, why].filter(Boolean).join(" ");
  });
  if (installError && offer) lines.push(installError);
  host.replaceChildren(
    ...lines.map((text) => note(text)),
    ...installParts(offer, { session: sessionState, onInstall: installExtra, focusKey: "bar-install-greenops" }),
  );
  host.hidden = !host.children.length;
  // The clicked button gives way to the progress: the focus stays in the panel, never lost.
  if (focused) (host.querySelector("button:not(:disabled)") ?? $("bar-spend-toggle")).focus();
}

async function installExtra(extra) {
  installError = null;
  try {
    const answer = await fetch("/api/intentions/install_extra", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ extra }),
    });
    if (!answer.ok) {
      const detail = (await answer.json().catch(() => null))?.detail;
      installError = typeof detail === "string" ? detail : t("common.refused_http", { status: String(answer.status) });
    }
  } catch {
    installError = t("common.unreachable");
  }
  renderMissing();
}

function savingsBar(label, text, share) {
  const row = document.createElement("div");
  row.className = "bar-savings-row";
  const name = document.createElement("span");
  name.textContent = label;
  const track = document.createElement("span");
  track.className = "bar-savings-track";
  const fill = document.createElement("i");
  fill.style.width = `${100 * Math.max(0, share)}%`;
  track.append(fill);
  const value = document.createElement("span");
  value.className = "bar-savings-value";
  value.replaceChildren(...withMarks(text));
  row.append(name, track, value);
  return row;
}

// ---------- V1.3 CAP-3: the cache bilan, « Conversation » and « Depuis le lancement » ----------

// The ring's posts, in the order of agent-cost-kit's bilan; each has its own CSS class (the
// `--color-segment-*` tokens, light and dark) and its text key.
const RING_POSTS = ["read", "write_5m", "write_1h", "fresh", "out"];
const RING_TEXT = { read: "read", write_5m: "write_5m", write_1h: "write_1h", fresh: "uncached", out: "out" };
const RING_GAP = 1; // units of the 100-unit circumference left between two segments

const spendColumns = (c) =>
  [
    { label: t("common.bar.spend.cache.conversation"), col: c.conversation },
    { label: t("common.bar.spend.cache.launch"), col: c },
  ].filter(({ col }) => col);

// A table of the panel: one line per measure, a cell per column. A cell is `{ text }`, `{ node }`
// or null (« — »); `soft`: a word instead of a figure. A line without any figure is left out.
function spendTable(label, columns, rows) {
  const table = document.createElement("table");
  table.className = "footprint-table bar-spend-table";
  table.setAttribute("aria-label", label);
  const head = table.createTHead().insertRow();
  head.append(document.createElement("td"));
  for (const column of columns) {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = column.label;
    head.append(th);
  }
  const body = table.createTBody();
  for (const { kind, name, dot, cells } of rows) {
    if (!cells.some((cell) => cell && !cell.soft)) continue;
    const line = body.insertRow();
    line.dataset.kind = kind;
    const th = document.createElement(name ? "th" : "td");
    if (name) th.scope = "row";
    if (dot) {
      const mark = document.createElement("i");
      mark.className = `bar-ring-dot bar-ring-${dot}`;
      mark.setAttribute("aria-hidden", "true");
      th.append(mark);
    }
    th.append(name ?? "");
    line.append(th);
    for (const cell of cells) {
      const td = line.insertCell();
      if (!cell || cell.soft) td.className = "is-unmeasured";
      td.append(cell?.node ?? cell?.text ?? t("common.bar.spend.cache.none"));
    }
  }
  return body.children.length ? table : null;
}

// One cache cell of a column: exact, partial (a mix of declared and undeclared calls, never a
// sum shown as exact), « non déclaré » (never 0), or nothing counted.
function cacheCell(cell, tokens, partialSign) {
  const declared = cell?.declared ?? 0;
  const undeclared = cell?.undeclared ?? 0;
  if (declared === 0 && undeclared === 0) return null;
  if (declared === 0) return { text: t("common.bar.spend.cache.undeclared") };
  const count = numberFormat({}).format(tokens);
  if (undeclared === 0) return { text: t("common.bar.spend.cache.value_exact", { tokens: count }) };
  const { sign, said } = partialSign(declared, declared + undeclared);
  const node = document.createElement("span");
  node.append(t("common.bar.spend.cache.value_partial", { tokens: count }), ...markNodes(sign, ` (${said.replace(/\.$/, "")})`));
  return { node };
}

// « Beaucoup d'écriture : le cache se perd »: the conversation's writes, the cache's priming
// (its first declared write) left out, exceed its reads; exact sums on both sides only.
function writeSignal(col) {
  const { read, write } = col?.cache ?? {};
  if (!(write?.declared > 0) || write.undeclared > 0 || read.undeclared > 0) return false;
  return write.tokens - (col.cold_write_tokens ?? 0) > read.tokens;
}

const timeUnmeasured = (col) => !(col.kv_time_saved_s > 0) && col.local_read_calls > 0;

function timeCell(col) {
  if (col.kv_time_saved_s > 0) return { text: `${kvSeconds(col.kv_time_saved_s)} s` };
  return timeUnmeasured(col) ? { text: t("common.footprint.not_measured") } : null;
}

// `shown`: the amounts the savings already write, not repeated here.
function renderCacheBilan(c, shown) {
  const host = $("bar-cache-bilan");
  const columns = spendColumns(c);
  const row = (name, cellOf) => ({
    kind: name,
    name: t(`common.bar.spend.cache.${name}`),
    cells: columns.map(({ col }) => cellOf(col)),
  });
  const cellsOf = (col) => col.cache ?? {};
  // One note, and one sign, per « how many calls of how many » met in the cells.
  const partials = new Map();
  const partialSign = (declared, total) => {
    const key = `${declared}/${total}`;
    if (!partials.has(key)) {
      const said = t("common.bar.spend.cache.partial_note", { count: declared, total });
      partials.set(key, { sign: CACHE_SIGNS[partials.size], said });
    }
    return partials.get(key);
  };
  const cache = (cell, tokens) => cacheCell(cell, tokens, partialSign);
  const oneHour = columns.some(({ col }) => cellsOf(col).write_1h?.declared > 0);
  const title = t("common.bar.spend.cache.title");
  const table = spendTable(title, columns, [
    row("read", (col) => cache(cellsOf(col).read, cellsOf(col).read?.tokens)),
    // The 5 min write is the write less its 1 h part (a provider without detail: all 5 min).
    row("write_5m", (col) => {
      const { write, write_1h: hour } = cellsOf(col);
      return cache(write, Math.max(0, (write?.tokens ?? 0) - (hour?.tokens ?? 0)));
    }),
    ...(oneHour ? [row("write_1h", (col) => cache(cellsOf(col).write_1h, cellsOf(col).write_1h?.tokens))] : []),
    row("uncached", (col) => {
      const cell = cache(cellsOf(col).uncached, cellsOf(col).uncached?.tokens);
      // A local call has no uncached part.
      return cell ?? (col.cache_calls > 0 ? { text: t("common.bar.spend.cache.not_applicable"), soft: true } : null);
    }),
    row("time_saved", timeCell),
  ]);
  const notes = [...partials.values()].map(({ sign, said }) => note(`${sign} ${said}`));
  if (writeSignal(c.conversation)) {
    const signal = note(t("common.bar.spend.cache.signal"), "bar-cache-signal");
    signal.setAttribute("role", "status");
    notes.push(signal);
  }
  if (columns.some(({ col }) => timeUnmeasured(col))) notes.push(note(t("common.bar.spend.cache.time_unmeasured")));
  const written = new Set(shown);
  for (const { label, col } of columns) {
    if (!(col.cache_priced_calls > 0)) continue;
    const amount = money(col.total_usd + col.cache_saved_usd);
    if (written.has(amount)) continue;
    written.add(amount);
    const calls = t("common.count.call", { count: col.cache_priced_calls });
    notes.push(note(t("common.bar.spend.cache.without_cache", { column: label, amount, calls })));
  }
  host.hidden = !table;
  if (!table) return host.replaceChildren();
  const head = document.createElement("h3");
  head.textContent = title;
  host.replaceChildren(head, table, ...notes);
}

const ringTotal = (col) => (col.ring_calls > 0 ? RING_POSTS.reduce((sum, post) => sum + Math.max(0, col.ring?.[post] ?? 0), 0) : 0);
const ringShare = (col, post) => (100 * Math.max(0, col.ring[post] ?? 0)) / ringTotal(col);
const postName = (post) => t(`common.bar.spend.cache.${RING_TEXT[post]}`);

function ringSvg(col) {
  const share = (post) => ringShare(col, post);
  const shown = RING_POSTS.filter((post) => share(post) > 0);
  const biggest = shown.reduce((a, b) => (share(b) > share(a) ? b : a));
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 42 42");
  svg.setAttribute("class", "bar-ring-svg");
  svg.setAttribute("role", "img");
  svg.setAttribute(
    "aria-label",
    t("common.bar.spend.cache.ring_label", { post: postName(biggest), percent: String(Math.round(share(biggest))) }),
  );
  const circle = (cls, dash, offset) => {
    const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    c.setAttribute("class", cls);
    c.setAttribute("cx", "21");
    c.setAttribute("cy", "21");
    c.setAttribute("r", "15.9155");
    c.setAttribute("fill", "none");
    if (dash) c.setAttribute("stroke-dasharray", dash);
    if (offset !== undefined) c.setAttribute("stroke-dashoffset", String(offset));
    return c;
  };
  svg.append(circle("bar-ring-track"));
  let start = 0;
  for (const post of shown) {
    const length = share(post);
    const gap = shown.length > 1 ? Math.min(RING_GAP, length) : 0;
    svg.append(circle(`bar-ring-seg bar-ring-${post}`, `${length - gap} ${100 - length + gap}`, 25 - start));
    start += length;
  }
  return svg;
}

// « Où part l'argent », folded: a ring and its posts in text, once a call is priced. Returns
// whether it is drawn.
function renderMoney(c) {
  const host = $("bar-spend-money");
  host.hidden = !(ringTotal(c) > 0);
  const body = $("bar-spend-money-body");
  if (host.hidden) {
    body.replaceChildren();
    return false;
  }
  const columns = spendColumns(c);
  const row = (kind, name, dot, cellOf) => ({ kind, name, dot, cells: columns.map(({ col }) => cellOf(col)) });
  const priced = (cellOf) => (col) => (ringTotal(col) > 0 ? cellOf(col) : null);
  const posts = RING_POSTS.filter((post) => post !== "write_1h" || columns.some(({ col }) => col.ring?.write_1h > 0));
  const table = spendTable(t("common.bar.spend.cache.ring_title"), columns, [
    row("ring", null, null, (col) =>
      ringTotal(col) > 0 ? { node: ringSvg(col) } : { text: t("common.bar.spend.cache.ring_none"), soft: true },
    ),
    ...posts.map((post) =>
      row(post, postName(post), post, priced((col) => ({
        text: t("common.bar.spend.cache.ring_item", {
          amount: money(col.ring[post] ?? 0),
          percent: String(Math.round(ringShare(col, post))),
        }),
      }))),
    ),
    row("unpriced", t("common.bar.spend.cache.ring_unpriced"), null, (col) =>
      col.unpriced_calls > 0 ? { text: t("common.count.call", { count: col.unpriced_calls }) } : null,
    ),
  ]);
  body.replaceChildren(table);
  return true;
}

// ---------- « Journal » ----------

function renderLog() {
  renderLogBadge();
  renderLogPanel();
}

// U15: « 2 refus »: the figure, then its word apart, hidden where it does not fit (nav-fit.js).
export function writeLogCount(count, n) {
  const said = t("common.bar.log.count", { count: n });
  const word = document.createElement("span");
  word.className = "bar-log-word";
  word.textContent = said.replace(/^[\d\s.,]+/, " ");
  count.replaceChildren(said.slice(0, said.length - word.textContent.length), word);
  count.hidden = n === 0;
}

function renderLogBadge() {
  const toggle = $("bar-log-toggle");
  if (!toggle) return;
  const n = deniedCount;
  writeLogCount($("bar-log-count"), n);
  const name =
    n === 0 ? t("common.bar.log.aria_label_zero") : t("common.bar.log.aria_label", { count: n });
  toggle.setAttribute("aria-label", name);
  // C2: its word, hidden where it does not fit; U15: the count's word too.
  toggle.title = n === 0 ? t("common.bar.log.label") : name;
}

// Story 1 (CAP-2): « Sécurité seulement » ne garde que les décisions de sécurité.
function filteredLog() {
  return securityOnly ? logEntries.filter((e) => e.kind === "security") : logEntries;
}

function renderLogPanel() {
  const list = $("bar-log-list");
  if (!list) return;
  const filtered = filteredLog();
  list.replaceChildren();
  if (filtered.length === 0) {
    const empty = document.createElement("p");
    empty.className = "bar-flyout-empty";
    empty.textContent = t("common.bar.log.empty");
    list.append(empty);
  } else {
    const shown = filtered.slice(0, logExpanded ? LOG_KEPT : LOG_PREVIEW);
    for (const entry of shown) list.append(logRow(entry));
  }
  renderLogMore(filtered.length);
}

// Décision Q2 : 5 lignes visibles, un historique dépliable pour les plus anciennes.
function renderLogMore(total) {
  const more = $("bar-log-more");
  if (!more) return;
  more.hidden = total <= LOG_PREVIEW;
  more.textContent = logExpanded ? t("common.bar.log.less") : t("common.bar.log.more");
  more.setAttribute("aria-expanded", String(logExpanded));
}

const LEVEL_OF = {
  allow: "low",
  allow_once: "low",
  passed: "low",
  partial: "low",
  deny: "high",
  blocked: "high",
  timeout: "high",
  masked: "mid",
  cancelled: "mid",
  flagged: "mid",
  error: "mid",
};

function logRow(entry) {
  const row = entry.kind === "model_call" ? modelCallRow(entry) : securityRow(entry);
  row.dataset.kind = entry.kind; // the E2E's handle on the filter and on duplicates
  if (entry.seq) row.dataset.seq = entry.seq;
  return row;
}

const DASH = () => t("common.bar.spend.cache.none"); // "—", already a glyph the app uses

function modelText(modele) {
  return modele ? `${modele.label} (${t(`main.hosting.${modele.hosting}`)})` : DASH();
}

// A local model costs nothing: « local », the free tier being an API's with no price.
function costText(coutUsd, modele) {
  if (coutUsd != null) return usd(coutUsd); // dollars, like the bar's amount (never a USD figure with a € sign)
  if (modele?.hosting === "local") return t("common.footprint.cost_local", { zero: shortUsd(0) });
  return `${shortUsd(0)} (${t("common.bar.log.free_tier")})`;
}

function modelCallRow(entry) {
  const row = document.createElement("li");
  row.className = "bar-log-row disclosure-row";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "bar-log-row-head disclosure-row-head";
  const chevron = document.createElement("span");
  chevron.className = "disclosure-row-chevron";
  chevron.setAttribute("aria-hidden", "true");
  chevron.textContent = "▸";
  const name = document.createElement("span");
  name.className = "disclosure-row-label";
  name.textContent = `${entry.onglet} · ${modelText(entry.modele)}`;
  button.append(chevron, name);
  const body = document.createElement("div");
  body.className = "disclosure-row-body";
  body.hidden = true;
  const p = document.createElement("p");
  p.textContent = t("common.bar.log.model_call_detail", {
    tokens_in: numberFormat({}).format(entry.tokens_in),
    tokens_out: numberFormat({}).format(entry.tokens_out),
    cost: costText(entry.cout_usd, entry.modele),
    duration: numberFormat({ maximumFractionDigits: 1 }).format(entry.duree_ms / 1000),
  });
  body.append(p, ...footprintLines(entry.mesure ?? {})); // U5: « non mesuré » without a measure
  button.addEventListener("click", () => {
    body.hidden = !body.hidden;
    button.setAttribute("aria-expanded", String(!body.hidden));
    chevron.classList.toggle("is-open", !body.hidden);
  });
  button.setAttribute("aria-expanded", "false");
  row.append(button, body);
  return row;
}

function securityRow(entry) {
  const row = document.createElement("li");
  row.className = "bar-log-row disclosure-row";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "bar-log-row-head disclosure-row-head";
  const chevron = document.createElement("span");
  chevron.className = "disclosure-row-chevron";
  chevron.setAttribute("aria-hidden", "true");
  chevron.textContent = "▸";
  const name = document.createElement("span");
  name.className = "disclosure-row-label";
  name.textContent = entry.label_text ?? entry.name; // story 10: the readable label
  const chip = document.createElement("span");
  chip.className = `status-chip status-chip-${LEVEL_OF[entry.decision] ?? "mid"}`;
  const key = `common.bar.log.decisions.${entry.decision}`;
  chip.textContent = has(key) ? t(key) : entry.decision; // `t` would show the key itself
  button.append(chevron, name, chip);
  const body = document.createElement("div");
  body.className = "disclosure-row-body";
  body.hidden = true;
  let when = entry.ts;
  try {
    when = dateTimeFormat({ timeStyle: "medium" }).format(new Date(entry.ts));
  } catch {
    // The raw ISO text stays rather than nothing.
  }
  const reason = document.createElement("p");
  reason.textContent = `${when} — ${entry.reason_text}`;
  body.append(reason);
  button.addEventListener("click", () => {
    body.hidden = !body.hidden;
    button.setAttribute("aria-expanded", String(!body.hidden));
    chevron.classList.toggle("is-open", !body.hidden);
  });
  button.setAttribute("aria-expanded", "false");
  row.append(button, body);
  return row;
}

// ---------- the two flyouts: non modal, one at a time ----------

const PANELS = [
  { toggle: "bar-spend-toggle", panel: "bar-spend-panel" },
  { toggle: "bar-log-toggle", panel: "bar-log-panel" },
];

function closeAll(returnFocus = null) {
  for (const { toggle, panel } of PANELS) {
    const btn = $(toggle);
    const flyout = $(panel);
    if (!btn || !flyout || flyout.hidden) continue;
    flyout.hidden = true;
    btn.setAttribute("aria-expanded", "false");
  }
  returnFocus?.focus();
}

// U5: a panel longer than what is left under the bar (one line or several) scrolls in itself.
function fitPanel(panel) {
  panel.style.maxHeight = `${Math.max(160, innerHeight - panel.getBoundingClientRect().top - 8)}px`;
}

function openPanel(toggleId, panelId) {
  const toggle = $(toggleId);
  const panel = $(panelId);
  if (!toggle || !panel) return;
  const opening = panel.hidden;
  closeAll();
  if (!opening) return; // it was the open one: the toggle above just closed it
  panel.hidden = false;
  fitPanel(panel);
  toggle.setAttribute("aria-expanded", "true");
  announceFloating(toggleId); // D3: one floating panel at a time, the others close
  refresh(); // fresh figures each time a panel opens (the four pages with no live feed)
}

function bind() {
  const spendToggle = $("bar-spend-toggle");
  const logToggle = $("bar-log-toggle");
  if (!spendToggle || !logToggle) return;
  for (const { toggle, panel } of PANELS) {
    closeWhenOtherOpens(toggle, () => {
      if ($(panel).hidden) return;
      $(panel).hidden = true;
      $(toggle).setAttribute("aria-expanded", "false");
    });
  }
  spendToggle.addEventListener("click", (event) => {
    event.stopPropagation();
    openPanel("bar-spend-toggle", "bar-spend-panel");
  });
  logToggle.addEventListener("click", (event) => {
    event.stopPropagation();
    openPanel("bar-log-toggle", "bar-log-panel");
  });
  const securityFilter = $("bar-log-filter-security");
  securityFilter?.addEventListener("change", () => {
    securityOnly = securityFilter.checked;
    logExpanded = false;
    renderLogPanel();
  });
  const more = $("bar-log-more");
  more?.addEventListener("click", () => {
    logExpanded = !logExpanded;
    renderLogPanel();
  });
  for (const link of document.querySelectorAll(".bar-flyout-link[data-href]")) {
    link.addEventListener("click", () => {
      closeAll(); // S27: a link to an address of the page already open does not reload it
      location.href = link.dataset.href;
    });
  }
  document.addEventListener("click", (event) => {
    if (!event.target.closest(".bar-flyout") && !event.target.closest(".bar-button")) closeAll();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const open = PANELS.find(({ panel }) => $(panel) && !$(panel).hidden);
    if (!open) return;
    event.preventDefault();
    closeAll($(open.toggle));
  });
  addEventListener("resize", () => {
    for (const { panel } of PANELS) if ($(panel) && !$(panel).hidden) fitPanel($(panel));
  });
  restoreModelCalls();
  addEventListener("pagehide", saveModelCalls); // once per page, never per event
  ready.then(refresh);
}

bind();
