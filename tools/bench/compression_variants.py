# ruff: noqa: E501
"""J13 bench: short comparison of the compression variants (AM-12a, decision D9).

Variants (the same ten French texts for each: 5 tool results, 5 RAG extracts of the corpus):

* `rules`        Headroom 0.38.0 as the project uses it (no model);
* `surprisal`    a causal LM reads the text, never generates; the most predictable tokens are
                 dropped. Used with the loaded SLM and with a small "measure" model;
* `abstractive`  the same SLM rewrites the text shorter (generation);
* `llmlingua2`   not measured here (no weights downloaded): the report states the licence and
                 formats found at the source, and the command to run it is printed by `commands`.

The windowed read never uses `logits_all` over a long context: windows of `WINDOW` tokens, one
small context (`n_ctx = WINDOW + 8`), so the logits buffer stays at a few hundred MB at most.

No dependency is added to the project: run with `uv run` (+ `--extra compression` for rules).
Since J14 the windowed read and the mask (`WINDOW`, `windows`, `keep_mask`, `log_softmax_at`)
are imported from the product (`harness_lab.compression.surprisal`, pure functions: one copy,
the product's keep-whole rule for numbers and acronyms is not applied here, the J13 figures
stay comparable). Importing `harness_lab` reads the user's data folder: run the bench with
`HARNESS_LAB_DATA_DIR` set to a fresh temporary folder (the first line of `commands` does).
Every `measure` run writes its OWN result file (never overwrites an older one); `report`
rebuilds the Markdown report from every file and does not fail on an error row. A run in error
is counted apart and is out of the denominators.

    uv run python tools/bench/compression_variants.py commands
    uv run python tools/bench/compression_variants.py report
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import subprocess
import sys
import time
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
# J14: the windowed read and the mask are the product's (`compression/surprisal.py`): one copy.
from harness_lab.compression.surprisal import (  # noqa: E402
    WINDOW,
    keep_mask,
    log_softmax_at,
    windows,
)

__all__ = ["WINDOW", "keep_mask", "log_softmax_at", "windows"]
CORPUS = ROOT / "content" / "corpus"
DEFAULT_OUT = ROOT / "tools" / "bench" / "results" / "2026-12-j13-compression"
DEFAULT_REPORT = (
    ROOT / "_bmad-output" / "implementation-artifacts" / "rapport-banc-compression-2026-12.md"
)
TARGET_RATIO = 0.5  # share of tokens kept by the surprisal variants
SPEC_MAX_SECONDS = 10.0  # SPEC: a 2,000-character text measured in under 10 s
SPEC_CHARS = 2000
DEGENERATE_RATIO = 0.1  # an output keeping under 10 % of the text is flagged, not trusted
VARIANTS = ("rules", "surprisal", "abstractive")

# --------------------------------------------------------------------------
# The ten texts. A text has `key_facts`: strings that must survive (normalised substring).
# --------------------------------------------------------------------------

TOOL_RESULTS = [
    {
        "id": "outil-json-commandes",
        "kind": "tool",
        "key_facts": ["CMD-4471", "retard de livraison"],
        "text": json.dumps(
            [
                {
                    "id": f"CMD-{4465 + i}",
                    "client": "Exemplia",
                    "statut": "livree",
                    "montant": 120 + i,
                }
                for i in range(6)
            ]
            + [
                {
                    "id": "CMD-4471",
                    "client": "Exemplia",
                    "statut": "retard de livraison",
                    "montant": 126,
                }
            ]
            + [
                {
                    "id": f"CMD-{4472 + i}",
                    "client": "Exemplia",
                    "statut": "livree",
                    "montant": 130 + i,
                }
                for i in range(6)
            ],
            ensure_ascii=False,
            indent=1,
        ),
    },
    {
        "id": "outil-journal-serveur",
        "kind": "tool",
        "key_facts": ["disque plein", "srv-compta-02"],
        "text": "\n".join(
            [
                f"2026-12-18 09:{m:02d}:12 INFO srv-compta-02 sauvegarde incrementale terminee en 41 s"
                for m in range(0, 24, 2)
            ]
            + ["2026-12-18 09:25:40 ERREUR srv-compta-02 disque plein sur /var/lib/compta"]
            + [
                f"2026-12-18 09:{m:02d}:12 INFO srv-compta-02 sauvegarde incrementale terminee en 41 s"
                for m in range(26, 40, 2)
            ]
        ),
    },
    {
        "id": "outil-fichier-config",
        "kind": "tool",
        "key_facts": ["timeout_s = 45", "mode_degrade"],
        "text": (
            "# Configuration du service de relance, lue par l'outil read_file.\n"
            '[service]\nnom = "relance"\nport = 8443\ntimeout_s = 45\nnouvelle_tentative = 3\n'
            'journal = "/var/log/relance.log"\n\n'
            "# Le mode degrade coupe l'envoi des courriels et garde seulement les alertes.\n"
            '[alertes]\nmode_degrade = true\ncanal = "astreinte"\n'
            "# Cette section est conservee pour compatibilite avec l'ancienne version du service, "
            "elle n'est plus lue depuis la version 3 et peut etre supprimee sans effet.\n"
            '[ancien]\nactif = false\nhote = "localhost"\n'
        ),
    },
    {
        "id": "outil-page-web",
        "kind": "tool",
        "key_facts": ["17 janvier", "3 salles"],
        "text": (
            "Salon de la logistique : programme de la semaine. Le salon se tient du 14 au 17 "
            "janvier à Lyon. Les conférences ont lieu dans 3 salles, ouvertes de 9 h à 18 h. "
            "L'entrée est gratuite sur inscription. Un service de navette relie la gare de la "
            "Part-Dieu au parc des expositions toutes les 15 minutes. Le déjeuner est proposé "
            "sur place par plusieurs traiteurs. La remise des prix a lieu le dernier jour, le "
            "17 janvier, à 16 h. Pour toute question, un formulaire de contact est disponible "
            "en bas de page. Cookies : ce site utilise des cookies pour mesurer sa fréquentation."
        ),
    },
    {
        "id": "outil-liste-resultats",
        "kind": "tool",
        "key_facts": ["facture 2026-199", "contestée"],
        "text": "\n".join(
            [
                f"Facture 2026-{100 + i} : fournisseur Dupont SA, montant 1 200 euros, statut payée"
                for i in range(0, 28)
            ]
            + ["Facture 2026-199 : fournisseur Dupont SA, montant 1 200 euros, statut contestée"]
        ),
    },
]

# RAG extracts: corpus file, facts that must survive, max chars (cut at a paragraph).
RAG_EXTRACTS = [
    ("astreinte.md", ["06 07 08 09 10", "30 minutes"], 1500),
    ("deplacements.md", ["130 euros", "4 heures et demie"], 2000),
    ("mots_de_passe.md", ["14 caractères", "100 000"], 2300),
    ("sauvegardes.md", ["35 jours", "4 heures"], 2100),
    ("classification.md", ["Transvault", "7 jours"], 2400),
]


def rag_text(path: Path, max_chars: int) -> str:
    """Body of a corpus file: no title, no HTML comment, cut at a paragraph boundary."""
    raw = path.read_text(encoding="utf-8")
    paragraphs = [
        p.strip()
        for p in raw.split("\n\n")
        if p.strip() and not p.startswith("#") and not p.startswith("<!--")
    ]
    kept: list[str] = []
    for p in paragraphs:
        if sum(len(k) + 2 for k in kept) + len(p) > max_chars and kept:
            break
        kept.append(p)
    return "\n\n".join(kept)


def load_texts(corpus: Path = CORPUS) -> list[dict]:
    texts = [dict(t) for t in TOOL_RESULTS]
    for name, facts, max_chars in RAG_EXTRACTS:
        texts.append(
            {
                "id": f"rag-{name.removesuffix('.md')}",
                "kind": "rag",
                "key_facts": facts,
                "text": rag_text(corpus / name, max_chars),
            }
        )
    return texts


# --------------------------------------------------------------------------
# Pure logic (tested without any model).
# --------------------------------------------------------------------------


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text)).casefold().strip()


def facts_kept(text: str, facts: list[str]) -> tuple[int, int]:
    """(facts found in `text`, facts expected); compared normalised."""
    body = norm(text)
    return sum(1 for f in facts if norm(f) in body), len(facts)


def summarize(rows: list[dict]) -> dict:
    """Errors are counted apart and leave every denominator."""
    ok = [r for r in rows if not r.get("error")]
    errors = [r for r in rows if r.get("error")]
    found = sum(r["facts_found"] for r in ok)
    degenerate = [r["id"] for r in ok if r.get("ratio", 1.0) < DEGENERATE_RATIO]
    expected = sum(r["facts_expected"] for r in ok)
    return {
        "n_ok": len(ok),
        "n_error": len(errors),
        "median_s": round(statistics.median(r["seconds"] for r in ok), 2) if ok else None,
        "max_s": round(max(r["seconds"] for r in ok), 2) if ok else None,
        "mean_ratio": round(statistics.fmean(r["ratio"] for r in ok), 2) if ok else None,
        "facts": f"{found}/{expected}" if ok else None,
        # Counted in `mean_ratio` (they are real outputs) but named, so the mean is read with them.
        "degenerate": degenerate,
    }


def result_path(out: Path, variant: str, label: str, now: datetime | None = None) -> Path:
    """A new file per run: `<variant>__<label>__<UTC stamp>.json`, never an existing one."""
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    base = f"{variant}__{re.sub(r'[^A-Za-z0-9._-]', '-', label)}__{stamp}"
    path = out / f"{base}.json"
    n = 1
    while path.exists():
        n += 1
        path = out / f"{base}-{n}.json"
    return path


def load_results(out: Path) -> tuple[list[dict], list[str]]:
    """Every readable result file; an unreadable one is named, not fatal."""
    results, bad = [], []
    for p in sorted(out.glob("*.json")) if out.is_dir() else []:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            data["file"] = p.name
            results.append(data)
        except (OSError, ValueError):
            bad.append(p.name)
    return results, bad


def _cell(value, unit: str = "") -> str:
    return "n/d" if value is None else f"{value}{unit}"


def render_table(results: list[dict]) -> str:
    head = (
        "| Variante | Modèle | Mo (fichier) | RAM ajoutée (Mo) | durée médiane (s) | durée max (s) "
        "| taux (part gardée) | sorties dégénérées (< 10 %, comptées dans le taux) "
        "| faits clés gardés | textes en erreur | poste |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|\n"
    )
    lines = []
    for r in results:
        s = summarize(r.get("rows", []))
        lines.append(
            f"| {r['variant']} | {r.get('label', '')} | {_cell(r.get('file_mb'))} "
            f"| {_cell(r.get('ram_added_mb'))} | {_cell(s['median_s'])} | {_cell(s['max_s'])} "
            f"| {_cell(s['mean_ratio'])} | {', '.join(s['degenerate']) or 'aucune'} | {_cell(s['facts'])} | {s['n_error']} sur "
            f"{s['n_ok'] + s['n_error']} | {r.get('host', 'poste de dev, à remesurer')} |"
        )
    return head + "\n".join(lines)


def spec_verdict(results: list[dict], variant: str) -> str:
    """The SPEC threshold on the longest text (>= 2,000 characters) for one variant."""
    rows = [
        row
        for r in results
        if r["variant"] == variant
        for row in r.get("rows", [])
        if not row.get("error") and row.get("chars", 0) >= SPEC_CHARS
    ]
    if not rows:
        return "non mesuré"
    worst = max(row["seconds"] for row in rows)
    return f"{'sous' if worst < SPEC_MAX_SECONDS else 'AU-DESSUS DE'} {SPEC_MAX_SECONDS:g} s ({worst:.1f} s)"


# --------------------------------------------------------------------------
# Server probe (run by Anaël; loopback only).
# --------------------------------------------------------------------------


def is_loopback(url: str) -> bool:
    return bool(re.match(r"^https?://(127\.0\.0\.1|localhost|\[::1\])(:\d+)?(/|$)", url))


def has_prompt_probabilities(response: dict, prompt_tokens: int) -> bool:
    """True when the reply carries one log-probability per INPUT token (at least
    `prompt_tokens - 1`), whatever the field: `logprobs.token_logprobs` (OpenAI echo) or
    `prompt_logprobs`. Probabilities of generated tokens only do not count."""
    candidates = []
    choices = response.get("choices") or []
    if choices and isinstance(choices[0], dict):
        lp = choices[0].get("logprobs") or {}
        if isinstance(lp, dict):
            candidates.append(lp.get("token_logprobs"))
    candidates.append(response.get("prompt_logprobs"))
    return any(isinstance(c, list) and len(c) >= prompt_tokens - 1 for c in candidates)


def probe_server(url: str, model: str, kind: str) -> dict:
    if not is_loopback(url):
        raise SystemExit(f"URL refusée (boucle locale seulement) : {url}")
    import urllib.request

    prompt = "Le renard brun saute par-dessus le chien paresseux et disparaît dans la forêt."
    if kind == "ollama":  # /v1/completions with echo
        endpoint, body = (
            "/v1/completions",
            {"model": model, "prompt": prompt, "max_tokens": 1, "echo": True, "logprobs": 1},
        )
    else:  # llama-server
        endpoint, body = (
            "/v1/completions",
            {"model": model, "prompt": prompt, "max_tokens": 1, "echo": True, "logprobs": 1},
        )
    req = urllib.request.Request(
        url.rstrip("/") + endpoint,
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    out: dict = {
        "kind": kind,
        "url": url,
        "endpoint": endpoint,
        "prompt_words": len(prompt.split()),
    }
    # No proxy: a loopback call must never leave through HTTP(S)_PROXY.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=120) as resp:  # noqa: S310 (loopback checked)
            data = json.loads(resp.read().decode("utf-8"))
        out["prompt_probabilities"] = has_prompt_probabilities(data, len(prompt.split()) + 2)
        out["response_keys"] = sorted(data)
    except Exception as exc:  # reported, never raised: the report lists it as an error
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


# --------------------------------------------------------------------------
# Measurement (child process: one variant, one model, ten texts).
# --------------------------------------------------------------------------


def _load_llama(gguf: Path, n_ctx: int, logits_all: bool):
    from llama_cpp import Llama

    return Llama(
        model_path=str(gguf),
        n_ctx=n_ctx,
        n_batch=n_ctx,
        logits_all=logits_all,
        n_threads=None,
        verbose=False,
    )


def surprisal_compress(llm, text: str, ratio: float) -> str:
    import numpy as np

    ids = llm.tokenize(text.encode("utf-8"), add_bos=False, special=False)
    kept_ids: list[int] = []
    for chunk in windows(ids):
        llm.reset()
        llm.eval(chunk)
        scores = np.asarray(llm.scores[: len(chunk)], dtype="float64")
        top = scores[:-1].max(axis=1, keepdims=True)
        lse = np.log(np.exp(scores[:-1] - top).sum(axis=1)) + top[:, 0]
        picked = scores[np.arange(len(chunk) - 1), chunk[1:]]
        sur = [math.inf, *(lse - picked).tolist()]
        mask = keep_mask(sur, ratio)
        kept_ids.extend(t for t, m in zip(chunk, mask, strict=True) if m)
    return llm.detokenize(kept_ids).decode("utf-8", errors="replace")


def abstractive_compress(llm, text: str) -> str:
    prompt = (
        "<|im_start|>user\nRésume le texte suivant en français en moitié moins de mots. "
        "Garde tous les nombres, noms et identifiants exacts.\n\n"
        f"{text}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )
    out = llm.create_completion(prompt, max_tokens=400, temperature=0.0, stop=["<|im_end|>"])
    return out["choices"][0]["text"].strip()


def _child(args: argparse.Namespace) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import psutil

    proc = psutil.Process()
    rss0 = proc.memory_info().rss >> 20
    peak = rss0
    rows: list[dict] = []
    started = time.perf_counter()
    compress = None
    gguf = Path(args.gguf) if args.gguf else None
    file_mb = round(gguf.stat().st_size / 2**20) if gguf and gguf.is_file() else None
    if args.variant == "rules":
        sys.path.insert(0, str(ROOT / "src"))
        from harness_lab.compression.headroom_adapter import HeadroomCompressor

        comp = HeadroomCompressor()
        compress = lambda t: comp.compress(t).text  # noqa: E731
    else:
        if gguf is None or not gguf.is_file():
            return {"error": f"modèle introuvable : {gguf}"}
        if args.variant == "surprisal":
            llm = _load_llama(gguf, WINDOW + 8, True)
            compress = lambda t: surprisal_compress(llm, t, args.ratio)  # noqa: E731
        else:
            llm = _load_llama(gguf, 2048, False)
            compress = lambda t: abstractive_compress(llm, t)  # noqa: E731
    load_s = round(time.perf_counter() - started, 2)
    for item in load_texts():
        row = {"id": item["id"], "kind": item["kind"], "chars": len(item["text"])}
        t0 = time.perf_counter()
        try:
            out = compress(item["text"])
            row["seconds"] = round(time.perf_counter() - t0, 2)
            row["chars_after"] = len(out)
            row["ratio"] = round(len(out) / max(1, len(item["text"])), 3)
            row["facts_found"], row["facts_expected"] = facts_kept(out, item["key_facts"])
            row["output"] = out
        except Exception as exc:  # one text in error does not stop the run
            row["error"] = f"{type(exc).__name__}: {exc}"
        rows.append(row)
        peak = max(peak, proc.memory_info().rss >> 20)
    return {"rows": rows, "file_mb": file_mb, "load_s": load_s, "ram_added_mb": peak - rss0}


def run_child(cmd: list[str], timeout: float = 3600) -> subprocess.CompletedProcess:
    """The child writes UTF-8 (stdout reconfigured in `main`); decode it as such, never with
    the locale code page (cp1252 on Windows turned "é" into "Ã©" in the first results)."""
    return subprocess.run(
        cmd,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def run_measure(args: argparse.Namespace) -> int:
    import platform

    if args.variant != "rules" and not args.gguf:
        print("--gguf est obligatoire pour cette variante.", file=sys.stderr)
        return 2
    cmd = [
        sys.executable,
        "-I",
        str(Path(__file__).resolve()),
        "_child",
        args.variant,
        "--ratio",
        str(args.ratio),
    ] + (["--gguf", args.gguf] if args.gguf else [])
    proc = run_child(cmd)
    try:
        child = json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        child = {"error": f"sortie illisible (code {proc.returncode}) : {proc.stderr[-400:]}"}
    result = {
        "variant": args.variant,
        "label": args.label,
        "ratio_target": args.ratio,
        "host": f"poste de dev, à remesurer ({platform.platform()})",
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        **child,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    path = result_path(args.out, args.variant, args.label)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"écrit : {path}")
    print(json.dumps(summarize(result.get("rows", [])), ensure_ascii=False))
    return 0 if "error" not in result else 1


LLMLINGUA_FACTS = """\
## LLMLingua-2 : licence et formats (lu sur l'API publique du Hub le 2026-12-20, à vérifier)

Licences, tailles et commits recopiés à la main d'une lecture de l'API du Hub
(`https://huggingface.co/api/models/<dépôt>`, 2026-12-20) : **à vérifier** à la source avant
J15, aucun poids n'ayant été téléchargé.

| Dépôt | Licence | Poids | Réserve |
|---|---|---|---|
| microsoft/llmlingua-2-xlm-roberta-large-meetingbank | MIT | model.safetensors, 2 235 829 648 octets (2,1 Go) | Pas d'ONNX ; trop gros pour un « quelques centaines de Mo » |
| microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank | Apache-2.0 | model.safetensors, 709 388 104 octets (677 Mo) | Pas d'ONNX officiel ; commit 5f0c8279 |
| ldenoue/llmlingua-2-bert-base-multilingual-cased-meetingbank | non déclarée dans la fiche | onnx/model.onnx 709 630 959 o ; onnx/model_quantized.onnx 178 566 832 o (170 Mo) | Conversion communautaire ; licence non déclarée, donc inutilisable en l'état ; commit d7070a9b |
| aablsk-chaptr/llmlingua-2-xlm-roberta-large-meetingbank-onnx | non déclarée | aucun fichier .onnx listé | inutilisable en l'état |

Verdict (critère de la story J13) : **LLMLingua-2 écarté pour l'instant**, faute de poids ONNX
sous licence compatible déclarée (les modèles officiels n'ont pas d'ONNX ; la seule conversion
trouvée n'a pas de licence déclarée). Réouverture : une conversion ONNX dont la licence est
déclarée et compatible (ou une conversion faite par le projet à partir du modèle officiel,
licence à vérifier), puis une mesure sur ces dix textes.

Aucun de ces modèles n'a été téléchargé ni exécuté : la qualité sur du français et la durée
sont **non mesurées**. Les poids ont été entraînés sur MeetingBank (réunions, anglais) : leur
valeur sur du français reste à vérifier (le modèle de base est multilingue).
"""


def commands_text() -> str:
    py = "uv run python tools/bench/compression_variants.py"
    slm = r"$env:LOCALAPPDATA\HarnessLab\models\Qwen3.5-2B-Q4_K_M.gguf"
    return "\n".join(
        [
            "# À rejouer par Anaël : ligne par ligne, PowerShell, depuis la racine du dépôt. Chaque ligne écrit son propre fichier.",
            "# Le banc ne lit aucune clé et n'appelle aucun service cloud (seule la sonde appelle un serveur, en boucle locale).",
            "# Dossier de données à part : le banc importe harness_lab, il ne lit ni n'écrit vos réglages.",
            '$env:HARNESS_LAB_DATA_DIR = "$env:TEMP\\harness-lab-banc-j13"',
            "uv run --extra compression python tools/bench/compression_variants.py measure rules --label headroom-0.38.0",
            f'{py} measure surprisal --label "Qwen3.5-2B-Q4_K_M" --gguf "{slm}"',
            f'{py} measure abstractive --label "Qwen3.5-2B-Q4_K_M" --gguf "{slm}"',
            "# Modèle de mesure 0,5 à 0,6 milliard (à télécharger vous-même ; chemin à adapter) :",
            f'{py} measure surprisal --label "mesure-0.6B" --gguf "C:\\chemin\\modele-0.6b-Q8_0.gguf"',
            "# Les serveurs rendent-ils les probabilités du texte d'entrée ? (serveur lancé par vous, boucle locale)",
            f"{py} probe-server --kind ollama --url http://127.0.0.1:11434 --model <nom-du-modele>",
            f"{py} probe-server --kind llama-server --url http://127.0.0.1:8080 --model <alias>",
            f"{py} report",
        ]
    )


def run_report(args: argparse.Namespace) -> int:
    results, bad = load_results(args.out)
    measures = [r for r in results if "variant" in r and "kind" not in r]
    probes = [r for r in results if "kind" in r and "variant" not in r]
    parts = [
        "## Tableau mesuré (régénéré par `report`)",
        render_table([r for r in measures if "rows" in r]) if measures else "_Aucune mesure._",
    ]
    errs = [r for r in measures if "rows" not in r]
    for r in errs:
        parts.append(
            f"- Exécution en erreur, hors tableau : {r['variant']} {r.get('label', '')} : {r.get('error')}"
        )
    for variant in VARIANTS:
        parts.append(
            f"- Seuil du SPEC (texte de {SPEC_CHARS} caractères) pour `{variant}` : {spec_verdict(measures, variant)}"
        )
    for p in probes:
        parts.append(
            f"- Sonde {p['kind']} ({p['url']}) : "
            + (
                p["error"]
                if "error" in p
                else f"probabilités du texte d'entrée : {p['prompt_probabilities']}"
            )
        )
    for b in bad:
        parts.append(f"- Fichier de résultats illisible, ignoré : {b}")
    parts.append(LLMLINGUA_FACTS)
    text = "\n\n".join(parts) + "\n"
    if args.write:
        Path(args.write).write_text(text, encoding="utf-8")
    print(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("commands")
    sub.add_parser("texts")
    m = sub.add_parser("measure")
    m.add_argument("variant", choices=VARIANTS)
    m.add_argument("--gguf")
    m.add_argument("--label", default="defaut")
    m.add_argument("--ratio", type=float, default=TARGET_RATIO)
    m.add_argument("--out", type=Path, default=DEFAULT_OUT)
    c = sub.add_parser("_child")
    c.add_argument("variant", choices=VARIANTS)
    c.add_argument("--gguf")
    c.add_argument("--ratio", type=float, default=TARGET_RATIO)
    pr = sub.add_parser("probe-server")
    pr.add_argument("--kind", choices=("ollama", "llama-server"), required=True)
    pr.add_argument("--url", required=True)
    pr.add_argument("--model", required=True)
    pr.add_argument("--out", type=Path, default=DEFAULT_OUT)
    r = sub.add_parser("report")
    r.add_argument("--out", type=Path, default=DEFAULT_OUT)
    r.add_argument("--write")
    sys.stdout.reconfigure(encoding="utf-8")
    args = ap.parse_args(argv)
    if args.cmd == "commands":
        print(commands_text())
        return 0
    if args.cmd == "texts":
        for t in load_texts():
            print(f"{t['id']}\t{t['kind']}\t{len(t['text'])} car.\t{t['key_facts']}")
        return 0
    if args.cmd == "_child":
        # ASCII on the pipe: no code page can garble it, and no U+2028 splits the line.
        print(json.dumps(_child(args), ensure_ascii=True))
        return 0
    if args.cmd == "measure":
        return run_measure(args)
    if args.cmd == "probe-server":
        res = probe_server(args.url, args.model, args.kind)
        args.out.mkdir(parents=True, exist_ok=True)
        path = args.out / f"probe-{args.kind}-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}.json"
        path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(res, ensure_ascii=False))
        return 1 if "error" in res else 0
    return run_report(args)


if __name__ == "__main__":
    raise SystemExit(main())
