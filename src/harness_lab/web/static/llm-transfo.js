// S9: the TRANSFORMATION of the « LLM nu » screen, told in five steps on three fixed sentences:
// sheets, look, compute, layer after layer, a word hidden (S10 adds the film as a sixth).
//
// Nothing here is computed live: the figures come from `GET /api/llm_lab/transformation`, the
// measures recorded in the witness model (AD-1), and every number or word a text quotes is
// read there. The texts are `stages.transfo` of llm_lab.yaml. What the page lends (`initTransfo`)
// comes from llm.js, once.

import { svgEl } from "./diagram.js";
import { dateTimeFormat, numberFormat } from "./i18n.js";

let $, el, text, quote, visibleBlanks, store;

const MEASURES_TIMEOUT_MS = 4000; // the page starts without them past this
const READ_WORDS = 3; // the words a reading shows
const ARC_ROOM = 88; // the height kept above the sentence for the arcs, in pixels
const ARC_WIDTH = 22; // the stroke of an arc that would take everything

let measures = null; // the recorded document, once read
let drawnTexts = null; // the texts the stage was drawn with
const view = { step: 0, phrase: 0, word: null, layer: null, hidden: "country" };

// ---------- small helpers ----------

// A French quote or a sign never starts a line alone.
const s = (path, values) =>
  text(`stages.transfo.${path}`, values)
    .replace(/« /g, "«\u00A0")
    .replace(/ ([»:;?!])/g, "\u00A0$1");
const say = (path, values) => s(`steps.${path}`, values);
const integer = (n) => numberFormat({ maximumFractionDigits: 0 }).format(n);
const twoDecimals = (n, signed = false) =>
  numberFormat({ minimumFractionDigits: 2, maximumFractionDigits: 2, signDisplay: signed ? "always" : "auto" }).format(n);
const percent = (p) => {
  const format = numberFormat({ style: "percent", maximumFractionDigits: 0 });
  return p < 0.01 ? `< ${format.format(0.01)}` : format.format(p);
};
const paragraph = (value, className = "") => el("p", className, value);
const phrase = () => measures.phrases[view.phrase];
const layerCount = () => measures.model.layers;
const lastWord = () => quote(phrase().tokens.at(-1).trim());
const countryName = (p = phrase()) => s(`phrases.${p.id}.country_text`);

export const shownToken = (token) => quote(token.text.trim() || visibleBlanks(token.text));
export const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

// A token of the model as a reader can see it: no leading space, zero-width characters out, a
// character cut in two by the token named as such.
function readable(token) {
  if (token.includes("\uFFFD")) return s("broken_text");
  const bare = token.replace(/[\u200B-\u200D\uFEFF]/g, "");
  if (!bare.trim()) return s("blank_text");
  return visibleBlanks(bare.replace(/^ /, "").replace(/[\r\n]+/g, "\n"));
}

// The word in the reader's language (`words`), or itself.
const translated = (token) => store.content.stages.transfo.words[token.trim()] || readable(token);

// « Londres (London) ». Two tokens that differ by their leading space only would read the same:
// the one without it says so.
function wordLabel(token, all) {
  const word = readable(token);
  const own = translated(token);
  const label = own === word ? word : s("word_text", { traduction: own, mot: word });
  const twin = !token.startsWith(" ") && all.some(([other]) => other !== token && other.trim() === token.trim());
  return twin ? s("no_space_text", { mot: label }) : label;
}

function button(label, key, pressed, onClick) {
  const node = el("button", "llm-transfo-choice", label);
  node.type = "button";
  node.dataset.key = key;
  node.setAttribute("aria-pressed", String(pressed));
  node.addEventListener("click", onClick);
  return node;
}

function press(group, key) {
  for (const node of group.children) node.setAttribute("aria-pressed", String(node.dataset.key === key));
}

function choices(label) {
  const group = el("div", "llm-transfo-choices");
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", label);
  return group;
}

// Rows « word, bar, value »: `rows` as `[label, share of the full bar, value]`.
function bars(rows) {
  const list = el("ul", "llm-transfo-bars");
  list.append(
    ...rows.map(([label, share, value]) => {
      const row = el("li");
      const bar = el("span", "llm-transfo-bar");
      bar.setAttribute("aria-hidden", "true");
      const fill = el("i");
      fill.style.width = `${Math.max(0, share) * 100}%`;
      bar.append(fill);
      row.append(el("span", "llm-transfo-word", label), bar, el("span", "llm-transfo-value", value));
      return row;
    })
  );
  return list;
}

const reading = (candidates) => {
  const top = candidates.slice(0, READ_WORDS);
  return bars(top.map(([token, p]) => [wordLabel(token, top), p, percent(p)]));
};

function box(title, ...content) {
  const node = el("div", "llm-transfo-box");
  node.append(el("h4", "llm-transfo-box-title", title), ...content);
  return node;
}

function columns(...content) {
  const node = el("div", "llm-transfo-columns");
  node.append(...content);
  return node;
}

// A gesture: the addition, then the readings, wider.
function gesture(...content) {
  const node = columns(...content);
  node.classList.add("is-gesture");
  return node;
}

function stack(...content) {
  const node = el("div", "llm-transfo-stack");
  node.append(...content);
  return node;
}

// The addition of a gesture: the sheet's first numbers before, what is added, after.
function addition(before, added, after) {
  const node = box(s("sheet_title_text", { dernier: lastWord(), n: integer(before.length), largeur: integer(measures.model.width) }));
  node.classList.add("llm-transfo-sheet");
  node.tabIndex = 0;
  node.setAttribute("role", "region");
  node.setAttribute("aria-label", s("sheet_label_text", { dernier: lastWord() }));
  const table = el("table");
  const rows = [
    [s("before_text"), before, false],
    [added, after.map((x, i) => x - before[i]), true],
    [s("after_text"), after, false],
  ];
  for (const [name, numbers, signed] of rows) {
    const row = el("tr");
    const head = el("th", "", name);
    head.scope = "row";
    row.append(head, ...numbers.map((x) => el("td", "", twoDecimals(x, signed))), el("td", "", "…"));
    table.append(row);
  }
  node.append(table);
  return node;
}

const announce = (value) => ($("transfo-status").textContent = value);

// ---------- the sentence and its arcs ----------

// `arcs`: a layer's `look`, or null; `hidden`: the tokens struck out.
function drawPhrase(arcs = null, hidden = []) {
  const { tokens, prompt, id } = phrase();
  const host = $("transfo-phrase");
  host.replaceChildren(
    ...tokens.map((token, i) => {
      const chip = el(hidden.includes(i) ? "s" : "span", "llm-transfo-token", token.trim());
      if (i === tokens.length - 1) chip.classList.add("is-last");
      return chip;
    })
  );
  host.classList.toggle("has-arcs", Boolean(arcs));
  host.setAttribute("aria-label", s("phrase_label_text", { phrase: prompt }));
  const meaning = text(`stages.transfo.phrases.${id}.translation_text`);
  $("transfo-translation").textContent = meaning === prompt ? "" : meaning;
  view.arcs = arcs;
  placeArcs(true);
}

// The arcs over the words, from the layout: again at each change of size (window, fonts,
// projection, the sub-tab shown again).
function placeArcs(scroll = false) {
  const host = $("transfo-phrase");
  host.querySelector("svg")?.remove();
  const chips = [...host.children];
  if (!view.arcs || !chips.length || !host.clientWidth) return;
  const middle = (chip) => chip.offsetLeft + chip.offsetWidth / 2;
  const end = middle(chips.at(-1));
  const base = chips[0].offsetTop - 2;
  const svg = svgEl("svg", { width: host.scrollWidth, height: base + 2, "aria-hidden": "true" });
  const { arcs, main } = view.arcs;
  for (const [index, share] of arcs) {
    const x = middle(chips[index]);
    const isMain = index === main;
    const top = base - ARC_ROOM * (isMain ? 1 : 0.4);
    const arc = svgEl("path", {
      class: `llm-transfo-arc${isMain ? " is-main" : ""}`,
      d: `M${x},${base} C${x},${top} ${end},${top} ${end},${base}`,
      "data-token": index,
    });
    arc.style.strokeWidth = `${Math.max(1, share * ARC_WIDTH)}px`;
    svg.append(arc);
    if (isMain) {
      const label = svgEl("text", { x: (x + end) / 2, y: base - ARC_ROOM * 0.75 - share * ARC_WIDTH / 2 - 6, "text-anchor": "middle" });
      label.textContent = percent(share);
      svg.append(label);
    }
  }
  host.append(svg);
  if (scroll) host.scrollLeft = Math.max(0, middle(chips[main]) - 60);
}

// ---------- the steps: each fills `#transfo-view` and returns its title and its text ----------

function stepSheets() {
  const words = Object.keys(measures.similarity);
  if (!words.includes(view.word)) view.word = words[0];
  const label = (word) => {
    const own = translated(word);
    return own === word ? word : s("sheet_word_text", { mot: word, traduction: own });
  };
  const list = el("div");
  const group = choices(say("sheets.choose_text"));
  const heading = el("h4", "llm-transfo-box-title");
  const fill = (spoken) => {
    const near = [...measures.similarity[view.word]].sort((a, b) => b[1] - a[1]);
    heading.textContent = say("sheets.question_text", { mot: quote(view.word) });
    list.replaceChildren(bars(near.map(([word, value]) => [label(word), value, twoDecimals(value)])));
    press(group, view.word);
    if (spoken) announce(`${heading.textContent} ${near.map(([w, v]) => `${label(w)} ${twoDecimals(v)}`).join(", ")}`);
  };
  group.append(
    ...words.map((word) =>
      button(label(word), word, false, () => {
        view.word = word;
        fill(true);
      })
    )
  );
  const near = el("div", "llm-transfo-box");
  near.append(heading, group, list, paragraph(say("sheets.scale_text"), "llm-note"));
  fill();
  drawPhrase();
  $("transfo-view").replaceChildren(
    columns(
      near,
      stack(
        paragraph(say("sheets.start_text", { dernier: lastWord(), pays: quote(countryName()) })),
        paragraph(say("sheets.read_text")),
        paragraph(say("sheets.need_text", { pays: quote(countryName()), couches: integer(layerCount()) }))
      )
    )
  );
  return { largeur: integer(measures.model.width) };
}

// The decisive layer of the sentence, the one before it, and their readings.
function decisive() {
  const number = phrase().key_layers.decisive;
  return { number, layer: phrase().layers[number - 1], before: phrase().layers[number - 2] };
}

function stepLook() {
  const { number, layer, before } = decisive();
  const [was, now] = [before.after_compute, layer.after_look];
  drawPhrase(layer.look);
  $("transfo-view").replaceChildren(
    gesture(
      stack(
        addition(layer.numbers.before_look, say("look.added_text"), layer.numbers.after_look),
        paragraph(say("look.addition_text"))
      ),
      stack(
        columns(box(say("look.before_text"), reading(was)), box(say("look.after_text"), reading(now))),
        paragraph(
          say("look.change_text", {
            avant: translated(was[0][0]),
            p_avant: percent(was[0][1]),
            apres: translated(now[0][0]),
            p_apres: percent(now[0][1]),
          })
        )
      )
    ),
    paragraph(
      `${say("look.note_text", {
        tetes: integer(measures.model.heads),
        p: percent(layer.attention[0]),
        dernier: lastWord(),
      })} ${s("added_text", { couches: integer(layerCount()) })}`,
      "llm-note"
    )
  );
  const { arcs, main } = layer.look;
  const isCountry = phrase().country_tokens.includes(main);
  return {
    couche: integer(number),
    dernier: lastWord(),
    cible: quote(isCountry ? countryName() : phrase().tokens[main].trim()),
    p: percent(arcs.find(([index]) => index === main)[1]),
  };
}

// Whether the computation of the decisive layer is what puts the answer first.
const computationDecides = (p) => {
  const layer = p.layers[p.key_layers.decisive - 1];
  return layer.after_look[0][0] !== p.answer && layer.after_compute[0][0] === p.answer;
};

function stepCompute() {
  const { number, layer } = decisive();
  const { answer, answer_output: final } = phrase();
  const [was, now] = [layer.after_look, layer.after_compute];
  const other = measures.phrases.find(computationDecides);
  const effect = computationDecides(phrase())
    ? say("compute.changed_text", {
        premier: translated(was[0][0]),
        second: translated(was[1][0]),
        reponse: translated(answer),
        p: percent(now[0][1]),
      })
    : [
        say("compute.kept_text", {
          pays: quote(countryName()),
          reponse: translated(now[0][0]),
          p_avant: percent(was[0][1]),
          p_apres: percent(now[0][1]),
        }),
        other ? say("compute.try_text", { autre: quote(countryName(other)) }) : "",
      ].join(" ");
  drawPhrase();
  $("transfo-view").replaceChildren(
    gesture(
      stack(
        addition(layer.numbers.after_look, say("compute.added_text"), layer.numbers.after_compute),
        paragraph(say("compute.learned_text"))
      ),
      stack(
        columns(box(say("compute.before_text"), reading(was)), box(say("compute.after_text"), reading(now))),
        paragraph(effect),
        number < layerCount()
          ? paragraph(say("compute.not_final_text", { couches: integer(layerCount()), reponse: translated(answer), p: percent(final) }))
          : ""
      )
    ),
    paragraph(`${s("fragments_text")} ${s("added_text", { couches: integer(layerCount()) })}`, "llm-note")
  );
  return { couche: integer(number), dernier: lastWord() };
}

function stepLayers() {
  const { layers, phases, answer, answer_output: final } = phrase();
  view.layer = Math.min(view.layer ?? phrase().key_layers.decisive, layers.length);
  const group = choices(say("layers.choose_text"));
  group.classList.add("llm-transfo-layers");
  const read = el("div", "llm-transfo-box");
  const cards = el("div", "llm-transfo-phases");
  const span = ({ first, last }) =>
    say(first === last ? "layers.one_text" : last === first + 1 ? "layers.pair_text" : "layers.range_text", {
      de: integer(first),
      a: integer(last),
    });
  const phaseText = ({ key, last }) =>
    say(`layers.phases.${key}_text`, {
      dernier: lastWord(),
      tete: translated(layers[last - 1].after_compute[0][0]),
      reponse: translated(answer),
      p: percent(final),
    });
  cards.append(
    ...phases.map((phase) => {
      const card = box(span(phase), paragraph(phaseText(phase)));
      card.dataset.last = phase.last;
      card.dataset.first = phase.first;
      return card;
    })
  );
  const fill = (spoken) => {
    const top = layers[view.layer - 1].after_compute;
    const title = say("layers.read_text", { couche: integer(view.layer) });
    read.replaceChildren(el("h4", "llm-transfo-box-title", title), reading(top));
    press(group, String(view.layer));
    for (const card of cards.children) {
      card.classList.toggle("is-current", view.layer >= Number(card.dataset.first) && view.layer <= Number(card.dataset.last));
    }
    if (spoken) announce(`${title} : ${wordLabel(top[0][0], [])}, ${percent(top[0][1])}`);
  };
  group.append(
    ...layers.map((_, i) => {
      const node = button(integer(i + 1), String(i + 1), false, () => {
        view.layer = i + 1;
        fill(true);
      });
      node.setAttribute("aria-label", say("layers.one_text", { de: integer(i + 1) }));
      return node;
    })
  );
  fill();
  drawPhrase();
  $("transfo-view").replaceChildren(
    paragraph(say("layers.choose_text"), "llm-label"),
    group,
    read,
    cards,
    paragraph(`${s("fragments_text")} ${s("added_text", { couches: integer(layerCount()) })}`, "llm-note")
  );
  return { couches: integer(layerCount()) };
}

function stepHide() {
  const { answer, answer_output: full, output, hidden, country_tokens, city_tokens } = phrase();
  const { number } = decisive();
  const reponse = translated(answer);
  const names = { country: quote(countryName()), city: quote(s("city_word_text")) };
  const group = choices(say("hide.choose_text"));
  const content = stack();
  const fill = (spoken) => {
    const measured = hidden[view.hidden];
    const at = measured[number - 1].answer;
    const others = measured.filter((_, i) => view.hidden === "city" || i !== number - 1).map((m) => m.answer);
    const highest = Math.max(full, ...measured.map((m) => m.answer));
    const headline = say("hide.headline_text", { reponse, p: percent(full), p_cache: percent(at), couche: integer(number) });
    drawPhrase(null, view.hidden === "country" ? country_tokens : city_tokens);
    // The numbers kept on a narrow screen: the first, each quarter, the decisive layer.
    const marked = [1, ...[1, 2, 3].map((n) => Math.floor((n * measured.length) / 4)), number];
    const chart = el("ol", "llm-transfo-cols");
    chart.setAttribute("aria-label", headline);
    chart.style.setProperty("--layers", measured.length);
    chart.append(
      ...measured.map((m, i) => {
        const column = el("li");
        if (m.answer < full / 2) column.classList.add("is-low");
        if (marked.includes(i + 1)) column.classList.add("is-key");
        const bar = el("i");
        bar.style.height = `${(m.answer / highest) * 100}%`;
        const room = el("span", "llm-transfo-col");
        room.setAttribute("aria-hidden", "true");
        room.append(bar);
        const figure = el("span", "llm-transfo-col-number", integer(i + 1));
        figure.setAttribute("aria-hidden", "true");
        column.append(room, figure, el("span", "llm-sr-only", say("hide.bar_text", { couche: integer(i + 1), p: percent(m.answer) })));
        return column;
      })
    );
    const values = {
      mot: names[view.hidden],
      reponse,
      couche: integer(number),
      p: percent(full),
      p_cache: percent(at),
      min: percent(Math.min(...others)),
      max: percent(Math.max(...others)),
    };
    content.replaceChildren(
      el("h4", "llm-transfo-box-title", headline),
      chart,
      columns(
        box(say("hide.nothing_text"), reading(output)),
        box(say("hide.hidden_text", values), reading(measured[number - 1].candidates))
      ),
      paragraph(say(`hide.${view.hidden}_effect_text`, values)),
      paragraph(`${say("hide.note_text")} ${s("fragments_text")}`, "llm-note")
    );
    press(group, view.hidden);
    if (spoken) announce(headline);
  };
  group.append(
    ...Object.entries(names).map(([key, mot]) =>
      button(say("hide.button_text", { mot }), key, false, () => {
        view.hidden = key;
        fill(true);
        describe(values());
      })
    )
  );
  const values = () => ({ mot: names[view.hidden], dernier: lastWord(), reponse });
  fill();
  $("transfo-view").replaceChildren(group, content);
  return values();
}

// S10 adds the film here, as a sixth step.
const STEPS = [
  { key: "sheets", draw: stepSheets },
  { key: "look", draw: stepLook },
  { key: "compute", draw: stepCompute },
  { key: "layers", draw: stepLayers },
  { key: "hide", draw: stepHide },
];

// ---------- the stage ----------

const stepName = (step) => say(`${step.key}.name_text`, { couches: integer(layerCount()) });

function describe(values) {
  const { key } = STEPS[view.step];
  $("transfo-step-title").textContent = say(`${key}.title_text`, values);
  $("transfo-step-text").textContent = say(`${key}.text_text`, values);
}

function renderStep() {
  $("transfo-status").textContent = "";
  describe(STEPS[view.step].draw());
  [...$("transfo-walk").children].forEach((node, i) => {
    if (i === view.step) node.setAttribute("aria-current", "step");
    else node.removeAttribute("aria-current");
  });
  press($("transfo-countries"), phrase().id);
  const next = STEPS[view.step + 1];
  $("transfo-prev").disabled = view.step === 0;
  $("transfo-next").textContent = next ? s("next_text", { pas: stepName(next) }) : s("restart_text");
}

function goTo(index) {
  view.step = index;
  renderStep();
  $("transfo-step-title").focus(); // scrolls to it when it is out of the screen
}

function renderWalk() {
  $("transfo-walk").replaceChildren(
    ...STEPS.map((step, i) => {
      const node = el("button", "llm-transfo-step", `${integer(i + 1)}. ${stepName(step)}`);
      node.type = "button";
      node.addEventListener("click", () => goTo(i));
      return node;
    })
  );
  $("transfo-countries").replaceChildren(
    ...measures.phrases.map((p, i) =>
      button(countryName(p), p.id, i === view.phrase, () => {
        view.phrase = i;
        renderStep();
        announce(p.prompt);
      })
    )
  );
}

// The sentence of the INPUT is not the one of this stage: one line says so.
export function renderTransfoNote() {
  if (!measures) return;
  const same = $("llm-prompt").value.trim() === phrase().prompt;
  $("transfo-other").hidden = same;
  $("transfo-other").textContent = same ? "" : s("other_text_text");
}

// The stage, drawn again when its texts changed only: a refresh of the page's state (a model
// loaded, a run ended) keeps the step, the focus and the scroll.
export function renderTransfo() {
  if (!measures || !store.content) return;
  const texts = JSON.stringify(store.content.stages.transfo);
  if (texts !== drawnTexts) {
    drawnTexts = texts;
    $("transfo-source").textContent = s("source_text", {
      date: dateTimeFormat({ dateStyle: "long", timeZone: "UTC" }).format(new Date(measures.date)),
      modele: measures.model.name,
      fichier: measures.file,
    });
    renderWalk();
    renderStep();
    $("transfo-stage").hidden = false;
  }
  renderTransfoNote();
}

async function loadMeasures() {
  try {
    const response = await fetch("/api/llm_lab/transformation", { signal: AbortSignal.timeout(MEASURES_TIMEOUT_MS) });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    measures = await response.json();
    $("transfo-error").hidden = true;
    renderTransfo();
  } catch (error) {
    console.warn("transformation:", error);
    $("transfo-error").hidden = false;
    $("transfo-error").textContent = s("unavailable_text");
  }
}

// What the page lends, handed over before its first text.
export function initTransfo(ctx) {
  ({ $, el, text, quote, visibleBlanks, store } = ctx);
}

export function startTransfo() {
  $("transfo-prev").addEventListener("click", () => goTo(Math.max(0, view.step - 1)));
  $("transfo-next").addEventListener("click", () => goTo((view.step + 1) % STEPS.length));
  $("llm-prompt").addEventListener("input", renderTransfoNote);
  new ResizeObserver(() => placeArcs()).observe($("transfo-phrase"));
  document.fonts?.ready.then(() => placeArcs());
  return loadMeasures();
}
