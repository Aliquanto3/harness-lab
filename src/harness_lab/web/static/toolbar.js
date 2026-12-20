// Lot D (D3, I-16): the bottom bar of the Atelier Harnais is a real toolbar (`role="toolbar"`,
// named in the HTML, « Barre du bas : … »).
//
// - Its buttons and its link make one Tab stop (a roving `tabindex`): ← and → move from one to
//   the next (round the ends), Début and Fin go to the first and the last.
// - The selects (scénario, modèle) stay Tab stops of their own: ← and → belong to a select
//   (they change its option), a toolbar must not take them from it.
// - The bar's content changes (chips of hidden panes, « Charger », the model's link, the cache
//   gauge): the stops are read again at each change, never kept in a list.

const ITEMS =
  "#scenario-prev, #scenario-next, #cache-gauge, #window-toggle, #agent-eval-toggle, .pane-chip, #pane-menu-toggle, " +
  "#model-indicator, #model-picker-apply, #reset-button";

export function initToolbar(bar) {
  if (!bar) return;
  let current = null; // the stop the focus last was on

  const stops = () => [...bar.querySelectorAll(ITEMS)].filter((node) => !node.hidden && !node.closest("[hidden]"));

  function sync() {
    const list = stops();
    const stop = list.includes(current) ? current : list[0];
    for (const node of bar.querySelectorAll(ITEMS)) {
      const wanted = node === stop ? "0" : "-1";
      if (node.getAttribute("tabindex") !== wanted) node.setAttribute("tabindex", wanted);
    }
  }

  let scheduled = false;
  new MutationObserver(() => {
    if (scheduled) return;
    scheduled = true;
    queueMicrotask(() => {
      scheduled = false;
      sync();
    });
  }).observe(bar, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });

  bar.addEventListener("focusin", (event) => {
    if (!stops().includes(event.target)) return;
    current = event.target;
    sync();
  });

  bar.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const list = stops();
    const at = list.indexOf(event.target);
    if (at < 0) return;
    let next = null;
    if (event.key === "ArrowRight") next = list[(at + 1) % list.length];
    else if (event.key === "ArrowLeft") next = list[(at - 1 + list.length) % list.length];
    else if (event.key === "Home") next = list[0];
    else if (event.key === "End") next = list.at(-1);
    if (!next) return;
    event.preventDefault();
    current = next;
    sync();
    next.focus();
  });

  sync();
}
