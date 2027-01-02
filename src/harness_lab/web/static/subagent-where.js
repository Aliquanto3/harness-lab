// L4: with a model of its own (`subagent_started.model`), what the sub-agent read on the
// workstation, what left it, and to whom; `null` when nothing of that is to be said. Counted
// from the turn's events only (AD-1); never « nothing left » when something may have.
import { numberFormat, t } from "./i18n.js";

const figure = (tokens, estimated) => `${estimated ? "≈ " : ""}${numberFormat().format(tokens ?? 0)}`;

// The model answered a call: what the call carried had left.
const answered = (call) =>
  Boolean(call.ended) &&
  (!["error", "cancelled"].includes(call.ended.stop_reason) || Boolean(call.ended.text || call.ended.reasoning));

/** `turn.model`: the main agent's; `sub`: the projection of an ended sub-agent. */
export function subWhere(turn, sub) {
  const model = sub.started?.model;
  if (!model) return null;
  const done = sub.ended;
  const main = turn.model;
  const toMain = main?.hosting === "network";
  const provider = model.provider;
  const kept = figure(done.kept_tokens, done.context_estimated);
  const result = figure(done.result_tokens, done.estimated);
  if (model.hosting !== "network") {
    if (!toMain || !done.calls) return null;
    if (done.status === "cancelled") return t("main.subagent.model.read_here_only", { kept });
    return t("main.subagent.model.read_here_sent", { kept, result, provider: main.provider });
  }
  // `done.calls` also counts a call refused before it starts (key removed, spending cap).
  const calls = sub.steps.filter((step) => step.type === "call" && step.startedAt);
  if (!calls.length) return t("main.subagent.model.nothing_sent", { provider });
  if (done.status !== "completed") {
    const left = sub.firstToken || calls.some(answered);
    return t(left ? "main.subagent.model.sent_stopped" : "main.subagent.model.maybe_sent", { provider });
  }
  if (toMain) return t("main.subagent.model.sent_both", { kept, result, provider, main: main.provider });
  return t("main.subagent.model.sent_back", { kept, result, provider });
}
