# SPDX-License-Identifier: MIT
"""Własne proporcje liter na planszy. Wszystkie kroje pochodzą z dodatku."""
import json
from math import radians, tan
import re
from xml.etree import ElementTree as ET

from rt_typografia_planszy import Wynik

KROJE = {
    'szablon': 'Jak w szablonie',
    'autograf': 'Podpis Tesli · Herr Von Muellerhoff',
    'kaligrafia': 'Figury Tesli · Pinyon Script',
    'leonardo_pioro': 'Leonardo · pióro STUDIO',
    'kodeks': 'Fondamento · kursywa',
    'antykwa': 'Old Standard · antykwa',
    'kursywa': 'Old Standard · kursywa',
    'tesla_druk_proba': 'Druk patentowy STUDIO',
    'lwow_tusz': 'Lwów · tusz',
    'lwow_grafit': 'Lwów · grafit',
}
GRUPY = {'opis': 'Opisy i notatki', 'tytul': 'Tytuł i nagłówek', 'naglowek': 'Podtytuł i nagłówki pól',
         'figura': 'Podpisy widoków', 'podpis': 'Podpisy odręczne'}
PATENT = ('opis', 'tytul', 'figura', 'podpis')
POLA = {'leonardo': ('opis', 'podpis'), 'tesla': PATENT, 'edison': PATENT,
        'plakat': ('opis', 'tytul', 'naglowek', 'figura')}
ZAKRESY = {'rozmiar': ('Wielkość', 70, 130, 100, ' %'),
           'szerokosc': ('Szerokość liter', 55, 160, 100, ' %'),
           'pochylenie': ('Pochylenie', -30, 30, 0, '°'),
           'pogrubienie': ('Pogrubienie', 0, 100, 0, ' %')}
DOMYSLNE = dict(kroj='szablon', **{k: v[3] for k, v in ZAKRESY.items()})
TTF = {'kaligrafia': ('tesla', 'notatka'), 'kodeks': ('leonardo', 'notatka'),
       'antykwa': ('tesla', 'dane'), 'kursywa': ('tesla', 'figura')}


def ustawienia(dane, styl):
    """Przechowujemy tylko odstępstwa od wybranego szablonu danej planszy."""
    if isinstance(dane, str):
        try:
            dane = json.loads(dane)
        except ValueError:
            return {}
    if not isinstance(dane, dict):
        return {}
    wynik = {}
    for grupa in POLA.get(styl, ()):
        pola = dane.get(grupa)
        if not isinstance(pola, dict):
            continue
        u = DOMYSLNE.copy()
        if isinstance(pola.get('kroj'), str) and pola['kroj'] in KROJE:
            u['kroj'] = pola['kroj']
        for k, (_, a, b, _, _) in ZAKRESY.items():
            if type(pola.get(k)) is int:
                u[k] = min(b, max(a, pola[k]))
        if u != DOMYSLNE:
            wynik[grupa] = u
    return wynik


def grupa_roli(rola):
    # Wymiary, litery odnośników, podziałki i numery pozostają w swoim kroju.
    return {'notatka': 'opis', 'meta': 'opis', 'tytul': 'tytul', 'naglowek': 'naglowek',
            'fig': 'figura', 'figura': 'figura', 'podpis': 'podpis'}.get(rola)


def wzorzec(lit, styl, rola, tekst, r, kolor):
    """Kontury bez dopasowania. Pole ogranicza napis dopiero po zmianie proporcji."""
    if rola == 'podpis':
        if styl == 'leonardo':
            rola = 'notatka'
        else:
            return lit.podpis_bazowy(tekst, 0, 0, r, kolor)
    if styl != 'plakat':
        w = lit.napis_bazowy(styl, rola, tekst, 0, 0, r, kolor)
        # Atlas figur Edisona zwraca jedynie kontury i pole zajęte przez napis.
        if styl == 'edison' and rola == 'fig':
            return Wynik(w.svg, r, w.szerokosc_mm, w.obwiednia_mm, ())
        return w
    if lit.ttf and (rola == 'tytul' or lit.tryb == 'druk'):
        return lit.ttf.renderuj(styl, rola, tekst, 0, 0, kolor=kolor, rozmiar_mm=r, minimum_mm=r)
    return lit.pioro.renderuj('leonardo_pioro', tekst, 0, 0, kolor=kolor,
                              rozmiar_mm=.8*r, minimum_mm=.8*r)


def kontury(lit, styl, rola, tekst, r, kolor, kroj):
    if kroj == 'szablon':
        return wzorzec(lit, styl, rola, tekst, r, kolor)
    if kroj == 'autograf' and lit.reka:
        # Podpis ma niskie małe litery. W tekście ciągłym wyrównujemy ich wysokość.
        em = r if rola == 'podpis' else r * 1.14
        grubosc = .028 if rola == 'podpis' else .010
        return lit.reka.renderuj(tekst, 0, 0, em, kolor, pioro=em*grubosc, rezerwa=lit.ttf)
    if kroj in TTF and lit.ttf:
        return lit.ttf.renderuj(*TTF[kroj], tekst, 0, 0, kolor=kolor, rozmiar_mm=r, minimum_mm=r)
    if kroj not in lit.pioro.dane['kroje']:
        kroj = 'leonardo_pioro'
    return lit.pioro.renderuj(kroj, tekst, 0, 0, kolor=kolor, rozmiar_mm=r, minimum_mm=r)


def obrys(wynik, kolor, grubosc):
    # Grubość jest w mm, lecz kontury krojów TTF i atlasów mają różne jednostki.
    if not grubosc and 'stroke-width=' not in wynik.svg:
        return wynik.svg, 0.
    element = ET.fromstring(wynik.svg)
    skale = re.findall(r'scale\(([-.\d]+)\)', element.get('transform', ''))
    skala = float(skale[-1]) if skale else 1.
    szer = float(element.get('stroke-width', 0)) * skala
    if grubosc:
        element.set('stroke', kolor)
        element.set('stroke-linejoin', 'round')
        element.set('stroke-width', f'{(szer+grubosc)/skala:.6f}')
    return ET.tostring(element, encoding='unicode'), (szer + grubosc) / 2


# Dostępne miejsce nad i pod linią bazową jako część rozmiaru pisma.
# Dotyczy wyłącznie pól o stałej wysokości. Akapity mają zmienną interlinię.
PASY = {
    ('plakat', 'tytul'): (.96, .20), ('plakat', 'naglowek'): (.94, .29),
    ('plakat', 'figura'): (.94, .31),
    ('tesla', 'tytul'): (.84, .20), ('edison', 'tytul'): (.92, .23),
    ('tesla', 'fig'): (.84, .33), ('edison', 'fig'): (.89, .40),
    ('tesla', 'meta'): (.95, .25), ('edison', 'meta'): (.95, .25),
    ('patent', 'podpis'): (.57, .15),
}


def renderuj(lit, styl, rola, tekst, x, y, rozmiar, kolor, wyrownanie='left', limit=None, obrot=0.):
    grupa = grupa_roli(rola)
    u = lit.typografia.get(grupa)
    if not u or not tekst.strip():
        return None
    kroj = u['kroj']
    try:
        w = kontury(lit, styl, rola, tekst, rozmiar, kolor, kroj)
    except (ValueError, RuntimeError, OSError):
        # Nie usuwaj liter z nazw detali, nawet gdy atlas nie ma danego znaku.
        try:
            w = wzorzec(lit, styl, rola, tekst, rozmiar, kolor)
            kroj = 'szablon'
        except (ValueError, RuntimeError, OSError):
            return None  # standardowa obsługa nietypowego tekstu w danym szablonie
    svg, margines = obrys(w, kolor, rozmiar * .00056 * u['pogrubienie'])
    bx, by, bw, bh = w.obwiednia_mm
    sx = u['szerokosc'] / 100
    pochylenie = -tan(radians(u['pochylenie']))
    gora, dol = by - margines, by + bh + margines
    # Ścinanie względem linii bazowej. Oba skrajne narożniki wpływają na zawijanie.
    skosy = (pochylenie * gora, pochylenie * dol)
    lewa = sx * (bx - margines) + min(skosy)
    prawa = sx * (bx + bw + margines) + max(skosy)
    szer = prawa - lewa
    k = u['rozmiar'] / 100
    if limit is not None and 0 < limit < szer * k:
        k = limit / szer
    dy = y
    if (styl, rola) in PASY:
        nad, pod = PASY[styl, rola]
        if dol > gora:
            k = min(k, (nad + pod)*rozmiar/(dol-gora))
        # Przesuwamy wiersz tylko przy kolizji z sąsiednim polem lub ornamentem.
        dy += max(-nad*rozmiar - k*gora, min(0., pod*rozmiar - k*dol))
    udzial = {'left': 0., 'center': .5, 'right': 1.}[wyrownanie]
    dx = x - k * (lewa + udzial * szer)
    obrot_svg = f'rotate({obrot:.4f} {x:.6f} {y:.6f}) ' if obrot else ''
    macierz = f'matrix({sx*k:.8f} 0 {pochylenie*k:.8f} {k:.8f} {dx:.7f} {dy:.7f})'
    napis = (f'<g data-studio-grupa="{grupa}" data-studio-kroj="{kroj}" '
             f'transform="{obrot_svg}{macierz}">{svg}</g>')
    return Wynik(napis, w.rozmiar_mm*k, szer*k,
                 (dx + k*lewa, dy + k*gora, szer*k, (dol-gora)*k), w.symbole_zastepcze)
