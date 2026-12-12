#!/usr/bin/env python3
"""Public source-preview regression tests; no FreeCAD or external Python packages needed."""
from pathlib import Path
import subprocess
import sys

KATALOG = Path(__file__).resolve().parent / "RysunekTechniczny"
TESTY = ("jezyki_0900", "numeracja_0815", "uklad_0814", "papier_0812")

def main():
    for plik in KATALOG.rglob("*.py"):
        compile(plik.read_text(encoding="utf-8"), str(plik), "exec")
    for test in TESTY:
        subprocess.run([sys.executable, str(KATALOG / "testy" / (test + ".py"))],
                       cwd=KATALOG, check=True)
    print("Source preview checks passed / Testy podglądu źródeł zaliczone.")

if __name__ == "__main__":
    main()
