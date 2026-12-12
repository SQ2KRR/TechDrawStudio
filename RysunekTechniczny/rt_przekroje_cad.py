"""Adapter zwykłego przekroju osiowego TechDraw. Nie tworzy obiektów dokumentu."""
from math import isfinite
import FreeCAD as App
import Part
from rt_bryla import ksztalt_globalny, osie_widoku, ten_sam
from rt_cechy_cad import analizuj_ksztalty, analizuj_zespoly_ksztaltow, xyz
from rt_powiazania import rzutuj, rownolegle
from rt_plan_calego import Odcinek
from rt_przekroje import glebokosci
from rt_warsztat import proste_widoczne, punkty_widoku


def kontekst_przekroju(v,pamiec, geometria=None):
    if v.TypeId!='TechDraw::DrawViewSection':
        raise ValueError('Obsługiwany jest prosty przekrój płaski.')
    baza=v.BaseView
    if (baza is None or not baza.isDerivedFrom('TechDraw::DrawViewPart') or
            any(baza.isDerivedFrom(t) for t in ('TechDraw::DrawViewSection','TechDraw::DrawViewDetail'))):
        raise ValueError('Przekrój musi pochodzić ze zwykłego rzutu.')
    obs=list(baza.Source); zrodla=list(v.Source)
    if len(obs)!=1 or getattr(baza,'XSource',[]) or getattr(v,'XSource',[]) or (zrodla and (len(zrodla)!=1 or not ten_sam(zrodla[0],obs[0]))):
        raise ValueError('Wymagane jedno zgodne źródło przekroju i rzutu bazowego.')
    if getattr(v,'Perspective',False) or abs(float(v.Rotation))>1e-8 or v.XDirection.Length<1e-9:
        raise ValueError('Perspektywa lub obrót na arkuszu nie jest obsługiwany.')
    if any(x in list(o.State) for o in (v,baza,*obs) for x in ('Touched','Invalid','Error')):
        raise ValueError('Źródło lub widok wymaga przeliczenia.')
    s=float(v.getScale())
    if not isfinite(s) or s<=0: raise ValueError('Nieprawidłowa skala przekroju.')
    ox,oy,on=osie_widoku(v.Direction,v.XDirection)
    if not rownolegle(xyz(on),xyz(v.SectionNormal)):
        raise ValueError('Normalna przekroju nie odpowiada osi widoku.')
    # DrawViewSection centruje geometrię przez SectionOrigin (nie środek obwiedni).
    c=v.SectionOrigin; shape=ksztalt_globalny(obs[0]); bb=shape.BoundBox
    if not shape.isValid() or len(shape.Solids)!=1: raise ValueError('Wymagana pojedyncza poprawna bryła.')
    from rt_pamiec_brep import odczytaj
    def analiza():
        ksztalty={obs[0].Name:shape}
        cechy,uw=analizuj_ksztalty(ksztalty.items()); return analizuj_zespoly_ksztaltow(ksztalty,cechy),uw
    zs,uw=odczytaj(pamiec,obs[0].Name,shape,analiza)
    # Niezależne przecięcie BREP skończoną płaszczyzną obejmującą całą bryłę.
    zasieg=max((App.Vector(a,b,d)-c).Length for a in (bb.XMin,bb.XMax) for b in (bb.YMin,bb.YMax) for d in (bb.ZMin,bb.ZMax))+1
    p=[c+ox*(i*zasieg)+oy*(j*zasieg) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    plaszczyzna=Part.Face(Part.makePolygon(p+[p[0]]))
    ciecie=shape.section(plaszczyzna)
    if ciecie.isNull() or not ciecie.isValid(): raise ValueError('Nie udało się potwierdzić przecięcia bryły.')
    linie=[]
    for i,e in enumerate(ciecie.Edges):
        if isinstance(e.Curve,(Part.Line,Part.LineSegment)) and len(e.Vertexes)==2:
            a,b=(rzutuj(xyz(q.Point),xyz(c),xyz(on),xyz(ox)) for q in e.Vertexes)
            linie.append(Odcinek(str(i),a,b))
    wid=[Odcinek(r,a,b) for r,a,b in proste_widoczne(v)]
    punkty=punkty_widoku(v)
    if geometria is not None:
        geometria.update(shape=shape, przeciecie=linie, widoczne=wid, punkty=punkty, centrum=xyz(c), n=xyz(on), x=xyz(ox))
    pom,kom=glebokosci(zs,linie,wid,punkty,xyz(c),xyz(on),xyz(ox))
    # Przecięcia poszczególnych ścian są niezależnym dowodem właściciela
    # linii, nie tylko porównaniem wartości średnicy.
    from rt_srednice_przekroju import planuj_srednice, planuj_dlugosci_zewnetrzne
    from rt_geometria import skalarny
    from rt_cechy import odejmij
    sciany={}; numery=set()
    for z in zs:
        if z.strona in ('wewnetrzna','zewnetrzna') and abs(skalarny(z.os,xyz(on)))<=1e-7 and abs(skalarny(odejmij(z.punkt_osi,xyz(c)),xyz(on)))<=1e-6:
            numery.update(t.sciana for t in z.stopnie)
    if len(numery)>64:
        kom.append('Przekroczono budżet 64 ścian dla średnic przekroju.')
    else:
        for i in sorted(numery):
            try:
                f=shape.Faces[i-1]
                if not isinstance(f.Surface,Part.Cylinder): continue
                cut=f.section(plaszczyzna)
                if cut.isNull() or not cut.isValid(): continue
                sciany[i]=[Odcinek(str(j),*(rzutuj(xyz(q.Point),xyz(c),xyz(on),xyz(ox)) for q in e.Vertexes))
                    for j,e in enumerate(cut.Edges) if isinstance(e.Curve,(Part.Line,Part.LineSegment)) and len(e.Vertexes)==2]
            except Exception as e: kom.append(f'Face{i}: niepotwierdzone przecięcie ściany: {e}')
        dp,dowody,kom2=planuj_srednice(zs,sciany,linie,wid,punkty,xyz(c),xyz(on),xyz(ox))
        pom.extend(dp); kom.extend(kom2)
        dl=planuj_dlugosci_zewnetrzne(zs,sciany,linie,wid,punkty,xyz(c),xyz(on),xyz(ox))
        pom.extend(dl)
        if geometria is not None: geometria['dlugosci_zewnetrzne']={p.klucz for p in dl}
        if geometria is not None: geometria['dowody_srednic']=dowody
    return zs,pom,uw+kom
