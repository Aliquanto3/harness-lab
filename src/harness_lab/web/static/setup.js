// U6: « Tout installer » on the Modèles page: the extras and the models missing, in one job.
//
// Everything shown comes from `GET /api/setup` (the server counts, says why, keeps the outcome);
// this file only draws it, in the pages' common window (dialog.js). The window opens by itself
// when the answer says `open` (first launch, no choice made yet) and only while nothing on the
// page has the focus; the « Tout installer » button opens it at any time. While it is closed, a
// job running or an outcome not read yet is said on a line beside the button (`#setup-status`),
// so the pages stay free during the installation. « Tout installer » and « Réessayer » send
// `install_all`, « Arrêter » the common `stop`, « Plus tard » and any closing `setup_later`.
// The progress follows `session_state` (`setup`: phase, index, count), relayed by the page as
// `models-stream`; the live regions say each step, not each percentage.
// U15: a component has no percentage and may take ten minutes: a moving bar and the time since it
// began (`elapsed_s`, then counted here), written each second, said aloud once a minute. Read again
// when the page comes back in view or after a sleep: the page's clock may have stood still.

import { openDialog } from "/static/dialog.js";
import { ready, t } from "/static/i18n.js";
import { setUnavailable } from "/static/reasons.js";

const T = "diagnostic.setup";
const CHECK_AGAIN_MS = 3000;
const LATE_MS = 5000; // between two ticks a second apart: the workstation slept, or the page was throttled
// A link that aims at a card or at a key field (« Ouvrir » of this very window): not covered.
const aimed = new URLSearchParams(location.search).has("cible") || location.hash.startsWith("#cle=");
const opener = document.getElementById("setup-open");
const status = document.getElementById("setup-status");

const view = { clock: null, since: null, ticked: 0, arriving: true, data: null, dialog: null, seq: 0, sending: false, error: null, session: null, timer: null, burst: null };

// The window's body, kept from one opening to the next: its live region must outlive the redraws.
const box = node("div", "setup");
const live = node("p", "visually-hidden");
live.setAttribute("role", "status");
const content = node("div");
box.append(live, content);

function node(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined && text !== null) n.textContent = text;
  return n;
}

function button(className, text, focusKey, onClick) {
  const b = node("button", className, text);
  b.type = "button";
  b.dataset.focusKey = focusKey;
  b.addEventListener("click", onClick);
  return b;
}

// ---------- the server ----------

async function refresh() {
  const mine = ++view.seq;
  try {
    const response = await fetch("/api/setup");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    if (mine !== view.seq) return;
    const ended = Boolean(view.data?.progress) && !data.progress;
    view.data = data;
    followClock();
    view.error = null;
    if (ended) document.dispatchEvent(new CustomEvent("setup-ended"));
    announce(ended);
    const first = view.arriving; // whichever read answers first: a later one drops the others
    view.arriving = false;
    if (data.open && first && !aimed && [null, document.body].includes(document.activeElement)) open();
    // The launch's search ends without a `session_state`: asked again while the screen waits.
    clearTimeout(view.timer);
    if (data.checking && view.dialog) view.timer = setTimeout(refresh, CHECK_AGAIN_MS);
  } catch {
    if (mine !== view.seq) return;
    stopClock(); // nothing says any more that the component goes on
    clearTimeout(view.timer);
    if (view.data?.progress) view.timer = setTimeout(refresh, CHECK_AGAIN_MS); // its end is not missed
    const text = t(`${T}.load_failed`);
    if (view.error === text) return; // said once
    view.error = text;
  }
  draw();
}

async function send(path) {
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    });
    if (response.ok) return null;
    const answer = await response.json().catch(() => null);
    return typeof answer?.detail === "string" ? answer.detail : t(`${T}.request_failed`);
  } catch {
    return t(`${T}.request_failed`);
  }
}

async function start() {
  if (view.sending) return; // a second click sends nothing
  view.sending = true;
  draw();
  const refused = await send("/api/intentions/install_all");
  view.sending = false;
  await refresh();
  if (refused) {
    view.error = refused;
    draw();
  }
}

async function stop() {
  const refused = await send("/api/intentions/stop");
  await refresh();
  if (refused) {
    view.error = refused;
    draw();
  }
}

function open() {
  if (view.dialog) return;
  draw();
  const dialog = openDialog({ title: t(`${T}.title`), body: box, opener });
  view.dialog = dialog;
  drawStatus();
  // « Plus tard », the cross and Escape: the same choice. A job running goes on.
  dialog.addEventListener("close", () => {
    view.dialog = null;
    view.error = null;
    if (view.data && !view.data.progress && view.data.report) view.data.report.dismissed = true;
    if (view.data) view.data.open = false;
    drawStatus();
    send("/api/intentions/setup_later");
  });
}

// ---------- the drawing ----------

// The seconds since the component began; null without one.
const elapsed = () => (view.since === null ? null : Math.max(0, Math.floor((performance.now() - view.since) / 1000)));

function stopClock() {
  clearInterval(view.clock);
  view.clock = view.since = null;
}

// Runs with the window closed too: `#setup-status` says the minutes on the page.
function followClock() {
  stopClock();
  const seconds = view.data.progress?.elapsed_s;
  if (typeof seconds !== "number") return;
  view.since = performance.now() - seconds * 1000;
  view.ticked = Date.now();
  view.clock = setInterval(tick, 1000);
}

function tick() {
  const late = Date.now() - view.ticked > LATE_MS;
  view.ticked = Date.now();
  if (late) refresh();
  const line = content.querySelector("[data-setup-elapsed]");
  if (line) drawElapsed(line);
  announce(false); // its sentence only changes once a minute
}

function drawElapsed(line) {
  const all = elapsed() ?? 0;
  const seconds = all % 60;
  const time =
    all < 60
      ? t(`${T}.elapsed_seconds`, { seconds })
      : t(`${T}.elapsed_minutes`, { minutes: Math.floor(all / 60), seconds: String(seconds).padStart(2, "0") });
  line.textContent = t(`${T}.elapsed`, { time });
}

// The place in the job, with the whole minutes from the first one on.
function placeText(at) {
  const minutes = Math.floor((elapsed() ?? 0) / 60);
  return minutes ? t(`${T}.still`, { position: at.position_text, count: minutes }) : at.position_text;
}

// One sentence by step, then by minute (and « Arrêt demandé »), for the screen reader; the seconds and the percentage
// stay on the screen. Behind the window the page is inert: the window has its own live region, the page `#setup-status`.
function announce(ended) {
  const at = view.data.progress;
  const text = at ? (at.stopping ? at.stop_text : placeText(at)) : ended ? t(`${T}.ended`) : "";
  if (text && live.textContent !== text) live.textContent = text;
  drawStatus();
}

function drawStatus() {
  const data = view.data;
  let text = "";
  if (data && !view.dialog) {
    if (data.progress) text = placeText(data.progress);
    else if (data.report && !data.report.dismissed) text = t(`${T}.report_waits`);
    else if (data.open) text = t(`${T}.missing_waits`);
  }
  if (status.textContent !== text) status.textContent = text;
}

function list(title, items) {
  const group = node("div", "setup-group");
  const ul = node("ul", "setup-list");
  for (const item of items) {
    const key = item.extra_text ? "item_after" : "item";
    ul.append(node("li", "", t(`${T}.${key}`, { name: item.name_text, size: item.size_text, after: item.extra_text })));
  }
  group.append(node("h3", "setup-group-title", title), ul);
  return group;
}

function missingParts(data) {
  const parts = [];
  if (data.chat_text) parts.push(node("p", "setup-chat", data.chat_text));
  const groups = node("div", "setup-groups");
  if (data.extras.length) groups.append(list(t(`${T}.extras`, { size: data.extras_total_text }), data.extras));
  if (data.models.length) groups.append(list(t(`${T}.models`, { size: data.models_total_text }), data.models));
  if (groups.childElementCount) parts.push(groups);
  return parts;
}

// Never folded: the window's focus trap does not count a `summary`.
function excludedPart(data) {
  const group = node("div", "setup-excluded");
  const ul = node("ul", "setup-list");
  for (const item of data.excluded) {
    const li = node("li", "", t(`${T}.excluded_item`, { name: item.name_text, reason: item.reason_text }));
    if (item.href) {
      const link = node("a", "", t(`${T}.excluded_open`));
      link.href = item.href;
      link.dataset.focusKey = `open:${item.href}`;
      link.setAttribute("aria-label", t(`${T}.excluded_open_named`, { name: item.name_text }));
      li.append(" ", link);
    }
    ul.append(li);
  }
  group.append(node("h3", "setup-group-title", t(`${T}.excluded`, { count: data.excluded.length })), ul);
  return group;
}

// The session's own sentence (the percentage of a model); a component has none to add.
function drawLine(line) {
  const text = view.session?.reason_text ?? "";
  line.textContent = text;
  line.hidden = !text || text === view.data?.progress?.position_text;
}

function progressParts(data) {
  const at = data.progress;
  const parts = [node("p", "setup-position", at.position_text)];
  if (elapsed() !== null) {
    const activity = node("div", "setup-activity");
    activity.setAttribute("aria-hidden", "true");
    const time = node("p", "setup-elapsed");
    time.setAttribute("role", "timer"); // never read out by itself
    time.dataset.setupElapsed = "";
    drawElapsed(time);
    parts.push(activity, time);
  }
  const line = node("p", "setup-line");
  line.dataset.setupLine = "";
  drawLine(line);
  const end = button("button-secondary setup-stop", at.stop_text, "stop", stop);
  end.disabled = at.stopping;
  const notes = [t(`${T}.during`), at.stop_note_text].filter(Boolean).join(" ");
  parts.push(line, node("p", "setup-note", notes), end);
  return parts;
}

function reportPart(report) {
  const part = node("div", "setup-report");
  part.append(node("h3", "setup-group-title", t(`${T}.report_title`)));
  const ul = node("ul", "setup-list");
  for (const line of report.lines) {
    const li = node("li", `setup-line-${line.kind}`, line.text);
    if (line.cause_text) li.append(node("pre", "setup-cause", line.cause_text));
    ul.append(li);
  }
  part.append(ul);
  return part;
}

function draw() {
  const data = view.data;
  const kept = content.contains(document.activeElement) ? document.activeElement.dataset.focusKey : null;
  const parts = [];
  if (data?.progress) {
    parts.push(...progressParts(data));
  } else if (data) {
    if (data.report) parts.push(reportPart(data.report));
    if (data.missing) {
      if (!data.report) parts.push(node("p", "", t(`${T}.intro`)));
      parts.push(...missingParts(data));
      parts.push(node("p", "setup-note", [t(`${T}.source`), t(`${T}.during`), data.free_text].filter(Boolean).join(" ")));
    } else if (!data.report) {
      parts.push(node("p", "", data.nothing_text));
      if (data.chat_text) parts.push(node("p", "setup-chat", data.chat_text));
    }
    if (data.restart_text) parts.push(node("p", "setup-chat", data.restart_text));
    if (data.excluded.length) parts.push(excludedPart(data));
    const row = node("div", "setup-actions");
    if (data.missing) {
      const go = button("button-primary setup-start", data.report ? t(`${T}.retry`) : data.start_text, "start", start);
      row.append(go);
      parts.push(row);
      queueMicrotask(() => setUnavailable(go, view.sending ? t("common.in_progress") : (data.refusal_text ?? "")));
    } else {
      parts.push(row);
    }
    row.append(button("button-secondary setup-later", t(`${T}.${data.missing && !data.report ? "later" : "close"}`), "later", () => view.dialog?.close()));
  }
  if (view.error) {
    const error = node("p", "setup-error", view.error);
    error.setAttribute("role", "alert");
    parts.push(error);
  }
  content.replaceChildren(...parts);
  // The focus stays in the window: on the same control, else on the first one, else its cross.
  if (kept) {
    const same = content.querySelector(`[data-focus-key="${CSS.escape(kept)}"]:not(:disabled)`);
    (same ?? content.querySelector("button:not(:disabled)") ?? view.dialog?.querySelector("button"))?.focus({ preventScroll: true });
  }
}

// ---------- the events ----------

opener.addEventListener("click", async () => {
  await refresh();
  open();
});

// What a new answer depends on; in `diagnostic`, the reason alone says that the launch's checks ended.
const place = (session) =>
  JSON.stringify([session?.state, session?.state === "diagnostic" ? session.reason_text : null, session?.setup ?? null]);

document.addEventListener("models-stream", (event) => {
  const { kind, payload } = event.detail;
  if (kind !== "session_state") return;
  const before = place(view.session);
  view.session = payload;
  const line = content.querySelector("[data-setup-line]");
  if (line && payload.setup) drawLine(line);
  // Asked again once for a burst: the stream first replays the whole journal, whose last state
  // may be newer than this page's first read.
  if (place(payload) !== before) {
    clearTimeout(view.burst);
    view.burst = setTimeout(refresh, 100);
  }
});

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && view.data?.progress) refresh();
});

await ready;
await refresh();
