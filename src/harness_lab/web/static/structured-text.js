// T4: a brick's `explanation_text` in the detail drawer (contract « texte structuré »).
//
// `structuredText(blocks, key)` gives the nodes of a list of blocks: a paragraph (string), a
// bullet list (array of strings) or a titled section `{ title_text, blocks, fold }`, whose `fold`
// makes a native `<details>`. `**bold**` becomes a `<strong>`; everything else is text (never
// HTML): an unclosed `**` or a tag shows as it is written. The glossary's citations are left to
// glossary.js, which reads the text nodes, in bold or not. `key` names the folded sections, so
// that the drawer keeps them open when it is redrawn (`data-focus-key`, detail-drawer.js).
//
// A list of exactly two bullets that both start in bold (« **Gain** : … », « **Coût** : … »)
// is a comparison: two cards side by side.

import { el } from "./dom.js";

// The same pattern as `harness_lab.guide_search.BOLD` (checked by a test).
const BOLD = /\*\*(\S(?:.*?\S)?)\*\*/g;

export function richText(node, text) {
  let from = 0;
  for (const match of text.matchAll(BOLD)) {
    if (match.index > from) node.append(text.slice(from, match.index));
    node.append(el("strong", "", match[1]));
    from = match.index + match[0].length;
  }
  if (from < text.length) node.append(text.slice(from));
  return node;
}

const isPair = (items) => items.length === 2 && items.every((item) => item.search(BOLD) === 0);

function listOf(items) {
  const list = el("ul", isPair(items) ? "brick-explain-list brick-explain-pair" : "brick-explain-list");
  list.append(...items.map((item) => richText(el("li"), item)));
  return list;
}

function sectionOf(section, key) {
  const body = structuredText(section.blocks, key);
  if (!section.fold) {
    const part = el("section", "brick-explain-section");
    part.append(el("h3", "brick-explain-title", section.title_text), ...body);
    return part;
  }
  const part = el("details", "brick-explain-fold");
  part.dataset.focusKey = `fold:${key}`;
  const title = el("summary", "", section.title_text);
  title.dataset.focusKey = `fold-title:${key}`;
  part.append(title, ...body);
  return part;
}

export function structuredText(blocks, key) {
  return blocks.map((block, i) => {
    if (typeof block === "string") return richText(el("p"), block);
    return Array.isArray(block) ? listOf(block) : sectionOf(block, `${key}:${i}`);
  });
}
