#!/usr/bin/env python3
"""Synchronize the checked-in add-on folder with the author-approved 1.0 ZIP."""
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
import ast
import hashlib
import zipfile

KATALOG = Path(__file__).resolve().parent
ARCHIWUM = KATALOG / 'TechDrawStudio_1.0.0_MOD.zip'
SUMA = 'a48d0d9a427e6208d8f646d076fffe767dbcc084a1d5c6aac34a20af9d3ac1dc'
NAZWA = 'RysunekTechniczny'

def main():
    if hashlib.sha256(ARCHIWUM.read_bytes()).hexdigest() != SUMA:
        raise ValueError('Archiwum nie odpowiada zatwierdzonemu wydaniu.')
    with TemporaryDirectory(dir=KATALOG) as tmp:
        roboczy = Path(tmp)
        with zipfile.ZipFile(ARCHIWUM) as z:
            entries = z.infolist()
            if len(entries) != 368 or z.testzip() is not None:
                raise ValueError('Nieprawidłowa zawartość ZIP.')
            names = set()
            for i in entries:
                p = PurePosixPath(i.filename)
                if p.is_absolute() or '..' in p.parts or '\\' in i.filename or p.parts[0] != NAZWA or i.is_dir() or i.filename in names:
                    raise ValueError('Nieoczekiwana ścieżka w ZIP.')
                names.add(i.filename)
                cel = roboczy.joinpath(*p.parts)
                cel.parent.mkdir(parents=True, exist_ok=True)
                cel.write_bytes(z.read(i))
        nowy = roboczy / NAZWA
        python = list(nowy.rglob('*.py'))
        if len(python) != 193:
            raise ValueError('Nieprawidłowa liczba plików Python.')
        for p in python:
            ast.parse(p.read_text(encoding='utf-8'), filename=str(p))
        stary = KATALOG / NAZWA
        kopia = roboczy / 'poprzedni'
        if stary.exists():
            stary.rename(kopia)
        try:
            nowy.rename(stary)
        except Exception:
            if kopia.exists():
                kopia.rename(stary)
            raise
    for n in ('BRAKUJACE_ZASOBY.json', 'test_source_preview.py'):
        (KATALOG / n).unlink(missing_ok=True)
    readme = KATALOG / 'README.md'
    s = readme.read_text(encoding='utf-8')
    s = s.replace('The complete installable package is separate from the earlier 0.9.0 source-preview tree until the latest source tree has been synchronized. Do not mix the two versions.', 'The [RysunekTechniczny](RysunekTechniczny) source tree matches the complete 1.0.0 installation ZIP. Earlier 0.9.0 source-preview files remain available in Git history.')
    readme.write_text(s, encoding='utf-8')
    (KATALOG / 'README_SOURCE.md').write_text('# Source tree status\n\nThe current RysunekTechniczny directory matches the author-approved 1.0.0 installation ZIP (internal build 1.0.3). The 0.9.0 preview and its tests remain in Git history.\n', encoding='utf-8')
    print('OK: 368 files, 193 Python syntax checks; source synchronized.')

if __name__ == '__main__':
    main()
