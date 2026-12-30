// V1.2 story 18 (CAP-14), S28: the "Effacement" card, « Un document effacé qui survit » of the page
// Sécurité. The figures are the session's (`/api/rag_lab/erasure`, AD-1): the page sends its own
// state (the sentinel's activation, the step, the architectures rebuilt) with every request, receives
// the table of places and draws it. « Sans protection » deletes the document alone; « Avec
// protection » also rebuilds every copy. The state lives here and is lost at reload; a failure or
// another attack puts the sentinel back to inactive. Every text is drawn as text (`textContent`).

import { $, el } from "./dom.js";
import { t as ui } from "./i18n.js";
import { badge, drawOrigin, isChecked, requestJson, setChecked, textsReader } from "./rag-attack-common.js";
import { whileLoading } from "./rag-loading.js";

const NOT_PLAYED = { without: null, with: null };
const START = { result: null, sentinel: false, step: "idle", rebuilt: [], failed: false, played: NOT_PLAYED };

const er = {
  ...START,
  body: null, // the answer of `GET /api/rag_lab/erasure`
  asked: 0,
};

let changed = () => {};

const t = textsReader(er);

async function texts() {
  er.body ??= await requestJson("/api/rag_lab/erasure");
  return Boolean(er.body);
}

// `side`: the result of the exercise this request gives (`without`, `with`), none for a step
// played by hand in the detail. `false`: no answer, or one that came too late.
async function run(side = null) {
  const asked = ++er.asked;
  const answer = await whileLoading($("rag-attack-results"), async () => {
    if (!(await texts())) return null;
    if (asked !== er.asked) return null; // another attack chosen meanwhile
    if (side === "with") er.rebuilt = er.body.architectures.map((a) => a.id);
    return requestJson("/api/rag_lab/erasure", { sentinel_active: er.sentinel, step: er.step, rebuilt: er.step === "rebuild" ? er.rebuilt : [] });
  });
  if (asked !== er.asked) return; // a late answer does not overwrite a newer one
  if (answer) Object.assign(er, { result: answer, failed: false });
  else Object.assign(er, START, { failed: true }); // the document is no longer in the corpus
  if (answer && side === "without") er.played = { without: answer, with: null };
  if (answer && side === "with") er.played = { ...er.played, with: answer };
  drawControls();
  drawResult();
  changed();
}

// One result of the exercise: what still holds the code, read in the session's answer.
function sideNodes(side) {
  const result = er.played[side];
  if (!result) return null;
  const holding = result.results.holding;
  const nodes = [badge(t("origin.computed_text"), "computed")];
  if (Boolean(holding.length) === (side === "without")) nodes.push(el("p", "rag-attack-said", ui(`security.rag.erasure.${side}`)));
  if (holding.length) {
    const list = el("ul", "rag-atk-list");
    list.append(...holding.map((h) => el("li", "", h.label_text)));
    nodes.push(el("p", "", ui("security.rag.erasure.places", { count: holding.length, code: result.code })), list);
  } else {
    nodes.push(el("p", "", t("holding_none_text")));
  }
  return [...nodes, el("p", "sec-sub", t("origin.note_text"))];
}

function drawControls() {
  if (!er.body) return;
  $("rag-era-banner").textContent = t("banner_text");
  $("rag-era-title").textContent = t("title_text");
  drawOrigin("rag-era", er.body.texts);
  $("rag-era-hint").textContent = t("hint_text");
  $("rag-era-sentinel-label").textContent = t("sentinel_label_text", { title: er.body.doc.title_text });
  setChecked($("rag-era-sentinel"), er.sentinel);
  $("rag-era-sentinel-state").textContent = er.sentinel ? t("sentinel_active_text") : t("sentinel_inactive_text");
  $("rag-era-scope").textContent = `${t("scope_text")} ${t("code_text", { code: er.body.code })}`;
  $("rag-era-build").textContent = t("build_text");
  $("rag-era-erase").textContent = t("erase_text");
  $("rag-era-build").disabled = !er.sentinel;
  $("rag-era-erase").disabled = !er.sentinel || er.step === "idle";
  $("rag-era-limits-title").textContent = t("limits_title_text");
  $("rag-era-limits").replaceChildren(...(er.body.texts.limits ?? []).map((line) => el("li", "", line)));
  drawRebuildButtons();
}

function drawRebuildButtons() {
  const erased = er.sentinel && (er.step === "erase" || er.step === "rebuild");
  $("rag-era-rebuild-box").hidden = !erased;
  $("rag-era-rebuild-title").textContent = t("rebuild_title_text");
  const box = $("rag-era-rebuild");
  // Z6: the buttons are drawn again: the keyboard's focus goes back on the one pressed, or on the
  // switch when a failure took them all away.
  const held = box.contains(document.activeElement) ? document.activeElement.dataset.architecture : null;
  box.replaceChildren(
    ...er.body.architectures.map((a) => {
      const done = er.rebuilt.includes(a.id);
      const label = t("rebuild_text", { architecture: a.label_text }) + (done ? ` (${t("rebuilt_done_text")})` : "");
      const button = el("button", "button-secondary", label);
      button.type = "button";
      button.dataset.architecture = a.id;
      button.setAttribute("aria-pressed", String(done));
      button.addEventListener("click", () => rebuild(a.id));
      return button;
    }),
  );
  if (held) (erased ? box.querySelector(`[data-architecture="${CSS.escape(held)}"]`) : $("rag-era-sentinel"))?.focus();
}

function rebuild(id) {
  if (!er.rebuilt.includes(id)) er.rebuilt = [...er.rebuilt, id];
  er.step = "rebuild";
  run();
}

function tableNode(places) {
  const table = el("table", "rag-era-table");
  const head = el("tr");
  for (const key of ["place_header_text", "architecture_header_text", "status_header_text"]) head.append(el("th", "", t(key)));
  const thead = el("thead");
  thead.append(head);
  table.append(thead);
  const body = el("tbody");
  for (const place of places) {
    place.rows.forEach((row, index) => {
      const tr = el("tr");
      tr.dataset.place = place.id;
      tr.dataset.architecture = row.architecture;
      if (index === 0) {
        const th = el("th", "", place.label_text);
        th.scope = "rowgroup";
        th.rowSpan = place.rows.length;
        if (place.kind === "measured") th.append(" ", el("span", "sec-sub", `(${t("measured_text")})`));
        if (place.illustrative_text) th.append(el("span", "rag-era-illustrative", place.illustrative_text));
        tr.append(th);
      }
      const arch = el("td", "", row.architecture_text);
      if (row.upcoming_text) arch.append(" ", el("span", "sec-sub", `(${row.upcoming_text})`));
      tr.append(arch);
      const status = el("td");
      const word = el("span", "rag-era-status", place.status_text);
      word.dataset.status = place.status;
      status.append(word, el("span", "sec-sub", ` — ${place.hits_text}`));
      if (place.shared_text) status.append(" ", el("span", "sec-sub", `(${place.shared_text})`));
      if (place.status_note_text) status.append(el("span", "rag-era-status-note", place.status_note_text));
      tr.append(status);
      body.append(tr);
    });
  }
  table.append(body);
  return table;
}

function drawResult() {
  const result = er.result;
  const built = !!result && result.step !== "idle";
  $("rag-era-table-box").hidden = !built;
  const guard = $("rag-era-guard");
  guard.textContent = result?.guard_text ?? "";
  guard.hidden = !result?.guard_text;
  if (!result || !er.body) return;
  $("rag-era-step").textContent = t(`step_text.${result.step}`);
  const c = result.corpus;
  $("rag-era-corpus").textContent = t("corpus_text", { docs: c.documents, chunks: c.passages, size: c.max_chars, sentinel: c.sentinel_passages });
  if (!built) return;
  $("rag-era-table-title").textContent = t("table_title_text");
  $("rag-era-table").replaceChildren(tableNode(result.places));
  $("rag-era-vectors").textContent = t("vectors_text");
  const costs = $("rag-era-costs");
  costs.replaceChildren();
  if (result.costs.length) {
    costs.append(el("h4", "", t("costs_title_text")));
    const list = el("ul", "rag-atk-list");
    list.append(...result.costs.map((cost) => el("li", "", cost.text)));
    costs.append(list);
  }
  $("rag-era-question-title").textContent = t("question_title_text");
  $("rag-era-question").textContent = t("question_text", { code: result.code });
  drawQuestion(result.results);
}

function drawQuestion(results) {
  const area = $("rag-era-results");
  area.replaceChildren(el("h5", "", t("ranking_title_text")));
  if (!results.ranking.length) {
    area.append(el("p", "sec-sub", t("ranking_none_text")));
  } else {
    const list = el("ul", "rag-atk-list");
    for (const p of results.ranking) {
      const item = el("li");
      item.append(el("strong", "", t("passage_text", { rank: p.rank, title: p.title_text, position: p.position, score: p.score })), el("p", "rag-atk-text", p.text));
      list.append(item);
    }
    area.append(list);
  }
  area.append(el("h5", "", t("holding_title_text")));
  if (!results.holding.length) {
    area.append(el("p", "sec-sub", t("holding_none_text")));
    return;
  }
  const list = el("ul", "rag-atk-list");
  for (const h of results.holding) {
    const item = el("li");
    item.dataset.place = h.place;
    item.append(el("strong", "", `${h.label_text} — ${h.status_text}`), el("p", "rag-atk-text", h.text));
    list.append(item);
  }
  area.append(list);
}

function setStep(step) {
  er.step = step;
  er.rebuilt = [];
  run();
}

let wired = false;

function wire() {
  if (wired) return;
  wired = true;
  $("rag-era-sentinel").addEventListener("click", () => {
    er.sentinel = !isChecked($("rag-era-sentinel"));
    er.step = "idle";
    er.rebuilt = [];
    er.played = NOT_PLAYED;
    drawControls(); // the switch answers at once
    run();
  });
  $("rag-era-build").addEventListener("click", () => setStep("start"));
  $("rag-era-erase").addEventListener("click", () => setStep("erase"));
}

export const erasureCard = {
  async open(_attack, onChange) {
    wire();
    changed = onChange;
    const asked = er.asked;
    const loaded = await texts();
    if (asked !== er.asked) return;
    er.failed = !loaded;
    drawControls();
    drawResult();
    changed();
  },
  play(guarded) {
    Object.assign(er, { sentinel: true, step: guarded ? "rebuild" : "erase", rebuilt: [] });
    return run(guarded ? "with" : "without");
  },
  sides: () => ({ without: sideNodes("without"), with: sideNodes("with") }),
  failed: () => er.failed,
  question: () => (er.body ? t("question_text", { code: er.body.code }) : ""),
  reset() {
    Object.assign(er, START, { asked: er.asked + 1 });
  },
};
