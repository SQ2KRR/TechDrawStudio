"""Tania preselekcja kierunków, bez HLR i bez modyfikowania modelu.
Inspiracja: free-drawing, builder.choose_layout / _proj_score (MIT,
Tobias Koehler, 2026). Zob. LICENCJE_INSPIRACJI.md.
Pokrycie kierunkowe nie jest dowodem widoczności ani kompletności rysunku.
"""
from math import sqrt
from rt_geometria import skalarny
from rt_powiazania import rownolegle


def klucz_zespolu(z):
    return z.zrodlo, tuple(s.sciana for s in z.stopnie)


def pokrycie_wlotow(otwory, kierunki):
    """Zachowuje znak wlotu. Przeciwległe ślepe otwory nie są zamienne."""
    return {klucz_zespolu(z) for z in otwory
            if any(rownolegle(z.os,k) and any(skalarny(z.os,k)*w>0 for w in z.wloty)
                   for k in kierunki)}


def ekspozycja_plaszczyzn(kierunek, cechy):
    """Heurystyka free-drawing dostosowana do gotowych danych Cecha.
    Pierwiastek pola ogranicza przewagę dużych płaskich powierzchni. Nie
    używamy osi walca jako normalnej ściany; mogłoby to odwrócić ocenę.
    Wartość jest bezwymiarowa i służy wyłącznie rozstrzyganiu remisów.
    """
    w = [(sqrt(c.pole), skalarny(c.os,kierunek)) for c in cechy
         if c.rodzaj == 'plaska' and c.os and c.pole>0]
    return sum(a*b for a,b in w)/sum(a for a,_ in w) if w else 0.
