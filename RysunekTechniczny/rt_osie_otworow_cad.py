"""Osie na arkuszu wykonawczym: krzyż osi otworu i walca w rzucie od czoła,
oś wzdłuż otworu w przekroju i w rzucie bocznym.

Osie są liniami kosmetycznymi TechDraw (cienka kreska–kropka, ISO 128-20 typ 04),
więc nie zmieniają modelu. Jedna oś na prostą: współosiowe stopnie, fazy
i gwinty dzielą jedną linię, a jej długość obejmuje wszystkie te cechy.
"""
from math import sqrt

from rt_objasnienia_cad import Uklad, _dot, linie_kosmetyczne, os_w_plaszczyznie, widoczny_okrag
from rt_rozpoznanie_cech import ta_sama_os

WYSTEP_MM = 3.0      # występ osi poza zarys na papierze (PN-EN ISO 128-24: 2–5 mm)
STYL_OSI = 4         # ISO 128-20: cienka linia długa kreska–kropka
GRUBOSC_OSI = .18
RODZAJE_OSIOWE = ('otwor', 'gwint', 'czop', 'faza', 'stozek', 'wielowypust', 'moletowanie')
ZEWNETRZNE = ('czop', 'moletowanie')


class GrupaOsi:
    """Cechy leżące na jednej prostej: zakres wzdłuż osi i największy promień."""

    def __init__(self, cecha):
        self.os = cecha.os
        self.cechy = []
        self.t0 = self.t1 = None
        self.dodaj(cecha)

    def dodaj(self, cecha):
        # Parametr innej cechy przeliczamy na oś grupy (punkt startowy może się różnić).
        konce = [self.os.rzut(cecha.os.punkt_na(t)) for t in cecha.zakres]
        self.t0 = min(konce + ([self.t0] if self.t0 is not None else []))
        self.t1 = max(konce + ([self.t1] if self.t1 is not None else []))
        self.cechy.append(cecha)

    @property
    def promien(self):
        return max(c.srednica / 2 for c in self.cechy if c.srednica)

    @property
    def zewnetrzna(self):
        return any(c.rodzaj in ZEWNETRZNE for c in self.cechy)

    def klucz(self):
        k = tuple(round(abs(a), 4) for a in self.os.kierunek)
        p = self.os.punkt_na(self.os.rzut((0., 0., 0.)))  # punkt osi najbliższy początkowi układu
        return 'os:' + ','.join(f'{a:.3f}' for a in k + p)


def grupy_osi(cechy):
    grupy = []
    for c in cechy:
        if c.rodzaj not in RODZAJE_OSIOWE or c.os is None or c.zakres is None or not c.srednica:
            continue
        g = next((g for g in grupy if ta_sama_os(g.os, c.os)), None)
        if g is None:
            grupy.append(GrupaOsi(c))
        else:
            g.dodaj(c)
    return grupy


def _krzyz(u, srodek, r):
    a = r + WYSTEP_MM / u.s
    x, y = srodek
    return [((x - a, y), (x + a, y)), ((x, y - a), (x, y + a))]


def _wzdluz(u, g):
    w = WYSTEP_MM / u.s
    a = u.rzut(g.os.punkt_na(g.t0 - w))
    b = u.rzut(g.os.punkt_na(g.t1 + w))
    return [(a, b)] if sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) > 1e-6 else []


def odcinki_osi(v, u, g):
    """Linie osi grupy w danym rzucie, tylko gdy cecha jest tam rzeczywiście widoczna."""
    rownolegla = abs(abs(_dot(u.d, g.os.kierunek)) - 1) <= 1e-4
    if rownolegla:
        for c in sorted(g.cechy, key=lambda c: -c.srednica):
            koniec = max(c.zakres, key=lambda t: u.glebia(c.os.punkt_na(t)))
            srodek = widoczny_okrag(u, c.os.punkt_na(koniec), c.srednica / 2)
            if srodek is not None:
                return _krzyz(u, srodek, g.promien)
        return []
    if abs(_dot(u.d, g.os.kierunek)) > 1e-4:
        return []  # oś ukośna do widoku: bez linii
    przekroj = v.isDerivedFrom('TechDraw::DrawViewSection')
    if przekroj:
        return _wzdluz(u, g) if any(os_w_plaszczyznie(v, c) for c in g.cechy) or g.zewnetrzna else []
    # Otwór w rzucie bez przekroju widać tylko liniami niewidocznymi.
    if g.zewnetrzna or bool(getattr(v, 'HardHidden', False)):
        return _wzdluz(u, g)
    return []


def _narysowane(v):
    if 'RTOsie' not in v.PropertiesList:
        v.addProperty('App::PropertyStringList', 'RTOsie', 'Rysunek techniczny', 'Osie dodane przez dodatek')
        v.setEditorMode('RTOsie', 1)
    return set(v.RTOsie)


def narysuj_osie(page, widoki, cechy):
    """Dodaje brakujące osie w rzutach arkusza; zwraca liczbę narysowanych osi."""
    from rt_izometria import pomocnicza
    grupy = grupy_osi(cechy)
    razem = 0
    for v in widoki:
        if pomocnicza(v) or v.isDerivedFrom('TechDraw::DrawViewDetail'):
            continue
        try:
            u = Uklad(v)
        except (ValueError, RuntimeError, AttributeError):
            continue
        byly = _narysowane(v)
        nowe = []
        for g in grupy:
            if g.klucz() in byly:
                continue
            odcinki = odcinki_osi(v, u, g)
            if odcinki:
                linie_kosmetyczne(v, odcinki, GRUBOSC_OSI, STYL_OSI)
                nowe.append(g.klucz())
        if nowe:
            v.RTOsie = sorted(byly | set(nowe))
            razem += len(nowe)
    return razem


def osie_arkuszy(strony, obs, rozpoznania):
    """Osie dla każdej bryły źródłowej na arkuszach, które ją pokazują."""
    from rt_bryla import ten_sam
    from rt_wskaznik import widoki_strony
    uwagi = []
    for src, r in zip(obs, rozpoznania):
        for page in strony:
            widoki = [v for v in widoki_strony(page)
                      if any(ten_sam(o, src) for o in (getattr(v, 'Source', ()) or ()))]
            if not widoki:
                continue
            doc = page.Document
            doc.openTransaction('Osie otworów')
            try:
                n = narysuj_osie(page, widoki, r.cechy)
                doc.commitTransaction()
            except Exception as e:
                doc.abortTransaction()
                uwagi.append(f'{page.Label}: osie pominięte ({type(e).__name__}: {e}).')
                continue
            if n:
                uwagi.append(f'{page.Label}: osie symetrii i otworów — {n}.')
    return uwagi
