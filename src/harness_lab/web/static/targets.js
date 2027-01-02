// L4 (reused by L6 and M2): the choice of the model a part of the harness runs on. The session
// gives the rows (`target_choices`: id, label, hosting, availability, reason, price) and the
// chosen one (AD-1); this is the model menu of `model-menu.js`, every row listed, the ones that
// cannot be taken greyed with their reason. A cloud model's warning is confirmed in the page.
import { onDetailChange } from "./detail-drawer.js";
import { t } from "./i18n.js";
import { createModelMenu } from "./model-menu.js";

const pickers = new Map(); // by id: the drawer is redrawn, its button and its menu stay

// « Same model » first, whatever it runs on; then by where the model runs.
const GROUPS = [
  { id: "same", icon: "users", label: () => t("main.subagent.model.group_default") },
  { id: "local", icon: "monitor", label: () => t("main.model.menu.group_local") },
  { id: "network", icon: "globe", label: () => t("main.model.menu.group_network") },
];

const folded = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLocaleLowerCase();

function targetEntry(row) {
  const name = row.label_text;
  return {
    value: row.target_id,
    name,
    detail: row.price_text ?? "",
    search: folded(name),
    initial: (name.match(/[\p{L}\p{N}]/u) ?? ["?"])[0].toLocaleUpperCase(),
    logo: null,
    title: "",
    group: row.target_id === "active" ? "same" : row.hosting === "network" ? "network" : "local",
    usable: row.available,
    reason: row.reason_text ?? "",
  };
}

function create(id, options) {
  const node = document.createElement("div");
  node.className = "target-picker";
  const caption = document.createElement("p");
  caption.className = "target-picker-label";
  caption.id = `${id}-caption`;
  const button = document.createElement("button");
  button.type = "button";
  button.id = `${id}-button`;
  button.className = "target-picker-button";
  button.dataset.focusKey = id;
  const value = document.createElement("span");
  value.className = "target-picker-value";
  const caret = document.createElement("span");
  caret.setAttribute("aria-hidden", "true");
  caret.textContent = "▾";
  button.append(value, caret);
  const line = document.createElement("div");
  line.className = "target-picker-line";
  line.append(button);
  node.append(caption, line);
  const panel = document.createElement("div");
  panel.className = "model-menu";
  panel.id = `${id}-menu`;
  panel.popover = "manual";
  document.body.append(panel);

  const picker = { node, caption, button, value, menu: null, options }; // read as the menu is built
  const row = (target) => picker.options.choices.find((one) => one.target_id === target);
  const pick = (entry) => picker.options.onPick(row(entry.value));
  picker.menu = createModelMenu({
    button,
    panel,
    id: `${id}-menu`,
    words: {
      pickerLabel: () => picker.options.label,
      notLoaded: (model, reason) => picker.options.notChosen(model, reason),
    },
    manage: false,
    listed: () => true,
    groups: GROUPS,
    read: () => ({
      entries: picker.options.choices.map(targetEntry),
      active: picker.options.targetId,
      blocked: picker.options.blocked(),
      title: picker.options.label,
    }),
    onOpen: () => picker.options.onOpen?.(),
    onPick: pick,
    // The chosen row again: its warning still to confirm, or its model to load again.
    onActive: pick,
    onKey: () => {},
  });
  return picker;
}

/** The picker `id`, the same node at each call. `options`: `label`, `choices`, `targetId`,
 * `blocked()` (why it cannot be used now, else `null`), `notChosen(model, reason)`,
 * `onPick(row)`, `onOpen()`. Put the node in the page, then call `refreshTargetPickers`. */
export function renderTargetPicker(id, options) {
  if (!pickers.has(id)) pickers.set(id, create(id, options));
  const picker = pickers.get(id);
  picker.options = options;
  const chosen = options.choices.find((row) => row.target_id === options.targetId);
  picker.caption.textContent = options.label;
  picker.value.textContent = chosen?.label_text ?? options.targetId;
  picker.button.setAttribute("aria-label", t("common.format.label_value", { label: options.label, value: picker.value.textContent }));
  return picker.node;
}

/** After each render: the buttons in the page follow the session's state, and their menus. */
export function refreshTargetPickers() {
  for (const picker of pickers.values()) {
    if (picker.button.isConnected) picker.menu.render();
    else picker.menu.close();
  }
}

// The drawer closed or on another brick: a menu without its button closes.
onDetailChange(refreshTargetPickers);

/** The cloud warning of the row `target` (`cloud:<id>`), in the page's window (`openWarning`:
 * `openCloudWarning`). `models`: the diagnostic's cloud models; `sentText(provider)`: what this
 * use sends, in place of the main model's; `opener`: the focus key that gets the focus back;
 * `confirm()`: « Utiliser ce modèle »; `refused(text)`: no warning to show, hence no choice
 * (AD-21), said beside the picker. Nothing is chosen before. */
export function confirmCloudTarget({ target, models, sentText, opener, openWarning, refused, confirm }) {
  const model = models?.find((m) => `cloud:${m.id}` === target.target_id);
  if (!model?.warning) return refused(t(model ? "main.model.warning_unavailable" : "main.model.gone"));
  openWarning({ ...model, warning: { ...model.warning, sent_text: sentText(model.provider) }, opener, confirm });
}
