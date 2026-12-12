"""Dodatkowa diagnostyka geometrii BREP i siatki, bez zmian modelu.
Nie zamienia dopasowań STL ani sześciokątów w natywne wymiary.
"""
from math import dist, isfinite
from collections import defaultdict
from rt_rozpoznanie_obrysow import obrys, petle, siatka_obrysy_przestrzenne, pary_przestrzenne, LIMIT_TROJKATOW

LIMIT_SCIAN=1500
LIMIT_PROB=32
TOL=1e-6


def _xyz(v): return tuple(float(x) for x in ((v.x,v.y,v.z) if hasattr(v,'x') else v))


def _hex_wire(w, os):
    if not w.isClosed() or len(w.Edges)!=6: return None
    pary=[]
    for e in w.Edges:
        if type(e.Curve).__name__ not in ('Line','LineSegment') or len(e.Vertexes)!=2: return None
        a,b=(_xyz(v.Point) for v in e.Vertexes)
        if abs(a[os]-b[os])>TOL or abs(dist(a,b)-e.Length)>TOL: return None
        pary.append((a,b))
    cykle=petle(pary)
    if len(cykle)!=1 or len(cykle[0])!=6: return None
    pts=cykle[0]; poziom=pts[0][os]
    if any(abs(q[os]-poziom)>TOL for q in pts): return None
    osie=tuple(j for j in range(3) if j!=os)
    o=obrys(tuple(tuple(q[j] for j in osie) for q in pts))
    return (poziom,o) if o else None


def _obrysy_krawedzi(shape):
    """Kandydaci z poziomych krawędzi przejścia ścian (np. pod fazą).
    Zaokrąglenie poziomu tylko grupuje; rzeczywiste punkty nie są zmieniane.
    """
    if len(shape.Edges)>6000: return []
    warstwy=defaultdict(set)
    for e in shape.Edges:
        if type(e.Curve).__name__ not in ('Line','LineSegment') or len(e.Vertexes)!=2: continue
        a,b=(_xyz(v.Point) for v in e.Vertexes)
        if abs(dist(a,b)-e.Length)>TOL: continue
        for i in range(3):
            if abs(a[i]-b[i])<=TOL: warstwy[i,round((a[i]+b[i])/2,8)].add(tuple(sorted((a,b))))
    wynik=[]
    for (i,_),pary in sorted(warstwy.items()):
        osie=[j for j in range(3) if j!=i]
        for p in petle(pary):
            if len(p)!=6: continue
            z=p[0][i]
            if any(abs(q[i]-z)>TOL for q in p): continue
            o=obrys(tuple(tuple(q[j] for j in osie) for q in p))
            if o: wynik.append((i,z,o))
            if len(wynik)>256: raise ValueError('Przekroczono budżet obrysów przejść.')
    return wynik


def szesciokaty(shape):
    """Płaski regularny obrys + drugi zgodny obrys + drożność do zewnętrza
    + próbki sześciu ścian. Dodatkowo szuka obrysu przejścia pod fazą.
    Nie wyznacza pasowania nakrętki ani natywnych wymiarów TechDraw.
    """
    import FreeCAD as App
    import Part
    if not shape.isValid() or len(shape.Solids)!=1 or len(shape.Faces)>LIMIT_SCIAN:
        raise ValueError('Wymagana pojedyncza poprawna bryła, maks. 1500 ścian.')
    zbiory=[]; wynik=[]; proby=0; sprawdzone=set()
    bb=shape.BoundBox
    for nr,f in enumerate(shape.Faces,1):
        if not isinstance(f.Surface,Part.Plane): continue
        u0,u1,v0,v1=f.ParameterRange
        n=_xyz(f.normalAt((u0+u1)/2,(v0+v1)/2)); i=max(range(3),key=lambda j:abs(n[j]))
        if abs(abs(n[i])-1)>TOL or any(abs(n[j])>TOL for j in range(3) if j!=i): continue
        for w in f.Wires:
            h=_hex_wire(w,i)
            if h: zbiory.append((nr,i,1 if n[i]>0 else -1,not w.isSame(f.OuterWire),*h))
    if len(zbiory)>256: raise ValueError('Przekroczono budżet obrysów sześciokątnych.')
    wejscia=[(nr,i,znak,z,a,'wewnętrzny obrys ściany') for nr,i,znak,wewn,z,a in zbiory if wewn]
    for i,z,a in _obrysy_krawedzi(shape):
        for znak in (-1,1): wejscia.append((None,i,znak,z,a,'obrys krawędzi przejścia'))
    for nr,i,znak,z,a,rodzaj in wejscia:
        osie=[j for j in range(3) if j!=i]
        for nr2,j,znak2,_,y,b in zbiory:
            gleb=(z-y)*znak
            if nr==nr2 or i!=j or znak2!=znak or gleb<=TOL or dist(a.srodek,b.srodek)>TOL or abs(a.promien-b.promien)>TOL: continue
            if not all(any(dist(p,q)<=TOL for q in b.punkty) for p in a.punkty): continue
            kl=(nr2,i,znak,round(z,6),tuple(round(v,6) for v in a.srodek))
            if kl in sprawdzone: continue
            sprawdzone.add(kl); proby+=1
            if proby>LIMIT_PROB: return wynik,['Przerwano po 32 próbach dokładnych.']
            eps=min(gleb*.01,a.promien*.001,.001)
            if eps<=10*TOL: continue
            def v(p,t):
                k=[0.,0.,0.]; k[i]=t
                for l,q in zip(osie,p): k[l]=q
                return App.Vector(*k)
            # Lekko pomniejszona próbka, od poziomu dolnego aż za obwiednię
            # źródła. Nie uznajemy zamkniętej wewnętrznej pustki za gniazdo.
            k=1-eps/a.promien; start=y+znak*eps
            koniec=getattr(bb,'XYZ'[i]+('Max' if znak>0 else 'Min'))+znak*eps
            pts=[v(tuple(c+(p0-c)*k for p0,c in zip(p,a.srodek)),start) for p in a.punkty]
            kier=[0.,0.,0.]; kier[i]=koniec-start
            gr=Part.Face(Part.makePolygon(pts+[pts[0]])).extrude(App.Vector(*kier))
            wsp=shape.common(gr)
            if not wsp.isNull() and (not wsp.isValid() or not isfinite(wsp.Volume) or abs(float(wsp.Volume))>1e-10): continue
            # Sześć próbek stron ścian oraz próbki materiału za dolnym obrysem.
            t=(z+y)/2; boki=True
            for p,q in zip(a.punkty,a.punkty[1:]+a.punkty[:1]):
                m=tuple((u+w)/2 for u,w in zip(p,q)); d=dist(m,a.srodek)
                if d<=eps: boki=False; break
                wew=tuple(c+(u-c)*(1-eps/d) for u,c in zip(m,a.srodek))
                zew=tuple(c+(u-c)*(1+eps/d) for u,c in zip(m,a.srodek))
                if (shape.isInside(v(wew,t),TOL,False) or not shape.isInside(v(zew,t),TOL,False)
                        or not shape.isInside(v(wew,y-znak*eps),TOL,False)): boki=False; break
            if boki:
                wynik.append(dict(sciana_wlotu=nr,sciana_poziomu=nr2,os='XYZ'[i],znak=znak,
                    rozstaw_plaskich_mm=a.rozstaw_plaskich,odstep_poziomow_mm=gleb,
                    stan='do_weryfikacji_HLR',dowody=[rodzaj,'zgodny dolny obrys BREP','drożny graniastosłup do zewnętrza','próbki ścian i materiału za poziomem'],
                    uwaga='Potwierdzono badany zakres geometryczny, nie pełne dno, pasowanie ani natywne referencje rysunku. Obrys przejścia nie oznacza sam w sobie fazy.'))
    return wynik,[]


def analiza_siatki(ob):
    m=ob.Mesh
    if int(m.CountFacets)>LIMIT_TROJKATOW: raise ValueError('Siatka przekracza budżet 40 000 trójkątów.')
    p,t=m.Topology
    return pary_przestrzenne(siatka_obrysy_przestrzenne([_xyz(v) for v in p],[tuple(map(int,f)) for f in t]))
