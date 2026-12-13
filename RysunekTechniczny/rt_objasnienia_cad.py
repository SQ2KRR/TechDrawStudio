"""Objaśnienia arkusza wykonawczego z rozpoznanych cech bryły: gwinty, moletowanie, fazy.

Linia odniesienia (TechDraw::DrawViewBalloon bez dymka) wskazuje rzeczywistą
krawędź cechy w rzucie. Zarys gwintu (cienkie linie średnicy nominalnej, łuk 3/4
w widoku od czoła) i fragment wzoru moletowania są elementami kosmetycznymi
TechDraw: geometria modelu pozostaje bez zmian.

Układ współrzędnych sprawdzony w FreeCAD 26.3: OriginX/Y i X/Y balonu oraz
makeCosmeticLine przyjmują milimetry modelu (przed skalą widoku) względem
środka geometrycznego rzutu, oś Y w górę. getVisibleEdges zwraca te same
wartości pomnożone przez skalę, z osią Y w dół.
"""
from math import cos, dist, isfinite, radians, sin, sqrt

import FreeCAD as App

from rt_rozpoznanie_cech import napis_gwintu, napis_moletu, liczba

GRUPA = 'Rysunek techniczny'
PISMO_MM = 5.0          # wysokość pisma odnośnika (domyślne pismo wymiarów TechDraw)
ODSTEP_MOLETU_MM = 1.6  # odstęp kresek wzoru moletowania na papierze


# ---------------------------------------------------------------- układ widoku

def _v(p):
    return (float(p[0]), float(p[1]), float(p[2]))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(v):
    d = sqrt(_dot(v, v))
    if d <= 1e-12:
        raise ValueError('Wektor zerowy.')
    return tuple(a / d for a in v)


class Uklad:
    """Rzut punktów 3D na płaszczyznę widoku (mm modelu, środek rzutu, Y w górę)."""

    def __init__(self, v):
        self.v = v
        self.s = float(v.getScale())
        self.d = _norm(_v(v.Direction))
        self.x = _norm(_v(v.XDirection))
        self.y = _cross(self.d, self.x)
        self.c = _v(v.getGeometricCenter())
        if not isfinite(self.s) or self.s <= 0:
            raise ValueError('Nieprawidłowa skala widoku.')

    def rzut_surowy(self, p):
        q = tuple(a - b for a, b in zip(_v(p), self.c))
        return _dot(q, self.x), _dot(q, self.y)

    def rzut(self, p):
        dx, dy = self.korekta()
        x, y = self.rzut_surowy(p)
        return x + dx, y + dy

    def korekta(self):
        """Przesunięcie środka rzutu. getGeometricCenter zwraca środek obwiedni 3D
        z zapasem tolerancji, a TechDraw centruje rysunek według obwiedni rzutu —
        różnica bywa rzędu 0,03–0,5 mm. Kalibrujemy ją na wierzchołkach bryły,
        które trafiają w końce widocznych krawędzi."""
        if getattr(self, '_korekta', None) is not None:
            return self._korekta
        self._korekta = (0., 0.)
        try:
            from rt_bryla import ksztalt_globalny
            punkty = []
            for o in getattr(self.v, 'Source', ()) or ():
                punkty.extend(_v(q.Point) for q in ksztalt_globalny(o).Vertexes)
            krok = max(1, len(punkty) // 400)
            P = [self.rzut_surowy(q) for q in punkty[::krok]]
            Q = [k for a, b in self.odcinki() for k in (a, b)]
            Q.extend((cx, cy) for cx, cy, _ in self.okregi())
            if not P or not Q:
                return self._korekta
            przes = []
            for px, py in P:
                qx, qy = min(Q, key=lambda q: (q[0] - px) ** 2 + (q[1] - py) ** 2)
                if (qx - px) ** 2 + (qy - py) ** 2 <= 1.:
                    przes.append((round(qx - px, 3), round(qy - py, 3)))
            if len(przes) >= 3:
                # Mediana jest odporna na wierzchołki dopasowane do sąsiedniej krawędzi.
                from statistics import median
                self._korekta = (median(a for a, _ in przes), median(b for _, b in przes))
        except (ValueError, RuntimeError, AttributeError, TypeError):
            pass
        return self._korekta

    def glebia(self, p):
        """Większa wartość — bliżej obserwatora."""
        return _dot(_v(p), self.d)

    def okregi(self):
        """Widoczne okręgi i łuki: (x, y, r) w układzie rzutu."""
        import Part
        wynik = []
        for e in self.v.getVisibleEdges():
            c = e.Curve
            if isinstance(c, (Part.Circle, Part.ArcOfCircle)):
                srodek = c.Location if hasattr(c, 'Location') else c.Center
                wynik.append((float(srodek.x) / self.s, -float(srodek.y) / self.s, float(c.Radius) / self.s))
        return wynik

    def odcinki(self):
        wynik = []
        for e in self.v.getVisibleEdges():
            if len(e.Vertexes) != 2:
                continue
            a, b = e.Vertexes[0].Point, e.Vertexes[1].Point
            wynik.append(((float(a.x) / self.s, -float(a.y) / self.s), (float(b.x) / self.s, -float(b.y) / self.s)))
        return wynik


def widoczny_okrag(u, p, r, tol=None):
    """Środek widocznego okręgu o promieniu r najbliższego rzutowi punktu p, albo None."""
    x, y = u.rzut(p)
    tol_r = max(.02, r * .01)
    tol = tol if tol is not None else max(.25, min(r, 1.))
    trafienia = [(abs(cx - x) + abs(cy - y), (cx, cy)) for cx, cy, cr in u.okregi()
                 if abs(cr - r) <= tol_r and abs(cx - x) <= tol and abs(cy - y) <= tol]
    return min(trafienia)[1] if trafienia else None


def na_arkusz(v, xy):
    """Punkt rzutu (mm modelu) → mm arkusza, Y w górę od dołu kartki."""
    from rt_dodatkowe_cad import na_arkusz as przez_scene
    s = float(v.getScale())
    return przez_scene(v, (xy[0] * s, xy[1] * s))


# ---------------------------------------------------------------- wolne miejsce

def przeszkody(page):
    """Granice pola rysunku i zajęte prostokąty arkusza (mm, Y w górę)."""
    from rt_audyt_ukladu_cad import odczytaj
    from rt_audyt_ukladu import obwiednia_wymiaru
    gr, tab, obrysy, wymiary = odczytaj(page)
    zajete = [*tab, *obrysy.values(), *(obwiednia_wymiaru(d) for d in wymiary)]
    return gr, zajete


def obwiednia_tekstu(xy, tekst, dx=1.):
    """Tekst odnośnika TechDraw jest wyśrodkowany na (X, Y), półka biegnie pod nim."""
    w = len(tekst) * PISMO_MM * .64 + 5
    h = PISMO_MM * 1.9
    return (xy[0] - w / 2, xy[0] + w / 2, xy[1] - h / 2 - 1, xy[1] + h / 2)


def obwiednia_balonu(b):
    """Prostokąt półki z tekstem istniejącego odnośnika (mm arkusza)."""
    v = b.SourceView
    s = float(v.getScale())
    srodek = na_arkusz(v, (0., 0.))
    xy = (srodek[0] + float(b.X) * s, srodek[1] + float(b.Y) * s)
    kot = (srodek[0] + float(b.OriginX) * s, srodek[1] + float(b.OriginY) * s)
    return obwiednia_tekstu(xy, str(b.Text), 1 if xy[0] >= kot[0] else -1)


def _odcinek_przecina(a, b, r):
    """Czy odcinek a-b przecina prostokąt r (z marginesem)."""
    (x0, y0), (x1, y1) = a, b
    for i in range(1, 20):
        t = i / 20
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        if r[0] < x < r[1] and r[2] < y < r[3]:
            return True
    return False


def miejsce(kotwica, tekst, gr, zajete, wlasny=None):
    """Położenie początku półki odnośnika: najbliższe wolne, poza rzutami i wymiarami."""
    from rt_plan_wymiarow import przecina, zawiera
    inne = [z for z in zajete if wlasny is None or z != wlasny]
    najlepsze = None
    pol = (len(tekst) * PISMO_MM * .64 + 5) / 2
    for odl in (14, 20, 28, 36, 46, 58):
        for kx, ky in ((1, 1), (-1, 1), (1, -1), (-1, -1), (1, .35), (-1, .35), (.4, 1), (-.4, 1)):
            xy = (kotwica[0] + kx * (odl + pol), kotwica[1] + ky * odl * .75)
            r = obwiednia_tekstu(xy, tekst, 1 if kx > 0 else -1)
            if not zawiera(gr, r) or any(przecina(r, z, 1.5) for z in zajete):
                continue
            # Linia odniesienia nie powinna przechodzić przez obce rzuty i wymiary.
            kara = sum(1 for z in inne if _odcinek_przecina(kotwica, xy, z))
            ocena = odl + 30 * kara
            if najlepsze is None or ocena < najlepsze[0]:
                najlepsze = (ocena, xy, 1 if kx > 0 else -1)
        if najlepsze is not None and najlepsze[0] < odl + 1:
            break
    return None if najlepsze is None else (najlepsze[1], najlepsze[2])


# ---------------------------------------------------------------- elementy TechDraw

def odnosnik(page, v, kotwica, tekst, cel_arkusza, rodzaj, grot='Filled arrow'):
    """Linia odniesienia z półką; kotwica w układzie rzutu (mm modelu)."""
    doc = page.Document
    s = float(v.getScale())
    srodek = na_arkusz(v, (0., 0.))
    b = doc.addObject('TechDraw::DrawViewBalloon', 'ObjasnienieRT')
    from rt_zgodnosc import ustaw_enum
    try:
        b.Label = {'gwint': 'Gwint ', 'moletowanie': 'Moletowanie ', 'faza': 'Faza '}.get(rodzaj, '') + tekst
        b.SourceView = v
        b.Text = tekst
        b.BubbleShape = 'Line'
        ustaw_enum(b, 'EndType', grot)
        b.OriginX, b.OriginY = kotwica
        b.X = (cel_arkusza[0] - srodek[0]) / s
        b.Y = (cel_arkusza[1] - srodek[1]) / s
        for nazwa, typ, wartosc in (('RTObjasnienie', 'String', rodzaj), ('RTTekst', 'String', tekst)):
            b.addProperty('App::Property' + typ, nazwa, GRUPA)
            setattr(b, nazwa, wartosc)
            b.setEditorMode(nazwa, 1)
        page.addView(b)
    except Exception:
        doc.removeObject(b.Name)
        raise
    return b


class StylLinii:
    """Nowe krawędzie kosmetyczne TechDraw dostają typ linii z preferencji
    Decorations/CenterLineStyle, a nie z argumentu makeCosmeticLine. Na czas
    tworzenia ustawiamy żądany typ (ISO 128-20: 1 ciągła, 4 kreska–kropka)
    i przywracamy wartość użytkownika."""
    SCIEZKA = 'User parameter:BaseApp/Preferences/Mod/TechDraw/Decorations'

    def __init__(self, styl=1):
        self.styl = styl

    def __enter__(self):
        self.p = App.ParamGet(self.SCIEZKA)
        self.bylo = self.p.GetInt('CenterLineStyle', -12345)
        self.p.SetInt('CenterLineStyle', self.styl)
        return self

    def __exit__(self, *_):
        if self.bylo == -12345:
            self.p.RemInt('CenterLineStyle')
        else:
            self.p.SetInt('CenterLineStyle', self.bylo)
        return False


LiniaCiagla = StylLinii


def linie_kosmetyczne(v, odcinki, grubosc=.13, styl=1):
    """Cienkie linie w układzie rzutu (domyślnie ciągłe); zwraca liczbę dodanych."""
    n = 0
    with StylLinii(styl):
        for a, b in odcinki:
            v.makeCosmeticLine(App.Vector(a[0], a[1], 0), App.Vector(b[0], b[1], 0), styl, grubosc)
            n += 1
    return n


def luk_kosmetyczny(v, srodek, r, od_kata, do_kata, grubosc=.13):
    with LiniaCiagla():
        v.makeCosmeticCircleArc(App.Vector(srodek[0], srodek[1], 0), float(r), float(od_kata), float(do_kata), 1, grubosc)


# ---------------------------------------------------------------- gwint

def wymiary_otworu(page, cecha):
    """Natywne wymiary średnicy, które mierzą otwór gwintowany (dowód z krawędzi)."""
    from rt_wskaznik import widoki_strony
    wynik = []
    r = cecha.srednica / 2
    widoki = {v.Name: v for v in widoki_strony(page)}
    for d in page.Views:
        if not d.isDerivedFrom('TechDraw::DrawViewDimension') or str(d.Type) not in ('Diameter', 'Distance', 'DistanceX', 'DistanceY'):
            continue
        try:
            if abs(abs(float(d.getRawValue())) - 2 * r) > 1e-3:
                continue
            refs = d.References2D
            if not refs or refs[0][0].Name not in widoki:
                continue
            v = widoki[refs[0][0].Name]
            u = Uklad(v)
            if _krawedzie_otworu(u, v, refs[0][1], cecha):
                wynik.append((d, v))
        except (ValueError, RuntimeError, AttributeError, TypeError, IndexError):
            continue
    return wynik


def _warianty(u, q):
    """getVertexByIndex/getEdgeByIndex zwracają mm modelu z osią Y w górę,
    getVisibleEdges — wartości po skali z osią Y w dół. Sprawdzamy oba zapisy."""
    return ((float(q.x), float(q.y)), (float(q.x) / u.s, -float(q.y) / u.s))


def _krawedzie_otworu(u, v, nazwy, cecha):
    """Wskazane wierzchołki lub krawędzie leżą na tworzących albo obrzeżu tego otworu."""
    os = cecha.os
    r = cecha.srednica / 2
    a = u.rzut(os.punkt_na(cecha.zakres[0]))
    b = u.rzut(os.punkt_na(cecha.zakres[1]))
    dl = sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2)
    kx, ky = ((b[0] - a[0]) / dl, (b[1] - a[1]) / dl) if dl > 1e-6 else (0., 0.)

    def na_tworzacej(p):
        odl = (p[0] - a[0]) * ky - (p[1] - a[1]) * kx
        wzdl = (p[0] - a[0]) * kx + (p[1] - a[1]) * ky
        return abs(abs(odl) - r) <= .05 and -.1 <= wzdl <= dl + .1, odl > 0

    for wariant in (0, 1):
        ok, znaki = 0, set()
        for nazwa in nazwy:
            if nazwa.startswith('Vertex') and dl > 1e-6:
                p = _warianty(u, v.getVertexByIndex(int(nazwa[6:])).Point)[wariant]
                trafia, znak = na_tworzacej(p)
                if trafia:
                    ok += 1; znaki.add(znak)
            elif nazwa.startswith('Edge'):
                e = v.getEdgeByIndex(int(nazwa[4:]))
                c = e.Curve
                if hasattr(c, 'Radius') and dl <= 1e-6:
                    srodek = c.Location if hasattr(c, 'Location') else c.Center
                    p = _warianty(u, srodek)[wariant]
                    skala = 1. if wariant == 0 else u.s
                    # Porównanie z okręgiem widocznym w tym rzucie (ta sama geometria TechDraw),
                    # a nie z rzutem osi — niezależne od przesunięcia środka widoku.
                    q = widoczny_okrag(u, os.punkt_na(cecha.zakres[1]), r) or a
                    if abs(p[0] - q[0]) <= .05 and abs(p[1] - q[1]) <= .05 and abs(float(c.Radius) / skala - r) <= .02:
                        ok += 1
                elif dl > 1e-6 and e.Vertexes:
                    wyniki = [na_tworzacej(_warianty(u, q.Point)[wariant]) for q in e.Vertexes]
                    if all(t for t, _ in wyniki):
                        ok += 1; znaki.add(wyniki[0][1])
        if ok == len(nazwy) and ok > 0 and (len(nazwy) != 2 or len(znaki) != 1 or dl <= 1e-6):
            return True
    return False


def zarys_gwintu_wzdluz(u, cecha, R):
    """Dwie cienkie linie średnicy nominalnej wzdłuż osi (rzut lub przekrój)."""
    os = cecha.os
    a = u.rzut(os.punkt_na(cecha.zakres[0]))
    b = u.rzut(os.punkt_na(cecha.zakres[1]))
    dl = sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2)
    if dl <= 1e-6:
        return []
    nx, ny = -(b[1] - a[1]) / dl, (b[0] - a[0]) / dl
    return [((a[0] + k * R * nx, a[1] + k * R * ny), (b[0] + k * R * nx, b[1] + k * R * ny)) for k in (1, -1)]


def os_w_plaszczyznie(v, cecha):
    """Przekrój: oś otworu leży w płaszczyźnie cięcia (otwór przecięty wzdłuż)."""
    if not v.isDerivedFrom('TechDraw::DrawViewSection'):
        return False
    n = _norm(_v(v.SectionNormal))
    o = _v(v.SectionOrigin)
    return abs(_dot(n, cecha.os.kierunek)) <= 1e-4 and abs(_dot(tuple(a - b for a, b in zip(cecha.os.punkt, o)), n)) <= cecha.srednica / 2 * .5


def tekst_gwintu(cecha):
    gw = cecha.dane['gwint']
    blind = not cecha.dane.get('przelotowy')
    tekst = napis_gwintu(gw, cecha.dlugosc if blind and cecha.dlugosc else None)
    if cecha.dane.get('krotnosc', 1) > 1:
        tekst = f"{cecha.dane['krotnosc']}× " + tekst
    return tekst


def _miejsce_odnosnika_gwintu(cecha, R, tekst, gr, zajete, widoki):
    """Pierwszy rzut, w którym otwór widać (od czoła albo przecięty wzdłuż), i wolne miejsce.
    Bez zmian w dokumencie — zmiany dopiero po znalezieniu miejsca."""
    kandydaci = []
    for v in widoki:
        try:
            u = Uklad(v)
        except (ValueError, RuntimeError, AttributeError):
            continue
        if abs(abs(_dot(u.d, cecha.os.kierunek)) - 1) <= 1e-4:
            koniec = max(cecha.zakres, key=lambda t: u.glebia(cecha.os.punkt_na(t)))
            p = widoczny_okrag(u, cecha.os.punkt_na(koniec), cecha.srednica / 2)
            if p is not None:
                kandydaci.append((0, v, u, p))
        elif os_w_plaszczyznie(v, cecha):
            kandydaci.append((1, v, u, None))
    for _, v, u, p in sorted(kandydaci, key=lambda k: k[0]):
        if p is not None:
            k = (p[0] + cecha.srednica / 2 * cos(radians(45)), p[1] + cecha.srednica / 2 * sin(radians(45)))
        else:
            (ax, ay), (bx, by) = zarys_gwintu_wzdluz(u, cecha, R)[0]
            k = ((ax + bx) / 2, (ay + by) / 2)
        m = miejsce(na_arkusz(v, k), tekst, gr, zajete)
        if m is not None:
            return v, u, p, k, m
    return None


def objasnij_gwint(page, cecha, gr, zajete, widoki, nowe=None):
    """Odnośnik „M3 – 6H”, zarys gwintu i zamiana wymiaru wiertła pod gwint.

    Wymiar Ø wiertła dodany przez automat w tej operacji usuwamy tylko wtedy,
    gdy odnośnik ma swoje miejsce; inaczej otrzymuje on oznaczenie gwintu.
    Wymiar użytkownika zawsze tylko zmienia tekst — odniesienia zostają.
    """
    from rt_gwinty import ustaw_oznaczenie
    R = cecha.dane['gwint'].srednica / 2
    tekst = tekst_gwintu(cecha)
    wynik = []
    wymiary = []
    for c in cecha.dane.get('grupa') or [cecha]:
        for d, v in wymiary_otworu(page, c):
            if all(d.Name != x.Name for x, _ in wymiary):
                wymiary.append((d, v))
    cel = _miejsce_odnosnika_gwintu(cecha, R, tekst, gr, zajete, widoki)
    wlasne = [(d, v) for d, v in wymiary if not (nowe is not None and d.Name in nowe)]
    automatyczne = [(d, v) for d, v in wymiary if nowe is not None and d.Name in nowe]
    if cel is None and not wymiary:
        return [f'{tekst}: brak rzutu z widocznym otworem lub miejsca na odnośnik — dopisz ręcznie.']
    # Zarys gwintu (cienkie linie średnicy nominalnej) w przekrojach wzdłuż osi.
    for c in cecha.dane.get('grupa') or [cecha]:
        for v in widoki:
            if os_w_plaszczyznie(v, c):
                linie_kosmetyczne(v, zarys_gwintu_wzdluz(Uklad(v), c, R))
    if cel is None:
        wlasne, automatyczne = wymiary, []
    for d, v in automatyczne:
        page.removeView(d)
        d.Document.removeObject(d.Name)
        wynik.append(f'{v.Label}: zamiast Ø{liczba(cecha.srednica)} (wiertło pod gwint) — oznaczenie {tekst}.')
    for d, v in wlasne:
        try:
            ustaw_oznaczenie(d, tekst)
            wynik.append(f'{v.Label}: wymiar Ø{liczba(cecha.srednica)} zastąpiono oznaczeniem {tekst}.')
        except ValueError as e:
            wynik.append(f'{v.Label}: nie zmieniono wymiaru otworu ({e}).')
    if cel is not None and not wlasne:
        v, u, p, k, m = cel
        if p is not None:
            # ISO 6410: cienki łuk ok. 3/4 obwodu na średnicy nominalnej, przerwa w I ćwiartce.
            for c in cecha.dane.get('grupa') or [cecha]:
                koniec = max(c.zakres, key=lambda t: u.glebia(c.os.punkt_na(t)))
                q = widoczny_okrag(u, c.os.punkt_na(koniec), c.srednica / 2)
                if q is not None:
                    luk_kosmetyczny(v, q, R, 90., 360.)
        odnosnik(page, v, k, tekst, m[0], 'gwint')
        zajete.append(obwiednia_tekstu(m[0], tekst, m[1]))
        wynik.append(f'{v.Label}: odnośnik {tekst}.')
    return wynik


# ---------------------------------------------------------------- moletowanie

def wzor_moletu(kod, a, b, R, odstep):
    """Odcinki wzoru moletowania w prostokącie a–b (oś) × ±R; kąty wg DIN 82."""
    dl = sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2)
    if dl <= 1e-6 or R <= 0:
        return []
    ex, ey = (b[0] - a[0]) / dl, (b[1] - a[1]) / dl     # wzdłuż osi
    nx, ny = -ey, ex                                      # w poprzek
    rodziny = {'RAA': (90,), 'RBL': (60,), 'RBR': (-60,), 'RGE': (60, -60), 'RGV': (60, -60),
               'RKE': (0, 90), 'RKV': (0, 90)}.get(kod, (60, -60))
    wynik = []
    for kat in rodziny:
        # Kierunek kreski w układzie (oś, poprzek); kąt mierzony od osi.
        cx, cy = cos(radians(kat)), sin(radians(kat))
        # Normalna do kresek i zakres przesunięć pokrywający prostokąt.
        mx, my = -cy, cx
        rogi = [(u, w) for u in (0, dl) for w in (-R, R)]
        rzuty = [u * mx + w * my for u, w in rogi]
        k = min(rzuty)
        while k <= max(rzuty) + 1e-9:
            punkty = []
            # Przecięcia prostej {u*mx+w*my=k} z bokami prostokąta.
            for u in (0, dl):
                if abs(my) > 1e-9:
                    w = (k - u * mx) / my
                    if -R - 1e-9 <= w <= R + 1e-9:
                        punkty.append((u, w))
            for w in (-R, R):
                if abs(mx) > 1e-9:
                    u = (k - w * my) / mx
                    if -1e-9 <= u <= dl + 1e-9:
                        punkty.append((u, w))
            punkty = sorted(set((round(u, 6), round(w, 6)) for u, w in punkty))
            if len(punkty) >= 2:
                (u0, w0), (u1, w1) = punkty[0], punkty[-1]
                if (u1 - u0) ** 2 + (w1 - w0) ** 2 > 1e-6:
                    wynik.append(((a[0] + u0 * ex + w0 * nx, a[1] + u0 * ey + w0 * ny),
                                  (a[0] + u1 * ex + w1 * nx, a[1] + u1 * ey + w1 * ny)))
            k += odstep
    return wynik


def objasnij_molet(page, cecha, gr, zajete, widoki):
    tekst = napis_moletu(cecha.dane, None, krotki=False).replace(' na Ø', ' Ø')
    R = cecha.srednica / 2
    t0, t1 = cecha.zakres
    margines = cecha.dane.get('margines') or 0.
    kandydaci = []
    for v in widoki:
        try:
            u = Uklad(v)
        except (ValueError, RuntimeError, AttributeError):
            continue
        if abs(_dot(u.d, cecha.os.kierunek)) > 1e-4:
            continue
        przekroj = v.isDerivedFrom('TechDraw::DrawViewSection')
        a = u.rzut(cecha.os.punkt_na(t0))
        b = u.rzut(cecha.os.punkt_na(t1))
        dl = sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2)
        if dl <= 1e-6:
            continue
        # Tworzące walca muszą być widoczne w rzucie (obrys bryły).
        nx, ny = -(b[1] - a[1]) / dl, (b[0] - a[0]) / dl
        tworzace = 0
        for (p, q) in u.odcinki():
            for k in (1, -1):
                if all(abs((x - a[0]) * nx + (y - a[1]) * ny - k * R) <= .05 for x, y in (p, q)):
                    tworzace += 1
        if tworzace:
            kandydaci.append((przekroj, -tworzace, v, u, a, b, (nx, ny)))
    for przekroj, _, v, u, a, b, (nx, ny) in sorted(kandydaci, key=lambda k: (k[0], k[1])):
        dl = sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2)
        ex, ey = (b[0] - a[0]) / dl, (b[1] - a[1]) / dl
        m0 = min(margines, dl * .2)
        # Wzór na części powierzchni (rysunek uproszczony), nie na całej długości.
        p0 = (a[0] + ex * (m0 + (dl - 2 * m0) * .55), a[1] + ey * (m0 + (dl - 2 * m0) * .55))
        p1 = (a[0] + ex * (dl - m0), a[1] + ey * (dl - m0))
        if not przekroj:
            odstep = ODSTEP_MOLETU_MM / u.s
            linie_kosmetyczne(v, wzor_moletu(cecha.dane.get('kod') or '', p0, p1, R * .999, odstep), .13)
        # Kotwica na tworzącej, po stronie dalszej od środka arkusza.
        srodek_k = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        opcje = []
        for k in (1, -1):
            pk = (srodek_k[0] + k * R * nx - ex * dl * .15, srodek_k[1] + k * R * ny - ey * dl * .15)
            opcje.append(pk)
        for k in opcje:
            kot = na_arkusz(v, k)
            m = miejsce(kot, tekst, gr, zajete)
            if m is None:
                continue
            odnosnik(page, v, k, tekst, m[0], 'moletowanie')
            zajete.append(obwiednia_tekstu(m[0], tekst, m[1]))
            return [f'{v.Label}: odnośnik {tekst}.']
    return [f'{tekst}: brak rzutu z widoczną tworzącą walca lub miejsca na odnośnik — dopisz ręcznie.']


# ---------------------------------------------------------------- faza

def tekst_fazy(cecha):
    """„5 × 45°” dla fazy o równych nogach; inne fazy zostają przy wymiarach automatu."""
    a, b = cecha.dane.get('nogi') or (None, None)
    if a is None or abs(a - b) > 1e-3:
        return None
    tekst = f'{liczba(a)} × 45°'
    n = cecha.dane.get('krotnosc', 1)
    return f'{n}× {tekst}' if n > 1 else tekst


def odcinki_fazy(u, cecha):
    """Linia fazy w rzucie (pary punktów) — tylko tam, gdzie faza leży krawędzią do widza."""
    d = cecha.dane
    if d.get('plaska'):
        if abs(abs(_dot(u.d, d['kierunek'])) - 1) > 1e-4:
            return []
        return [(u.rzut(d['punkty'][0]), u.rzut(d['punkty'][1]))]
    os = cecha.os
    if os is None or 'promienie' not in d or abs(_dot(u.d, os.kierunek)) > 1e-4:
        return []
    bok = _norm(_cross(u.d, os.kierunek))
    (t0, t1), (r0, r1) = cecha.zakres, d['promienie']
    wynik = []
    for znak in (1, -1):
        def p(t, r):
            return tuple(a + znak * r * b for a, b in zip(os.punkt_na(t), bok))
        wynik.append((u.rzut(p(t0, r0)), u.rzut(p(t1, r1))))
    return wynik


def _widoczny_odcinek(u, a, b, tol=.05):
    return any((dist(p, a) <= tol and dist(q, b) <= tol) or (dist(p, b) <= tol and dist(q, a) <= tol)
               for p, q in u.odcinki())


def wymiary_odcinka(page, v, u, a, b, wartosci):
    """Wymiary liniowe, których oba wierzchołki są końcami linii fazy (nogi fazy)."""
    from rt_bryla import ten_sam
    wynik = []
    for d in page.Views:
        if not d.isDerivedFrom('TechDraw::DrawViewDimension') or str(d.Type) not in ('DistanceX', 'DistanceY', 'Distance'):
            continue
        try:
            refs = d.References2D
            if len(refs) != 1 or not ten_sam(refs[0][0], v) or len(refs[0][1]) != 2:
                continue
            nazwy = refs[0][1]
            if not all(n.startswith('Vertex') for n in nazwy):
                continue
            pkt = [_warianty(u, v.getVertexByIndex(int(n[6:])).Point)[0] for n in nazwy]
            trafia = all(min(dist(p, a), dist(p, b)) <= .05 for p in pkt) and dist(pkt[0], pkt[1]) > 1e-6
            if trafia and any(abs(abs(float(d.getRawValue())) - w) <= 1e-3 for w in wartosci):
                wynik.append(d)
        except (ValueError, RuntimeError, AttributeError, TypeError, IndexError):
            continue
    return wynik


def objasnij_faze(page, cecha, gr, zajete, widoki, nowe=None):
    """Odnośnik „5 × 45°” na linii fazy zamiast dwóch wymiarów nóg dodanych przez automat.

    Wymiary użytkownika zostają nietknięte. Faza o różnych nogach zostaje przy
    wymiarach liniowych — zapis „a × b” bez kąta byłby niejednoznaczny.
    """
    from rt_audyt_ukladu import obwiednia_wymiaru
    from rt_audyt_ukladu_cad import odczytaj
    from rt_izometria import pomocnicza
    tekst = tekst_fazy(cecha)
    if tekst is None:
        return []
    grupa = cecha.dane.get('grupa') or [cecha]
    for v in widoki:
        if pomocnicza(v):
            continue
        try:
            u = Uklad(v)
        except (ValueError, RuntimeError, AttributeError):
            continue
        widoczne = [(a, b) for a, b in odcinki_fazy(u, cecha) if _widoczny_odcinek(u, a, b)]
        if not widoczne:
            continue
        a, b = widoczne[0]
        wymiary = [d for c in grupa for p, q in odcinki_fazy(u, c)
                   for d in wymiary_odcinka(page, v, u, p, q, c.dane['nogi'])]
        wymiary = list({d.Name: d for d in wymiary}.values())
        if any(nowe is None or d.Name not in nowe for d in wymiary):
            return [f'{v.Label}: fazę {tekst} opisują wymiary użytkownika — bez zmian.']
        nazwy = {d.Name for d in wymiary}
        zwolnione = [obwiednia_wymiaru(w) for w in odczytaj(page)[3] if w.nazwa in nazwy] if nazwy else []
        wolne = [z for z in zajete if z not in zwolnione]
        k = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        m = miejsce(na_arkusz(v, k), tekst, gr, wolne)
        if m is None:
            continue
        odnosnik(page, v, k, tekst, m[0], 'faza')
        for d in wymiary:
            page.removeView(d)
            d.Document.removeObject(d.Name)
        zajete[:] = wolne
        zajete.append(obwiednia_tekstu(m[0], tekst, m[1]))
        zamiast = f' zamiast {len(wymiary)} wymiarów nóg' if wymiary else ''
        return [f'{v.Label}: odnośnik fazy {tekst}{zamiast}.']
    return [f'Faza {tekst}: brak rzutu z linią fazy lub miejsca na odnośnik — dopisz ręcznie.']


# ---------------------------------------------------------------- całość

def grupy_cech(cechy):
    """Jednakowe gwinty (szyk, kilka okręgów jednego otworu) tworzą grupę z jednym
    odnośnikiem „n× M5 – 6H”; moletowanie — każda ściana osobno."""
    grupy = {}
    for c in cechy:
        if c.rodzaj == 'gwint':
            g = c.dane['gwint']
            klucz = ('gwint', g.srednica, g.skok, g.klasa, g.lewy, bool(c.dane.get('przelotowy')),
                     round(c.dlugosc or 0, 2), tuple(round(abs(a), 4) for a in c.os.kierunek))
        elif c.rodzaj == 'moletowanie':
            klucz = ('molet', id(c))
        elif c.rodzaj == 'faza' and c.dane.get('nogi'):
            # Jednakowe fazy tego samego kierunku: jeden odnośnik „4× 5 × 45°”.
            kier = c.dane.get('kierunek') or (c.os.kierunek if c.os else ())
            klucz = ('faza', tuple(round(n, 3) for n in c.dane['nogi']), bool(c.dane.get('plaska')),
                     tuple(round(abs(a), 4) for a in kier))
        else:
            continue
        grupy.setdefault(klucz, []).append(c)
    for lista in grupy.values():
        for c in lista:
            c.dane['krotnosc'] = len(lista) if c.rodzaj in ('gwint', 'faza') else 1
            c.dane['grupa'] = lista
    return list(grupy.values())


def objasnij_grupe(lista, src, strony, nowe, zespol):
    """Odnośnik dla pierwszego elementu grupy, który jest widoczny na którymś arkuszu."""
    from rt_bryla import ten_sam
    from rt_wskaznik import widoki_strony
    ostatnie = []
    for c in lista:
        for page in strony:
            widoki = [v for v in widoki_strony(page) if any(ten_sam(o, src) for o in (getattr(v, 'Source', ()) or ()))]
            if not widoki:
                continue
            try:
                gr, zajete = przeszkody(page)
            except (ValueError, RuntimeError) as e:
                ostatnie = [f'{page.Label}: nie odczytano układu arkusza ({e}); objaśnienie {c.opis} pominięto.']
                continue
            doc = page.Document
            doc.openTransaction('Objaśnienie ' + c.rodzaj)
            try:
                if c.rodzaj == 'gwint':
                    wynik = objasnij_gwint(page, c, gr, zajete, widoki, nowe)
                elif c.rodzaj == 'faza':
                    wynik = objasnij_faze(page, c, gr, zajete, widoki, nowe)
                else:
                    wynik = objasnij_molet(page, c, gr, zajete, widoki)
                doc.commitTransaction()
            except Exception as e:
                doc.abortTransaction()
                wynik = [f'{c.opis}: objaśnienie pominięte ({type(e).__name__}: {e}).']
            doc.recompute()
            if zespol:
                wynik = [src.Label + ' — ' + w for w in wynik]
            if not any('brak rzutu' in w or 'pominięte' in w for w in wynik):
                return wynik
            ostatnie = wynik
    return ostatnie


def uzupelnij(strony, obs, rozpoznania=None, nowe=None):
    """Objaśnienia na pierwszym arkuszu, na którym cecha jest widoczna. Zwraca uwagi raportu.

    Działa dla pojedynczej części i dla zespołu: każda bryła źródłowa ma własne
    rozpoznanie, a odnośnik trafia do rzutu, który ją pokazuje.
    rozpoznania — wynik rozpoznaj() dla obs[0] albo lista wyników dla każdej bryły.
    """
    from rt_rozpoznanie_cech import rozpoznaj
    uwagi = []
    if not obs or not strony:
        return uwagi
    if rozpoznania is None:
        lista = [None] * len(obs)
    elif isinstance(rozpoznania, (list, tuple)):
        lista = list(rozpoznania)
    else:
        lista = [rozpoznania] + [None] * (len(obs) - 1)
    for src, r in zip(obs, lista):
        try:
            r = r or rozpoznaj(src)
        except (ValueError, RuntimeError, AttributeError, TypeError) as e:
            uwagi.append(f'{src.Label}: nie rozpoznano cech ({e}).')
            continue
        for grupa in grupy_cech(r.cechy):
            uwagi.extend(objasnij_grupe(grupa, src, strony, nowe, len(obs) > 1))
    return uwagi
