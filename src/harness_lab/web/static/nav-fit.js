// V4: what the shared bar (`nav.site-nav`) gives up when its texts do not fit on its line. Their
// width changes with the language, the amounts, the refusals, the projection mode and the page,
// so it is measured, never guessed from the window's width. Loaded by site-nav.js, on the seven
// pages.
//
// `data-fit` on the bar lists the steps taken, in order, only as many as needed; each one is a
// rule of pages.css (`.site-nav[data-fit~="…"]`):
//   tight     the gaps and the paddings;
//   partial   « (partiel) », whose « * » stays;
//   display, glossary, log   the words of « Affichage », « Glossaire », « Activité »: their
//             pictograms, their names and their tooltips stay;
//   refusals  the word of « 2 refus », its figure stays;
//   spend     the word « Dépense »: the cost and the carbon stay;
//   tabs      the tabs, at the size of the bar's other labels;
//   stack     the carbon under the cost;
//   dense     the last pixels.
// Under 840 px the bar takes several lines (pages.css): always the same steps there.

const STEPS = ["tight", "partial", "display", "glossary", "log", "refusals", "spend", "tabs", "stack", "dense"];
const ONE_LINE_PX = 840;
const TWO_LINES_PX = 640;
const WRAPPED = ["tight", "partial", "display", "glossary", "log", "spend", "stack"];
// What opens over the page: its texts take no room in the bar.
const PANELS = ".bar-flyout, .display-menu-panel";

const nav = document.querySelector("nav.site-nav");

function fits() {
  const style = getComputedStyle(nav);
  const end = nav.getBoundingClientRect().right - parseFloat(style.borderRightWidth) - parseFloat(style.paddingRight);
  return nav.lastElementChild.getBoundingClientRect().right <= end + 0.5;
}

function fitNav() {
  // `matchMedia`, like the style sheet: `innerWidth` is rounded on a zoomed page.
  const atLeast = (px) => matchMedia(`(width >= ${px}px)`).matches;
  if (!atLeast(ONE_LINE_PX)) {
    nav.dataset.fit = [...WRAPPED, ...(atLeast(TWO_LINES_PX) ? ["dense"] : [])].join(" ");
    return;
  }
  for (let taken = 0; taken <= STEPS.length; taken += 1) {
    nav.dataset.fit = STEPS.slice(0, taken).join(" ");
    if (fits()) return;
  }
}

if (nav) {
  fitNav();
  // Before the next frame: the bar is never seen overflowing.
  new MutationObserver((records) => {
    const inBar = ({ target }) => !(target.closest ? target : target.parentElement)?.closest(PANELS);
    if (records.some(inBar)) fitNav();
  }).observe(nav, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["hidden"] });
  // The projection mode and the language (`:root` rules).
  new MutationObserver(fitNav).observe(document.documentElement, { attributes: true, attributeFilter: ["class", "lang"] });
  addEventListener("resize", fitNav);
  // The page's own scrollbar narrows the bar without a `resize`.
  let width = nav.clientWidth;
  new ResizeObserver(() => {
    if (nav.clientWidth === width) return;
    width = nav.clientWidth;
    fitNav();
  }).observe(nav);
  document.fonts.addEventListener("loadingdone", fitNav);
}
