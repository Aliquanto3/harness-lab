// V13: « Les réponses », the whole texts of a case's tries side by side: what the model asked for,
// what the harness gave back, what the model said. The same block shows the tries of a run (step 2)
// and a case before and after a change (step 3). Texts, steps and faults are the server's
// (`GET /runs/{id}/transcript`, never cut); a very long one scrolls in its own box.
import { button, el, sentence, statusMark, te } from "./evaluation-ui.js";
import { joinList } from "./i18n.js";
import { icon } from "./icons.js";
import { renderMarkdown } from "./markdown.js";

/** `columns`: {key, name, trial, prompt, pick, detail, note}, `trial` a try of the transcript or
 * null (`note` then says why); `raw`: the exact texts instead of their Markdown; `opened`: the keys
 * of the reasonings unfolded, kept by the page through its redraws. */
export function answersBlock({ title = te("answers.title"), columns, raw, onRaw, opened }) {
  const box = el("div", "ev-answers");
  const head = el("div", "ev-answers-head");
  head.append(el("h3", "", title), modes(raw, onRaw));
  box.append(head);
  const prompts = new Set(columns.map((column) => column.prompt).filter(Boolean));
  const shared = prompts.size === 1;
  if (shared) box.append(asked([...prompts][0], "asked"));
  const list = el("div", "ev-columns");
  for (const column of columns) list.append(columnOf(column, { raw, opened, shared }));
  box.append(list);
  return box;
}

function modes(raw, onRaw) {
  const group = el("div", "ev-modes");
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", te("answers.view"));
  for (const [name, text, value] of [["rich", te("answers.rich"), false], ["raw", te("answers.raw"), true]]) {
    const control = button("ev-button", text, `mode:${name}`, () => onRaw(value));
    control.setAttribute("aria-pressed", String(raw === value));
    group.append(control);
  }
  return group;
}

function asked(prompt, key) {
  const box = el("div", "ev-step");
  box.append(el("p", "ev-step-name", te("answers.asked")), textBox("p", "ev-asked", prompt, key, te("answers.asked")));
  return box;
}

function columnOf(column, { raw, opened, shared }) {
  const { key, name, trial, prompt, pick, detail, note } = column;
  const box = el("article", `ev-answer${trial?.status === "failed" ? " is-failed" : ""}`);
  box.dataset.column = key;
  const head = el("h4", "", `${name} `);
  if (trial) head.append(statusMark(trial.status));
  box.append(head);
  if (pick) box.append(pick);
  if (detail) box.append(el("p", "ev-soft", detail));
  if (!shared && prompt) box.append(asked(prompt, `${key}|asked`));
  if (!trial) box.append(el("p", "ev-soft", note));
  // « Non lancé » with steps below: it was stopped midway, and nothing judged it.
  if (trial?.status === "not_run" && trial.steps.length) box.append(el("p", "ev-soft", te("answers.stopped")));
  else if (trial?.reason_text) box.append(el("p", "ev-soft", sentence(trial.reason_text)));
  if (trial?.forgotten) box.append(el("p", "ev-soft", te("answers.forgotten")));
  (trial?.steps ?? []).forEach((step, at) => box.append(stepOf(step, { key: `${key}|${at}`, name, raw, opened })));
  return box;
}

function stepOf(step, { key, name, raw, opened }) {
  const box = el("div", "ev-step");
  box.dataset.kind = step.kind;
  const title = el("p", "ev-step-name", step.title_text);
  // A request writes its tool with its arguments, below.
  if (step.tool && step.kind !== "ask") title.append(" ", el("code", "", step.tool));
  box.append(title);
  const label = te("answers.region", { title: step.title_text, column: name });
  if (step.reasoning) box.append(reasoning(step.reasoning, key, name, opened));
  if (step.text) {
    const said = step.kind === "ask" || step.kind === "answer"; // the model's own words
    if (said && !raw) {
      const text = textBox("div", "ev-rich", "", `${key}|text`, label);
      text.append(renderMarkdown(step.text));
      box.append(text);
    } else {
      box.append(textBox(step.kind === "notice" ? "p" : "pre", "", step.text, `${key}|text`, label));
    }
  }
  const call = step.kind === "ask" ? `${step.tool}(${step.arguments ?? ""})` : step.arguments;
  if (call) box.append(textBox("pre", "", call, `${key}|call`, label));
  if (step.faults.length) {
    const fault = el("p", "ev-fault");
    fault.append(icon("cross"), te("result.fault", { rules: joinList(step.faults) }));
    box.append(fault);
  }
  return box;
}

function reasoning(text, key, name, opened) {
  const title = te("answers.reasoning");
  const box = el("details", "ev-reasoning");
  box.open = opened.has(key);
  const face = el("summary", "", title);
  face.dataset.focusKey = `${key}|reasoning`;
  box.append(face, textBox("div", "", text, `${key}|thought`, te("answers.region", { title, column: name })));
  box.addEventListener("toggle", () => (box.open ? opened.add(key) : opened.delete(key)));
  return box;
}

// ---------- the long texts ----------

function textBox(tag, className, text, key, label) {
  const box = el(tag, `ev-text ${className}`.trim(), text);
  box.dataset.focusKey = key;
  box.dataset.label = label;
  return box;
}

/** A text longer than its box is a named region, a stop of the keyboard; a short one is neither. */
function markLong(box) {
  const long = box.scrollHeight > box.clientHeight + 1;
  if (long === box.hasAttribute("tabindex")) return;
  const said = { tabindex: "0", role: "region", "aria-label": box.dataset.label };
  for (const [name, value] of Object.entries(said)) {
    if (long) box.setAttribute(name, value);
    else box.removeAttribute(name);
  }
}

// The width, the projection or an unfolded reasoning changes what fits.
// A box redrawn away is told once more (its size is then 0): let go, not kept for a whole run.
const sizes = new ResizeObserver((entries) => {
  for (const { target } of entries) {
    if (target.isConnected) markLong(target);
    else sizes.unobserve(target);
  }
});

/** To call once the block is in the page. */
export function watchTexts(root) {
  for (const box of root.querySelectorAll(".ev-text")) {
    markLong(box);
    sizes.observe(box);
  }
}
