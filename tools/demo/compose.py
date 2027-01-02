"""Compose the README demo from drive.py's screenshots: captions, highlights, title and end cards.

Writes `harness-lab-demo.gif`, `.mp4` and the guide's `atelier.jpg` into `docs/assets` (or `--out`)
with ffmpeg (the `PATH`'s, else the binary of the `imageio-ffmpeg` package when it is installed).
Fonts: Segoe UI and Segoe UI Emoji (Windows). Every highlight is a box drive.py measured on that
very screenshot, and every number in a label is one it read there; the module count and the
training's length come from `content/scenarios.yaml`.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "docs" / "assets"
W, SCREEN_H, BAR = 1280, 720, 72
H = SCREEN_H + BAR
SCALE = W / 1600
GIF_WIDTHS, GIF_MAX_BYTES = (1120, 1024, 960), 3_000_000
# Charte générique v2.1 (dark frames): highlights in `primaire` and `alerte-texte` of the light
# theme (white label on them), page `fond`, gold `accent`, secondary text `texte-attenue`.
PRIMARY, DEEP, ACCENT, ORANGE, LAVENDER = "#1D5BC2", "#0F1318", "#E3C26B", "#9A4A00", "#A3ADBA"
FONTS = Path("C:/Windows/Fonts")
EMOJI = ImageFont.truetype(str(FONTS / "seguiemj.ttf"), 109)  # bitmap strike, scaled after


def ffmpeg_exe() -> str:
    """ffmpeg from the PATH, else imageio-ffmpeg's binary (`uv run --with imageio-ffmpeg`)."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
    except ImportError:
        sys.exit(
            "ffmpeg introuvable : installez-le, ou lancez avec `uv run --with imageio-ffmpeg`."
        )
    return imageio_ffmpeg.get_ffmpeg_exe()


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def emoji(char: str, size: int) -> Image.Image:
    im = Image.new("RGBA", (260, 260), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((60, 60), char, font=EMOJI, embedded_color=True)
    im = im.crop(im.getbbox())
    scale = size / max(im.size)  # within a square: a tall one stays inside the banner
    return im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)


def screen(path: Path) -> Image.Image:
    shot = Image.open(path).convert("RGB").resize((W, SCREEN_H), Image.LANCZOS)
    img = Image.new("RGB", (W, H), DEEP)
    img.paste(shot, (0, BAR))
    return img


def caption(img: Image.Image, step: str, text: str, icon: str) -> None:
    d = ImageDraw.Draw(img)
    d.ellipse([20, 16, 60, 56], fill=ACCENT)
    d.text((40, 36), step, font=font("segoeuib.ttf", 24), fill=DEEP, anchor="mm")
    e = emoji(icon, 34)
    img.paste(e, (76, 36 - e.height // 2), e)
    d.text((122, 36), text, font=font("seguisb.ttf", 26), fill="white", anchor="lm")


def highlight(img: Image.Image, box, label: str, color: str = ORANGE, side: str = "above") -> None:
    x0, y0, x1, y1 = [round(v * SCALE) for v in box]
    y0, y1 = y0 + BAR, y1 + BAR
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], radius=12, outline=color, width=5)
    f = font("segoeuib.ttf", 20)
    width = d.textlength(label, font=f)
    lx = min(max(x0, 8), W - width - 28)
    ly = y0 - 38 if side == "above" else y1 + 10
    if side == "inside" and y1 - y0 > 80:  # the box's top right corner, where there is room
        lx, ly = x1 - width - 30, y0 + 8
    ly = min(max(ly, BAR + 4), H - 40)  # a box at the screen's edge keeps its label visible
    d.rounded_rectangle([lx, ly, lx + width + 20, ly + 32], radius=8, fill=color)
    d.text((lx + 10, ly + 16), label, font=f, fill="white", anchor="lm")


def card(lines, icons) -> Image.Image:
    img = Image.new("RGB", (W, H), DEEP)
    d = ImageDraw.Draw(img)
    d.rectangle([0, H - 10, W, H], fill=ACCENT)
    y = 210
    for text, name, size, color in lines:
        d.text((W // 2, y), text, font=font(name, size), fill=color, anchor="mm")
        y += size + 34
    gap = 300
    x = W // 2 - gap * (len(icons) - 1) // 2
    for char, label in icons:
        e = emoji(char, 64)
        img.paste(e, (x - e.width // 2, 520), e)
        d.text((x, 620), label, font=font("seguisb.ttf", 24), fill="white", anchor="mm")
        x += gap
    return img


class Film:
    def __init__(self, frames: Path) -> None:
        self.frames, self.shots = frames, []  # (image, seconds)
        self.entries: dict[Path, dict] = {}  # screenshot -> its manifest entry

    def phase(self, sequence: str, name: str) -> list[Path]:
        manifest_path = self.frames / sequence / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        paths = []
        for entry in manifest:
            if entry["phase"] == name:
                path = self.frames / sequence / entry["file"]
                self.entries[path] = entry
                paths.append(path)
        if not paths:
            sys.exit(f"Aucune capture pour {sequence}/{name} : relancez drive.py.")
        return paths

    def fact(self, path: Path, name: str):
        """A figure drive.py read on that screenshot."""
        value = self.entries[path].get("facts", {}).get(name)
        if value is None:
            sys.exit(f"« {name} » non lu sur {path} : refaites la prise avec drive.py.")
        return value

    def add(self, img: Image.Image, seconds: float) -> None:
        self.shots.append((img, seconds))

    def run(self, paths, step, text, total, icon, highlights=()) -> None:
        for path in paths:
            img = screen(path)
            caption(img, step, text, icon)
            for box, *rest in highlights:
                name, box = box, self.entries[path].get("boxes", {}).get(box)
                if box is None:  # not (whole) in view
                    print(f"Cadre « {name} » non mesuré sur {path} : sauté.", file=sys.stderr)
                    continue
                highlight(img, box, *rest)
            self.add(img, total / len(paths))


def program() -> tuple[int, str]:
    """The number of modules of `content/scenarios.yaml`'s programme, and its length."""
    text = (ROOT / "content" / "scenarios.yaml").read_text(encoding="utf-8")
    block = re.search(r"^program:\n(.*?)^\S", text, re.S | re.M).group(1)
    minutes = [int(m) for m in re.findall(r"duration_min: (\d+)", block)]
    hours, rest = divmod(sum(minutes), 60)
    return len(minutes), f"{hours} h" + (f" {rest:02d}" if rest else "")


def build(frames: Path) -> Film:
    film = Film(frames)
    title = [
        ("HarnessLab", "segoeuib.ttf", 96, "white"),
        ("Ce qu'un harnais agentique ajoute à un LLM nu,", "seguisb.ttf", 38, "white"),
        ("brique par brique", "seguisb.ttf", 38, ACCENT),
    ]
    badges = [
        ("💻", "SLM local, sur CPU"),
        ("🧩", "Briques activables"),
        ("🔍", "Tout est visible"),
    ]
    film.add(card(title, badges), 2.5)

    def seq(sequence: str):
        return lambda name: film.phase(sequence, name)

    main, harness_map, lab, rag, mcp, ev, sec = map(
        seq, ("main", "map", "llm", "rag", "mcp", "evaluation", "security")
    )

    guided = "Parcours guidé : « Faire cette étape » fait la manipulation"
    film.run(
        main("bare_scenario")[-1:],
        "1",
        "Le LLM nu : toutes les briques éteintes",
        2.2,
        "🤖",
        [("picker", "Scénario « LLM nu »"), ("guide_button", "Faire cette étape", PRIMARY)],
    )
    film.run(main("bare_filled")[-1:], "1", guided, 1.4, "🤖", [("guide", "L'étape en cours")])
    film.run(main("bare_turn"), "1", "Le LLM nu reçoit votre message, et rien d'autre", 2.2, "🤖")
    done = main("bare_turn_done")[-1:]
    film.run(
        done,
        "1",
        "Sans outil, il ne peut pas connaître l'heure",
        2.8,
        "🤷",
        [
            ("answer", "Réponse sans outil", ORANGE, "below"),
            ("ctx", f"Contexte : {film.fact(done[0], 'context_tokens')} tokens", PRIMARY),
        ],
    )
    film.run(
        main("bare_next")[-1:],
        "1",
        "Puis « Scénario suivant » enchaîne le programme",
        1.4,
        "⏭",
        [("guide", "Scénario suivant", PRIMARY)],
    )
    film.run(
        main("bare_followed")[-1:],
        "1",
        "Puis « Scénario suivant » enchaîne le programme",
        1.4,
        "⏭",
        [("picker", "Le scénario suivant est ouvert", PRIMARY)],
    )
    film.run(
        main("tools_scenario")[-1:],
        "2",
        "On branche des briques : prompt système, mémoire, outils",
        2.0,
        "🧩",
        [("picker", "Scénario « Outils natifs »"), ("guide", "Même question", PRIMARY)],
    )
    film.run(
        main("tools_turn"),
        "2",
        "Le modèle demande un outil, le harnais l'exécute et réinjecte le résultat",
        3.5,
        "🔧",
    )
    final = main("tools_final")[-1:]
    answer = ("answer", "Réponse avec l'outil", ORANGE, "below")
    visible = "La réponse s'appuie sur l'outil, et chaque étape est visible"
    film.run(final, "2", visible, 1.4, "✅", [answer])
    film.run(
        final,
        "2",
        visible,
        3.5,
        "✅",
        [
            answer,
            ("tool_cycle", "Le cycle d'appel de l'outil", ORANGE, "below"),
            (
                "tools_desc",
                f"Descriptions d'outils : {film.fact(final[0], 'tools_tokens')} tokens",
                PRIMARY,
            ),
            ("schema_tools", "Les outils, sur le schéma", PRIMARY),
        ],
    )
    film.run(
        main("spend")[-1:],
        "2",
        "« Dépense » : durée, coût et empreinte de la séance",
        3.0,
        "💶",
        [("spend_panel", "Bilan de la séance, une couleur par mesure", PRIMARY, "below")],
    )

    opened = harness_map("map_open")[-1:]
    film.run(
        opened,
        "3",
        f"La carte du harnais : {film.fact(opened[0], 'subsystems')} sous-systèmes, "
        "vos briques à leur place",
        3.0,
        "🗺",
        [("map", "Les briques de la conversation, par sous-système", ORANGE, "below")],
    )

    inside = "L'Atelier LLM : ce qui se passe dans le modèle"
    film.run(lab("llm_intro")[-1:] + lab("llm_type"), "4", inside, 2.0, "🔬")
    numbers = "Le texte devient des tokens, puis des nombres"
    film.run(
        lab("input_text") + lab("input_tokens") + lab("input_ids")[:-1], "4", numbers, 1.6, "🔢"
    )
    film.run(
        lab("input_ids")[-1:],
        "4",
        numbers,
        1.8,
        "🔢",
        [("chips", "Le modèle ne lit que ces nombres", ORANGE, "below")],
    )
    layers = "Chaque nombre devient un vecteur, que les couches transforment"
    film.run(lab("transfo_scroll") + lab("transfo_embedding"), "4", layers, 1.6, "🧠")
    film.run(lab("transfo_attention")[-1:], "4", layers, 2.0, "🧠")
    odds = "Une probabilité pour chaque token suivant"
    film.run(lab("output_scroll") + lab("output_logits")[:-1], "4", odds, 1.2, "📊")
    logits = lab("output_logits")[-1:]
    film.run(
        logits,
        "4",
        odds,
        1.8,
        "📊",
        [("logits", f"Les {film.fact(logits[0], 'logits')} plus probables", PRIMARY, "below")],
    )
    film.run(
        lab("output_draw")[-1:],
        "4",
        "Puis un token est tiré au sort : c'est toute la génération",
        2.4,
        "🎲",
        [("token", "Token tiré selon ces chances")],
    )

    chain = "L'Atelier RAG : la chaîne de recherche, étape par étape"
    film.run(rag("rag_intro") + rag("rag_steps"), "5", chain, 2.5, "📚")
    film.run(
        rag("rag_done")[-1:],
        "5",
        chain,
        1.5,
        "📚",
        [("focus", "Ce que fait chaque étape", PRIMARY, "below")],
    )
    sheets = "Chaque architecture a sa fiche, jusqu'à la conformité"
    top = rag("rag_sheet_top")[-1:]
    film.run(
        top,
        "5",
        sheets,
        1.6,
        "📋",
        [("tabs", " · ".join(film.fact(top[0], "rag_tabs")), PRIMARY, "below")],
    )
    film.run(
        rag("rag_sheet")[-1:],
        "5",
        sheets,
        1.8,
        "📋",
        [("sheet", "La conformité de l'architecture", PRIMARY, "below")],
    )

    protocol = "L'Atelier MCP : le protocole, message par message"
    film.run(mcp("mcp_intro") + mcp("mcp_handshake"), "6", protocol, 2.5, "🔌")
    film.run(
        mcp("mcp_done")[-1:],
        "6",
        protocol,
        2.0,
        "🔌",
        [
            ("seq", "Les messages JSON-RPC, capturés", ORANGE, "below"),
            ("model", "Outils, ressources et prompts du serveur", PRIMARY, "below"),
        ],
    )

    evaluation = "La page Évaluation : l'agent marche-t-il encore après un changement ?"
    film.run(
        ev("eval_start")[-1:],
        "7",
        evaluation,
        1.8,
        "🧪",
        [("launch", "« Lancer 3 fois » : le même cas, trois essais", ORANGE, "inside")],
    )
    film.run(
        ev("eval_tries")[-1:],
        "7",
        evaluation,
        3.4,
        "🧪",
        [("tries", "Les trois essais, côte à côte", PRIMARY, "below")],
    )

    security = "La page Sécurité : ce que le harnais contrôle, refuse et journalise"
    film.run(
        sec("sec_intro")[-1:],
        "8",
        security,
        1.8,
        "🛡",
        [("missions", "Trois pièges à jouer dans le harnais", ORANGE, "inside")],
    )
    film.run(
        sec("sec_control")[-1:],
        "8",
        security,
        1.6,
        "🛡",
        [("path", "Les contrôles, dans l'ordre où ils s'appliquent", PRIMARY, "below")],
    )
    film.run(
        sec("sec_limit")[-1:],
        "8",
        security,
        2.0,
        "🛡",
        [("limit", "Ce que le harnais ne protège pas", PRIMARY, "inside")],
    )

    modules, length = program()
    end = [
        ("uv run harness-lab", "consolab.ttf", 64, ACCENT),
        (f"{modules} modules de formation · {length} · 3 ateliers", "seguisb.ttf", 36, "white"),
        (
            "Raisonnement · mémoire · outils · RAG · MCP · skills · hooks · sous-agent",
            "segoeui.ttf",
            26,
            LAVENDER,
        ),
    ]
    systems = [("🪟", "Windows"), ("🐧", "Linux"), ("🍎", "macOS (puce Apple)")]
    film.add(card(end, systems), 3.0)
    return film


def render(film: Film, work: Path, out: Path) -> None:
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    lines = []
    for i, (img, seconds) in enumerate(film.shots):
        path = work / f"{i:04d}.png"
        img.save(path)
        lines += [f"file '{path.as_posix()}'", f"duration {seconds:.3f}"]
    lines.append(f"file '{path.as_posix()}'")  # the concat demuxer ignores the last duration
    concat = work / "concat.txt"
    concat.write_text("\n".join(lines), encoding="utf-8")
    source = [
        ffmpeg_exe(),
        "-loglevel",
        "error",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat),
    ]
    out.mkdir(parents=True, exist_ok=True)
    gif = out / "harness-lab-demo.gif"
    mp4 = out / "harness-lab-demo.mp4"
    for width in GIF_WIDTHS:  # the widest that fits: what the model writes changes the weight
        palette = (
            f"fps=10,scale={width}:-1:flags=lanczos,split[a][b];"
            "[a]palettegen=max_colors=128:stats_mode=diff[p];"
            "[b][p]paletteuse=dither=none:diff_mode=rectangle"
        )
        subprocess.run([*source, "-vf", palette, "-loop", "0", str(gif)], check=True)
        if gif.stat().st_size <= GIF_MAX_BYTES:
            break
    else:
        sys.exit(f"{gif} dépasse {GIF_MAX_BYTES / 1e6:.0f} Mo même à {width} px de large.")
    video = ["-vf", "fps=25,format=yuv420p", "-c:v", "libx264", "-crf", "23", "-preset", "slow"]
    subprocess.run([*source, *video, "-movflags", "+faststart", str(mp4)], check=True)


def still(film: Film, out: Path) -> None:
    """The guide's picture of the atelier: the last screenshot after the tools turn, bare."""
    shot = Image.open(film.phase("main", "tools_final")[-1]).convert("RGB")
    shot = shot.resize((W, SCREEN_H), Image.LANCZOS)
    shot.save(out / "atelier.jpg", quality=88, optimize=True, progressive=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # « CO₂ » into a file or a pipe, on Windows
    parser = argparse.ArgumentParser(description="Compose the README demo.")
    parser.add_argument("frames", type=Path, help="dossier des captures de drive.py")
    parser.add_argument("--out", type=Path, default=ASSETS, help="défaut : docs/assets")
    args = parser.parse_args()
    film = build(args.frames)
    render(film, args.frames / "composed", args.out)
    still(film, args.out)
    size = (args.out / "harness-lab-demo.gif").stat().st_size / 1e6
    seconds = sum(s for _, s in film.shots)
    print(f"{len(film.shots)} images, {seconds:.1f} s, GIF {size:.2f} Mo -> {args.out}")
