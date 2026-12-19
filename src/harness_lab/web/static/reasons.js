// D1 (K-02): a control that cannot act right now stays reachable by keyboard, and its reason
// is written beside it, visible without hovering (the model of the MCP workshop: `aria-disabled`
// and a sentence). `setUnavailable(control, reason)` marks the control, writes the sentence
// in a `.d1-reason` node right after it (or after `options.after`) and links it with
// `aria-describedby`; an empty reason makes the control available again. A click on such a
// control (mouse, Enter or Space) never reaches its handler: one capture listener on the
// document swallows it. A `<select>` also refuses to open and to change by keyboard.

const SELECTOR = '[data-d1][aria-disabled="true"]';

function swallow(event) {
  const control = event.target.closest?.(SELECTOR);
  if (!control) return false;
  event.preventDefault();
  event.stopPropagation();
  event.stopImmediatePropagation();
  return true;
}

document.addEventListener("click", swallow, true);
document.addEventListener(
  "mousedown",
  (event) => {
    if (event.target.closest?.(`select${SELECTOR}`)) swallow(event);
  },
  true
);
document.addEventListener(
  "keydown",
  (event) => {
    if (event.key === "Tab" || event.key === "Escape" || event.ctrlKey || event.metaKey) return;
    // Alt+Up/Down opens a native <select> (Windows); other Alt shortcuts (history…) pass.
    if (event.altKey && event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    if (event.target.matches?.(`select${SELECTOR}`)) swallow(event);
  },
  true
);

let counter = 0;

export const isUnavailable = (control) => control.getAttribute("aria-disabled") === "true";

// Adds (or removes) one id in `aria-describedby`, keeping the others.
export function describedBy(control, id, on) {
  const ids = new Set((control.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean));
  if (on) ids.add(id);
  else ids.delete(id);
  if (ids.size) control.setAttribute("aria-describedby", [...ids].join(" "));
  else control.removeAttribute("aria-describedby");
}

export function setUnavailable(control, reason, options = {}) {
  if (!control) return;
  control.d1Id ??= control.id || `d1-${(counter += 1)}`;
  const id = `${control.d1Id}-d1-why`;
  let why = control.d1Why;
  if (!reason) {
    control.removeAttribute("aria-disabled");
    control.removeAttribute("data-d1");
    control.removeAttribute("title");
    why?.remove();
    control.d1Why = null;
    describedBy(control, id, false);
    return;
  }
  control.dataset.d1 = "";
  control.setAttribute("aria-disabled", "true");
  control.removeAttribute("title"); // the sentence is written beside, not only in a tooltip
  if (!why) {
    why = document.createElement("span");
    why.className = "d1-reason";
    why.id = id;
    control.d1Why = why;
  }
  if (why.textContent !== reason) why.textContent = reason;
  const anchor = options.after || control;
  if (anchor.nextElementSibling !== why) anchor.insertAdjacentElement("afterend", why);
  describedBy(control, id, true);
}

// A control whose reason is already written on the page (a `brick-reason` line…): only made
// focusable and inert.
export function markBlocked(control, blocked, by = null, said = true) {
  if (by) describedBy(control, by, blocked && said);
  if (blocked) {
    control.dataset.d1 = "";
    control.setAttribute("aria-disabled", "true");
  } else {
    control.removeAttribute("data-d1");
    control.removeAttribute("aria-disabled");
  }
}
