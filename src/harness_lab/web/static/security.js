// Story 10 (CAP-3, CAP-8, CAP-9): the page Sécurité. A single read of `/api/security` (the
// question cards, the risk matrix, the active controls) and of `/api/security_journal` (the
// full journal) at load; after that, each `security_event` of the shared stream is applied
// in O(1) (a new row prepended, the two decision-based question cards replaced by the ones the
// event carries, rendered by the server from the session's counters), never a re-fetch nor a
// walk of the growing journal. The stream replays the session from its start, so nothing
// recorded between the load and its opening is lost; an entry's rank `n` drops the ones the
// loaded journal already shows.

import { dateTimeFormat, has, ready, t } from "./i18n.js";
import { BAR_MODEL_KINDS, feedBar } from "./bar.js";
import { installDetails } from "./install-hint.js"; // B5b
import { icon } from "./icons.js"; // C6 (K-06, I-17)
import { trifectaView } from "./trifecta.js"; // E1

const $ = (id) => document.getElementById(id);

const KEPT = 500; // the server journal's window (`security_log._KEPT`): the list never grows past it
let cardsTotal = 0; // the session's entry count the two movable cards reflect
let lastN = 0; // the rank of the newest journal row shown
let discIds = 0;

function chipClass(level) {
  return level === "low" ? "" : ` status-chip-${level}`;
}

// `pictogram`: a drawing before the words (C6), the words always written.
function chip(text, level, pictogram) {
  const el = document.createElement("span");
  el.className = `status-chip${chipClass(level)}`;
  el.textContent = text;
  if (pictogram) el.prepend(icon(pictogram, pictogram === "person" ? "ico-ask" : "")); // the gap is `.ico`'s margin
  return el;
}

function ruleText(rule) {
  return rule === "mixed" ? t("security.matrix.rule_mixed") : t(`mcp.policy.rule.${rule}`);
}

// Story 17.5: the matrix's own Règle column, a status-chip (maquette-securite.html,
// ux-securite.md) rather than plain text, with the same levels as the legend below it.
const RULE_LEVEL = { allow: "low", ask: "mid", deny: "high" };
// C6: « Demander » is a person (the user decides), in the orange of « à confirmer ».
const RULE_ICON = { allow: "check", ask: "person", deny: "cross" };

function ruleLevel(rule) {
  return RULE_LEVEL[rule] ?? "off"; // "mixed"
}

function ruleChip(rule) {
  return chip(ruleText(rule), ruleLevel(rule), RULE_ICON[rule]);
}

// Story 17.5: a filter that keeps nothing says so. The live region stays in the page and only
// its text changes: a region shown from `hidden` is not reliably announced.
function setFilterEmpty(id, key, show) {
  const el = $(id);
  if (el) el.textContent = show ? t(key) : "";
}

// Story 16.7 (CAP-10): a single affordance for everything clickable (cursor, hover and
// focus by `pages.css`'s rules on `.sec-question-card`, `.call-step`, `.filter-chip` and
// `.mx-toggle`); the focus follows a card's or a step's scroll, never only the scroll.
function goTo(sectionId) {
  const target = $(sectionId);
  if (!target) return;
  // D3 (K-14): the smooth scroll only for a user who did not ask to reduce the animations.
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  target.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
  target.focus({ preventScroll: true });
}

// ---------- the 4 question cards (now buttons, each leading to its answer) ----------

function questionCard(ask, count, detailText, alert, goText, onClick) {
  const el = document.createElement("button");
  el.type = "button";
  el.className = "sec-question-card";
  const askEl = document.createElement("span");
  askEl.className = "sec-question-ask";
  askEl.textContent = ask;
  const figure = document.createElement("span");
  figure.className = `sec-question-figure${alert ? " alert" : ""}`;
  figure.textContent = String(count);
  const detail = document.createElement("span");
  detail.className = "sec-question-detail";
  detail.textContent = detailText;
  const go = document.createElement("span");
  go.className = "sec-question-go";
  go.textContent = goText;
  el.append(askEl, figure, detail, go);
  el.addEventListener("click", onClick);
  return el;
}

function renderQuestions(q) {
  const box = $("sec-questions");
  if (!box) return;
  box.replaceChildren(
    questionCard(t("security.questions.can_write"), q.can_write.count, q.can_write.detail_text, false, t("security.questions.go_matrix"), () => {
      setMatrixFilter("write");
      goTo("h-sec-matrix");
    }),
    questionCard(t("security.questions.authorized_by_you"), q.authorized_by_you.count, q.authorized_by_you.detail_text, false, t("security.questions.go_journal"), () => {
      setJournalFilter("allow_once");
      goTo("h-sec-journal");
    }),
    questionCard(t("security.questions.blocked"), q.blocked.count, q.blocked.detail_text, q.blocked.count > 0, t("security.questions.go_journal"), () => {
      setJournalFilter("refused");
      goTo("h-sec-journal");
    }),
    questionCard(t("security.questions.not_covered"), q.not_covered.count, q.not_covered.detail_text, false, t("security.questions.go_limits"), () => goTo("h-sec-limits")),
  );
}

// Replaces only the « qui a autorisé » and « bloqué » cards by the ones a live event carries
// (O(1): the other two cards, from the policy and the content, never change from an event).
function renderMovableQuestions(q) {
  const box = $("sec-questions");
  if (!box || box.children.length < 4) return;
  box.children[1].replaceWith(
    questionCard(t("security.questions.authorized_by_you"), q.authorized_by_you.count, q.authorized_by_you.detail_text, false, t("security.questions.go_journal"), () => {
      setJournalFilter("allow_once");
      goTo("h-sec-journal");
    }),
  );
  box.children[2].replaceWith(
    questionCard(t("security.questions.blocked"), q.blocked.count, q.blocked.detail_text, q.blocked.count > 0, t("security.questions.go_journal"), () => {
      setJournalFilter("refused");
      goTo("h-sec-journal");
    }),
  );
}

// ---------- the path of a message (call-path, 5 steps; 2 static, 3 lead to their section) ----------

function callStep(title, text, state, goText, onClick) {
  const el = document.createElement(onClick ? "button" : "div");
  el.type = onClick ? "button" : undefined;
  el.className = `call-step${onClick ? "" : " is-static"}`;
  if (!onClick) el.tabIndex = -1;
  const titleEl = document.createElement("span");
  titleEl.className = "call-step-title";
  titleEl.textContent = title;
  const textEl = document.createElement("span");
  textEl.className = "call-step-text";
  textEl.textContent = text;
  el.append(titleEl, textEl);
  if (state) {
    const stateEl = document.createElement("span");
    stateEl.className = "call-step-state";
    stateEl.append(...state);
    el.append(stateEl);
  }
  if (goText) {
    const go = document.createElement("span");
    go.className = "call-step-go";
    go.textContent = goText;
    el.append(go);
  }
  if (onClick) el.addEventListener("click", onClick);
  const li = document.createElement("li");
  li.append(el);
  return li;
}

function ruleCountsText(tr) {
  return [
    tr.allow_count ? t("security.controls.allow_count", { count: tr.allow_count }) : null,
    tr.ask_count ? t("security.controls.ask_count", { count: tr.ask_count }) : null,
    tr.deny_count ? t("security.controls.deny_count", { count: tr.deny_count }) : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

function renderPath(controls, counts) {
  const list = $("sec-path");
  if (!list) return;
  const guardrailChips = controls.guardrails.map((g) => {
    const level = g.status === "active" ? (g.mode === "block" ? "high" : "mid") : "off";
    const text = (g.modes ?? []).find((m) => m.id === g.mode)?.label_text ?? t(`main.bricks.status.${g.status}`);
    return chip(text, level);
  });
  list.replaceChildren(
    callStep(t("security.path.message.title"), t("security.path.message.text")),
    callStep(t("security.path.guardrails.title"), t("security.path.guardrails.text"), guardrailChips, t("security.path.guardrails.go"), () => goTo("h-sec-controls")),
    callStep(t("security.path.model.title"), t("security.path.model.text")),
    callStep(t("security.path.rule.title"), t("security.path.rule.text"), [sub(ruleCountsText(controls.tool_rules))], t("security.path.rule.go"), () => goTo("h-sec-matrix")),
    callStep(t("security.path.journal.title"), t("security.path.journal.text"), [sub(t("security.path.events", { count: counts.total }))], t("security.path.journal.go"), () => goTo("h-sec-journal")),
  );
}

// ---------- the risk matrix (each row dépliable: its own tools, and why the risk) ----------

let matrixFilter = "all";

function setMatrixFilter(value) {
  matrixFilter = value;
  const filters = $("sec-matrix-filters");
  if (filters) {
    filters.querySelectorAll("[data-mx]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mx === value)));
  }
  const rows = $("sec-matrix-body")?.querySelectorAll("tr.mx-row") ?? [];
  rows.forEach((row) => {
    row.hidden = value === "write" && row.dataset.write !== "true";
    // Its detail row stays shut unless the row is both shown and unfolded.
    const open = row.querySelector(".mx-toggle").getAttribute("aria-expanded") === "true";
    row.nextElementSibling.hidden = row.hidden || !open;
  });
  setFilterEmpty("sec-matrix-filter-empty", "security.matrix.filter_empty", rows.length > 0 && Array.from(rows).every((row) => row.hidden));
}

function matrixRow(row) {
  const id = `sec-mx-${row.id}`;
  const tr = document.createElement("tr");
  tr.className = "mx-row";
  tr.dataset.write = String(row.write);
  const tool = document.createElement("td");
  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "mx-toggle";
  toggle.setAttribute("aria-expanded", "false");
  toggle.setAttribute("aria-controls", id);
  const chevron = document.createElement("span");
  chevron.className = "disclosure-row-chevron";
  chevron.setAttribute("aria-hidden", "true");
  chevron.textContent = "▸";
  toggle.append(chevron, row.label_text);
  tool.append(toggle);
  if (row.write) {
    const write = document.createElement("span");
    write.className = "mx-write";
    write.setAttribute("aria-hidden", "true"); // decorative: `nature_text` already says « écriture »
    write.appendChild(icon("pencil"));
    toggle.append(write); // in the flex row of the name, not on a line of its own
  }
  const nature = document.createElement("td");
  nature.textContent = row.nature_text;
  const risk = document.createElement("td");
  risk.append(chip(t(`mcp.policy.risk.${row.risk}`), row.risk));
  const rule = document.createElement("td");
  rule.append(ruleChip(row.rule));
  tr.append(tool, nature, risk, rule);

  const detailTr = document.createElement("tr");
  detailTr.className = "mx-detail";
  detailTr.hidden = true;
  const detailTd = document.createElement("td");
  detailTd.colSpan = 4;
  const body = document.createElement("div");
  body.className = "mx-detail-body";
  body.id = id;
  const why = document.createElement("p");
  const strong = document.createElement("strong");
  strong.textContent = t("security.matrix.why_label");
  why.append(strong, ` ${t(`security.matrix.${row.id}.why`)}`);
  body.append(why);
  if (row.tools.length) body.append(...ruleKv(row.tools.map((tool2) => [tool2.label_text, tool2.rule])));
  detailTd.append(body);
  detailTr.append(detailTd);

  toggle.addEventListener("click", () => {
    detailTr.hidden = !detailTr.hidden;
    toggle.setAttribute("aria-expanded", String(!detailTr.hidden));
    chevron.classList.toggle("is-open", !detailTr.hidden);
  });
  return [tr, detailTr];
}

function renderMatrix(rows) {
  const body = $("sec-matrix-body");
  if (!body) return;
  body.replaceChildren(...rows.flatMap(matrixRow));
  setMatrixFilter(matrixFilter);
  const legend = $("sec-matrix-legend");
  if (legend) {
    legend.replaceChildren(
      legendEntry(chip(t("mcp.policy.rule.allow"), "low", "check"), t("security.matrix.legend_allow")),
      legendEntry(chip(t("mcp.policy.rule.ask"), "mid", "person"), t("security.matrix.legend_ask")),
      legendEntry(chip(t("mcp.policy.rule.deny"), "high", "cross"), t("security.matrix.legend_deny")),
    );
  }
}

function legendEntry(chipEl, text) {
  const span = document.createElement("span");
  span.append(chipEl, ` ${text}`);
  return span;
}

// ---------- disclosure rows (the single pattern for technical detail, DESIGN.md) ----------

function discRow(label, badge, bodyNodes, whatText) {
  const li = document.createElement("li");
  li.className = "sec-row disclosure-row";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "sec-row-head disclosure-row-head";
  const chevron = document.createElement("span");
  chevron.className = "disclosure-row-chevron";
  chevron.setAttribute("aria-hidden", "true");
  chevron.textContent = "▸";
  const name = document.createElement("span");
  name.className = "disclosure-row-label";
  name.textContent = label;
  if (whatText) {
    const small = document.createElement("small");
    small.textContent = whatText;
    name.append(small);
  }
  button.append(chevron, name);
  if (badge) button.append(badge);
  const body = document.createElement("div");
  body.className = "disclosure-row-body";
  body.id = `sec-disc-${++discIds}`;
  body.hidden = true;
  button.setAttribute("aria-controls", body.id);
  body.append(...bodyNodes);
  button.addEventListener("click", () => {
    body.hidden = !body.hidden;
    button.setAttribute("aria-expanded", String(!body.hidden));
    chevron.classList.toggle("is-open", !body.hidden);
  });
  button.setAttribute("aria-expanded", "false");
  li.append(button, body);
  return li;
}

function kv(pairs) {
  const dl = document.createElement("dl");
  for (const [key, value] of pairs) {
    const dt = document.createElement("dt");
    dt.textContent = key;
    const dd = document.createElement("dd");
    dd.textContent = value;
    dl.append(dt, dd);
  }
  return [dl];
}

// Story 17.5: same shape as `kv`, but the matrix's own dépliés want the rule's chip, not plain text.
function ruleKv(pairs) {
  const dl = document.createElement("dl");
  for (const [key, rule] of pairs) {
    const dt = document.createElement("dt");
    dt.textContent = key;
    const dd = document.createElement("dd");
    dd.append(ruleChip(rule));
    dl.append(dt, dd);
  }
  return [dl];
}

function sub(text) {
  const span = document.createElement("span");
  span.className = "sec-row-sub";
  span.textContent = text;
  return span;
}

function link(text, href) {
  const a = document.createElement("a");
  a.className = "button-secondary";
  a.href = href;
  a.textContent = text;
  return a;
}

function groupHeading(text) {
  const p = document.createElement("p");
  const strong = document.createElement("strong");
  strong.textContent = text;
  p.append(strong);
  return p;
}

// ---------- the active controls ----------

function whatText(id) {
  const key = `security.controls.what.${id}`;
  return has(key) ? t(key) : undefined;
}

function renderControls(controls) {
  const list = $("sec-controls");
  if (!list) return;
  const rows = [];

  // Every effective rule, grouped by server (a reviewer's fix: the list used to name only
  // local tools, missing GitHub and its live overrides from the matrix).
  const tr = controls.tool_rules;
  const trBits = [`${tr.count}`];
  if (tr.allow_count) trBits.push(t("security.controls.allow_count", { count: tr.allow_count }));
  if (tr.ask_count) trBits.push(t("security.controls.ask_count", { count: tr.ask_count }));
  if (tr.deny_count) trBits.push(t("security.controls.deny_count", { count: tr.deny_count }));
  const localTools = tr.tools.filter((tool) => tool.id.startsWith("local__"));
  const githubTools = tr.tools.filter((tool) => tool.id.startsWith("github__"));
  rows.push(
    discRow(
      t("security.controls.tool_rules"),
      sub(trBits.join(" · ")),
      [
        groupHeading(t("security.controls.group_local")),
        ...kv(localTools.map((tool) => [tool.label_text, ruleText(tool.rule)])),
        groupHeading(tr.network_label_text),
        ...kv([[tr.network_label_text, ruleText(tr.network_rule)]]),
        groupHeading(t("security.controls.group_github")),
        ...kv(githubTools.map((tool) => [tool.label_text, ruleText(tool.rule)])),
        ...kv([[t("security.controls.github_write_other"), ruleText("deny")]]),
        link(t("security.matrix.settle_link"), "/mcp"),
      ],
      whatText("tool_rules"),
    ),
  );

  for (const g of controls.guardrails) {
    const level = g.status === "active" ? (g.mode === "block" ? "high" : "mid") : "off";
    // The mode's own label from the card (`_guardrails_card`), else the brick's status text:
    // never a raw key.
    const statusKey = has(`main.bricks.status.${g.status}`) ? `main.bricks.status.${g.status}` : "main.bricks.status.unavailable";
    const text = (g.modes ?? []).find((m) => m.id === g.mode)?.label_text ?? t(statusKey);
    const body = g.install_text
      ? kv([[t("security.limits.reason_label"), g.install_text]])
      : kv([[t("security.controls.guardrail_mode_label"), text]]);
    const install = installDetails(g.install_command); // B5b: the command, folded
    rows.push(discRow(g.label_text, chip(text, level), [...body, ...(install ? [install] : []), link(t("security.controls.change_in_bricks"), "/")], whatText(g.id)));
  }

  const enabledHooks = controls.hooks.filter((h) => h.enabled);
  const hooksBody = controls.hooks.length
    ? kv(
        controls.hooks.map((h) => [
          h.label_text,
          t(h.enabled ? "security.controls.hook_active" : "security.controls.hook_inactive"),
        ]),
      )
    : kv([[t("security.controls.hooks"), t("security.controls.hooks_empty")]]);
  rows.push(discRow(t("security.controls.hooks"), sub(String(enabledHooks.length)), hooksBody, whatText("hooks")));

  const whitelistBody = controls.network_whitelist.length
    ? kv([[t("security.controls.network_whitelist"), controls.network_whitelist.join(" · ")]])
    : kv([[t("security.controls.network_whitelist"), t("security.controls.network_whitelist_empty")]]);
  rows.push(
    discRow(
      t("security.controls.network_whitelist"),
      sub(t("security.controls.domain_count", { count: controls.network_whitelist.length })),
      whitelistBody,
      whatText("network_whitelist"),
    ),
  );

  // C6 (T9): the model-list flows leaving the machine, host and what goes with them, no content.
  const flows = controls.data_flows ?? [];
  const flowBody = flows.length
    ? flows.flatMap((flow) =>
        kv([
          [t("security.flows.catalog"), flow.provider],
          [t("security.flows.host"), flow.host],
          [t("security.flows.sent"), t(flow.key_sent ? "security.flows.sent_key" : "security.flows.sent_nothing")],
          [t("security.flows.when"), t("security.flows.when_text", { hours: flow.ttl_hours })],
          [t("security.flows.kept"), t("security.flows.kept_text")],
        ]),
      )
    : kv([[t("security.flows.title"), t("security.flows.empty")]]);
  rows.push(
    discRow(t("security.flows.title"), sub(t("security.flows.count", { count: flows.length })), flowBody, whatText("data_flows")),
  );

  const gh = controls.github;
  const ghLevel = gh.status === "connected" ? "low" : gh.status === "expired" || gh.status === "error" ? "high" : "off";
  const ghDetail = [[t("security.controls.github_scope_label"), gh.scope], [t("security.controls.github_server_label"), gh.server]];
  if (gh.expires_in_s != null) {
    const hours = Math.floor(gh.expires_in_s / 3600);
    ghDetail.unshift([t("security.controls.github"), t("security.controls.github_expires", { time: `${hours} h` })]);
  }
  rows.push(
    discRow(t("security.controls.github"), chip(t(`security.controls.github_states.${gh.status}`), ghLevel), kv(ghDetail), whatText("github")),
  );

  list.replaceChildren(...rows);
}

// ---------- the full journal (growing; a live event only prepends, never a re-walk) ----------

const LEVEL_OF = {
  allow: "low",
  allow_once: "low",
  passed: "low",
  partial: "low",
  deny: "high",
  blocked: "high",
  timeout: "high",
  masked: "mid",
  cancelled: "mid",
  flagged: "mid",
  not_installed: "mid",
  error: "mid",
};

// Story 16.7 (CAP-10): the journal's own filters (« Tout », « Refusés et bloqués », «
// Autorisés par vous »), the same decisions the barre's red count already uses
// (`security_log._DENIED`), so the chip's own count never drifts from the badge's.
const REFUSED = new Set(["deny", "blocked"]);
let journalFilter = "all";
let journalShown = 0; // rows the filter keeps, so a live event updates the empty message in O(1)

function journalMatches(decision, filter) {
  if (filter === "all") return true;
  return filter === "refused" ? REFUSED.has(decision) : decision === filter;
}

function setJournalFilter(value) {
  journalFilter = value;
  const filters = $("sec-journal-filters");
  if (filters) filters.querySelectorAll("[data-f]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.f === value)));
  journalShown = 0;
  $("sec-journal")
    ?.querySelectorAll("li[data-decision]")
    .forEach((li) => {
      li.hidden = !journalMatches(li.dataset.decision, value);
      if (!li.hidden) journalShown += 1;
    });
  showJournalEmpty();
}

// Story 17.5: the journal with no entry at all keeps its own « Aucun événement » li (no
// `data-decision`), a different case from a filter that keeps nothing.
function showJournalEmpty() {
  const any = $("sec-journal")?.querySelector("li[data-decision]");
  setFilterEmpty("sec-journal-filter-empty", "security.journal.filter_empty", Boolean(any) && journalShown === 0);
}

function renderJournalFilters(counts) {
  const filters = $("sec-journal-filters");
  if (!filters) return;
  filters.querySelector('[data-f="all"]').textContent = t("security.journal.filters.all", { count: counts.total });
  filters.querySelector('[data-f="refused"]').textContent = t("security.journal.filters.refused", { count: counts.denied_count });
  filters.querySelector('[data-f="allow_once"]').textContent = t("security.journal.filters.allow_once", { count: counts.allow_once_count });
}

function journalRow(entry) {
  let when = entry.ts;
  try {
    when = dateTimeFormat({ timeStyle: "medium" }).format(new Date(entry.ts));
  } catch {
    // The raw ISO text stays rather than nothing.
  }
  const key = `common.bar.log.decisions.${entry.decision}`;
  const badge = chip(has(key) ? t(key) : entry.decision, LEVEL_OF[entry.decision] ?? "mid");
  const p = document.createElement("p");
  p.textContent = entry.reason_text;
  const li = discRow(`${when} — ${entry.label_text}`, badge, [p]);
  li.dataset.decision = entry.decision;
  li.hidden = !journalMatches(entry.decision, journalFilter);
  return li;
}

function renderJournal(entries) {
  const list = $("sec-journal");
  if (!list) return;
  if (entries.length === 0) {
    const empty = document.createElement("li");
    empty.className = "sec-empty";
    empty.textContent = t("security.journal.empty");
    list.replaceChildren(empty);
    setJournalFilter(journalFilter);
    return;
  }
  list.replaceChildren(...entries.map(journalRow));
  setJournalFilter(journalFilter);
}

function prependJournalRow(entry) {
  const list = $("sec-journal");
  if (!list) return;
  if (list.firstElementChild?.classList.contains("sec-empty")) list.replaceChildren();
  const li = journalRow(entry);
  list.prepend(li);
  if (!li.hidden) journalShown += 1;
  if (list.children.length > KEPT) {
    if (!list.lastElementChild.hidden) journalShown -= 1;
    list.lastElementChild.remove();
  }
  showJournalEmpty();
}

// ---------- G2: the « Repères » box (AI Act timeline, OWASP) ----------

// The AI Act dates checked on 2026-12-19 (consolidation S-08), in order; `time` is the ISO date.
const AI_ACT_TIMELINE = [
  ["in_force", "2026-07-27"],
  ["art50", "2026-08-02"],
  ["art50_delay", "2026-12-02"],
  ["high_iii", "2027-12-02"],
  ["high_i", "2028-08-02"],
];
// Regulation (EU) 2026/1744 (« Digital Omnibus on AI »), read on EUR-Lex on 2026-12-20.
const AI_ACT_SOURCE_URL = "https://eur-lex.europa.eu/eli/reg/2026/1744/oj";
const OWASP_URL = {
  llm: "https://genai.owasp.org/top-10-for-llm-applications-2026/",
  agentic: "https://genai.owasp.org/top-10-for-agentic-applications-2026/",
};
// Code and title are the source's, read on 2026-12-20; only the entries whose title clearly
// matches a limit are cited, never a column of the matrix.
const OWASP_ENTRIES = {
  LLM01: ["LLM01:2026 Prompt Injection", "llm"],
  LLM02: ["LLM02:2026 Sensitive Information Disclosure", "llm"],
  LLM03: ["LLM03:2026 Excessive Agency", "llm"],
  ASI01: ["ASI01 Agent Goal Hijack", "agentic"],
  ASI02: ["ASI02 Tool Misuse and Exploitation", "agentic"],
  ASI03: ["ASI03 Identity and Privilege Abuse", "agentic"],
  ASI04: ["ASI04 Agentic Supply Chain Vulnerabilities", "agentic"],
};
const LIMIT_OWASP = {
  guardrails_scope: ["LLM01"],
  injection_indirect: ["LLM01", "ASI01"],
  tool_name_only: ["ASI02", "ASI04"],
  github_token_scope: ["LLM03", "ASI03"],
  github_token_storage: ["LLM02"],
  screenshot_whole_screen: ["LLM02"],
  cloud_provider: ["LLM02"],
};

// A link to an outside source, opened in a new tab, which a screen reader announces.
function sourceLink(text, href) {
  const a = document.createElement("a");
  a.href = href;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.append(text, el("span", "sec-sr-only", ` (${t("security.landmarks.new_tab")})`));
  return a;
}

function owaspLink(text, kind) {
  return sourceLink(text, OWASP_URL[kind]);
}

function renderLandmarks() {
  const section = $("sec-landmarks");
  if (!section) return;
  const title = el("h2", "", t("security.landmarks.title"));
  title.id = "sec-landmarks-title";
  const timeline = el("ol", "sec-timeline");
  timeline.setAttribute("role", "list"); // list-style: none drops the list role in Safari
  for (const [key, iso] of AI_ACT_TIMELINE) {
    const li = el("li");
    const time = el("time", "sec-timeline-date", t(`security.landmarks.ai_act.${key}.date`));
    time.dateTime = iso;
    li.append(time, el("span", "sec-timeline-text", t(`security.landmarks.ai_act.${key}.text`)));
    timeline.append(li);
  }
  const lists = el("ul", "sec-owasp-lists");
  for (const kind of ["llm", "agentic"]) {
    const li = el("li");
    li.append(owaspLink(t(`security.landmarks.owasp.${kind}`), kind), ` (${t("security.landmarks.owasp.consulted")})`);
    lists.append(li);
  }
  const source = el("p", "sec-sub");
  source.append(
    `${t("security.landmarks.ai_act.source_label")} `,
    sourceLink(t("security.landmarks.ai_act.source"), AI_ACT_SOURCE_URL),
    ` (${t("security.landmarks.ai_act.consulted")})`,
  );
  section.replaceChildren(
    title,
    el("p", "sec-sub", t("security.landmarks.subtitle")),
    el("h3", "", t("security.landmarks.ai_act.title")),
    timeline,
    source,
    el("h3", "", t("security.landmarks.owasp.title")),
    el("p", "sec-sub", t("security.landmarks.owasp.text")),
    lists,
  );
}

// The OWASP entries a limit cites, as the limit's own « Repère OWASP » line (none: no line).
function owaspNode(limitId) {
  const codes = LIMIT_OWASP[limitId];
  if (!codes) return null;
  const span = el("span");
  codes.forEach((code, i) => {
    const [text, kind] = OWASP_ENTRIES[code];
    if (i) span.append(" · ");
    span.append(owaspLink(text, kind));
  });
  return span;
}

// ---------- the limits ----------

// The limit's body: why, what production needs, and the OWASP entries it matches, if any.
function limitBody(limit) {
  const [dl] = kv([
    [t("security.limits.reason_label"), limit.reason_text],
    [t("security.limits.production_label"), limit.production_text],
  ]);
  const owasp = owaspNode(limit.id);
  if (owasp) {
    const dt = el("dt", "", t("security.landmarks.owasp.label"));
    const dd = el("dd");
    dd.append(owasp);
    dl.append(dt, dd);
  }
  return [dl];
}

function renderLimits(limits) {
  const list = $("sec-limits");
  if (!list) return;
  list.replaceChildren(
    ...limits.map((limit) =>
      discRow(limit.statement_text, null, limitBody(limit)),
    ),
  );
}

// ---------- the affordance legend (repliée par défaut) ----------

// Each affordance shown at rest, on hover and on focus (states forced by `.is-hover` /
// `.is-focus`, as in the validated maquette); the samples are inert, out of the tab order.
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

const LEGEND_SAMPLES = {
  disclosure: (s) => {
    const ul = el("ul", "sec-rows");
    const li = el("li", `sec-row disclosure-row${s === "hover" ? " is-hover" : ""}`);
    const head = el("button", `sec-row-head disclosure-row-head${s === "focus" ? " is-focus" : ""}`);
    head.append(el("span", "disclosure-row-chevron", "▸"), el("span", "disclosure-row-label", t("security.controls.title")));
    li.append(head);
    ul.append(li);
    return ul;
  },
  card: (s) => {
    const card = el("button", `sec-question-card is-${s}`);
    card.append(
      el("span", "sec-question-ask", t("security.questions.authorized_by_you")),
      el("span", "sec-question-figure", "1"),
      el("span", "sec-question-go", t("security.questions.go_journal")),
    );
    return card;
  },
  filter: (s) => el("button", `filter-chip is-${s}`, t("security.journal.filters.refused", { count: 1 })),
  action: (s) => el("a", `button-secondary is-${s}`, t("security.matrix.settle_link")),
};

function legendItem(key) {
  const item = el("div", "legend-item");
  item.append(el("p", "", t(`security.legend.${key}`)));
  const demo = el("div", "legend-states");
  demo.setAttribute("aria-hidden", "true");
  if (LEGEND_SAMPLES[key]) {
    for (const state of ["rest", "hover", "focus"]) {
      const sample = LEGEND_SAMPLES[key](state);
      sample.querySelectorAll("button").forEach((b) => (b.tabIndex = -1));
      sample.tabIndex = -1;
      const line = el("div");
      line.append(el("span", "", t(`security.legend.states.${state}`)), sample);
      demo.append(line);
    }
  } else {
    demo.append(chip(t("mcp.policy.risk.high"), "high"), " ", chip(t("mcp.policy.rule.ask"), "mid", "person"));
  }
  item.append(demo);
  return item;
}

function renderLegend() {
  const list = $("sec-legend");
  if (!list) return;
  const grid = el("div", "legend");
  grid.append(...["disclosure", "card", "filter", "action", "static"].map(legendItem));
  list.replaceChildren(discRow(t("security.legend.label"), null, [grid], t("security.legend.sub")));
}

// ---------- filter chips (matrice et journal), wired once, both widgets static in the HTML ----------

function setupFilters() {
  $("sec-matrix-filters")
    ?.querySelectorAll("[data-mx]")
    .forEach((b) => b.addEventListener("click", () => setMatrixFilter(b.dataset.mx)));
  $("sec-journal-filters")
    ?.querySelectorAll("[data-f]")
    .forEach((b) => b.addEventListener("click", () => setJournalFilter(b.dataset.f)));
}

// ---------- E1: the « Trio létal » card ----------

// The server's state (`/api/security` at load, then each `bricks_changed`); « Aller au réglage »
// opens the Harnais screen, where the bricks are set.
function renderTrifecta(state) {
  const section = $("sec-trifecta");
  if (!section || !state) return;
  section.replaceChildren(trifectaView(state, { goHref: "/" }));
}

// E1: the page « à remplir » while the agent has done nothing (`/api/security`'s `empty`): the
// block at the head, the cards greyed below it with « Rien à montrer pour l'instant ». The first
// event of the agent (a tool, a hook, a validation, a journal entry) removes it for good.
function setFilling(empty) {
  document.body.classList.toggle("sec-filling", empty);
  $("sec-fill").hidden = !empty;
  document.querySelectorAll(".sec-fill-nothing").forEach((node) => (node.hidden = !empty));
}

// ---------- load, then live ----------

async function load() {
  const [security, journal] = await Promise.all([
    fetch("/api/security").then((r) => r.json()),
    fetch("/api/security_journal").then((r) => r.json()),
  ]);
  renderQuestions(security.questions);
  renderTrifecta(security.trifecta);
  renderLandmarks();
  setFilling(Boolean(security.empty));
  renderPath(security.controls, security.counts);
  renderMatrix(security.risk_matrix);
  renderControls(security.controls);
  renderJournalFilters(security.counts);
  renderLimits(security.limits);
  renderJournal(journal.entries.slice().reverse()); // newest first
  // The session's own counters (past the journal's 500-entry window), never a recount.
  cardsTotal = security.counts.total;
  lastN = journal.entries.at(-1)?.n ?? 0;
}

function openStream() {
  const source = new EventSource("/api/diagnostic/stream");
  source.addEventListener("consumption_updated", (event) => feedBar(JSON.parse(event.data)));
  // Story 1 (CAP-2): the Journal's model calls, and the model each one ran on.
  for (const kind of BAR_MODEL_KINDS) source.addEventListener(kind, (event) => feedBar(JSON.parse(event.data)));
  source.addEventListener("bricks_changed", (event) => renderTrifecta(JSON.parse(event.data).payload.trifecta));
  for (const kind of ["tool_started", "hook_decided", "approval_requested"]) {
    source.addEventListener(kind, () => setFilling(false));
  }
  source.addEventListener("security_event", (event) => {
    setFilling(false);
    const envelope = JSON.parse(event.data);
    feedBar(envelope);
    const entry = envelope.payload;
    if (entry.n > lastN) {
      lastN = entry.n;
      prependJournalRow(entry);
    }
    if (entry.total > cardsTotal) {
      cardsTotal = entry.total;
      renderMovableQuestions(entry.questions);
      renderJournalFilters(entry);
    }
  });
}

async function main() {
  await ready; // the page's texts and formats in the session's language (languages 4/5)
  setupFilters();
  renderLegend();
  await load();
  openStream();
}

main();
