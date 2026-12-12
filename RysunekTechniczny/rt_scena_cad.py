"""Adapter FreeCAD → rt_scena_epoki.Figura. Bez zmian w dokumencie.

Każda figura powstaje z rzeczywistej bryły przekształconej do osi rzutu i z
TechDraw.projectEx (ten sam algorytm HLR co w widokach TechDraw). Siatka ścian
jest liczona w tym samym układzie, więc światłocień i krawędzie są zgodne
z definicji, a nie przez późniejsze dopasowanie obwiedni.
"""
from math import ceil, cos, hypot, isfinite, pi, sin, sqrt
from dataclasses import replace

import FreeCAD as App
import Part

from rt_scena_epoki import Cecha, Figura, Sciana
from rt_budzet_siatki import siatka_adaptacyjna, teseluj_sciane

LIMIT_SCIAN = 1500
LIMIT_TROJKATOW = 60000
LIMIT_PUNKTOW = 200000


def macierz_rzutu(kierunek, x_kierunek):
    from rt_bryla import osie_widoku
    ox, oy, on = osie_widoku(App.Vector(*kierunek), App.Vector(*x_kierunek))
    m = App.Matrix(ox.x, ox.y, ox.z, 0, oy.x, oy.y, oy.z, 0, on.x, on.y, on.z, 0, 0, 0, 0, 1)
    return m, (ox, oy, on)


def _polaczone(c):
    if c is None or c.isNull():
        return []
    import TechDraw
    if hasattr(TechDraw, 'build3dCurves'):
        c = TechDraw.build3dCurves(c)
    if c is None or c.isNull():
        return []
    return [e for e in c.Edges if e.Length > 1e-9]


def _linie(krawedzie, krok, limit_punktow=LIMIT_PUNKTOW):
    """Odcinki: dwa punkty; krzywe: gęsto i równomiernie (okrąg nie może być wielokątem
    na wydruku — krok liczony od przekątnej bryły, nie od tolerancji teselacji)."""
    wynik = []; liczba_punktow=0
    for e in krawedzie:
        if type(e.Curve).__name__ in ('Line', 'LineSegment'):
            pts = (e.Vertexes[0].Point, e.Vertexes[-1].Point)
        else:
            liczba=max(8, min(2000, ceil(e.Length / krok) + 1))
            if liczba_punktow+liczba>limit_punktow:
                raise ValueError('Przekroczono budżet próbkowania krawędzi planszy.')
            pts = e.discretize(Number=liczba)
        k = tuple((float(p.x), float(p.y)) for p in pts)
        if len(k) >= 2 and all(isfinite(q) for p in k for q in p):
            liczba_punktow+=len(k)
            if liczba_punktow>limit_punktow:
                raise ValueError('Przekroczono budżet punktów planszy.')
            wynik.append(k)
    return wynik


def _przetnij(ksztalt, z_ciecia):
    """Zostaw materiał za płaszczyzną cięcia (z ≤ z_ciecia), jak TechDraw."""
    bb = ksztalt.BoundBox
    r = max(bb.XLength, bb.YLength, bb.ZLength) * 2 + 10
    pol = Part.makeBox(2 * r, 2 * r, r, App.Vector(bb.Center.x - r, bb.Center.y - r, z_ciecia))
    wynik = ksztalt.cut(pol)
    if wynik.isNull() or not wynik.Solids:
        raise ValueError('Płaszczyzna przekroju nie przecina bryły.')
    return wynik


def _punkt_na_scianie(f):
    u0, u1, v0, v1 = f.ParameterRange
    for a, b in ((.5, .5), (.25, .5), (.75, .5), (.5, .25), (.5, .75)):
        u, v = u0 + (u1 - u0) * a, v0 + (v1 - v0) * b
        p = f.valueAt(u, v)
        if f.isInside(p, 1e-6, True):
            return p
    return None


def _mapa_po_cieciu(przed, po):
    """Indeks siatki ściany przekroju → (bryła, indeks ściany źródła).

    Cięcie przenumerowuje ściany, więc zgodność potwierdzamy geometrią:
    ten sam rodzaj powierzchni, obwiednia wewnątrz źródła i punkt ściany
    leżący na ścianie źródłowej. Nowe pola cięcia nie mają źródła.
    """
    mapa = {}; indeks = 0
    for nr, (a, b) in enumerate(zip(przed, po)):
        zrodla = list(enumerate(a.Faces))
        for j, f in enumerate(b.Faces):
            try:
                p = _punkt_na_scianie(f)
                if p is None:
                    continue
                fb = f.BoundBox; v = Part.Vertex(p)
                for i, g in zrodla:
                    if type(g.Surface) is not type(f.Surface):
                        continue
                    gb = g.BoundBox; gb.enlarge(1e-4)
                    if not gb.isInside(fb):
                        continue
                    if g.distToShape(v)[0] <= 1e-5:
                        mapa[indeks + j] = (nr, i); break
            except (ValueError, RuntimeError, AttributeError, TypeError, Part.OCCError):
                continue  # brak dowodu nie blokuje rysowania
        indeks += len(b.Faces)
    return mapa


def _opis_walca(r, wewnetrzny):
    d = 2 * r
    tekst = f'{d:.2f}'.rstrip('0').rstrip('.').replace('.', ',')
    return ('otwór Ø' if wewnetrzny else 'czop Ø') + tekst


def figura(ksztalty, kierunek, x_kierunek, nazwa, rola='rzut', *, przekroj=None,
           ukryte=False, gladkie=True, odchylka=None, zrodlo=None, znacz_ciecie=None, postep=None):
    """ksztalty: lista Part.Shape w układzie globalnym (po jednym na obiekt źródłowy).

    przekroj: punkt płaszczyzny cięcia (App.Vector) prostopadłej do kierunku.
    """
    if not ksztalty:
        raise ValueError('Brak źródła figury.')
    m, (ox, oy, on) = macierz_rzutu(kierunek, x_kierunek)
    bryly = [s.transformed(m) for s in ksztalty]
    z_ciecia = None
    przed_cieciem = bryly
    if przekroj is not None:
        z_ciecia = App.Vector(przekroj).dot(on)
        bryly = [_przetnij(s, z_ciecia) for s in bryly]
    # Ten sam dotychczasowy limit, lecz sprawdzony przed ciężkim HLR.
    # Nie uruchamiamy obliczeń, których wynik i tak zostałby odrzucony.
    if any(len(s.Faces)>LIMIT_SCIAN for s in bryly):
        raise ValueError('Przekroczono limit ścian dla projekcji HLR: '+nazwa+'. Użyj uproszczonej reprezentacji do ilustracji.')
    zestaw = bryly[0] if len(bryly) == 1 else Part.makeCompound(bryly)
    bb = zestaw.BoundBox
    przekatna = sqrt(bb.XLength ** 2 + bb.YLength ** 2 + bb.ZLength ** 2)
    if not isfinite(przekatna) or przekatna <= 0:
        raise ValueError('Bryła bez wymiarów.')
    if odchylka is None:
        odchylka = max(.01, min(.25, przekatna * .0015))
    import TechDraw
    if postep: postep(nazwa+': obliczanie widocznych krawędzi OCCT',0,0)
    grupy = TechDraw.projectEx(zestaw, App.Vector(0, 0, 1))
    if postep: postep(nazwa+': odczyt krawędzi',0,0)
    if len(grupy) != 10:
        raise RuntimeError('Niezgodny kontrakt TechDraw.projectEx.')
    kreski = []; klasy = []; budzet=LIMIT_PUNKTOW
    for indeks, klasa in ((3, 'zarys'), (0, 'krawedz'), (1, 'gladka')):
        if klasa == 'gladka' and not gladkie:
            continue
        for k in _linie(_polaczone(grupy[indeks]), przekatna * .0025,budzet):
            kreski.append(k); klasy.append(klasa); budzet-=len(k)
    if not kreski:
        raise ValueError('Pusty rzut HLR: ' + nazwa)
    if sum(len(k) for k in kreski) > LIMIT_PUNKTOW:
        raise ValueError('Za złożona figura planszy: ' + nazwa)
    niewidoczne = []
    if ukryte:
        for indeks in (5, 8):
            l=_linie(_polaczone(grupy[indeks]), przekatna * .0025,budzet)
            niewidoczne.extend(l); budzet-=sum(map(len,l))
    siatka = []; sciany = {}; cechy = {}; osie = []; przekroj_tr = []; przekroj_br = []
    klucze_cech = {}
    liczba_scian=sum(len(s.Faces) for s in bryly)
    normalna_ciecia=None
    if znacz_ciecie is not None:
        norm,punkt=map(lambda v:App.Vector(*v),znacz_ciecie)
        normalna_ciecia=App.Vector(norm.dot(ox),norm.dot(oy),norm.dot(on))
        odleglosc_ciecia=norm.dot(punkt)
    uwagi = []
    wpisy = [(nr, f) for nr, s in enumerate(bryly) for f in s.Faces]

    # Oddzielna kopia topologii i geometrii, bez odziedziczonej triangulacji;
    # teseluj_sciane ponawia próbę, gdy OCCT zwróci pustą siatkę ściany.
    teseluj = teseluj_sciane

    def postep_siatki(i, razem, tolerancja):
        if postep:
            postep(f'{nazwa}: siatka powierzchni ({tolerancja:.3g} mm)', i, razem)

    pelna, tolerancja = (None, None)
    if liczba_scian <= LIMIT_SCIAN:
        pelna, tolerancja = siatka_adaptacyjna([f for _, f in wpisy], odchylka,
                                               LIMIT_TROJKATOW, teseluj, postep_siatki)
    if pelna is None:
        uwagi.append(f'{nazwa}: pominięto światłocień (budżet lub błąd siatki); zachowano rzeczywiste krawędzie HLR.')
    elif tolerancja > odchylka:
        uwagi.append(f'{nazwa}: uproszczono wyłącznie siatkę cieniowania do odchyłki {tolerancja:.3g} mm; kontury bez zmian.')
    # Kreskowanie przekroju ma niezależny budżet. Nie wymaga pełnej siatki bryły.
    def pole_ciecia(f):
        if z_ciecia is None or type(f.Surface).__name__ != 'Plane':
            return False
        fb = f.BoundBox
        if abs(fb.ZMin-z_ciecia) >= 1e-5 or abs(fb.ZMax-z_ciecia) >= 1e-5:
            return False
        u0,u1,v0,v1 = f.ParameterRange
        return f.normalAt((u0+u1)/2,(v0+v1)/2).z > 1-1e-6

    if pelna is None:
        ciecia = [(nr, f) for nr, f in wpisy if pole_ciecia(f)]
        if ciecia:
            tr_ciecia, _ = siatka_adaptacyjna([f for _, f in ciecia], odchylka,
                                               LIMIT_TROJKATOW, teseluj, postep_siatki)
            if tr_ciecia is None:
                uwagi.append(f'{nazwa}: pominięto kreskowanie pola przekroju (budżet lub błąd siatki).')
            else:
                for (nr, _), tr in zip(ciecia, tr_ciecia):
                    for t in tr:
                        przekroj_tr.append(tuple((a,b) for a,b,_ in t)); przekroj_br.append(nr)
    else:
        for id_sc, ((nr_bryly, f), tr) in enumerate(zip(wpisy, pelna)):
            if postep and id_sc % 32 == 0:
                postep(nazwa+': opis powierzchni', id_sc, liczba_scian)
            siatka.append((id_sc, tr))
            sc, cecha = _sciana(f, id_sc, nr_bryly, tolerancja)
            if cecha is not None:
                klucz, opis, pole, os2d = cecha
                if klucz not in klucze_cech:
                    klucze_cech[klucz] = len(klucze_cech)
                    cechy[klucze_cech[klucz]] = [opis, 0.]
                    osie.extend(os2d)
                cechy[klucze_cech[klucz]][1] += pole
                sc = Sciana(sc.id, sc.rodzaj, sc.normalna, sc.tworzace, klucze_cech[klucz], nr_bryly, sc.kierunek)
            if normalna_ciecia is not None and sc.rodzaj=='plaszczyzna' and sc.normalna:
                if App.Vector(*sc.normalna).dot(normalna_ciecia)>1-1e-6 and f.Vertexes and all(abs(v.Point.dot(normalna_ciecia)-odleglosc_ciecia)<1e-5 for v in f.Vertexes):
                    sc=replace(sc,cieta=True)
            sciany[id_sc] = sc
            if pole_ciecia(f):
                for t in tr:
                    przekroj_tr.append(tuple((a,b) for a,b,_ in t)); przekroj_br.append(nr_bryly)
    # Zespół: każda bryła jest osobną cechą (litera części), jeśli ma ich kilka.
    if len(bryly) > 1:
        for nr_bryly, s in enumerate(bryly):
            k = ('bryla', nr_bryly)
            klucze_cech[k] = len(klucze_cech)
            cechy[klucze_cech[k]] = [f'część {nr_bryly + 1}', float(s.Area) * 4]
        sciany = {i: replace(sc,cecha=sc.cecha if sc.cecha is not None and cechy[sc.cecha][0].startswith('otwór')
                            else klucze_cech[('bryla', sc.bryla)])
                  for i, sc in sciany.items()}
    # Transformacja sztywna zachowuje pole i środek ciężkości. Indeks
    # źródłowy zapisujemy tylko dla potwierdzonej ściany, nigdy po cięciu.
    mapa_scian={}
    if pelna is not None and przekroj is None and znacz_ciecie is None:
        indeks=0
        for nr,s in enumerate(ksztalty):
            oryg=s.Faces; po=bryly[nr].Faces
            for j,f in enumerate(po):
                if j<len(oryg):
                    try:
                        a=oryg[j]; c=a.CenterOfMass
                        pc=App.Vector(c.dot(ox),c.dot(oy),c.dot(on))
                        if (type(a.Surface)==type(f.Surface) and abs(a.Area-f.Area)<=max(1e-6,a.Area*1e-8)
                                and (pc-f.CenterOfMass).Length<=1e-5):
                            mapa_scian[indeks+j]=(nr,j)
                    except (ValueError,RuntimeError,AttributeError,TypeError):
                        continue  # brak dowodu nie blokuje rysowania
            indeks+=len(po)
    elif pelna is not None and przekroj is not None and znacz_ciecie is None:
        mapa_scian = _mapa_po_cieciu(przed_cieciem, bryly)
    return Figura(nazwa, rola, tuple(kreski), tuple(klasy), tuple(niewidoczne), tuple(przekroj_tr),
                  tuple(przekroj_br), tuple(siatka), sciany,
                  {i: Cecha(i, o, w) for i, (o, w) in cechy.items()}, tuple(osie), zrodlo,
                  tuple(float(a) for a in kierunek), tuple(uwagi), mapa_scian)


def _sciana(f, id_sc, nr_bryly, odchylka):
    typ = type(f.Surface).__name__
    u0, u1, v0, v1 = f.ParameterRange
    if typ == 'Plane':
        n = f.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
        kier = _kierunek_plaszczyzny(f)
        return Sciana(id_sc, 'plaszczyzna', (n.x, n.y, n.z), kierunek=kier, bryla=nr_bryly), None
    if typ in ('Cylinder', 'Cone'):
        if not all(isfinite(q) for q in (u0, u1, v0, v1)) or u1 <= u0 or v1 <= v0:
            return Sciana(id_sc, 'inna', bryla=nr_bryly), None
        # Gęste próbkowanie kąta; selekcję według odstępu robi rdzeń sceny.
        n_u = max(48, min(720, ceil((u1 - u0) / (2 * pi) * 720)))
        tw = []
        for k in range(n_u + 1):
            u = u0 + (u1 - u0) * k / n_u
            a = f.valueAt(u, v0); b = f.valueAt(u, v1); n = f.normalAt(u, (v0 + v1) / 2)
            tw.append((u, (a.x, a.y, a.z), (b.x, b.y, b.z), (n.x, n.y, n.z)))
        rodzaj = 'walec' if typ == 'Cylinder' else 'stozek'
        cecha = None
        if typ == 'Cylinder':
            s = f.Surface; os_ = s.Axis; c = s.Center; r = s.Radius
            # Normalna skierowana do osi oznacza ścianę otworu (pustka po stronie normalnej).
            srodek_u = (u0 + u1) / 2
            p = f.valueAt(srodek_u, (v0 + v1) / 2); n = f.normalAt(srodek_u, (v0 + v1) / 2)
            radial = p - (c + os_ * (p - c).dot(os_))
            wewnetrzny = radial.dot(n) < 0
            os_n = App.Vector(os_).normalize()
            if os_n.z < 0 or (abs(os_n.z) < 1e-9 and (os_n.y < 0 or (abs(os_n.y) < 1e-9 and os_n.x < 0))):
                os_n = -os_n
            # Punkt osi najbliższy początkowi układu — klucz niezależny od zakresu ściany.
            pk = c - os_n * c.dot(os_n)
            klucz = ('walec', nr_bryly, wewnetrzny, round(r, 4), round(os_n.x, 5), round(os_n.y, 5),
                     round(os_n.z, 5), round(pk.x, 3), round(pk.y, 3), round(pk.z, 3))
            a = f.valueAt(srodek_u, v0); b = f.valueAt(srodek_u, v1)
            pa = c + os_ * (a - c).dot(os_); pb = c + os_ * (b - c).dot(os_)
            # Oś walca jako odcinek; walec osiowo do widza dostaje krzyż środka.
            if hypot(pb.x - pa.x, pb.y - pa.y) > 1e-6:
                os2d = (((pa.x, pa.y), (pb.x, pb.y)),)
            else:
                os2d = (((pa.x - r, pa.y), (pa.x + r, pa.y)), ((pa.x, pa.y - r), (pa.x, pa.y + r)))
            cecha = (klucz, _opis_walca(r, wewnetrzny), float(f.Area), os2d)
        return Sciana(id_sc, rodzaj, tworzace=tuple(tw), bryla=nr_bryly), cecha
    if typ in ('Sphere', 'Toroid', 'SurfaceOfRevolution'):
        return Sciana(id_sc, 'kula' if typ == 'Sphere' else 'torus', bryla=nr_bryly), None
    return Sciana(id_sc, 'inna', bryla=nr_bryly), None


def _kierunek_plaszczyzny(f):
    """Kreski płaszczyzny biegną wzdłuż jej najdłuższej prostej krawędzi (rzut 2D)."""
    najlepsza = None
    for e in f.Edges:
        if type(e.Curve).__name__ not in ('Line', 'LineSegment'):
            continue
        a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
        d = hypot(b.x - a.x, b.y - a.y)
        if d > 1e-6 and (najlepsza is None or d > najlepsza[0]):
            najlepsza = (d, ((b.x - a.x) / d, (b.y - a.y) / d))
    return None if najlepsza is None else najlepsza[1]


# ---------------------------------------------------------------- figury z arkusza

def ksztalty_widoku(v):
    from rt_bryla import ksztalt_globalny
    return [ksztalt_globalny(o) for o in v.Source]


def figury_arkusza(page, *, izometria=True, ukryte=False, przeciwlegle=True, limit=12):
    """Figury planszy z rzutów arkusza wykonawczego: te same kierunki i przekroje.

    Kolejność: rzuty grupy (jak na arkuszu), przekroje, potem izometria.
    Rzutów nie przelicza TechDraw — liczymy je ponownie z bryły, by mieć klasy
    krawędzi i siatkę ścian w jednym układzie.
    """
    from rt_wskaznik import widoki_strony
    from rt_odnosniki_epoki import zrodlo_figury
    widoki = widoki_strony(page)
    zwykle = []; przekroje = []; izo = None
    for v in widoki:
        if not getattr(v, 'Source', None) or getattr(v, 'XSource', None):
            continue
        if getattr(v, 'TypeId', '') == 'TechDraw::DrawViewSection':
            przekroje.append(v)
        elif getattr(v, 'RTIzometria', False):
            izo = v
        elif getattr(v, 'TypeId', '') in ('TechDraw::DrawViewPart', 'TechDraw::DrawProjGroupItem'):
            zwykle.append(v)
    if not zwykle:
        raise ValueError('Arkusz nie ma rzutów bazowych.')
    wynik = []
    for v in zwykle:
        wynik.append(figura(ksztalty_widoku(v), tuple(v.Direction), tuple(v.XDirection), str(v.Label),
                            'rzut', ukryte=ukryte and bool(getattr(v, 'HardHidden', False)),
                            zrodlo=zrodlo_figury(v)))
    for v in przekroje:
        try:
            wynik.append(figura(ksztalty_widoku(v), tuple(v.Direction), tuple(v.XDirection), str(v.Label),
                                'przekroj', przekroj=App.Vector(v.SectionOrigin), zrodlo=zrodlo_figury(v)))
        except (ValueError, RuntimeError) as e:
            App.Console.PrintWarning('Plansza: pominięto przekrój ' + str(v.Label) + ': ' + str(e) + '\n')
    if izometria and len(wynik) < limit:
        if izo is not None:
            wynik.append(figura(ksztalty_widoku(izo), tuple(izo.Direction), tuple(izo.XDirection),
                                'Izometria', 'izometria', zrodlo=zrodlo_figury(izo)))
        else:
            from rt_czolo import osie_izometrii_czola
            front = zwykle[0]
            n, x = osie_izometrii_czola(ksztalty_widoku(front), tuple(front.Direction), tuple(front.XDirection))
            wynik.append(figura(ksztalty_widoku(front), n, x, 'Izometria', 'izometria',
                                zrodlo=zrodlo_figury(front)))
    return wynik[:limit]


def figury_z_wyboru(page, kierunki, izometria, przekroje):
    """Wybór z okna miniatur: kierunki podpisane, izometria, przekroje arkusza."""
    from rt_wskaznik import widoki_strony
    from rt_odnosniki_epoki import zrodlo_figury
    from rt_bryla import osie_widoku
    widoki = widoki_strony(page)
    baza = next((v for v in widoki if getattr(v, 'TypeId', '') in ('TechDraw::DrawViewPart', 'TechDraw::DrawProjGroupItem')
                 and not getattr(v, 'RTIzometria', False)), None)
    if baza is None:
        raise ValueError('Arkusz nie ma rzutów bazowych.')
    ks = ksztalty_widoku(baza)
    wynik = []
    for k in kierunki:
        x = _x_dla(k, baza)
        wynik.append(figura(ks, k, x, _nazwa_kierunku(k), 'rzut', zrodlo=zrodlo_figury(baza)))
    for v in widoki:
        if getattr(v, 'TypeId', '') == 'TechDraw::DrawViewSection' and str(v.Name) in przekroje:
            wynik.append(figura(ks, tuple(v.Direction), tuple(v.XDirection), str(v.Label), 'przekroj',
                                przekroj=App.Vector(v.SectionOrigin), zrodlo=zrodlo_figury(v)))
    if izometria:
        from rt_czolo import osie_izometrii_czola
        n, x = osie_izometrii_czola(ks, tuple(baza.Direction), tuple(baza.XDirection))
        wynik.append(figura(ks, n, x, 'Izometria', 'izometria', zrodlo=zrodlo_figury(baza)))
    if not wynik:
        raise ValueError('Nie wybrano żadnej figury.')
    return wynik[:12]


def _nazwa_kierunku(k):
    for i, os_ in enumerate('XYZ'):
        if abs(k[i]) > 1 - 1e-7:
            return 'Widok od ' + ('+' if k[i] > 0 else '-') + os_
    return 'Widok uzupełniający'


def _x_dla(k, baza):
    """Oś pozioma rzutu: z rzutu bazowego, chyba że jest równoległa do kierunku."""
    x = App.Vector(*baza.XDirection); n = App.Vector(*k)
    if abs(x.normalize().dot(n.normalize())) > 1 - 1e-6:
        x = App.Vector(*baza.Direction)
        if abs(x.normalize().dot(n.normalize())) > 1 - 1e-6:
            x = App.Vector(1, 0, 0) if abs(n.x) < .9 else App.Vector(0, 1, 0)
    return (x.x, x.y, x.z)


def opis_modelu(ksztalty):
    """Zdania o rzeczywistej bryle (gabaryt, otwory, czopy) — do notatek planszy.

    Wyłącznie pomiary B-Rep. Nie nazywamy technologii, tolerancji ani materiału.
    """
    zdania = []
    s = ksztalty[0] if len(ksztalty) == 1 else Part.makeCompound(ksztalty)
    bb = s.optimalBoundingBox(False, False)
    def l(v):
        return f'{v:.2f}'.rstrip('0').rstrip('.').replace('.', ',')
    zdania.append(f'Gabaryt {l(bb.XLength)} × {l(bb.YLength)} × {l(bb.ZLength)} mm.')
    bryly = [b for k in ksztalty for b in k.Solids]
    if len(bryly) > 1:
        zdania.append(f'Zespół z {len(bryly)} części.')
    otwory = {}; czopy = {}; widziane = set()
    for b in bryly:
        for f in b.Faces:
            if type(f.Surface).__name__ != 'Cylinder':
                continue
            c = f.Surface.Center; a = App.Vector(f.Surface.Axis).normalize(); r = f.Surface.Radius
            u0, u1, v0, v1 = f.ParameterRange
            p = f.valueAt((u0 + u1) / 2, (v0 + v1) / 2); n = f.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
            radial = p - (c + a * (p - c).dot(a))
            wew = radial.dot(n) < 0
            if a.z < 0 or (abs(a.z) < 1e-9 and (a.y < 0 or (abs(a.y) < 1e-9 and a.x < 0))):
                a = -a
            pk = c - a * c.dot(a)
            klucz = (wew, round(r, 4), round(a.x, 4), round(a.y, 4), round(a.z, 4), round(pk.x, 2), round(pk.y, 2), round(pk.z, 2))
            if klucz in widziane:
                continue
            widziane.add(klucz)
            (otwory if wew else czopy)[round(2 * r, 3)] = (otwory if wew else czopy).get(round(2 * r, 3), 0) + 1
    if otwory:
        zdania.append('Otwory: ' + ', '.join((f'{n} × ' if n > 1 else '') + 'Ø' + l(d) for d, n in sorted(otwory.items(), reverse=True)) + '.')
    if czopy:
        zdania.append('Powierzchnie walcowe zewnętrzne: ' + ', '.join('Ø' + l(d) for d in sorted(czopy, reverse=True)) + '.')
    try:
        zdania.append(f'Objętość {l(s.Volume / 1000)} cm³.')
    except Exception:
        pass
    return tuple(zdania)
