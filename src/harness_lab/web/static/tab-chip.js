// S25: the numbered colour pill of a tab, and the same « number name » as a button inside a
// text. Common to every tab bar (RAG, Sécurité): no import of a page's module.
//
// A bar is any element whose tabs are `[data-tab="<id>"]` buttons that open on a click.
// - The number is the tab's rank in the bar, from the bar's `data-first-number` (default 1).
// - `data-chip="?"` on a tab: that mark instead of a number; the tab takes no number.
// - `data-chip-tone` on a tab: its colour, `primary`, `accent`, `ok`, `harness`, `warning` or
//   `neutral` (pages.css). The colour never carries the meaning alone: the mark and the name do.
// - A tab with `hidden` takes no number: the others follow each other without a gap.
//
// API
// - `labelTabs(bar, nameOf)`: writes every tab of the bar as pill + `nameOf(id)`. Call it
//   first (and again when the language changes): the links read the names from the bar.
// - `tabChip(bar, id)`: the pill alone.
// - `withTabLinks(bar, template)`: the nodes of a text, each `{tab:<id>}` replaced by a button
//   « pill name » which opens that tab and gives it the focus.
// - `tabButton(bar, template)`: the whole text (« Aller à {tab:build} », one tab named) as one such button.

const TOKEN = /\{tab:([\w-]+)\}/;

const tabsOf = (bar) => [...bar.querySelectorAll("[data-tab]")];
const tabOf = (bar, id) => tabsOf(bar).find((tab) => tab.dataset.tab === id) ?? null;

function markOf(bar, id) {
  let number = Number(bar.dataset.firstNumber ?? 1);
  for (const tab of tabsOf(bar)) {
    const mark = tab.dataset.chip ?? (tab.hidden ? "" : String(number++));
    if (tab.dataset.tab === id) return mark;
  }
  return "";
}

export function tabChip(bar, id) {
  const chip = document.createElement("span");
  chip.className = "tab-chip";
  chip.textContent = markOf(bar, id);
  const tone = tabOf(bar, id)?.dataset.chipTone;
  if (tone) chip.dataset.chipTone = tone;
  // A mark that is not a number says nothing when read aloud.
  if (tabOf(bar, id)?.dataset.chip !== undefined) chip.setAttribute("aria-hidden", "true");
  return chip;
}

export function labelTabs(bar, nameOf) {
  for (const tab of tabsOf(bar)) {
    tab.dataset.tabName = nameOf(tab.dataset.tab);
    tab.replaceChildren(tabChip(bar, tab.dataset.tab), " ", tab.dataset.tabName);
  }
}

function linkButton(bar, id, before = "", after = "") {
  const tab = tabOf(bar, id);
  const button = document.createElement("button");
  button.type = "button";
  button.className = "tab-go";
  button.dataset.tabLink = id;
  if (tab?.dataset.chipTone) button.dataset.chipTone = tab.dataset.chipTone;
  button.append(before, tabChip(bar, id), " ", `${tab?.dataset.tabName ?? id}${after}`);
  button.addEventListener("click", () => {
    const target = tabOf(bar, id);
    target?.click();
    target?.focus();
  });
  return button;
}

export function withTabLinks(bar, template) {
  // `split` on one group: texts at the even places, tab ids at the odd ones.
  return template.split(new RegExp(TOKEN, "g")).map((part, n) => (n % 2 ? linkButton(bar, part) : part));
}

export function tabButton(bar, template) {
  const [before, id, after] = template.split(TOKEN);
  return linkButton(bar, id, before, after);
}
