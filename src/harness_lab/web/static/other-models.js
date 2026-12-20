// J3: the two tabs of the Modèles page, « LLM » and « Autres modèles ». The open tab is kept in
// the address (`#autres-modeles`; `#llm` or nothing for the LLM tab), so the browser's Back
// button changes tab. Arrow keys move the focus and open the tab (ARIA tabs pattern, as in
// rag.js). The content of « Autres modèles » is filled by J4; this file only switches panels.

const TABS = { llm: "llm", "autres-modeles": "other" };
const HASH_OF = { llm: "llm", other: "autres-modeles" };

function tabFromHash() {
  const id = location.hash.replace(/^#/, "");
  return TABS[id] ?? "llm";
}

export function initOtherModels() {
  const list = document.getElementById("models-tabs");
  if (!list) return;
  const buttons = [...list.querySelectorAll('[role="tab"]')];

  function show(tab, { focus = false } = {}) {
    for (const button of buttons) {
      const on = button.dataset.tab === tab;
      button.setAttribute("aria-selected", String(on));
      button.tabIndex = on ? 0 : -1;
      const panel = document.getElementById(button.getAttribute("aria-controls"));
      if (panel) panel.hidden = !on;
      if (on && focus) button.focus();
    }
    document.dispatchEvent(new CustomEvent("models-tab", { detail: { tab } }));
  }

  // The address is the truth: a click only writes it, `hashchange` shows the tab.
  function open(tab, options) {
    if (HASH_OF[tab] === location.hash.replace(/^#/, "")) {
      show(tab, options);
      return;
    }
    pendingFocus = Boolean(options?.focus);
    location.hash = HASH_OF[tab];
  }
  let pendingFocus = false;

  for (const button of buttons) {
    button.addEventListener("click", () => open(button.dataset.tab));
    button.addEventListener("keydown", (event) => {
      const at = buttons.indexOf(button);
      const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: buttons.length - 1 }[event.key];
      if (to === undefined) return;
      event.preventDefault();
      open(buttons[(to + buttons.length) % buttons.length].dataset.tab, { focus: true });
    });
  }
  window.addEventListener("hashchange", () => {
    // Another anchor (the skip link's `#main-content`) leaves the open tab as it is.
    const id = location.hash.replace(/^#/, "");
    if (id && !(id in TABS)) return;
    show(tabFromHash(), { focus: pendingFocus });
    pendingFocus = false;
  });
  show(tabFromHash());
}

initOtherModels();
