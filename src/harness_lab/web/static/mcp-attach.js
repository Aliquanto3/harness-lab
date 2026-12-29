// S35: « + MCP », beside the message field: the resources to join to the message and the prompts
// to use, server by server, as the MCP brick's card lists them (S34). The person chooses; the
// model chooses the tools. Joining is the page's until the message leaves; a prompt fills the
// field and sends nothing. Every name, description and message of a server is a third party's:
// written as text (`textContent`), never as HTML, and bounded.

import { closeAsk, FILLED, fillField, focusField, isComposing } from "./composer-field.js";
import { announceFloating, closeWhenOtherOpens, trapTab } from "./floating.js";
import { iconEl } from "./icons.js";
import { joinList, t } from "./i18n.js";
import { isUnavailable, setUnavailable } from "./reasons.js";

export const MAX_JOINED = 3; // the session's bound (`SendIntention.attachments`)
const MAX_NAME = 120;
const MAX_ABOUT = 400;

let store = null; // app.js's, read only
let post = null;
let redraw = null;

let joined = []; // [{ server, uri, label, network }], in the order they were joined
let notice = null; // what the last prompt filled brought: [{ text, warn }]
let noticeOf = []; // the start and the end of its text: gone from the field, so is the notice
let form = null; // the prompt being filled in: { server, prompt }
const drafts = new Map(); // `server prompt` -> { argument: value }, kept while the page lives
let pending = null; // the request of a prompt, while it runs: { stopped }
let formError = null;
let drawnList = null;
let drawnBar = null;

const byId = (id) => document.getElementById(id);
const clip = (text, max) => {
  const said = String(text ?? "");
  return said.length > max ? `${said.slice(0, max - 1)}…` : said;
};

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function button(className, text, act) {
  const node = el("button", className, text);
  node.type = "button";
  node.addEventListener("click", act);
  return node;
}

// ---------- what the session said ----------

const brick = () => (store.bricks?.bricks ?? []).find((b) => b.id === "mcp") ?? null;
const brickOn = () => Boolean(brick()?.wanted && brick()?.available);
const servers = () => (brick()?.options ?? []).filter((option) => option.enabled);
const labelOf = (id) => (brick()?.options ?? []).find((option) => option.id === id)?.label_text ?? id;
const has = (server) => Boolean(server.resources?.length || server.prompts?.length);
const nameOf = (row) => clip(row.title || row.name || row.uri, MAX_NAME);

// Why a server's lists are not there, or cannot be used now; `null` once they are whole.
// `short`: under the button, without the cause of a failed connection (the panel, the brick and
// Orchestration say it).
function stateText(server, short = false) {
  if (server.primitives_state === "ok") return null;
  if (server.primitives_text) return clip(server.primitives_text, MAX_ABOUT);
  const node = (store.architecture?.nodes ?? []).find((n) => n.id === `mcp.${server.id}`);
  const off = t("main.mcp_attach.not_connected", { server: server.label_text });
  return node?.reason_text && !short ? `${off} ${clip(node.reason_text, MAX_ABOUT)}` : off;
}

// Why the button has nothing to open; `null` as soon as one server has something.
function whyNothing(list) {
  if (!list.length) return t("main.mcp_attach.no_server");
  if (list.some(has)) return null;
  const said = list.map((server) => stateText(server, true)).filter(Boolean);
  const empty = list.filter((server) => server.primitives_state === "ok").map((server) => server.label_text);
  if (empty.length) said.push(t("main.mcp_attach.nothing", { count: empty.length, servers: joinList(empty) }));
  return said.join(" ");
}

// Why a joined resource could not leave with the message any more; `null` while it can.
function whyGone(item) {
  if (!brickOn()) return t("main.mcp_attach.gone_brick");
  const server = (brick().options ?? []).find((option) => option.id === item.server);
  if (!server?.enabled) return t("main.mcp_attach.gone_server", { server: labelOf(item.server) });
  if (server.primitives_state === "held" || server.primitives_state === null) return stateText(server);
  if (server.resources?.some((row) => row.uri === item.uri)) return null;
  return stateText(server) ?? t("main.mcp_attach.gone_resource", { server: server.label_text });
}

// ---------- the button and its panel ----------

const panel = () => byId("mcp-attach-panel");
const toggle = () => byId("mcp-attach-toggle");
const isOpen = () => panel().matches(":popover-open");

// Over the button, or under it when there is more room there; always whole in the window.
function place() {
  const box = toggle().getBoundingClientRect();
  const above = box.top - 12;
  const below = window.innerHeight - box.bottom - 12;
  const node = panel();
  const up = above >= below;
  node.style.maxHeight = `${Math.round(Math.max(160, up ? above : below))}px`;
  node.style.top = up ? "auto" : `${Math.round(box.bottom + 4)}px`;
  node.style.bottom = up ? `${Math.round(Math.max(8, window.innerHeight - box.top + 4))}px` : "auto";
  node.style.left = `${Math.round(Math.max(8, Math.min(box.left, window.innerWidth - node.offsetWidth - 8)))}px`;
}

function open() {
  form = null;
  formError = null;
  panel().showPopover();
  toggle().setAttribute("aria-expanded", "true");
  announceFloating("mcp-attach"); // D3: one floating panel at a time
  drawPanel(true);
  place();
  focusFirst();
}

function close(returnFocus) {
  if (!isOpen()) return;
  stopPrompt(); // a panel closed while its prompt is asked for: the answer is no longer wanted
  panel().hidePopover();
  toggle().setAttribute("aria-expanded", "false");
  form = null;
  if (returnFocus) toggle().focus();
}

const focusFirst = () => (panel().querySelector("input, .mcp-attach-item") ?? panel()).focus();

function networkTag(server) {
  return server.network ? el("span", "hosting-tag-network", server.hosting_text) : "";
}

// What leaves the workstation, in the MCP workshop's own words.
const leaves = (server, key) =>
  el("p", "mcp-attach-leaves", server.network ? t("mcp.servers.sends", { value: t(key) }) : t("mcp.servers.nothing_leaves"));

function item(key, name, code, about, reason, act) {
  const row = el("li");
  const node = button("mcp-attach-item", undefined, act);
  node.dataset.focusKey = key;
  node.append(el("span", "mcp-attach-name", name));
  if (code !== name) node.append(el("code", "", code));
  if (about) node.append(el("span", "mcp-attach-about", clip(about, MAX_ABOUT)));
  row.append(node);
  setUnavailable(node, reason);
  return row;
}

function group(title, rows) {
  const box = el("div", "mcp-attach-group");
  const list = el("ul");
  list.append(...rows);
  box.append(el("h4", "", title), list);
  return box;
}

function serverSection(server) {
  const box = el("section", "mcp-attach-server");
  box.dataset.server = server.id;
  const head = el("h3", "", server.label_text);
  head.append(" ", networkTag(server));
  box.append(head);
  const state = stateText(server);
  if (state) box.append(el("p", "mcp-attach-state", state));
  if (!has(server)) {
    if (!state) box.append(el("p", "mcp-attach-state", t("main.mcp_attach.nothing", { count: 1, servers: server.label_text })));
    return box;
  }
  const held = server.primitives_state === "held" ? t("main.mcp_attach.held") : null;
  const both = server.resources?.length && server.prompts?.length;
  box.append(leaves(server, `main.mcp_attach.sends_${both ? "both" : server.resources?.length ? "resource" : "prompt"}`));
  if (server.resources?.length) {
    box.append(
      el("p", "mcp-attach-about", t("main.mcp_attach.cut")),
      group(
        t("main.mcp_attach.join"),
        server.resources.map((row) => {
          const already = joined.some((i) => i.server === server.id && i.uri === row.uri);
          const full = joined.length >= MAX_JOINED ? t("main.mcp_attach.full", { max: MAX_JOINED }) : null;
          const reason = already ? t("main.mcp_attach.already") : held ?? full;
          return item(`resource ${server.id} ${row.uri}`, nameOf(row), clip(row.uri, MAX_ABOUT), row.description, reason, () => join(server, row));
        }),
      ),
    );
  }
  if (server.prompts?.length) {
    box.append(
      group(
        t("main.mcp_attach.use"),
        server.prompts.map((row) =>
          item(`prompt ${server.id} ${row.name}`, nameOf(row), clip(row.name, MAX_NAME), row.description, held, () => openForm(server.id, row)),
        ),
      ),
    );
  }
  return box;
}

function drawPanel(force = false) {
  if (!isOpen()) return;
  if (form) {
    syncForm();
    return;
  }
  const key = JSON.stringify([servers(), servers().map((server) => stateText(server)), joined]);
  if (!force && key === drawnList) return;
  drawnList = key;
  const box = panel();
  const focused = box.contains(document.activeElement) ? document.activeElement.dataset.focusKey : null;
  const head = el("div", "mcp-attach-head");
  head.append(el("h2", "", t("main.mcp_attach.title")), closeButton());
  box.replaceChildren(head, el("p", "mcp-attach-who", t("main.mcp_attach.who")), ...servers().map(serverSection));
  if (focused) ([...box.querySelectorAll("[data-focus-key]")].find((n) => n.dataset.focusKey === focused) ?? box).focus();
}

function closeButton() {
  const node = button("mcp-attach-close", "×", () => close(true));
  node.setAttribute("aria-label", t("main.mcp_attach.close"));
  return node;
}

// ---------- a resource joined ----------

function join(server, row) {
  joined.push({ server: server.id, uri: row.uri, label: nameOf(row), network: server.network });
  say(t("main.mcp_attach.joined", { label: nameOf(row) }));
  close(false);
  redraw();
  focusField();
}

function remove(gone) {
  const at = joined.indexOf(gone);
  joined = joined.filter((i) => i !== gone);
  say(t("main.mcp_attach.removed", { label: gone.label }));
  redraw();
  const next = byId("mcp-joined").querySelectorAll(".mcp-joined-remove")[Math.min(at, joined.length - 1)];
  if (next) next.focus();
  else focusField();
}

function say(text) {
  byId("mcp-attach-live").textContent = text;
}

// Above the field: the labels, what would stop them, what they send out, the prompt's notes.
function drawBar() {
  const problems = [...new Set(joined.map(whyGone).filter(Boolean))];
  const key = JSON.stringify([joined, problems, joined.map((i) => labelOf(i.server)), notice]);
  if (key === drawnBar) return;
  drawnBar = key;
  const box = byId("mcp-joined");
  const focused = [...box.querySelectorAll("button")].indexOf(document.activeElement);
  box.hidden = !joined.length && !notice;
  const nodes = [];
  if (joined.length) {
    const list = el("ul", "mcp-joined-list");
    list.setAttribute("aria-label", t("main.mcp_attach.joined_list"));
    for (const one of joined) {
      const row = el("li", "mcp-joined-item");
      row.classList.toggle("is-gone", Boolean(whyGone(one)));
      const off = button("mcp-joined-remove", "×", () => remove(one));
      off.setAttribute("aria-label", t("main.mcp_attach.remove", { label: one.label }));
      row.append(...chipParts(one.label, one.server), off);
      row.title = one.uri;
      list.append(row);
    }
    nodes.push(list);
    for (const problem of problems) nodes.push(line("mcp-joined-problem", "warn", problem));
    const outside = [...new Set(joined.filter((i) => i.network && !whyGone(i)).map((i) => labelOf(i.server)))];
    if (outside.length) {
      nodes.push(line("mcp-joined-leaves", "globe", `${t("mcp.servers.sends", { value: t("main.mcp_attach.sends_resource") })} (${joinList(outside)})`));
    }
  }
  for (const one of notice ?? []) nodes.push(line(one.warn ? "mcp-joined-problem" : "mcp-joined-notice", one.warn ? "warn" : "info", one.text));
  box.replaceChildren(...nodes);
  if (focused >= 0) box.querySelectorAll("button")[focused]?.focus();
}

const line = (className, icon, text) => iconEl("p", className, icon, text);

const chipParts = (label, server) => [
  iconEl("span", "mcp-joined-name", "doc", label),
  el("span", "mcp-joined-server", labelOf(server)),
];

/** The resources a message left with, under its text (`turn_started.attachments`). */
export function attachmentLabels(attachments) {
  const list = el("ul", "bubble-attachments");
  list.setAttribute("aria-label", t("main.mcp_attach.joined_list"));
  for (const one of attachments) {
    const row = el("li", "mcp-joined-item");
    row.append(...chipParts(clip(one.label_text, MAX_NAME), one.server));
    row.title = one.uri;
    list.append(row);
  }
  return list;
}

/** What the message about to leave joins; given back to `messageSent` once it is accepted. */
export const attachmentsToSend = () => [...joined];

export function messageSent(left) {
  joined = joined.filter((one) => !left.includes(one));
  notice = null;
  closeAsk();
}

// ---------- a prompt: its values, then the field ----------

function openForm(server, prompt) {
  form = { server, prompt };
  formError = null;
  drawForm();
  focusFirst();
}

function backToList() {
  const { server, prompt } = form;
  form = null;
  drawPanel(true);
  const key = `prompt ${server} ${prompt.name}`;
  ([...panel().querySelectorAll("[data-focus-key]")].find((n) => n.dataset.focusKey === key) ?? panel()).focus();
}

function drawForm() {
  const { server: id, prompt } = form;
  const server = servers().find((s) => s.id === id);
  const draftKey = `${id} ${prompt.name}`;
  const draft = drafts.get(draftKey) ?? {};
  drafts.set(draftKey, draft);

  const head = el("div", "mcp-attach-head");
  head.append(el("h2", "", nameOf(prompt)), closeButton());
  const node = el("form", "mcp-attach-form");
  node.noValidate = true; // the messages are written beside the fields, in the page's language
  (prompt.arguments ?? []).forEach((argument, i) => {
    const name = clip(argument.name, MAX_NAME);
    const field = el("div", "mcp-attach-field");
    const label = el("label", "", argument.required ? t("mcp.prompt.required", { name }) : name);
    const input = el("input");
    input.type = "text";
    input.id = `mcp-attach-value-${i}`;
    input.name = argument.name;
    input.autocomplete = "off";
    input.maxLength = 2000; // the session's bound (`McpPromptIntention`)
    input.required = Boolean(argument.required);
    input.value = Object.hasOwn(draft, argument.name) ? draft[argument.name] : "";
    label.htmlFor = input.id;
    const error = el("p", "mcp-attach-error");
    error.id = `${input.id}-error`;
    error.hidden = true;
    const described = [error.id];
    field.append(label, input);
    if (argument.description) {
      const about = el("p", "mcp-attach-about", clip(argument.description, MAX_ABOUT));
      about.id = `${input.id}-about`;
      described.unshift(about.id);
      field.append(about);
    }
    field.append(error);
    input.setAttribute("aria-describedby", described.join(" "));
    input.addEventListener("input", () => {
      Object.defineProperty(draft, argument.name, { value: input.value, enumerable: true, configurable: true, writable: true });
      if (input.value.trim()) fieldError(input, null);
    });
    node.append(field);
  });
  const fill = el("button", "mcp-attach-fill", t("main.mcp_attach.fill"));
  fill.type = "submit";
  const stop = button("mcp-attach-stop", t("main.composer.stop"), stopPrompt);
  const actions = el("div", "mcp-attach-actions");
  actions.append(button("mcp-attach-back", t("main.mcp_attach.back"), () => (stopPrompt(), backToList())), fill, stop);
  const status = el("p", "mcp-attach-status");
  status.setAttribute("role", "status");
  const failed = el("p", "mcp-attach-error mcp-attach-failed");
  failed.setAttribute("role", "alert");
  node.append(actions, status, failed);
  node.addEventListener("submit", (event) => {
    event.preventDefault();
    if (!isUnavailable(fill)) askPrompt(node);
  });
  const about = prompt.description ? [el("p", "mcp-attach-about", clip(prompt.description, MAX_ABOUT))] : [];
  const from = el("p", "mcp-attach-from", labelOf(id));
  if (server) from.append(" ", networkTag(server));
  panel().replaceChildren(
    head,
    from,
    ...about,
    ...(server ? [leaves(server, "main.mcp_attach.sends_prompt")] : []),
    el("p", "mcp-attach-who", t("main.mcp_attach.fill_hint")),
    node,
  );
  syncForm();
}

function fieldError(input, text) {
  const error = byId(`${input.id}-error`);
  error.textContent = text ?? "";
  error.hidden = !text;
  if (text) input.setAttribute("aria-invalid", "true");
  else input.removeAttribute("aria-invalid");
}

// The form's own state, its fields never rebuilt: a server switched off, a turn going.
function syncForm() {
  const box = panel();
  const server = servers().find((s) => s.id === form.server);
  let reason = null;
  if (pending) reason = null;
  else if (!server) reason = t("main.mcp_attach.gone_server", { server: labelOf(form.server) });
  else if (server.primitives_state === "held") reason = stateText(server);
  else if (!server.prompts?.some((row) => row.name === form.prompt.name)) reason = stateText(server) ?? t("main.mcp_attach.gone_prompt", { server: server.label_text });
  else if (store.sessionState?.state !== "idle") reason = store.sessionState?.reason_text || t("common.busy");
  const fill = box.querySelector(".mcp-attach-fill");
  setUnavailable(fill, reason, { after: fill.parentElement });
  fill.disabled = Boolean(pending);
  box.querySelector(".mcp-attach-stop").hidden = !pending;
  // Written only when they change: a live region written again is read again.
  const write = (node, text) => node.textContent !== text && (node.textContent = text);
  write(box.querySelector(".mcp-attach-status"), pending ? t("mcp.servers.sending") : "");
  write(box.querySelector(".mcp-attach-failed"), formError ?? "");
}

async function askPrompt(node) {
  if (pending) return;
  const { server, prompt } = form;
  const inputs = [...node.querySelectorAll("input")];
  const missing = inputs.filter((input) => input.required && !input.value.trim());
  for (const input of inputs) {
    fieldError(input, missing.includes(input) ? t("mcp.call.missing", { name: clip(input.name, MAX_NAME) }) : null);
  }
  if (missing.length) {
    missing[0].focus();
    return;
  }
  const values = Object.fromEntries(inputs.map((input) => [input.name, input.value.trim()]).filter(([, value]) => value));
  const request = (pending = { stopped: false });
  formError = null;
  syncForm();
  node.querySelector(".mcp-attach-stop").focus(); // « Remplir » is out of reach meanwhile
  let body = null;
  let failure = null;
  try {
    const response = await post("/api/intentions/mcp_prompt", { server, prompt: prompt.name, arguments: values });
    body = await response.json().catch(() => ({}));
    if (!response.ok) failure = typeof body.detail === "string" ? body.detail : t("main.mcp_attach.refused");
    else if (typeof body.text !== "string") failure = t("main.mcp_attach.refused");
  } catch {
    failure = t("main.mcp_attach.no_answer");
  }
  if (pending === request) pending = null;
  // Stopped or closed by the person: a text that still came is not put in their field.
  if (!isOpen() || form?.server !== server || form?.prompt !== prompt) {
    if (isOpen() && form) syncForm(); // another form was waiting for this one's end
    return;
  }
  if (request.stopped) failure ??= t("main.mcp_attach.stopped");
  if (failure) {
    formError = clip(failure, 600);
    syncForm();
    node.querySelector(".mcp-attach-fill").focus();
    return;
  }
  close(false);
  const done = () => {
    notice = promptNotice(nameOf(prompt), body);
    noticeOf = [body.text.trim().slice(0, 40), body.text.trim().slice(-40)];
    say(notice.map((one) => one.text).join(" "));
    redraw();
  };
  if (fillField(body.text, done)) {
    done();
    focusField();
  }
}

function promptNotice(name, body) {
  const about = (n) => (body.estimated ? `≈ ${t("common.count.token", { count: n })}` : t("common.count.token", { count: n }));
  const said = [{ text: t("main.mcp_attach.filled", { prompt: name, tokens: about(body.tokens ?? 0) }) }];
  if (body.truncated) {
    said.push({ warn: true, text: t("main.mcp_attach.truncated", { kept: body.truncated.tokens, total: body.truncated.total_tokens }) });
  }
  if (body.warning_text) said.push({ warn: true, text: clip(body.warning_text, 600) });
  return said;
}

function stopPrompt() {
  if (!pending || pending.stopped) return;
  pending.stopped = true;
  post("/api/intentions/stop", {}).catch(() => {}); // it ends on its own, at the server's delay
}

// ---------- the page ----------

/** At each render: the button, its reason, the open panel and the labels. */
export function syncMcpAttach() {
  const node = toggle();
  const on = brickOn();
  if (!on) close(false);
  const hadFocus = document.activeElement === node;
  node.hidden = !on;
  if (!on && hadFocus) focusField();
  const reason = on ? whyNothing(servers()) : null;
  if (reason && !form) close(panel().contains(document.activeElement));
  setUnavailable(node, reason, { after: byId("composer") });
  if (on && !reason) node.title = t("main.mcp_attach.button_label");
  drawBar();
  drawPanel();
}

export function initMcpAttach(options) {
  ({ store, post, redraw } = options);
  toggle().addEventListener("click", () => (isOpen() ? close(true) : open()));
  closeWhenOtherOpens("mcp-attach", () => close(false));
  panel().addEventListener("keydown", (event) => {
    if (isComposing(event)) {
      // An IME's Enter or Escape is its own: neither the form sent nor the panel closed.
      if (event.key === "Enter") event.preventDefault();
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      close(true);
    } else trapTab(event, panel());
  });
  toggle().addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !isOpen()) return;
    event.preventDefault();
    event.stopPropagation();
    close(true);
  });
  document.addEventListener("click", (event) => {
    // A click that redrew the panel took its own target out of the page: it was inside.
    if (!event.target.isConnected || event.target.closest("#mcp-attach-panel, #mcp-attach-toggle")) return;
    if (!pending) close(false); // « Arrêter » of the composer keeps the form and its answer
  });
  window.addEventListener("resize", () => isOpen() && place());
  document.addEventListener("scroll", (event) => isOpen() && event.target !== panel() && place(), true);
  const forget = () => {
    if (!notice) return;
    notice = null; // the text it spoke of is gone
    drawBar();
  };
  byId("composer-input").addEventListener("input", (event) => {
    if (!noticeOf.some((part) => event.target.value.includes(part))) forget();
  });
  byId("composer-input").addEventListener(FILLED, forget);
}
