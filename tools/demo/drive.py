"""Drive a running HarnessLab for the README demo: screenshots and a manifest per sequence.

Seven sequences, one folder each under `<frames>`: `main`, the « LLM nu » scenario then « Outils
natifs », played with the guided tour's « Faire cette étape », then the « Dépense » panel; `map`,
the harness map of that conversation; `llm`, the Atelier LLM's three stages on a sentence to
complete; `rag`, the Atelier RAG's guided tour then its Référence tab; `mcp`, the Atelier MCP's
handshake with the local server; `evaluation`, one case played three times, the tries side by
side; `security`, the Sécurité page. HarnessLab must already run, on a throwaway data folder, in
French, with a model loaded (see README.md next to this file) ; `--base` gives its address and has
no default, so that no take writes into an application already open. Every
highlight box and every number compose.py writes is measured or read here, on the page.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

BASE = ""  # `--base`, required
PROMPT = "Quelle heure est-il ?"
LAB_PROMPT = "La capitale de la France est"  # a next token worth drawing, unlike « ↵ »
VIEWPORT = {"width": 1600, "height": 900}  # compose.py scales the measured boxes from it
# The elements compose.py frames on the Atelier LLM, measured on each screenshot
LAB_BOXES = {
    "chips": "#token-chips > li",
    "facts": "#transfo-source",
    "logits": "#part-logits .llm-output-logits-main",
    "token": "#part-token",
}
MAIN_BOXES = {
    "picker": "#scenario-picker",
    "guide": "#suggested-prompts, #guide",
    "guide_button": "#guide-do",
    "ctx": "#ctx",
    "tools_desc": "[data-demo=tools-desc]",  # marked by show_tools
    "tool_cycle": "[data-demo=tool-step]",  # likewise
    "schema_tools": "#schema .arch-group-tool",
    "spend": "#bar-spend-toggle",
    "spend_panel": "#bar-spend-panel",
}
# Taller than the viewport: framed as far as it shows
CLIPPED = {
    "#rag-focus",
    "#rag-sh-sheet .rag-sh-compliance",
    "#ev-detail .ev-columns",
    "#sec-limits .sec-limit:first-child",
}
SHEET_INDEX = 0  # which entry of the Fiches list the take opens
MAP_BOXES = {"map": "#harness-map-body .harness-map-grid"}
RAG_BOXES = {
    "focus": "#rag-focus",
    "tabs": "#rag-tabs",
    "sheet": "#rag-sh-sheet .rag-sh-compliance",
}
MCP_BOXES = {"seq": "#mcp-seq-body", "model": "#mcp-harness-body"}
EVAL_BOXES = {
    "launch": "[data-demo=launch]",
    "tries": "#ev-detail .ev-columns",
}
SEC_BOXES = {
    "missions": "#sec-missions",
    "path": "#sec-path",
    "limit": "#sec-limits .sec-limit:first-child",
}


class Recorder:
    def __init__(self, page: Page, folder: Path, boxes: dict[str, str] | None = None) -> None:
        self.page, self.folder, self.manifest, self.t0 = page, folder, [], time.time()
        self.boxes = boxes or {}
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.png"):
            old.unlink()
        (folder / "manifest.json").unlink(missing_ok=True)  # never a stale one after a crash

    def shot(self, phase: str) -> None:
        path = self.folder / f"{len(self.manifest):04d}.png"
        self.page.screenshot(path=str(path))
        entry = {"file": path.name, "phase": phase, "t": round(time.time() - self.t0, 2)}
        boxes = {name: element_box(self.page, selector) for name, selector in self.boxes.items()}
        boxes["answer"] = answer_box(self.page)
        entry["boxes"] = {name: box for name, box in boxes.items() if box}
        entry["facts"] = self.page.evaluate(FACTS)
        self.manifest.append(entry)

    def hold(self, phase: str, seconds: float, every: float = 0.4) -> None:
        end = time.time() + seconds
        while time.time() < end:
            self.shot(phase)
            time.sleep(every)

    def type(self, text: str, phase: str) -> None:
        for i, char in enumerate(text):
            self.page.keyboard.type(char)
            if i % 2:
                self.shot(phase)
        self.shot(phase)

    def save(self) -> None:
        (self.folder / "manifest.json").write_text(
            json.dumps(self.manifest, indent=1), encoding="utf-8"
        )


# What compose.py writes in a label, as the page says it (« ≈ » kept when the count is estimated).
FACTS = r"""() => {
  const text = (selector) => document.querySelector(selector)?.textContent.trim() ?? "";
  const facts = {};
  const context = text("#gauge-figures").match(/^(≈\s*)?([\d\s]+?)\s*\//);
  if (context) facts.context_tokens = (context[1] ?? "") + context[2];
  const tools = text("[data-demo=tools-desc]").match(/(≈\s*)?(\d[\d\s]*?)\s*tokens?/);
  if (tools) facts.tools_tokens = (tools[1] ?? "") + tools[2];
  const boxes = document.querySelectorAll("#harness-map-body .harness-map-box");
  if (boxes.length) facts.subsystems = boxes.length;
  const logits = text("#part-logits").match(/les (\d+) plus probables/);
  if (logits) facts.logits = logits[1];
  const tabs = [...document.querySelectorAll("#rag-tabs [role=tab]")];
  if (tabs.length) facts.rag_tabs = tabs.map((tab) => [...tab.childNodes]
    .filter((node) => node.nodeType === 3).map((node) => node.textContent.trim()).join(""));
  return facts;
}"""


def answer_box(page: Page) -> list[float] | None:
    """The last model bubble, clipped to the visible chat: the answer moves with its length."""
    return page.evaluate(
        """() => {
          const bubbles = document.querySelectorAll("#chat .bubble-model");
          const chat = document.getElementById("chat");
          if (!bubbles.length || !chat) return null;
          const b = bubbles[bubbles.length - 1].getBoundingClientRect();
          const c = chat.getBoundingClientRect();
          const top = Math.max(b.top, c.top), bottom = Math.min(b.bottom, c.bottom);
          return top < bottom ? [b.left, top, b.right, bottom] : null;  // scrolled out of view
        }"""
    )


def element_box(page: Page, selector: str) -> list[float] | None:
    """The box around every shown match, if whole in the viewport, unless CLIPPED."""
    return page.evaluate(
        """([selector, clip]) => {
          const rects = [...document.querySelectorAll(selector)]
            .filter((node) => node.getClientRects().length)
            .map((node) => node.getBoundingClientRect())
            .filter((r) => r.width);
          if (!rects.length) return null;
          const box = [
            Math.min(...rects.map((r) => r.left)), Math.min(...rects.map((r) => r.top)),
            Math.max(...rects.map((r) => r.right)), Math.max(...rects.map((r) => r.bottom)),
          ];
          if (!clip) return box[1] < 0 || box[3] > innerHeight ? null : box;
          const cut = [box[0], Math.max(box[1], 0), box[2], Math.min(box[3], innerHeight)];
          return cut[3] - cut[1] > 40 ? cut : null;
        }""",
        [selector, selector in CLIPPED],
    )


def api_get(path: str) -> dict:
    with urllib.request.urlopen(BASE + path, timeout=30) as response:
        return json.load(response)


def api_state() -> dict:
    return api_get("/api/state")


def session_state() -> str:
    return (api_state().get("session_state") or {}).get("state", "")


def turn(rec: Recorder, phase: str, send, timeout: float = 600) -> None:
    send()
    start = time.time()
    while session_state() == "idle" and time.time() - start < 10:
        rec.shot(phase)
        time.sleep(0.2)
    if session_state() == "idle":
        sys.exit(f"{phase} : le tour n'a pas démarré (message refusé ?)")
    while session_state() != "idle" and time.time() - start < timeout:
        rec.shot(phase)
        time.sleep(0.5)
    if session_state() != "idle":
        sys.exit(f"{phase} : le tour dure encore après {timeout} s")
    rec.hold(phase + "_done", 2.5)


def guide_button(page: Page, kind: str) -> str:
    """The guided tour's button, which must be in the expected role (`do` or `next`)."""
    button = page.locator("#guide-do")
    button.wait_for(timeout=15000)
    page.wait_for_function(
        """(kind) => {
          const b = document.getElementById("guide-do");
          return !b.hidden && b.getAttribute("aria-busy") !== "true"
            && b.classList.contains("is-next") === (kind === "next");
        }""",
        arg=kind,
        timeout=15000,
    )
    return "#guide-do"


def main_sequence(page: Page, folder: Path) -> None:
    rec = Recorder(page, folder, MAIN_BOXES)
    page.goto(BASE + "/")
    page.wait_for_timeout(2500)
    page.select_option("#scenario-picker", "bare_llm")
    page.wait_for_timeout(800)
    guide_button(page, "do")
    rec.hold("bare_scenario", 2)
    page.click("#guide-do")  # fills the suggested prompt
    page.wait_for_timeout(600)
    guide_button(page, "do")
    rec.hold("bare_filled", 1.2)
    turn(rec, "bare_turn", lambda: page.click("#guide-do"))
    guide_button(page, "next")
    rec.hold("bare_next", 1)
    page.click("#guide-do")  # « Scénario suivant »
    page.wait_for_function("document.getElementById('scenario-picker').value !== 'bare_llm'")
    page.wait_for_timeout(1000)
    rec.hold("bare_followed", 1)

    page.select_option("#scenario-picker", "native_tools")
    page.wait_for_timeout(1200)
    guide_button(page, "do")
    rec.hold("tools_scenario", 1.5)
    turn(rec, "tools_turn", lambda: page.click("#guide-do"))
    show_tools(page)
    rec.hold("tools_final", 2)
    page.click("#bar-spend-toggle")
    page.wait_for_selector("#bar-spend-panel", state="visible", timeout=10000)
    page.wait_for_timeout(1200)
    rec.hold("spend", 1)
    # Said here so that the take can be judged: « non mesuré » means no `greenops` extra.
    print("Dépense :", " | ".join(page.inner_text("#bar-spend-panel").split("\n")[:14]))
    page.keyboard.press("Escape")
    rec.save()


def show_tools(page: Page) -> None:
    """Bring the tool call's steps into Orchestration's view and the tool descriptions into
    Contexte LLM's, and mark both for measuring.

    After a turn each pane sits at its end, and later calls fold what was already read
    (« Déjà lu à l'appel précédent ») : the first unfolded heading is taken.
    """
    called = page.evaluate(
        """() => {
          const steps = [...document.querySelectorAll("#orch-scroll .turn-step")];
          const title = (node) => node.querySelector(".turn-step-title")?.textContent ?? "";
          const first = steps.findIndex((node) => /^Demande/.test(title(node)));
          const last = steps.findIndex((node) => /^Réinjecte/.test(title(node)));
          if (first < 0 || last < first) return false;
          for (const node of steps.slice(first, last + 1)) node.dataset.demo = "tool-step";
          const scroll = document.getElementById("orch-scroll");
          scroll.scrollTop += steps[first].getBoundingClientRect().top
            - scroll.getBoundingClientRect().top - 24;
          const label = [...document.querySelectorAll("#ctx .ctx-section-label")].find(
            (node) => !node.closest("details:not([open])")
              && /^\\s*Descriptions d.outils · /.test(node.textContent));
          if (label) {
            label.dataset.demo = "tools-desc";
            const pane = document.getElementById("ctx");
            pane.scrollTop += label.getBoundingClientRect().top
              - pane.getBoundingClientRect().top - pane.clientHeight * 0.3;
          }
          return true;
        }"""
    )
    if not called:
        sys.exit("main : le modèle n'a pas appelé l'outil, refaites la prise `main`.")
    page.wait_for_timeout(600)


def map_sequence(page: Page, folder: Path) -> None:
    """V1.4: the harness map (seven subsystems) of the conversation `main` just held."""
    rec = Recorder(page, folder, MAP_BOXES)
    page.goto(BASE + "/")
    page.wait_for_selector("#harness-map-open:not([disabled])", timeout=15000)
    page.wait_for_timeout(1500)
    page.locator("#harness-map-open").click()
    page.wait_for_timeout(600)
    rec.hold("map_open", 3.5)
    rec.save()


def scroll_to(rec: Recorder, section: str, phase: str) -> None:
    """Glide the page to a stage's top, filmed, as a trainer would scroll."""
    rec.page.evaluate(
        """(id) => window.scrollTo({
          top: document.getElementById(id).getBoundingClientRect().top + scrollY - 12,
          behavior: "smooth",
        })""",
        section,
    )
    for _ in range(6):
        rec.shot(phase)
        time.sleep(0.12)


def next_step(page: Page, stepper: str) -> None:
    """The ▶ of a stage's stepper, which reveals one more step of its drawing."""
    page.locator(f"#{stepper} .diagram-step-next").click()
    page.wait_for_timeout(700)


def rewind(page: Page, stepper: str) -> None:
    """Back to the first step: a new text leaves the drawing whole."""
    back = page.locator(f"#{stepper} .diagram-step-prev")
    for _ in range(10):
        if back.get_attribute("aria-disabled") == "true" or back.is_disabled():
            return
        back.click()
        page.wait_for_timeout(150)


def llm_sequence(page: Page, folder: Path) -> None:
    rec = Recorder(page, folder, LAB_BOXES)
    page.goto(BASE + "/llm")
    page.wait_for_timeout(2000)
    rec.hold("llm_intro", 1.2)
    box = page.locator("#llm-prompt")
    box.fill("")
    box.click()
    rec.type(LAB_PROMPT, "llm_type")
    page.locator("#tokenize-button").click()
    page.wait_for_timeout(1200)
    rewind(page, "input-stepper")
    rec.hold("input_text", 1)
    next_step(page, "input-stepper")  # the tokens
    rec.hold("input_tokens", 1.2)
    next_step(page, "input-stepper")  # their ids, all the model reads
    rec.hold("input_ids", 1.5)
    scroll_to(rec, "stage-transfo", "transfo_scroll")
    rec.hold("transfo_embedding", 1.5)
    page.locator("#transfo-next").click()  # the last word looks at the others
    rec.hold("transfo_attention", 1.5)
    scroll_to(rec, "stage-output", "output_scroll")
    rec.hold("output_logits", 1.5)
    page.locator("#llm-step-button").click()
    page.wait_for_function("!document.getElementById('llm-step-append').disabled", timeout=60000)
    page.wait_for_timeout(600)
    rec.hold("output_draw", 2)
    rec.save()


def rag_sequence(page: Page, folder: Path) -> None:
    """The guided tour (« Dérouler »): no run, which would need the RAG models downloaded."""
    rec = Recorder(page, folder, RAG_BOXES)
    page.goto(BASE + "/rag#build")
    page.wait_for_timeout(2000)
    page.locator("button[data-mode=play]").click()
    rec.hold("rag_intro", 1)
    for _ in range(5):  # Documents to Question: BUILD, then the start of RUN
        next_step(page, "rag-stepper")
        rec.hold("rag_steps", 0.6)
    page.evaluate(
        """() => window.scrollTo(0, document.getElementById("rag-focus")
          .getBoundingClientRect().top + scrollY - 90)"""
    )
    page.wait_for_timeout(500)
    rec.hold("rag_done", 1.2)
    page.evaluate("window.scrollTo(0, 0)")
    page.locator("#rag-tab-sheets").click()  # V1.2: the sheets, one of the five tabs
    page.wait_for_selector("#rag-sh-list .rag-sh-entry", timeout=15000)
    page.wait_for_timeout(600)
    rec.hold("rag_sheet_top", 0.8)
    page.locator("#rag-sh-list .rag-sh-entry[data-sheet-type=architecture]").nth(
        SHEET_INDEX
    ).click()
    page.wait_for_selector("#rag-sh-sheet .rag-sh-block", timeout=15000)
    page.locator("#rag-sh-sheet .rag-sh-compliance > summary").click()  # folded (T7)
    page.locator("#rag-sh-sheet .rag-sh-block[data-block=compliance]").scroll_into_view_if_needed()
    page.wait_for_timeout(500)
    rec.hold("rag_sheet", 1.2)
    rec.save()


def mcp_sequence(page: Page, folder: Path) -> None:
    """The local glossary server, joined by stdio: no network needed."""
    rec = Recorder(page, folder, MCP_BOXES)
    page.goto(BASE + "/mcp")
    page.wait_for_timeout(2000)
    rec.hold("mcp_intro", 1)
    page.locator("#mcp-connect").click()
    rec.hold("mcp_handshake", 5)
    rec.hold("mcp_done", 1.2)
    rec.save()


def wait_new_run(before: set[str], timeout: float = 1800) -> None:
    """Until a run that was not in `before` has ended, and the session waits again."""
    start = time.time()
    while time.time() - start < timeout:
        runs = api_get("/api/agent_eval/state")["runs"]
        new = [run for run in runs if run["run_id"] not in before]
        if new and new[-1]["status"] != "running" and session_state() == "idle":
            return
        time.sleep(1)
    sys.exit(f"evaluation : pas de nouveau lancement terminé après {timeout} s.")


def evaluation_sequence(page: Page, folder: Path) -> None:
    """The first case played three times: its tries side by side (no reply is judged here)."""
    rec = Recorder(page, folder, EVAL_BOXES)
    page.goto(BASE + "/evaluation")
    launch = page.get_by_role("button", name="Lancer 3 fois").first
    launch.wait_for(timeout=30000)
    page.wait_for_timeout(1000)
    # « Par où commencer ? » is there before the first run only; on a retake, the button alone
    launch.evaluate(
        "(node) => (document.querySelector('#ev-start .ev-start') ?? node).dataset.demo = 'launch'"
    )
    rec.hold("eval_start", 1)
    before = {run["run_id"] for run in api_get("/api/agent_eval/state")["runs"]}
    launch.click()
    wait_new_run(before)
    page.goto(BASE + "/evaluation")  # drawn again: only the new run's tries, not a previous one's
    page.wait_for_function(
        """() => document.querySelectorAll("#ev-detail .ev-columns > article").length === 3""",
        timeout=30000,
    )
    page.wait_for_timeout(1500)
    page.evaluate(
        """() => window.scrollTo(0, document.querySelector("#ev-detail .ev-answers")
          .getBoundingClientRect().top + scrollY - 12)"""
    )
    page.wait_for_timeout(500)
    rec.hold("eval_tries", 1)
    rec.save()


def security_sequence(page: Page, folder: Path) -> None:
    """V1.1 vague 2: the Sécurité page, a control then a limit unfolded in place."""
    rec = Recorder(page, folder, SEC_BOXES)
    page.goto(BASE + "/security")
    page.wait_for_selector("#sec-missions li", timeout=15000)
    page.wait_for_timeout(1500)
    rec.hold("sec_intro", 1.5)
    page.locator("#sec-tab-controls").click()  # S27: a tab per part
    page.wait_for_selector("#sec-path li", timeout=15000)
    page.wait_for_timeout(600)
    rec.hold("sec_control", 1.5)
    page.locator("#sec-tab-limits").click()
    page.locator("#sec-limits").scroll_into_view_if_needed()
    page.locator("#sec-limits .disclosure-row-head").first.click()  # S29: its family
    page.locator("#sec-limits .sec-limit .disclosure-row-head").first.click()
    page.wait_for_timeout(400)
    page.evaluate(
        """() => window.scrollBy(0, document.querySelector("#sec-limits .sec-limit")
          .getBoundingClientRect().top - 260)"""
    )
    page.wait_for_timeout(400)
    rec.hold("sec_limit", 1.5)
    rec.save()


if __name__ == "__main__":
    sequences = {
        "main": main_sequence,
        "map": map_sequence,
        "llm": llm_sequence,
        "rag": rag_sequence,
        "mcp": mcp_sequence,
        "evaluation": evaluation_sequence,
        "security": security_sequence,
    }
    sys.stdout.reconfigure(encoding="utf-8")  # « CO₂ » into a file or a pipe, on Windows
    parser = argparse.ArgumentParser(description="Capture HarnessLab for the README demo.")
    parser.add_argument("frames", type=Path, help="dossier des captures")
    parser.add_argument(
        "sequence", nargs="*", choices=list(sequences), help="prises à refaire (toutes par défaut)"
    )
    parser.add_argument("--channel", default="chrome", help="chrome ou msedge")
    parser.add_argument("--base", required=True, help="adresse du HarnessLab lancé pour la démo")
    args = parser.parse_args()
    BASE = args.base.rstrip("/")
    state = api_state()
    if (state.get("session_state") or {}).get("language") != "fr":
        sys.exit("HarnessLab doit tourner en français (les libellés cherchés sont en français).")
    if session_state() != "idle":
        sys.exit("HarnessLab doit avoir un modèle chargé et attendre (état « idle »).")
    # Said so that no take of a simulated model is published.
    print(f"Modèle chargé : {(state.get('active_model') or {}).get('label', 'inconnu')}")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=args.channel)
        page = browser.new_page(viewport=VIEWPORT)
        for name in args.sequence or sequences:  # some alone: takes that came out badly
            sequences[name](page, args.frames / name)
        browser.close()
    print(f"Images dans {args.frames}")
