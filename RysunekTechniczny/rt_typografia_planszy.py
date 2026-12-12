"""Typografia 0.2: role planszy, świadomy dobór glifów i przenośne SVG."""
from pathlib import Path
from dataclasses import dataclass
from itertools import groupby
import math
import unicodedata
from xml.etree import ElementTree as ET

from rt_typografia_historyczna import (
    KROJE, LICENCJE, ZRODLO, ZNAKI, EM_PX, sprawdz, normalizuj,
)

KROJ_SYMBOLI = ('notosansmath', 'NotoSansMath-Regular.ttf',
                 '7e505c9bad286732f4d6daf0165e6b6cbbe57079', 1.)
LICENCJA_SYMBOLI = '8d0233915288c80e1d1ca9e164a76bdcae2ddc45'
ZNAKI_DODATKOWE = '⌀μΩ′″—≤≥≈≠αβΔπ√∅'
# Półpauza będzie zachowana z kroju głównego, jeżeli jest dostępna.
KROJE_02 = {**KROJE, 'symbole': KROJ_SYMBOLI}
LICENCJE_02 = {**LICENCJE, 'notosansmath': LICENCJA_SYMBOLI}
# Wielkości em w mm, nie deklarowana wysokość samych liter.
# (krój, rozmiar zalecany, dolna granica rozmiaru)
ROLE = {
    'tesla': {
        'naglowek': ('tesla_patent', 5.2, 3.8),
        'metadane': ('tesla_patent', 3.4, 2.8),
        'figura': ('tesla_figure', 5.0, 3.5),
        'odnosnik': ('tesla_figure', 3.7, 3.0),
        'notatka': ('tesla_script', 5.0, 4.0),
        'podpis': ('tesla_script', 5.2, 4.0),
        'dane': ('tesla_patent', 3.5, 3.0),
    },
    'leonardo': {
        'naglowek': ('leonardo_codex', 6.0, 4.2),
        'metadane': ('leonardo_codex', 4.6, 3.7),
        'figura': ('leonardo_codex', 4.5, 3.5),
        'odnosnik': ('leonardo_codex', 4.2, 3.4),
        'notatka': ('leonardo_codex', 4.8, 3.8),
        'podpis': ('leonardo_codex', 5.0, 4.0),
        'dane': ('tesla_patent', 3.5, 3.0),
    },
    # Plakat: tytuł kaligraficzną kursywą, reszta ręką „kodeksu” — czytelnie, bez lustra.
    'plakat': {
        'tytul': ('tesla_script', 16.0, 8.0),
        'naglowek': ('leonardo_codex', 6.0, 4.0),
        'figura': ('leonardo_codex', 4.6, 3.4),
        'notatka': ('leonardo_codex', 4.4, 3.2),
        'metadane': ('leonardo_codex', 3.6, 2.8),
        'wymiar': ('leonardo_codex', 4.2, 3.0),
        'podpis': ('tesla_script', 6.0, 4.0),
    },
}

@dataclass(frozen=True)
class Wynik:
    svg: str
    rozmiar_mm: float
    szerokosc_mm: float
    obwiednia_mm: tuple
    symbole_zastepcze: tuple


def qt():
    # FreeCAD dostarcza własną warstwę zgodności PySide. PySide6 jest
    # dopuszczony poza FreeCAD do izolowanych prób rzeczywistego Qt.
    try:
        from PySide import QtGui, QtCore
    except ImportError:
        from PySide6 import QtGui, QtCore
    return QtGui, QtCore


def przygotuj(katalog):
    """Przygotowanie wersjonowanych zasobów tylko na etapie budowy."""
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
    for rola, (folder, nazwa, skrot, _) in KROJE_02.items():
        dane = pobierz(folder + '/' + nazwa, skrot)
        wymagane = ZNAKI_DODATKOWE if rola == 'symbole' else ZNAKI
        with TTFont(BytesIO(dane)) as font:
            brak = set(map(ord, wymagane)) - set(font.getBestCmap())
            if brak:
                raise ValueError(nazwa + ': brak znaków ' + ''.join(map(chr, sorted(brak))))
        zasoby[nazwa] = dane
    for folder, skrot in LICENCJE_02.items():
        zasoby[folder + '-OFL.txt'] = pobierz(folder + '/OFL.txt', skrot)
    katalog.mkdir(parents=True, exist_ok=True)
    for nazwa, dane in zasoby.items():
        p = katalog / nazwa
        tymczasowy = p.with_suffix(p.suffix + '.tmp')
        tymczasowy.write_bytes(dane)
        tymczasowy.replace(p)
    # Krój podpisów nie ma polskich liter z diakrytykami (składane w locie),
    # więc nie przechodzi kontroli ZNAKI — pobieramy go osobno.
    from rt_podpis_odreczny import przygotuj as przygotuj_podpis
    przygotuj_podpis(katalog)


def dopasuj(rozmiar, minimum, szerokosc_na_mm, limit):
    if not all(math.isfinite(x) and x > 0 for x in (rozmiar, minimum)):
        raise ValueError('Nieprawidłowy rozmiar pisma.')
    if minimum > rozmiar or not math.isfinite(szerokosc_na_mm) or szerokosc_na_mm < 0:
        raise ValueError('Nieprawidłowa geometria tekstu.')
    if limit is None:
        return rozmiar
    if not math.isfinite(limit) or limit <= 0:
        raise ValueError('Nieprawidłowa szerokość pola.')
    wynik = min(rozmiar, limit / szerokosc_na_mm) if szerokosc_na_mm else rozmiar
    if wynik + 1e-9 < minimum:
        raise ValueError('Opis nie mieści się w polu bez utraty czytelności.')
    return max(wynik, minimum)


def segmenty(tekst, obsluguje, obsluguje_symbole):
    """Podział tylko w miejscu jawnej zmiany kroju; zachowanie Unicode."""
    tekst = normalizuj(tekst)
    def rola(c):
        if obsluguje(ord(c)):
            return False
        if c in ZNAKI_DODATKOWE and obsluguje_symbole(ord(c)):
            return True
        raise ValueError('Nieobsługiwany znak: ' + c + ' (U+%04X)' % ord(c))
    return [(zastepczy, ''.join(czesci)) for zastepczy, czesci in groupby(tekst, rola)]


def sciezka_svg(sciezka):
    elementy = []
    i = 0
    while i < sciezka.elementCount():
        e = sciezka.elementAt(i)
        if e.isMoveTo():
            if elementy:
                elementy.append('Z')
            elementy.append(f'M {e.x:.5f} {e.y:.5f}')
        elif e.isLineTo():
            elementy.append(f'L {e.x:.5f} {e.y:.5f}')
        elif e.isCurveTo():
            a, b = sciezka.elementAt(i+1), sciezka.elementAt(i+2)
            elementy.append(f'C {e.x:.5f} {e.y:.5f} {a.x:.5f} {a.y:.5f} {b.x:.5f} {b.y:.5f}')
            i += 2
        else:
            raise RuntimeError('Nieznany element ścieżki Qt.')
        i += 1
    if elementy:
        elementy.append('Z')
    return ' '.join(elementy)


class TypografiaPlanszy:
    """Jedna instancja na sesję dodatku. Wątek GUI; bez sieci w czasie pracy."""
    def __init__(self, katalog=None):
        self.katalog = Path(katalog) if katalog else Path(__file__).with_name('fonty_historyczne')
        self._kroje = {}
        self.awaryjne = katalog is None
        self.zastepcze = {}

    def _zaladuj(self, rola):
        if rola in self._kroje:
            return self._kroje[rola]
        q, _ = qt()
        if q.QGuiApplication.instance() is None:
            raise RuntimeError('Typografia wymaga uruchomionego Qt GUI.')
        _, nazwa, skrot, szerokosc = KROJE_02[rola]
        plik = self.katalog / nazwa
        if not plik.is_file() and self.awaryjne:
            from rt_typografia_systemowa import zaladuj
            wymagane=ZNAKI_DODATKOWE if rola=='symbole' else ZNAKI
            wynik=zaladuj(q,rola,szerokosc,wymagane)
            self.zastepcze[rola]=wynik[1].familyName()
            self._kroje[rola]=wynik
            return wynik
        dane = plik.read_bytes()
        sprawdz(dane, skrot, nazwa)
        raw = q.QRawFont(str(plik), EM_PX, q.QFont.HintingPreference.PreferNoHinting)
        if not raw.isValid():
            raise RuntimeError('Nie można odczytać kroju ' + nazwa)
        ident = q.QFontDatabase.addApplicationFont(str(plik))
        if ident < 0:
            raise RuntimeError('Nie można zarejestrować kroju ' + nazwa)
        font = q.QFont(raw.familyName())
        font.setPixelSize(EM_PX)
        font.setItalic('italic' in raw.styleName().lower())
        font.setStyleName(raw.styleName())
        font.setHintingPreference(q.QFont.HintingPreference.PreferNoHinting)
        font.setStyleStrategy(q.QFont.StyleStrategy.NoFontMerging)
        self._kroje[rola] = (font, raw, szerokosc, ident)
        return self._kroje[rola]

    @staticmethod
    def _tozsamosc(raw, wzorzec):
        # Sama nazwa rodziny nie wystarcza: system może mieć inną wersję.
        for tag in ('head', 'cmap', 'glyf', 'hmtx', 'GSUB', 'GPOS'):
            if bytes(raw.fontTable(tag)) != bytes(wzorzec.fontTable(tag)):
                return False
        return abs(raw.pixelSize() - wzorzec.pixelSize()) < .01

    @staticmethod
    def _uloz_bezposrednio(tekst, raw, szerokosc):
        """Awaryjna ścieżka dla PL/EN: wyłącznie glify zweryfikowanego pliku.

        Nie korzysta z mechanizmu doboru rodziny systemowej. Bez ligatur
        kontekstowych; nie obsługuje pisma złożonego ani znaków łączących.
        """
        if any(unicodedata.combining(c) or unicodedata.bidirectional(c) in
               ('R', 'AL', 'AN') or ord(c) > 0xffff for c in tekst):
            raise ValueError('Tekst wymaga pełnego kształtowania kroju.')
        indeksy = raw.glyphIndexesForString(tekst)
        if len(indeksy) != len(tekst) or any(not i for i in indeksy):
            raise ValueError('Brak glifu w zweryfikowanym kroju.')
        przesuniecia = raw.advancesForGlyphIndexes(indeksy)
        if len(przesuniecia) != len(indeksy):
            raise RuntimeError('Niezgodne metryki glifów.')
        x = 0.
        glify = []
        for indeks, przesuniecie in zip(indeksy, przesuniecia):
            szer = float(przesuniecie.x())
            if not math.isfinite(szer) or szer < 0:
                raise RuntimeError('Nieprawidłowa metryka glifu.')
            p = raw.pathForGlyph(indeks)
            if not p.isEmpty():
                p.translate(x, 0.)
                glify.append(p)
            x += szer
        return x, szerokosc, glify

    def _uloz(self, tekst, rola):
        q, core = qt()
        font, wzorzec, szerokosc, _ = self._zaladuj(rola)
        # W części wydań PySide2 brakuje powiązania QTextLayout.glyphRuns.
        if not hasattr(q.QTextLayout, 'glyphRuns'):
            return self._uloz_bezposrednio(tekst, wzorzec, szerokosc)
        uklad = q.QTextLayout(tekst, font)
        opcje = q.QTextOption()
        opcje.setWrapMode(q.QTextOption.WrapMode.NoWrap)
        opcje.setTextDirection(core.Qt.LayoutDirection.LeftToRight)
        uklad.setTextOption(opcje)
        uklad.beginLayout()
        wiersz = uklad.createLine()
        if not wiersz.isValid():
            uklad.endLayout()
            raise ValueError('Nie można ułożyć tekstu.')
        wiersz.setLineWidth(1e8)
        wiersz.setPosition(core.QPointF(0., 0.))
        uklad.endLayout()
        szer = wiersz.horizontalAdvance()
        glify = []
        for run in uklad.glyphRuns():
            raw = run.rawFont()
            if not self._tozsamosc(raw, wzorzec):
                # Windows może wybrać inny styl tej samej rodziny. Nie
                # akceptujemy jego glifów, lecz używamy sprawdzonego pliku.
                return self._uloz_bezposrednio(tekst, wzorzec, szerokosc)
            indeksy, pozycje = run.glyphIndexes(), run.positions()
            if len(indeksy) != len(pozycje):
                raise RuntimeError('Niezgodne pozycje glifów.')
            for indeks, poz in zip(indeksy, pozycje):
                if not indeks:
                    raise ValueError('Brak glifu w tekście.')
                p = raw.pathForGlyph(indeks)
                if p.isEmpty():
                    continue
                p.translate(poz.x(), poz.y() - wiersz.ascent())
                glify.append(p)
        return szer, szerokosc, glify

    def renderuj(self, styl, rola, tekst, x_mm, y_mm, *, kolor='#382b1e',
                 wyrownanie='left', limit_mm=None, rozmiar_mm=None, minimum_mm=None):
        """x/y: kotwica na linii bazowej. Zwraca SVG i rzeczywistą obwiednię."""
        if wyrownanie not in ('left','center','right'):
            raise ValueError('Nieprawidłowe wyrównanie.')
        if not all(math.isfinite(x) for x in (x_mm, y_mm)):
            raise ValueError('Nieprawidłowa pozycja.')
        tekst = normalizuj(tekst)
        kroj, domyslny, minimum = ROLE[styl][rola]
        rozmiar = domyslny if rozmiar_mm is None else rozmiar_mm
        minimum = minimum if minimum_mm is None else minimum_mm
        _, raw, _, _ = self._zaladuj(kroj)
        # Rezerwa symboli jest jawna i ładowana tylko w przypadku potrzeby.
        def ma_symbol(c):
            return self._zaladuj('symbole')[1].supportsCharacter(c)
        czesci = segmenty(tekst, raw.supportsCharacter, ma_symbol)
        q, _ = qt()
        x = 0.
        sciezki = []
        zast = []
        obw = None
        for symbol, tresc in czesci:
            szer, skala_x, glify = self._uloz(tresc, 'symbole' if symbol else kroj)
            # Leonardo: zwężenie rzeczywistych konturów i dodatkowe 6° pochylenia.
            if kroj == 'leonardo_codex' and not symbol:
                skala_x *= .76
            if symbol:
                zast.extend(tresc)
            for p in glify:
                m = q.QTransform()
                m.scale(skala_x, 1.)
                if kroj == 'leonardo_codex' and not symbol:
                    m.shear(-math.tan(math.radians(6)), 0.)
                p = m.map(p)
                p.translate(x, 0.)
                b = p.boundingRect()
                obw = b if obw is None else obw.united(b)
                sciezki.append(p)
            x += szer * skala_x
        # Obwiednia obejmuje także wystające zakończenia kursywy.
        lewy = min(0., obw.left()) if obw is not None else 0.
        prawy = max(x, obw.right()) if obw is not None else x
        szer = prawy - lewy
        rozmiar = dopasuj(rozmiar, minimum, szer / EM_PX, limit_mm)
        s = rozmiar / EM_PX
        kotwica = {'left': lewy, 'center': (lewy+prawy)/2., 'right': prawy}[wyrownanie]
        poczatek = x_mm - kotwica*s
        grupa = ET.Element('g', {
            'aria-label': tekst, 'fill': kolor,
            'data-studio-rola': rola,
            'transform': f'translate({poczatek:.6f} {y_mm:.6f}) scale({s:.9f})',
        })
        if kroj in self.zastepcze:
            grupa.set('data-studio-kroj-zastepczy', self.zastepcze[kroj])
        ET.SubElement(grupa, 'title').text = tekst
        # Osobne glify unikają anulowania wypełnienia nakładających się liter.
        for p in sciezki:
            ET.SubElement(grupa, 'path', {'d': sciezka_svg(p), 'fill-rule': 'nonzero'})
        bbox = (poczatek+lewy*s, y_mm+(obw.top()*s if obw is not None else 0.),
                szer*s, obw.height()*s if obw is not None else 0.)
        return Wynik(ET.tostring(grupa, encoding='unicode'), rozmiar, szer*s,
                     bbox, tuple(dict.fromkeys(zast)))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Przygotowanie zasobów typografii 0.2.')
    parser.add_argument('katalog', type=Path)
    przygotuj(parser.parse_args().katalog)
