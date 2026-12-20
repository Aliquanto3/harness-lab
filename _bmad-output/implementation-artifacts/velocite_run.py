"""Vélocité du run autonome, calculée depuis le journal de run-autonome.md.

Usage : uv run python _bmad-output/implementation-artifacts/velocite_run.py [chemin du journal]

Lit les lignes « - AAAA-MM-JJ HH:MM · story · étape · résultat · commit ».
Rend, par story fusionnée : durée du premier « dev » à la « fusion », temps par étape
(dev, second avis, revue, attente CI et fusion), nombre de CI rouges ; puis le débit
de fusions par heure, par fenêtre de parallélisme, et les pauses de plus d'une heure.
"""

from __future__ import annotations

import re
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

LINE = re.compile(r"^- (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) · ([^·]+?) · ([^·]+?) · (.*)$")
SKIP = {"run", "R1", "R2"}  # lignes de pilotage, pas des stories
STAGES = ("dev", "second-avis", "review", "CI", "E2E", "fusion")


def read(path: Path):
    events = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        m = LINE.match(raw.strip())
        if m:
            at = datetime.strptime(m[1], "%Y-%m-%d %H:%M")
            events.append((at, m[2].strip(), m[3].strip(), m[4]))
    return sorted(events, key=lambda e: e[0])


def minutes(delta: timedelta) -> int:
    return round(delta.total_seconds() / 60)


def per_story(events):
    by = defaultdict(list)
    for at, story, stage, text in events:
        if story not in SKIP and stage in STAGES:
            by[story].append((at, stage, text))
    rows = []
    for story, evs in by.items():
        merged = [at for at, stage, _ in evs if stage == "fusion"]
        if not merged:
            continue
        start, end = evs[0][0], merged[-1]
        first = {}
        for at, stage, _ in evs:
            first.setdefault(stage, at)
        # Temps par étape : de la première ligne de l'étape à la première ligne de l'étape suivante.
        marks = sorted((at, stage) for stage, at in first.items())
        spent = defaultdict(int)
        for (at, stage), (nxt, _) in zip(marks, marks[1:] + [(end, "fin")]):
            spent[stage] += minutes(nxt - at)
        red = sum(1 for _, stage, text in evs if stage == "CI" and "rouge" in text)
        reviews = sum(1 for _, stage, text in evs if stage == "review" and "passe" in text)
        rows.append((story, start, end, minutes(end - start), dict(spent), red, reviews))
    return sorted(rows, key=lambda r: r[2])


def busy_windows(events, gap_minutes=60):
    """Fenêtres d'activité séparées par une pause de plus de gap_minutes."""
    windows, start, last = [], None, None
    for at, *_ in events:
        if start is None:
            start = last = at
        elif minutes(at - last) > gap_minutes:
            windows.append((start, last))
            start = at
        last = at
    if start is not None:
        windows.append((start, last))
    return windows


def main() -> None:
    here = Path(__file__).with_name("run-autonome.md")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else here
    events = read(path)
    rows = per_story(events)
    print(f"Journal : {path.name}, {len(events)} lignes, {len(rows)} stories fusionnées\n")
    print("| Story | Lancée | Fusionnée | Durée (min) | Dev | Second avis | Revue | CI+E2E | CI rouges | Passes |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for story, start, end, total, spent, red, reviews in rows:
        ci = spent.get("CI", 0) + spent.get("E2E", 0)
        print(
            f"| {story} | {start:%d %H:%M} | {end:%d %H:%M} | {total} | {spent.get('dev', 0)} "
            f"| {spent.get('second-avis', 0)} | {spent.get('review', 0)} | {ci} | {red} | {reviews} |"
        )
    if rows:
        totals = [r[3] for r in rows]
        print(f"\nDurée médiane d'une story : {statistics.median(totals):.0f} min ; CI rouges : {sum(r[5] for r in rows)}")
    print("\nDébit par fenêtre d'activité (pauses de plus d'une heure exclues) :")
    for start, end in busy_windows(events):
        n = sum(1 for r in rows if start <= r[2] <= end)
        hours = max(minutes(end - start), 1) / 60
        if n:
            print(f"- {start:%d %H:%M} → {end:%d %H:%M} : {n} fusions en {hours:.1f} h, {n / hours:.1f} par heure")
    print("\nDébit par heure glissante (fusions dans l'heure qui précède chaque fusion) :")
    ends = [r[2] for r in rows]
    for end in ends[-10:]:
        n = sum(1 for e in ends if end - timedelta(hours=1) < e <= end)
        print(f"- {end:%d %H:%M} : {n}")


if __name__ == "__main__":
    main()
