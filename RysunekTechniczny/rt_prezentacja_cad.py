"""Natywny eksport TechDraw do oddzielnej, oznaczonej kopii prezentacyjnej SVG."""
from pathlib import Path
from tempfile import TemporaryDirectory
from rt_prezentacja import stylizuj, LIMIT


def eksportuj(page,cel,w):
    if w.styl in ('edison','1989'): raise ValueError('Eksport odbywa się z osobnej planszy historycznej.')
    from rt_dodatkowe_cad import otworz
    import TechDrawGui
    if page.TypeId!='TechDraw::DrawPage': raise ValueError('Wybierz arkusz TechDraw.')
    cel=Path(cel)
    if cel.suffix.lower()!='.svg': raise ValueError('Wymagane rozszerzenie SVG.')
    if cel.exists(): raise ValueError('Wybierz nową nazwę; nie nadpisujemy dokumentacji.')
    if not cel.parent.is_dir(): raise ValueError('Nie znaleziono katalogu docelowego.')
    with TemporaryDirectory() as k:
        zrodlo=Path(k)/'natywny.svg'; otworz(page)
        TechDrawGui.exportPageAsSvg(page,str(zrodlo))
        if not zrodlo.is_file() or zrodlo.stat().st_size>LIMIT: raise ValueError('Nie uzyskano prawidłowego eksportu SVG.')
        wynik=stylizuj(zrodlo.read_text(encoding='utf-8'),w)
    # Wyłączne utworzenie pliku chroni istniejący eksport przed wyścigiem.
    # Brak pełnego zapisu nie może pozostawić pliku wyglądającego na poprawny.
    f=None
    try:
        f=cel.open('x',encoding='utf-8'); f.write(wynik); f.close()
    except Exception:
        if f is not None:
            f.close(); cel.unlink(missing_ok=True)
        raise
    return str(cel)
