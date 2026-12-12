"""Kąty rzutowane w stopniach, punkty w mm modelu. Bez zależności CAD.
Środkowa referencja jest wierzchołkiem kąta, nie wolno sortować wszystkich trzech.
"""
from dataclasses import dataclass
from math import atan2, degrees, dist, hypot, isfinite
from rt_powiazania import TOL_POZ, rzutuj
from rt_plan_calego import Odcinek, zgodny_odcinek
from rt_geometria import skalarny, wektorowy
from rt_cechy import jednostkowy, prostopadly, odejmij


@dataclass(frozen=True)
class Kat:
    refs: tuple
    punkty: tuple
    wartosc: float
    opis: str = 'Kąt rzutowany'
    krawedzie: tuple = ()


def wartosc_kata(a,b,c):
    if any(len(p)!=2 or not all(isfinite(x) for x in p) for p in (a,b,c)):
        raise ValueError('Nieprawidłowe punkty kąta.')
    u=(a[0]-b[0],a[1]-b[1]); v=(c[0]-b[0],c[1]-b[1])
    d,e=hypot(*u),hypot(*v)
    if min(d,e)<=TOL_POZ: raise ValueError('Ramię kąta jest za krótkie.')
    u=tuple(t/d for t in u); v=tuple(t/e for t in v)
    w=degrees(atan2(abs(u[0]*v[1]-u[1]*v[0]),sum(x*y for x,y in zip(u,v))))
    if not 1e-4<w<180-1e-4: raise ValueError('Punkty współliniowe lub kąt poza zakresem.')
    return w


def klucz(refs):
    if len(refs)!=3 or len(set(refs))!=3: raise ValueError('Wymagane trzy różne wierzchołki.')
    return refs[1],tuple(sorted((refs[0],refs[2])))


def z_punktow(refs,punkty,odcinki):
    refs=tuple(refs); klucz(refs)
    mapa=dict(punkty)
    if len(mapa)!=len(punkty) or any(r not in mapa for r in refs): raise ValueError('Brak natywnych wierzchołków.')
    a,b,c=(mapa[r] for r in refs); w=wartosc_kata(a,b,c)
    # Każde ramię musi być rzeczywistym, całym widocznym odcinkiem.
    # Nie używamy samej zbieżności punktu kosmetycznego z geometrią.
    k=[]
    for p,q in ((a,b),(b,c)):
        pas=[o.ref for o in odcinki if zgodny_odcinek(o,p,q)]
        if len(pas)!=1: raise ValueError('Nie potwierdzono obu jednoznacznych ramion kąta.')
        k.append(pas[0])
    if len(set(k))!=2: raise ValueError('Ramiona mają wspólną referencję.')
    if any(sum(dist(q,p)<=TOL_POZ for _,q in punkty)!=1 for p in (a,b,c)):
        raise ValueError('Niejednoznaczny wierzchołek kąta.')
    return Kat(refs,(a,b,c),w,krawedzie=tuple(k))


def z_krawedzi(refs,punkty,odcinki):
    if len(refs)!=2 or len(set(refs))!=2: raise ValueError('Wskaż dwie różne krawędzie.')
    mapa={o.ref:o for o in odcinki}
    if len(mapa)!=len(odcinki) or any(r not in mapa for r in refs): raise ValueError('Brak jednoznacznych widocznych krawędzi.')
    a,b=(mapa[r] for r in refs); pary=[]
    for p,q in ((a.a,a.b),(a.b,a.a)):
        for u,v in ((b.a,b.b),(b.b,b.a)):
            if dist(p,u)<=TOL_POZ: pary.append((q,p,v))
    if len(pary)!=1: raise ValueError('Krawędzie muszą mieć dokładnie jeden wspólny koniec.')
    rr=[[r for r,q in punkty if dist(q,p)<=TOL_POZ] for p in pary[0]]
    if any(len(r)!=1 for r in rr): raise ValueError('Brak jednoznacznych natywnych punktów.')
    return z_punktow(tuple(r[0] for r in rr),punkty,odcinki)


def stozki(profile,sciany,odcinki,punkty,przeciecie,centrum,n,x):
    """Pełny kąt wierzchołkowy stożka wewnętrznego, tylko w potwierdzonym cięciu.
    Nie wyznaczamy pozornego wierzchołka pogłębienia ściętego.
    """
    from rt_profile_obrotowe import na_osi
    n=jednostkowy(n); x=prostopadly(n,x)
    mapa={f.nr:f for f in sciany}; wynik=[]
    for p in profile:
        if p.rodzaj!='stozek_wewnetrzny_z_wierzcholkiem': continue
        f=mapa.get(p.sciany[0])
        if f is None or len(f.pierscienie)!=1: continue
        obr=f.pierscienie[0]; os=jednostkowy(obr.os)
        if abs(skalarny(n,os))>1e-7 or abs(skalarny(odejmij(obr.srodek,centrum),n))>1e-6: continue
        apex=[v for v in f.wierzcholki if na_osi(v,obr) and dist(v,obr.srodek)>TOL_POZ]
        if len(apex)!=1: continue
        bok=wektorowy(n,os)
        a,c=(rzutuj(tuple(t+znak*obr.r*u for t,u in zip(obr.srodek,bok)),centrum,n,x) for znak in (-1,1))
        b=rzutuj(apex[0],centrum,n,x)
        if any(sum(zgodny_odcinek(o,u,v) for o in przeciecie)!=1 for u,v in ((a,b),(b,c))): continue
        rr=[[r for r,q in punkty if dist(p0,q)<=TOL_POZ] for p0 in (a,b,c)]
        if any(len(r)!=1 for r in rr): continue
        try: kat=z_punktow(tuple(r[0] for r in rr),punkty,odcinki)
        except ValueError: continue
        if abs(kat.wartosc-p.kat)>1e-6: continue
        wynik.append(Kat(kat.refs,kat.punkty,kat.wartosc,f'Kąt wierzchołkowy stożka Face{f.nr}',kat.krawedzie))
    # Współrzutujące się stożki nie uzasadniają dwóch wymiarów.
    return [k for k in wynik if sum(klucz(z.refs)==klucz(k.refs) for z in wynik)==1]


def dwusieczna(punkty):
    a,b,c=punkty; wartosc_kata(a,b,c)
    d,e=dist(a,b),dist(c,b)
    u=tuple((a[i]-b[i])/d+(c[i]-b[i])/e for i in (0,1)); l=hypot(*u)
    return b,tuple(b[i]+u[i]/l*min(d,e) for i in (0,1))
