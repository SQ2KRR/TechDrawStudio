"""Jawne dane gwintu Hole na arkuszu. Adnotacja, nie wymiar średnicy rdzenia.
Sprawdzenie osi i zachowanego fragmentu walca w wyniku operacji i końcowym BREP.
Nie zamieniamy nominalnego gwintu na pomiar, nie nadpisujemy wymiarów użytkownika.
"""
from math import dist, isfinite
from rt_dane_gwintow import historia, metryczny, glebokosc_zadana, napis_operacji
from rt_osie_klasyczne import ta_sama_os
from rt_cechy import jednostkowy, odejmij, radialny, strona_materialu
from rt_geometria import skalarny


def xyz(p): return tuple(float(q) for q in p)


def dane_osi(o):
    import FreeCAD as App
    import Part
    profil=o.Profile[0]
    if profil is None or profil.TypeId!='Sketcher::SketchObject' or str(getattr(o,'StartType','Profile plane'))!='Profile plane':
        raise ValueError('Nieobsługiwane źródło gwintu (wymagany profil płaski).')
    kola=[g for i,g in enumerate(profil.Geometry) if not profil.getConstruction(i)]
    if len(kola)!=1 or not isinstance(kola[0],Part.Circle): raise ValueError('Wymagany pojedynczy okrąg szkicu Hole.')
    pl=profil.getGlobalPlacement(); p=xyz(pl.multVec(kola[0].Center)); n=jednostkowy(xyz(pl.Rotation.multVec(App.Vector(0,0,1))))
    return p,n


def walce(ksztalt,p,n,promien):
    import FreeCAD as App
    import Part
    wynik=[]
    for f in ksztalt.Faces:
        surf=f.Surface
        if not isinstance(surf,Part.Cylinder) or abs(float(surf.Radius)-promien)>1e-6 or not ta_sama_os(n,p,xyz(surf.Axis),xyz(surf.Center)): continue
        # Rzeczywista ścianka wewnętrzna, nie czop o tej samej średnicy.
        u0,u1,v0,v1=f.ParameterRange; probki=[]
        for fu in (.11,.29,.47,.65,.83):
            for fv in (.18,.5,.82):
                k=f.valueAt(u0+(u1-u0)*fu,v0+(v1-v0)*fv)
                if f.distToShape(Part.Vertex(k))[0]<=1e-6:
                    q=xyz(k); probki.append((q,radialny(q,p,n)))
        if strona_materialu(probki,promien,lambda q:ksztalt.isInside(App.Vector(*q),1e-6,False))=='wewnetrzna':
            wynik.append((xyz(f.CenterOfMass),float(f.Area)))
    return wynik


def zachowane_fragmenty(a,b):
    """Zgodność geometryczna powierzchni, nie sam numer Face ani średnica."""
    return [(p,pole) for p,pole in b if any(dist(p,q)<=1e-5 and abs(pole-a0)<=max(1e-6,a0*1e-6) for q,a0 in a)]


def otwarty_od_strony(s,p,n,fragmenty):
    import FreeCAD as App
    import Part
    bb=s.BoundBox
    zasieg=[skalarny(odejmij((x,y,z),p),n) for x in (bb.XMin,bb.XMax) for y in (bb.YMin,bb.YMax) for z in (bb.ZMin,bb.ZMax)]
    cel=skalarny(odejmij(max(fragmenty,key=lambda q:q[1])[0],p),n)
    a=App.Vector(*(u+(max(zasieg)+1)*v for u,v in zip(p,n)))
    b=App.Vector(*(u+cel*v for u,v in zip(p,n)))
    if (a-b).Length<=1e-6: return False
    wsp=s.common(Part.makeLine(a,b))
    return wsp.isNull() or (wsp.isValid() and sum(float(e.Length) for e in wsp.Edges)<=1e-6)


def podpis(ksztalt):
    """Podpis geometrii odporny na triangulację i kolejność zapisu BREP.

    Eksport BREP zawiera siatkę wyświetlania, którą TechDraw i widok 3D
    dobudowują w trakcie pracy, więc skrót całego eksportu zmieniał się bez
    zmiany modelu. Liczymy go z niezmienników geometrii.
    """
    from hashlib import sha256
    if ksztalt is None or ksztalt.isNull(): raise ValueError('Brak podpisu BREP.')
    bb=ksztalt.BoundBox
    dane=[len(ksztalt.Solids),len(ksztalt.Faces),len(ksztalt.Edges),len(ksztalt.Vertexes),
          round(float(ksztalt.Volume),5),round(float(ksztalt.Area),5),
          *(round(float(x),5) for x in (bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax))]
    pola=sorted(round(float(f.Area),4) for f in ksztalt.Faces)
    return sha256(repr((dane,pola)).encode('utf-8')).hexdigest()


def sprawdz_notatke(o):
    from rt_bryla import ksztalt_globalny
    g=metryczny(o.RTGwintOperacja)
    if g is None or list(o.Text)!=['Rzut '+o.RTGwintWidok.Label+': '+g.etykieta,*napis_operacji(g,glebokosc_zadana(o.RTGwintOperacja))]:
        raise ValueError('Nieaktualny opis gwintu: '+o.Name)
    if podpis(ksztalt_globalny(o.RTGwintZrodlo))!=o.RTGwintPodpis:
        raise ValueError('Geometria po utworzeniu opisu gwintu uległa zmianie: '+o.Name)


def ustaw_adnotacje(o, xy, granice, zajete):
    """Przyciąganie w TechDraw może przesunąć opis na oś sąsiedniego widoku.
    Przed zatwierdzeniem liczy się rzeczywista obwiednia po przeliczeniu.
    """
    from rt_plan_wymiarow import przecina, zawiera
    for dx, dy in ((0, 0), (5, 0), (-5, 0), (0, 5), (0, -5), (5, 5), (-5, 5)):
        o.X, o.Y = xy[0] + dx, xy[1] + dy
        o.recompute()
        o.Document.recompute()
        if set(o.State) & {'Invalid', 'Error', 'Touched'}:
            raise ValueError('Nie przeliczono adnotacji.')
        if granice is None:
            if dist((float(o.X), float(o.Y)), xy) <= .01:
                return
            break
        pole = obwiednia_notatki(o)
        if zawiera(granice, pole) and not any(przecina(pole, inne, 2.) for inne in zajete):
            return
    raise ValueError('Po przyciągnięciu adnotacji nie znaleziono wolnego miejsca na arkuszu.')


def notatka(page, zrodlo, operacja, widok, tekst, xy, sygnatura, granice=None, zajete=()):
    doc=page.Document
    doc.openTransaction('Opis gwintu z historii modelu')
    try:
        o=doc.addObject('TechDraw::DrawViewAnnotation','OpisGwintuRT')
        o.Label='Gwint – '+operacja.Label; o.Text=list(tekst); o.TextSize=3.5
        page.addView(o)
        for k,ob in [('RTGwintOperacja',operacja),('RTGwintZrodlo',zrodlo),('RTGwintWidok',widok)]:
            o.addProperty('App::PropertyLink',k,'Rysunek techniczny'); setattr(o,k,ob); o.setEditorMode(k,1)
        o.addProperty('App::PropertyString','RTGwintDane','Rysunek techniczny','Dane jawnej operacji, nie dowód wymiaru natywnego.')
        o.RTGwintDane='\n'.join(tekst); o.setEditorMode('RTGwintDane',1)
        o.addProperty('App::PropertyString','RTGwintPodpis','Rysunek techniczny'); o.RTGwintPodpis=sygnatura; o.setEditorMode('RTGwintPodpis',1)
        ustaw_adnotacje(o, xy, granice, zajete)
        if list(o.Text)!=list(tekst):
            raise ValueError('FreeCAD nie zachował adnotacji gwintu.')
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction(); raise
    return o


def obwiednia_notatki(o):
    """Konserwatywny szacunek tekstu w mm papieru. Brak dowodu renderera."""
    from rt_plan_wymiarow import prostokat
    tekst=list(o.Text); f=float(o.TextSize)
    if not tekst or not isfinite(f) or f<=0 or abs(float(o.Rotation))>1e-8: raise ValueError('Niepotwierdzona obwiednia notatki gwintu.')
    return prostokat((float(o.X),float(o.Y)),max(len(t) for t in tekst)*f+4,(len(tekst)+1)*f*1.6+4)


def wolne_miejsce(gr, zajete, b, tekst):
    from rt_plan_wymiarow import prostokat, zawiera, przecina
    f=3.5; w=max(len(t) for t in tekst)*f+4; h=(len(tekst)+1)*f*1.6+4
    x=(b[0]+b[1])/2; y=(b[2]+b[3])/2
    for d in (4,10,18,26):
        for xy in ((x,b[3]+d+h/2),(x,b[2]-d-h/2),(b[1]+d+w/2,y),(b[0]-d-w/2,y)):
            r=prostokat(xy,w,h)
            if zawiera(gr,r) and not any(przecina(r,q,2) for q in zajete): return xy
    # Ostatnia możliwość: wolny obszar arkusza, z jawnie nazwanym rzutem.
    for yy in range(int(gr[2]+h/2+1),int(gr[3]-h/2),5):
        for xx in range(int(gr[0]+w/2+1),int(gr[1]-w/2),5):
            r=prostokat((xx,yy),w,h)
            if zawiera(gr,r) and not any(przecina(r,q,2) for q in zajete): return xx,yy
    return None


def uzupelnij(strony,zrodla):
    from rt_bryla import ksztalt_globalny,ten_sam
    from rt_warsztat import widoki_strony
    from rt_audyt_ukladu_cad import odczytaj
    from rt_audyt_ukladu import obwiednia_wymiaru
    from rt_powiazania import rownolegle
    if len(zrodla)!=1 or not strony: return [],[]
    src=zrodla[0]; doc=src.Document; wynik=[]; uw=[]; s=None
    for g in historia(zrodla):
        try:
            o=doc.getObject(g.operacja)
            if s is None: s=ksztalt_globalny(src)
            p,n=dane_osi(o); r=float(o.Diameter.Value)/2
            if not isfinite(r) or not 0<2*r<=g.srednica: raise ValueError('Niepotwierdzona średnica rdzenia.')
            frag=zachowane_fragmenty(walce(ksztalt_globalny(o),p,n,r),walce(s,p,n,r))
            if not frag: raise ValueError('Brak zachowanego fragmentu ścianki otworu w końcowym BREP.')
            dodano=False
            for page in strony:
                for v in widoki_strony(page):
                    if v.TypeId in ('TechDraw::DrawViewSection','TechDraw::DrawViewDetail') or len(v.Source)!=1 or not ten_sam(v.Source[0],src): continue
                    if not rownolegle(xyz(v.Direction),n) or not otwarty_od_strony(s,p,jednostkowy(xyz(v.Direction)),frag): continue
                    gr,tab,obrysy,dims=odczytaj(page)
                    tekst=['Rzut '+v.Label+': '+g.etykieta,*napis_operacji(g,glebokosc_zadana(o))]
                    zajete=[*tab,*obrysy.values(),*(obwiednia_wymiaru(d) for d in dims)]
                    xy=wolne_miejsce(gr,zajete,obrysy[v.Name],tekst)
                    if xy is None: continue
                    notatka(page,src,o,v,tekst,xy,podpis(s),gr,zajete); wynik.append('Dodano opis '+tekst[1]+' z operacji '+o.Name+' na rzucie '+v.Label+'.'); dodano=True; break
                if dodano: break
            if not dodano: uw.append(g.etykieta+': brak potwierdzonego rzutu wlotu lub miejsca na opis. '+napis_operacji(g)[0]+' – do ręcznego oznaczenia.')
        except Exception as e: uw.append(g.etykieta+': nie dodano opisu automatycznie – '+str(e))
    return wynik,uw
