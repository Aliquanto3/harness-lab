// Lot D (D3, K-08): what the floating panels share, on every page.
//
// - One at a time: a panel that opens calls `announceFloating(id)`; every other panel, having
//   asked `closeWhenOtherOpens(id, close)`, closes itself (without taking the focus back: the
//   user is already elsewhere; `close` is given the id that opened). A panel's own Escape and
//   its focus return stay its own.
// - `trapTab(event, container)`: Tab and Maj+Tab turn round inside `container` (a drawer or a
//   panel that says `aria-modal` or that holds the focus), never out to the page behind.

const OPENED = "harness-lab:floating-opened";

export function announceFloating(id) {
  document.dispatchEvent(new CustomEvent(OPENED, { detail: id }));
}

export function closeWhenOtherOpens(id, close) {
  document.addEventListener(OPENED, (event) => {
    if (event.detail !== id) close(event.detail);
  });
}

const FOCUSABLE = 'a[href], button, input, select, textarea, [tabindex]:not([tabindex="-1"])';

export function focusablesIn(container) {
  return [...container.querySelectorAll(FOCUSABLE)].filter(
    (node) =>
      !node.disabled &&
      node.getAttribute("tabindex") !== "-1" &&
      !node.closest("[hidden], [inert]") &&
      node.getClientRects().length > 0,
  );
}

/** Keeps Tab inside `container`; true when it turned the focus round. */
export function trapTab(event, container) {
  if (event.key !== "Tab" || event.altKey || event.ctrlKey || event.metaKey) return false;
  const nodes = focusablesIn(container);
  if (!nodes.length) {
    event.preventDefault();
    container.focus?.();
    return true;
  }
  const first = nodes[0];
  const last = nodes[nodes.length - 1];
  const active = document.activeElement;
  const inside = container.contains(active);
  // The container itself (`tabindex="-1"`, focused on opening) counts as the start: Maj+Tab from it
  // would otherwise leave for the page behind.
  if (event.shiftKey && (!inside || active === first || active === container)) {
    event.preventDefault();
    last.focus();
    return true;
  }
  if (!event.shiftKey && (!inside || active === last)) {
    event.preventDefault();
    first.focus();
    return true;
  }
  return false;
}
