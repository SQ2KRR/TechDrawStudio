"""Rozpoznanie płyty z wyciągnięcia (bryła 2,5D o stałym przekroju).

Bryła jest wyciągnięciem wzdłuż e, gdy każda ściana jest:
- płaszczyzną prostopadłą do e na jednym z dwóch poziomów (dno i wierzch), albo
- płaszczyzną równoległą do e, albo
- walcem o osi równoległej do e (otwory, zaokrąglenia naroży).
Taka bryła ma jeden kształt (widok wzdłuż e) i jedną grubość — trzy rzuty są
wtedy nadmiarowe: wystarcza rzut główny i przekrój albo jeden rzut boczny.
"""
TOL = 1e-6


def _v(p):
    return (float(p[0]), float(p[1]), float(p[2]))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _normalna(f):
    u0, u1, v0, v1 = f.ParameterRange
    return _v(f.normalAt((u0 + u1) / 2, (v0 + v1) / 2))


def _zgodna(f, e, poziomy):
    import Part
    s = f.Surface
    if isinstance(s, Part.Plane):
        n = _normalna(f)
        iloczyn = abs(_dot(n, e))
        if iloczyn <= TOL:
            return True
        if abs(iloczyn - 1) > TOL:
            return False
        poziom = round(_dot(_v(f.Vertexes[0].Point), e), 5)
        poziomy.add(poziom)
        return len(poziomy) <= 2
    if isinstance(s, Part.Cylinder):
        return abs(abs(_dot(_v(s.Axis), e)) - 1) <= TOL
    return False


def jest_wyciagnieciem(ksztalt, e):
    poziomy = set()
    return all(_zgodna(f, e, poziomy) for f in ksztalt.Faces) and len(poziomy) == 2


def kierunek_wyciagniecia(ksztalt):
    """Kierunek wyciągnięcia (krotka) albo None. Przy kilku (prostopadłościan)
    wybieramy ten z największymi ścianami czołowymi — płyta leży płasko."""
    import Part
    if len(ksztalt.Solids) != 1:
        return None
    kandydaci = []
    for f in sorted(ksztalt.Faces, key=lambda f: -f.Area):
        if not isinstance(f.Surface, Part.Plane):
            continue
        n = _normalna(f)
        e = tuple(-a for a in n) if next(a for a in n if abs(a) > TOL) < 0 else n
        if any(abs(abs(_dot(e, k)) - 1) <= TOL for k, _ in kandydaci):
            continue
        kandydaci.append((e, f.Area))
        if len(kandydaci) >= 6:
            break
    for e, _ in kandydaci:
        if jest_wyciagnieciem(ksztalt, e):
            return e
    return None


def dna_wnek(ksztalt):
    """Płaskie ściany między skrajnymi poziomami bryły wzdłuż własnej normalnej:
    dna kieszeni, stopnie, półki. [(normalna, wierzchołki)] — do decyzji, czy
    przekrój pokazuje ich głębokość, czy potrzebne są linie niewidoczne."""
    import Part
    punkty = [_v(v.Point) for v in ksztalt.Vertexes]
    wynik = []
    for f in ksztalt.Faces:
        if not isinstance(f.Surface, Part.Plane):
            continue
        n = _normalna(f)
        poziomy = [_dot(p, n) for p in punkty]
        poziom = _dot(_v(f.Vertexes[0].Point), n)
        if min(poziomy) + 1e-6 < poziom < max(poziomy) - 1e-6:
            wynik.append((n, tuple(_v(v.Point) for v in f.Vertexes)))
    return tuple(wynik)
