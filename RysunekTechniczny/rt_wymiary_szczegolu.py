"""Przeniesienie dowodu geometrycznego z rzutu bazowego na szczegół.
Wszystkie punkty w mm modelu (Y w górę); podziałka nie zmienia pomiaru.
Nie przenosimy krawędzi przyciętych przez granicę szczegółu ani kosmetyki.
"""
from dataclasses import dataclass
from collections import Counter
from math import dist, isfinite
from rt_powiazania import TOL_POZ
from rt_plan_calego import Pomiar


@dataclass(frozen=True)
class Krawedz:
    ref: str
    rodzaj: str
    punkty: tuple = ()  # odcinek: końce; łuk: końce i środek łuku
    srodek: tuple = ()
    promien: float = 0.
    dlugosc: float = 0.


def przesun(p, anchor):
    return tuple(a-b for a,b in zip(p,anchor))


def wewnatrz(e, anchor, r):
    # Dla łuku świadomie wymagamy całego koła w obszarze: zachowawczy dowód.
    if e.rodzaj in ('okrag','luk'):
        return dist(e.srodek,anchor)+e.promien < r-TOL_POZ
    return e.rodzaj=='linia' and all(dist(p,anchor)<r-TOL_POZ for p in e.punkty)


def zgodna(a,b,anchor):
    if a.rodzaj!=b.rodzaj or abs(a.dlugosc-b.dlugosc)>TOL_POZ: return False
    if a.rodzaj in ('okrag','luk'):
        if abs(a.promien-b.promien)>TOL_POZ or dist(przesun(a.srodek,anchor),b.srodek)>TOL_POZ: return False
    if len(a.punkty)!=len(b.punkty): return False
    if not a.punkty: return a.rodzaj=='okrag'
    p=tuple(przesun(q,anchor) for q in a.punkty); q=b.punkty
    if min(max(dist(p[0],q[0]),dist(p[1],q[1])),max(dist(p[0],q[1]),dist(p[1],q[0])))>TOL_POZ: return False
    return len(p)==2 or (len(p)==3 and dist(p[2],q[2])<=TOL_POZ)


def dopasuj(baza, detal, anchor, r):
    if len(anchor)!=2 or not all(isfinite(x) for x in (*anchor,r)) or r<=0: raise ValueError('Nieprawidłowy obszar szczegółu.')
    if len(baza)>2000 or len(detal)>2000: raise ValueError('Przekroczono budżet krawędzi szczegółu.')
    for zbior in (baza,detal):
        if len({e.ref for e in zbior})!=len(zbior): raise ValueError('Powtórzona referencja krawędzi.')
        for e in zbior:
            if e.rodzaj not in ('linia','luk','okrag') or len(e.punkty)!={'linia':2,'luk':3,'okrag':0}[e.rodzaj] or any(len(p)!=2 or not all(isfinite(x) for x in p) for p in e.punkty) or not isfinite(e.dlugosc) or e.dlugosc<=0:
                raise ValueError('Nieprawidłowa krawędź szczegółu.')
            if e.rodzaj!='linia' and (len(e.srodek)!=2 or not all(isfinite(x) for x in (*e.srodek,e.promien)) or e.promien<=0): raise ValueError('Nieprawidłowy łuk szczegółu.')
    pary={}
    for e in baza:
        if not wewnatrz(e,anchor,r): continue
        pas=[q for q in detal if zgodna(e,q,anchor)]
        if len(pas)==1: pary[e.ref]=pas[0].ref
    # Dwie krawędzie bazy pasujące do jednego elementu szczegółu są konfliktem.
    licznik=Counter(pary.values())
    return {k:v for k,v in pary.items() if licznik[v]==1}


def przenies(p, baza, detal, punkty_bazy, punkty_detalu, anchor, r, pary=None):
    """Pomiar musi pochodzić z potwierdzonego planu bazowego.
    Para punktów wymaga dowodu widocznej krawędzi przechodzącej przez każdy koniec.
    Nie przenosimy odległości od baz, rozstawów ani PCD do lokalnego szczegółu.
    """
    if p.klucz[0] not in ('srednica','przejscie','profil_wymiar','glebokosc','dlugosc'): return None
    if p.rodzaj not in ('Diameter','Radius','DistanceX','DistanceY'): return None
    if pary is None: pary=dopasuj(baza,detal,anchor,r)
    a,b=przesun(p.a,anchor),przesun(p.b,anchor)
    if len(p.refs)==1:
        ref=pary.get(p.refs[0])
        if ref is None: return None
        e=next((q for q in baza if q.ref==p.refs[0]),None)
        if e is None or e.rodzaj!={'Diameter':'okrag','Radius':'luk','DistanceX':'linia','DistanceY':'linia'}[p.rodzaj]: return None
        refs=(ref,)
    elif len(p.refs)==2 and p.rodzaj in ('DistanceX','DistanceY'):
        refs=[]; mapa=dict(punkty_bazy)
        for ref,pt in zip(p.refs,(p.a,p.b)):
            if ref not in mapa or dist(mapa[ref],pt)>TOL_POZ: return None
            if not any(e.ref in pary and any(dist(pt,q)<=TOL_POZ for q in e.punkty[:2]) for e in baza): return None
            cel=przesun(pt,anchor); pas=[k for k,q in punkty_detalu if dist(q,cel)<=TOL_POZ]
            if len(pas)!=1: return None
            refs.append(pas[0])
        if refs[0]==refs[1]: return None
        refs=tuple(refs)
    else: return None
    return Pomiar(p.klucz,p.rodzaj,refs,a,b,p.wartosc)
