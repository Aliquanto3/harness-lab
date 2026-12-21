"""Verrou E2E inter-processus du run J à Q (un seul E2E à la fois sur le PC).

Usage : uv run python C:/Users/Utilisateur/Documents/GitHub/hl3-tools/e2e_lock.py <étiquette> -- <commande...>
Exemple : ... e2e_lock.py J3 -- uv run --with playwright==1.56.0 python tools/e2e/run_e2e.py --channel msedge --only diagnostic

Le verrou est un dossier (mkdir est atomique). Un verrou de plus de 60 min est réputé abandonné.
Attente maximale : 120 min, puis code de sortie 75. Le code de sortie de la commande est rendu tel quel.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

LOCK = Path(r"C:\Users\Utilisateur\Documents\GitHub\.e2e-lock")
STALE_S = 60 * 60
WAIT_MAX_S = 120 * 60
POLL_S = 20


def main() -> int:
    if "--" not in sys.argv:
        print(__doc__)
        return 2
    sep = sys.argv.index("--")
    label = " ".join(sys.argv[1:sep]) or "?"
    cmd = sys.argv[sep + 1 :]
    start = time.time()
    while True:
        try:
            LOCK.mkdir()
            break
        except FileExistsError:
            try:
                age = time.time() - LOCK.stat().st_mtime
            except FileNotFoundError:
                continue
            if age > STALE_S:
                print(f"[e2e-lock] verrou abandonné ({int(age)} s), repris", flush=True)
                try:
                    for f in LOCK.iterdir():
                        f.unlink()
                    LOCK.rmdir()
                except OSError:
                    pass
                continue
            if time.time() - start > WAIT_MAX_S:
                print("[e2e-lock] attente trop longue, abandon", flush=True)
                return 75
            owner = (LOCK / "owner.txt").read_text(encoding="utf-8") if (LOCK / "owner.txt").exists() else "?"
            print(f"[e2e-lock] occupé par {owner}, attente {POLL_S} s", flush=True)
            time.sleep(POLL_S)
    try:
        (LOCK / "owner.txt").write_text(f"{label} pid={os.getpid()} {time.strftime('%H:%M')}", encoding="utf-8")
        print(f"[e2e-lock] pris par {label}", flush=True)
        return subprocess.call(cmd)
    finally:
        try:
            (LOCK / "owner.txt").unlink(missing_ok=True)
            LOCK.rmdir()
        except OSError:
            pass
        print("[e2e-lock] rendu", flush=True)


if __name__ == "__main__":
    sys.exit(main())
