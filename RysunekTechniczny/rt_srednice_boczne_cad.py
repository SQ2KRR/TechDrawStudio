"""Średnice stopni w zwykłym rzucie części obrotowej (oś w płaszczyźnie rzutu).

Linie zarysu walca oglądanego prostopadle do osi leżą w płaszczyźnie, która
zawiera oś i jest prostopadła do kierunku patrzenia. Przecięcie ścian walcowych
tą płaszczyzną daje dokładnie te odcinki, więc dowód jest taki sam jak
w przekroju osiowym (rt_srednice_przekroju.planuj_srednice): dwie przeciwległe
proste tej samej ściany BREP, obie widoczne w HLR rzutu. Ukrytych otworów nie
wymiarujemy — ich średnice należą do przekroju.

Bez tego wałek pełny (którego według normy nie przecina się wzdłużnie)
dostawał tylko średnicę widoczną jako okrąg w rzucie od czoła.
"""
import FreeCAD as App
import Part

from rt_cechy import odejmij
from rt_cechy_cad import xyz
from rt_geometria import skalarny, wektorowy
from rt_plan_calego import Odcinek
from rt_powiazania import rzutuj
from rt_srednice_przekroju import planuj_srednice

LIMIT_SCIAN = 64
RODZAJE = ('profil_zewnetrzny', 'srednica_przycieta', 'srednica_osiowa')


def _plaszczyzna(shape, srodek, n, x):
    """Kwadrat obejmujący całą bryłę, przez punkt na osi, prostopadły do n."""
    c = App.Vector(*srodek); ox = App.Vector(*x); oy = App.Vector(*wektorowy(n, x))
    bb = shape.BoundBox
    zasieg = max((App.Vector(a, b, d) - c).Length for a in (bb.XMin, bb.XMax)
                 for b in (bb.YMin, bb.YMax) for d in (bb.ZMin, bb.ZMax)) + 1
    p = [c + ox * (i * zasieg) + oy * (j * zasieg) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return Part.Face(Part.makePolygon(p + [p[0]]))


def _odcinki(ksztalt, srodek, n, x):
    return [Odcinek(str(j), *(rzutuj(xyz(q.Point), srodek, n, x) for q in e.Vertexes))
            for j, e in enumerate(ksztalt.Edges)
            if isinstance(e.Curve, (Part.Line, Part.LineSegment)) and len(e.Vertexes) == 2]


def srednice_boczne(shape, zs, widoczne, punkty, c, n, x):
    """→ (pomiary, dowody, uwagi). widoczne/punkty — proste i wierzchołki HLR rzutu."""
    osie = {}
    for z in zs:
        if z.rodzaj not in RODZAJE or z.strona != 'zewnetrzna' or abs(skalarny(z.os, n)) > 1e-7:
            continue
        # Środek rzutu przesunięty wzdłuż kierunku patrzenia na oś: współrzędne
        # 2D się nie zmieniają, a płaszczyzna przechodzi przez oś cechy.
        t = round(skalarny(odejmij(z.punkt_osi, c), n), 6)
        osie.setdefault(t, []).append(z)
    pomiary, dowody, uwagi = [], {}, []
    for t, grupa in sorted(osie.items()):
        srodek = tuple(ci + t * ni for ci, ni in zip(c, n))
        numery = sorted({s.sciana for z in grupa for s in z.stopnie})
        if len(numery) > LIMIT_SCIAN:
            uwagi.append(f'Przekroczono budżet {LIMIT_SCIAN} ścian dla średnic rzutu bocznego.'); continue
        plaszczyzna = _plaszczyzna(shape, srodek, n, x)
        ciecie = shape.section(plaszczyzna)
        if ciecie.isNull() or not ciecie.isValid():
            uwagi.append('Nie potwierdzono przecięcia osiowego bryły.'); continue
        sciany = {}
        for i in numery:
            try:
                f = shape.Faces[i - 1]
                if isinstance(f.Surface, Part.Cylinder):
                    sciany[i] = _odcinki(f.section(plaszczyzna), srodek, n, x)
            except Exception as e:
                uwagi.append(f'Face{i}: niepotwierdzone przecięcie ściany: {e}')
        dp, dw, kom = planuj_srednice(grupa, sciany, _odcinki(ciecie, srodek, n, x), widoczne, punkty, srodek, n, x)
        znane = {q.klucz for q in pomiary}
        pomiary.extend(q for q in dp if q.klucz not in znane)
        for k, d in dw.items():
            dowody.setdefault(k, d)
        uwagi.extend(kom)
    return pomiary, dowody, uwagi
