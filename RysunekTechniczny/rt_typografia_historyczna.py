"""Typografia plansz historycznych STUDIO. Zasoby przygotowuje proces budowania."""
from pathlib import Path
import hashlib
import math
import unicodedata
from xml.etree import ElementTree as ET

REWIZJA = '1179807583d55291a13604e30b6affd988d08bb4'
ZRODLO = 'https://raw.githubusercontent.com/google/fonts/' + REWIZJA + '/ofl/'
# Rola: katalog upstream, plik, identyfikator Git blob, współczynnik szerokości.
KROJE = {
    'tesla_patent': ('oldstandardtt', 'OldStandard-Regular.ttf', '655abd750736123c26a11c69fa2ad711a5ac22d7', .88),
    'tesla_figure': ('oldstandardtt', 'OldStandard-Italic.ttf', 'c6bd25f9dd03e5a6ecce32b66f5ad0d62f06c729', 1.),
    'tesla_script': ('pinyonscript', 'PinyonScript-Regular.ttf', 'fb2458f7cdd09cffdcf6b8008617fc9d203ff04c', 1.),
    'leonardo_codex': ('fondamento', 'Fondamento-Italic.ttf', '153ad45d407b26b7efe4898f35e1a83ff1a73162', 1.),
}
LICENCJE = {
    'oldstandardtt': '618d209cf110925dabf2c533df818e701fa068da',
    'pinyonscript': '75bbb4792e1403280ce87cbcd7de0c7ea6ceccf2',
    'fondamento': '3b2b11d1ec59bd75c89080b602afa36b6ca36b34',
}
ZNAKI = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789ĄĆĘŁŃÓŚŹŻąćęłńóśźż .,:;!?()-+/&\'"Ø±°µ×−²³'
EM_PX = 1000


def skrot_blob(dane):
    return hashlib.sha1(b'blob ' + str(len(dane)).encode('ascii') + b'\0' + dane).hexdigest()


def sprawdz(dane, skrot, nazwa):
    if skrot_blob(dane) != skrot:
        raise ValueError('Niezgodny zasób: ' + nazwa)


def normalizuj(tekst):
    tekst = unicodedata.normalize('NFC', tekst)
    if any(unicodedata.category(c).startswith('C') for c in tekst):
        raise ValueError('Opis musi być pojedynczym wierszem bez znaków sterujących.')
    return tekst


def przygotuj(katalog):
    """Wyłącznie na etapie budowania; sieć i fontTools nie są potrzebne w FreeCAD."""
    from io import BytesIO
    from urllib.request import urlopen
    from fontTools.ttLib import TTFont
    katalog = Path(katalog)
    zasoby = {}
    def pobierz(adres, skrot):
        with urlopen(ZRODLO + adres, timeout=30) as odp:
            dane = odp.read(4 * 1024 * 1024 + 1)
        sprawdz(dane, skrot, adres)
        return dane
    for folder, nazwa, skrot, _ in KROJE.values():
        dane = pobierz(folder + '/' + nazwa, skrot)
        with TTFont(BytesIO(dane)) as font:
            brak = set(map(ord, ZNAKI)) - set(font.getBestCmap())
            if brak:
                raise ValueError(nazwa + ': brak znaków ' + ''.join(map(chr, sorted(brak))))
        zasoby[nazwa] = dane
    for folder, skrot in LICENCJE.items():
        zasoby[folder + '-OFL.txt'] = pobierz(folder + '/OFL.txt', skrot)
    # Zapis dopiero po sprawdzeniu kompletu. Istniejących innych plików nie usuwamy.
    katalog.mkdir(parents=True, exist_ok=True)
    for nazwa, dane in zasoby.items():
        cel = katalog / nazwa
        tymczasowy = cel.with_suffix(cel.suffix + '.tmp')
        tymczasowy.write_bytes(dane)
        tymczasowy.replace(cel)


def _qt():
    from PySide import QtGui
    return QtGui


class Typografia:
    """Instancja żyje tak długo jak generator plansz; bez zmiany globalnego kroju GUI."""
    def __init__(self, katalog=None):
        self.katalog = Path(katalog) if katalog else Path(__file__).with_name('fonty_historyczne')
        self._kroje = {}

    def _zaladuj(self, rola):
        if rola in self._kroje:
            return self._kroje[rola]
        _, nazwa, skrot, szerokosc = KROJE[rola]
        plik = self.katalog / nazwa
        sprawdz(plik.read_bytes(), skrot, nazwa)
        qt = _qt()
        raw = qt.QRawFont(str(plik), EM_PX)
        if not raw.isValid():
            raise RuntimeError('Qt nie odczytał kroju: ' + nazwa)
        ident = qt.QFontDatabase.addApplicationFont(str(plik))
        if ident < 0:
            raise RuntimeError('Qt nie załadował kroju: ' + nazwa)
        font = qt.QFont(raw.familyName())
        font.setPixelSize(EM_PX)
        font.setItalic('italic' in raw.styleName().lower())
        font.setStyleName(raw.styleName())
        font.setStyleStrategy(qt.QFont.NoFontMerging)
        wybrany = qt.QRawFont.fromFont(font)
        if (not wybrany.isValid() or wybrany.familyName() != raw.familyName()
                or wybrany.styleName() != raw.styleName()):
            raise RuntimeError('Qt podstawił inny krój: ' + nazwa)
        wynik = (font, raw, szerokosc, ident)
        self._kroje[rola] = wynik
        return wynik

    def svg(self, rola, tekst, x_mm, y_mm, em_mm, kolor='#382b1e', wyrownanie='left'):
        """Wektorowe obrysy. x/y to pozycja linii bazowej; em_mm to rozmiar em."""
        tekst = normalizuj(tekst)
        if not all(math.isfinite(v) for v in (x_mm, y_mm, em_mm)) or em_mm <= 0:
            raise ValueError('Nieprawidłowa pozycja lub rozmiar opisu.')
        if wyrownanie not in ('left', 'center', 'right'):
            raise ValueError('Nieprawidłowe wyrównanie.')
        font, raw, szerokosc, _ = self._zaladuj(rola)
        brak = sorted({c for c in tekst if not raw.supportsCharacter(ord(c))})
        if brak:
            raise ValueError('Krój nie zawiera znaków: ' + ''.join(brak))
        qt = _qt()
        sciezka = qt.QPainterPath()
        sciezka.addText(0., 0., font, tekst)
        sx, sy = em_mm * szerokosc / EM_PX, em_mm / EM_PX
        miary = qt.QFontMetricsF(font)
        przesuniecie = {'left': 0., 'center': .5, 'right': 1.}[wyrownanie]
        x = x_mm - przesuniecie * miary.horizontalAdvance(tekst) * sx
        elementy = []
        i = 0
        while i < sciezka.elementCount():
            e = sciezka.elementAt(i)
            if e.isMoveTo():
                elementy.append(f'M {e.x:.4f} {e.y:.4f}')
            elif e.isLineTo():
                elementy.append(f'L {e.x:.4f} {e.y:.4f}')
            elif e.isCurveTo():
                a, b = sciezka.elementAt(i + 1), sciezka.elementAt(i + 2)
                elementy.append(f'C {e.x:.4f} {e.y:.4f} {a.x:.4f} {a.y:.4f} {b.x:.4f} {b.y:.4f}')
                i += 2
            else:
                raise RuntimeError('Nieznany element ścieżki Qt.')
            i += 1
        grupa = ET.Element('g', {'aria-label': tekst, 'fill': kolor,
                                 'transform': f'translate({x:.6f} {y_mm:.6f}) scale({sx:.9f} {sy:.9f})'})
        ET.SubElement(grupa, 'title').text = tekst
        ET.SubElement(grupa, 'path', {'d': ' '.join(elementy), 'fill-rule': 'nonzero'})
        return ET.tostring(grupa, encoding='unicode')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Przygotowanie zasobów typografii do pakietu dodatku.')
    parser.add_argument('katalog', type=Path)
    przygotuj(parser.parse_args().katalog)
