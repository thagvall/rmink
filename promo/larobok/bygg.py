"""Bygg kapitlen: python bygg.py [brak vatten sverige ritning]. Hamnar i promo/out/larobok/."""

import importlib
import sys
from pathlib import Path

from sidor import oversikt

ALLA = ["brak", "vatten", "sverige", "ritning"]
UT = Path(__file__).resolve().parents[1] / "out" / "larobok"

if __name__ == "__main__":
    for namn in sys.argv[1:] or ALLA:
        bok = importlib.import_module(namn).bygg()
        fil = bok.skriv(UT)
        oversikt(bok.bilder(False), UT / f"{bok.namn}-sidor.png")
        oversikt(bok.bilder(True), UT / f"{bok.namn}-facit.png")
        print(f"{bok.namn}: {len(bok.sidor)} sidor, {len(bok.lankar)} länkar, "
              f"{sum(len(s.facit) for s in bok.sidor)} streck facit, {fil.stat().st_size // 1024} kB")
