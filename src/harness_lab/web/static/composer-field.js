// S35: the message field of the Harness page. A text area that grows with its text up to the
// height app.css allows, then scrolls. Enter sends, Shift+Enter goes to the next line. A text the
// person wrote is never replaced without their agreement: `fillField` asks, above the field.

import { t } from "./i18n.js";

// Rule C1: the conversation keeps 138 px (one more for the rounding); a longer text scrolls
// inside the field. The same value as `.chat`'s flex basis in app.css.
const CHAT_FLOOR = 139;

let field = null;
let chat = null;
let askBox = null;
let suggested = () => []; // the prompts one click brings back: replacing them loses nothing
let offer = null; // { text, accepted }: what waits for the person's choice
let wantsFocus = false; // asked while the field was disabled (a turn, a prompt being filled)

/** `prompts()`: the suggested prompts of the programme. */
export function initField(prompts) {
  field = document.getElementById("composer-input");
  chat = document.getElementById("chat");
  askBox = document.getElementById("composer-ask");
  suggested = prompts;
  field.addEventListener("input", growField);
  field.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && offer && !isComposing(event)) withdraw(event);
    if (event.key !== "Enter" || isComposing(event)) return;
    if (event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (!event.repeat) field.form.requestSubmit();
  });
  // The pane's width changes the number of lines; the height set here must not call back.
  let width = 0;
  new ResizeObserver(([entry]) => {
    if (entry.contentRect.width === width) return;
    width = entry.contentRect.width;
    growField();
  }).observe(field);
  // What stands above the field (labels, a reason, a banner, the window) changes the room left.
  // The next frame: the height set there changes the conversation's, once, to the same result.
  let asked = 0;
  new ResizeObserver(() => {
    asked ||= requestAnimationFrame(() => {
      asked = 0;
      growField();
    });
  }).observe(chat);
  askBox.addEventListener("keydown", (event) => event.key === "Escape" && withdraw(event));
}

// Escape, from the question or from the field: the question goes, and nothing else on the page.
function withdraw(event) {
  event.preventDefault();
  event.stopPropagation();
  closeAsk();
  focusField();
}

/** While characters are composed (Japanese, Chinese, dead keys), Enter validates them. Safari
 * ends the composition before the key: its `keyCode` stays 229. */
export const isComposing = (event) => event.isComposing || event.keyCode === 229;

// Measured from one line each time, so the result depends on the text and the room only.
function growField() {
  const top = chat.scrollTop;
  const atEnd = chat.scrollHeight - top - chat.clientHeight < 2;
  field.style.height = "auto";
  if (field.value) { // empty, one line: a placeholder too long for the pane never adds a row
    const one = field.offsetHeight;
    const room = one + Math.max(0, Math.floor(chat.getBoundingClientRect().height - CHAT_FLOOR));
    field.style.height = `${Math.min(field.scrollHeight + one - field.clientHeight, room)}px`;
  }
  // The measure made the conversation taller for a moment, which may have moved what it shows.
  chat.scrollTop = atEnd ? chat.scrollHeight : top;
}

export function setFieldText(text) {
  field.value = text;
  growField();
}

/** The focus in the field, as soon as it can take it. */
export function focusField() {
  wantsFocus = field.disabled;
  if (!wantsFocus) field.focus();
}

export function setFieldReady(ready) {
  field.disabled = !ready;
  if (!ready || !wantsFocus) return;
  wantsFocus = false;
  // The person went elsewhere meanwhile: their focus stays theirs.
  if (!document.activeElement || document.activeElement === document.body) field.focus();
}

/** Fired on the field when a whole text took the place of the one it held. */
export const FILLED = "harness-lab:field-filled";
const said = (name) => field.dispatchEvent(new CustomEvent(name));

/** Puts `text` in the field. Over a text the person wrote, nothing moves: the question is asked
 * and `accepted` is called if they agree. Returns whether the field was filled at once. */
export function fillField(text, accepted) {
  const written = field.value.trim();
  if (!written || written === text.trim() || suggested().some((prompt) => prompt.trim() === written)) {
    closeAsk();
    setFieldText(text);
    said(FILLED);
    return true;
  }
  offer = { text, accepted };
  drawAsk();
  return false;
}

/** The offer withdrawn: the field keeps its text. */
export function closeAsk() {
  offer = null;
  askBox.hidden = true;
  askBox.replaceChildren();
}

function drawAsk() {
  const question = document.createElement("p");
  question.id = "composer-ask-text";
  question.textContent = t("main.composer.ask.question");
  const choice = (id, key, act) => {
    const button = document.createElement("button");
    button.type = "button";
    button.id = id;
    button.textContent = t(key);
    button.addEventListener("click", () => {
      const { text, accepted } = offer;
      closeAsk();
      if (act) {
        const whole = act(text);
        setFieldText(whole);
        if (whole === text) said(FILLED);
        accepted?.();
      }
      focusField();
    });
    return button;
  };
  const keep = choice("composer-ask-keep", "main.composer.ask.keep", null);
  askBox.replaceChildren(
    question,
    keep,
    choice("composer-ask-append", "main.composer.ask.append", (text) => `${field.value.trimEnd()}\n\n${text}`),
    choice("composer-ask-replace", "main.composer.ask.replace", (text) => text),
  );
  askBox.hidden = false;
  keep.focus(); // the choice that loses nothing
}
