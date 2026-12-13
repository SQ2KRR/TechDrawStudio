"""Rozpoznawanie cech bryły z BREP: otwory, gwinty, czopy, fazy, wielowypusty, wzory otworów, moletowanie.

Działa na ścianach bryły, a nie na krawędziach rzutu, więc wynik nie zależy od
kierunku patrzenia. Gwint i moletowanie pochodzą z jawnych danych modelu
(PartDesign::Hole, Surface Studio); geometria wskazuje tylko, której ściany dotyczą.
Średnica otworu pod gwint bez takich danych trafia do raportu jako podpowiedź,
nigdy na rysunek.
"""
from dataclasses import dataclass, field
from math import atan2, degrees, isfinite, pi, sqrt

TOL = 1e-6
TOL_OSI = 1e-4
# Otwory pod gwint metryczny zwykły (ISO 2306, wiertło zalecane).
WIERTLA_POD_GWINT = {1.6: 'M2', 2.05: 'M2,5', 2.5: 'M3', 3.3: 'M4', 4.2: 'M5', 5.0: 'M6',
                     6.8: 'M8', 8.5: 'M10', 10.2: 'M12', 12.0: 'M14', 14.0: 'M16',
                     15.5: 'M18', 17.5: 'M20', 21.0: 'M24'}
# Szereg podziałek moletowania DIN 82.
PODZIALKI_DIN82 = (0.5, 0.6, 0.8, 1.0, 1.2, 1.6)
KODY_MOLETU = {'molet_raa': 'RAA', 'molet_rbl': 'RBL', 'molet_rbr': 'RBR', 'molet_rge': 'RGE',
               'molet_rgv': 'RGV', 'molet_rke': 'RKE', 'molet_rkv': 'RKV'}
NAZWY_MOLETU = {'RAA': 'prosty', 'RBL': 'skośny lewy', 'RBR': 'skośny prawy', 'RGE': 'krzyżowy wypukły',
                'RGV': 'krzyżowy wklęsły', 'RKE': 'krzyżowy prosty wypukły', 'RKV': 'krzyżowy prosty wklęsły'}


def liczba(v, miejsca=2):
    """Zapis polski bez zbędnych zer: 2.50 → 2,5; 20.0 → 20."""
    t = f'{v:.{miejsca}f}'.rstrip('0').rstrip('.') if miejsca else f'{v:.0f}'
    return t.replace('.', ',') if t not in ('-0', '') else '0'


@dataclass(frozen=True)
class Os:
    punkt: tuple
    kierunek: tuple

    def rzut(self, p):
        """Położenie punktu wzdłuż osi."""
        return sum((a - b) * c for a, b, c in zip(p, self.punkt, self.kierunek))

    def odleglosc(self, p):
        t = self.rzut(p)
        q = tuple(a + t * c for a, c in zip(self.punkt, self.kierunek))
        return sqrt(sum((a - b) ** 2 for a, b in zip(p, q)))

    def punkt_na(self, t):
        return tuple(a + t * c for a, c in zip(self.punkt, self.kierunek))


@dataclass
class Cecha:
    rodzaj: str
    opis: str
    sciany: tuple = ()
    os: Os = None
    srednica: float = None
    zakres: tuple = None          # (t0, t1) wzdłuż osi
    dane: dict = field(default_factory=dict)

    @property
    def dlugosc(self):
        return None if self.zakres is None else self.zakres[1] - self.zakres[0]


# ---------------------------------------------------------------- wektory

def _v(p):
    return (float(p[0]), float(p[1]), float(p[2]))


def _norm(v):
    d = sqrt(sum(a * a for a in v))
    if d <= TOL:
        raise ValueError('Wektor zerowy.')
    return tuple(a / d for a in v)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _srodek_parametrow(f):
    u0, u1, v0, v1 = f.ParameterRange
    return (u0 + u1) / 2, (v0 + v1) / 2


def _kanon(d):
    """Kierunek osi bez znaku: pierwsza niezerowa składowa dodatnia."""
    d = _norm(d)
    for a in d:
        if abs(a) > TOL_OSI:
            return d if a > 0 else tuple(-x for x in d)
    return d


def ta_sama_os(a, b, tol=1e-3):
    return abs(abs(_dot(a.kierunek, b.kierunek)) - 1) <= TOL_OSI and a.odleglosc(b.punkt) <= tol


# ---------------------------------------------------------------- materiał

class Probnik:
    """Zapytania „czy punkt w materiale” z pamięcią; isInside bywa kosztowne."""

    def __init__(self, ksztalt):
        self.k = ksztalt
        self.pamiec = {}

    def wewnatrz(self, p):
        klucz = tuple(round(a, 6) for a in p)
        if klucz not in self.pamiec:
            import FreeCAD as App
            self.pamiec[klucz] = bool(self.k.isInside(App.Vector(*p), 1e-7, False))
        return self.pamiec[klucz]


def strona_walca(f, os, r, probnik):
    """'wewnetrzna' (otwór) albo 'zewnetrzna' (czop); głosowanie kilku próbek."""
    u0, u1, v0, v1 = f.ParameterRange
    krok = min(.05, max(r * .01, 2e-3))
    glosy = {'wewnetrzna': 0, 'zewnetrzna': 0}
    for fu in (.23, .5, .77):
        for fv in (.31, .69):
            q = _v(f.valueAt(u0 + (u1 - u0) * fu, v0 + (v1 - v0) * fv))
            t = os.rzut(q)
            c = os.punkt_na(t)
            try:
                rad = _norm(tuple(a - b for a, b in zip(q, c)))
            except ValueError:
                continue
            za = probnik.wewnatrz(tuple(a + krok * b for a, b in zip(q, rad)))
            przed = probnik.wewnatrz(tuple(a - krok * b for a, b in zip(q, rad)))
            if za and not przed:
                glosy['wewnetrzna'] += 1
            elif przed and not za:
                glosy['zewnetrzna'] += 1
    if not any(glosy.values()):
        return None
    return max(glosy, key=glosy.get)


def zakres_osiowy(f, os):
    ts = [os.rzut(_v(v.Point)) for v in f.Vertexes]
    if len(ts) < 2:
        # Pełny walec bez wierzchołków granicznych: zakres z obwiedni próbek.
        u0, u1, v0, v1 = f.ParameterRange
        ts = [os.rzut(_v(f.valueAt(u, v))) for u in (u0, (u0 + u1) / 2) for v in (v0, v1)]
    return min(ts), max(ts)


# ---------------------------------------------------------------- analiza

class Rozpoznanie:
    def __init__(self, ksztalt, *, zrodlo=None):
        self.k = ksztalt
        self.zrodlo = zrodlo
        self.probnik = Probnik(ksztalt)
        self.cechy = []
        self.uwagi = []
        self._walce = None

    # -- powierzchnie walcowe pogrupowane według osi i średnicy
    def walce(self):
        if self._walce is not None:
            return self._walce
        import Part
        grupy = []
        for i, f in enumerate(self.k.Faces):
            s = f.Surface
            if not isinstance(s, Part.Cylinder):
                continue
            r = float(s.Radius)
            os = Os(_v(s.Center), _kanon(_v(s.Axis)))
            strona = strona_walca(f, os, r, self.probnik)
            if strona is None:
                continue
            t0, t1 = zakres_osiowy(f, os)
            for g in grupy:
                if g['strona'] == strona and abs(g['r'] - r) <= 1e-4 and ta_sama_os(g['os'], os):
                    g['sciany'].append(i)
                    g['pole'] += f.Area
                    break
            else:
                grupy.append(dict(os=os, r=r, strona=strona, sciany=[i], t0=t0, t1=t1, pole=f.Area))
        # Zakres osiowy w układzie osi grupy (osie ścian mogą mieć inne punkty bazowe).
        for g in grupy:
            ts = []
            for i in g['sciany']:
                ts.extend(zakres_osiowy(self.k.Faces[i], g['os']))
            g['t0'], g['t1'] = min(ts), max(ts)
        self._walce = grupy
        return grupy

    def os_glowna(self):
        """Oś części obrotowej: największe pole zewnętrznych walców na wspólnej osi."""
        osie = []
        for g in self.walce():
            if g['strona'] != 'zewnetrzna':
                continue
            for o in osie:
                if ta_sama_os(o['os'], g['os']):
                    o['pole'] += g['pole']
                    break
            else:
                osie.append(dict(os=g['os'], pole=g['pole']))
        if not osie:
            return None
        o = max(osie, key=lambda x: x['pole'])
        zewn = sum(g['pole'] for g in self.walce() if g['strona'] == 'zewnetrzna')
        return o['os'] if o['pole'] >= .6 * zewn else None

    def otwarty(self, os, t, kierunek):
        """Czy oś wychodzi z materiału za końcem t (kierunek ±1)."""
        bb = self.k.BoundBox
        zasieg = sqrt(bb.XLength ** 2 + bb.YLength ** 2 + bb.ZLength ** 2) + 1
        for d in (.05, .5, 2., zasieg):
            if self.probnik.wewnatrz(os.punkt_na(t + kierunek * d)):
                return False
        return True

    def analizuj(self, gwinty=(), molety=()):
        """gwinty: [(GwintMetryczny, Os, promień rdzenia, w_szyku)], molety: [(nr_sciany, dane)]."""
        self.cechy = []
        glowna = self.os_glowna()
        self._otwory(gwinty, glowna)
        self._czopy(glowna)
        self._fazy()
        self._fazy_plaskie()
        self._okresowe()
        self._wzory_otworow()
        self._molety(molety)
        return self.cechy

    # -- otwory i gwinty
    def _otwory(self, gwinty, glowna):
        uzyte = set()
        for g in sorted(self.walce(), key=lambda x: x['r']):
            if g['strona'] != 'wewnetrzna':
                continue
            os = g['os']
            d = 2 * g['r']
            t0, t1 = g['t0'], g['t1']
            przelotowy = self.otwarty(os, t0, -1) and self.otwarty(os, t1, 1)
            ce = Cecha('otwor', '', tuple(g['sciany']), os, d, (t0, t1), dict(przelotowy=przelotowy))
            if glowna is not None and ta_sama_os(os, glowna):
                ce.dane['osiowy'] = True
                ce.dane['d_glowna'] = 2 * max((x['r'] for x in self.walce() if x['strona'] == 'zewnetrzna'
                                               and ta_sama_os(x['os'], glowna)), default=0)
            if ce.dane.get('osiowy') and not przelotowy:
                # Kieszeń między ścianą a piastą: czop współosiowy wewnątrz tego samego zakresu.
                piasty = [x for x in self.walce() if x['strona'] == 'zewnetrzna' and x['r'] < g['r'] - 1e-3
                          and ta_sama_os(x['os'], os) and x['t0'] <= t1 + 1e-3 and x['t1'] >= t0 - 1e-3
                          and min(x['t1'], t1) - max(x['t0'], t0) >= .5 * (t1 - t0)]
                if piasty:
                    ce.dane['piasta'] = 2 * max(x['r'] for x in piasty)
            for nr, (gw, os_g, r_rdz, szyk) in enumerate(gwinty):
                if nr in uzyte or abs(r_rdz - g['r']) > 1e-3:
                    continue
                dokladnie = ta_sama_os(Os(_v(os_g.punkt), _kanon(os_g.kierunek)), os, 1e-2)
                # Kopie z szyku mają tę samą średnicę rdzenia; kierunek może się obrócić (szyk kołowy).
                if dokladnie or szyk:
                    ce.rodzaj = 'gwint'
                    ce.dane['gwint'] = gw
                    if dokladnie and not szyk:
                        uzyte.add(nr)
                    break
            ce.opis = self.opis_otworu(ce)
            if ce.rodzaj == 'otwor' and not (ce.dane.get('osiowy') and ce.dane.get('przelotowy')):
                m = next((m for w, m in WIERTLA_POD_GWINT.items() if abs(w - d) <= .02), None)
                if m:
                    ce.dane['podpowiedz'] = m
                    self.uwagi.append(f'Otwór Ø{liczba(d)} ma średnicę wiertła pod gwint {m}. '
                                      'Brak danych gwintu w historii modelu — sprawdź i opisz ręcznie.')
            self.cechy.append(ce)

    def opis_otworu(self, ce):
        dl = ce.dlugosc
        if ce.rodzaj == 'gwint':
            return 'gwint ' + napis_gwintu(ce.dane['gwint'], None if ce.dane.get('przelotowy') else dl)
        rodz = 'otwór przelotowy' if ce.dane.get('przelotowy') else 'otwór nieprzelotowy'
        if ce.dane.get('piasta'):
            return (f'wybranie pierścieniowe Ø{liczba(ce.srednica)}/Ø{liczba(ce.dane["piasta"])}'
                    + ('' if ce.dane.get('przelotowy') else f', gł. {liczba(dl)}'))
        if ce.dane.get('osiowy'):
            duzy = ce.dane.get('d_glowna') and ce.srednica >= .3 * ce.dane['d_glowna']
            rodz = 'wytoczenie' if duzy else 'otwór osiowy nieprzelotowy'
            if ce.dane.get('przelotowy'):
                rodz = 'otwór osiowy przelotowy'
        return f'{rodz} Ø{liczba(ce.srednica)}' + ('' if ce.dane.get('przelotowy') else f', gł. {liczba(dl)}')

    # -- czopy zewnętrzne części obrotowej
    def _czopy(self, glowna):
        if glowna is None:
            return
        for g in sorted(self.walce(), key=lambda x: -x['r']):
            if g['strona'] != 'zewnetrzna' or not ta_sama_os(g['os'], glowna):
                continue
            self.cechy.append(Cecha('czop', f'czop Ø{liczba(2 * g["r"])} × {liczba(g["t1"] - g["t0"])}',
                                    tuple(g['sciany']), g['os'], 2 * g['r'], (g['t0'], g['t1'])))

    # -- fazy stożkowe
    def _fazy(self):
        import Part
        for i, f in enumerate(self.k.Faces):
            s = f.Surface
            if not isinstance(s, Part.Cone):
                continue
            os = Os(_v(s.Apex), _kanon(_v(s.Axis)))
            t0, t1 = zakres_osiowy(f, os)
            dl = t1 - t0
            kat = abs(degrees(float(s.SemiAngle)))
            promienie = [os.odleglosc(_v(v.Point)) for v in f.Vertexes] or [0.]
            dr = max(promienie) - min(promienie)
            if dl <= TOL or dr <= TOL:
                continue
            # Faza: krótki stożek. Dłuższe stożki opisuje profil obrotowy.
            if max(dl, dr) <= 5 and abs(kat - 45) <= .5:
                opis = f'faza {liczba(dl)} × 45°'
            elif max(dl, dr) <= 5:
                opis = f'faza {liczba(dl)} × {liczba(90 - kat if kat > 45 else kat, 1)}°'
            else:
                opis = f'stożek {liczba(2 * kat, 1)}°, Ø{liczba(2 * max(promienie))}/Ø{liczba(2 * min(promienie))}'
            # Promień przy każdym końcu zakresu — potrzebny do wskazania linii fazy w rzucie.
            r_t0 = min(f.Vertexes, key=lambda v: abs(os.rzut(_v(v.Point)) - t0))
            r_t1 = min(f.Vertexes, key=lambda v: abs(os.rzut(_v(v.Point)) - t1))
            self.cechy.append(Cecha('faza' if 'faza' in opis else 'stozek', opis, (i,), os,
                                    2 * max(promienie), (t0, t1),
                                    dict(kat=kat, nogi=(dl, dr), promienie=(os.odleglosc(_v(r_t0.Point)),
                                                                          os.odleglosc(_v(r_t1.Point))))))

    # -- fazy krawędzi płaskich ścian
    def _sasiad(self, krawedz, pomin):
        """Ściana (indeks, obiekt) przylegająca do krawędzi, inna niż pomin."""
        for j, g in enumerate(self.k.Faces):
            if j != pomin and any(krawedz.isSame(e) for e in g.Edges):
                return j, g
        return None, None

    def _fazy_plaskie(self):
        """Faza na krawędzi dwóch płaszczyzn: płaska czworokątna ściana, której dwie
        przeciwległe krawędzie stykają się z płaszczyznami tworzącymi wypukły narożnik.

        Nogi fazy liczymy od linii narożnika (przecięcie tych płaszczyzn), więc
        5 × 45° wynika z geometrii, a nie z nazwy operacji Chamfer.
        """
        import Part
        bb = self.k.BoundBox
        limit = max(10., .2 * bb.DiagonalLength)
        for i, f in enumerate(self.k.Faces):
            if not isinstance(f.Surface, Part.Plane) or len(f.Edges) != 4:
                continue
            if not all(isinstance(e.Curve, Part.Line) for e in f.Edges):
                continue
            faza = self._noga_fazy(i, f, limit)
            if faza is not None:
                self.cechy.append(faza)

    def _noga_fazy(self, i, f, limit):
        import Part
        nf = _norm(_v(f.normalAt(*_srodek_parametrow(f))))
        from itertools import combinations
        for e1, e2 in combinations(f.Edges, 2):
            t = _norm(_v(e1.Curve.Direction))
            if abs(abs(_dot(t, _norm(_v(e2.Curve.Direction)))) - 1) > 1e-6:
                continue
            ja, fa = self._sasiad(e1, i)
            jb, fb = self._sasiad(e2, i)
            if fa is None or fb is None or not all(isinstance(g.Surface, Part.Plane) for g in (fa, fb)):
                continue
            na = _norm(_v(fa.normalAt(*_srodek_parametrow(fa))))
            nb = _norm(_v(fb.normalAt(*_srodek_parametrow(fb))))
            # Narożnik wypukły: normalne sąsiadów rozchodzą się, faza patrzy między nie.
            if _dot(nf, na) <= TOL or _dot(nf, nb) <= TOL or abs(_dot(na, nb)) > .98:
                continue
            p1 = _v(e1.valueAt(e1.FirstParameter))
            p2 = _v(e2.valueAt(e2.FirstParameter))
            w = tuple(q - p for p, q in zip(p1, p2))
            w = tuple(x - _dot(w, t) * y for x, y in zip(w, t))  # część prostopadła do krawędzi
            # Dla narożnika prostego: w = noga_b·(−na) + noga_a·nb.
            noga_a, noga_b = abs(_dot(w, nb)), abs(_dot(w, na))
            if abs(_dot(na, nb)) > 1e-6 or not (TOL < noga_a <= limit and TOL < noga_b <= limit):
                continue
            kat = degrees(atan2(noga_b, noga_a))
            if abs(noga_a - noga_b) <= 1e-3:
                opis = f'faza {liczba(noga_a)} × 45°'
            else:
                opis = f'faza {liczba(noga_a)} × {liczba(noga_b)}'
            s1 = _v(e1.CenterOfMass); s2 = _v(e2.CenterOfMass)
            return Cecha('faza', opis, (i,), None, None, None,
                         dict(plaska=True, nogi=(noga_a, noga_b), kat=kat, kierunek=t,
                              punkty=(s1, s2), dlugosc=float(e1.Length), sasiednie=(ja, jb)))
        return None

    # -- wielowypusty i uzębienia: równe ściany rozłożone wokół osi
    def _okresowe(self):
        import Part
        osie = [g['os'] for g in self.walce()]
        glowna = self.os_glowna()
        if glowna is not None:
            osie.insert(0, glowna)
        unikalne = []
        for o in osie:
            if not any(ta_sama_os(o, u) for u in unikalne):
                unikalne.append(o)
        widziane = set()
        for os in unikalne:
            grupy = {}
            for i, f in enumerate(self.k.Faces):
                if i in widziane or isinstance(f.Surface, (Part.Cylinder, Part.Cone)):
                    continue
                if isinstance(f.Surface, Part.Plane) and abs(_dot(_v(f.Surface.Axis), os.kierunek)) > 1e-3:
                    continue  # płaszczyzny poprzeczne nie tworzą zębów
                c = _v(f.CenterOfMass)
                r = os.odleglosc(c)
                if r <= 1e-3:
                    continue
                klucz = (round(f.Area, 4), round(r, 3), round(os.rzut(c), 3))
                grupy.setdefault(klucz, []).append(i)
            kandydaci = [v for v in grupy.values() if len(v) >= 6 and self._rowne_katy(os, v)]
            if not kandydaci:
                continue
            z = min(len(v) for v in kandydaci)
            sciany = tuple(sorted({i for v in kandydaci for i in v}))
            widziane.update(sciany)
            rmax = max(os.odleglosc(_v(p.Point)) for i in sciany for p in self.k.Faces[i].Vertexes)
            rmin = min(os.odleglosc(_v(p.Point)) for i in sciany for p in self.k.Faces[i].Vertexes)
            # Tuż pod kołem stóp: materiał → uzębienie zewnętrzne, pustka → wielowypust w otworze.
            t = sum(os.rzut(_v(self.k.Faces[i].CenterOfMass)) for i in sciany) / len(sciany)
            kier = _norm(_cross(os.kierunek, (1, 0, 0) if abs(os.kierunek[0]) < .9 else (0, 1, 0)))
            p_wew = tuple(a + b * (rmin - min(.2, rmin * .1)) for a, b in zip(os.punkt_na(t), kier))
            wewnetrzne = not self.probnik.wewnatrz(p_wew)
            t0 = min(os.rzut(_v(p.Point)) for i in sciany for p in self.k.Faces[i].Vertexes)
            t1 = max(os.rzut(_v(p.Point)) for i in sciany for p in self.k.Faces[i].Vertexes)
            rodzaj = 'wielowypust wewnętrzny' if wewnetrzne else 'uzębienie zewnętrzne'
            self.cechy.append(Cecha('wielowypust', f'{rodzaj} z = {z}, Ø{liczba(2 * rmax)}/Ø{liczba(2 * rmin)}, dł. {liczba(t1 - t0)}',
                                    sciany, os, 2 * rmax, (t0, t1), dict(z=z, wewnetrzne=wewnetrzne, d_min=2 * rmin)))

    def _rowne_katy(self, os, sciany):
        import math
        x = _norm(_cross(os.kierunek, (1, 0, 0) if abs(os.kierunek[0]) < .9 else (0, 1, 0)))
        y = _cross(os.kierunek, x)
        katy = []
        for i in sciany:
            c = _v(self.k.Faces[i].CenterOfMass)
            q = tuple(a - b for a, b in zip(c, os.punkt_na(os.rzut(c))))
            katy.append(math.atan2(_dot(q, y), _dot(q, x)) % (2 * pi))
        katy.sort()
        kroki = [b - a for a, b in zip(katy, katy[1:])] + [katy[0] + 2 * pi - katy[-1]]
        sredni = 2 * pi / len(katy)
        return all(abs(k - sredni) <= sredni * .08 for k in kroki)

    # -- wzory otworów na okręgu podziałowym
    def _wzory_otworow(self):
        otwory = [c for c in self.cechy if c.rodzaj in ('otwor', 'gwint') and not c.dane.get('osiowy')]
        glowna = self.os_glowna()
        rozpatrzone = set()
        for a in otwory:
            if id(a) in rozpatrzone:
                continue
            podobne = [b for b in otwory if abs(b.srednica - a.srednica) <= 1e-3
                       and abs(abs(_dot(b.os.kierunek, a.os.kierunek)) - 1) <= TOL_OSI and b.rodzaj == a.rodzaj]
            if len(podobne) < 2:
                continue
            for b in podobne:
                rozpatrzone.add(id(b))
            opis = f'{len(podobne)}× ' + podobne[0].opis
            dane = dict(liczba=len(podobne))
            if glowna is not None and abs(abs(_dot(glowna.kierunek, a.os.kierunek)) - 1) <= TOL_OSI:
                rs = [glowna.odleglosc(b.os.punkt) for b in podobne]
                if max(rs) - min(rs) <= 1e-3 and rs[0] > 1e-3:
                    opis += f' na Ø{liczba(2 * rs[0])} (PCD)'
                    dane['pcd'] = 2 * rs[0]
            self.cechy.append(Cecha('wzor_otworow', opis, tuple(i for b in podobne for i in b.sciany),
                                    a.os, a.srednica, None, dane))

    # -- moletowanie z metadanych Surface Studio
    def _molety(self, molety):
        import Part
        for nr, dane in molety:
            if not 0 <= nr < len(self.k.Faces):
                continue
            f = self.k.Faces[nr]
            s = f.Surface
            if not isinstance(s, Part.Cylinder):
                self.cechy.append(Cecha('faktura', opis_faktury(dane), (nr,), None, None, None, dict(dane)))
                continue
            os = Os(_v(s.Center), _kanon(_v(s.Axis)))
            t0, t1 = zakres_osiowy(f, os)
            d = 2 * float(s.Radius)
            self.cechy.append(Cecha('moletowanie', napis_moletu(dane, d), (nr,), os, d, (t0, t1), dict(dane)))


# ---------------------------------------------------------------- napisy

def napis_gwintu(g, glebokosc=None, *, klasa=True):
    """M3 – 6H, gł. 13. Gwint zwykły bez skoku, drobnozwojowy ze skokiem (ISO 965)."""
    from rt_dane_gwintow import SKOKI_ZWYKLE
    zwykly = abs(SKOKI_ZWYKLE.get(round(g.srednica, 2), -1) - g.skok) <= 1e-6
    t = 'M' + liczba(g.srednica) + ('' if zwykly else ' × ' + liczba(g.skok))
    if g.lewy:
        t += ' LH'
    if klasa and g.klasa:
        t += ' – ' + g.klasa
    if glebokosc:
        t += ', gł. ' + liczba(glebokosc)
    return t


def dane_moletu(parametry):
    """Słownik z ScianyJSON → kod DIN 82, podziałka, kierunek."""
    wzor = str(parametry.get('wzor', ''))
    p = parametry.get('podzialka')
    p = float(p) if isinstance(p, (int, float)) and isfinite(p) and p > 0 else None
    m = parametry.get('margines')
    m = float(m) if isinstance(m, (int, float)) and isfinite(m) and m >= 0 else 0.
    return dict(wzor=wzor, kod=KODY_MOLETU.get(wzor), podzialka=p,
                kierunek=str(parametry.get('kierunek', '')),
                amplituda=parametry.get('amplituda'), margines=m)


def napis_moletu(dane, srednica=None, *, krotki=False):
    kod = dane.get('kod')
    p = dane.get('podzialka')
    if kod and p:
        din = any(abs(p - q) <= 1e-6 for q in PODZIALKI_DIN82)
        # Zapis podziałki jak w DIN 82: zawsze z miejscem dziesiętnym (RGE 1,0).
        pz = f'{p:.1f}'.replace('.', ',') if abs(p * 10 - round(p * 10)) <= 1e-9 else liczba(p)
        if krotki:
            return f'{kod} {pz}' + (' DIN 82' if din else '')
        t = f'Moletowanie {kod} {pz}' + (' DIN 82' if din else f' (p = {liczba(p)} mm, poza szeregiem DIN 82)')
        return t + (f' na Ø{liczba(srednica)}' if srednica else '')
    return opis_faktury(dane)


def opis_faktury(dane):
    wzor = str(dane.get('wzor', '') or 'faktura').replace('_', ' ')
    p = dane.get('podzialka')
    return f'Faktura Surface Studio: {wzor}' + (f', p = {liczba(p)} mm' if p else '')


# ---------------------------------------------------------------- dane modelu FreeCAD

def _osie_hole(o):
    """Osie otworów operacji Hole: każdy okrąg szkicu (nie tylko pojedynczy)."""
    import FreeCAD as App
    import Part
    profil = o.Profile[0] if isinstance(o.Profile, (list, tuple)) else o.Profile
    if profil is None or profil.TypeId != 'Sketcher::SketchObject':
        return []
    pl = profil.getGlobalPlacement()
    n = _norm(_v(pl.Rotation.multVec(App.Vector(0, 0, 1))))
    wynik = []
    for i, g in enumerate(profil.Geometry):
        if profil.getConstruction(i) or not isinstance(g, Part.Circle):
            continue
        c = g.Location if hasattr(g, 'Location') else g.Center
        wynik.append(Os(_v(pl.multVec(c)), n))
    return wynik


def _w_szyku(o):
    """Operacja powielona szykiem PartDesign (kołowym, liniowym, lustrem)."""
    for u in getattr(o, 'InList', ()):
        if u.TypeId in ('PartDesign::PolarPattern', 'PartDesign::LinearPattern', 'PartDesign::Mirrored',
                        'PartDesign::MultiTransform') and o in list(getattr(u, 'Originals', ()) or ()):
            return True
    return False


def gwinty_modelu(zrodlo):
    """[(GwintMetryczny, Os, promień rdzenia, w_szyku)] z historii PartDesign::Hole źródła."""
    from rt_dane_gwintow import historia
    wynik = []
    doc = zrodlo.Document
    for g in historia([zrodlo]):
        o = doc.getObject(g.operacja)
        try:
            r = float(o.Diameter.Value) / 2
            osie = _osie_hole(o)
            szyk = _w_szyku(o)
        except (ValueError, AttributeError, TypeError, RuntimeError, IndexError):
            continue
        if isfinite(r) and 0 < 2 * r <= g.srednica:
            for os in osie:
                wynik.append((g, os, r, szyk))
    return wynik


def molety_modelu(zrodlo):
    """[(indeks ściany 0-based, dane)] z reliefów Surface Studio, których źródłem jest model."""
    import json
    from rt_bryla import ten_sam, zrodlo as zrodlo_operacji
    from rt_surface import relief, zrodlo_reliefu
    wynik = []
    cel = zrodlo_operacji(zrodlo)
    for r in zrodlo.Document.Objects:
        try:
            if not relief(r) or getattr(r, 'Nieaktualny', False) or not getattr(r, 'Aktywny', True):
                continue
            if not ten_sam(zrodlo_operacji(zrodlo_reliefu(r)), cel):
                continue
            sciany = json.loads(r.ScianyJSON)
            for k, w in sorted(sciany.items()):
                if not (isinstance(k, str) and k.startswith('Face') and k[4:].isdigit()):
                    continue
                d = dane_moletu(w.get('parametry', {}) if isinstance(w, dict) else {})
                d['relief'] = r.Name
                wynik.append((int(k[4:]) - 1, d))
        except (ValueError, TypeError, AttributeError, RuntimeError, KeyError):
            continue
    return wynik


_PAMIEC = {}


def rozpoznaj(zrodlo):
    """Cechy jednej bryły (obiekt FreeCAD). Kształt w układzie globalnym.

    Wynik zapamiętany dla niezmienionej geometrii i danych (podgląd planszy
    pyta wielokrotnie o ten sam model).
    """
    from rt_bryla import ksztalt_globalny
    from rt_gwint_operacji_cad import podpis
    k = ksztalt_globalny(zrodlo)
    gwinty = gwinty_modelu(zrodlo)
    molety = molety_modelu(zrodlo)
    klucz = (podpis(k), tuple((g.etykieta, g.srednica, g.skok, g.klasa, g.lewy, o, round(r, 6), w) for g, o, r, w in gwinty),
             tuple((n, tuple(sorted((a, str(b)) for a, b in d.items()))) for n, d in molety))
    if klucz in _PAMIEC:
        return _PAMIEC[klucz]
    r = Rozpoznanie(k, zrodlo=zrodlo)
    r.analizuj(gwinty, molety)
    if len(_PAMIEC) > 16:
        _PAMIEC.clear()
    _PAMIEC[klucz] = r
    return r


def opisy(cechy, *, pelne=False):
    """Zdania do raportu i planszy. Bez powtórzeń; wzory zastępują pojedyncze otwory."""
    w_wzorach = {i for c in cechy if c.rodzaj == 'wzor_otworow' for i in c.sciany}
    wynik = []
    kolejnosc = ('gwint', 'wzor_otworow', 'otwor', 'wielowypust', 'moletowanie', 'faktura', 'czop', 'faza', 'stozek')
    for rodzaj in kolejnosc:
        for c in cechy:
            if c.rodzaj != rodzaj:
                continue
            if rodzaj in ('otwor', 'gwint') and set(c.sciany) & w_wzorach:
                continue
            if rodzaj in ('czop', 'faza', 'stozek') and not pelne:
                continue
            t = c.opis[:1].upper() + c.opis[1:]
            if t not in wynik:
                wynik.append(t)
    return wynik
