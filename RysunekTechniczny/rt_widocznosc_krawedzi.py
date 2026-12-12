"""Zachowawcza identyfikacja indeksów widocznych krawędzi TechDraw."""
from math import dist, isfinite


def zgodny_odcinek(a, b):
    """Kierunek parametryzacji nie zmienia tożsamości odcinka."""
    try:
        p, q = a['konce']; r, s = b['konce']
        if any(len(x) != 2 or not all(isfinite(t) for t in x) for x in (p,q,r,s)):
            return False
        if min(dist(p,q),dist(r,s)) <= 1e-8:
            return False
        return min(max(dist(p,r),dist(q,s)),max(dist(p,s),dist(q,r))) < 1e-4
    except (KeyError, TypeError, ValueError):
        return False


def indeksy_widoczne(natywne, widoczne, ukryte, zgodnosc, *, kolejnosc=False):
    """Zwraca indeksy, nie zmienia kształtów i nie scala różnych krawędzi.

    kolejnosc=True wyłącznie po sprawdzeniu wersji i braku krawędzi kosmetycznych.
    Brak listy ukrytych (None) oznacza brak podstaw do rozstrzygnięcia.
    """
    n, w = list(natywne), list(widoczne)
    if ukryte is None:
        return ()
    u = list(ukryte)
    if len({a['indeks'] for a in n}) != len(n):
        return ()
    if (kolejnosc and len(n) == len(w) + len(u) and
            all(zgodnosc(a, b) for a, b in zip(n, w + u))):
        return tuple(a['indeks'] for a in n[:len(w)])
    # Dla nieznanych wersji/niezgodnego porządku dopuszczamy wyłącznie
    # pojedynczy indeks odpowiadający jednej widocznej krawędzi bez konkurencji.
    # Ograniczenie kosztu analizy dla bardzo złożonego widoku.
    if len(n) * (len(n) + len(w) + len(u)) > 2_000_000:
        return ()
    return tuple(a['indeks'] for a in n
                 if sum(zgodnosc(a, b) for b in n) == 1
                 and sum(zgodnosc(a, b) for b in w) == 1
                 and not any(zgodnosc(a, b) for b in u))

def odfiltruj_kosmetyke(natywne, widoczne, dodatkowe, zgodnosc):
    """FreeCAD 1.1.3 dopisuje potwierdzone krawędzie kosmetyczne na końcu.

    Zachowaj kontrakt wyłącznie po sprawdzeniu obu sekwencji. None oznacza
    brak dowodu; wywołujący musi wtedy użyć zachowawczego dopasowania.
    """
    n, w, d = list(natywne), list(widoczne), list(dodatkowe)
    if not d:
        return w
    if len(d) > len(w) or (n and n[-1]['indeks'] >= d[0]['indeks']):
        return None
    if any(a['indeks'] >= b['indeks'] for a,b in zip(d,d[1:])):
        return None
    if not all(zgodnosc(a,b) for a,b in zip(d,w[-len(d):])):
        return None
    return w[:-len(d)]
