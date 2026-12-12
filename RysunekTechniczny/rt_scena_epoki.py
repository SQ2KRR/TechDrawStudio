"""Scena figury planszy epoki: bufor widoczności ścian, linie cienia i kreski formy.

Moduł nie zależy od FreeCAD. Współrzędne wejściowe: mm modelu w osiach rzutu
(X w prawo, Y w górę, Z do obserwatora). Wynik: mm papieru, Y w dół.
Dane geometryczne przygotowuje adapter (rt_scena_cad), a styl decyduje tylko
o tym, jak te same dane zostaną narysowane. Nie dorysowujemy krawędzi, których
nie ma w HLR, ani cieni bez zgodnej z rzutem siatki ścian.
"""
from dataclasses import dataclass, field
from math import atan2, ceil, cos, floor, hypot, isfinite, pi, sin, sqrt

try:  # FreeCAD dostarcza numpy; bez niego działamy wolniej, w mniejszej rozdzielczości.
    import numpy as np
except ImportError:  # pragma: no cover - ścieżka awaryjna
    np = None

# Światło z lewej, z góry i z przodu — konwencja rysunku patentowego XIX w.
SWIATLO = (-1 / sqrt(3), 1 / sqrt(3), 1 / sqrt(3))
# Kierunek padania cienia na papierze (w dół i w prawo), Y w górę.
CIEN_2D = (1 / sqrt(2), -1 / sqrt(2))
NAJJASNIEJ = 0.82  # n·L w refleksie walca; normalizacja ciemności do [0, 1]
LIMIT_PIKSELI = 1_400_000


@dataclass(frozen=True)
class Sciana:
    """Opis analityczny ściany w osiach rzutu. Tworzące są gotowe z adaptera."""
    id: int
    rodzaj: str  # plaszczyzna, walec, stozek, kula, torus, inna
    normalna: tuple | None = None  # tylko płaszczyzna: stała normalna
    tworzace: tuple = ()  # (u, P0, P1, normalna) — proste leżące na ścianie
    cecha: int | None = None  # grupa ścian jednej cechy (np. otwór, czop)
    bryla: int = 0
    kierunek: tuple | None = None  # kierunek kreskowania płaszczyzny (2D, jednostkowy)
    cieta: bool = False  # rzeczywista powierzchnia cięcia przestrzennego


@dataclass(frozen=True)
class Cecha:
    id: int
    opis: str  # krótki, rzeczywisty opis: „otwór Ø12”, „walec Ø40”
    waga: float  # pole powierzchni — o kolejności liter decyduje wielkość


@dataclass
class Figura:
    nazwa: str
    rola: str  # rzut, izometria, przekroj, szczegol
    kreski: tuple  # linie łamane 2D (mm modelu)
    klasy: tuple  # zarys, krawedz, gladka — dla każdej kreski
    ukryte: tuple = ()
    przekroj: tuple = ()  # trójkąty 2D pola przekroju
    przekroj_bryly: tuple = ()  # indeks bryły dla każdego trójkąta przekroju
    siatka: tuple = ()  # (id_sciany, trójkąty 3D) w osiach rzutu
    sciany: dict = field(default_factory=dict)
    cechy: dict = field(default_factory=dict)
    osie: tuple = ()  # osie walców w rzucie: odcinki 2D (konstrukcja, nie geometria)
    zrodlo: tuple | None = None
    kierunek: tuple | None = None  # kierunek widoku w układzie modelu

    uwagi: tuple = ()  # diagnostyka teselacji, niezależna od konturów

    sciany_zrodla: dict = field(default_factory=dict)  # id siatki → (źródło, indeks ściany)

    def granice(self):
        punkty = [p for k in self.kreski for p in k]
        if not punkty:
            raise ValueError('Figura bez geometrii: ' + self.nazwa)
        xs = [p[0] for p in punkty]; ys = [p[1] for p in punkty]
        return min(xs), max(xs), min(ys), max(ys)


def ciemnosc(n):
    """0 — pełne światło, 1 — najciemniej. Ściana zwrócona do widza ≈ 0,15."""
    jas = n[0] * SWIATLO[0] + n[1] * SWIATLO[1] + n[2] * SWIATLO[2]
    return max(0., min(1., (NAJJASNIEJ - jas) / (NAJJASNIEJ + .82)))


class Mapa:
    """Przekształcenie mm modelu (Y w górę) → mm papieru (Y w dół)."""

    def __init__(self, cx_model, cy_model, skala, cx_papier, cy_papier):
        self.cx, self.cy, self.s = cx_model, cy_model, skala
        self.px, self.py = cx_papier, cy_papier

    def __call__(self, p):
        return (self.px + (p[0] - self.cx) * self.s, self.py - (p[1] - self.cy) * self.s)

    def linia(self, k):
        return tuple(self(p) for p in k)


class Bufor:
    """Bufor głębokości z identyfikatorem ściany, w pikselach papieru.

    Rozdzielczość jest dobrana do papieru (nie do modelu), więc jakość kresek
    nie zależy od rozmiaru detalu. Piksel tła ma id -1.
    """

    def __init__(self, figura, mapa, gestosc_px_mm=6.0, zapas_mm=2.0, anuluj=None):
        x0, x1, y0, y1 = figura.granice()
        a = mapa((x0, y1)); b = mapa((x1, y0))
        self.ox = a[0] - zapas_mm; self.oy = a[1] - zapas_mm
        w = b[0] - a[0] + 2 * zapas_mm; h = b[1] - a[1] + 2 * zapas_mm
        k = gestosc_px_mm
        if np is None:
            k = min(k, 2.5)
        while ceil(w * k) * ceil(h * k) > LIMIT_PIKSELI and k > 1.:
            k *= .85
        self.k = k
        self.nx = max(4, ceil(w * k)); self.ny = max(4, ceil(h * k))
        self.mapa = mapa
        self._anuluj=anuluj
        self._rasteryzuj(figura)

    # Współrzędne: papier (mm) ↔ piksel
    def na_piksel(self, x, y):
        return (x - self.ox) * self.k, (y - self.oy) * self.k

    def z_piksela(self, i, j):
        return self.ox + (i + .5) / self.k, self.oy + (j + .5) / self.k

    def sprawdz_anulowanie(self):
        if self._anuluj is not None and self._anuluj.is_set(): raise InterruptedError('Anulowano obliczanie widoczności.')

    def _rasteryzuj(self, figura):
        s = self.mapa.s; m = self.mapa
        trojkaty = []
        for id_sc, tr in figura.siatka:
            for t in tr:
                if len(trojkaty)%32==0: self.sprawdz_anulowanie()
                pp = []
                for x, y, z in t:
                    u, v = m((x, y)); i, j = self.na_piksel(u, v)
                    pp.append((i, j, z * s))
                trojkaty.append((id_sc, pp))
        if np is not None:
            self._np(trojkaty)
        else:
            self._python(trojkaty)

    def _np(self, trojkaty):
        nx, ny = self.nx, self.ny
        glebia = np.full((ny, nx), -np.inf, dtype=np.float64)
        ident = np.full((ny, nx), -1, dtype=np.int32)
        for nr,(id_sc, ((ax, ay, az), (bx, by, bz), (cx, cy, cz))) in enumerate(trojkaty):
            if nr%32==0: self.sprawdz_anulowanie()
            pole = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if abs(pole) < 1e-12:
                continue
            i0 = max(0, int(floor(min(ax, bx, cx)))); i1 = min(nx - 1, int(ceil(max(ax, bx, cx))))
            j0 = max(0, int(floor(min(ay, by, cy)))); j1 = min(ny - 1, int(ceil(max(ay, by, cy))))
            if i1 < i0 or j1 < j0:
                continue
            xs = np.arange(i0, i1 + 1) + .5; ys = np.arange(j0, j1 + 1) + .5
            X, Y = np.meshgrid(xs, ys)
            w0 = ((bx - X) * (cy - Y) - (by - Y) * (cx - X)) / pole
            w1 = ((cx - X) * (ay - Y) - (cy - Y) * (ax - X)) / pole
            w2 = 1. - w0 - w1
            e = -1e-9
            wew = (w0 >= e) & (w1 >= e) & (w2 >= e)
            if not wew.any():
                continue
            z = w0 * az + w1 * bz + w2 * cz
            okno = glebia[j0:j1 + 1, i0:i1 + 1]
            lepsze = wew & (z > okno + 1e-9)
            okno[lepsze] = z[lepsze]
            ident[j0:j1 + 1, i0:i1 + 1][lepsze] = id_sc
        self.glebia = glebia; self.ident = ident

    def _python(self, trojkaty):
        nx, ny = self.nx, self.ny
        glebia = [[float('-inf')] * nx for _ in range(ny)]
        ident = [[-1] * nx for _ in range(ny)]
        for nr,(id_sc, ((ax, ay, az), (bx, by, bz), (cx, cy, cz))) in enumerate(trojkaty):
            if nr%32==0: self.sprawdz_anulowanie()
            pole = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if abs(pole) < 1e-12:
                continue
            for j in range(max(0, floor(min(ay, by, cy))), min(ny - 1, ceil(max(ay, by, cy))) + 1):
                Y = j + .5
                for i in range(max(0, floor(min(ax, bx, cx))), min(nx - 1, ceil(max(ax, bx, cx))) + 1):
                    X = i + .5
                    w0 = ((bx - X) * (cy - Y) - (by - Y) * (cx - X)) / pole
                    w1 = ((cx - X) * (ay - Y) - (cy - Y) * (ax - X)) / pole
                    w2 = 1 - w0 - w1
                    if w0 < -1e-9 or w1 < -1e-9 or w2 < -1e-9:
                        continue
                    z = w0 * az + w1 * bz + w2 * cz
                    if z > glebia[j][i] + 1e-9:
                        glebia[j][i] = z; ident[j][i] = id_sc
        self.glebia = glebia; self.ident = ident

    def id_w(self, x, y):
        i, j = self.na_piksel(x, y); i = int(i); j = int(j)
        if not (0 <= i < self.nx and 0 <= j < self.ny):
            return -1
        return int(self.ident[j, i]) if np is not None else self.ident[j][i]

    def glebia_w(self, x, y):
        i, j = self.na_piksel(x, y); i = int(i); j = int(j)
        if not (0 <= i < self.nx and 0 <= j < self.ny):
            return float('-inf')
        return float(self.glebia[j, i]) if np is not None else self.glebia[j][i]

    def wnetrze(self, id_sc, x, y, promien=1):
        """Piksel i jego otoczenie należą do tej samej ściany.

        Margines jednego piksela odsuwa kreski formy od zarysu i szwów, tak jak
        robił to rytownik — kreska nie wchodzi na sąsiednią ścianę.
        """
        i, j = self.na_piksel(x, y); i = int(i); j = int(j)
        if not (promien <= i < self.nx - promien and promien <= j < self.ny - promien):
            return False
        if np is not None:
            okno = self.ident[j - promien:j + promien + 1, i - promien:i + promien + 1]
            return bool((okno == id_sc).all())
        return all(self.ident[j + b][i + a] == id_sc
                   for a in range(-promien, promien + 1) for b in range(-promien, promien + 1))

    def zajetosc(self):
        """Maska pikseli figury (do odnośników i kompozycji Leonarda)."""
        if np is not None:
            return self.ident >= 0
        return [[v >= 0 for v in w] for w in self.ident]


# ---------------------------------------------------------------- linie cienia

def _normalna_2d(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; d = hypot(dx, dy)
    if d < 1e-12:
        return None
    return (dy / d, -dx / d)  # w osiach papieru (Y w dół): obrót o +90°


def _zageszczona(k, krok):
    """Próbki co najwyżej co `krok` mm, z zachowaniem wierzchołków."""
    wynik = [k[0]]
    for a, b in zip(k, k[1:]):
        d = hypot(b[0] - a[0], b[1] - a[1]); n = max(1, ceil(d / krok))
        wynik.extend((a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in range(1, n + 1))
    return wynik


def wagi_cienia(kreska_papier, bufor, odsuniecie=.55):
    """Dla każdej próbki: (punkt, normalna na zewnątrz, waga 0..1).

    Strona „zewnętrzna” to strona dalsza od widza (tło lub głębsza ściana).
    Linia cienia jest grubsza tam, gdzie zewnętrzna strona leży w kierunku
    padania cienia — okręgi dostają klasyczny półksiężyc, a otwory linię
    cienia po stronie światła, bo cień pada do wnętrza otworu.
    """
    p = _zageszczona(kreska_papier, .35)
    if len(p) < 2:
        return []
    cien = (CIEN_2D[0], -CIEN_2D[1])  # Y w dół na papierze
    wynik = []
    for i, q in enumerate(p):
        a = p[max(0, i - 1)]; b = p[min(len(p) - 1, i + 1)]
        n = _normalna_2d(a, b)
        if n is None:
            continue
        z1 = bufor.glebia_w(q[0] + n[0] * odsuniecie, q[1] + n[1] * odsuniecie)
        z2 = bufor.glebia_w(q[0] - n[0] * odsuniecie, q[1] - n[1] * odsuniecie)
        if z1 == z2:
            # Krawędź płaskiej ściany (np. szew) — brak uskoku, brak cienia.
            wynik.append((q, n, 0.)); continue
        if z1 > z2:
            n = (-n[0], -n[1])
        uskok = abs((z1 if isfinite(z1) else -1e9) - (z2 if isfinite(z2) else -1e9))
        kier = n[0] * cien[0] + n[1] * cien[1]
        # Mały uskok (np. faza 0,2 mm) nie zasługuje na pełną linię cienia.
        sila = min(1., uskok / (bufor.mapa.s * .6 + 1e-9)) if isfinite(z1) and isfinite(z2) else 1.
        waga = max(0., min(1., (kier - .05) / .6)) * sila
        wynik.append((q, n, waga))
    return wynik


def obrys_cienia(probki, szer, dodatek):
    """Wielokąt kreski o zmiennej szerokości, pogrubionej tylko na zewnątrz.

    Wewnętrzna krawędź tuszu leży dokładnie na geometrii — tak jak przy
    pogrubianiu linii cienia grafionem po stronie zewnętrznej.
    """
    if len(probki) < 2:
        return None
    zew = []; wew = []
    # Wygładzenie wag, by półksiężyc nie miał schodków.
    w = [q[2] for q in probki]
    gl = [sum(w[max(0, i - 3):i + 4]) / len(w[max(0, i - 3):i + 4]) for i in range(len(w))]
    for (q, n, _), g in zip(probki, gl):
        e = szer / 2 + dodatek * g
        zew.append((q[0] + n[0] * e, q[1] + n[1] * e))
        wew.append((q[0] - n[0] * szer / 2, q[1] - n[1] * szer / 2))
    return zew + wew[::-1]


# ---------------------------------------------------------------- kreski formy

def _odcinki_w_scianie(a, b, id_sc, bufor, krok=.25, promien=1):
    """Fragmenty odcinka (mm papieru) leżące na widocznej części ściany."""
    d = hypot(b[0] - a[0], b[1] - a[1])
    if d < 1e-6:
        return []
    n = max(2, ceil(d / krok)); wynik = []; pocz = None; ost = None
    for t in range(n + 1):
        q = (a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n)
        ok = bufor.wnetrze(id_sc, q[0], q[1], promien)
        if ok:
            if pocz is None:
                pocz = q
            ost = q
        elif pocz is not None:
            wynik.append((pocz, ost)); pocz = None
    if pocz is not None:
        wynik.append((pocz, ost))
    return [(p, q) for p, q in wynik if hypot(q[0] - p[0], q[1] - p[1]) > .6]


@dataclass(frozen=True)
class Kreska:
    punkty: tuple  # mm papieru
    ciemnosc: float
    id_sciany: int
    rodzaj: str  # tworzaca, plaszczyzna, ogolna


def kreski_tworzacych(sciana, bufor, odstep_min=.42, odstep_max=2.6, prog=.24, wykladnik=1.35):
    """Linie tworzące walca/stożka w odstępach malejących ku stronie cienia.

    Odstęp liczony jest na papierze w poprzek rzutu osi, nie w kącie, więc
    gęstość nie rośnie sztucznie przy sylwecie. Refleks (najjaśniejszy pas)
    zostaje biały, a przy krawędzi od strony światła pojawia się kilka
    rzadkich kresek — jak w rycinach patentowych.
    """
    m = bufor.mapa; t = sciana.tworzace
    if len(t) < 3:
        return []
    probki = []
    for u, p0, p1, n in t:
        if n[2] <= .02:  # tylna strona powierzchni
            continue
        a = m((p0[0], p0[1])); b = m((p1[0], p1[1]))
        if hypot(b[0] - a[0], b[1] - a[1]) < .8:
            continue  # tworząca zrzutowana do punktu (walec osiowo do widza)
        probki.append((u, a, b, ciemnosc(n)))
    if len(probki) < 3:
        return []
    # Współrzędna poprzeczna: rzut środka tworzącej na normalną do jej kierunku.
    a0, b0 = probki[len(probki) // 2][1:3]
    dx, dy = b0[0] - a0[0], b0[1] - a0[1]; d = hypot(dx, dy); px, py = -dy / d, dx / d
    def poprzek(pr):
        return ((pr[1][0] + pr[2][0]) / 2) * px + ((pr[1][1] + pr[2][1]) / 2) * py
    # Kolejność wzdłuż współrzędnej poprzecznej, nie parametru kąta: zakres
    # ściany bywa „zawinięty” przez 0/2π i wtedy odstępy rwałyby się w środku.
    probki.sort(key=poprzek)
    wynik = []; ostatnia = None
    for pr in probki:
        c = pr[3]
        if c < prog:
            continue
        w = (c - prog) / (1 - prog)
        odstep = odstep_max - (odstep_max - odstep_min) * (w ** (1 / wykladnik))
        x = poprzek(pr)
        if ostatnia is not None and abs(x - ostatnia) < odstep:
            continue
        ostatnia = x
        for a, b in _odcinki_w_scianie(pr[1], pr[2], sciana.id, bufor):
            wynik.append(Kreska((a, b), c, sciana.id, 'tworzaca'))
    return wynik


def kreski_plaszczyzny(sciana, bufor, odstep_min=.55, odstep_max=2.2, prog=.28):
    """Równoległe kreski pochylonej płaszczyzny; ściana zwrócona do widza zostaje biała."""
    if sciana.normalna is None:
        return []
    c = ciemnosc(sciana.normalna)
    if c < prog:
        return []
    kier = sciana.kierunek or (0., 1.)
    tx, ty = kier[0], -kier[1]  # papier: Y w dół
    nx_, ny_ = -ty, tx
    odstep = odstep_max - (odstep_max - odstep_min) * min(1., (c - prog) / (1 - prog))
    # Zakres ściany w buforze: przecinamy prostymi cały prostokąt bufora.
    if np is not None:
        jj, ii = np.nonzero(bufor.ident == sciana.id)
        if len(ii) < 6:
            return []
        xs = bufor.ox + (ii + .5) / bufor.k; ys = bufor.oy + (jj + .5) / bufor.k
        proj = xs * nx_ + ys * ny_; wzd = xs * tx + ys * ty
        p0, p1 = float(proj.min()), float(proj.max()); w0, w1 = float(wzd.min()) - 1, float(wzd.max()) + 1
    else:
        pts = [bufor.z_piksela(i, j) for j in range(bufor.ny) for i in range(bufor.nx) if bufor.ident[j][i] == sciana.id]
        if len(pts) < 6:
            return []
        proj = [x * nx_ + y * ny_ for x, y in pts]; wzd = [x * tx + y * ty for x, y in pts]
        p0, p1 = min(proj), max(proj); w0, w1 = min(wzd) - 1, max(wzd) + 1
    wynik = []
    q = p0 + odstep * .5
    while q < p1:
        a = (nx_ * q + tx * w0, ny_ * q + ty * w0); b = (nx_ * q + tx * w1, ny_ * q + ty * w1)
        for u, v in _odcinki_w_scianie(a, b, sciana.id, bufor):
            wynik.append(Kreska((u, v), c, sciana.id, 'plaszczyzna'))
        q += odstep
    return wynik


def ciemnosc_pikseli(figura, bufor):
    """Ciemność każdego piksela z normalnych ścian (analitycznych lub siatki)."""
    return None  # rezerwa: style ogólne korzystają z kreski_ogolne


def kreski_ogolne(sciana, bufor, normalna_sciany, kat=45., odstep=1.1, progi=(.36, .6)):
    """Kreskowanie wielopoziomowe dla powierzchni swobodnych (kula, torus, B-spline).

    Pierwsza rodzina co 2×odstęp tam, gdzie ciemniej niż próg 1; druga
    wypełnia przerwy tam, gdzie ciemniej niż próg 2. Ciemność z normalnej
    trójkąta siatki — przybliżenie, jawnie oznaczone rodzajem kreski.
    """
    if normalna_sciany is None:
        return []
    c = ciemnosc(normalna_sciany)
    if c < progi[0]:
        return []
    r = kat * pi / 180; tx, ty = cos(r), sin(r); nx_, ny_ = -ty, tx
    gestosc = 2 if c < progi[1] else 1
    if np is None:
        return []
    jj, ii = np.nonzero(bufor.ident == sciana.id)
    if len(ii) < 6:
        return []
    xs = bufor.ox + (ii + .5) / bufor.k; ys = bufor.oy + (jj + .5) / bufor.k
    proj = xs * nx_ + ys * ny_; wzd = xs * tx + ys * ty
    p0, p1 = float(proj.min()), float(proj.max()); w0, w1 = float(wzd.min()) - 1, float(wzd.max()) + 1
    wynik = []; q = p0 + odstep * .5
    while q < p1:
        a = (nx_ * q + tx * w0, ny_ * q + ty * w0); b = (nx_ * q + tx * w1, ny_ * q + ty * w1)
        for u, v in _odcinki_w_scianie(a, b, sciana.id, bufor):
            wynik.append(Kreska((u, v), c, sciana.id, 'ogolna'))
        q += odstep * gestosc
    return wynik


# ---------------------------------------------------------------- kotwice odnośników

def kotwica_cechy(bufor, sciany_cechy, minimum_px=40, zakazane=None):
    """Punkt najgłębiej we wnętrzu widocznej części cechy (mm papieru) lub None.

    Głębokość liczona kolejnymi erozjami maski (wektorowo), więc odnośnik nie
    trafia w krawędź ani w szew ściany. `zakazane` — maska pikseli zajętych
    przez inne kotwice, żeby dwie litery nie wskazywały tego samego miejsca.
    """
    if np is None:
        return None
    maska = np.isin(bufor.ident, list(sciany_cechy))
    if zakazane is not None:
        maska &= ~zakazane
    yy,xx=np.nonzero(maska)
    if len(xx) < minimum_px:
        return None
    x0,x1=int(xx.min()),int(xx.max())+1; y0,y1=int(yy.min()),int(yy.max())+1
    # Erozja nie ma zależności od pustych pikseli poza obwiednią cechy.
    maska=maska[y0:y1,x0:x1]
    glebia = np.zeros(maska.shape, dtype=np.int32); m = maska.copy(); krok = 0
    while m.any() and krok < 400:
        krok += 1; glebia[m] = krok
        e = m.copy()
        e[1:, :] &= m[:-1, :]; e[:-1, :] &= m[1:, :]; e[:, 1:] &= m[:, :-1]; e[:, :-1] &= m[:, 1:]
        e[0, :] = e[-1, :] = False; e[:, 0] = e[:, -1] = False
        m = e
    j, i = np.unravel_index(int(np.argmax(glebia)), glebia.shape)
    if glebia[j, i] < 3:
        return None
    return bufor.z_piksela(i+x0, j+y0), float(glebia[j, i]) / bufor.k
