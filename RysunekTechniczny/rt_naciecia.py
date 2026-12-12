"""Kierunek patrzenia na prostokątne wnęki na czole części osiowej."""


def naciecia(bryla):
    import Part
    # Otwarcie w płaszczyźnie końcowej. Sam prostokąt może być podstawą
    # wypustu, więc sprawdzamy też położenie bryły względem płaszczyzny.
    wynik = []
    proby = 0
    punkty = [v.Point for v in bryla.Vertexes]
    for nr, f in enumerate(bryla.Faces, 1):
        if not isinstance(f.Surface, Part.Plane) or len(f.Wires) < 2:
            continue
        n = f.normalAt(0, 0)
        for w in f.Wires:
            if w.isSame(f.OuterWire) or len(w.Edges) != 4:
                continue
            if any(not isinstance(e.Curve, Part.Line) for e in w.Edges):
                continue
            p = [v.Point for v in w.OrderedVertexes]
            if len(p) != 4:
                continue
            b = [p[(i+1)%4]-p[i] for i in range(4)]
            if min(v.Length for v in b) < 1e-5:
                continue
            if any(abs(v.dot(b[i-1])) > 1e-7*v.Length*b[i-1].Length for i,v in enumerate(b)):
                continue
            if any((q-p[0]).dot(n) > 1e-6 for q in punkty):
                continue
            # Szukamy dna pod środkiem otwarcia. Odrzucamy przeloty.
            c = (p[0]+p[2])*0.5
            promien = Part.makeLine(c+n, c-n*(bryla.BoundBox.DiagonalLength+1))
            proby += 1
            if proby > 24:
                return wynik
            odcinki = bryla.common(promien).Edges
            if not odcinki:
                continue
            g = min((c-v.Point).dot(n) for e in odcinki for v in e.Vertexes)
            a,d = sorted((b[0].Length,b[1].Length))
            if g > 1e-6 and d >= 2*a:
                wynik.append((tuple(n),nr,a,d,g))
            if len(wynik) >= 16:
                return wynik
    return wynik


def przeciwlegly(kierunek_glowny, plan=None):
    """Dla kanału osiowego lewy rzut patrzy z -X, drugi koniec z +X."""
    if plan and plan.get('kanal_osiowy') and plan['parametry']['lewy']:
        return tuple(plan['osie'][1])
    return tuple(-float(a) for a in kierunek_glowny)


def przekroj_czola(page, plan, baza):
    """Jedno dodatkowe cięcie, gdy główny przekrój omija dno nacięcia."""
    from rt_wskaznik import widoki_strony
    from rt_bryla import ten_sam, ksztalt_globalny
    from rt_kieszenie_cad import odczytaj_kieszenie
    from rt_kieszenie import normalna
    from rt_geometria import skalarny
    from rt_dodatkowe_cad import czekaj_na_arkusz, przekroje, wykonaj_przekroje
    if not plan.get('kanal_osiowy') or not plan['parametry']['lewy']:
        return []
    kierunek = tuple(-v for v in plan['osie'][1])
    bryla = ksztalt_globalny(baza)
    if not any(skalarny(kierunek,r[0]) > .999999 for r in naciecia(bryla)):
        return []
    ks,_ = odczytaj_kieszenie(bryla)
    cele = set()
    for k in ks:
        if k.otwarte or skalarny(kierunek,normalna(k.os,k.znak)) < .999999:
            continue
        a,b = sorted(k.hi[i]-k.lo[i] for i in range(3) if i!=k.os)
        if b >= 2*a:
            cele.add((baza.Name,(k.dno,)))
    if not cele:
        return []
    for v in widoki_strony(page):
        if (v.TypeId in ('TechDraw::DrawViewSection','TechDraw::DrawViewDetail')
                or len(v.Source)!=1 or not ten_sam(v.Source[0],baza)
                or skalarny(tuple(v.Direction),kierunek)<.999999):
            continue
        czekaj_na_arkusz(v)
        plany,braki = przekroje(v,limit=1,tylko_kieszenie=cele)
        if plany:
            return wykonaj_przekroje(v,plany)
        if not braki:
            return []
    return ['Nacięcie wymaga przekroju przez dno. Sprawdź miejsce na arkuszu i widok czołowy.']
