"""Kształty źródłowe i dokładne obwiednie ich rzutów; FreeCAD bez GUI.

Funkcje odtwarzają sposób, w jaki TechDraw pobiera i centruje geometrię
(ShapeExtractor::getLocatedShape, ShapeUtils::findCentroid), aby położenia
widoków i wymiarów można było wyznaczyć przed zakończeniem obliczeń HLR.
"""
import FreeCAD as App
import Part


def ten_sam(a, b):
    """Porównanie obiektów dokumentu po nazwie.

    Niektóre funkcje API (np. DrawProjGroup.addProjection w 26.3) zwracają nowe
    opakowanie Pythona, więc a == b bywa fałszywe dla tego samego obiektu.
    """
    return (a is not None and b is not None and a.Name == b.Name
            and a.Document.Name == b.Document.Name)


def ksztalt_globalny(ob):
    """Kształt w układzie globalnym, tak jak widzi go TechDraw."""
    if ob.isDerivedFrom('Part::Feature'):
        # Bez kopii siatki: obwiednia liczona jest wtedy z dokładnej geometrii, jak w TechDraw.
        s = ob.Shape.copy(False)
        s.Placement = ob.getGlobalPlacement()
        return s
    return Part.getShape(ob).copy(False)


def body_rodzica(ob):
    rodzic = ob.getParentGeoFeatureGroup() if hasattr(ob, 'getParentGeoFeatureGroup') else None
    return rodzic if rodzic is not None and rodzic.TypeId == 'PartDesign::Body' else None


def zrodlo(ob):
    """Końcowa operacja PartDesign zastąpiona przez Body, by rysunek śledził dalsze zmiany bryły."""
    body = body_rodzica(ob)
    return body if body is not None and ten_sam(body.Tip, ob) else ob


def zrodla(obiekty):
    """Unikalne źródła z niepustym kształtem; operacja pomijana, gdy wybrano też jej Body."""
    wynik = []
    for ob in obiekty:
        ob = zrodlo(ob)
        try:
            pusty = ksztalt_globalny(ob).isNull()
        except Exception:
            pusty = True
        if not pusty and not any(ten_sam(ob, x) for x in wynik):
            wynik.append(ob)
    return [ob for ob in wynik if not any(ten_sam(body_rodzica(ob), x) for x in wynik)]


def wybierz_model(doc, zaznaczone=(), *, zespol=False):
    """Jawny wybór ma pierwszeństwo. Standardowo jedna końcowa bryła.
    W trybie planszy dopuszczamy wszystkie końcowe części widocznego zespołu.
    Folder jest zakresem poszukiwania, a nie źródłem złożonego kształtu.
    """
    from rt_wybor_zrodla import koncowe, jeden
    if doc is None: raise ValueError('Otwórz dokument z modelem.')
    from rt_surface import zrodlo_reliefu
    zaznaczone=[zrodlo_reliefu(o) for o in zaznaczone]
    def klucz(o): return o.Document.Name,o.Name
    def grupa(o):
        return (o.TypeId in ('App::Part','App::DocumentObjectGroup','App::DocumentObjectGroupPython')
                or (zespol and o.TypeId.startswith('Assembly::') and hasattr(o,'Group')))
    def widoczna(o):
        return bool(getattr(getattr(o,'ViewObject',None),'Visibility',True))
    def korzenie(obs):
        # Dokument zawiera także dzieci ukrytych kontenerów. Nie wolno ich
        # odkrywać przez drugi wpis tej samej części w doc.Objects.
        obs=list(obs); dzieci={klucz(d) for o in obs if grupa(o) for d in o.Group}
        return [o for o in obs if klucz(o) not in dzieci]
    def wybierz(kandydaci):
        if zespol and kandydaci: return list(kandydaci)
        return jeden(kandydaci)
    def bryla(o):
        if o.Document.Name!=doc.Name or o.TypeId.startswith('TechDraw::'): return False
        if grupa(o) or o.TypeId.startswith('Sketcher::') or body_rodzica(o) is not None: return False
        if not (o.isDerivedFrom('Part::Feature') or o.TypeId=='App::Link'): return False
        try:
            s=ksztalt_globalny(o)
            return not s.isNull() and bool(s.Solids)
        except Exception: return False
    def zakres(obs, widoczne=False):
        stos=list(reversed(obs)) if zespol else list(obs); wynik=[]; widziane=set()
        while stos:
            o=stos.pop(); k=klucz(o)
            if k in widziane: continue
            widziane.add(k)
            if len(widziane)>10000: raise ValueError('Zbyt rozbudowane drzewo modelu.')
            if grupa(o):
                if not widoczne or widoczna(o): stos.extend(reversed(o.Group) if zespol else o.Group)
            elif bryla(o) and (not widoczne or widoczna(o)): wynik.append(o)
        return koncowe(wynik,lambda o:getattr(o,'OutList',()),klucz)
    if zaznaczone:
        if any(o.Document.Name!=doc.Name for o in zaznaczone): raise ValueError('Wybierz model aktywnego dokumentu.')
        if any(grupa(o) for o in zaznaczone):
            if len(zaznaczone)!=1: raise ValueError('Wybierz jeden folder albo konkretne bryły.')
            if zespol:
                # Jawnie wskazany kontener wyznacza zakres, widoczne części mają pierwszeństwo.
                return wybierz(zakres(zaznaczone,True) or zakres(zaznaczone))
            return jeden(zakres(zaznaczone))
        if any(o.TypeId.startswith('TechDraw::') or o.TypeId.startswith('Sketcher::') for o in zaznaczone):
            raise ValueError('Zaznacz bryłę, nie arkusz ani szkic, albo wyczyść zaznaczenie.')
        wynik=zrodla(zaznaczone)
        if not wynik: raise ValueError('Zaznaczenie nie zawiera kształtu modelu.')
        return wynik
    if zespol:
        # Bez zaznaczenia nie przywracamy ukrytych części konstrukcyjnych.
        kandydaci=zakres(korzenie(doc.Objects),True)
        if not kandydaci: raise ValueError('Brak widocznych brył. Pokaż model w drzewie lub zaznacz zespół.')
        return wybierz(kandydaci)
    return jeden(zakres(doc.Objects))


def osie_widoku(n, x):
    """Osie jak gp_Ax2(Direction, XDirection): X prostopadłe do n, Y = n × X."""
    n = App.Vector(n).normalize()
    x = App.Vector(x)
    x = (x - n * x.dot(n)).normalize()
    return x, n.cross(x), n


def obwiednia_rzutu(ksztalty, n, x):
    """Zakresy rzutu (szerokość, wysokość, głębokość) i środek 3D obwiedni w osiach widoku."""
    ox, oy, on = osie_widoku(n, x)
    m = App.Matrix(ox.x, ox.y, ox.z, 0, oy.x, oy.y, oy.z, 0, on.x, on.y, on.z, 0, 0, 0, 0, 1)
    b = None
    for s in ksztalty:
        bb = s.transformed(m).optimalBoundingBox(False, False)
        if b is None:
            b = bb
        else:
            b.add(bb)
    if b is None or not b.isValid():
        raise ValueError('Źródło nie ma geometrii.')
    srodek = ox * b.Center.x + oy * b.Center.y + on * b.Center.z
    return (b.XLength, b.YLength, b.ZLength), srodek


def przewidywanie_widoku(v):
    """Obwiednia widoku w mm arkusza (Y w górę) i środek 3D, liczone ze źródła.

    None dla widoków, których TechDraw nie centruje w ten sposób (przekrój,
    szczegół) albo gdy widok jest obrócony – wtedy trzeba użyć gotowej geometrii.
    """
    if (not v.isDerivedFrom('TechDraw::DrawViewPart') or v.isDerivedFrom('TechDraw::DrawViewSection')
            or v.isDerivedFrom('TechDraw::DrawViewDetail')):
        return None
    if abs(float(getattr(v, 'Rotation', 0))) > 1e-9 or App.Vector(v.XDirection).Length < 1e-9:
        return None
    ksztalty = [ksztalt_globalny(o) for o in v.Source]
    if not ksztalty:
        return None
    (w, h, _), srodek = obwiednia_rzutu(ksztalty, v.Direction, v.XDirection)
    s = v.getScale()
    return (-w * s / 2, w * s / 2, -h * s / 2, h * s / 2), srodek
