// U7: what the modules of the page Évaluation share: nodes, statuses, requests, formats. The data
// never go through HTML.
import { dateTimeFormat, t } from "./i18n.js";
import { icon } from "./icons.js";

export const API = "/api/agent_eval";

export const te = (key, vars) => t(`evaluation.${key}`, vars);

export function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

/** `key` finds the control again after a new drawing, to give it its focus back. */
export function button(className, text, key, onClick, symbol) {
  const node = el("button", className);
  node.type = "button";
  node.dataset.focusKey = key;
  if (symbol) node.append(icon(symbol));
  node.append(text);
  node.addEventListener("click", onClick);
  return node;
}

export function link(text, href, name) {
  const node = el("a", "ev-link", text);
  node.href = href;
  if (name) node.setAttribute("aria-label", name);
  return node;
}

/** A text of the cases: what is between back quotes is code. */
export function withCode(node, text) {
  String(text)
    .split("`")
    .forEach((part, i) => part && node.append(i % 2 ? el("code", "", part) : part));
  return node;
}

const STATUS = { passed: ["ok", "check"], failed: ["ko", "cross"], running: ["on", "clock"], pending: ["off", "clock"] };

/** A status: its pictogram and its word, never the colour alone. */
export function statusMark(status, text = te(`status.${status}`)) {
  const [tone, symbol] = STATUS[status] ?? ["off", "minus"];
  const node = el("span", `ev-status is-${tone}`);
  node.dataset.status = status;
  node.append(icon(symbol), text);
  return node;
}

export function timeText(iso) {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "—" : dateTimeFormat({ hour: "2-digit", minute: "2-digit" }).format(date);
}

export const promptText = (isDefault) => te(isDefault ? "settings.prompt_default" : "settings.prompt_custom");

/** « arrêté » → « Arrêté. »: a reason shown as a sentence; a tool's name (`read_file`) as is. */
export function sentence(text) {
  const trimmed = String(text ?? "").trim();
  if (!trimmed) return "";
  const named = /^\w*_/.test(trimmed);
  const capital = named ? trimmed : trimmed.charAt(0).toUpperCase() + trimmed.slice(1);
  return /[.!?…]$/.test(capital) ? capital : `${capital}.`;
}

export const getJson = (path) => request(path, undefined);

export function sendJson(method, path, body) {
  const init = { method, headers: { "Content-Type": "application/json" } };
  if (body !== undefined) init.body = JSON.stringify(body);
  return request(path, init);
}

async function request(path, init) {
  try {
    const response = await fetch(path, init);
    const body = await response.json().catch(() => null);
    return { ok: response.ok, status: response.status, body };
  } catch {
    return { ok: false, status: 0, body: null };
  }
}
