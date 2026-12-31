// U12: the window shared by the pages, a native <dialog> (styles: pages.css, `.hl-dialog`).
//
// `openDialog({ title, body, opener })`
// - `title`: the heading, also the window's accessible name;
// - `body`: a node, or a function that builds it, called once the window is shown (so that a
//   schema is measured with a size). A node taken from the page is shown, then put back where it
//   was, hidden again if it was, when the window closes;
// - `opener`: what gets the focus back (default: what had it). Redrawn meanwhile, it is found again
//   by its id; gone or hidden, the page's content takes the focus.
// Closed by its cross or by Escape (a popover open inside closes first); the focus stays inside
// while it is open. One window at a time: opening another closes the first, and an opener that
// was inside it leaves its place to the first one's. Returns the <dialog>, whose `close` event a
// caller can follow.

import { trapTab } from "./floating.js";
import { t } from "./i18n.js";
import { icon } from "./icons.js";

let current = null;
let count = 0;

// Closed by the browser itself on Escape, before the window.
const POPOVER = '[popover=""]:popover-open, [popover="auto"]:popover-open';

function giveFocusBack(opener) {
  const again = opener?.isConnected ? opener : opener?.id && document.getElementById(opener.id);
  if (again && again !== document.body && again.getClientRects().length) again.focus();
  else document.getElementById("main-content")?.focus({ preventScroll: true });
}

export function openDialog({ title, body, opener = document.activeElement }) {
  if (current?.dialog.contains(opener)) opener = current.opener;
  current?.finish();
  count += 1;
  const dialog = document.createElement("dialog");
  dialog.className = "hl-dialog";
  const heading = document.createElement("h2");
  heading.className = "hl-dialog-title";
  heading.id = `hl-dialog-title-${count}`;
  heading.textContent = title;
  dialog.setAttribute("aria-labelledby", heading.id);
  const cross = document.createElement("button");
  cross.type = "button";
  cross.className = "hl-dialog-close";
  cross.setAttribute("aria-label", t("common.close"));
  cross.title = t("common.close");
  cross.append(icon("cross"));
  const head = document.createElement("div");
  head.className = "hl-dialog-head";
  head.append(heading, cross);
  const content = document.createElement("div");
  content.className = "hl-dialog-body";
  dialog.append(head, content);
  document.body.append(dialog);
  dialog.showModal();

  let node;
  try {
    node = typeof body === "function" ? body() : body;
  } catch (error) {
    dialog.remove(); // never an empty window left over the page
    giveFocusBack(opener);
    throw error;
  }
  const home = node.parentNode ? document.createComment("hl-dialog") : null;
  const hidden = node.hidden;
  if (home) node.before(home);
  node.hidden = false;
  content.append(node);
  cross.focus();

  // Once: by the cross, by Escape, or by the next window opening.
  let done = false;
  const finish = () => {
    if (done) return;
    done = true;
    document.removeEventListener("keydown", onPageKey, true);
    if (current?.dialog === dialog) current = null;
    node.hidden = hidden;
    if (home) home.replaceWith(node);
    else node.remove();
    if (dialog.open) dialog.close();
    dialog.remove();
    giveFocusBack(opener);
  };
  const onKey = (event) => {
    if (event.key === "Escape") {
      if (event.defaultPrevented || event.isComposing || dialog.querySelector(POPOVER)) return;
      event.preventDefault();
      event.stopPropagation(); // the page's own Escape chain is for what is behind
      finish();
      return;
    }
    trapTab(event, dialog);
  };
  // A click on a text leaves the focus on the page's body: the keys are still the window's.
  const onPageKey = (event) => {
    if (event.target === document.body || event.target === document.documentElement) onKey(event);
  };
  dialog.addEventListener("close", finish);
  cross.addEventListener("click", finish);
  dialog.addEventListener("keydown", onKey);
  document.addEventListener("keydown", onPageKey, true);
  current = { dialog, finish, opener };
  return dialog;
}
