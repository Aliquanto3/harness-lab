// S9: the TRANSFORMATION of the « LLM nu » screen, told in steps on three fixed sentences:
// vectors (`sheets` in the code), attention (`look`), compute, layer after layer, an experiment
// without a number (U8: a word hidden), then the film of every gesture (S10).
//
// The figures come from `GET /api/llm_lab/transformation`, the measures recorded in the witness
// model (AD-1), and every number or word a text quotes is read there. S11: two steps (`LIVE_STEPS`)
// also show the learner's own text, read by the session on this PC, in a document of the same
// shape (`…/transformation/text`). The texts are `stages.transfo` of llm_lab.yaml. What the page
// lends (`initTransfo`) comes from llm.js, once.

import { svgEl } from "./diagram.js";
import { dateTimeFormat, numberFormat, t } from "./i18n.js";
import { icon } from "./icons.js";
import { describedBy, markBlocked } from "./reasons.js";

let $, el, text, quote, visibleBlanks, store, page;

const MEASURES_TIMEOUT_MS = 4000; // the page starts without them past this
const CHECK_TIMEOUT_MS = 45000; // the session gives its own check 30 s
const LIVE_STEPS = ["layers", "film"]; // S11: the steps that also show the learner's text
const READ_WORDS = 3; // the words a reading shows
const ARC_ROOM = 88; // the height kept above the sentence for the arcs, in pixels
const ARC_WIDTH = 22; // the stroke of an arc that would take everything
const SPEEDS = { slow: 2.2, normal: 1, fast: 0.4 }; // the film's, as a factor of its delays
// How long a position stays shown. A key gesture brings a sentence of its own: time to read it at
// « Normal », and the whole text at « Lent »; the others follow the bars, « Pause » lets them be read.
const HOLD_MS = { start: 1200, gesture: 480, key: 9000 };

let measures = null; // the recorded document, once read
// S11: the learner's text. `reading`: the last one read, or null; `wanted`: shown rather than a
// recorded sentence; `check`: the session's answer (null: not known, or asked again); `note`: how
// the last request ended, `{ text, error }`; `ended`: the last `llm_layers_ended`.
// S24: `model`: the id of the larger model chosen, null for the witness (kept by the page only);
// `asked`: the model and state the check was asked for; `loading`: this reading loads its model;
// `back`: why the choice went back to the witness; `failed`: a download's end, `{ id, text }`.
const mine = {
  reading: null, wanted: false, check: null, asking: 0, asked: null, note: null, ended: null,
  model: null, loading: false, back: "", failed: null,
};
let drawnTexts = null; // the texts the stage was drawn with
let drawnMore = null; // the same, for « Pour aller plus loin »
const view = { step: 0, phrase: 0, word: null, layer: null, hidden: "country", position: 0, speed: "normal" };
let film = null; // the film on the screen, `{ timer, pause }`

// ---------- small helpers ----------

// A French quote or a sign never starts a line alone.
const tight = (value) => value.replace(/« /g, "«\u00A0").replace(/ ([»:;?!])/g, "\u00A0$1");
const s = (path, values) => tight(text(`stages.transfo.${path}`, values));
const say = (path, values) => s(`steps.${path}`, values);
const integer = (n) => numberFormat({ maximumFractionDigits: 0 }).format(n);
const twoDecimals = (n, signed = false) =>
  numberFormat({ minimumFractionDigits: 2, maximumFractionDigits: 2, signDisplay: signed ? "always" : "auto" }).format(n);
const percent = (p) => {
  const format = numberFormat({ style: "percent", maximumFractionDigits: 0 });
  return p < 0.01 ? `< ${format.format(0.01)}` : format.format(p);
};
const paragraph = (value, className = "") => el("p", className, value);
const onLiveStep = () => LIVE_STEPS.includes(STEPS[view.step].key);
const live = () => mine.wanted && mine.reading !== null && onLiveStep();
// Everything a step draws comes from here: the recorded measures, or the learner's reading.
const source = () => (live() ? mine.reading : measures);
const phrase = () => (live() ? mine.reading.phrases[0] : measures.phrases[view.phrase]);
const layerCount = () => source().model.layers;
// A token of the sentence, as its chip shows it.
const chipText = (token) => (live() ? readable(token) : token.trim());
const sentenceWord = (token) => (live() ? namedWord(token) : quote(token.trim()));
const lastWord = () => sentenceWord(phrase().tokens.at(-1));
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

// The word in the reader's language (`words`, made for the recorded sentences), or itself.
const translated = (token) => (!live() && store.content.stages.transfo.words[token.trim()]) || readable(token);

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
      const chip = el(hidden.includes(i) ? "s" : "span", "llm-transfo-token", chipText(token));
      if (i === tokens.length - 1) chip.classList.add("is-last");
      return chip;
    })
  );
  host.classList.toggle("has-arcs", Boolean(arcs));
  host.setAttribute("aria-label", s("phrase_label_text", { phrase: prompt }));
  const meaning = live() ? prompt : text(`stages.transfo.phrases.${id}.translation_text`);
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
        paragraph(say("sheets.alone_text"), "llm-transfo-example"),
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
        paragraph(say("look.trial_text")),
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
    paragraph(say("look.order_text"), "llm-transfo-example"),
    paragraph(
      say("look.note_text", { tetes: integer(measures.model.heads), p: percent(layer.attention[0]), dernier: lastWord() }),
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
          ? paragraph(notFinal(layerCount()))
          : ""
      )
    ),
    paragraph(`${s("fragments_text")} ${s("added_text", { couches: integer(layerCount()) })}`, "llm-note")
  );
  return { couche: integer(number), dernier: lastWord() };
}

// Z8: whether the very first token takes the largest share of a look, `p` being the share of the
// thickest line among all but that token.
function firstLeads([first, ...rest], p) {
  return first > Math.max(...rest) && first > p * rest.reduce((sum, a) => sum + a, 0);
}

// Z8: where the answer ends, and which token is first there when it is not the answer.
function notFinal(count) {
  const { answer, answer_output: final, output } = phrase();
  const [tete, p] = output[0];
  return say(tete === answer ? "compute.not_final_text" : "compute.not_final_behind_text", {
    couches: integer(count),
    reponse: translated(answer),
    p: percent(final),
    tete: translated(tete),
    p_tete: percent(p),
  });
}

// The readings before the end are added by the page; on the learner's text, what they are not.
const addedText = (count) =>
  [s("added_text", { couches: integer(count) }), live() ? s("mine.note_text") : ""].filter(Boolean).join(" ");

// S11: what the readings of the learner's text say, and no more: no deciding layer, no span, no
// right answer.
function liveFacts() {
  const { layers, answer, answer_output: final, settled, lead_changes: changes } = phrase();
  const facts = [
    s("mine.head_text", { mot: namedWord(answer), p: percent(final) }),
    settled === null
      ? ""
      : s(settled === layers.length ? "mine.last_only_text" : "mine.settled_text", { couche: integer(settled) }),
    s("mine.changes_text", { n: integer(changes), count: changes }),
  ];
  const node = paragraph(facts.filter(Boolean).join(" "));
  node.id = "transfo-mine-facts";
  return node;
}

function stepLayers() {
  const { layers, phases, answer, answer_output: final } = phrase();
  // The learner's text has no decisive layer: its last one, which is the output.
  view.layer = Math.min(view.layer ?? phrase().key_layers.decisive ?? layers.length, layers.length);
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
    ...(live() ? [liveFacts()] : [cards]),
    paragraph(`${s("fragments_text")} ${addedText(layerCount())}`, "llm-note")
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

// ---------- step 5: the film ----------

// All the film plays, in one place: its readings (the start, then two gestures per layer), its
// bars, the layers it slows down on (none when `key_layers` is absent) and the thickest arcs.
// The number of layers comes from the readings.
const filmSource = () => {
  const { film: frames, layers, key_layers, hidden, answer, answer_output } = phrase();
  return {
    frames,
    layers,
    groups: Object.entries(source().film_groups),
    cities: key_layers?.cities,
    decisive: key_layers?.decisive,
    hidden,
    answer,
    answer_output,
    count: (frames.length - 1) / 2,
    last: frames.length, // one position more than the readings: the word joins the sentence
  };
};

// What a position shows: its layer (0 at the start), its gesture and its reading.
function filmFrame(source, position) {
  const end = position === source.last;
  const at = Math.min(position, source.frames.length - 1);
  const gesture = end ? "end" : !at ? "start" : at % 2 ? "look" : "compute";
  return { gesture, layer: Math.ceil(at / 2), reading: source.frames[at] };
}

const isKeyLayer = (source, layer) => layer > 0 && [source.cities, source.decisive].includes(layer);

// A word inside a sentence: between quotes, but for « (blanc) » and the like.
function namedWord(token) {
  const label = wordLabel(token, []);
  return [s("blank_text"), s("broken_text")].includes(label) ? label : quote(label);
}

// Z8: « the last computation brought the answer back from … to … », only when the last two readings
// show it, the answer first in both.
function lastDrop({ frames, answer }) {
  const [[before, was], [after, now]] = frames.slice(-2).map((frame) => frame.top);
  if (before !== answer || after !== answer || now >= was || percent(now) === percent(was)) return "";
  return say("film.end_drop_text", { reponse: translated(answer), avant: percent(was), apres: percent(now) });
}

function filmTexts(source, { gesture, layer, reading: { top } }) {
  const [token, p] = top;
  const lead = say("film.lead_text", { mot: namedWord(token), p: percent(p) });
  const reponse = translated(source.answer);
  if (gesture === "start") return [say("film.start_text"), `${say("film.start_effect_text", { dernier: lastWord() })} ${lead}`];
  if (gesture === "end") {
    const end = say("film.end_effect_text", { reponse, p: percent(source.answer_output) });
    return [say("film.end_text"), [end, lastDrop(source)].filter(Boolean).join(" ")];
  }
  const title = say(`film.${gesture}_text`, { couche: integer(layer), couches: integer(source.count) });
  if (gesture === "look") {
    const look = source.layers[layer - 1].look;
    if (!look) return [title, `${s("mine.no_arc_text", { dernier: lastWord() })} ${lead}`]; // one or two tokens
    const { arcs, main } = look;
    const isCountry = phrase().country_tokens.includes(main);
    const share = arcs.find(([index]) => index === main)[1];
    const leads = firstLeads(source.layers[layer - 1].attention, share);
    const taken = say(leads ? "film.look_effect_text" : "film.look_effect_other_text", {
      cible: isCountry ? quote(countryName()) : sentenceWord(phrase().tokens[main]),
      p: percent(share),
    });
    if (layer !== source.decisive) return [title, `${taken} ${lead}`];
    const test = say("film.decisive_text", {
      pays: quote(countryName()),
      reponse,
      p: percent(source.answer_output),
      p_cache: percent(source.hidden.country[layer - 1].answer),
    });
    return [title, `${taken} ${lead} ${test}`];
  }
  const effect = say("film.compute_effect_text", { dernier: lastWord() });
  const early = layer === source.cities && token !== source.answer;
  return [title, [effect, lead, early ? say("film.cities_text") : ""].filter(Boolean).join(" ")];
}

// A bar per group of `film_groups`, then all the rest of the vocabulary. A group without a text
// of its own bears the model's word.
function filmBars(source) {
  const firsts = source.groups.map(([, tokens]) => [tokens[0]]);
  const own = store.content.stages.transfo.steps.film.groups;
  const label = ([key, tokens]) => {
    if (own[`${key}_text`]) return say(`film.groups.${key}_text`);
    return tokens[0] === phrase().tokens.at(-1) ? lastWord() : wordLabel(tokens[0], firsts);
  };
  const list = bars([...source.groups.map((group) => [label(group), 0, ""]), [say("film.others_text"), 0, ""]]);
  list.classList.add("is-film");
  const rows = [...list.children];
  // `lead`: the bar the session names on the learner's text, where two tokens may read the same.
  const show = ({ groups, others, top: [token, p], lead }) => {
    const leading = source.groups.findIndex(([key, tokens]) => (lead === undefined ? tokens.includes(token) : key === lead));
    rows.forEach((row, i) => {
      const value = i < source.groups.length ? groups[source.groups[i][0]] : others;
      row.querySelector("i").style.width = `${value * 100}%`;
      row.querySelector(".llm-transfo-value").textContent = percent(value);
      // In front: the row of the likeliest token, not the longest bar (the last one adds up
      // thousands of tokens).
      row.classList.toggle("is-lead", i === (leading < 0 ? rows.length - 1 : leading));
    });
    rows.at(-1).querySelector(".llm-transfo-word").textContent =
      leading < 0 ? say("film.others_named_text", { mot: namedWord(token), p: percent(p) }) : say("film.others_text");
  };
  return { list, show };
}

// A column per layer: the first gesture above, the second below; the slowed layers numbered.
function filmTrack(source) {
  const track = el("div", "llm-transfo-track");
  track.setAttribute("aria-hidden", "true");
  track.style.setProperty("--layers", source.count);
  track.append(
    ...Array.from({ length: source.count }, (_, i) => {
      const column = el("span", "llm-transfo-track-layer");
      column.append(el("i"), el("i"), el("b", "", isKeyLayer(source, i + 1) ? integer(i + 1) : ""));
      return column;
    })
  );
  const show = (position, { layer, gesture }) => {
    [...track.children].forEach((column, i) => {
      column.classList.toggle("is-current", i === layer - 1 && gesture !== "end");
      column.children[0].classList.toggle("is-done", position >= 2 * i + 1);
      column.children[1].classList.toggle("is-done", position >= 2 * i + 2);
    });
  };
  return { track, show };
}

function filmButton(label, icon, onClick) {
  const node = el("button", "llm-transfo-choice", icon);
  node.type = "button";
  node.setAttribute("aria-label", label);
  node.addEventListener("click", onClick);
  return node;
}

function drawFilm() {
  const source = filmSource();
  view.position = Math.min(view.position, source.last);
  const heading = el("h4", "llm-transfo-box-title");
  const effect = paragraph("");
  $("transfo-now").replaceChildren(heading, effect);
  $("transfo-now").hidden = false;
  const { list, show: showBars } = filmBars(source);
  const { track, show: showTrack } = filmTrack(source);

  const slider = el("input", "llm-transfo-slider");
  Object.assign(slider, { type: "range", min: 0, max: source.last, step: 1, id: "transfo-film-position" });
  slider.setAttribute("aria-label", say("film.position_text"));
  const play = el("button", "llm-button-primary");
  play.type = "button";
  play.id = "transfo-film-play";
  const previous = filmButton(say("film.previous_text"), "◀", () => step(-1));
  previous.id = "transfo-film-prev";
  const next = filmButton(say("film.next_text"), "▶", () => step(1));
  next.id = "transfo-film-next";
  const speeds = choices(say("film.speed_text"));
  speeds.id = "transfo-film-speeds";
  // One, two and three arrows, slow to fast: for the eye only, the name stays the word.
  speeds.append(
    ...Object.keys(SPEEDS).map((key, i) => {
      const node = button(say(`film.${key}_text`), key, key === view.speed, () => {
        view.speed = key;
        press(speeds, key);
      });
      node.prepend(...Array.from({ length: i + 1 }, () => icon("play")));
      return node;
    })
  );

  // U8: the message over the drawing while the film is slowed; its place is kept all along the
  // film, so that nothing moves. The status says it, with the text it points to (`tellSlow`).
  const slow = $("transfo-slow");
  slow.replaceChildren(el("span", "", say("film.slowed_text")), icon("arrow-right"));
  slow.hidden = !source.cities && !source.decisive;

  const self = { timer: 0 };
  // The key layer the film is slowed on, or 0: never when it is still.
  const slowedOn = () => {
    const { layer } = filmFrame(source, view.position);
    return self.timer && isKeyLayer(source, layer) ? layer : 0;
  };
  const show = () => {
    const { position } = view;
    const frame = filmFrame(source, position);
    drawPhrase(frame.gesture === "look" ? source.layers[frame.layer - 1].look : null);
    const host = $("transfo-phrase");
    host.classList.add("has-arcs"); // the same height at every gesture
    host.children[phrase().tokens.length - 1].classList.toggle("is-computing", frame.gesture === "compute");
    if (frame.gesture === "end") {
      host.append(el("span", "llm-transfo-token is-new", readable(source.answer)));
      host.scrollLeft = host.scrollWidth;
    }
    [heading.textContent, effect.textContent] = filmTexts(source, frame);
    showBars(frame.reading);
    showTrack(position, frame);
    slider.value = position;
    slider.setAttribute("aria-valuetext", heading.textContent);
    previous.setAttribute("aria-disabled", String(position === 0));
    next.setAttribute("aria-disabled", String(position === source.last));
  };
  const refresh = () => {
    play.textContent = say(self.timer ? "film.pause_text" : view.position === source.last ? "film.again_text" : "film.play_text");
    $("transfo-phrase").classList.toggle("is-playing", Boolean(self.timer));
    slow.classList.toggle("is-on", slowedOn() > 0);
    $("transfo-now").classList.toggle("is-slowed", slowedOn() > 0);
  };
  // Said out of the film only: a sentence twice a second could not be followed.
  const speak = () => announce(`${heading.textContent}. ${effect.textContent}`);
  // U8: but for a key layer, once when the film slows down on it or starts there, and not again at
  // its second gesture nor when the film goes on after a pause there.
  let told = 0;
  const tellSlow = () => {
    if (slowedOn() === told) return;
    told = slowedOn();
    announce(told ? `${say("film.slowed_text")}. ${heading.textContent}. ${effect.textContent}` : "");
  };
  // Moved by hand to another layer: what was told of the last one no longer counts.
  const leaveTold = () => {
    if (filmFrame(source, view.position).layer !== told) told = 0;
  };
  const wait = () => {
    const { layer } = filmFrame(source, view.position);
    const hold = view.position === 0 ? HOLD_MS.start : isKeyLayer(source, layer) ? HOLD_MS.key : HOLD_MS.gesture;
    self.timer = setTimeout(() => {
      view.position += 1;
      show();
      if (view.position < source.last) {
        wait();
        tellSlow();
      } else {
        self.timer = 0;
        speak();
      }
      refresh();
    }, hold * SPEEDS[view.speed]);
  };
  self.pause = () => {
    if (!self.timer) return;
    clearTimeout(self.timer);
    self.timer = 0;
    refresh();
  };
  const step = (by) => {
    self.pause();
    const position = Math.min(source.last, Math.max(0, view.position + by));
    if (position === view.position) return;
    view.position = position;
    leaveTold();
    show();
    refresh();
    speak();
  };
  play.addEventListener("click", () => {
    if (self.timer) {
      self.pause();
      return speak();
    }
    if (view.position === source.last) {
      view.position = 0;
      show();
    }
    announce("");
    wait();
    tellSlow();
    refresh();
  });
  slider.addEventListener("input", () => {
    self.pause();
    view.position = Number(slider.value);
    leaveTold();
    show();
    refresh();
    announce(effect.textContent); // the slider says its own position
  });

  const controls = el("div", "llm-transfo-film-controls");
  controls.append(play, previous, next, slider, speeds);
  const marked = [
    source.cities && say("film.slow_cities_text", { couche: integer(source.cities) }),
    source.decisive && say("film.slow_decisive_text", { couche: integer(source.decisive), pays: quote(countryName()) }),
  ].filter(Boolean);
  const body = columns(
    stack(
      track,
      paragraph([say("film.legend_text"), ...marked].join(" "), "llm-note"),
      paragraph(`${say("film.note_text")} ${addedText(source.count)}`, "llm-note")
    ),
    box(say("film.reading_text"), list)
  );
  body.classList.add("is-film");
  $("transfo-view").replaceChildren(controls, body);
  show();
  refresh();
  film = self;
  return { couches: integer(source.count), gestes: integer(source.frames.length - 1), dernier: lastWord() };
}

const pauseFilm = () => film?.pause();

const STEPS = [
  { key: "sheets", draw: stepSheets },
  { key: "look", draw: stepLook },
  { key: "compute", draw: stepCompute },
  { key: "layers", draw: stepLayers },
  { key: "hide", draw: stepHide, aside: true }, // U8: an experiment, not a step of the model
  { key: "film", draw: drawFilm },
];

// ---------- the stage ----------

const stepName = (step) => say(`${step.key}.name_text`, { couches: integer(layerCount()) });

// The experiment bears no number: the steps after it follow those before.
const walkLabel = (i) => {
  if (STEPS[i].aside) return stepName(STEPS[i]);
  return `${integer(STEPS.slice(0, i + 1).filter(({ aside }) => !aside).length)}. ${stepName(STEPS[i])}`;
};

function describe(values) {
  const { key } = STEPS[view.step];
  $("transfo-step-title").textContent = say(`${key}.title_text`, values);
  $("transfo-step-text").textContent = say(`${key}.text_text`, values);
}

function renderStep() {
  pauseFilm();
  film = null;
  $("transfo-phrase").classList.remove("is-playing");
  $("transfo-now").hidden = true;
  $("transfo-now").classList.remove("is-slowed");
  $("transfo-slow").hidden = true;
  $("transfo-status").textContent = "";
  describe(STEPS[view.step].draw());
  [...$("transfo-walk").children].forEach((node, i) => {
    node.textContent = walkLabel(i); // S24: the count of layers follows the model shown
    if (i === view.step) node.setAttribute("aria-current", "step");
    else node.removeAttribute("aria-current");
  });
  press($("transfo-countries"), phrase().id);
  renderSource();
  renderMine();
  const next = STEPS[view.step + 1];
  $("transfo-prev").disabled = view.step === 0;
  $("transfo-prev").replaceChildren(icon("arrow-left"), s("prev_text"));
  if (next) {
    const pas = next.aside ? say(`${next.key}.next_text`) : stepName(next);
    $("transfo-next").replaceChildren(s("next_text", { pas }), icon("arrow-right"));
  } else $("transfo-next").textContent = s("restart_text");
}

function goTo(index) {
  if (index !== view.step) view.position = 0; // the film starts over
  view.step = index;
  if (!onLiveStep()) mine.wanted = false; // back to the recorded sentence, the reading is kept
  renderStep();
  if (onLiveStep()) {
    askCheck();
    page.refreshWitness(); // S24: the memory, read when the step opens
  }
  $("transfo-step-title").focus(); // scrolls to it when it is out of the screen
}

function renderWalk() {
  $("transfo-walk").replaceChildren(
    ...STEPS.map((_, i) => {
      const node = el("button", `llm-transfo-step${STEPS[i].aside ? " is-aside" : ""}`, walkLabel(i));
      node.type = "button";
      node.addEventListener("click", () => goTo(i));
      return node;
    })
  );
  $("transfo-countries").replaceChildren(
    ...measures.phrases.map((p, i) =>
      button(countryName(p), p.id, i === view.phrase, () => {
        if (live()) view.position = 0; // another sentence, another film
        mine.wanted = false;
        view.phrase = i;
        renderStep();
        announce(p.prompt);
      })
    )
  );
}

// Where the values come from: measured in advance, or computed here at this hour.
function renderSource() {
  const { model, file, date } = source();
  const named = live() && largerModels().some(({ id }) => id === model.id); // S24: not the witness
  $("transfo-tag").textContent = named
    ? s("mine.tag_model_text", { modele: model.name })
    : s(live() ? "mine.tag_text" : "tag_text");
  $("transfo-tag").classList.toggle("is-recorded", !live());
  $("transfo-source").textContent = live()
    ? s(named ? "mine.source_model_text" : "mine.source_text", {
        heure: dateTimeFormat({ timeStyle: "short" }).format(new Date(date)),
        modele: model.name,
        fichier: file,
      })
    : s("source_text", {
        date: dateTimeFormat({ dateStyle: "long", timeZone: "UTC" }).format(new Date(date)),
        modele: model.name,
        fichier: file,
      });
}

// The sentence of the INPUT is not the one of this stage: one line says so. Called by llm.js at
// each change of what may be asked (`renderStep`): the button of the learner's text follows.
export function renderTransfoNote() {
  if (!measures) return;
  const typed = $("llm-prompt").value;
  const same = live() ? typed === phrase().prompt : typed.trim() === phrase().prompt;
  const lines = [];
  if (!same) lines.push(live() ? s("mine.changed_text", { lu: quote(visibleLines(phrase().prompt)) }) : s("other_text_text"));
  if (same && live() && store.step.added.length) lines.push(s("mine.drawn_text"));
  $("transfo-other").hidden = !lines.length;
  $("transfo-other").textContent = lines.join(" ");
  renderMine();
}

// ---------- S11: the learner's text ----------

const visibleLines = (value) => (value.trim() ? value.replace(/\s*\n\s*/g, " ↵ ") : visibleBlanks(value));

// S24: the model that would read the text, the witness by default.
const largerModels = () => store.layerModels || [];
const chosenModel = () => largerModels().find(({ id }) => id === mine.model) ?? store.witness;
const usable = (model) => ["ready", "loaded"].includes(model?.state);
const modelState = () => (usable(chosenModel()) ? "ready" : (chosenModel()?.state ?? "unknown"));
const askedFor = () => `${mine.model ?? ""}:${modelState()}`;
const shortName = (model) => (model?.label_text || "").replace(/ \(.*$/, "");

// Why no reading can start now, or null. (Another request in flight only greys the button.)
function mineReason() {
  if (modelState() !== "ready") return chosenModel()?.reason_text || s("mine.checking_text");
  if (!mine.check) return s("mine.checking_text");
  if (!mine.check.available) return mine.check.reason_text;
  const busy = page.witnessBusy();
  if (busy) return busy;
  if (!$("llm-prompt").value) return s("mine.empty_text", { limite: integer(mine.check.token_limit) });
  return null;
}

// The choice goes back to the witness, and says why, once its model can no longer read. Never while
// the session works (its memory moves), and nothing is read again by itself.
function settleModel() {
  if (mine.model === null || store.pending.layers || page.witnessBusy()) return;
  const model = chosenModel();
  const refused = mine.check && !mine.check.available;
  if (model !== store.witness && usable(model) && !refused) return;
  const raison = (refused ? mine.check.reason_text : model.reason_text) || "";
  mine.back = s("mine.back_text", { defaut: shortName(store.witness), modele: mine.label, raison });
  mine.model = null;
  mine.check = null;
  askCheck();
}

function chooseModel(model) {
  if (store.pending.layers || (model.id === store.witness.id ? null : model.id) === mine.model) return;
  mine.model = model.id === store.witness.id ? null : model.id;
  mine.label = shortName(model);
  mine.back = "";
  mine.note = null;
  mine.check = null;
  askCheck();
}

async function downloadModel(id) {
  const { download } = largerModels().find((model) => model.id === id) ?? {};
  if (!download || page.witnessBusy() || page.anyPending()) return;
  mine.failed = null;
  const answer = await page.post("/api/intentions/download_model", { target: download.target });
  if (!answer.ok) mine.failed = { id, text: page.refusalText(answer) };
  page.refreshWitness();
}

// A download that failed, from the stream: `target` is its `download_model` target.
export function transfoDownloadFailed(target, message) {
  const id = largerModels().find((model) => target === `llm_layers:${model.id}`)?.id;
  if (!id) return;
  mine.failed = { id, text: message };
  renderMine();
}

// S24: the application was reset (from another tab too): so is the choice, read or not. The
// session forgot the learner's text (S11): its reading leaves the screen too.
export function transfoReset() {
  const shown = mine.wanted && mine.reading !== null;
  Object.assign(mine, { reading: null, wanted: false, note: null, back: "", failed: null, model: null, check: null });
  mine.asking += 1; // a check asked before the reset answers for what is gone
  if (shown) renderStep();
  renderTransfoNote();
  if (onLiveStep()) askCheck();
}

let modelNodes = null; // `{ key, group, lines }`: built once, then updated under the focus

function buildModels(key, models) {
  const group = choices(s("mine.models_label_text"));
  group.append(...models.map((model) => button(shortName(model), model.id, false, () => chooseModel(model))));
  const lines = new Map();
  for (const { id } of models.slice(1)) {
    const line = el("div", "llm-transfo-model");
    const why = el("p", "llm-note");
    why.id = `transfo-model-${lines.size + 1}-why`;
    const get = el("button", "llm-button-secondary");
    get.type = "button";
    get.addEventListener("click", () => downloadModel(id));
    const stop = el("button", "llm-button-secondary", s("mine.stop_text"));
    stop.type = "button";
    stop.addEventListener("click", () => page.stop());
    line.append(why, get, stop);
    lines.set(id, { line, why, get, stop });
  }
  $("transfo-models-list").replaceChildren(group, ...[...lines.values()].map(({ line }) => line));
  modelNodes = { key, group, lines };
}

// The witness, then the larger models: one that cannot read is greyed, why and its download below.
function renderModels() {
  const larger = largerModels();
  const host = $("transfo-models");
  host.hidden = !larger.length || !store.witness?.id;
  if (host.hidden) return;
  const models = [store.witness, ...larger];
  const key = JSON.stringify([s("mine.models_label_text"), models.map(({ id, label_text }) => [id, label_text])]);
  if (key !== modelNodes?.key) buildModels(key, models);
  $("transfo-models-name").textContent = s("mine.model_text", { modele: shortName(chosenModel()) });
  press(modelNodes.group, mine.model ?? store.witness.id);
  const running = Boolean(store.pending.layers);
  const busy = Boolean(page.witnessBusy());
  models.forEach((model, i) => {
    const node = modelNodes.group.children[i];
    const lines = modelNodes.lines.get(model.id);
    const off = Boolean(lines) && !usable(model);
    if (lines) {
      const { line, why, get, stop } = lines;
      const failed = mine.failed?.id === model.id && model.state === "absent" ? mine.failed.text : "";
      const said = [failed, model.reason_text, model.download?.note_text].filter(Boolean).join(" ");
      if (why.textContent !== said) why.textContent = said;
      line.hidden = !off;
      get.hidden = !model.download;
      get.textContent = model.download?.label_text || "";
      markBlocked(get, busy || page.anyPending(), "llm-busy", busy);
      stop.hidden = model.state !== "downloading";
      describedBy(node, why.id, off);
    }
    markBlocked(node, off || running, "transfo-mine-status", running);
  });
}

function renderMine() {
  const show = onLiveStep();
  $("transfo-mine").hidden = !show;
  $("transfo-mine-box").hidden = !show;
  if (!show) return;
  settleModel();
  renderModels();
  // The model arrived, left, or its file changed: the check is asked again.
  if (mine.asked !== null && mine.asked !== askedFor()) askCheck();
  const running = Boolean(store.pending.layers);
  const reason = running ? null : mineReason();
  const greyed = running || Boolean(reason) || page.anyPending();
  const button = $("transfo-mine");
  button.textContent = s(mine.reading ? "mine.mine_text" : "mine.try_text");
  button.setAttribute("aria-pressed", String(live()));
  // A text already read stays shown whatever happens to the engine since.
  markBlocked(button, !mine.reading && greyed, "transfo-mine-status", Boolean(reason));
  const again = $("transfo-mine-again");
  // Another text, or another model than the one that read this one.
  const { id } = mine.reading?.model ?? {};
  again.hidden = !live() || ($("llm-prompt").value === phrase().prompt && id === (chosenModel()?.id ?? id));
  markBlocked(again, greyed, "transfo-mine-status", Boolean(reason));
  const asks = !mine.reading || !again.hidden; // a request may start from here
  const status = $("transfo-mine-status");
  const said = running ? runningText() : [mine.back, (asks && reason) || mine.note?.text].filter(Boolean).join(" ");
  if (status.textContent !== said) status.textContent = said;
  status.classList.toggle("is-error", !running && !(asks && reason) && Boolean(mine.note?.error));
  const stop = $("transfo-mine-stop");
  if (!running && document.activeElement === stop) button.focus(); // it goes away under the focus
  stop.hidden = !running;
}

const runningText = () =>
  mine.model === null ? s("mine.running_text") : s(mine.loading ? "mine.loading_model_text" : "mine.running_model_text", { modele: mine.label });

// Whether the layers can be read here: the session tries it apart from itself, about a second the
// first time, then answers at once. Asked when one of the two steps opens. It also says whether a
// reading is kept: after a reload, or once the application was reset.
async function askCheck() {
  mine.asked = askedFor();
  if (modelState() !== "ready") {
    mine.check = null;
    return renderMine();
  }
  const ticket = (mine.asking += 1);
  const { reading: known } = mine;
  if (!mine.check?.available) mine.check = null;
  renderMine();
  let answer;
  try {
    const query = mine.model === null ? "" : `?model=${encodeURIComponent(mine.model)}`;
    const response = await fetch(`/api/llm_lab/transformation/check${query}`, { signal: AbortSignal.timeout(CHECK_TIMEOUT_MS) });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    answer = await response.json();
  } catch {
    answer = { available: false, reason_text: t("common.unreachable") };
  }
  if (ticket !== mine.asking) return;
  mine.check = answer;
  // Dropped only when it was there before the question: one may have ended meanwhile.
  if (answer.read === false && known && mine.reading === known && !store.pending.layers) {
    mine.reading = null;
    mine.note = null;
    if (mine.model !== null) {
      mine.model = null; // S24: the application was reset, the choice too
      askCheck();
    }
    if (mine.wanted) {
      mine.wanted = false;
      return renderStep();
    }
  } else if (answer.read && !mine.reading && !store.pending.layers) await fetchReading();
  renderTransfoNote();
}

async function fetchReading() {
  try {
    const response = await fetch("/api/llm_lab/transformation/text");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    mine.reading = await response.json();
    return true;
  } catch {
    return false;
  }
}

function showReading() {
  if (!live()) {
    view.position = 0;
    view.layer = null;
  }
  mine.wanted = true;
  renderStep();
  renderTransfoNote();
}

async function readMine() {
  if (mineReason() || page.anyPending()) return;
  const value = $("llm-prompt").value;
  pauseFilm();
  mine.wanted = true;
  mine.note = null;
  mine.back = "";
  mine.loading = chosenModel().state !== "loaded";
  store.pending.layers = "…";
  page.renderBusy();
  const answer = await page.post("/api/intentions/llm_layers", { text: value, ...(mine.model !== null && { model: mine.model }) });
  if (!answer.ok) {
    store.pending.layers = null;
    if (!mine.reading) mine.wanted = false; // the recorded sentence is still the one drawn
    mine.note = { text: page.refusalText(answer), error: true };
    page.renderBusy();
    askCheck();
    page.refreshWitness();
    return;
  }
  store.pending.layers = answer.body.request_id;
  if (mine.ended?.request_id === answer.body.request_id) finish(mine.ended);
  else page.renderBusy();
}

// `llm_layers_ended`, from the stream: another tab's is left aside.
export function transfoEvent(payload) {
  mine.ended = payload;
  if (store.pending.layers === payload.request_id) finish(payload);
}

async function finish({ status, message_text: message }) {
  let done = status === "completed";
  if (done) done = await fetchReading();
  store.pending.layers = null;
  if (!mine.reading) mine.wanted = false; // the recorded sentence is still the one drawn
  mine.note = done ? null : { text: status === "completed" ? t("common.unreachable") : message || "", error: status === "error" };
  if (done && mine.wanted && onLiveStep()) {
    view.position = 0;
    view.layer = null;
    renderStep();
    announce(message || "");
  }
  page.renderBusy();
  renderTransfoNote();
  if (status === "error") askCheck(); // the button may stay greyed until a restart
}

// « Pour aller plus loin »: the only place with the real names. Its links ask for nothing until
// they are clicked.
function renderMore() {
  const { names, blocks } = store.content.stages.transfo.more;
  const list = el("dl", "llm-transfo-names");
  for (const { screen_text, name_text } of names) list.append(el("dt", "", screen_text), el("dd", "", tight(name_text)));
  const block = (title, ...content) => {
    const node = el("div");
    node.append(el("h3", "llm-transfo-box-title", title), ...content);
    return node;
  };
  $("transfo-more-body").replaceChildren(
    block(s("more.names_title_text"), list),
    ...blocks.map(({ title_text, facts }) =>
      block(
        title_text,
        ...facts.map(({ fact_text, link_text, url }) => {
          const node = el("p", "", `${tight(fact_text)} (`);
          const link = el("a", "llm-link", tight(link_text));
          link.href = url;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.append(el("span", "llm-sr-only", ` (${s("more.new_tab_text")})`));
          node.append(link, ")");
          return node;
        })
      )
    )
  );
}

// The stage, drawn again when its texts changed only: a refresh of the page's state (a model
// loaded, a run ended) keeps the step, the focus and the scroll.
export function renderTransfo() {
  if (!store.content) return;
  const texts = JSON.stringify(store.content.stages.transfo);
  if (texts !== drawnMore) {
    drawnMore = texts;
    renderMore();
  }
  if (!measures) return;
  if (texts !== drawnTexts) {
    drawnTexts = texts;
    renderWalk();
    renderStep();
    $("transfo-stage").hidden = false;
    mine.note = null; // said in the former language
    mine.back = "";
    mine.failed = null;
    if (onLiveStep()) askCheck();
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
  page = ctx; // S11: `post`, `refusalText`, `witnessBusy`, `anyPending`, `renderBusy`, `stop`; S24: `refreshWitness`
}

export function startTransfo() {
  $("transfo-prev").addEventListener("click", () => goTo(Math.max(0, view.step - 1)));
  $("transfo-next").addEventListener("click", () => goTo((view.step + 1) % STEPS.length));
  $("llm-prompt").addEventListener("input", () => {
    if (!store.pending.layers) mine.note = null; // said of the former text
    renderTransfoNote();
  });
  $("transfo-mine").addEventListener("click", () => (mine.reading ? showReading() : readMine()));
  $("transfo-mine-again").addEventListener("click", readMine);
  $("transfo-mine-stop").addEventListener("click", () => page.stop());
  new ResizeObserver(() => {
    if (!$("transfo-phrase").clientWidth) pauseFilm(); // the other sub-tab is shown
    placeArcs();
  }).observe($("transfo-phrase"));
  document.addEventListener("visibilitychange", () => document.hidden && pauseFilm());
  window.addEventListener("pagehide", pauseFilm);
  document.fonts?.ready.then(() => placeArcs());
  return loadMeasures();
}
