// U12: the window shared by the pages, a native <dialog> (styles: pages.css, `.hl-dialog`).
//
// `openDialog({ title, body, opener })`
// - `title`: the heading, also the window's accessible name;
// - `body`: a node, or a function that builds it, called once the window is shown (so that a
//   schema is measured with a size). A node taken from the page is shown, then put back where it
//   was, hidden again if it was, when the window closes;
// - `opener`: what gets the focus back (default: what had it).
// Closed by its cross or by Escape; the focus stays inside while it is open. Returns the
// <dialog>, whose `close` event a caller can follow.

import { trapTab } from "./floating.js";
import { t } from "./i18n.js";
import { icon } from "./icons.js";

let current = null;
let count = 0;

export function openDialog({ title, body, opener = document.activeElement }) {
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

  const node = typeof body === "function" ? body() : body;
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
    if (current?.dialog === dialog) current = null;
    node.hidden = hidden;
    if (home) home.replaceWith(node);
    else node.remove();
    if (dialog.open) dialog.close();
    dialog.remove();
    if (opener?.isConnected) opener.focus();
  };
  dialog.addEventListener("close", finish);
  cross.addEventListener("click", () => dialog.close());
  dialog.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation(); // the page's own Escape chain is for what is behind
      dialog.close();
      return;
    }
    trapTab(event, dialog);
  });
  current = { dialog, finish };
  return dialog;
}
