"""Podpisy odręczne na planszach patentowych (świadkowie, wynalazca, pełnomocnik).

Krój Herr Von Muellerhoff (OFL, A. Paul) najlepiej z dostępnych oddaje
podpisy z arkuszy lat 80. XIX w. Nie ma polskich liter z kreską, kropką
i ogonkiem — składamy je z glifu bazowego i znaku diakrytycznego tego
samego kroju, tak jak dopisuje się je ręką po napisaniu wyrazu.
Bez Qt (np. freecadcmd) podpis rysuje atlas wektorowy „tesla_podpis”.
"""
import unicodedata
from pathlib import Path

from rt_typografia_historyczna import ZRODLO, EM_PX, sprawdz

KROJ = ('herrvonmuellerhoff', 'HerrVonMuellerhoff-Regular.ttf', '0beab30054b3156e719c67d7e0e904d559b49c2b')
LICENCJA = 'c3b870887c0066ce8e44560a7e00d4de03be662e'
# Znak łączący (po rozkładzie NFD) → samodzielny glif tego samego kroju.
DIAKRYTYKI = {0x301: '´', 0x307: '˙', 0x328: '˛'}
KATALOG = Path(__file__).with_name('fonty_historyczne')


def przygotuj(katalog):
    """Pobiera krój i licencję — wyłącznie na etapie budowy dodatku."""
    from urllib.request import urlopen
    folder, nazwa, skrot = KROJ
    for adres, sk, cel in ((f'{folder}/{nazwa}', skrot, nazwa), (f'{folder}/OFL.txt', LICENCJA, f'{folder}-OFL.txt')):
        with urlopen(ZRODLO + adres, timeout=30) as odp:
            dane = odp.read(4 * 1024 * 1024 + 1)
        sprawdz(dane, sk, adres)
        (Path(katalog) / cel).write_bytes(dane)


class Podpis:
    """Jedna instancja na sesję; wymaga działającego Qt GUI."""

    def __init__(self, katalog=None):
        self.katalog = Path(katalog) if katalog else KATALOG
        self._raw = None

    def _font(self):
        if self._raw is not None:
            return self._raw
        from rt_typografia_planszy import qt
        q, _ = qt()
        if q.QGuiApplication.instance() is None:
            raise RuntimeError('Podpis odręczny wymaga Qt GUI.')
        plik = self.katalog / KROJ[1]
        sprawdz(plik.read_bytes(), KROJ[2], KROJ[1])
        raw = q.QRawFont(str(plik), EM_PX, q.QFont.HintingPreference.PreferNoHinting)
        if not raw.isValid():
            raise RuntimeError('Nie można odczytać kroju podpisu.')
        self._raw = raw
        return raw

    @staticmethod
    def _glif(raw, znak):
        indeksy = raw.glyphIndexesForString(znak)
        return indeksy[0] if len(indeksy) == 1 and indeksy[0] else None

    def _znak(self, raw, znak):
        """Glif znaku; brakującą literę składa z bazy i diakrytyku."""
        g = self._glif(raw, znak)
        if g is not None:
            return g, raw.pathForGlyph(g)
        rozklad = unicodedata.normalize('NFD', znak)
        g = self._glif(raw, rozklad[0])
        if g is None or len(rozklad) != 2 or ord(rozklad[1]) not in DIAKRYTYKI:
            raise ValueError('Brak glifu w kroju podpisu: ' + znak)
        p = raw.pathForGlyph(g)
        akcent = raw.pathForGlyph(self._glif(raw, DIAKRYTYKI[ord(rozklad[1])]))
        if ord(rozklad[1]) != 0x328:
            # Dopisany ręką znak bywa wyraźniejszy niż drukowany glif — inaczej ginie nad wersalikiem.
            from rt_typografia_planszy import qt
            q, _ = qt()
            c = akcent.boundingRect().center()
            akcent = q.QTransform().translate(c.x(), c.y()).scale(1.6, 1.6).translate(-c.x(), -c.y()).map(akcent)
        b, a = p.boundingRect(), akcent.boundingRect()
        if ord(rozklad[1]) == 0x328:
            # Ogonek pod prawym dolnym brzegiem litery.
            dx, dy = b.right() - a.width() * .75 - a.left(), max(b.bottom(), 0.) - 25 - a.top()
        else:
            # Kreska i kropka nad szczytem litery, nie nad środkiem obwiedni: w piśmie
            # pochyłym zamaszyste wejście (np. S) przesuwa środek obwiedni daleko w lewo.
            prog = b.top() + b.height() * .18
            xs = [p.elementAt(i).x for i in range(p.elementCount()) if p.elementAt(i).y < prog]
            srodek = (min(xs) + max(xs)) / 2 if xs else b.center().x()
            dx, dy = srodek - 30 - a.center().x(), b.top() - 70 - a.bottom()
        akcent.translate(dx, dy)
        p.addPath(akcent)
        return g, p

    def uloz(self, tekst, rezerwa=None):
        """→ (szerokość w jednostkach kroju, ścieżka całego napisu)."""
        from rt_typografia_planszy import qt
        q, _ = qt()
        raw = self._font()
        calosc = q.QPainterPath(); x = 0.
        for znak in unicodedata.normalize('NFC', tekst):
            font = raw
            try:
                g, p = self._znak(raw, znak)
            except ValueError:
                # W opisach technicznych uzupełniamy tylko brakujący znak, np. ⌀.
                if rezerwa is None:
                    raise
                for rola in ('tesla_patent', 'symbole'):
                    font = rezerwa._zaladuj(rola)[1]
                    g = self._glif(font, znak)
                    if g is not None:
                        p = font.pathForGlyph(g)
                        break
                else:
                    raise
            p.translate(x, 0.)
            calosc.addPath(p)
            x += float(font.advancesForGlyphIndexes([g])[0].x())
        return x, calosc

    def renderuj(self, tekst, x, y, rozmiar, kolor, wyrownanie='left', limit=None, nachylenie=0., pioro=0., rezerwa=None):
        """x/y — kotwica na linii bazowej; nachylenie w stopniach (podpis lekko się wznosi);
        pioro — grubość obrysu w mm: krój jest włoskowy, a podpis piórem stalowym wyraźny."""
        from rt_typografia_planszy import Wynik, sciezka_svg
        szer, sciezka = self.uloz(tekst, rezerwa)
        k = rozmiar / EM_PX
        if limit is not None and szer * k > limit:
            k = limit / szer
        w = szer * k
        x0 = {'left': x, 'center': x - w / 2, 'right': x - w}[wyrownanie]
        r = sciezka.boundingRect()
        obrys = (f' stroke="{kolor}" stroke-width="{pioro / k:.2f}" stroke-linejoin="round"' if pioro > 0 else '')
        svg = (f'<path aria-label="{_atrybut(tekst)}" transform="translate({x0:.3f} {y:.3f}) rotate({nachylenie:.2f}) '
               f'scale({k:.6f})" fill="{kolor}"{obrys} d="{sciezka_svg(sciezka)}"/>')
        return Wynik(svg, rozmiar, w, (x0 + r.left() * k, y + r.top() * k, r.width() * k, r.height() * k), ())


def bez_diakrytykow(tekst):
    """Zapas dla atlasu bez polskich liter: ą → a (podpis pozostaje czytelny)."""
    return ''.join(z for z in unicodedata.normalize('NFD', tekst) if not unicodedata.combining(z))


def _atrybut(tekst):
    return tekst.replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;')
