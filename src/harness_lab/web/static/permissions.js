// P5 (spec v2-agents): the permission table on the Hooks card. Three groups read in order,
// deny then allow then ask; a rule added in the session can be removed, a rule provided
// cannot. Every rule text is written with `textContent` (a pattern is the learner's text).
// The draft (effect, text, reason of a refusal) survives the card's re-renders.

const EFFECTS = ["deny", "allow", "ask"];
const draft = { effect: "allow", text: "", error: "" };

function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined && text !== null) element.textContent = text;
  return element;
}

async function send(post, render, body, onDone) {
  let response = null;
  try {
    response = await post("/api/intentions/permission_rule", body);
  } catch {
    response = null;
  }
  if (response && response.ok) {
    draft.error = "";
    onDone?.();
  } else {
    const detail = response ? await response.json().catch(() => ({})) : {};
    draft.error = typeof detail.detail === "string" ? detail.detail : "";
    if (!draft.error) draft.error = response ? `HTTP ${response.status}` : "—";
  }
  // A refusal changes no brick: the card may not be drawn again, so its reason is written
  // in place too.
  const reason = document.getElementById("permission-reason");
  if (reason) {
    reason.textContent = draft.error;
    reason.hidden = !draft.error;
    const input = reason.closest("form")?.querySelector(".permission-input");
    if (draft.error) input?.setAttribute("aria-describedby", reason.id);
    else input?.removeAttribute("aria-describedby");
  }
  render();
}

// `deps`: `{t, post, render}`: the page's texts, its intention sender and its re-render.
export function permissionParts(brick, deps) {
  const rows = brick.permission_rules;
  if (!Array.isArray(rows)) return [];
  const { t, post, render } = deps;
  const box = node("section", "permission-table");
  box.setAttribute("aria-label", t("main.permissions.title"));
  box.appendChild(node("p", "permission-title", t("main.permissions.title")));
  box.appendChild(node("p", "permission-help", t("main.permissions.order")));
  for (const effect of EFFECTS) {
    const group = node("div", "permission-group");
    group.dataset.effect = effect;
    const heading = node("p", "permission-group-title", t(`main.permissions.groups.${effect}`));
    heading.id = `permission-group-${effect}`;
    group.appendChild(heading);
    const list = node("ul", "permission-rules");
    list.setAttribute("aria-labelledby", heading.id);
    const own = rows.filter((row) => row.effect === effect);
    if (!own.length) list.appendChild(node("li", "permission-empty", t("main.permissions.empty")));
    for (const row of own) {
      const item = node("li", "permission-rule");
      item.dataset.ruleId = row.rule_id;
      item.appendChild(node("code", "permission-rule-text", row.rule_text));
      if (row.added) {
        const remove = node("button", "permission-remove", t("main.permissions.remove"));
        remove.type = "button";
        remove.dataset.focusKey = `permission-remove:${row.rule_id}`;
        remove.setAttribute("aria-label", t("main.permissions.remove_named", { rule: row.rule_text }));
        remove.addEventListener("click", () => send(post, render, { op: "remove", rule: row.rule_id }));
        item.appendChild(remove);
      } else {
        item.appendChild(node("span", "permission-provided", t("main.permissions.provided")));
      }
      list.appendChild(item);
    }
    group.appendChild(list);
    box.appendChild(group);
  }

  const form = node("form", "permission-form");
  form.setAttribute("aria-label", t("main.permissions.add_label"));
  const effectLabel = node("label", "permission-field", t("main.permissions.effect"));
  const select = node("select", "permission-effect");
  select.dataset.focusKey = "permission-effect";
  for (const effect of EFFECTS) {
    const option = node("option", "", t(`main.permissions.groups.${effect}`));
    option.value = effect;
    option.selected = effect === draft.effect;
    select.appendChild(option);
  }
  select.addEventListener("change", () => (draft.effect = select.value));
  effectLabel.appendChild(select);
  const ruleLabel = node("label", "permission-field", t("main.permissions.rule"));
  const input = node("input", "permission-input");
  input.type = "text";
  input.maxLength = 300;
  input.value = draft.text;
  input.placeholder = t("main.permissions.placeholder");
  input.dataset.focusKey = "permission-input";
  input.addEventListener("input", () => (draft.text = input.value));
  ruleLabel.appendChild(input);
  const add = node("button", "permission-add", t("main.permissions.add"));
  add.type = "submit";
  add.dataset.focusKey = "permission-add";
  form.append(effectLabel, ruleLabel, add);
  const reason = node("p", "permission-reason", draft.error);
  reason.id = "permission-reason";
  reason.setAttribute("role", "status");
  reason.hidden = !draft.error;
  if (draft.error) input.setAttribute("aria-describedby", reason.id);
  form.appendChild(reason);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    send(post, render, { op: "add", effect: draft.effect, rule: draft.text }, () => (draft.text = ""));
  });
  box.appendChild(form);
  box.appendChild(node("p", "permission-help", t("main.permissions.network")));
  box.appendChild(node("p", "permission-help", t("main.permissions.session")));
  return [box];
}
