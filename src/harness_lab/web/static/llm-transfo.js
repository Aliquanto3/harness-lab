// S4: the TRANSFORMATION of the « LLM nu » screen, moved as is out of llm.js (S9 rewrites it).
// What it reads from the screen is handed over by llm.js (`initTransfo`), once.

import { svgEl } from "./diagram.js";
import { numberFormat, t } from "./i18n.js";
import { iconEl as pictoEl } from "./icons.js"; // C6 (K-06, I-17)

let $, el, text, quote, visibleBlanks, decimals, store, inputTokens, exampleTokens;

export function initTransfo(ctx) {
  ({ $, el, text, quote, visibleBlanks, decimals, store, inputTokens, exampleTokens } = ctx);
}

// ---------- lot 6 (2026-10-04): stage 2, TRANSFORMATION (illustrative) ----------
//
// Drawn in SVG on a handful of tokens (the last 5 of the INPUT) and 8 numbers per vector,
// seeded pseudo-random states (the same text, the same drawing): the engine exposes neither
// the attention weights nor the hidden states, which the note under the canvas says. Only
// the panel's dimensions are read (`llm_tokenized.dimensions`, AD-1), and the banner of a
// hybrid or a mixture of experts (`dimensions.architecture`, D4).

export const TRANSFO_STEPS = [
  { key: "embed", state: 0, layer: -1 },
  { key: "attention", state: 1, layer: 0 },
  { key: "mlp", state: 2, layer: 0 },
  { key: "attention_2", state: 3, layer: 1 },
  { key: "mlp_2", state: 4, layer: 1 },
  { key: "skip", state: 5, layer: "last" },
  { key: "final", state: 5, layer: "end" },
];
const DRAWN_TOKENS = 5; // the last tokens drawn
const DRAWN_NUMBERS = 8; // the numbers drawn per vector
// The last token's attention over five tokens, layer 1 then layer 2 (other weights), and the
// hidden neurons lit by each layer's MLP: illustrative, as the note says.
const ATTENTION_FIVE = [
  [0.06, 0.44, 0.14, 0.24, 0.12],
  [0.3, 0.08, 0.36, 0.1, 0.16],
];
const LIT_NEURONS = [
  [2, 5, 6, 11, 13],
  [0, 4, 8, 9, 14],
];
const CELL = 15; // a vector's cell, in the viewBox's units
const VECTOR_Y = 262; // the vectors' top
const integerPercent = () => numberFormat({ style: "percent", maximumFractionDigits: 0 });

function seeded(seed) {
  let state = seed >>> 0 || 7;
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 4294967296;
  };
}

// What the TRANSFORMATION draws: its tokens (the INPUT's last ones, or the example's), the
// figures read, the architecture, and the illustrative states and weights.
function transfoModel() {
  const p = store.tokenized;
  const real = inputTokens();
  const example = !real.length;
  // The example's ids too (correction C, 2026-10-05): the same columns as the INPUT's example.
  const all = example ? exampleTokens() : real;
  const tokens = all.slice(-DRAWN_TOKENS);
  const seed = tokens.reduce((s, token) => (Math.imul(s, 31) + (token.id ?? token.text.length) + 1) >>> 0, 7);
  const random = seeded(seed);
  const n = tokens.length;
  const states = [
    tokens.map(() => Array.from({ length: DRAWN_NUMBERS }, () => random() * 2 - 1)),
  ];
  for (let s = 1; s <= 5; s += 1) {
    states.push(states[s - 1].map((v) => v.map((x) => Math.max(-1, Math.min(1, 0.55 * x + 0.45 * (random() * 2 - 1))))));
  }
  const layerWeights = (layer) => {
    if (n === ATTENTION_FIVE[layer].length) return ATTENTION_FIVE[layer];
    const raw = tokens.map((_, i) => (i === n - 1 ? 0.6 : 0.2 + random()));
    const total = raw.reduce((a, b) => a + b, 0) || 1;
    return raw.map((w) => w / total);
  };
  const weights = layerWeights(0);
  const weights2 = layerWeights(1);
  const dims = p?.exact ? p.dimensions : null;
  return {
    tokens,
    example,
    dims,
    figures: dims?.figures_text || {},
    arch: dims?.architecture || null,
    label: p?.model_label || store.activeModel?.label || "",
    states,
    weights,
    weights2,
  };
}

export const shownToken = (token) => quote(token.text.trim() || visibleBlanks(token.text));

// The step's text, its figures and tokens placed.
function transfoText(step, model) {
  const s = (path, values) => text(`stages.transfo.${path}`, values);
  const n = model.tokens.length;
  const last = model.tokens[n - 1];
  let body;
  if (step.key === "attention" && n < 2) {
    body = s("attention_alone_text", { dernier: last ? shownToken(last) : "" });
  } else if (step.key === "attention") {
    const target = model.weights.slice(0, n - 1).reduce((best, w, i, all) => (w > all[best] ? i : best), 0);
    body = s("steps.attention.text_text", { dernier: shownToken(last), cible: shownToken(model.tokens[target]) });
  } else if (step.key === "skip" && !model.figures.layer_count) {
    body = s("skip_unknown_text");
  } else {
    body = s(`steps.${step.key}.text_text`, { couches: model.figures.layer_count || "" });
  }
  if ((step.key === "mlp" || step.key === "mlp_2") && isMoe(model.arch)) body += ` ${s("moe_mlp_text")}`;
  return body;
}

// Six expert numbers spread evenly below the model's count (a fixed list when unknown).
function expertNumbers(count) {
  if (!count) return [3, 17, 42, 66, 90, 121];
  return Array.from({ length: 6 }, (_, e) => Math.floor(((e + 0.5) * count) / 6));
}

const isMoe = (arch) => Boolean(arch && (arch.family === "moe" || (arch.expert_count || 0) > 1));

function svgText(x, y, value, className = "", anchor) {
  const node = svgEl("text", { x, y, class: className });
  if (anchor) node.setAttribute("text-anchor", anchor);
  node.textContent = value;
  return node;
}

// The canvas of step `step`: the tokens and ids at the top, the vectors at the bottom
// (`from`: the states to start from, moved to the step's by a CSS transition).
function drawTransfo(step, model, from) {
  const svg = $("transfo-svg");
  const unknown = text("vectorization.unknown_text") || t("llm.unknown");
  const label = (path, values) => text(`stages.transfo.labels.${path}`, values);
  const { tokens, figures } = model;
  const n = tokens.length;
  const width = figures.embedding_length || unknown;
  const vocab = figures.vocab_size || unknown;
  const parts = [];
  const defs = svgEl("defs");
  const marker = svgEl("marker", {
    id: "transfo-arrowhead",
    viewBox: "0 0 10 10",
    refX: 8,
    refY: 5,
    markerWidth: 7,
    markerHeight: 7,
    orient: "auto",
  });
  marker.append(svgEl("path", { class: "llm-transfo-arrowhead", d: "M0,0 L10,5 L0,10 z" }));
  defs.append(marker);
  parts.push(defs);
  const left = 160;
  const span = Math.min(100, 400 / Math.max(n - 1, 1));
  const X = (i) => left + i * span;
  const focus = step.key === "final";
  // Each text alone in its group, or over the shape it sits on: the contrast sweep reads it
  // against that shape only.
  const texts = svgEl("g");
  tokens.forEach((token, i) => {
    const shown = visibleBlanks(token.text);
    const w = Math.max(34, shown.length * 8.2 + 12);
    const chip = svgEl("g", focus && i < n - 1 ? { class: "is-faded" } : {});
    chip.append(
      svgEl("rect", {
        class: `llm-transfo-chip${i % 2 ? " is-odd" : ""}`,
        x: X(i) + CELL / 2 - w / 2,
        y: 6,
        width: w,
        height: 24,
        rx: 8,
      }),
      svgText(X(i) + CELL / 2, 23, shown, "t-code", "middle")
    );
    parts.push(chip);
    const id = svgEl("g", focus && i < n - 1 ? { class: "is-faded" } : {});
    id.append(svgText(X(i) + CELL / 2, 46, token.id === null ? "…" : String(token.id), "t-num t-soft", "middle"));
    parts.push(id);
  });
  texts.append(
    svgText(8, 23, label("tokens_text"), "t-label"),
    svgText(8, 46, label("ids_text"), "t-label"),
    svgText(8, VECTOR_Y + 10, label("vectors_text"), "t-label"),
    svgText(8, VECTOR_Y + 28, label("drawn_text", { n: decimals().format(DRAWN_NUMBERS) }), "t-soft"),
    svgText(8, VECTOR_Y + 44, label("of_text", { dimension: width }), "t-soft")
  );
  const last = n - 1;
  const lastX = X(last) + CELL / 2;
  if (step.key === "embed") {
    const table = svgEl("g");
    table.append(svgEl("rect", { class: "llm-transfo-table", x: 8, y: 66, width: 124, height: 140, rx: 6 }));
    for (let r = 0; r < 13; r += 1) {
      table.append(svgEl("line", { class: "llm-transfo-wire is-faint", x1: 8, x2: 132, y1: 76 + r * 10, y2: 76 + r * 10 }));
    }
    tokens.forEach((token, i) => {
      const row = 78 + (((token.id ?? token.text.length * 5) * 7) % 12) * 10;
      table.append(svgEl("rect", { class: "llm-transfo-row", x: 10, y: row - 3, width: 120, height: 6, rx: 2 }));
      table.append(
        svgEl("path", {
          class: "llm-transfo-wire is-dashed",
          d: `M132,${row} C${X(i) - 20},${row} ${X(i) + CELL / 2},${(row + VECTOR_Y) / 2} ${X(i) + CELL / 2},${VECTOR_Y - 10}`,
          "marker-end": "url(#transfo-arrowhead)",
        })
      );
    });
    parts.push(table);
    texts.append(svgText(10, 222, label("table_text"), "t-label"));
    // D3 (claude-code-84): never « inconnue lignes × inconnue » when the model says neither figure.
    if (figures.vocab_size && figures.embedding_length) {
      texts.append(svgText(10, 238, label("table_rows_text", { vocabulaire: vocab, dimension: width }), "t-soft"));
    }
  } else if (step.key === "attention" || step.key === "attention_2") {
    const arcs = svgEl("g");
    const w = step.layer === 1 ? model.weights2 : model.weights; // layer 2: other weights
    tokens.forEach((_, i) => {
      if (i === last) return;
      const x1 = X(i) + CELL / 2;
      const h = 60 + (last - i) * 28;
      arcs.append(
        svgEl("path", {
          class: "llm-transfo-arc",
          d: `M${x1},${VECTOR_Y - 26} C${x1},${VECTOR_Y - 26 - h} ${lastX},${VECTOR_Y - 26 - h} ${lastX - 6},${VECTOR_Y - 8}`,
          "stroke-width": 1 + w[i] * 18,
        })
      );
      texts.append(svgText(x1, VECTOR_Y - 14, integerPercent().format(w[i]), "t-num", "middle"));
    });
    arcs.append(
      svgEl("path", {
        class: "llm-transfo-arc",
        d: `M${lastX - 4},${VECTOR_Y - 8} C${lastX - 22},${VECTOR_Y - 46} ${lastX + 22},${VECTOR_Y - 46} ${lastX + 4},${VECTOR_Y - 8}`,
        "stroke-width": 1 + w[last] * 18,
      })
    );
    parts.push(arcs);
    texts.append(svgText(lastX + 22, VECTOR_Y - 30, label("self_text", { p: integerPercent().format(w[last]) }), "t-num"));
    const heads = figures.head_count
      ? text("stages.transfo.panel.heads_text", { tetes: figures.head_count })
      : unknown;
    texts.append(svgText(8, 74, label("attention_text", { dernier: shownToken(tokens[last]), tetes: heads }), "t-soft"));
  } else if (step.key === "mlp" || step.key === "mlp_2") {
    const x0 = X(last) + CELL + 40;
    const xs = [x0, x0 + 95, x0 + 190];
    const hidden = 16;
    const ys = (k) => VECTOR_Y + 4 + (k + 0.5) * ((DRAWN_NUMBERS * 17 - 8) / DRAWN_NUMBERS);
    const yh = (k) => 112 + (k + 0.5) * (290 / hidden); // the hidden layer: wider than the vector
    const net = svgEl("g");
    if (isMoe(model.arch)) {
      const arch = model.arch.figures_text || {};
      texts.append(svgText(x0 - 10, 96, label("moe_title_text"), "t-label"));
      texts.append(
        svgText(
          x0 - 10,
          110,
          arch.expert_used_count
            ? label("moe_drawn_text", { actifs: arch.expert_used_count, experts: arch.expert_count })
            : label("moe_drawn_any_text", { experts: arch.expert_count || unknown }),
          "t-soft"
        )
      );
      expertNumbers(model.arch.expert_count).forEach((number, e) => {
        const on = e === 1 || e === 4;
        const y = 126 + e * 46;
        net.append(
          svgEl("path", {
            class: `llm-transfo-wire${on ? "" : " is-dashed is-faint"}`,
            d: `M${X(last) + CELL + 4},${VECTOR_Y + 68} L${x0 + 60},${y + 9}`,
          })
        );
        const expert = svgEl("g");
        expert.append(
          svgEl("rect", { class: `llm-transfo-expert${on ? " is-on" : ""}`, x: x0 + 60, y, width: 140, height: 18, rx: 5 }),
          svgText(x0 + 70, y + 13, label(on ? "expert_active_text" : "expert_text", { n: String(number) }), "t-soft")
        );
        parts.push(expert);
      });
      texts.append(svgText(8, 74, label("moe_note_text"), "t-soft"));
    } else {
      const lit = new Set(LIT_NEURONS[step.layer === 1 ? 1 : 0]); // layer 2: another network
      for (let i = 0; i < DRAWN_NUMBERS; i += 1) {
        for (let h = 0; h < hidden; h += 1) {
          net.append(svgEl("line", { class: "llm-transfo-synapse", x1: xs[0], y1: ys(i), x2: xs[1], y2: yh(h) }));
          net.append(svgEl("line", { class: "llm-transfo-synapse", x1: xs[1], y1: yh(h), x2: xs[2], y2: ys(i) }));
        }
      }
      for (let i = 0; i < DRAWN_NUMBERS; i += 1) {
        net.append(svgEl("circle", { class: "llm-transfo-neuron", cx: xs[0], cy: ys(i), r: 5 }));
        net.append(svgEl("circle", { class: "llm-transfo-neuron", cx: xs[2], cy: ys(i), r: 5 }));
      }
      for (let h = 0; h < hidden; h += 1) {
        net.append(svgEl("circle", { class: `llm-transfo-neuron${lit.has(h) ? " is-on" : ""}`, cx: xs[1], cy: yh(h), r: 4.5 }));
      }
      net.append(
        svgEl("path", {
          class: "llm-transfo-wire",
          d: `M${X(last) + CELL + 4},${VECTOR_Y + 68} H${xs[0] - 9}`,
          "marker-end": "url(#transfo-arrowhead)",
        })
      );
      const mlp = mlpFigure(model, unknown);
      texts.append(
        svgText(xs[0] - 6, 84, label("mlp_title_text", { entree: decimals().format(DRAWN_NUMBERS), cachee: decimals().format(hidden) }), "t-label"),
        svgText(xs[0] - 6, 100, label("mlp_real_text", { mlp }), "t-soft"),
        svgText(xs[0], VECTOR_Y - 12, label("input_text"), "t-soft", "middle"),
        svgText(xs[2], VECTOR_Y - 12, label("output_text"), "t-soft", "middle"),
        svgText(8, 74, label("mlp_note_text"), "t-soft")
      );
    }
    parts.push(net);
  } else if (step.key === "skip") {
    const stack = svgEl("g");
    for (let k = 5; k >= 0; k -= 1) {
      stack.append(
        svgEl("rect", {
          class: "llm-transfo-layer",
          x: X(0) - 14 + k * 10,
          y: 96 + k * 18,
          width: X(last) - X(0) + CELL + 28,
          height: 34,
          rx: 8,
          opacity: (1 - k * 0.12).toFixed(2),
        })
      );
    }
    parts.push(stack);
    const layersLabel = svgEl("g");
    layersLabel.append(
      svgText(
        X(0),
        84,
        figures.layer_count ? label("layers_text", { couches: figures.layer_count }) : label("layers_unknown_text"),
        "t-num"
      )
    );
    parts.push(layersLabel);
  } else if (step.key === "final") {
    const out = svgEl("g");
    out.append(
      svgEl("path", {
        class: "llm-transfo-wire",
        d: `M${lastX},${VECTOR_Y + DRAWN_NUMBERS * 17 + 4} V414`,
        "marker-end": "url(#transfo-arrowhead)",
      })
    );
    parts.push(out);
    texts.append(svgText(lastX - 14, 412, label("final_text", { vocabulaire: vocab }), "t-num", "end"));
  }
  parts.push(texts);
  // The vectors: drawn with the states to start from, then moved to the step's.
  const cells = [];
  const now = model.states[step.state];
  tokens.forEach((_, i) => {
    const group = svgEl("g", focus && i < last ? { class: "is-faded" } : {});
    group.append(
      svgEl("rect", {
        class: `llm-transfo-frame${focus && i === last ? " is-focus" : ""}`,
        x: X(i) - 3,
        y: VECTOR_Y - 3,
        width: CELL + 6,
        height: DRAWN_NUMBERS * 17 + 3,
        rx: 4,
      })
    );
    for (let d = 0; d < DRAWN_NUMBERS; d += 1) {
      const v = (from || now)[i][d];
      const cell = svgEl("rect", {
        class: `llm-transfo-cell ${v >= 0 ? "is-positive" : "is-negative"}`,
        x: X(i),
        y: VECTOR_Y + d * 17,
        width: CELL,
        height: CELL,
        rx: 2,
        "fill-opacity": (0.15 + Math.abs(v) * 0.85).toFixed(2),
      });
      cells.push([cell, i, d]);
      group.append(cell);
    }
    parts.push(group);
  });
  svg.replaceChildren(...parts);
  if (from) {
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        for (const [cell, i, d] of cells) {
          const v = now[i][d];
          cell.setAttribute("class", `llm-transfo-cell ${v >= 0 ? "is-positive" : "is-negative"}`);
          cell.setAttribute("fill-opacity", (0.15 + Math.abs(v) * 0.85).toFixed(2));
        }
      })
    );
  }
}

// « 2 048 → 6 144 → 2 048 », or a mixture of experts' « 128 experts de 2 048 → 768 → 2 048,
// 8 actifs par token » (figures received; « inconnue » for what is not read).
function mlpFigure(model, unknown) {
  const s = (path, values) => text(`stages.transfo.panel.${path}`, values);
  const arch = model.arch?.figures_text || {};
  const dimension = model.figures.embedding_length || unknown;
  const largeur = arch.feed_forward_length || unknown;
  if (isMoe(model.arch)) {
    return arch.expert_used_count
      ? s("moe_text", { experts: arch.expert_count, dimension, largeur, actifs: arch.expert_used_count })
      : s("moe_any_text", { experts: arch.expert_count || unknown, dimension, largeur });
  }
  return s("mlp_text", { dimension, largeur });
}

// The panel: « En vrai, pour {modèle} », the stack of layers, the banner, the note.
function renderTransfoPanel(step, model) {
  const s = (path, values) => text(`stages.transfo.panel.${path}`, values);
  const unknown = text("vectorization.unknown_text") || t("llm.unknown");
  const { figures, arch } = model;
  const archFigures = arch?.figures_text || {};
  const width = figures.embedding_length || unknown;
  const vocab = figures.vocab_size || unknown;
  const heads = !figures.head_count
    ? unknown
    : archFigures.kv_head_count
      ? s("heads_kv_text", { tetes: figures.head_count, kv: archFigures.kv_head_count })
      : s("heads_text", { tetes: figures.head_count });
  const mlp = mlpFigure(model, unknown);
  const facts = $("transfo-facts");
  const title = el("p", "llm-transfo-facts-title", s("facts_title_text", { modele: model.label || unknown }));
  // No dimension read (a cloud model): one line says so, not « inconnue » in every fact.
  if (!figures.embedding_length && !figures.vocab_size && !figures.layer_count) {
    facts.replaceChildren(title, el("p", "", s("unknown_text")));
  } else facts.replaceChildren(
    title,
    el("p", "", s("width_text", { dimension: width })),
    el(
      "p",
      "",
      figures.embedding_params
        ? s("table_text", { vocabulaire: vocab, dimension: width, parametres: figures.embedding_params })
        : s("table_only_text", { vocabulaire: vocab, dimension: width })
    ),
    el(
      "p",
      "",
      figures.layer_count
        ? s("layers_text", { couches: figures.layer_count, tetes: heads, mlp })
        : s("layers_unknown_text", { tetes: heads, mlp })
    )
  );
  // The stack: one bar per layer; a hybrid's full-attention layers solid, the others dashed.
  const layers = model.dims?.layer_count || 0;
  const interval = arch?.family === "hybrid" ? arch.attention_interval : null;
  const at = step.layer === -1 ? -1 : step.layer === "last" || step.layer === "end" ? layers - 1 : step.layer;
  const stack = $("transfo-stack");
  stack.replaceChildren(
    ...Array.from({ length: layers }, (_, k) => {
      const bar = el("i");
      if (interval && (k + 1) % interval !== 0) bar.classList.add("is-rec");
      if (k < at || (k === at && step.layer === "end")) bar.classList.add("is-done");
      if (k === at && step.layer !== "end") bar.classList.add("is-now");
      return bar;
    })
  );
  const total = figures.layer_count;
  $("transfo-stack-legend").textContent = !layers
    ? s("stack_unknown_text")
    : at < 0
      ? s("stack_none_text")
      : step.layer === "end"
        ? s("stack_done_text", { couches: total })
        : s(interval ? "stack_hybrid_text" : "stack_now_text", { n: decimals().format(at + 1), couches: total });
  // D4: the banner of a hybrid or a mixture of experts, the reasons added up; never closed.
  const banner = $("transfo-banner");
  const b = (path, values) => text(`stages.transfo.${path}`, values);
  const reasons = [];
  if (arch?.family === "hybrid") {
    reasons.push(
      archFigures.attention_interval
        ? b("banner_hybrid_text", { modele: model.label, intervalle: archFigures.attention_interval })
        : b("banner_hybrid_any_text", { modele: model.label })
    );
  }
  if (isMoe(arch)) {
    reasons.push(
      archFigures.expert_used_count
        ? b("banner_moe_text", { modele: model.label, actifs: archFigures.expert_used_count, experts: archFigures.expert_count })
        : b("banner_moe_any_text", { modele: model.label, experts: archFigures.expert_count || unknown })
    );
  }
  banner.hidden = !reasons.length;
  banner.replaceChildren();
  if (reasons.length) banner.append(pictoEl("strong", "", "warn", b("banner_title_text")), ` ${reasons.join(" ")}`);
  const p = store.tokenized;
  const unread = Boolean(p) && (!arch || arch.family === "unknown");
  $("transfo-unknown").hidden = !unread;
  $("transfo-unknown").textContent = unread ? b("unknown_architecture_text") : "";
  $("embedding-source").textContent = p ? (p.exact ? p.dimensions?.source_text : p.dimensions_text) || "" : "";
  const example = $("transfo-example");
  example.hidden = !model.example;
  example.textContent = model.example ? b("example_text") : "";
  $("transfo-note").textContent = b("note_text", { n: decimals().format(model.tokens.length), count: model.tokens.length });
}

export function showTransfoStep(index) {
  const step = TRANSFO_STEPS[Math.max(0, index)];
  const model = transfoModel();
  const previous = TRANSFO_STEPS[store.transfo.last];
  const moving = previous && index === store.transfo.last + 1 && previous.state !== step.state;
  drawTransfo(step, model, moving && !reducedMotion() ? model.states[previous.state] : null);
  store.transfo.last = index;
  $("transfo-step-title").textContent = text(`stages.transfo.steps.${step.key}.title_text`);
  $("transfo-step-text").textContent = transfoText(step, model);
  renderTransfoPanel(step, model);
}

export function renderTransfo() {
  store.transfo.last = -1; // a new drawing: nothing to move from
  showTransfoStep(store.steppers.transfo?.index ?? 0);
}

export const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
