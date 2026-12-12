"""Identyfikacja indeksów widocznych łuków z uporządkowanych list TechDraw.

Kontrakt FreeCAD 1.1.3: GeometryObject::makeTDGeometry dodaje najpierw
widoczne klasy HLR, następnie ukryte. Wszystkie trzy metody pobierania
krawędzi korzystają z tej samej kolejności getEdgeGeometry.
"""
from math import dist, isfinite


def zgodny_luk(a, b):
    """Wartości w mm modelu, kąty w stopniach, oś Y w górę."""
    try:
        pola = (*a['srodek'], *b['srodek'], a['promien'], b['promien'],
                a['poczatek'], b['poczatek'], a['rozpietosc'], b['rozpietosc'])
        if not all(isfinite(x) for x in pola):
            return False
        if min(a['promien'], b['promien'], a['rozpietosc'], b['rozpietosc']) <= 0:
            return False
        if max(a['rozpietosc'], b['rozpietosc']) > 360.001:
            return False
        if (dist(a['srodek'], b['srodek']) > 1e-4 or
                abs(a['promien'] - b['promien']) > 1e-4 or
                abs(a['rozpietosc'] - b['rozpietosc']) >= .01):
            return False
        return (min(a['rozpietosc'], b['rozpietosc']) > 359.9 or
                abs((a['poczatek'] - b['poczatek'] + 180) % 360 - 180) < .01)
    except (KeyError, TypeError, ValueError):
        return False


def indeksy_widoczne(natywne, widoczne, ukryte, *, kolejnosc=False):
    from rt_widocznosc_krawedzi import indeksy_widoczne as wybierz
    return wybierz(natywne,widoczne,ukryte,zgodny_luk,kolejnosc=kolejnosc)
