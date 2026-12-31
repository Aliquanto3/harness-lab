// U6: « Tout installer » on the Modèles page: the extras and the models missing, in one job.
//
// Everything shown comes from `GET /api/setup` (the server counts, says why, keeps the outcome);
// the page only draws it. The screen opens by itself when the answer says `open` (first launch
// without a choice, a job running, an outcome not closed) and never takes the focus then; the
// « Tout installer » button opens it at any time. « Tout installer » and « Réessayer » send
// `install_all`, « Arrêter » the common `stop`, « Plus tard » and the closing `setup_later`.
// The progress follows `session_state` (`setup`: phase, index, count), relayed by the page as
// `models-stream`; the live region says each step, not each percentage.

import { ready, t } from "/static/i18n.js";
import { icon } from "/static/icons.js";
import { setUnavailable } from "/static/reasons.js";

const T = "diagnostic.setup";
const CHECK_AGAIN_MS = 3000;
const box = document.getElementById("setup");
const opener = document.getElementById("setup-open");
const live = document.getElementById("setup-live");

const view = { data: null, open: false, seq: 0, sending: false, error: null, session: null, said: null, timer: null, burst: null };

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

async function refresh({ first = false } = {}) {
  const mine = ++view.seq;
  try {
    const response = await fetch("/api/setup");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    if (mine !== view.seq) return;
    const ended = Boolean(view.data?.progress) && !data.progress;
    view.data = data;
    view.error = null;
    if (data.open && (first || ended)) view.open = true;
    if (ended) document.dispatchEvent(new CustomEvent("setup-ended"));
    announce(ended);
    // The launch's search ends without a `session_state`: asked again while the screen waits.
    clearTimeout(view.timer);
    if (data.checking && view.open) view.timer = setTimeout(refresh, CHECK_AGAIN_MS);
  } catch {
    if (mine !== view.seq) return;
    view.error = t(`${T}.load_failed`);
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

// « Plus tard », the cross and Escape: the same choice. A job running goes on.
function close() {
  view.open = false;
  view.error = null;
  draw();
  opener.focus();
  send("/api/intentions/setup_later");
}

// ---------- the drawing ----------

// One sentence by step, for the screen reader; the percentage stays on the screen.
function announce(ended) {
  const text = view.data.progress?.position_text ?? (ended ? t(`${T}.ended`) : null);
  if (text && text !== view.said) live.textContent = text;
  view.said = text;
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

function excludedPart(data) {
  const details = node("details", "setup-excluded");
  details.open = box.querySelector(".setup-excluded")?.open ?? false;
  const ul = node("ul", "setup-list");
  for (const item of data.excluded) {
    const li = node("li", "", t(`${T}.excluded_item`, { name: item.name_text, reason: item.reason_text }));
    if (item.href) {
      const link = node("a", "", t(`${T}.excluded_open`));
      link.href = item.href;
      link.setAttribute("aria-label", t(`${T}.excluded_open_named`, { name: item.name_text }));
      li.append(" ", link);
    }
    ul.append(li);
  }
  details.append(node("summary", "", t(`${T}.excluded`, { count: data.excluded.length })), ul);
  return details;
}

function progressParts(data) {
  const at = data.progress;
  const parts = [node("p", "setup-position", at.position_text)];
  const line = node("p", "setup-line", view.session?.reason_text ?? "");
  line.dataset.setupLine = "";
  const end = button("button-secondary setup-stop", at.stop_text, "stop", stop);
  end.disabled = at.stopping;
  parts.push(line, node("p", "setup-note", t(`${T}.during`)), end);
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
  box.hidden = !view.open;
  opener.setAttribute("aria-expanded", String(view.open));
  if (!view.open) {
    box.replaceChildren();
    return;
  }
  const kept = box.contains(document.activeElement) ? (document.activeElement.dataset.focusKey ?? "title") : null;
  const head = node("div", "setup-head");
  const title = node("h2", "", t(`${T}.title`));
  title.id = "setup-title";
  title.tabIndex = -1;
  title.dataset.focusKey = "title";
  const cross = button("setup-close", "", "close", close);
  cross.setAttribute("aria-label", t(`${T}.close`));
  cross.title = t(`${T}.close`);
  cross.append(icon("cross"));
  head.append(title, cross);
  const parts = [head];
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
    row.append(button("button-secondary setup-later", t(`${T}.${data.missing && !data.report ? "later" : "close"}`), "later", close));
  }
  if (view.error) {
    const error = node("p", "setup-error", view.error);
    error.setAttribute("role", "alert");
    parts.push(error);
  }
  box.replaceChildren(...parts);
  // The focus stays in the screen when it was there: on the same control, else on the title.
  if (kept) (box.querySelector(`[data-focus-key="${kept}"]:not(:disabled)`) ?? title).focus({ preventScroll: true });
}

// ---------- the events ----------

opener.addEventListener("click", async () => {
  if (view.open) {
    close();
    return;
  }
  view.open = true;
  await refresh();
  box.querySelector("#setup-title")?.focus();
});

// Escape closes it from inside, whatever was clicked there.
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || !view.open || event.defaultPrevented) return;
  const at = document.activeElement;
  if (box.contains(at) || at === opener || at === document.body) close();
});

const place = (session) => JSON.stringify([session?.state ?? null, session?.setup ? { ...session.setup } : null]);

document.addEventListener("models-stream", (event) => {
  const { kind, payload } = event.detail;
  if (kind !== "session_state") return;
  const before = place(view.session);
  view.session = payload;
  const line = box.querySelector("[data-setup-line]");
  if (line && payload.setup) line.textContent = payload.reason_text ?? "";
  // Asked again once for a burst: the stream first replays the whole journal, whose last state
  // may be newer than this page's first read.
  if (place(payload) !== before) {
    clearTimeout(view.burst);
    view.burst = setTimeout(refresh, 100);
  }
});

await ready;
await refresh({ first: true });
