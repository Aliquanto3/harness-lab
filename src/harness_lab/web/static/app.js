// AD-1: the single client-side store. It consumes every SSE event, visible
// panes or not, and only ever formats/derives (never recomputes business
// data such as tokens or availability).

// Languages (2/5): every text of the page comes from `content/ui.yaml` through `t()`, in the
// session's language; the formats of numbers, amounts and dates follow it.
import { dateTimeFormat, joinList, numberFormat as intlNumber, ready as textsReady, section, t } from "./i18n.js";
// Story 2 (2026-09-30): « Affichage ▾ » and the language picker, shared by the five pages.
import {
  languageChanging,
  onProjectionChange,
  projectionOn,
  renderLanguagePicker as drawLanguagePicker,
  setDisplayMenu,
  useSessionState,
} from "./site-nav.js";
import { icon as picto, iconEl as pictoEl, prependIcon as prependPicto } from "./icons.js"; // C6 (K-06, I-17)
import { createStage } from "./stage.js";
import { trifectaView } from "./trifecta.js"; // E1
import { feedBar } from "./bar.js";
import { carbonText, energyText, footprintRows, footprintTable, measured, measureIcon } from "./footprint-table.js"; // U5
import { announceFloating, closeWhenOtherOpens, focusablesIn } from "./floating.js"; // D3 (K-08, K-09)
import { bindSummary, detailItemId, onDetailChange, openDetail, refreshDetail } from "./detail-drawer.js"; // S16, S17
import { subWhere } from "./subagent-where.js"; // L4
import { confirmCloudTarget, refreshTargetPickers, renderTargetPicker } from "./targets.js"; // L4
import { askPrediction, forgetAnswers, forgetPredictions, loadQuiz, openQuiz, predictionFor, questionsOf, recapNode } from "./quiz.js"; // H3 (I-04, I-05)
import { openHarnessMap, refreshHarnessMap, setupHarnessMap } from "./harness-map.js"; // V1.4-2, U13
import { initToolbar } from "./toolbar.js"; // D3 (I-16): the bottom bar, a real toolbar
import { installParts, installing } from "./install-hint.js"; // S13
import { otherModelsLink } from "./other-models-link.js"; // J7
import { describedBy, isUnavailable, markBlocked, setUnavailable } from "./reasons.js"; // D1 (K-02)
// Recette du 02/10: the final answer's Markdown, rendered in the Vue humain only.
import { renderMarkdown } from "./markdown.js";
// J7 review, S15: the trace components of the guardrails' downloads (`guardrail:<id>`).
const GUARDRAIL_COMPONENTS = ["guardrails.toxicity", "guardrails.injection"];
// Lot 2 (2026-10-04): the shared diagram's primitives (blocks, halo, wires, layer).
import { block as diagramBlock, light, marker, svgEl, wire, wireLayer } from "./diagram.js";
// Lot 4 (2026-10-04, AD-28): the panes' mechanics, shared with /mcp (the projection mode is
// site-nav.js's since lot C, C3).
import { createPanes } from "./panes.js";
import { createModelMenu, modelEntries } from "./model-menu.js"; // T5
import { closeWindowPanel, createWindowPicker, handleWindowState, renderWindowPicker, windowPanelOpen } from "./window-picker.js";
// V1.5 story 3: « En faire un cas » on a finished turn.
import { canMakeCase, openCaseForm } from "./agent-case-form.js";
import { caseBadge } from "./agent-eval-badge.js"; // V1.5 story 4; U7: the page is /evaluation
import { structuredText } from "./structured-text.js"; // T4: a brick's explanation
import { permissionParts } from "./permissions.js"; // P5: the permission table of the Hooks card
import { initTodos, todoList, todoPanel, todosEnvelope } from "./todos.js"; // P2
import { closeAsk, fillField, focusField, initField, setFieldReady, setFieldText } from "./composer-field.js"; // S35
import { attachmentLabels, attachmentsToSend, initMcpAttach, messageSent, syncMcpAttach } from "./mcp-attach.js"; // S35
import { draftsBack, draftsKey, editorOf, editorShown, focusEditor, forgetDrafts, hasDraft, initBrickEditors } from "./brick-editors.js"; // T3

const PANES = ["bricks", "human", "ctx", "orch", "schema"];
const PANE_LABELS = section("main.pane_titles");

const store = {
  sessionState: null,
  // Languages (1/5): `{language, languages, language_locked}` from `/api/state`; the lock
  // follows `session_state` and is lifted by `conversation_cleared` or `harness_reset`.
  language: null,
  // AD-12: the model indicator's only source (`session_state.active_model`, `/api/state`).
  activeModel: null,
  // Story 17: the load in progress, from `model_load_started` to `model_load_ended`
  // ({ model, startedAt }), and the model menu's list (`GET /api/diagnostic`).
  modelLoad: null,
  // L4: what the last choice of the sub-agent's model answered, in its drawer.
  subNotice: null,
  // L4: how the last load of its model ended, in the top bar after `topStatus` (the main one's).
  subStatus: null,
  modelList: null,
  // Story 26: the last `context_window_state` (the window and its choices, as the session
  // computed them, AD-1); the panel's choice waiting for « Appliquer » and its last refusal
  // (UI state only).
  // The journal's tip when `/api/state` answered: an older `model_load_ended`, replayed by
  // the stream after a reload, does not come back in the top bar.
  liveFrom: 0,
  architecture: { nodes: [], edges: [] },
  journal: [],
  // FR-4: the id of the source the user clicked (a schema node's `node.id`, `brick:{id}`,
  // `step:{key}`…), and the link keys it carried (story 34); `null` when nothing is selected.
  selection: null,
  selectionKeys: null,
  // Story 34, UI state only: the link keys of the element under the pointer or the keyboard
  // focus (`data-links`); every pane lights what shares one of them.
  linkHover: null,
  // Lot 4 (AD-28): the hidden panes, the focused one and the sizes the user dragged (story 8f:
  // `bricks` width and `schema` height in px, `human` / `ctx` / `orch` as flex-grow weights)
  // are panes.js's, read here through `panes`.
  get hiddenPanes() {
    return panes.hidden;
  },
  get focusedPane() {
    return panes.focused;
  },
  set focusedPane(paneId) {
    panes.focused = paneId;
  },
  // Gauge source: the most recent of `context_preview` / `context_rendered` (AD-9), and the
  // call it measures (the envelope's `call_id`, `null` for a preview; story 34).
  gauge: null, // { payload, preview, callId }
  cacheGauge: null, // V1.3 story 2: { payload: the last call's model_call_ended, cause }
  cachePrefix: null, // the last prefix_not_reused, kept for the call it precedes
  turns: [], // one projection per turn, filled only from its events
  // `conversation_cleared`: index of the first turn still shown (Vue humain, Contexte LLM,
  // Orchestration), and the seq of the clearing, to hide the MCP connections seen before it.
  chatFrom: 0,
  clearedSeq: null,
  // V1.4 story 4 (CAP-5): the turns a strategy took out of the history (hidden in the Vue
  // humain and Contexte LLM), the marker shown in place of the first one, « Compacter ▾ »'s
  // last `compaction_state`, the overflow cards already used, and their refusal.
  compactedOut: new Set(),
  compactMarkers: new Map(), // first removed turn id -> { strategy, text, turnId }
  compactionState: null,
  compactUsed: new Set(),
  compactErrors: new Map(), // overflow turn id -> refusal text
  compactMenuError: null,
  compactPending: null, // the overflow card whose compaction turn runs
  replayGone: false, // a strategy without a resend forgot the replay (the session's `_last`)
  // Story 10: the last `scenario_changed` ({ program, active }); the seq of the last
  // `harness_reset`, the first journal index the event log shows, and the top bar's message.
  scenarios: null,
  resetSeq: null,
  beforeErase: null, // D2: chatFrom, clearedSeq and resetSeq before the last erasure
  logFrom: 0,
  topStatus: null,
  connectionLost: false, // E003: the live stream failed several times in a row
  serverInstance: null, // A1: the journal instance this page follows
  composerError: null,
  // Story 9b: the turn comparison open in Contexte LLM, UI state only: { left, right } turn ids.
  compare: null,
  guide: null, // H1: the last `guide_changed` (the guided tour, as the session computed it)
  pendingPrediction: null, // H3: the prediction answered, until its turn starts (then `turn.prediction`)
  trainerMode: false, // H4: the last `trainer_mode_changed` (the session's own, `/api/state`'s at the load)
  bricks: null, // last `bricks_changed` payload: cards and system prompt, as the session computed them
  // Story 14: the last `memory_changed` ({ entries, path, error_text }), as the session wrote it
  // (AD-1).
  memory: null,
  // T3: the texts typed in the drawer and not saved, `{ text, base }`, the memory's by entry id
  // (UI state only, brick-editors.js).
  promptDraft: null,
  memoryDrafts: new Map(),
  compressionCompare: null, // J16: the « Comparer » panel (running, error, result), UI state only
  downloadError: null, // story 15: the last refusal of « Télécharger » (UI state only)
  // Story 15: the last failure of the RAG's download or build (`harness_error`), or a stopped
  // download (finition V1, #20): `{ text, error }`, `error` false for a stop (neutral).
  ragNotice: null,
  rerankNotice: null, // story 16: the same, for the reranker's download or load
  guardrailNotices: {}, // J7 review, S15: the same, for a guardrail's download, by component
  otherModelOpen: null, // S15: Prompt Guard's block, folded or unfolded by the user (UI state only)
  foldedOptions: new Set(), // S17: ids of the bricks whose option list the user folded (UI state only)
  closedPayloads: new Set(), // seq of outbound payloads folded by the user (open by default)
  openApprovalPayloads: new Set(), // approval ids whose payload is unfolded in the Vue humain card
  // Story 19, UI state only: the context Contexte LLM shows, `null` for the main one, else
  // `{ turn, sub }` (a turn id and a sub-agent's `context_id`); back to the main one if absent.
  ctxView: null,
  // Story 13, UI state only: « Afficher le raisonnement » (remembered by the browser, shown by
  // default), and the reasoning blocks the user unfolded (`chat:` or `ctx:` + turn id).
  showReasoning: true,
  openReasoning: new Set(),
  // Story 32, UI state only: Contexte LLM's view (« Lecture groupée », « Texte exact »,
  // « Corps JSON »; remembered by the browser), the « déjà lu » blocks unfolded (by call), the
  // JSON nodes the user toggled (lot 1 of 2026-10-04: a tree opens on its root's keys, every
  // node under it folded) and the exact texts shown, by key.
  // `null`: no choice made yet, the pane picks (« Lecture simple » at module 1, else grouped).
  ctxMode: null,
  openSeen: new Set(),
  jsonToggled: new Set(),
  openExact: new Set(),
  // Harness steps outside any turn (MCP discovery), each placed after the turns seen so far.
  offTurn: [],
  // Orchestration, UI state only (story 8d): the rail follows the live turn until a click
  // freezes it; what the user unfolded; the event log, folded until asked.
  orch: {
    live: true,
    userOpen: new Set(), // step keys unfolded by the user (frozen view)
    turnOpen: new Map(), // turn id -> unfolded, when the user chose
    selected: null, // the step key last clicked
    current: null, // the live step's key, computed at each render
    // The live step is not unfolded as the live one: sticky (always open) or quiet (lot 1 of
    // 2026-10-04: on a click only); a frozen view then keeps it as it was.
    currentApart: false,
    prepGroupOpen: true,
    prepOpen: new Set(), // MCP connection lines unfolded
    logOpen: false,
    logRowsOpen: new Set(), // event log rows whose JSON is shown, by first seq
  },
};

// Gauge group -> DESIGN.md segment colour token (formatting only).
const GROUP_COLORS = {
  system_prompt: "--color-segment-system-prompt",
  global_memory: "--color-segment-global-memory",
  tool_catalog: "--color-segment-tool-descriptions",
  skill_catalog: "--color-segment-tool-descriptions",
  skill_body: "--color-segment-tool-descriptions",
  history: "--color-segment-history",
  rag_excerpt: "--color-segment-rag",
  mcp_resource: "--color-segment-rag", // S34: a text brought to the message, like an excerpt
  tool_result: "--color-segment-tool-results",
  subagent_result: "--color-segment-tool-results",
  // ponytail: DESIGN.md has no hook colour yet; the harness primary keeps it apart from the message.
  hook_injection: "--color-primary",
  message: "--color-segment-message",
};

// Story 33: the disciplines, in the order of the legends. A segment, a gauge group and a brick
// card carry theirs from the session (`discipline`, `category`, AD-1); the colours are the
// `--color-discipline-*` tokens, read by `[data-discipline]` in app.css.
const DISCIPLINE_IDS = ["prompt", "context", "harness"];
const DISCIPLINE_NAMES = section("main.disciplines");
const disciplines = () => DISCIPLINE_IDS.map((d) => [d, DISCIPLINE_NAMES[d]]);
// Neutral: no brick (message, template), an assistant turn, or a brick the table lacks; one
// label in the legend and in the tooltips.
const disciplineName = (d) => (DISCIPLINE_IDS.includes(d) ? DISCIPLINE_NAMES[d] : DISCIPLINE_NAMES.neutral);

// A legend: one bordered swatch and a name per discipline. `network`: the yellow never alone,
// its swatch carries the globe (DESIGN.md > Colors).
function disciplineLegend(className, items) {
  const list = el("ul", className);
  for (const [discipline, label] of items) {
    const item = el("li", "discipline-legend-item");
    item.dataset.discipline = discipline;
    // E6: « Hors brique » explained where the legend shows it (the written line is in Contexte LLM).
    if (discipline === "neutral") item.title = t("main.ctx.brick_note", { name: label });
    const swatch = el("span", "discipline-swatch");
    if (discipline === "network") swatch.appendChild(picto("globe"));
    swatch.setAttribute("aria-hidden", "true");
    item.append(swatch, el("span", "", label));
    list.appendChild(item);
  }
  return list;
}

// The formats of the session's language (`i18n.js`), read at each call: never before the
// texts are there.
const numberFormat = () => intlNumber({ maximumFractionDigits: 1 });
const fmt = (n) => numberFormat().format(n);
const seconds = (ms) => `${numberFormat().format(Math.max(ms, 0) / 1000)} s`;
// FinOps: amounts in dollars (or euros), 4 significant digits, in the language's pattern
// (« 0,02 $ », « $0.02 »); formatting only.
const moneyFormat = () => intlNumber({ maximumSignificantDigits: 4 });
const usd = (n) => t("common.format.usd", { amount: moneyFormat().format(n) });
// What the user (or the model) wrote, quoted as the language quotes: « … », “…”, „…“.
const quote = (text) => t("common.format.quote", { text });
// « Outil : 3 », « Tool: 3 »: a label and its value, with the language's colon.
const labelValue = (label, value) => t("common.format.label_value", { label, value });

// ---------- SSE: manual parsing, because the server names each event after
// its `kind` and EventSource cannot listen for an unknown kind generically. ----------

// Story 2 of the deferred leftovers (E003): after this many attempts in a row without a
// single event, the top bar says the connection is lost; the first event received clears it.
const STREAM_FAILURES_SHOWN = 3;

async function streamEvents(fromSeq, onEnvelope, onConnection = () => {}) {
  let lastSeq = fromSeq;
  let failures = 0;
  for (;;) {
    let received = false;
    try {
      const response = await fetch("/api/stream", {
        headers: lastSeq ? { "Last-Event-ID": String(lastSeq) } : {},
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let sep;
        while ((sep = buffer.indexOf("\n\n")) !== -1) {
          const rawEvent = buffer.slice(0, sep);
          buffer = buffer.slice(sep + 2);
          const { event, data } = parseSseEvent(rawEvent);
          if ((event || data) && !received) {
            // The server always sends `server_instance` first: the connection is back.
            received = true;
            failures = 0;
            onConnection(true);
          }
          if (event === "server_instance") {
            // A1: another process's journal, where lastSeq means nothing: resync by reloading.
            if (!sameServerInstance(data?.instance_id)) return;
          } else if (data) {
            lastSeq = data.seq;
            onEnvelope(data);
          }
        }
      }
    } catch {
      // Reconnection below picks up at lastSeq: no event lost or duplicated.
    }
    // The retry keeps its pace (1 s); after a few in a row, the top bar says why nothing moves.
    if (!received && ++failures >= STREAM_FAILURES_SHOWN) onConnection(false);
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
}

function parseSseEvent(rawEvent) {
  let event = null;
  let data = null;
  for (const line of rawEvent.split("\n")) {
    if (line.startsWith("data:")) {
      data = line.slice(5).trim();
    } else if (line.startsWith("event:")) {
      // Only `server_instance` needs it: an envelope's own `kind` says the rest.
      event = line.slice(6).trim();
    }
    // `id:` is redundant with the envelope's own `seq`.
  }
  if (!data) return { event, data: null };
  try {
    return { event, data: JSON.parse(data) };
  } catch {
    return { event, data: null };
  }
}

// The journal this page was built from (`/api/state`, else the first stream). HarnessLab
// relaunched while the tab stayed open: a new journal, from seq 1, with turn ids already
// used; the page reloads, which replays it whole (AD-1). False when reloading.
function sameServerInstance(instanceId) {
  if (!instanceId) return true;
  if (store.serverInstance === null) store.serverInstance = instanceId;
  if (instanceId === store.serverInstance) return true;
  location.reload();
  return false;
}

const resetStatusText = () => t("main.top_bar.reset_done");
const RESET_STATUS_MS = 6000;
let resetStatusTimer = null;

// The "last known" states (`session_state`, the architecture, the bricks…): `/api/state`
// already gave the latest of each, up to `store.liveFrom`. An older one, replayed by the
// stream after a reload, would take the page back in time (a composer enabled then
// disabled by past turns): only a later one applies.
const isLive = (envelope) => envelope.seq > store.liveFrom;

function applyEnvelope(envelope) {
  store.journal.push(envelope);
  // FinOps: every paid call counts, the « LLM nu » screen's and the diagnostic's included.
  // Story 9 (CAP-3, CAP-7, CAP-9): the bar's « Dépense » and « Journal », live, in O(1).
  feedBar(envelope);
  todosEnvelope(envelope, isLive(envelope)); // P2
  // Story 29: the « LLM nu » screen's events (context `llm`, no turn) go to the event log
  // only; no pane of the workshop shows them. Story 6 (2026-09-30): so do the MCP
  // workshop's (context `mcp_lab`), its outbound requests included: never the brick's.
  if ((envelope.context_id === "llm" || envelope.context_id === "mcp_lab") && envelope.kind !== "session_state") {
    scheduleRender();
    return;
  }
  const p = envelope.payload;
  const turn = envelope.turn_id ? store.turns.find((t) => t.id === envelope.turn_id) : null;
  // Story 19 (AD-11): a sub-agent's events fill its own projection, never the turn's gauge,
  // context or text; the Vue humain only gets the phase and H5's validations.
  if (turn && envelope.context_id?.startsWith("sub") && SUB_KINDS.has(envelope.kind)) {
    applySubEnvelope(turn, subProjection(turn, envelope), envelope);
    scheduleRender();
    return;
  }
  switch (envelope.kind) {
    case "session_state":
      // A new attempt clears the earlier failures, replayed or not (they come from the stream only).
      if (p.state === "download" || p.state === "index_build") {
        store.ragNotice = store.rerankNotice = null;
        store.guardrailNotices = {};
      }
      if (!isLive(envelope)) break;
      store.sessionState = p;
      // The diagnostic session's own states carry no model: the last known one stays.
      if (p.active_model !== undefined) store.activeModel = p.active_model;
      if (p.state === "idle") store.composerError = null;
      if (typeof p.language_locked === "boolean" && store.language) {
        store.language.language_locked = p.language_locked;
      }
      break;
    case "language_changed":
      // Another tab changed the language: this page reloads in it too. Only against a language
      // `/api/state` gave (without it, a replayed change would reload the page).
      if (isLive(envelope) && !languageChanging() && store.language && p.language !== store.language.language) {
        location.reload();
      }
      break;
    case "architecture_changed":
      if (isLive(envelope)) store.architecture = p;
      break;
    case "context_preview":
      if (isLive(envelope)) store.gauge = { payload: p, preview: true, callId: null };
      break;
    case "context_window_state":
      if (isLive(envelope)) handleWindowState(p); // story 26: the « Fenêtre » panel
      break;
    case "bricks_changed":
      if (isLive(envelope)) store.bricks = p;
      break;
    case "memory_changed":
      if (isLive(envelope)) store.memory = p;
      break;
    case "conversation_cleared":
      // Past turns leave the Vue humain, Contexte LLM and Orchestration; the event list keeps them.
      if (isLive(envelope) && store.language) store.language.language_locked = false;
      dropSelection(); // story 34: its keys named what is gone
      clearCtxFolds(); // story 32: the folds of calls that are gone
      store.beforeErase = frontSnapshot(); // D2: what « Annuler » puts back, in every tab
      store.chatFrom = store.turns.length;
      store.clearedSeq = envelope.seq;
      store.compare = null;
      store.compressionCompare = null; // J16: its text was the cleared conversation's
      break;
    case "clear_undone":
      // D2: the erasure is undone; the panes show the turns the erasure had hidden again (in
      // every tab, and on a reload that replays the journal). The prompt hid nothing.
      if (p.kind !== "default_prompt" && store.beforeErase) {
        Object.assign(store, store.beforeErase);
        store.beforeErase = null;
      }
      if (p.kind === "reset") draftsBack(); // T3
      store.compare = null;
      break;
    case "history_compacted":
      // V1.4 story 4: the exchanges out of the history leave the Vue humain and Contexte LLM;
      // the marker (summary or « N échanges retirés ») takes the first one's place.
      for (const id of p.removed_turn_ids) store.compactedOut.add(id);
      if (p.removed_turn_ids.length) {
        store.compactMarkers.set(p.removed_turn_ids[0], {
          strategy: p.strategy,
          text: p.message_text,
          turnId: envelope.turn_id,
        });
      }
      if (turn) turn.summaryText = p.summary_text;
      // P6: a clearing made by a turn itself, before its first call, keeps that turn's replay.
      if (!(p.strategy === "clear_tool_results" && envelope.turn_id)) store.replayGone = true;
      dropSelection();
      break;
    case "compaction_state":
      store.compactionState = p;
      break;
    case "guide_changed":
      if (isLive(envelope)) store.guide = p; // H1
      break;
    case "trainer_mode_changed":
      if (isLive(envelope)) store.trainerMode = p.enabled; // H4
      break;
    case "scenario_changed":
      if (!isLive(envelope)) break;
      store.scenarios = p;
      if (!p.refresh) {
        forgetPredictions(); // H3: a launch asks its predictions again
        closeAsk(); // S35: the prompt it offers is the scenario's just left
      }
      rememberProgress(p.progress); // H2: the learner's progress, kept by the browser
      // Lot E (E5): a refresh after a model load is no launch: the load's outcome stays.
      if (p.active && !p.refresh) store.topStatus = store.subStatus = null;
      break;
    case "harness_reset":
      store.subNotice = store.subStatus = null;
      // Like `conversation_cleared`, but the panes go back to « Aucun tour », the MCP
      // connections seen so far stay in the harness preparation, and the event log restarts.
      if (isLive(envelope) && store.language) store.language.language_locked = false;
      dropSelection();
      clearCtxFolds();
      store.beforeErase = frontSnapshot(); // D2: what « Annuler » puts back, in every tab
      store.chatFrom = store.turns.length;
      store.resetSeq = envelope.seq;
      store.compare = null;
      store.compressionCompare = null; // J16
      store.logFrom = store.journal.length;
      eventLog.list?.remove();
      Object.assign(eventLog, { groups: [], processed: store.logFrom, rows: [], list: null });
      forgetDrafts(envelope.ts, isLive(envelope)); // T3: a reload too, for a tab that was on another page
      forgetAnswers(); // H3: the quiz answers go with the session
      if (!isLive(envelope)) break; // an earlier reset: no confirmation in the top bar
      closeAsk(); // S35
      setWelcomeClosed(false); // lot A (A2): the welcome card is offered again
      store.topStatus = resetStatusText();
      // A4: a discreet confirmation, over the panes: it leaves on its own.
      clearTimeout(resetStatusTimer);
      resetStatusTimer = setTimeout(() => {
        if (store.topStatus !== resetStatusText()) return;
        store.topStatus = null;
        render();
      }, RESET_STATUS_MS);
      break;
    case "model_load_started": {
      // L3: the sub-agent's own local model is named as such; the main agent's does not move.
      const own = envelope.brick === "subagent";
      // Story 26: a reload with another window is named by its phase label.
      store.modelLoad = {
        model: p.model,
        startedAt: Date.parse(envelope.ts),
        phaseLabel: own ? t("main.subagent.model.loading", { label: p.model.label }) : p.window ? p.phase_label : null,
        subagent: own,
      };
      store.subNotice = store.subStatus = null;
      if (own) break; // it may follow a load of the main agent's model: what that one said stays
      store.topStatus = null;
      store.compressionCompare = null; // J16: the columns were the previous model's
      break;
    }
    case "model_load_ended":
      store.modelLoad = null;
      // A load that fell back, or a choice not saved, says so in the top bar (live only).
      if (isLive(envelope)) {
        const why = p.reason_text ?? null;
        const own = envelope.brick === "subagent";
        if (!own) store.topStatus = why;
        else {
          store.subStatus = why && p.status === "error" ? t("main.subagent.model.load_failed", { reason: why }) : why;
          store.subNotice = why;
        }
      }
      scheduleModelList();
      break;
    case "turn_started":
      store.topStatus = store.subStatus = null;
      store.subNotice = null;
      store.compare = null; // the new turn's live context shows in Contexte LLM
      store.ctxView = null; // story 22: each new turn opens on « Agent principal »
      if ((p.kind ?? "message") === "message") store.replayGone = false; // V1.4 story 4
      store.turns.push({
        id: envelope.turn_id,
        message: p.message,
        kind: p.kind ?? "message", // V1.4 story 4: `compaction`, a harness turn
        summaryText: null, // V1.4 story 4: its summary, once applied
        model: p.active_model ?? null, // story 17: « Modèle : … » and « Comparer »
        replayOf: p.replay_of, // story 9b: the turn this one replays, or null
        caseId: p.case_id ?? null, // V1.5 story 4: the case run that played it, or null
        attachments: p.attachments ?? [], // S34: the MCP resources joined to the message
        startedAt: Date.parse(envelope.ts),
        callStartedAt: null,
        phaseLabel: null,
        firstToken: false,
        stopRequested: false,
        context: null,
        text: "",
        reasoning: "",
        // Story 13: the reasoning of the turn's earlier calls, in order (the current one is
        // `reasoning`), so a multi-call turn keeps them all in the Vue humain.
        pastReasoning: [],
        callEnded: null,
        overflow: null,
        truncated: null,
        notices: [],
        errors: [],
        status: null,
        limit: null,
        // Orchestration, in the real order: model calls, tool executions, harness events.
        steps: [],
        subs: new Map(), // story 19: `context_id` -> the projection of a sub-agent
        prediction: null, // H3: the person's prediction for this turn, recalled under its answer
      });
      if (store.pendingPrediction && store.pendingPrediction.message === p.message && (p.kind ?? "message") === "message") {
        store.turns.at(-1).prediction = store.pendingPrediction;
        store.pendingPrediction = null;
      }
      break;
    case "context_rendered":
      if (isLive(envelope)) store.gauge = { payload: p, preview: false, callId: envelope.call_id };
      if (turn) {
        turn.context = p;
        turn.steps.push({ type: "call", id: envelope.call_id, context: p, startedAt: null, ended: null });
      }
      break;
    case "context_reconciled":
      // AD-4, chat mode: `usage` came back; its figures replace the estimate of that call.
      if (isLive(envelope)) store.gauge = { payload: p, preview: false, callId: envelope.call_id };
      if (turn) {
        const call = turn.steps.find((s) => s.type === "call" && s.id === envelope.call_id);
        if (call) call.context = p;
        if (lastCall(turn) === call) turn.context = p;
      }
      break;
    case "context_overflow":
      if (turn) turn.overflow = p;
      break;
    case "model_call_started":
      if (turn) {
        // A new call of the same turn: the indicator comes back until its first token.
        if (turn.reasoning) turn.pastReasoning.push(turn.reasoning);
        Object.assign(turn, {
          phaseLabel: p.phase_label,
          callStartedAt: Date.parse(envelope.ts),
          firstToken: false,
          text: "",
          reasoning: "",
          withheld: Boolean(p.withheld), // story 5: the answer shows only once checked
        });
        lastCall(turn).startedAt = Date.parse(envelope.ts);
      }
      break;
    case "model_first_token":
      if (turn) turn.firstToken = true;
      break;
    case "model_delta":
      // A tool call is shown in Orchestration, never as chat text.
      if (turn && p.channel !== "tool_call") turn[p.channel] += p.text;
      break;
    case "model_call_ended":
      // V1.3 story 2: the cache gauge reads this call's cells and the cause that preceded it;
      // V1.2 story 10: never a call of the RAG workshop (context `rag_lab`), not the chat's.
      if (envelope.context_id !== "rag_lab") {
        store.cacheGauge = {
          payload: p,
          cause: store.cachePrefix ? store.cachePrefix.cause : null,
          again: store.cachePrefix ? store.cachePrefix.again_tokens : null, // P7: the tokens read again
        };
        store.cachePrefix = null;
      }
      // AD-2: the `*_ended` payload is authoritative and replaces the deltas.
      if (turn) {
        Object.assign(turn, { callEnded: p, text: p.text, reasoning: p.reasoning });
        lastCall(turn).ended = p;
      }
      break;
    case "tool_started":
      if (turn) {
        Object.assign(turn, {
          phaseLabel: p.phase_label,
          callStartedAt: Date.parse(envelope.ts),
          firstToken: false,
        });
        turn.steps.push({
          type: "tool",
          stepId: envelope.step_id, // a sub-agent hangs on it by `parent_step` (story 19)
          started: p,
          brick: envelope.brick,
          component: envelope.component, // the schema node in action
          trigger: envelope.trigger, // AD-2: `model` when the model decided the call
          startedAt: Date.parse(envelope.ts),
          ended: null,
        });
      }
      break;
    case "mcp_resource_started":
      // S35: a joined resource is read before the RAG and any call, its own step.
      if (turn) {
        Object.assign(turn, { phaseLabel: t("main.orch.resource.phase"), callStartedAt: Date.parse(envelope.ts), firstToken: false });
        turn.steps.push({ type: "resource", stepId: envelope.step_id, brick: envelope.brick, component: envelope.component, started: p, startedAt: Date.parse(envelope.ts), ended: null });
      }
      break;
    case "mcp_resource_ended": {
      const read = turn?.steps.filter((s) => s.type === "resource").at(-1);
      if (read) read.ended = p;
      break;
    }
    case "rag_search_started":
      // Story 15: the harness searches the corpus before the first call (its own step).
      if (turn) {
        Object.assign(turn, { phaseLabel: p.phase_label, callStartedAt: Date.parse(envelope.ts), firstToken: false });
        turn.steps.push({ type: "rag", started: p, component: envelope.component, startedAt: Date.parse(envelope.ts), ended: null });
      }
      break;
    case "rag_search_ended": {
      const search = turn?.steps.filter((s) => s.type === "rag").at(-1);
      if (search) search.ended = p;
      break;
    }
    case "rag_rerank_started":
      // Story 16: the reranker scores the candidates, its own step after the search.
      if (turn) {
        Object.assign(turn, { phaseLabel: p.phase_label, callStartedAt: Date.parse(envelope.ts), firstToken: false });
        // The texts are the search's (by `chunk_id`): the step keeps the search it reranks.
        const search = turn.steps.filter((s) => s.type === "rag").at(-1) ?? null;
        turn.steps.push({ type: "rerank", started: p, search, component: envelope.component, startedAt: Date.parse(envelope.ts), ended: null, progress: null });
      }
      break;
    case "rag_rerank_progress": {
      const rerank = turn?.steps.filter((s) => s.type === "rerank").at(-1);
      if (rerank) rerank.progress = p;
      break;
    }
    case "rag_rerank_ended": {
      const rerank = turn?.steps.filter((s) => s.type === "rerank").at(-1);
      if (rerank) rerank.ended = p;
      break;
    }
    case "compression_started":
      // Story 20: the harness compresses tool results and RAG excerpts before a call.
      if (turn) {
        Object.assign(turn, { phaseLabel: p.phase_label, callStartedAt: Date.parse(envelope.ts), firstToken: false });
        // `stepId`: a compressed segment finds its text before here (`compressed_from.step_id`).
        turn.steps.push({ type: "compression", stepId: envelope.step_id, started: p, component: envelope.component, startedAt: Date.parse(envelope.ts), ended: null });
      }
      break;
    case "compression_ended": {
      const step = turn?.steps.filter((s) => s.type === "compression").at(-1);
      if (step) step.ended = p;
      break;
    }
    case "tool_ended": {
      const tool = turn?.steps.filter((s) => s.type === "tool").at(-1);
      if (tool) tool.ended = p;
      break;
    }
    case "outbound_request": {
      // What a network tool sends out, shown in the step of the tool running it; out of a
      // turn, what an MCP server's discovery sends, shown in its connection step. S35: a
      // joined resource's read too, by the step it names.
      const step = turn
        ? turn.steps.find((s) => s.type === "resource" && s.stepId === envelope.step_id) ??
          turn.steps.filter((s) => s.type === "tool").at(-1)
        : store.offTurn.filter((s) => `mcp.${s.started.server}` === envelope.component).at(-1);
      if (step && p.origin === "brick") {
        (step.outbound ||= []).push({ ...p, seq: envelope.seq, component: envelope.component });
      }
      break;
    }
    case "mcp_connect_started":
      store.offTurn.push({
        started: p,
        brick: envelope.brick, // story 34: its link keys (AD-1)
        component: envelope.component,
        startedAt: Date.parse(envelope.ts),
        ended: null,
        afterTurn: store.turns.length,
        seq: envelope.seq, // `afterTurn` alone cannot tell a connection just before a clearing
      });
      break;
    case "mcp_connect_ended": {
      // The oldest pending card: connections of one server end in the order they started.
      const step = store.offTurn.find((s) => s.started.server === p.server && !s.ended);
      if (step) step.ended = p;
      break;
    }
    case "hook_decided":
      // A hook decision is a step of its own (AD-13): a blocked tool has no step at all.
      if (turn) {
        turn.steps.push({ type: "hook", payload: p, component: envelope.component, trigger: envelope.trigger, lines: [] });
      }
      break;
    case "guardrail_verdict":
      // Story 5 (CAP-5): one step per guardrail checked, input or output.
      if (turn) turn.steps.push({ type: "guardrail", payload: p, component: envelope.component });
      break;
    case "effect_applied": {
      // Correction A (2026-10-05): a key saved at the diagnostic changes the picker's rows.
      if (p.effect === "api_key_set") {
        scheduleModelList();
        break;
      }
      // Finition V1 (#20): a download stopped by « Arrêter », said on its card, neutral.
      if (!turn && envelope.brick === "rag" && p.effect === "model_download_stopped") {
        const notice = { text: p.lines.join(" "), error: false };
        if (envelope.component === "rag.reranker") store.rerankNotice = notice;
        else store.ragNotice = notice;
        break;
      }
      // J7 review: a guardrail's download stopped, said on the guardrails card.
      if (!turn && GUARDRAIL_COMPONENTS.includes(envelope.component) && p.effect === "model_download_stopped") {
        store.guardrailNotices[envelope.component] = { text: p.lines.join(" "), error: false };
        break;
      }
      if (p.effect === "memory_write") {
        // Story 14: the entry `remember` wrote, shown in its own step.
        const step = turn?.steps.filter((s) => s.type === "tool" && s.started.tool === "remember").at(-1);
        if (step) (step.memoryWrites ||= []).push(p);
        break;
      }
      // The lines H2 appended to the audit log, shown in its own step.
      const step = turn?.steps.filter((s) => s.type === "hook").at(-1);
      if (step) step.lines.push(...(p.lines ?? []));
      break;
    }
    case "approval_requested": {
      // H5: the validation asked, shown in its hook's step; the indicator waits for it.
      const step = turn?.steps.filter((s) => s.type === "hook").at(-1);
      if (step) {
        step.approval = p;
        step.component ||= envelope.component;
      }
      if (turn) {
        Object.assign(turn, {
          phaseLabel: t("main.chat.awaiting_approval"),
          callStartedAt: Date.parse(envelope.ts),
          firstToken: false,
        });
      }
      break;
    }
    case "approval_resolved": {
      const step = turn?.steps.find((s) => s.approval?.approval_id === p.approval_id);
      if (step) step.resolved = p;
      if (turn) turn.phaseLabel = null;
      break;
    }
    case "reasoning_cut": // lot C: the harness closed a reasoning at its budget
      if (turn) {
        turn.steps.push({ type: envelope.kind, payload: p });
        lastCall(turn).cut = p; // story 32: a note between the call's reasoning and its answer
      }
      break;
    case "todo_updated": {
      // P2: the list of this call, kept on its step.
      const step = turn?.steps.findLast((s) => s.type === "tool" && s.started.tool === "write_todos" && !s.ended);
      if (step) step.todos = p.items;
      break;
    }
    case "tool_call_malformed":
    case "prefix_not_reused":
    case "reasoning_dropped": // native providers 3/5 (CAP-5): the provider threw a reasoning away
      if (envelope.kind === "prefix_not_reused") store.cachePrefix = p; // V1.3 story 2: the next call's cache cause
      if (turn) turn.steps.push({ type: envelope.kind, payload: p });
      break;
    case "limit_reached":
      if (turn) {
        turn.limit = p;
        turn.steps.push({ type: envelope.kind, payload: p });
      }
      break;
    case "output_truncated":
      if (turn) turn.truncated = p;
      break;
    case "special_token_neutralized":
      if (turn) turn.notices.push(p.message_text);
      break;
    case "harness_error":
      // A cloud provider's refusal carries what to try (AD-16).
      if (turn) turn.errors.push([p.message_text, ...(p.hints_text ?? [])].join(" "));
      // Story 15: a failed download (or load) of the RAG's model, said on its card.
      else if (envelope.brick === "rag") {
        const text = [p.message_text, p.cause ? t("main.bricks.notice_cause", { cause: p.cause }) : null, p.effect_text].filter(Boolean).join(" ");
        const notice = { text, error: true };
        // Story 16: the reranker's, said under its switch.
        if (envelope.component === "rag.reranker") store.rerankNotice = notice;
        else store.ragNotice = notice;
      }
      // J7 review: a guardrail's failed download, said on the guardrails card.
      else if (GUARDRAIL_COMPONENTS.includes(envelope.component)) {
        const text = [p.message_text, p.cause ? t("main.bricks.notice_cause", { cause: p.cause }) : null, p.effect_text].filter(Boolean).join(" ");
        store.guardrailNotices[envelope.component] = { text, error: true };
      }
      break;
    case "turn_ended":
      if (turn) {
        turn.status = p.status;
        // Story 5: the answer after its output guardrails (masked, or empty if blocked).
        if (p.text != null) turn.text = p.text;
        // FinOps: the turn's cost as the session summed it, when it cost something.
        turn.cost = p.cost_in_usd != null ? p : null;
        // GreenOps: its footprint likewise, when one of its calls had one.
        turn.footprint = p.energy_wh_min != null || p.unmeasured_calls ? p : null;
        // Q14: what it called and read; absent from a log that predates it (« non mesuré »).
        turn.summary = p.summary ?? null;
        announce(turn, p.duration_ms);
        // V1.4 story 4: a compaction cancelled or failed leaves its card valid: buttons back.
        if (turn.kind === "compaction" && store.compactPending) {
          if (p.status !== "completed") store.compactUsed.delete(store.compactPending);
          store.compactPending = null;
        }
      }
      break;
  }
  scheduleRender();
}

// Story 19: the kinds a sub-agent's projection takes; any other event emitted while it runs
// (`session_state` of H5's wait, `architecture_changed`, `bricks_changed`…) is the session's.
const SUB_KINDS = new Set([
  "subagent_started",
  "subagent_ended",
  "context_rendered",
  "context_reconciled",
  "context_overflow",
  "model_call_started",
  "model_first_token",
  "model_delta",
  "model_call_ended",
  "tool_started",
  "tool_ended",
  "outbound_request",
  "outbound_response",
  "hook_decided",
  "effect_applied",
  "approval_requested",
  "approval_resolved",
  "tool_call_malformed",
  "prefix_not_reused",
  "reasoning_cut",
  "reasoning_dropped",
  "limit_reached",
  "output_truncated",
  "special_token_neutralized",
  "harness_error",
]);

// Story 19 (AD-11): the projection of the sub-agent `context_id`, created at its first event
// and hung on the `delegate` step whose `step_id` is its `parent_step`, never by position.
function subProjection(turn, envelope) {
  let sub = turn.subs.get(envelope.context_id);
  if (!sub) {
    sub = {
      id: `${turn.id}:${envelope.context_id}`, // unique rail keys for its lines
      contextId: envelope.context_id,
      model: turn.model, // story 34: « via le réseau » on its calls too
      parentStep: envelope.parent_step,
      started: null,
      ended: null,
      steps: [],
      context: null,
      callEnded: null,
      text: "",
      reasoning: "",
      overflow: null,
      limit: null,
      truncated: null,
      errors: [],
      notices: [],
      firstToken: false,
      status: null,
    };
    turn.subs.set(envelope.context_id, sub);
    const tool = turn.steps.find((s) => s.type === "tool" && s.stepId === envelope.parent_step);
    if (tool) tool.sub = sub;
  }
  return sub;
}

function applySubEnvelope(turn, sub, envelope) {
  const p = envelope.payload;
  const phase = (label) =>
    Object.assign(turn, { phaseLabel: t("main.chat.subagent_phase", { label }), callStartedAt: Date.parse(envelope.ts), firstToken: false });
  const last = (type) => sub.steps.filter((s) => s.type === type).at(-1);
  switch (envelope.kind) {
    case "subagent_started":
      sub.started = p;
      sub.model = p.model ?? turn.model; // L3: absent, the main agent's
      phase(p.phase_label);
      break;
    case "subagent_ended":
      Object.assign(sub, { ended: p, status: p.status });
      break;
    case "context_rendered":
      sub.context = p;
      sub.steps.push({ type: "call", id: envelope.call_id, context: p, startedAt: null, ended: null });
      break;
    case "context_reconciled": {
      const call = sub.steps.find((s) => s.type === "call" && s.id === envelope.call_id);
      if (call) call.context = p;
      if (lastCall(sub) === call) sub.context = p;
      break;
    }
    case "context_overflow":
      sub.overflow = p;
      break;
    case "model_call_started":
      Object.assign(sub, { text: "", reasoning: "", firstToken: false });
      lastCall(sub).startedAt = Date.parse(envelope.ts);
      phase(p.phase_label);
      break;
    case "model_first_token":
      sub.firstToken = true; // the Vue humain keeps its « Sous-agent · … » indicator
      break;
    case "model_delta":
      if (p.channel !== "tool_call") sub[p.channel] += p.text;
      break;
    case "special_token_neutralized":
      sub.notices.push(p.message_text);
      break;
    case "model_call_ended":
      Object.assign(sub, { callEnded: p, text: p.text, reasoning: p.reasoning });
      lastCall(sub).ended = p;
      break;
    case "tool_started":
      phase(p.phase_label);
      sub.steps.push({
        type: "tool",
        stepId: envelope.step_id,
        started: p,
        brick: envelope.brick,
        component: envelope.component,
        trigger: envelope.trigger,
        startedAt: Date.parse(envelope.ts),
        ended: null,
      });
      break;
    case "tool_ended": {
      const tool = last("tool");
      if (tool) tool.ended = p;
      break;
    }
    case "outbound_request": {
      const tool = last("tool");
      if (tool && p.origin === "brick") {
        (tool.outbound ||= []).push({ ...p, seq: envelope.seq, component: envelope.component });
      }
      break;
    }
    case "hook_decided":
      sub.steps.push({ type: "hook", payload: p, component: envelope.component, trigger: envelope.trigger, lines: [] });
      break;
    case "effect_applied": {
      const hook = last("hook");
      if (hook) hook.lines.push(...(p.lines ?? []));
      break;
    }
    case "approval_requested": {
      const hook = last("hook");
      if (hook) {
        hook.approval = p;
        hook.component ||= envelope.component;
      }
      Object.assign(turn, { phaseLabel: t("main.chat.awaiting_approval"), callStartedAt: Date.parse(envelope.ts), firstToken: false });
      break;
    }
    case "approval_resolved": {
      const hook = sub.steps.find((s) => s.approval?.approval_id === p.approval_id);
      if (hook) hook.resolved = p;
      turn.phaseLabel = null;
      break;
    }
    case "reasoning_cut":
      sub.steps.push({ type: envelope.kind, payload: p });
      lastCall(sub).cut = p; // story 32
      break;
    case "tool_call_malformed":
    case "prefix_not_reused":
    case "reasoning_dropped":
      sub.steps.push({ type: envelope.kind, payload: p });
      break;
    case "limit_reached":
      sub.limit = p;
      sub.steps.push({ type: envelope.kind, payload: p });
      break;
    case "output_truncated":
      sub.truncated = p;
      break;
    case "harness_error":
      sub.errors.push([p.message_text, ...(p.hints_text ?? [])].join(" "));
      break;
  }
}

// A turn's steps, each `delegate` step followed by its sub-agent's (story 19).
function allSteps(turn) {
  return turn.steps.flatMap((step) => (step.sub ? [step, ...step.sub.steps] : [step]));
}

// One render per frame at most: `model_delta` arrives every 50 ms.
let renderPending = false;
function scheduleRender() {
  if (renderPending) return;
  renderPending = true;
  requestAnimationFrame(() => {
    renderPending = false;
    render();
  });
}

function lastCall(turn) {
  return turn.steps.filter((s) => s.type === "call").at(-1) || {};
}

function activeTurn() {
  const last = store.turns[store.turns.length - 1];
  return last && last.status === null ? last : null;
}

function announce(turn, durationMs) {
  // Screen readers get the answer once, at the end of the turn, not token by token.
  document.getElementById("chat-live").textContent = turnNote(turn) || [turnSummary(turn, durationMs), turn.text].filter(Boolean).join(" ");
}

// K1: « Answer received in 0.8 s · 1 block (H1) », read before the answer of a completed turn.
// Only what the session measured (the duration) and the hooks that blocked a tool; none when
// the duration is unknown.
function turnSummary(turn, durationMs) {
  if (turn.status !== "completed" || durationMs == null) return null;
  // A sub-agent's hooks sit in its own steps (`step.sub.steps`): counted too.
  const blocked = allSteps(turn).filter((s) => s.type === "hook" && s.payload.decision === "block");
  const parts = [t("common.k1_ui.turn_done", { time: seconds(durationMs) })];
  if (blocked.length) {
    const hooks = [...new Set(blocked.map((s) => String(s.payload.hook).toUpperCase()))];
    parts.push(t("common.k1_ui.blocks", { count: blocked.length, hooks: joinList(hooks) }));
  }
  return `${parts.join(" · ")}.`;
}

// ---------- pane visibility, focus, selection ----------

// Lot 4 (AD-28): panes.js lays them out, hides, focuses, resizes and remembers them
// (`harness_lab.panes`); the page re-renders on each change. At least one stays visible.
const panes = createPanes({
  panes: PANES,
  labels: PANE_LABELS,
  storageKey: "harness_lab.panes",
  layout: document.getElementById("layout"),
  left: "bricks",
  row: ["human", "ctx", "orch"],
  bottom: "schema",
  chips: document.getElementById("pane-chips"),
  // The Vue humain waits for the user's answer to an H5 validation; story 34: a hidden pane
  // holds an element linked to the selection (FR-4), said in words on its chip.
  chipState: (paneId) => {
    const awaiting = paneId === "human" && store.sessionState?.state === "awaiting_human";
    return {
      awaiting,
      linked: paneLinked(paneId),
      ...(awaiting ? { title: t("main.panes.awaiting") } : {}),
    };
  },
  onChange: () => {
    backToTour();
    render();
  },
});

// V7: on a narrow screen the five panes side by side are unreadable. The tour, followed in the
// Vue humain alone, then shows alone the pane a step opens; leaving it (⛶, Échap) goes back.
let tourPane = null;

function tourAlone(paneId) {
  if (!window.matchMedia("(max-width: 1024px)").matches) return;
  tourPane = paneId === "human" ? null : paneId;
  panes.focused = paneId;
}

function backToTour() {
  if (tourPane === null || panes.focused === tourPane) return;
  if (panes.focused === null) panes.focused = "human";
  tourPane = null;
}

function showPane(paneId) {
  panes.show(paneId);
}

// Lot C (C3): the stage of the projection mode (stage.js), two panes side by side, the others
// in a strip. A pane holding an element linked to the selection says so there, as on its chip.
const paneLinked = (paneId) => Boolean(document.querySelector(`.pane[data-pane="${paneId}"] .is-selection-linked`));

// The active scenario's module: its key (its place in the program, the same in every language)
// and its pane on stage; null with no scenario, or a transverse one.
function activeModule() {
  const active = store.scenarios?.active;
  const modules = store.scenarios?.program?.modules ?? [];
  const index = active ? modules.findIndex((m) => m.scenarios.some((s) => s.id === active)) : -1;
  return index < 0 ? null : { key: `m${index + 1}`, stage_pane: modules[index].stage_pane };
}

const stage = createStage({
  layout: document.getElementById("layout"),
  strip: document.getElementById("stage-strip"),
  fourButton: document.getElementById("four-panes"),
  labels: PANE_LABELS,
  subtitles: section("main.pane_subtitles"),
  module: activeModule,
  linked: paneLinked,
  onChange: () => render(),
  // A pane on stage is shown: its « — » state cleared and saved, its chip and its box in
  // « Volets ▾ » redrawn (C3).
  unhide: (ids) => {
    let changed = false;
    for (const id of ids) changed = store.hiddenPanes.delete(id) || changed;
    if (!changed) return;
    savePaneLayout();
    panes.render();
    renderMenu();
  },
});

// A pane the page shows by itself (a step opened, the comparison): shown if hidden and, in
// projection, put on stage.
function revealPane(paneId) {
  if (store.hiddenPanes.has(paneId)) showPane(paneId);
  stage.bring(paneId, { quiet: true });
}

function togglePane(paneId) {
  panes.toggle(paneId);
}

function savePaneLayout() {
  panes.save();
}

function cssEscape(value) {
  return window.CSS && CSS.escape ? CSS.escape(value) : value.replace(/[^a-zA-Z0-9_-]/g, "\\$&");
}

// ---------- story 34: the linked view (FR-4) ----------
// Every linkable element carries its link keys in `data-links`, each a field received (AD-1):
// a brick id, a component id (`node.id`, `segment.component`, the envelope's `component`) or
// `call:{call_id}`. Two elements are linked when they share a key. Hovering or focusing one
// lights, in every pane, those that share a key (`.is-linked`, the rest dimmed); a click
// selects it, and the same elements keep an ink outline (`.is-selection-linked`).

// Writes the keys, space-separated, without duplicates nor empty ones; none: not linkable.
function setLinks(node, keys) {
  const value = [...new Set((keys || []).filter(Boolean))].join(" ");
  if (!value) node.removeAttribute("data-links");
  else if (node.dataset.links !== value) node.dataset.links = value;
  return node;
}

const readLinks = (node) => (node?.dataset.links ? node.dataset.links.split(" ") : []);

// A schema component is linked by its own id (brick cards and segments carry it too).
const linkKeysOfComponent = (id) => [id];

// Toggles the selection: a second click on the same source clears it.
function select(id, keys = linkKeysOfComponent(id)) {
  if (store.selection === id) clearSelection();
  else setSelection(id, keys);
}

// Sets the selection without toggling (RAG excerpts, reranking, compression items).
function setSelection(id, keys = linkKeysOfComponent(id)) {
  store.selection = id;
  store.selectionKeys = [...keys];
  if (!id.startsWith("step:")) store.orch.selected = null; // no old step stays highlighted
  render();
}

// Without rendering: the envelope's own render follows.
function dropSelection() {
  Object.assign(store, { selection: null, selectionKeys: null });
  store.orch.selected = null;
}

function clearSelection() {
  store.selection = null;
  store.selectionKeys = null;
  store.orch.selected = null;
  render();
}

// The hover (pointer or keyboard focus): the closest `[data-links]`, else nothing lit.
const linkSource = (target) => (target instanceof Element ? target.closest("[data-links]") : null);

function setLinkHover(source) {
  const keys = source ? readLinks(source) : [];
  const next = keys.length ? keys : null;
  if ((next || []).join(" ") === (store.linkHover || []).join(" ")) return;
  store.linkHover = next;
  applyLinks();
}

// A focus given back by a render (the node was rebuilt) is no user's gesture: its `focusin`
// must not take the hover from the pointer.
let quietFocusing = false;
function quietFocus(node) {
  if (!node) return;
  quietFocusing = true;
  try {
    node.focus();
  } finally {
    quietFocusing = false;
  }
}

// Lights what shares a key with the hover and outlines what shares one with the selection,
// in every pane (hidden ones included); runs after each render, which rebuilds some nodes.
function applyLinks() {
  // The hovered or focused node went away (a render, a reset) without the pointer moving:
  // nothing is under it any more, the page must not stay dimmed.
  if (store.linkHover && !document.querySelector("[data-links]:hover, [data-links]:focus-within")) {
    store.linkHover = null;
  }
  const chosen = new Set(store.selectionKeys || []);
  // Hovering the source of the selection (the pointer stays where it clicked): no dimming,
  // the ink outline of the selection reads alone.
  const onSelection =
    store.linkHover !== null && store.selectionKeys !== null && store.linkHover.join(" ") === store.selectionKeys.join(" ");
  const hover = new Set(onSelection ? [] : store.linkHover || []);
  document.body.classList.toggle("linking", hover.size > 0);
  for (const node of document.querySelectorAll("[data-links]")) {
    const keys = readLinks(node);
    node.classList.toggle("is-linked", hover.size > 0 && keys.some((k) => hover.has(k)));
    node.classList.toggle("is-selection-linked", chosen.size > 0 && keys.some((k) => chosen.has(k)));
  }
  // A focusable source that is no button says whether it is the selection.
  for (const node of document.querySelectorAll("[data-select-id]")) {
    node.setAttribute("aria-pressed", String(store.selection === node.dataset.selectId));
  }
  renderChips(); // a hidden pane holding a linked element says so on its chip
  stage.renderStrip(); // and a pane off stage, on its button (C3)
}

function bindLinkedView() {
  document.addEventListener("pointerover", (event) => setLinkHover(linkSource(event.target)));
  document.addEventListener("pointerout", (event) => {
    if (!event.relatedTarget) setLinkHover(null); // the pointer left the page
  });
  // A tap is no hover: it ends with the finger lifted.
  document.addEventListener("pointerup", (event) => {
    if (event.pointerType !== "mouse") setLinkHover(null);
  });
  document.addEventListener("focusin", (event) => {
    if (!quietFocusing) setLinkHover(linkSource(event.target));
  });
  document.addEventListener("focusout", (event) => {
    if (!quietFocusing && !linkSource(event.relatedTarget)) setLinkHover(null);
  });
}

// A segment (context, gauge): a button for assistive technologies, named short; selected on
// the mouse's press (these nodes are rebuilt while a turn streams: a click, press and release
// on two different nodes, would never fire), by a tap, or by Enter or Space.
function selectOnActivate(node, id, name) {
  node.tabIndex = 0;
  node.setAttribute("role", "button");
  node.setAttribute("aria-label", name);
  node.dataset.selectId = id;
  node.setAttribute("aria-pressed", String(store.selection === id));
  // Its own controls (a fold), the node itself excepted when it is a button (story 32: a
  // section's margin), whose keys are those of the row that holds it.
  const own = (event) => {
    const control = event.target.closest("summary, button, a");
    return Boolean(control) && control !== node;
  };
  const keys = () => readLinks(node.closest("[data-links]"));
  node.addEventListener("pointerdown", (event) => {
    if (event.pointerType !== "mouse" || event.button !== 0 || own(event)) return;
    select(id, keys());
  });
  node.addEventListener("click", (event) => {
    if (event.pointerType === "mouse" || own(event)) return;
    select(id, keys());
  });
  node.addEventListener("keydown", (event) => {
    // A native button clicks on Enter and Space by itself: the `click` above selects it.
    if (node.tagName === "BUTTON" || event.target !== node || (event.key !== "Enter" && event.key !== " ")) return;
    event.preventDefault(); // Space would scroll the pane
    select(id, keys());
  });
}

// Story 34: Escape clears a selection still shown somewhere (an element, or a chip saying
// « lié »); an invisible one is dropped silently and Escape does its next job.
function selectionShown() {
  return [...document.querySelectorAll(".is-selection-linked")].some(
    (node) => node.getClientRects().length > 0 || node.closest(".pane.is-hidden")
  );
}

// ---------- rendering ----------

function render() {
  renderLanguagePicker();
  renderBricks();
  updateBrickStatuses();
  renderChips();
  renderMenu();
  renderPaneVisibility();
  renderGauge();
  renderCacheGauge();
  renderWindowPicker();
  renderModelIndicator();
  refreshTargetPickers(); // L4
  renderChat();
  renderComposer();
  renderContext();
  renderSteps();
  renderInstallSlots(); // S13
  renderJournal();
  renderSchema();
  renderOutboundSummary();
  renderTrifectaBand(); // E1
  updateBrickLinks();
  applyLinks();
  renderGuide(); // H1: after the chat and the cards, whose nodes it points at
  syncQuizChip(findScenario(store.scenarios?.active)); // H3: « Quiz du module », in the composer's row
  renderTrainerMode(); // H4
  refreshHarnessMap(); // U13
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function emptyNote(text) {
  return el("p", "empty-note", text);
}

const noTurnText = () => t("main.chat.no_turn");
const clearedText = () => t("main.chat.cleared");

// The turns still shown after the last `conversation_cleared`, and whether one happened.
const shownTurns = () => store.turns.slice(store.chatFrom);
const cleared = () => store.clearedSeq !== null && store.clearedSeq > (store.resetSeq ?? -1);

// ---------- E1: the « Trio létal » band, and a scenario launched from another page ----------

// The band of a scenario with `show_trifecta`, above the composer: the card of trifecta.js, on
// the state `bricks_changed` carries (recomputed by the server at each change, never here).
let trifectaShown = null;
let trifectaOpen = false; // Review E1 (rule C1): folded at launch, the learner's choice kept
function renderTrifectaBand() {
  const band = document.getElementById("trifecta-band");
  const summary = document.getElementById("trifecta-toggle");
  if (!band || !summary) return;
  if (!summary.dataset.wired) {
    summary.dataset.wired = "1";
    summary.addEventListener("click", () => {
      trifectaOpen = !trifectaOpen;
      renderTrifectaBand();
    });
  }
  const scenario = findScenario(store.scenarios?.active);
  const state = scenario?.show_trifecta ? store.bricks?.trifecta ?? null : null;
  // Review E1, pass 2 (rule C1): even folded on its own row, the band left the conversation
  // 107 px at 1280 x 720. Its one line (how many sides are lit, each side's dot beside it) now
  // ends the « À faire » row, which then carries the row's look; it opens the card above it,
  // bounded in height and scrolled (focusable, for the keyboard).
  summary.hidden = !state;
  summary.parentElement?.classList.toggle("has-trifecta", Boolean(state));
  summary.setAttribute("aria-expanded", String(Boolean(state) && trifectaOpen));
  band.hidden = !state || !trifectaOpen;
  if (state === trifectaShown) return;
  trifectaShown = state;
  if (!state) {
    band.replaceChildren();
    summary.replaceChildren();
    return;
  }
  summary.className = `trifecta-summary ${state.complete ? "is-exposed" : "is-cut"}`;
  const title = document.createElement("strong");
  title.textContent = state.title_text;
  const dots = document.createElement("span");
  dots.className = "trifecta-summary-dots";
  dots.setAttribute("aria-hidden", "true");
  for (const side of state.sides) {
    const dot = document.createElement("span");
    dot.className = `trifecta-dot ${side.on ? "is-lit" : "is-removed"}`;
    dots.append(dot);
  }
  summary.replaceChildren(title, " ", state.summary_text, " ", dots);
  const view = trifectaView(state, { onGo: goToBrick, id: "trifecta-card" });
  view.tabIndex = 0;
  band.replaceChildren(view);
}

// The page Sécurité's « Ouvrir dans Harnais »: `/?scenario=<id>` launches it once, then the
// address drops the parameter (a reload does not launch it again). An unknown id does nothing.
function launchFromQuery() {
  const params = new URLSearchParams(location.search);
  const id = params.get("scenario");
  if (!id) return;
  params.delete("scenario");
  const rest = params.toString();
  history.replaceState(null, "", `${location.pathname}${rest ? `?${rest}` : ""}${location.hash}`);
  if (!findScenario(id)) return;
  scenarioIntention("/api/intentions/scenario", { scenario_id: id }, t("main.scenario.no_answer"));
}

// The page Évaluation's « Changer »: `/?open=model` opens the model menu, `/?open=<brick>` the
// brick's drawer, once: the address drops the parameter.
function openFromQuery() {
  const params = new URLSearchParams(location.search);
  const target = params.get("open");
  if (!target) return;
  params.delete("open");
  const rest = params.toString();
  history.replaceState(null, "", `${location.pathname}${rest ? `?${rest}` : ""}${location.hash}`);
  if (target === "model") document.getElementById("model-picker").click();
  else goToBrick(target);
}

const brickRow = (brickId) => document.querySelector(`#bricks article.brick-card[data-brick="${cssEscape(brickId)}"]`);

// « Aller au réglage »: the brick's drawer on its first option. A brick off (or without options)
// has its switch to set first: its row, the switch focused.
function goToBrick(brickId) {
  const row = brickRow(brickId);
  if (!row) return;
  revealBricksPane();
  row.scrollIntoView({ block: "nearest" });
  const brick = store.bricks.bricks.find((b) => b.id === brickId);
  if (!brick || brickIsOff(brick)) {
    row.querySelector(".brick-toggle").focus();
    return;
  }
  openBrickDetail(brickId);
  // The browser scrolls the focused option into view; without options, the drawer's own focus.
  document.querySelector("#detail-drawer .brick-options .brick-toggle, #detail-drawer .brick-suboption .brick-toggle")?.focus();
}

// U13: the harness map's « Ouvrir cette brique dans le harnais »: its row in view, its drawer open.
function openBrickFromMap(brickId) {
  revealBricksPane();
  brickRow(brickId)?.scrollIntoView({ block: "nearest" });
  openBrickDetail(brickId);
}

// ---------- bricks panel: a row per brick, its detail in the drawer (S17) ----------

let renderedBricks = null;
let renderedMemory = null;
let renderedDrafts = ""; // T3: the bricks whose row says « Brouillon non enregistré »
let renderedSessionKey = null; // story 15: the download's state and progress, on the RAG card

function renderBricks() {
  // Rebuilt only when the session sends new cards, so an unfolded explanation stays open.
  const drafts = draftsKey();
  if (
    renderedBricks === store.bricks &&
    renderedDrafts === drafts &&
    renderedMemory === store.memory &&
    renderedSessionKey === sessionKey()
  ) {
    return;
  }
  renderedSessionKey = sessionKey();
  renderedDrafts = drafts;
  renderedBricks = store.bricks;
  document.getElementById("harness-map-open").disabled = !store.bricks;
  renderedMemory = store.memory;
  const pane = document.getElementById("bricks");
  // The rebuild would drop keyboard focus: note it, restore it on the new element.
  const focusKey = pane.contains(document.activeElement) ? document.activeElement.dataset.focusKey : null;
  pane.innerHTML = "";
  if (!store.bricks) {
    pane.appendChild(emptyNote(t("main.bricks.waiting_harness")));
    return;
  }
  // Story 33: the four disciplines first, then the cards in their two groups.
  pane.appendChild(
    disciplineLegend("discipline-legend brick-legend", [...disciplines(), ["network", DISCIPLINE_NAMES.network]])
  );
  // Story 34: how to read the panes together.
  pane.appendChild(el("p", "brick-link-hint", t("main.bricks.link_hint")));
  let group = null;
  for (const brick of store.bricks.bricks) {
    // Story 33: the group comes with the card (AD-1); the list's order is the display order.
    const brickGroup = brick.group === "reads" ? "reads" : "acts";
    if (brickGroup !== group) {
      group = brickGroup;
      pane.appendChild(el("h3", "brick-group-title", BRICK_GROUPS[group]));
    }
    pane.appendChild(brickLine(brick));
  }
  // More than two reasons (a model without tools): one line each, for every row to stay in view.
  pane.classList.toggle("has-many-reasons", pane.querySelectorAll(".brick-card .brick-reason").length > 2);
  if (focusKey) quietFocus(pane.querySelector(`[data-focus-key="${cssEscape(focusKey)}"]`));
  markOpenRow(detailItemId());
  // The drawer follows the same data; a focus it gives back is no gesture (linked view).
  quietFocusing = true;
  try {
    refreshDetail();
  } finally {
    quietFocusing = false;
  }
}

// Story 13: a model that always reasons keeps the reasoning brick on, whatever `wanted`.
// Story 22: off or unavailable, the brick's sub-options apply nothing, and say so.
const brickIsOff = (brick) => !(brick.always_text || (brick.wanted && brick.available));
// The enabled options that leave the workstation, none when the brick is off.
const outboundOptions = (brick) => (brickIsOff(brick) ? [] : (brick.options || []).filter((o) => o.enabled && o.network));

// T2: a brick's switch, in its row and in the drawer's header: the state the session sent, the
// same blocking, the same intention. `focusKey` tells the two apart.
function brickSwitch(brick, focusKey) {
  const always = Boolean(brick.always_text);
  const toggle = el("input", "brick-toggle");
  toggle.type = "checkbox";
  toggle.setAttribute("role", "switch");
  toggle.setAttribute("aria-label", brick.label_text);
  toggle.checked = always || brick.wanted;
  // A wanted brick can always be turned off, except one the model keeps on. D1: the reason is
  // written in the row, which describes the switch.
  markBlocked(toggle, always || (!brick.available && !brick.wanted));
  toggle.dataset.focusKey = focusKey;
  toggle.addEventListener("change", () => setBrick(brick.id, toggle.checked));
  return toggle;
}

// T2: the drawer's header control: the switch and its state in a word, all of it clickable. Its
// reasons are the row's, by the row's own ids (`renderBricks` draws the rows first).
function brickHeaderSwitch(brick) {
  const label = el("label", "brick-switch");
  const toggle = brickSwitch(brick, `drawer-toggle:${brick.id}`);
  const reasons = brickRow(brick.id)?.querySelector(".brick-toggle").getAttribute("aria-describedby");
  if (reasons) toggle.setAttribute("aria-describedby", reasons);
  const state = !brickIsOff(brick) ? "state_active" : brick.available ? "state_inactive" : "unavailable";
  const word = el("span", "brick-switch-state", t(`main.bricks.status.${state}`));
  word.setAttribute("aria-hidden", "true"); // the switch says it
  label.append(toggle, word);
  return label;
}

// S17: a brick's row: its switch, its name (a click opens the drawer) and what must be read
// without opening anything: the padlock, what leaves the workstation, what is missing, what waits.
function brickLine(brick) {
  const card = el("article", "brick-card");
  card.dataset.discipline = brick.category;
  card.dataset.brick = brick.id;
  // Story 34: its keys (`updateBrickLinks`); a click out of its controls selects it.
  setLinks(card, brickLinkKeys(brick));
  card.addEventListener("click", (event) => {
    if (event.target.closest(BRICK_CONTROLS)) return;
    select(`brick:${brick.id}`, readLinks(card));
  });
  // From the keyboard: the row itself takes the focus, Enter or Space selects it.
  card.tabIndex = 0;
  card.dataset.focusKey = `brickcard:${brick.id}`;
  card.setAttribute("aria-label", t("main.bricks.card_name", { brick: brick.label_text }));
  card.addEventListener("keydown", (event) => {
    if (event.target !== card || (event.key !== "Enter" && event.key !== " ")) return;
    event.preventDefault();
    select(`brick:${brick.id}`, readLinks(card));
  });
  bindSummary(card, brick.summary_text ?? "");
  card.classList.toggle("is-active", !brickIsOff(brick));
  card.classList.toggle("is-unavailable", !brick.available);

  const toggle = brickSwitch(brick, `toggle:${brick.id}`);
  const name = el("button", "brick-name", brick.label_text);
  name.type = "button";
  name.id = `brick-name-${brick.id}`;
  name.dataset.focusKey = `brickname:${brick.id}`;
  name.setAttribute("aria-haspopup", "dialog");
  name.addEventListener("click", () => openBrickDetail(brick.id, name));
  const line = el("div", "brick-line");
  line.appendChild(name);
  card.append(toggle, line);

  // Beside the name, what changes what the learner may do; under it, in small, a state.
  const marks = el("span", "brick-marks");
  const own = ownTarget(brick); // L4: the sub-agent on another model than the main agent's
  // J9: `index_notes` are a cloud embedding's only, the first one always there: each question leaves.
  const sends = own?.hosting === "network" || (brick.id === "rag" && brick.index_notes?.length > 0);
  if (outboundOptions(brick).length || (sends && !brickIsOff(brick))) {
    marks.appendChild(el("span", "hosting-tag-network brick-network", t("main.bricks.row.outbound")));
  }
  const toInstall = !brick.available && Boolean(brick.install || brick.download);
  if (toInstall) marks.appendChild(el("span", "brick-to-install", t("main.bricks.row.to_install")));
  const notes = el("span", "brick-notes");
  if (own) notes.appendChild(el("span", "brick-submodel", own.label_text));
  if (brick.always_text) {
    // Story 33: the switch the model locks, said by the padlock and in words.
    notes.appendChild(pictoEl("span", "brick-lock", "lock", t("main.bricks.status.imposed")));
  }
  // AD-9 (E089): a public MCP server whose live tools drift from its snapshot; the drawer says which.
  if (brick.id === "mcp" && (brick.options || []).some((o) => o.drift_text)) {
    notes.appendChild(pictoEl("span", "brick-to-check", "warn", t("main.bricks.row.to_check")));
  }
  if (brick.pending) notes.appendChild(el("span", "brick-pending", t("main.bricks.row.pending")));
  if (hasDraft(brick.id)) notes.appendChild(el("span", "brick-draft", t("main.bricks.row.draft"))); // T3
  for (const [part, box] of [["marks", marks], ["notes", notes]]) {
    if (!box.childElementCount) continue;
    box.id = `brick-${part}-${brick.id}`;
    line.appendChild(box);
    for (const control of [toggle, name]) describedBy(control, box.id, true);
  }
  // Any other cause (the model, most often): the reason itself, its first lines in the row,
  // whole in the drawer. « À installer » is that cause in short. Whole for a screen reader.
  if (!brick.available && brick.reason_text) {
    const why = el("p", toInstall ? "sr-only" : "brick-reason", brick.reason_text);
    why.id = `brick-why-${brick.id}`;
    describedBy(toggle, why.id, true);
    line.appendChild(why);
  }
  // S13: a download or an installation, under way or failed, is read with the drawer closed.
  const activity = brickActivity(brick);
  if (activity) {
    const said = el("p", `brick-activity${activity.error ? " is-error" : ""}`, activity.text);
    said.id = `brick-activity-${brick.id}`;
    said.setAttribute("role", activity.error ? "note" : "status");
    describedBy(toggle, said.id, true);
    describedBy(name, said.id, true);
    line.appendChild(said);
  }
  return card;
}

// S13: what this brick is downloading or installing, else how its last attempt ended.
function brickActivity(brick) {
  const state = store.sessionState?.state;
  const offers = [brick.install, brick.variants?.install].filter(Boolean);
  const guardrails = brick.guardrails || [];
  const target = state === "download" ? store.sessionState.download_target : null;
  const running =
    (brick.id === "subagent" && state === "model_load" && Boolean(store.modelLoad?.subagent)) ||
    offers.some((offer) => installing(offer, store.sessionState)) ||
    (target && [brick.download?.target, brick.rerank?.download?.target].includes(target)) ||
    (brick.id === "rag" && (state === "index_build" || ["rag_embedding", "rag_reranker"].includes(target))) ||
    (target && guardrails.some((g) => [g.download?.target, g.download_target].includes(target))) ||
    (state === "download" && guardrails.some((g) => g.status === "loading"));
  if (running) return { text: store.sessionState.reason_text || t("common.in_progress"), error: false };
  let failed = offers.find((offer) => offer.notice_text)?.notice_text;
  if (!failed && brick.id === "rag") {
    const notice = [!brick.available && store.ragNotice, !brick.rerank?.available && store.rerankNotice].find((n) => n && n.error);
    failed = notice?.text;
  }
  if (!failed && brick.id === "guardrails") {
    const notice = guardrails.map((g) => (g.download ? guardrailNotice(g) : null)).find((n) => n?.error);
    failed =
      notice?.text ??
      guardrails.find((g) => g.status === "error")?.install_text ??
      guardrails.find((g) => g.other_model?.error_text)?.other_model.error_text;
  }
  return failed ? { text: failed, error: true } : null;
}

// ---------- L4: the sub-agent's own model ----------

// The chosen row when the sub-agent has its own model, else `null` (« même modèle »).
const ownTarget = (brick) =>
  (brick.target_id !== "active" && brick.target_choices?.find((row) => row.target_id === brick.target_id)) || null;

function subagentPicker(brick) {
  return renderTargetPicker("subagent-model", {
    label: t("main.subagent.model.label"),
    choices: brick.target_choices,
    targetId: brick.target_id,
    blocked: () => {
      const state = store.sessionState?.state;
      if (state === "model_load") return t("main.model.menu.loading");
      return state === "idle" ? null : t("common.unavailable_outside_turn");
    },
    notChosen: (model, reason) => t("main.subagent.model.not_chosen", { model, reason }),
    onPick: (row) => chooseSubagentModel(row),
    onOpen: loadModelList, // the warnings of the cloud models
  });
}

// Under the choice: that a delegation would fail (the session's reason is just above), then
// what the last choice answered.
function subagentNotes(brick) {
  const notes = [];
  if (brick.target_id !== "active" && brick.note_text) {
    notes.push(el("p", "brick-reason subagent-blocked", t("main.subagent.model.blocked")));
  }
  const said = el("p", "brick-note", store.subNotice === brick.note_text ? "" : store.subNotice ?? "");
  said.id = "subagent-model-notice";
  said.setAttribute("role", "status");
  notes.push(said);
  return notes;
}

function sayOfSubagent(text) {
  store.subNotice = text;
  const node = document.getElementById("subagent-model-notice");
  if (node) setText(node, text ?? "");
}

let choosingSubagent = false; // a second click while the first one is asked makes no request

// `confirmed: false` first: the session says whether this model's warning is still to confirm.
async function chooseSubagentModel(row, confirmed = false) {
  if (choosingSubagent) return;
  choosingSubagent = true;
  sayOfSubagent(null);
  try {
    const response = await postIntention("/api/intentions/subagent_model", { target_id: row.target_id, confirmed });
    const answer = await response.json().catch(() => ({}));
    if (response.ok) {
      // A load says its own end (`model_load_ended`), maybe before this answer.
      if (!answer.switching) {
        store.subStatus = null; // how the previous choice ended
        sayOfSubagent(answer.message_text ?? null);
        render();
      }
    } else if (answer.reason === "unconfirmed" && !confirmed) {
      const listed = () => store.modelList?.cloud?.models?.some((m) => `cloud:${m.id}` === row.target_id);
      if (!listed()) await loadModelList();
      confirmCloudTarget({
        target: row,
        models: store.modelList?.cloud?.models,
        sentText: (provider) => t("main.subagent.model.sent_text", { provider }),
        opener: "subagent-model",
        openWarning: openCloudWarning,
        refused: sayOfSubagent,
        confirm: () => chooseSubagentModel(row, true),
      });
    } else sayOfSubagent(answer.detail || t("main.subagent.model.refused"));
  } catch (error) {
    sayOfSubagent(t("main.request_failed", { error: error.message }));
  } finally {
    choosingSubagent = false;
  }
}

const brickItems = () =>
  (store.bricks?.bricks ?? []).map((brick) => ({
    id: brick.id,
    title: brick.label_text,
    summary: brick.summary_text,
    tone: brick.category, // T2
    control: () => brickHeaderSwitch(brick),
    editor: () => editorOf(brick), // T3
    content: () => brickDetail(brick),
  }));

function openBrickDetail(brickId, opener = document.getElementById(`brick-name-${brickId}`)) {
  openDetail(brickItems, brickItems().findIndex((item) => item.id === brickId), opener);
}

// The schema's file node (story 14): the memory's drawer, on its first entry.
function openMemoryFile(event) {
  if (!store.bricks?.bricks.some((b) => b.id === "global_memory")) return;
  openBrickDetail("global_memory", event.currentTarget);
  focusEditor();
}

function markOpenRow(brickId) {
  for (const row of document.querySelectorAll("#bricks article.brick-card")) {
    row.querySelector(".brick-name").setAttribute("aria-expanded", String(row.dataset.brick === brickId));
  }
}

// S17: all the rest of a brick, in the drawer: its state, options, guardrails, permissions,
// variants, downloads, explanation and links.
function brickDetail(brick) {
  const card = el("div", "brick-detail");
  card.dataset.discipline = brick.category;
  card.dataset.brick = brick.id;
  const offWhy = brickIsOff(brick) ? `brick-off-why-${brick.id}` : null; // T1
  const networkOptions = outboundOptions(brick);
  // Story 33: what the brick weighs or does now, refreshed in place (`updateBrickStatuses`).
  // CAP-4: off and available says nothing (the switch already shows it); no status text.
  const statusText = brickStatus(brick);
  if (statusText) {
    const status = el("p", "brick-status", statusText);
    status.dataset.brick = brick.id;
    card.append(status);
  }

  if (!brick.available && brick.reason_text) {
    const why = el("p", "brick-reason", brick.reason_text);
    if (offWhy) why.id = offWhy; // T1: what the inert options are described by
    card.appendChild(why);
  }
  card.append(...installOffer(brick.install)); // S13
  if (brick.id === "rag") card.append(...downloadParts(brick), ...rerankParts(brick, offWhy));
  if (brick.id === "guardrails") card.append(...guardrailsParts(brick));
  if (brick.id === "hooks") card.append(...permissionParts(brick, { t, post: postIntention, render }));
  if (brick.always_text) card.appendChild(el("p", "brick-reason brick-always", brick.always_text));
  if (brick.target_choices) card.appendChild(subagentPicker(brick)); // L4
  if (brick.note_text) card.appendChild(el("p", "brick-note", brick.note_text));
  if (brick.target_choices) card.append(...subagentNotes(brick));
  // J9: a cloud embedding: what leaves, the documents not indexed, the last failure.
  for (const text of brick.index_notes ?? []) card.appendChild(el("p", "brick-note brick-index-note", text));
  // AD-9 (E089): a public MCP server whose live tools drift from its snapshot, outside the
  // options so that it is seen.
  for (const option of brick.id === "mcp" ? brick.options || [] : []) {
    if (!option.drift_text) continue;
    const warning = el("p", "brick-drift", option.drift_text);
    warning.setAttribute("role", "note");
    warning.dataset.server = option.id;
    card.appendChild(warning);
  }
  // CAP-4 (panneau allégé): the full `outbound_text` ends the explanation; here, one line
  // only, named options, and only when enabled ones actually leave the workstation.
  if (networkOptions.length) {
    const names = networkOptions.map((o) => o.label_text).join(", ");
    card.appendChild(pictoEl("p", "brick-outbound", "globe", t("main.bricks.outbound_summary", { names })));
  }
  if (brick.pending) card.appendChild(el("p", "brick-pending", t("main.bricks.pending")));

  const options = brick.options?.length ? brickOptions(brick, offWhy) : null;
  if (brick.workshop_link) {
    // Lot A (A4): a card's link to its workshop, declared in the brick's content file.
    const link = el("a", "brick-workshop-link", brick.workshop_link.label_text);
    link.href = brick.workshop_link.href;
    link.dataset.focusKey = `workshop:${brick.id}`;
    card.appendChild(link);
  }
  if (brick.id === "mcp") {
    // CAP-4 (panneau allégé): the Atelier MCP link joins the servers summary row instead
    // of a line of its own; a sibling of `<details>`, never inside its `<summary>`, so a
    // click on it never toggles the list (`BRICK_CONTROLS` still treats it as a control).
    const row = el("div", "brick-options-row");
    const workshop = el("a", "brick-workshop-link", t("main.bricks.mcp_workshop"));
    workshop.href = "/mcp";
    workshop.title = t("common.links.mcp_title");
    if (options) row.appendChild(options);
    row.appendChild(workshop);
    card.appendChild(row);
  } else if (options) {
    card.appendChild(options);
  }
  if (brick.limits_text) card.appendChild(el("p", "brick-limits", brick.limits_text));
  if (brick.variants) card.appendChild(variantParts(brick.variants)); // J14

  // T4: after the settings.
  if (brick.explanation_text?.length || brick.outbound_text) {
    // S17: written in full, the drawer has the room; the outbound text (story 23) ends it.
    const explain = el("div", "brick-explain");
    explain.id = `explain-${brick.id}`;
    explain.append(...structuredText(brick.explanation_text ?? [], brick.id)); // T4
    if (brick.outbound_text) {
      // Never folded, so before the folded sections.
      explain.insertBefore(el("p", "brick-outbound", brick.outbound_text), explain.querySelector("details"));
    }
    card.appendChild(explain);
  }
  return card;
}

const BRICK_GROUPS = section("main.bricks.groups");
// What a click on a row leaves to its controls (switch, name).
const BRICK_CONTROLS = "input, button, a, select, textarea, label, summary, details, [popover]";

// Story 34: a card's link keys: its id and the ids of its nodes (`{id}.*`) in the schema.
function brickLinkKeys(brick) {
  const nodes = (store.architecture.nodes || []).filter((n) => n.id.startsWith(`${brick.id}.`));
  return [brick.id, ...nodes.map((n) => n.id)];
}

// The schema changes without the cards being rebuilt: their keys follow it in place.
function updateBrickLinks() {
  for (const brick of store.bricks?.bricks || []) {
    const card = brickRow(brick.id);
    if (card) setLinks(card, brickLinkKeys(brick));
  }
}

// Story 33: the drawer's status line, from received values only (AD-1): the gauge's `by_brick`,
// `reserve` and `uncompressed_used`, the memory's entries, the schema's network nodes.
// Counting a received list and the gap between two received values stay formatting.
function brickStatus(brick) {
  const always = Boolean(brick.always_text);
  if (always) return t("main.bricks.status.imposed");
  if (!brick.available) return t("main.bricks.status.unavailable"); // wanted or not: it cannot be switched on
  if (!brick.wanted) return ""; // CAP-4: the switch already says it is off, no "Éteinte" label
  const p = store.gauge?.payload;
  if (!p) return t("main.bricks.status.waiting_model");
  if (brick.id === "reasoning") return t("main.bricks.status.reserve", { tokens: t("common.count.token", { count: p.reserve }) });
  const row = (p.by_brick || []).find((b) => b.brick === brick.id);
  // Only « n tokens dans le contexte » says « ≈ » (EXPERIENCE.md > brick-card); the others count.
  const count = t("common.count.token", { count: row?.tokens ?? 0 });
  if (brick.id === "global_memory") return `${t("common.count.entry", { count: store.memory?.entries?.length ?? 0 })} · ${count}`;
  if (brick.id === "tools" || brick.id === "mcp") {
    const on = (brick.options || []).filter((o) => o.enabled);
    const declared = t("main.bricks.status.declared", { count: on.length });
    if (!on.some((o) => o.network)) return `${declared} · ${count}`;
    const contacted = (store.architecture.nodes || []).filter(
      (n) =>
        n.id.startsWith(`${brick.id}.`) && n.hosting === "network" && n.contact && n.contact !== "not_contacted"
    ).length;
    return `${declared} · ${t("main.bricks.status.contacted", { count: contacted })}`;
  }
  if (brick.id === "compression") {
    const gain = p.uncompressed_used == null ? 0 : p.uncompressed_used - p.used;
    return gain > 0 ? t("main.bricks.status.gain", { tokens: t("common.count.token", { count: gain }) }) : t("main.bricks.status.no_gain");
  }
  return t("main.bricks.status.in_context", { tokens: `${approx(Boolean(row?.estimated))}${count}` });
}

// Story 33: the status line follows the gauge, the memory and the schema without rebuilding
// the drawer, so the keyboard focus stays put.
function updateBrickStatuses() {
  const line = document.querySelector("#detail-drawer p.brick-status");
  const brick = line && store.bricks?.bricks.find((b) => b.id === line.dataset.brick);
  if (brick) setText(line, brickStatus(brick));
}

// T1: why the options of a brick off are inert, said once at the head of their list. U2: the
// header's switch is the only way to turn the brick on. An unavailable brick's reason is
// already the drawer's `brick-reason`: nothing to add then.
function parentOffNote(brick, id) {
  if (!brick.available && brick.reason_text) return null;
  const note = el("div", "brick-off");
  const text = brick.available
    ? t("main.bricks.parent_off")
    : t("main.bricks.parent_unavailable", { brick: brick.label_text });
  const why = el("p", "brick-off-why", text);
  why.id = id;
  note.appendChild(why);
  return note;
}

// Story 22: a sub-option's row whose brick is off: its switch keeps its state but is greyed
// and inert; the session would still accept it (the API is unchanged), the UI does not.
function markParentOff(row, toggle, offWhy) {
  if (!offWhy) return;
  // D1 (K-02): focusable, inert, described by the one sentence at the head of the list.
  row.classList.add("is-parent-off");
  markBlocked(toggle, true, offWhy);
}

function sessionKey() {
  return `${store.modelLoad?.subagent ?? false}|${store.sessionState?.state ?? ""}|${store.sessionState?.reason_text ?? ""}|${store.ragNotice?.text ?? ""}|${store.rerankNotice?.text ?? ""}|${Object.values(store.guardrailNotices).map((n) => n.text).join("|")}`;
}

// J7 review: a download of another model (launched from « Autres modèles », say) leaves this
// card's « Télécharger » in place, greyed with the progress as its reason, instead of « Arrêter ».
function downloadsAnotherModel(brick) {
  const target = store.sessionState?.state === "download" ? store.sessionState.download_target : null;
  if (!target || !brick.download) return false;
  return target !== brick.download.target && target !== brick.rerank?.download?.target;
}

// A notice of the RAG's card: red for a failure, neutral for a download stopped (#20).
const noticeLine = (notice) => el("p", notice.error ? "force-error" : "brick-note", notice.text);

// Story 15 (AD-21): « Télécharger » while the model is missing, the progress and « Arrêter »
// while it downloads; the figures come from the session (`session_state.reason_text`).
function downloadParts(brick) {
  // Story 15 (AD-21): « Télécharger » while the model is missing, « Construire l'index » once
  // it is there; the progress and « Arrêter » while either runs. Figures from the session.
  const state = store.sessionState?.state;
  const jobs = { download: t("main.bricks.stop_download"), index_build: t("main.bricks.stop_build") };
  // J7: where the same download is followed and chosen, in « Autres modèles ».
  const seeAll = brick.download ? otherModelsLink("main", brick.download.target, brick.label_text, "brick-other-models") : null;
  const extraJob = store.sessionState?.download_target?.startsWith("extra:") && state === "download"; // S13
  if (jobs[state] && !extraJob && !downloadsAnotherModel(brick)) {
    const progress = el("p", "brick-download-progress", store.sessionState.reason_text || t("common.in_progress"));
    progress.setAttribute("role", "status");
    if (store.sessionState.stoppable === false) return [progress]; // story 13: `uv sync`
    const stop = el("button", "brick-edit brick-download-stop", jobs[state]);
    stop.type = "button";
    stop.dataset.focusKey = `download-stop:${brick.id}`;
    stop.addEventListener("click", () => postIntention("/api/intentions/stop", {}).catch(() => {}));
    return seeAll ? [progress, stop, seeAll] : [progress, stop];
  }
  let offer = null;
  if (brick.download) {
    const body = { target: brick.download.target };
    offer = { label: brick.download.label_text, key: "download", run: () => ragAction("/api/intentions/download_model", body) };
  } else if (brick.build_index) {
    const { label_text: label, warning } = brick.build_index;
    const build = (body) => ragAction("/api/intentions/build_rag_index", body);
    // J9: a cloud embedding receives the corpus: its warning first (J10: none once accepted).
    const ask = () => openCloudWarning({ warning, opener: `build:${brick.id}`, confirm: () => build({ acknowledged: true, consent_id: warning.consent_id }) });
    offer = { label, key: "build", run: warning ? ask : () => build({}) };
  }
  // The last failure stays said while the card still offers an action (AD-1: from the event).
  const notice = store.ragNotice && !brick.available && offer ? [noticeLine(store.ragNotice)] : [];
  if (!offer) return notice;
  const button = el("button", `brick-edit brick-${offer.key}`, offer.label);
  button.type = "button";
  button.dataset.focusKey = `${offer.key}:${brick.id}`;
  const idle = state === "idle";
  button.disabled = !idle;
  const parts = [...notice, button];
  if (!idle) {
    const why = el("p", "brick-download-why", store.sessionState?.reason_text || t("common.busy"));
    why.id = `download-why-${brick.id}`;
    button.setAttribute("aria-describedby", why.id);
    parts.push(why);
  }
  if (store.downloadError) parts.push(el("p", "force-error", store.downloadError));
  if (seeAll) parts.push(seeAll);
  button.addEventListener("click", offer.run);
  return parts;
}

// Story 16: the « Reranking » sub-option of the RAG card: its switch and hosting tag, its
// reason when unavailable, and « Télécharger » while its model is missing (AD-21).
function rerankParts(brick, offWhy = null) {
  const option = brick.rerank;
  if (!option) return [];
  const box = el("div", "brick-suboption");
  const row = el("label", "brick-option");
  const toggle = el("input", "brick-toggle");
  toggle.type = "checkbox";
  toggle.setAttribute("role", "switch");
  toggle.checked = option.enabled;
  // Always switchable off; switchable on only when available (like a brick).
  markBlocked(toggle, !option.available && !option.enabled); // D1: its reason is the line « rerank-why » below
  toggle.dataset.focusKey = "option:rag:rerank";
  toggle.addEventListener("change", () => setOption("rag_rerank", null, toggle.checked));
  // CAP-4 (panneau allégé): no « Local » tag on sub-options; reranking never leaves the workstation.
  row.append(toggle, el("span", "brick-option-name", option.label_text));
  markParentOff(row, toggle, offWhy);
  const off = offWhy && parentOffNote(brick, offWhy);
  if (off) box.appendChild(off);
  box.appendChild(row);
  if (!option.available && option.reason_text) {
    const why = el("p", "brick-reason", option.reason_text);
    why.id = "rerank-why";
    describedBy(toggle, why.id, true); // D1: kept beside the parent-off reason (markParentOff)
    box.appendChild(why);
  }
  // The last failure of its download or load (`harness_error`), while still unavailable.
  if (store.rerankNotice && !option.available) box.appendChild(noticeLine(store.rerankNotice));
  if (option.download) {
    const state = store.sessionState?.state;
    const button = el("button", "brick-edit brick-download-rerank", option.download.label_text);
    button.type = "button";
    button.dataset.focusKey = "download:rag:rerank";
    setUnavailable(button, state !== "idle" ? store.sessionState?.reason_text || t("common.busy") : null); // D1
    button.addEventListener("click", () => ragAction("/api/intentions/download_model", { target: option.download.target }));
    box.appendChild(button);
    // A refusal (409) is said here when the card's own offer does not already say it.
    if (store.downloadError && !brick.download && !brick.build_index) box.appendChild(el("p", "force-error", store.downloadError));
    box.appendChild(otherModelsLink("main", option.download.target, option.label_text, "brick-other-models")); // J7
  }
  return [box];
}

// J14: the Compression brick's variants (rules, surprise, summary): the one that serves is
// selected; a variant the loaded model cannot serve is greyed with its reason written beside it;
// an available one says what it costs or where the text goes. The same intention as the
// « Autres modèles » tab (`select_other_model`), `idle` only.
function variantParts(variants) {
  const box = el("div", "brick-variants");
  box.appendChild(el("p", "brick-note", variants.label_text));
  const group = el("div", "brick-variant-list");
  group.setAttribute("role", "radiogroup");
  group.setAttribute("aria-label", variants.label_text);
  const idle = store.sessionState?.state === "idle";
  for (const option of variants.options) {
    const selected = option.id === variants.active;
    // U2: each variant keeps its title and description; a reason or a cost is added under them.
    const block = el("div", "brick-variant");
    const button = el("button", "guard-mode-option", option.title_text);
    button.type = "button";
    button.setAttribute("role", "radio");
    button.setAttribute("aria-checked", String(selected));
    button.classList.toggle("is-selected", selected);
    button.dataset.focusKey = `variant:compression:${option.id}`;
    button.dataset.variant = option.id;
    button.addEventListener("click", () => {
      if (!selected) ragAction("/api/intentions/select_other_model", { category: "compression", id: option.id });
    });
    const description = el("p", "brick-note brick-variant-description", option.description_text);
    description.id = `brick-variant-${option.id}`;
    describedBy(button, description.id, true);
    block.append(button, description);
    if (option.note_text) block.appendChild(el("p", "brick-note", option.note_text));
    if (selected) {
      // Its `warning_text` says the reason already, under the three, unless it says something else.
      if (option.reason_text && !variants.warning_text?.includes(option.reason_text)) block.appendChild(el("p", "brick-reason", option.reason_text));
    } else {
      const reason = !option.available ? option.reason_text : !idle ? store.sessionState?.reason_text || t("common.busy") : null;
      if (reason) setUnavailable(button, reason, { after: block.lastElementChild }); // D1
    }
    group.appendChild(block);
  }
  box.appendChild(group);
  box.append(...installOffer(variants.install)); // S13: Headroom, while another variant serves
  if (variants.warning_text) box.appendChild(el("p", "brick-reason", variants.warning_text));
  if (variants.compare) box.appendChild(comparePanel(variants.compare)); // J16
  if (store.downloadError) box.appendChild(el("p", "force-error", store.downloadError));
  return box;
}

// J16: « Comparer » in the Compression card. The same text through each variant, the columns
// side by side (text obtained, tokens, rate, time, memory). A greyed variant says why; a cloud
// variant says what leaves and what it costs, and goes only after « Envoyer et comparer ».
// No modal: the panel opens in the card. The brick's own variant is never changed.
async function compareVariants(body, merge) {
  const previous = merge ? store.compressionCompare?.result : null;
  const state = (store.compressionCompare = { running: true, error: null, result: previous });
  renderedBricks = null;
  scheduleRender();
  try {
    const response = await postIntention("/api/intentions/compression_compare", body);
    const answer = await response.json().catch(() => ({}));
    if (!response.ok) {
      state.error = typeof answer.detail === "string" ? answer.detail : t("common.action_refused");
    } else if (previous && previous.text_id === answer.text_id) {
      const fresh = new Map(answer.columns.map((c) => [c.id, c]));
      previous.columns = previous.columns.map((c) => fresh.get(c.id) || c);
    } else {
      state.result = answer;
    }
  } catch {
    state.error = t("main.bricks.no_answer_nothing_started");
  }
  state.running = false;
  renderedBricks = null;
  scheduleRender();
}

function comparePanel(compare) {
  const box = el("div", "brick-compare");
  const state = store.compressionCompare;
  const idle = store.sessionState?.state === "idle";
  const button = el("button", "guardrail-try", compare.label_text);
  button.type = "button";
  button.dataset.focusKey = "compare:compression";
  button.dataset.action = "compression-compare";
  button.addEventListener("click", () => compareVariants({}, false));
  box.appendChild(button);
  const reason = compare.reason_text || (!idle && !state?.running ? store.sessionState?.reason_text || t("common.busy") : null);
  if (reason) setUnavailable(button, reason, { after: box });
  else if (state?.running) button.disabled = true;
  if (state?.running) box.appendChild(el("p", "brick-note", compare.running_text));
  if (state?.error) box.appendChild(el("p", "force-error", state.error));
  const result = state?.result;
  if (!result) return box;
  const panel = el("section", "compare-panel");
  panel.setAttribute("aria-label", compare.title_text);
  const head = el("div", "compare-head");
  head.appendChild(el("h4", "", compare.title_text));
  const close = el("button", "guardrail-try", compare.close_text);
  close.type = "button";
  close.dataset.action = "compression-compare-close";
  close.addEventListener("click", () => {
    store.compressionCompare = null;
    renderedBricks = null;
    scheduleRender();
  });
  head.appendChild(close);
  panel.append(head, el("p", "brick-note", result.source_text), el("p", "brick-note", result.active_text));
  const grid = el("div", "compare-columns");
  for (const column of result.columns) {
    const col = el("article", `compare-col is-${column.state}`);
    col.dataset.variant = column.id;
    col.dataset.state = column.state;
    col.appendChild(el("h5", "", column.label_text));
    if (column.state === "unavailable") col.setAttribute("aria-disabled", "true");
    if (column.reason_text) col.appendChild(el("p", "brick-reason", column.reason_text));
    if (column.notice_text) {
      col.appendChild(el("p", "brick-note", column.notice_text));
      const send = el("button", "guardrail-try", compare.confirm_text);
      send.type = "button";
      send.dataset.action = "compression-compare-confirm";
      send.disabled = Boolean(state.running) || !idle;
      // The agreement holds for the text shown: changed since, the server says the notice again.
      const body = { only: [column.id], confirm_cloud: true, text_id: result.text_id };
      send.addEventListener("click", () => compareVariants(body, true));
      col.appendChild(send);
    }
    if (column.rows?.length) {
      const list = el("dl", "compare-rows");
      for (const row of column.rows) list.append(el("dt", "", row.label_text), el("dd", "number", row.value_text));
      col.appendChild(list);
    }
    if (column.text != null) col.appendChild(el("pre", "step-code compare-text", column.text));
    grid.appendChild(col);
  }
  panel.appendChild(grid);
  box.appendChild(panel);
  return box;
}

// Story 5 (CAP-5, CAP-6): the `guardrails` brick's rows — a guard-mode-switch per installed
// guardrail and its « Essayer : … » buttons (the brick's extra has its « Installer » above,
// `brick.install`). S15: `injection` names its model, offers it by « Télécharger », and keeps
// Prompt Guard's token field folded in `other_model`.
function guardrailsParts(brick) {
  const parts = [];
  const idle = store.sessionState?.state === "idle";
  const list = el("ul", "guardrail-list");
  for (const guardrail of brick.guardrails || []) {
    const row = el("li", "guardrail-row");
    row.appendChild(el("span", "guardrail-name", guardrail.label_text));
    if (guardrail.model_text) row.appendChild(guardrailModelLine(guardrail));
    if (guardrail.notice_text) row.appendChild(el("p", "brick-reason guardrail-notice", guardrail.notice_text));
    if (guardrail.status !== "active" && guardrail.status !== "off") {
      const chip = { not_installed: "is-off", loading: "is-off", error: "is-flagged" }[guardrail.status] || "is-off";
      row.appendChild(el("span", `status-chip ${chip}`, t(`main.bricks.status.${guardrail.status}`)));
      if (guardrail.install_text) row.appendChild(el("p", "brick-reason", guardrail.install_text));
      if (guardrail.download) row.append(...guardrailDownloadParts(guardrail)); // J7
      if (guardrail.retry_text) {
        row.appendChild(guardrailAction(guardrail.retry_text, `guardretry:${guardrail.id}`, () => setGuardrailMode(guardrail.id, guardrail.mode)));
      }
      if (guardrail.use_other) {
        const body = { category: "guardrail", id: guardrail.use_other.id };
        row.appendChild(guardrailAction(guardrail.use_other.label_text, `guardother:${guardrail.id}`, () => ragAction("/api/intentions/select_other_model", body)));
      }
      if (guardrail.status === "loading" && store.sessionState?.state === "download") {
        row.append(...jobProgressParts(`install-stop:${guardrail.id}`));
        if (guardrail.download_target && !guardrail.model_target) row.appendChild(otherModelsLink("main", guardrail.download_target, guardrail.label_text, "brick-other-models")); // J7
      }
      row.append(...guardrailNotes(guardrail, idle));
      list.appendChild(row);
      continue;
    }
    const switchBox = el("div", "guard-mode-switch");
    switchBox.setAttribute("role", "radiogroup");
    switchBox.setAttribute("aria-label", guardrail.label_text);
    for (const mode of guardrail.modes) {
      const button = el("button", "guard-mode-option", mode.label_text);
      button.type = "button";
      button.setAttribute("role", "radio");
      const selected = mode.id === guardrail.mode;
      button.setAttribute("aria-checked", String(selected));
      button.classList.toggle("is-selected", selected);
      button.dataset.focusKey = `guardmode:${guardrail.id}:${mode.id}`;
      button.addEventListener("click", () => setGuardrailMode(guardrail.id, mode.id));
      switchBox.appendChild(button);
    }
    row.append(switchBox);
    const examples = el("div", "guardrail-examples");
    for (const example of guardrail.examples) {
      const button = el("button", "guardrail-try", example.label_text);
      button.type = "button";
      button.dataset.focusKey = `guardexample:${guardrail.id}:${example.id}`;
      button.addEventListener("click", async () => {
        const response = await postIntention("/api/intentions/send", { message: example.message }).catch(() => null);
        if (!response || !response.ok) {
          const body = response ? await response.json().catch(() => ({})) : {};
          store.composerError = typeof body.detail === "string" ? body.detail : t("main.composer.refused");
          render();
        }
      });
      examples.appendChild(button);
    }
    row.appendChild(examples);
    row.append(...guardrailNotes(guardrail, idle));
    list.appendChild(row);
  }
  parts.push(list);
  return parts;
}

// S15: which model serves the injection guardrail, and where another is chosen.
function guardrailModelLine(guardrail) {
  const line = el("p", "guardrail-model", t("main.bricks.guardrails_model", { model: guardrail.model_text }));
  line.append(" ", otherModelsLink("main", guardrail.model_target, guardrail.model_text, "brick-other-models"));
  return line;
}

function guardrailAction(label, focusKey, run) {
  const button = el("button", "brick-edit", label);
  button.type = "button";
  button.dataset.focusKey = focusKey;
  const { state, reason_text } = store.sessionState ?? {};
  setUnavailable(button, state !== "idle" ? reason_text || t("common.busy") : null);
  button.addEventListener("click", run);
  return button;
}

// S15: Meta's attribution (Prompt Guard serving), then Prompt Guard's own install, folded: one
// button only stays in view.
function guardrailNotes(guardrail, idle) {
  const parts = guardrail.note_text ? [el("p", "brick-note", guardrail.note_text)] : [];
  const other = guardrail.other_model;
  if (!other) return parts;
  const details = el("details", "guardrail-other");
  details.open = store.otherModelOpen ?? Boolean(other.loading || other.error_text || guardrail.notice_text);
  const summary = el("summary", "", other.label_text);
  summary.dataset.focusKey = `guardother-model:${guardrail.id}`;
  // The user's click (or Enter) only: `toggle` also fires when the code opens the block.
  summary.addEventListener("click", () => (store.otherModelOpen = !details.open));
  details.append(summary, el("p", "brick-reason", other.text));
  if (other.error_text) details.append(el("p", "force-error", other.error_text));
  if (other.loading && store.sessionState?.state === "download") details.append(...jobProgressParts("install-stop:prompt-guard"));
  else details.append(tokenForm(idle));
  return [...parts, details];
}

// A guardrail's last download failure or stop; Prompt Guard's is said in its own block.
const guardrailNotice = (guardrail) =>
  guardrail.other_model?.error_text ? null : store.guardrailNotices[`guardrails.${guardrail.id}`];

// J7: « Télécharger » for a classifier (the `guardrail:<id>` target, the one of the
// « Autres modèles » card: one route, one download at a time) and the link to that card. Greyed,
// with the session's reason written beside it, while another download or a turn is running.
function guardrailDownloadParts(guardrail) {
  const state = store.sessionState?.state;
  const button = el("button", "brick-edit brick-download", guardrail.download.label_text);
  button.type = "button";
  button.dataset.focusKey = `download:guardrails:${guardrail.id}`;
  setUnavailable(button, state !== "idle" ? store.sessionState?.reason_text || t("common.busy") : null);
  button.addEventListener("click", () => ragAction("/api/intentions/download_model", { target: guardrail.download.target }));
  const notice = guardrailNotice(guardrail);
  const parts = notice ? [noticeLine(notice), button] : [button];
  if (store.downloadError && store.downloadErrorPath !== PROMPT_GUARD_INSTALL) parts.push(el("p", "force-error", store.downloadError));
  // S15: the model's line has this link already.
  if (!guardrail.model_target) parts.push(otherModelsLink("main", guardrail.download.target, guardrail.label_text, "brick-other-models"));
  return parts;
}

// Story 13: the brick's own « Installer » (the `guardrails` extra), while `state === "download"`
// shows the same global progress line and « Arrêter » as a RAG model download (reused, AD-1).
// Review: « Arrêter » only when the job can stop (`stoppable`, false for `uv sync`).
function jobProgressParts(focusKey) {
  const progress = el("p", "brick-download-progress", store.sessionState?.reason_text || t("common.in_progress"));
  progress.setAttribute("role", "status");
  if (store.sessionState?.stoppable === false) return [progress];
  const stop = el("button", "brick-edit brick-download-stop", t("main.bricks.stop_download"));
  stop.type = "button";
  stop.dataset.focusKey = focusKey;
  stop.addEventListener("click", () => postIntention("/api/intentions/stop", {}).catch(() => {}));
  return [progress, stop];
}

// S13: an offer's « Installer », its progress or its failure.
function installOffer(offer) {
  const parts = installParts(offer, {
    session: store.sessionState,
    onInstall: (extra) => ragAction("/api/intentions/install_extra", { extra }),
  });
  if (offer && !offer.restart && store.downloadError) parts.push(el("p", "force-error", store.downloadError));
  return parts;
}

// S13: the « Installer » beside a footprint that CodeCarbon's absence leaves out. Filled apart
// from the step's body, which is only rebuilt with its envelopes.
function renderInstallSlots() {
  const offer = store.bricks?.greenops_install;
  const sig = JSON.stringify([offer, sessionKey(), store.downloadError]);
  for (const slot of document.querySelectorAll("[data-install-slot]")) {
    if (slot.dataset.sig === sig) continue;
    slot.dataset.sig = sig;
    const focused = slot.contains(document.activeElement);
    slot.replaceChildren(...installOffer(offer));
    if (focused) slot.querySelector("button")?.focus();
  }
}

// Story 13: Prompt Guard's token field; « Installer » saves it and downloads Prompt Guard 2.
const PROMPT_GUARD_INSTALL = "/api/intentions/install_prompt_guard";
function tokenForm(idle) {
  const form = el("form", "guardrail-token-form");
  const input = el("input", "guardrail-token-input");
  input.type = "password";
  input.placeholder = t("main.bricks.guardrails_token_placeholder");
  input.setAttribute("aria-label", t("main.bricks.guardrails_token_placeholder"));
  input.disabled = !idle;
  // Review (licence): Meta's page and an explicit acceptance before « Installer » acts.
  const link = el("a", "guardrail-licence-link", t("main.bricks.guardrails_licence_link"));
  link.href = "https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-22M";
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  const accept = el("label", "guardrail-licence-accept");
  const box = el("input");
  box.type = "checkbox";
  box.checked = Boolean(store.licenceAccepted);
  box.disabled = !idle;
  box.dataset.focusKey = "licence:injection";
  accept.append(box, el("span", null, t("main.bricks.guardrails_licence_accept")));
  const button = el("button", "brick-edit brick-install", t("main.bricks.guardrails_install"));
  button.type = "submit";
  button.disabled = !idle || !box.checked;
  box.addEventListener("change", () => {
    store.licenceAccepted = box.checked;
    button.disabled = !idle || !box.checked;
  });
  form.append(link, accept, input, button);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const token = input.value.trim();
    if (!token || !box.checked) return;
    ragAction(PROMPT_GUARD_INSTALL, { token, licence_accepted: true });
    input.value = "";
  });
  if (store.downloadError && store.downloadErrorPath === PROMPT_GUARD_INSTALL) form.appendChild(el("p", "force-error", store.downloadError));
  return form;
}

async function ragAction(path, body) {
  store.downloadError = null;
  store.downloadErrorPath = path;
  try {
    const response = await postIntention(path, body);
    if (!response.ok) {
      const answer = await response.json().catch(() => ({}));
      store.downloadError = typeof answer.detail === "string" ? answer.detail : t("common.action_refused");
    }
  } catch {
    store.downloadError = t("main.bricks.no_answer_nothing_started");
  }
  renderedBricks = null;
  scheduleRender();
}

function brickOptions(brick, offWhy = null) {
  // Sub-options (EXPERIENCE: brick-card): one switch per tool, with its hosting tag.
  const details = el("details", "brick-options");
  details.open = !store.foldedOptions.has(brick.id); // S17: unfolded, the drawer has the room
  details.addEventListener("toggle", () => {
    if (details.open) store.foldedOptions.delete(brick.id);
    else store.foldedOptions.add(brick.id);
  });
  const on = brick.options.filter((o) => o.enabled).length;
  const noun = section("main.bricks.option_nouns")[brick.id] || t("main.bricks.option_nouns.tools");
  // The folded list still shows the MCP documentation mode; the brick off, that it is off
  // (story 22: a lazy loading shown while MCP is off seemed to act).
  const mode = offWhy ? ` · ${t("main.bricks.brick_off")}` : brick.mode === "lazy" ? ` · ${brick.lazy_label_text}` : "";
  details.classList.toggle("is-parent-off", Boolean(offWhy));
  details.appendChild(
    el("summary", "", t("main.bricks.options_summary", { noun, count: on, total: brick.options.length, mode }))
  );
  const off = offWhy && !brick.rerank && parentOffNote(brick, offWhy); // T1: else `rerankParts`'s
  if (off) details.appendChild(off);
  const list = el("ul", "brick-option-list");
  for (const option of brick.options) {
    const row = el("label", "brick-option");
    const toggle = el("input", "brick-toggle");
    toggle.type = "checkbox";
    toggle.setAttribute("role", "switch");
    toggle.checked = option.enabled;
    toggle.dataset.focusKey = `option:${brick.id}:${option.id}`;
    toggle.addEventListener("change", () => setOption(brick.id, option.id, toggle.checked));
    row.append(toggle, el("span", "brick-option-name", option.label_text));
    // CAP-4 (panneau allégé): no more « Local » tag per row; only the network one matters.
    if (option.network) row.appendChild(el("span", "hosting-tag-network", option.hosting_text));
    markParentOff(row, toggle, offWhy);
    const li = el("li", "brick-option-item");
    li.appendChild(row);
    if (option.note_text) li.appendChild(el("p", "brick-option-note", option.note_text)); // P1
    list.appendChild(li);
  }
  details.appendChild(list);
  if (brick.id === "mcp") {
    // Story 6b: the documentation mode of every server, under the list of servers.
    const row = el("label", "brick-option");
    const toggle = el("input", "brick-toggle");
    toggle.type = "checkbox";
    toggle.setAttribute("role", "switch");
    toggle.checked = brick.mode === "lazy";
    toggle.dataset.focusKey = "option:mcp:lazy";
    toggle.addEventListener("change", () => setOption("mcp_mode", null, toggle.checked));
    row.append(toggle, el("span", "brick-option-name", brick.lazy_label_text));
    markParentOff(row, toggle, offWhy);
    details.appendChild(row);
  }
  if (brick.id === "skills" && brick.placement) {
    // G7: where a loaded skill is read, the system message (default) or the history.
    const row = el("label", "brick-option");
    const toggle = el("input", "brick-toggle");
    toggle.type = "checkbox";
    toggle.setAttribute("role", "switch");
    toggle.checked = brick.placement === "history";
    toggle.dataset.focusKey = "option:skills:placement";
    toggle.addEventListener("change", () => setOption("skills_placement", null, toggle.checked));
    row.append(toggle, el("span", "brick-option-name", brick.placement_label_text));
    markParentOff(row, toggle, offWhy);
    details.appendChild(row);
    details.appendChild(el("p", "brick-option-note", brick.placement_note_text));
  }
  return details;
}

function triggerBadge(trigger) {
  // DESIGN.md trigger-badge-model: the model caused the action, told by the icon and the label.
  if (trigger !== "model") return null;
  const badge = el("span", "trigger-badge-model");
  badge.append(picto("robot"), t("main.trigger.model"));
  return badge;
}

function hookTrigger(step) {
  // A hook deciding on a tool call (H1 blocking it, H5 asking): who caused that call.
  return ["before_tool", "after_tool"].includes(step.payload.point) ? step.trigger : null;
}

// A tool of the tools brick, a server of the MCP brick, the MCP documentation mode, a skill of
// the skills brick, or a hook of the hooks brick: its intention and what it says.
function optionIntention(brickId, id, enabled) {
  return brickId === "rag_rerank"
      ? ["/api/intentions/rag_rerank", { enabled }]
      : brickId === "short_memory" && id === "short_memory.auto_clear" // P6: its one option
      ? ["/api/intentions/auto_clear", { enabled }]
      : brickId === "short_memory"
      ? [null, null] // no other option: nothing sent, the card redrawn as the session has it
      : brickId === "skills_placement"
      ? ["/api/intentions/skills_placement", { history: enabled }]
      : brickId === "mcp_mode"
      ? ["/api/intentions/mcp_mode", { lazy: enabled }]
      : brickId === "mcp"
        ? ["/api/intentions/mcp_server", { server: id, enabled }]
        : brickId === "skills"
          ? ["/api/intentions/skill", { skill: id, enabled }]
          : brickId === "hooks"
            ? ["/api/intentions/hook", { hook: id, enabled }]
            : ["/api/intentions/tool", { tool: id, enabled }];
}

async function setOption(brickId, id, enabled) {
  const [path, body] = optionIntention(brickId, id, enabled);
  try {
    const response = path ? await postIntention(path, body) : { ok: false };
    if (response.ok) return; // `bricks_changed` redraws the card
  } catch {
    // Fall through: redraw from the last state the session sent.
  }
  renderedBricks = null;
  scheduleRender();
}

// Story 5 (CAP-5): a guardrail's mode (guard-mode-switch), effective at the next check.
async function setGuardrailMode(guardrail, mode) {
  try {
    const response = await postIntention("/api/intentions/guardrail_mode", { guardrail, mode });
    if (response.ok) return; // `bricks_changed` redraws the card
  } catch {
    // Fall through: redraw from the last state the session sent.
  }
  renderedBricks = null;
  scheduleRender();
}

async function setBrick(brick, wanted) {
  try {
    const response = await postIntention("/api/intentions/brick", { brick, wanted });
    if (response.ok) return; // `bricks_changed` redraws the card
  } catch {
    // Fall through: redraw from the last state the session sent.
  }
  renderedBricks = null;
  scheduleRender();
}

// The bricks pane, shown when hidden, or behind another focus.
function revealBricksPane() {
  if (store.hiddenPanes.has("bricks")) showPane("bricks");
  if (store.focusedPane && store.focusedPane !== "bricks") {
    store.focusedPane = null;
    render();
  }
}

// ---------- D2: « Annuler » after an erasure (a banner in the page, no dialog) ----------

const UNDO_PATH = "/api/intentions/undo";
const UNDO_MS = 10000; // the server accepts the undo for 10 s (plus a margin)
const undoOffer = { kind: null, onUndone: null, timer: null, busy: false, opener: null };

// The front's own view of an erasure (what the panes hide), put back by `clear_undone`.
function frontSnapshot() {
  return { chatFrom: store.chatFrom, clearedSeq: store.clearedSeq, resetSeq: store.resetSeq };
}

// The live region is in the page from the start and stays there, empty between two offers
// (an empty fixed box takes no room): a region created or unhidden with its text is not
// reliably read out.
function undoBanner() {
  let box = document.getElementById("d2-undo");
  if (!box) {
    box = el("div", "d2-undo");
    box.id = "d2-undo";
    box.setAttribute("role", "status");
    box.setAttribute("aria-live", "polite");
    document.body.appendChild(box);
    const sizes = new ResizeObserver(placeUndoBanner); // the bar grows when it wraps
    const bar = document.querySelector(".top-bar");
    for (const node of [box, document.body, bar]) sizes.observe(node);
    // A greyed control's reason or the status message, written while the banner is shown.
    new MutationObserver(placeUndoBanner).observe(bar, { childList: true, characterData: true, subtree: true });
    window.addEventListener("resize", placeUndoBanner);
    window.addEventListener("scroll", placeUndoBanner, true);
  }
  return box;
}

function showUndoBanner(...children) {
  const inner = el("div", "d2-undo-box");
  const close = el("button", "d2-undo-close");
  close.type = "button";
  close.setAttribute("aria-label", t("common.close"));
  close.title = t("common.close");
  close.appendChild(picto("cross"));
  close.addEventListener("click", hideUndoBanner);
  inner.append(...children, close);
  undoBanner().replaceChildren(inner);
  placeUndoBanner();
}

// Also the cross: the banner leaves without undoing. The focus it held goes back to the control
// that erased, else to the composer, else to « Réinitialiser » (always in the bar).
function hideUndoBanner() {
  clearTimeout(undoOffer.timer);
  const hadFocus = document.getElementById("d2-undo")?.contains(document.activeElement);
  const { opener } = undoOffer;
  Object.assign(undoOffer, { kind: null, onUndone: null, timer: null, opener: null });
  document.getElementById("d2-undo")?.replaceChildren();
  if (!hadFocus) return;
  for (const target of [opener, document.getElementById("composer-input"), document.getElementById("reset-button")]) {
    if (!target?.isConnected || target === document.body) continue;
    target.focus();
    if (document.activeElement === target) return;
  }
}

// Above the bottom bar, whatever its height, never over its controls nor over the notes drawn on
// its top edge (a greyed control's reason, the status message): under it when the page is scrolled
// so far that no room is left above, at the window's bottom edge when it is out of view.
function placeUndoBanner() {
  const box = document.getElementById("d2-undo");
  if (!box?.firstChild) return;
  const gap = 8;
  const node = document.querySelector(".top-bar");
  const bar = node.getBoundingClientRect();
  const visible = bar.height > 0 && bar.top < innerHeight && bar.bottom > 0;
  const { left, right } = box.getBoundingClientRect();
  let edge = bar.top;
  for (const note of node.querySelectorAll(".d1-reason, .top-status")) {
    const r = note.getBoundingClientRect(); // 1 px wide at most: read, not drawn
    if (note.textContent && r.width > 1 && r.left < right && r.right > left) edge = Math.min(edge, r.top);
  }
  const under = visible && edge < box.offsetHeight + gap;
  box.style.top = under ? `${bar.bottom + gap}px` : "auto";
  box.style.bottom = under ? "auto" : `${visible ? innerHeight - edge + gap : gap}px`;
}

// `onUndone`: what the page itself puts back once the session has.
function offerUndo(kind, onUndone = null) {
  clearTimeout(undoOffer.timer);
  const active = document.activeElement;
  if (!document.getElementById("d2-undo")?.contains(active)) undoOffer.opener = active;
  const button = el("button", "d2-undo-button", t("main.d2_undo.button"));
  button.type = "button";
  button.id = "d2-undo-button";
  button.addEventListener("click", undoErase);
  const seconds = String(UNDO_MS / 1000);
  showUndoBanner(
    el("span", "d2-undo-text", `${t(`main.d2_undo.${kind}`)} ${t("main.d2_undo.hint", { seconds })}`),
    button,
  );
  Object.assign(undoOffer, { kind, onUndone });
  undoOffer.timer = setTimeout(hideUndoBanner, UNDO_MS);
}

async function undoErase() {
  if (undoOffer.busy) return; // a double click sends one undo, not a 409 after the success
  undoOffer.busy = true;
  clearTimeout(undoOffer.timer);
  const { onUndone } = undoOffer; // the cross, clicked before the answer, forgets the offer
  // The button leaves with the answer: the keyboard's focus goes to the composer.
  const hadFocus = document.getElementById("d2-undo")?.contains(document.activeElement);
  let text;
  try {
    const response = await postIntention(UNDO_PATH, {});
    if (response.ok) {
      text = t("main.d2_undo.done");
      onUndone?.();
    } else {
      const body = await response.json().catch(() => ({}));
      text = typeof body.detail === "string" ? body.detail : t("common.action_refused");
    }
  } catch {
    text = t("common.action_refused");
  }
  undoOffer.busy = false;
  showUndoBanner(el("span", "d2-undo-text", text)); // the answer, read out once
  undoOffer.timer = setTimeout(hideUndoBanner, 4000);
  if (hadFocus) document.getElementById("composer-input")?.focus();
  render();
}

async function clearConversation() {
  store.composerError = null;
  try {
    const response = await postIntention("/api/intentions/clear_conversation", {});
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      store.composerError = typeof body.detail === "string" ? body.detail : t("common.action_refused");
    } else if ((await response.json().catch(() => ({}))).undo) {
      offerUndo("clear_conversation");
    }
  } catch {
    store.composerError = t("main.chat.clear_no_answer");
  }
  render();
}

async function clearCache() {
  store.composerError = null;
  try {
    const response = await postIntention("/api/intentions/clear_cache", {});
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      store.composerError = typeof body.detail === "string" ? body.detail : t("common.action_refused");
    }
  } catch {
    store.composerError = t("main.chat.clear_cache_no_answer");
  }
  render();
}

async function replayLast() {
  store.composerError = null;
  try {
    const response = await postIntention("/api/intentions/replay", {});
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      store.composerError = typeof body.detail === "string" ? body.detail : t("main.chat.replay_refused");
    }
  } catch {
    store.composerError = t("main.chat.replay_no_answer");
  }
  render();
}

// ---------- context gauge (top bar) ----------

// C2: the unit in a span of its own, which a narrow bar stops drawing (app.css); it stays in the
// text, for the screen reader and the tooltip. Exported for the E2E (long numbers).
export function writeGaugeFigures(figures, text) {
  const unit = text.match(/ tokens(?= )/i);
  if (!unit) {
    figures.textContent = text;
    return;
  }
  figures.replaceChildren(text.slice(0, unit.index), el("span", "gauge-unit", unit[0]), text.slice(unit.index + unit[0].length));
}

function renderGauge() {
  const bar = document.getElementById("gauge-bar");
  const figures = document.getElementById("gauge-figures");
  const threshold = document.getElementById("gauge-threshold");
  const clearMark = document.getElementById("gauge-clear-mark"); // P7: the first tier
  const root = document.getElementById("gauge");
  // Story 34: a segment has the keyboard focus: given back to the rebuilt one.
  const focusedGroup = bar.contains(document.activeElement) ? document.activeElement.dataset.group : null;
  bar.querySelectorAll(".gauge-seg, .gauge-free").forEach((node) => node.remove());
  const gauge = store.gauge;
  root.classList.toggle("is-overflow", Boolean(gauge?.payload.overflow));
  root.classList.toggle("is-near-limit", Boolean(gauge?.payload.near_limit));
  root.classList.toggle("is-clear-tier", gauge?.payload.gauge_tier === "clear"); // P7
  if (!gauge) {
    threshold.hidden = true;
    clearMark.hidden = true;
    renderGaugeLegend([]);
    figures.textContent = t("main.gauge.waiting");
    figures.title = figures.textContent;
    return;
  }
  const p = gauge.payload;
  // flex-grow = received token counts: the bar is laid out, never recomputed (AD-1). Story 33:
  // each group in its discipline's colour (from the session), its type named in the tooltip.
  for (const item of p.breakdown) {
    const seg = el("span", "gauge-seg");
    seg.style.flexGrow = String(item.tokens);
    seg.dataset.discipline = item.discipline || "neutral";
    seg.dataset.group = item.group;
    seg.title = t("main.gauge.segment", { label: item.label_text, tokens: item.tokens, discipline: disciplineName(seg.dataset.discipline) });
    seg.setAttribute("aria-label", seg.title);
    // Story 34: the bricks and components of its segments (by `kinds`), and the call measured.
    const segments = (p.segments || []).filter((s) => item.kinds.includes(s.kind));
    setLinks(seg, [
      ...segments.flatMap((s) => [s.brick, s.component]),
      gauge.callId ? `call:${gauge.callId}` : null,
    ]);
    selectOnActivate(seg, `gauge:${item.group}`, seg.title);
    bar.appendChild(seg);
    if (item.group === focusedGroup) quietFocus(seg);
  }
  renderGaugeLegend(p.breakdown);
  const free = el("span", "gauge-free");
  free.style.flexGrow = String(Math.max(p.usable - p.used, 0));
  free.title = t("main.gauge.free", { tokens: Math.max(p.usable - p.used, 0) });
  bar.appendChild(free);
  threshold.hidden = p.overflow; // past 100 % the bar no longer maps to `usable`
  threshold.style.left = `${p.near_limit_ratio * 100}%`;
  threshold.title = t("main.gauge.threshold", { percent: p.near_limit_ratio * 100 });
  // P7: the first tier, a second line on the track (its state is told by the session, not worked out here).
  clearMark.hidden = p.overflow || typeof p.clear_ratio !== "number";
  if (!clearMark.hidden) {
    clearMark.style.left = `${p.clear_ratio * 100}%`;
    clearMark.title = t("main.gauge.clear_mark", { percent: Math.round(p.clear_ratio * 100) });
  }

  let text = t("main.gauge.figures", { approx: approxTotal(p), used: p.used, usable: p.usable, percent: p.percent });
  if (p.overflow) text = `${text} · ${t("main.gauge.overflow")}`;
  else if (p.near_limit) text = `${text} · ${t("main.gauge.near_limit", { percent: p.percent })}`;
  else if (p.gauge_tier === "clear") {
    // P7: the removal is promised only when « Compacter ▾ » offers it (the session's plan).
    const clearing = (store.compactionState?.choices || []).find((c) => c.strategy === "clear_tool_results");
    const key = clearing?.available ? "main.gauge.tier_clear" : "main.gauge.tier_clear_bare";
    text = `${text} · ${t(key, { percent: Math.round(p.clear_ratio * 100) })}`;
  }
  if (p.uncertain_text) text += ` · ${p.uncertain_text}`;
  if (gauge.preview) text += ` · ${t("main.gauge.next_turn")}`;
  writeGaugeFigures(figures, text);
  if (p.overflow || p.near_limit) prependPicto(figures, "warn"); // C6: the sign, the words stay
  else if (p.gauge_tier === "clear") prependPicto(figures, "info"); // P7: first tier, sign and words
  figures.title = text; // story 33: cut on a narrow window, whole in the tooltip
  root.title = t("main.gauge.title", { window: p.window, reserve: p.reserve, usable: p.usable });
}

// V1.3 story 2 (CAP-2): the last call's cache beside the context bar. Formatting only (AD-1):
// the widths are the received token counts, a `null` cell is never drawn nor said as 0.
// `cache_origin` tells what a `null` means: provider, « not declared »; local, « not
// applicable » for the uncached part, « not measured » for the others. A cause comes from
// `prefix_not_reused.cause` (every `PrefixCause` has its text; an unknown value is shown as is).
function cacheCellMissing(origin, cell, tokens) {
  if (tokens !== null && tokens !== undefined) return null;
  if (origin === "provider") return t("main.cache_gauge.not_declared");
  return t(cell === "uncached" ? "main.cache_gauge.not_applicable" : "main.cache_gauge.not_measured");
}

function cacheGaugeDescription(p, cause) {
  const origin = p.cache_origin;
  const cells = [
    ["read", p.cache_read_tokens],
    ["write", p.cache_write_tokens],
    ["uncached", p.cache_uncached_tokens],
  ];
  const parts = cells.map(([cell, tokens]) => {
    const missing = cacheCellMissing(origin, cell, tokens);
    const name = t(`main.cache_gauge.${cell}`, { tokens: "" }).trim();
    if (missing) return t("main.cache_gauge.pair", { name, value: missing });
    const hour = p.cache_write_1h_tokens;
    if (cell === "write" && hour !== null && hour !== undefined) {
      return t("main.cache_gauge.write_1h", { tokens, tokens_1h: hour });
    }
    return t(`main.cache_gauge.${cell}`, { tokens });
  });
  const lines = [t("main.cache_gauge.pair", { name: t("main.cache_gauge.label"), value: parts.join(" · ") })];
  if (cause) {
    const named = PREFIX_CAUSES[cause] ?? t("main.cache_gauge.cause_unknown", { cause });
    lines.push(t("main.cache_gauge.cause", { cause: named }));
  }
  if (origin === "local") lines.push(t("main.cache_gauge.local_note"));
  return lines.join(". ");
}

function renderCacheGauge() {
  const root = document.getElementById("cache-gauge");
  const entry = store.cacheGauge;
  const p = entry?.payload;
  // Hidden until a call carries a measure (a trace from before the batch has no origin).
  if (!p || !p.cache_origin) {
    root.hidden = true;
    return;
  }
  root.hidden = false;
  const bar = document.getElementById("cache-gauge-bar");
  bar.replaceChildren();
  const cells = [
    ["read", p.cache_read_tokens],
    ["write", p.cache_write_tokens],
    ["uncached", p.cache_uncached_tokens],
  ];
  let total = 0;
  for (const [cell, tokens] of cells) {
    if (typeof tokens !== "number" || tokens <= 0) continue;
    total += tokens;
    const seg = el("span", `cache-seg cache-seg-${cell}`);
    seg.style.flexGrow = String(tokens);
    seg.dataset.cell = cell;
    bar.appendChild(seg);
  }
  if (total === 0) bar.appendChild(el("span", "cache-seg cache-seg-none"));
  const read = p.cache_read_tokens;
  const known = typeof read === "number" && total > 0;
  let shortText = known
    ? t("main.cache_gauge.short", { percent: Math.round((read / total) * 100) })
    : t(p.cache_origin === "local" ? "main.cache_gauge.short_not_measured" : "main.cache_gauge.short_none");
  // P7: the tokens the engine read again after the prefix changed (none when the new ids end in its cache).
  if (entry.cause && entry.again > 0) shortText += ` · ${t("main.orch.rows.again_tokens", { count: entry.again })}`;
  document.getElementById("cache-gauge-text").textContent = shortText;
  const description = cacheGaugeDescription(p, entry.cause);
  root.title = description;
  root.setAttribute("aria-label", description);
  root.dataset.read = typeof read === "number" ? String(read) : "";
  root.dataset.cause = entry.cause || "";
}

// Story 33: the disciplines present in the gauge, prompt, context, harness, then the neutral
// one; names only, no tokens per discipline (the total stays in the figures).
let renderedGaugeLegend = null;
function renderGaugeLegend(breakdown) {
  const present = new Set(breakdown.map((item) => item.discipline || "neutral"));
  const items = disciplines().filter(([d]) => present.has(d));
  if (present.has("neutral")) items.push(["neutral", DISCIPLINE_NAMES.neutral]);
  const key = items.map(([d]) => d).join(",");
  if (key === renderedGaugeLegend) return;
  renderedGaugeLegend = key;
  const legend = document.getElementById("gauge-legend");
  legend.replaceChildren(...disciplineLegend("", items).children);
}

// AD-4: « ≈ » on an estimate; the total loses it once it comes from the API.
const approx = (estimated) => (estimated ? "≈ " : "");
const approxTotal = (p) =>
  approx(p.usage_source !== "api" && (p.segments ?? []).some((s) => s.estimated));

// FinOps: « Coût estimé : entrée … $ · sortie … $ » (a call), « coût estimé entrée … $ ·
// sortie … $ » (a turn's head), from the cost fields; always said to be an estimate.
function costText(cost, label = t("main.cost.call_label")) {
  const guess = approx(cost.cost_source === "estimate");
  return t("main.cost.text", { label, input: `${guess}${usd(cost.cost_in_usd)}`, output: `${guess}${usd(cost.cost_out_usd)}` });
}

// GreenOps: « 0,11 Wh · 0,046 g CO₂e » on one line, for the technical journal only (elsewhere:
// the call table), a range when EcoLogits gives one; from the footprint fields.
function footprintText(p) {
  return `${energyText(p.energy_wh_min, p.energy_wh_max)} · ${carbonText(p.gco2e_min, p.gco2e_max)}`;
}

// U5: a turn's electricity and carbon in its head, apart, « (partiel) » when some of its calls
// have no measure; « non mesuré » when none has one.
function turnFootprint(p, kind) {
  if (!p) return null;
  const known = measured(p);
  if (!known && kind === "energy") return null; // said once, beside the carbon's pictogram
  const [low, high] = kind === "energy" ? [p.energy_wh_min, p.energy_wh_max] : [p.gco2e_min, p.gco2e_max];
  let value = known ? (kind === "energy" ? energyText : carbonText)(low, high) : t("common.footprint.not_measured");
  if (known && p.unmeasured_calls) value = t("common.footprint.partial", { value });
  return t(`main.footprint.turn_${kind}`, { value });
}

// GreenOps: why a call has no footprint (the command to install CodeCarbon included), the
// method and its limits in its tooltip; `null` for a measured call or one that says nothing
// of it.
function footprintNode(ended) {
  if (measured(ended ?? {}) || (ended?.energy_wh_min == null && !ended?.impact_note_text)) return null;
  const node = el("div", "token-counter footprint is-unavailable", t("main.footprint.unavailable"));
  if (ended.impact_note_text) node.title = ended.impact_note_text;
  if (ended.impact_install !== "greenops") return node;
  const wrap = el("div", "footprint-install");
  const slot = el("div", "install-slot");
  slot.dataset.installSlot = "";
  wrap.append(node, slot);
  return wrap;
}

// V5: a call's figures, or a whole delegation's, in the common table: the tokens read and
// written, then U5's rows (the water only when given). `measure`: the session's payload;
// `read` and `written`: texts, `null` when not measured. The cost's input and output parts are
// written under it (a tooltip alone is out of reach of the keyboard, of touch and of a room);
// the footprint's method stays in its rows' tooltips.
function figuresTable(measure, { read, written }) {
  const rows = [
    { kind: "read", icon: "scroll", label: t("main.orch.call.read_label"), values: [read] },
    { kind: "written", icon: "pencil", label: t("main.orch.call.written_label"), values: [written] },
    ...footprintRows([measure]).filter((row) => row.kind !== "water" || row.values[0]),
  ];
  const table = footprintTable({ columns: [{}], rows });
  for (const row of table.rows) {
    if (row.dataset.kind === "cost" && measure.cost_in_usd != null) {
      const guess = approx(measure.cost_source === "estimate");
      row.cells[1].append(
        el("span", "call-cost-part", t("main.cost.input_part", { amount: `${guess}${usd(measure.cost_in_usd)}` })),
        el("span", "call-cost-part", t("main.cost.output_part", { amount: `${guess}${usd(measure.cost_out_usd)}` }))
      );
    }
    if (["energy", "carbon", "water"].includes(row.dataset.kind) && measure.impact_note_text) row.title = measure.impact_note_text;
  }
  const node = el("div", "call-figures");
  node.append(table);
  return node;
}

// FinOps (CAP-7, disclosure-row): the cloud cache's own line, « Cache de prompt : 10 240
// tokens relus · 0,0276 $ économisés », absent when this call read or wrote no cache. The
// calc unfolds on place (native `<details>`, same pattern as `compressionBody`'s before/after).
function cacheNode(ended) {
  if (ended?.cache_saved_usd == null) return null;
  // « ≈ »: an estimated usage, or a cached part without a declared price (billed at the input one).
  const guess = approx(ended.cost_source === "estimate" || ended.cache_priced === false);
  const net = ended.cache_saved_usd;
  const read = fmt(ended.cache_read_tokens);
  // The signed net (a write costs, a read saves); never a saving the declared prices do not give.
  const line =
    ended.cache_priced === false
      ? t("main.orch.cache.unpriced", { read })
      : net < 0
        ? t("main.orch.cache.cost", { read, cost: `${guess}${usd(-net)}` })
        : t("main.orch.cache.line", { read, saved: `${guess}${usd(net)}` });
  const node = el("details", "token-counter saving disclosure-row");
  const kv = el("dl", "kv");
  kv.append(
    el("dt", "", t("main.orch.cache.full")),
    el("dd", "", `${guess}${usd(ended.cache_full_usd)}`),
    el("dt", "", t("main.orch.cache.paid")),
    el("dd", "", `${guess}${usd(ended.cost_in_usd)}`),
    el("dt", "", t("main.orch.cache.write")),
    el(
      "dd",
      "",
      ended.cache_write_tokens
        ? t("main.orch.cache.write_tokens", { tokens: fmt(ended.cache_write_tokens), cost: `${guess}${usd(ended.cache_write_usd)}` })
        : t("main.orch.cache.write_none")
    ),
    el("dt", "", t("main.orch.cache.source")),
    el("dd", "code", ended.cache_source ?? "usage.prompt_tokens_details.cached_tokens")
  );
  node.append(el("summary", "", line), kv);
  return node;
}

// V5: a delegation's own figures (its calls alone, already inside the turn's total: never
// added to it) in the common table. The hosting, the « ≈ » on the tokens and an unpriced model
// are read from its calls; a figure not measured says « non mesuré ».
function subFigures(turn, step) {
  const done = step.sub.ended;
  const calls = step.sub.steps.filter((s) => s.type === "call" && s.ended).map((s) => s.ended);
  const guess = approx(calls.some((c) => c.usage_source === "estimate"));
  const tokens = (n) => (n == null ? null : t("main.orch.call.tokens", { tokens: `${guess}${fmt(n)}` }));
  const measure = {
    ...done,
    hosting: calls.find((c) => c.hosting)?.hosting ?? step.sub.model?.hosting,
    unpriced: calls.some((c) => c.unpriced),
    price_unknown: calls.some((c) => c.price_unknown),
  };
  return figuresTable(measure, { read: tokens(done.input_tokens), written: tokens(done.output_tokens) });
}

// FinOps (CAP-7, disclosure-row): the local KV-cache's own line, « Cache KV :
// 1 820 tokens repris sans recalcul · environ 21 s évitées », absent when the server sent no
// `timings` (an older llama-server, or no engine access at all: Ollama, the in-process one).
// Its three figures are the call's first generation's: `prompt_tokens` is that generation's
// prompt, `cache_n` its reused part, the rest what it recomputed; no time without the rate
// (a prompt almost wholly reused gives none worth reading).
function kvCacheNode(ended) {
  if (ended?.kv_cache_tokens == null) return null;
  const reused = ended.kv_cache_tokens;
  const pps = ended.kv_prompt_per_second;
  const recalculated = Math.max(0, ended.prompt_tokens - reused);
  const node = el("details", "token-counter saving disclosure-row");
  node.open = true; // flux 3: arrives déplié (sa seule ligne nouvelle, la saving la plus utile)
  const kv = el("dl", "kv");
  const rate = pps ? fmt(Math.round(pps)) : null;
  const value = (key, tokens) =>
    rate
      ? t(key, { tokens: fmt(tokens), rate, time: seconds(Math.round((tokens / pps) * 1000)) })
      : t("main.orch.kv.tokens_value", { tokens: fmt(tokens) });
  kv.append(
    el("dt", "", t("main.orch.kv.recalculated")),
    el("dd", "", value("main.orch.kv.recalculated_value", recalculated)),
    el("dt", "", t("main.orch.kv.without_cache")),
    el("dd", "", value("main.orch.kv.without_cache_value", ended.prompt_tokens)),
    el("dt", "", t("main.orch.kv.source")),
    el("dd", "code", rate ? `timings.cache_n = ${reused} · timings.prompt_per_second = ${rate}` : `timings.cache_n = ${reused}`)
  );
  node.append(
    el(
      "summary",
      "",
      rate
        ? t("main.orch.kv.line", { reused: fmt(reused), saved: seconds(Math.round((reused / pps) * 1000)) })
        : t("main.orch.kv.line_no_rate", { reused: fmt(reused) })
    ),
    kv
  );
  return node;
}

// U4: the bar's one model button (EXPERIENCE.md model-indicator, model-picker): a pictogram, the
// active model's name and « ▾ »; a network model says « Réseau » in words. The active model is
// named here whatever the menu lists. Whole in the tooltip and the accessible name.
function renderModelIndicator() {
  renderModelPicker();
  const button = document.getElementById("model-picker");
  const model = store.activeModel;
  const key = JSON.stringify(model ?? null);
  if (button.dataset.key === key) return;
  button.dataset.key = key;
  const network = model?.hosting === "network";
  button.classList.toggle("is-network", network);
  const label = button.querySelector(".model-picker-label");
  const name = el("span", "model-picker-name", model?.label ?? t("main.model.picker_head"));
  label.title = modelPickerTitle(); // said during a turn too, when the button's own gives way (D1)
  if (!model) {
    label.replaceChildren(name);
    button.removeAttribute("aria-label");
    return;
  }
  const host = el("span", network ? "model-picker-host hosting-tag-network" : "model-picker-host");
  host.append(network ? t("main.model.network") : picto("monitor"));
  label.replaceChildren(host, name);
  button.setAttribute(
    "aria-label",
    t("main.model.active_label", {
      hosting: t(network ? "main.model.network" : "main.hosting.local"),
      model: model.provider ? `${model.label} (${model.provider})` : model.label,
    })
  );
}

// The name whole, where the model runs (the cloud warning for a network one), what a click does.
function modelPickerTitle() {
  const model = store.activeModel;
  if (!model) return t("main.model.picker_title");
  const where =
    model.kind === "server" // story 18: a local server's model
      ? t("main.model.served_title", { provider: model.provider, url: model.server_url })
      : model.warning_text ?? t("main.model.local_title");
  return [model.label, where, t("main.model.picker_title")].join("\n");
}

// ---------- story 17: model picker (EXPERIENCE.md model-picker), hot switch ----------

const modelKey = (model) => (model ? `${model.kind ?? ""}:${model.ref ?? model.id}` : "");

let modelListTimer = null;
function scheduleModelList() {
  clearTimeout(modelListTimer);
  modelListTimer = setTimeout(loadModelList, 150);
}

// The last diagnostic's list: no new discovery nor probe at the menu's opening. A failed
// fetch keeps the last list and tries again a few seconds later.
let modelListRetry = null;
async function loadModelList() {
  clearTimeout(modelListRetry);
  try {
    const response = await fetch("/api/diagnostic");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    store.modelList = await response.json();
  } catch {
    modelListRetry = setTimeout(loadModelList, 5000);
  }
  renderModelPicker();
}

// T5: the button and its list are model-menu.js's; here, what it reads and what a choice does.
let modelMenu = null;
let menuList = null; // the last list laid out, and its entries
let menuEntries = [];

// Why the menu cannot be used now, else `null` (class (b): between two turns only).
function modelMenuBlocked() {
  const state = store.sessionState?.state;
  if (state === "model_load") return t("main.model.menu.loading");
  if (state !== "idle") return t("common.unavailable_outside_turn");
  return store.modelList ? null : t("main.model.list_unavailable");
}

function initModelMenu() {
  modelMenu = createModelMenu({
    button: document.getElementById("model-picker"),
    panel: document.getElementById("model-menu"),
    read: () => {
      if (menuList !== store.modelList) {
        menuList = store.modelList;
        menuEntries = modelEntries(menuList);
      }
      return {
        entries: menuEntries,
        active: modelKey(store.activeModel),
        blocked: modelMenuBlocked(),
        title: modelPickerTitle(),
      };
    },
    onOpen: loadModelList,
    // A cloud model is only chosen behind its warning: nothing is sent before the agreement.
    onPick: ({ kind, ref }) => {
      if (kind === "cloud") openCloudWarning(store.modelList?.cloud?.models?.find((m) => m.id === ref));
      else selectModel({ kind, ref }); // a file, or a served model (story 18)
    },
    onActive: ({ name }) => {
      store.topStatus = t("main.model.menu.already_active", { model: name });
      render();
    },
    // The Models page, on the card and the field of this key.
    onKey: ({ ref, providerId }) => {
      const card = providerId ? `provider:${providerId}` : `card:cloud:${ref}`;
      window.location.href = `/diagnostic#cle=${encodeURIComponent(card)}`;
    },
  });
}

function renderModelPicker() {
  modelMenu?.render();
}

async function selectModel(body) {
  store.topStatus = store.subStatus = null;
  try {
    const response = await postIntention("/api/intentions/select_model", body);
    const answer = await response.json().catch(() => ({}));
    if (!response.ok) store.topStatus = answer.detail || t("main.model.switch_refused");
    else if (!answer.switching) store.topStatus = answer.message_text ?? null; // « … est déjà actif. »
  } catch (error) {
    store.topStatus = t("main.request_failed", { error: error.message });
  }
  render();
}

// EXPERIENCE.md cloud-warning: in the page, texts from `/api/diagnostic`; nothing changes
// before « Utiliser ce modèle ».
let warningModel = null;

// E3: a pictogram, decorative: hidden from screen readers, which read the text beside it.
function cloudWarningIcon(icon) {
  const mark = el("span", "cloud-warning-icon");
  if (icon) mark.appendChild(picto(icon));
  mark.setAttribute("aria-hidden", "true");
  return mark;
}

function cloudWarningPoint(icon, text) {
  const li = el("li", "cloud-warning-point");
  li.append(cloudWarningIcon(icon), el("span", "cloud-warning-text", text));
  return li;
}

// E3: the provider's facts, one row each, read « libellé, valeur » (`<th scope="row">`).
function cloudWarningTable(rows) {
  const body = el("tbody");
  for (const row of rows) {
    const tr = el("tr");
    tr.dataset.row = row.key;
    const th = el("th");
    th.scope = "row";
    th.append(cloudWarningIcon(row.icon), document.createTextNode(row.label_text));
    tr.append(th, el("td", "", row.value_text));
    body.append(tr);
  }
  const table = el("table", "cloud-warning-table");
  table.append(body);
  return table;
}

function openCloudWarning(model) {
  if (!model?.warning) {
    // Without its warning text, a cloud model cannot be confirmed, hence not chosen (AD-21).
    store.topStatus = model ? t("main.model.warning_unavailable") : t("main.model.gone");
    render();
    return;
  }
  warningModel = model;
  const w = model.warning;
  setText(document.getElementById("cloud-warning-title"), w.title_text);
  // E3: three points, each with its pictogram; the provider's facts in a table.
  const icons = w.icons ?? {};
  const provider = cloudWarningPoint(icons.provider, w.provider_heading_text ?? w.provider_text);
  if (w.provider_rows?.length) provider.append(cloudWarningTable(w.provider_rows));
  const sent = cloudWarningPoint(icons.sent, w.sent_text);
  // J10: what leaves, in figures, in the same table.
  if (w.figure_rows?.length) sent.append(cloudWarningTable(w.figure_rows));
  const points = [
    sent,
    provider,
    cloudWarningPoint(icons.unseen, w.unseen_text),
  ];
  // T10: a model declared by hand under a name the lists leave out, as on the Models page.
  if (w.catalog_text) points.push(el("li", "catalog-notice", w.catalog_text));
  document.getElementById("cloud-warning-points").replaceChildren(...points);
  setText(document.getElementById("cloud-warning-confirm"), w.confirm_text);
  setText(document.getElementById("cloud-warning-cancel"), w.cancel_text);
  document.getElementById("cloud-warning").showModal();
  document.getElementById("cloud-warning-cancel").focus(); // D2: the safe choice first
}

function bindCloudWarning() {
  const dialog = document.getElementById("cloud-warning");
  dialog.addEventListener("close", () => {
    const opener = warningModel?.opener; // J9: the focus key of the button that asked
    warningModel = null;
    (opener ? document.querySelector(`[data-focus-key="${opener}"]`) : document.getElementById("model-picker"))?.focus();
  });
  document.getElementById("cloud-warning-cancel").addEventListener("click", () => dialog.close());
  document.getElementById("cloud-warning-confirm").addEventListener("click", () => {
    const model = warningModel;
    dialog.close();
    if (model?.confirm) model.confirm(); // J9
    else if (model) selectModel({ kind: "cloud", ref: model.id, acknowledged: true });
  });
}

// The top bar and the Vue humain's stopwatch, anchored on `model_load_started.ts` (AD-1).
function modelLoadText() {
  const load = store.modelLoad;
  if (!load) return null;
  // Lot E (E4), story 24: the probe stops at once, an in-process load at the end of its step;
  // the front cannot tell which, so it only says the stop was asked.
  const stopping = load.stopRequested ? `${t("main.model.stop_requested")} · ` : "";
  const what = load.phaseLabel ?? t("main.model.loading", { model: load.model.label });
  return `${stopping}${what} ${seconds(Date.now() - load.startedAt)}`;
}

// Story 24: why « Arrêt demandé » may last, in the top bar's tooltip; `undefined` otherwise.
function modelLoadTitle() {
  return store.modelLoad?.stopRequested ? t("main.model.stop_explained") : undefined;
}

// ---------- human view: bubbles, working indicator, composer ----------

function turnNote(turn) {
  switch (turn.status) {
    case "overflow":
      return t("main.chat.note.overflow");
    case "limit":
      if (turn.limit) return turn.limit.message_text;
      if (turn.truncated?.channel === "reasoning") {
        return t("main.chat.note.cut_reasoning", { tokens: turn.truncated.max_tokens });
      }
      return t("main.chat.note.cut", { tokens: turn.truncated?.max_tokens ?? 0 });
    case "cancelled":
      return t("main.chat.note.cancelled");
    case "error":
      return t("main.chat.note.error", { errors: turn.errors.join(" ") || t("main.chat.note.interrupted") });
    default:
      return null;
  }
}

// EXPERIENCE.md reasoning-block: folded by default; the user's unfolding survives the
// 250 ms rebuilds of the panes.
function reasoningBlock(text, key, title) {
  const details = el("details", "reasoning-block");
  details.open = store.openReasoning.has(key);
  const summary = el("summary", "", title);
  summary.dataset.focusKey = `reasoning:${key}`;
  // Story 34: linked to the Raisonnement card and to the other reasoning blocks; unfolding it
  // by hand selects it too (nothing is left to the hover alone), folding it clears that.
  setLinks(details, ["reasoning"]);
  let byUser = false; // a rebuilt block opened by the code must not select
  summary.addEventListener("click", () => (byUser = true));
  details.append(summary, el("div", "reasoning-text", text));
  details.addEventListener("toggle", () => {
    if (details.open) store.openReasoning.add(key);
    else store.openReasoning.delete(key);
    if (!byUser) return;
    byUser = false;
    const id = `reasoning:${key}`;
    if (details.open) setSelection(id, ["reasoning"]);
    else if (store.selection === id) clearSelection();
  });
  return details;
}

const REASONING_STORAGE_KEY = "harness_lab.showReasoning";

function loadShowReasoning() {
  try {
    store.showReasoning = localStorage.getItem(REASONING_STORAGE_KEY) !== "0";
  } catch {
    store.showReasoning = true;
  }
  document.getElementById("show-reasoning").checked = store.showReasoning;
}

function toggleShowReasoning(event) {
  store.showReasoning = event.target.checked;
  try {
    localStorage.setItem(REASONING_STORAGE_KEY, store.showReasoning ? "1" : "0");
  } catch {
    // No storage: the choice lasts until the page is reloaded.
  }
  renderChat();
}

// H5 cards of the Vue humain, kept between renders while their state is unchanged: the
// 250 ms stopwatch would otherwise swap the buttons under the pointer and lose a click.
let approvalCards = new Map(); // approval id -> { key, node }

// Recette du 02/10: each turn's rendered answer, kept while its text is unchanged (no re-parse
// while streaming); a changed text is rendered again.
let answerNodes = new Map(); // turn id -> { text, nodes }

// The answer's Markdown as DOM nodes (never an HTML string), in a new `.bubble-text`.
function answerText(turn, kept) {
  const old = answerNodes.get(turn.id);
  const entry = old?.text === turn.text ? old : { text: turn.text, nodes: [...renderMarkdown(turn.text).childNodes] };
  kept.set(turn.id, entry);
  const div = el("div", "bubble-text is-markdown");
  div.append(...entry.nodes);
  return div;
}

// V1.4 story 4 (CAP-5): a compaction turn's bubble, « Compaction (résumé) » and the
// summary (streamed, then applied); while it runs, its working indicator; failed, its note.
function compactionBubble(turn, answers) {
  const bubble = el("div", "bubble bubble-model is-compaction");
  bubble.appendChild(pictoEl("div", "compaction-title", "note", t("main.chat.compaction_title")));
  const text = turn.summaryText ?? turn.text;
  if (text) bubble.appendChild(answerText({ ...turn, text }, answers));
  if (turn.status === null) {
    const since = turn.callStartedAt ?? turn.startedAt;
    const label = turn.stopRequested ? t("main.chat.stop_requested") : t("main.orch.rows.compaction");
    bubble.appendChild(el("div", "working-indicator", `${label}… ${seconds(Date.now() - since)}`));
  }
  const note = turn.status === "completed" ? null : turnNote(turn);
  if (note) bubble.appendChild(el("div", `bubble-note is-${turn.status}`, note));
  return bubble;
}

// V1.4 story 4: an overflow's clickable strategies (`choices`), in the Vue humain (`view`
// `chat`) and in Orchestration (`orch`); one click disables both views' buttons.
function compactChoices(turn, view) {
  const box = el("div", "compact-choices");
  box.appendChild(el("p", "label", t("main.orch.overflow.continue")));
  const used = store.compactUsed.has(turn.id);
  for (const choice of turn.overflow.choices) {
    const row = el("div", "compact-choice");
    const button = el("button", "compact-choice-button", t(`main.orch.overflow.buttons.${choice.strategy}`));
    button.type = "button";
    button.dataset.strategy = choice.strategy;
    button.dataset.focusKey = `compact:${view}:${turn.id}:${choice.strategy}`;
    markBlocked(button, used || !choice.available); // D1: focusable; its reason is written beside
    row.append(button, el("span", "compact-choice-detail", choice.detail_text));
    if (!choice.available && choice.reason_text) {
      const reason = el("span", "compact-choice-reason", choice.reason_text);
      reason.id = `compact-reason-${view}-${turn.id}-${choice.strategy}`;
      button.setAttribute("aria-describedby", reason.id);
      row.appendChild(reason);
    }
    button.addEventListener("click", () => compactFromCard(turn.id, choice.strategy));
    box.appendChild(row);
  }
  const error = store.compactErrors.get(turn.id);
  if (error) {
    const line = el("p", "compact-error", error);
    line.setAttribute("role", "alert");
    box.appendChild(line);
  }
  return box;
}

// V1.4 story 4: `POST /api/intentions/compact`; the refusal's text, or `null`.
async function postCompact(body) {
  try {
    const response = await postIntention("/api/intentions/compact", body);
    if (response.ok) return null;
    const detail = (await response.json().catch(() => ({}))).detail;
    return typeof detail === "string" ? detail : t("common.action_refused");
  } catch {
    return t("main.chat.compact_no_answer");
  }
}

async function compactFromCard(turnId, strategy) {
  store.compactUsed.add(turnId);
  store.compactErrors.delete(turnId);
  if (strategy === "compaction") store.compactPending = turnId;
  render();
  const refused = await postCompact({ strategy, resend_turn_id: turnId });
  if (refused) {
    if (store.compactPending === turnId) store.compactPending = null;
    store.compactUsed.delete(turnId);
    store.compactErrors.set(turnId, refused);
  }
  render();
}

// V1.4 story 4: « Compacter ▾ » and its menu, from `compaction_state` and the session's state.
function renderCompactMenu(state) {
  const toggle = document.getElementById("compact-conversation");
  const panel = document.getElementById("compact-menu-panel");
  const brick = (store.bricks?.bricks || []).find((b) => b.id === "short_memory");
  let reason = null;
  if (state?.state !== "idle") reason = state?.reason_text || t("main.chat.compact_disabled.turn");
  else if (!(brick?.wanted && brick?.available)) reason = t("main.chat.compact_disabled.short_memory");
  else if (shownTurns().length === 0) reason = t("main.chat.compact_disabled.empty");
  setUnavailable(toggle, reason, { after: document.getElementById("compact-menu") });
  if (reason && !panel.hidden) setCompactMenu(false);
  const choices = store.compactionState?.choices || [];
  for (const item of panel.querySelectorAll(".compact-menu-item[data-strategy]")) {
    const choice = choices.find((c) => c.strategy === item.dataset.strategy);
    const keep = choice?.kept ?? 0;
    const text = t(`main.chat.compact_menu.${item.dataset.strategy}`, { keep: String(keep) });
    setText(item.querySelector(".compact-menu-text"), text);
    const gainNode = item.querySelector(".compact-menu-gain"); // P7: the estimate sent by the session
    if (gainNode) {
      const gain = choice?.available ? t("main.chat.compact_menu.clear_gain", { tokens: choice.saved_tokens ?? 0 }) : "";
      setText(gainNode, gain);
      gainNode.hidden = !gain;
    }
    const why = choice && !choice.available ? choice.reason_text : null;
    item.setAttribute("aria-disabled", String(!choice || !choice.available)); // D1: stays focusable, the reason is written under it
    item.dataset.d1 = "";
    setText(item.querySelector(".compact-menu-reason"), why ?? "");
    item.querySelector(".compact-menu-reason").hidden = !why;
  }
  // P7: the automatic clearing (the short memory's option), under the strategies.
  const auto = (brick?.options || []).find((o) => o.id === "short_memory.auto_clear");
  const autoItem = document.getElementById("compact-auto-clear");
  autoItem.hidden = !auto;
  if (auto) {
    autoItem.setAttribute("aria-pressed", String(auto.enabled)); // a toggle button, like the group's other buttons
    setText(autoItem.querySelector(".compact-menu-text"), auto.label_text + " : " + t(auto.enabled ? "main.chat.compact_menu.auto_on" : "main.chat.compact_menu.auto_off"));
    const autoWhy = brick?.wanted && brick?.available ? null : t("main.chat.compact_disabled.short_memory");
    autoItem.setAttribute("aria-disabled", String(Boolean(autoWhy)));
    setText(autoItem.querySelector(".compact-menu-reason"), autoWhy ?? "");
    autoItem.querySelector(".compact-menu-reason").hidden = !autoWhy;
  }
  const error = document.getElementById("compact-menu-error");
  setText(error, store.compactMenuError ?? "");
  error.hidden = !store.compactMenuError;
}

function setCompactMenu(open) {
  const toggle = document.getElementById("compact-conversation");
  document.getElementById("compact-menu-panel").hidden = !open;
  toggle.setAttribute("aria-expanded", String(open));
  if (open) store.compactMenuError = null;
}

// Lot C (C1): the secondary actions of the Vue humain sit in a « ⋯ » menu, over the page (a
// popover in the top layer: the pane clips what leaves it, and the menu may cover the schema).
// « Compacter ▾ » opens its two strategies inside the menu, not as a panel of its own.
function setMoreMenu(open) {
  const toggle = document.getElementById("more-actions");
  const panel = document.getElementById("more-menu-panel");
  if (open === panel.matches(":popover-open")) return;
  if (open) {
    const box = toggle.getBoundingClientRect();
    panel.style.top = `${Math.round(box.bottom + 4)}px`;
    panel.style.right = `${Math.max(8, Math.round(window.innerWidth - box.right))}px`;
    panel.showPopover();
    announceFloating("more-menu"); // D3: one floating panel at a time
  } else {
    panel.hidePopover();
    setCompactMenu(false);
  }
  toggle.setAttribute("aria-expanded", String(open));
}

async function compactFromMenu(strategy) {
  setMoreMenu(false);
  document.getElementById("more-actions").focus();
  const error = await postCompact({ strategy });
  if (error) {
    setMoreMenu(true);
    setCompactMenu(true); // clears the previous error: the new one is set after it
    document.getElementById("compact-conversation").focus();
  }
  store.compactMenuError = error;
  render();
}

function initCompactMenu() {
  const toggle = document.getElementById("compact-conversation");
  const panel = document.getElementById("compact-menu-panel");
  toggle.addEventListener("click", () => {
    setCompactMenu(panel.hidden);
    if (!panel.hidden) panel.querySelector('.compact-menu-item:not([aria-disabled="true"])')?.focus();
  });
  for (const item of panel.querySelectorAll(".compact-menu-item[data-strategy]")) {
    item.addEventListener("click", () => compactFromMenu(item.dataset.strategy));
  }
  document.getElementById("compact-auto-clear").addEventListener("click", (event) => {
    if (event.currentTarget.getAttribute("aria-disabled") === "true") return;
    const on = event.currentTarget.getAttribute("aria-pressed") === "true";
    setOption("short_memory", "short_memory.auto_clear", !on); // P7: the same route as the card
  });
}

// Lot C (C1): the « ⋯ » menu. Arrows up and down, Home and End walk its controls (the ones
// that are only « unavailable » stay reachable, D1); Escape closes it and gives the focus back
// to « ⋯ »; Tab leaves it; a click elsewhere closes it; a command closes it once triggered.
function initMoreMenu() {
  const toggle = document.getElementById("more-actions");
  const panel = document.getElementById("more-menu-panel");
  toggle.addEventListener("click", () => {
    const open = !panel.matches(":popover-open");
    setMoreMenu(open);
    if (open) focusablesIn(panel)[0]?.focus();
  });
  closeWhenOtherOpens("more-menu", () => setMoreMenu(false));
  document.addEventListener("click", (event) => {
    if (!event.target.closest("#more-menu-panel, #more-actions")) setMoreMenu(false);
  });
  window.addEventListener("resize", () => setMoreMenu(false));
  for (const id of ["replay-last", "clear-cache", "memo-download"]) {
    document.getElementById(id).addEventListener("click", () => {
      setMoreMenu(false);
      toggle.focus();
    });
  }
  const onKey = (event) => {
    if (!panel.matches(":popover-open")) return;
    if (event.key === "Escape") {
      event.stopPropagation();
      event.preventDefault();
      setMoreMenu(false);
      toggle.focus();
    } else if (event.key === "Tab") {
      setMoreMenu(false);
      toggle.focus(); // the default move then goes on from the button
    } else if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key) && event.target !== toggle) {
      const nodes = focusablesIn(panel);
      if (!nodes.length) return;
      const at = nodes.indexOf(document.activeElement);
      let next;
      if (event.key === "Home") next = 0;
      else if (event.key === "End") next = nodes.length - 1;
      else if (event.key === "ArrowDown") next = at < 0 ? 0 : (at + 1) % nodes.length;
      else next = at <= 0 ? nodes.length - 1 : at - 1;
      event.preventDefault();
      nodes[next].focus();
    }
  };
  panel.addEventListener("keydown", onKey);
  toggle.addEventListener("keydown", onKey);
}

// Lot A (A2): before the first turn and without a scenario, the Vue humain opens on a card
// « Commencez ici · Module 1 · … » (in the page, never a modal): a button launches the first
// scenario of the program, a link closes the card. It goes with the first turn or the first
// scenario. « Explorer librement » is a display choice kept for the browser tab
// (sessionStorage): a reload or a language change keeps it, « Réinitialiser » offers the card again.
const WELCOME_CLOSED_KEY = "harness-lab.welcome-closed";

function welcomeClosed() {
  try {
    return sessionStorage.getItem(WELCOME_CLOSED_KEY) === "1";
  } catch {
    return false;
  }
}

function setWelcomeClosed(closed) {
  try {
    if (closed) sessionStorage.setItem(WELCOME_CLOSED_KEY, "1");
    else sessionStorage.removeItem(WELCOME_CLOSED_KEY);
  } catch {
    // storage unavailable: the card simply comes back on the next load
  }
}

// The first scenario of the program and its module's number (1-based), or null.
function welcomeScenario() {
  const modules = store.scenarios?.program?.modules ?? [];
  const index = modules.findIndex((m) => m.scenarios.length > 0);
  return index < 0 ? null : { scenario: modules[index].scenarios[0], n: String(index + 1) };
}

function welcomeShown() {
  // Before the first turn since the last reset (a cleared conversation is no first launch).
  if (welcomeClosed() || store.scenarios?.active || shownTurns().length > 0 || cleared()) return false;
  return Boolean(welcomeScenario());
}

function welcomeCard() {
  if (!welcomeShown()) return null;
  const { scenario, n } = welcomeScenario();
  const title = t("main.welcome_title", { n, title: scenario.title_text });
  const card = el("section", "welcome-card");
  card.setAttribute("aria-label", title);
  const start = el("button", "primary welcome-start", t("main.welcome_start"));
  start.type = "button";
  start.dataset.focusKey = "welcome:start";
  start.disabled = store.sessionState?.state !== "idle";
  // Outside a rest, the reason is written under the conversation (#composer-reason).
  if (start.disabled) start.setAttribute("aria-describedby", "composer-reason");
  start.addEventListener("click", () =>
    scenarioIntention("/api/intentions/scenario", { scenario_id: scenario.id }, t("main.scenario.no_answer"))
  );
  const explore = el("button", "welcome-explore", t("main.welcome_explore"));
  explore.type = "button";
  explore.dataset.focusKey = "welcome:explore";
  explore.addEventListener("click", () => {
    setWelcomeClosed(true);
    render();
    const input = document.getElementById("composer-input");
    (input.disabled ? document.getElementById("scenario-picker") : input).focus();
  });
  card.append(
    el("h3", "welcome-title", title),
    el("p", "welcome-text", t("main.welcome_text")),
    el("div", "welcome-actions")
  );
  // F7: the optional primer, a link to the LLM workshop (its path opens in « Essentiel » mode).
  const primer = el("a", "welcome-explore welcome-primer", t("main.welcome_primer"));
  primer.href = "/llm#parcours";
  primer.dataset.focusKey = "welcome:primer";
  card.lastChild.append(start, explore, primer);
  return card;
}

function renderChat() {
  const chat = document.getElementById("chat");
  const followTail = chat.scrollHeight - chat.scrollTop - chat.clientHeight < 40;
  // The rebuild could drop keyboard focus: note it, restore it on the new element.
  const focusKey = chat.contains(document.activeElement) ? document.activeElement.dataset.focusKey : null;
  const nodes = [];
  const cards = new Map();
  const answers = new Map();
  const turns = shownTurns();
  if (turns.length === 0) {
    const card = welcomeCard();
    if (card) nodes.push(card);
    nodes.push(emptyNote(cleared() ? clearedText() : t("main.welcome_human_empty")));
  }
  let shownBefore = null;
  for (const turn of turns) {
    // V1.4 story 4: the marker of a strategy in place of the first exchange it removed; the
    // removed exchanges, and a compaction placed by its marker, are not shown again.
    const marker = store.compactMarkers.get(turn.id);
    if (marker) {
      const owner = marker.turnId && store.turns.find((t) => t.id === marker.turnId);
      if (owner && !store.compactedOut.has(owner.id)) nodes.push(compactionBubble(owner, answers));
      else if (!owner) nodes.push(el("div", "compact-marker", marker.text));
    }
    if (store.compactedOut.has(turn.id)) continue;
    if (turn.kind === "compaction") {
      if (turn.summaryText === null) nodes.push(compactionBubble(turn, answers));
      continue;
    }
    // Story 17: « Modèle : … » above the first turn shown, then above each turn played by
    // another model than the turn shown before it.
    if (turn.model && modelKey(shownBefore?.model) !== modelKey(turn.model)) {
      nodes.push(el("div", "model-switch-line", t("main.chat.model_line", { model: turn.model.label })));
    }
    shownBefore = turn;
    const user = el("div", "bubble bubble-user", turn.message);
    const origin = turn.replayOf && store.turns.find((t) => t.id === turn.replayOf);
    if (origin) {
      // Story 9b: the replayed turn opens the comparison with its origin.
      const badge = el("button", "replay-badge", t("main.chat.replay_badge"));
      badge.type = "button";
      badge.setAttribute("aria-label", t("main.chat.replay_label", { turn: turnNameLower(origin) }));
      badge.dataset.focusKey = `replay:${turn.id}`;
      badge.addEventListener("click", () => openCompare(origin.id, turn.id));
      user.prepend(badge);
    }
    if (turn.attachments.length) user.append(attachmentLabels(turn.attachments)); // S35
    if (turn.caseId) nodes.push(caseBadge(turn.caseId)); // V1.5 story 4: « Cas : titre »
    nodes.push(user);
    const answer = el("div", "bubble bubble-model");
    // FR-9: shown here only if « Afficher le raisonnement » is ticked; Contexte LLM always.
    const reasonings = [...turn.pastReasoning, ...(turn.reasoning ? [turn.reasoning] : [])];
    if (store.showReasoning) {
      reasonings.forEach((text, i) => {
        const title = reasonings.length > 1 ? t("main.chat.reasoning_call", { n: String(i + 1) }) : t("main.chat.reasoning");
        answer.appendChild(reasoningBlock(text, `chat:${turn.id}:${i}`, title));
      });
    } else if (turn.status === null && turn.firstToken && turn.reasoning && !turn.text) {
      // The reasoning is hidden: the bubble still says the model is working.
      const since = turn.callStartedAt ?? turn.startedAt;
      answer.appendChild(el("div", "working-indicator", `${t("main.chat.reasoning_now")} ${seconds(Date.now() - since)}`));
    }
    if (turn.text) answer.appendChild(answerText(turn, answers));
    if (turn.status === null && !turn.firstToken) {
      const since = turn.callStartedAt ?? turn.startedAt;
      const label = turn.stopRequested ? t("main.chat.stop_requested") : turn.phaseLabel || t("main.chat.preparing");
      answer.appendChild(el("div", "working-indicator", `${label}… ${seconds(Date.now() - since)}`));
    } else if (turn.status === null && turn.withheld && !turn.text && !(turn.reasoning && !store.showReasoning)) {
      // Story 5: an output guardrail blocks or masks, nothing is streamed before its check.
      const since = turn.callStartedAt ?? turn.startedAt;
      answer.appendChild(el("div", "working-indicator", `${t("main.chat.guardrail_checking")} ${seconds(Date.now() - since)}`));
    }
    for (const notice of turn.notices) answer.appendChild(el("div", "bubble-note", notice));
    // Story 5 (CAP-5): verdict-banner, under the message, for every guardrail with
    // something to say (detected or failed; nothing shown when it found nothing).
    for (const step of turn.steps) {
      if (step.type === "guardrail" && step.payload.banner_text) answer.appendChild(verdictBanner(step.payload));
    }
    if (turn.status !== "error") {
      // e.g. attribution checks 4/6: the turn completed, but the harness reports it.
      for (const error of turn.errors) answer.appendChild(el("div", "bubble-note is-error", error));
    }
    const note = turnNote(turn);
    if (note) answer.appendChild(el("div", `bubble-note is-${turn.status}`, note));
    if (turn.overflow?.choices?.length && !turn.contextId) answer.appendChild(compactChoices(turn, "chat"));
    if (turn.status === "completed" && !turn.text) {
      answer.appendChild(el("div", "bubble-note", t("main.chat.empty_answer")));
    }
    const consulted = consultedTools(turn);
    if (consulted.length) answer.appendChild(consultedLine(turn, consulted));
    nodes.push(answer);
    if (turn.prediction && turn.status === "completed") nodes.push(recapNode(turn.prediction.prediction, turn.prediction.choice)); // H3
    if (canMakeCase({ kind: turn.kind, case_id: turn.caseId }, turn.status === null ? null : { status: turn.status })) {
      nodes.push(caseActions(turn)); // V1.5 story 3
    }
    // H5: the validation is the user's to give, in the thread of its turn, under the answer;
    // a sub-agent's too (story 19), though its text never shows here.
    for (const step of allSteps(turn)) {
      if (step.type !== "hook" || !step.approval) continue;
      const id = step.approval.approval_id;
      const key = JSON.stringify([
        step.resolved,
        store.sessionState?.state === "awaiting_human",
        Boolean(step.answering),
        toolLabel(step.approval.tool),
      ]);
      const kept = approvalCards.get(id);
      const card = kept?.key === key ? kept : { key, node: approvalCard(step) };
      cards.set(id, card);
      nodes.push(card.node);
    }
  }
  approvalCards = cards;
  answerNodes = answers;
  const loading = modelLoadText();
  if (loading) nodes.push(el("div", "working-indicator model-load-indicator", loading));
  const todos = todoPanel(); // P2: above the latest answer
  if (todos) {
    const at = nodes.findLastIndex((node) => node.classList.contains("bubble-model"));
    nodes.splice(at < 0 ? nodes.length : at, 0, todos);
  }
  patchChildren(chat, nodes);
  if (focusKey && !chat.contains(document.activeElement)) {
    let target = chat.querySelector(`[data-focus-key="${cssEscape(focusKey)}"]`);
    // An answered approval disables, then removes, its buttons: focus goes to its card.
    if ((!target || target.disabled) && focusKey.startsWith("approval:")) {
      const cardKey = focusKey.slice(0, focusKey.lastIndexOf(":"));
      target = chat.querySelector(`[data-focus-key="${cssEscape(cardKey)}"]`);
    }
    quietFocus(target);
  }
  if (followTail) chat.scrollTop = chat.scrollHeight;
}

// V1.5 story 3: under a finished turn, « En faire un cas » opens the case form on it.
function caseActions(turn) {
  const row = el("div", "turn-actions");
  const button = el("button", "ae-text", t("main.agent_case.form.action"));
  button.type = "button";
  button.dataset.focusKey = `agent-case:${turn.id}`;
  button.dataset.turnLabel = turnName(turn);
  button.setAttribute("aria-label", t("main.agent_case.form.action_label", { turn: turnNameLower(turn) }));
  button.addEventListener("click", () => openCaseForm(turn.id, button));
  row.appendChild(button);
  return row;
}

// D5 of 2026-10-01: the tools whose result the answer could draw on, each with its step's
// index in `turn.steps` (the key of its Orchestration line is `{turn.id}:{index}`): ended
// `ok` only (a failed, refused or still running call brought nothing). The harness's own
// tools (`load_skill`, `load_tool_doc`, `remember`) bring no information to cite; a
// delegation brings the sub-agent's answer, so it counts.
function consultedTools(turn) {
  const found = [];
  turn.steps.forEach((step, index) => {
    if (step.type !== "tool" || !step.started || step.ended?.status !== "ok") return;
    if (step.started.source === "harness" && step.started.tool !== "delegate") return;
    found.push({ step, index });
  });
  return found;
}

// « Outils consultés pendant ce tour : A, B », each name a button that opens its step.
function consultedLine(turn, consulted) {
  const line = el("p", "answer-tools");
  line.appendChild(el("span", "answer-tools-label", t("main.chat.tools_used")));
  consulted.forEach(({ step, index }, n) => {
    const name = step.started.tool === "delegate" ? t("main.orch.sub.title") : toolLabel(step.started.tool);
    const button = el("button", "answer-tool", name);
    button.type = "button";
    button.title = t("main.chat.tools_used_title", { tool: name });
    button.dataset.focusKey = `tools:${turn.id}:${index}`;
    setLinks(button, stepLinks(step));
    const reveal = () => revealStep(turn, `${turn.id}:${index}`, stepLinks(step));
    // The bubble is rebuilt at every render (a turn streaming): a mouse acts on its press, as
    // `selectOnActivate` does, before a rebuild can split the press from the release.
    button.addEventListener("pointerdown", (event) => {
      if (event.pointerType === "mouse" && event.button === 0) reveal();
    });
    button.addEventListener("click", (event) => {
      if (event.pointerType !== "mouse") reveal(); // keyboard, touch, pen
    });
    line.append(n === 0 ? " " : ", ", button);
  });
  return line;
}

// D5: the step of a turn opened in Orchestration, as a click on it does (`toggleStep`, which
// freezes the live view) and as `revealOutbound` brings it into view, then selected.
function revealStep(turn, key, links) {
  const o = store.orch;
  revealPane("orch");
  if (store.focusedPane !== null && store.focusedPane !== "orch") store.focusedPane = null;
  o.turnOpen.set(turn.id, true);
  if (o.live) {
    o.live = false;
    o.userOpen = new Set(o.current && !o.currentApart ? [o.current] : []);
  }
  o.userOpen.add(key);
  o.selected = key;
  setSelection(`step:${key}`, links); // renders: the step open, its linked elements outlined
  railNodes.get(key)?.line.scrollIntoView({ block: "nearest" });
}

function patchChildren(parent, nodes) {
  // Replace the children with `nodes` without moving a node kept in place: moving it would
  // blur it and drop a click between mousedown and mouseup.
  const keep = new Set(nodes);
  for (const child of [...parent.childNodes]) if (!keep.has(child)) child.remove();
  nodes.forEach((node, i) => {
    if (parent.childNodes[i] !== node) parent.insertBefore(node, parent.childNodes[i] ?? null);
  });
}

let shownNoMcp = ""; // S35: why « + MCP » is grey, at the last render
function renderComposer() {
  const state = store.sessionState;
  const ready = state?.state === "idle" && !state.reason_text;
  // Z9: before `/api/state` answers (another fetch may render first), the state is unknown:
  // the composer keeps the page's own, never disabled then enabled.
  if (state) {
    setFieldReady(ready);
    document.getElementById("composer-send").disabled = !ready;
  }
  // D1 (K-02): `aria-disabled` and the reason written beside each button (reasons.js); the
  // long reason of a busy session stays in « composer-reason », the short one is beside.
  const clear = document.getElementById("clear-conversation");
  const outsideTurn = state?.state !== "idle"; // class (b)
  const busyShort = t("common.unavailable_outside_turn");
  setUnavailable(clear, outsideTurn ? busyShort : null);
  // V1.3 story 3 (CAP-4): a provider's cache does not purge, so the button is grey in cloud.
  const clearCacheButton = document.getElementById("clear-cache");
  const inCloud = store.activeModel?.hosting === "network";
  setUnavailable(clearCacheButton, outsideTurn ? busyShort : inCloud ? t("main.chat.clear_cache_cloud") : null);
  renderCompactMenu(state); // V1.4 story 4
  const replay = document.getElementById("replay-last");
  // Class (b), story 9b; V1.4 story 4: nothing to replay after a strategy without a resend.
  setUnavailable(
    replay,
    outsideTurn ? busyShort : shownTurns().length === 0 || store.replayGone ? t("main.chat.nothing_to_replay") : null
  );
  const compare = document.getElementById("compare-turns");
  setUnavailable(compare, shownTurns().length < 2 ? t("main.chat.compare_needs_two") : null);
  const stop = document.getElementById("composer-stop");
  // Lot E (E4): « Arrêter » also stops a model load (the previous model comes back).
  const loading = state?.state === "model_load" && Boolean(store.modelLoad);
  // V1.5 story 4: « Arrêter » stops a case run too, between two cases included.
  stop.hidden = state?.state !== "turn" && state?.state !== "awaiting_human" && state?.state !== "agent_eval" && !loading;
  stop.disabled = loading ? Boolean(store.modelLoad.stopRequested) : Boolean(activeTurn()?.stopRequested);
  const reason = document.getElementById("composer-reason");
  const text = store.composerError || (ready ? null : state?.reason_text || t("main.chat.waiting_model"));
  reason.hidden = !text;
  reason.textContent = text || "";
  // D3 (claude-code-53): the field is linked to the reason read as a status, while there is one.
  const field = document.getElementById("composer-input");
  if (text) field.setAttribute("aria-describedby", "composer-reason");
  else field.removeAttribute("aria-describedby");
  syncMcpAttach(); // S35
  const noMcp = document.querySelector("#composer + .d1-reason")?.textContent ?? "";
  if (noMcp !== shownNoMcp) scheduleCappedStrips();
  shownNoMcp = noMcp;
  renderScenarioControls(state);
}

// ---------- scenarios and reset (story 10, FR-38, FR-39) ----------

function findScenario(id) {
  const program = store.scenarios?.program;
  if (!program || !id) return null;
  return [...program.modules.flatMap((m) => m.scenarios), ...program.transverse, ...(program.annex ?? [])].find((s) => s.id === id) ?? null;
}

let renderedProgram = null;
let renderedProgress = null;

// Lot H (H2): the progress (journey chosen, scenarios done) belongs to the learner, so to the
// browser: kept in `localStorage`, given back to the session at the page load (the session keeps
// it in memory only). Nothing is written before that hand-back, or a fresh session's empty
// progress would erase the kept one.
const PROGRESS_STORAGE_KEY = "harness_lab.progress.v1";
let progressRestored = false;

function rememberProgress(progress) {
  if (!progressRestored || !progress) return;
  try {
    localStorage.setItem(PROGRESS_STORAGE_KEY, JSON.stringify({ journey: progress.journey, done: progress.done ?? [] }));
  } catch {
    // AD-16: a browser that cannot store keeps the session's progress for this page only.
  }
}

async function restoreProgress() {
  let saved = null;
  try {
    saved = JSON.parse(localStorage.getItem(PROGRESS_STORAGE_KEY) || "null");
  } catch {
    saved = null;
  }
  const journey = typeof saved?.journey === "string" && saved.journey ? saved.journey : null;
  const done = Array.isArray(saved?.done) ? saved.done.filter((i) => typeof i === "string") : [];
  const current = store.scenarios?.progress;
  const same = current && current.journey === (journey ?? "full") && JSON.stringify([...current.done].sort()) === JSON.stringify([...done].sort());
  progressRestored = true;
  if (!journey || same) {
    rememberProgress(current);
    return;
  }
  // The session drops the ids it does not know (a content changed since) and answers with a
  // `scenario_changed`, which `rememberProgress` writes back; until then the kept one stays.
  // A plain fetch: no undo offer to end at the page load (`postIntention` would).
  progressRestored = false;
  try {
    await fetch("/api/intentions/progress", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ journey_id: journey.slice(0, 64), done: done.slice(0, 200) }),
    });
  } catch {
    // AD-16: the kept progress stays in the browser; the session goes on with its own.
  }
  progressRestored = true;
}
let renderedGuide = null;

// The scenario's instructions sit behind the « i » next to the Vue humain title, so they
// never take room from the conversation. A toggletip: the native popover opens on click
// (Escape or a click outside closes it), and a mouse resting on the « i » previews it as a
// tooltip, which a click then keeps open. UI state only, not remembered.
const INFO_HOVER_OPEN_MS = 300;
const INFO_HOVER_CLOSE_MS = 200;
let infoHoverTimer = null;
let infoOpenedByHover = false;

function setupScenarioInfo() {
  const button = document.getElementById("scenario-info");
  const popover = document.getElementById("scenario-info-popover");
  const isOpen = () => popover.matches(":popover-open");
  const later = (delay, action) => {
    clearTimeout(infoHoverTimer);
    infoHoverTimer = setTimeout(action, delay);
  };
  const leave = (event) => {
    if (event.pointerType !== "mouse") return;
    later(INFO_HOVER_CLOSE_MS, () => {
      if (infoOpenedByHover && isOpen()) popover.hidePopover();
    });
  };
  button.addEventListener("pointerenter", (event) => {
    if (event.pointerType !== "mouse" || button.hidden) return;
    later(INFO_HOVER_OPEN_MS, () => {
      if (isOpen() || button.hidden) return;
      infoOpenedByHover = true;
      popover.showPopover();
    });
  });
  button.addEventListener("pointerleave", leave);
  popover.addEventListener("pointerenter", () => clearTimeout(infoHoverTimer));
  popover.addEventListener("pointerleave", leave);
  button.addEventListener("click", (event) => {
    clearTimeout(infoHoverTimer);
    // Open as a preview: the click keeps it open instead of toggling it shut.
    if (infoOpenedByHover && isOpen()) {
      event.preventDefault();
      infoOpenedByHover = false;
    }
  });
  popover.addEventListener("toggle", (event) => {
    if (event.newState === "closed") infoOpenedByHover = false;
  });
}

// Lot H (H4): the notes of the scenario shown in the bubble, and what the bubble holds of them:
// the folded notes (E3) outside the trainer mode and the projection, a pointer to the trainer's
// window in the mode, nothing in the projection. Rebuilt only when that changes (an unfolded
// <details> stays unfolded across the page's renders).
let trainerNotes = "";
function syncTrainerNotes() {
  const slot = document.getElementById("scenario-info-trainer-slot");
  if (!slot) return;
  const kind = !trainerNotes ? "none" : store.trainerMode ? "window" : projectionOn() ? "none" : "details";
  if (slot.dataset.kind === kind) return;
  slot.dataset.kind = kind;
  slot.replaceChildren();
  if (kind === "window") {
    slot.append(el("p", "scenario-info-text scenario-info-trainer-note", t("main.h4_trainer.in_window")));
  } else if (kind === "details") {
    const notes = el("details", "scenario-info-trainer");
    notes.append(
      el("summary", "scenario-info-trainer-summary", t("main.scenario.e3_trainer_title")),
      el("p", "scenario-info-trainer-text", trainerNotes)
    );
    slot.append(notes);
  }
}

// Lot H (H4): « Mode formateur » in « ⋯ » and its « Ouvrir les notes » link, from the session's state.
function renderTrainerMode() {
  document.getElementById("trainer-mode").checked = store.trainerMode;
  document.getElementById("trainer-open").hidden = !store.trainerMode;
  syncTrainerNotes();
}

function initTrainerMode() {
  const toggle = document.getElementById("trainer-mode");
  toggle.addEventListener("change", () => guidePost("/api/intentions/trainer_mode", { enabled: toggle.checked }));
  // The notes window is named: opened again, it is the same one. A refused pop-up leaves the
  // link its ordinary behaviour (the page opens in a tab of the same name).
  const link = document.getElementById("trainer-open");
  link.addEventListener("click", (event) => {
    if (window.open(link.href, "harness_lab_trainer", "popup")) event.preventDefault();
  });
}

function renderScenarioInfo(scenario) {
  const button = document.getElementById("scenario-info");
  const popover = document.getElementById("scenario-info-popover");
  button.hidden = !scenario;
  if (!scenario) {
    if (popover.matches(":popover-open")) popover.hidePopover();
    popover.replaceChildren();
    return;
  }
  // No `title`: a native tooltip would pile up on the popover the hover already shows.
  const label = t("main.scenario.info_label", { scenario: scenario.title_text });
  button.setAttribute("aria-label", label);
  popover.replaceChildren(el("p", "scenario-info-title", scenario.title_text));
  // Lot E (E3): the instructions in three titled blocks, then the trainer's notes folded in a
  // native <details> (closed by default, opened from the keyboard through its <summary>).
  const brief = scenario.brief || {};
  const blocks = el("div", "scenario-info-brief");
  [
    ["see", "e3_see_title", brief.see_text],
    ["do", "e3_do_title", brief.do_text],
    ["remember", "e3_remember_title", brief.remember_text],
  ].forEach(([kind, titleKey, text]) => {
    if (!text) return;
    const section = el("section", `scenario-info-block scenario-info-block-${kind}`);
    section.append(
      el("h3", "scenario-info-block-title", t(`main.scenario.${titleKey}`)),
      el("p", "scenario-info-text", text)
    );
    if (kind === "do" && scenario.guide_steps?.length) {
      // H1: the « À faire » text kept whole; the tour's steps are under the prompts.
      const note = el("p", "scenario-info-text guide-info-note", t("main.h1_guide.info_note"));
      note.id = "guide-info-note";
      note.hidden = !store.guide?.enabled;
      section.append(note);
    }
    blocks.append(section);
  });
  popover.append(blocks);
  // Lot H (H4): the trainer's notes are not written in the bubble while the screen is projected,
  // nor while the trainer mode sends them to its window (`syncTrainerNotes`).
  trainerNotes = scenario.trainer_notes_text || "";
  const slot = el("div", "scenario-info-trainer-slot");
  slot.id = "scenario-info-trainer-slot";
  popover.append(slot);
  syncTrainerNotes();
  // Lot A (A4): « Pour aller plus loin », the workshop pages linked by `further_links`.
  if (scenario.further_links?.length) {
    const more = el("p", "scenario-further");
    more.id = "scenario-further";
    more.append(`${t("main.scenario.a4_further_label")} `);
    scenario.further_links.forEach((link, i) => {
      if (i) more.append(" · ");
      const anchor = el("a", "scenario-further-link", link.label_text);
      anchor.href = link.href;
      more.append(anchor);
    });
    popover.append(more);
  }
  if (scenario.id === "harness_map") {
    // V1.4-2: the map opens from the last scenario's instructions, as from the bricks panel.
    const open = el("button", "harness-map-open", t("main.harness_map.open"));
    open.type = "button";
    open.id = "scenario-harness-map";
    open.addEventListener("click", () => openHarnessMap(open));
    popover.append(open);
  }
  // A new scenario: the « i » glows once so the eye finds where its instructions went.
  button.classList.remove("is-new");
  void button.offsetWidth;
  button.classList.add("is-new");
}

// Lot A (A1): the « À faire : … » line, always visible with an active scenario, above the
// suggested prompts; the « i » keeps the detail. In projection mode CSS shows the banner at the
// head of the page instead (same text, two nodes), so nothing here depends on the mode.
function renderScenarioTodo(scenario) {
  const text = scenario?.todo_text
    ? `${t("main.scenario.scenario_todo_label")} ${scenario.todo_text}`
    : "";
  for (const id of ["scenario-todo", "scenario-todo-banner"]) {
    const node = document.getElementById(id);
    node.hidden = !text;
    node.textContent = text;
  }
}

// ---------- lot H (H1): the guided tour, without any model ----------
// The session evaluates the steps (`guide_changed`, AD-1); the page shows the last state,
// points at the element to use (`guide-target`, `aria-current="step"`) and never moves the
// focus, opens a menu or a pane by itself. The vocabulary is `session/guide.py`'s (a test
// reads both lists).
const GUIDE_TARGETS = ["chip", "send", "brick", "system_prompt_edit", "replay", "answer", "reasoning", "compare", "drawer", "option", "clear", "clear_cache", "step", "orchestration", "context", "schema", "gauge", "cache_gauge", "hooks_band", "approval", "overflow", "trifecta", "map", "spend", "page"];
const GUIDE_ACTIONS = ["fill", "send", "brick_off", "set_system_prompt", "replay", "open_reasoning", "open_compare", "brick_on", "option_on", "option_off", "try_guardrail", "clear", "clear_cache", "open_step", "open_drawer", "open_map", "open_spend", "open_page", "open_eval_compare"];
const GUIDE_FRONT_CONDITIONS = ["prompt_filled", "compare_opened", "step_opened", "drawer_opened", "map_opened", "spend_opened"];
const GUIDE_STEP_TYPES = ["tool", "tool_doc", "reinject", "call", "delegate", "rag", "rerank", "compression", "hook", "outbound"];
// Actions the session refuses outside `idle`: the button is greyed during a turn.
const GUIDE_IDLE_ACTIONS = ["send", "replay", "clear", "clear_cache", "try_guardrail"];
// The brick that offers a tool of the harness; any other tool is the tools brick's or a server's.
const GUIDE_HARNESS_TOOLS = { remember: "global_memory", load_skill: "skills", load_tool_doc: "mcp", delegate: "subagent" };

let guideDrawn = null; // the key of the line last drawn
let guideItemsFor = null; // the scenario and language whose step list is built
let guideTargetNode = null;
let guideBusy = false; // « Faire cette étape » or « Scénario suivant » under way: a second click sends nothing
let guideNavBlock = null; // why the scenario arrows are greyed outside a turn's end, else null
let guideRefused = null; // V7: the action that could not be done, its step, why, and the moment
// A refusal holds until something changes: a turn, the session's state (a model loaded since).
const guideMoment = () => JSON.stringify([store.turns.length, store.sessionState?.state, store.sessionState?.reason_text]);
let guideRefocus = null; // the scenario left by « Scénario suivant », to give the focus back

// The active scenario's tour, when the session's last state is about it; `null` otherwise.
function guideState() {
  const g = store.guide;
  const scenario = findScenario(store.scenarios?.active);
  const steps = scenario?.guide_steps;
  if (!g || !scenario || g.scenario !== scenario.id || !steps?.length || g.steps.length !== steps.length) return null;
  return { g, scenario };
}

// The line once every step is done: with no next scenario in the journey, it says so.
function guideFinished() {
  return t(scenarioTarget(1) ? "main.h1_guide.finished" : "main.h1_guide.finished_last");
}

// V7: what the current step needs and does not have, with the reason the session gives
// elsewhere (the brick's card, the schema's node): `blocks` when the step cannot be done at all
// (the brick to switch on, or that offers the tool), else the step stays to do.
function guideObstacle(step) {
  const brickWhy = (id) => {
    const brick = store.bricks?.bricks.find((b) => b.id === id);
    return brick && !brick.available ? brick.reason_text : null;
  };
  const nodeWhy = (id) => {
    const node = (store.architecture?.nodes ?? []).find((n) => n.id === id);
    return node && !node.available ? node.reason_text : null;
  };
  const [action, arg = ""] = (step.action || "").split(":");
  const [condition, tool = ""] = step.done_when.split(":");
  const blocking = [];
  // V16: a brick the step declares it needs (`needs`, never a server or an option) blocks it too.
  if (action === "brick_on") blocking.push(arg);
  if (step.needs && !step.needs.includes(".")) blocking.push(step.needs);
  if (action === "option_on") blocking.push(arg.split(".")[0]);
  const needed = [];
  if (condition === "tool_called" || condition === "tool_asked") {
    const server = tool.includes("__") ? tool.split("__")[0] : null;
    blocking.push(server ? "mcp" : (GUIDE_HARNESS_TOOLS[tool] ?? "tools"));
    needed.push(server ? `mcp.${server}` : `tools.${tool}`);
  }
  for (const id of blocking) if (brickWhy(id)) return { why: brickWhy(id), blocks: true };
  if (step.needs) needed.push(step.needs);
  const why = needed.map((id) => (id.includes(".") ? nodeWhy(id) : brickWhy(id))).find(Boolean);
  // V16: a line of Orchestration that never came, as what it needs is missing (the reranker).
  return why ? { why, blocks: action === "open_step" && !guideRow(arg) } : null;
}

// V7: what the line says and offers now. `role`: `next` (the scenario that follows), `read`,
// `do`, `replay` (the last turn went without the tool), `skip` (the step cannot be done: refused,
// or its brick is missing), `null` (the learner decides); `text` the step's sentence, `why` the
// reason beside it, in its place when the step is refused or missed.
function guideNow(state) {
  const { g, scenario } = state;
  const next = findScenario(scenarioTarget(1)) ?? null;
  if (g.current === null) return { role: next ? "next" : null, next, text: guideFinished(), why: "", finished: true };
  const step = scenario.guide_steps[g.current];
  const last = scenario.guide_steps.slice(g.current + 1).every((s) => s.optional);
  const text = scenario.do_steps_text?.[g.current] ?? "";
  const offer = (role, why = "", alone = false) => {
    const leave = last && (role === "read" || role === "skip" || step.optional) && next;
    return { role: leave ? "next" : role, next: leave ? next : null, text: alone ? "" : text, why, step };
  };
  const refused = guideRefused;
  if (refused && refused.scenario === scenario.id && refused.step === g.current && refused.moment === guideMoment())
    return offer("skip", refused.why, true);
  const obstacle = guideObstacle(step);
  // V16: one instruction only: the reason and its way out, never beside the step's sentence.
  if (obstacle?.blocks) return offer("skip", obstacle.why, true);
  if (g.steps[g.current].missed) {
    const tool = toolLabel(step.done_when.split(":")[1]);
    return offer("replay", t("main.h1_guide.missed", { tool }), true);
  }
  const why = obstacle?.why ?? "";
  if (step.action) return offer("do", why);
  if (step.done_when === "manual") return offer("read", why);
  // The learner's decision; the card it is about never came (the turn is over): no dead end.
  // V8: no card to wait for (the side of the trio to remove): the step can be passed at once.
  const [target] = step.target.split(":");
  const waited = target === "approval" || target === "overflow";
  const missing = !waited || (store.sessionState?.state === "idle" && shownTurns().length > 0 && !guideTargetElement(state));
  return offer(missing ? "skip" : null, why);
}

const guideSaid = ({ text, why }) => [text, why].filter(Boolean).join(" ");

function guideLine({ g }, now) {
  if (g.current === null) return guideFinished();
  return t("main.h1_guide.step", { n: String(g.current + 1), total: String(g.steps.length), text: guideSaid(now) });
}

// The counter of the visible line, « Étape 2 sur 3 » (« 3 étapes faites » once finished).
function guideCount({ g }) {
  const total = String(g.steps.length);
  return g.current === null ? t("main.h1_guide.count_done", { total }) : t("main.h1_guide.count", { n: String(g.current + 1), total });
}

// Calls the page makes for the tour only: never `postIntention`, which ends the « Annuler »
// offer (D2) as a change of state does.
function guidePost(path, body) {
  return fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).catch(() => null);
}

// A step's tick or « fait »: with the scenario it is about, as another one may be launched while
// the step's action is under way (the session then refuses, or it would tick that one's step).
function guideStepPost(intention, scenario, body) {
  return guidePost(`/api/intentions/${intention}`, { ...body, scenario: scenario.id });
}

// A condition only the page sees (`GUIDE_FRONT_CONDITIONS`), sent when a step of the tour
// still waits for it.
function guideSignal(condition) {
  const state = guideState();
  if (!state) return;
  const waiting = state.scenario.guide_steps.some((s, i) => s.done_when === condition && !state.g.steps[i].done);
  if (waiting) guideStepPost("guide_mark", state.scenario, { signal: condition });
}

// V7: the types (`GUIDE_STEP_TYPES`) a line of Orchestration answers to; a sub-agent's: none.
function guideRowKinds(row) {
  if (row.sub) return [];
  return [row.kind, row.outbound?.length ? "outbound" : null].filter((kind) => GUIDE_STEP_TYPES.includes(kind));
}

function guideStepOpened(kinds) {
  for (const kind of kinds ?? []) guideSignal(`step_opened:${kind}`);
}

// The last line of that type in the conversation shown, with its turn.
function guideRow(type) {
  for (const turn of shownTurns().toReversed()) {
    const row = turnRows(turn).findLast((r) => guideRowKinds(r).includes(type));
    if (row) return { turn, row };
  }
  return null;
}

const guideVisible = (node) => Boolean(node?.isConnected && node.getClientRects().length);

// V8: at 390 px a pane reduced to its header keeps its content's boxes, clipped to nothing.
function guideFolded(node) {
  for (let box = node.parentElement; box && !box.matches(".pane"); box = box.parentElement) {
    if (!box.clientHeight && getComputedStyle(box).overflowY !== "visible") return true;
  }
  return false;
}

// The element the current step names, else its opener when it is hidden (« ⋯ » closed, a pane
// out of view: the « Volets » menu), else nothing; the step's text names the place anyway.
function guideTargetElement(state) {
  if (!state) return null;
  const { g, scenario } = state;
  if (g.current === null) return null; // U3: the line's own button leads to the next scenario
  const [name, arg] = scenario.guide_steps[g.current].target.split(":");
  const byId = (id) => document.getElementById(id);
  const inMore = (id) => (byId("more-menu-panel").matches(":popover-open") ? byId(id) : byId("more-actions"));
  const paneTitle = (id) => document.querySelector(`.pane[data-pane="${id}"] .pane-title`);
  let node = null;
  if (name === "chip") node = document.querySelectorAll("#suggested-prompts .suggested-prompt")[Number(arg)];
  else if (name === "send") node = byId("composer-send");
  else if (name === "brick") node = document.querySelector(`#bricks article.brick-card[data-brick="${cssEscape(arg)}"] .brick-toggle`);
  else if (name === "system_prompt_edit") {
    // The text is in the brick's drawer: closed, the name that opens it is pointed at, as for a
    // text that cannot be edited (the brick unavailable).
    node = byId("system-prompt-text");
    if (!node || node.readOnly) node = byId("brick-name-system_prompt");
  }
  else if (name === "replay") node = inMore("replay-last");
  else if (name === "answer") node = [...document.querySelectorAll("#chat .bubble-model")].at(-1);
  else if (name === "reasoning") node = document.querySelector("#chat details.reasoning-block");
  else if (name === "compare") node = byId("compare-turns");
  else if (name === "drawer") node = byId(`brick-name-${arg}`);
  else if (name === "option") {
    // The option itself while its brick's drawer is open, else the name that opens it.
    const [brick, option] = [arg.split(".")[0], arg.slice(arg.indexOf(".") + 1)];
    const key = arg === "rag.rerank" ? "option:rag:rerank" : brick === "guardrails" ? `guardmode:${option.replace("=", ":")}` : `option:${brick}:${option}`;
    node = document.querySelector(`#detail-drawer [data-focus-key="${cssEscape(key)}"]`) ?? byId(`brick-name-${brick}`);
  }
  else if (name === "clear") node = byId("clear-conversation");
  else if (name === "clear_cache") node = inMore("clear-cache");
  else if (name === "step") {
    const line = railNodes.get(guideRow(arg)?.row.key)?.line;
    node = guideVisible(line) ? line : paneTitle("orch");
  }
  else if (name === "orchestration") node = paneTitle("orch");
  else if (name === "context") node = paneTitle("ctx");
  else if (name === "schema") node = paneTitle("schema");
  else if (name === "gauge") node = byId("gauge-bar");
  else if (name === "cache_gauge") node = byId("cache-gauge");
  else if (name === "hooks_band") node = document.querySelector("#schema .arch-hook-strip");
  else if (name === "approval") node = [...document.querySelectorAll("#chat .approval-card")].at(-1);
  else if (name === "overflow") node = [...document.querySelectorAll("#chat .compact-choices")].at(-1);
  else if (name === "trifecta") node = byId("trifecta-toggle");
  else if (name === "map") node = byId("harness-map-open");
  else if (name === "spend") node = byId("bar-spend-toggle");
  else if (name === "page") node = document.querySelector(`.site-nav a[href="${arg}"]`);
  const pane = node?.closest("[data-pane]");
  // V8: in a folded pane, its title: the element itself cannot be seen nor scrolled to.
  if (pane && guideVisible(node) && guideFolded(node)) return pane.querySelector(".pane-title");
  if (!node || guideVisible(node)) return node ?? null;
  // V7: the prompts hidden on a short screen (app.css): the counter's list brings them back.
  if (name === "chip" && guideVisible(byId("guide-count"))) return byId("guide-count");
  const panes = byId("pane-menu-toggle");
  return node.closest("[data-pane]") && guideVisible(panes) ? panes : null;
}

function revealInPane(node) {
  // Never Orchestration: the step just opened stays under the eyes (V7).
  const ring = 7; // V16: the frame around a switch (3 px apart, 4 px wide projected) is seen whole
  const pane = node.closest('[data-pane]:not([data-pane="orch"])');
  for (let box = pane && node.parentElement; box && pane.contains(box); box = box.parentElement) {
    const [a, b] = [node.getBoundingClientRect(), box.getBoundingClientRect()];
    if (box.scrollHeight > box.clientHeight && (a.top - ring < b.top || a.bottom + ring > b.bottom)) box.scrollTop += a.top - ring - b.top;
    if (box.scrollWidth > box.clientWidth && (a.left < b.left || a.right > b.right)) box.scrollLeft += a.left - b.left;
  }
}

function applyGuideTarget(state, fresh) {
  const node = guideTargetElement(state);
  for (const other of document.querySelectorAll(".guide-target")) {
    if (other === node) continue;
    other.classList.remove("guide-target", "guide-glow");
    if (other.getAttribute("aria-current") === "step") other.removeAttribute("aria-current");
  }
  if (node) {
    node.classList.add("guide-target");
    node.setAttribute("aria-current", "step");
    // One glow when the step changes, never on a rebuilt node (no blinking).
    if (fresh) node.classList.add("guide-glow");
    // V9: brought into its pane's own scrolling boxes when the target changes (a third prompt
    // out of its row, a brick's card under a short column): the pane's boxes alone move.
    if (fresh || node !== guideTargetNode) revealInPane(node);
  }
  guideTargetNode = node;
}

function buildGuideItems(state) {
  const list = document.getElementById("guide-steps");
  list.replaceChildren(
    ...state.scenario.guide_steps.map((_, i) => {
      const item = el("li", "guide-item");
      const label = el("label", "guide-item-label");
      const box = el("input", "guide-check");
      box.type = "checkbox";
      box.id = `guide-check-${i}`;
      box.addEventListener("change", () => guideStepPost("guide_mark", state.scenario, { step: i, done: box.checked }));
      label.append(box, " ", el("span", "guide-item-text", state.scenario.do_steps_text?.[i] ?? ""));
      item.append(label);
      return item;
    })
  );
}

// Both « À faire » lines (the pane's, the projection banner) and the tour: the tour takes the
// pane line's place while it is shown, and the banner (C3) says its current step.
function renderGuide() {
  const state = guideState();
  const shown = Boolean(state?.g.enabled);
  const scenario = findScenario(store.scenarios?.active);
  const todoText = scenario?.todo_text ? `${t("main.scenario.scenario_todo_label")} ${scenario.todo_text}` : "";
  const now = shown ? guideNow(state) : null;
  const line = shown ? guideLine(state, now) : "";
  const todo = document.getElementById("scenario-todo");
  todo.hidden = shown || !todoText;
  scheduleCappedStrips(); // R9: the capped row's content changed
  const banner = document.getElementById("scenario-todo-banner");
  const bannerText = shown ? line : todoText;
  if (banner.textContent !== bannerText) banner.textContent = bannerText;
  banner.hidden = !bannerText;
  document.getElementById("guide").hidden = !shown;
  const note = document.getElementById("guide-info-note");
  if (note) note.hidden = !shown;
  const toggle = document.getElementById("guide-enabled");
  toggle.checked = store.guide ? store.guide.enabled : true;
  const key = shown ? JSON.stringify([scenario.id, state.g.steps, state.g.current, store.language?.language, scenarioTarget(1)]) : null;
  const fresh = key !== guideDrawn;
  if (shown) setText(document.getElementById("guide-step"), now.text);
  const why = document.getElementById("guide-why");
  why.hidden = !now?.why;
  setText(why, now?.why ?? "");
  why.classList.toggle("is-long", why.textContent.length > 120); // rule C1: app.css caps it on a short screen
  // Read out once per change, the reason included.
  setText(document.getElementById("guide-live"), line);
  if (fresh) {
    guideDrawn = key;
    if (shown) {
      const itemsKey = `${scenario.id}|${store.language?.language}`;
      if (guideItemsFor !== itemsKey) {
        guideItemsFor = itemsKey;
        buildGuideItems(state);
      }
      const count = document.getElementById("guide-count");
      count.textContent = guideCount(state);
      count.title = t("main.h1_guide.see_all", { total: String(state.g.steps.length) });
      document.querySelectorAll("#guide-steps .guide-item").forEach((item, i) => {
        item.querySelector("input").checked = state.g.steps[i].done;
        if (i === state.g.current) item.setAttribute("aria-current", "step");
        else item.removeAttribute("aria-current");
      });
    }
  }
  if (shown) {
    // Every render, not only a fresh one: a box unticked by hand that the session ticks again
    // (its condition still holds) comes back with the same state.
    document.querySelectorAll("#guide-steps .guide-check").forEach((box, i) => {
      box.checked = Boolean(state.g.steps[i]?.done);
    });
  }
  renderGuideButton(now);
  applyGuideTarget(shown ? state : null, fresh);
}

// U3 + V1 + V7: one button, its role given by the step's place, kind and state (`guideNow`),
// never by the scenario. `next`: « Scénario suivant : {titre} », the arrow's own
// `stepScenario(1)`, greyed as the arrow during a turn, its warning written beside it; `read`:
// « C'est lu, étape suivante »; `replay`, with « Passer cette étape » beside it, as a small model
// may never call the tool; `skip`: « Passer cette étape » in the button's place; `do`: the
// pictogram « Faire cette étape ». No button when all is done in the journey's last scenario, nor
// while a card waits for the learner's decision (`learner_decides` in scenarios.yaml, a test
// checks it); a decision without a card (the trio) offers `skip` alone. Never
// `disabled`: a disabled button loses the keyboard focus.
function renderGuideButton(now) {
  const button = document.getElementById("guide-do");
  const skip = document.getElementById("guide-skip");
  const warning = document.getElementById("guide-next-warning");
  const label = button.querySelector(".guide-next-label");
  const role = now?.role ?? null;
  const target = now?.next ?? null;
  const name = target ? t("main.h1_guide.next", { title: target.title_text }) : t(`main.h1_guide.${role ?? "do"}`);
  button.hidden = !role;
  for (const kind of ["next", "read", "replay", "skip"]) button.classList.toggle(`is-${kind}`, role === kind);
  button.setAttribute("aria-label", name);
  button.setAttribute("aria-busy", String(guideBusy));
  label.textContent = role && role !== "do" ? name : "";
  warning.hidden = !target;
  const skipFocused = document.activeElement === skip;
  skip.hidden = role !== "replay";
  skip.textContent = t("main.h1_guide.skip");
  if (skipFocused && skip.hidden) button.focus();
  // The button says where to go: the « Parcours terminé » sentence stays for a screen reader
  // only, or the line would take the conversation under its 138 px (rule C1).
  // On a last step still to read, its instruction stays on screen beside the button (V1).
  document.getElementById("guide-step").classList.toggle("sr-only", Boolean(now?.finished && target));
  if (target) button.setAttribute("aria-describedby", warning.id);
  else button.removeAttribute("aria-describedby");
  setUnavailable(button, target ? guideNavBlock : null, { after: warning });
  // V7: what a turn refuses is greyed while one runs; the composer's line says the reason.
  const [action] = (now?.step?.action || "").split(":");
  const waits = Boolean(guideNavBlock) && (role === "replay" || (role === "do" && GUIDE_IDLE_ACTIONS.includes(action)));
  if (waits) markBlocked(button, true, "composer-reason");
  if (!target || !guideNavBlock) button.title = waits ? `${name}. ${guideNavBlock}` : name; // `setUnavailable` drops the title
  restoreGuideFocus(button);
}

// The button clicked keeps the focus on the scenario it launched; hidden there (a first step
// with no action, a scenario without a tour), the focus goes to the nearest thing to do.
function restoreGuideFocus(button) {
  const scenario = findScenario(store.scenarios?.active);
  if (!guideRefocus || !scenario || scenario.id === guideRefocus) return;
  const toured = Boolean(scenario.guide_steps?.length) && store.guide?.enabled !== false;
  if (toured && !guideState()) return; // the new scenario's tour is not there yet
  guideRefocus = null;
  if (document.activeElement !== button && document.activeElement !== document.body) return;
  if (!toured) focusField();
  else if (button.hidden) document.getElementById("guide-count").focus();
  else button.focus();
}

async function guideButton(event) {
  // The second click of a double click: the button may just have changed its role.
  if (event.detail > 1) return;
  const button = event.currentTarget;
  if (!button.classList.contains("is-next")) return guideDo();
  if (guideBusy) return; // the launch is under way: a second click sends nothing
  guideBusy = true;
  button.setAttribute("aria-busy", "true");
  guideRefocus = document.activeElement === button ? store.scenarios?.active ?? null : null;
  try {
    // V1: the button offered on a last step still to read ticks it first.
    // V7: an optional step left is not done, so not ticked.
    const state = guideState();
    const current = state?.g.current ?? null;
    if (current !== null && !state.scenario.guide_steps[current].optional) await guideStepPost("guide_mark", state.scenario, { step: current, done: true });
    await stepScenario(1);
    if (store.composerError) guideRefocus = null; // refused: nothing was left
  } finally {
    guideBusy = false;
    render();
  }
}

// « Faire cette étape »: the existing intention first (send, brick, prompt, replay), its
// refusal shown as it is (the step stays open); then the Journal's line (`guide_do`).
async function guideDo() {
  const state = guideState();
  if (guideBusy || !state || state.g.current === null) return;
  guideBusy = true;
  document.getElementById("guide-do").setAttribute("aria-busy", "true");
  try {
    await guideDoStep(state);
  } finally {
    guideBusy = false;
    render();
  }
}

async function guideDoStep(state) {
  const index = state.g.current;
  const { scenario } = state;
  const now = guideNow(state);
  let [name, arg] = (scenario.guide_steps[index].action || "").split(":");
  // V1: « C'est lu »; V7: « Passer cette étape ».
  if (now.role === "skip" || (!name && now.role !== "replay")) return guideStepPost("guide_mark", scenario, { step: index, done: true });
  // V7: the step's prompt again; replayed when it was the last one sent, else sent.
  if (now.role === "replay" && (name !== "send" || shownTurns().at(-1)?.message === scenario.prompts[Number(arg)])) name = "replay";
  store.composerError = null;
  let refusal = null;
  const alone = store.focusedPane === "human";
  // What opens over the page would be closed by this very click, still on its way up.
  if (name.startsWith("open_")) await new Promise((resolve) => setTimeout(resolve));
  try {
    let response = null;
    const input = document.getElementById("composer-input");
    if (name === "fill") {
      // S35: over a text the learner wrote, the step waits for their agreement.
      const later = () => guideState()?.scenario.id === scenario.id && guideStepPost("guide_do", scenario, { step: index });
      if (!fillField(scenario.prompts[Number(arg)], later)) return;
    } else if (name === "send") {
      // Sent as it is: a different text the learner was writing stays in the field.
      const prompt = scenario.prompts[Number(arg)];
      response = await postIntention("/api/intentions/send", { message: prompt });
      if (response.ok && input.value === prompt) setFieldText("");
    } else if (name === "brick_off" || name === "brick_on") {
      response = await postIntention("/api/intentions/brick", { brick: arg, wanted: name === "brick_on" });
    } else if (name === "option_on" || name === "option_off") {
      response = await guideOption(arg, name === "option_on");
    } else if (name === "try_guardrail") {
      const guardrail = store.bricks?.bricks.find((b) => b.id === "guardrails")?.guardrails?.find((g) => g.id === arg);
      const example = guardrail?.examples.find((e) => e.id === "trigger");
      if (example) response = await postIntention("/api/intentions/send", { message: example.message });
      else refusal = guardrail?.install_text ?? t("common.action_refused");
    } else if (name === "clear" || name === "clear_cache") {
      await (name === "clear" ? clearConversation() : clearCache());
      refusal = store.composerError;
    } else if (name === "open_step") {
      const found = guideRow(arg);
      // V9: what the step needs is missing (the reranking model): said, not « envoyez d'abord ».
      if (!found) refusal = guideObstacle(scenario.guide_steps[index])?.why ?? t("main.h1_guide.no_step");
      else {
        revealStep(found.turn, found.row.key, found.row.links ?? []);
        if (arg === "outbound") {
          const block = railNodes.get(found.row.key)?.root.querySelector(".outbound-payload");
          if (block) block.open = true;
          block?.scrollIntoView({ block: "nearest" });
        }
      }
    } else if (name === "open_drawer") {
      if (brickRow(arg)) openBrickFromMap(arg);
      else refusal = t("common.action_refused");
    } else if (name === "open_map") {
      openHarnessMap(document.getElementById("harness-map-open"));
    } else if (name === "open_spend") {
      const toggle = document.getElementById("bar-spend-toggle");
      if (toggle.hidden) refusal = t("main.h1_guide.no_spend");
      else if (document.getElementById("bar-spend-panel").hidden) toggle.click();
    } else if (name === "open_page") {
      await guideStepPost("guide_do", scenario, { step: index }); // before leaving: the tour is the session's
      location.assign(arg);
      return;
    } else if (name === "open_eval_compare") {
      location.assign("/evaluation"); // V9: the page Évaluation's line does it there
      return;
    } else if (name === "set_system_prompt") {
      response = await postIntention("/api/intentions/system_prompt", { text: scenario.guide_system_prompt_text });
    } else if (name === "replay") {
      response = await postIntention("/api/intentions/replay", {});
    } else if (name === "open_reasoning") {
      const block = document.querySelector("#chat details.reasoning-block");
      if (block) block.open = true;
      else refusal = t(shownTurns().length ? "main.h1_guide.no_reasoning_turn" : "main.h1_guide.no_reasoning");
    } else if (name === "open_compare") {
      if (shownTurns().length < 2) refusal = t("main.chat.compare_needs_two");
      else openCompare();
    } else {
      return;
    }
    if (response && !response.ok) {
      const body = await response.json().catch(() => ({}));
      refusal = typeof body.detail === "string" ? body.detail : t("common.action_refused");
    }
  } catch {
    refusal = t("main.h1_guide.no_answer");
  }
  if (alone && store.focusedPane === null) {
    tourAlone({ open_step: "orch", open_compare: "ctx" }[name] ?? "human");
    const root = name === "open_step" && !refusal ? railNodes.get(guideRow(arg)?.row.key)?.root : null;
    if (root) {
      render(); // the pane alone has another height: the step opened goes to its top
      const shown = (arg === "outbound" && root.querySelector(".outbound-payload")) || root;
      const scroll = document.getElementById("orch-scroll");
      scroll.scrollTop += shown.getBoundingClientRect().top - scroll.getBoundingClientRect().top;
    }
  }
  if (refusal) {
    // V7: said in the tour's line, whose button becomes « Passer cette étape »: no dead end.
    store.composerError = null;
    guideRefused = { scenario: scenario.id, step: index, moment: guideMoment(), why: refusal };
    render();
    return;
  }
  if (guideState()?.scenario.id === scenario.id) await guideStepPost("guide_do", scenario, { step: index });
  render();
}

// `tools.search_documents`, `rag.rerank`, `guardrails.pii=block`: the intention its control sends.
function guideOption(term, enabled) {
  const [brick, option] = [term.split(".")[0], term.slice(term.indexOf(".") + 1)];
  if (brick === "guardrails") {
    const [guardrail, mode] = option.split("=");
    return postIntention("/api/intentions/guardrail_mode", { guardrail, mode });
  }
  return postIntention(...optionIntention(brick === "rag" ? "rag_rerank" : brick, option, enabled));
}

function initGuide() {
  document.getElementById("guide-hide").append(picto("eye-off"));
  const button = document.getElementById("guide-do");
  button.append(picto("send"), el("span", "guide-next-label"), picto("arrow-right"));
  // A key held down repeats the click: the role may have changed in between.
  button.addEventListener("keydown", (event) => event.repeat && event.preventDefault());
  document.getElementById("guide-ask").append(picto("search"));
  const count = document.getElementById("guide-count");
  // The prompts come and go with the window's height and this list (app.css): the target follows.
  const retarget = () => applyGuideTarget(store.guide?.enabled ? guideState() : null, false);
  window.addEventListener("resize", retarget);
  count.addEventListener("click", () => {
    const open = count.getAttribute("aria-expanded") !== "true";
    count.setAttribute("aria-expanded", String(open));
    document.getElementById("guide-steps").hidden = !open;
    retarget();
  });
  button.addEventListener("click", guideButton);
  const skip = document.getElementById("guide-skip");
  skip.addEventListener("click", async (event) => {
    const state = guideState();
    const current = state?.g.current ?? null;
    if (event.detail > 1 || guideBusy || current === null) return;
    await guideStepPost("guide_mark", state.scenario, { step: current, done: true });
  });
  // V7: « Dépense » opened (bar.js toggles its panel on the same click).
  document.getElementById("bar-spend-toggle").addEventListener("click", () => {
    setTimeout(() => document.getElementById("bar-spend-panel").hidden || guideSignal("spend_opened"));
  });
  document.getElementById("guide-hide").addEventListener("click", () => guidePost("/api/intentions/guide_enabled", { enabled: false }));
  const toggle = document.getElementById("guide-enabled");
  toggle.addEventListener("change", () => guidePost("/api/intentions/guide_enabled", { enabled: toggle.checked }));
  // « Rejouer » sits in « ⋯ »: the target follows the menu opened or closed.
  document.getElementById("more-menu-panel").addEventListener("toggle", retarget);
}

// Lot C (C2): « previous / next scenario » arrows beside the picker, in the program's order
// (modules, then the cross-cutting ones). A greyed arrow says why beside it (reasons.js).
function scenarioOrder() {
  const program = store.scenarios?.program;
  if (!program) return [];
  const journey = chosenJourney();
  if (journey) return [...journey.scenarios]; // H2: a short journey keeps its own order
  return [...program.modules.flatMap((m) => m.scenarios), ...program.transverse, ...(program.annex ?? [])].map((s) => s.id);
}

// Lot H (H2): the journey chosen in the picker (null for the full programme) and the scenarios
// done, both the session's (`scenario_changed.progress`).
function chosenJourney() {
  const id = store.scenarios?.progress?.journey;
  return store.scenarios?.program?.journeys?.find((j) => j.id === id) ?? null;
}

function scenarioGroups(program) {
  // [{ label, scenarios: [entry] }]: the full programme's modules, or the journey's one group.
  const journey = chosenJourney();
  if (journey) {
    const entries = journey.scenarios.map((id) => findScenario(id)).filter(Boolean);
    return [{ label: t("main.scenario.h2_journey", { title: journey.title_text, minutes: journey.duration_min }), scenarios: entries }];
  }
  const groups = program.modules.map((m, i) => ({
    label: t("main.scenario.module", { n: String(i + 1), title: m.title_text, minutes: m.duration_min }),
    scenarios: m.scenarios,
    module: true,
    key: `m${i + 1}`, // H3: the module's quiz
  }));
  if (program.transverse.length) groups.push({ label: t("main.scenario.transverse"), scenarios: program.transverse });
  if (program.annex?.length) groups.push({ label: t("main.scenario.annex"), scenarios: program.annex });
  return groups;
}

function renderScenarioNav(idle, busyReason) {
  const order = scenarioOrder();
  const active = store.scenarios?.active ?? "";
  const index = active ? order.indexOf(active) : -1;
  const prevBound = index < 0 ? t("main.c2_scenario_nav_none") : index === 0 ? t("main.c2_scenario_nav_first") : "";
  const nextBound = order.length && index === order.length - 1 ? t("main.c2_scenario_nav_last") : "";
  const reasons = {
    "scenario-prev": !order.length ? "" : !idle ? busyReason : prevBound,
    "scenario-next": !order.length ? "" : !idle ? busyReason : nextBound,
  };
  for (const [id, why] of Object.entries(reasons)) {
    const button = document.getElementById(id);
    setUnavailable(button, why || null);
    button.d1Why?.classList.add("c2-nav-reason");
    // A bound (first, last, none chosen) lasts: the bar makes room for its reason (app.css).
    button.d1Why?.classList.toggle("c2-nav-bound", idle);
  }
}

// The scenario an arrow leads to, in the order shown (the first one with none of it active).
function scenarioTarget(delta) {
  const order = scenarioOrder();
  const active = store.scenarios?.active ?? "";
  const index = active ? order.indexOf(active) : -1;
  return order[index < 0 ? 0 : index + delta] ?? null;
}

function stepScenario(delta) {
  const target = scenarioTarget(delta);
  if (!target) return;
  return scenarioIntention("/api/intentions/scenario", { scenario_id: target }, t("main.scenario.no_answer"));
}

function renderScenarioControls(state) {
  const idle = state?.state === "idle"; // class (b)
  const reason = idle ? "" : state?.reason_text || t("common.unavailable_outside_turn");
  const picker = document.getElementById("scenario-picker");
  const program = store.scenarios?.program ?? null;
  const progress = store.scenarios?.progress ?? null;
  if (renderedProgram !== program || renderedProgress !== progress) {
    renderedProgram = program;
    renderedProgress = progress;
    const empty = el("option", "", t("main.scenario.choose"));
    empty.value = "";
    const done = new Set(progress?.done ?? []);
    const journeys = program?.journeys ?? [];
    const chosen = progress?.journey ?? "full";
    const nodes = [];
    // Lot H (H2): the journeys, the full programme first; the chosen one is marked.
    if (journeys.length && program) {
      const node = el("optgroup");
      node.label = t("main.scenario.h2_journey_group");
      const total = program.modules.reduce((sum, m) => sum + m.duration_min, 0);
      const add = (id, text) => {
        const option = el("option", "", `${text}${id === chosen ? ` · ${t("main.scenario.h2_chosen")}` : ""}`);
        option.value = `journey:${id}`;
        node.appendChild(option);
      };
      add("full", t("main.scenario.h2_full", { minutes: total }));
      for (const j of journeys) add(j.id, t("main.scenario.h2_journey", { title: j.title_text, minutes: j.duration_min }));
      nodes.push(node);
    }
    // The next scenario to do: the first one of the order shown that is not done yet; its
    // module (or the journey's group) is the next one.
    const groups = program ? scenarioGroups(program) : [];
    const next = groups.flatMap((g) => g.scenarios).find((s) => !done.has(s.id))?.id ?? null;
    for (const g of groups) {
      const node = el("optgroup");
      const finished = g.module && g.scenarios.every((s) => done.has(s.id));
      const upNext = g.module && g.scenarios.some((s) => s.id === next);
      node.label = `${g.label}${finished ? ` · ${t("main.scenario.h2_done")}` : upNext ? ` · ${t("main.scenario.h2_next")}` : ""}`;
      for (const s of g.scenarios) {
        const isNext = s.id === next;
        const option = el("option", "", `${s.title_text}${done.has(s.id) ? ` · ${t("main.scenario.h2_done")}` : isNext ? ` · ${t("main.scenario.h2_next")}` : ""}`);
        option.value = s.id;
        node.appendChild(option);
      }
      // Lot H (H3): the module's quiz, from the programme, after its last scenario.
      if (g.module && questionsOf(g.key).length) {
        const quiz = el("option", "", t("main.h3_quiz.option", { n: g.key.slice(1) }));
        quiz.value = `quiz:${g.key}`;
        node.appendChild(quiz);
      }
      nodes.push(node);
    }
    picker.replaceChildren(empty, ...nodes);
  }
  const active = store.scenarios?.active ?? "";
  if (picker.value !== active) picker.value = active;
  setUnavailable(picker, idle ? null : t("common.unavailable_outside_turn")); // D1 (K-02)
  picker.title = picker.selectedOptions[0]?.textContent ?? ""; // C2: whole over its cut name
  renderScenarioNav(idle, reason);
  guideNavBlock = idle ? null : reason;
  const reset = document.getElementById("reset-button");
  setUnavailable(reset, idle ? null : t("common.unavailable_outside_turn"));
  reset.title = idle ? t("main.top_bar.reset_title") : t("main.top_bar.reset"); // C2: named as « ⟲ »
  // E003: a lost connection first, whatever the page last heard (a load, a reset…).
  const lost = store.connectionLost ? t("main.top_bar.connection_lost") : null;
  const now = lost ?? modelLoadText();
  const topText = now ?? [store.topStatus, store.subStatus].filter(Boolean).join(" ");
  setTopStatus(topText, lost ?? modelLoadTitle() ?? topText);
  // L4: with the sub-agent's outcome, two sentences: on one line, the second would be cut.
  document.getElementById("top-status").classList.toggle("is-wrapped", !now && Boolean(store.subStatus));

  // Vue humain: the active scenario's instructions behind the « i » of the header, then one
  // chip per suggested prompt.
  const scenario = findScenario(store.scenarios?.active);
  renderScenarioUnavailable(scenario ? store.scenarios?.unavailable ?? [] : []);
  if (renderedGuide === scenario) return;
  // A refresh of the same scenario (same id, new object) updates the text without the glow.
  const sameScenario = Boolean(scenario) && renderedGuide?.id === scenario.id;
  renderedGuide = scenario;
  renderScenarioInfo(scenario);
  renderScenarioTodo(scenario);
  if (sameScenario) document.getElementById("scenario-info").classList.remove("is-new");
  const chips = document.getElementById("suggested-prompts");
  chips.hidden = !scenario;
  if (!scenario) {
    chips.replaceChildren();
    return;
  }
  chips.replaceChildren(
    ...scenario.prompts.map((prompt, i) => {
      const chip = el("button", "suggested-prompt", prompt);
      chip.type = "button";
      // R9 (D3): on a short screen the chips sit on one scrolling row; a focused chip is shown whole.
      chip.addEventListener("focus", () => chip.scrollIntoView({ inline: "nearest", block: "nearest" }));
      chip.setAttribute("aria-label", t("main.scenario.fill", { prompt }));
      chip.addEventListener("click", () => {
        // Fills the field without sending: the trainer can comment or edit first (UJ-2).
        const from = store.scenarios?.active;
        const filled = () => store.scenarios?.active === from && guideSignal(`prompt_filled:${i}`); // H1
        if (!fillField(prompt, filled)) return; // S35: a text already written, the person chooses
        focusField();
        filled();
      });
      return chip;
    })
  );
  scheduleCappedStrips();
}

// R9 (rule C1): under 1000 px of height the strips above the conversation are capped (app.css).
// A chip cut by its ellipsis gets its whole prompt as `title`, only then (its accessible name
// already holds it, a `title` on every chip would read it twice); a capped box whose text
// overflows becomes a named tab stop (a region; the unavailable bricks keep their `status`), so
// the keyboard scrolls it, and loses it when all its text shows.
function syncCappedStrips() {
  for (const chip of document.querySelectorAll("#suggested-prompts .suggested-prompt")) {
    if (chip.scrollWidth > chip.clientWidth + 1) chip.title = chip.textContent;
    else chip.removeAttribute("title");
  }
  markScrollBox(document.getElementById("scenario-todo-row"), () => t("main.scenario.e3_do_title"), "region");
  const noMcp = document.querySelector("#composer + .d1-reason"); // S35: why « + MCP » is grey
  // Named by its own text: it describes the button, and a name replaces the text there.
  if (noMcp) markScrollBox(noMcp, () => noMcp.textContent, "region");
  const said = document.getElementById("composer-reason"); // S35: it may shrink to one line
  markScrollBox(said, () => said.textContent, null);
  markScrollBox(document.getElementById("mcp-joined"), () => t("main.mcp_attach.title"), "region"); // S35
  const why = document.getElementById("guide-why"); // V9: a long reason, capped on a short screen
  markScrollBox(why, () => why.textContent, "region");
  const unavailable = document.getElementById("scenario-unavailable");
  markScrollBox(unavailable, () => unavailable.querySelector("strong")?.textContent ?? "", null);
}

// After the render's task (the tour's line may still hide « À faire »), once per frame.
let cappedStripsPending = false;
function scheduleCappedStrips() {
  if (cappedStripsPending) return;
  cappedStripsPending = true;
  requestAnimationFrame(() => {
    cappedStripsPending = false;
    syncCappedStrips();
  });
}

// `name` is read only when the box overflows (at the observer's first call, before the texts'
// catalogue, nothing does).
function markScrollBox(box, name, role) {
  const over = box.offsetParent !== null && box.scrollHeight > box.clientHeight + 1;
  if (over) {
    box.tabIndex = 0;
    box.setAttribute("aria-label", name());
    if (role) box.setAttribute("role", role);
  } else {
    box.removeAttribute("tabindex");
    box.removeAttribute("aria-label");
    if (role) box.removeAttribute("role");
  }
}

// The strips' sizes follow the window (the 999 px threshold, its width, the zoom) and their texts.
const cappedStrips = new ResizeObserver(() => syncCappedStrips());
for (const id of ["suggested-prompts", "scenario-todo-row", "scenario-todo", "trifecta-toggle", "scenario-unavailable", "mcp-joined", "composer-reason", "guide-why"]) {
  const node = document.getElementById(id);
  if (node) cappedStrips.observe(node);
}

// R9: the vertical wheel over the one-row strip scrolls it sideways (Maj+wheel, a touchpad's
// sideways swipe and Tab already do); at either end the page gets the wheel back.
document.getElementById("suggested-prompts")?.addEventListener(
  "wheel",
  (event) => {
    const strip = event.currentTarget;
    const max = strip.scrollWidth - strip.clientWidth;
    if (max <= 0 || event.shiftKey || event.ctrlKey || Math.abs(event.deltaY) <= Math.abs(event.deltaX)) return;
    const step = event.deltaY * (event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? strip.clientWidth : 1);
    const next = Math.min(max, Math.max(0, strip.scrollLeft + step));
    if (Math.abs(next - strip.scrollLeft) < 1) return;
    event.preventDefault();
    strip.scrollLeft = next;
  },
  { passive: false }
);

// Lot E (E5): the bricks the scenario wants and the active model cannot offer, each with its
// reason, under the scenario's instructions (the session computed them, AD-1).
let renderedUnavailable = null;

function renderScenarioUnavailable(unavailable) {
  const key = JSON.stringify(unavailable);
  if (renderedUnavailable === key) return;
  renderedUnavailable = key;
  const box = document.getElementById("scenario-unavailable");
  box.hidden = unavailable.length === 0;
  if (!unavailable.length) {
    box.replaceChildren();
    return;
  }
  const title = t("main.scenario.unavailable", { count: unavailable.length });
  const list = el("ul", "scenario-unavailable-list");
  for (const brick of unavailable) {
    const item = el("li");
    item.append(el("strong", "", brick.label_text), labelValue("", brick.reason_text));
    list.appendChild(item);
  }
  box.replaceChildren(el("strong", "", title), list);
  scheduleCappedStrips(); // R9: a new list in a capped box of the same size
}

async function scenarioIntention(path, body, failure, undoKind = null) {
  store.composerError = null;
  try {
    const response = await postIntention(path, body);
    if (!response.ok) {
      const detail = await response.json().catch(() => ({}));
      store.composerError = typeof detail.detail === "string" ? detail.detail : t("common.action_refused");
    } else if (undoKind && (await response.json().catch(() => ({}))).undo) {
      offerUndo(undoKind);
    }
  } catch {
    store.composerError = failure;
  }
  render();
}

function launchScenario(event) {
  const id = event.target.value;
  event.target.value = store.scenarios?.active ?? ""; // the option shown follows `active`
  if (!id) return;
  if (id.startsWith("quiz:")) { // Lot H (H3): a quiz, not a scenario: nothing is launched
    openModuleQuiz(id.slice("quiz:".length), document.getElementById("scenario-picker"));
    return;
  }
  if (id.startsWith("journey:")) { // Lot H (H2): a journey, not a scenario: nothing is launched
    scenarioIntention("/api/intentions/journey", { journey_id: id.slice("journey:".length) }, t("main.scenario.no_answer"));
    return;
  }
  scenarioIntention("/api/intentions/scenario", { scenario_id: id }, t("main.scenario.no_answer"));
}

// ---------- lot H (H3): the end-of-module quiz and « Que va-t-il se passer ? » (no model) ----------
// Both come from `GET /api/quiz` (quiz.js); what the person answers stays in the page's memory,
// never in a storage, and goes to no model, no journal and no gauge.

// The module (`{ key, title, scenarios }`) of a scenario of the programme, or null.
function moduleOfScenario(id) {
  const modules = store.scenarios?.program?.modules ?? [];
  const index = modules.findIndex((m) => m.scenarios.some((s) => s.id === id));
  return index < 0 ? null : { key: `m${index + 1}`, n: index + 1, title: modules[index].title_text, scenarios: modules[index].scenarios.map((s) => s.id) };
}

function openModuleQuiz(key, from) {
  const modules = store.scenarios?.program?.modules ?? [];
  const mod = modules[Number(key.slice(1)) - 1];
  if (!mod) return;
  openQuiz(key, t("main.scenario.module_short", { n: key.slice(1), title: mod.title_text }), from);
}

// « Quiz du module » shows once the module's last scenario is done: every scenario of the module
// that the path shown (the whole programme or the chosen journey) holds. Review H3 (rule C1): as a
// chip among the suggested prompts it added a row (native_tools, 1280 x 720: 97 -> 61 px of
// conversation), and at the end of the « À faire » line it still wrapped it (97 -> 81 px). It
// now sits in the composer's row, before « Envoyer », as a pictogram named by its aria-label and
// title (as the tour's buttons, R6): the field gives up the width, no row is ever added.
function syncQuizChip(scenario) {
  const mod = scenario ? moduleOfScenario(scenario.id) : null;
  const path = new Set(scenarioOrder());
  const wanted = mod ? mod.scenarios.filter((id) => path.has(id)) : [];
  const done = new Set(store.scenarios?.progress?.done ?? []);
  const show = Boolean(mod) && wanted.length > 0 && wanted.every((id) => done.has(id)) && questionsOf(mod.key).length > 0;
  const kept = document.querySelector("#composer .quiz-chip");
  if (!show) {
    kept?.remove();
    return;
  }
  const name = t("main.h3_quiz.chip");
  if (kept?.dataset.module === mod.key && kept.title === name) return;
  kept?.remove();
  const button = el("button", "quiz-chip");
  button.type = "button";
  button.dataset.module = mod.key;
  button.setAttribute("aria-label", name);
  button.title = name;
  prependPicto(button, "cap");
  button.addEventListener("click", () => openModuleQuiz(mod.key, button));
  document.getElementById("composer").insertBefore(button, document.getElementById("composer-send"));
}

// The prediction to ask before this message is sent, and the person's answer: `{}` when none is
// asked (another text than a suggested prompt, no question for it, already asked), `null` when
// the person cancels (Escape): nothing is sent. The guided tour's « Faire cette étape » never
// asks: its step already says what happens, and one click must go through.
async function predictionStep(message) {
  const scenario = findScenario(store.scenarios?.active);
  const index = scenario ? scenario.prompts.indexOf(message) : -1;
  if (index < 0) return {};
  const bricks = store.bricks?.bricks ?? [];
  const facts = new Set(bricks.filter((b) => b.wanted === false).map((b) => `brick_off:${b.id}`));
  // Review H3: the state a question's right answer needs (a hook ticked, the trio broken).
  for (const option of bricks.find((b) => b.id === "hooks" && b.wanted !== false)?.options ?? []) {
    if (option.enabled) facts.add(`hook_on:${option.id}`);
  }
  if (store.bricks?.trifecta && !store.bricks.trifecta.complete) facts.add("trio_broken");
  const prediction = predictionFor(scenario.id, index, facts);
  if (!prediction) return {};
  const answer = await askPrediction(prediction, document.getElementById("composer"), document.getElementById("composer-send"));
  if (!answer) return null;
  return answer.choice === null ? {} : { prediction, choice: answer.choice };
}

function resetHarness() {
  forgetAnswers(); // H3: what was answered goes with the session
  store.pendingPrediction = null;
  setWelcomeClosed(false); // back to the first launch: the welcome card is offered again
  store.foldedOptions.clear();
  scenarioIntention("/api/intentions/reset", {}, t("main.top_bar.reset_no_answer"), "reset");
}

// ---------- languages (1/5): the language picker, in « Affichage ▾ » of the shared bar ----------

// Story 2 (2026-09-30): the picker, its lock and its intention are site-nav.js's, shared by the
// five pages; the main screen gives it the session's state, which its events keep current.
useSessionState({ opened: () => closePaneMenu() });

function renderLanguagePicker() {
  const info = store.language;
  drawLanguagePicker(
    info && {
      language: info.language,
      language_locked: info.language_locked,
      idle: store.sessionState?.state === "idle",
      busy_text: store.sessionState?.reason_text ?? null,
    }
  );
}

async function postIntention(path, body) {
  if (path !== UNDO_PATH) hideUndoBanner(); // D2: the next action that changes the state ends the offer
  return fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

async function sendMessage(event) {
  event.preventDefault();
  const input = document.getElementById("composer-input");
  const message = input.value.trim();
  // Never ignored without a word: the reason stays under the field.
  if (input.disabled) {
    const reason = store.sessionState?.reason_text;
    store.composerError = t("main.composer.not_sent", { reason: reason || t("main.composer.not_ready") });
    render();
    return;
  }
  if (!message) {
    store.composerError = t("main.composer.empty");
    render();
    return;
  }
  store.composerError = null;
  const predicted = await predictionStep(message); // H3: optional, never blocking
  if (!predicted) return; // cancelled: the message stays in the field
  store.pendingPrediction = predicted.prediction ? { ...predicted, message } : null;
  const attachments = attachmentsToSend(); // S35: the MCP resources joined
  const joined = attachments.map(({ server, uri }) => ({ server, uri }));
  try {
    const response = await postIntention("/api/intentions/send", { message, ...(joined.length ? { attachments: joined } : {}) });
    if (response.ok) {
      if (input.value.trim() === message) setFieldText(""); // else typed while it left: kept
      messageSent(attachments);
    } else {
      store.pendingPrediction = null;
      const body = await response.json().catch(() => ({}));
      store.composerError = typeof body.detail === "string" ? body.detail : t("main.composer.refused");
    }
  } catch {
    store.pendingPrediction = null;
    store.composerError = t("main.composer.no_answer");
  }
  render();
}

async function stopTurn() {
  if (store.sessionState?.state === "model_load" && store.modelLoad) {
    store.modelLoad.stopRequested = true; // lot E (E4)
  } else {
    const turn = activeTurn();
    if (turn) turn.stopRequested = true;
  }
  render();
  try {
    await postIntention("/api/intentions/stop", {});
  } catch {
    // The turn ends on its own; the next state event re-enables the composer.
  }
}

// ---------- LLM context pane: each call of the turn, what it read then what it produced (story 32) ----------
// The session cuts each context into sections (consecutive segments of one source) and says
// which prefix the previous call of the same context read already (AD-1, AD-9): the pane only
// lays them out. Three views: the grouped reading (default), the exact text sent (the join of
// the segments, or the chat body, byte for byte), and, in chat mode, the JSON body as a tree.

const CTX_MODE_STORAGE_KEY = "harness_lab.ctxMode";
const CTX_MODES = [
  ["simple", () => t("main.ctx.modes.simple")],
  ["grouped", () => t("main.ctx.modes.grouped")],
  ["exact", () => t("main.ctx.modes.exact")],
  ["body", () => t("main.ctx.modes.body")], // chat mode only
];

function loadCtxMode() {
  try {
    const saved = localStorage.getItem(CTX_MODE_STORAGE_KEY);
    if (CTX_MODES.some(([id]) => id === saved)) store.ctxMode = saved;
  } catch {
    // No storage: the grouped reading, until the user picks another view.
  }
}

function setCtxMode(mode) {
  store.ctxMode = mode;
  try {
    localStorage.setItem(CTX_MODE_STORAGE_KEY, mode);
  } catch {
    // No storage: the choice lasts until the page is reloaded.
  }
  renderContext();
}

const isChat = (p) => p?.body !== undefined && p?.body !== null;
// « Corps JSON » falls back on the grouped reading outside chat mode.
// E6 (H-17): until the user picks a view, module 1 opens on « Lecture simple » (when what the
// context holds is only the system prompt, the exchanges and the template: with a memory, a
// tool, an excerpt or an output of the model within the turn in it, the grouped reading stays
// the default: the simple reading would only name them); the choice, once made, is remembered
// and holds in every module.
const SIMPLE_KINDS = new Set(["system_prompt", "history", "user_message", "template"]);
function autoSimple(owner) {
  if (activeModule()?.key !== "m1" || !owner) return false;
  return ctxCalls(owner).every((c) => (c.context?.segments ?? []).every((s) => SIMPLE_KINDS.has(s.kind)));
}
function ctxMode(chat, owner) {
  const mode = store.ctxMode ?? (autoSimple(owner) ? "simple" : "grouped");
  return mode === "body" && !chat ? "grouped" : mode;
}

// A stable number per object, for the pane's rebuild key (a reconciled context, a call ended).
const objectIds = new WeakMap();
let nextObjectId = 1;
function objectId(o) {
  if (!o || typeof o !== "object") return 0;
  if (!objectIds.has(o)) objectIds.set(o, nextObjectId++);
  return objectIds.get(o);
}

// The turn and the context shown: the tab chosen (story 22), else the last turn with a context.
function ctxShown() {
  const turns = shownTurns().filter((t) => !store.compactedOut.has(t.id)); // V1.4 story 4
  const chosen = store.ctxView && turns.find((t) => t.id === store.ctxView.turn);
  const turn = chosen?.subs.get(store.ctxView.sub)?.context ? chosen : turns.findLast((t) => t.context);
  if (!turn) return null;
  const subs = [...turn.subs.values()].filter((s) => s.context);
  const view = store.ctxView?.turn === turn.id ? turn.subs.get(store.ctxView.sub) : null;
  const owner = view?.context ? view : turn;
  return { turn, subs, owner, chat: isChat(owner.context) };
}

const ctxCalls = (owner) => owner.steps.filter((s) => s.type === "call");

// The steps between a call and the next call of the same context (tools, hooks, errors).
function stepsAfter(owner, call) {
  const from = owner.steps.indexOf(call) + 1;
  const next = owner.steps.findIndex((s, i) => i >= from && s.type === "call");
  return owner.steps.slice(from, next < 0 ? undefined : next);
}

// « Vider la conversation » and « Réinitialiser »: the folds of calls that are gone.
function clearCtxFolds() {
  for (const set of [store.openSeen, store.jsonToggled, store.openExact]) set.clear();
}

// A call step clicked in Orchestration (story 34 selection): its call in Contexte LLM is
// brought into view, as its sections may sit far above (not on hover).
function revealCall(keys) {
  const id = keys.find((k) => k.startsWith("call:"))?.slice(5);
  if (!id) return;
  document.querySelector(`#ctx .ctx-call[data-call-id="${cssEscape(id)}"]`)?.scrollIntoView({ block: "nearest" });
}

// What the pane shows, as a key: it is rebuilt only when this changes (story 32), so an
// unfolded block, the keyboard focus and the scroll stay; the running call's text is patched.
function ctxKey(shown) {
  if (!shown) return JSON.stringify(["none", cleared()]);
  const { turn, owner, subs, chat } = shown;
  const calls = ctxCalls(owner);
  const last = calls.at(-1);
  return JSON.stringify([
    ctxMode(chat, owner),
    turn.id,
    turnNumber(turn),
    owner === turn ? "main" : owner.contextId,
    subs.map((s) => s.contextId),
    objectId(store.bricks),
    store.activeModel?.banner_text ?? null,
    calls.map((c) => [c.id, c.startedAt ?? null, objectId(c.context), objectId(c.ended), objectId(c.cut)]),
    owner.steps.length,
    last && !last.ended ? [Boolean(owner.reasoning), Boolean(owner.text)] : null,
    turn.status,
    turn.errors.length,
    owner.errors?.length ?? 0,
    owner.notices?.length ?? 0,
    Boolean(owner.overflow),
    objectId(owner.ended),
  ]);
}

let renderedCtxKey = null;
// The running call's nodes, patched in place at each delta: `{ owner, answer, reasoning, raw }`.
let ctxLive = null;
// V6: the sticky buttons' height, so that an element focused or scrolled to stays under them.
// A short pane (a phone) packs them tighter; too short to leave some reading under them (five
// panes side by side on a phone), it lets them scroll away with the text instead of covering it.
function fitCtxSticky() {
  const pane = document.getElementById("ctx");
  const head = pane.querySelector(":scope > .ctx-sticky");
  if (!head) return;
  head.classList.remove("is-tight", "is-static");
  let room = pane.clientHeight - head.offsetHeight;
  if (room < 80) {
    head.classList.add("is-tight");
    room = pane.clientHeight - head.offsetHeight;
    head.classList.toggle("is-static", room < 48);
  }
  pane.style.scrollPaddingTop = room < 48 ? "" : `${head.offsetHeight}px`;
}
// In the next frame: a size changed inside the observer's own call is reported as a loop.
const ctxStickySize = new ResizeObserver(() => requestAnimationFrame(fitCtxSticky));

function renderContext() {
  const pane = document.getElementById("ctx");
  if (store.compare) {
    renderedCtxKey = null;
    ctxLive = null;
    ctxStickySize.disconnect();
    pane.style.scrollPaddingTop = "";
    renderCompare(pane);
    return;
  }
  const shown = ctxShown();
  const key = ctxKey(shown);
  // Streaming (EXPERIENCE.md): the scroll follows the end of the text, unless the user went up.
  const atEnd = pane.scrollHeight - pane.scrollTop - pane.clientHeight < 40;
  if (key !== renderedCtxKey) {
    renderedCtxKey = key;
    // The rebuild would drop keyboard focus (e.g. on the view switch) and the scroll: restore them.
    const focusKey = pane.contains(document.activeElement) ? document.activeElement.dataset.focusKey : null;
    const scroll = pane.scrollTop;
    ctxLive = null;
    renderContextBody(pane, shown);
    fitCtxSticky(); // before the next frame: the rebuilt band never shows at the wrong size
    pane.scrollTop = scroll;
    if (focusKey) quietFocus(pane.querySelector(`[data-focus-key="${cssEscape(focusKey)}"]`));
  }
  if (ctxLive) {
    const { owner } = ctxLive;
    if (ctxLive.answer) setText(ctxLive.answer, owner.text);
    if (ctxLive.reasoning) setText(ctxLive.reasoning, owner.reasoning);
    if (ctxLive.raw) setText(ctxLive.raw, owner.reasoning + owner.text || "…");
    if (atEnd) pane.scrollTop = pane.scrollHeight;
  }
}

function renderContextBody(pane, shown) {
  ctxStickySize.disconnect();
  pane.style.scrollPaddingTop = "";
  pane.innerHTML = "";
  if (!shown) {
    pane.appendChild(emptyNote(cleared() ? clearedText() : noTurnText()));
    return;
  }
  const { turn, subs, owner, chat } = shown;
  // Story 19: « Agent principal » / « Sous-agent sub1 », one tab per sub-agent (story 22);
  // what follows is the selected tab's panel. V6: the tabs and the reading buttons stay
  // together at the top of the pane while it scrolls.
  const head = el("div", "ctx-sticky");
  pane.appendChild(head);
  ctxStickySize.observe(pane);
  ctxStickySize.observe(head);
  if (subs.length) {
    const tabs = ctxViewSwitch(turn, subs, owner === turn ? null : owner);
    const panel = el("div", "ctx-view-panel");
    panel.id = "ctx-view-panel";
    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", tabs.querySelector("[aria-selected='true']").id);
    head.appendChild(tabs);
    pane.appendChild(panel);
    pane = panel;
  }
  head.appendChild(ctxModeSwitch(chat, owner));
  const p = owner.context;
  if (owner === turn) {
    if (chat) {
      // Chat mode: the context is the JSON body sent to the provider (FR-43).
      const banner = store.activeModel?.banner_text ?? t("main.ctx.cloud_banner");
      pane.appendChild(el("p", "ctx-banner", banner));
    }
    // AD-4: the provider's total replaces the sum of the segments, it is not added to it.
    const source = p.usage_source === "api" ? t("main.ctx.source_api") : t("main.ctx.source_sum");
    pane.appendChild(
      el(
        "p",
        "ctx-total",
        t("main.ctx.total", {
          owner: turnName(turn),
          approx: approxTotal(p),
          used: p.used,
          source,
          window: p.window,
          reserve: p.reserve,
        })
      )
    );
    appendBrickNote(pane, p);
    if (p.uncertain_text) pane.appendChild(el("p", "bubble-note", p.uncertain_text));
    if (p.uncompressed_used != null) {
      // Story 20: the session's total without compression, next to the one sent (FR-31).
      pane.appendChild(
        pictoEl(
          "p",
          "ctx-compressed-total",
          "compress",
          t("main.ctx.without_compression", { uncompressed: p.uncompressed_used, sent: `${approxTotal(p)}${fmt(p.used)}` })
        )
      );
    }
  } else {
    pane.appendChild(
      el(
        "p",
        "ctx-total",
        t("main.ctx.total", {
          owner: t("main.ctx.subagent", { id: owner.contextId }),
          approx: approxTotal(p),
          used: p.used,
          source: t("main.ctx.source_sum"),
          window: p.window,
          reserve: p.reserve,
        })
      )
    );
    if (owner.model) pane.appendChild(el("p", "subagent-model-line", t("main.subagent.model.named", { model: owner.model.label })));
    appendBrickNote(pane, p);
    if (owner.ended) {
      pane.appendChild(el("p", "subagent-saving", `${t("main.ctx.stays_in_subagent")} ${subSaving(owner.ended)}`));
    }
  }
  pane.appendChild(renderCalls(owner, turn, chat));
  for (const notice of owner === turn ? [] : owner.notices) pane.appendChild(el("p", "bubble-note", notice));
  for (const error of owner.errors) pane.appendChild(el("p", "bubble-note is-error", error));
}

// « Lecture groupée », « Texte exact », and « Corps JSON » in chat mode: remembered by the
// browser, a reading comfort, not a state of the harness.
function ctxModeSwitch(chat, owner) {
  const group = el("div", "ctx-view-mode");
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", t("main.ctx.mode_label"));
  const current = ctxMode(chat, owner);
  for (const [id, label] of CTX_MODES) {
    if (id === "body" && !chat) continue;
    const button = el("button", "ctx-mode-button", label());
    button.type = "button";
    button.setAttribute("aria-pressed", String(current === id));
    button.dataset.focusKey = `ctxmode:${id}`;
    button.addEventListener("click", () => setCtxMode(id));
    group.appendChild(button);
  }
  return group;
}

// The calls of the context shown, numbered, each what it read then what it produced; between
// two calls, what the harness did (EXPERIENCE.md > context-call).
function renderCalls(owner, turn, chat) {
  const list = el("div", "ctx-calls");
  const calls = ctxCalls(owner);
  const mode = ctxMode(chat, owner);
  calls.forEach((call, i) => {
    const last = i === calls.length - 1;
    const section = el("section", "ctx-call");
    section.dataset.callId = call.id;
    section.setAttribute("aria-label", t("main.ctx.call_of", { n: String(i + 1), total: String(calls.length) }));
    section.appendChild(callHead(call, i, calls.length, owner, turn, last));
    if (mode === "exact") {
      section.append(...exactParts(call, owner, last, turn));
    } else {
      section.appendChild(
        mode === "body" ? bodyPart(call) : mode === "simple" ? simplePart(call, chat) : readPart(call, turn, chat)
      );
      section.appendChild(producedPart(call, owner, turn, last));
    }
    list.appendChild(section);
    if (!last) list.appendChild(betweenLine(owner, turn, call, calls[i + 1], i + 2));
  });
  return list;
}

// « Appel i sur n », then the call's figures, from its `model_call_ended` (AD-1): read,
// evaluated by the engine (« non communiqué » when it cannot say), produced.
function callHead(call, i, n, owner, turn, last) {
  const head = el("header", "ctx-call-head");
  head.appendChild(el("h3", "ctx-call-title", t("main.ctx.call_of", { n: String(i + 1), total: String(n) })));
  const ended = call.ended;
  const p = call.context;
  let figures;
  if (ended) {
    const guess = approx(ended.usage_source === "estimate");
    const evaluated = ended.evaluated_tokens == null ? t("main.ctx.not_reported") : fmt(ended.evaluated_tokens);
    figures = t("main.ctx.call_figures", {
      read: `${guess}${fmt(ended.prompt_tokens)}`,
      evaluated,
      produced: `${guess}${fmt(ended.output_tokens)}`,
    });
  } else {
    const running = last && turn.status === null && !owner.ended && !owner.overflow;
    const state =
      last && owner.overflow
        ? t("main.ctx.call_state.not_sent")
        : running
          ? t("main.ctx.call_state.running")
          : t("main.ctx.call_state.no_answer");
    figures = t("main.ctx.call_read", { read: `${approxTotal(p)}${fmt(p.used)}`, state });
  }
  head.appendChild(el("p", "ctx-call-figures", figures));
  return head;
}

// E6 (H-17): « Hors brique » said where it shows, in one written line (the gauge's legend,
// the sections' margins and the comparison use the same words); only when the context holds
// something no brick provides.
function appendBrickNote(pane, p) {
  // The gauge's rule (`discipline_of`): no brick, or a brick missing from the table.
  if (!(p.segments ?? []).some((s) => (s.discipline ?? (s.brick ? "" : "neutral")) === "neutral")) return;
  pane.appendChild(el("p", "ctx-brick-note", t("main.ctx.brick_note", { name: DISCIPLINE_NAMES.neutral })));
}

// ---- « Lecture simple » (E6): the system prompt, the exchanges, the messages ----

// What a segment says, as the model reads it: the chat body's fragments are decoded.
const segmentText = (s, chat) => (chat ? decodeFragment(s.text) : s.text);

// The three things a first turn is made of, each as the text itself (never summarised); what
// this reading leaves out is named, with a click to the exact text: nothing is hidden.
function simplePart(call, chat) {
  const p = call.context;
  const part = el("div", "ctx-read ctx-simple");
  part.appendChild(el("h4", "ctx-part-title", t("main.ctx.read_title")));
  const groups = [
    ["system_prompt", "main.ctx.simple.system"],
    ["history", "main.ctx.simple.history"],
    ["user_message", "main.ctx.simple.messages"],
  ];
  for (const [kind, title] of groups) {
    const segments = p.segments.filter((s) => s.kind === kind);
    if (!segments.length) continue;
    const block = el("div", "ctx-simple-block");
    block.dataset.simple = kind;
    setLinks(block, [...segments.flatMap((s) => [s.brick, s.component]), `call:${call.id}`]);
    block.appendChild(el("h5", "ctx-simple-title", t(title)));
    for (const s of segments) {
      // A label of its own (the compaction's summary, in the history) stays said.
      if (kind === "history" && s.label_text && s.label_text !== t(title)) {
        block.appendChild(el("p", "ctx-simple-label", s.label_text));
      }
      block.appendChild(el("pre", "ctx-simple-text", segmentText(s, chat)));
    }
    part.appendChild(block);
  }
  const left = [...new Set(p.segments.filter((s) => !["system_prompt", "history", "user_message", "template"].includes(s.kind)).map((s) => s.label_text))];
  if (p.segments.some((s) => s.kind === "template")) left.push(t("main.ctx.simple.template"));
  const note = el("p", "ctx-simple-note");
  note.append(left.length ? t("main.ctx.simple.left_out", { what: left.join(", ") }) : t("main.ctx.simple.nothing_else"));
  const exact = el("button", "ctx-mode-button ctx-simple-exact", t("main.ctx.simple.see_exact"));
  exact.type = "button";
  // The rebuild puts the focus back on « Texte exact », the view this button opens.
  exact.dataset.focusKey = "ctxmode:exact";
  exact.addEventListener("click", () => setCtxMode("exact"));
  note.append(" ", exact);
  part.appendChild(note);
  return part;
}

// ---- « Lu » : the grouped reading ----

// Sections from an older journal (no `sections`): one per segment, nothing summed (AD-1).
function fallbackSections(p) {
  return p.segments.map((s, i) => ({
    start: i,
    end: i + 1,
    kind: s.kind,
    label_text: s.label_text,
    brick: s.kind === "template" ? null : s.brick,
    discipline: s.discipline || "neutral",
    tokens: s.tokens,
    template_tokens: 0,
    estimated: s.estimated,
    seen: false,
  }));
}

// The JSON of the exact text, for the display only: balanced, aware of strings, accepted by
// `JSON.parse` and worth a tree (`treeWorthy`); the first one wins, never nested. A JSON cut
// or invalid stays text. `[start, end, value]`, in characters of `text`. Linear in practice:
// a bracket that cannot close is skipped, and a bracket closed during an earlier scan reuses
// its closing position (the scan from it is the suffix of that scan).
function jsonSpans(text) {
  const spans = [];
  const closeAt = new Map(); // opening position -> position after its closing bracket
  const failed = new Set(); // opening positions that can never close
  let i = 0;
  while (i < text.length) {
    const c = text[i];
    if ((c !== "{" && c !== "[") || failed.has(i)) {
      i += 1;
      continue;
    }
    if (!closeAt.has(i)) {
      const stack = []; // [position, closing bracket]
      let inString = false;
      let j = i;
      for (; j < text.length; j++) {
        const d = text[j];
        if (inString) {
          if (d === "\\") j += 1;
          else if (d === '"') inString = false;
        } else if (d === '"') {
          inString = true;
        } else if (d === "{" || d === "[") {
          stack.push([j, d === "{" ? "}" : "]"]);
        } else if (d === "}" || d === "]") {
          const top = stack.at(-1);
          if (!top || top[1] !== d) break; // a mismatch: nothing still open here can close
          stack.pop();
          closeAt.set(top[0], j + 1);
          if (!stack.length) break;
        }
      }
      for (const [position] of stack) failed.add(position);
    }
    const end = closeAt.get(i);
    const value = end ? parseJson(text.slice(i, end)) : undefined;
    if (value !== undefined && treeWorthy(value, end - i)) {
      spans.push([i, end, value]);
      i = end;
    } else {
      i += 1;
    }
  }
  return spans;
}

// Worth a tree: an object of at least 2 keys or 40 characters, or an array holding at least
// one object, of 40 characters or more; a `[1, 2]` in prose stays text.
function treeWorthy(value, length) {
  if (Array.isArray(value)) {
    return length >= 40 && value.some((v) => v !== null && typeof v === "object" && !Array.isArray(v));
  }
  return Object.keys(value).length >= 2 || length >= 40;
}

// A non-empty object or array, else `undefined`.
function parseJson(text) {
  try {
    const value = JSON.parse(text);
    if (value !== null && typeof value === "object" && Object.keys(value).length) return value;
  } catch {
    // Not JSON: shown as text.
  }
  return undefined;
}

// Chat mode: the body is one JSON, cut into fragments that are not JSON on their own (a tool
// definition: `name","parameters":{…},"description":"…`). Only the definitions of its
// top-level `tools` array get a tree, as `jsonSpans` gives them; the messages keep theirs.
function toolSpans(text) {
  const range = topLevelValue(text, "tools");
  if (!range) return [];
  const [a, b] = range;
  return jsonSpans(text.slice(a + 1, b - 1)).map(([x, y, value]) => [a + 1 + x, a + 1 + y, value]);
}

// `[start, end]` of the object or array under `key` in the top-level object of `text`
// (a JSON written without blanks, as the body is), aware of strings; `null` when absent.
function topLevelValue(text, key) {
  const quoted = JSON.stringify(key);
  let depth = 0;
  let inString = false;
  let from = -1; // where the current string opened
  let isKey = false; // the last string closed at depth 1 is `key`, followed by `:`
  let start = -1;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (inString) {
      if (c === "\\") i += 1;
      else if (c === '"') {
        inString = false;
        isKey = depth === 1 && text[i + 1] === ":" && text.slice(from, i + 1) === quoted;
      }
    } else if (c === '"') {
      inString = true;
      from = i;
    } else if (c === "{" || c === "[") {
      if (depth === 1 && isKey) start = i;
      depth += 1;
    } else if (c === "}" || c === "]") {
      depth -= 1;
      if (depth === 1 && start >= 0) return [start, i + 1];
    } else if (c === ",") {
      isKey = false;
    }
  }
  return null;
}

// Chat mode: a fragment of the body is inside a JSON string (sentinels, AD-4); decoded for the
// display, raw text when it is not a whole string (a fragment spanning JSON syntax).
function decodeFragment(text) {
  try {
    const value = JSON.parse(`"${text}"`);
    return typeof value === "string" ? value : text;
  } catch {
    return text;
  }
}

// The rows of a context's grouped reading, computed once per payload: one per section, except
// sections touched by one JSON of the exact text (locally; a tool definition in chat mode),
// merged into one row whose margin
// stacks their labels (Qwen3.5's `<tools>`: the JSON syntax falls in the template). Never a
// merge across the « déjà lu » boundary, where the JSON stays text.
const readingCache = new WeakMap();
function readingRows(p, chat) {
  const cached = readingCache.get(p);
  if (cached) return cached;
  const offsets = [0];
  for (const segment of p.segments) offsets.push(offsets.at(-1) + segment.text.length);
  const sections = (p.sections ?? []).length ? p.sections : fallbackSections(p);
  const text = p.segments.map((s) => s.text).join("");
  const seenAt = offsets[p.seen_segments ?? 0];
  const spans = (chat ? toolSpans(text) : jsonSpans(text)).filter(([a, b]) => !(a < seenAt && seenAt < b));
  const from = (s) => offsets[s.start];
  const to = (s) => offsets[s.end];
  const joined = new Array(sections.length).fill(false); // section k shares a row with k + 1
  for (const [a, b] of spans) {
    let k = sections.findIndex((s) => to(s) > a);
    if (k < 0) continue;
    while (k + 1 < sections.length && from(sections[k + 1]) < b) joined[k++] = true;
  }
  const rows = [];
  let group = [];
  sections.forEach((section, k) => {
    group.push(section);
    if (joined[k]) return;
    const start = group[0].start;
    const end = group.at(-1).end;
    const [a, b] = [offsets[start], offsets[end]];
    rows.push({ sections: group, start, end, from: a, to: b, seen: group[0].seen, json: spans.filter(([x, y]) => x >= a && y <= b) });
    group = [];
  });
  const reading = { rows, offsets, text };
  readingCache.set(p, reading);
  return reading;
}

function readPart(call, turn, chat) {
  const p = call.context;
  const part = el("div", "ctx-read");
  part.appendChild(el("h4", "ctx-part-title", t("main.ctx.read_title")));
  const reading = readingRows(p, chat);
  const seen = p.seen_segments ?? 0;
  if (seen > 0) {
    // What the previous call of this context read already, folded (its key remembered).
    const key = `seen:${call.id}`;
    const details = el("details", "ctx-seen");
    details.open = store.openSeen.has(key);
    const seenRows = reading.rows.filter((r) => r.seen);
    const k = seenRows.length; // the rows shown inside the fold, JSON merges included
    const summary = el("summary", "", t("main.ctx.seen", { count: k, tokens: p.seen_tokens }));
    summary.dataset.focusKey = key;
    details.appendChild(summary);
    details.addEventListener("toggle", () => {
      if (details.open) store.openSeen.add(key);
      else store.openSeen.delete(key);
    });
    for (const row of seenRows) details.appendChild(sectionRow(p, reading, row, call, turn, chat, false));
    part.appendChild(details);
  }
  for (const row of reading.rows.filter((r) => !r.seen)) {
    part.appendChild(sectionRow(p, reading, row, call, turn, chat, seen > 0));
  }
  return part;
}

// The DESIGN.md colour token of a segment type (its gauge group), for the swatch.
function kindColor(p, kind) {
  const group = p.breakdown.find((item) => item.kinds.includes(kind))?.group ?? kind;
  return GROUP_COLORS[group] || "--color-muted";
}

const tokensFr = (n, estimated) => `${approx(estimated)}${t("common.count.token", { count: n })}`;

function sectionLabel(s) {
  const count = s.end - s.start;
  const brick = s.brick ? brickName(s.brick) : t("main.ctx.no_brick");
  // « Prompt système · Prompt système », « Extraits RAG · RAG »: the brick said once.
  const source = s.brick && s.label_text.toLowerCase().includes(brick.toLowerCase()) ? "" : ` · ${brick}`;
  return (
    `${s.label_text}${source} · ${tokensFr(s.tokens, s.estimated)}` +
    (s.template_tokens ? ` ${t("main.ctx.of_template", { tokens: s.template_tokens })}` : "") +
    (count > 1 ? ` · ${t("common.count.segment", { count })}` : "")
  );
}

// One row: the margin (discipline rule, type swatch, label and tokens of each section), then
// the continuous text, one span per segment (its label and tokens in the tooltip). The margin
// is the row's one control (a button, `aria-pressed`, named short): the text stays plain
// readable content, and the row's own controls (JSON, compression) are never nested in it.
function sectionRow(p, reading, row, call, turn, chat, marked) {
  const node = el("div", "ctx-section");
  const segments = p.segments.slice(row.start, row.end);
  node.dataset.discipline = row.sections.find((s) => s.discipline && s.discipline !== "neutral")?.discipline ?? "neutral";
  node.style.setProperty("--segment-color", `var(${kindColor(p, row.sections[0].kind)})`);
  // Story 34: its segments' bricks and components, and its own call; its margin selects it.
  setLinks(node, [...segments.flatMap((s) => [s.brick, s.component]), `call:${call.id}`]);
  const id = `section:${call.id}:${row.start}`;
  const margin = el("div", "ctx-section-margin");
  if (marked) {
    node.classList.add("is-new");
    margin.appendChild(el("span", "ctx-new-badge", t("main.ctx.new")));
  }
  const control = el("button", "ctx-section-select");
  control.type = "button";
  control.dataset.focusKey = id;
  for (const section of row.sections) {
    const label = el("span", "ctx-section-label");
    label.style.setProperty("--segment-color", `var(${kindColor(p, section.kind)})`);
    const swatch = el("span", "swatch");
    swatch.setAttribute("aria-hidden", "true");
    label.append(swatch, el("span", "", sectionLabel(section)));
    control.appendChild(label);
    // A section over several components (the tools of one brick) names them.
    const components = [
      ...new Set(p.segments.slice(section.start, section.end).map((s) => s.component).filter(Boolean)),
    ];
    if (components.length > 1) control.appendChild(el("span", "ctx-section-components", components.join(", ")));
  }
  const first = row.sections[0];
  selectOnActivate(control, id, `${first.label_text} · ${tokensFr(first.tokens, first.estimated)}${row.sections.length > 1 ? ` ${t("main.ctx.and_more", { more: row.sections.length - 1 })}` : ""}`);
  margin.appendChild(control);
  const main = el("div", "ctx-section-main");
  const pre = el("pre", "ctx-section-text");
  if (chat) appendChatText(pre, p, reading, row, call);
  else appendLocalText(pre, p, reading, row, call);
  main.appendChild(pre);
  for (const segment of segments) {
    if (!segment.compressed_from) continue;
    // Story 20: a compressed segment, and what it was before (AD-22).
    const was = segment.compressed_from;
    const tokens = `${approx(was.estimated)}${t("main.ctx.tokens", { tokens: was.tokens_before })}`;
    node.classList.add("ctx-compressed");
    margin.appendChild(pictoEl("span", "ctx-compressed-badge", "compress", t("main.ctx.compressed_badge", { tokens })));
    const text = textBefore(turn, was);
    if (text !== null) {
      const key = `before:${call.id}:${segment.id}`; // its unfolding kept like the other folds
      const before = el("details");
      before.open = store.openExact.has(key);
      before.addEventListener("toggle", () => {
        if (before.open) store.openExact.add(key);
        else store.openExact.delete(key);
      });
      const summary = el("summary", "", t("main.ctx.before_compression", { tokens }));
      summary.dataset.focusKey = key;
      before.append(summary, el("pre", "", text));
      main.appendChild(before);
    }
  }
  node.append(margin, main);
  return node;
}

function segmentSpan(segment, text) {
  const span = el("span", segment.kind === "template" ? "ctx-seg is-template" : "ctx-seg", text);
  span.dataset.segmentId = segment.id;
  span.title = `${segment.label_text} · ${tokensFr(segment.tokens, segment.estimated)}`;
  return span;
}

// Locally: the exact text of the row, each JSON found replaced by its tree (its exact text a
// click away), the rest one span per segment piece.
function appendLocalText(pre, p, reading, row, call) {
  const { offsets, text } = reading;
  const plain = (a, b) => {
    for (let k = row.start; k < row.end; k++) {
      const x = Math.max(a, offsets[k]);
      const y = Math.min(b, offsets[k + 1]);
      if (x < y) pre.appendChild(segmentSpan(p.segments[k], text.slice(x, y)));
    }
  };
  let at = row.from;
  for (const [a, b, value] of row.json) {
    plain(at, a);
    pre.appendChild(jsonBlock(value, text.slice(a, b), `${call.id}:${a}`));
    at = b;
  }
  plain(at, row.to);
}

// Chat mode: the JSON syntax (template) in ink-soft, each fragment decoded (a template piece
// inside a string too, the `\n\n` between two parts; JSON syntax stays as sent), and a tree
// when the fragment is itself JSON (a tool result, arguments). A tool definition found by
// `toolSpans` is replaced by its tree, as locally.
function appendChatText(pre, p, reading, row, call) {
  const { text } = reading;
  let at = row.from;
  for (const [a, b, value] of row.json) {
    appendChatPieces(pre, p, reading, row, call, at, a);
    pre.appendChild(jsonBlock(value, text.slice(a, b), `${call.id}:${a}`));
    at = b;
  }
  appendChatPieces(pre, p, reading, row, call, at, row.to);
}

// The row's segments between `from` and `to`, each decoded; a segment cut by a tree keeps
// only its decoded piece.
function appendChatPieces(pre, p, reading, row, call, from, to) {
  const { offsets } = reading;
  for (let k = row.start; k < row.end; k++) {
    const segment = p.segments[k];
    const x = Math.max(from, offsets[k]);
    const y = Math.min(to, offsets[k + 1]);
    if (x >= y) continue;
    if (segment.kind === "template" || y - x < segment.text.length) {
      pre.appendChild(segmentSpan(segment, decodeFragment(segment.text.slice(x - offsets[k], y - offsets[k]))));
      continue;
    }
    const decoded = decodeFragment(segment.text);
    const trimmed = decoded.trim();
    const value = /^[[{]/.test(trimmed) ? parseJson(trimmed) : undefined;
    if (value !== undefined && treeWorthy(value, trimmed.length)) {
      const block = jsonBlock(value, segment.text, `${call.id}:${reading.offsets[k]}`);
      block.dataset.segmentId = segment.id;
      pre.appendChild(block);
    } else {
      pre.appendChild(segmentSpan(segment, decoded));
    }
  }
}

// A JSON of the context: its tree, and « Texte exact », the substring sent.
function jsonBlock(value, exact, key) {
  const block = el("span", "ctx-json");
  const exactKey = `jsonexact:${key}`;
  const shown = store.openExact.has(exactKey);
  const toggle = el("button", "ctx-json-exact-toggle", t("main.ctx.modes.exact"));
  toggle.type = "button";
  toggle.dataset.focusKey = exactKey;
  toggle.setAttribute("aria-pressed", String(shown));
  const raw = el("span", "ctx-json-exact", exact);
  raw.hidden = !shown;
  toggle.addEventListener("click", () => {
    const on = !store.openExact.has(exactKey);
    if (on) store.openExact.add(exactKey);
    else store.openExact.delete(exactKey);
    toggle.setAttribute("aria-pressed", String(on));
    raw.hidden = !on;
  });
  block.append(toggle, jsonTree(value, key), raw);
  return block;
}

// A JSON tree in native JS (no library, AD-18): a `details` per object or array, the root
// open and the others folded by default (lot 1 of 2026-10-04), its folding kept by key; keys, strings and literals in their classes.
function jsonTree(value, key) {
  const tree = el("span", "json-tree");
  tree.appendChild(jsonNode(value, undefined, `json:${key}`, true, true));
  return tree;
}

function jsonNode(value, name, path, last, root = false) {
  const head = [];
  if (typeof name === "string") head.push(el("span", "json-key", JSON.stringify(name)), el("span", "json-punct", ": "));
  const comma = () => (last ? [] : [el("span", "json-punct", ",")]);
  if (value !== null && typeof value === "object") {
    const isArray = Array.isArray(value);
    const entries = isArray ? value.map((v, i) => [i, v]) : Object.entries(value);
    const [open, close] = isArray ? ["[", "]"] : ["{", "}"];
    if (!entries.length) {
      const leaf = el("span", "json-leaf");
      leaf.append(...head, el("span", "json-punct", `${open}${close}`), ...comma());
      return leaf;
    }
    const node = el("details", "json-node");
    // Open by default: the root only; `jsonToggled`, the paths whose state the user inverted.
    node.open = root !== store.jsonToggled.has(path);
    node.addEventListener("toggle", () => {
      if (node.open !== root) store.jsonToggled.add(path);
      else store.jsonToggled.delete(path);
    });
    const summary = el("summary", "json-summary");
    summary.dataset.focusKey = path;
    const count = entries.length;
    const noun = isArray ? t("main.ctx.json_items", { count }) : t("main.ctx.json_keys", { count });
    // Folded, an object with a string `name` says it (a tool's definition, a tool call:
    // native or MCP at a glance, lot of 2026-10-05).
    const folded = el("span", "json-folded");
    if (!isArray && typeof value.name === "string") {
      folded.append(" ", el("span", "json-folded-name", jsonString(value.name)));
    }
    folded.append(` … ${close} ${noun}`);
    summary.append(...head, el("span", "json-punct", open), folded);
    const children = el("span", "json-children");
    entries.forEach(([k, v], i) => {
      children.appendChild(jsonNode(v, isArray ? undefined : k, `${path}/${encodeURIComponent(k)}`, i === count - 1));
    });
    const end = el("span", "json-close");
    end.append(el("span", "json-punct", close), ...comma());
    node.append(summary, children, end);
    return node;
  }
  const leaf = el("span", "json-leaf");
  const literal = typeof value === "string" ? el("span", "json-string", jsonString(value)) : el("span", "json-literal", JSON.stringify(value));
  leaf.append(...head, literal, ...comma());
  return leaf;
}

// A string of the tree, quoted and escaped, except its line breaks, shown as such (an MCP
// tool's documentation spans lines); « Texte exact » keeps the `\n`.
function jsonString(value) {
  return `"${value
    .split("\n")
    .map((line) => JSON.stringify(line).slice(1, -1))
    .join("\n")}"`;
}

// « Corps JSON » (chat mode): the body sent, as a tree.
function bodyPart(call) {
  const part = el("div", "ctx-read ctx-body");
  part.appendChild(el("h4", "ctx-part-title", t("main.ctx.body_sent")));
  const value = parseJson(call.context.body ?? "");
  part.appendChild(value === undefined ? el("pre", "ctx-exact", call.context.body ?? "") : jsonTree(value, `body:${call.id}`));
  return part;
}

// « Texte exact »: the join of the segments (the prompt sent, AD-4; the body in chat mode),
// then the raw output, without colour nor margin. An earlier call's text is folded.
function exactParts(call, owner, last, turn) {
  const p = call.context;
  const exact = el("pre", "ctx-exact", isChat(p) ? p.body : p.segments.map((s) => s.text).join(""));
  const nodes = [];
  if (last) {
    nodes.push(el("h4", "ctx-part-title", t("main.ctx.exact_read")), exact);
  } else {
    const key = `exact:${call.id}`;
    const details = el("details", "ctx-exact-fold");
    details.open = store.openExact.has(key);
    const summary = el("summary", "", t("main.ctx.exact_read_fold", { tokens: `${approxTotal(p)}${fmt(p.used)}` }));
    summary.dataset.focusKey = key;
    details.addEventListener("toggle", () => {
      if (details.open) store.openExact.add(key);
      else store.openExact.delete(key);
    });
    details.append(summary, exact);
    nodes.push(details);
  }
  nodes.push(el("h4", "ctx-part-title", t("main.ctx.raw_title")));
  let raw;
  if (call.ended) raw = el("pre", "ctx-raw", call.ended.raw_output);
  else if (last && owner.overflow) raw = el("pre", "ctx-raw", t("main.ctx.no_call_overflow"));
  else if (last && call.startedAt != null) {
    // Only once its `model_call_started` came: before, the deltas are the previous call's.
    raw = el("pre", "ctx-raw", owner.reasoning + owner.text || "…");
    ctxLive = { ...(ctxLive ?? { owner }), raw };
  } else raw = el("pre", "ctx-raw", ctxRunning(owner, turn) ? "…" : "");
  nodes.push(raw);
  return nodes;
}

// ---- « Produit » : what the call itself produced, on its own background ----

function producedBlock(className, kind, links) {
  const block = el("div", `ctx-produced ${className}`);
  block.dataset.discipline = "model";
  setLinks(block, links);
  const head = el("div", "ctx-produced-head");
  head.append(el("span", "ctx-produced-tag", t("main.ctx.produced.tag")), el("span", "ctx-produced-kind", kind));
  block.appendChild(head);
  return block;
}

// Chat mode's `arguments` is the JSON string the provider emitted: decoded for the tree.
function decodeArguments(args) {
  if (typeof args !== "string") return args;
  try {
    return JSON.parse(args);
  } catch {
    return args;
  }
}

// The turn (or the sub-agent) still running, its last call not answered yet.
const ctxRunning = (owner, turn) => turn.status === null && !owner.ended && !owner.overflow;

function producedPart(call, owner, turn, last) {
  const part = el("div", "ctx-produced-list");
  const ended = call.ended;
  if (!ended && last && owner.overflow) {
    part.appendChild(el("p", "ctx-produced-none", t("main.ctx.no_call_overflow")));
    return part;
  }
  // The running call: the live deltas, patched in place by `renderContext`; only once its
  // `model_call_started` came (a chat call may wait for its provider's pacing, and the
  // deltas held until then are the previous call's).
  const live = !ended && last && call.startedAt != null;
  if (!ended && !live) {
    // Not sent yet: a note while it waits, nothing once the turn stopped.
    if (last && ctxRunning(owner, turn)) {
      part.appendChild(el("p", "ctx-produced-none", t("main.ctx.produced.waiting_send")));
    }
    return part;
  }
  if (live) ctxLive = { ...(ctxLive ?? {}), owner };
  const reasoning = ended ? ended.reasoning : owner.reasoning;
  const text = ended ? ended.text : owner.text;
  const links = [`call:${call.id}`];
  if (reasoning) {
    // FR-9: always here, whatever the Vue humain option says; folded by default.
    const block = producedBlock("is-reasoning", t("main.ctx.produced.reflection"), [...links, "reasoning"]);
    const details = reasoningBlock(reasoning, `ctx:${call.id}`, t("main.ctx.produced.show_reasoning"));
    block.appendChild(details);
    part.appendChild(block);
    if (live) ctxLive.reasoning = details.querySelector(".reasoning-text");
  }
  // Lot C: the harness closed the reasoning at its budget and relaunched the same call.
  if (call.cut) part.appendChild(pictoEl("p", "ctx-harness-note", "gear", t("main.ctx.produced.harness_note", { message: call.cut.message_text })));
  if (text) {
    const block = producedBlock("is-answer", t("main.ctx.produced.answer"), links);
    const pre = el("pre", "ctx-produced-text", text);
    block.appendChild(pre);
    part.appendChild(block);
    if (live) ctxLive.answer = pre;
  }
  (ended?.tool_calls ?? []).forEach((toolCall, i) => {
    const block = producedBlock("is-tool-call", t("main.ctx.produced.tool_call"), links);
    block.appendChild(jsonTree({ name: toolCall.name, arguments: decodeArguments(toolCall.arguments) }, `tool:${call.id}:${i}`));
    part.appendChild(block);
  });
  // A malformed tool call reaches no `tool_calls`: its raw output is what the model produced.
  const malformed = stepsAfter(owner, call).some((s) => s.type === "tool_call_malformed");
  if (ended?.raw_output && (malformed || !part.childElementCount)) {
    const block = producedBlock("is-answer is-raw", malformed ? t("main.ctx.produced.raw_malformed") : t("main.ctx.produced.raw"), links);
    block.appendChild(el("pre", "ctx-produced-text", ended.raw_output));
    part.appendChild(block);
  }
  if (!part.childElementCount) {
    part.appendChild(el("p", "ctx-produced-none", live && ctxRunning(owner, turn) ? t("main.ctx.produced.waiting_output") : t("main.ctx.produced.none")));
  }
  return part;
}

// Between two calls: what the harness ran (only the tools that started), what it refused
// (a malformed call, a call blocked by a hook), and that the next call reads it; for a
// delegation, the sub-agent's tab.
function betweenLine(owner, turn, call, next, nextNumber) {
  const steps = stepsAfter(owner, call);
  const tools = steps.filter((s) => s.type === "tool");
  const names = [
    ...new Set(tools.map((s) => (s.started.tool === "delegate" ? t("main.ctx.between.delegation") : toolLabel(s.started.tool)))),
  ];
  const blocked = steps.filter((s) => s.type === "hook" && s.payload.decision === "block");
  const malformed = steps.some((s) => s.type === "tool_call_malformed");
  const parts = [];
  if (names.length) parts.push(t("main.ctx.between.runs", { tools: joinList(names) }));
  if (blocked.length) {
    parts.push(t("main.ctx.between.refuses", { count: blocked.length, hooks: joinList(blocked.map((s) => s.payload.hook_text)) }));
  }
  if (malformed) parts.push(t("main.ctx.between.refuses_malformed"));
  const nextCall = String(nextNumber);
  let text;
  if (!parts.length) text = t("main.ctx.between.relaunch", { call: nextCall });
  else if (names.length && parts.length === 1) text = t("main.ctx.between.result_read", { action: parts[0], call: nextCall });
  else if (names.length) text = t("main.ctx.between.results_read", { actions: joinList(parts), call: nextCall });
  else text = t("main.ctx.between.refusal_read", { actions: joinList(parts), call: nextCall });
  const line = el("div", "ctx-between");
  line.appendChild(pictoEl("p", "", "gear", text));
  if (owner === turn) {
    for (const step of tools.filter((s) => s.sub?.context)) {
      const show = el("button", "subagent-show", t("main.ctx.between.show_subagent", { id: step.sub.contextId }));
      show.type = "button";
      show.dataset.focusKey = `ctxsub:${step.sub.contextId}`;
      show.addEventListener("click", () => showSubContext(turn.id, step.sub.contextId));
      line.appendChild(show);
    }
  }
  return line;
}

// Story 20: the text a compressed segment had before, kept once by its compression step.
function textBefore(turn, was) {
  const step = turn?.steps.find((s) => s.type === "compression" && s.stepId === was.step_id);
  return step?.ended?.items[was.item]?.text_before ?? null;
}

// Story 19 (EXPERIENCE: Sous-agent au travail), story 22 (M6): tabs, `aria-selected` on the
// one shown. No arrow-key navigation: every tab stays in the Tab order.
function ctxViewSwitch(turn, subs, view) {
  const bar = el("div", "ctx-view-switch");
  bar.setAttribute("role", "tablist");
  bar.setAttribute("aria-label", t("main.ctx.view_label"));
  const button = (label, target, pressed) => {
    const b = el("button", "ctx-view-button", label);
    b.type = "button";
    b.id = `ctx-tab-${target ?? "main"}`;
    b.setAttribute("role", "tab");
    b.setAttribute("aria-selected", String(pressed));
    b.setAttribute("aria-controls", "ctx-view-panel");
    b.dataset.focusKey = `ctxview:${target ?? "main"}`;
    b.addEventListener("click", () => {
      store.ctxView = target ? { turn: turn.id, sub: target } : null;
      renderContext(); // the focus stays on the button clicked, rebuilt
    });
    return b;
  };
  bar.appendChild(button(t("main.ctx.main_agent"), null, !view));
  for (const sub of subs) bar.appendChild(button(t("main.ctx.subagent", { id: sub.contextId }), sub.contextId, view === sub));
  return bar;
}

// ---------- turn comparison (story 9b, EXPERIENCE.md turn-compare) ----------

// Story 22: the rail's name of a turn, its rank in the conversation shown (back to 1 after
// « Vider la conversation » or « Réinitialiser »); its id `t{n}` stays unique in the journal.
const turnNumber = (turn) => {
  const i = shownTurns().indexOf(turn);
  return i < 0 ? null : i + 1;
};
const turnName = (turn) => (turnNumber(turn) ? t("main.turn.name", { n: String(turnNumber(turn)) }) : turn.id);
// Inside a sentence (« Rejeu du tour 2 »).
const turnNameLower = (turn) => (turnNumber(turn) ? t("main.turn.name_inline", { n: String(turnNumber(turn)) }) : turn.id);
const turnIdTitle = (turn) => t("main.turn.id_title", { id: turn.id });

function openCompare(left, right) {
  const turns = shownTurns();
  if (turns.length < 2) return;
  if (!left) {
    // Default: the last replayed turn and its origin, else the two last turns.
    const replayed = turns.findLast((t) => t.replayOf && turns.some((o) => o.id === t.replayOf));
    [left, right] = replayed ? [replayed.replayOf, replayed.id] : turns.slice(-2).map((t) => t.id);
  }
  store.compare = { left, right };
  guideSignal("compare_opened"); // H1
  if (store.hiddenPanes.delete("ctx")) savePaneLayout(); // the badge shows it in Contexte LLM
  stage.bring("ctx", { quiet: true });
  if (store.focusedPane !== null && store.focusedPane !== "ctx") store.focusedPane = null;
  render();
  document.querySelector("#ctx .turn-compare-head select")?.focus();
}

function closeCompare() {
  store.compare = null;
  render();
  document.getElementById("compare-turns").focus();
}

// Formatting only (AD-1): sums of what each `model_call_ended` of the turn reported.
function turnFigures(turn) {
  const ended = turn.steps.filter((s) => s.type === "call" && s.ended).map((s) => s.ended);
  const sum = (key) => ended.reduce((total, e) => total + (e[key] ?? 0), 0);
  return { input: sum("prompt_tokens"), output: sum("output_tokens"), duration: turnDuration(turn) };
}

// The last rendered context's segments grouped by brick, in order of first appearance.
function brickGroups(turn) {
  const groups = new Map();
  for (const segment of turn.context?.segments ?? []) {
    const key = segment.brick ?? "";
    if (!groups.has(key)) groups.set(key, { segments: [], tokens: 0 });
    const group = groups.get(key);
    group.segments.push(segment);
    group.tokens += segment.tokens;
  }
  return groups;
}

function brickName(brick) {
  if (!brick) return t("main.compare.no_brick");
  return store.bricks?.bricks?.find((b) => b.id === brick)?.label_text ?? brick;
}

const signed = (n, unit) => `${n > 0 ? "+" : n < 0 ? "−" : "±"}${unit(Math.abs(n))}`;

function compareCell(turn, group, other) {
  const cell = el("div", "turn-compare-cell");
  if (!group) {
    const delta = other ? ` (${t("main.ctx.tokens", { tokens: signed(-other.tokens, fmt) })})` : "";
    cell.append(el("p", "empty-note", t("main.compare.absent", { turn: turnName(turn), delta })));
    return cell;
  }
  const first = group.segments[0];
  const colorGroup = turn.context.breakdown.find((item) => item.kinds.includes(first.kind))?.group;
  cell.style.setProperty("--segment-color", `var(${GROUP_COLORS[colorGroup] || "--color-muted"})`);
  cell.dataset.discipline = first.discipline || "neutral"; // story 33
  cell.classList.add("ctx-segment");
  const label = el("div", "ctx-segment-label");
  const delta = other === undefined ? "" : ` (${t("main.ctx.tokens", { tokens: signed(group.tokens - (other?.tokens ?? 0), fmt) })})`;
  label.append(el("span", "swatch"), `${turnName(turn)} · ${t("main.ctx.tokens", { tokens: group.tokens })}${delta}`);
  const details = el("details");
  details.append(el("summary", "", t("main.compare.full_text", { segments: String(group.segments.length) })));
  for (const segment of group.segments) {
    details.append(el("div", "ctx-segment-label", `${segment.label_text} · ${t("main.ctx.tokens", { tokens: segment.tokens })}`));
    details.append(el("pre", "", segment.text));
  }
  cell.append(label, details);
  return cell;
}

// Q14: « 3 extraits (…) » or « 1 recherche (…), 1 fichier lu (corpus/…, … tokens) », from
// `turn_ended.summary`; formatting only.
function readText(summary) {
  const parts = [];
  if (summary.rag_excerpts) parts.push(`${plural(summary.rag_excerpts, "excerpt")} (${plural(summary.rag_tokens, "token")})`);
  if (summary.searches) parts.push(`${plural(summary.searches, "search_run")} (${plural(summary.search_tokens, "token")})`);
  if (summary.files.length) {
    const files = summary.files.map((f) => t("main.compare.read_file", { path: f.path, tokens: plural(f.tokens, "token") }));
    parts.push(`${plural(summary.files.length, "file_read")} (${files.join("; ")})`);
  }
  return parts.length ? parts.join(", ") : t("main.compare.read_nothing");
}

// Q14: the cost row's value: dollars of a priced turn; for a cloud turn without them, what its
// calls said (`price_unknown`, `unpriced`, as `drawImpact` of llm.js reads them); « — » otherwise.
function compareCost(turn) {
  if (turn.cost) return costText(turn.cost, "");
  const ended = turn.steps.filter((s) => s.type === "call").map((s) => s.ended ?? {});
  if (ended.some((p) => p.price_unknown)) return t("main.compare.cost_unknown");
  if (ended.some((p) => p.unpriced)) return t("main.compare.cost_free");
  return t("main.compare.cost_local");
}

// Q14: the rows of calls, reads and cost under a turn's figures. A turn from an old log has
// no summary: « non mesuré », never zero; a running turn has none yet: « en cours ».
function summaryRows(turn, other) {
  const summary = turn.summary;
  const rows = [];
  const row = (cls, text) => {
    const node = el("div", `number ${cls}`, text);
    rows.push(node);
  };
  const unknown = t(turn.status === null ? "main.ctx.call_state.running" : "main.compare.not_measured");
  const diff = (key) => (summary && other?.summary ? ` (${signed(summary[key] - other.summary[key], fmt)})` : "");
  const refused = summary?.tool_blocked ? `, ${plural(summary.tool_blocked, "tool_refused")}` : "";
  row("compare-calls", t("main.compare.calls", { count: summary ? summary.model_calls : unknown, diff: diff("model_calls") }));
  row("compare-tool-calls", t("main.compare.tool_calls", { count: summary ? summary.tool_calls : unknown, diff: diff("tool_calls"), refused }));
  row("compare-read", t("main.compare.read", { what: summary ? readText(summary) : unknown }));
  row("compare-cost", t("main.compare.cost", { cost: compareCost(turn) }));
  return rows;
}

function renderCompare(pane) {
  const turns = shownTurns();
  const left = turns.find((t) => t.id === store.compare.left);
  const right = turns.find((t) => t.id === store.compare.right);
  if (!left || !right) {
    store.compare = null;
    renderContext();
    return;
  }
  // Rebuilt at each render: the keyboard focus is restored on the same control.
  const focusKey = pane.contains(document.activeElement) ? document.activeElement.dataset.focusKey : null;
  pane.innerHTML = "";
  const head = el("div", "turn-compare-head");
  head.append(el("h3", "ctx-heading", t("main.compare.title")));
  for (const [side, label] of [["left", t("main.compare.left")], ["right", t("main.compare.right")]]) {
    const select = el("select");
    select.setAttribute("aria-label", label);
    select.dataset.focusKey = `compare:${side}`;
    for (const turn of turns) {
      const option = el("option", "", `${turnName(turn)}${turn.replayOf ? ` ${t("main.compare.replay_suffix")}` : ""} · ${quote(turn.message)}`);
      option.value = turn.id;
      option.selected = turn.id === store.compare[side];
      select.append(option);
    }
    select.addEventListener("change", () => {
      store.compare = { ...store.compare, [side]: select.value };
      render();
    });
    head.append(select);
  }
  const close = el("button", "pane-text-action", t("common.close"));
  close.type = "button";
  close.dataset.focusKey = "compare:close";
  close.addEventListener("click", closeCompare);
  head.append(close);
  pane.append(head);

  const grid = el("div", "turn-compare");
  const [a, b] = [turnFigures(left), turnFigures(right)];
  // A running turn has no measured time yet: « en cours », and no time difference.
  if (left.status === null) a.duration = null;
  if (right.status === null) b.duration = null;
  const time = (ms) => (ms === null ? t("main.ctx.call_state.running") : seconds(ms));
  for (const [turn, figures, other] of [[left, a, null], [right, b, a]]) {
    const card = el("div", "turn-compare-figures");
    card.append(el("div", "turn-group-title", `${turnName(turn)}${turn.replayOf ? ` · ${t("main.chat.replay_badge")}` : ""}`));
    card.append(el("div", "turn-compare-model", t("main.chat.model_line", { model: turn.model?.label ?? t("main.compare.unknown_model") })));
    const diff = (key, unit) =>
      other && figures[key] !== null && other[key] !== null ? ` (${signed(figures[key] - other[key], unit)})` : "";
    card.append(
      el("div", "number", t("main.compare.input", { tokens: figures.input, diff: diff("input", fmt) })),
      el("div", "number", t("main.compare.output", { tokens: figures.output, diff: diff("output", fmt) })),
      el("div", "number", t("main.compare.time", { time: time(figures.duration), diff: diff("duration", seconds) })),
      ...summaryRows(turn, other === null ? null : left)
    );
    grid.append(card);
  }
  const [ga, gb] = [brickGroups(left), brickGroups(right)];
  for (const brick of new Set([...ga.keys(), ...gb.keys()])) {
    grid.append(el("h4", "turn-compare-brick", brickName(brick)));
    grid.append(compareCell(left, ga.get(brick)), compareCell(right, gb.get(brick), ga.get(brick) ?? null));
  }
  if (!ga.size && !gb.size) grid.append(el("p", "empty-note", t("main.compare.no_context")));
  pane.append(grid);
  if (focusKey) pane.querySelector(`[data-focus-key="${cssEscape(focusKey)}"]`)?.focus();
}

// ---------- orchestration: steps grouped by turn, in their real order (CAP-15, CAP-16, story 8d) ----------
// The bodies below are the content of the former step cards: each is now the unfolded part
// of one line of the rail.

function groupTokens(context, group) {
  return context?.breakdown.find((item) => item.group === group)?.tokens ?? 0;
}

function formatCall(call) {
  const args = Object.entries(call.arguments)
    .map(([name, value]) => `${name}=${JSON.stringify(value)}`)
    .join(", ");
  return `${call.name}(${args})`;
}

function harnessEvent(title, tone, lines) {
  // DESIGN.md harness-event: red for a failure, primary for information.
  const card = el("div", `harness-event is-${tone}`);
  card.appendChild(pictoEl("div", "step-title", tone === "error" ? "cross" : "info", title));
  card.append(...lines);
  return card;
}

// A stopwatch inside an unfolded body: its text is refreshed in place (`refreshTicks`), so
// the 250 ms tick never rebuilds the body under the pointer.
function tick(since) {
  const span = el("span", "tick", seconds(Date.now() - since));
  span.dataset.since = String(since);
  return span;
}

function refreshTicks(root) {
  for (const node of root.querySelectorAll("[data-since]")) {
    setText(node, seconds(Date.now() - Number(node.dataset.since)));
  }
}

function setText(node, text) {
  if (node.textContent !== text) node.textContent = text;
}

// C6: a node holding a pictogram, rebuilt only when its name changes ("" empties it).
function setPicto(node, name) {
  if ((node.dataset.icon ?? "") === name) return;
  node.dataset.icon = name;
  node.replaceChildren(...(name ? [picto(name)] : []));
}

function hostOf(url) {
  try {
    return new URL(url).host;
  } catch {
    return url;
  }
}

function catalogBody(context, tokens) {
  const count = context.segments.filter((s) => s.kind === "tool_catalog").length;
  return [el("p", "", t("main.orch.catalog", { count, tokens }))];
}

function callBody(turn, step) {
  const context = step.context;
  const ended = step.ended;
  let counter;
  if (ended) {
    // V5: one table for the call. FR-30, FR-43: the rate (tokens/s) from the session; « ≈ » on
    // what was estimated.
    const guess = approx(ended.usage_source === "estimate");
    const tokens = `${guess}${fmt(ended.output_tokens)}`;
    // A call in error before any output says no hosting: its turn's model does.
    counter = figuresTable({ ...ended, hosting: ended.hosting ?? turn.model?.hosting }, {
      read: t("main.orch.call.tokens", { tokens: `${guess}${fmt(ended.prompt_tokens)}` }),
      written:
        ended.output_tps != null
          ? t("main.orch.call.written_rate", { tokens, rate: fmt(ended.output_tps) })
          : t("main.orch.call.tokens", { tokens }),
    });
  } else if (step.startedAt) {
    const input = `${context ? approxTotal(context) : ""}${fmt(context?.used ?? 0)}`;
    counter = el("div", "token-counter");
    counter.append(`${t("main.orch.call.running", { input })} `, tick(step.startedAt), ` ${t("main.orch.call.running_suffix")}`);
  } else {
    counter = el("div", "token-counter", t("main.orch.call.input", { input: `${context ? approxTotal(context) : ""}${fmt(context?.used ?? 0)}` }));
  }
  const nodes = [el("p", "label", t("main.orch.call.label", { id: step.id ?? turn.id })), counter];
  // FinOps (CAP-7): the cloud cache's own line, absent when this call had no cache.
  const cache = cacheNode(ended);
  if (cache) nodes.push(cache);
  // FinOps (CAP-7): the local KV-cache's own line, absent when the server sent no `timings`.
  const kv = kvCacheNode(ended);
  if (kv) nodes.push(kv);
  // GreenOps: its footprint (cloud: EcoLogits, local: CodeCarbon), or « non mesurée ».
  const footprint = footprintNode(ended);
  if (footprint) nodes.push(footprint);
  if (ended && ended.stop_reason !== "stop") {
    nodes.push(el("span", "step-badge", section("main.orch.call.stop_reasons")[ended.stop_reason]));
  }
  return nodes;
}

function toolBody(step) {
  const ended = step.ended;
  const harness = step.started.source === "harness";
  const nodes = [];
  if (step.started.source?.startsWith("mcp") || (harness && step.brick === "mcp")) {
    nodes.push(el("span", "step-badge is-mcp", "MCP"));
  }
  if (step.brick === "skills") nodes.push(el("span", "step-badge is-skill", t("main.orch.skill_badge")));
  if (step.brick === "global_memory") nodes.push(el("span", "step-badge is-memory", t("main.memory.title")));
  // EXPERIENCE: trigger badge, read from the envelope's `trigger` (story 9).
  const badge = triggerBadge(step.trigger);
  if (badge) nodes.push(badge);
  const asked = { name: step.started.tool, arguments: step.started.arguments };
  nodes.push(el("pre", "step-code", formatCall(asked)));
  for (const request of step.outbound || []) nodes.push(outboundPayload(request));
  if (!ended) {
    const running = el("div", "token-counter", `${t("common.in_progress")} `);
    running.appendChild(tick(step.startedAt));
    nodes.push(running);
    return nodes;
  }
  nodes.push(el("div", "token-counter", t("main.orch.time", { time: seconds(ended.duration_ms) })));
  if (ended.status === "ok") {
    const cut = ended.truncated;
    if (cut) {
      // Lot B (N3): the harness cut a network or MCP result before the model read it.
      const approx = cut.estimated ? "≈ " : "";
      nodes.push(el("p", "", t("main.orch.tool.truncated", { tokens: `${approx}${fmt(cut.tokens)}`, total: `${approx}${fmt(cut.total_tokens)}` })));
    }
    nodes.push(el("p", "label", t("main.orch.tool.result")), el("pre", "step-code", ended.result));
    for (const write of step.memoryWrites || []) {
      // Story 14: what the harness wrote in memory.json, the model having only asked.
      nodes.push(el("p", "label", t("main.orch.tool.memory_written")), el("pre", "step-code", write.text));
    }
  } else {
    nodes.push(
      el("span", "step-badge", t("main.orch.tool.error_badge")),
      el("p", "", t("main.orch.tool.error", { error: ended.error_text }))
    );
  }
  return nodes;
}

// S35: the host a joined resource's read contacted, if any.
const resourceHost = (step) => (step.outbound?.length ? hostOf(step.outbound[0].url) : null);

function resourceBody(step) {
  const { started, ended } = step;
  const nodes = [
    el("span", "step-badge is-mcp", "MCP"),
    el("p", "", t("main.orch.resource.who", { server: mcpServerLabel(started.server) })),
    el("pre", "step-code", started.uri),
  ];
  for (const request of step.outbound || []) nodes.push(outboundPayload(request));
  if (!ended) return nodes;
  nodes.push(el("div", "token-counter", t("main.orch.time", { time: seconds(ended.duration_ms) })));
  if (ended.status !== "ok") nodes.push(el("p", "", ended.error_text ?? ""));
  if (ended.reused) nodes.push(el("p", "", t("main.orch.resource.reused")));
  if (ended.truncated) {
    const approx = ended.truncated.estimated ? "≈ " : "";
    nodes.push(el("p", "", t("main.orch.tool.truncated", { tokens: `${approx}${fmt(ended.truncated.tokens)}`, total: `${approx}${fmt(ended.truncated.total_tokens)}` })));
  }
  return nodes;
}

function connectBody(step) {
  // MCP discovery, outside any turn: connection, then the tools the server lists.
  const ended = step.ended;
  const nodes = [el("span", "step-badge is-mcp", "MCP"), el("p", "", step.started.phase_label)];
  for (const request of step.outbound || []) nodes.push(outboundPayload(request));
  if (!ended) {
    nodes.push(el("div", "token-counter", t("main.orch.connect.running")));
    return nodes;
  }
  nodes.push(el("div", "token-counter", t("main.orch.time", { time: seconds(ended.duration_ms) })));
  if (ended.status === "ok") {
    const count = ended.tools.length;
    nodes.push(el("p", "label", t("main.orch.connect.found", { count: String(count) })));
    if (count) nodes.push(el("pre", "step-code", ended.tools.join("\n")));
  } else {
    nodes.push(el("span", "step-badge", t("main.orch.connect.unavailable")), el("p", "", ended.error_text));
  }
  return nodes;
}

function overflowCard(overflow, turn = null) {
  const card = el("div", "overflow-card");
  card.append(
    pictoEl("h3", "", "warn", t("main.orch.overflow.title")),
    el("p", "number", t("main.orch.overflow.figures", { used: overflow.used, usable: overflow.usable })),
    el("p", "", overflow.message_text)
  );
  // V1.4 story 4: the main chat's clickable strategies, then the others, as text.
  const clickable = Boolean(turn && !turn.contextId && overflow.choices?.length);
  if (clickable) card.appendChild(compactChoices(turn, "orch"));
  card.appendChild(el("p", "label", t(clickable ? "main.orch.overflow.others" : "main.orch.overflow.strategies")));
  const list = el("ul");
  for (const strategy of clickable ? overflow.other_strategies_text : overflow.strategies_text) {
    list.appendChild(el("li", "", strategy));
  }
  card.appendChild(list);
  return card;
}


function outboundPayload(request, openSet = null) {
  // DESIGN.md outbound-payload: exactly what leaves the workstation, open by default in the
  // trace; given `openSet` (the ids unfolded by the user), folded by default.
  const details = el("details", "outbound-payload");
  details.open = openSet ? openSet.has(request.seq) : !store.closedPayloads.has(request.seq);
  details.addEventListener("toggle", () => {
    if (openSet) {
      if (details.open) openSet.add(request.seq);
      else openSet.delete(request.seq);
    } else if (details.open) store.closedPayloads.delete(request.seq);
    else store.closedPayloads.add(request.seq);
  });
  // Story 23: « Données sortantes », the name the user looks for and the event log's.
  const head = el("summary", "outbound-head");
  head.append(
    pictoEl("span", "outbound-tag", "globe", t("main.hosting.network")),
    " · ",
    el("span", "outbound-label", t("main.outbound.label")),
    " ",
    el("span", "outbound-address", `${request.method} ${request.url}`)
  );
  const body = el("div", "outbound-body");
  body.append(
    el("p", "outbound-section", t("main.outbound.request")),
    el("pre", "step-code", `${request.method} ${request.url}`),
    el("p", "outbound-section", t("main.outbound.headers"))
  );
  if (Array.isArray(request.headers)) {
    // As the session traced them (AD-2): a value outside its allow-list arrives masked.
    const lines = el("pre", "step-code outbound-headers");
    request.headers.forEach((header, index) => {
      if (index) lines.append("\n");
      lines.append(`${header.name}: `);
      if (header.masked) {
        const masked = el("span", "outbound-masked", header.value);
        masked.title = t("main.outbound.masked");
        lines.append(masked);
      } else {
        lines.append(header.value);
      }
    });
    // An event traced before story 23 carries none: nothing says what was sent.
    if (!request.headers.length) lines.textContent = t("main.outbound.headers_not_traced");
    body.append(lines);
    if (request.headers.some((header) => header.masked)) body.append(el("p", "outbound-note", t("main.outbound.masked_note")));
  } else {
    // The H5 preview: headers are set by the HTTP client when sending, after the decision.
    body.append(el("p", "outbound-note", t("main.outbound.headers_at_send")));
  }
  body.append(
    el("p", "outbound-section", t("main.outbound.body")),
    el("pre", "step-code", request.body || t("main.outbound.no_body"))
  );
  details.append(head, body);
  return details;
}

// Story 15: a score with two decimals, in the language's style (« 0,82 », « 0.82 »).
const scoreFormat = () => intlNumber({ minimumFractionDigits: 2, maximumFractionDigits: 2 });

function ragBody(step) {
  // The query, where the excerpts go, then rank, document, score and foldable text; a click on
  // an excerpt selects the retriever in the schema (CAP-4).
  const ended = step.ended;
  const nodes = [el("p", "label", t("main.orch.rag.query")), el("pre", "step-code", step.started.query)];
  if (!ended) {
    const running = el("div", "token-counter", `${step.started.phase_label} `);
    running.appendChild(tick(step.startedAt));
    nodes.push(running);
    return nodes;
  }
  nodes.push(el("p", "", t("main.orch.rag.placement", { placement: ended.placement_text })));
  // Story 16: the reranking enabled, but not applied to this turn, and why.
  if (ended.rerank_skipped_text) nodes.push(el("p", "bubble-note", ended.rerank_skipped_text));
  nodes.push(el("div", "token-counter", t("main.orch.time", { time: seconds(ended.duration_ms) })));
  if (ended.status !== "ok") {
    const badge = ended.status === "cancelled" ? "main.orch.stopped" : "main.orch.error"; // J9
    nodes.push(el("span", "step-badge", t(badge)), el("p", "", ended.error_text));
    return nodes;
  }
  const list = el("ol", "rag-excerpts");
  for (const excerpt of ended.excerpts) {
    const item = el("li", "rag-excerpt");
    const details = el("details");
    const head = el("summary", "rag-excerpt-head");
    head.append(
      el("span", "rag-rank", `#${excerpt.position}`),
      el("span", "rag-doc", excerpt.title_text),
      el("span", "rag-score number", scoreFormat().format(excerpt.score))
    );
    head.title = t("main.orch.rag.excerpt_title");
    head.addEventListener("click", () => setSelection(step.component || "rag.retriever"));
    details.append(head, el("pre", "step-code", excerpt.text));
    item.appendChild(details);
    list.appendChild(item);
  }
  nodes.push(el("p", "label", t("main.orch.rag.excerpts")), list);
  return nodes;
}

// Story 16: the order before and after reranking, side by side; the kept ones first.
function rerankKept(keep) {
  return t("main.orch.rerank.kept", { count: keep });
}

function rerankBody(step) {
  const ended = step.ended;
  const nodes = [el("p", "label", t("main.orch.rag.query")), el("pre", "step-code", step.started.query)];
  if (!ended) {
    const done = step.progress ? ` ${step.progress.done} / ${step.progress.total} ` : " ";
    const running = el("div", "token-counter", `${step.started.phase_label}${done}`);
    running.appendChild(tick(step.startedAt));
    nodes.push(running);
    return nodes;
  }
  nodes.push(el("p", "", t("main.orch.rag.placement", { placement: ended.placement_text })));
  nodes.push(el("div", "token-counter", t("main.orch.time", { time: seconds(ended.duration_ms) })));
  if (ended.status === "cancelled") {
    nodes.push(el("span", "step-badge", t("main.orch.stopped")), el("p", "", ended.error_text));
    return nodes;
  }
  if (ended.status === "error") {
    nodes.push(el("span", "step-badge", t("main.orch.error")), el("p", "", ended.error_text));
    return nodes;
  }
  const texts = new Map((step.search?.ended?.excerpts ?? []).map((e) => [e.chunk_id, e.text]));
  const select = () => setSelection(step.component || "rag.reranker");
  const kept = (excerpt) => excerpt.position <= ended.keep;
  const keepTag = (excerpt) => el("span", "rerank-keep", kept(excerpt) ? t("main.orch.rerank.kept_tag") : t("main.orch.rerank.dropped_tag"));
  const before = [...ended.excerpts].sort((a, b) => a.before - b.before);
  const columns = el("div", "rerank-columns");
  const beforeList = el("ol", "rerank-list rerank-before");
  for (const excerpt of before) {
    const item = el("li", `rerank-item${kept(excerpt) ? " is-kept" : " is-dropped"}`);
    item.append(
      el("span", "rag-rank", `#${excerpt.before}`),
      el("span", "rag-doc", excerpt.title_text),
      el("span", "rag-score number", scoreFormat().format(excerpt.retrieval_score)),
      el("span", "rerank-move", `→ #${excerpt.position}`),
      keepTag(excerpt)
    );
    beforeList.appendChild(item);
  }
  const afterList = el("ol", "rerank-list rerank-after");
  for (const excerpt of ended.excerpts) {
    const item = el("li", `rerank-item${kept(excerpt) ? " is-kept" : " is-dropped"}`);
    const details = el("details");
    const head = el("summary", "rag-excerpt-head");
    const moved = excerpt.before - excerpt.position;
    const move = moved > 0 ? `↑ ${moved}` : moved < 0 ? `↓ ${-moved}` : "=";
    head.append(
      el("span", "rag-rank", `#${excerpt.position}`),
      el("span", "rerank-move", move),
      el("span", "rag-doc", excerpt.title_text),
      el("span", "rag-score number", scoreFormat().format(excerpt.score)),
      keepTag(excerpt)
    );
    if (excerpt.truncated) head.append(el("span", "rerank-cut", t("main.orch.rerank.cut_tag")));
    head.title = t("main.orch.rerank.item_title", { rank: String(excerpt.before) });
    head.addEventListener("click", select);
    details.append(head, el("pre", "step-code", texts.get(excerpt.chunk_id) ?? ""));
    item.appendChild(details);
    afterList.appendChild(item);
  }
  const col = (title, list) => {
    const box = el("div", "rerank-column");
    box.append(el("p", "label", title), list);
    return box;
  };
  columns.append(
    col(t("main.orch.rerank.before_column"), beforeList),
    col(t("main.orch.rerank.after_column"), afterList)
  );
  const cut = ended.excerpts.filter((e) => e.truncated).length;
  const notes = [t("main.orch.rerank.kept_note", { kept: rerankKept(ended.keep) })];
  if (cut) notes.push(t("main.orch.rerank.cut_note", { count: cut }));
  nodes.push(columns, ...notes.map((note) => el("p", "rerank-note", note)));
  return nodes;
}

// Story 20: « 1 240 → 310 tokens (−75 %) », the session's own sums (AD-1).
function compressionFigure(p) {
  const percent = p.tokens_before ? Math.round((100 * p.saved_tokens) / p.tokens_before) : 0;
  const mark = approx(p.estimated);
  const figure = t("main.orch.compression.figure", { before: `${mark}${fmt(p.tokens_before)}`, after: `${mark}${fmt(p.tokens_after)}`, percent: String(percent) });
  // CAP-7, finops.md: $ on a cloud model with a declared price; zero on a local one (tokens only).
  return p.saved_usd == null ? figure : `${figure} · ${t("main.orch.compression.saved_usd", { amount: `${mark}${usd(p.saved_usd)}` })}`;
}

function compressionBody(step) {
  // What each candidate was and became, with the tokens of both versions (FR-31); a click on
  // a candidate selects the compressor in the schema (CAP-4).
  const ended = step.ended;
  if (!ended) {
    const running = el("div", "token-counter", `${step.started.phase_label} `);
    running.appendChild(tick(step.startedAt));
    return [running];
  }
  const lines = [
    el("p", "", t("main.orch.compression.decision", { count: ended.items.length, compressor: ended.compressor_text })),
    el("div", "token-counter", t("main.orch.compression.reduced", { figure: compressionFigure(ended), time: seconds(ended.duration_ms) })),
  ];
  const list = el("ol", "compression-items"); // each error once, under its own text
  for (const item of ended.items) {
    const entry = el("li", "compression-item");
    const head = el("button", "compression-item-head");
    head.type = "button";
    head.title = t("main.orch.compression.item_title");
    const mark = approx(ended.estimated);
    head.append(
      el("span", "compression-source", item.source_text),
      el(
        "span",
        "compression-tokens number",
        item.changed
          ? t("main.orch.compression.item_changed", { before: `${mark}${fmt(item.tokens_before)}`, after: `${mark}${fmt(item.tokens_after)}` })
          : t("main.orch.compression.item_unchanged", { before: `${mark}${fmt(item.tokens_before)}` })
      )
    );
    head.addEventListener("click", () => setSelection(step.component || "compression.compressor"));
    entry.appendChild(head);
    if (item.error_text) entry.appendChild(el("p", "bubble-note is-error", item.error_text));
    else if (!item.changed) entry.appendChild(el("p", "label", item.unchanged_text || ended.unchanged_text)); // J14: a variant says why, per text
    const before = el("details");
    before.append(el("summary", "", t("main.orch.compression.before", { tokens: `${mark}${fmt(item.tokens_before)}` })), el("pre", "step-code", item.text_before));
    entry.appendChild(before);
    if (item.changed) {
      const after = el("details");
      after.append(el("summary", "", t("main.orch.compression.after", { tokens: `${mark}${fmt(item.tokens_after)}` })), el("pre", "step-code", item.text_after));
      entry.appendChild(after);
    }
    list.appendChild(entry);
  }
  lines.push(list);
  const tone = ended.status === "error" ? "error" : "info";
  return [harnessEvent(t("main.orch.compression.title", { compressor: ended.compressor_text }), tone, lines)];
}

const HOOK_DECISIONS = section("main.orch.hook_decisions");
const APPROVAL_DECISIONS = section("main.orch.approval_decisions");

function toolLabel(name) {
  // Formatting only (AD-1): the label the bricks panel already shows for this tool.
  const option = (brickId, id) =>
    store.bricks?.bricks.find((b) => b.id === brickId)?.options?.find((o) => o.id === id);
  const native = option("tools", name === "write_todos" ? "todos" : name); // P1: `tools.todos`
  if (native) return native.label_text;
  const at = name.indexOf("__"); // an MCP tool: `server__tool`
  const server = at > 0 ? option("mcp", name.slice(0, at)) : null;
  return server ? `${name.slice(at + 2)} (${server.label_text})` : name;
}

function approvalDecision(resolved) {
  return `${APPROVAL_DECISIONS[resolved.decision]}${resolved.hook_disabled ? ` · ${t("main.orch.approval.h5_disabled")}` : ""}`;
}

function approvalCard(step) {
  // H5 in the Vue humain: tool, destination, what would leave the workstation, then the three
  // buttons while it waits, or the decision once answered (EXPERIENCE: human validation).
  const a = step.approval;
  const lines = [
    el("p", "", t("main.orch.approval.tool_destination", { tool: toolLabel(a.tool), destination: a.destination })),
    outboundPayload({ ...a.preview, seq: a.approval_id }, store.openApprovalPayloads),
  ];
  if (step.resolved) {
    lines.push(el("p", "", t("main.orch.approval.decision", { decision: approvalDecision(step.resolved) })));
  } else {
    const actions = el("div", "drawer-actions approval-actions");
    const answer = async (approved, disableHook) => {
      if (step.answering) return;
      step.answering = true; // one answer per click, even across re-renders
      render();
      try {
        const response = await postIntention("/api/intentions/approval", {
          approval_id: a.approval_id,
          approved,
          disable_hook: disableHook,
        });
        if (!response.ok) {
          const body = await response.json().catch(() => ({}));
          store.composerError = typeof body.detail === "string" ? body.detail : t("main.orch.approval.answer_refused");
          step.answering = false;
        }
      } catch {
        store.composerError = t("main.orch.approval.answer_no_answer");
        step.answering = false;
      }
      render();
    };
    const waiting = store.sessionState?.state === "awaiting_human";
    // D2: « Refuser » is the main button and has the first focus; « Autoriser et ne plus
    // demander » comes last, set apart.
    for (const [label, approved, disableHook, primary, key] of [
      [t("main.orch.approval.refuse"), false, false, true, "refuse"],
      [t("main.orch.approval.allow"), true, false, false, "allow"],
      [t("main.orch.approval.allow_always"), true, true, false, "allow-always"],
    ]) {
      const button = el("button", primary ? "primary" : key === "allow-always" ? "approval-always" : "", label);
      button.type = "button";
      button.disabled = !waiting || Boolean(step.answering);
      button.dataset.focusKey = `approval:${a.approval_id}:${key}`;
      button.addEventListener("click", () => answer(approved, disableHook));
      actions.appendChild(button);
      if (primary && waiting && !step.answering && !step.focused) {
        step.focused = true; // the first time the card waits: the safe answer has the focus
        const selector = `[data-focus-key="${cssEscape(button.dataset.focusKey)}"]`;
        setTimeout(() => quietFocus(document.querySelector(selector)), 0);
      }
    }
    lines.push(actions);
  }
  const title = step.resolved ? t("main.orch.approval.title") : t("main.orch.approval.waiting");
  const card = harnessEvent(title, "info", lines);
  card.classList.add("approval-card");
  card.tabIndex = -1; // receives the focus of its buttons once they are disabled or gone
  card.dataset.focusKey = `approval:${a.approval_id}`;
  return card;
}

function approvalTrace(step) {
  // The same validation in Orchestration, read only: the answer is given in the Vue humain.
  const a = step.approval;
  const label = toolLabel(a.tool);
  const decision = step.resolved
    ? approvalDecision(step.resolved)
    : t("main.orch.approval.waiting_answer");
  return [
    el("p", "", t("main.orch.approval.tool_destination", { tool: `${label}${label === a.tool ? "" : ` (${a.tool})`}`, destination: a.destination })),
    outboundPayload({ ...a.preview, seq: a.approval_id }),
    el("p", "", t("main.orch.approval.decision", { decision })),
  ];
}

function hookCard(step) {
  // EXPERIENCE: primary when the hook lets through, modifies or asks, red when it blocks.
  const p = step.payload;
  const block = p.decision === "block";
  const title = step.approval
    ? step.resolved
      ? t("main.orch.approval.title")
      : t("main.orch.approval.waiting")
    : block
      ? t("main.orch.hook.blocked_by", { hook: p.hook_text.toLowerCase() })
      : t("main.orch.hook.title", { point: p.point_text.toLowerCase() });
  const lines = [
    el("p", "", t("main.orch.hook.point", { point: p.point_text, hook: p.hook_text })),
    el("p", "", t("main.orch.hook.decision", { decision: HOOK_DECISIONS[p.decision], detail: p.detail_text })),
  ];
  if (p.rule_text) lines.push(el("p", "hook-rule", t("main.orch.hook.rule", { rule: p.rule_text }))); // P5
  const badge = triggerBadge(hookTrigger(step)); // on a tool call the model decided
  if (badge) lines.unshift(badge);
  if (block) {
    const effect =
      p.point === "before_tool"
        ? t("main.orch.hook.effect_tool")
        : t("main.orch.hook.effect_turn");
    lines.push(el("p", "", effect));
  }
  if (step.approval) lines.push(...approvalTrace(step));
  if (step.lines.length) {
    lines.push(el("p", "label", t("main.orch.hook.audit_lines")), el("pre", "step-code", step.lines.join("\n")));
  }
  const origin = step.approval ? t("main.orch.decision_asked_by_harness") : t("main.orch.decision_by_harness");
  lines.push(el("p", "label", origin));
  return harnessEvent(title, block ? "error" : "info", lines);
}

// Story 5 (CAP-5, DESIGN verdict-banner): red when blocked, yellow when masked or merely
// flagged; the masked text highlights its `[LABEL]` tokens (EXPERIENCE: aria-live region).
function verdictBanner(p) {
  const blocked = p.mode === "block" && p.detected;
  const masked = p.mode === "flag" && p.detected && p.masked_text != null;
  const banner = el("div", `verdict-banner ${blocked ? "is-blocked" : masked ? "is-masked" : "is-flagged"}`);
  banner.setAttribute("role", "status");
  banner.setAttribute("aria-live", "polite");
  banner.appendChild(el("p", "verdict-banner-text", p.banner_text));
  if (masked && p.masked_text) {
    const line = el("p", "verdict-banner-masked");
    for (const part of p.masked_text.split(/(\[[^[\]]+\])/g)) {
      line.append(/^\[[^[\]]+\]$/.test(part) ? el("mark", "verdict-mask-token", part) : part);
    }
    banner.appendChild(line);
  }
  return banner;
}

function guardrailCard(step) {
  // Story 5 (CAP-5): disclosure-row detail — guardrail, mode, score/threshold, entities.
  const p = step.payload;
  const blocked = p.mode === "block" && p.detected;
  const lines = [
    el("p", "", t("main.orch.guardrail.direction", { direction: p.direction_text })),
    el("p", "", t("main.orch.guardrail.mode", { mode: p.mode_text })),
    el("p", "", t("main.orch.guardrail.decision", { verdict: p.verdict_text, detail: p.detail_text })),
  ];
  if (p.score != null) {
    lines.push(
      el(
        "p",
        "step-code",
        t("main.orch.guardrail.score", { score: p.score.toFixed(2), threshold: p.threshold?.toFixed(2) ?? "?" })
      )
    );
  }
  if (p.entities.length) lines.push(el("p", "step-code", p.entities.join(", ")));
  if (p.masked_text) lines.push(el("p", "", p.masked_text));
  if (blocked) lines.push(el("p", "", t("main.orch.hook.effect_turn")));
  lines.push(el("p", "label", t("main.orch.decision_by_harness")));
  return harnessEvent(`${p.guardrail_text} · ${p.direction_text}`, blocked ? "error" : "info", lines);
}

function malformedCard(p) {
  // The raw output with the faulty part marked (EXPERIENCE: malformed tool call).
  const raw = el("pre", "step-code");
  const at = p.raw.indexOf(p.fragment);
  if (at >= 0) {
    raw.append(p.raw.slice(0, at), el("mark", "", p.fragment), p.raw.slice(at + p.fragment.length));
  } else {
    raw.append(p.raw, "\n", el("mark", "", p.fragment));
  }
  const reaction =
    p.reaction === "retry"
      ? t("main.orch.malformed.retry")
      : t("main.orch.malformed.stop");
  return harnessEvent(t("main.orch.malformed.title"), "error", [
    el("p", "", t("main.orch.malformed.fault", { detail: p.detail_text })),
    el("p", "label", t("main.ctx.raw_title")),
    raw,
    el("p", "", reaction),
    el("p", "label", t("main.orch.decision_by_harness")),
  ]);
}

// ---------- orchestration rail (EXPERIENCE: turn-rail, turn-group, turn-step, harness-prep) ----------

// Each actor's class and icon; its name in `main.orch.actors`.
const ACTOR_STYLES = { model: ["is-model", "robot"], harness: ["is-harness", "gear"], user: ["is-user", "person"] };
const ACTOR_NAMES = section("main.orch.actors");
const actorOf = (id) => [ACTOR_STYLES[id][0], ACTOR_NAMES[id], ACTOR_STYLES[id][1]];
// The trigger badge of a line (story 9): class, icon, label (`main.trigger`).
const TRIGGER_STYLES = { model: ["trigger-badge-model", "robot"] };
const TRIGGER_NAMES = section("main.trigger");
const triggerOf = (id) => (TRIGGER_STYLES[id] ? [...TRIGGER_STYLES[id], TRIGGER_NAMES[id]] : null);
const HOOK_ICONS = { h1: "shield", h2: "note", h3: "syringe", h5: "hand" };
// A turn's status: its class, and its name in `main.orch.turn_status`.
const TURN_STATUS_CLASSES = {
  completed: "is-done",
  cancelled: "is-done",
  overflow: "is-failed",
  limit: "is-failed",
  blocked: "is-failed",
  error: "is-failed",
};
const TURN_STATUS_NAMES = section("main.orch.turn_status");
const turnStatusOf = (status) => (TURN_STATUS_CLASSES[status] ? [TURN_STATUS_CLASSES[status], TURN_STATUS_NAMES[status]] : undefined);
const LIMITS = section("main.orch.limits");
const APPROVAL_FIGURES = section("main.orch.approval_figures");
// Lot A: why the engine reads the context again (`prefix_not_reused.cause`); the full
// explanation is its `message_text`.
const PREFIX_CAUSES = section("main.orch.prefix_causes");
// Native providers 3/5 (CAP-5): why the provider threw a reasoning away.
const DROP_REASONS = section("main.log.drop_reasons");

// « 3 appels », « 1 appel »: `noun` names a pair of `common.count` (`call`, `tool`…).
function plural(count, noun) {
  return t(`common.count.${noun}`, { count });
}

// One line per step (DESIGN.md turn-step). A row: key (stable across renders), icon, title,
// actor, key figure, network host, tone, `sticky` (stays unfolded whatever happens), `quiet`
// (never unfolded as the live step), `sig` (the body is rebuilt only when it changes) and
// `body` (the former card's content).
function turnRows(turn) {
  const rows = [];
  const calls = turn.steps.filter((s) => s.type === "call");
  turn.steps.forEach((step, i) => {
    const from = rows.length;
    stepRows(turn, step, i, calls, rows);
    // Story 33: each new row's tile in its discipline (a sub-agent's rows already have theirs).
    // Story 34: its link keys, its step's brick and component, else the harness.
    for (const row of rows.slice(from)) {
      row.discipline ??= rowDiscipline(row, step);
      row.links ??= stepLinks(step);
    }
  });
  if (turn.overflow) {
    rows.push({
      key: `${turn.id}:overflow`,
      icon: "cross",
      title: turn.contextId ? t("main.orch.rows.sub_overflow") : t("main.orch.rows.overflow"),
      actor: "harness",
      discipline: "harness",
      links: ["core.harness"],
      figure: t("main.orch.overflow.figures", { used: turn.overflow.used, usable: turn.overflow.usable }),
      tone: "error",
      sticky: true,
      sig: [1, store.compactUsed.has(turn.id), store.compactErrors.get(turn.id) ?? null],
      body: () => [overflowCard(turn.overflow, turn)],
    });
  }
  return rows;
}

// Story 33: `model` for what the model does (calls, tool requests, final answers), `network`
// for what leaves the workstation, else the category of the step's brick, `harness` by default.
function rowDiscipline(row, step) {
  if (row.net) return "network";
  return brickCategory(step.brick ?? step.component?.split(".")[0]) ?? "harness";
}

// Story 34: a step's link keys, from its envelope (AD-1): its brick and its component; a step
// with neither is the harness's own.
function stepLinks(step) {
  const keys = [step.brick, step.component].filter(Boolean);
  return keys.length ? keys : ["core.harness"];
}

// Story 34: the bricks and components of the segments of one kind in a call's context.
const segmentLinks = (context, kind) =>
  (context?.segments || []).filter((s) => s.kind === kind).flatMap((s) => [s.brick, s.component]);

// Story 33: a brick's category, as its card received it (AD-1).
const brickCategory = (id) => store.bricks?.bricks?.find((b) => b.id === id)?.category ?? null;

// The rows of one step, pushed onto `rows`.
function stepRows(turn, step, i, calls, rows) {
  {
    const key = `${turn.id}:${i}`;
    if (step.type === "call") {
      if (turn.overflow && step === calls.at(-1)) return; // the overflow row replaces it
      const index = calls.indexOf(step);
      const context = step.context;
      const catalog = groupTokens(context, "tool_catalog");
      const results = groupTokens(context, "tool_result");
      if (index === 0 && catalog) {
        rows.push({
          key: `${key}:catalog`,
          icon: "wrench",
          title: t("main.orch.rows.catalog"),
          actor: "harness",
          links: segmentLinks(context, "tool_catalog"),
          figure: t("main.ctx.tokens", { tokens: catalog }),
          sig: catalog,
          body: () => catalogBody(context, catalog),
        });
      }
      if (index > 0 && results) {
        rows.push({
          key: `${key}:reinject`,
          kind: "reinject",
          icon: "return",
          title: t("main.orch.rows.reinject"),
          actor: "harness",
          links: segmentLinks(context, "tool_result"),
          figure: `+${t("main.ctx.tokens", { tokens: results })}`,
          sig: results,
          body: () => [el("p", "", t("main.orch.rows.reinject_body", { tokens: results }))],
        });
      }
      const ended = step.ended;
      const last = index === calls.length - 1;
      const isFinal = catalog && ended && !ended.tool_calls.length && last && turn.status === "completed";
      let figure = t("main.orch.rows.read", { tokens: fmt(context?.used ?? 0) });
      if (ended) {
        const guess = approx(ended.usage_source === "estimate");
        figure = t("main.orch.rows.call_figure", {
          read: `${guess}${fmt(ended.prompt_tokens)}`,
          written: `${guess}${fmt(ended.output_tokens)}`,
          time: seconds(ended.duration_ms),
        });
        // Lot A: what the engine really evaluated, the tokens reused from its cache excluded.
        if (ended.evaluated_tokens != null) figure += ` · ${t("main.orch.rows.evaluated", { tokens: ended.evaluated_tokens })}`;
        const stopped = ["length", "cancelled"].includes(ended.stop_reason)
          ? section("main.orch.call.stop_reasons")[ended.stop_reason]
          : null;
        if (stopped) figure += ` · ${stopped}`;
      } else if (step.startedAt) {
        figure += ` · ${seconds(Date.now() - step.startedAt)}`;
      }
      rows.push({
        key: `${key}:call`,
        kind: "call",
        icon: turn.kind === "compaction" ? "note" : isFinal ? "chat" : "robot",
        // V1.4 story 4: the compaction turn's only call is the summary.
        title:
          turn.kind === "compaction"
            ? t("main.orch.rows.compaction")
            : isFinal
              ? t("main.orch.rows.answers")
              : t("main.orch.rows.calls_model"),
        actor: "model",
        // Story 34: a model out of the workstation: the call crosses the boundary.
        via: turn.model?.hosting === "network",
        discipline: "model",
        links: [`call:${step.id}`],
        figure,
        tone: ended && ended.stop_reason === "error" ? "error" : null,
        sticky: Boolean(ended && ended.stop_reason === "error"),
        sig: [Boolean(ended), step.startedAt],
        body: () => callBody(turn, step),
      });
      if (ended?.tool_calls.length) {
        const asked = ended.tool_calls;
        rows.push({
          key: `${key}:ask`,
          icon: "chat",
          title: t("main.orch.rows.asks_tool"),
          actor: "model",
          discipline: "model",
          links: [`call:${step.id}`],
          figure: asked.length > 1 ? plural(asked.length, "tool") : asked[0].name,
          sig: asked.length,
          body: () => asked.map((call) => el("pre", "step-code", formatCall(call))),
        });
      }
    } else if (step.type === "tool" && step.started.tool === "delegate") {
      rows.push(delegateRow(turn, step, key));
      // Story 19: the sub-agent's own steps, as indented child lines of the delegation.
      if (step.sub) for (const row of turnRows(step.sub)) rows.push({ ...row, sub: true });
    } else if (step.type === "tool") {
      const ended = step.ended;
      const harness = step.started.source === "harness";
      let figure = `${t("main.orch.running")} · ${seconds(Date.now() - step.startedAt)}`;
      if (ended) {
        const outcome = ended.status === "ok" ? (ended.truncated ? `OK · ${t("main.orch.rows.truncated")}` : "OK") : t("main.orch.error");
        figure = `${outcome} · ${seconds(ended.duration_ms)}`;
      }
      const net = step.outbound?.length ? hostOf(step.outbound[0].url) : null;
      rows.push({
        key,
        kind: step.started.tool === "load_tool_doc" ? "tool_doc" : "tool",
        icon: harness ? { skills: "book", global_memory: "disk" }[step.brick] || "book" : "wrench",
        // Story 34: a verb; the tool's label follows, as a note.
        title: harness ? step.started.phase_label : net ? t("main.orch.rows.runs_tool_out") : t("main.orch.rows.runs_tool"),
        note: harness ? "" : toolLabel(step.started.tool),
        actor: harness ? "model" : "harness",
        trigger: step.trigger,
        figure,
        net,
        outbound: step.outbound || [], // story 23: what `revealOutbound` looks for
        tone: ended && ended.status !== "ok" ? "error" : null,
        sticky: Boolean(ended && ended.status !== "ok"),
        sig: [Boolean(ended), ended?.status, step.outbound?.length ?? 0, step.todos],
        body: () => [toolBody(step), step.todos ? todoList(step.todos) : []].flat(), // P2
      });
    } else if (step.type === "hook") {
      const p = step.payload;
      const block = p.decision === "block";
      const pending = Boolean(step.approval && !step.resolved);
      let figure = HOOK_DECISIONS[p.decision];
      if (step.approval) figure = step.resolved ? APPROVAL_FIGURES[step.resolved.decision] : t("main.orch.rows.pending");
      rows.push({
        key,
        kind: "hook",
        icon: HOOK_ICONS[p.hook] || "hook",
        title: step.approval ? t("main.orch.approval.title") : `Hook ${p.hook.toUpperCase()} · ${p.hook_text}`,
        actor: step.approval ? "user" : "harness",
        trigger: hookTrigger(step),
        figure,
        net: step.approval ? step.approval.destination : null,
        tone: block ? "error" : pending ? "pending" : "hook",
        sticky: block || pending,
        sig: [p, step.approval, step.resolved, step.lines.length, toolLabel(step.approval?.tool ?? "")],
        body: () => [hookCard(step)],
      });
    } else if (step.type === "guardrail") {
      // Story 5 (CAP-5): a disclosure-row per guardrail checked; the blocking verdict
      // arrives already open (EXPERIENCE: « le verdict bloquant d'Orchestration »).
      const p = step.payload;
      const blocked = p.mode === "block" && p.detected;
      const masked = p.mode === "flag" && p.detected && p.masked_text != null;
      rows.push({
        key,
        icon: "shield",
        title: `${p.guardrail_text} · ${p.direction_text}`,
        actor: "harness",
        figure: p.verdict_text,
        tone: blocked || p.status === "error" ? "error" : masked || p.detected ? "pending" : "hook",
        sticky: blocked,
        sig: [p],
        body: () => [guardrailCard(step)],
      });
    } else if (step.type === "resource") {
      // S35: a resource the person joined, read by the harness (or reused by a replay).
      const ended = step.ended;
      const failed = ended?.status === "error";
      let figure = `${t("main.orch.running")} · ${seconds(Date.now() - step.startedAt)}`;
      if (ended?.status === "ok") figure = `${t("main.ctx.tokens", { tokens: ended.tokens ?? 0 })} · ${seconds(ended.duration_ms)}`;
      else if (ended) figure = failed ? t("main.orch.error") : t("main.orch.resource.stopped");
      rows.push({
        key,
        icon: "doc",
        title: t("main.orch.resource.title", { label: step.started.label_text }),
        actor: "harness",
        figure,
        net: resourceHost(step),
        outbound: step.outbound || [],
        tone: failed ? "error" : null,
        sticky: failed,
        sig: [ended, step.outbound?.length ?? 0],
        body: () => resourceBody(step),
      });
    } else if (step.type === "rag") {
      const ended = step.ended;
      const failed = ended?.status === "error";
      let figure = `${t("main.orch.running")} · ${seconds(Date.now() - step.startedAt)}`;
      if (ended) figure = failed ? t("main.orch.error") : `${plural(ended.excerpts.length, "excerpt")} · ${seconds(ended.duration_ms)}`;
      if (ended?.status === "cancelled") figure = t("main.orch.stopped");
      rows.push({
        key,
        kind: "rag",
        icon: "layers",
        title: t("main.orch.rows.rag_search"),
        actor: "harness",
        figure,
        tone: failed ? "error" : null,
        sticky: failed,
        sig: [Boolean(ended), ended?.status],
        body: () => ragBody(step),
      });
    } else if (step.type === "rerank") {
      // Story 16: the reranking of the search's candidates.
      const ended = step.ended;
      const failed = ended?.status === "error";
      const stopped = ended?.status === "cancelled";
      const done = step.progress ? `${step.progress.done} / ${step.progress.total} · ` : "";
      let figure = `${t("main.orch.running")} · ${done}${seconds(Date.now() - step.startedAt)}`;
      if (ended) {
        figure = stopped
          ? t("main.orch.stopped")
          : failed
            ? t("main.orch.error")
            : `${t("main.orch.rows.kept_of", { kept: plural(ended.keep, "kept"), total: String(ended.excerpts.length) })} · ${seconds(ended.duration_ms)}`;
      }
      rows.push({
        key,
        kind: "rerank",
        icon: "updown",
        title: t("main.orch.rows.rerank"),
        actor: "harness",
        figure,
        tone: failed ? "error" : null,
        sticky: failed,
        sig: [Boolean(ended), ended?.status, step.progress?.done],
        body: () => rerankBody(step),
      });
    } else if (step.type === "compression") {
      const ended = step.ended;
      const failed = ended?.status === "error";
      let figure = `${t("main.orch.running")} · ${seconds(Date.now() - step.startedAt)}`;
      if (ended) figure = compressionFigure(ended);
      rows.push({
        key,
        kind: "compression",
        icon: "compress",
        title: step.started.title_text,
        actor: "harness",
        figure,
        tone: failed ? "error" : null,
        sticky: failed,
        sig: [Boolean(ended), ended?.status],
        body: () => compressionBody(step),
      });
    } else if (step.type === "tool_call_malformed") {
      rows.push({
        key,
        icon: "cross",
        title: t("main.orch.malformed.title"),
        actor: "harness",
        figure:
          step.payload.reaction === "retry"
            ? t("main.orch.rows.retry")
            : turn.contextId
              ? t("main.orch.rows.delegation_stopped")
              : t("main.orch.rows.turn_stopped"),
        tone: "error",
        sticky: true,
        sig: 1,
        body: () => [malformedCard(step.payload)],
      });
    } else if (step.type === "limit_reached") {
      const retries = step.payload.limit.endsWith("retries");
      const title = turn.contextId ? t("main.orch.rows.sub_limit") : t("main.orch.rows.turn_limit");
      rows.push({
        key,
        icon: retries ? "cross" : "stop",
        title,
        actor: "harness",
        figure: LIMITS[step.payload.limit] || step.payload.limit,
        tone: retries ? "error" : "hook",
        sticky: retries,
        sig: 1,
        body: () => [harnessEvent(title, retries ? "error" : "info", [el("p", "", step.payload.message_text)])],
      });
    } else if (step.type === "prefix_not_reused") {
      // Lot 1 of 2026-10-04: « Cache non réutilisé », the cause and the tokens read again;
      // quiet: folded even as the live step (its message on a click).
      const cause = PREFIX_CAUSES[step.payload.cause];
      const again = step.payload.again_tokens;
      const reread = again > 0 ? t("main.orch.rows.again_tokens", { count: again }) : null;
      rows.push({
        key,
        icon: "info",
        title: t("main.orch.rows.prefix"),
        actor: "harness",
        figure: [cause, reread].filter(Boolean).join(" · "),
        tone: "hook",
        quiet: true,
        sig: 1,
        body: () => [harnessEvent(t("main.orch.rows.prefix"), "info", [el("p", "", step.payload.message_text)])],
      });
    } else if (step.type === "reasoning_cut") {
      // Lot C (N4): the reasoning reached its budget; the harness closed it and relaunched.
      rows.push({
        key,
        icon: "scissors",
        title: t("main.orch.rows.reasoning_cut"),
        actor: "harness",
        figure: t("main.orch.rows.reasoning_cut_figure", { tokens: step.payload.reasoning_tokens, reserve: step.payload.answer_reserve }),
        tone: "hook",
        sig: 1,
        body: () => [harnessEvent(t("main.orch.rows.reasoning_cut"), "info", [el("p", "", step.payload.message_text)])],
      });
    } else if (step.type === "reasoning_dropped") {
      // Native providers 3/5 (CAP-5): a reasoning of an earlier turn thrown away by the provider.
      rows.push({
        key,
        icon: "info",
        title: t("main.orch.rows.reasoning_dropped"),
        actor: "harness",
        figure: DROP_REASONS[step.payload.reason] || step.payload.reason,
        tone: "hook",
        sig: 1,
        body: () => [harnessEvent(t("main.orch.rows.reasoning_dropped"), "info", [el("p", "", step.payload.message_text)])],
      });
    }
  }
}

// Story 19 (EXPERIENCE: Sous-agent au travail): the delegation, its trigger, and the tokens
// the main context got against those that stayed in the sub-agent's.
function delegateRow(turn, step, key) {
  const ended = step.ended;
  const done = step.sub?.ended;
  let figure = `${t("main.orch.running")} · ${seconds(Date.now() - step.startedAt)}`;
  if (done?.status === "completed") {
    figure = subFigure(done);
  } else if (done?.status === "cancelled") {
    figure = t("main.orch.sub.stopped_title");
  } else if (done) {
    figure = `${SUB_STATUS[done.status] ?? done.status} · ${seconds(done.duration_ms)}`;
  } else if (ended) {
    figure = `${ended.status === "cancelled" ? t("main.orch.sub.stopped") : t("main.orch.sub.refused")} · ${seconds(ended.duration_ms)}`;
  }
  if (done && subState(done)) figure += ` · ${subState(done)}`;
  const failed = Boolean(ended && !["ok", "cancelled"].includes(ended.status));
  return {
    key,
    kind: "delegate",
    icon: "users",
    title: t("main.orch.sub.title"),
    actor: "model",
    trigger: step.trigger,
    figure,
    tone: failed ? "error" : null,
    sticky: failed,
    sig: [Boolean(ended), ended?.status, Boolean(done), step.sub?.steps.length ?? 0],
    body: () => delegateBody(turn, step),
  };
}

const SUB_STATUS = section("main.orch.sub.status");

// The saving of a finished delegation, in words (AD-1: the figures are the session's).
// `kept_tokens` counts every tool reply that stayed in the sub-agent: results, errors, refusals.
function subSaving(done) {
  if (done.status === "cancelled") return t("main.orch.sub.saving_cancelled");
  const guess = approx(done.estimated);
  const result = `${guess}${fmt(done.result_tokens)}`;
  if (done.status !== "completed") return t("main.orch.sub.saving_failed", { result });
  const kept = `${approx(done.context_estimated)}${fmt(done.kept_tokens ?? 0)}`;
  const figures = t("main.orch.sub.saving_figures", { kept, result });
  if ((done.kept_tokens ?? 0) <= done.result_tokens) return `${figures} ${t("main.orch.sub.saving_none")}`;
  return `${figures} ${t("main.orch.sub.saving", { saved: `${guess}${fmt(done.saved_tokens)}` })}`;
}

// Lot A (AD-11): the main context's state saved around the delegation, when it was.
function subState(done) {
  if (done.state_saved_bytes == null) return "";
  const size = intlNumber({ maximumFractionDigits: 1 }).format(done.state_saved_bytes / 1e6);
  const restored =
    done.state_restore_ms != null
      ? t("main.orch.sub.restored", { time: seconds(done.state_restore_ms) })
      : t("main.orch.sub.not_restored");
  return t("main.orch.sub.state_saved", { size, restored });
}

// The delegation line's key figure once the sub-agent is done.
function subFigure(done) {
  const guess = approx(done.estimated);
  const saving =
    done.saved_tokens > 0 ? t("main.orch.sub.saved", { tokens: `${guess}${fmt(done.saved_tokens)}` }) : t("main.orch.sub.no_saving");
  return `${t("main.orch.sub.reinjected", { tokens: `${guess}${fmt(done.result_tokens)}` })} · ${saving}`;
}

function delegateBody(turn, step) {
  const sub = step.sub;
  const done = sub?.ended;
  const nodes = [];
  const badge = triggerBadge(step.trigger);
  if (badge) nodes.push(badge);
  if (sub?.model) nodes.push(el("p", "subagent-model-line", t("main.subagent.model.named", { model: sub.model.label })));
  nodes.push(el("p", "label", t("main.orch.sub.task")), el("pre", "step-code", step.started.arguments.task ?? ""));
  if (sub?.started) {
    const tools = sub.started.tools.length ? sub.started.tools.map(toolLabel).join(", ") : t("main.orch.sub.no_tool");
    nodes.push(el("p", "", t("main.orch.sub.tools", { tools })));
  }
  if (!done) {
    const running = el("div", "token-counter", `${t("common.in_progress")} `);
    running.appendChild(tick(step.startedAt));
    nodes.push(running);
    return nodes;
  }
  const context = `${approx(done.context_estimated)}${fmt(done.context_tokens)}`;
  const cancelled = done.status === "cancelled";
  nodes.push(
    el(
      "div",
      "token-counter",
      `${t("main.orch.sub.calls", { calls: plural(done.calls, "call") })} · ${SUB_STATUS[done.status] ?? done.status}`
    ),
    el("p", "subagent-saving", `${subSaving(done)} ${t("main.orch.sub.full_context", { tokens: context })}`)
  );
  const where = subWhere(turn, sub);
  if (where) nodes.push(el("p", "subagent-where", where));
  nodes.push(subFigures(turn, step));
  if (!cancelled) {
    nodes.push(
      el("p", "label", done.status === "completed" ? t("main.orch.sub.result") : t("main.orch.sub.error_instead")),
      el("pre", "step-code", step.ended?.status === "ok" ? step.ended.result : done.result)
    );
  }
  if (sub.context) {  // no call rendered (e.g. blocked first): nothing to show
    const show = el("button", "subagent-show", t("main.orch.sub.show_context"));
    show.type = "button";
    show.addEventListener("click", () => showSubContext(turn.id, sub.contextId));
    nodes.push(show);
  }
  return nodes;
}

function showSubContext(turnId, contextId) {
  store.ctxView = { turn: turnId, sub: contextId };
  store.compare = null;
  if (store.hiddenPanes.delete("ctx")) savePaneLayout();
  stage.bring("ctx", { quiet: true });
  if (store.focusedPane !== null && store.focusedPane !== "ctx") store.focusedPane = null;
  render();
  document.querySelector("#ctx .ctx-view-switch [aria-selected='true']")?.focus();
}

function mcpServerLabel(server) {
  const option = store.bricks?.bricks.find((b) => b.id === "mcp")?.options?.find((o) => o.id === server);
  return option?.label_text ?? server;
}

// The MCP connections Orchestration shows (`renderSteps`): after the last clearing, from the
// conversation shown on, and after a reset those of the preparation too.
function shownConnections() {
  const visible = (s) => store.clearedSeq === null || s.seq > store.clearedSeq;
  return store.offTurn.filter(
    (s) => visible(s) && (store.resetSeq !== null || s.afterTurn >= store.chatFrom)
  );
}

function connectRow(step) {
  // The same line in the harness preparation and between two turns (EXPERIENCE: harness-prep).
  const ended = step.ended;
  const failed = ended?.status === "error";
  let figure = t("main.orch.connect.connecting");
  if (ended) figure = failed ? t("main.orch.connect.down") : `${t("main.orch.connect.connected")} · ${plural(ended.tools.length, "tool")}`;
  return {
    key: `mcp:${step.seq}`,
    icon: failed ? "cross" : "plug",
    title: mcpServerLabel(step.started.server),
    note: failed ? ended.error_text : "",
    actor: "harness",
    figure,
    net: step.outbound?.length ? hostOf(step.outbound[0].url) : null,
    links: stepLinks(step),
    outbound: step.outbound || [], // story 23: what `revealOutbound` looks for
    // Story 33: a public server's connection leaves the workstation; a local one is MCP's.
    discipline: step.outbound?.length ? "network" : "harness",
    tone: failed ? "unavailable" : null,
    sig: [ended, step.outbound?.length ?? 0],
    body: () => connectBody(step),
  };
}

// DOM nodes kept from one render to the next, by stable key: the 250 ms tick only updates
// their text, so a click or a key press on a line is never lost and the focus stays on it.
const railNodes = new Map(); // row key -> line and body nodes
const groupNodes = new Map(); // turn id (or "prep", "off:N") -> group nodes
const turnDurations = new WeakMap(); // turn -> `turn_ended.payload.duration_ms`
let seenTurns = 0;
let wasRunning = false; // the last turn ran at the previous render

// Story 34: the tile's letter, who acts: « R » the network (a tool or a connection that sent
// data out), else the model, the harness or the user.
const ACTOR_LETTERS = { model: "M", harness: "H", user: "U" };
const rowLetter = (row) => (row.net && row.outbound?.length ? "R" : ACTOR_LETTERS[row.actor] || "H");

function stepNode(row, open, flags) {
  let node = railNodes.get(row.key);
  if (!node) {
    const root = el("div", "turn-step");
    const line = el("button", "turn-step-line");
    line.type = "button";
    // Story 34, two rows: the tile (who acts) on both; the type's icon and the title on top,
    // who decides and where it goes under them; the key figure and the chevron on the right.
    const parts = {
      tile: el("span", "turn-step-tile"),
      icon: el("span", "turn-step-icon"),
      title: el("span", "turn-step-title"),
      meta: el("span", "turn-step-meta"),
      figure: el("span", "turn-step-figure"),
      chevron: el("span", "turn-step-chevron"),
    };
    parts.tile.setAttribute("aria-hidden", "true");
    parts.icon.setAttribute("aria-hidden", "true");
    parts.chevron.setAttribute("aria-hidden", "true");
    line.append(...Object.values(parts));
    Object.assign(parts, {
      trigger: el("span", "turn-step-trigger"),
      actor: el("span", "turn-step-actor"),
      via: el("span", "turn-step-via", ` · ${t("main.orch.via_network")}`),
      netMark: pictoEl("span", "net-mark", "globe", `${t("main.hosting.network")} →`),
      netHost: el("span", "net-host"),
    });
    // « (globe) RÉSEAU → host » wraps as one piece; only its host shrinks (story 8d).
    const net = el("span", "turn-step-net");
    net.append(parts.netMark, parts.netHost);
    parts.meta.append(parts.trigger, parts.actor, parts.via, net);
    // Story 9: « Forcé par l'utilisateur » / « Déclenché par le modèle », icon then label.
    parts.triggerIcon = el("span");
    parts.triggerIcon.setAttribute("aria-hidden", "true");
    parts.triggerLabel = el("span");
    parts.trigger.append(parts.triggerIcon, parts.triggerLabel);
    // Name and note share one span: they truncate together, before the host (A10).
    parts.name = el("span", "turn-step-name");
    parts.note = el("span", "turn-step-note");
    parts.title.append(parts.name, parts.note);
    const key = row.key;
    // Unfolds the step (story 8d) and selects it (story 34): its keys light the other panes.
    line.addEventListener("click", () => {
      toggleStep(key);
      select(`step:${key}`, readLinks(root));
      if (store.selection === `step:${key}`) revealCall(readLinks(root)); // story 32
      if (line.getAttribute("aria-expanded") === "true") guideStepOpened(railNodes.get(key)?.kinds); // V7
    });
    root.appendChild(line);
    node = { root, line, ...parts, body: null, bodySig: null };
    railNodes.set(key, node);
  }
  node.seen = true;
  node.sticky = Boolean(row.sticky);
  node.kinds = guideRowKinds(row); // V7
  setText(node.tile, rowLetter(row));
  setPicto(node.icon, row.icon);
  if (node.tile.dataset.discipline !== row.discipline) node.tile.dataset.discipline = row.discipline;
  if (node.root.dataset.discipline !== row.discipline) node.root.dataset.discipline = row.discipline;
  setLinks(node.root, row.links);
  setText(node.name, row.title);
  setText(node.note, row.note ? ` · ${row.note}` : "");
  node.note.hidden = !row.note;
  const trigger = triggerOf(row.trigger);
  node.trigger.hidden = !trigger;
  const triggerClass = `turn-step-trigger ${trigger ? trigger[0] : ""}`;
  if (node.trigger.className !== triggerClass) node.trigger.className = triggerClass;
  setPicto(node.triggerIcon, trigger ? trigger[1] : "");
  setText(node.triggerLabel, trigger ? trigger[2] : "");
  const [actorClass, actorLabel, actorIcon] = actorOf(row.actor);
  node.actor.className = `turn-step-actor ${actorClass}`;
  if (node.actor.dataset.label !== actorLabel || node.actor.dataset.icon !== actorIcon) {
    node.actor.dataset.label = actorLabel;
    node.actor.dataset.icon = actorIcon;
    node.actor.replaceChildren(picto(actorIcon), actorLabel);
  }
  node.via.hidden = !row.via;
  node.netMark.hidden = !row.net;
  node.netHost.hidden = !row.net;
  setText(node.netHost, row.net || "");
  setText(node.figure, row.figure);
  setText(node.chevron, open ? "▾" : "▸");
  // The whole title in the tooltip: the line truncates it first (A10).
  const tooltip = [
    row.title,
    row.note,
    trigger?.[2],
    actorLabel,
    row.via ? t("main.orch.via_network") : "",
    row.net ? `${t("main.hosting.network")} → ${row.net}` : "",
    row.figure,
  ]
    .filter(Boolean)
    .join(" · ");
  if (node.line.title !== tooltip) node.line.title = tooltip;
  node.line.setAttribute("aria-expanded", String(open));
  const classes = ["turn-step"];
  if (row.tone) classes.push(`tone-${row.tone}`);
  if (flags.current) classes.push("is-current");
  if (flags.selected) classes.push("is-selected");
  if (row.sub) classes.push("is-sub");
  const className = classes.join(" ");
  if (node.root.className !== className) node.root.className = className;
  if (open) {
    const sig = JSON.stringify(row.sig);
    if (!node.body || node.bodySig !== sig) {
      const body = el("div", "turn-step-body");
      body.append(...row.body());
      if (node.body) node.body.replaceWith(body);
      else node.root.appendChild(body);
      node.body = body;
      node.bodySig = sig;
    }
    refreshTicks(node.body);
  } else if (node.body) {
    node.body.remove();
    node.body = null;
    node.bodySig = null;
  }
  return node.root;
}

function groupNode(id, className, onToggle) {
  let node = groupNodes.get(id);
  if (!node) {
    const root = el("section", className);
    const head = el("button", "turn-group-head");
    head.type = "button";
    const chevron = el("span", "turn-group-chevron");
    chevron.setAttribute("aria-hidden", "true");
    head.appendChild(chevron);
    head.addEventListener("click", onToggle);
    const list = el("div", "turn-steps");
    root.appendChild(head);
    node = { root, head, chevron, list };
    groupNodes.set(id, node);
  }
  node.seen = true;
  return node;
}

function fillGroup(node, open, rowNodes) {
  setText(node.chevron, open ? "▾" : "▸");
  node.head.setAttribute("aria-expanded", String(open));
  if (open) {
    patchChildren(node.list, rowNodes);
    if (!node.list.isConnected) node.root.appendChild(node.list);
  } else {
    node.list.remove();
  }
}

function headParts(node, parts) {
  // The head's spans, created once: [className, text, measure?] each, `null` text hides it.
  // A text given as [measure | null, text] pairs is joined by « · », each measure with its
  // pictogram before it (V5).
  node.parts ||= parts.map(([className]) => {
    const span = el("span", className);
    node.head.appendChild(span);
    return span;
  });
  parts.forEach(([className, text, kind], i) => {
    const span = node.parts[i];
    if (span.className !== className) span.className = className;
    span.hidden = text === null;
    if (Array.isArray(text)) {
      const sig = JSON.stringify(text);
      if (span.dataset.sig !== sig) {
        span.dataset.sig = sig;
        span.replaceChildren(...text.flatMap(([measure, part], at) => [at ? " · " : "", measure ? measureIcon(measure) : "", part]));
      }
      return;
    }
    setText(span, text ?? "");
    if (kind && !span.querySelector("svg")) span.prepend(measureIcon(kind)); // `setText` dropped it
  });
}

function turnDuration(turn) {
  if (turn.status === null) return Date.now() - turn.startedAt;
  if (!turnDurations.has(turn)) {
    // Formatting only: the duration the session measured, read back from the journal.
    const ended = store.journal.findLast((e) => e.kind === "turn_ended" && e.turn_id === turn.id);
    turnDurations.set(turn, ended?.payload.duration_ms ?? null);
  }
  return turnDurations.get(turn);
}

function toggleSet(set, key) {
  if (set.has(key)) set.delete(key);
  else set.add(key);
}

function toggleStep(key) {
  const o = store.orch;
  if (key.startsWith("mcp:")) {
    toggleSet(o.prepOpen, key); // a connection line: no live to freeze
  } else if (railNodes.get(key)?.sticky) {
    o.selected = key; // stays unfolded whatever happens: no toggle, the live view goes on
  } else {
    // A click freezes the view (EXPERIENCE: direct par défaut); the live step stays open.
    if (o.live) {
      o.live = false;
      o.userOpen = new Set(o.current && !o.currentApart ? [o.current] : []);
    }
    toggleSet(o.userOpen, key);
    o.selected = key;
  }
  renderSteps();
}

// Story 23: the components some shown step or connection sent outbound data to, i.e. the
// network nodes a click leads from (`revealOutbound` finds something for them).
function outboundComponents() {
  const found = new Set();
  const add = (step) => {
    for (const request of step.outbound || []) found.add(request.component);
  };
  for (const turn of shownTurns()) {
    for (const step of turn.steps) {
      add(step);
      for (const sub of step.sub?.steps || []) add(sub);
    }
  }
  for (const step of shownConnections()) add(step);
  return found;
}

// Story 23: a click on a network node of the schema leads to what was sent to it. The last
// step of the turns shown (sub-agent included) whose outbound data went to that component,
// else the last connection shown: Orchestration shown again, turn and step unfolded, the view
// frozen as by a click on the step, its block open and brought on screen. Nothing sent to it
// in view: nothing to do, the node stays merely selected.
function revealOutbound(componentId) {
  const o = store.orch;
  const sentTo = (row) => row.outbound?.some((request) => request.component === componentId);
  let target = null;
  for (const turn of shownTurns()) {
    for (const row of turnRows(turn)) if (sentTo(row)) target = { row, turn };
  }
  if (!target) {
    const row = shownConnections().map(connectRow).findLast(sentTo);
    if (row) target = { row, turn: null };
  }
  if (!target) return;
  const { row, turn } = target;
  revealPane("orch");
  if (store.focusedPane !== null && store.focusedPane !== "orch") {
    store.focusedPane = null;
    render();
  }
  if (turn) {
    // A turn step: unfolded and the view frozen, as by a click on it (`toggleStep`).
    o.turnOpen.set(turn.id, true);
    if (o.live) {
      o.live = false;
      o.userOpen = new Set(o.current && !o.currentApart ? [o.current] : []);
    }
    o.userOpen.add(row.key);
    o.selected = row.key;
  } else {
    // A connection line: unfolded in place, no live view to freeze (`toggleStep`).
    o.prepGroupOpen = true;
    o.prepOpen.add(row.key);
  }
  for (const request of row.outbound) store.closedPayloads.delete(request.seq);
  renderSteps();
  // A body kept from the last render keeps a block the user folded: open it in place.
  const blocks = [...(railNodes.get(row.key)?.root.querySelectorAll(".outbound-payload") ?? [])];
  for (const block of blocks) block.open = true;
  blocks[0]?.scrollIntoView({ block: "nearest" });
  guideStepOpened(["outbound"]); // V7
}

function toggleTurn(id, open) {
  store.orch.turnOpen.set(id, !open);
  renderSteps();
}

function followLive() {
  const o = store.orch;
  o.live = true;
  o.userOpen.clear();
  o.turnOpen.clear();
  o.selected = null;
  renderSteps();
  const scroll = document.getElementById("orch-scroll");
  scroll.scrollTop = scroll.scrollHeight;
}

function renderOrchWorking() {
  // EXPERIENCE: working-indicator, also in Orchestration's header, phase and stopwatch.
  const box = document.getElementById("orch-working");
  const turn = activeTurn();
  box.hidden = !turn;
  if (!turn) return;
  let label = turn.phaseLabel || t("main.chat.preparing");
  if (turn.stopRequested) label = t("main.model.stop_requested");
  else if (turn.firstToken) label = t("main.orch.generating");
  const since = turn.callStartedAt ?? turn.startedAt;
  setText(document.getElementById("orch-working-label"), `${label}… ${seconds(Date.now() - since)}`);
}

let orchEmptyNote = null;

function renderSteps() {
  const o = store.orch;
  const scroll = document.getElementById("orch-scroll");
  const atBottom = scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight < 40;
  const shown = shownTurns();
  // A new turn in live mode: the previous one folds back to its head.
  if (store.turns.length > seenTurns && o.live) o.turnOpen.clear();
  seenTurns = store.turns.length;
  for (const node of railNodes.values()) node.seen = false;
  for (const node of groupNodes.values()) node.seen = false;

  // Only what follows the last clearing (Q1: MCP connections before it are hidden too).
  const visible = (s) => store.clearedSeq === null || s.seq > store.clearedSeq;
  const connections = (index) => store.offTurn.filter((s) => s.afterTurn === index && visible(s));
  const connectNodes = (steps) => steps.map((s) => stepNode(connectRow(s), o.prepOpen.has(`mcp:${s.seq}`), {}));

  // The current step: the last line of the last turn shown, unfolded and followed in live.
  const lastTurn = shown.at(-1);
  const lastOpen = lastTurn && (o.turnOpen.has(lastTurn.id) ? o.turnOpen.get(lastTurn.id) : true);
  const lastRows = lastOpen ? turnRows(lastTurn) : [];
  const currentRow = lastRows.at(-1);
  o.current = currentRow?.key ?? null;
  o.currentApart = Boolean(currentRow?.sticky || currentRow?.quiet);
  const running = Boolean(lastTurn && lastTurn.status === null);

  const top = [];
  // After a reset, the preparation keeps every connection seen before it (2026-09-25).
  const prep =
    store.resetSeq === null
      ? connections(store.chatFrom)
      : store.offTurn.filter((s) => s.afterTurn <= store.chatFrom && visible(s));
  if (prep.length) {
    const node = groupNode("prep", "turn-group harness-prep", () => {
      o.prepGroupOpen = !o.prepGroupOpen;
      renderSteps();
    });
    const down = prep.filter((s) => s.ended?.status === "error").length;
    headParts(node, [
      ["turn-group-title", t("main.orch.prep")],
      ["turn-group-summary", `${t("main.orch.prep_connections", { count: prep.length })}${down ? ` · ${t("main.orch.prep_down", { count: down })}` : ""}`],
    ]);
    fillGroup(node, o.prepGroupOpen, connectNodes(prep));
    top.push(node.root);
  }
  if (!shown.length) {
    orchEmptyNote ||= emptyNote("");
    setText(
      orchEmptyNote,
      cleared() ? clearedText() : t("main.orch.no_turn")
    );
    top.push(orchEmptyNote);
  }
  shown.forEach((turn, i) => {
    const index = store.chatFrom + i;
    if (index > store.chatFrom) {
      const between = connections(index);
      if (between.length) {
        const node = groupNode(`off:${index}`, "turn-off", () => {});
        node.head.hidden = true; // a connection between two turns: the lines alone, in place
        fillGroup(node, true, connectNodes(between));
        top.push(node.root);
      }
    }
    const isLast = turn === lastTurn;
    const open = o.turnOpen.has(turn.id) ? o.turnOpen.get(turn.id) : isLast;
    const node = groupNode(turn.id, "turn-group", () => toggleTurn(turn.id, node.head.getAttribute("aria-expanded") === "true"));
    node.root.classList.toggle("is-live", turn.status === null);
    const [statusClass, statusLabel] = turnStatusOf(turn.status) || ["is-running", t("main.orch.running")];
    const calls = turn.steps.filter((s) => s.type === "call" && s.startedAt).length;
    const duration = turnDuration(turn);
    const figures = [
      duration === null ? null : ["duration", seconds(duration)],
      [null, t("main.orch.sub.calls", { calls: plural(calls, "call") })],
      turn.cost ? ["cost", costText(turn.cost, t("main.cost.turn_label"))] : null,
    ];
    headParts(node, [
      ["turn-group-title", t("main.turn.name", { n: String(i + 1) })],
      [`turn-group-status ${statusClass}`, statusLabel],
      ["turn-group-replay", turn.replayOf ? t("main.chat.replay_badge") : null],
      ["turn-group-figures", figures.filter(Boolean)],
      ["turn-group-footprint is-energy", turnFootprint(turn.footprint, "energy"), "energy"],
      ["turn-group-footprint is-carbon", turnFootprint(turn.footprint, "carbon"), "carbon"],
      ["turn-group-message", quote(turn.message)],
    ]);
    node.head.title = turn.message;
    node.parts[0].title = turnIdTitle(turn); // story 22: links « Tour N » to the journal
    const rowNodes = open
      ? (isLast ? lastRows : turnRows(turn)).map((row) => {
          const isCurrent = isLast && row.key === o.current;
          // Lot 1 of 2026-10-04: a quiet row (`prefix_not_reused`) is never unfolded as the live one.
          const unfolded = row.sticky || (o.live ? isCurrent && !row.quiet : o.userOpen.has(row.key));
          return stepNode(row, unfolded, { current: isCurrent && running, selected: row.key === o.selected });
        })
      : [];
    fillGroup(node, open, rowNodes);
    top.push(node.root);
  });
  const trailing = shown.length ? connections(store.chatFrom + shown.length) : [];
  if (trailing.length) {
    const node = groupNode(`off:${store.chatFrom + shown.length}`, "turn-off", () => {});
    node.head.hidden = true;
    fillGroup(node, true, connectNodes(trailing));
    top.push(node.root);
  }
  patchChildren(scroll, top);
  for (const [key, node] of railNodes) if (!node.seen) railNodes.delete(key);
  for (const [key, node] of groupNodes) if (!node.seen) groupNodes.delete(key);

  // Followed while the user stays at the bottom; a manual scroll up is never taken back.
  // Also on the render where it just stopped: its last rows may land in the same frame.
  if (o.live && (running || wasRunning) && atBottom) scroll.scrollTop = scroll.scrollHeight;
  wasRunning = running;
  document.getElementById("follow-live").hidden = o.live;
  renderOrchWorking();
}

// Story 33: the top bar's message may be cut on a narrow window: its whole text in the tooltip.
function setTopStatus(text, title = text) {
  const status = document.getElementById("top-status");
  setText(status, text);
  if (status.title !== title) status.title = title;
}

function renderChips() {
  panes.renderChips();
}

function renderMenu() {
  const list = document.getElementById("pane-menu-list");
  list.innerHTML = "";
  for (const paneId of PANES) {
    const visible = !store.hiddenPanes.has(paneId);
    const li = document.createElement("li");
    const label = document.createElement("label");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = visible;
    checkbox.addEventListener("change", () => togglePane(paneId));
    label.appendChild(checkbox);
    label.append(PANE_LABELS[paneId]);
    li.appendChild(label);
    // D1: the last visible pane cannot be hidden; the reason is written beside, not only a tooltip.
    setUnavailable(checkbox, panes.canHide(paneId) ? null : t("common.panes.one_visible"), { after: label });
    list.appendChild(li);
  }
  // Story 11b: the diagnostic, besides the model indicator, after a separator.
  const separator = document.createElement("li");
  separator.className = "pane-menu-separator";
  separator.setAttribute("role", "separator");
  list.appendChild(separator);
  const item = document.createElement("li");
  const link = document.createElement("a");
  link.href = "/diagnostic";
  link.className = "pane-menu-link";
  link.textContent = t("main.panes.diagnostic");
  item.appendChild(link);
  list.appendChild(item);
}

function renderPaneVisibility() {
  panes.render();
  stage.render(); // C3: after the panes' classes, the stage's own
}

// ---------- event log: every event the harness emits, folded at the bottom of Orchestration ----------

const KIND_LABELS = section("main.log.kinds");
const MODEL_LOAD_STATUS = section("main.log.model_load_status");
const MEMORY_OPS = section("main.log.memory_ops");
const SESSION_STATES = section("main.log.session_states");

// Story 29: how a generation of the « LLM nu » screen ended.
const LAB_STATUS = section("main.log.lab_status");
// Correction E (2026-10-05): its first load's read of the next token's probabilities.
const LAB_PEEK_LABELS = section("main.log.lab_peek");
// Correctif du 2026-10-02: how a RAG workshop's stage or run ended, and the language names.
const RAG_LAB_STATUS = section("main.log.rag_lab_status");
const LANGUAGE_NAMES = section("main.log.languages");

// A RAG workshop stage, « Dense retrieval »: its label is in the run's
// `rag_lab_run_started` (lot 5c-1: one chain per run, its `stages`), its kind when that event
// is not on the page. B2 (2026-10-05): BM25's index, built at BUILD (`part` « index »), keeps
// the BM25 stage's id but has its own name.
function ragLabStage(p) {
  if (p.part === "index") return t("main.log.rag_lab_lexical_index");
  const run = store.journal.findLast((e) => e.kind === "rag_lab_run_started" && e.payload.run_id === p.run_id);
  const stage = run?.payload.stages?.find((s) => s.stage_id === p.stage_id);
  return stage?.label_text ?? p.kind;
}

// Story 29: « T 0,7 · top-k 20 · top-p 0,8 · min-p 0 », a value not sent as « — ».
function samplingSummary(s) {
  if (s.source === "provider") return s.note_text || t("main.log.sampling_provider");
  const part = (label, value) => `${label} ${value === null || value === undefined ? "—" : fmt(value)}`;
  return [part("T", s.temperature), part("top-k", s.top_k), part("top-p", s.top_p), part("min-p", s.min_p)].join(" · ");
}

function eventSummary(group) {
  // One line per event, formatting only (AD-1).
  const e = group.events[0];
  const p = e.payload;
  switch (e.kind) {
    case "model_delta":
      return group.events.map((d) => d.payload.text).join("");
    case "session_state":
      return [SESSION_STATES[p.state] || p.state, p.reason_text].filter(Boolean).join(" · ");
    case "architecture_changed":
      return `${plural(p.nodes.length, "node")}, ${plural(p.edges.length, "edge")}`;
    case "bricks_changed":
      return t("main.log.bricks_wanted", { wanted: String(p.bricks.filter((b) => b.wanted).length), total: String(p.bricks.length) });
    case "context_rendered":
    case "context_preview":
    case "context_reconciled":
      return `${t("main.orch.overflow.figures", { used: p.used, usable: p.usable })} · ${plural(p.segments.length, "segment")}`;
    case "context_overflow":
      return t("main.orch.overflow.figures", { used: p.used, usable: p.usable });
    case "context_window_state": {
      const chosen = p.configured !== p.window ? t("main.window.chosen", { window: p.configured }) : "";
      return [p.model_label, `${t("main.window.choice", { window: p.window })}${chosen}`].filter(Boolean).join(" · ");
    }
    case "language_changed":
      return LANGUAGE_NAMES[p.language] ?? p.language;
    case "cloud_catalog_updated": // C2: the provider, its count of text models or why not read
      return [p.provider_name ?? p.provider_id, p.error_text ?? plural(p.count, "model")].join(" · ");
    case "turn_started":
      return quote(p.message);
    case "turn_ended":
      return [
        turnStatusOf(p.status)?.[1] ?? p.status,
        p.duration_ms == null ? null : seconds(p.duration_ms),
        p.cost_in_usd != null ? costText(p, "") : null,
        p.energy_wh_min != null ? footprintText(p) : null,
      ]
        .filter(Boolean)
        .join(" · ");
    case "consumption_updated":
      return [
        p.calls
          ? `${t("main.cost.text", { label: "", input: `${approx(p.approx)}${usd(p.total_in_usd)}`, output: `${approx(p.approx)}${usd(p.total_out_usd)}` })} · ${plural(p.calls, "call")}`
          : null,
        p.impact_calls ? t("main.log.footprint", { footprint: footprintText(p), calls: plural(p.impact_calls, "call") }) : null,
      ]
        .filter(Boolean)
        .join(" · ") || plural(p.calls, "call"); // a total with no priced call (cache saving, reset)
    case "compaction_state":
      // The strategies offered on the short memory: what each one does, or why it is unavailable.
      return p.choices.map((c) => (c.available ? c.detail_text : c.reason_text || c.detail_text)).join(" · ");
    case "model_call_started":
      return p.sampling ? `${p.phase_label} · ${samplingSummary(p.sampling)}` : p.phase_label;
    case "mcp_connect_started":
    case "model_load_started":
    case "llm_generation_started":
    case "rag_lab_run_started":
      return p.phase_label;
    // Correctif du 2026-10-02: the RAG workshop's run, in the log only.
    case "rag_lab_stage_started":
      return p.phase_label;
    case "rag_lab_model_loading": // S36
    case "rag_lab_model_loaded":
      return `${ragLabStage(p)} · ${p.model_label}`;
    case "rag_lab_stage_progress":
      return `${ragLabStage(p)} · ${t("main.log.rag_lab_progress", { done: p.done, total: p.total })}`;
    case "rag_lab_stage_ended":
      return [
        ragLabStage(p),
        RAG_LAB_STATUS[p.status] ?? p.status,
        p.status === "ok" && p.items.length ? plural(p.items.length, "excerpt") : null,
        ["ok", "error", "cancelled"].includes(p.status) ? seconds(p.duration_ms) : null,
      ]
        .filter(Boolean)
        .join(" · ");
    case "rag_lab_run_ended":
      return [RAG_LAB_STATUS[p.status] ?? p.status, seconds(p.duration_ms)].filter(Boolean).join(" · ");
    case "llm_token":
      return group.events
        .filter((x) => x.kind === "llm_token")
        .map((x) => x.payload.text)
        .join("")
        .slice(0, 200);
    case "model_load_step":
      return `${p.label_text} · ${seconds(p.duration_ms)}`;
    case "llm_generation_ended":
    case "llm_layers_ended": // S11
      return [LAB_STATUS[p.status] ?? p.status, seconds(p.duration_ms), p.message_text]
        .filter(Boolean)
        .join(" · ");
    case "model_load_ended":
      return [labelValue(p.model.label, MODEL_LOAD_STATUS[p.status] ?? p.status), seconds(p.duration_ms), p.reason_text]
        .filter(Boolean)
        .join(" · ");
    case "model_call_ended": {
      const evaluated = p.evaluated_tokens != null ? ` · ${t("main.log.evaluated", { tokens: p.evaluated_tokens })}` : "";
      const footprint = p.energy_wh_min != null ? ` · ${footprintText(p)}` : "";
      return `${t("main.orch.rows.read", { tokens: fmt(p.prompt_tokens) })}${evaluated} · ${t("main.log.written", { tokens: p.output_tokens })} · ${seconds(p.duration_ms)} · ${p.stop_reason}${footprint}`;
    }
    case "tool_started":
      return formatCall({ name: p.tool, arguments: p.arguments });
    case "tool_ended":
      return `${p.status}${p.truncated ? ` · ${t("main.orch.rows.truncated")}` : ""} · ${seconds(p.duration_ms)}`;
    case "outbound_request":
      return `${p.method} ${p.url}`;
    // Recette du 02/10 (R2): a refusal's status, then the quota headers left in clear.
    case "outbound_response": {
      const quota = (p.headers ?? [])
        .filter((h) => !h.masked && /^(x-)?ratelimit-|^retry-after$/i.test(h.name))
        .map((h) => `${h.name}: ${h.value}`)
        .join(", ");
      return [String(p.status), `${p.method} ${p.url}`, quota].filter(Boolean).join(" · ");
    }
    case "mcp_connect_ended":
      return p.status === "ok"
        ? `${labelValue(mcpServerLabel(p.server), plural(p.tools.length, "tool"))} · ${seconds(p.duration_ms)}`
        : labelValue(mcpServerLabel(p.server), p.error_text);
    // S34: a resource joined to the message.
    case "mcp_resource_started":
      return labelValue(mcpServerLabel(p.server), p.label_text);
    case "mcp_resource_ended":
      return p.status === "ok"
        ? `${labelValue(mcpServerLabel(p.server), p.label_text)} · ${t("main.orch.rows.read", { tokens: fmt(p.tokens) })}${p.truncated ? ` · ${t("main.orch.rows.truncated")}` : ""} · ${seconds(p.duration_ms)}`
        : labelValue(mcpServerLabel(p.server), p.error_text);
    // Story 6 (2026-09-30): the MCP workshop's exchanges, in the log only.
    case "mcp_lab_message":
      return `${t(p.direction === "to_server" ? "mcp.to_server" : "mcp.from_server")} · ${p.method || "—"} · ${seconds(p.elapsed_ms)}`;
    case "mcp_lab_connect_ended":
      return p.status === "ok"
        ? `${labelValue(mcpServerLabel(p.server), plural((p.tools ?? []).length, "tool"))} · ${seconds(p.duration_ms)}`
        : labelValue(mcpServerLabel(p.server), p.error_text);
    case "mcp_lab_call_ended":
      return [labelValue(mcpServerLabel(p.server), p.tool), seconds(p.duration_ms), p.error_text]
        .filter(Boolean)
        .join(" · ");
    // V1.1 vague 2, story 1: the tool policy's "ask" rule, in the log only.
    case "mcp_lab_authorization_requested":
      return [labelValue(mcpServerLabel(p.server), p.tool), p.risk].filter(Boolean).join(" · ");
    case "mcp_lab_authorization_resolved":
      return [labelValue(mcpServerLabel(p.server), p.tool), p.decision].filter(Boolean).join(" · ");
    // Lot 4 of 2026-10-04 (AD-27): the workshop's other exchanges, in the log only.
    case "mcp_lab_exchange_started":
      return [labelValue(mcpServerLabel(p.server), p.exchange), p.tool ?? p.uri ?? p.prompt ?? p.question]
        .filter(Boolean)
        .join(" · ");
    case "mcp_lab_read_ended":
      return [labelValue(mcpServerLabel(p.server), p.uri), seconds(p.duration_ms), p.error_text]
        .filter(Boolean)
        .join(" · ");
    case "mcp_lab_prompt_ended":
      return [labelValue(mcpServerLabel(p.server), p.name), seconds(p.duration_ms), p.error_text]
        .filter(Boolean)
        .join(" · ");
    case "mcp_lab_model_started":
      return p.phase_label;
    case "mcp_lab_model_ended":
      return [p.outcome ?? p.status, seconds(p.duration_ms), p.refusal_text ?? p.error_text]
        .filter(Boolean)
        .join(" · ");
    case "mcp_lab_ask_ended":
      return [labelValue(mcpServerLabel(p.server), p.outcome ?? p.status), seconds(p.duration_ms), p.error_text]
        .filter(Boolean)
        .join(" · ");
    case "mcp_lab_closed":
      return labelValue(mcpServerLabel(p.server), p.cause);
    case "hook_decided":
      return [p.hook.toUpperCase(), p.point_text, HOOK_DECISIONS[p.decision], p.rule_text].filter(Boolean).join(" · ");
    case "guardrail_verdict":
      return `${p.guardrail_text} · ${p.direction_text} · ${p.verdict_text}`;
    case "security_event": // story 9: the reason, already in the session's language
      return p.reason_text;
    case "effect_applied":
      if (p.effect === "memory_write") return `${MEMORY_OPS[p.op] ?? p.op} · ${quote(p.text)}`;
      if (["model_download", "model_download_stopped", "rag_index_write", "extra_installed"].includes(p.effect)) return p.lines.join(" · ");
      if (p.effect === "audit_append") return t("main.log.audit_lines", { lines: plural(p.lines.length, "line") });
      return p.key ?? p.id ?? p.effect;
    case "memory_changed":
      return p.error_text ?? `${plural(p.entries.length, "entry")} · ${p.path}`;
    case "approval_requested":
      return `${p.tool} → ${p.destination}`;
    case "approval_resolved":
      return approvalDecision(p);
    case "subagent_started":
      return p.task;
    case "subagent_ended":
      return [p.status === "completed" ? subFigure(p) : SUB_STATUS[p.status] ?? p.status, subState(p)]
        .filter(Boolean)
        .join(" · ");
    case "rag_search_started":
      return `${quote(p.query)} · ${t("main.log.at_most", { count: p.top_k })}`;
    case "rag_rerank_started":
      return `${quote(p.query)} · ${plural(p.candidates, "candidate")}, ${plural(p.keep, "kept")}`;
    case "rag_rerank_progress":
      return t("main.log.rerank_progress", { done: p.done, total: p.total });
    case "rag_rerank_ended":
      return p.status === "ok"
        ? `${t("main.orch.rows.kept_of", { kept: plural(p.keep, "kept"), total: String(p.excerpts.length) })} · ${seconds(p.duration_ms)}` +
            (p.excerpts.length ? ` · ${t("main.log.rerank_first", { title: p.excerpts[0].title_text, before: String(p.excerpts[0].before) })}` : "")
        : p.error_text;
    case "compression_started":
      return `${plural(p.items, "text")} · ${p.compressor_text}`;
    case "compression_ended":
      return p.status === "ok" ? compressionFigure(p) : p.error_text;
    case "rag_search_ended":
      return p.status === "ok"
        ? `${plural(p.excerpts.length, "excerpt")} · ${seconds(p.duration_ms)}` +
            (p.excerpts.length ? ` · ${t("main.log.search_best", { title: p.excerpts[0].title_text, score: scoreFormat().format(p.excerpts[0].score) })}` : "")
        : p.error_text;
    case "tool_call_malformed":
      return p.detail_text;
    case "output_truncated":
      return t("main.orch.overflow.figures", { used: p.output_tokens, usable: p.max_tokens });
    case "reasoning_cut":
      return t("main.log.reasoning_cut", { tokens: p.reasoning_tokens, budget: p.budget, reserve: p.answer_reserve });
    case "reasoning_dropped":
      return t("main.log.reasoning_dropped", { reason: DROP_REASONS[p.reason] || p.reason, path: p.path });
    case "diagnostic_check":
      return `${labelValue(p.check, p.status)} · ${p.message_text}`;
    case "diagnostic_progress":
      return p.total ? t("main.log.diagnostic_progress", { count: p.done, total: String(p.total) }) : t("main.log.diagnostic_nothing_to_probe");
    case "llm_tokenized":
      return p.exact
        ? `${t("main.ctx.tokens", { tokens: String(p.figures_text?.token_count ?? p.token_count) })} · ${p.model_label}`
        : `≈ ${t("main.log.estimate", { tokens: String(p.figures_text?.estimate ?? p.estimate) })} · ${p.model_label}`;
    case "conversation_cleared":
      return t("main.log.cleared");
    case "harness_reset":
      return t("main.log.reset");
    case "clear_undone":
      return t("main.d2_undo.done");
    case "scenario_changed":
      return p.active ? (findScenario(p.active)?.title_text ?? p.active) : t("main.log.no_scenario");
    case "guide_changed": {
      // H1: « 2 étapes faites sur 4 », or whether the tour is shown.
      const shown = t(p.enabled ? "main.h1_guide.log_shown" : "main.h1_guide.log_hidden");
      if (!p.steps.length) return shown;
      const done = p.steps.filter((s) => s.done).length;
      return `${t("main.h1_guide.log_progress", { done: String(done), total: String(p.steps.length) })} · ${shown}`;
    }
    case "trainer_mode_changed":
      return t(p.enabled ? "main.h4_trainer.log_on" : "main.h4_trainer.log_off");
    // Spec v2-agents (L1): the kinds of lots L, M and P, before their own stories format them.
    case "route_decided":
      return [p.chosen?.label, p.rule_text].filter(Boolean).join(" · ");
    case "team_started":
      return p.task;
    case "team_message":
      return `${p.from_agent} → ${p.to_agent}`;
    case "team_ended":
      return [SUB_STATUS[p.status] ?? p.status, p.reason_text].filter(Boolean).join(" · ");
    case "todo_updated":
      return `${p.items.filter((i) => i.status === "done").length}/${p.items.length}`;
    // Q1: « Mes documents ».
    case "user_doc_added":
      return `${p.title_text} · ${plural(p.chars, "text_char")}`;
    case "user_doc_refused":
      return [p.name, p.reason_text].filter(Boolean).join(" · ");
    case "user_docs_erased":
      return [plural(p.count, "doc_erased"), p.report.remaining.length ? plural(p.report.remaining.length, "file_left") : null]
        .filter(Boolean)
        .join(" · ");
    default:
      return p.message_text ?? "";
  }
}

// Rows are built only once the log is unfolded, then kept: consecutive `model_delta` of one
// call share a row (« Morceaux de réponse × N »), every other event has its own.
const eventLog = { groups: [], processed: 0, rows: [], list: null, labStreams: new Map() };

function syncLogGroups() {
  for (; eventLog.processed < store.journal.length; eventLog.processed++) {
    const e = store.journal[eventLog.processed];
    if (e.kind === "scenario_changed" && e.payload?.refresh) continue; // lot E: not a launch
    const last = eventLog.groups.at(-1);
    const first = last?.events[0];
    // Story 29: one line per generation of the « LLM nu » screen, its tokens and deltas.
    if (e.context_id === "llm" && (e.kind === "llm_token" || e.kind === "model_delta")) {
      const stream = eventLog.labStreams.get(e.step_id);
      if (stream) stream.events.push(e);
      else {
        const group = { key: e.seq, kind: "llm_token", events: [e] };
        eventLog.labStreams.set(e.step_id, group);
        eventLog.groups.push(group);
      }
      continue;
    }
    if (e.kind === "model_delta" && first?.kind === "model_delta" && first.call_id === e.call_id && first.turn_id === e.turn_id) {
      last.events.push(e);
    } else {
      eventLog.groups.push({ key: e.seq, kind: e.kind, events: [e] });
    }
  }
}

function logRow(i) {
  const group = eventLog.groups[i];
  let row = eventLog.rows[i];
  if (!row) {
    const li = el("li", "event-log-item");
    const line = el("button", "event-log-line");
    line.type = "button";
    const parts = {
      time: el("span", "event-log-time"),
      name: el("span", "event-log-name"),
      kind: el("code", "event-log-kind", group.kind),
      summary: el("span", "event-log-summary"),
      chevron: el("span", "event-log-chevron"),
    };
    parts.chevron.setAttribute("aria-hidden", "true");
    line.append(...Object.values(parts));
    line.addEventListener("click", () => {
      toggleSet(store.orch.logRowsOpen, group.key);
      logRow(i);
    });
    li.appendChild(line);
    setText(parts.time, dateTimeFormat({ hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(new Date(group.events[0].ts)));
    row = { li, line, ...parts, json: null, count: 0 };
    eventLog.rows[i] = row;
  }
  const count = group.events.length;
  const open = store.orch.logRowsOpen.has(group.key);
  if (row.count !== count) {
    const merged = group.kind === "model_delta" && count > 1;
    const tokens = group.kind === "llm_token" ? group.events.filter((x) => x.kind === "llm_token").length : 0;
    // Correction E (2026-10-05): the LLM workshop's first load reads the next token's
    // probabilities only (`candidates_only`): named a read, never a generation.
    const peek = group.events[0].payload?.candidates_only ? LAB_PEEK_LABELS[group.kind] : null;
    setText(
      row.name,
      merged
        ? t("main.log.deltas", { count: fmt(count) })
        : tokens
          ? t("main.log.lab_tokens", { count: fmt(tokens) })
          : (peek ?? (KIND_LABELS[group.kind] || group.kind))
    );
    const summary = eventSummary(group);
    setText(row.summary, summary);
    row.line.title = summary;
  }
  setText(row.chevron, open ? "▾" : "▸");
  row.line.setAttribute("aria-expanded", String(open));
  const masked = projectionOn();
  if (open && (!row.json || row.count !== count || row.masked !== masked)) {
    // The raw JSON, on demand: the whole envelope, or one line per chunk of a merged row.
    // In projection the trainer's notes never reach the room (H4, R7): masked wherever they sit.
    const show = (e, indent) => JSON.stringify(masked ? maskTrainerNotes(e) : e, null, indent);
    const text = count > 1 ? group.events.map((e) => show(e)).join("\n") : show(group.events[0], 2);
    const json = el("pre", "event-log-json", text);
    if (row.json) row.json.replaceWith(json);
    else row.li.appendChild(json);
    row.json = json;
  } else if (!open && row.json) {
    row.json.remove();
    row.json = null;
  }
  row.count = count;
  row.masked = masked;
  return row.li;
}

// A copy of `value` whose `trainer_notes_text` fields, at any depth, carry a short translated
// text instead of the notes (the Journal's raw JSON, in projection).
function maskTrainerNotes(value) {
  if (Array.isArray(value)) return value.map(maskTrainerNotes);
  if (value === null || typeof value !== "object") return value;
  const out = {};
  for (const [k, v] of Object.entries(value)) {
    out[k] = k === "trainer_notes_text" && v ? t("trainer.notes_masked") : maskTrainerNotes(v);
  }
  return out;
}

function renderJournal() {
  const o = store.orch;
  const head = document.getElementById("event-log-head");
  setText(document.getElementById("event-log-chevron"), o.logOpen ? "▾" : "▸");
  setText(
    document.getElementById("event-log-title"),
    t("main.log.title", { count: fmt(store.journal.length - store.logFrom) })
  );
  head.setAttribute("aria-expanded", String(o.logOpen));
  if (!o.logOpen) {
    eventLog.list?.remove();
    return;
  }
  if (!eventLog.list) {
    eventLog.list = el("ol", "event-log-list");
    eventLog.list.id = "event-log-list";
    eventLog.empty = el("li", "empty-note", t("main.log.empty"));
  }
  const list = eventLog.list;
  const atBottom = !list.isConnected || list.scrollHeight - list.scrollTop - list.clientHeight < 30;
  if (!list.isConnected) document.getElementById("event-log").appendChild(list);
  syncLogGroups();
  // Groups only grow at the end: the last known row is updated, new ones are appended.
  for (let i = Math.max(eventLog.rows.length - 1, 0); i < eventLog.groups.length; i++) {
    const li = logRow(i);
    if (!li.isConnected) list.appendChild(li);
  }
  if (eventLog.groups.length) eventLog.empty.remove();
  else list.appendChild(eventLog.empty);
  if (atBottom) list.scrollTop = list.scrollHeight;
}

function toggleJournal() {
  store.orch.logOpen = !store.orch.logOpen;
  renderJournal();
}

// Brick id -> chip icon in the harness frame (formatting only).
const BRICK_ICONS = {
  short_memory: "brain",
  system_prompt: "scroll",
  global_memory: "disk",
  reasoning: "bulb",
  tools: "wrench",
  mcp: "plug",
  skills: "book",
  hooks: "hook",
  subagent: "users",
  rag: "layers",
  compression: "compress",
};
// A component with its own icon in the harness frame (story 16: the reranker).
const COMPONENT_ICONS = { "rag.reranker": "updown" };
const POSE_LABELS = section("main.schema.poses");
// Hook id -> its point of attachment, in the order the strip lists them (formatting only, like
// HOOK_ICONS): the order of a turn, from the user's message to its end.
const HOOK_POINT_ORDER = ["h3", "h1", "h5", "h2"];
const HOOK_POINTS = section("main.schema.hook_points");
// Tool name -> icon of its round tile (formatting only); any other tool gets the wrench.
const TOOL_ICONS = {
  get_datetime: "clock",
  calculator: "calculator",
  read_file: "folder",
  search_documents: "search",
  public_holidays: "calendar",
  wikipedia_summary: "search",
  fetch_page: "link",
};
// The bins (EXPERIENCE: arch-group), by `node.kind` and `node.hosting` of `architecture_changed`
// (AD-12), each in a column of its zone: [Outils], [Serveurs MCP, Fichiers], [Skills] on the
// workstation, [Outils réseau, Serveurs MCP publics] on the network side.
const ARCH_GROUPS = [
  { zone: "local", col: 0, kind: "tool", hosting: "local", shape: "tool", icon: "wrench", title: "tools" },
  { zone: "local", col: 1, kind: "mcp_server", hosting: "local", shape: "mcp", icon: "plug", title: "mcp_servers" },
  { zone: "local", col: 1, kind: "file", shape: "file", icon: "doc", title: "files" },
  { zone: "local", col: 2, kind: "skill", shape: "skill", icon: "book", title: "skills" },
  { zone: "network", col: 0, kind: "tool", hosting: "network", shape: "tool", icon: "wrench", title: "network_tools" },
  { zone: "network", col: 0, kind: "mcp_server", hosting: "network", shape: "mcp", icon: "plug", title: "public_mcp_servers" },
];
const GROUP_TITLES = section("main.schema.groups");
const SHAPE_LABELS = section("main.schema.shapes");

// The robot's pose, derived from the turn's events only (AD-1); `sub`: the sub-agent's robot,
// from the running sub-agent of the active turn (story 19).
function robotPose(sub = false) {
  const turn = activeTurn();
  const steps = sub ? [...(turn?.subs.values() ?? [])].findLast((s) => !s.ended)?.steps : turn?.steps;
  // Only calls and tools: e.g. a `prefix_not_reused` step lands between a call and its start.
  const step = steps?.filter((s) => s.type === "call" || s.type === "tool").at(-1);
  if (!step || step.ended) return "idle";
  if (step.type === "tool") return "tool";
  return step.type === "call" && step.startedAt ? "thinking" : "idle";
}

// The robot mascot (DESIGN.md > arch-model): its own drawing, « Modèle » and the model's name
// in HTML under it.
function robot(pose, modelNode, sub = false, mainNode = null) {
  const name = modelNode?.model ?? null;
  // L4: the sub-agent's robot names its model when it is not the main one's.
  const own = sub && Boolean(name) && ["model", "hosting", "provider"].some((key) => modelNode[key] !== mainNode?.[key]);
  const who = own
    ? t("main.subagent.model.robot", { model: name })
    : sub ? t("main.schema.sub_robot") : name ? t("main.schema.model_named", { model: name }) : t("main.schema.model");
  const label = labelValue(who, POSE_LABELS[pose]);
  const classes = `robot${sub ? " robot-sub" : ""}${pose === "idle" ? "" : " is-active"}`;
  // Its `is-active` is its pose (the antenna), not a halo: not a block of the diagram.
  const button = schemaButton(classes, sub ? "core.model_sub" : "core.model", undefined, false);
  button.setAttribute("aria-label", label);
  button.title = label;
  const cx = 40;
  const svg = svgEl("svg", { class: "robot-drawing", viewBox: "4 14 74 70", width: 60, height: 57 });
  svg.setAttribute("aria-hidden", "true");
  const stroke = { class: "robot-face", fill: "none" };
  const face =
    pose === "idle"
      ? [
          svgEl("path", { ...stroke, d: `M${cx - 12} 52 q4 3 8 0` }),
          svgEl("path", { ...stroke, d: `M${cx + 4} 52 q4 3 8 0` }),
        ]
      : [
          svgEl("circle", { class: "robot-eye", cx: cx - 7, cy: 50, r: 2.5 }),
          svgEl("circle", { class: "robot-eye", cx: cx + 7, cy: 50, r: 2.5 }),
        ];
  if (pose === "thinking") {
    for (const dx of [-5, 0, 5]) {
      face.push(svgEl("circle", { class: "robot-eye", cx: cx + dx, cy: 58, r: 1.3 }));
    }
  }
  if (pose === "tool") face.push(svgEl("path", { ...stroke, d: `M${cx - 6} 56 q6 5 12 0` }));
  svg.append(
    svgEl("rect", { class: "robot-stick", x: cx - 1.5, y: 24, width: 3, height: 11, rx: 1.5 }),
    svgEl("circle", { class: "robot-antenna", cx, cy: 22, r: 5 }),
    svgEl("rect", { class: "robot-ear", x: cx - 34, y: 44, width: 9, height: 20, rx: 4.5 }),
    svgEl("rect", { class: "robot-ear", x: cx + 25, y: 44, width: 9, height: 20, rx: 4.5 }),
    svgEl("rect", { class: "robot-body", x: cx - 26, y: 34, width: 52, height: 40, rx: 14 }),
    svgEl("rect", { class: "robot-visor", x: cx - 19, y: 41, width: 38, height: 24, rx: 10 }),
    ...face
  );
  if (pose === "tool") {
    const icon = svgEl("g", { class: "robot-badge-icon" });
    icon.append(svgEl("use", { href: "/static/icons.svg#i-wrench", x: cx + 20, y: 66, width: 12, height: 12 }));
    svg.append(svgEl("circle", { class: "robot-badge", cx: cx + 26, cy: 72, r: 9 }), icon);
  }
  button.append(svg, el("span", "robot-label", sub ? t("main.schema.subagent") : t("main.schema.model")));
  // The frame is narrow: a long file name is cut by the style, the tooltip keeps it whole.
  if (name && (!sub || own)) button.appendChild(el("span", "robot-model", name));
  if (modelNode && !modelNode.available) button.classList.add("is-unavailable");
  return button;
}

// Every piece of the schema is a button: Tab reaches it, Enter selects it (FR-4); a block of
// the shared diagram (`halo`), lit by `is-active`, but the robots.
function schemaButton(className, componentId, text, halo = true) {
  const button = halo ? diagramBlock(className, text) : el("button", className, text);
  button.type = "button";
  button.dataset.component = componentId;
  button.dataset.focusKey = componentId;
  setLinks(button, linkKeysOfComponent(componentId)); // story 34 (the model's are patched)
  button.classList.toggle("is-selected", store.selection === componentId);
  button.setAttribute("aria-pressed", String(store.selection === componentId));
  button.addEventListener("click", () => select(componentId, readLinks(button)));
  return button;
}

// What is in action in the last shown turn while it runs (story 8e, Design Notes): read from
// its steps and the nodes, formatting only (AD-1). `mode`: `on` (halo, path to `target`),
// `pending` (H5 waits: path stopped before the boundary), `blocked` (path stopped at the strip).
function schemaActivity(nodes) {
  const turn = shownTurns().at(-1);
  if (!turn || turn.status !== null) return null;
  const steps = allSteps(turn); // a sub-agent's tools and hooks light up too (story 19)
  let i = steps.length - 1;
  while (i >= 0 && !["tool", "hook", "rag", "rerank", "compression", "resource"].includes(steps[i].type)) i--;
  if (i < 0) return null;
  const step = steps[i];
  const drawn = (id) => nodes.some((n) => n.id === id); // only enabled hooks can act
  if (step.type === "rag") {
    // Story 15: the retriever reads the index while it searches.
    const id = step.component || "rag.retriever";
    if (step.ended || !drawn(id)) return null;
    return { component: id, mode: "on", target: drawn("file.rag_index") ? "file.rag_index" : null };
  }
  if (step.type === "rerank") {
    // Story 16: the reranker scores in the harness itself: no path.
    const id = step.component || "rag.reranker";
    return step.ended || !drawn(id) ? null : { component: id, mode: "on", target: null };
  }
  if (step.type === "compression") {
    // Story 20: the compressor works inside the harness, no path.
    const id = step.component || "compression.compressor";
    if (step.ended || !drawn(id)) return null;
    return { component: id, mode: "on", target: null };
  }
  if (step.type === "resource") {
    // S35: the server the joined resource is read from, contacted like a tool's.
    return step.ended || !drawn(step.component) ? null : { component: step.component, mode: "on", target: step.component };
  }
  if (step.type === "tool") {
    // A harness tool (documentation, skills, delegation) runs in the harness itself: no path.
    const id = step.component;
    if (step.ended || !id || id === "core.harness" || !drawn(id) || step.started.source === "harness") return null;
    return { component: id, mode: "on", target: id };
  }
  const p = step.payload;
  const hook = step.component || `hooks.${p.hook}`;
  if (!drawn(hook)) return null;
  if (p.decision === "ask_human" && !step.resolved) return { component: hook, mode: "pending" };
  if (p.decision === "block") return { component: hook, mode: "blocked" };
  if (i !== steps.length - 1) return null; // another step followed: the hook is done
  const edge = (store.architecture.edges || []).find((e) => e.from === hook && e.to.startsWith("file."));
  return edge ? { component: hook, mode: "on", target: edge.to } : { component: hook, mode: null };
}

let renderedSchemaKey = null;
let renderedRobotKey = null;
let renderedActivityKey = null;
let schemaActive = null; // the last `schemaActivity()`, read by `drawSchemaWires`

let outboundShown = null; // story 23: `outboundComponents()` at the last `renderSchema`
// Story 34: the last turn shown, its number and the components it sent data to (the network
// nodes' « contacté » / « non contacté »), at the last `renderSchema`; `null` without a turn.
let schemaTurn = null;

// Story 34: a step whose outcome is known and is no success: its requests did not get through.
const stepFailed = (step) => Boolean(step.ended && step.ended.status !== "ok");

// Story 34: the requests a turn sent out (sub-agent included), each with the step that sent
// it, in the order they left (AD-1: the `outbound_request` events of its tool steps).
function turnRequests(turn) {
  return allSteps(turn)
    .filter((step) => step.type === "tool" || step.type === "resource")
    .flatMap((step) => (step.outbound || []).map((request) => ({ request, step })));
}

// Story 34: the model plate's keys: the model, then every call of its context in the turns
// shown (the sub-agent's plate: its calls).
function modelLinkKeys(sub) {
  const calls = shownTurns().flatMap((turn) =>
    (sub ? [...turn.subs.values()] : [turn]).flatMap((context) =>
      context.steps.filter((step) => step.type === "call" && step.id).map((step) => `call:${step.id}`)
    )
  );
  return [sub ? "core.model_sub" : "core.model", ...calls];
}

// Patched at each render, the schema not rebuilt: the calls come during a turn.
function patchModelLinks(root) {
  const main = modelLinkKeys(false);
  const own = modelLinkKeys(true);
  const plates = root.querySelectorAll(
    '.robot[data-component="core.model"], .arch-cloud-model, .arch-server-model'
  );
  // L4: a box that holds the sub-agent's robot alone is its model's, not the main one's.
  const ofSub = (plate) => plate.matches("div") && !plate.querySelector('[data-component="core.model"]');
  for (const plate of plates) setLinks(plate, ofSub(plate) ? own : main);
  const sub = root.querySelector('.robot[data-component="core.model_sub"]');
  if (sub) setLinks(sub, own);
}

function renderSchema() {
  // Layout only: nodes, edges and availability come from `architecture_changed` (AD-12), the
  // hooks of the strip from `bricks_changed`. `render()` runs on every `model_delta`: the DOM is
  // rebuilt only when its key changes; the robot and the halo are patched on their own.
  const root = document.getElementById("schema");
  const nodes = store.architecture.nodes || [];
  const wanted = (store.bricks?.bricks || []).filter((b) => b.wanted);
  const hooks = wanted.find((b) => b.id === "hooks")?.options || null;
  // The hooks that blocked in the last shown turn: they stay on a red rule until the next one.
  const last = shownTurns().at(-1);
  const blocked = (last ? allSteps(last) : [])
    .filter((s) => s.type === "hook" && s.payload.decision === "block")
    .map((s) => `hooks.${s.payload.hook}`);
  const model = nodes.find((n) => n.id === "core.model");
  const subModel = nodes.find((n) => n.id === "core.model_sub"); // story 19
  const pose = robotPose();
  const subPose = subModel ? robotPose(true) : null;
  const robots = () => [robot(pose, model), ...(subModel ? [robot(subPose, subModel, true, model)] : [])];
  outboundShown = outboundComponents(); // story 23: the network nodes a click leads from
  // « contacté »: a request of a step that succeeded; « en échec »: only failed attempts.
  const requests = last ? turnRequests(last) : [];
  const reachedIds = new Set(requests.filter((r) => r.step.ended?.status === "ok").map((r) => r.request.component));
  schemaTurn = last
    ? {
        number: turnNumber(last),
        contacted: reachedIds,
        failed: new Set(requests.filter((r) => stepFailed(r.step) && !reachedIds.has(r.request.component)).map((r) => r.request.component)),
      }
    : null;
  const turnKey = schemaTurn ? [schemaTurn.number, [...schemaTurn.contacted].sort(), [...schemaTurn.failed].sort()] : null;
  const key = JSON.stringify([store.architecture, wanted.length, hooks, blocked, store.selection, [...outboundShown].sort(), turnKey]);
  const robotKey = JSON.stringify([pose, subPose, model?.model, subModel?.model]);
  if (key !== renderedSchemaKey) {
    renderedSchemaKey = key;
    renderedActivityKey = null;
    renderedRobotKey = robotKey;
    buildSchema(root, nodes, wanted.length > 0, hooks, blocked, robots());
    schemaWires.schedule();
  }
  if (robotKey !== renderedRobotKey) {
    // A pose change swaps the robots only: the rest keeps its focus and its layout.
    renderedRobotKey = robotKey;
    for (const next of robots()) {
      const old = root.querySelector(`.robot[data-component="${next.dataset.component}"]`);
      const focused = old === document.activeElement;
      old?.replaceWith(next);
      if (focused) quietFocus(next);
    }
  }
  const activity = schemaActivity(nodes);
  const activityKey = JSON.stringify(activity);
  if (activityKey !== renderedActivityKey) {
    renderedActivityKey = activityKey;
    schemaActive = activity;
    const id = activity ? cssEscape(activity.component) : null;
    light(root, id && root.querySelector(`.arch-node[data-component="${id}"], .arch-hook[data-component="${id}"], .arch-chip[data-component="${id}"]`));
    schemaWires.schedule();
  }
  patchModelLinks(root);
}

// ---------- story 34: what left the workstation during the last turn shown ----------


// The sentence under the schema (AD-1: counted from the turn's events only). The model's
// calls when it runs out of the workstation (the E2E fake cloud, on the loopback, is not
// traced: its calls are counted from `model_call_started`), then the requests of its tool
// steps, by destination in the order of first contact, with what the node says it sends.
function outboundSummary(turn) {
  if (!turn) return t("main.outbound_summary.no_turn");
  const at = t(turn.status === null ? "main.outbound_summary.at_turn_running" : "main.outbound_summary.at_turn", { n: String(turnNumber(turn)) });
  const model = turn.model;
  const cloud = model?.hosting === "network";
  const provider = model?.provider ?? (cloud ? t("main.outbound_summary.the_provider") : null);
  // L4: by provider, the sub-agent's calls by its own model.
  const toModels = new Map();
  for (const context of [turn, ...turn.subs.values()]) {
    if (context.model?.hosting !== "network") continue;
    const count = context.steps.filter((s) => s.type === "call" && s.startedAt).length;
    const to = context.model.provider ?? t("main.outbound_summary.the_provider");
    if (count) toModels.set(to, (toModels.get(to) ?? 0) + count);
  }
  const calls = [...toModels.values()].reduce((sum, count) => sum + count, 0);
  const nodes = new Map((store.architecture.nodes || []).map((n) => [n.id, n]));
  // Destination -> { label, sends, count (requests that left), failed (failed steps) }: a
  // failed step's requests did not reach it (network cut, refused), a single failed attempt
  // whatever its redirect hops.
  const groups = new Map();
  const failedSteps = new Set();
  for (const { request, step } of turnRequests(turn)) {
    const node = request.component ? nodes.get(request.component) : null;
    const key = node ? node.id : hostOf(request.url); // story 23 absent: the URL's host
    const group = groups.get(key) ?? { label: node?.label_text ?? key, sends: step.type === "resource" ? t("main.orch.resource.sends") : node?.sends_text, count: 0, failed: 0 };
    if (!stepFailed(step)) group.count += 1;
    else if (!failedSteps.has(`${key} ${step.stepId}`)) {
      failedSteps.add(`${key} ${step.stepId}`);
      group.failed += 1;
    }
    groups.set(key, group);
  }
  const what = (g) => (g.sends ? ` (${g.sends})` : "");
  const left = [...groups.values()].filter((g) => g.count);
  const failed = [...groups.values()]
    .filter((g) => g.failed)
    .map((g) => t("main.outbound_summary.failed", { count: g.failed, target: `${g.label}${what(g)}` }));
  const times = calls + left.reduce((sum, g) => sum + g.count, 0);
  if (!times) {
    const where =
      model?.kind === "server"
        ? t("main.outbound_summary.served", { provider: provider ? ` (${provider})` : "" })
        : cloud
          ? t("main.outbound_summary.no_call", { provider })
          : t("main.outbound_summary.local");
    if (failed.length) return t("main.outbound_summary.nothing_failed", { at, where, failed: joinList(failed) });
    return t("main.outbound_summary.nothing", { at, where });
  }
  const parts = [];
  for (const [to, count] of toModels) parts.push(t("main.outbound_summary.to_model", { provider: to, calls: plural(count, "call") }));
  for (const g of left) parts.push(t("main.outbound_summary.to_node", { label: g.label, sends: g.sends ? `${g.sends}, ` : "", requests: plural(g.count, "request") }));
  return t("main.outbound_summary.left", { at, count: times, parts: joinList([...parts, ...failed]) });
}

function renderOutboundSummary() {
  setText(document.getElementById("schema-outbound"), outboundSummary(shownTurns().at(-1)));
}

function buildSchema(root, nodes, anyBrick, hooks, blocked, robotNodes) {
  // The rebuild would drop keyboard focus: note it, restore it on the new element.
  const focusKey = root.contains(document.activeElement) ? document.activeElement.dataset.focusKey : null;
  root.innerHTML = "";
  const byId = Object.fromEntries(nodes.map((n) => [n.id, n]));

  // The harness frame: the robot and the chips of the bricks with no outside component, stacked.
  const frame = el("div", "arch-harness");
  frame.dataset.component = "core.harness";
  setLinks(frame, ["core.harness"]); // story 34
  frame.classList.toggle("is-selected", store.selection === "core.harness");
  frame.title = byId["core.harness"]?.label_text || t("main.schema.harness");
  frame.addEventListener("click", (event) => {
    if (!event.target.closest("button:not(.arch-harness-tag)")) select("core.harness");
  });
  const tag = el("button", "arch-harness-tag", t("main.schema.harness")); // its click reaches the frame
  tag.type = "button";
  tag.dataset.focusKey = "core.harness";
  const core = el("div", "arch-core");
  const chips = el("div", "arch-chips");
  for (const node of nodes.filter((n) => n.kind === "brick")) {
    const icon = COMPONENT_ICONS[node.id] || BRICK_ICONS[node.id.split(".")[0]] || "puzzle";
    const chip = schemaButton("arch-chip", node.id);
    chip.append(picto(icon), node.label_text);
    chip.dataset.discipline = nodeDiscipline(node); // story 33
    chip.classList.toggle("is-unavailable", !node.available);
    chip.title = [node.available ? node.label_text : labelValue(node.label_text, node.reason_text), node.detail_text]
      .filter(Boolean)
      .join("\n");
    chips.appendChild(chip);
  }
  if (!anyBrick) chips.appendChild(el("p", "arch-harness-empty", t("main.schema.no_brick")));
  // AD-12: a cloud model is drawn in the network zone, with its provider; a served model
  // (story 18) out of the harness frame, on the workstation, as the process it is.
  // Story 19: the sub-agent's robot beside the model's, the same model in a second context. L4:
  // a model that runs elsewhere, or at another provider, has its robot where it runs.
  const homes = []; // { model, robots }, the main agent's first
  for (const button of robotNodes) {
    const model = byId[button.dataset.component];
    const same = (other) => ["hosting", "process", "provider", "server_url"].every((key) => other.model?.[key] === model?.[key]);
    const home = homes.find(same);
    if (home) home.robots.push(button);
    else homes.push({ model, robots: [button] });
  }
  const robotRow = ({ robots }) => {
    const row = el("div", "arch-robots");
    row.append(...robots);
    return row;
  };
  const clouds = homes.filter(({ model }) => model?.hosting === "network");
  const servers = homes.filter(({ model }) => model?.process === "external");
  core.append(...homes.filter((home) => !clouds.includes(home) && !servers.includes(home)).map(robotRow), chips);
  frame.append(tag, core);
  if (hooks) frame.appendChild(hookStrip(hooks, byId, blocked));

  const local = el("div", "arch-zone arch-zone-local");
  const localRow = el("div", "arch-zone-row");
  // L4: the boxes of two models are one above the other: side by side, they would squeeze the
  // columns of the tools at 1280 px.
  const homeCol = el("div", "arch-home-col");
  homeCol.append(frame);
  localRow.append(homeCol);
  for (const home of servers) {
    const { model } = home;
    const address = (model.server_url || "").replace(/^https?:\/\//, "");
    const box = el("div", "arch-server-model");
    box.title = t("main.schema.served_title", { provider: model.provider, address });
    box.append(robotRow(home), pictoEl("span", "arch-node-name", "monitor", `${model.provider} · ${address}`));
    if (home.robots[0].dataset.component === "core.model") localRow.appendChild(box);
    else homeCol.append(box);
  }
  localRow.append(...schemaColumns("local", nodes));
  local.append(pictoEl("span", "arch-zone-label", "monitor", t("main.schema.workstation")), localRow);

  const boundary = el("div", "arch-boundary");
  boundary.appendChild(el("span", "arch-boundary-label", t("main.schema.boundary")));

  const network = el("div", "arch-zone arch-zone-network");
  const networkRow = el("div", "arch-zone-row");
  const networkCols = schemaColumns("network", nodes);
  const cloudBoxes = clouds.map((home) => {
    const box = el("div", "arch-cloud-model");
    box.title = t("main.schema.cloud_title", { provider: home.model.provider });
    box.append(robotRow(home), pictoEl("span", "arch-node-name", "globe", home.model.provider));
    return box;
  });
  if (cloudBoxes.length) {
    const col = el("div", "arch-home-col");
    col.append(...cloudBoxes);
    networkCols.unshift(col);
  }
  if (networkCols.length) networkRow.append(...networkCols);
  else networkRow.appendChild(el("p", "arch-zone-empty", t("main.schema.no_network")));
  network.append(pictoEl("span", "arch-zone-label", "globe", `${t("main.hosting.network")} · ${t("main.schema.off_workstation")}`), networkRow);

  // The trunk, the rails and the path, drawn over the pieces once they are laid out.
  schemaWires.clear();
  root.append(local, boundary, network, schemaWires.svg);
  if (focusKey) quietFocus(root.querySelector(`[data-focus-key="${cssEscape(focusKey)}"]`));
}

// The « Points d'accroche » strip: every hook of the brick, one per line, name and point; a hook
// switched off (unchecked, or H5 after « Autoriser et ne plus demander ») stays, dashed grey.
function hookStrip(options, byId, blocked) {
  const strip = el("div", "arch-hook-strip");
  strip.appendChild(pictoEl("span", "arch-hook-strip-tag", "hook", t("main.schema.hook_strip")));
  const order = HOOK_POINT_ORDER;
  const rank = (id) => (order.includes(id) ? order.indexOf(id) : order.length);
  for (const option of [...options].sort((a, b) => rank(a.id) - rank(b.id))) {
    const id = `hooks.${option.id}`;
    const off = !byId[id]; // enabled hooks only are in `architecture_changed`
    const isBlocked = !off && blocked.includes(id);
    const point = HOOK_POINTS[option.id] || "";
    const hook = schemaButton("arch-hook", id);
    hook.dataset.discipline = brickCategory("hooks") ?? "harness"; // story 33
    hook.classList.toggle("is-off", off);
    hook.classList.toggle("is-blocked", isBlocked);
    hook.append(
      (() => {
        const name = el("span", "arch-hook-name");
        name.append(picto(HOOK_ICONS[option.id] || "hook"), option.label_text);
        if (isBlocked) name.append(" · ", picto("cross"), t("main.schema.hook_blocked"));
        else if (off) name.append(` · ${t("main.schema.hook_off")}`);
        return name;
      })(),
      el("span", "arch-hook-point", point)
    );
    hook.title = [
      t("main.schema.hook_title", { hook: option.label_text, point }),
      byId[id]?.detail_text,
      off ? t("main.schema.hook_off_title") : null,
    ]
      .filter(Boolean)
      .join("\n");
    strip.appendChild(hook);
  }
  return strip;
}

// The columns of a zone; a bin with no node is not drawn, nor a column with no bin.
function schemaColumns(zone, nodes) {
  const cols = [];
  for (const group of ARCH_GROUPS.filter((g) => g.zone === zone)) {
    const members = nodes.filter((n) => n.kind === group.kind && (!group.hosting || n.hosting === group.hosting));
    if (members.length) (cols[group.col] ||= []).push(schemaGroup(group, members));
  }
  return cols.filter(Boolean).map((bins) => {
    const col = el("div", "arch-col");
    col.append(...bins);
    return col;
  });
}

function schemaGroup(group, members) {
  const bin = el("div", `arch-group arch-group-${group.shape}`);
  bin.setAttribute("role", "group");
  const title = GROUP_TITLES[group.title];
  bin.setAttribute("aria-label", labelValue(title, String(members.length)));
  const list = el("div", "arch-group-nodes");
  for (const node of members) list.append(...schemaNode(node, group.shape));
  bin.append(pictoEl("span", "arch-group-title", group.icon, `${title} · ${members.length}`), list);
  return bin;
}

// Story 33: a node's discipline: `network` when it leaves the workstation, `neutral` for a file
// of the harness (`file.*`), else the category of its brick (`{brick}.*`).
function nodeDiscipline(node) {
  if (node.hosting === "network") return "network";
  const prefix = node.id.split(".")[0];
  return prefix === "file" ? "neutral" : brickCategory(prefix) ?? "neutral";
}

// A node: its category reads by its shape and icon, its hosting by its zone and its globe, its
// colour is its discipline's (story 33; DESIGN.md > arch-group). Returns the node, then the
// list of its tools for a selected MCP server.
function schemaNode(node, shape) {
  const network = node.hosting === "network";
  const unavailable = !node.available;
  const notContacted = node.contact === "not_contacted";
  const loaded = shape === "skill" && Boolean(node.loaded);
  const tools = node.tools || [];
  const button = schemaButton(`arch-node arch-node-${shape} ${network ? "is-network" : "is-local"}`, node.id);
  button.dataset.discipline = nodeDiscipline(node); // story 33
  button.classList.toggle("is-unavailable", unavailable);
  button.classList.toggle("is-loaded", loaded);
  let icon = { tool: TOOL_ICONS[node.id.slice(6)] || "wrench", mcp: "plug", file: "doc" }[shape] || null;
  if (unavailable) icon = "cross"; // the crossed-out icon of DESIGN.md > arch-node-unavailable
  // Story 34: a network tool or server says whether the last turn shown reached it, as the
  // outbound summary under the schema does; without a turn shown, the session's state.
  const perTurn = network && (shape === "tool" || shape === "mcp") && schemaTurn !== null;
  const reached = perTurn && schemaTurn.contacted.has(node.id);
  const attempted = perTurn && schemaTurn.failed.has(node.id);
  const turnState = reached ? t("main.schema.contacted") : attempted ? t("main.schema.failed") : t("main.schema.not_contacted");
  let pill = null;
  if (unavailable) pill = t("main.schema.unavailable");
  else if (perTurn) pill = turnState;
  else if (shape === "mcp") pill = notContacted ? t("main.schema.not_contacted") : plural(tools.length, "tool");
  else if (notContacted) pill = t("main.schema.not_contacted");
  else if (loaded) pill = true; // a skill's bin is narrow: « Chargé » is in its accessible name and tooltip
  if (icon) {
    const mark = el("span", "arch-node-icon");
    mark.appendChild(picto(icon));
    button.appendChild(mark);
  }
  // A network node carries its globe on the node itself, not only on its zone (FR-13).
  button.appendChild(network ? pictoEl("span", "arch-node-name", "globe", node.label_text) : el("span", "arch-node-name", node.label_text));
  if (pill === true) {
    const done = el("span", "arch-node-pill");
    done.appendChild(picto("check"));
    button.appendChild(done);
  } else if (pill) button.appendChild(el("span", "arch-node-pill", pill));

  const tooltip = [`${node.label_text} · ${SHAPE_LABELS[shape]} · ${network ? t("main.hosting.network") : t("main.schema.on_workstation")}`];
  if (unavailable) tooltip.push(t("main.schema.unavailable_reason", { reason: node.reason_text }));
  else if (notContacted) tooltip.push(t("main.schema.not_contacted_title"));
  if (perTurn) {
    const state = attempted && !reached ? t("main.schema.attempt_failed") : turnState;
    tooltip.push(t("main.schema.at_turn", { n: String(schemaTurn.number), state }));
  }
  if (shape === "skill") tooltip.push(loaded ? t("main.schema.loaded") : t("main.schema.not_loaded"));
  if (tools.length) tooltip.push(t("main.schema.tools", { tools: tools.join(", ") }));
  if (node.detail_text) tooltip.push(node.detail_text);
  // Story 23: a network tool or server leads to its outbound data, while a step shown has some
  // (a clearing or a reset leaves the node contacted, with nothing left to show).
  const leadsOut =
    network && (shape === "tool" || shape === "mcp") && Boolean(outboundShown?.has(node.id));
  if (leadsOut) tooltip.push(t("main.schema.leads_out"));
  button.title = tooltip.join("\n");
  button.setAttribute("aria-label", tooltip.join(". "));
  if (node.id === "file.audit") button.addEventListener("click", openAudit); // the whole log
  if (node.id === "file.memory") button.addEventListener("click", openMemoryFile); // story 14
  if (leadsOut) {
    // After `select`, which toggles: the node stays selected and always leads to its data.
    button.addEventListener("click", () => {
      if (store.selection !== node.id) select(node.id);
      revealOutbound(node.id);
    });
  }

  if (shape !== "mcp" || !tools.length) return [button];
  // A selected MCP server unfolds its tools under it, in its bin (FR-3).
  button.setAttribute("aria-expanded", String(store.selection === node.id));
  if (store.selection !== node.id) return [button];
  const list = el("ul", "arch-node-tools");
  for (const name of tools) {
    const at = name.indexOf("__"); // `server__tool`
    list.appendChild(el("li", "", at > 0 ? name.slice(at + 2) : name));
  }
  return [button, list];
}

// ---------- schema wires: trunk, rails, path and markers (DESIGN.md > arch-trunk) ----------

// Lot 2 (2026-10-04): the shared diagram's layer (diagram.js) draws them, on the schema's
// rebuilds, its resizes (pane resized, focused, hidden then shown), the fonts and projection.
const schemaWires = wireLayer(document.getElementById("schema"), drawSchemaWires);

// Drawn from the laid-out pieces, after each rebuild and each resize (ResizeObserver): the trunk
// leaves the strip (or the frame), runs under the bins, and crosses the boundary dashed; a rail
// runs 8 px left of each column, with a stub to each bin.
function drawSchemaWires({ height, box }) {
  const arch = document.getElementById("schema");
  const frame = arch.querySelector(".arch-harness");
  if (!frame) return null;
  const F = box(frame);
  const strip = arch.querySelector(".arch-hook-strip");
  const sx = strip ? box(strip).cx : F.r - 40;
  const sy = strip ? box(strip).b : F.b;
  const by = height - 12;
  const fx = box(arch.querySelector(".arch-boundary")).cx;
  const parts = [];
  const rails = new Map();
  let maxRail = sx;
  for (const col of arch.querySelectorAll(".arch-col")) {
    const railX = box(col).l - 8;
    const cls = `diagram-wire${col.closest(".arch-zone-network") ? " is-dashed" : ""}`;
    const stubs = [...col.querySelectorAll(".arch-group")].map((g) => ({ x: box(g).l, y: box(g).t + 12 }));
    if (!stubs.length) continue;
    parts.push(wire(`M${railX},${by} V${Math.min(...stubs.map((s) => s.y))}`, cls));
    for (const s of stubs) parts.push(wire(`M${railX},${s.y} H${s.x}`, cls));
    rails.set(col, railX);
    maxRail = Math.max(maxRail, railX);
  }
  if (maxRail > sx) {
    parts.push(wire(`M${sx},${sy} V${by} H${Math.min(maxRail, fx)}`, "diagram-wire"));
    if (maxRail > fx) parts.push(wire(`M${fx},${by} H${maxRail}`, "diagram-wire is-dashed"));
  }

  const a = schemaActive;
  if (a?.mode === "blocked") {
    // Stopped at the strip: the tool is never reached.
    const y = F.b + 14;
    parts.push(wire(`M${sx},${sy} V${y - 12}`, "diagram-path-block"), marker(sx, y, "cross", "is-block"));
  } else if (a?.mode === "pending") {
    // H5 waits for the user: stopped before the boundary, nothing has left the workstation.
    const stopX = fx - 18;
    const d = `M${sx},${sy} V${by} H${stopX}`;
    parts.push(wire(d, "diagram-path"), wire(d, "diagram-path-core"), marker(stopX, by, "hand", "is-stop"));
  } else if (a?.target) {
    const node = arch.querySelector(`.arch-node[data-component="${cssEscape(a.target)}"]`);
    const col = node?.closest(".arch-col");
    if (col && rails.has(col)) {
      const g = box(node.closest(".arch-group"));
      const n = box(node);
      const railX = rails.get(col);
      // Along the bin's left edge, then into the node when it stands on that edge.
      const end = n.l - g.l < 20 ? `V${n.cy} H${n.l}` : `V${n.cy}`;
      const tail = `H${railX} V${g.t + 12} H${g.l + 3} ${end}`;
      parts.push(wire(`M${sx},${sy} V${by} ${tail}`, "diagram-path"));
      if (node.classList.contains("is-network")) {
        // Solid on the workstation, dashed and moving once it crosses the boundary.
        parts.push(
          wire(`M${sx},${sy} V${by} H${fx}`, "diagram-path-core"),
          wire(`M${fx},${by} ${tail}`, "diagram-path-core is-flow")
        );
      } else {
        parts.push(wire(`M${sx},${sy} V${by} ${tail}`, "diagram-path-core"));
      }
    }
  }
  return parts;
}

// ---------- audit log: the whole file, read only (story 8) ----------

async function openAudit() {
  const dialog = document.getElementById("audit-dialog");
  const text = document.getElementById("audit-text");
  document.getElementById("audit-path").textContent = "";
  text.textContent = t("main.audit.reading");
  if (!dialog.open) dialog.showModal();
  try {
    const response = await fetch("/api/audit");
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      text.textContent = t("main.audit.failed", { cause: String(body.detail || response.status) });
      return;
    }
    document.getElementById("audit-path").textContent = t("main.memory.file", { path: body.path });
    text.textContent = body.text || t("main.audit.empty");
  } catch {
    text.textContent = t("main.audit.no_answer");
  }
}

// ---------- boot ----------

function closePaneMenu(returnFocus = false) {
  const list = document.getElementById("pane-menu-list");
  if (list.hidden) return;
  list.hidden = true;
  const toggle = document.getElementById("pane-menu-toggle");
  toggle.setAttribute("aria-expanded", "false");
  if (returnFocus) toggle.focus(); // D3: Escape gives the focus back to « Volets ▾ »
}

async function boot() {
  // Languages (2/5): the interface's texts first (`i18n.js` has set `<html lang>` and the
  // `data-i18n*` of the page); every render reads them.
  await textsReady;
  // Remembered pane layout first, so the page does not open on the defaults then jump.
  panes.load();
  // Story 34: the projection mode (NFR-9), site-nav.js's since C3; the schema's pieces move
  // with it, and the stage (C3) shows or leaves with it.
  onProjectionChange(() => {
    stage.render();
    schemaWires.schedule();
    syncTrainerNotes(); // H4: the notes leave the bubble with the projection
    // R7: nor do they stay in an unfolded Journal row (every unfolded row, not only the last,
    // even while the Journal is closed: its rows live on, detached, and reopen up to date).
    eventLog.rows.forEach((row, i) => {
      if (row.json) logRow(i);
    });
  });
  bindLinkedView();
  loadShowReasoning();
  loadCtxMode(); // story 32: Contexte LLM's view, remembered by the browser
  document.getElementById("show-reasoning").addEventListener("change", toggleShowReasoning);
  panes.start(); // the gutter handles, the sizes, « — » and ⛶, then the first layout
  renderMenu();

  document.getElementById("pane-menu-toggle").addEventListener("click", () => {
    const list = document.getElementById("pane-menu-list");
    const expanded = !list.hidden;
    list.hidden = expanded;
    document.getElementById("pane-menu-toggle").setAttribute("aria-expanded", String(!expanded));
    if (!expanded) {
      setDisplayMenu(false);
      announceFloating("pane-menu"); // D3: one floating panel at a time
    }
  });
  closeWhenOtherOpens("pane-menu", () => closePaneMenu());

  document.addEventListener("click", (event) => {
    if (!event.target.closest(".pane-menu")) closePaneMenu();
  });
  // Story 16.9 (CAP-7): the « Fenêtre » picker, shared with the RAG workshop.
  createWindowPicker({
    mount: document.getElementById("window-picker"),
    getSessionState: () => store.sessionState,
    onStatus: (text) => {
      store.topStatus = text;
      render();
    },
  });

  document.getElementById("composer").addEventListener("submit", sendMessage);
  // S35: the field that grows, and « + MCP » beside it.
  initField(() => {
    const program = store.scenarios?.program;
    if (!program) return [];
    return [...program.modules.flatMap((m) => m.scenarios), ...program.transverse, ...(program.annex ?? [])].flatMap((s) => s.prompts);
  });
  initMcpAttach({ store, post: postIntention, redraw: render });
  initBrickEditors({ store, post: postIntention, redraw: scheduleRender, offerUndo, isOff: brickIsOff }); // T3
  document.getElementById("composer-stop").addEventListener("click", stopTurn);
  document.getElementById("clear-conversation").addEventListener("click", clearConversation);
  initCompactMenu(); // V1.4 story 4
  initMoreMenu(); // lot C (C1)
  initGuide(); // lot H (H1)
  // S17: the drawer opened, moved or closed: its row says so, and the tour's step points at
  // what the drawer now holds (scrolled to, with its glow), or at the name that opens it.
  let shownBrick = null;
  onDetailChange((brickId) => {
    markOpenRow(brickId);
    editorShown(brickId); // T3
    const moved = brickId !== shownBrick; // a mere redraw keeps the reader's scroll, no glow
    shownBrick = brickId;
    if (moved && brickId) guideSignal(`drawer_opened:${brickId}`); // V7
    applyGuideTarget(store.guide?.enabled ? guideState() : null, false);
    if (!moved || !guideTargetNode?.closest("#detail-drawer")) return;
    guideTargetNode.classList.add("guide-glow");
    guideTargetNode.scrollIntoView({ block: "nearest" });
  });
  // Lot H (H3): the quizzes and predictions, read once; the picker is built again with them.
  loadQuiz().then((body) => {
    if (!body) return;
    renderedProgram = null;
    scheduleRender();
  });
  initTrainerMode(); // lot H (H4)
  document.getElementById("clear-cache").addEventListener("click", clearCache);
  document.getElementById("replay-last").addEventListener("click", replayLast);
  document.getElementById("scenario-picker").addEventListener("change", launchScenario);
  document.getElementById("scenario-prev").addEventListener("click", () => stepScenario(-1));
  document.getElementById("scenario-next").addEventListener("click", () => stepScenario(1));
  setupScenarioInfo();
  initModelMenu(); // T5
  bindCloudWarning();
  undoBanner(); // D2: the live region, empty, before any offer
  document.getElementById("reset-button").addEventListener("click", resetHarness);
  document.getElementById("compare-turns").addEventListener("click", () => openCompare());
  document.getElementById("follow-live").addEventListener("click", followLive);
  document.getElementById("event-log-head").addEventListener("click", toggleJournal);
  initToolbar(document.querySelector(".top-bar")); // D3 (I-16)
  setupHarnessMap({ bricks: () => store.bricks?.bricks ?? [], scenarios: () => store.scenarios, openBrick: openBrickFromMap, opened: () => guideSignal("map_opened") });
  document.getElementById("audit-close").addEventListener("click", () =>
    document.getElementById("audit-dialog").close()
  );
  // Local stopwatch anchored on the `*_started` ts, replaced by `duration_ms` (AD-1).
  setInterval(() => {
    if (activeTurn()) {
      renderChat();
      renderSteps();
      applyLinks(); // story 34: the rebuilt nodes get their light back
    }
    if (store.modelLoad) {
      renderChat();
      const loadText = modelLoadText();
      if (!store.connectionLost) setTopStatus(loadText, modelLoadTitle() ?? loadText);
    }
  }, 250);

  document.addEventListener("keydown", (event) => {
    // Story 2: an open « Affichage ▾ » menu is closed by site-nav.js first (`defaultPrevented`).
    if (event.key !== "Escape" || event.defaultPrevented) return;
    if (document.getElementById("audit-dialog").open) return; // the dialog closes itself
    if (document.getElementById("harness-map-dialog").open) return;
    if (document.getElementById("cloud-warning").open) return;
    if (document.querySelector("dialog[open]")) return; // D3: the shortcuts' memo closes itself
    if (!document.getElementById("pane-menu-list").hidden) {
      closePaneMenu(true);
    } else if (windowPanelOpen()) {
      closeWindowPanel(true); // story 26: the focus back on « Fenêtre ▾ »
    } else if (store.selection !== null && selectionShown()) {
      clearSelection(); // story 34: before leaving focus mode
    } else {
      // Story 34: a selection no element shows any more is dropped silently, then Escape
      // does its next job.
      const stale = store.selection !== null;
      if (stale) Object.assign(store, { selection: null, selectionKeys: null });
      if (store.focusedPane !== null) {
        store.focusedPane = null;
        backToTour();
      } else if (!stale) return;
      render();
    }
  });

  try {
    const response = await fetch("/api/state");
    const body = await response.json();
    store.serverInstance = body.instance_id ?? null;
    store.liveFrom = body.seq ?? 0;
    store.sessionState = body.session_state;
    // V1.5 story 4 (review): the view's buttons follow a turn already going at the load too.
    store.activeModel = body.active_model ?? null;
    store.architecture = body.architecture_changed || { nodes: [], edges: [] };
    store.bricks = body.bricks_changed;
    store.scenarios = body.scenario_changed;
    closeAsk(); // S35: a question asked before this state is not about it
    store.guide = body.guide_changed ?? null; // H1
    store.trainerMode = Boolean(body.trainer_mode); // H4
    store.memory = body.memory_changed ?? null;
    handleWindowState(body.context_window_state);
    if (body.language) {
      store.language = {
        language: body.language,
        languages: body.languages ?? [],
        language_locked: Boolean(body.language_locked),
      };
      // `<html lang>` is i18n.js's: the language of the texts shown (French when they fail).
    }
    const preview = body.context_preview;
    const rendered = body.context_rendered;
    const reconciled = body.context_reconciled;
    const latest = [preview, rendered, reconciled].filter(Boolean).sort((a, b) => b.seq - a.seq)[0];
    if (latest) store.gauge = { payload: latest.payload, preview: latest === preview, callId: latest.call_id ?? null };
  } catch {
    // AD-16: a failed boot fetch still lets the live stream take over.
  }
  render();
  const models = loadModelList();
  initTodos(scheduleRender); // P2: once the texts and the snapshot are there
  restoreProgress(); // H2: before any write of the progress kept by the browser
  launchFromQuery(); // E1
  models.then(openFromQuery); // U7: the menu opens once its list is read

  // Replay the whole journal: a reload rebuilds past and in-progress turns (AD-1). Once it
  // reaches the snapshot's tip, the page says so (`data-journal-replayed`, read by the E2E run).
  const replayed = () => (document.body.dataset.journalReplayed = "true");
  if (store.liveFrom === 0) replayed();
  streamEvents(
    0,
    (envelope) => {
      applyEnvelope(envelope);
      if (envelope.seq >= store.liveFrom) replayed();
    },
    (connected) => {
      // E003: « Connexion au serveur perdue… » in the top bar, gone with the first event.
      if (store.connectionLost === !connected) return;
      store.connectionLost = !connected;
      if (connected) delete document.body.dataset.connection;
      else document.body.dataset.connection = "lost";
      render();
    }
  );
}

boot();
