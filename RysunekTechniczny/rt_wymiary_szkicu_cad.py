"""Wymiary ze szkiców i położenia otworów na arkuszu TechDraw.

1. Więzy wymiarowe szkiców (rt_wymiary_szkicu) trafiają na rzut, którego
   płaszczyzna jest równoległa do szkicu — jako natywne wymiary między
   wierzchołkami rzutu, więc TechDraw sam pilnuje wartości.
2. Otwór, którego położenia nie podaje ani szkic, ani wymiar na arkuszu,
   dostaje wymiary od najbliższych krawędzi obrysu rzutu.

Wymiar, który już jest na arkuszu (ta sama oś pomiaru i ten sam przedział
w modelu — także gabaryt na innym rzucie), nie jest powtarzany.
"""
from math import dist, sqrt

from rt_objasnienia_cad import Uklad, _dot, widoczny_okrag

TOL_MM = 1e-3


# ---------------------------------------------------------------- klucze pomiarów

class Klucze:
    """Zbiór pomiarów obecnych na arkuszu: (oś 3D, przedział wzdłuż osi) i średnice."""

    def __init__(self):
        self.odcinki = []
        self.srednice = set()

    def dodaj(self, os, a, b):
        self.odcinki.append((os, min(a, b), max(a, b)))

    def jest(self, os, a, b):
        lo, hi = min(a, b), max(a, b)
        for o, p, q in self.odcinki:
            iloczyn = _dot(o, os)
            if abs(abs(iloczyn) - 1) > 1e-4:
                continue
            if iloczyn < 0:
                p, q = -q, -p
            if abs(p - lo) <= TOL_MM and abs(q - hi) <= TOL_MM:
                return True
        return False

    def jest_srednica(self, d):
        return any(abs(d - x) <= TOL_MM for x in self.srednice)


def _model_wzdluz(u, os3, wsp, os_widoku):
    """Współrzędna modelu wzdłuż osi widoku dla współrzędnej rzutu (odwrotność Uklad.rzut)."""
    k = u.korekta()[0 if os_widoku == 'x' else 1]
    return _dot(u.c, os3) + wsp - k


def _punkty_odniesien(v, nazwy):
    pkt = []
    for n in nazwy:
        if n.startswith('Vertex'):
            q = v.getVertexByIndex(int(n[6:])).Point
            pkt.append((float(q.x), float(q.y)))
        elif n.startswith('Edge'):
            e = v.getEdgeByIndex(int(n[4:]))
            pkt.extend((float(q.Point.x), float(q.Point.y)) for q in e.Vertexes)
    return pkt


def _obwiednia(u):
    pkt = [p for a, b in u.odcinki() for p in (a, b)] + [(x + s * r, y + t * r) for x, y, r in u.okregi()
                                                          for s, t in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    if not pkt:
        return None
    return min(p[0] for p in pkt), max(p[0] for p in pkt), min(p[1] for p in pkt), max(p[1] for p in pkt)


def klucze_arkusza(page):
    from rt_warsztat import widoki_strony, wymiary_widoku
    k = Klucze()
    for v in widoki_strony(page):
        try:
            u = Uklad(v)
        except (ValueError, RuntimeError, AttributeError):
            continue
        for d in wymiary_widoku(v):
            try:
                typ = str(d.Type)
                if typ in ('Diameter', 'Radius'):
                    w = abs(float(d.getRawValue()))
                    k.srednice.add(w * (2 if typ == 'Radius' else 1))
                    continue
                if typ not in ('DistanceX', 'DistanceY'):
                    continue
                os_widoku = 'x' if typ == 'DistanceX' else 'y'
                os3 = u.x if os_widoku == 'x' else u.y
                i = 0 if os_widoku == 'x' else 1
                nazwy = [n for ob, pod in d.References2D for n in pod if n]
                if d.isDerivedFrom('TechDraw::DrawViewDimExtent') or not nazwy:
                    ob = _obwiednia(u)
                    if ob is None:
                        continue
                    wsp = ob[0:2] if i == 0 else ob[2:4]
                else:
                    pkt = _punkty_odniesien(v, nazwy)
                    if len(pkt) < 2:
                        continue
                    wsp = (min(p[i] for p in pkt), max(p[i] for p in pkt))
                k.dodaj(os3, *(_model_wzdluz(u, os3, w, os_widoku) for w in wsp))
            except (ValueError, RuntimeError, AttributeError, TypeError, IndexError):
                continue
    return k


# ---------------------------------------------------------------- dopasowanie do rzutu

def _wierzcholek(punkty, p, tol=.01):
    trafienia = [(dist(q, p), n) for n, q in punkty if dist(q, p) <= tol]
    return min(trafienia)[1] if trafienia else None


def _na_prostej(punkty, p, kier, tol=.01):
    """Wierzchołki rzutu leżące na prostej przez p o kierunku kier (2D)."""
    nx, ny = -kier[1], kier[0]
    return [(n, q) for n, q in punkty if abs((q[0] - p[0]) * nx + (q[1] - p[1]) * ny) <= tol]


def _rodzaj_rzutu(u, kier3):
    kx, ky = _dot(kier3, u.x), _dot(kier3, u.y)
    if abs(ky) <= 1e-6:
        return 'DistanceX'
    if abs(kx) <= 1e-6:
        return 'DistanceY'
    return 'Distance'


def dopasuj(v, u, punkty, p):
    """(rodzaj, refs, a, b) wymiaru natywnego dla pomiaru szkicu albo None."""
    pa = u.rzut(p.a)
    na = _wierzcholek(punkty, pa)
    if na is None:
        return None
    rodzaj = _rodzaj_rzutu(u, p.kierunek)
    if p.prosta is None:
        pb = u.rzut(p.b)
        nb = _wierzcholek(punkty, pb)
        if nb is None or nb == na:
            return None
        return rodzaj, (na, nb), pa, pb
    if rodzaj == 'Distance':
        return None  # odległość od ukośnej krawędzi — zostawiamy szkicowi
    kier = (_dot(p.prosta, u.x), _dot(p.prosta, u.y))
    if abs(kier[0]) + abs(kier[1]) <= 1e-9:
        return None
    i = 1 if rodzaj == 'DistanceX' else 0   # wzdłuż prostej: najkrótsza linia pomocnicza
    kandydaci = [(abs(q[i] - pa[i]), n, q) for n, q in _na_prostej(punkty, u.rzut(p.b), kier) if n != na]
    if not kandydaci:
        return None
    _, nb, pb = min(kandydaci)
    return rodzaj, (na, nb), pa, pb


def widoki_szkicu(widoki, normalna):
    from rt_izometria import pomocnicza
    wynik = []
    for v in widoki:
        if pomocnicza(v) or v.isDerivedFrom('TechDraw::DrawViewSection') or v.isDerivedFrom('TechDraw::DrawViewDetail'):
            continue
        try:
            u = Uklad(v)
        except (ValueError, RuntimeError, AttributeError):
            continue
        if abs(abs(_dot(u.d, normalna)) - 1) <= 1e-6:
            wynik.append((v, u))
    return wynik


def _klucz_pomiaru(u, rodzaj, a, b):
    os_widoku = 'x' if rodzaj == 'DistanceX' else 'y'
    os3 = u.x if os_widoku == 'x' else u.y
    i = 0 if os_widoku == 'x' else 1
    return os3, _model_wzdluz(u, os3, a[i], os_widoku), _model_wzdluz(u, os3, b[i], os_widoku)


# ---------------------------------------------------------------- tworzenie

def utworz(v, u, wpisy):
    """wpisy: [(rodzaj, refs, a, b, wartosc, opis)] → liczba dodanych natywnych wymiarów."""
    from rt_format_wymiaru import format_liczbowy
    from rt_plan_wymiarow import Wymiar
    from rt_warsztat import plan, utworz_wymiary
    from rt_wymiary import parametry_pisma
    s = u.s
    ob = _obwiednia(u)
    gotowe = []
    for j, (rodzaj, refs, a, b, wartosc, opis) in enumerate(wpisy):
        napis, fmt = format_liczbowy(wartosc, rodzaj)
        w = Wymiar(f'Szkic:{v.Name}:{j}', rodzaj, (a[0] * s, a[1] * s), (b[0] * s, b[1] * s), wartosc,
                   parametry_pisma()[0], napis, format_spec=fmt, strona=_strona(rodzaj, a, b, ob))
        gotowe.append((w, tuple(refs), f'{opis}: {napis}'))
    if not gotowe:
        return 0, []
    xy, brak = plan(v, [w for w, _, _ in gotowe], rygorystycznie=True)
    nowe = []
    uwagi = []
    for w, refs, opis in gotowe:
        if w.klucz not in xy:
            continue
        try:
            nowe.extend(utworz_wymiary(v, [(w, refs, opis)], xy))
        except Exception as e:
            uwagi.append(f'{v.Label}: {opis} — {e}')
    krok = max(5.0, 2.2 * parametry_pisma()[0])  # pas wymiarowy jak w planiście
    for d in sorted(nowe, key=lambda d: abs(float(getattr(d, _odsuniecie(d))))):
        przed_gabarytem(v, d, krok)
    dodano = len(nowe)
    if brak:
        uwagi.append(f'{v.Label}: wymiary bez miejsca na arkuszu — {len(brak)}.')
    return dodano, uwagi


def _strona(rodzaj, a, b, ob):
    """Strona obrysu bliższa obu punktom: tam linie pomocnicze są najkrótsze."""
    if rodzaj not in ('DistanceX', 'DistanceY') or ob is None:
        return ''
    if rodzaj == 'DistanceY':
        return 'lewo' if (a[0] + b[0]) / 2 <= (ob[0] + ob[1]) / 2 else 'prawo'
    return 'gora' if (a[1] + b[1]) / 2 >= (ob[2] + ob[3]) / 2 else 'dol'


def _odsuniecie(d):
    """Oś, wzdłuż której wymiar odsuwa się od rzutu: pionowy w X, poziomy w Y
    (gabaryt dodatku też ma Type DistanceX/DistanceY)."""
    return 'X' if str(d.Type) == 'DistanceY' else 'Y'


def przed_gabarytem(v, d, krok):
    """Wymiar szczegółowy bliżej rzutu, gabaryt dalej (PN-EN ISO 129-1).

    Gabaryt dodatku stoi przy obrysie, więc planista stawia nowy wymiar na jego
    linii albo za nim. Nowy wymiar przejmuje miejsce gabarytu, a gabaryt cofa się
    o jeden pas. Wymiarów użytkownika nie ruszamy.
    """
    from rt_warsztat import wymiary_widoku
    from rt_wymiary import postaw
    if str(d.Type) not in ('DistanceX', 'DistanceY'):
        return False
    os = _odsuniecie(d)
    wd = float(getattr(d, os))
    for e in wymiary_widoku(v):
        if not e.isDerivedFrom('TechDraw::DrawViewDimExtent') or not getattr(e, 'RTGabaryt', ''):
            continue
        if _odsuniecie(e) != os:
            continue
        we = float(getattr(e, os))
        if we * wd <= 0 or abs(wd) < abs(we) - 1e-6:
            continue  # inna strona albo nowy wymiar już stoi bliżej rzutu
        znak = 1 if we > 0 else -1
        nowe_e = znak * max(abs(wd), abs(we) + krok)
        postaw(e, (nowe_e, float(e.Y)) if os == 'X' else (float(e.X), nowe_e))
        postaw(d, (we, float(d.Y)) if os == 'X' else (float(d.X), we))
        return True
    return False


def wymiary_ze_szkicow(page, widoki, ob, klucze):
    from rt_warsztat import punkty_widoku
    from rt_wymiary_szkicu import pomiary_bryly
    pomiary = pomiary_bryly(ob)
    na_widok = {}
    pominiete = 0
    for p in pomiary:
        if p.rodzaj != 'odleglosc':
            continue  # średnice otworów opisuje automat (Ø z krotnością)
        for v, u in widoki_szkicu(widoki, p.normalna):
            dop = dopasuj(v, u, punkty_widoku(v), p)
            if dop is None:
                continue
            rodzaj, refs, a, b = dop
            if rodzaj != 'Distance':
                klucz = _klucz_pomiaru(u, rodzaj, a, b)
                if klucze.jest(*klucz):
                    break
                klucze.dodaj(*klucz)
            na_widok.setdefault(v.Name, (v, u, []))[2].append(
                (rodzaj, refs, a, b, p.wartosc, f'Ze szkicu {p.szkic}'))
            break
        else:
            pominiete += 1
    dodano, uwagi = 0, []
    for v, u, wpisy in na_widok.values():
        n, uw = utworz(v, u, wpisy)
        dodano += n
        uwagi += uw
    return dodano, pominiete, uwagi


# ---------------------------------------------------------------- położenie otworów bez szkicu

def _wymiar_srodka(v, nazwa_srodka, os_widoku):
    """Czy któryś wymiar rzutu w tym kierunku zaczepia o środek okręgu."""
    from rt_warsztat import wymiary_widoku
    typ = 'DistanceX' if os_widoku == 'x' else 'DistanceY'
    return any(str(d.Type) in (typ, 'Distance') and nazwa_srodka in [n for _, pod in d.References2D for n in pod]
               for d in wymiary_widoku(v))


def _baza_osiowa(u, punkty, cechy):
    """Środek głównej osi części obrotowej widocznej od czoła (wierzchołek rzutu) albo None."""
    for c in sorted(cechy, key=lambda c: -(c.srednica or 0)):
        if c.rodzaj != 'czop' or c.os is None or abs(abs(_dot(u.d, c.os.kierunek)) - 1) > 1e-4:
            continue
        koniec = max(c.zakres, key=lambda t: u.glebia(c.os.punkt_na(t)))
        srodek = widoczny_okrag(u, c.os.punkt_na(koniec), c.srednica / 2)
        if srodek is not None:
            n = _wierzcholek(punkty, srodek, .02)
            if n is not None:
                return n, srodek
    return None


def _baza_krawedzi(u, punkty, srodek, i, ob):
    """Wierzchołek prostej krawędzi obrysu najbliższej środkowi otworu w osi i, albo None.

    Wierzchołek musi kończyć prosty odcinek leżący na boku obrysu — punkt szwu
    okręgu na obwiedni koła nie jest bazą wymiarową."""
    lo, hi = (ob[0], ob[1]) if i == 0 else (ob[2], ob[3])
    for krawedz in sorted((lo, hi), key=lambda k: abs(srodek[i] - k)):
        boki = [(a, b) for a, b in u.odcinki() if abs(a[i] - krawedz) <= .01 and abs(b[i] - krawedz) <= .01]
        konce = [p for a, b in boki for p in (a, b)]
        kand = [(abs(q[1 - i] - srodek[1 - i]), n, q) for n, q in punkty
                if any(dist(q, k) <= .01 for k in konce)]
        if kand:
            _, n, q = min(kand)
            return n, q
    return None


def polozenia_otworow(page, widoki, cechy, klucze):
    """Otwory bez wymiaru położenia: od osi części obrotowej, a w płycie od najbliższej
    prostej krawędzi obrysu. Otwory szyków i wzorów opisuje rozstaw, nie położenie."""
    from rt_warsztat import punkty_widoku
    otwory = [c for c in cechy if c.rodzaj in ('otwor', 'gwint') and not c.dane.get('osiowy')
              and not c.dane.get('szyk') and c.os is not None and c.zakres is not None]
    w_wzorach = {i for c in cechy if c.rodzaj == 'wzor_otworow' for i in c.sciany}
    otwory = [c for c in otwory if not set(c.sciany) & w_wzorach]
    dodano, uwagi = 0, []
    for v in widoki:
        if v.isDerivedFrom('TechDraw::DrawViewSection') or v.isDerivedFrom('TechDraw::DrawViewDetail'):
            continue
        try:
            u = Uklad(v)
        except (ValueError, RuntimeError, AttributeError):
            continue
        punkty = punkty_widoku(v)
        ob = _obwiednia(u)
        if ob is None:
            continue
        baza_osi = _baza_osiowa(u, punkty, cechy)
        wpisy = []
        widziane = 0
        for c in otwory:
            if abs(abs(_dot(u.d, c.os.kierunek)) - 1) > 1e-4:
                continue
            koniec = max(c.zakres, key=lambda t: u.glebia(c.os.punkt_na(t)))
            srodek = widoczny_okrag(u, c.os.punkt_na(koniec), c.srednica / 2)
            if srodek is None:
                continue
            ns = _wierzcholek(punkty, srodek, .02)
            if ns is None:
                continue
            widziane += 1
            for i, os_widoku in ((0, 'x'), (1, 'y')):
                if _wymiar_srodka(v, ns, os_widoku):
                    continue
                if baza_osi is not None:
                    nb, pb = baza_osi
                    if abs(srodek[i] - pb[i]) <= TOL_MM:
                        continue  # otwór na osi symetrii części
                else:
                    if abs(srodek[i] - (ob[2 * i] + ob[2 * i + 1]) / 2) <= TOL_MM:
                        continue  # na osi symetrii obrysu — położenie wynika z osi
                    baza = _baza_krawedzi(u, punkty, srodek, i, ob)
                    if baza is None:
                        continue
                    nb, pb = baza
                rodzaj = 'DistanceX' if i == 0 else 'DistanceY'
                klucz = _klucz_pomiaru(u, rodzaj, srodek, pb)
                if klucze.jest(*klucz):
                    continue
                klucze.dodaj(*klucz)
                wpisy.append((rodzaj, (ns, nb), srodek, pb, abs(srodek[i] - pb[i]), 'Położenie otworu'))
        if wpisy:
            n, uw = utworz(v, u, wpisy)
            dodano += n
            uwagi += uw
        if widziane:
            break  # położenia na pierwszym rzucie, który pokazuje otwory od czoła
    return dodano, uwagi


# ---------------------------------------------------------------- całość

def uzupelnij_wymiary(strony, obs, rozpoznania):
    """Wymiary ze szkiców, potem brakujące położenia otworów. Zwraca uwagi raportu."""
    from rt_bryla import ten_sam
    from rt_warsztat import widoki_strony
    uwagi = []
    for src, r in zip(obs, rozpoznania):
        for page in strony:
            widoki = [v for v in widoki_strony(page) if any(ten_sam(o, src) for o in (getattr(v, 'Source', ()) or ()))]
            if not widoki:
                continue
            klucze = klucze_arkusza(page)
            try:
                n, pominiete, uw = wymiary_ze_szkicow(page, widoki, src, klucze)
                uwagi += uw
                if n:
                    uwagi.append(f'{page.Label}: wymiary ze szkicu — {n}.')
                m, uw = polozenia_otworow(page, widoki, r.cechy, klucze)
                uwagi += uw
                if m:
                    uwagi.append(f'{page.Label}: położenie otworów od krawędzi — {m}.')
            except Exception as e:
                uwagi.append(f'{page.Label}: wymiary ze szkicu pominięte ({type(e).__name__}: {e}).')
            break  # jeden arkusz na bryłę: kolejne to przekroje uzupełniające
    return uwagi


def potwierdzone_polozenia(v, zs, odcinki, punkty, luki, sprawdz, stan):
    """Odczytaj dwie istniejące współrzędne tej samej osi względem obrysu."""
    import Part
    from rt_plan_calego import Odcinek, Pomiar, klucz_otworu
    from rt_zgodnosc import krawedzie_rzutu
    from rt_powiazania import RODZAJE_OTWOROW, TOL_POZ, rownolegle
    from rt_warsztat import refs_wymiaru, wymiary_widoku

    if not odcinki:
        # Dowodem bazy są współrzędne widocznego odcinka. Natywny indeks
        # odczytujemy i sprawdzamy dla wierzchołka wymiaru, nie dla odcinka.
        skala = float(v.getScale())
        odcinki = [Odcinek('', *((p.Point.x / skala, p.Point.y / skala) for p in e.Vertexes))
                   for e in krawedzie_rzutu(v.getVisibleEdges)
                   if isinstance(e.Curve, (Part.Line, Part.LineSegment)) and len(e.Vertexes) == 2]
    if not odcinki:
        return
    skrajne = [(min(p[i] for o in odcinki for p in (o.a, o.b)),
                max(p[i] for o in odcinki for p in (o.a, o.b))) for i in (0, 1)]
    wymiary = [d for d in wymiary_widoku(v) if str(d.Type) in ('DistanceX', 'DistanceY')]
    if len(wymiary) < 2:
        return
    u = Uklad(v)
    okregi = u.okregi()
    osie = [(z, u.rzut(z.punkt_osi)) for z in zs if rownolegle(z.os, u.d)]
    for z, srodek in osie:
        if z.rodzaj not in RODZAJE_OTWOROW:
            continue
        if sum(dist(srodek, inny) <= TOL_POZ for _, inny in osie) != 1:
            continue
        if not any(dist(srodek, (x, y)) <= TOL_POZ and
                   any(abs(r - stopien.promien) <= TOL_POZ for stopien in z.stopnie)
                   for x, y, r in okregi):
            continue
        ns = [r for r, p in punkty if dist(p, srodek) <= TOL_POZ]
        if len(ns) != 1 or any(dist(p, srodek) <= TOL_POZ for o in odcinki for p in (o.a, o.b)):
            continue
        klucz = klucz_otworu(z)
        gotowe = []
        for i, typ in enumerate(('DistanceX', 'DistanceY')):
            bazy = {r: p for r, p in punkty if r != ns[0] and
                    any(abs(p[i] - b) <= TOL_POZ for b in skrajne[i]) and
                    any(abs(o.a[i] - o.b[i]) <= TOL_POZ and
                        min(dist(p, o.a), dist(p, o.b)) <= TOL_POZ for o in odcinki)}
            for d in wymiary:
                refs = refs_wymiaru(d, v)
                if str(d.Type) != typ or len(refs) != 2 or ns[0] not in refs:
                    continue
                baza = next((r for r in refs if r in bazy), None)
                if baza is None:
                    continue
                p = bazy[baza]
                wartosc = abs(p[i] - srodek[i])
                q = Pomiar(('polozenie', klucz, i, 'obrys'), typ, (ns[0], baza), srodek, p, wartosc)
                if wartosc > TOL_POZ and sprawdz(v, q) and stan(v, q, luki) == 'potwierdzony':
                    gotowe.append(q)
                    break
        if len(gotowe) == 2:
            yield from gotowe
