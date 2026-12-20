// Lot C (C3, H-06, I-18, decision 13 b): the Atelier Harnais's stage in projection mode. At
// 1280 × 720 four panes side by side leave the conversation a strip; in projection the page
// puts two panes « on stage », side by side: the Vue humain and a second one (Contexte LLM by
// default, the module's own pane if it names one: `stage_pane` in scenarios.yaml, Orchestration
// for « Skills et hooks »). The other two wait in a strip under the stage, a button each; a
// click puts that pane on stage in place of the second, which goes to the strip. « 4 volets »,
// in the projection banner, goes back to the four panes (a toggle, `aria-pressed`). The bricks
// column stays, the formateur switching bricks during the demo.
//
// Display state only, like the panes' layout: remembered by the browser
// (`harness_lab.stage`), left by « Réinitialiser » and by a reload. A choice of the formateur
// outranks the module's default until the module changes (a scenario of another module; a
// transverse scenario, with no module, keeps it).
//
// The page drives it: `render()` after each of its renders and at each change of the
// projection mode, `renderStrip()` when the links change (a pane off stage holding an element
// linked to the selection says « · lié », as the chips do), `bring(id)` when the page reveals
// a pane (a step opened in Orchestration, the comparison in Contexte LLM).
//
// The layout it writes: `body.stage-mode` while the stage is shown, `data-stage-slot` 1 or 2 on
// the two panes on stage, `.is-offstage` on the others; the rules are app.css's. A pane put on
// stage while hidden by « — » is shown (`unhide`), the way a gesture that reveals a pane does.

import { t } from "./i18n.js";
import { projectionOn } from "./site-nav.js";

const STORAGE_KEY = "harness_lab.stage";
const FIRST = "human";
const SECONDS = ["ctx", "orch", "schema"];
const DEFAULT_SECOND = "ctx";

// The stored state, `{four, second, module}`; anything unreadable gives the defaults.
function read() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    if (saved && typeof saved === "object") {
      return {
        four: saved.four === true,
        second: SECONDS.includes(saved.second) ? saved.second : null,
        module: typeof saved.module === "string" ? saved.module : null,
      };
    }
  } catch {
    // No storage or a corrupt value: the defaults.
  }
  return { four: false, second: null, module: null };
}

// options: { layout, strip, fourButton, labels: {id: title}, subtitles: {id: subtitle},
//            module(): { key, stage_pane } | null (the active scenario's module, null when none
//            or unknown), linked(id) → bool, onChange() (the page re-renders),
//            unhide(ids) (shows the panes of `ids` hidden by « — »: a pane on stage is shown) }
export function createStage({ layout, strip, fourButton, labels, subtitles, module, linked, onChange, unhide = () => {} }) {
  const state = read();
  let stripKey = null;

  function save() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
      // No storage: the choice holds until the page is reloaded.
    }
  }

  const active = () => projectionOn() && !state.four;

  // The second pane: the formateur's choice in this module, else the module's default. With no
  // module (no scenario, a transverse one, the programme not read yet) the choice stays; a
  // choice made with none belongs to the first module that comes; only a move between two
  // different modules drops it.
  function second() {
    const current = module();
    if (current && state.second && state.module !== current.key) {
      if (state.module === null) {
        state.module = current.key; // made with no module: this one's now
      } else {
        state.second = null; // another module: its own default
        state.module = null;
      }
      save();
    }
    if (state.second) return state.second;
    return SECONDS.includes(current?.stage_pane) ? current.stage_pane : DEFAULT_SECOND;
  }

  const onStage = () => [FIRST, second()];
  const offStage = () => SECONDS.filter((id) => id !== second());

  // Puts `id` on stage in place of the second pane; nothing to do outside the stage or for a
  // pane already there. `quiet`: the caller renders itself.
  function bring(id, { quiet = false } = {}) {
    if (!active() || !SECONDS.includes(id) || id === second()) return false;
    state.second = id;
    state.module = module()?.key ?? null;
    save();
    if (!quiet) onChange();
    return true;
  }

  function toggleFour() {
    state.four = !state.four;
    save();
    onChange();
  }

  function renderStrip() {
    if (!active()) {
      stripKey = null;
      strip.replaceChildren();
      strip.hidden = true;
      return;
    }
    const items = offStage().map((id) => ({ id, linked: Boolean(linked(id)) }));
    const key = JSON.stringify(items);
    if (key === stripKey) return; // rebuilt only when it changes (called on each hover)
    stripKey = key;
    // The focus stays on the strip when its button is rebuilt (a click puts another one here).
    const focusedIndex = [...strip.children].indexOf(document.activeElement);
    strip.replaceChildren();
    strip.hidden = false;
    strip.setAttribute("aria-label", t("main.c3_ui.strip_label"));
    for (const { id, linked: isLinked } of items) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "stage-strip-item";
      button.dataset.pane = id;
      const step = document.createElement("span");
      step.className = "pane-step";
      step.setAttribute("aria-hidden", "true");
      step.textContent = String(["human", "ctx", "orch", "schema"].indexOf(id) + 1);
      const title = document.createElement("span");
      title.className = "stage-strip-title";
      title.textContent = labels[id];
      const sub = document.createElement("span");
      sub.className = "stage-strip-sub";
      sub.textContent = subtitles[id];
      const arrow = document.createElement("span");
      arrow.className = "stage-strip-arrow";
      arrow.setAttribute("aria-hidden", "true");
      arrow.textContent = "▴";
      button.append(step, title);
      if (isLinked) {
        button.classList.add("is-linked");
        const mark = document.createElement("span");
        mark.className = "stage-strip-linked";
        mark.textContent = `· ${t("common.panes.linked")}`;
        button.append(mark);
      }
      button.append(sub, arrow);
      button.title = t("main.c3_ui.bring", { pane: labels[id] });
      button.addEventListener("click", () => bring(id));
      strip.append(button);
    }
    if (focusedIndex >= 0) strip.children[Math.min(focusedIndex, strip.children.length - 1)]?.focus();
  }

  function render() {
    const on = active();
    document.body.classList.toggle("stage-mode", on);
    fourButton.setAttribute("aria-pressed", String(state.four));
    const staged = on ? onStage() : [];
    // A pane hidden by « — » (the « 4 volets » layout) is shown once on stage: « — » is not
    // offered there, and its chip « + Nom » would offer a pane already shown.
    if (staged.length) unhide(staged);
    for (const id of [FIRST, ...SECONDS]) {
      const pane = layout.querySelector(`.pane[data-pane="${id}"]`);
      if (!pane) continue;
      const slot = staged.indexOf(id);
      if (slot >= 0) pane.dataset.stageSlot = String(slot + 1);
      else delete pane.dataset.stageSlot;
      pane.classList.toggle("is-offstage", on && slot < 0);
    }
    renderStrip();
  }

  fourButton.addEventListener("click", toggleFour);

  return {
    get active() {
      return active();
    },
    get four() {
      return state.four;
    },
    onStage,
    offStage,
    bring,
    render,
    renderStrip,
  };
}
