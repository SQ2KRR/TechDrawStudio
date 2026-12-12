# SPDX-License-Identifier: MIT
"""Wspólny zapis plansz i arkuszy. Folder jest ustawieniem profilu FreeCAD."""
import os
from io import StringIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from rt_jezyk import PREF, tr

KLUCZ = 'OstatniFolderEksportu'
FORMATY = (('svg', 'Zapisz SVG…'), ('pdf', 'PDF…'), ('png', 'PNG 300 dpi…'))


def folder_startowy(pref, dokumenty):
    zapis = pref.GetString(KLUCZ, '')
    for kandydat in (zapis, dokumenty, Path.home()):
        if not kandydat:
            continue
        p = Path(kandydat)
        try:
            if p.is_absolute() and p.is_dir():
                return p
        except (OSError, ValueError):
            continue
    return Path.home()


def nazwa_pliku(folder, nazwa, format_pliku):
    # W nazwach części występują m.in. skale 1:2, ułamki oraz ukośniki.
    rdzen = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', nazwa).strip(' .')[:110] or 'TechDraw'
    if re.match(r'^(CON|PRN|AUX|NUL|COM\d|LPT\d)(\.|$)', rdzen, re.I):
        rdzen = '_' + rdzen
    cel = folder / (rdzen+'.'+format_pliku)
    nr = 1
    while cel.exists():
        nr += 1
        cel = folder / f'{rdzen} ({nr}).{format_pliku}'
    return cel


def rozmiar_mm(svg):
    """W natywnym TechDraw viewBox bywa dziesięciokrotnie większy niż arkusz."""
    element = next(ET.iterparse(StringIO(svg), events=('start',)))[1]
    if element.tag.rsplit('}', 1)[-1] != 'svg':
        raise ValueError(tr('Nieprawidłowy arkusz SVG.'))
    wymiary = []
    for pole in ('width', 'height'):
        m = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*mm\s*', element.get(pole, ''))
        if not m or not 0 < float(m[1]) <= 2000:
            raise ValueError(tr('Brak prawidłowych wymiarów arkusza w milimetrach.'))
        wymiary.append(float(m[1]))
    return tuple(wymiary)


def do_wydruku(svg):
    """Qt5 tworzy pustą ścieżkę PDF dla wcięć otaczających tspan w tabliczce.

    Usuwamy tylko łamanie wiersza z wcięciem, zachowując tekst i jego odstępy.
    Zmiana dotyczy pamięciowej kopii SVG przeznaczonej do wydruku.
    """
    svg = re.sub(r'(<text\b[^>]*>)[ \t]*\r?\n\s*(?=<tspan\b)', r'\1', svg)
    return re.sub(r'</tspan>[ \t]*\r?\n\s*</text>', '</tspan></text>', svg)


def sprawdz_zapis(plik, format_pliku):
    if not plik.is_file() or plik.stat().st_size == 0:
        raise OSError(tr('Eksport nie utworzył pliku.'))
    if format_pliku == 'svg':
        # Kontrola kompletności także wtedy, gdy natywna funkcja nie zgłasza błędu.
        if ET.parse(plik).getroot().tag.rsplit('}', 1)[-1] != 'svg':
            raise ValueError(tr('Nieprawidłowy arkusz SVG.'))
        return
    with plik.open('rb') as f:
        naglowek = f.read(8)
        f.seek(max(0, plik.stat().st_size-1024))
        koniec = f.read()
    if format_pliku == 'pdf':
        poprawny = naglowek.startswith(b'%PDF-') and b'%%EOF' in koniec
    else:
        poprawny = naglowek == b'\x89PNG\r\n\x1a\n' and koniec.endswith(b'IEND\xaeB`\x82')
    if not poprawny:
        raise OSError(tr('Niepełny plik po eksporcie.'))


def zapisz_do_pliku(cel, format_pliku, zapisz, pref):
    """Nie zastępuj poprzedniej kopii, dopóki eksport nie zakończy się poprawnie."""
    if cel.suffix.lower() != '.'+format_pliku:
        raise ValueError(tr('Wymagane rozszerzenie pliku')+' .'+format_pliku)
    with TemporaryDirectory(prefix='.tds-', dir=str(cel.parent)) as katalog:
        roboczy = Path(katalog) / ('rysunek.'+format_pliku)
        zapisz(str(roboczy))
        sprawdz_zapis(roboczy, format_pliku)
        os.replace(roboczy, cel)
    pref.SetString(KLUCZ, str(cel.parent))
    return str(cel)


def dialog_zapisu(rodzic, nazwa, format_pliku, zapisz):
    from PySide import QtCore, QtWidgets as Q
    import FreeCAD as App
    pref = App.ParamGet(PREF)
    dokumenty = QtCore.QStandardPaths.writableLocation(QtCore.QStandardPaths.DocumentsLocation)
    folder = folder_startowy(pref, dokumenty)
    propozycja = nazwa_pliku(folder, nazwa, format_pliku)
    tytul = tr('Zapisz jako')+' '+format_pliku.upper()
    filtr = f'{format_pliku.upper()} (*.{format_pliku})'
    sciezka, _ = Q.QFileDialog.getSaveFileName(rodzic, tytul, str(propozycja), filtr)
    if not sciezka:
        return None
    cel = Path(sciezka)
    if not cel.suffix:
        cel = Path(sciezka+'.'+format_pliku)
        # Dialog systemowy potwierdza nadpisanie jedynie dla wpisanej nazwy.
        if cel.exists():
            decyzja = Q.QMessageBox.question(rodzic, tytul, tr('Zastąpić istniejący plik?')+'\n'+str(cel),
                                             Q.QMessageBox.Yes | Q.QMessageBox.No, Q.QMessageBox.No)
            if decyzja != Q.QMessageBox.Yes:
                return None
    return zapisz_do_pliku(cel, format_pliku, zapisz, pref)


def zapisz_arkusz(page, format_pliku, plik):
    """Eksportuj zawartość bieżącego arkusza z ostatnimi poprawkami użytkownika."""
    import FreeCAD as App
    import TechDrawGui
    from rt_proces_cad import gotowy, widoki_strony
    if not App.ActiveDocument or page.Document.Name != App.ActiveDocument.Name:
        raise ValueError(tr('Arkusz nie należy do aktywnego dokumentu.'))
    if widoki_strony(page):
        gotowy(page)
    if format_pliku == 'svg':
        TechDrawGui.exportPageAsSvg(page, plik)
    elif format_pliku in ('pdf', 'png'):
        # PDF i PNG powstają z rzeczywistego wektorowego eksportu TechDraw.
        from rt_widok_historyczny import zapisz_png, zapisz_pdf
        with TemporaryDirectory() as katalog:
            zrodlo = Path(katalog) / 'wydruk.svg'
            TechDrawGui.exportPageAsSvg(page, str(zrodlo))
            svg = zrodlo.read_text(encoding='utf-8')
        if format_pliku == 'pdf':
            zapisz_pdf(do_wydruku(svg), plik, papier_mm=rozmiar_mm(svg))
        else:
            zapisz_png(svg, plik, 300, papier_mm=rozmiar_mm(svg))
    else:
        raise ValueError(tr('Nieznany format eksportu.'))
