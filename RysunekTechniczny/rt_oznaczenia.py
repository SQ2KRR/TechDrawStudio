"""Zwarte propozycje opisu cech, bez zamiany pomiaru na tekst dowolny.
Wartości w mm i stopniach; brak deklaracji normatywnej lub technologicznej.
"""
from math import atan2, degrees, isfinite, isclose

TOL = 1e-6


def _dodatnia(v):
    try:
        return type(v) in (float, int) and isfinite(v) and v > 0
    except OverflowError:
        return False


def liczba(v):
    if not _dodatnia(v):
        raise ValueError('Nieprawidłowa wielkość geometryczna.')
    tekst = f'{v:.9g}'
    # Przy większych liczbach dziewięć cyfr znaczących może zgubić wymiar.
    if abs(float(tekst)-v)>TOL:
        tekst = repr(float(v))
    return tekst.replace('.', ',')


def faza(a, b):
    """Opis symetrycznej fazy 45° lub dwóch niezależnych składowych.
    Dla fazy niesymetrycznej nie sugerujemy, względem której ściany jest kąt.
    """
    aa, bb = liczba(a), liczba(b)
    kat = degrees(atan2(b, a))
    if isclose(a, b, abs_tol=TOL, rel_tol=0) and abs(kat-45) <= TOL:
        return f'{aa} × 45°'
    return f'{aa} × {bb} mm (składowe prostopadłe)'


def profil(p):
    if p.rodzaj == 'faza_obrotowa_zewnetrzna':
        if (len(p.srednice) != 2 or not all(_dodatnia(v) for v in p.srednice)
                or not _dodatnia(p.dlugosc) or not _dodatnia(p.kat) or p.kat >= 90):
            raise ValueError('Niepełny profil fazy.')
        a, b = p.dlugosc, abs(p.srednice[1]-p.srednice[0])/2
        opis = faza(a, b)
        if not isclose(degrees(atan2(b, a)), p.kat, abs_tol=TOL, rel_tol=0):
            raise ValueError('Niespójny kąt profilu fazy.')
        return opis
    if p.rodzaj == 'poglebienie_stozkowe':
        if (len(p.srednice) != 2 or not all(_dodatnia(v) for v in p.srednice)
                or not _dodatnia(p.dlugosc) or not _dodatnia(p.kat) or p.kat >= 90
                or p.srednice[0] == p.srednice[1]):
            raise ValueError('Niepełny profil pogłębienia.')
        a,b = sorted(p.srednice)
        if not isclose(degrees(atan2((b-a)/2,p.dlugosc)),p.kat,abs_tol=TOL,rel_tol=0):
            raise ValueError('Niespójny kąt pogłębienia.')
        return f'Ø{liczba(b)} × {liczba(2*p.kat)}°; otwór Ø{liczba(a)}'
    return None


def przejscie(p):
    if p.rodzaj == 'faza_plaska':
        return faza(*p.wartosci)
    return None


def grupa(r):
    n = len(r.otwory)
    if n < 3 or len(set(r.otwory)) != n:
        raise ValueError('Niepełna grupa otworów.')
    poczatek = f'{n} × Ø{liczba(r.srednica_otworu)}'
    if r.rodzaj == 'kolowy':
        if not _dodatnia(r.podzialka) or r.srednica_otworu >= r.podzialka:
            raise ValueError('Nieprawidłowa średnica rozstawu.')
        return f'{poczatek}; PCD Ø{liczba(r.podzialka)}; równomiernie co {liczba(360/n)}°'
    if r.rodzaj == 'prostokatny':
        if n != 4 or not _dodatnia(r.podzialka) or not _dodatnia(r.podzialka2):
            raise ValueError('Nieprawidłowy rozstaw prostokątny.')
        return f'{poczatek}; rozstaw {liczba(r.podzialka)} × {liczba(r.podzialka2)} mm'
    if r.rodzaj == 'liniowy':
        if not _dodatnia(r.podzialka):
            raise ValueError('Nieprawidłowy rozstaw liniowy.')
        return f'{poczatek}; {n-1} × {liczba(r.podzialka)} mm między osiami; rozpiętość {liczba((n-1)*r.podzialka)} mm'
    raise ValueError('Nieobsługiwany rozstaw.')
