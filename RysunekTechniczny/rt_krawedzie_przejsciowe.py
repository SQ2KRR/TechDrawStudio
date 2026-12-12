"""Proste fazy i walcowe zaokrąglenia między dwiema prostopadłymi płaszczyznami.
Dowód geometryczny: wspólne krawędzie BREP i przekrój prostopadły do osi.
Nie rozpoznaje dowolnych swobodnych powierzchni ani operacji technologicznych.
"""
from dataclasses import dataclass
from math import dist, pi, isfinite
from rt_cechy import jednostkowy, odejmij, prostopadly
from rt_geometria import skalarny, wektorowy
from rt_powiazania import rownolegle, rzutuj, TOL_POZ
from rt_plan_calego import Pomiar, zgodny_odcinek

TOL = 1e-6
LIMIT_SCIAN = 2000
LIMIT_KRAWEDZI = 4000


@dataclass(frozen=True)
class Krawedz:
    id: int
    rodzaj: str
    a: tuple
    b: tuple
    dlugosc: float
    srodek: tuple = ()
    os: tuple = ()
    promien: float = 0.
    polowa: tuple = ()


@dataclass(frozen=True)
class Sciana:
    nr: int
    rodzaj: str
    pole: float
    krawedzie: tuple
    normalna: tuple = ()
    os: tuple = ()
    promien: float = 0.


@dataclass(frozen=True)
class Przejscie:
    rodzaj: str
    sciana: int
    sasiedzi: tuple
    os: tuple
    konce: tuple  # krawędzie przekroju (dwa końce tego samego przejścia)
    wartosci: tuple


def prostokatne_boki(a,b):
    if min(a.dlugosc,b.dlugosc)<=TOL or abs(a.dlugosc-b.dlugosc)>TOL: return None
    n=jednostkowy(odejmij(a.b,a.a))
    if not rownolegle(n,odejmij(b.b,b.a)): return None
    q,r=(b.a,b.b) if dist(odejmij(a.b,a.a),odejmij(b.b,b.a))<=TOL else (b.b,b.a)
    d=odejmij(q,a.a)
    if abs(skalarny(d,n))>TOL or dist(d,odejmij(r,a.b))>TOL or dist(q,a.a)<=TOL: return None
    return n,q,r


def rozpoznaj_przejscia(sciany):
    """Tylko pełna prostokątna faza lub ćwierćwalec o stałym promieniu.
    Zwykła płaska ściana, pełny walec, stożek, powierzchnia bez styczności odpadają.
    """
    sciany=list(sciany); sas={}; wynik=[]
    for f in sciany:
        for e in f.krawedzie: sas.setdefault(e.id,[]).append(f)
    for f in sciany:
        if f.rodzaj not in ('plaska','walcowa') or len(f.krawedzie)!=4: continue
        pary=[]
        for e in f.krawedzie:
            if e.rodzaj!='linia': continue
            g=[g for g in sas[e.id] if g.nr!=f.nr]
            if len(g)==1 and g[0].rodzaj=='plaska' and g[0].normalna: pary.append((e,g[0]))
        kand=[]
        for i,(a,g) in enumerate(pary):
            for b,h in pary[i+1:]:
                if g.nr==h.nr or abs(skalarny(g.normalna,h.normalna))>TOL: continue
                dane=prostokatne_boki(a,b)
                if dane is None: continue
                n,q,r=dane
                if any(abs(skalarny(n,v.normalna))>TOL for v in (g,h)): continue
                inne=[e for e in f.krawedzie if e.id not in (a.id,b.id)]
                def pasuje(e,p,k):
                    if len(e.a)!=3 or len(e.b)!=3: return False
                    return min(max(dist(e.a,p),dist(e.b,k)),max(dist(e.b,p),dist(e.a,k)))<=TOL
                kk=[[e for e in inne if pasuje(e,p,k)] for p,k in ((a.a,q),(a.b,r))]
                if any(len(k)!=1 for k in kk) or kk[0][0].id==kk[1][0].id: continue
                e1,e2=kk[0][0],kk[1][0]
                def pole_zgodne(pole): return isfinite(f.pole) and abs(f.pole-pole)<=max(1e-8,pole*TOL)
                if f.rodzaj=='plaska':
                    if not f.normalna or any(skalarny(f.normalna,v.normalna)<=TOL for v in (g,h)): continue
                    if abs(skalarny(f.normalna,n))>TOL or any(e.rodzaj!='linia' for e in (e1,e2)): continue
                    d=odejmij(q,a.a); wart=tuple(abs(skalarny(d,v.normalna)) for v in (g,h))
                    if min(wart)<=TOL or not pole_zgodne(a.dlugosc*dist(a.a,q)): continue
                    kand.append(Przejscie('faza_plaska',f.nr,(g.nr,h.nr),n,(e1,e2),wart))
                else:
                    R=f.promien
                    if R<=TOL or not f.os or not rownolegle(n,f.os) or not pole_zgodne(a.dlugosc*pi*R/2): continue
                    if any(e.rodzaj!='luk' or abs(e.promien-R)>TOL or not rownolegle(e.os,n) or abs(e.dlugosc-pi*R/2)>TOL for e in (e1,e2)): continue
                    if not all(rownolegle(odejmij(p,e.srodek),v.normalna) for e,p,v in ((e1,a.a,g),(e1,q,h),(e2,a.b,g),(e2,r,h))): continue
                    if dist(odejmij(e2.srodek,e1.srodek),odejmij(a.b,a.a))>TOL: continue
                    kand.append(Przejscie('zaokraglenie_walcowe',f.nr,(g.nr,h.nr),n,(e1,e2),(R,)))
        if len(kand)==1: wynik.append(kand[0])
    return wynik


def wymagane_przejscia(nazwa, przejscia):
    from rt_oznaczenia import przejscie
    wynik={}
    for p in przejscia:
        opis=przejscie(p)
        for i,v in enumerate(p.wartosci):
            wynik[('przejscie',(nazwa,(p.sciana,)),i)]=f'{nazwa} Face{p.sciana}: {p.rodzaj}, {v:.9g} mm (składowa {i+1})'+(f'; propozycja opisu: {opis}' if opis else '')
    return wynik


def planuj_przejscia(nazwa, przejscia, sciany, odcinki, luki, punkty, centrum, n, x):
    """Wyłącznie widok czołowy względem osi przejścia. Dopasowanie pełnej
    krawędzi oraz brak konkurencyjnych przejść. Bez kosmetycznych referencji.
    """
    plany=[]; uwagi=[]; konkurenci={}; mapa={f.nr:f for f in sciany}
    n=jednostkowy(n); x=prostopadly(n,x); y=wektorowy(n,x)
    for p in przejscia:
        if not rownolegle(p.os,n): continue
        e=p.konce[0]; a,b=(rzutuj(t,centrum,n,x) for t in (e.a,e.b));
        if p.rodzaj=='faza_plaska':
            pas=[o for o in odcinki if zgodny_odcinek(o,a,b)]
            # Klucz składowej jest związany z płaszczyzną BREP, nie z osią
            # arkusza. Także dla symetrycznej fazy 2 × 45° po obrocie widoku.
            norm=[mapa[k].normalna for k in p.sasiedzi]
            indeksy=[[j for j,v in enumerate(norm) if rownolegle(v,k)] for k in (x,y)]
            if any(len(j)!=1 for j in indeksy) or indeksy[0]==indeksy[1]: continue
            if any(abs(abs(a[i]-b[i])-p.wartosci[j[0]])>TOL_POZ for i,j in enumerate(indeksy)): continue
            # Nie wybieramy ukrytej fazy, gdy inna krawędź BREP ma dokładnie
            # taki sam rzut. Dwa końce tego samego przejścia są dopuszczalne.
            from rt_plan_calego import Odcinek
            dop={q.id for f in sciany for q in f.krawedzie if q.rodzaj=='linia'
                 and zgodny_odcinek(Odcinek('',rzutuj(q.a,centrum,n,x),rzutuj(q.b,centrum,n,x)),a,b)}
            if dop!={q.id for q in p.konce}: continue
            rr=[tuple(r for r,q in punkty if dist(q,t)<=TOL_POZ) for t in (a,b)]
            if len(pas)!=1 or any(len(r)!=1 for r in rr) or rr[0]==rr[1]: continue
            pom=[]
            for i,typ in enumerate(('DistanceX','DistanceY')):
                val=abs(a[i]-b[i]); idx=indeksy[i][0]
                pom.append(Pomiar(('przejscie',(nazwa,(p.sciana,)),idx),typ,(rr[0][0],rr[1][0]),a,b,val))
            kl=('linia',pas[0].ref)
        else:
            c=rzutuj(e.srodek,centrum,n,x); mid=rzutuj(e.polowa,centrum,n,x)
            pas=[o for o in luki if abs(o.promien-e.promien)<=TOL_POZ and dist(o.srodek,c)<=TOL_POZ
                 and abs(o.dlugosc-e.dlugosc)<=TOL_POZ and dist(o.polowa,mid)<=TOL_POZ
                 and min(max(dist(o.a,a),dist(o.b,b)),max(dist(o.a,b),dist(o.b,a)))<=TOL_POZ]
            if len(pas)!=1: continue
            # Dodatkowe współrzutujące się łuki innych ścian są niejednoznaczne.
            dop=set()
            for f in sciany:
                for q in f.krawedzie:
                    if q.rodzaj=='luk' and rownolegle(q.os,n) and abs(q.promien-e.promien)<=TOL_POZ and dist(rzutuj(q.srodek,centrum,n,x),c)<=TOL_POZ and dist(rzutuj(q.polowa,centrum,n,x),mid)<=TOL_POZ and abs(q.dlugosc-e.dlugosc)<=TOL_POZ: dop.add(q.id)
            if dop!={q.id for q in p.konce}: continue
            pom=[Pomiar(('przejscie',(nazwa,(p.sciana,)),0),'Radius',(pas[0].ref,),c,mid,e.promien)]
            kl=('luk',pas[0].ref)
        konkurenci.setdefault(kl,[]).append(p.sciana); plany.append((kl,pom))
    for kl,ps in plany:
        if len(konkurenci[kl])==1: continue
        else: uwagi.append(f'{nazwa}: {kl} — konkurencyjne przejścia.')
    return [p for kl,ps in plany if len(konkurenci[kl])==1 for p in ps],uwagi


@dataclass(frozen=True)
class LukRzutu:
    ref: str
    srodek: tuple
    promien: float
    a: tuple
    b: tuple
    polowa: tuple
    dlugosc: float
