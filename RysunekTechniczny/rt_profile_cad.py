"""Odczyt wspólnych obrzeży FreeCAD. Bez zmian dokumentu i bez sieci."""
from math import pi
import FreeCAD as App
import Part
from rt_bryla import ksztalt_globalny
from rt_cechy import radialny, strona_materialu, TOL_GEOM
from rt_cechy_cad import xyz
from rt_profile_obrotowe import Pierscien, Sciana, rozpoznaj, LIMIT_OBRZEZY


def odczytaj(s):
    if not s.isValid() or len(s.Solids)!=1: raise ValueError('Wymagana pojedyncza poprawna bryła.')
    if len(s.Faces)>2000: raise ValueError('Przekroczono budżet 2000 ścian.')
    krawedzie=[]; sciany=[]; liczba=0
    for i,f in enumerate(s.Faces,1):
        surf=f.Surface
        rodzaj=next((n for t,n in ((Part.Plane,'plaska'),(Part.Cylinder,'walcowa'),(Part.Cone,'stozkowa'),(Part.Sphere,'kulista'),(Part.Toroid,'toroidalna')) if isinstance(surf,t)),'inna')
        ps=[]
        for e in f.Edges:
            c=e.Curve
            if not isinstance(c,Part.Circle) or not e.isClosed() or c.Radius<=TOL_GEOM or abs(e.Length/(2*pi*c.Radius)-1)>1e-6: continue
            liczba+=1
            if liczba>LIMIT_OBRZEZY: raise ValueError('Przekroczono budżet pełnych obrzeży kołowych.')
            j=next((j for j,k in enumerate(krawedzie) if e.isSame(k)),None)
            if j is None: j=len(krawedzie); krawedzie.append(e)
            if not any(p.id==j for p in ps): ps.append(Pierscien(j,xyz(c.Center),xyz(c.Axis),float(c.Radius)))
        normalna=(); strona='nieustalona'
        if rodzaj=='plaska':
            u0,u1,v0,v1=f.ParameterRange; normalna=xyz(f.normalAt((u0+u1)/2,(v0+v1)/2))
        if rodzaj in ('walcowa','stozkowa') and ps:
            a=ps[0]; u0,u1,v0,v1=f.ParameterRange; probki=[]
            # Przerwanie walca przez otwór może usunąć wszystkie trzy
            # dawne próbki. Więcej rzeczywistych punktów na ścianie;
            # sprzeczne głosy nadal oznaczają brak potwierdzenia.
            for fu,fv in ((u,v) for u in (.11,.29,.47,.65,.83) for v in (.18,.5,.82)):
                p=f.valueAt(u0+(u1-u0)*fu,v0+(v1-v0)*fv)
                if f.distToShape(Part.Vertex(p))[0]>TOL_GEOM: continue
                q=xyz(p); probki.append((q,radialny(q,a.srodek,a.os)))
            strona=strona_materialu(probki,min(p.r for p in ps),lambda p:s.isInside(App.Vector(*p),TOL_GEOM,False))
        sciany.append(Sciana(i,rodzaj,float(f.Area),tuple(ps),strona,normalna,tuple(xyz(v.Point) for v in f.Vertexes)))
    return sciany


def analizuj_profile(obs):
    """Wynik per źródło; problem jednej bryły nie ukrywa pozostałych."""
    wynik={}
    for o in obs:
        try: wynik.update(analizuj_profile_ksztaltow(((o.Name,ksztalt_globalny(o)),)))
        except Exception as e: wynik[o.Name]=([],['Analiza profili nieukończona: '+str(e)])
    return wynik


def analizuj_profile_ksztaltow(ksztalty):
    wynik={}
    for nazwa,s in ksztalty:
        try: wynik[nazwa]=rozpoznaj(odczytaj(s))
        except Exception as e: wynik[nazwa]=([],['Analiza profili nieukończona: '+str(e)])
    return wynik
