// U7: one case of the page Évaluation: what it plays (readable before any run), then its tries side
// by side, each rule's verdict, and what they cost. Steps, differences, verdicts and sums are the
// server's (`GET /runs/{id}/side_by_side`); this module only draws them.
import { footprintNotes, footprintRows, footprintTable } from "./footprint-table.js";
import { joinList, numberFormat, t } from "./i18n.js";
import { icon } from "./icons.js";
import { el, promptText, sentence, statusMark, te, timeText, withCode } from "./evaluation-ui.js";

/** What the case plays: request, rules, the twelve bricks, tools, what is expected, the fault. */
export function caseSheet(found) {
  const sheet = el("div", "ev-what");
  const block = (title, ...nodes) => {
    const box = el("div");
    box.append(el("h3", "", title), ...nodes);
    sheet.append(box);
  };
  const request = [el("p", "ev-request", found.prompt)];
  if (found.history_count) request.push(el("p", "ev-soft", te("case.history", { count: found.history_count })));
  block(te("case.request"), ...request);
  const rules = el("ul", "ev-rules");
  for (const rule of found.rules) rules.append(el("li", "", rule));
  block(te("case.rules"), rules);
  block(te("case.bricks"), bricks(found), ...tools(found));
  block(te("case.expected"), withCode(el("p"), found.assertion_text), el("h3", "", te("case.defect")), withCode(el("p"), found.symptom_text));
  return sheet;
}

function bricks(found) {
  const list = el("ul", "ev-bricks");
  for (const brick of found.bricks) {
    const item = el("li", brick.on ? `is-on is-${brick.category}` : "", brick.label_text);
    item.dataset.brick = brick.id;
    // « allumée » is said to a screen reader, « éteinte » is written: never the colour alone.
    item.append(el("span", brick.on ? "sr-only" : "", te(brick.on ? "case.brick_on" : "case.brick_off")));
    list.append(item);
  }
  return list;
}

function tools(found) {
  if (!found.bricks.some((b) => b.id === "tools" && b.on)) return [];
  if (!found.tools) return [el("p", "ev-soft", te("case.tools_default"))];
  if (!found.tools.length) return [el("p", "ev-soft", te("case.tools_none"))];
  return [el("p", "ev-soft", te("case.tools", { tools: found.tools.join(", ") }))];
}

/** The tries of a case: `run`, its `result` there, `view` the tries side by side, `answers` their
 * whole texts (V13), above the table. */
export function triesBlock({ run, result, view, answers }) {
  const count = view.trials.length;
  const nodes = [el("h2", "", te("result.title", { count }))];
  const model = run.model?.label ?? te("settings.no_model");
  const prompt = promptText(run.system_prompt.is_default);
  nodes.push(el("p", "ev-soft", te("result.played", { time: timeText(run.started_at), model, prompt })));
  nodes.push(el("p", "ev-sum", summary(result)), answers);
  if (view.steps.some((row) => row.cells.some((cell) => cell?.differs))) nodes.push(el("p", "ev-soft", te("result.legend")));
  if (result.ignored_ids?.length) nodes.push(el("p", "ev-soft", te("result.ignored", { ids: result.ignored_ids.join(", ") })));
  const scroller = el("div", "ev-tries");
  scroller.tabIndex = 0;
  scroller.dataset.focusKey = "tries";
  scroller.setAttribute("role", "region");
  scroller.setAttribute("aria-label", te("result.region"));
  scroller.append(triesTable(view));
  nodes.push(scroller, ...cost(view));
  return nodes;
}

function summary(result) {
  const { successes: passed, ran } = result;
  if (!ran) return te("result.not_run", { reason: sentence(result.reason_text) });
  if (ran === 1) return te("result.single");
  if (passed === ran) return te("result.all_passed");
  if (!passed) return te("result.all_failed");
  return te("result.mixed", { count: passed, passed: String(passed), ran: String(ran) });
}

function triesTable(view) {
  const table = el("table", "ev-table");
  table.dataset.role = "tries";
  const head = table.createTHead().insertRow();
  head.append(el("td"));
  for (const trial of view.trials) {
    const cell = el("th");
    cell.scope = "col";
    cell.append(`${te("result.trial", { trial: String(trial.trial) })} `, statusMark(trial.status));
    if (trial.reason_text) cell.append(el("small", "", sentence(trial.reason_text)));
    head.append(cell);
  }
  const span = view.trials.length + 1;
  if (view.steps.length) group(table, span, te("result.did"), view.steps, stepRow);
  if (view.rules.length) group(table, span, te("result.verdicts"), view.rules, ruleRow);
  return table;
}

function group(table, span, title, rows, draw) {
  const body = el("tbody");
  const head = el("th", "", title);
  head.colSpan = span;
  head.scope = "rowgroup";
  const line = el("tr", "ev-section");
  line.append(head);
  body.append(line, ...rows.map(draw));
  table.append(body);
}

function rowOf(name, cells) {
  const row = el("tr");
  const head = el("th", "", name);
  head.scope = "row";
  row.append(head, ...cells);
  return row;
}

function stepRow(step) {
  return rowOf(
    te(`result.actor.${step.actor}`),
    step.cells.map((cell) => {
      if (!cell) return el("td", "ev-soft", te("result.not_played"));
      const node = el("td", cell.differs ? "is-differs" : "");
      if (cell.differs) {
        const mark = el("span", "ev-tag");
        mark.append(icon("flag"), te("result.differs"));
        node.append(mark);
      }
      node.append(el("span", cell.text === null ? "ev-soft" : "", cell.text ?? te("result.no_step")));
      if (cell.faults.length) {
        const fault = el("span", "ev-fault");
        fault.append(icon("cross"), te("result.fault", { rules: joinList(cell.faults) }));
        node.append(fault);
      }
      return node;
    })
  );
}

function ruleRow(rule) {
  return rowOf(
    rule.text,
    rule.cells.map((cell) => {
      if (!cell) return el("td", "ev-soft", te("result.not_played"));
      const node = el("td");
      node.append(statusMark(cell.passed ? "passed" : "failed", te(cell.passed ? "result.kept" : "result.broken")));
      if (!cell.passed) node.append(el("small", "", sentence(cell.reason_text)));
      return node;
    })
  );
}

// U5's table: a column per try, then the whole. A try with no call has no measure: « non mesuré ».
function cost(view) {
  if (!view.total) return [];
  const columns = view.trials.map((trial) => ({ label: te("result.trial", { trial: String(trial.trial) }) }));
  const measures = view.trials.map((trial) => trial.measure ?? {});
  if (view.trials.length > 1) {
    columns.push({ label: te("result.total") });
    measures.push(view.total);
  }
  const box = el("div", "ev-cost");
  const rows = footprintRows(measures).filter((row) => row.kind !== "water" || row.values.some(Boolean));
  const label = te("result.cost");
  box.append(el("h3", "", label), footprintTable({ columns, rows, label }));
  const notes = footprintNotes(view.trials.map((trial) => trial.measure).filter(Boolean));
  if (view.total.mixed) notes.push(t("common.footprint.mixed"));
  for (const note of new Set(notes)) box.append(el("p", "ev-soft", note));
  return [box];
}

/** pass@k and pass^k, folded: nothing for a single try. */
export function reliability(result) {
  if (result.k !== 3 || !result.ran) return null;
  const k = numberFormat().format(result.k);
  const said = (value) => te(value === true ? "result.yes" : value === false ? "result.no" : "result.undecided");
  const box = fold("reliability", te("result.reliability", { k }));
  box.append(
    el("p", "", te("result.pass_at", { k, value: said(result.pass_at_k) })),
    el("p", "", te("result.pass_pow", { k, value: said(result.pass_pow_k) }))
  );
  return box;
}

export function fold(name, title) {
  const box = el("details", "ev-fold");
  box.dataset.fold = name;
  const face = el("summary", "", title);
  face.dataset.focusKey = `fold:${name}`;
  box.append(face);
  return box;
}

/** The journal of each try, as `/trace` reads it; `traces`: one body per try, null when gone. */
export function journals(view, traces) {
  return view.trials.map((trial, at) => {
    const box = el("div", "ev-journal");
    box.append(el("h3", "", te("result.trial", { trial: String(trial.trial) })));
    const items = traces[at]?.items ?? [];
    if (!items.length) {
      box.append(el("p", "ev-soft", trial.has_trace ? te("result.journal_gone") : te("result.not_played")));
      return box;
    }
    const list = el("ol");
    for (const item of items) {
      const line = el("li", item.fault ? "is-fault" : "", item.text);
      if (item.fault) line.append(" ", el("strong", "", te("result.journal_fault")));
      list.append(line);
    }
    box.append(list);
    return box;
  });
}
