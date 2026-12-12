#!/usr/bin/env python3
"""Reconstruct the original, verified TechDraw Studio installer from repository parts."""
from pathlib import Path
import hashlib
import json
import zipfile

KATALOG = Path(__file__).resolve().parent
DANE = KATALOG / 'docs' / 'downloads'

def main():
    m = json.loads((DANE / 'manifest.json').read_text(encoding='utf-8'))
    plik = KATALOG / m['filename']
    tymczasowy = plik.with_suffix('.zip.tmp')
    suma = hashlib.sha256()
    rozmiar = 0
    try:
        with tymczasowy.open('wb') as wyjscie:
            for czesc in m['parts']:
                sciezka = (DANE / czesc['file']).resolve()
                if DANE.resolve() not in sciezka.parents:
                    raise ValueError('Nieprawidłowa ścieżka części.')
                dane = sciezka.read_bytes()
                if len(dane) != czesc['bytes'] or hashlib.sha256(dane).hexdigest() != czesc['sha256']:
                    raise ValueError(f'Niepoprawna część: {sciezka.name}')
                wyjscie.write(dane)
                suma.update(dane)
                rozmiar += len(dane)
        if rozmiar != m['bytes'] or suma.hexdigest() != m['sha256']:
            raise ValueError('Niezgodna suma kontrolna ZIP.')
        with zipfile.ZipFile(tymczasowy) as archiwum:
            if archiwum.testzip() is not None:
                raise ValueError('Uszkodzony ZIP.')
        if plik.exists() and hashlib.sha256(plik.read_bytes()).hexdigest() != m['sha256']:
            raise FileExistsError(f'Nie zastępuję istniejącego pliku: {plik}')
        tymczasowy.replace(plik)
        print(f'OK: {plik.name} | SHA-256: {suma.hexdigest()}')
    finally:
        tymczasowy.unlink(missing_ok=True)

if __name__ == '__main__':
    main()
