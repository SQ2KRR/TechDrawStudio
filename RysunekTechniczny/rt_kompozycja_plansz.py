"""Kompozycja figur plansz epoki: rzeczywiste obwiednie, papier w mm.

Rzuty prostokątne i przekroje mają wspólną skalę (zachowują się jak rzuty
tej samej części). Izometria i szczegół mogą być większe — tak jak figura
perspektywiczna na arkuszu patentowym — ale najwyżej `maks_glownej` razy.
"""
from dataclasses import dataclass
from itertools import combinations
from math import isfinite

LIMIT_KOMBINACJI = 4000


@dataclass(frozen=True)
class Pole:
    indeks: int
    cx: float  # środek figury na papierze
    cy: float
    skala: float  # mm papieru na mm modelu
    w: float  # wymiary figury na papierze
    h: float


def _podzialy(n, maks_rzedow=4):
    """Wszystkie podziały ciągu n figur na kolejne rzędy (kolejność zachowana)."""
    wynik = []
    for r in range(1, min(n, maks_rzedow) + 1):
        for ciecia in combinations(range(1, n), r - 1):
            granice = (0, *ciecia, n)
            wynik.append(tuple(granice[i + 1] - granice[i] for i in range(r)))
    return wynik


def _rzedy(rozmiary, mnozniki, obszar, odstep, margines, etykieta, maks_rzedu=1.):
    """Najlepszy układ rzędowy; zwraca (skala, pola) albo None.

    Najpierw wspólna skala s (limit szerokości i wysokości), potem rzędy
    z luzem szerokości rosną (do `maks_rzedu` razy), dopóki starcza wysokości
    — jak na arkuszach patentowych, gdzie figury mają różne skale. Wybór:
    największe zapełnienie arkusza, o ile s nie spada poniżej 88% najlepszej.
    """
    x, y, w, h = obszar
    warianty = []
    for podzial in _podzialy(len(rozmiary)):
        i = 0; rzedy = []
        for k in podzial:
            rzedy.append(tuple(range(i, i + k))); i += k
        s_w = min((w - odstep * (len(r) - 1) - 2 * margines * len(r)) /
                  max(1e-9, sum(rozmiary[j][0] * mnozniki[j] for j in r)) for r in rzedy)
        s_h = (h - odstep * (len(rzedy) - 1) - len(rzedy) * (2 * margines + etykieta)) / \
            max(1e-9, sum(max(rozmiary[j][1] * mnozniki[j] for j in r) for r in rzedy))
        s = min(s_w, s_h)
        if not isfinite(s) or s <= 0:
            continue
        szer_s = [sum(rozmiary[j][0] * mnozniki[j] * s for j in r) for r in rzedy]
        cel = [max(1., min(maks_rzedu, (w - odstep * (len(r) - 1) - 2 * margines * len(r)) / max(1e-9, sz)))
               for r, sz in zip(rzedy, szer_s)]
        def wysokosc(tt):
            return sum(max(rozmiary[j][1] * mnozniki[j] * s * (1 + tt * (c - 1)) for j in r) + 2 * margines + etykieta
                       for r, c in zip(rzedy, cel)) + odstep * (len(rzedy) - 1)
        tt = 1.
        if wysokosc(1.) > h:
            lo, hi = 0., 1.
            for _ in range(30):
                mid = (lo + hi) / 2
                if wysokosc(mid) <= h: lo = mid
                else: hi = mid
            tt = lo
        fr = [1 + tt * (c - 1) for c in cel]
        pole = sum(rozmiary[j][0] * rozmiary[j][1] * (mnozniki[j] * s * f) ** 2 for r, f in zip(rzedy, fr) for j in r)
        warianty.append((s, pole, rzedy, fr))
    if not warianty:
        return None
    s_max = max(v[0] for v in warianty)
    s, _, rzedy, fr = max((v for v in warianty if v[0] >= .88 * s_max), key=lambda v: v[1])
    wys = [max(rozmiary[j][1] * mnozniki[j] * s * f for j in r) + 2 * margines + etykieta for r, f in zip(rzedy, fr)]
    luz = max(0., h - sum(wys) - odstep * (len(rzedy) - 1))
    # Wolne miejsce rozdzielamy równo między rzędy i brzegi — arkusz bez „dziury” u dołu.
    dodatek = luz / (len(rzedy) + 1)
    yy = y + dodatek; pola = []
    for r, hr, f in zip(rzedy, wys, fr):
        szer = [rozmiary[j][0] * mnozniki[j] * s * f + 2 * margines for j in r]
        luz_x = max(0., w - sum(szer) - odstep * (len(r) - 1))
        dx = luz_x / (len(r) + 1); xx = x + dx
        for j, sz in zip(r, szer):
            fw, fh = rozmiary[j][0] * mnozniki[j] * s * f, rozmiary[j][1] * mnozniki[j] * s * f
            pola.append(Pole(j, xx + sz / 2, yy + etykieta + margines + (hr - etykieta - 2 * margines) / 2,
                             s * mnozniki[j] * f, fw, fh))
            xx += sz + odstep + dx
        yy += hr + odstep + dodatek
    pola.sort(key=lambda p: p.indeks)
    return s, tuple(pola)


def kompozycja(rozmiary, role, obszar, *, odstep=8., margines=4., etykieta=8., maks_glownej=1.45,
               glowna_preferowana=('izometria',), maks_rzedu=1.35):
    """Zwraca pola figur. rozmiary: (szer, wys) w mm modelu, role: rzut/izometria/przekroj/szczegol."""
    n = len(rozmiary)
    if not 1 <= n <= 12 or len(role) != n:
        raise ValueError('Plansza obsługuje od 1 do 12 figur.')
    if any(len(r) != 2 or not all(isfinite(a) and a > 0 for a in r) for r in rozmiary):
        raise ValueError('Nieprawidłowa obwiednia figury.')
    glowna = next((i for i, r in enumerate(role) if r in glowna_preferowana), None)
    warianty = []
    stopnie = (1.,) if glowna is None else tuple(1. + (maks_glownej - 1.) * i / 5 for i in range(6))
    for m in stopnie:
        mn = [m if i == glowna else 1. for i in range(n)]
        w = _rzedy(rozmiary, mn, obszar, odstep, margines, etykieta, maks_rzedu)
        if w is None:
            continue
        s, pola = w
        # Miara: zapełnienie arkusza; rzuty nie mogą stracić więcej niż 15% skali.
        pole = sum(p.w * p.h for p in pola)
        warianty.append((s, pole, pola, m))
    if not warianty:
        raise ValueError('Za mało miejsca na figury; wybierz większy arkusz lub mniej figur.')
    s_max = max(v[0] for v in warianty)
    dobre = [v for v in warianty if v[0] >= .85 * s_max]
    return max(dobre, key=lambda v: v[1])[2]


def kompozycja_studium(rozmiary, role, obszar, *, odstep=10., margines=6., udzial=.58):
    """Leonardo: jedna duża figura główna i mniejsze studia w wolnych miejscach.

    Zwraca (pola, wolne_prostokaty). Wolne prostokąty służą notatkom
    i konstrukcjom — nie zapełniamy arkusza równą siatką.
    """
    n = len(rozmiary)
    x, y, w, h = obszar
    glowna = next((i for i, r in enumerate(role) if r == 'izometria'),
                  max(range(n), key=lambda i: rozmiary[i][0] * rozmiary[i][1]))
    gw, gh = rozmiary[glowna]
    # Figura główna zajmuje część arkusza, przesunięta w lewo i w górę (jak w kodeksach).
    s_g = min(w * udzial / gw, h * (udzial + .18) / gh)
    if n == 1:
        s_g = min(w * .78 / gw, h * .78 / gh)
    fw, fh = gw * s_g, gh * s_g
    zajete = []
    cx = x + margines + fw / 2 + (w - fw - 2 * margines) * (.22 if n > 1 else .5)
    cy = y + margines + fh / 2 + (h - fh - 2 * margines) * (.30 if n > 1 else .45)
    pola = {glowna: Pole(glowna, cx, cy, s_g, fw, fh)}
    zajete.append((cx - fw / 2 - margines, cy - fh / 2 - margines, cx + fw / 2 + margines, cy + fh / 2 + margines))
    pozostale = [i for i in range(n) if i != glowna]
    if pozostale:
        # Wspólna mniejsza skala studiów: dobieramy malejąco, aż wszystkie się zmieszczą.
        s = min(s_g * .62, *(min(w * .30 / rozmiary[i][0], h * .28 / rozmiary[i][1]) for i in pozostale))
        while s > s_g * .12:
            proba = _umiesc(pozostale, rozmiary, s, obszar, zajete, margines, odstep)
            if proba is not None:
                for i, (ux, uy) in proba.items():
                    pola[i] = Pole(i, ux, uy, s, rozmiary[i][0] * s, rozmiary[i][1] * s)
                break
            s *= .9
        else:
            raise ValueError('Za mało miejsca na studia; wybierz A3 lub mniej figur.')
    wszystkie = tuple(pola[i] for i in range(n))
    zajete = [(p.cx - p.w / 2 - margines, p.cy - p.h / 2 - margines, p.cx + p.w / 2 + margines,
               p.cy + p.h / 2 + margines) for p in wszystkie]
    return wszystkie, wolne_prostokaty(obszar, zajete)


def _umiesc(indeksy, rozmiary, s, obszar, zajete, margines, odstep):
    """Zachłanne rozmieszczenie na siatce 2 mm; najbliżej figury głównej, bez nakładania."""
    x, y, w, h = obszar
    zajete = list(zajete); wynik = {}
    gx = (zajete[0][0] + zajete[0][2]) / 2; gy = (zajete[0][1] + zajete[0][3]) / 2
    for i in sorted(indeksy, key=lambda k: -rozmiary[k][0] * rozmiary[k][1]):
        fw, fh = rozmiary[i][0] * s + 2 * margines, rozmiary[i][1] * s + 2 * margines
        najlepszy = None
        yy = y
        while yy + fh <= y + h + 1e-9:
            xx = x
            while xx + fw <= x + w + 1e-9:
                r = (xx, yy, xx + fw, yy + fh)
                if not any(r[0] < z[2] + odstep and z[0] < r[2] + odstep and r[1] < z[3] + odstep and z[1] < r[3] + odstep
                           for z in zajete):
                    # Bliżej figury głównej, ale z preferencją dla prawej i dolnej strony.
                    d = ((xx + fw / 2 - gx) ** 2 + (yy + fh / 2 - gy) ** 2) ** .5
                    if najlepszy is None or d < najlepszy[0]:
                        najlepszy = (d, xx, yy)
                xx += 2.
            yy += 2.
        if najlepszy is None:
            return None
        _, xx, yy = najlepszy
        zajete.append((xx, yy, xx + fw, yy + fh))
        wynik[i] = (xx + fw / 2, yy + fh / 2)
    return wynik


def wolne_prostokaty(obszar, zajete, minimum=(34., 12.), krok=2.):
    """Duże wolne prostokąty (zachłannie, malejąco wg pola) — miejsca na notatki."""
    x, y, w, h = obszar
    nx, ny = int(w // krok), int(h // krok)
    wolne = [[True] * nx for _ in range(ny)]
    for a, b, c, d in zajete:
        for j in range(max(0, int((b - y) // krok)), min(ny, int((d - y) // krok) + 1)):
            for i in range(max(0, int((a - x) // krok)), min(nx, int((c - x) // krok) + 1)):
                wolne[j][i] = False
    wynik = []
    for _ in range(24):
        # Największy prostokąt w macierzy binarnej (histogramy wierszy).
        najlepszy = None; wysok = [0] * nx
        for j in range(ny):
            for i in range(nx):
                wysok[i] = wysok[i] + 1 if wolne[j][i] else 0
            stos = []
            for i in range(nx + 1):
                hh = wysok[i] if i < nx else 0
                start = i
                while stos and stos[-1][1] >= hh:
                    start, hs = stos.pop()
                    pole = hs * (i - start)
                    if najlepszy is None or pole > najlepszy[0]:
                        najlepszy = (pole, start, j - hs + 1, i - start, hs)
                stos.append((start, hh))
        if najlepszy is None:
            break
        _, i0, j0, wi, hj = najlepszy
        if wi * hj * krok * krok < minimum[0] * minimum[1]:
            break
        # Wąski pas (np. przy brzegu) odrzucamy, ale szukamy dalej innych pól.
        if wi * krok >= minimum[0] and hj * krok >= minimum[1]:
            wynik.append((x + i0 * krok, y + j0 * krok, wi * krok, hj * krok))
            if len(wynik) >= 6:
                break
        for j in range(j0, j0 + hj):
            for i in range(i0, i0 + wi):
                wolne[j][i] = False
    return tuple(wynik)
