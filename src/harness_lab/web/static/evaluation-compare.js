// U7: two runs of the page Évaluation, case by case: fixed, regressed, unchanged, not run. The
// classes are the server's (`GET /compare`).
import { icon } from "./icons.js";
import { button, el, link, promptText, statusMark, te, timeText } from "./evaluation-ui.js";

const EFFECTS = { fixed: "check", regressed: "warn" };

/** The pair compared unless the trainer picks another: the last run, and the last one before it
 * that played the same cases (else the one before). `runs`: the finished ones, the oldest first;
 * `casesOf(run)`: a key of the cases it played. */
export function defaultPair(runs, casesOf) {
  const after = runs[runs.length - 1];
  const earlier = runs.slice(0, -1);
  const same = earlier.filter((run) => casesOf(run) === casesOf(after));
  return { before: (same[same.length - 1] ?? earlier[earlier.length - 1]).run_id, after: after.run_id };
}

/** `runs`: the finished ones; `pick`: {before, after}; `comparison`: the server's body, null while
 * read, "same" for one run twice; `opened`: V13, the case whose answers are read, `answers` its
 * block; `onOpen(id)`: a case clicked. */
export function comparisonBlock({ runs, pick, comparison, onPick, opened, answers, onOpen }) {
  const title = el("h2", "", te("compare.title"));
  title.id = "ev-compare-title";
  if (runs.length < 2) return [title, el("p", "", te("compare.need_two")), ...changeLinks(), el("p", "ev-soft", te("compare.bricks_note"))];
  const byId = new Map(runs.map((run) => [run.run_id, run]));
  const nodes = [title, pickers(runs, pick, onPick)];
  if (comparison === "same") nodes.push(el("p", "", te("compare.same_run")));
  else if (comparison) nodes.push(...result(comparison, byId.get(comparison.a), byId.get(comparison.b), { opened, answers, onOpen }));
  nodes.push(...changeLinks(), el("p", "ev-soft", te("compare.bricks_note")));
  return nodes;
}

function changeLinks() {
  const line = el("p", "ev-links");
  line.append(link(te("settings.change_model"), "/?open=model"), link(te("settings.change_prompt"), "/?open=system_prompt"));
  return [line];
}

function pickers(runs, pick, onPick) {
  const box = el("div", "ev-picks");
  for (const side of ["before", "after"]) {
    const label = el("label", "", te(`compare.${side}`));
    const select = el("select");
    select.dataset.focusKey = `pick:${side}`;
    for (const run of runs) {
      const option = el("option", "", runText(run));
      option.value = run.run_id;
      select.append(option);
    }
    select.value = pick[side];
    select.addEventListener("change", () => onPick(side, select.value));
    label.append(select);
    box.append(label);
  }
  return box;
}

const modelOf = (run) => run.model_label ?? te("settings.no_model");

function runText(run) {
  return te("compare.run", {
    time: timeText(run.started_at),
    model: modelOf(run),
    prompt: promptText(run.system_prompt_is_default),
    scope: te(run.scope === "suite" ? "compare.scope_suite" : "compare.scope_case"),
    end: ["cancelled", "budget", "error"].includes(run.status) ? te(`compare.end.${run.status}`) : "",
  });
}

function headline(rows) {
  const count = (change) => rows.filter((row) => row.change === change).length;
  if (rows.every((row) => row.change === "not_run")) return te("compare.nothing_common");
  const parts = ["fixed", "regressed"].filter(count).map((change) => te(`compare.${change}`, { count: count(change) }));
  return parts.length ? parts.join(", ") : te("compare.nothing");
}

function whatChanged(comparison) {
  if (comparison.control) return te("compare.control");
  return te(comparison.differs.length > 1 ? "compare.diff_both" : `compare.diff_${comparison.differs[0]}`);
}

function pairBox(answers) {
  const box = el("div", "ev-pair");
  box.id = "ev-pair";
  box.append(answers);
  return box;
}

/** V13: which try of a side is read, when its run has several. */
export function tryPicker(side, trials, chosen, onTry) {
  const select = el("select");
  select.dataset.focusKey = `try:${side}`;
  select.setAttribute("aria-label", te("answers.pick", { side: te(`compare.${side}`) }));
  for (const { trial, status } of trials) {
    const option = el("option", "", te("answers.option", { trial: String(trial), status: te(`status.${status}`) }));
    option.value = String(trial);
    select.append(option);
  }
  select.value = String(chosen);
  select.addEventListener("change", () => onTry(Number(select.value)));
  return select;
}

function result(comparison, before, after, { opened, answers, onOpen }) {
  const table = el("table", "ev-table");
  table.dataset.role = "comparison";
  const head = table.createTHead().insertRow();
  const column = (text, detail) => {
    const cell = el("th", "", text);
    cell.scope = "col";
    if (detail) cell.append(el("small", "", detail));
    head.append(cell);
  };
  column(te("compare.col_case"));
  for (const run of [before, after]) {
    const detail = te("compare.column_detail", { model: modelOf(run), prompt: promptText(run.system_prompt_is_default) });
    column(te("compare.column", { time: timeText(run.started_at) }), detail);
  }
  column(te("compare.col_effect"));
  const body = table.createTBody();
  for (const line of comparison.rows) {
    const row = body.insertRow();
    row.dataset.caseId = line.case_id;
    row.dataset.change = line.change;
    const name = el("th");
    name.scope = "row";
    const open = button("ev-link", line.title_text, `open:${line.case_id}`, () => onOpen(line.case_id));
    const shown = opened === line.case_id;
    open.setAttribute("aria-expanded", String(shown));
    if (shown) open.setAttribute("aria-controls", "ev-pair");
    name.append(open);
    row.append(name);
    for (const [status, tries] of [[line.a, line.a_tries], [line.b, line.b_tries]]) {
      const cell = row.insertCell();
      cell.append(statusMark(status ?? "not_run"));
      if (tries && (line.uneven || tries.k > 1)) cell.append(el("small", "", te("compare.tries", tries)));
    }
    const effect = el("span", EFFECTS[line.change] ? "ev-effect" : "ev-soft");
    if (EFFECTS[line.change]) effect.append(icon(EFFECTS[line.change]));
    effect.append(te(`compare.change.${line.change}`));
    const last = row.insertCell();
    last.append(effect);
    if (line.uneven) last.append(el("small", "", te("compare.uneven")));
  }
  const scroller = el("div", "ev-tries");
  scroller.tabIndex = 0;
  scroller.dataset.focusKey = "comparison";
  scroller.setAttribute("role", "region");
  scroller.setAttribute("aria-label", te("compare.title"));
  scroller.append(table);
  const uneven = comparison.rows.filter((line) => line.uneven).length;
  return [
    el("p", "ev-big", headline(comparison.rows)),
    ...(uneven ? [el("p", "ev-note", te("compare.uneven_note", { count: uneven }))] : []),
    el("p", "", whatChanged(comparison)),
    el("p", "ev-soft", te("compare.open_hint")),
    scroller,
    ...(comparison.rows.some((line) => line.case_id === opened) ? [pairBox(answers)] : []),
    el("p", "ev-soft", te("compare.caution")),
  ];
}
