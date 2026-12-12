"""Plansze epok z rzeczywistych figur: Tesla, Edison, Leonardo.

Te same dane (krawędzie HLR, siatka ścian, przekroje) rysujemy trzema
językami graficznymi. Różni je kompozycja, hierarchia kresek, światłocień,
odnośniki i liternictwo, a nie tylko papier. Aparat patentowy (nazwisko,
numer i data patentu, świadkowie, pełnomocnik, stopka) jest częścią stylu:
wartości domyślne są fikcyjne i stałe dla danej nazwy modelu, a każdą
można zmienić lub ukryć w panelu.
"""
import base64
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import hashlib
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from math import atan2, ceil, cos, hypot, isfinite, pi, sin, sqrt
from pathlib import Path
from xml.sax.saxutils import escape

from rt_kompozycja_plansz import kompozycja, kompozycja_studium
from rt_scena_epoki import (Bufor, Mapa, ciemnosc, kotwica_cechy, kreski_ogolne, kreski_plaszczyzny,
                            kreski_tworzacych, obrys_cienia, wagi_cienia)

FORMATY = {'A4': (297, 210), 'A3': (420, 297), 'A2': (594, 420)}
ZASOBY = Path(__file__).with_name('zasoby_epoki')
STYLE = ('tesla', 'edison', 'leonardo')
MIESIACE = ('stycznia', 'lutego', 'marca', 'kwietnia', 'maja', 'czerwca', 'lipca', 'sierpnia',
            'września', 'października', 'listopada', 'grudnia')


@dataclass
class Opcje:
    format: str = 'A4'
    pion: bool = True
    faktura: int = 55  # 0 — czysty papier, 100 — pełna odbitka archiwalna
    ukryte: bool = True
    odnosniki: bool = True
    swiatlocien: bool = True
    lustro: bool = True  # Leonardo: notatki, litery, podpis i napis pismem lustrzanym
    konstrukcja: bool = True  # linie konstrukcyjne i rzutujące Leonarda
    naglowek: bool = True  # Tesla/Edison: (No Model.), nazwisko, tytuł, numer i data patentu
    podpisy: bool = True  # świadkowie, wynalazca, pełnomocnik; Leonardo — podpis
    jezyk: str = 'pl'  # opisy aparatu patentowego: 'pl' albo 'en' (jak oryginały)
    teksty: dict = field(default_factory=dict)  # z panelu: puste — domyślne, „-” — ukryj
    podglad: bool = False  # szybszy, uproszczony render do panelu (ta sama kompozycja)
    litery: str = ''  # kolejność własnych oznaczeń; puste = alfabet epoki
    watki: int = 1  # 1 = szeregowo; 2–4 = niezależne bufory widoczności
    paleta: str = 'sepia'  # plakat: sepia, blueprint (atrament niebieski), grafit
    wymiary: bool = True  # plakat: wymiary gabarytowe przy rzutach
    kolor_modelu: str = 'pioro'  # pioro, jednolity, czesci
    kompozycja_plakatu: str = 'auto'  # auto, klasyczna, centralna
    stylizacja: dict = field(default_factory=dict)
    # Pismo opisów: 'pioro' — rysowane piórem atlasy STUDIO (domyślne, jak w wersjach 0.7–0.8),
    # 'druk' — klasyczne kroje drukarskie OFL (Old Standard, Fondamento).
    pismo: str = 'pioro'
    typografia: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Pioro:
    tusz: str
    zarys: float
    krawedz: float
    gladka: float  # 0 — krawędzie styczne pominięte
    cien: float  # dodatek grubości linii cienia (po stronie zewnętrznej)
    forma_min: float
    forma_max: float
    walec: tuple  # (odstęp min, odstęp max, próg)
    plaszczyzna: tuple
    przekroj: float
    odstep_przekroju: float
    ukryta: float
    kreska_ukryta: tuple
    odnosnik: float
    litery: int  # najwięcej liter na figurę


PIORA = {
    # Tesla 1888: mocny kontur, wyraźne linie cienia, gęste tworzące walców.
    # Grubości zmierzone na odbitce 1888 (z rozlewem farby litograficznej).
    'tesla': Pioro('#16120d', .42, .36, 0., .56, .15, .28, (.40, 2.6, .09), (.55, 1.9, .30), .2, .74,
                   .24, (1.5, .9), .2, 6),
    # Edison 1880: cieńsza, równiejsza kreska, więcej bieli, delikatniejszy światłocień.
    'edison': Pioro('#101010', .24, .21, 0., .24, .09, .15, (.34, 2.2, .14), (.48, 1.6, .36), .12, .62,
                    .15, (1.2, .8), .13, 4),
    # Leonardo: sepia, zmienny nacisk pióra, kreskowanie ukośne leworęczne.
    'leonardo': Pioro('#3a2210', .46, .38, .16, .30, .14, .30, (.55, 2.6, .30), (.70, 2.2, .33), .17, .95,
                      0., (0., 0.), .16, 4),
}


# Rozlew farby w litografii pogrubia druk: obrys glifów w kolorze wypełnienia (mm).
ROZLEW = {'tesla': .13, 'edison': .07, 'leonardo': 0.}
_ZNACZNIK = re.compile(r'<(g|path)\b([^>]*)>')


def rozlew_farby(svg, szer):
    """Dodaje obrys każdej grupie glifów z wypełnieniem; grubość liczona w skali grupy."""
    if szer <= 0:
        return svg

    def zamien(m):
        atrybuty = m.group(2)
        kolor = re.search(r'fill="(#[0-9a-fA-F]{3,6})"', atrybuty)
        skale = re.findall(r'scale\(([-\d.e]+)\)', atrybuty)
        if kolor is None or not skale or 'stroke=' in atrybuty:
            return m.group(0)
        s = 1.
        for a in skale:
            s *= abs(float(a))
        return (f'<{m.group(1)}{atrybuty} stroke="{kolor.group(1)}" stroke-width="{szer / s:.4f}" '
                f'stroke-linejoin="round">')
    return _ZNACZNIK.sub(zamien, svg)


# ---------------------------------------------------------------- aparat patentowy

POLA_TEKSTOW = ('model', 'wynalazca', 'tytul', 'numer', 'data', 'arkusze', 'swiadek1', 'swiadek2',
                'pelnomocnik', 'slogan', 'naglowek', 'etykieta_nr', 'etykieta_data',
                'etykieta_swiadkowie', 'etykieta_wynalazca', 'etykieta_przez', 'etykieta_pelnomocnik',
                'notatki', 'legenda', 'data_leonarda', *(f'fig{i}' for i in range(1, 13)))
ETYKIETY = {
    'pl': dict(swiadkowie='ŚWIADKOWIE:', wynalazca='WYNALAZCA:', przez='PRZEZ', pelnomocnicy='PEŁNOMOCNICY.',
               swiadkowie_e='Świadkowie', wynalazca_e='Wynalazca', przez_e='przez', pelnomocnik_e='pełn.',
               nr='Nr', patent='Opatentowano', model={'tesla': '(Bez modelu.)', 'edison': '(Model.)'}),
    'en': dict(swiadkowie='WITNESSES:', wynalazca='INVENTOR.', przez='BY', pelnomocnicy='ATTORNEYS.',
               swiadkowie_e='Witnesses', wynalazca_e='Inventor', przez_e='per', pelnomocnik_e='atty.',
               nr='No.', patent='Patented', model={'tesla': '(No Model.)', 'edison': '(Model.)'}),
}
# Fikcyjne nazwiska w duchu epoki — celowo nie są to osoby z wzorców.
NAZWISKA = {
    'pl': dict(wynalazca='Stanisław Korczak', swiadek1='Jan Wierzbicki', swiadek2='Adam Żurawski',
               pelnomocnik={'tesla': 'Lisowski i Spółka', 'edison': 'Józef Lisowski'},
               slogan=''),
    'en': dict(wynalazca='Arthur J. Kendall', swiadek1='Charles W. Brooks', swiadek2='Edwin L. Marsh',
               pelnomocnik={'tesla': 'Morton, Hale & Pratt', 'edison': 'Lewis H. Carrow'},
               slogan=''),
}
ROK_PATENTU = {'tesla': (1888, 380000, 20000), 'edison': (1880, 222000, 15000)}
MIESIACE_EN = ('Jan.', 'Feb.', 'Mar.', 'Apr.', 'May', 'June', 'July', 'Aug.', 'Sept.', 'Oct.', 'Nov.', 'Dec.')


def data_patentu(styl, nazwa, jezyk):
    """Wtorek wybranego roku — w USA patenty wydawano we wtorki."""
    rok = ROK_PATENTU[styl][0]
    poczatek = date(rok, 1, 1)
    d = poczatek + timedelta((1 - poczatek.weekday()) % 7 + 7 * (_ziarno('data', styl, nazwa) % 52))
    if jezyk == 'en':
        return f'{MIESIACE_EN[d.month - 1]} {d.day}, {rok}'
    return f'{d.day} {MIESIACE[d.month - 1]} {rok} r.'


def numer_patentu(styl, nazwa, jezyk):
    _, poczatek, zakres = ROK_PATENTU[styl]
    n = poczatek + _ziarno('numer', styl, nazwa) % zakres
    return f'{n:,}' if jezyk == 'en' else f'{n:,}'.replace(',', ' ')


def domyslne_teksty(styl, dane=None, jezyk='pl'):
    """Wartości pól, gdy użytkownik nic nie wpisał (też jako podpowiedzi w panelu)."""
    d = dict(dane or {}); jezyk = jezyk if jezyk in ETYKIETY else 'pl'
    nazwa = str(d.get('Nazwa') or '').strip()
    from rt_dane_tabliczki import brak_danych
    autor = '' if brak_danych(d.get('Autor')) else str(d['Autor']).strip()
    nz = NAZWISKA[jezyk]
    wynik = dict.fromkeys(POLA_TEKSTOW, '')
    wynik.update(tytul=nazwa, slogan='')
    if styl == 'plakat':
        # Plakat: bez aparatu patentowego; podtytuł i autor z danych, nic fikcyjnego.
        wynik.update(wynalazca=autor, slogan='studium konstrukcyjne z modelu przestrzennego')
        return wynik
    if styl != 'leonardo':
        L = ETYKIETY[jezyk]; e = styl == 'edison'
        wynik.update(etykieta_nr=L['nr'], etykieta_data=L['patent'],
                     etykieta_swiadkowie=L['swiadkowie_e' if e else 'swiadkowie'],
                     etykieta_wynalazca=L['wynalazca_e' if e else 'wynalazca'],
                     etykieta_przez=L['przez_e' if e else 'przez'],
                     etykieta_pelnomocnik=L['pelnomocnik_e' if e else 'pelnomocnicy'])
        wynik.update({f'fig{i}': f'Fig. {i}.' if e else f'Fig:{i}.' for i in range(1, 13)})
    if styl == 'leonardo':
        wynik['wynalazca'] = autor  # kodeksy nie są podpisane: bez fikcyjnego nazwiska
        return wynik
    ark = str(d.get('Arkusz') or '').replace(' ', '')
    if '/' in ark and all(c.isdigit() for c in ark.split('/', 1)) and int(ark.split('/')[1]) > 1:
        a, b = ark.split('/', 1)
        wynik['arkusze'] = (f'{b} Sheets—Sheet {a}.' if jezyk == 'en' else
                            f'{b} {_arkusze_pl(int(b))}—Arkusz {a}.')
    wynik.update(model=ETYKIETY[jezyk]['model'][styl], wynalazca=autor or nz['wynalazca'],
                 numer=numer_patentu(styl, nazwa, jezyk), data=data_patentu(styl, nazwa, jezyk),
                 swiadek1=nz['swiadek1'], swiadek2=nz['swiadek2'], pelnomocnik=nz['pelnomocnik'][styl])
    return wynik


def teksty_epoki(styl, dane=None, wlasne=None, jezyk='pl'):
    """Wpis z panelu ma pierwszeństwo; puste pole — wartość domyślna; „-” ukrywa element."""
    domyslne = domyslne_teksty(styl, dane, jezyk)
    wynik = {}
    for pole in POLA_TEKSTOW:
        v = str((wlasne or {}).get(pole) or '').strip()
        wynik[pole] = domyslne[pole] if not v else '' if _puste(v) else v
    if not str((wlasne or {}).get('naglowek') or '').strip() and wynik['wynalazca']:
        wynik['naglowek'] = nazwisko_naglowka(wynik['wynalazca'])
    return wynik


def nazwisko_naglowka(pelne):
    """Stanisław Korczak → S. KORCZAK. (zapis z nagłówków patentów)."""
    czesci = pelne.replace('.', '. ').split()
    if len(czesci) < 2:
        return pelne.upper().rstrip('.') + '.'
    inicjaly = ' '.join(c[0].upper() + '.' for c in czesci[:-1])
    return f'{inicjaly} {czesci[-1].upper().rstrip(".")}.'


def _arkusze_pl(n):
    return 'Arkusze' if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else 'Arkuszy'


def _kropka(tekst):
    return tekst.rstrip().rstrip('.') + '.'


# ---------------------------------------------------------------- pomocnicze

def _f(v):
    return f'{v:.3f}'.rstrip('0').rstrip('.')


def _uprosc(punkty, tol=.012):
    """Usuwa punkty współliniowe (tol w mm) — mniejszy SVG bez zmiany kształtu na wydruku."""
    if len(punkty) < 3:
        return list(punkty)
    wynik = [punkty[0]]
    for i in range(1, len(punkty) - 1):
        a = wynik[-1]; b = punkty[i]; c = punkty[i + 1]
        dx, dy = c[0] - a[0], c[1] - a[1]; d = hypot(dx, dy)
        if d > 1e-9 and abs((b[0] - a[0]) * dy - (b[1] - a[1]) * dx) / d < tol:
            continue
        wynik.append(b)
    wynik.append(punkty[-1])
    return wynik


def _droga(punkty, zamknieta=False):
    if not punkty:
        return ''
    punkty = _uprosc(punkty)
    t = 'M' + ' L'.join(f'{_f(x)},{_f(y)}' for x, y in punkty)
    return t + (' Z' if zamknieta else '')


def _ziarno(*czesci):
    return int.from_bytes(hashlib.sha256('\0'.join(map(str, czesci)).encode()).digest()[:8], 'little')


class Los:
    """Deterministyczny generator: ta sama plansza — ten sam rysunek."""

    def __init__(self, ziarno):
        self.s = ziarno & 0xFFFFFFFFFFFF or 1

    def __call__(self):
        self.s = (self.s * 25214903917 + 11) & 0xFFFFFFFFFFFF
        return self.s / 0xFFFFFFFFFFFF

    def u(self, a, b):
        return a + (b - a) * self()


def data_slownie(tekst):
    """2026-12-09 → 9 grudnia 2026; inny zapis zostaje bez zmian."""
    t = str(tekst or '').strip()
    try:
        r, m, d = (int(a) for a in t.split('-'))
        if 1 <= m <= 12 and 1 <= d <= 31:
            return f'{d} {MIESIACE[m - 1]} {r}'
    except ValueError:
        pass
    return t


def _puste(v):
    return str(v or '').strip() in ('', '—', '-', '–')


def obraz_base64(nazwa):
    p = ZASOBY / nazwa
    if not p.is_file():
        return None
    typ = 'image/jpeg' if p.suffix.lower() == '.jpg' else 'image/png'
    return f'data:{typ};base64,' + base64.b64encode(p.read_bytes()).decode('ascii')


# ---------------------------------------------------------------- liternictwo

class Liternictwo:
    """Dobór kroju do roli w danym stylu.

    TTF (Qt) daje druk patentowy i kaligrafię Fig.; bez Qt używamy atlasów
    wektorowych STUDIO, więc plansza powstaje także w trybie bez GUI.
    """

    def __init__(self, ttf=None):
        from rt_pioro_epoki import PioroEpoki
        self.pioro = PioroEpoki()
        self.ttf = ttf
        self._edison = None
        self.typografia = {}
        self.tryb = 'pioro'  # ustawia Plansza z Opcje.pismo przed rysowaniem
        if ttf is not None:
            from rt_podpis_odreczny import Podpis
            self.reka = Podpis()
        else:
            self.reka = None

    def edison(self):
        if self._edison is None:
            from rt_typografia_edison import TypografiaEdisona
            self._edison = TypografiaEdisona()
        return self._edison

    def wlasny(self, styl, rola, tekst, x, y, rozmiar, kolor, wyrownanie='left', limit=None, obrot=0.):
        if not self.typografia:
            return None
        from rt_pismo_wlasne import renderuj
        return renderuj(self, styl, rola, tekst, x, y, rozmiar, kolor, wyrownanie, limit, obrot)

    def interlinia(self):
        return self.typografia.get('opis', {}).get('rozmiar', 100) / 100.

    def napis(self, styl, rola, tekst, x, y, rozmiar, kolor, wyrownanie='left', limit=None, minimum=None):
        w = self.wlasny(styl, rola, tekst, x, y, rozmiar, kolor, wyrownanie, limit)
        if w is not None:
            return w
        return self.napis_bazowy(styl, rola, tekst, x, y, rozmiar, kolor, wyrownanie, limit, minimum)

    def napis_bazowy(self, styl, rola, tekst, x, y, rozmiar, kolor, wyrownanie='left', limit=None, minimum=None):
        minimum = minimum or rozmiar * .62
        if styl == 'edison' and self.tryb == 'druk' and self.ttf is not None and rola != 'fig':
            # Tryb druku: antykwa Old Standard jak u Tesli; „Fig.” zostaje z atlasu Edisona.
            ttf_rola = {'tytul': 'naglowek', 'meta': 'metadane', 'numer': 'naglowek',
                        'litera': 'figura', 'notatka': 'dane'}[rola]
            try:
                return self.ttf.renderuj('tesla', ttf_rola, tekst, x, y, kolor=kolor, wyrownanie=wyrownanie,
                                         limit_mm=limit, rozmiar_mm=rozmiar, minimum_mm=minimum)
            except (RuntimeError, OSError):
                pass
        if styl == 'edison':
            # Edison 1880: nagłówek i numer składane antykwą, nie groteską.
            rola_e = {'tytul': 'naglowek', 'meta': 'naglowek', 'numer': 'naglowek', 'fig': 'figura',
                      'litera': 'odnosnik', 'notatka': 'dane'}[rola]
            return self.edison().renderuj('edison', rola_e, tekst, x, y, kolor=kolor, wyrownanie=wyrownanie,
                                          limit_mm=limit, rozmiar_mm=rozmiar, minimum_mm=minimum)
        druk = self.tryb == 'druk'
        if styl == 'tesla':
            ttf_rola = {'tytul': 'naglowek', 'meta': 'metadane', 'numer': 'naglowek', 'fig': 'notatka',
                        'litera': 'figura', 'notatka': 'dane'}[rola]
            atlas = {'tytul': 'tesla_druk_proba', 'meta': 'tesla_druk_proba', 'numer': 'tesla_druk_proba',
                     'fig': 'tesla_figura', 'litera': 'tesla_odnosnik', 'notatka': 'tesla_druk_proba'}[rola]
            # „Fig:1.” kaligrafią (Pinyon Script) w obu trybach — znak rozpoznawczy arkuszy 1888.
            if not druk and rola != 'fig':
                ttf_rola = None
        else:
            # Leonardo: pióro STUDIO (rysowane litery kodeksu) albo kursywa Fondamento w trybie druku.
            ttf_rola = 'notatka' if druk else None
            atlas = 'leonardo_pioro'
        if self.ttf is not None and ttf_rola is not None:
            try:
                return self.ttf.renderuj(styl, ttf_rola, tekst, x, y, kolor=kolor, wyrownanie=wyrownanie,
                                         limit_mm=limit, rozmiar_mm=rozmiar, minimum_mm=minimum)
            except (RuntimeError, OSError):
                pass  # brak Qt GUI lub pliku kroju — atlas wektorowy poniżej
        return self.pioro.renderuj(atlas, tekst, x, y, kolor=kolor, rola=rola, wyrownanie=wyrownanie,
                                   limit_mm=limit, rozmiar_mm=rozmiar, minimum_mm=minimum)

    def podpis(self, tekst, x, y, rozmiar, kolor, wyrownanie='left', limit=None, nachylenie=0.):
        w = self.wlasny('patent', 'podpis', tekst, x, y, rozmiar, kolor, wyrownanie, limit, nachylenie)
        if w is not None:
            return w
        return self.podpis_bazowy(tekst, x, y, rozmiar, kolor, wyrownanie, limit, nachylenie)

    def podpis_bazowy(self, tekst, x, y, rozmiar, kolor, wyrownanie='left', limit=None, nachylenie=0.):
        """Podpis odręczny; bez Qt — atlas wektorowy (polskie litery bez znaków diakrytycznych)."""
        if self.reka is not None:
            try:
                return self.reka.renderuj(tekst, x, y, rozmiar, kolor, wyrownanie, limit, nachylenie,
                                          pioro=rozmiar * .028)
            except (RuntimeError, OSError, ValueError):
                pass
        from rt_podpis_odreczny import bez_diakrytykow
        znaki = self.pioro.dane['kroje']['tesla_podpis']
        t = tekst if set(tekst) <= set(znaki) else bez_diakrytykow(tekst)
        t = ''.join(z for z in t if z in znaki) or '—'
        return self.pioro.renderuj('tesla_podpis', t, x, y, kolor=kolor, rola='podpis', wyrownanie=wyrownanie,
                                   limit_mm=limit, rozmiar_mm=rozmiar * .6, minimum_mm=rozmiar * .3)

    def etykieta(self, tekst, x, y, rozmiar, kolor, wyrownanie='left'):
        """Pochyła groteska z arkuszy patentowych: WITNESSES:, INVENTOR."""
        return self.pioro.renderuj('tesla_etykieta', tekst, x, y, kolor=kolor, rola='etykieta',
                                   wyrownanie=wyrownanie, rozmiar_mm=rozmiar, minimum_mm=rozmiar * .6)

    def rozstrzelony(self, styl, rola, tekst, x, y, rozmiar, kolor, odstep, wyrownanie='center', limit=None):
        """Wersaliki rozstrzelone jak w nagłówkach patentowych (znak po znaku)."""
        # Po zmianie kroju zachowaj łączenia liter pisma ręcznego w całym wyrazie.
        w = self.wlasny(styl, 'tytul', tekst, x, y, rozmiar, kolor, wyrownanie, limit)
        if w is not None:
            return w.svg, w.szerokosc_mm
        szer = []; elementy = []
        for z in tekst:
            if z == ' ':
                szer.append(rozmiar * .32); elementy.append(None); continue
            w = self.napis_bazowy(styl, rola, z, 0, 0, rozmiar, kolor)
            szer.append(w.szerokosc_mm); elementy.append(z)
        calosc = sum(szer) + odstep * (len(szer) - 1)
        if limit is not None and calosc > limit:
            k = limit / calosc
            return self.rozstrzelony(styl, rola, tekst, x, y, rozmiar * k, kolor, odstep * k, wyrownanie)
        xx = {'left': x, 'center': x - calosc / 2, 'right': x - calosc}[wyrownanie]
        svg = []
        for z, sz in zip(elementy, szer):
            if z is not None:
                svg.append(self.napis_bazowy(styl, rola, z, xx, y, rozmiar, kolor).svg)
            xx += sz + odstep
        # Etykieta całego napisu: czytniki i wyszukiwanie widzą słowo, nie litery.
        return f'<g aria-label="{escape(tekst, {chr(34): "&quot;"})}">' + ''.join(svg) + '</g>', calosc


# ---------------------------------------------------------------- plansza

@dataclass
class Wynik:
    svg: str
    legenda: tuple  # (litera, opis)
    figury: int
    uwagi: list = field(default_factory=list)
    teksty: dict = field(default_factory=dict)


class Plansza:
    styl_pisma = None

    def __init__(self, figury, styl, dane, opcje, liternictwo, postep=None):
        if styl not in STYLE:
            raise ValueError('Nieznany styl planszy: ' + str(styl))
        if not 1 <= len(figury) <= 12:
            raise ValueError('Plansza obsługuje od 1 do 12 figur.')
        if opcje.format not in FORMATY or not 0 <= opcje.faktura <= 100:
            raise ValueError('Nieznany format lub faktura planszy.')
        if opcje.jezyk not in ETYKIETY:
            raise ValueError('Nieznany język opisów planszy: ' + str(opcje.jezyk))
        self.figury = list(figury); self.styl = styl; self.dane = dict(dane or {})
        # Bufor krojów jest wspólny, ustawienia pisma należą tylko do tej planszy.
        from copy import copy
        from rt_pismo_wlasne import ustawienia
        self.opcje = opcje
        self.postep = postep
        self.lit = copy(liternictwo)
        self.lit.typografia = ustawienia(opcje.typografia, self.styl_pisma or styl)
        self.lit.tryb = 'druk' if getattr(opcje, 'pismo', 'pioro') == 'druk' else 'pioro'
        self.bufory = {}
        self.teksty = teksty_epoki(styl, self.dane, opcje.teksty, opcje.jezyk)
        self.etykiety = dict(ETYKIETY[opcje.jezyk])
        for klucz, pole in (('nr','nr'), ('patent','data'), ('swiadkowie','swiadkowie'),
                            ('wynalazca','wynalazca'), ('przez','przez'), ('pelnomocnicy','pelnomocnik'),
                            ('swiadkowie_e','swiadkowie'), ('wynalazca_e','wynalazca'),
                            ('przez_e','przez'), ('pelnomocnik_e','pelnomocnik')):
            self.etykiety[klucz] = self.teksty['etykieta_'+pole]
        a, b = FORMATY[opcje.format]
        self.W, self.H = (b, a) if opcje.pion else (a, b)
        self.k = min(self.W, self.H) / 210  # skala grubości względem A4
        self.uzyte_litery = set()  # opisy cech, które dostały literę na rysunku
        self.pioro = PIORA[styl]
        self.tusz = self.pioro.tusz
        self.warstwy = {n: [] for n in ('papier', 'konstrukcja', 'przekroj', 'forma', 'ukryte', 'kreski',
                                        'cien', 'odnosniki', 'napisy', 'przetarcia')}
        self.uwagi = [u for f in self.figury for u in f.uwagi]
        self.technologia=tuple(dict.fromkeys(map(str,self.dane.get('_technologia',()))))
        self.odnosniki_technologiczne=set()
        self.zajete = []  # prostokąty napisów (kolizje odnośników)
        self.linie_odn = []  # odcinki odnośników — nowe nie mogą ich przecinać
        nazwa = self.dane.get('Nazwa') or 'plansza'
        self.los = Los(_ziarno(styl, nazwa, len(figury)))

    # ------------------------------------------------ szkielet
    def zglos(self, opis, n=0, razem=0):
        if self.postep is not None:
            self.postep(opis, n, razem)

    def rysuj(self):
        self.zglos('Przygotowanie papieru i kompozycji')
        self.papier()
        if self.styl == 'leonardo':
            self.uklad_leonarda()
        else:
            self.uklad_patentowy()
        legenda = self.legenda_liter
        # Pełne dane są w raporcie i opisie SVG nawet przy braku miejsca.
        self.uwagi.extend(self.technologia)
        brak={c.opis for f in self.figury for c in f.cechy.values() if cecha_technologiczna(c.opis)}-self.odnosniki_technologiczne
        if brak: self.uwagi.append('Nie udało się rozmieścić odnośników do wszystkich cech technologicznych: '+ '; '.join(sorted(brak)))
        self.zglos('Składanie końcowego SVG')
        return Wynik(self.svg(), legenda, len(self.figury), self.uwagi, dict(self.teksty))

    def svg(self):
        W, H = self.W, self.H
        leg = '; '.join(f'{a} — {b}' for a, b in self.legenda_liter)
        wynik = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                 f'width="{_f(W)}mm" height="{_f(H)}mm" viewBox="0 0 {_f(W)} {_f(H)}" version="1.1" '
                 f'data-studio-styl="{self.styl}">',
                 f'<title>{escape(self.dane.get("Nazwa") or "Plansza")}</title>']
        opisy=' '.join(map(str,self.dane.get('_technologia',())))
        if leg or opisy:
            wynik.append(f'<desc>{escape(("Odnośniki: "+leg+". " if leg else "")+opisy)}</desc>')
        for nazwa, elementy in self.warstwy.items():
            if elementy:
                if nazwa == 'napisy':
                    elementy = [rozlew_farby(e, ROZLEW[self.styl] * self.k) for e in elementy]
                wynik.append(f'<g id="{nazwa}">'); wynik.extend(elementy); wynik.append('</g>')
        wynik.append('</svg>')
        return '\n'.join(wynik)

    # ------------------------------------------------ papier
    def papier(self):
        W, H = self.W, self.H; f = self.opcje.faktura / 100
        o = 'P' if H > W else 'L'
        bialy = '#ffffff'
        self.warstwy['papier'].append(f'<rect width="{_f(W)}" height="{_f(H)}" fill="{bialy}"/>')
        if f <= 0:
            return
        nazwa = 'papier_leonardo' if self.styl == 'leonardo' else 'papier_patent'
        dane = obraz_base64(f'{nazwa}_{o}.jpg')
        if dane is None:
            kolor = '#e7d4ad' if self.styl == 'leonardo' else '#f2e8d4'
            self.warstwy['papier'].append(f'<rect width="{_f(W)}" height="{_f(H)}" fill="{kolor}" opacity="{_f(f)}"/>')
            self.uwagi.append('Brak tekstury papieru w zasobach; użyto jednolitego tonu.')
            return
        # Edison: arkusze 1880 bywały bielsze — słabszy odcień tej samej faktury.
        moc = f * (.75 if self.styl == 'edison' else 1.)
        self.warstwy['papier'].append(
            f'<image x="0" y="0" width="{_f(W)}" height="{_f(H)}" preserveAspectRatio="none" '
            f'opacity="{_f(min(1., moc))}" xlink:href="{dane}"/>')
        if self.styl in ('tesla', 'edison') and f > .25:
            prz = obraz_base64(f'przetarcia_patent_{o}.png')
            if prz is not None:
                self.warstwy['przetarcia'].append(
                    f'<image x="0" y="0" width="{_f(W)}" height="{_f(H)}" preserveAspectRatio="none" '
                    f'opacity="{_f(min(.9, (f - .25) * 1.4))}" xlink:href="{prz}"/>')

    # ------------------------------------------------ odnośniki: litery cech
    def przygotuj_litery(self):
        """Jedna litera na rodzaj cechy (ta sama średnica, ten sam charakter) we wszystkich figurach."""
        wagi = {}
        for f in self.figury:
            for c in f.cechy.values():
                wagi[c.opis] = wagi.get(c.opis, 0.) + c.waga
        kolejnosc = sorted(wagi, key=lambda o: (not cecha_technologiczna(o), -wagi[o], o))
        if self.styl == 'leonardo':
            alfabet = 'abcdefghiklmnopqrst'
        else:
            alfabet = 'ABCDEFGHKLMNOPRSTUW'  # bez I i J — jak u rytowników (myliły się z 1)
        # Własne oznaczenia nadal identyfikują rzeczywiste cechy. Jednoznaczność
        # zapobiega nadaniu tej samej litery dwóm różnym średnicom.
        if self.opcje.litery.strip():
            zamienniki = self.opcje.litery.split()
            if (len(zamienniki) != len(kolejnosc[:len(alfabet)]) or
                    any(not re.fullmatch(r'[A-Za-z0-9]', v) for v in zamienniki) or
                    len(set(v.casefold() for v in zamienniki)) != len(zamienniki)):
                raise ValueError('Wpisz po jednej różnej literze lub cyfrze dla każdej cechy, oddzielając je spacją.')
            alfabet = zamienniki
        self.litery = {o: alfabet[i] for i, o in enumerate(kolejnosc[:len(alfabet)])}
        self.legenda_liter = tuple((self.litery[o], o) for o in kolejnosc[:len(alfabet)])

    # ------------------------------------------------ figury
    @staticmethod
    def oblicz_bufor(f, pole, gestosc, potrzebny, anuluj=None):
        # Tylko dane liczbowe; bez FreeCAD, Qt, współdzielonego generatora losowego.
        x0, x1, y0, y1 = f.granice()
        mapa = Mapa((x0 + x1) / 2, (y0 + y1) / 2, pole.skala, pole.cx, pole.cy)
        try:
            bufor = Bufor(f, mapa, gestosc_px_mm=gestosc, anuluj=anuluj) if potrzebny and f.siatka else None
            return mapa, bufor, None
        except (ValueError, MemoryError) as e:
            return mapa, None, f'{f.nazwa}: pominięto światłocień ({e}).'

    def przygotuj_bufory(self, pola, gestosc=None, potrzeby=None):
        from threading import Event
        anuluj=Event()
        gestosc = gestosc if gestosc is not None else 3.2 if self.opcje.podglad else (6. if self.styl != 'leonardo' else 5.)
        potrzebny = self.opcje.swiatlocien or self.opcje.odnosniki
        n = len(self.figury)
        potrzeby = potrzeby if potrzeby is not None else [potrzebny]*n
        self.zglos('Obliczanie widoczności powierzchni', 0, n)
        # Maksymalnie cztery niezależne zadania. Wyniki składamy w stałej kolejności.
        watki = min(n, max(1, min(4, self.opcje.watki)))
        with ThreadPoolExecutor(max_workers=watki, thread_name_prefix='RTBufor') as pula:
            zadania = {pula.submit(self.oblicz_bufor, f, pole, gestosc, potrzeby[i], anuluj): i+1
                       for i, (f, pole) in enumerate(zip(self.figury, pola))}
            pozostale = set(zadania)
            try:
                while pozostale:
                    gotowe, pozostale = wait(pozostale, timeout=.08, return_when=FIRST_COMPLETED)
                    for zadanie in gotowe:
                        self.bufory[zadania[zadanie]] = zadanie.result()
                    self.zglos('Obliczanie widoczności powierzchni', n-len(pozostale), n)
            except BaseException:
                anuluj.set()
                for zadanie in pozostale: zadanie.cancel()
                raise

    def figura(self, f, pole, numer):
        """Wszystkie warstwy jednej figury; pióro i typografia pozostają w wątku wywołującym."""
        self.zglos('Rysowanie figur', numer-1, len(self.figury))
        mapa, bufor, uwaga = self.bufory.pop(numer)
        if uwaga: self.uwagi.append(uwaga)
        if f.przekroj:
            self.przekroj(f, mapa)
        if bufor is not None and self.opcje.swiatlocien:
            self.forma(f, bufor)
        # Rysownik patentowy pomija linie niewidoczne, gdy arkusz ma przekrój.
        if (self.opcje.ukryte and f.rola == 'rzut' and f.ukryte and self.styl != 'leonardo'
                and not any(g.rola == 'przekroj' for g in self.figury)):
            self.ukryte(f, mapa)
        self.kreski(f, mapa, bufor)
        return mapa, bufor

    def przekroj(self, f, mapa):
        from rt_kreskowanie_przekroju import kreskuj
        p = self.pioro
        bryly = sorted(set(f.przekroj_bryly)) if f.przekroj_bryly else [0]
        for nr, b in enumerate(bryly):
            tr = [mapa.linia(t) for t, bb in zip(f.przekroj, f.przekroj_bryly or [0] * len(f.przekroj)) if bb == b]
            # Leonardo kreskuje „\”, patent „/”; sąsiednie części zespołu na przemian.
            odwroc = (self.styl == 'leonardo') ^ (nr % 2 == 1)
            if odwroc:
                tr = [tuple((-x, y) for x, y in t) for t in tr]
            # Papier ma oś Y w dół — kreskowanie 45° liczymy w układzie z Y w górę.
            tr = [tuple((x, -y) for x, y in t) for t in tr]
            odstep = p.odstep_przekroju * self.k * (1.25 if nr % 2 else 1.)
            try:
                kreski = kreskuj(tr, odstep, .05)
            except ValueError as e:
                self.uwagi.append(f'{f.nazwa}: kreskowanie przekroju pominięte ({e}).'); continue
            for a, c in kreski:
                a = (a[0], -a[1]); c = (c[0], -c[1])
                if odwroc:
                    a = (-a[0], a[1]); c = (-c[0], c[1])
                if self.styl == 'leonardo':
                    self.kreska_piora((a, c), p.przekroj * self.k, warstwa='przekroj', drzenie=.06)
                else:
                    self.warstwy['przekroj'].append(
                        f'<path d="{_droga((a, c))}" stroke="{self.tusz}" stroke-width="{_f(p.przekroj * self.k)}" fill="none"/>')

    def forma(self, f, bufor):
        """Kreski formy: tworzące walców i stożków, płaszczyzny, pozostałe powierzchnie."""
        p = self.pioro; k = self.k; kreski = []
        if f.rola == 'przekroj':
            return  # w przekroju nie łączymy cieniowania z kreskowaniem materiału
        for sc in f.sciany.values():
            if sc.rodzaj in ('walec', 'stozek'):
                a, b, prog = p.walec
                kreski += kreski_tworzacych(sc, bufor, a * k, b * k, prog)
            elif sc.rodzaj == 'plaszczyzna' and f.rola in ('izometria', 'szczegol', 'rzut'):
                a, b, prog = p.plaszczyzna
                kreski += kreski_plaszczyzny(sc, bufor, a * k, b * k, prog)
            elif sc.rodzaj in ('kula', 'torus', 'inna') and self.styl != 'edison':
                n = _normalna_sciany(f, sc.id)
                kreski += kreski_ogolne(sc, bufor, n, kat=-45 if self.styl == 'leonardo' else 90,
                                        odstep=(1.0 if self.styl == 'tesla' else 1.2) * k)
        if self.styl == 'leonardo':
            self.forma_leonarda(f, bufor, kreski)
            return
        for kr in kreski:
            w = (p.forma_min + (p.forma_max - p.forma_min) * kr.ciemnosc) * k
            self.warstwy['forma'].append(
                f'<path d="{_droga(kr.punkty)}" stroke="{self.tusz}" stroke-width="{_f(w)}" fill="none" stroke-linecap="round"/>')

    def ukryte(self, f, mapa):
        p = self.pioro; a, b = p.kreska_ukryta
        for kr in f.ukryte:
            self.warstwy['ukryte'].append(
                f'<path d="{_droga(mapa.linia(kr))}" stroke="{self.tusz}" stroke-width="{_f(p.ukryta * self.k)}" '
                f'fill="none" stroke-dasharray="{_f(a * self.k)} {_f(b * self.k)}"/>')

    def kreski(self, f, mapa, bufor):
        p = self.pioro; k = self.k
        for kr, klasa in zip(f.kreski, f.klasy):
            if klasa == 'gladka' and p.gladka <= 0:
                continue
            pts = mapa.linia(kr)
            if self.styl == 'leonardo':
                self.kreska_leonarda(pts, klasa, bufor)
                continue
            w = {'zarys': p.zarys, 'krawedz': p.krawedz, 'gladka': p.gladka}[klasa] * k
            self.warstwy['kreski'].append(
                f'<path d="{_droga(pts)}" stroke="{self.tusz}" stroke-width="{_f(w)}" fill="none" '
                f'stroke-linecap="round" stroke-linejoin="round"/>')
            if bufor is not None and klasa != 'gladka' and p.cien > 0:
                self.linia_cienia(pts, w, p.cien * k, bufor)

    def linia_cienia(self, pts, szer, dodatek, bufor, warstwa='cien', kolor=None):
        probki = wagi_cienia(pts, bufor, odsuniecie=max(.45, szer * 1.8))
        # Dzielimy na odcinki z niezerową wagą — bez wielokątów zerowej grubości.
        biezacy = []
        for q in probki + [None]:
            if q is not None and q[2] > .04:
                biezacy.append(q); continue
            if len(biezacy) >= 3:
                obrys = obrys_cienia(biezacy, szer, dodatek)
                if obrys:
                    self.warstwy[warstwa].append(f'<path d="{_droga(obrys, True)}" fill="{kolor or self.tusz}"/>')
            biezacy = []

    # ------------------------------------------------ odnośniki
    def odnosniki(self, f, mapa, bufor, przeszkody):
        if not self.opcje.odnosniki or bufor is None or not f.cechy:
            return
        p = self.pioro; k = self.k
        rozmiar = {'tesla': 4.4, 'edison': 3.6, 'leonardo': 4.6}[self.styl] * k
        # Cechy wg rodzaju; w tej figurze opisujemy najbardziej widoczny egzemplarz.
        grupy = {}
        for sc in f.sciany.values():
            if sc.cecha is None or sc.cecha not in f.cechy:
                continue
            opis = f.cechy[sc.cecha].opis
            if opis not in self.litery:
                continue
            grupy.setdefault((opis, sc.cecha), []).append(sc.id)
        import numpy as np
        kandydaci = []
        for (opis, cecha), ids in grupy.items():
            wid = int(np.isin(bufor.ident, ids).sum())
            kandydaci.append((wid, opis, ids))
        kandydaci.sort(key=lambda q: (not cecha_technologiczna(q[1]), -q[0], self.litery[q[1]]))
        uzyte = set(); zakazane = np.zeros(bufor.ident.shape, bool); n = 0
        zajetosc = bufor.ident >= 0
        for wid, opis, ids in kandydaci:
            if opis in uzyte or n >= p.litery:
                continue
            k_ = kotwica_cechy(bufor, ids, minimum_px=int(12 * bufor.k), zakazane=zakazane)
            if k_ is None:
                continue
            (ax, ay), glebia = k_
            pozycja = self._miejsce_litery(ax, ay, rozmiar, bufor, zajetosc, przeszkody)
            if pozycja is None:
                continue
            lx, ly, kx, ky = pozycja
            litera = self.litery[opis]
            uzyte.add(opis); n += 1
            self.uzyte_litery.add(opis)
            i, j = bufor.na_piksel(ax, ay); r = int(3 * bufor.k)
            zakazane[max(0, int(j) - r):int(j) + r, max(0, int(i) - r):int(i) + r] = True
            self._rysuj_odnosnik((ax, ay), (kx, ky), litera, lx, ly, rozmiar)
            if cecha_technologiczna(opis): self.odnosniki_technologiczne.add(opis)

    def _miejsce_litery(self, ax, ay, rozmiar, bufor, zajetosc, przeszkody):
        """Najbliższe wolne miejsce poza figurą; linia odnośnika możliwie krótka."""
        import numpy as np
        wys = rozmiar * .75; szer = rozmiar * .75
        najlepszy = None
        # Duży widok główny plakatu: kotwica bywa dalej od sylwetki niż 16 mm,
        # więc dalsze promienie są potrzebne, by litera w ogóle znalazła miejsce.
        for r in (5., 7., 9.5, 12.5, 16., 21., 27., 35.):
            r *= self.k
            for i in range(24):
                kat = i * pi / 12 + (pi / 24 if int(r) % 2 else 0)
                lx = ax + r * cos(kat); ly = ay + r * sin(kat)
                box = (lx - szer * .7, ly - wys * .75, lx + szer * .7, ly + wys * .75)
                if box[0] < 6 or box[2] > self.W - 6 or box[1] < 6 or box[3] > self.H - 6:
                    continue
                if any(box[0] < z[2] and z[0] < box[2] and box[1] < z[3] and z[1] < box[3]
                       for z in (*przeszkody, *self.zajete)):
                    continue
                # Litera na pustym papierze: sprawdzamy maskę figury z zapasem 1 mm.
                i0, j0 = bufor.na_piksel(box[0] - 1, box[1] - 1); i1, j1 = bufor.na_piksel(box[2] + 1, box[3] + 1)
                i0, j0 = max(0, int(i0)), max(0, int(j0)); i1, j1 = min(bufor.nx, int(i1) + 1), min(bufor.ny, int(j1) + 1)
                if i1 > i0 and j1 > j0 and zajetosc[j0:j1, i0:i1].any():
                    continue
                # Koniec linii odnośnika tuż przed literą.
                d = hypot(lx - ax, ly - ay); kx = lx - (lx - ax) / d * szer * .85; ky = ly - (ly - ay) / d * wys * .9
                if any(_przecina((ax, ay), (kx, ky), a2, b2) for a2, b2 in self.linie_odn):
                    continue
                # Kara za przecinanie innych ścian (linia ma przejść głównie przez papier).
                przec = 0
                for t in range(1, 12):
                    qx = ax + (kx - ax) * t / 12; qy = ay + (ky - ay) * t / 12
                    if bufor.id_w(qx, qy) >= 0 and t > 3:
                        przec += 1
                ocena = r + przec * 2.5 + (1.5 if ly < ay else 0)  # lekka preferencja liter poniżej i z boku
                if najlepszy is None or ocena < najlepszy[0]:
                    najlepszy = (ocena, lx, ly, kx, ky)
            if najlepszy is not None and najlepszy[0] < r + 6:
                break
        return None if najlepszy is None else najlepszy[1:]

    def _rysuj_odnosnik(self, a, b, litera, lx, ly, rozmiar):
        p = self.pioro; ax, ay = a; kx, ky = b
        self.linie_odn.append((a, b))
        # Lekko wygięta linia odnośnika — rytownik prowadził ją ręką, nie linijką.
        mx, my = (ax + kx) / 2, (ay + ky) / 2; d = hypot(kx - ax, ky - ay)
        zg = d * .12 * (1 if (int(lx * 7) % 2) else -1)
        cx, cy = mx - (ky - ay) / d * zg, my + (kx - ax) / d * zg
        sz = p.odnosnik * self.k
        if self.styl == 'leonardo':
            self.kreska_piora(((ax, ay), (cx, cy), (kx, ky)), sz, warstwa='odnosniki', drzenie=.05, zakrzywiona=True)
        else:
            self.warstwy['odnosniki'].append(
                f'<path d="M{_f(ax)},{_f(ay)} Q{_f(cx)},{_f(cy)} {_f(kx)},{_f(ky)}" stroke="{self.tusz}" '
                f'stroke-width="{_f(sz)}" fill="none" stroke-linecap="round"/>')
        w = self.lit.napis(self.styl, 'litera', litera, lx, ly + rozmiar * .33, rozmiar, self.tusz, 'center')
        tekst = w.svg
        if self.styl == 'leonardo' and self.opcje.lustro:
            tekst = f'<g transform="translate({_f(2 * lx)} 0) scale(-1 1)">{tekst}</g>'
        self.warstwy['napisy'].append(tekst)
        x, y, ww, hh = w.obwiednia_mm
        self.zajete.append((x - .5, y - .5, x + ww + .5, y + hh + .5))

    # ------------------------------------------------ patenty
    def uklad_patentowy(self):
        """Proporcje zmierzone na arkuszu Tesli 1888: pole figur w szerokich marginesach,
        aparat patentowy u góry i u dołu, stopka litografa na samym brzegu."""
        tesla = self.styl == 'tesla'; W, H = self.W, self.H; k = self.k
        m = (21 if tesla else 23) * k  # pole figur
        tx = 27 * k  # wcięcie nagłówka i podpisów
        gora = self.naglowek_patentowy(tx) if self.opcje.naglowek else m
        dol = self.blok_podpisow(tx) if self.opcje.podpisy else H - m
        self.stopka(tx)
        self.przygotuj_litery()
        role = [f.rola for f in self.figury]
        rozmiary = [(max(1e-6, g[1] - g[0]), max(1e-6, g[3] - g[2])) for g in (f.granice() for f in self.figury)]
        etyk = (9.5 if tesla else 8.) * k
        # Wydzielony pas danych technologicznych, poza polem figur i podpisów.
        if self.technologia:
            roz=3.0*k; krok=roz*1.35*self.lit.interlinia(); szer=W-2*m
            linie=[]
            for opis in self.technologia:
                l=''
                for slowo in opis.split():
                    t=(l+' '+slowo).strip()
                    try: miesci=self.lit.napis(self.styl,'notatka',t,0,0,roz,self.tusz,minimum=roz).szerokosc_mm<=szer
                    except ValueError: miesci=False
                    if not miesci and l: linie.append(l); l=slowo
                    else: l=t
                if l: linie.append(l)
            n=min(len(linie),max(0,int(((dol-gora)*.24-3*k)/krok)))
            for i,l in enumerate(linie[:n]):
                try: self._dodaj(self.lit.napis(self.styl,'notatka',l,m,dol-(n-i)*krok,roz,self.tusz,limit=szer,minimum=roz*.8))
                except ValueError: self.uwagi.append('Nie zmieszczono wiersza opisu technologii: '+l)
            if n: dol-=n*krok+3*k
            if n<len(linie): self.uwagi.append('Pełne dane technologiczne w raporcie; nie wszystkie wiersze zmieściły się na planszy.')
        pola = kompozycja(rozmiary, role, (m, gora, W - 2 * m, dol - gora),
                          odstep=(7. if tesla else 12.) * k, margines=(5.5 if tesla else 6.) * k,
                          etykieta=etyk, maks_glownej=1.9 if tesla else 1.35)
        prostokaty = [(p.cx - p.w / 2, p.cy - p.h / 2, p.cx + p.w / 2, p.cy + p.h / 2) for p in pola]
        self.przygotuj_bufory(pola)
        mapy = []
        for i, (f, pole) in enumerate(zip(self.figury, pola), 1):
            mapa, bufor = self.figura(f, pole, i)
            mapy.append((mapa, bufor))
            self.etykieta_figury(i, pole, etyk)
        for i, (f, pole, (mapa, bufor)) in enumerate(zip(self.figury, pola, mapy)):
            self.zglos('Rozmieszczanie odnośników', i, len(self.figury))
            inne = [r for j, r in enumerate(prostokaty) if j != i]
            self.odnosniki(f, mapa, bufor, inne)

    def _dodaj(self, wynik):
        self.warstwy['napisy'].append(wynik.svg); self.zajete.append(_obw(wynik))

    def naglowek_patentowy(self, tx):
        """(No Model.) | arkusze — NAZWISKO — TYTUŁ — No. … | Patented …"""
        t = self.teksty; L = self.etykiety; W = self.W; k = self.k; tusz = self.tusz; lit = self.lit
        s = self.styl; tesla = s == 'tesla'
        y = 8.5 * k
        if t['model']:
            self._dodaj(lit.napis(s, 'meta', t['model'], tx, y, 4.1 * k, tusz, limit=W/2-tx if 'opis' in lit.typografia else None))
        if t['arkusze']:
            self._dodaj(lit.napis(s, 'meta', t['arkusze'], W - tx, y, 4.1 * k, tusz, 'right', limit=W/2-tx if 'opis' in lit.typografia else None))
        y += 6. * k
        pisane = lit.typografia.get('tytul', {}).get('kroj') in ('autograf', 'kaligrafia', 'leonardo_pioro')
        if t['naglowek']:
            naz = t['naglowek']
            if pisane and not self.opcje.teksty.get('naglowek') and t['wynalazca']:
                naz = t['wynalazca']
            if tesla:
                svg, _ = lit.rozstrzelony(s, 'tytul', naz, W / 2, y, 5.3 * k, tusz, .5 * k, limit=W - 2 * tx)
                self.warstwy['napisy'].append(svg)
            else:
                self._dodaj(lit.napis(s, 'tytul', naz, W / 2, y, 4.6 * k, tusz, 'center', limit=W - 2 * tx))
        y += 6.6 * k
        if t['tytul']:
            if tesla:
                svg, _ = lit.rozstrzelony(s, 'meta', _kropka(t['tytul'] if pisane else t['tytul'].upper()), W / 2, y, 4.1 * k, tusz, .36 * k,
                                          limit=W - 2 * tx)
                self.warstwy['napisy'].append(svg)
            else:
                tytul = t['tytul'][:1].upper() + t['tytul'][1:]
                self._dodaj(lit.napis(s, 'tytul', _kropka(tytul), W / 2, y, 4.2 * k, tusz, 'center', limit=W - 2 * tx))
        y += 9.6 * k
        rozmiar = (6.4 if tesla else 5.) * k
        if t['numer']:
            self._dodaj(lit.napis(s, 'numer', _kropka(f"{L['nr']} {t['numer']}".strip()), tx + 1.5 * k, y, rozmiar, tusz,
                                  limit=W / 2 - tx))
        if t['data']:
            self._dodaj(lit.napis(s, 'numer', _kropka(f"{L['patent']} {t['data']}".strip()), W - tx, y, rozmiar, tusz, 'right',
                                  limit=W / 2 - tx))
        return y + 9 * k

    def blok_podpisow(self, tx):
        """Świadkowie po lewej, wynalazca i pełnomocnik po prawej. Zwraca górę pasa."""
        t = self.teksty; H = self.H; k = self.k
        if not any(t[p] for p in ('swiadek1', 'swiadek2', 'wynalazca', 'pelnomocnik')):
            return H - 22 * k
        if self.styl == 'tesla':
            self._podpisy_tesli(tx)
        else:
            self._podpisy_edisona(tx)
        return H - 43 * k

    def _podpisy_tesli(self, tx):
        # Etykiety nad pasem podpisów i odsunięte w prawo: wysokie wersaliki
        # podpisu wchodzą pod nie, jak na wzorcu, ale ich nie przekreślają.
        t = self.teksty; L = self.etykiety; W, H, k = self.W, self.H, self.k; tusz = self.tusz; lit = self.lit
        if t['swiadek1'] or t['swiadek2']:
            if L['swiadkowie']:
                self._dodaj(lit.etykieta(L['swiadkowie'], tx + 13 * k, H - 37.5 * k, 3.2 * k, tusz))
            for i, n in enumerate((t['swiadek1'], t['swiadek2'])):
                if n:
                    self._dodaj(lit.podpis(n, tx - 2 * k, H - (26.5 - 7.6 * i) * k, 9.6 * k, tusz,
                                           limit=58 * k, nachylenie=-2.2 + 1.6 * i))
        prawa = W * .64
        if t['wynalazca']:
            if L['wynalazca']:
                self._dodaj(lit.etykieta(L['wynalazca'], prawa + 14 * k, H - 38 * k, 3.2 * k, tusz))
            self._dodaj(lit.podpis(t['wynalazca'], prawa + 2 * k, H - 27 * k, 9.6 * k, tusz,
                                   limit=W - tx - prawa + 4 * k, nachylenie=-3.))
        if t['pelnomocnik']:
            if L['przez']:
                self._dodaj(lit.etykieta(L['przez'], prawa - 6 * k, H - 21.5 * k, 2.8 * k, tusz))
            self._dodaj(lit.podpis(t['pelnomocnik'], prawa - 2 * k, H - 13.5 * k, 9. * k, tusz,
                                   limit=W - tx - prawa + 8 * k, nachylenie=-1.2))
            if L['pelnomocnicy']:
                self._dodaj(lit.etykieta(L['pelnomocnicy'], prawa + 14 * k, H - 7.2 * k, 3.2 * k, tusz))

    def _podpisy_edisona(self, tx):
        """Edison 1880: etykiety pisane ręką, „per … atty.” jednym ciągiem pod nazwiskiem."""
        t = self.teksty; L = self.etykiety; W, H, k = self.W, self.H, self.k; tusz = self.tusz; lit = self.lit
        if t['swiadek1'] or t['swiadek2']:
            if L['swiadkowie_e']:
                self._dodaj(lit.podpis(L['swiadkowie_e'], tx - 4 * k, H - 37 * k, 7.2 * k, tusz))
            for i, n in enumerate((t['swiadek1'], t['swiadek2'])):
                if n:
                    self._dodaj(lit.podpis(n, tx + 4 * k, H - (25.5 - 7.4 * i) * k, 9. * k, tusz,
                                           limit=54 * k, nachylenie=-1.8 + 1.4 * i))
        prawa = W * .6
        if t['wynalazca']:
            if L['wynalazca_e']:
                self._dodaj(lit.podpis(L['wynalazca_e'], prawa - 2 * k, H - 37 * k, 7.2 * k, tusz))
            self._dodaj(lit.podpis(t['wynalazca'], prawa + 5 * k, H - 26 * k, 9.5 * k, tusz,
                                   limit=W - tx - prawa - 2 * k, nachylenie=-2.5))
        if t['pelnomocnik']:
            tekst = f"{L['przez_e']} {t['pelnomocnik']} {L['pelnomocnik_e']}".strip()
            self._dodaj(lit.podpis(tekst, prawa + 1 * k, H - 15 * k, 8. * k, tusz,
                                   limit=W - tx - prawa + 3 * k, nachylenie=-1.))

    def stopka(self, tx):
        """Napis na dolnym brzegu, w miejscu stopki litografa z arkuszy patentowych."""
        if not self.teksty['slogan']:
            return
        w = self.lit.napis(self.styl, 'meta', self.teksty['slogan'], self.W / 2, self.H - 3.6 * self.k,
                           2.5 * self.k, self.tusz, 'center', limit=self.W - 2 * tx)
        self.warstwy['napisy'].append(f'<g fill-opacity=".8">{w.svg}</g>')

    def etykieta_figury(self, i, pole, etyk):
        k = self.k
        tekst = self.teksty[f'fig{i}']
        if not tekst: return
        if self.styl == 'tesla':
            x = pole.cx - pole.w * .12; y = pole.cy - pole.h / 2 - 4. * k
            w = self.lit.napis('tesla', 'fig', tekst, x, y, 9.2 * k, self.tusz, 'center',
                               limit=pole.w if 'figura' in self.lit.typografia else None)
        else:
            x = pole.cx; y = pole.cy - pole.h / 2 - 3.4 * k
            w = self.lit.napis('edison', 'fig', tekst, x, y, 5.6 * k, self.tusz, 'center',
                               limit=pole.w if 'figura' in self.lit.typografia else None)
        self.warstwy['napisy'].append(w.svg); self.zajete.append(_obw(w, 2.5 * k))

    # ------------------------------------------------ Leonardo
    def uklad_leonarda(self):
        W, H = self.W, self.H; k = self.k; m = 12 * k
        self.przygotuj_litery()
        podpis = self.teksty['wynalazca'] if self.opcje.podpisy else ''
        dol = 8 * k if podpis or self.teksty['slogan'] else 0.
        role = [f.rola for f in self.figury]
        rozmiary = [(max(1e-6, g[1] - g[0]), max(1e-6, g[3] - g[2])) for g in (f.granice() for f in self.figury)]
        pola, wolne = kompozycja_studium(rozmiary, role, (m, m, W - 2 * m, H - 2 * m - dol),
                                         odstep=9. * k, margines=6. * k, udzial=.5)
        y = H - m + 1.5 * k
        if podpis:
            self.napis_leonarda(podpis, m + 4 * k, y, 5.2 * k, 'left', podpis=True)
        if self.teksty['slogan']:
            self.napis_leonarda(self.teksty['slogan'], W - m - 4 * k, y, 3.7 * k, 'right')
        self.przygotuj_bufory(pola)
        mapy = []
        for i, (f, pole) in enumerate(zip(self.figury, pola), 1):
            mapy.append(self.figura(f, pole, i))
        if self.opcje.konstrukcja:
            self.konstrukcje(pola, mapy)
        prostokaty = [(p.cx - p.w / 2, p.cy - p.h / 2, p.cx + p.w / 2, p.cy + p.h / 2) for p in pola]
        for i, (f, (mapa, bufor)) in enumerate(zip(self.figury, mapy)):
            self.zglos('Rozmieszczanie odnośników', i, len(self.figury))
            self.odnosniki(f, mapa, bufor, [r for j, r in enumerate(prostokaty) if j != i])
        self.notatki(wolne)

    def napis_leonarda(self, tekst, x, y, rozmiar, wyrownanie, podpis=False):
        """Wiersz pismem Leonarda; przy piśmie lustrzanym odbity w miejscu (oś — środek napisu)."""
        rola = 'podpis' if podpis else 'notatka'
        w = self.lit.wlasny('leonardo', rola, tekst, x, y, rozmiar, self.tusz, wyrownanie, self.W * .45)
        if w is None:
            w = self.lit.napis_bazowy('leonardo', 'notatka', tekst, x, y, rozmiar, self.tusz, wyrownanie,
                                       limit=self.W * .45, minimum=rozmiar * .7)
        svg = w.svg
        if self.opcje.lustro:
            bx, _, bw, _ = w.obwiednia_mm
            svg = f'<g transform="translate({_f(2 * bx + bw)} 0) scale(-1 1)">{svg}</g>'
        self.warstwy['napisy'].append(f'<g fill-opacity=".88">{svg}</g>'); self.zajete.append(_obw(w))

    def kreska_leonarda(self, pts, klasa, bufor):
        """Zarys piórem: drżenie, nacisk, przedłużenie poza narożnik i ponowione pociągnięcia."""
        p = self.pioro; k = self.k
        szer = {'zarys': p.zarys, 'krawedz': p.krawedz, 'gladka': p.gladka}[klasa] * k
        if len(pts) < 2:
            return
        dl = sum(hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
        if dl < .3:
            return
        prosta = len(pts) == 2 or all(abs((pts[i + 1][0] - pts[i][0]) * (pts[-1][1] - pts[0][1]) -
                                          (pts[i + 1][1] - pts[i][1]) * (pts[-1][0] - pts[0][0])) < 1e-6 * dl * dl
                                      for i in range(len(pts) - 1))
        if prosta and klasa != 'gladka':
            # Kreślarz bez linijki „przelatuje” narożnik o milimetr.
            (ax, ay), (bx, by) = pts[0], pts[-1]
            ux, uy = (bx - ax) / dl, (by - ay) / dl
            e1 = self.los.u(.2, 1.3) * k; e2 = self.los.u(.2, 1.3) * k
            pts = [(ax - ux * e1, ay - uy * e1), *pts[1:-1], (bx + ux * e2, by + uy * e2)]
        self.kreska_piora(pts, szer, warstwa='kreski', drzenie=.11, cien_bufor=bufor if klasa != 'gladka' else None,
                          jasnosc=.55 if klasa == 'gladka' else 1.)
        if klasa == 'zarys' and dl > 14 * k and self.los() < .35:
            # Ponowione, słabsze pociągnięcie wzdłuż fragmentu konturu.
            n = len(pts); a = int(n * self.los.u(0, .4)); b = max(a + 2, int(n * self.los.u(.6, 1.)))
            self.kreska_piora(pts[a:b] if b - a >= 2 else pts, szer * .55, warstwa='kreski', drzenie=.16,
                              przesuniecie=self.los.u(-.25, .25) * k, jasnosc=.55)

    def kreska_piora(self, pts, szer, *, warstwa, drzenie=.1, przesuniecie=0., cien_bufor=None, jasnosc=1.,
                     zakrzywiona=False):
        """Kreska jako wypełniony kontur: grubość zmienna z naciskiem, końce zwężone."""
        k = self.k
        if zakrzywiona and len(pts) == 3:
            a, c, b = pts
            pts = [((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * c[0] + t * t * b[0],
                    (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * c[1] + t * t * b[1]) for t in (i / 12 for i in range(13))]
        gest = []
        for a, b in zip(pts, pts[1:]):
            d = hypot(b[0] - a[0], b[1] - a[1]); n = max(1, ceil(d / .6))
            gest.extend((a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in range(n))
        gest.append(pts[-1])
        if len(gest) < 2:
            return
        dl = [0.]
        for a, b in zip(gest, gest[1:]):
            dl.append(dl[-1] + hypot(b[0] - a[0], b[1] - a[1]))
        L = dl[-1] or 1.
        f1 = self.los.u(0, 6.28); f2 = self.los.u(0, 6.28); lam = self.los.u(7, 16) * k
        amp = drzenie * k
        wagi = None
        if cien_bufor is not None:
            probki = wagi_cienia(gest, cien_bufor, .7)
            if len(probki) == len(gest):
                wagi = [q[2] for q in probki]
        lewa = []; prawa = []
        for i, (q, s) in enumerate(zip(gest, dl)):
            a = gest[max(0, i - 1)]; b = gest[min(len(gest) - 1, i + 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]; d = hypot(dx, dy) or 1.
            nx, ny = -dy / d, dx / d
            off = amp * (sin(2 * pi * s / lam + f1) * .7 + sin(2 * pi * s / (lam * .37) + f2) * .3) + przesuniecie
            t = s / L
            # Nacisk: szybkie narastanie, długie wybrzmienie; na końcach ostrze pióra.
            nacisk = min(1., t / .08) * min(1., (1 - t) / .18) ** .7
            nacisk = .35 + .65 * nacisk * (.85 + .15 * sin(2 * pi * s / (lam * 1.7) + f2))
            w = szer * nacisk * (1 + (.9 * wagi[i] if wagi else 0.))
            cx, cy = q[0] + nx * off, q[1] + ny * off
            lewa.append((cx + nx * w / 2, cy + ny * w / 2)); prawa.append((cx - nx * w / 2, cy - ny * w / 2))
        op = .82 * jasnosc + self.los.u(-.06, .06)
        self.warstwy[warstwa].append(
            f'<path d="{_droga(lewa + prawa[::-1], True)}" fill="{self.tusz}" fill-opacity="{_f(max(.25, min(.95, op)))}"/>')

    def forma_leonarda(self, f, bufor, kreski):
        """Kreskowanie leworęczne: krótkie ukośne „\\”, dociśnięte w cieniu, krzyżowe w głębi."""
        import numpy as np
        k = self.k
        maska = bufor.ident >= 0
        if not maska.any():
            return
        # Ciemność piksela z kresek formy nie wystarcza — liczymy ją ze ścian.
        ciem = np.zeros(bufor.ident.shape, np.float32)
        for sc in f.sciany.values():
            n = _normalna_sciany(f, sc.id) if sc.rodzaj != 'plaszczyzna' else sc.normalna
            if sc.rodzaj in ('walec', 'stozek') and sc.tworzace:
                # Walec: ciemność zależy od kąta; przypisujemy pikselom wg najbliższej tworzącej.
                self._ciemnosc_walca(sc, bufor, ciem)
                continue
            if n is not None:
                ciem[bufor.ident == sc.id] = ciemnosc(n)
        poziomy = ((.30, 1.5, 0.), (.48, 1.5, .5), (.64, 1.5, .25), (.78, 1.5, .75))
        for prog, odstep, faza in poziomy:
            self._ukosne(bufor, ciem, prog, odstep * k, faza, -1)
        # Najciemniejsze partie: druga rodzina kresek (krzyżowa) — rzadziej, lżej.
        self._ukosne(bufor, ciem, .80, 1.9 * k, 0., 1, lekka=True)
        # Na walcach dodatkowo kilka tworzących — Leonardo prowadził kreskę „po formie”.
        for kr in kreski:
            if kr.rodzaj == 'tworzaca' and kr.ciemnosc > .5 and self.los() < .55:
                self.kreska_piora(kr.punkty, (.10 + .12 * kr.ciemnosc) * k, warstwa='forma', drzenie=.05,
                                  jasnosc=.7)

    def _ciemnosc_walca(self, sc, bufor, ciem):
        import numpy as np
        maska = bufor.ident == sc.id
        if not maska.any():
            return
        jj, ii = np.nonzero(maska)
        xs = bufor.ox + (ii + .5) / bufor.k; ys = bufor.oy + (jj + .5) / bufor.k
        m = bufor.mapa
        linie = []
        for u, p0, p1, n in sc.tworzace:
            if n[2] <= 0:
                continue
            a = m((p0[0], p0[1])); b = m((p1[0], p1[1]))
            linie.append((a, b, ciemnosc(n)))
        if not linie:
            return
        A = np.array([l[0] for l in linie]); B = np.array([l[1] for l in linie]); C = np.array([l[2] for l in linie])
        # Odległość piksela od każdej tworzącej (odcinki) — wybór najbliższej.
        P = np.stack([xs, ys], 1)[:, None, :]
        AB = (B - A)[None]; AP = P - A[None]
        t = np.clip((AP * AB).sum(2) / np.maximum((AB * AB).sum(2), 1e-12), 0, 1)
        d = ((AP - t[..., None] * AB) ** 2).sum(2)
        ciem[jj, ii] = C[np.argmin(d, 1)]

    def _ukosne(self, bufor, ciem, prog, odstep, faza, kierunek, lekka=False):
        """Odcinki kreskowania w miejscach ciemniejszych niż próg; krótkie, z przerwami.

        Każda linia ma własne odchylenie kąta i odstępu — ręka nie prowadzi
        kresek jak liniał. Kierunek „\\” (leworęczny), krzyżowe „/” w głębi cienia.
        """
        import numpy as np
        maska = (ciem >= prog) & (bufor.ident >= 0)
        if int(maska.sum()) < 20:
            return
        baza = (pi / 4) if kierunek < 0 else (-pi / 4)  # papier: Y w dół
        jj, ii = np.nonzero(maska)
        xs = bufor.ox + (ii + .5) / bufor.k; ys = bufor.oy + (jj + .5) / bufor.k
        tx0, ty0 = cos(baza), sin(baza); nx0, ny0 = -ty0, tx0
        pr = xs * nx0 + ys * ny0; wz = xs * tx0 + ys * ty0
        p0, p1 = float(pr.min()), float(pr.max()); w0, w1 = float(wz.min()) - 2, float(wz.max()) + 2
        q = p0 + odstep * faza
        while q <= p1:
            kat = baza + self.los.u(-.07, .07)
            tx, ty = cos(kat), sin(kat)
            sx, sy = nx0 * q + tx0 * (w0 + w1) / 2, ny0 * q + ty0 * (w0 + w1) / 2
            dl = (w1 - w0) / 2; a = (sx - tx * dl, sy - ty * dl)
            n = max(2, ceil((w1 - w0) / .3)); pocz = None; ost = None
            for t in range(n + 1):
                x = a[0] + tx * (w1 - w0) * t / n; y = a[1] + ty * (w1 - w0) * t / n
                i, j = bufor.na_piksel(x, y); i, j = int(i), int(j)
                ok = 0 <= i < bufor.nx and 0 <= j < bufor.ny and maska[j, i]
                if ok:
                    if pocz is None:
                        pocz = (x, y)
                    ost = (x, y)
                if (not ok or t == n) and pocz is not None:
                    self._pociagniecia(pocz, ost, lekka)
                    pocz = None
            q += odstep * self.los.u(.78, 1.22)

    def _pociagniecia(self, a, b, lekka):
        """Długi odcinek dzielimy na pociągnięcia pióra 2,5–7 mm, lekko łukowe."""
        k = self.k
        d = hypot(b[0] - a[0], b[1] - a[1])
        if d < .9 * k:
            return
        ux, uy = (b[0] - a[0]) / d, (b[1] - a[1]) / d
        s = self.los.u(0, .8) * k
        if self.opcje.podglad:
            # Podgląd: jedna prosta kreska zamiast pociągnięć pióra (ten sam układ cieni).
            self.warstwy['forma'].append(f'<path d="{_droga((a, b))}" stroke="{self.tusz}" stroke-width="{_f(.16 * k)}" stroke-opacity=".7" fill="none"/>')
            return
        while s < d - .5 * k:
            dl = min(d - s, self.los.u(2.5, 7.) * k)
            p = (a[0] + ux * s, a[1] + uy * s); q = (a[0] + ux * (s + dl), a[1] + uy * (s + dl))
            luk = self.los.u(-.18, .18) * k
            c = ((p[0] + q[0]) / 2 - uy * luk, (p[1] + q[1]) / 2 + ux * luk)
            self.kreska_piora((p, c, q), (.13 if lekka else .19) * k * self.los.u(.75, 1.25), warstwa='forma',
                              drzenie=.025, jasnosc=.6 if lekka else .82, zakrzywiona=True)
            s += dl + self.los.u(.35, 1.4) * k

    def konstrukcje(self, pola, mapy):
        """Linie rzutujące między rzutami i osie walców — konstrukcja, nie geometria."""
        k = self.k; kolor = self.tusz
        def linia(a, b, op=.35, w=.09):
            self.warstwy['konstrukcja'].append(
                f'<path d="{_droga((a, b))}" stroke="{kolor}" stroke-width="{_f(w * k)}" stroke-opacity="{_f(op)}" fill="none"/>')
        for f, pole, (mapa, _) in zip(self.figury, pola, mapy):
            for a, b in f.osie:
                pa, pb = mapa(a), mapa(b)
                d = hypot(pb[0] - pa[0], pb[1] - pa[1])
                if d < 1e-6:
                    continue
                ux, uy = (pb[0] - pa[0]) / d, (pb[1] - pa[1]) / d
                e = (18 if f.rola == 'izometria' else 6) * k
                linia((pa[0] - ux * e, pa[1] - uy * e), (pb[0] + ux * e, pb[1] + uy * e), .42, .1)
        # Linie rzutujące: rzuty prostokątne leżące obok siebie (wspólne wysokości).
        rzuty = [(p, f) for p, f in zip(pola, self.figury) if f.rola in ('rzut', 'przekroj')]
        for i, (a, _) in enumerate(rzuty):
            for b, _ in rzuty[i + 1:]:
                if abs(a.cy - b.cy) < max(a.h, b.h) * .5:
                    for y in (max(a.cy - a.h / 2, b.cy - b.h / 2), min(a.cy + a.h / 2, b.cy + b.h / 2)):
                        x1, x2 = sorted((a.cx, b.cx))
                        linia((x1, y), (x2, y), .22, .07)
        # Ślady cyrkla: okrąg nieco większy od największego okręgu w rzucie osiowym.
        for f, pole, (mapa, _) in zip(self.figury, pola, mapy):
            krzyze = {}
            for a, b in f.osie:
                srodek = (round((a[0] + b[0]) / 2, 4), round((a[1] + b[1]) / 2, 4))
                krzyze.setdefault(srodek, []).append(hypot(b[0] - a[0], b[1] - a[1]) / 2)
            okregi = [(c, max(r)) for c, r in krzyze.items() if len(r) >= 2]
            if not okregi:
                continue
            c, r = max(okregi, key=lambda q: q[1])
            pc = mapa(c); R = r * mapa.s * self.los.u(1.08, 1.16)
            self.warstwy['konstrukcja'].append(
                f'<circle cx="{_f(pc[0])}" cy="{_f(pc[1])}" r="{_f(R)}" stroke="{kolor}" stroke-width="{_f(.08 * k)}" '
                f'stroke-opacity=".3" fill="none"/>')
            kat = self.los.u(-2.6, -.6)
            linia(pc, (pc[0] + R * 1.35 * cos(kat), pc[1] + R * 1.35 * sin(kat)), .3, .08)

    def notatki(self, wolne):
        """Notatki z rzeczywistych danych modelu, pismem lustrzanym (opcja)."""
        k = self.k; d = self.dane
        bloki = []
        nazwa = (d.get('Nazwa') or '').strip()
        zdania = []
        if nazwa:
            zdania.append(nazwa[:1].upper() + nazwa[1:] + '.')
        if not _puste(d.get('Numer')):
            zdania.append('Nr: ' + str(d['Numer']).strip() + '.')
        from rt_dane_tabliczki import brak_danych
        if not brak_danych(d.get('Material')):
            zdania.append('Materiał: ' + str(d['Material']).strip() + '.')
        for opis in d.get('_opis', ()):
            zdania.append(skroc_wyliczenie(str(opis)))
        domyslne = {'notatki': ' '.join(zdania),
                    'legenda': ' '.join(f'{a} — {b}.' for a, b in self.legenda_liter),
                    'data_leonarda': data_slownie(d.get('Data')) + '.' if not _puste(d.get('Data')) else ''}
        for pole, dom in domyslne.items():
            wpis = str(self.opcje.teksty.get(pole) or '').strip()
            tekst = dom if not wpis else '' if _puste(wpis) else wpis
            self.teksty[pole] = tekst
            if tekst: bloki.extend(t for t in tekst.splitlines() if t.strip())
        rozmiar = 4.1 * k; krok = rozmiar * 1.18 * self.lit.interlinia()
        # Tekst „płynie” przez wolne pola jak w kodeksie: od największego pola,
        # akapity kolejno; każde pole wypełniamy tyle, ile się mieści.
        wolne = [r for r in sorted(wolne, key=lambda r: -r[2] * r[3]) if r[2] >= 38 * k and r[3] >= krok * 2.2]
        # Dane technologiczne mają pierwszeństwo przed opisem ogólnym;
        # edycja notatki użytkownika nie usuwa jawnych danych modelu.
        akapity = list(self.technologia)+list(bloki); pole_nr = 0; pozostale = []
        while akapity and pole_nr < len(wolne):
            x, y, w, h = wolne[pole_nr]; pole_nr += 1
            szer = min(w - 4 * k, 96 * k); miejsce = max(1, int((h - 3 * k) // krok))
            linie = []
            while akapity and len(linie) < miejsce:
                zaw = self._zawin(akapity[0], szer, rozmiar)
                wolne_wiersze = miejsce - len(linie)
                if len(zaw) <= wolne_wiersze:
                    linie.extend(zaw); akapity.pop(0)
                    if len(linie) < miejsce:
                        linie.append('')  # odstęp między akapitami
                else:
                    # Dzielimy na granicy zdania, by „Gabaryt 103 ×” nie urwał się w pół liczby.
                    zdania = re.split(r'(?<=\.)\s+', akapity[0])
                    ile = 0
                    for n in range(len(zdania) - 1, 0, -1):
                        if len(self._zawin(' '.join(zdania[:n]), szer, rozmiar)) <= wolne_wiersze:
                            ile = n; break
                    if ile:
                        linie.extend(self._zawin(' '.join(zdania[:ile]), szer, rozmiar))
                        akapity[0] = ' '.join(zdania[ile:])
                        break
                    if linie:
                        break  # całe zdanie zacznie się w następnym polu
                    linie.extend(zaw[:wolne_wiersze]); akapity[0] = ' '.join(zaw[wolne_wiersze:])
            while linie and not linie[-1]:
                linie.pop()
            if not linie:
                continue
            x0 = x + (w - szer) / 2; y0 = y + (h - len(linie) * krok) / 2 + rozmiar * .8
            grupa = []
            for i, l in enumerate(linie):
                if l:
                    # Prawy brzeg wyrównany jak w kodeksie (pisane od prawej do lewej).
                    wyn = self.lit.napis('leonardo', 'notatka', l, x0 + szer, y0 + i * krok, rozmiar, self.tusz,
                                         'right', limit=szer if 'opis' in self.lit.typografia else None, minimum=rozmiar * .8)
                    grupa.append(wyn.svg)
            tekst = ''.join(grupa)
            if self.opcje.lustro:
                tekst = f'<g transform="translate({_f(2 * x0 + szer)} 0) scale(-1 1)">{tekst}</g>'
            self.warstwy['napisy'].append(f'<g fill-opacity=".88">{tekst}</g>')
        if akapity:
            self.uwagi.append('Część notatek nie zmieściła się na planszy; pełny opis w raporcie.')

    def _zawin(self, tekst, szer, rozmiar):
        linie = []; l = ''
        for slowo in tekst.split():
            nowa = (l + ' ' + slowo).strip()
            try:
                w = self.lit.napis('leonardo', 'notatka', nowa, 0, 0, rozmiar, self.tusz, minimum=rozmiar * .8)
                miesci = w.szerokosc_mm <= szer
            except ValueError:
                miesci = False
            if miesci or not l:
                l = nowa
            else:
                linie.append(l); l = slowo
        if l:
            linie.append(l)
        return linie


def skroc_wyliczenie(zdanie, najwiecej=8):
    """„Czopy: Ø116, Ø70, … (19 pozycji)” → pierwsze pozycje i wielokropek.

    Pełna lista zostaje w raporcie; na planszy długie wyliczenie zjada miejsce na ważniejsze dane.
    """
    glowa, _, lista = zdanie.rstrip('.').partition(': ')
    pozycje = lista.split(', ') if lista else []
    if len(pozycje) <= najwiecej:
        return zdanie
    return glowa + ': ' + ', '.join(pozycje[:najwiecej]) + ' …'


def cecha_technologiczna(opis):
    return opis.casefold().startswith(('gwint ', 'moletowanie ', 'wzór '))


def _obw(w, zapas=.6):
    x, y, ww, hh = w.obwiednia_mm
    return (x - zapas, y - zapas, x + ww + zapas, y + hh + zapas)


def _przecina(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return (o(a, b, c) * o(a, b, d) < 0) and (o(c, d, a) * o(c, d, b) < 0)


def _normalna_sciany(f, id_sc):
    """Średnia normalna trójkątów ściany (dla powierzchni bez opisu analitycznego)."""
    for i, tr in f.siatka:
        if i != id_sc:
            continue
        sx = sy = sz = 0.
        for a, b, c in tr:
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            sx += uy * vz - uz * vy; sy += uz * vx - ux * vz; sz += ux * vy - uy * vx
        d = sqrt(sx * sx + sy * sy + sz * sz)
        if d < 1e-12:
            return None
        n = (sx / d, sy / d, sz / d)
        return n if n[2] >= 0 else (-n[0], -n[1], -n[2])
    return None


def _probki(f, n=260):
    import numpy as np
    x0, x1, y0, y1 = f.granice(); d = hypot(x1 - x0, y1 - y0) or 1.
    krok = d / n; pts = []
    for k in f.kreski:
        for a, b in zip(k, k[1:]):
            m = max(1, ceil(hypot(b[0] - a[0], b[1] - a[1]) / krok))
            pts.extend((a[0] + (b[0] - a[0]) * i / m, a[1] + (b[1] - a[1]) * i / m) for i in range(m + 1))
    p = np.array(pts, float)
    return p - p.mean(0), d


def bez_powtorzen(figury):
    """Usuwa rzuty identyczne z wcześniejszymi (także lustrzane) — np. przód i bok tulei.

    Rysownik patentowy nie powtarza tej samej figury; porównujemy rzeczywiste
    próbki krawędzi, nie nazwy widoków. Przekroje i izometrie zostają zawsze.
    """
    try:
        import numpy as np
    except ImportError:
        return list(figury), []
    wynik = []; pominiete = []
    for f in figury:
        if f.rola != 'rzut':
            wynik.append(f); continue
        p, d = _probki(f); powtorka = False
        for g in wynik:
            if g.rola != 'rzut':
                continue
            if {c.opis for c in f.cechy.values() if cecha_technologiczna(c.opis)} != {c.opis for c in g.cechy.values() if cecha_technologiczna(c.opis)}:
                continue
            q, e = _probki(g)
            if abs(d - e) > .01 * max(d, e):
                continue
            for lustro in (1., -1.):
                pp = p * np.array([lustro, 1.])
                d1 = np.sqrt(((pp[:, None, :] - q[None, :, :]) ** 2).sum(2)).min(1).max()
                d2 = np.sqrt(((q[:, None, :] - pp[None, :, :]) ** 2).sum(2)).min(1).max()
                if max(d1, d2) < .012 * d:
                    powtorka = True; break
            if powtorka:
                break
        (pominiete if powtorka else wynik).append(f)
    return wynik, [f.nazwa for f in pominiete]


def plansza(figury, styl, dane=None, opcje=None, liternictwo=None, postep=None):
    """Główne wejście: figury (rt_scena_epoki.Figura), styl, dane tabliczki."""
    if styl == 'plakat':
        from rt_plakat import plakat
        return plakat(figury, dane, opcje, liternictwo, postep)
    opcje = opcje or Opcje()
    lit = liternictwo or Liternictwo()
    figury, pominiete = bez_powtorzen(figury)
    if styl in ('tesla', 'leonardo'):
        # Figura przestrzenna jako Fig. 1 / studium główne — jak na wzorcach.
        figury.sort(key=lambda f: f.rola != 'izometria')
    elif styl == 'edison':
        figury.sort(key=lambda f: {'przekroj': 0, 'rzut': 1, 'izometria': 2}.get(f.rola, 3))
    p = Plansza(figury, styl, dane, opcje, lit, postep)
    if pominiete:
        p.uwagi.append('Pominięto powtarzające się rzuty: ' + ', '.join(pominiete) + '.')
    return p.rysuj()
