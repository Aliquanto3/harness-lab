// T5: the model menu of the bottom bar (EXPERIENCE.md > model-picker), a button and a home-made
// listbox: a native `<select>` shows no logo and fires `change` at every arrow key.
//
// - Nothing loads while the list is read: the arrows, Début, Fin and the filter only move the
//   highlighted row (`aria-activedescendant`, the focus stays in the filter); a click or Entrée
//   chooses it, Échap closes and gives the focus back to the button.
// - The rows come from the session (`/api/diagnostic`, AD-1): `modelEntries` only lays them out
//   in three groups. Names, paths and reasons are written as text, never as HTML.
// - L4: `targets.js` makes the same menu for another choice than the main model (`id`, `words`).
// - An open list is not redrawn under the pointer: the rows are marked in place, the list is
//   drawn again once the pointer has left it. A choice is always read again in the last list
//   received, so that a row that became unusable loads nothing and says so.
import { announceFloating, closeWhenOtherOpens } from "./floating.js";
import { t } from "./i18n.js";
import { icon } from "./icons.js";
import { isUnavailable, setUnavailable } from "./reasons.js";

const GROUPS = [
  { id: "local", icon: "monitor", label: () => t("main.model.menu.group_local") },
  { id: "network", icon: "globe", label: () => t("main.model.menu.group_network") },
  { id: "key", icon: "key", label: () => t("main.model.menu.group_key") },
];
const MARGIN = 8; // px, kept around the panel
const MAX_HEIGHT = 560; // px
const REDRAW_MS = 300; // after the pointer left the list: a touch's click comes after its leave

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function setText(node, text) {
  if (node.textContent !== text) node.textContent = text;
}

const folded = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLocaleLowerCase();
const initialOf = (text) => (text.match(/[\p{L}\p{N}]/u) ?? ["?"])[0].toLocaleUpperCase();

// ---------- the rows ----------

function entry(fields) {
  const { name, served, size = "", publisher = "" } = fields;
  return {
    logo: null,
    reason: "",
    title: "",
    providerId: null,
    ...fields,
    detail: [served, size !== "—" && size].filter(Boolean).join(" · "),
    initial: initialOf(publisher || name),
    search: folded([name, served, size, publisher].join(" ")),
  };
}

const cloudGroup = (row) => (row && row.key_set === false ? "key" : "network");

/** `/api/diagnostic`'s models, one entry per source, in the session's order. */
export function modelEntries(list) {
  const rows = new Map((list?.cloud?.models ?? []).map((row) => [row.id, row]));
  const groups = list?.models?.groups;
  if (!Array.isArray(groups)) return entriesByKind(list, rows);
  return groups.flatMap((group) =>
    group.models.map((m) => {
      const cloud = m.kind === "cloud";
      const served = m.kind === "file" ? m.served_by_text.replace(/^./u, (c) => c.toLocaleUpperCase()) : m.served_by_text;
      return entry({
        value: m.value,
        kind: m.kind,
        ref: m.ref,
        name: m.name,
        served,
        size: m.size_text,
        publisher: m.publisher_id === "other" ? "" : m.publisher_text,
        logo: m.logo,
        group: cloud ? cloudGroup(rows.get(m.ref)) : "local",
        usable: m.usable,
        reason: m.disabled_text ?? "",
        title: m.title_text,
        providerId: rows.get(m.ref)?.provider_id ?? null,
      });
    })
  );
}

// Without the session's table (it could not be built, AD-16): the diagnostic's own lists.
function entriesByKind(list, rows) {
  const found = new Map();
  for (const c of list?.candidates ?? []) {
    const served = c.source === "server";
    if (!served && (c.status !== "found" || !c.path)) continue;
    const kind = served ? "server" : "file";
    const ref = served ? c.ref : c.path;
    if (found.has(`${kind}:${ref}`)) continue;
    found.set(
      `${kind}:${ref}`,
      entry({
        value: `${kind}:${ref}`,
        kind,
        ref,
        name: c.name ?? ref,
        served: served ? c.provider ?? "" : "",
        size: c.size_label ?? "",
        group: "local",
        usable: !served || c.status === "server",
        reason: c.reason ?? "",
        title: served ? t("main.model.served_at", { provider: c.provider, url: c.server_url }) : c.path,
      })
    );
  }
  for (const row of rows.values()) {
    found.set(
      `cloud:${row.id}`,
      entry({
        value: `cloud:${row.id}`,
        kind: "cloud",
        ref: row.id,
        name: row.model,
        served: row.provider,
        group: cloudGroup(row),
        usable: !row.disabled_text,
        reason: row.disabled_text ?? "",
        providerId: row.provider_id ?? null,
      })
    );
  }
  return [...found.values()];
}

// U4: an incompatible local model is not listed (the Models page says why); a row already on
// screen when its model becomes so stays until the pointer has left (`draw`).
const isListed = (item) => item.usable || item.group !== "local";

// ---------- the menu ----------

const WORDS = {
  pickerLabel: () => t("main.model.picker_label"),
  notLoaded: (model, reason) => t("main.model.menu.not_loaded", { model, reason }),
};

/** The menu of `button`, its panel filled in `panel` (outside the bar, in the top layer).
 * `read()`: `{ entries, active, blocked, title }`, the last list received, the active model's
 * value, why the menu cannot be used now (else `null`) and the button's tooltip. `onOpen`: reads
 * the list again; `onPick(entry)`: a usable model; `onActive(entry)`: the one already active;
 * `onKey(entry)`: a cloud model without its key. */
export function createModelMenu({
  button,
  panel,
  read,
  onOpen,
  onPick,
  onActive,
  onKey,
  id = "model-menu", // the panel's, and the prefix of the ids inside it
  words = WORDS,
  manage: manageLink = true, // the link to the Models page
  listed: isShown = isListed,
  groups = GROUPS,
}) {
  const optionPrefix = id === "model-menu" ? "model" : id;
  let highlighted = null; // the value of the row the arrows are on
  let drawn = null; // what the rows on screen were drawn from
  let overList = false;
  let redrawTimer = null;

  const isOpen = () => panel.matches(":popover-open");
  const { filter, list, empty, notice, manage } = build();

  function build() {
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", words.pickerLabel());
    const field = el("input", "model-menu-filter");
    field.id = `${id}-filter`;
    field.type = "text";
    field.autocomplete = "off";
    field.spellcheck = false;
    field.placeholder = t("main.model.menu.filter_placeholder");
    for (const [name, value] of Object.entries({
      role: "combobox",
      "aria-label": t("main.model.menu.filter_label"),
      "aria-autocomplete": "list",
      "aria-expanded": "true",
      "aria-controls": `${id}-list`,
    })) field.setAttribute(name, value);
    const box = el("div", "model-menu-list");
    box.id = `${id}-list`;
    box.setAttribute("role", "listbox");
    box.tabIndex = -1; // a list that scrolls would be a Tab stop of its own, where Entrée does nothing
    box.setAttribute("aria-label", t("main.model.menu.list_label"));
    const said = el("p", "model-menu-notice");
    said.id = `${id}-notice`;
    said.setAttribute("role", "status");
    const nothing = el("p", "model-menu-empty", t("main.model.menu.empty"));
    nothing.id = `${id}-empty`;
    nothing.hidden = true;
    // The table, the search on this PC, the keys and a free path are on the Models page; same tab.
    const link = el("a", "model-menu-action", t("main.model.picker_manage"));
    link.id = `${id}-manage`;
    link.href = "/diagnostic";
    const actions = el("div", "model-menu-actions");
    actions.append(link);
    panel.replaceChildren(field, box, nothing, said, ...(manageLink ? [actions] : []));
    return { filter: field, list: box, empty: nothing, notice: said, manage: link };
  }

  const options = () => [...list.querySelectorAll('[role="option"]')];
  const optionOf = (value) => options().find((node) => node.dataset.value === value) ?? null;

  function stateText(item, active) {
    if (item.value === active) return t("main.model.menu.active");
    if (item.group === "key") return t("main.model.menu.add_key");
    if (item.usable) return "";
    return item.group === "local" ? t("main.model.menu.incompatible") : t("main.model.menu.unavailable");
  }

  // What may change without moving a row: its state, never its lines.
  function mark(node, item, active) {
    node.setAttribute("aria-selected", String(item?.value === active && Boolean(active)));
    const inert = !item || (!item.usable && item.group !== "key");
    if (inert) node.setAttribute("aria-disabled", "true");
    else node.removeAttribute("aria-disabled");
    setText(node.querySelector(".model-option-state"), item ? stateText(item, active) : t("main.model.menu.unavailable"));
  }

  function logoNode(item) {
    const tile = el("span", "model-option-logo");
    tile.setAttribute("aria-hidden", "true");
    const letter = () => {
      tile.classList.add("is-initial");
      tile.replaceChildren(item.initial);
    };
    if (!item.logo) {
      letter();
      return tile;
    }
    const img = el("img");
    img.alt = "";
    img.addEventListener("error", letter, { once: true });
    img.src = `/static/logos/${encodeURIComponent(item.logo)}`; // a file of the application
    tile.append(img);
    return tile;
  }

  function optionNode(item, active, id) {
    const node = el("div", "model-option");
    node.id = id;
    node.dataset.value = item.value;
    node.dataset.group = item.group;
    node.setAttribute("role", "option");
    if (item.title) node.title = item.title;
    const words = el("span", "model-option-text");
    words.append(el("span", "model-option-name", item.name), " ", el("span", "model-option-detail", item.detail));
    if (!item.usable && item.group !== "key" && item.reason) {
      words.append(" ", el("span", "model-option-reason", item.reason));
    }
    node.append(logoNode(item), words, " ", el("span", "model-option-state"));
    mark(node, item, active);
    return node;
  }

  function highlight(value) {
    const node = value === null ? null : optionOf(value);
    highlighted = node ? value : null;
    for (const other of options()) other.classList.toggle("is-highlighted", other === node);
    if (node) {
      filter.setAttribute("aria-activedescendant", node.id);
      node.scrollIntoView({ block: "nearest" });
    } else filter.removeAttribute("aria-activedescendant");
  }

  // U4: no model to list at all: a sentence instead of the filter and the list, and the link.
  function showEmpty(none) {
    if (empty.hidden !== none) return;
    if (none && document.activeElement === filter) manage.focus(); // before its field goes: the focus stays in the menu
    filter.hidden = list.hidden = none;
    empty.hidden = !none;
    if (none) panel.setAttribute("aria-describedby", empty.id);
    else {
      panel.removeAttribute("aria-describedby");
      if (document.activeElement === manage) filter.focus();
    }
  }

  function draw(force = false) {
    const { entries, active } = read();
    const wanted = folded(filter.value.trim());
    const listed = entries.filter(isShown);
    const shown = listed.filter((item) => item.search.includes(wanted));
    const key = JSON.stringify([shown, active]);
    if (key === drawn && !force) return;
    if (drawn !== null && overList && !force) {
      // Under the pointer: the rows stay where they are, only their state follows.
      const now = new Map(entries.map((item) => [item.value, item]));
      for (const node of options()) mark(node, now.get(node.dataset.value), active);
      return;
    }
    drawn = key;
    showEmpty(!listed.length);
    const top = list.scrollTop;
    let count = 0;
    list.replaceChildren(
      ...groups.flatMap((group) => {
        const items = shown.filter((item) => item.group === group.id);
        if (!items.length) return [];
        const box = el("div", "model-menu-group");
        box.dataset.group = group.id;
        box.setAttribute("role", "group");
        const title = el("div", "model-menu-group-title");
        title.id = `${id}-group-${group.id}`;
        title.setAttribute("role", "presentation");
        title.append(icon(group.icon), el("span", "", group.label()));
        box.setAttribute("aria-labelledby", title.id);
        box.append(title, ...items.map((item) => optionNode(item, active, `${optionPrefix}-option-${(count += 1)}`)));
        return [box];
      })
    );
    list.scrollTop = top;
    const node = highlighted === null ? null : optionOf(highlighted);
    if (node) {
      node.classList.add("is-highlighted");
      filter.setAttribute("aria-activedescendant", node.id);
    } else highlight(null);
    if (!wanted) place(); // while the filter is typed, the panel keeps its height
  }

  // Above the button (the bar is at the bottom), or below when there is more room there.
  function place() {
    const at = button.getBoundingClientRect();
    const above = at.top - 2 * MARGIN;
    const below = window.innerHeight - at.bottom - 2 * MARGIN;
    const up = above >= below;
    const room = Math.max(0, Math.min(MAX_HEIGHT, Math.max(above, below)));
    panel.style.height = "auto";
    panel.style.maxHeight = `${room}px`;
    panel.style.height = `${Math.min(room, panel.offsetHeight)}px`;
    panel.style.top = up ? "auto" : `${at.bottom + MARGIN}px`;
    panel.style.bottom = up ? `${window.innerHeight - at.top + MARGIN}px` : "auto";
    const left = Math.min(at.right, window.innerWidth - MARGIN) - panel.offsetWidth;
    panel.style.left = `${Math.max(MARGIN, left)}px`;
  }

  function open() {
    if (isOpen() || isUnavailable(button)) return;
    announceFloating(id); // D3: one floating panel at a time
    filter.value = "";
    setText(notice, "");
    drawn = null;
    overList = false;
    highlighted = read().active;
    panel.showPopover();
    button.setAttribute("aria-expanded", "true");
    draw();
    highlight(highlighted);
    (filter.hidden ? manage : filter).focus();
    onOpen();
  }

  function close(returnFocus = false) {
    if (!isOpen()) return;
    clearTimeout(redrawTimer);
    button.setAttribute("aria-expanded", "false");
    // Before the panel goes: the focus must not fall back on the page.
    if (returnFocus) button.focus();
    panel.hidePopover();
  }

  function choose(value) {
    const { entries, active, blocked } = read();
    if (blocked) return render(); // a turn or a load just began: closed, and why
    const item = entries.find((one) => one.value === value);
    const node = optionOf(value);
    if (!item) {
      const name = node?.querySelector(".model-option-name").textContent ?? value;
      draw();
      setText(notice, t("main.model.menu.gone", { model: name }));
    } else if (item.value === active) {
      close(true);
      onActive(item);
    } else if (item.usable) {
      close(true);
      onPick(item);
    } else if (item.group === "key" && node?.dataset.group === "key") {
      close(true);
      onKey(item);
    } else {
      // Unusable, or it became so since its row was drawn: nothing loads, and why.
      draw();
      setText(notice, words.notLoaded(item.name, item.reason || t("main.model.menu.unavailable")));
    }
  }

  function move(key) {
    const values = options().map((node) => node.dataset.value);
    if (!values.length) return;
    const at = values.indexOf(highlighted);
    const last = values.length - 1;
    const to = {
      ArrowDown: Math.min(last, at + 1),
      ArrowUp: at < 0 ? last : Math.max(0, at - 1),
      Home: 0,
      End: last,
    }[key];
    highlight(values[to]);
  }

  button.setAttribute("aria-haspopup", "dialog");
  button.setAttribute("aria-expanded", "false");
  button.setAttribute("aria-controls", panel.id);
  button.addEventListener("click", () => (isOpen() ? close(true) : open()));
  button.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    open();
  });

  // On the document: Échap closes the menu too when the focus is on its button.
  document.addEventListener(
    "keydown",
    (event) => {
      if (event.key !== "Escape" || event.isComposing || !isOpen()) return;
      event.preventDefault(); // the page's own Escape (focus mode, selection) does nothing more
      event.stopPropagation();
      close(true);
    },
    true
  );
  filter.addEventListener("keydown", (event) => {
    // Without the link, the panel (at the page's end) has nothing after its filter: Tab goes
    // on from the button.
    if (event.key === "Tab" && !manageLink) return close(true);
    if (event.isComposing || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) {
      event.preventDefault();
      move(event.key);
    } else if (event.key === "Enter") {
      event.preventDefault();
      if (event.repeat) return; // the Entrée held down that opened the menu
      if (highlighted !== null) choose(highlighted);
      else setText(notice, t("main.model.menu.pick_first"));
    }
  });
  filter.addEventListener("input", () => {
    draw(true);
    setText(notice, options().length ? "" : t("main.model.menu.none"));
  });

  // The focus stays where it is: a click on a row, a group's title or the notice never drops it.
  panel.addEventListener("mousedown", (event) => {
    if (!event.target.closest("input, button, a")) event.preventDefault();
  });
  list.addEventListener("click", (event) => {
    const node = event.target.closest('[role="option"]');
    if (node) choose(node.dataset.value);
  });
  list.addEventListener("pointerenter", () => {
    clearTimeout(redrawTimer);
    overList = true;
  });
  list.addEventListener("pointerleave", () => {
    clearTimeout(redrawTimer);
    redrawTimer = setTimeout(() => {
      overList = false;
      if (isOpen()) draw();
    }, REDRAW_MS);
  });

  panel.addEventListener("focusout", (event) => {
    const to = event.relatedTarget;
    if (to && to !== button && !panel.contains(to)) close();
  });
  document.addEventListener(
    "pointerdown",
    (event) => {
      if (isOpen() && !panel.contains(event.target) && !button.contains(event.target)) close();
    },
    true
  );
  closeWhenOtherOpens(id, () => close());
  window.addEventListener("resize", () => isOpen() && place());

  function render() {
    const { blocked, title } = read();
    setUnavailable(button, blocked); // D1: the reason is written beside the button
    if (!blocked && button.title !== title) button.title = title;
    if (!isOpen()) return;
    if (blocked) close(panel.contains(document.activeElement));
    else draw();
  }

  return { render, close, isOpen };
}
