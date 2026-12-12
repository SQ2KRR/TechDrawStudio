"""Odczyt topologii i widocznych łuków. Nie modyfikuje dokumentu."""
from math import dist
import Part
from rt_cechy_cad import xyz
from rt_krawedzie_przejsciowe import Krawedz, Sciana, LukRzutu, LIMIT_SCIAN, LIMIT_KRAWEDZI
from rt_warsztat import widoczne_luki
from rt_wymiary import wycinek_krawedzi
from rt_powiazania import TOL_POZ


def odczytaj_przejscia(s):
    if not s.isValid() or len(s.Solids)!=1 or len(s.Faces)>LIMIT_SCIAN or len(s.Edges)>LIMIT_KRAWEDZI:
        raise ValueError('Analiza przejść wymaga jednej poprawnej bryły w granicach budżetu.')
    es=[]; wynik=[]
    for i,f in enumerate(s.Faces,1):
        surf=f.Surface
        rodzaj='plaska' if isinstance(surf,Part.Plane) else 'walcowa' if isinstance(surf,Part.Cylinder) else 'inna'
        ks=[]
        for e in f.Edges:
            j=next((j for j,k in enumerate(es) if e.isSame(k)),None)
            if j is None: j=len(es); es.append(e)
            c=e.Curve; typ='inna'; dane={}
            if isinstance(c,(Part.Line,Part.LineSegment)) and len(e.Vertexes)==2: typ='linia'
            elif isinstance(c,Part.Circle) and not e.isClosed() and len(e.Vertexes)==2:
                typ='luk'; dane=dict(srodek=xyz(c.Center),os=xyz(c.Axis),promien=float(c.Radius),polowa=xyz(e.valueAt((e.FirstParameter+e.LastParameter)/2)))
            a,b=(xyz(v.Point) for v in e.Vertexes) if len(e.Vertexes)==2 else ((),())
            ks.append(Krawedz(j,typ,a,b,float(e.Length),**dane))
        normalna=()
        if rodzaj=='plaska':
            u0,u1,v0,v1=f.ParameterRange; normalna=xyz(f.normalAt((u0+u1)/2,(v0+v1)/2))
        wynik.append(Sciana(i,rodzaj,float(f.Area),tuple(ks),normalna,xyz(surf.Axis) if rodzaj=='walcowa' else (),float(surf.Radius) if rodzaj=='walcowa' else 0.))
    return wynik


def luki_rzutu(v):
    wynik=[]
    for l in widoczne_luki(v):
        ref=f'Edge{l["indeks"]}'; e=v.getEdgeBySelection(ref); c=e.Curve
        if not isinstance(c,Part.Circle) or e.isClosed() or len(e.Vertexes)!=2: continue
        pocz,roz=wycinek_krawedzi(e,(c.Center.x,c.Center.y))
        if dist((c.Center.x,c.Center.y),l["srodek"])>TOL_POZ or abs(float(c.Radius)-l["promien"])>TOL_POZ or abs(roz-l["rozpietosc"])>.01 or abs((pocz-l["poczatek"]+180)%360-180)>.01: continue
        a,b=((q.Point.x,q.Point.y) for q in e.Vertexes)
        p=e.valueAt((e.FirstParameter+e.LastParameter)/2)
        wynik.append(LukRzutu(ref,(c.Center.x,c.Center.y),float(c.Radius),a,b,(p.x,p.y),float(e.Length)))
    return wynik
