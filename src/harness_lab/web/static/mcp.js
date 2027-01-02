// Lot 4 of the 2026-10-04 corrections plan: the MCP workshop in sequence (`/mcp`, EXPERIENCE.md
// « Atelier MCP en séquence », AD-27, AD-28). Three windows laid out by panes.js (S32: 1 Se
// connecter, 2 Les échanges, 3 Ce que le harnais voit; the architecture folded in the first,
// under « À quoi ça sert ? »); the sequence, the context
// blocks and the architecture are drawn from the `mcp_lab` events only (AD-1): the page never
// reads `jsonrpc` but in the detail that shows it, never compares a `*_text`, computes nothing
// it did not receive. The live stream and the reload (`last_session`) go through the same pure
// function, `frames(envelopes)`, which turns the envelopes of the current series into phases,
// arrows (captured, deduced by AD-27's table, ghosts and notes) and context blocks; the stepper
// (diagram.js) gets the step arrows, and what each step shows is decided from `revealAt`.
//
// Texts: `content/ui.yaml` (section `mcp`) through `t()`, the pedagogical ones from
// `content/mcp_lab.yaml` (`GET /api/mcp_lab`, in the session's language). The servers'
// descriptions and the captured JSON are never translated.

import { has, numberFormat, ready as textsReady, t } from "./i18n.js";
import { feedBar } from "./bar.js";
import { icon as picto, prependIcon as prependPicto } from "./icons.js"; // C6 (K-06, I-17)
import { createStepper, explain, light, marker, reveal, svgEl, wire, wireLayer } from "./diagram.js";
import { createPanes } from "./panes.js";
import { onProjectionChange } from "./site-nav.js";
import { openDialog } from "./dialog.js";

const $ = (id) => document.getElementById(id);

// The six lifelines, in this order (EXPERIENCE.md: the model left of the host).
const COLS = ["user", "model", "host", "client", "server", "source"];
const [USER, MODEL, HOST, CLIENT, SERVER, SOURCE] = [0, 1, 2, 3, 4, 5];
// AD-27: the kinds the page draws, live and at a reload, besides the session's state.
const KINDS = new Set([
  "mcp_lab_exchange_started",
  "mcp_lab_message",
  "mcp_lab_connect_ended",
  "mcp_lab_call_ended",
  "mcp_lab_read_ended",
  "mcp_lab_prompt_ended",
  "mcp_lab_model_started",
  "mcp_lab_model_ended",
  "mcp_lab_ask_ended",
  "mcp_lab_closed",
  "mcp_lab_authorization_requested",
  "mcp_lab_authorization_resolved",
  "model_call_started",
  "model_call_ended",
  "outbound_request",
  "outbound_response",
]);
// The methods whose answer the server took from its source (the deduced arrows Serveur ↔ Source).
const SOURCED = new Set(["tools/call", "resources/read", "prompts/get"]);
// AD-27: the error kinds where no answer came back (a `jsonrpc_error` is an answer).
const NO_REPLY_KINDS = new Set(["timeout", "lost", "unreachable", "guard_blocked", "policy_denied", "stopped"]);
// S32: a key of its own: the sizes and hidden panes kept for the four-pane layout (until 2.8.0,
// `harness_lab.mcp.panes`) are not read any more.
const PANES_KEY = "harness_lab.mcp.windows";
const ARCH_KEY = "harness_lab.mcp.arch_view";
// G8: the protocol revision chosen for the local server, kept like the architecture's view
// (a display choice of the workshop: « Réinitialiser » leaves it).
const REVISION_KEY = "harness_lab.mcp.revision";
const REVISIONS = ["stateless", "handshake"];

const store = {
  content: null,
  servers: [],
  presets: {},
  ask: null,
  session: { state: "diagnostic", reason_text: null },
  openServer: null, // `open_server`, then each end's `connection`
  serverInstance: null,
  lastSeq: 0,
  first: 0, // the current series: the number of its connection's exchange (`mcp{first}`)
  envelopes: [], // the current series, in the order of their `seq`
  authorizations: new Map(), // CAP-2: request_id -> the series' pending « Demander », kept on push
  toolRules: {}, // CAP-2: exposed name -> rule set since the connection listed its tools
  model: null, // `frames(envelopes)`, the last one drawn
  failures: new Map(), // server -> the reason of its last failed connection (the page's memory)
  pending: false, // an intention posted, not answered yet
  selected: "local",
  item: null, // S33: the element tried in window 3, `{kind, index}` (`ask`: the model chooses)
  docMode: "full", // « Documentation complète » | « Lazy loading »
  archView: "after",
  revision: "stateless", // G8: « Stateless (2026-07-28) » | « Handshake (avant) »
  revisionAsked: "stateless", // U12: what the last connection to the glossary asked for
  restoring: false,
  announced: new Set(), // the phases and failures already said (status, alert)
  github: { status: "disconnected" }, // CAP-4: `GET /api/mcp_lab`'s `github`
};

// ---------- small helpers ----------

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

const fmt = (n) => (typeof n === "number" ? numberFormat().format(n) : "—");

// A text of content/mcp_lab.yaml by its dotted path, `{name}` replaced by `values[name]`.
function text(path, values = {}) {
  let value = store.content;
  for (const key of path.split(".")) value = value?.[key];
  if (typeof value !== "string") return "";
  return value.replace(/\{(\w+)\}/g, (_, name) => String(values[name] ?? ""));
}

function stepNumber(stepId) {
  const match = /^mcp(\d+)(\.[ct]\d+)?$/.exec(stepId || "");
  return match ? Number(match[1]) : null;
}

const serverInfo = (id) => store.servers.find((s) => s.id === id) ?? null;
const serverLabel = (id) => serverInfo(id)?.label_text ?? id ?? "";
const isNetwork = (id) => Boolean(serverInfo(id)?.network);

function duration(ms) {
  if (typeof ms !== "number") return "";
  return ms < 1000 ? t("mcp.time.ms", { n: ms }) : t("mcp.time.s", { n: Math.round(ms / 100) / 10 });
}

function tokens(n, estimated = false) {
  if (typeof n !== "number") return "";
  const said = t("mcp.tokens", { count: n, n });
  return estimated ? t("mcp.estimated_value", { value: said }) : said;
}

const quote = (value) => t("mcp.quote", { text: value });
// S33: what a server writes (names, descriptions, schemas, texts) is shown as text, never as
// HTML, and bounded; the whole value stays in the captured message (« Les échanges »).
const MAX_NAME = 120;
const MAX_LINE = 160;
const MAX_ABOUT = 600;
const MAX_TEXT = 20_000;
const MAX_JSON = 200_000;
const clip = (value, max = 60) => (value.length > max ? `${value.slice(0, max - 1).trimEnd()}…` : value);

function callText(name, args) {
  const parts = Object.entries(args || {}).map(([key, value]) =>
    t("mcp.arrow.argument", { name: key, value: typeof value === "string" ? value : JSON.stringify(value) })
  );
  return `${name}(${parts.join(", ")})`;
}

function pretty(value) {
  if (typeof value !== "string") return JSON.stringify(value, null, 2);
  try {
    return JSON.stringify(JSON.parse(value), null, 2);
  } catch {
    return value;
  }
}

function srOnly(value) {
  return el("span", "mcp-sr-only", value);
}

// Never rejects: a network failure is an answer too.
async function post(path, body) {
  let response;
  try {
    response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    return { ok: false, status: 0, body: { detail: t("common.unreachable") } };
  }
  let answer = {};
  try {
    answer = await response.json();
  } catch {
    answer = {};
  }
  return { ok: response.ok, status: response.status, body: answer };
}

function refusalText(answer) {
  const detail = answer.body?.detail;
  if (typeof detail === "string") return detail;
  return answer.status ? t("common.refused_http", { status: String(answer.status) }) : t("common.unreachable");
}

// ---------- the series as phases, arrows and blocks: a pure function (AD-1, AD-27) ----------

// The envelopes of the current series, in the order of their `seq`, give the phases (one per
// exchange `mcp{n}`), the arrows (each with its `revealAt`: the step from which it shows; a
// step arrow is its own step, a ghost or a note shows with the step before it) and the blocks
// of what enters the model's context (each shown with the arrow that produces it). Same input, same
// output: the stream and the reload draw the same arrows.
export function frames(envelopes) {
  const phases = [];
  const phaseOf = new Map(); // `mcp{n}` -> its phase
  const arrows = [];
  const blocks = [];
  const bySeq = new Map(); // a message's `seq` -> its arrow
  const models = new Map(); // `mcp{n}.c{k}` -> the arrow Hôte → modèle
  let steps = 0;
  let model = null; // the model of the series' last call to the model
  let connect = null; // the series' `mcp_lab_connect_ended`
  let generating = null; // a call to the model started, not ended: its step
  let closed = null;

  const add = (arrow) => {
    arrow.revealAt = arrow.step ? steps++ : Math.max(steps - 1, 0);
    arrow.server ??= phaseOf.get(arrow.phase)?.server ?? connect?.server ?? null;
    arrows.push(arrow);
    return arrow;
  };
  const note = (phase, key, value, error = false) =>
    add({ key, phase, kind: "note", from: HOST, to: CLIENT, text: value, error, step: false });
  const ghost = (phase, key, from, to, chip, tag) =>
    add({ key, phase, kind: "ghost", from, to, chip, ghostTag: tag, step: false, produced: from === MODEL });
  const markFailed = (phase, end) => {
    const failed = end.failed_seq != null ? bySeq.get(end.failed_seq) : null;
    const reason = end.error_text || t(`mcp.error_kinds.${end.error_kind}`);
    if (failed) {
      failed.error = reason;
      failed.stopped = end.status === "cancelled";
      if (failed.from === CLIENT) failed.unanswered = true;
    } else if (end.status !== "ok") {
      note(phase, `${phase}:failure`, reason, true);
    }
  };

  for (const envelope of envelopes) {
    const p = envelope.payload || {};
    const step = envelope.step_id || "";
    const n = stepNumber(step);
    const base = `mcp${n}`;
    const sub = step.includes(".");
    switch (envelope.kind) {
      case "mcp_lab_exchange_started": {
        if (sub) {
          // `mcp{n}.t1`: the tool the model asked for, executed by the host through the client.
          add({ key: `${step}:exec`, phase: base, kind: "host", from: HOST, to: CLIENT, step: true,
            text: t("mcp.arrow.exec", { call: callText(p.tool, p.arguments) }) });
          break;
        }
        const phase = { key: step, n, exchange: p.exchange, by: p.by, server: p.server, start: p, end: null, ts: envelope.ts };
        phases.push(phase);
        phaseOf.set(step, phase);
        const user = (value, tag, extra = {}) =>
          add({ key: `${step}:user`, phase: step, kind: "user", from: USER, to: HOST, step: true, text: value, tag, ...extra });
        if (p.exchange === "connect") {
          add({ key: `${step}:launch`, phase: step, kind: "host", from: HOST, to: CLIENT, step: true, text: p.launch_text,
            explain: text(`transports.${isNetwork(p.server) ? "streamable_http" : "stdio"}.explain_text`) });
        } else if (p.exchange === "call") {
          const call = callText(p.tool, p.arguments);
          user(t("mcp.arrow.form", { call }), t("mcp.tags.instead_of_model"));
          ghost(step, `${step}:ghost-ask`, HOST, MODEL, t("mcp.chips.question_tools"), t("mcp.ghosts.skipped"));
          ghost(step, `${step}:ghost-call`, MODEL, HOST, t("mcp.chips.call", { tool: p.tool }), t("mcp.ghosts.you_did"));
          add({ key: `${step}:exec`, phase: step, kind: "host", from: HOST, to: CLIENT, step: true,
            text: t("mcp.arrow.exec", { call }) });
        } else if (p.exchange === "read") {
          user(t("mcp.arrow.choose_resource", { uri: p.uri }), t("mcp.tags.plays_app"));
          add({ key: `${step}:exec`, phase: step, kind: "host", from: HOST, to: CLIENT, step: true,
            text: t("mcp.arrow.read", { uri: p.uri }) });
        } else if (p.exchange === "prompt") {
          user(t("mcp.arrow.choose_prompt", { call: callText(p.prompt, p.arguments) }));
          add({ key: `${step}:exec`, phase: step, kind: "host", from: HOST, to: CLIENT, step: true,
            text: t("mcp.arrow.get", { name: p.prompt }) });
        } else if (p.exchange === "ask") {
          user(p.question ? quote(p.question) : t("mcp.arrow.send_prompt", { name: p.prompt }));
        }
        break;
      }
      case "mcp_lab_message": {
        const out = p.direction === "to_server";
        const reply = p.message_type === "response" || p.message_type === "error";
        if (reply && !p.unsolicited && SOURCED.has(p.method)) {
          // AD-27: inside the server, never captured, only when an answer came.
          const server = phaseOf.get(base)?.server;
          add({ key: `m${envelope.seq}:to-source`, phase: base, kind: "source", from: SERVER, to: SOURCE, step: true,
            text: serverInfo(server)?.source_action_text ?? "", tag: t("mcp.tags.not_captured"),
            explain: serverInfo(server)?.source_explain_text });
          add({ key: `m${envelope.seq}:from-source`, phase: base, kind: "source", from: SOURCE, to: SERVER, step: true,
            text: t("mcp.arrow.source_back"), tag: t("mcp.tags.not_captured") });
        }
        const arrow = add({
          key: `m${envelope.seq}`,
          seq: envelope.seq,
          phase: base,
          kind: "rpc",
          from: out ? CLIENT : SERVER,
          to: out ? SERVER : CLIENT,
          step: !p.unsolicited,
          method: p.method,
          messageType: p.message_type,
          text: p.summary_text,
          timing: { ms: p.elapsed_ms, kind: p.elapsed_kind },
          noReply: p.message_type === "notification",
          error: p.message_type === "error"
            ? t("mcp.arrow.rpc_error", { code: p.error?.code ?? "", message: p.error?.message ?? "" })
            : p.is_error
              ? t("mcp.arrow.is_error")
              : null,
          json: p.jsonrpc,
          unsolicited: p.unsolicited,
          announced: p.announced,
          listed: p.listed,
          net: isNetwork(phaseOf.get(base)?.server ?? connect?.server),
        });
        if (p.method === "tools/list" && reply) arrow.mv = "tools";
        bySeq.set(envelope.seq, arrow);
        break;
      }
      case "outbound_request": {
        if (p.message_seq != null && bySeq.has(p.message_seq)) bySeq.get(p.message_seq).outbound = p;
        else if (models.has(step) && p.origin === "model") models.get(step).outbound = p;
        break;
      }
      case "model_call_ended": {
        if (models.has(step)) models.get(step).call = p;
        break;
      }
      case "mcp_lab_connect_ended": {
        const phase = phaseOf.get(base);
        if (phase) phase.end = p;
        connect = p;
        if (p.status === "ok") {
          const missing = ["resources", "prompts"].filter((k) => !p.primitives?.[k]);
          if (missing.length) {
            note(base, `${base}:not-announced`, t(`mcp.notes.not_announced_${missing.join("_")}`));
          }
          for (const failed of p.list_errors || []) {
            const request = [...arrows].reverse().find((a) => a.phase === base && a.method === failed.method && a.from === CLIENT);
            if (request) {
              request.error = failed.error_text;
              // A JSON-RPC error answer came back: only a request with no reply is unanswered.
              request.unanswered = NO_REPLY_KINDS.has(failed.error_kind);
            }
          }
          add({ key: `${base}:lists`, phase: base, kind: "host", from: CLIENT, to: HOST, step: true, prims: true,
            text: primitivesText(p) });
        } else {
          markFailed(base, p);
        }
        break;
      }
      case "mcp_lab_call_ended": {
        const phase = sub ? null : phaseOf.get(base);
        if (phase) phase.end = p;
        if (p.status === "ok") {
          const result = add({ key: `${step}:result`, phase: base, kind: "host", from: CLIENT, to: HOST, step: true,
            text: t(p.is_error ? "mcp.arrow.result_error" : "mcp.arrow.result", { tokens: tokens(p.tokens, p.estimated) }),
            isError: p.is_error, mv: `${step}:result` });
          blocks.push({ phase: base, kind: "result", key: `${step}:result`, arrow: result.key, payload: p, sent: sub });
          if (!sub) {
            ghost(base, `${base}:ghost-result`, HOST, MODEL, t("mcp.chips.tool_result"), t("mcp.ghosts.not_here"));
            ghost(base, `${base}:ghost-answer`, MODEL, HOST, t("mcp.chips.answer"), t("mcp.ghosts.not_here"));
            ghost(base, `${base}:ghost-user`, HOST, USER, t("mcp.chips.reply"), t("mcp.ghosts.see_harness"));
          }
        } else {
          markFailed(base, p);
        }
        break;
      }
      case "mcp_lab_read_ended": {
        const phase = phaseOf.get(base);
        if (phase) phase.end = p;
        if (p.status === "ok") {
          const content = add({ key: `${step}:content`, phase: base, kind: "host", from: CLIENT, to: HOST, step: true,
            text: t("mcp.arrow.content", { tokens: tokens(p.tokens, p.estimated) }) });
          blocks.push({ phase: base, kind: "resource", key: step, arrow: content.key, payload: p });
          ghost(base, `${base}:ghost-context`, HOST, MODEL, t("mcp.chips.in_context"), t("mcp.ghosts.if_added"));
        } else {
          markFailed(base, p);
        }
        break;
      }
      case "mcp_lab_prompt_ended": {
        const phase = phaseOf.get(base);
        if (phase) phase.end = p;
        if (p.status === "ok") {
          const count = (p.messages || []).length;
          const content = add({ key: `${step}:content`, phase: base, kind: "host", from: CLIENT, to: HOST, step: true,
            text: t("mcp.arrow.messages", { count, n: count, tokens: tokens(p.tokens, p.estimated) }) });
          blocks.push({ phase: base, kind: "prompt", key: step, arrow: content.key, payload: p });
          ghost(base, `${base}:ghost-message`, HOST, MODEL, t("mcp.chips.user_message"), t("mcp.ghosts.not_sent"));
        } else {
          markFailed(base, p);
        }
        break;
      }
      case "mcp_lab_model_started": {
        model = p.model || model;
        generating = step;
        const arrow = add({ key: step, phase: base, kind: "model", from: HOST, to: MODEL, step: true, read: true,
          chip: (p.sends || []).map((s) => s.label_text).join(" + "),
          text: tokens(p.prompt_tokens, p.estimated), cloud: p.model?.hosting === "network",
          startedAt: envelope.ts, mv: step });
        models.set(step, arrow);
        blocks.push({ phase: base, kind: "sent", key: step, arrow: arrow.key, payload: p, ended: null });
        break;
      }
      case "mcp_lab_model_ended": {
        if (generating === step) generating = null;
        const started = models.get(step);
        const sent = blocks.find((b) => b.kind === "sent" && b.key === step);
        if (sent) sent.ended = p;
        if (started) started.ended = true;
        if (p.outcome === "overflow") {
          if (started) {
            started.error = p.error_text;
            started.text = t("mcp.arrow.not_sent");
          }
          break;
        }
        const cloud = started?.cloud ?? false;
        let chip;
        let error = null;
        if (p.status === "cancelled") {
          chip = t("mcp.chips.stopped");
          error = t("mcp.error_kinds.stopped");
        } else if (p.status === "error") {
          chip = t("mcp.chips.failed");
          error = p.error_text || t(`mcp.error_kinds.${p.error_kind || "interrupted"}`);
        } else if (p.outcome === "tool_call" || p.outcome === "meta_call") {
          chip = t("mcp.chips.call", { tool: p.tool_call?.name ?? "" });
        } else if (p.outcome === "refused") {
          chip = p.tool_call ? t("mcp.chips.call", { tool: p.tool_call.name }) : t("mcp.chips.malformed");
          error = t("mcp.arrow.refused", { reason: p.refusal_text || "" });
        } else if (p.outcome === "cut") {
          chip = t("mcp.chips.cut");
          error = t("mcp.arrow.cut");
        } else {
          chip = p.direct ? t("mcp.chips.direct") : t("mcp.chips.answer");
        }
        const answer = add({ key: `${step}:out`, phase: base, kind: "model", from: MODEL, to: HOST, step: true,
          produced: true, chip, cloud, error, text: duration(p.duration_ms),
          json: p.tool_call ? p.tool_call.arguments_text : null, mv: p.outcome === "refused" ? `${step}:refused` : null });
        if (p.outcome === "refused") blocks.push({ phase: base, kind: "refused", key: `${step}:refused`, arrow: answer.key, payload: p });
        if (p.final && p.outcome === "answer") {
          const full = p.answer_text || "";
          // CAP-8: the row keeps the 60-char preview, its detail (click to expand, already
          // wired by `renderDetail`) shows the reply in full.
          add({ key: `${step}:reply`, phase: base, kind: "user", from: HOST, to: USER, step: true,
            text: quote(clip(full)), full: quote(full) });
          // CAP-8: the exchange's final answer, in full, read under its form.
          if (phaseOf.has(base)) phaseOf.get(base).answer = full;
          if (p.direct) note(base, `${step}:direct`, t("mcp.notes.direct"));
        }
        break;
      }
      case "mcp_lab_ask_ended": {
        const phase = phaseOf.get(base);
        if (phase) phase.end = p;
        if (p.outcome === "second_tool") note(base, `${base}:second`, t("mcp.notes.second_tool"), true);
        if (p.outcome === "max_calls") note(base, `${base}:max`, t("mcp.notes.max_calls", { n: p.calls }), true);
        if (p.status === "error" && p.outcome === null && p.error_text) note(base, `${base}:failure`, p.error_text, true);
        break;
      }
      case "mcp_lab_closed": {
        closed = p;
        const last = phases.at(-1);
        if (last) note(last.key, `closed${envelope.seq}`, t("mcp.notes.closed", { cause: t(`mcp.close_causes.${p.cause}`) }));
        break;
      }
      default:
        break;
    }
  }
  return { phases, arrows, blocks, connect, model, generating, closed, steps };
}

function primitivesText(end) {
  // C6: the names of the lists, not drawings (the text is read as a sentence and shown in a node).
  const part = (kind) => {
    const name = t(`mcp.tabs.${kind}`);
    if (!end.primitives?.[kind]) return `${name} ⊘`;
    const list = end[kind];
    return list ? `${name} ${fmt(list.length)}` : `${name} ?`;
  };
  return [part("tools"), part("resources"), part("prompts")].join(" · ");
}

// ---------- the Séquence ----------

let stepper = null;
let panes = null;
let layer = null; // the architecture's wires
let archModel = null; // the model the Architecture and « Avant MCP » were built for (story 17.3)
const rows = new Map(); // arrow key -> {li, sig}
const phaseNodes = new Map(); // phase key -> {section, list, toggle, meta, why, whyBox}
let current = null; // the arrow shown by the stepper
let shownIndex = -1;
let suspended = false; // the automatic scrolling, suspended by the user
let unseen = 0;
let programmatic = false;

function columnName(i) {
  const id = COLS[i];
  // Story 17.3: the model lifeline's name follows the active model's hosting (local/cloud).
  if (id === "model" && modelInfo()?.hosting === "network") {
    return text("columns.model.name_cloud_text") || text("columns.model.name_text") || id;
  }
  return text(`columns.${id}.name_text`) || id;
}

// The series' model once it called one (the Séquence and the Architecture replay that series),
// the active model before (story 17.3: never the hosting of a model that is not shown).
function modelInfo() {
  return store.model?.model || store.ask?.model || null;
}

function modelKey(model) {
  return model ? `${model.hosting}|${model.label}` : "";
}

// « glossary.yaml » and « HarnessLab » wrap between their parts in a narrow column, never in a word.
const HEAD_BREAKS = /(?<=[a-z])(?=[A-Z.])/;

function renderHeads() {
  const heads = $("mcp-heads");
  const lifelines = $("mcp-lifelines");
  if (heads.querySelectorAll(".mcp-head").length !== COLS.length) {
    heads.replaceChildren();
    lifelines.replaceChildren();
    COLS.forEach((id, i) => {
      const head = el("button", "mcp-head diagram-block");
      head.type = "button";
      head.dataset.col = id;
      head.append(el("span", "mcp-head-name"), el("small", "mcp-head-sub"));
      heads.append(head);
      lifelines.append(el("span", `mcp-lifeline mcp-lifeline-${id}`));
      reveal(head, false);
      reveal(lifelines.lastChild, false);
      void i;
    });
  }
  const server = store.model?.connect?.server ?? store.model?.phases?.[0]?.server ?? store.selected;
  const info = serverInfo(server);
  const model = modelInfo();
  const cloud = model?.hosting === "network";
  for (const head of heads.querySelectorAll(".mcp-head")) {
    const id = head.dataset.col;
    let name = columnName(COLS.indexOf(id));
    let sub = text(`columns.${id}.sub_text`);
    let globeMark = false; // C6: the globe before the name of a column that leaves the workstation
    head.classList.toggle("is-net", id === "server" && Boolean(info?.network));
    head.classList.toggle("is-model", id === "model");
    head.classList.toggle("is-cloud", id === "model" && cloud);
    if (id === "server") {
      sub = info?.label_text ?? "";
      globeMark = Boolean(info?.network);
    }
    if (id === "source") sub = info?.source_label_text ?? "";
    if (id === "model") {
      if (cloud) {
        name = t("mcp.columns.cloud", { provider: model.provider ?? "" });
        globeMark = true;
      }
      sub = model?.label ?? sub;
    }
    const nameEl = head.querySelector(".mcp-head-name");
    nameEl.replaceChildren();
    withBreaks(nameEl, name, HEAD_BREAKS);
    if (globeMark) prependPicto(nameEl, "globe");
    const subEl = head.querySelector(".mcp-head-sub");
    subEl.replaceChildren();
    withBreaks(subEl, sub, HEAD_BREAKS);
    // Story 17.3: the model's name can be long; the full text stays available on hover/a11y.
    if (id === "model" && sub) subEl.title = sub;
    else subEl.removeAttribute("title");
    explain(head, columnExplain(id, info));
  }
}

function analogy(piece) {
  const place = text(`restaurant.${piece}.place_text`);
  return place ? t("mcp.arch.analogy", { place, meaning: text(`restaurant.${piece}.meaning_text`) }) : "";
}

function columnExplain(id, info) {
  // Story 17.3: the model lifeline's explanation follows the active model's hosting too.
  const base = id === "model" && modelInfo()?.hosting === "network"
    ? text("columns.model.explain_cloud_text") || text("columns.model.explain_text")
    : text(`columns.${id}.explain_text`);
  const piece = { user: null, model: "model", host: "host", client: "client", source: "source",
    server: info?.network ? "server_http" : "server_stdio" }[id];
  const extra = id === "source" ? info?.source_explain_text : null;
  return [base, extra, piece ? analogy(piece) : ""].filter(Boolean).join("\n");
}

// Where a line starts and how long it is, on a grid of six equal columns and their gaps.
function geometry(from, to) {
  const lo = Math.min(from, to);
  const hi = Math.max(from, to);
  const col = "((100% - 5 * var(--mcp-col-gap)) / 6)";
  return {
    left: `calc(${col} * ${lo + 0.5} + var(--mcp-col-gap) * ${lo})`,
    width: `calc(${col} * ${hi - lo} + var(--mcp-col-gap) * ${hi - lo})`,
    right: to > from,
    span: `${lo + 1} / ${hi + 2}`,
  };
}

function originTag(arrow) {
  if (arrow.kind === "ghost") return arrow.ghostTag;
  return t(`mcp.origins.${arrow.kind === "user" ? "host" : arrow.kind}`);
}

// The arrow's name for a screen reader, after its visible text (EXPERIENCE.md, Accessibilité).
function arrowFragments(arrow) {
  const parts = [];
  if (arrow.net && arrow.kind === "rpc") parts.push(t("mcp.a11y.network"));
  if (arrow.cloud) parts.push(t("mcp.a11y.network"));
  if (arrow.kind === "rpc") parts.push(t(`mcp.a11y.${arrow.noReply ? "notification" : arrow.messageType === "request" ? "request" : "response"}`));
  parts.push(originTag(arrow));
  if (arrow.error) parts.push(t("mcp.a11y.error", { reason: arrow.error }));
  if (arrow.timing) parts.push(timingText(arrow.timing));
  return `, ${parts.filter(Boolean).join(", ")}`;
}

function timingText(timing) {
  return t(timing.kind === "round_trip" ? "mcp.time.round_trip" : "mcp.time.at", { time: duration(timing.ms) });
}

function arrowLabel(arrow) {
  return [arrow.method, arrow.chip, arrow.text].filter(Boolean).join(" ");
}

function renderArrow(arrow, li) {
  li.className = `mcp-row k-${arrow.kind}`;
  li.classList.toggle("is-net", Boolean(arrow.net || arrow.cloud));
  li.classList.toggle("is-error", Boolean(arrow.error || arrow.isError));
  li.classList.toggle("no-reply", Boolean(arrow.noReply || arrow.kind === "ghost"));
  // A request left without an answer (AD-27: timeout, lost, unreachable, guard, stopped).
  li.classList.toggle("is-unanswered", Boolean(arrow.unanswered));
  li.dataset.key = arrow.key;
  li.dataset.kind = arrow.kind;
  li.dataset.from = COLS[arrow.from];
  li.dataset.to = COLS[arrow.to];
  if (arrow.method) li.dataset.method = arrow.method;
  else delete li.dataset.method;
  li.replaceChildren();
  const g = geometry(arrow.from, arrow.to);
  const interactive = arrow.kind !== "note" && arrow.kind !== "ghost";
  const body = el(interactive ? "button" : "div", "mcp-arrow");
  if (interactive) {
    body.type = "button";
    body.tabIndex = -1;
    body.setAttribute("aria-expanded", "false");
  }
  const cap = el("span", "mcp-cap");
  cap.style.gridColumn = arrow.kind === "note" ? "3 / 7" : g.span;
  if (arrow.kind === "note") {
    cap.append(prependPicto(el("span", `mcp-tag ${arrow.error ? "is-error" : "is-ghost"}`, arrow.text), arrow.error ? "cross" : "info"));
    body.append(cap);
    li.append(body);
    return;
  }
  body.append(srOnly(t("mcp.a11y.from_to", { from: columnName(arrow.from), to: columnName(arrow.to) })));
  if (arrow.kind === "rpc") {
    const chip = el("span", "mcp-method-chip diagram-block", arrow.method || "—");
    if (arrow.net) prependPicto(chip, "globe");
    chip.lang = "en";
    cap.append(chip);
  } else if (arrow.kind === "model" || (arrow.kind === "ghost" && arrow.chip)) {
    const chip = el("span", `mcp-model-chip diagram-block ${arrow.produced ? "is-produced" : "is-read"}`, arrow.chip);
    if (arrow.cloud) prependPicto(chip, "globe");
    cap.append(chip);
  }
  if (arrow.text) {
    const caption = el("span", "mcp-caption", arrow.text);
    if (!cap.querySelector(".diagram-block")) caption.classList.add("diagram-block");
    cap.append(caption);
  }
  if (arrow.kind === "model" && arrow.read && !arrow.ended && arrow.startedAt) {
    const chrono = el("span", "mcp-chrono");
    chrono.dataset.since = arrow.startedAt;
    chrono.setAttribute("aria-hidden", "true");
    cap.append(chrono);
  }
  if (arrow.timing) cap.append(el("span", "mcp-timing", timingText(arrow.timing)));
  if ((arrow.noReply || arrow.unanswered) && arrow.kind === "rpc") cap.append(el("span", "mcp-tag", t("mcp.tags.no_reply")));
  if (arrow.tag) cap.append(el("span", `mcp-tag ${arrow.kind === "source" ? "is-ghost" : "is-who"}`, arrow.tag));
  if (arrow.isError) cap.append(el("span", "mcp-tag is-error", "isError"));
  if (arrow.kind === "ghost") cap.append(el("span", "mcp-tag is-ghost", arrow.ghostTag));
  if (arrow.error && arrow.kind !== "note") cap.append(el("span", "mcp-reason", arrow.stopped ? t("mcp.arrow.stopped") : arrow.error));
  const line = el("span", `mcp-line ${g.right ? "to-right" : "to-left"}`);
  line.style.left = g.left;
  line.style.width = g.width;
  line.setAttribute("aria-hidden", "true");
  body.append(cap, line);
  if (arrow.error) {
    const x = el("span", "mcp-x");
    x.appendChild(picto("cross"));
    x.setAttribute("aria-hidden", "true");
    x.style.left = `calc(${g.left} + ${g.right ? g.width : "0px"})`;
    body.append(x);
  }
  if (arrow.kind === "ghost") body.append(srOnly(t("mcp.a11y.ghost", { tag: arrow.ghostTag })));
  else body.append(srOnly(arrowFragments(arrow)));
  li.append(body);
  if (interactive) {
    const detail = renderDetail(arrow);
    detail.id = `mcp-detail-${arrow.key.replace(/[^\w-]/g, "_")}`;
    detail.hidden = true;
    body.setAttribute("aria-controls", detail.id);
    body.addEventListener("click", () => {
      detail.hidden = !detail.hidden;
      body.setAttribute("aria-expanded", String(!detail.hidden));
      openDetails[detail.hidden ? "delete" : "add"](arrow.key);
    });
    if (openDetails.has(arrow.key)) {
      detail.hidden = false;
      body.setAttribute("aria-expanded", "true");
    }
    li.append(detail);
  }
}

const openDetails = new Set();

function renderDetail(arrow) {
  const box = el("div", "mcp-message-detail");
  box.classList.toggle("is-net", Boolean(arrow.net || arrow.cloud));
  box.classList.toggle("is-model", arrow.kind === "model");
  box.classList.toggle("is-error", Boolean(arrow.error || arrow.isError));
  const head = el("div", "mcp-detail-head");
  head.append(
    el("span", "mcp-detail-way", t("mcp.detail.way", { from: columnName(arrow.from), to: columnName(arrow.to) })),
    el("span", "mcp-tag", originTag(arrow))
  );
  box.append(head, el("p", "mcp-detail-caption", arrowLabel(arrow)));
  // CAP-8: the reply's full text (never clipped), under its 60-char preview.
  if (arrow.full) box.append(el("p", "mcp-detail-text", t("mcp.detail.reply", { text: arrow.full })));
  const why = arrow.kind === "rpc" ? text(`methods.${arrow.method}`) : arrow.explain;
  if (why) box.append(el("p", "mcp-detail-text", why));
  if (arrow.error) box.append(el("p", "mcp-detail-error", t("mcp.a11y.error", { reason: arrow.error })));
  if (arrow.call) {
    const call = arrow.call;
    box.append(el("p", "mcp-detail-text", t("mcp.detail.model_call", {
      prompt: tokens(call.prompt_tokens, call.usage_source === "estimate"),
      output: tokens(call.output_tokens, call.usage_source === "estimate"),
      time: duration(call.duration_ms),
    })));
  }
  if (arrow.outbound) box.append(outboundPayload(arrow.outbound));
  if (arrow.json) {
    const pre = el("pre", "mcp-json", pretty(arrow.json));
    pre.lang = "en";
    pre.tabIndex = 0;
    pre.setAttribute("role", "region");
    pre.setAttribute("aria-label", t("mcp.detail.json", { method: arrow.method || arrow.chip || "" }));
    box.append(pre);
  }
  return box;
}

// The request that left the workstation (`outbound-payload`, as the atelier's Orchestration).
function outboundPayload(request) {
  const box = el("div", "mcp-outbound");
  box.append(prependPicto(el("div", "mcp-outbound-head", t("mcp.detail.outbound")), "globe"));
  box.append(el("p", "mcp-outbound-line", `${request.method} ${request.url}`));
  if ((request.headers || []).length) {
    const details = el("details", "mcp-outbound-headers");
    details.append(el("summary", null, t("mcp.detail.headers")));
    details.append(el("pre", "mcp-json", request.headers.map((h) => `${h.name}: ${h.value}`).join("\n")));
    box.append(details);
  }
  if (request.body) {
    const pre = el("pre", "mcp-json", pretty(request.body));
    pre.lang = "en";
    pre.tabIndex = 0;
    pre.setAttribute("role", "region");
    pre.setAttribute("aria-label", t("mcp.detail.body"));
    box.append(pre);
  }
  return box;
}

// V12: a stateless opening has no handshake, except after a fallback, where it did take place
// (known at the phase's end).
const isStateless = (phase) => phase.start?.revision === "stateless" && !phase.end?.revision_fallback_text;

function phaseTitle(phase) {
  const server = serverLabel(phase.server);
  switch (phase.exchange) {
    case "connect":
      return t(isStateless(phase) ? "mcp.phase.connect_stateless" : "mcp.phase.connect", { server });
    case "call":
      return t(phase.by === "model" ? "mcp.phase.call_model" : "mcp.phase.call_hand");
    case "read":
      return t("mcp.phase.read", { uri: phase.start.uri });
    case "prompt":
      return t("mcp.phase.prompt", { name: phase.start.prompt });
    default:
      if (phase.by === "model") return t("mcp.phase.call_model");
      return t("mcp.phase.ask", { name: phase.start.uri || phase.start.prompt || "" });
  }
}

function phaseSummary(phase) {
  const end = phase.end;
  if (!end) return t("mcp.phase.running");
  if (end.status === "cancelled") return t("mcp.phase.stopped");
  // A failure first, whatever the exchange (an `ask`'s `outcome` says its own end).
  if (end.status !== "ok" && !end.outcome) {
    const reason = end.error_text || (end.error_kind ? t(`mcp.error_kinds.${end.error_kind}`) : "");
    return t("mcp.phase.failed", { reason: clip(reason, MAX_ABOUT) });
  }
  const time = duration(end.duration_ms);
  if (phase.exchange === "connect") {
    return t("mcp.phase.opened", { time, lists: primitivesText(end) });
  }
  if (phase.exchange === "call") {
    const said = t("mcp.phase.call_summary", { tool: end.tool, time });
    return end.is_error ? `${said} · isError` : said;
  }
  if (phase.exchange === "ask") {
    const parts = [time, end.share_text, end.outcome ? t(`mcp.outcomes.${end.outcome}`) : null];
    return parts.filter(Boolean).join(" · ");
  }
  if (end.status !== "ok") return t("mcp.phase.failed", { reason: clip(end.error_text || "", MAX_ABOUT) });
  return time;
}

// The texts of a phase's « Pourquoi ». « Par le modèle » is an `ask` without `of`: the phase
// of a tool call. G8: a stateless opening (`isStateless`). S32: why it has none is a text on the protocol's
// versions, kept in « Révision du protocole »: no « Pourquoi » here (null).
function phaseWhyKey(phase) {
  const kind = phase.exchange === "ask" && phase.by === "model" ? "call" : phase.exchange;
  return kind === "connect" && isStateless(phase) ? null : `phases.${kind}`;
}

function renderPhaseWhy(node, phase) {
  const key = phaseWhyKey(phase);
  node.why.hidden = !key;
  if (!key) return;
  node.why.textContent = text(`${key}.why_label_text`);
  node.whyBox.textContent = text(`${key}.why_text`);
}

function phaseNode(phase) {
  let node = phaseNodes.get(phase.key);
  if (node) return node;
  const section = el("section", "mcp-phase");
  section.dataset.phase = phase.key;
  const heading = el("h3", "mcp-phase-header");
  const toggle = el("button", "mcp-phase-toggle");
  toggle.type = "button";
  const list = el("ol", "mcp-arrows");
  list.id = `mcp-phase-${phase.key}`;
  toggle.setAttribute("aria-controls", list.id);
  toggle.setAttribute("aria-expanded", "true");
  const chevron = el("span", "mcp-chevron", "▾");
  chevron.setAttribute("aria-hidden", "true");
  const title = el("span", "mcp-phase-title");
  const meta = el("span", "mcp-phase-meta");
  toggle.append(chevron, title, meta);
  heading.append(toggle);
  const why = el("button", "mcp-phase-why");
  why.type = "button";
  const whyBox = el("p", "mcp-phase-explain");
  whyBox.id = `mcp-why-${phase.key}`;
  whyBox.hidden = true;
  why.setAttribute("aria-expanded", "false");
  why.setAttribute("aria-controls", whyBox.id);
  why.addEventListener("click", () => {
    whyBox.hidden = !whyBox.hidden;
    why.setAttribute("aria-expanded", String(!whyBox.hidden));
  });
  toggle.addEventListener("click", () => setFolded(phase.key, toggle.getAttribute("aria-expanded") === "true"));
  section.append(heading, why, whyBox, list);
  $("mcp-seq").append(section);
  node = { section, heading, list, toggle, title, meta, why, whyBox };
  phaseNodes.set(phase.key, node);
  reveal(section, false);
  return node;
}

function setFolded(key, folded) {
  const node = phaseNodes.get(key);
  if (!node) return;
  node.toggle.setAttribute("aria-expanded", String(!folded));
  node.list.hidden = folded;
  node.section.classList.toggle("is-folded", folded);
  updateRoving();
  layer?.schedule();
}

function clearSequence() {
  $("mcp-seq").replaceChildren();
  rows.clear();
  phaseNodes.clear();
  openDetails.clear();
  current = null;
  shownIndex = -1;
  unseen = 0;
  renderNewChip();
}

// Draws what `frames` gave, row by row: a row is created once, rebuilt only when its data
// changed, never the whole list (EXPERIENCE.md: the list is never rebuilt during a session).
function renderSequence(model, { restoring = false } = {}) {
  const startedPhases = [];
  for (const phase of model.phases) {
    const fresh = !phaseNodes.has(phase.key);
    const node = phaseNode(phase);
    node.title.textContent = phaseTitle(phase);
    node.meta.textContent = ` · ${phaseSummary(phase)}`;
    renderPhaseWhy(node, phase); // G8: the fallback is only known at the end
    if (fresh) startedPhases.push(phase.key);
  }
  for (const arrow of model.arrows) {
    const node = phaseNodes.get(arrow.phase) ?? phaseNodes.get(model.phases.at(-1)?.key);
    if (!node) continue;
    const sig = JSON.stringify(arrow);
    let entry = rows.get(arrow.key);
    if (!entry) {
      const li = el("li");
      node.list.append(li);
      entry = { li, sig: null };
      rows.set(arrow.key, entry);
      reveal(li, false);
      li.classList.add("mcp-ahead");
    }
    if (entry.sig !== sig) {
      const wasAhead = entry.li.classList.contains("mcp-ahead");
      const unrevealed = entry.li.classList.contains("diagram-unrevealed");
      renderArrow(arrow, entry.li);
      entry.li.classList.toggle("mcp-ahead", wasAhead);
      entry.li.classList.toggle("diagram-unrevealed", unrevealed);
      entry.sig = sig;
    }
  }
  // A new phase folds the former ones, but the one holding the focus (EXPERIENCE.md); a reload
  // folds every phase but the last.
  if (restoring) {
    const last = model.phases.at(-1)?.key;
    for (const key of phaseNodes.keys()) setFolded(key, key !== last);
  } else if (startedPhases.length) {
    for (const key of phaseNodes.keys()) {
      if (startedPhases.includes(key)) continue;
      const node = phaseNodes.get(key);
      if (!node.section.contains(document.activeElement)) setFolded(key, true);
    }
  }
  $("mcp-seq-empty").hidden = model.phases.length > 0;
}

// G1: the protocol version of the last connection, as the connection negotiated it (the
// `protocol_version` of `mcp_lab_connect_ended`), never a constant of the page. Once the
// connection is closed (`mcp_lab_closed`: stop, lost, reset), no version is shown any more.
// S32: written once, on the connected server's card; without a connection, the line waits in
// « Révision du protocole ».
function renderVersion(model) {
  const connect = model?.closed ? null : model?.connect;
  const version = connect?.status === "ok" ? connect.protocol_version : null;
  const node = $("mcp-version");
  node.textContent = version ? text("revisions.version_text", { version }) : text("revisions.version_waiting_text");
  node.dataset.version = version || "";
  // G8: a fallback on the handshake is said under the version, as the session wrote it.
  const fallback = $("mcp-revision-fallback");
  fallback.textContent = (version && connect.revision_fallback_text) || "";
  fallback.hidden = !fallback.textContent;
  const card = version ? $("mcp-servers").querySelector(`[data-server="${connect.server}"] .mcp-server-version`) : null;
  const home = card ?? $("mcp-version-home");
  if (node.parentElement !== home) home.append(node, fallback);
}

function renderRevisions() {
  for (const [id, key] of [["mcp-revisions-new", "new_items"], ["mcp-revisions-existing", "existing_items"]]) {
    const list = $(id);
    list.replaceChildren(...(store.content?.revisions?.[key] ?? []).map((item) => withBreaks(el("li"), item, /(?<=\/)/)));
  }
}

// ---------- what a step shows (progressive discovery, AD-28) ----------

function archNode(col, server) {
  const id = COLS[col];
  if (id === "client" || id === "server" || id === "source") return `${id}-${server}`;
  return id;
}

function wireOf(arrow) {
  const pair = [arrow.from, arrow.to].sort((a, b) => a - b).join("");
  return { "02": "user", "12": "model", "34": `t-${arrow.server}`, "45": `s-${arrow.server}` }[pair] ?? null;
}

function revealedAt(index) {
  const model = store.model;
  const cols = new Set();
  const nodes = new Set();
  const wires = new Set();
  const keys = new Set();
  let prims = false;
  if (!model) return { cols, nodes, wires, keys, prims };
  for (const arrow of model.arrows) {
    if (index < 0 || arrow.revealAt > index) continue;
    keys.add(arrow.key);
    if (arrow.kind === "note") continue;
    cols.add(arrow.from);
    cols.add(arrow.to);
    if (arrow.kind === "ghost") continue;
    nodes.add(archNode(arrow.from, arrow.server));
    nodes.add(archNode(arrow.to, arrow.server));
    const w = wireOf(arrow);
    if (w) wires.add(w);
    if (arrow.prims) prims = true;
  }
  return { cols, nodes, wires, keys, prims };
}

function onShow(arrow, index) {
  shownIndex = index;
  current = arrow ? store.model?.arrows.find((a) => a.key === arrow.key) ?? arrow : null;
  const seen = revealedAt(index);
  for (const a of store.model?.arrows ?? []) {
    const entry = rows.get(a.key);
    if (!entry) continue;
    const on = seen.keys.has(a.key);
    reveal(entry.li, on);
    entry.li.classList.toggle("mcp-ahead", !on);
  }
  for (const phase of store.model?.phases ?? []) {
    const node = phaseNodes.get(phase.key);
    const on = (store.model.arrows || []).some((a) => a.phase === phase.key && seen.keys.has(a.key));
    reveal(node.section, on);
    node.section.classList.toggle("mcp-ahead", !on);
  }
  const heads = [...$("mcp-heads").querySelectorAll(".mcp-head")];
  heads.forEach((head, i) => reveal(head, seen.cols.has(i)));
  [...$("mcp-lifelines").children].forEach((line, i) => reveal(line, seen.cols.has(i)));
  // The current arrow: ▶, its chip lit, its two heads, its phase open, kept in view.
  for (const entry of rows.values()) {
    entry.li.classList.remove("is-current");
    entry.li.querySelector(".mcp-arrow")?.removeAttribute("aria-current");
  }
  const entry = current ? rows.get(current.key) : null;
  light($("mcp-seq"), entry ? entry.li.querySelector(".mcp-cap .diagram-block") : null);
  light($("mcp-heads"), current ? [heads[current.from], heads[current.to]] : null);
  if (entry) {
    entry.li.classList.add("is-current");
    entry.li.querySelector(".mcp-arrow")?.setAttribute("aria-current", "step");
    const node = phaseNodes.get(current.phase);
    if (node && node.list.hidden) setFolded(current.phase, false);
    if (!suspended && !$("mcp-seq").contains(document.activeElement)) {
      programmatic = true;
      const { scrollX, scrollY } = window;
      entry.li.scrollIntoView({ block: "nearest" });
      window.scrollTo(scrollX, scrollY); // S32: windows stacked, only « Les échanges » scrolls
      requestAnimationFrame(() => (programmatic = false));
    } else if (stepper?.live) {
      unseen += 1;
      renderNewChip();
    }
  }
  updateRoving();
  renderArchReveal(seen);
  renderModelReveal(seen);
  updateColumns();
  renderNow();
}

function renderNewChip() {
  const chip = $("mcp-new-messages");
  chip.hidden = !(suspended && unseen > 0);
  chip.textContent = t("mcp.seq.new_messages", { count: unseen, n: unseen });
}

// One tab stop for the arrows (roving tabindex): the current arrow, else the first one shown.
function visibleArrows() {
  return [...$("mcp-seq").querySelectorAll("li:not(.mcp-ahead) > button.mcp-arrow")].filter(
    (b) => !b.closest("ol").hidden
  );
}

function updateRoving() {
  const buttons = visibleArrows();
  const currentButton = current ? rows.get(current.key)?.li.querySelector("button.mcp-arrow") : null;
  const holder = buttons.includes(currentButton) ? currentButton : buttons[0];
  for (const button of $("mcp-seq").querySelectorAll("button.mcp-arrow")) button.tabIndex = button === holder ? 0 : -1;
}

function onSequenceKey(event) {
  const target = event.target.closest?.("button.mcp-arrow");
  if (!target) return;
  const buttons = visibleArrows();
  const at = buttons.indexOf(target);
  let next = null;
  if (event.key === "ArrowDown") next = buttons[Math.min(at + 1, buttons.length - 1)];
  else if (event.key === "ArrowUp") next = buttons[Math.max(at - 1, 0)];
  else if (event.key === "Home") next = buttons[0];
  else if (event.key === "End") next = buttons.at(-1);
  if (!next) return;
  event.preventDefault();
  for (const button of buttons) button.tabIndex = button === next ? 0 : -1;
  next.focus();
}

function describeStep(arrow) {
  const known = store.model?.arrows.find((a) => a.key === arrow.key) ?? arrow;
  return t("mcp.a11y.step", { from: columnName(known.from), to: columnName(known.to), label: arrowLabel(known) });
}

// ---------- Ce que le harnais voit: what enters the model's context, the step under way ----------

const blockNodes = new Map(); // block key -> {node, sig}
let toolsKey = null;

function sentence(className, value) {
  return el("p", className, value);
}

function chooserBadge(kind) {
  const label = t(`mcp.choosers.${kind}`);
  return el("span", `mcp-badge is-${kind}`, label);
}

// « Ce que le modèle reçoit exactement », folded: the « outils » block and its weights, then the
// contexts of the exchanges that are not under the form (`placeBlocks`).
function renderModelPane(model) {
  const body = $("mcp-model-body");
  const connect = model?.connect;
  const ready = connect?.status === "ok";
  const key = ready ? model.phases[0].key : null;
  if (toolsKey !== key) {
    for (const { node } of blockNodes.values()) node.remove();
    blockNodes.clear();
    body.replaceChildren();
    toolsKey = key;
    if (ready) {
      const early = sentence("mcp-note", t("mcp.model.not_yet"));
      early.id = "mcp-tools-early";
      const outside = sentence("mcp-note", text("outside_text"));
      outside.dataset.mv = "tools";
      const others = el("div", "mcp-other-blocks");
      others.id = "mcp-other-blocks";
      const title = el("h4", "mcp-model-title", t("mcp.model.others"));
      title.id = "mcp-others-title";
      body.append(early, toolsBlock(connect), outside, title, others);
    }
  }
  $("mcp-model-fold").hidden = !ready;
  if (!ready) return;
  for (const block of model.blocks) {
    const sig = JSON.stringify(block);
    const entry = blockNodes.get(block.key);
    if (entry && entry.sig === sig) continue;
    const node = contextBlock(block, model);
    node.dataset.mv = block.arrow;
    if (entry) entry.node.replaceWith(node);
    else $("mcp-other-blocks").append(node);
    reveal(node, false);
    blockNodes.set(block.key, { node, sig, block });
  }
}

// S33: a context is read where it was asked for: under the form of its element. The others wait
// in « Ce que le modèle reçoit exactement ». A node moves only when its place changes: a redraw
// keeps its scroll and its focus.
function placeBlocks() {
  const { out, sent } = shownPhases();
  const places = { "mcp-run-out": [], "mcp-run-sent": [], "mcp-other-blocks": [] };
  for (const { phase, key } of store.model?.blocks ?? []) {
    const node = blockNodes.get(key)?.node;
    if (!node) continue;
    const where = phase === out?.key ? "mcp-run-out" : phase === sent?.key ? "mcp-run-sent" : "mcp-other-blocks";
    places[where].push(node);
  }
  let moved = false;
  for (const [id, nodes] of Object.entries(places)) {
    const place = $(id);
    if (!place) continue;
    if (nodes.length === place.children.length && nodes.every((node, i) => node === place.children[i])) continue;
    place.replaceChildren(...nodes);
    moved = true;
  }
  if (moved) renderModelReveal(revealedAt(shownIndex));
  const title = $("mcp-others-title");
  if (title) title.hidden = !places["mcp-other-blocks"].length;
}

function toolsBlock(connect) {
  const wrap = el("div", "mcp-tools-wrap");
  wrap.dataset.mv = "tools";
  if (!connect.tools) {
    const failed = (connect.list_errors || []).find((e) => e.method === "tools/list");
    wrap.append(sentence("mcp-note", failed ? t("mcp.lists.failed_tools", { reason: failed.error_text }) : t("mcp.lists.no_tools_announced")));
    return wrap;
  }
  const switcher = segmented("mcp-doc-mode", t("mcp.model.doc_mode"), [
    ["full", t("mcp.model.full")],
    ["lazy", t("mcp.model.lazy")],
  ], () => store.docMode, (value) => {
    store.docMode = value;
    fillTools(block, connect);
    say(t("mcp.model.total_said", { mode: t(`mcp.model.${value}`), total: tokens(totalOf(connect), connect.estimated) }));
  });
  wrap.append(switcher);
  const block = el("div", "mcp-context-block is-tools");
  wrap.append(block);
  fillTools(block, connect);
  return wrap;
}

const totalOf = (connect) => (store.docMode === "lazy" ? connect.lazy_tokens : connect.full_tokens);

// A tool's name in the table: the line may wrap after an underscore (a place between its parts).
function nameCell(value) {
  const cell = el("td", "mcp-code");
  cell.lang = "en";
  return withBreaks(cell, String(value ?? ""), /(?<=_)/);
}

// The text, with a place to wrap at each `at` (a long identifier in a narrow window).
function withBreaks(node, value, at) {
  value.split(at).forEach((part, i) => {
    if (i) node.append(document.createElement("wbr"));
    node.append(part);
  });
  return node;
}

function fillTools(block, connect) {
  block.replaceChildren();
  const head = el("h3", "mcp-block-title", t("mcp.model.tools_block"));
  head.append(chooserBadge("model"));
  const help = el("button", "mcp-info", "ⓘ");
  help.type = "button";
  help.setAttribute("aria-label", t("mcp.model.tools_help"));
  head.append(help);
  explain(help, text("tools_help_text"));
  block.append(head);
  const total = el("p", "mcp-total");
  total.append(el("span", "mcp-total-number", fmt(totalOf(connect))), el("span", "mcp-note", ` ${t("mcp.tokens_word")} · ${t(connect.estimated ? "mcp.model.estimated" : "mcp.model.counted")}`));
  block.append(total);
  const table = el("table", "mcp-weights");
  const headRow = el("tr");
  headRow.append(el("th", null, t(store.docMode === "lazy" ? "mcp.model.catalog_line" : "mcp.model.tool")), el("th", null, t("mcp.tokens_word")));
  const thead = el("thead");
  thead.append(headRow);
  const tbody = el("tbody");
  for (const tool of connect.tools) {
    const row = el("tr");
    const name = nameCell(store.docMode === "lazy" ? tool.line_text : tool.name);
    row.append(name, el("td", "mcp-number", fmt(store.docMode === "lazy" ? tool.line_tokens : tool.doc_tokens)));
    tbody.append(row);
  }
  if (store.docMode === "lazy" && connect.load_tool_doc_tokens != null) {
    const row = el("tr");
    row.append(el("td", "mcp-code", t("mcp.model.load_tool_doc")), el("td", "mcp-number", fmt(connect.load_tool_doc_tokens)));
    tbody.append(row);
  }
  table.append(thead, tbody);
  block.append(table);
  const toggle = el("button", "mcp-link", t("mcp.model.show_json"));
  toggle.type = "button";
  const pre = el("pre", "mcp-json", store.docMode === "lazy"
    ? pretty(connect.lazy_definition_text || "")
    : JSON.stringify(connect.tools.map((tool) => JSON.parse(tool.definition_text)), null, 2));
  pre.textContent = clip(pre.textContent, MAX_JSON);
  pre.lang = "en";
  pre.id = "mcp-tools-json";
  pre.hidden = true;
  pre.tabIndex = 0;
  pre.setAttribute("role", "region");
  pre.setAttribute("aria-label", t("mcp.model.json_label"));
  toggle.setAttribute("aria-expanded", "false");
  toggle.setAttribute("aria-controls", pre.id);
  toggle.title = text("context_help_text");
  toggle.addEventListener("click", () => {
    pre.hidden = !pre.hidden;
    toggle.setAttribute("aria-expanded", String(!pre.hidden));
  });
  block.append(toggle, pre);
}

function contextBlock(block, model) {
  const p = block.payload;
  const node = el("div", `mcp-context-block is-${block.kind}`);
  const head = el("h3", "mcp-block-title");
  node.append(head);
  if (block.kind === "sent") {
    const index = p.index;
    head.append(t("mcp.model.sent"), el("span", "mcp-tag", t("mcp.model.call_index", { n: index })));
    const parts = el("ul", "mcp-sends");
    for (const send of p.sends || []) {
      const item = el("li");
      item.append(el("span", null, send.label_text), el("span", "mcp-number", tokens(send.tokens)));
      parts.append(item);
    }
    node.append(parts);
    node.append(sentence("mcp-block-line", t("mcp.model.sent_total", { tokens: tokens(p.prompt_tokens, p.estimated) })));
    if (p.doc_mode === "none") node.append(sentence("mcp-block-line", t("mcp.model.no_tools_sent")));
    if (p.model?.hosting === "network") node.append(prependPicto(sentence("mcp-block-line", t("mcp.model.left_for", { provider: p.model.provider ?? "" })), "globe"));
    if (block.ended) {
      node.append(sentence("mcp-block-line", t("mcp.model.generated", { time: duration(block.ended.duration_ms) })));
      if (block.ended.reasoning_cut) node.append(sentence("mcp-block-line", t("mcp.model.reasoning_cut")));
      if (block.ended.outcome === "overflow") {
        head.append(el("span", "mcp-tag is-error", t("mcp.model.not_sent")));
        node.append(sentence("mcp-block-line", block.ended.error_text || ""));
      }
    }
    node.append(sentence("mcp-note", t("mcp.model.no_system_prompt")));
  } else if (block.kind === "result") {
    head.append(t("mcp.model.result"), el("span", "mcp-number", tokens(p.tokens, p.estimated)));
    if (p.is_error) head.append(el("span", "mcp-tag is-error", "isError"));
    node.append(sentence("mcp-note", block.sent ? t("mcp.model.result_sent") : t("mcp.model.result_hand")));
    if (!block.sent) node.append(sentence("mcp-note", text("reinjected_help_text")));
    node.append(contextText(p.text || "", t("mcp.model.result")));
    if (p.truncated) node.append(sentence("mcp-note", t("mcp.model.truncated", { kept: p.truncated.tokens, total: p.truncated.total_tokens })));
  } else if (block.kind === "resource") {
    head.append(t("mcp.model.resource"), el("span", "mcp-number", tokens(p.tokens, p.estimated)), chooserBadge("app"));
    const sent = sentAfter(model, block.key);
    node.append(sentence("mcp-note", t(sent ? "mcp.model.resource_sent" : "mcp.model.resource_waits")));
    node.append(contextText(p.text || "", t("mcp.model.resource")));
  } else if (block.kind === "prompt") {
    head.append(t("mcp.model.prompt"), el("span", "mcp-number", tokens(p.tokens, p.estimated)), chooserBadge("user"));
    const sent = sentAfter(model, block.key);
    node.append(sentence("mcp-note", t(sent ? "mcp.model.prompt_sent" : "mcp.model.prompt_waits")));
    node.append(contextText((p.messages || []).map((m) => `${m.role} : ${m.text}`).join("\n\n"), t("mcp.model.prompt")));
  } else if (block.kind === "refused") {
    head.append(t("mcp.model.refused"), el("span", "mcp-tag is-error", t("mcp.outcomes.refused")));
    node.append(sentence("mcp-block-line", p.refusal_text || ""));
  }
  return node;
}

// A text from the server, in its own scrolling frame, reached by the keyboard.
function contextText(value, name) {
  const pre = el("pre", "mcp-text", clip(value, MAX_TEXT));
  pre.tabIndex = 0;
  pre.setAttribute("role", "region");
  pre.setAttribute("aria-label", name);
  return pre;
}

function sentAfter(model, step) {
  return model.phases.some((phase) => phase.exchange === "ask" && phase.start.of === step);
}

function renderModelReveal(seen) {
  const toolsShown = [...seen.keys].some((key) => store.model?.arrows.find((a) => a.key === key)?.mv === "tools");
  for (const node of $("mcp-harness-body").querySelectorAll("[data-mv]")) {
    const key = node.dataset.mv;
    // Under the form, a context stays shown at any step replayed: its button sends it.
    const on = key === "tools" ? toolsShown : seen.keys.has(key) || Boolean(node.closest("#mcp-run"));
    reveal(node, on);
    node.classList.toggle("mcp-ahead", !on);
  }
  const early = $("mcp-tools-early");
  if (early) early.hidden = toolsShown;
}

// S33: the step of the connection shown by the stepper (live, the one under way): the last
// request of the connection already shown. `null` once its lists are given to the host.
function connectionStep() {
  const phase = store.model?.phases[0];
  if (phase?.exchange !== "connect") return null;
  let step = "start";
  for (const arrow of store.model.arrows) {
    if (arrow.phase !== phase.key || arrow.revealAt > shownIndex) continue;
    if (arrow.prims) return null;
    if (arrow.kind === "rpc" && arrow.from === CLIENT && store.content?.steps?.[arrow.method]) step = arrow.method;
  }
  return step;
}

// What the harness is asking for and why, then what to do. Written only when it changes: a live
// region said once.
function renderNow() {
  const box = $("mcp-now");
  const connect = store.model?.connect;
  const failed = connect && connect.status !== "ok";
  const last = shownIndex >= (store.model?.steps ?? 0) - 1;
  const step = store.model?.phases.length && !(failed && last) ? connectionStep() : null;
  let lead = "";
  let said = text("tools_empty_text");
  if (step) {
    lead = t(connect || !stepper?.live ? "mcp.now.step" : "mcp.now.live");
    said = text(`steps.${step}`);
  } else if (failed) {
    said = t("mcp.model.failed", { server: serverLabel(connect.server) });
  } else if (connection()) {
    const any = KINDS_SHOWN.some(([kind]) => connect[kind]?.length);
    said = t(any ? "mcp.now.try" : "mcp.now.nothing", { server: serverLabel(connect.server) });
  }
  const key = `${lead}|${said}`;
  if (box.dataset.said === key) return;
  box.dataset.said = key;
  box.classList.toggle("is-step", Boolean(step));
  box.replaceChildren(...(lead ? [el("strong", null, lead), " "] : []), said);
}

// ---------- Architecture ----------

function archBlock(className, node, label) {
  const button = el("button", `${className} diagram-block`);
  button.type = "button";
  button.dataset.node = node;
  if (label !== undefined) button.append(label);
  return button;
}

function robot(model) {
  const button = archBlock("mcp-robot", "model");
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 30 26");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML =
    '<rect class="mcp-antenna" x="14" y="0" width="2" height="5" rx="1"/>' +
    '<rect class="mcp-robot-body" x="4" y="5" width="22" height="18" rx="6"/>' +
    '<rect class="mcp-robot-visor" x="8" y="10" width="14" height="8" rx="4"/>' +
    '<circle class="mcp-robot-eye" cx="12" cy="14" r="1.6"/><circle class="mcp-robot-eye" cx="18" cy="14" r="1.6"/>';
  // Story 17.3: a long model name wraps in its box; the full name stays in the title (hover,
  // accessible text) even when it does not.
  const small = el("small", null, model?.label ?? "");
  if (model?.label) small.title = model.label;
  button.append(svg, el("span", "mcp-robot-name", columnName(MODEL)), small);
  explain(button, columnExplain("model"));
  return button;
}

function buildArch() {
  const arch = $("mcp-arch");
  arch.replaceChildren();
  const model = modelInfo();
  archModel = modelKey(model);
  const cloud = model?.hosting === "network";
  const local = el("div", "mcp-zone is-local");
  local.setAttribute("role", "group");
  local.setAttribute("aria-label", t("mcp.arch.local_zone"));
  const lanes = el("div", "mcp-lanes-local");
  lanes.append(prependPicto(el("span", "mcp-zone-label", t("mcp.arch.local_label")), "monitor"));
  const user = archBlock("mcp-node is-user", "user");
  user.append(picto("person"), t("mcp.arch.user"));
  explain(user, columnExplain("user"));
  lanes.append(user);
  if (!cloud) lanes.append(robot(model));
  const host = el("div", "mcp-host diagram-block");
  host.dataset.node = "host";
  host.setAttribute("role", "group");
  host.setAttribute("aria-label", t("mcp.arch.host"));
  const hostLabel = el("button", "mcp-host-label", t("mcp.arch.host"));
  hostLabel.type = "button";
  explain(hostLabel, columnExplain("host"));
  host.append(hostLabel);
  for (const server of store.servers) {
    const client = archBlock("mcp-node is-client", `client-${server.id}`, t("mcp.arch.client", { server: server.label_text }));
    client.append(srOnly(t("mcp.arch.state_idle")));
    explain(client, columnExplain("client"));
    host.append(client);
  }
  lanes.append(host);
  const network = el("div", "mcp-zone is-network");
  network.setAttribute("role", "group");
  network.setAttribute("aria-label", t("mcp.arch.network_zone"));
  network.append(prependPicto(el("span", "mcp-zone-label", t("mcp.arch.network_label")), "globe"));
  const netLanes = el("div", "mcp-lanes-network");
  if (cloud) netLanes.append(robot(model));
  store.servers.forEach((server, i) => {
    const node = archBlock(`mcp-node is-server ${server.network ? "is-net" : ""}`, `server-${server.id}`);
    node.append(el("span", "mcp-node-name", server.label_text), el("span", "mcp-prims"));
    node.append(srOnly(""));
    explain(node, columnExplain("server", server));
    // CAP-8: every source line in full, never dotted or hidden (`.is-hidden-side`, removed).
    const source = archBlock("mcp-node is-source", `source-${server.id}`, server.source_label_text ?? "");
    explain(source, columnExplain("source", server));
    node.style.gridRow = String(i + 1);
    source.style.gridRow = String(i + 1);
    (server.network ? netLanes : lanes).append(node, source);
  });
  local.append(lanes);
  network.append(netLanes);
  const boundary = el("div", "mcp-boundary");
  boundary.setAttribute("aria-hidden", "true");
  boundary.append(el("span", null, t("mcp.arch.boundary")));
  const empty = el("p", "mcp-arch-empty", text("arch_empty_text"));
  empty.id = "mcp-arch-empty";
  arch.append(local, boundary, network, empty);
  for (const node of arch.querySelectorAll("[data-node]")) reveal(node, false);
  reveal(network, false);
  reveal(boundary, false);
  layer = wireLayer(arch, drawWires);
}

let shownWires = new Set();
let litWire = null;

// The technical name, second in the full label (« sur ce poste (stdio) » → « stdio »); the whole
// label when it has no brackets.
const transportName = (label) => label.match(/\(([^)]+)\)\s*$/)?.[1] ?? label;

function drawWires({ box }) {
  const arch = $("mcp-arch");
  const q = (id) => arch.querySelector(`[data-node="${id}"]`);
  const parts = [];
  const add = (id, from, to, className, label) => {
    if (!shownWires.has(id) || !from || !to || from.classList.contains("diagram-unrevealed")) return;
    const a = box(from);
    const b = box(to);
    const y = a.cy;
    const [x1, x2] = a.cx < b.cx ? [a.r, b.l] : [a.l, b.r];
    const d = `M${x1},${y} L${x2},${b.cy}`;
    parts.push(wire(d, `diagram-wire ${className}`));
    if (litWire === id) {
      parts.push(wire(d, "diagram-path"), wire(d, `diagram-path-core ${className.includes("is-dashed") && stepper?.live ? "is-flow" : ""}`));
    }
    const failed = id.startsWith("t-") && store.failures.has(id.slice(2));
    if (failed) {
      parts.push(wire(d, "diagram-path-block"));
      parts.push(marker((x1 + x2) / 2, (y + b.cy) / 2, "cross", "is-block"));
    }
    if (id.startsWith("t-")) {
      // « Avec MCP »: every client→server wire ends in the same plug, one protocol for all.
      const plug = svgEl("use", { href: "/static/icons.svg#i-plug", x: x2 + (x1 < x2 ? -9 : 9) - 7, y: b.cy - 7, width: 14, height: 14, class: "mcp-plug" });
      parts.push(plug);
    }
    if (label) {
      const textNode = document.createElementNS("http://www.w3.org/2000/svg", "text");
      // The plug fills the wire's end: the name is centred on the rest of the wire.
      textNode.setAttribute("x", String((x1 + x2) / 2 - (id.startsWith("t-") ? 11 : 0)));
      textNode.setAttribute("y", String(Math.min(y, b.cy) - 6));
      textNode.setAttribute("text-anchor", "middle");
      textNode.setAttribute("class", "mcp-wire-label");
      textNode.textContent = label;
      parts.push(textNode);
    }
  };
  add("user", q("user"), q("host"), "", null);
  add("model", q("model"), q("host"), modelInfo()?.hosting === "network" ? "is-dashed" : "", null);
  for (const server of store.servers) {
    add(`t-${server.id}`, q(`client-${server.id}`), q(`server-${server.id}`), server.network ? "is-dashed" : "",
      transportName(text(`transports.${server.network ? "streamable_http" : "stdio"}.label_text`)));
    add(`s-${server.id}`, q(`server-${server.id}`), q(`source-${server.id}`), "mcp-wire-source", null);
  }
  return parts;
}

function renderArchReveal(seen) {
  const arch = $("mcp-arch");
  const nodes = new Set(seen.nodes);
  for (const server of store.failures.keys()) {
    nodes.add(`client-${server}`);
    nodes.add(`server-${server}`);
    seen.wires.add(`t-${server}`);
  }
  if ([...nodes].some((n) => n.startsWith("client-"))) nodes.add("host");
  for (const node of arch.querySelectorAll("[data-node]")) reveal(node, nodes.has(node.dataset.node));
  const network = [...nodes].some((n) => {
    const server = n.split("-").slice(1).join("-");
    return (n.startsWith("server-") || n.startsWith("source-")) && isNetwork(server);
  }) || (nodes.has("model") && modelInfo()?.hosting === "network");
  reveal(arch.querySelector(".mcp-zone.is-network"), network);
  reveal(arch.querySelector(".mcp-boundary"), network);
  const empty = $("mcp-arch-empty");
  if (empty) empty.hidden = nodes.size > 0;
  // The connection's state and lists, on the client and its server.
  const connect = store.model?.connect;
  for (const server of store.servers) {
    const open = store.openServer === server.id;
    const client = arch.querySelector(`[data-node="client-${server.id}"]`);
    const node = arch.querySelector(`[data-node="server-${server.id}"]`);
    client?.classList.toggle("is-idle", !open);
    node?.classList.toggle("is-idle", !open && !store.failures.has(server.id));
    node?.classList.toggle("is-failed", store.failures.has(server.id));
    if (client) client.querySelector(".mcp-sr-only").textContent = `, ${t(open ? "mcp.arch.state_open" : "mcp.arch.state_idle")}`;
    const prims = node?.querySelector(".mcp-prims");
    const shown = connect && connect.server === server.id && connect.status === "ok" && seen.prims;
    if (prims) prims.textContent = shown ? primitivesText(connect) : "";
    if (node) {
      node.querySelector(".mcp-sr-only").textContent = `, ${t(server.network ? "mcp.arch.where_network" : "mcp.arch.where_local")}, ${text(`transports.${server.network ? "streamable_http" : "stdio"}.label_text`)}, ${t(open ? "mcp.arch.state_open" : store.failures.has(server.id) ? "mcp.arch.state_failed" : "mcp.arch.state_idle")}${shown ? `, ${primitivesText(connect)}` : ""}`;
    }
  }
  // Lit: the current arrow's two blocks and its wire; the robot's antenna during a generation.
  const lit = current && current.kind !== "note" && current.kind !== "ghost"
    ? [archNode(current.from, current.server), archNode(current.to, current.server)]
    : [];
  light(arch, lit.map((id) => arch.querySelector(`[data-node="${id}"]`)).filter(Boolean));
  litWire = current && current.kind !== "ghost" ? wireOf(current) : null;
  const generating = Boolean(store.model?.generating) && stepper?.live;
  arch.querySelector('[data-node="model"]')?.classList.toggle("is-generating", generating);
  shownWires = seen.wires;
  layer?.schedule();
}

// « Avant MCP » (EXPERIENCE.md, DESIGN.md > mcp-arch-before): a schema of principle, nothing
// captured, nothing lit. The same zones and host frame; in the host, one integration written
// by hand per source, each wired straight to its source by a connector of its own shape
// (● circle, ◆ diamond, ▲ triangle). The schema is drawn for the eyes (`aria-hidden`); its text
// equivalent, the integrations and the captions, is a list read by assistive technologies.
// CAP-8: github's own shape (square), a 4th server; a server added later without
// a shape of its own falls back to the circle (its own line still shown, never hidden).
const BEFORE_SHAPES = { local: "circle", datagouv: "diamond", mslearn: "triangle", github: "square" };
const BEFORE_MARKS = { circle: "●", diamond: "◆", triangle: "▲", square: "■" };
let beforeLayer = null;

function buildBefore() {
  const box = $("mcp-arch-before");
  box.replaceChildren();
  const schema = el("div", "mcp-before-schema");
  schema.setAttribute("aria-hidden", "true");
  const local = el("div", "mcp-zone is-local");
  const lanes = el("div", "mcp-lanes-before");
  lanes.append(prependPicto(el("span", "mcp-zone-label", t("mcp.arch.local_label")), "monitor"));
  lanes.append(prependPicto(el("div", "mcp-before-node is-user", t("mcp.arch.user")), "person"));
  const netLanes = el("div", "mcp-lanes-before-network");
  // Story 17.3: a cloud model sits beyond the boundary, as in the Architecture.
  const cloud = modelInfo()?.hosting === "network";
  (cloud ? netLanes : lanes).append(el("div", "mcp-before-node is-model", columnName(MODEL)));
  const host = el("div", "mcp-before-host");
  host.append(el("span", "mcp-before-host-label", t("mcp.arch.host")));
  const network = el("div", "mcp-zone is-network");
  network.append(prependPicto(el("span", "mcp-zone-label", t("mcp.arch.network_label")), "globe"));
  const sr = el("ul", "mcp-sr-only");
  // CAP-8: as many rows as servers (`servers.ALL_IDS`), never the 3 of the first 3 servers: a
  // server added later grows the schema instead of overlapping its last row.
  const rows = store.servers.length;
  lanes.style.gridTemplateRows = `repeat(${rows}, minmax(0, 1fr))`;
  netLanes.style.gridTemplateRows = `repeat(${rows}, minmax(0, 1fr))`;
  host.style.gridTemplateRows = `repeat(${rows}, auto)`;
  store.servers.forEach((server, i) => {
    const shape = BEFORE_SHAPES[server.id] ?? "circle";
    const integration = el("div", "mcp-before-node is-integration", `${BEFORE_MARKS[shape]} ${text(`before.integrations.${server.id}`)}`);
    integration.dataset.before = server.id;
    integration.style.gridRow = String(i + 1);
    host.append(integration);
    // CAP-8: every source line in full, never dotted or hidden (`.is-hidden-side`, removed).
    const source = el("div", "mcp-before-node is-source", server.source_label_text ?? "");
    source.dataset.beforeSource = server.id;
    source.dataset.shape = shape;
    source.style.gridRow = String(i + 1);
    (server.network ? netLanes : lanes).append(source);
    sr.append(el("li", null, `${text(`before.integrations.${server.id}`)} → ${server.source_label_text ?? ""}`));
  });
  lanes.append(host);
  local.append(lanes);
  network.append(netLanes);
  const boundary = el("div", "mcp-boundary");
  boundary.append(el("span", null, t("mcp.arch.boundary")));
  schema.append(local, boundary, network);
  const captions = el("div", "mcp-before-captions");
  captions.setAttribute("aria-hidden", "true");
  captions.append(el("span", "mcp-before-banner", text("before.banner_text")));
  for (const caption of store.content?.before?.captions ?? []) captions.append(el("span", null, caption));
  const said = el("div", "mcp-sr-only");
  const captionList = el("ul");
  for (const caption of store.content?.before?.captions ?? []) captionList.append(el("li", null, caption));
  said.append(el("p", null, text("before.banner_text")), sr, captionList);
  box.append(schema, captions, said);
  beforeLayer = wireLayer(schema, drawBefore);
}

// A connector's end, 12 px, ink: the shape that says « this code for this API only ».
function connectorEnd(shape, x, y) {
  const size = 6;
  if (shape === "circle") return svgEl("circle", { cx: x, cy: y, r: size, class: "mcp-connector-end" });
  if (shape === "square") {
    return svgEl("rect", { x: x - size, y: y - size, width: size * 2, height: size * 2, class: "mcp-connector-end" });
  }
  const points = shape === "diamond"
    ? [[x, y - size], [x + size, y], [x, y + size], [x - size, y]]
    : [[x - size, y + size], [x, y - size], [x + size, y + size]];
  return svgEl("polygon", { points: points.map((p) => p.join(",")).join(" "), class: "mcp-connector-end" });
}

function drawBefore({ box }) {
  const schema = $("mcp-arch-before").querySelector(".mcp-before-schema");
  if (!schema || store.archView !== "before") return null;
  const parts = [];
  for (const server of store.servers) {
    const from = schema.querySelector(`[data-before="${server.id}"]`);
    const to = schema.querySelector(`[data-before-source="${server.id}"]`);
    if (!from || !to) continue;
    const a = box(from);
    const b = box(to);
    const end = b.l - 8;
    parts.push(wire(`M${a.r},${a.cy} L${end},${b.cy}`, "diagram-wire mcp-before-wire"));
    parts.push(connectorEnd(to.dataset.shape, end, b.cy));
  }
  return parts;
}

// Story 17.3: both schemas drawn again for the model shown (`modelInfo()`), the blocks the
// stepper had revealed revealed again, the wires re-laid.
function rebuildSchemas() {
  buildArch();
  buildBefore();
  setArchView(store.archView, false);
  renderArchReveal(revealedAt(shownIndex));
}

function setArchView(view, save = true) {
  store.archView = view === "before" ? "before" : "after";
  for (const button of $("mcp-arch-switch").querySelectorAll("[role=radio]")) {
    button.setAttribute("aria-checked", String(button.dataset.view === store.archView));
    button.tabIndex = button.dataset.view === store.archView ? 0 : -1;
  }
  $("mcp-arch").hidden = store.archView === "before";
  $("mcp-arch-before").hidden = store.archView !== "before";
  beforeLayer?.schedule();
  if (save) {
    try {
      localStorage.setItem(ARCH_KEY, store.archView);
    } catch {
      // No storage: the view lasts until the page is reloaded.
    }
  }
  layer?.schedule();
}

// ---------- Serveurs et commandes ----------

// A segmented choice (`mcp-mode-switch`): a named radiogroup, arrows to move.
function segmented(id, label, options, get, set, disabled = () => null) {
  const group = el("div", "mcp-switch");
  group.id = id;
  group.setAttribute("role", "radiogroup");
  group.setAttribute("aria-label", label);
  const buttons = options.map(([value, name]) => {
    const button = el("button", null, name);
    button.type = "button";
    button.setAttribute("role", "radio");
    button.dataset.value = value;
    button.addEventListener("click", () => {
      if (button.getAttribute("aria-disabled") === "true") return;
      set(value);
      update();
    });
    return button;
  });
  const update = () => {
    for (const button of buttons) {
      const on = get() === button.dataset.value;
      button.setAttribute("aria-checked", String(on));
      button.tabIndex = on ? 0 : -1;
      const reason = disabled(button.dataset.value);
      button.setAttribute("aria-disabled", String(Boolean(reason)));
      button.title = reason || "";
    }
  };
  group.addEventListener("keydown", (event) => {
    const keys = ["ArrowLeft", "ArrowUp", "ArrowRight", "ArrowDown"];
    if (!keys.includes(event.key)) return;
    event.preventDefault();
    const at = buttons.indexOf(document.activeElement);
    const step = keys.indexOf(event.key) < 2 ? -1 : 1;
    const next = buttons[(at + step + buttons.length) % buttons.length];
    next.focus();
    next.click();
  });
  group.append(...buttons);
  group.update = update;
  update();
  return group;
}

// ---------- G8: the protocol revision (local server only) ----------

// The revision a connection to the selected server asks for: a public server keeps the handshake.
const askedRevision = () => (isNetwork(store.selected) ? "handshake" : store.revision);

function setRevision(value) {
  if (!REVISIONS.includes(value) || isNetwork(store.selected)) return;
  store.revision = value;
  try {
    localStorage.setItem(REVISION_KEY, value);
  } catch {
    // No storage: the choice lasts until the page is reloaded.
  }
  renderRevisionChoice();
}

function buildRevisionChoice() {
  $("mcp-revision")?.remove();
  if (!store.content?.g8_revision) return;
  const box = el("div", "mcp-revision");
  box.id = "mcp-revision";
  const group = segmented(
    "mcp-revision-switch",
    text("g8_revision.legend_text"),
    REVISIONS.map((value) => [value, text(`g8_revision.${value}_label_text`)]),
    askedRevision,
    setRevision,
    (value) => (value === "stateless" && isNetwork(store.selected) ? text("g8_revision.network_text") : null),
  );
  // V12: why choose, and where the difference shows, said before any click.
  const why = sentence("mcp-note", text("g8_revision.choose_text"));
  why.id = "mcp-revision-choose";
  // The reason of the greyed choice, written for a public server (no room lost for the glossary,
  // S32); the detail of the revision chosen (`mcp-revision-help`) is in the window of changes.
  const scope = sentence("mcp-note", text("g8_revision.network_text"));
  scope.id = "mcp-revision-scope";
  group.setAttribute("aria-describedby", `${why.id} ${scope.id}`);
  box.append(group, why, scope);
  $("mcp-revision-slot").append(box);
  renderRevisionChoice();
}

// U12: the choice applies to the next connection, said while it differs from the last one asked
// for; connected to the glossary, « Reconnecter » shows it at once in « Les échanges ».
function renderRevisionNext() {
  const due = store.revision !== store.revisionAsked && !isNetwork(store.selected);
  const open = store.openServer === store.selected;
  const next = due ? t(open ? "mcp.revision.next_open" : "mcp.revision.next", { button: t("mcp.servers.reconnect") }) : "";
  if ($("mcp-revision-next").textContent !== next) $("mcp-revision-next").textContent = next;
  $("mcp-connect").classList.toggle("is-due", due);
}

function renderRevisionChoice() {
  renderRevisionNext();
  const group = $("mcp-revision-switch");
  if (!group) return;
  group.update();
  const asked = askedRevision();
  $("mcp-revision").dataset.revision = asked;
  $("mcp-revision-scope").hidden = !isNetwork(store.selected);
  $("mcp-revision-help").textContent = text(`g8_revision.${asked}_help_text`);
}

function renderServers() {
  const list = $("mcp-servers");
  if (!list.childElementCount) {
    for (const server of store.servers) {
      const item = el("li", `mcp-server ${server.network ? "is-net" : "is-local"}`);
      item.dataset.server = server.id;
      const label = el("label", "mcp-server-choice");
      const radio = el("input");
      radio.type = "radio";
      radio.name = "mcp-server";
      radio.value = server.id;
      radio.addEventListener("change", () => {
        store.selected = server.id;
        renderControls();
        renderHeads();
        renderGithub();
      });
      // CAP-8: each server's logo, a local SVG (offline), never loaded from the network.
      // A brand's dark-theme variant (GitHub's white Invertocat) is its own file, never recoloured.
      const logos = [[server.logo, server.logo_dark ? "has-dark" : ""], [server.logo_dark, "is-dark"]]
        .filter(([src]) => src)
        .map(([src, variant]) => {
          const img = el("img", `mcp-server-logo ${variant}`.trim());
          img.src = `/static/logos/${src}`;
          img.alt = "";
          img.setAttribute("aria-hidden", "true");
          // A missing file: the neutral pictogram, never a broken image (only once, no loop).
          img.addEventListener("error", () => { img.src = "/static/logos/mcp/_default.svg"; }, { once: true });
          return img;
        });
      const name = el("span", "mcp-server-name", server.label_text);
      const hosting = el("span", `mcp-hosting ${server.network ? "is-network" : "is-local"}`);
      if (server.network) {
        hosting.append(picto("globe"), srOnly(t("mcp.a11y.network")), ` ${t("mcp.servers.network")}`);
      } else {
        hosting.textContent = t("mcp.servers.local");
      }
      label.append(radio, ...logos, name, hosting, el("span", "mcp-server-transport", text(`transports.${server.transport}.label_text`)));
      const info = el("button", "mcp-info", "ⓘ");
      info.type = "button";
      info.setAttribute("aria-label", t("mcp.servers.details", { server: server.label_text }));
      const details = el("div", "mcp-server-details");
      details.id = `mcp-server-details-${server.id}`;
      details.hidden = true;
      details.append(sentence("mcp-note", server.network ? t("mcp.servers.address", { value: server.url }) : t("mcp.servers.command", { value: server.command })));
      details.append(sentence("mcp-note", server.sends_text ? t("mcp.servers.sends", { value: server.sends_text }) : t("mcp.servers.nothing_leaves")));
      details.append(sentence("mcp-note", text("servers_help_text")));
      info.setAttribute("aria-expanded", "false");
      info.setAttribute("aria-controls", details.id);
      info.addEventListener("click", () => {
        details.hidden = !details.hidden;
        info.setAttribute("aria-expanded", String(!details.hidden));
      });
      const badges = el("span", "mcp-server-badges");
      item.append(label, info, badges, el("div", "mcp-server-version"), details);
      list.append(item);
    }
  }
  for (const item of list.children) {
    const id = item.dataset.server;
    item.querySelector("input").checked = id === store.selected;
    item.classList.toggle("is-open", store.openServer === id);
    const badges = item.querySelector(".mcp-server-badges");
    badges.replaceChildren();
    if (store.openServer === id) badges.append(el("span", "mcp-badge-state is-open", t("mcp.servers.connected")));
    if (store.failures.has(id)) badges.append(el("span", "mcp-badge-state is-failed", t("mcp.servers.unreachable")));
  }
  const note = $("mcp-server-note");
  const failed = store.failures.get(store.selected);
  const closed = store.model?.closed;
  if (failed) note.textContent = t("mcp.servers.failed_note", { reason: failed });
  else if (closed && !store.openServer) note.textContent = t("mcp.notes.closed", { cause: t(`mcp.close_causes.${closed.cause}`) });
  else if (!store.openServer) note.textContent = t("mcp.servers.hint");
  note.hidden = Boolean(store.openServer) && !failed;
  renderVersion(store.model);
}

function idle() {
  return store.session.state === "idle" && !store.pending;
}

function busyReason() {
  if (store.pending) return t("mcp.servers.sending");
  const { state, reason_text: reason } = store.session;
  if (state !== "idle") return text("busy_text", { reason: reason || state }) || reason || state;
  return null;
}

function setAvailable(button, reason) {
  if (!button) return;
  button.setAttribute("aria-disabled", String(Boolean(reason)));
  if (reason) button.title = reason;
  else button.removeAttribute("title");
}

const connection = () => (store.model?.connect?.status === "ok" && store.openServer === store.model.connect.server ? store.model.connect : null);

// CAP-2: the tool whose rule is « Demander » the Séquence's connection is waiting on, if
// any (the last request not yet resolved; one at a time in practice).
function pendingAuthorization() {
  let last = null;
  for (const payload of store.authorizations.values()) last = payload;
  return last;
}

function authorize(decision) {
  const requestId = $("mcp-authorize").dataset.requestId;
  if (requestId) post("/api/intentions/mcp_tool_authorize", { request_id: requestId, decision });
}

function renderAuthorization() {
  const pending = pendingAuthorization();
  const box = $("mcp-authorize");
  box.hidden = !pending;
  if (!pending) return;
  box.dataset.requestId = pending.request_id;
  const waiting = t("mcp.authorize.waiting", { tool: pending.tool });
  $("mcp-authorize-text").textContent = waiting;
  // EXPERIENCE: said in the polite live region (#mcp-status), once per request.
  const key = `authorize:${pending.request_id}`;
  if (!store.announced.has(key)) {
    store.announced.add(key);
    if (!store.restoring) say(waiting);
  }
}

function renderControls() {
  renderAuthorization();
  const busy = busyReason();
  const banner = $("mcp-busy");
  banner.hidden = !busy || store.pending;
  banner.textContent = busy || "";
  const connect = $("mcp-connect");
  connect.textContent = t(store.openServer === store.selected ? "mcp.servers.reconnect" : "mcp.servers.connect");
  // CAP-4: connecting to GitHub's server itself needs a token first.
  const githubBlocked = store.selected === "github" && store.github.status !== "connected";
  setAvailable(connect, idle() ? (githubBlocked ? t("mcp.github.intro") : null) : busy);
  setAvailable($("mcp-stop"), store.session.state === "mcp_lab" ? null : t("mcp.servers.nothing_to_stop"));
  renderServers();
  renderRevisionChoice();
  renderCommands();
}

// S33: the three columns of « Ce que le harnais voit », what a server offers, each with who
// chooses it. Their items open one form, under the columns.
const KINDS_SHOWN = [["tools", "wrench"], ["resources", "doc"], ["prompts", "chat"]];
let commandsKey = null;
const columns = new Map(); // kind -> its nodes and what it last said (`updateColumns`)
const forms = new Map(); // `kind:index` -> its nodes: what is typed survives a redraw and a detour

function renderCommands() {
  const open = connection();
  const phase = store.model?.phases[0];
  const waiting = phase?.exchange === "connect" && !store.model.connect;
  const key = open || waiting ? `${phase.key}:${phase.server}:${open ? "open" : "waiting"}` : null;
  if (key !== commandsKey) {
    commandsKey = key;
    forms.clear();
    store.item = null;
    showForm();
    const box = $("mcp-commands");
    box.replaceChildren();
    columns.clear();
    box.hidden = !key;
    if (key) buildColumns(box, open);
  } else updateColumns();
  updateCommands();
  renderNow();
}

// T9: what a column says at the step `index`, from the arrows shown and nothing later: `idle`, not
// asked yet; `asked`, its request without its answer; then `listed`, `none` or `failed`, with why.
// Once the lists are given to the host (`prims`), the connection's end alone says it.
function columnState(model, kind, index) {
  const method = `${kind}/list`;
  const shown = (arrow) => Boolean(arrow) && arrow.revealAt <= index;
  const phase = model.phases[0].key;
  const messages = model.arrows.filter((a) => a.phase === phase && a.kind === "rpc" && !a.unsolicited);
  const end = model.connect?.status === "ok" ? model.connect : null;
  const given = Boolean(end) && model.arrows.some((a) => a.prims && shown(a));
  // The last message of the opening: a `server/discover` followed by `initialize` decides nothing.
  const opening = messages.filter((a) => a.method === "initialize" || a.method === "server/discover").at(-1);
  const opened = opening?.messageType === "response" && shown(opening);
  const announced = end ? Boolean(end.primitives?.[kind]) : opening?.announced?.includes(kind) ?? true;
  if ((given || opened) && !announced) return { state: "none", reason: t(`mcp.lists.not_announced.${kind}`) };
  const request = messages.find((a) => a.method === method && a.from === CLIENT);
  const reply = messages.find((a) => a.method === method && a.from === SERVER);
  const failure = end?.list_errors?.find((e) => e.method === method);
  // A request left without an answer: its failure shows from the next step.
  const answered = given || shown(reply) || (failure && request && index > request.revealAt);
  if (!answered) return { state: shown(request) ? "asked" : "idle" };
  const error = failure?.error_text || (reply?.messageType === "error" ? reply.error : null);
  if (error) return { state: "failed", reason: t(`mcp.lists.failed_${kind}`, { reason: clip(error, MAX_ABOUT) }) };
  const names = end ? (end[kind] ?? []).map((entry) => itemName(kind, entry)) : reply.listed;
  if (!names) return { state: "asked" };
  return names.length ? { state: "listed", names } : { state: "none", reason: t(`mcp.lists.none_${kind}`) };
}

// The three columns, built once per connection under way (`end`: `null`) then open (its lists);
// `updateColumns` only shows and hides, so that a form, a scroll and the focus are kept.
function buildColumns(box, end) {
  for (const [kind, icon] of KINDS_SHOWN) {
    const column = el("div", `mcp-column is-${kind}`);
    column.id = `mcp-column-${kind}`;
    column.setAttribute("role", "group");
    const title = el("h3", "mcp-column-title");
    title.id = `mcp-column-title-${kind}`;
    column.setAttribute("aria-labelledby", title.id);
    const count = el("span", "mcp-column-count");
    title.append(picto(icon), el("span", null, t(`mcp.tabs.${kind}`)), count);
    const who = sentence("mcp-note mcp-column-who", t(`mcp.who.${kind}`));
    const said = el("div", "mcp-column-state");
    const items = el("div", "mcp-column-list");
    if (end?.[kind]?.length) {
      items.append(itemList(kind, end[kind]));
      if (kind === "tools") items.append(itemButton("ask", 0, t("mcp.call.model"), t("mcp.call.model_hint")));
    }
    column.append(title, who, said, items);
    columns.set(kind, { column, count, who, said, items, sig: null });
    box.append(column);
  }
  updateColumns();
}

function updateColumns() {
  const model = store.model;
  if (!columns.size || !model?.phases.length) return;
  const widths = [];
  for (const [kind] of KINDS_SHOWN) {
    const node = columns.get(kind);
    const { state, reason = "", names = [] } = columnState(model, kind, shownIndex);
    widths.push(state === "none" ? "minmax(7.5em, 0.4fr)" : kind === "tools" ? "minmax(0, 1.35fr)" : "minmax(0, 1fr)");
    const sig = JSON.stringify([state, reason, names]);
    if (node.sig === sig) continue;
    node.sig = sig;
    node.column.dataset.state = state;
    node.column.classList.toggle("is-empty", state === "none");
    node.count.textContent = state === "listed" ? fmt(names.length) : "";
    node.who.hidden = state === "none";
    node.items.hidden = state !== "listed";
    node.said.replaceChildren(...columnSays(state, reason, node.items.childElementCount ? [] : names));
  }
  $("mcp-commands").style.setProperty("--mcp-columns", widths.join(" "));
}

// The state in writing; the large « ? » is a drawing. `names`: listed while the connection is
// still opening, before its end gives the elements to try.
function columnSays(state, reason, names) {
  if (state === "idle") return [sentence("mcp-note", t("mcp.lists.not_asked"))];
  if (state === "asked") {
    const mark = el("span", "mcp-column-mark", "?");
    mark.setAttribute("aria-hidden", "true");
    return [mark, sentence("mcp-note", t("mcp.lists.asked"))];
  }
  if (state === "none") return [sentence("mcp-note mcp-column-none", t("mcp.lists.none")), sentence("mcp-note", reason)];
  if (state === "failed") return [sentence("mcp-note", reason)];
  if (!names.length) return [];
  const list = el("ul", "mcp-column-names");
  for (const name of names) {
    const item = el("li");
    item.append(codeName(name));
    list.append(item);
  }
  return [list];
}

// A list of elements: one tab stop, the arrows, Home and End inside (a server may list dozens).
function itemList(kind, list) {
  const box = el("div", "mcp-items");
  box.setAttribute("role", "toolbar");
  box.setAttribute("aria-orientation", "vertical");
  box.setAttribute("aria-labelledby", `mcp-column-title-${kind}`);
  list.forEach((entry, i) => {
    const about = kind === "resources" ? [entry.title || entry.name, entry.mime_type].filter(Boolean).join(" · ") : entry.description || entry.title;
    const button = itemButton(kind, i, itemName(kind, entry), about, true);
    button.tabIndex = i ? -1 : 0;
    box.append(button);
  });
  box.addEventListener("keydown", (event) => {
    const buttons = [...box.children];
    const at = buttons.indexOf(event.target.closest("button"));
    const to = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: buttons.length - 1 }[event.key];
    if (at < 0 || to === undefined) return;
    event.preventDefault();
    const next = buttons[Math.min(Math.max(to, 0), buttons.length - 1)];
    rove(box, next);
    next.focus();
  });
  return box;
}

function rove(box, holder) {
  for (const button of box.children) button.tabIndex = button === holder ? 0 : -1;
}

const itemName = (kind, entry) => (kind === "tools" ? entry.tool : kind === "resources" ? entry.uri : entry.name);

function itemButton(kind, index, name, about, code = false) {
  const button = el("button", `mcp-item is-${kind}`);
  button.type = "button";
  button.dataset.kind = kind;
  button.dataset.index = String(index);
  button.setAttribute("aria-pressed", "false");
  button.setAttribute("aria-controls", "mcp-run");
  button.append(code ? codeName(name) : el("span", "mcp-item-name", name));
  if (about) button.append(el("small", null, clip(String(about).trim().split("\n")[0], MAX_LINE)));
  button.addEventListener("click", () => {
    if (button.parentElement.classList.contains("mcp-items")) rove(button.parentElement, button);
    store.item = { kind, index };
    commandStatus("");
    commandStatus("", false, "mcp-send-status");
    showForm();
    updateCommands();
    $("mcp-run").scrollIntoView({ block: "nearest" });
  });
  return button;
}

// An identifier given by the server, bounded, that wraps between its parts.
function codeName(value) {
  const code = el("code", "mcp-code mcp-item-name");
  code.lang = "en";
  return withBreaks(code, clip(String(value), MAX_NAME), /(?<=[_/:.-])/);
}

// The form of the element chosen, just under the columns: built once, put back as it was left.
function showForm() {
  const { item } = store;
  const run = $("mcp-run");
  for (const button of $("mcp-commands").querySelectorAll(".mcp-item")) {
    button.setAttribute("aria-pressed", String(button.dataset.kind === item?.kind && button.dataset.index === String(item.index)));
  }
  run.hidden = !item;
  if (!item) {
    $("mcp-run-form").replaceChildren();
    $("mcp-run-send").replaceChildren();
    return;
  }
  const key = `${item.kind}:${item.index}`;
  if (!forms.has(key)) {
    const connect = connection();
    const entry = connect[item.kind]?.[item.index];
    const build = { tools: toolForm, resources: resourceForm, prompts: promptForm, ask: askForm }[item.kind];
    const title = el("h3", "mcp-run-title");
    title.id = "mcp-run-title";
    if (entry) title.append(`${t("mcp.run.title")} `, codeName(itemName(item.kind, entry)));
    else title.append(t("mcp.call.model"));
    const { form, send = [] } = build(connect, entry);
    const about = entry?.description ? [sentence("mcp-note mcp-run-about", clip(entry.description, MAX_ABOUT))] : [];
    forms.set(key, { form: [title, ...about, form], send });
  }
  const { form, send } = forms.get(key);
  $("mcp-run-form").replaceChildren(...form);
  $("mcp-run-send").replaceChildren(...send);
}

// The exchanges the element chosen is about: `out`, its last call, read or prompt; `sent`, the
// last sending to the model (of what was read, or of the question the model answers).
function shownPhases() {
  const connect = connection();
  const { item } = store;
  if (!item || !connect) return {};
  const last = (test) => [...store.model.phases].reverse().find(test) ?? null;
  if (item.kind === "ask") return { sent: last((p) => p.exchange === "ask" && p.by === "model") };
  const name = itemName(item.kind, connect[item.kind][item.index]);
  const test = {
    tools: (p) => p.exchange === "call" && p.start.tool === name,
    resources: (p) => p.exchange === "read" && p.start.uri === name,
    prompts: (p) => p.exchange === "prompt" && p.start.prompt === name,
  }[item.kind];
  const out = last(test);
  // What would be sent: the text shown under the form, never an earlier one that a failed or
  // running exchange replaced there.
  const ready = item.kind !== "tools" && out?.end?.status === "ok" ? out : null;
  return { out, ready, sent: ready && last((p) => p.exchange === "ask" && p.start.of === ready.key) };
}

// An exchange with no text to read under its form: under way, stopped, failed, no answer.
function renderOutcome(id, phase) {
  const line = $(id);
  const ended = phase?.end;
  const silent = phase && (!ended || ended.status !== "ok" || (phase.exchange === "ask" && !phase.answer));
  line.hidden = !silent;
  line.textContent = silent ? phaseSummary(phase) : "";
  line.classList.toggle("is-error", Boolean(silent && ended && !["ok", "cancelled"].includes(ended.status)));
}

// A command was just sent from the form: how many exchanges came before it. Its end is brought
// into view, unless another gesture came meanwhile.
let following = null;

function stopFollowing(event) {
  // The decision on a tool (« Demander ») is part of the call; any other gesture takes over.
  if (!event.target.closest?.("#mcp-authorize")) following = null;
}

function followResult() {
  if (following === null || !(store.model?.phases.length > following)) return;
  const phase = store.model.phases.at(-1);
  const { out, sent } = shownPhases();
  if (!phase?.end || store.pending || (phase !== out && phase !== sent)) return;
  following = null;
  const lines = phase === sent ? ["mcp-ask-answer", "mcp-send-outcome"] : ["mcp-run-outcome"];
  const target = lines.map($).find((line) => !line.hidden) ?? $(phase === sent ? "mcp-run-sent" : "mcp-run-out").lastElementChild;
  target?.scrollIntoView({ block: "nearest" });
}

function field(label, control) {
  const wrap = el("label", "mcp-field");
  wrap.append(el("span", "mcp-field-label", label), control);
  return wrap;
}

function select(id, options) {
  const node = el("select", "mcp-input");
  node.id = id;
  for (const [value, label] of options) node.append(new Option(label, value));
  return node;
}

function command(id, className, label) {
  const button = el("button", className, label);
  button.type = "submit";
  button.id = id;
  return button;
}

function submitted(form, button, run) {
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (button.getAttribute("aria-disabled") !== "true") run();
  });
  return form;
}

// The longer explanations, one click away.
function howItWorks(...texts) {
  const fold = el("details", "mcp-fold");
  fold.append(el("summary", null, t("mcp.run.how")), ...texts.map((value) => sentence("mcp-note", value)));
  return fold;
}

function toolForm(connect, tool) {
  const form = el("form", "mcp-form");
  form.id = "mcp-call-form";
  const fields = el("div", "mcp-fields");
  fields.id = "mcp-call-fields";
  fillFields(fields, tool);
  const presets = Object.hasOwn(store.presets, tool.name) ? store.presets[tool.name] : [];
  form.append(toolPolicy(tool));
  if (presets.length) {
    const chooser = select("mcp-call-preset", [["", t("mcp.call.preset_none")], ...presets.map((entry, i) => [String(i), entry.label_text])]);
    chooser.addEventListener("change", () => applyPreset(fields, presets[Number(chooser.value || -1)]));
    form.append(field(t("mcp.call.preset"), chooser));
  }
  const run = command("mcp-call-run", "mcp-button-primary", t("mcp.call.run"));
  form.append(fields, run, howItWorks(text("primitives.tools.note_text"), text("by_hand_text"), text("call_help_text")));
  return { form: submitted(form, run, () => callTool(connect, tool, fields)) };
}

function askForm() {
  const form = el("form", "mcp-form");
  form.id = "mcp-ask-form";
  const question = el("textarea", "mcp-input");
  question.id = "mcp-ask-question";
  question.rows = 2;
  question.maxLength = 4000;
  question.value = t("mcp.call.default_question");
  const send = command("mcp-ask-send", "mcp-button-primary", t("mcp.ask.send"));
  form.append(sentence("mcp-note", text("by_model_text")), field(t("mcp.ask.question"), question), send, reasonLine(), modelNote());
  return { form: submitted(form, send, () => ask({ question: question.value })) };
}

function resourceForm(connect, resource) {
  const form = el("form", "mcp-form");
  const read = command("mcp-read", "mcp-button-primary", t("mcp.read.run"));
  form.append(read, howItWorks(text("primitives.resources.note_text")));
  submitted(form, read, () => exchange("/api/intentions/mcp_lab_read", { server: connect.server, uri: resource.uri }));
  const question = el("input", "mcp-input");
  question.id = "mcp-read-question";
  question.value = t("mcp.read.default_question");
  return { form, send: [sendForm("mcp-read-send", () => question.value, field(t("mcp.read.question"), question))] };
}

function promptForm(connect, prompt) {
  const form = el("form", "mcp-form");
  const fields = el("div", "mcp-fields");
  fields.id = "mcp-prompt-fields";
  for (const argument of prompt.arguments ?? []) {
    const input = el("input", "mcp-input");
    input.name = argument.name;
    if (argument.name === "term") input.value = t("mcp.prompt.default_term");
    const name = clip(argument.name, MAX_NAME);
    const wrap = field(argument.required ? t("mcp.prompt.required", { name }) : name, input);
    if (argument.description) wrap.append(sentence("mcp-note", clip(argument.description, MAX_ABOUT)));
    fields.append(wrap);
  }
  const get = command("mcp-prompt-get", "mcp-button-primary", t("mcp.prompt.run"));
  form.append(fields, get, howItWorks(text("primitives.prompts.note_text")));
  submitted(form, get, () => {
    const inputs = [...fields.querySelectorAll("input")];
    const missing = prompt.arguments?.find((argument, i) => argument.required && !inputs[i].value.trim());
    if (missing) {
      commandStatus(t("mcp.call.missing", { name: clip(missing.name, MAX_NAME) }), true);
      return;
    }
    const args = Object.fromEntries(inputs.map((input) => [input.name, input.value.trim()]).filter(([, value]) => value));
    exchange("/api/intentions/mcp_lab_prompt", { server: connect.server, prompt: prompt.name, arguments: args });
  });
  return { form, send: [sendForm("mcp-prompt-send", () => null)] };
}

// What was read or filled, sent to the model: the second step, under what is sent.
function sendForm(id, question, ...content) {
  const form = el("form", "mcp-form mcp-send");
  const send = command(id, "mcp-button-secondary", t("mcp.ask.send"));
  form.append(...content, send, reasonLine(), modelNote());
  return submitted(form, send, () => {
    const { ready } = shownPhases();
    if (ready) ask({ question: question(), of: ready.key }, "mcp-send-status");
  });
}

function reasonLine() {
  const line = sentence("mcp-note mcp-reason-line", "");
  line.hidden = true;
  return line;
}

const modelNote = () => sentence("mcp-note mcp-model-line", "");

function byModelReason() {
  const ask = store.ask;
  if (!ask?.model_ready) return ask?.model_reason_text || t("mcp.ask.no_model");
  if (!ask.tools) return ask.tools_reason_text || t("mcp.ask.no_tools");
  return null;
}

function modelLine() {
  const model = store.ask?.model;
  if (!model) return "";
  if (model.hosting === "network") return t("mcp.ask.cloud_line", { model: model.label, provider: model.provider ?? "" });
  return t("mcp.ask.local_line", { model: model.label });
}

function updateCommands() {
  const busy = idle() ? null : busyReason();
  const { out, ready, sent } = shownPhases();
  for (const id of ["mcp-call-run", "mcp-read", "mcp-prompt-get"]) setAvailable($(id), busy);
  const noModel = store.ask?.model_ready ? null : store.ask?.model_reason_text || t("mcp.ask.no_model");
  const reasons = {
    "mcp-ask-send": byModelReason(),
    "mcp-read-send": noModel || (ready ? null : t("mcp.read.first")),
    "mcp-prompt-send": noModel || (ready ? null : t("mcp.prompt.first")),
  };
  for (const [id, reason] of Object.entries(reasons)) {
    const button = $(id);
    if (!button) continue;
    setAvailable(button, busy || reason);
    // Written too, never at the hover only; what is under way is said by the page's banner.
    const line = button.form.querySelector(".mcp-reason-line");
    line.id = `${id}-reason`;
    line.hidden = !reason;
    line.textContent = reason ?? "";
    button.setAttribute("aria-describedby", line.id);
    button.form.querySelector(".mcp-model-line").textContent = modelLine();
  }
  renderOutcome("mcp-run-outcome", out);
  renderOutcome("mcp-send-outcome", sent);
  // CAP-8: the model's final answer, in full, right under what was sent.
  const answer = $("mcp-ask-answer");
  answer.hidden = !sent?.answer;
  answer.textContent = sent?.answer ? t("mcp.ask.answer", { text: quote(sent.answer) }) : "";
  placeBlocks();
}

function toolPolicy(tool) {
  // CAP-2: the tool's risk (fixed) and rule (Autoriser/Demander/Refuser, editable).
  const box = el("div", "mcp-tool-policy");
  box.id = "mcp-call-policy";
  const risk = el("p", "mcp-note mcp-tool-risk", `${t("mcp.policy.risk_label")} : `);
  const chip = el("span", "mcp-risk-chip", t(`mcp.policy.risk.${tool.risk}`));
  chip.dataset.level = tool.risk;
  risk.append(chip);
  const label = el("span", "mcp-field-label", t("mcp.policy.rule_label"));
  const switcher = segmented(
    "mcp-tool-rule",
    t("mcp.policy.rule_label"),
    [["allow", t("mcp.policy.rule.allow")], ["ask", t("mcp.policy.rule.ask")], ["deny", t("mcp.policy.rule.deny")]],
    () => store.toolRules[tool.name] ?? tool.rule,
    (value) => {
      store.toolRules[tool.name] = value;
      post("/api/intentions/mcp_tool_rule", { tool: tool.name, rule: value });
    },
  );
  switcher.classList.add("mcp-rule-switch");
  box.append(risk, label, switcher);
  return box;
}

function fillFields(fields, tool) {
  const properties = tool.schema?.properties || {};
  const required = new Set(tool.schema?.required || []);
  if (!Object.keys(properties).length) {
    fields.append(sentence("mcp-note", t("mcp.call.no_params")));
    return;
  }
  for (const [name, schema] of Object.entries(properties)) {
    const type = schema?.type;
    let input;
    let kind;
    if (type === "boolean") {
      input = el("input");
      input.type = "checkbox";
      kind = "boolean";
    } else if (type === "integer" || type === "number") {
      input = el("input", "mcp-input");
      input.type = "number";
      kind = "number";
    } else if (type === "string") {
      input = el("input", "mcp-input");
      input.type = "text";
      kind = "text";
    } else {
      input = el("textarea", "mcp-input");
      input.rows = 2;
      kind = "json";
    }
    input.name = name;
    input.dataset.kind = kind;
    const label = [clip(name, MAX_NAME), required.has(name) ? t("mcp.call.required") : null, kind === "json" ? t("mcp.call.json") : null].filter(Boolean).join(" · ");
    const wrap = field(label, input);
    if (schema?.description) wrap.append(sentence("mcp-note", clip(String(schema.description), MAX_ABOUT)));
    fields.append(wrap);
  }
}

function applyPreset(fields, preset) {
  if (!preset) return;
  for (const input of fields.querySelectorAll("[data-kind]")) {
    if (!Object.hasOwn(preset.args, input.name)) continue;
    const value = preset.args[input.name];
    if (input.dataset.kind === "boolean") input.checked = Boolean(value);
    else input.value = typeof value === "string" ? value : JSON.stringify(value);
  }
}

function callArguments(tool, fields) {
  const required = new Set(tool.schema?.required || []);
  const args = {};
  for (const input of fields.querySelectorAll("[data-kind]")) {
    const said = { name: clip(input.name, MAX_NAME) };
    const kind = input.dataset.kind;
    if (kind === "boolean") {
      args[input.name] = input.checked;
      continue;
    }
    const raw = input.value.trim();
    if (!raw) {
      if (required.has(input.name)) return { error: t("mcp.call.missing", said) };
      continue;
    }
    if (kind === "number") {
      const value = Number(raw);
      if (!Number.isFinite(value)) return { error: t("mcp.call.invalid_number", said) };
      args[input.name] = value;
    } else if (kind === "json") {
      try {
        args[input.name] = JSON.parse(raw);
      } catch {
        return { error: t("mcp.call.invalid_json", said) };
      }
    } else {
      args[input.name] = raw;
    }
  }
  return { args };
}

// ---------- gestures ----------

// S32: a refused connection is said under « Se connecter », a refused command above its form.
function commandStatus(value, error = false, where = "mcp-command-status") {
  const status = $(where);
  status.textContent = value || "";
  status.classList.toggle("is-error", error);
}

async function exchange(path, body, where) {
  if (store.pending) return;
  commandStatus("");
  commandStatus("", false, "mcp-send-status");
  commandStatus("", false, "mcp-connect-status");
  following = where === "mcp-connect-status" ? null : store.model?.phases.length ?? 0;
  store.pending = true;
  renderControls();
  const answer = await post(path, body);
  store.pending = false;
  if (!answer.ok) {
    following = null;
    commandStatus(refusalText(answer), true, where);
  } else if (stepper && !stepper.live) stepper.follow(); // a new exchange goes back to live
  renderControls();
  followResult(); // its end may have been drawn before the answer to the intention
}

function callTool(connect, tool, fields) {
  if ($("mcp-call-run").getAttribute("aria-disabled") === "true") return;
  const { args, error } = callArguments(tool, fields);
  if (error) {
    commandStatus(error, true);
    return;
  }
  exchange("/api/intentions/mcp_lab_call", { server: connect.server, tool: tool.tool, arguments: args });
}

function ask({ question = null, of = null }, where) {
  const open = connection();
  if (!open) return;
  const body = { server: open.server, doc_mode: store.docMode };
  if (question !== null && question.trim()) body.question = question.trim();
  if (of) body.of = of;
  exchange("/api/intentions/mcp_lab_ask", body, where);
}

function connect() {
  if ($("mcp-connect").getAttribute("aria-disabled") === "true") return;
  store.failures.delete(store.selected);
  exchange("/api/intentions/mcp_lab_connect", { server: store.selected, revision: askedRevision() }, "mcp-connect-status");
}

async function stop() {
  if ($("mcp-stop").getAttribute("aria-disabled") === "true") return;
  await post("/api/intentions/stop", {});
}

// ---------- the projection of the stream ----------

function say(value) {
  $("mcp-status").textContent = value;
}

function alertOnce(key, value) {
  if (store.announced.has(key) || !value) return;
  store.announced.add(key);
  $("mcp-alert").textContent = value;
}

// The phases ended and the failures since the last draw, said once each (live only).
function announce(model) {
  for (const phase of model.phases) {
    if (!phase.end || store.announced.has(phase.key)) continue;
    store.announced.add(phase.key);
    if (!store.restoring) say(t("mcp.a11y.phase_done", { title: phaseTitle(phase), summary: phaseSummary(phase) }));
  }
  for (const arrow of model.arrows) {
    if (!(arrow.error || arrow.isError)) continue;
    // At a reload, a past failure is marked said: the first live envelope never repeats it.
    if (store.restoring) {
      store.announced.add(`alert:${arrow.key}`);
      continue;
    }
    alertOnce(`alert:${arrow.key}`, t("mcp.a11y.failure", { label: arrowLabel(arrow), reason: arrow.error || "isError" }));
  }
}

function rememberFailures(model) {
  const end = model.connect;
  if (end && end.status === "error" && end.error_kind !== "stopped") {
    store.failures.set(end.server, end.error_text || t(`mcp.error_kinds.${end.error_kind}`));
  }
}

// Draws the series again from its envelopes: the same code live and at a reload.
function redraw({ restoring = false } = {}) {
  const before = store.model?.arrows.filter((a) => a.step).length ?? 0;
  const model = frames(store.envelopes);
  store.model = model;
  store.restoring = restoring;
  rememberFailures(model);
  // Each end says the connection's state (AD-27): the page follows it.
  for (const envelope of store.envelopes) {
    const p = envelope.payload || {};
    if (envelope.kind.endsWith("_ended") && envelope.kind.startsWith("mcp_lab_") && p.connection && !envelope.step_id.includes(".")) {
      store.openServer = p.connection === "open" ? p.server : null;
    }
    if (envelope.kind === "mcp_lab_closed") store.openServer = null;
  }
  renderHeads();
  // Story 17.3: a series run with another model moves and renames the robot (both schemas).
  if (modelKey(modelInfo()) !== archModel) rebuildSchemas();
  renderSequence(model, { restoring });
  renderModelPane(model);
  const stepArrows = model.arrows.filter((a) => a.step);
  if (restoring) {
    stepper.load(stepArrows);
  } else if (stepArrows.length > before) {
    for (const arrow of stepArrows.slice(before)) stepper.push(arrow);
    if (!stepper.live) onShow(current, shownIndex);
  } else {
    stepper.refresh();
    if (stepper.frames.length === 0) onShow(null, -1);
  }
  announce(model);
  store.restoring = false;
  renderControls();
  followResult();
}

function newSeries(first) {
  store.first = first;
  store.envelopes = [];
  store.authorizations = new Map();
  store.model = null;
  clearSequence();
  stepper.clear();
}

// U12: the revision a connection to the glossary asked for (a public server has no choice).
function noteRevision({ server, revision }) {
  if (REVISIONS.includes(revision) && !isNetwork(server)) store.revisionAsked = revision;
}

function applyEnvelope(envelope) {
  // Story 9 (CAP-3, CAP-7, CAP-9): the bar's « Dépense » and « Journal », live, in O(1).
  feedBar(envelope);
  if (envelope.kind === "session_state") {
    store.session = envelope.payload;
    return "controls";
  }
  if (envelope.kind === "model_load_ended") return "state";
  // The reset (AD-27): the session closed the workshop's connection and forgot its series
  // (`first` back to zero), as a reload would show it. The session emits `harness_reset`.
  if (envelope.kind === "harness_reset") {
    newSeries(0);
    store.openServer = null;
    return "redraw";
  }
  if (envelope.context_id !== "mcp_lab" || !KINDS.has(envelope.kind)) return null;
  const n = stepNumber(envelope.step_id);
  if (n === null) return null;
  const opens = envelope.kind === "mcp_lab_exchange_started" && envelope.payload.exchange === "connect" && !envelope.step_id.includes(".");
  if (opens && n >= store.first) {
    newSeries(n);
    noteRevision(envelope.payload);
  }
  if (n < store.first || !store.first) return null;
  keep(envelope);
  return "redraw";
}

// An envelope joins the series; a « Demander » request is tracked here, not re-scanned per render.
function keep(envelope) {
  store.envelopes.push(envelope);
  if (envelope.kind === "mcp_lab_authorization_requested") store.authorizations.set(envelope.payload.request_id, envelope.payload);
  else if (envelope.kind === "mcp_lab_authorization_resolved") store.authorizations.delete(envelope.payload.request_id);
}

let scheduled = null;
function schedule(what) {
  if (!what) return;
  const rank = { controls: 1, redraw: 2, state: 3 };
  if (scheduled && rank[scheduled] >= rank[what]) return;
  const first = !scheduled;
  scheduled = what;
  if (!first) return;
  requestAnimationFrame(async () => {
    const todo = scheduled;
    scheduled = null;
    if (todo === "state") await refreshAsk();
    if (todo === "redraw" || todo === "state") redraw();
    else renderControls();
  });
}

// SSE read by hand, as rag.js: the server names each event after its `kind`.
async function streamEvents() {
  for (;;) {
    try {
      const response = await fetch("/api/stream", {
        headers: store.lastSeq ? { "Last-Event-ID": String(store.lastSeq) } : {},
      });
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let sep;
        while ((sep = buffer.indexOf("\n\n")) !== -1) {
          const raw = buffer.slice(0, sep);
          buffer = buffer.slice(sep + 2);
          const { event, data } = parseSseEvent(raw);
          if (!data) continue;
          if (event === "server_instance") {
            if (store.serverInstance === null) store.serverInstance = data.instance_id;
            else if (data.instance_id !== store.serverInstance) {
              location.reload();
              return;
            }
          } else if (data.seq > store.lastSeq) {
            store.lastSeq = data.seq;
            schedule(applyEnvelope(data));
          }
        }
      }
    } catch {
      // reconnection below resumes at lastSeq
    }
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
}

function parseSseEvent(raw) {
  let event = null;
  let data = null;
  for (const line of raw.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) data = line.slice(5).trim();
  }
  if (!data) return { event, data: null };
  try {
    return { event, data: JSON.parse(data) };
  } catch {
    return { event, data: null };
  }
}

async function fetchState() {
  const response = await fetch("/api/mcp_lab");
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

// AD-27: the availability of the model, read again after each `model_load_ended`.
async function refreshAsk() {
  try {
    const body = await fetchState();
    store.ask = body.ask;
    store.session = body.session_state;
    rebuildSchemas();
  } catch {
    // the next event tries again
  }
}

function renderContent() {
  for (const node of document.querySelectorAll("[data-text]")) {
    const value = text(node.dataset.text);
    if (value) node.textContent = value;
  }
}

async function refresh() {
  let body;
  try {
    body = await fetchState();
  } catch (error) {
    const alert = $("mcp-content-error");
    alert.hidden = false;
    alert.textContent = t("mcp.unavailable", { cause: error.message });
    return null;
  }
  store.content = body.content;
  store.servers = body.servers;
  store.presets = body.call_presets || {};
  store.openServer = body.open_server;
  store.session = body.session_state;
  store.ask = body.ask;
  store.toolRules = body.tool_rules || {};
  store.github = body.github || { status: "disconnected" };
  if (body.open_server) store.selected = body.open_server;
  const alert = $("mcp-content-error");
  alert.hidden = !body.content_error_text;
  alert.textContent = body.content_error_text || "";
  renderContent();
  renderRevisions();
  buildRevisionChoice();
  buildArch();
  buildBefore();
  // The last connection, rebuilt from its envelopes (AD-27): the same code as the stream's.
  const first = stepNumber(body.last_session[0]?.step_id) ?? 0;
  newSeries(first);
  for (const envelope of body.last_session) {
    const n = stepNumber(envelope.step_id);
    if (n !== null && n >= first) keep(envelope);
  }
  if (!store.envelopes.length && first) store.first = first;
  if (body.open_server && store.envelopes[0]?.payload) noteRevision(store.envelopes[0].payload);
  if (store.model === null && store.envelopes[0]) {
    const server = store.envelopes[0].payload?.server;
    if (server && !body.open_server) store.selected = server;
  }
  store.lastSeq = body.seq;
  for (const phase of frames(store.envelopes).phases) store.announced.add(phase.key);
  redraw({ restoring: true });
  store.openServer = body.open_server; // the session's word on the connection, after the replay
  renderControls();
  renderGithub();
  return body;
}

// ---------- CAP-4: GitHub's device flow block (its own OAuth, not a tool's policy) ----------

let githubPollTimer = null;

function startGithubPoll() {
  clearInterval(githubPollTimer);
  if (store.github.status !== "waiting") return;
  githubPollTimer = setInterval(async () => {
    let body;
    try {
      body = await fetchState();
    } catch {
      return; // a transient fetch failure: the next tick tries again
    }
    store.github = body.github || { status: "disconnected" };
    renderControls(); // the generic « Se connecter » follows the token
    renderGithub();
    if (store.github.status !== "waiting") clearInterval(githubPollTimer);
  }, 2000);
}

function renderGithub() {
  const box = $("mcp-github");
  if (!box) return;
  box.hidden = store.selected !== "github";
  const { status } = store.github;
  $("mcp-github-chip").textContent = t(`mcp.github.state.${status}`);
  $("mcp-github-chip").dataset.status = status;
  const text = $("mcp-github-text");
  const code = $("mcp-github-code");
  code.hidden = status !== "waiting";
  if (status === "waiting") {
    text.textContent = t("mcp.github.waiting_text", { uri: store.github.verification_uri });
    code.textContent = store.github.user_code;
  } else if (status === "connected") {
    text.textContent = t("mcp.github.connected_text", { time: duration(store.github.expires_in_s * 1000) });
  } else if (status === "expired") {
    text.textContent = t("mcp.github.expired_text");
  } else if (status === "error") {
    const { error_key: key, error_text: shown } = store.github;
    text.textContent = shown || (key && has(key) ? t(key) : t("mcp.github.error_text"));
  } else {
    text.textContent = t("mcp.github.intro");
  }
  // A disconnection that left the token on disk says so, in place of the state's text.
  const left = status === "waiting" || status === "connected" ? null : store.github.token_file;
  // A connection that could not be written lasts until HarnessLab closes: said as well.
  const unsaved = status === "connected" && store.github.unsaved;
  text.classList.toggle("mcp-github-left", Boolean(left || unsaved));
  if (unsaved) text.textContent += `. ${t("mcp.github.unsaved_text")}`;
  if (left) {
    text.setAttribute("role", "alert");
    text.textContent = t("mcp.github.token_left_text", {
      file: left,
      next: t(`mcp.github.token_left_${store.github.token_resumes ? "resumes" : "ignored"}`),
    });
  } else if (unsaved) text.setAttribute("role", "alert");
  else text.removeAttribute("role");
  const connectButton = $("mcp-github-connect");
  connectButton.hidden = status === "connected";
  connectButton.textContent = status === "expired" ? t("mcp.github.reconnect") : t("mcp.github.connect");
  $("mcp-github-disconnect").hidden = status !== "connected" && !left; // to try again
  startGithubPoll();
}

async function githubConnect() {
  const answer = await post("/api/intentions/github_connect", {});
  store.github = answer.ok
    ? { status: "waiting", ...answer.body }
    : { status: "error", error_text: refusalText(answer) };
  renderGithub();
}

async function githubDisconnect() {
  const answer = await post("/api/intentions/github_disconnect", {});
  store.github = { status: "disconnected", token_file: answer.body?.token_file };
  if (store.github.token_file) {
    try {
      store.github = (await fetchState()).github || store.github; // what the next launch does
    } catch {
      /* the warning is shown with what the answer said */
    }
  }
  renderControls();
  renderGithub();
}

function startPanes() {
  const labels = {
    servers: t("mcp.panes.servers"),
    seq: t("mcp.panes.seq"),
    model: t("mcp.panes.model"),
  };
  panes = createPanes({
    panes: ["servers", "seq", "model"],
    labels,
    storageKey: PANES_KEY,
    layout: $("layout"),
    left: "servers",
    row: ["seq", "model"],
    pinned: ["seq"],
    chips: $("mcp-pane-chips"),
    escape: true, // story 3 (V1.1): Echap leaves « Mode focus »
    onChange: () => {
      panes.render();
      scheduleSchemas();
    },
  });
  panes.load();
  panes.start();
}

// U12: the two windows of « Se connecter ». The content keeps its ids and is updated by the
// stream whether shown or not; the schemas are measured again once their window is open.
function openHelp(button, body, title) {
  openDialog({
    title: text(title),
    opener: button,
    body: () => {
      scheduleSchemas();
      return $(body);
    },
  });
}

const openPurpose = () => openHelp($("mcp-purpose"), "mcp-purpose-body", "purpose.title_text");

// A link to `/mcp#mcp-purpose` still leads to the explanation.
function followHash() {
  if (location.hash === "#mcp-purpose" && !$("mcp-purpose-body").closest("dialog")) openPurpose();
}

// The schemas' wires, measured again: in a closed window, they have no size.
function scheduleSchemas() {
  layer?.schedule();
  beforeLayer?.schedule();
}

function startSequence() {
  stepper = createStepper($("mcp-stepper"), {
    onShow,
    describe: describeStep,
    onLive: (live) => {
      if (live) {
        suspended = false;
        unseen = 0;
        renderNewChip();
      }
      layer?.schedule();
    },
  });
  const body = $("mcp-seq-body");
  const leave = () => {
    if (programmatic) return;
    suspended = true;
  };
  body.addEventListener("wheel", leave, { passive: true });
  body.addEventListener("touchmove", leave, { passive: true });
  body.addEventListener("scroll", () => {
    if (!programmatic && document.activeElement?.closest?.("#mcp-seq-body")) suspended = true;
  });
  $("mcp-seq").addEventListener("keydown", onSequenceKey);
  for (const type of ["wheel", "touchmove", "pointerdown", "keydown"]) {
    document.addEventListener(type, stopFollowing, { capture: true, passive: true });
  }
  $("mcp-new-messages").addEventListener("click", () => {
    suspended = false;
    unseen = 0;
    renderNewChip();
    const entry = current ? rows.get(current.key) : null;
    entry?.li.scrollIntoView({ block: "nearest" });
  });
  // The chronometer of a call to the model waiting for its answer (AD-1: anchored on its `ts`).
  setInterval(() => {
    for (const chrono of document.querySelectorAll(".mcp-chrono")) {
      const since = Date.parse(chrono.dataset.since);
      if (Number.isFinite(since)) chrono.textContent = duration(Math.max(0, Date.now() - since));
    }
  }, 500);
}

async function main() {
  await textsReady; // the page's texts and formats in the session's language
  // Lot C (C3): the projection mode is site-nav.js's (the seven pages); the wires follow it.
  onProjectionChange(() => layer?.schedule());
  startPanes();
  startSequence();
  let view = "after";
  try {
    view = localStorage.getItem(ARCH_KEY) || "after";
    const revision = localStorage.getItem(REVISION_KEY);
    if (REVISIONS.includes(revision)) store.revision = store.revisionAsked = revision;
  } catch {
    // No storage: « Avec MCP », and the stateless revision (G8).
  }
  let body = await refresh();
  while (!body) {
    await new Promise((resolve) => setTimeout(resolve, 2000));
    body = await refresh();
  }
  setArchView(view, false);
  for (const button of $("mcp-arch-switch").querySelectorAll("[role=radio]")) {
    button.addEventListener("click", () => setArchView(button.dataset.view));
  }
  $("mcp-arch-switch").addEventListener("keydown", (event) => {
    if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(event.key)) return;
    event.preventDefault();
    setArchView(store.archView === "before" ? "after" : "before");
    $("mcp-arch-switch").querySelector('[aria-checked="true"]').focus();
  });
  for (const id of ["mcp-changes", "mcp-purpose"]) prependPicto($(id), "help");
  $("mcp-changes").addEventListener("click", () => openHelp($("mcp-changes"), "mcp-changes-body", "revisions.all_changes_text"));
  $("mcp-purpose").addEventListener("click", openPurpose);
  window.addEventListener("hashchange", followHash);
  followHash();
  $("mcp-connect").addEventListener("click", connect);
  $("mcp-stop").addEventListener("click", stop);
  $("mcp-github-connect").addEventListener("click", githubConnect);
  $("mcp-github-disconnect").addEventListener("click", githubDisconnect);
  renderGithub();
  $("mcp-authorize-allow").addEventListener("click", () => authorize("allow_once"));
  $("mcp-authorize-deny").addEventListener("click", () => authorize("deny"));
  document.body.dataset.mcpReady = "true";
  streamEvents();
}

main();
