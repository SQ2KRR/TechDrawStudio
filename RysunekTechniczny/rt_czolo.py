"""Strona „czoła” bryły dla widoku poglądowego (izometrii) plansz, plakatu i arkusza.

Widok poglądowy ma pokazywać przód części, a nie jej spód lub wnętrze: pokrętło
od strony wskaźnika, a nie od kieszeni. Kierunek rzutu głównego bywa wzięty z
kamery 3D, więc sam w sobie tego nie gwarantuje. Dla każdej z trzech osi rzutu
porównujemy pole przekroju materiału tuż pod oboma końcami bryły. Koniec
zamknięty (więcej materiału) jest czołem; koniec z wybraniem lub kieszenią —
tyłem. Przy podobnych polach zostaje układ domyślny (przód, lewo, góra).
"""
from math import sqrt

PROG = 1.15          # ile razy więcej materiału musi mieć czoło
GLEBOKOSC = (.03, .09)  # warstwa pomiaru: od 3% do 9% długości od końca


def _v(p):
    return (float(p[0]), float(p[1]), float(p[2]))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(v):
    d = sqrt(_dot(v, v))
    return tuple(a / d for a in v)


def pole_warstwy(ksztalty, w, od, do):
    """Średnie pole przekroju materiału w warstwie od–do (mm wzdłuż w)."""
    import FreeCAD as App
    import Part
    gr = od - do if od > do else do - od
    if gr <= 1e-6:
        return 0.
    poczatek = min(od, do)
    pole = 0.
    for k in ksztalty:
        bb = k.BoundBox
        r = bb.DiagonalLength + 1
        c = App.Vector(bb.Center)
        # Walec-plaster prostopadły do w, wycentrowany na bryle.
        przes = poczatek - _dot(_v(c), w)
        baza = c + App.Vector(*w) * przes
        plaster = Part.makeCylinder(r, gr, baza, App.Vector(*w))
        try:
            pole += k.common(plaster).Volume / gr
        except Exception:
            return None
    return pole


def zakres(ksztalty, w):
    """Zakres bryły wzdłuż w. Wierzchołki nie wystarczą: walec ma szew tylko po jednej stronie."""
    import FreeCAD as App
    obrot = App.Rotation(App.Vector(*w), App.Vector(0, 0, 1))
    m = App.Placement(App.Vector(), obrot).toMatrix()
    lo, hi = [], []
    for k in ksztalty:
        if k.isNull():
            continue
        kopia = k.transformed(m)
        try:
            bb = kopia.optimalBoundingBox(False, False)
        except (AttributeError, TypeError, RuntimeError):
            bb = kopia.BoundBox
        lo.append(bb.ZMin); hi.append(bb.ZMax)
    if not lo:
        raise ValueError('Brak geometrii.')
    return min(lo), max(hi)


def strona(ksztalty, w):
    """+1: czoło po stronie +w, -1: po stronie -w, 0: nierozstrzygnięte."""
    t0, t1 = zakres(ksztalty, w)
    dl = t1 - t0
    if dl <= 1e-3:
        return 0
    a, b = GLEBOKOSC
    plus = pole_warstwy(ksztalty, w, t1 - dl * a, t1 - dl * b)
    minus = pole_warstwy(ksztalty, w, t0 + dl * a, t0 + dl * b)
    if plus is None or minus is None or max(plus, minus) <= 1e-9:
        return 0
    # Koniec musi być „czołem”, a nie zaokrąglonym bokiem: przy walcu oglądanym
    # z boku przy krawędzi zostaje wąski pasek materiału i mały otwór zmienia
    # jego pole o kilkadziesiąt procent. Porównujemy z przekrojem w połowie.
    srodek = pole_warstwy(ksztalty, w, t0 + dl * .45, t0 + dl * .55)
    if srodek is None or max(plus, minus) < .6 * srodek:
        return 0
    if plus >= minus * PROG:
        return 1
    if minus >= plus * PROG:
        return -1
    return 0


def osie_izometrii_czola(ksztalty, n, x):
    """Kierunek i oś pozioma izometrii pokazującej czoło bryły.

    Domyślnie (jak rt_izometria.osie_izometrii): przód (+n), lewo (−x), góra (+y).
    Znak każdej składowej odwracamy, gdy czoło leży po przeciwnej stronie.
    """
    from rt_izometria import osie_izometrii
    n = _norm(_v(n))
    x = _norm(_v(x))
    y = _cross(n, x)
    znaki = []
    for w, domyslny in ((n, 1), (x, -1), (y, 1)):
        s = strona(ksztalty, w)
        # Każda oś rzutu może nieść czoło: oś pokrętła bywa pozioma w rzucie głównym.
        znaki.append(domyslny if s == 0 else s)
    a, b, c = znaki
    if (a, b, c) == (1, -1, 1):
        return osie_izometrii(n, x)
    ni = _norm(tuple(a * p + b * q + c * r for p, q, r in zip(n, x, y)))
    xi = _norm(tuple(a * p - b * q for p, q in zip(n, x)))
    # Obraz nie może stanąć „do góry nogami” względem rzutu głównego.
    gora = _cross(ni, xi)
    if _dot(gora, y) < 0:
        xi = tuple(-v for v in xi)
    return ni, xi
