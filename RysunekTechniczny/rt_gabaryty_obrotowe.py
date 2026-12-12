"""Zastąpienie nadmiarowych gabarytów tylko potwierdzoną średnicą zewnętrzną."""
from math import isfinite
from rt_dobor_widokow import os_obrotowa
from rt_powiazania import klucz_stopnia
from rt_geometria import skalarny


def dowod_srednicy(cechy,zespoly,pojedyncza,potwierdzone):
    os=os_obrotowa(cechy,pojedyncza)
    if os is None: return None
    zew=[(s.promien,('srednica',klucz_stopnia(z,s))) for z in zespoly if z.rodzaj=='profil_zewnetrzny' for s in z.stopnie]
    if not zew: return None
    r=max(c[0] for c in zew)
    if not isfinite(r) or r<=0 or abs(r-max(c.promien for c in cechy if c.rodzaj=="walcowa" and c.strona=="zewnetrzna"))>1e-9: return None
    maks={k for q,k in zew if abs(q-r)<=1e-9}
    # Każdy maksymalny stopień musi być potwierdzony, nie dowolna równa średnica.
    if not maks or not all(k in potwierdzone and abs(potwierdzone[k]-2*r)<=1e-6 for k in maks): return None
    return os,2*r,frozenset(maks)


def zbedny_gabaryt(dowod,kierunek,wartosc):
    if dowod is None or not isfinite(wartosc): return False
    os,d,_=dowod
    return abs(skalarny(os,kierunek))<=1e-7 and abs(wartosc-d)<=1e-6


def srednice_zewnetrzne(zespoly, potwierdzone):
    """Potwierdzone średnice zewnętrzne: (oś, punkt osi, średnica) — bez wymogu bryły obrotowej."""
    wynik = []
    for z in zespoly:
        if z.strona != 'zewnetrzna' or z.rodzaj not in ('profil_zewnetrzny', 'srednica_przycieta') or not z.os:
            continue
        for s in z.stopnie:
            k = ('srednica', klucz_stopnia(z, s))
            if k in potwierdzone and abs(potwierdzone[k] - 2 * s.promien) <= 1e-6:
                wynik.append((tuple(z.os), tuple(z.punkt_osi), 2 * s.promien))
    return tuple(sorted(set(wynik)))


def gabaryt_srednicy(srednice, kierunek, wartosc, zakres):
    """Gabaryt prostopadły do osi walca i równy jego średnicy, gdy to ten walec wyznacza
    oba skrajne położenia bryły (zakres = rzut bryły na kierunek). Wtedy Ø już go podaje.
    Sama równość wartości nie wystarcza: blok 24 mm z czopem Ø24 zachowuje swój gabaryt.
    """
    lo, hi = zakres
    if not isfinite(wartosc):
        return False
    for os, p, d in srednice:
        if abs(skalarny(os, kierunek)) > 1e-7 or abs(wartosc - d) > 1e-6:
            continue
        c = skalarny(p, kierunek)
        if abs(c - d / 2 - lo) <= 1e-6 and abs(c + d / 2 - hi) <= 1e-6:
            return True
    return False

