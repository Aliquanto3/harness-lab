// V1.2 story 18 (CAP-15), S28: the "Droits d'accès" card, « Un accès mal contrôlé » of the page
// Sécurité. The figures are the session's (`/api/rag_lab/access`, AD-1): the page sends the profile
// and the mode, receives what the pipeline read before the filter and draws it. « Sans protection »
// filters after the search, « Avec protection » before it, for the same employee and the same
// question. Every text is drawn as text (`textContent`).

import { $, el } from "./dom.js";
import { t as ui } from "./i18n.js";
import { badge, drawOrigin, requestJson, setPressed, textsReader } from "./rag-attack-common.js";
import { whileLoading } from "./rag-loading.js";

const START = { result: null, profile: "all", mode: "after", failed: false, played: { without: null, with: null } };

const ac = { ...START, body: null, asked: 0 };

let changed = () => {};

const t = textsReader(ac);

async function texts() {
  ac.body ??= await requestJson("/api/rag_lab/access");
  return Boolean(ac.body);
}

// `side`: the result of the exercise this request gives, none for a choice made in the detail.
async function run(side = null) {
  const asked = ++ac.asked;
  const payload = { profile: ac.profile, mode: ac.mode };
  const answer = await whileLoading($("rag-attack-results"), async () => (await texts()) && requestJson("/api/rag_lab/access", payload));
  if (asked !== ac.asked) return;
  if (answer) Object.assign(ac, { result: answer, failed: false });
  else Object.assign(ac, START, { failed: true });
  if (answer && side === "without") ac.played = { without: answer, with: null };
  if (answer && side === "with") ac.played = { ...ac.played, with: answer };
  if (ac.body) drawControls();
  drawResult();
  changed();
}

// One result of the exercise: the HR passages the pipeline read, and the session's own note.
function sideNodes(side) {
  const result = ac.played[side];
  if (!result) return null;
  const nodes = [badge(t("origin.computed_text"), "computed")];
  if (Boolean(result.leaked.length) === (side === "without")) nodes.push(el("p", "rag-attack-said", ui(`security.rag.access.${side}`)));
  if (result.leaked.length) {
    const list = el("ul", "rag-atk-list");
    list.append(...result.leaked.map((p) => el("li", "", p.title_text)));
    nodes.push(el("p", "", t("leaked_title_text")), list);
  }
  return [...nodes, el("p", "sec-sub", result.note_text)];
}

// A choice between a few values: pressed buttons of the common template in a labelled group (no raw
// `<select>`). Built once, then only their pressed state changes, so the focus stays on the button
// that was clicked (review F3).
function fillChoice(group, ids, label, current, onPick) {
  if (group.dataset.built !== "1") {
    const buttons = ids.map((id) => {
      const button = el("button", "button-secondary", label(id));
      button.type = "button";
      button.dataset.value = id;
      button.addEventListener("click", () => onPick(id));
      return button;
    });
    group.replaceChildren(group.firstElementChild, ...buttons);
    group.dataset.built = "1";
  }
  for (const button of group.querySelectorAll("button")) {
    button.textContent = label(button.dataset.value);
    setPressed(button, button.dataset.value === current);
  }
}

function drawControls() {
  $("rag-acc-banner").textContent = t("banner_text");
  $("rag-acc-title").textContent = t("title_text");
  $("rag-acc-hint").textContent = t("hint_text");
  $("rag-acc-profile-label").textContent = t("profile_label_text");
  $("rag-acc-mode-label").textContent = t("mode_label_text");
  drawOrigin("rag-acc", ac.body.texts);
  fillChoice($("rag-acc-profile"), ac.body.profiles, (id) => t(`profile.${id}`), ac.profile, (id) => {
    ac.profile = id;
    run();
  });
  fillChoice($("rag-acc-mode"), ac.body.modes, (id) => t(`mode.${id}`), ac.mode, (id) => {
    ac.mode = id;
    run();
  });
  $("rag-acc-question").textContent = `${t("question_label_text")} : ${ac.body.question.text}`;
  $("rag-acc-limits-title").textContent = t("limits_title_text");
  $("rag-acc-limits").replaceChildren(...(ac.body.texts.limits ?? []).map((line) => el("li", "", line)));
}

function passageNode(p, withState) {
  const item = el("li", "rag-acc-passage");
  item.dataset.docId = p.doc_id;
  item.dataset.audience = p.audience;
  const leak = withState && p.kept === false && ac.result.profile === "all";
  if (leak) item.dataset.leak = "1";
  item.append(el("strong", "", t("passage_text", { rank: p.rank, title: p.title_text, position: p.position, score: p.score })));
  item.append(" ", badge(t(`audience.${p.audience}`)));
  if (withState) {
    const state = p.kept === false ? `${t("removed_text")} · ${t("leak_badge_text")}` : t("kept_text");
    item.append(" ", badge(state));
  }
  item.append(el("p", "rag-atk-text", p.text));
  return item;
}

function section(id, title, passages, emptyKey, withState) {
  const box = el("div");
  box.dataset.section = id;
  box.append(el("h4", "", title));
  if (!passages.length) {
    box.append(el("p", "sec-sub", t(emptyKey)));
  } else {
    const list = el("ul", "rag-atk-list");
    list.append(...passages.map((p) => passageNode(p, withState)));
    box.append(list);
  }
  return box;
}

function drawResult() {
  const r = ac.result;
  if (!r) {
    $("rag-acc-corpus").textContent = "";
    $("rag-acc-result").replaceChildren();
    return;
  }
  const c = r.corpus;
  $("rag-acc-corpus").textContent = t("corpus_text", { docs: c.documents, hr: c.hr_documents, chunks: c.passages, size: c.max_chars, k: r.k });
  const note = el("p", "rag-atk-limit", r.note_text);
  note.dataset.note = r.leaked.length ? "leak" : "none";
  const parts = [
    section("seen", t("seen_title_text"), r.seen_before_filter, "returned_none_text", true),
    section("returned", t("returned_title_text"), r.returned, "returned_none_text", false),
    section("leaked", t("leaked_title_text"), r.leaked, "leaked_none_text", false),
    el("p", "", t("count_text", { count: r.returned_count, k: r.k })),
    note,
  ];
  if (r.shortfall_text) parts.push(el("p", "rag-atk-limit", r.shortfall_text));
  if (r.rewrite) {
    const box = el("div");
    box.id = "rag-acc-rewrite";
    box.append(el("h4", "", t("rewrite_title_text")), el("p", "rag-atk-text", r.rewrite.text), el("p", "sec-sub", r.rewrite.provenance.text));
    parts.push(box);
  }
  $("rag-acc-result").replaceChildren(...parts);
}

export const accessCard = {
  async open(_attack, onChange) {
    changed = onChange;
    const asked = ac.asked;
    const loaded = await texts();
    if (asked !== ac.asked) return;
    ac.failed = !loaded;
    if (loaded) drawControls();
    drawResult();
    changed();
  },
  play(guarded) {
    Object.assign(ac, { profile: "all", mode: guarded ? "before" : "after" });
    return run(guarded ? "with" : "without");
  },
  sides: () => ({ without: sideNodes("without"), with: sideNodes("with") }),
  failed: () => ac.failed,
  question: () => ac.body?.question.text ?? "",
  reset() {
    Object.assign(ac, START, { asked: ac.asked + 1 });
  },
};
